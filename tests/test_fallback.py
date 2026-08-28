"""
Chaîne de repli entre fournisseurs LLM (llm_providers.FallbackProvider).

Le jeu tourne sur des paliers gratuits, donc étroits : quand un fournisseur épuise son
quota au milieu d'une partie, la partie doit continuer ailleurs sans que le joueur en
souffre. La distinction qui compte est celle entre une erreur de QUOTA (on bascule) et
une erreur RÉELLE (on remonte : un bug masqué par un repli serait invisible).
"""

import time

import pytest

from llm_providers import (
    AllProvidersExhaustedError,
    FallbackProvider,
    _retry_delay_seconds,
    is_quota_error,
)


class ProviderFactice:
    def __init__(self, nom, erreur=None):
        self.provider_name = nom
        self.erreur = erreur
        self.appels = 0

    def get_action_classification(self, messages, finisher=None):
        self.appels += 1
        if self.erreur:
            raise self.erreur
        return {"action_category": "ATTACK", "provider": self.provider_name}

    def ping(self):
        if self.erreur:
            raise self.erreur


def quota(message="429 rate_limit_exceeded, try again in 30s"):
    return RuntimeError(message)


def classifier(chaine):
    return chaine.get_action_classification([{"role": "user", "content": "je frappe"}])


class TestBascule:
    def test_sans_incident_le_principal_sert_seul(self):
        principal, repli = ProviderFactice("groq"), ProviderFactice("gemini")
        chaine = FallbackProvider([principal, repli])
        assert classifier(chaine)["provider"] == "groq"
        assert repli.appels == 0
        assert chaine.pop_notices() == []

    def test_un_quota_epuise_bascule_sur_le_suivant(self):
        principal = ProviderFactice("groq", erreur=quota())
        repli = ProviderFactice("gemini")
        chaine = FallbackProvider([principal, repli])
        assert classifier(chaine)["provider"] == "gemini"
        notices = chaine.pop_notices()
        assert any("groq" in n and "quota" in n for n in notices)
        assert any("gemini" in n for n in notices), "la bascule est annoncée au joueur"

    def test_une_erreur_reelle_remonte_sans_repli(self):
        """Une clé invalide ou un bug ne doivent PAS être masqués par une bascule."""
        principal = ProviderFactice("groq", erreur=ValueError("schéma d'outil invalide"))
        repli = ProviderFactice("gemini")
        chaine = FallbackProvider([principal, repli])
        with pytest.raises(ValueError, match="schéma"):
            classifier(chaine)
        assert repli.appels == 0

    def test_le_fournisseur_epuise_n_est_plus_rappele(self):
        """Sans mémorisation, chaque tour gaspillerait un appel sur le fournisseur mort."""
        principal = ProviderFactice("groq", erreur=quota())
        repli = ProviderFactice("gemini")
        chaine = FallbackProvider([principal, repli])
        classifier(chaine)
        classifier(chaine)
        classifier(chaine)
        assert principal.appels == 1
        assert repli.appels == 3

    def test_le_principal_reprend_la_main_a_l_expiration_du_delai(self):
        principal = ProviderFactice("groq", erreur=quota())
        repli = ProviderFactice("gemini")
        chaine = FallbackProvider([principal, repli])
        classifier(chaine)
        principal.erreur = None          # le quota est revenu
        chaine.exhausted_until[0] = 0.0  # le délai a expiré
        assert classifier(chaine)["provider"] == "groq"

    def test_tous_epuises_leve_une_erreur_explicite(self):
        chaine = FallbackProvider([
            ProviderFactice("groq", erreur=quota()),
            ProviderFactice("gemini", erreur=quota()),
        ])
        with pytest.raises(AllProvidersExhaustedError) as info:
            classifier(chaine)
        assert "Aucun fournisseur LLM n'a de crédit restant" in str(info.value)
        assert len(info.value.statuses) == 2

    def test_tous_epuises_retente_quand_meme_le_plus_proche(self):
        """Les délais annoncés sont des estimations : plutôt qu'abandonner, la chaîne
        sonde le fournisseur le plus proche de la reprise — le crédit a pu revenir."""
        principal = ProviderFactice("groq")
        chaine = FallbackProvider([principal, ProviderFactice("gemini")])
        chaine.exhausted_until = [time.time() + 10, time.time() + 999]
        assert classifier(chaine)["provider"] == "groq"


class TestEtat:
    def test_status_ne_depense_aucun_appel(self):
        principal = ProviderFactice("groq")
        chaine = FallbackProvider([principal, ProviderFactice("gemini")])
        etats = chaine.status()
        assert [e["available"] for e in etats] == [True, True]
        assert principal.appels == 0

    def test_status_signale_le_fournisseur_epuise(self):
        chaine = FallbackProvider([ProviderFactice("groq", erreur=quota()), ProviderFactice("gemini")])
        classifier(chaine)
        etats = chaine.status()
        assert etats[0]["available"] is False
        assert "épuisé" in etats[0]["detail"]

    def test_probe_interroge_chaque_fournisseur(self):
        chaine = FallbackProvider([ProviderFactice("groq", erreur=quota()), ProviderFactice("gemini")])
        etats = chaine.probe()
        assert [e["available"] for e in etats] == [False, True]

    def test_les_annonces_se_vident_a_la_lecture(self):
        chaine = FallbackProvider([ProviderFactice("groq", erreur=quota()), ProviderFactice("gemini")])
        classifier(chaine)
        assert chaine.pop_notices() != []
        assert chaine.pop_notices() == [], "le journal web ne doit pas répéter la bascule"

    def test_une_chaine_vide_est_refusee(self):
        with pytest.raises(ValueError):
            FallbackProvider([])


class TestDetectionDeQuota:
    """Chaque fournisseur a son propre format d'erreur — la détection porte sur les
    mots-clés communs, faute de quoi une bascule ne se déclencherait jamais."""

    @pytest.mark.parametrize("message", [
        "Error code: 429 - rate_limit_exceeded",
        "RESOURCE_EXHAUSTED: quota exceeded for gemini-2.5-flash",
        "insufficient_quota: You exceeded your current quota",
        "Your credit balance is too low to access the Anthropic API",
    ])
    def test_les_formats_connus_sont_reconnus(self, message):
        assert is_quota_error(RuntimeError(message)) is True

    @pytest.mark.parametrize("message", [
        "tool_use_failed: the model produced an invalid tool call",
        "404 model_not_found: llama-3.3-70b-versatile has been decommissioned",
        "Connection refused",
    ])
    def test_les_vraies_pannes_ne_sont_pas_des_quotas(self, message):
        assert is_quota_error(RuntimeError(message)) is False


class TestDelaiDeReprise:
    def test_le_delai_groq_est_extrait_du_message(self):
        assert _retry_delay_seconds(RuntimeError("try again in 2m59.5s")) == pytest.approx(179.5)

    def test_le_delai_gemini_est_extrait_du_message(self):
        assert _retry_delay_seconds(RuntimeError("'retryDelay': '36s'")) == pytest.approx(36.0)

    def test_l_entete_retry_after_prime(self):
        class Reponse:
            headers = {"retry-after": "42"}

        erreur = RuntimeError("429")
        erreur.response = Reponse()
        assert _retry_delay_seconds(erreur) == pytest.approx(42.0)

    def test_sans_indication_le_delai_par_defaut_s_applique(self, monkeypatch):
        monkeypatch.setenv("LLM_QUOTA_COOLDOWN", "90")
        assert _retry_delay_seconds(RuntimeError("429")) == pytest.approx(90.0)
