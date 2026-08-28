"""
Le moteur de combat déterministe (combat.py).

C'est ici que se joue la règle centrale du projet : le LLM classe l'action, le code
seul calcule. Ces tests figent le hasard et vérifient les nombres exacts.
"""

import pytest

from combat import resolve_action, resolve_finisher


def attaque(joueur, ennemi, intensite="MOYEN", ressource="MAGIE", jet="REUSSITE"):
    return resolve_action(joueur, ennemi, "ATTACK", intensite, ressource, jet)


class TestDegats:
    def test_la_faiblesse_multiplie_les_degats(self, joueur, troll, des_pipes):
        # 0.32 x 150 PV max = 48, x1.5 (MAGIE est sa faiblesse) = 72
        resume = attaque(joueur, troll)
        assert resume["enemy_dmg"] == 72
        assert troll["hp"] == 150 - 72

    def test_la_force_amortit_les_degats(self, joueur, troll, des_pipes):
        # meme coup, mais sur ENDURANCE : 48 x 0.65 = 31.2 -> 31
        resume = attaque(joueur, troll, ressource="ENDURANCE")
        assert resume["enemy_dmg"] == 31

    def test_un_echec_ne_fait_aucun_degat(self, joueur, troll, des_pipes):
        assert attaque(joueur, troll, jet="ECHEC")["enemy_dmg"] == 0
        assert troll["hp"] == 150

    def test_un_partiel_fait_60_pourcent(self, joueur, troll, des_pipes):
        assert attaque(joueur, troll, jet="PARTIEL")["enemy_dmg"] == round(72 * 0.6)


class TestRessources:
    def test_l_action_coute_sa_jauge(self, joueur, troll, des_pipes):
        attaque(joueur, troll, intensite="FORT", ressource="ENDURANCE")
        assert joueur["stamina"] == 100 - 35

    def test_l_intensite_se_degrade_quand_la_jauge_est_basse(self, joueur, troll, des_pipes):
        joueur["magic"] = 20  # FORT coûte 35 : hors de portée, MOYEN (18) passe
        resume = attaque(joueur, troll, intensite="FORT")
        assert resume["effective_intensity"] == "MOYEN"
        assert joueur["magic"] == 2
        assert "dégradée" in resume["resource_note"]

    def test_l_epuisement_total_rate_l_action(self, joueur, troll, des_pipes):
        joueur["magic"] = 5  # même FAIBLE (8) est hors de portée
        resume = attaque(joueur, troll, intensite="FORT")
        assert resume["enemy_dmg"] == 0
        assert joueur["magic"] == 5, "une action ratée par épuisement ne prélève rien"
        assert "épuisement" in resume["resource_note"]

    def test_aucune_ressource_ne_coute_rien(self, joueur, troll, des_pipes):
        attaque(joueur, troll, ressource="AUCUN")
        assert (joueur["stamina"], joueur["magic"]) == (100, 100)


class TestRiposte:
    def test_l_ennemi_riposte_a_chaque_tour(self, joueur, troll, des_pipes):
        # attaque REUSSIE : l'ennemi vacille, sa riposte tombe à 40 % (28 -> 11)
        resume = attaque(joueur, troll)
        assert resume["player_dmg"] == 11
        assert joueur["hp"] == 89

    def test_la_riposte_est_pleine_sans_reussite(self, joueur, troll, des_pipes):
        assert attaque(joueur, troll, jet="PARTIEL")["player_dmg"] == 28

    def test_un_coup_fatal_empeche_la_riposte(self, joueur, troll, des_pipes):
        troll["hp"] = 10
        resume = attaque(joueur, troll, intensite="FORT")
        assert resume["player_dmg"] == 0
        assert resume["next_scene_trigger"] == "victory"
        assert joueur["hp"] == 100

    def test_la_riposte_faiblit_avec_la_fatigue(self, joueur, troll, des_pipes):
        troll["stamina"] = 0
        troll["magic"] = 0  # épuisé : plancher à 40 % (28 -> 11)
        assert attaque(joueur, troll, jet="PARTIEL")["player_dmg"] == 11

    def test_la_riposte_consomme_la_jauge_de_l_ennemi(self, joueur, troll, des_pipes):
        attaque(joueur, troll, jet="PARTIEL")
        assert troll["stamina"] == 80 - 12


