"""
Le contenu comme contrat vérifiable.

Un graphe de scènes se dégrade en silence : une faute de frappe dans un nom de champ,
une issue jamais produite, une transition vers une scène supprimée — le moteur n'en
sait rien, le joueur tombe dessus. Ces tests exécutent, à chaque commit, les contrôles
d'intégrité que valider_scenarios.py rend disponibles en ligne de commande.
"""

import pytest

import scenario
import translations
import valider_scenarios as vs
from scenario import END_VICTORY, SCENARIOS, TONES

CLES = sorted(SCENARIOS)


def formate(anomalies):
    return "\n".join(f"  - {vs._situer(cle, sid)} : {message}" for cle, sid, message in anomalies)


@pytest.fixture(scope="module")
def rapport():
    """Une seule passe de validation complète, partagée par les tests du module."""
    rapport = vs.Rapport()
    vs.valider_bestiaire(rapport)
    vs.valider_objets_globaux(rapport)
    externes = getattr(scenario, "SCENARIOS_EXTERNES", set())
    for cle in CLES:
        vs.valider_scenario(
            cle, SCENARIOS[cle], rapport,
            fichiers=cle not in externes,
            scenario_en=translations.SCENARIOS_EN.get(cle),
        )
    return rapport


class TestIntegriteDuGraphe:
    def test_aucune_erreur_de_graphe(self, rapport):
        assert not rapport.erreurs, "\n" + formate(rapport.erreurs)

    def test_aucun_avertissement_d_hygiene(self, rapport):
        assert not rapport.avertissements, "\n" + formate(rapport.avertissements)

    @pytest.mark.parametrize("cle", CLES)
    def test_chaque_scenario_declare_son_entree(self, cle):
        scn = SCENARIOS[cle]
        assert scn["start"] in scn["scenes"]
        assert scn.get("title"), "titre d'affichage accentué requis"
        assert scn.get("tone") in TONES, f"ton inconnu : {scn.get('tone')}"

    @pytest.mark.parametrize("cle", CLES)
    def test_chaque_scenario_peut_se_gagner(self, cle):
        """Une victoire injoignable est le pire défaut possible : invisible en lecture,
        fatal en jeu."""
        cibles = {
            cible
            for sc in SCENARIOS[cle]["scenes"].values()
            for cible in sc.get("transitions", {}).values()
        }
        assert END_VICTORY in cibles


class TestBilinguisme:
    def test_aucune_traduction_manquante(self):
        manquantes = translations.missing_translations()
        assert not manquantes, "\n" + "\n".join(f"  - {m}" for m in manquantes)

    @pytest.mark.parametrize("cle", CLES)
    def test_les_deux_langues_ont_les_memes_scenes(self, cle):
        fr = set(SCENARIOS[cle]["scenes"])
        en = set(translations.SCENARIOS_EN[cle]["scenes"])
        assert fr == en, f"écart : {fr ^ en}"

    def test_le_bestiaire_a_son_miroir_anglais(self):
        from bestiaire import BESTIARY

        assert set(BESTIARY) == set(translations.BESTIARY_EN)


class TestAntiFuite:
    """Les mots interdits de la garde anti-fuite sont comparés à une narration mise en
    minuscules : s'ils portaient une majuscule, la garde ne matcherait jamais."""

    @pytest.mark.parametrize("cle", CLES)
    def test_les_mots_interdits_sont_en_minuscules(self, cle):
        for sid, sc in SCENARIOS[cle]["scenes"].items():
            for mot in sc.get("solution_words", []):
                assert mot == mot.lower(), f"{cle}/{sid} : « {mot} »"

    @pytest.mark.parametrize("cle", CLES)
    def test_une_epreuve_a_essais_limites_declare_son_echec(self, cle):
        """max_attempts sans issue ECHEC_FINAL : le joueur épuise ses essais et le jeu
        cherche une transition qui n'existe pas."""
        for sid, sc in SCENARIOS[cle]["scenes"].items():
            if sc.get("max_attempts"):
                assert scenario.ENIGME_ECHEC_FINAL in sc["transitions"], f"{cle}/{sid}"
