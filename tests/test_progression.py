"""
Progression hors combat (main.py) : inventaire, repos, issues narratives, énigmes,
transitions. Toutes ces fonctions sont pures — partagées telles quelles par la console
et par l'interface web, ce qui est la raison d'être du découpage.
"""

import pytest

from main import (
    add_item,
    apply_narrative_outcome,
    apply_puzzle_attempt,
    apply_rest,
    format_inventory,
    has_items,
    new_player,
    resolve_puzzle,
    resolve_transition,
)
from scenario import END_DEFEAT, ENIGME_ECHEC_FINAL


@pytest.fixture
def scene_enigme():
    return {
        "type": "enigme",
        "text": "Un coffre scellé, une serrure rouillée.",
        "triggers": [
            {"id": "fouiller", "match": "fouiller le cadavre", "gives_item": "cle_rouillee"},
            {"id": "ouvrir", "match": "ouvrir le coffre", "requires_items": ["cle_rouillee"],
             "missing_hint": "La serrure résiste."},
        ],
        "transitions": {"fouiller": "suite", "ouvrir": "tresor"},
    }


class TestInventaire:
    def test_un_objet_ramasse_deux_fois_ne_se_duplique_pas(self, joueur):
        assert add_item(joueur, "cle_rouillee") is True
        assert add_item(joueur, "cle_rouillee") is False
        assert joueur["inventory"] == ["cle_rouillee"]

    def test_has_items_exige_tout(self, joueur):
        add_item(joueur, "cle_rouillee")
        assert has_items(joueur, ["cle_rouillee"]) is True
        assert has_items(joueur, ["cle_rouillee", "arme_arcanique"]) is False
        assert has_items(joueur, []) is True

    def test_l_inventaire_vide_s_affiche(self, joueur):
        assert format_inventory(joueur) == "(vide)"


class TestRepos:
    def test_le_repos_restaure_la_fraction_prevue(self, joueur):
        joueur["stamina"], joueur["magic"] = 20, 20
        gains = apply_rest(joueur, {"restore_fraction": 0.5})
        assert gains == {"stamina_gain": 50, "magic_gain": 50}
        assert (joueur["stamina"], joueur["magic"]) == (70, 70)

    def test_le_repos_ne_depasse_pas_le_maximum(self, joueur):
        joueur["stamina"] = 90
        apply_rest(joueur, {"restore_fraction": 0.5})
        assert joueur["stamina"] == 100

    def test_le_repos_ne_soigne_pas_les_pv(self, joueur):
        joueur["hp"] = 40
        apply_rest(joueur, {})
        assert joueur["hp"] == 40, "seules l'endurance et la magie se récupèrent"


class TestIssuesNarratives:
    SCENE = {"reward": {"resource": "stamina", "amount": 20}, "penalty": {"amount": 10}}

    def test_une_reussite_donne_toute_la_recompense(self, joueur):
        joueur["stamina"] = 50
        resume = apply_narrative_outcome(joueur, self.SCENE, "REUSSITE")
        assert joueur["stamina"] == 70
        assert resume["penalty_applied"] is None

    def test_un_partiel_coupe_la_poire_en_deux(self, joueur):
        joueur["stamina"] = 50
        resume = apply_narrative_outcome(joueur, self.SCENE, "PARTIEL")
        assert joueur["stamina"] == 60
        assert resume["penalty_applied"] == 5
        assert joueur["hp"] == 95

    def test_un_echec_ne_coute_que_la_penalite(self, joueur):
        joueur["stamina"] = 50
        apply_narrative_outcome(joueur, self.SCENE, "ECHEC")
        assert (joueur["hp"], joueur["stamina"]) == (90, 50)

    def test_une_scene_sans_enjeu_ne_change_rien(self, joueur):
        apply_narrative_outcome(joueur, {}, "ECHEC")
        assert joueur == new_player()