class TestDefense:
    def test_une_defense_reussie_ne_coute_rien_et_arme_la_mitigation(self, joueur, troll, des_pipes):
        resume = resolve_action(joueur, troll, "DEFEND", "MOYEN", "ENDURANCE", "REUSSITE")
        assert resume["player_dmg"] == 0
        assert joueur["defended"] is True

    def test_la_mitigation_s_applique_au_tour_suivant(self, joueur, troll, des_pipes):
        resolve_action(joueur, troll, "DEFEND", "MOYEN", "ENDURANCE", "REUSSITE")
        resume = attaque(joueur, troll, jet="PARTIEL")
        assert resume["player_dmg"] == 14, "28 encaissés de moitié"
        assert joueur["defended"] is False, "la mitigation ne dure qu'un tour"

    def test_une_defense_ratee_encaisse(self, joueur, troll, des_pipes):
        resume = resolve_action(joueur, troll, "DEFEND", "MOYEN", "ENDURANCE", "ECHEC")
        assert resume["player_dmg"] == 28
        assert joueur["defended"] is False


class TestPotionEtActionsNonOffensives:
    def test_boire_restaure_mais_laisse_une_ouverture(self, joueur, troll, des_pipes):
        joueur["stamina"] = 40
        joueur["hp"] = 100
        resume = resolve_action(joueur, troll, "USE_POTION", "MOYEN", "ENDURANCE", "REUSSITE")
        assert joueur["stamina"] == 85
        assert resume["player_dmg"] == 28, "l'ennemi frappe pendant qu'on boit"

    def test_une_potion_ratee_est_gaspillee(self, joueur, troll, des_pipes):
        joueur["stamina"] = 40
        resolve_action(joueur, troll, "USE_POTION", "MOYEN", "ENDURANCE", "ECHEC")
        assert joueur["stamina"] == 40

    def test_la_restauration_plafonne_a_la_jauge_max(self, joueur, troll, des_pipes):
        joueur["stamina"] = 90
        resolve_action(joueur, troll, "USE_POTION", "MOYEN", "ENDURANCE", "REUSSITE")
        assert joueur["stamina"] == 100

    def test_une_action_absurde_offre_un_tour_a_l_ennemi(self, joueur, troll, des_pipes):
        resume = resolve_action(joueur, troll, "INVALID_ACTION", "MOYEN", "AUCUN", "ECHEC")
        assert resume["enemy_dmg"] == 0
        assert resume["player_dmg"] == 28
        assert (joueur["stamina"], joueur["magic"]) == (100, 100)


class TestIssues:
    def test_la_fuite_reussie_termine_la_scene(self, joueur, troll, des_pipes):
        resume = resolve_action(joueur, troll, "FLEE", "MOYEN", "ENDURANCE", "REUSSITE")
        assert resume["next_scene_trigger"] == "flee"
        assert resume["player_dmg"] == 0

    def test_le_joueur_peut_mourir_en_frappant(self, joueur, troll, des_pipes):
        joueur["hp"] = 5
        resume = attaque(joueur, troll, jet="PARTIEL")
        assert resume["enemy_dmg"] > 0, "son coup porte quand même"
        assert joueur["hp"] == 0
        assert resume["next_scene_trigger"] == "defeat"

    def test_abattre_l_ennemi_met_toujours_le_joueur_a_l_abri(self, joueur, troll, des_pipes):
        """Garantie structurelle : le coup qui tue supprime la riposte, donc le tour
        de la victoire ne peut jamais être aussi celui de la mort."""
        joueur["hp"] = 1
        troll["hp"] = 1
        resume = attaque(joueur, troll, jet="PARTIEL")
        assert resume["next_scene_trigger"] == "victory"
        assert joueur["hp"] == 1

    def test_les_jauges_ne_passent_jamais_sous_zero(self, joueur, troll, des_pipes):
        joueur["hp"] = 3
        resolve_action(joueur, troll, "INVALID_ACTION", "MOYEN", "AUCUN", "ECHEC")
        assert joueur["hp"] == 0


class TestFinisher:
    """La mise à mort cachée est DÉTERMINISTE : aucun jet, aucun coût, aucune riposte.
    La connaissance de la faille est la récompense — un dé qui pourrait la rater
    saboterait la progression par la connaissance."""

    def test_le_finisher_abat_l_ennemi_sans_riposte(self, joueur, troll):
        resume = resolve_finisher(joueur, troll)
        assert troll["hp"] == 0
        assert resume["enemy_dmg"] == 150
        assert resume["player_dmg"] == 0
        assert resume["next_scene_trigger"] == "victory"
        assert joueur["hp"] == 100

    def test_le_finisher_transmet_son_recit_a_la_narration(self, joueur, troll):
        resume = resolve_finisher(joueur, troll)
        assert resume["finisher_hint"] == troll["finisher"]["victory_hint"]

    def test_le_finisher_marche_a_pleine_vie(self, joueur, troll):
        assert troll["hp"] == troll["max_hp"]
        assert resolve_finisher(joueur, troll)["next_scene_trigger"] == "victory"