class TestEnigmes:
    def test_le_bon_declencheur_donne_son_objet(self, joueur, scene_enigme):
        resume = resolve_puzzle(joueur, scene_enigme, "fouiller")
        assert resume["status"] == "success"
        assert resume["item_gained"] == "cle_rouillee"
        assert resume["transition_outcome"] == "fouiller"

    def test_refouiller_ne_redonne_pas_l_objet(self, joueur, scene_enigme):
        resolve_puzzle(joueur, scene_enigme, "fouiller")
        resume = resolve_puzzle(joueur, scene_enigme, "fouiller")
        assert resume["already_looted"] is True
        assert resume["item_gained"] is None
        assert joueur["inventory"] == ["cle_rouillee"]

    def test_sans_l_objet_requis_la_scene_ne_transitionne_pas(self, joueur, scene_enigme):
        resume = resolve_puzzle(joueur, scene_enigme, "ouvrir")
        assert resume["status"] == "missing_item"
        assert resume["transition_outcome"] is None

    def test_avec_l_objet_la_porte_s_ouvre(self, joueur, scene_enigme):
        add_item(joueur, "cle_rouillee")
        assert resolve_puzzle(joueur, scene_enigme, "ouvrir")["status"] == "success"

    def test_une_proposition_hors_sujet_ne_matche_rien(self, joueur, scene_enigme):
        resume = resolve_puzzle(joueur, scene_enigme, "AUCUN")
        assert resume["status"] == "no_match"
        assert resume["trigger"] is None


class TestEssaisLimites:
    """`max_attempts` : l'épreuve d'un boss se joue en trois tentatives, et la
    troisième ratée bascule sur l'issue réservée ECHEC_FINAL (le combat évitable)."""

    SCENE = {
        "type": "enigme",
        "max_attempts": 3,
        "no_match_hint": "Le gardien attend.",
        "failure_hint": "Le gardien lève sa masse.",
        "riddle_master": "gardien du pont, solennel",
        "triggers": [{"id": "bonne_reponse", "match": "le torrent"}],
        "transitions": {"bonne_reponse": "epilogue", ENIGME_ECHEC_FINAL: "combat_gardien"},
    }

    def test_le_compteur_descend_a_chaque_echec(self, joueur):
        resume, essais = apply_puzzle_attempt(joueur, self.SCENE, "AUCUN", 0)
        assert (resume["attempts_left"], essais) == (2, 1)
        resume, essais = apply_puzzle_attempt(joueur, self.SCENE, "AUCUN", essais)
        assert (resume["attempts_left"], essais) == (1, 2)

    def test_la_derniere_tentative_bascule_sur_echec_final(self, joueur):
        resume, essais = apply_puzzle_attempt(joueur, self.SCENE, "AUCUN", 2)
        assert resume["attempts_left"] == 0
        assert resume["transition_outcome"] == ENIGME_ECHEC_FINAL
        assert resume["failure_hint"] == "Le gardien lève sa masse."
        assert resolve_transition(self.SCENE, resume["transition_outcome"]) == "combat_gardien"

    def test_la_bonne_reponse_ne_consomme_pas_d_essai(self, joueur):
        resume, essais = apply_puzzle_attempt(joueur, self.SCENE, "bonne_reponse", 2)
        assert essais == 2
        assert resume["status"] == "success"
        assert resume["transition_outcome"] == "bonne_reponse"

    def test_la_persona_accompagne_chaque_tentative(self, joueur):
        resume, _ = apply_puzzle_attempt(joueur, self.SCENE, "AUCUN", 0)
        assert resume["riddle_master"] == "gardien du pont, solennel"
        assert resume["no_match_hint"] == "Le gardien attend."

    def test_sans_max_attempts_l_enigme_se_retente_a_l_infini(self, joueur):
        scene = {"triggers": [{"id": "x", "match": "x"}], "transitions": {}}
        resume, essais = apply_puzzle_attempt(joueur, scene, "AUCUN", 42)
        assert resume["attempts_left"] is None
        assert resume["transition_outcome"] is None


class TestTransitions:
    def test_une_issue_declaree_mene_a_sa_scene(self):
        assert resolve_transition({"transitions": {"victory": "suite"}}, "victory") == "suite"

    def test_la_defaite_retombe_sur_la_fin_par_defaut(self):
        assert resolve_transition({"transitions": {}}, "defeat") == END_DEFEAT

    def test_une_issue_inconnue_est_une_erreur_franche(self):
        with pytest.raises(ValueError, match="Aucune transition"):
            resolve_transition({"transitions": {}}, "victory")
