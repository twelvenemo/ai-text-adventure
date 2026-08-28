"""
Le format de contribution (scenario_md.py) : un `.md` déposé dans `scenarios/` devient
un scénario jouable sans toucher au code.

Deux garanties valent d'être tenues à chaque commit :
1. l'ALLER-RETOUR — les scénarios du jeu s'exportent au format et se relisent à
   l'identique, dans les deux langues. C'est le test de vérité du format : s'il perd
   quoi que ce soit, il n'est pas un format de contribution ;
2. les MESSAGES SITUÉS — une faute de contributeur donne un fichier, une ligne et un
   endroit. Un message qu'un non-programmeur ne peut pas localiser ne vaut rien.
"""

from pathlib import Path

import pytest

import scenario
import scenario_md as smd
import valider_scenarios as vs
from bestiaire import BESTIARY

CLES = sorted(scenario.SCENARIOS_DU_CODE)
CREATURES = sorted(BESTIARY)


def anomalies_de(texte, fichier="essai.md"):
    lecture = smd.analyser(texte, fichier)
    return lecture.anomalies or smd.valider(lecture, fichier)


def renomme(modele, cle):
    """Le modèle, réétiqueté de bout en bout : clé du scénario ET clés de créatures.
    Sans quoi le chargement refuse le fichier — une fiche de fichier ne remplace
    jamais une fiche du bestiaire livré."""
    texte = modele.replace("key: la_ruse_du_gobelin", f"key: {cle}", 1)
    for creature in ("gobelin_eclaireur", "ancien_de_la_foret"):
        texte = texte.replace(creature, f"{creature}_{cle}")
    return texte


@pytest.fixture(scope="module")
def modele():
    """Un scénario du jeu exporté au format : point de départ sain pour y injecter
    des fautes."""
    return smd.exporter("la_ruse_du_gobelin", avec_ennemis=True)


class TestAllerRetour:
    @pytest.mark.parametrize("cle", CLES)
    def test_un_scenario_survit_a_l_aller_retour(self, cle):
        ecarts = smd.aller_retour(cle)
        assert not ecarts, "\n" + "\n".join(f"  - {e}" for e in ecarts)

    @pytest.mark.parametrize("enemy_key", CREATURES)
    def test_une_fiche_de_bestiaire_survit_a_l_aller_retour(self, enemy_key):
        ecarts = smd.aller_retour_ennemi(enemy_key)
        assert not ecarts, "\n" + "\n".join(f"  - {e}" for e in ecarts)

    def test_le_modele_annote_livre_est_valide(self):
        chemin = Path(__file__).parent.parent / "scenarios" / "exemples" / "le_puits_des_murmures.md"
        lecture = smd.analyser_fichier(chemin)
        assert not lecture.anomalies, "\n" + smd.formater(lecture.anomalies)
        assert not smd.valider(lecture, chemin.name)


class TestFautesDeContributeur:
    """Chaque faute doit être SITUÉE : fichier, ligne, endroit."""

    def test_un_champ_mal_orthographie_est_signale(self, modele):
        trouve = anomalies_de(modele.replace("type: narration", "type: narration\ntransition: {}", 1))
        assert len(trouve) == 1
        assert trouve[0].ligne, "une anomalie sans numéro de ligne est inexploitable"
        assert "transition" in trouve[0].message
        assert "transitions" in trouve[0].aide, "l'aide doit proposer les champs valides"


    def test_une_scene_sans_anglais_est_refusee(self, modele):
        """L'anglais est obligatoire : sans cette garde, une contribution rendrait le
        test de complétude rouge après coup."""
        coupe = modele.split("-- en --")
        trouve = anomalies_de(coupe[0] + coupe[1].split("\n\n", 1)[1])
        assert trouve

    def test_une_cle_de_scenario_invalide_est_refusee(self, modele):
        trouve = anomalies_de(modele.replace("key: la_ruse_du_gobelin", "key: Mon Scénario !", 1))
        assert trouve
        assert any("clé" in a.message.lower() or "key" in a.message.lower() for a in trouve)




class TestFautesDeSens:
    """L'analyseur ne contrôle que la FORME. Le sens — transitions qui aboutissent,
    types de scène connus, ton déclaré — est délégué au contrôle de graphe du cœur,
    sans être réécrit : un fichier externe subit exactement les mêmes contrôles qu'un
    scénario livré, y compris ceux qui n'existaient pas quand le format a été écrit."""

    @staticmethod
    def erreurs_de_graphe(texte):
        lecture = smd.analyser(texte, "essai.md")
        assert not lecture.anomalies, "la faute n'est pas de forme : " + smd.formater(lecture.anomalies)
        rapport = vs.Rapport()
        vs.valider_scenario(lecture.cle, lecture.scenario, rapport, fichiers=False,
                            scenario_en=lecture.scenario_en)
        return [message for _, _, message in rapport.erreurs]

    def test_une_transition_morte_est_attrapee(self, modele):
        erreurs = self.erreurs_de_graphe(
            modele.replace("{continue: piste_forestiere}", "{continue: nulle_part}", 1))
        assert any("nulle_part" in e for e in erreurs)

    def test_un_type_de_scene_inconnu_est_attrape(self, modele):
        erreurs = self.erreurs_de_graphe(modele.replace("type: narration", "type: cinematique", 1))
        assert any("cinematique" in e for e in erreurs)

    def test_un_ton_inconnu_est_attrape(self, modele):
        erreurs = self.erreurs_de_graphe(modele.replace("tone: aventureux", "tone: rigolo", 1))
        assert any("rigolo" in e for e in erreurs)


class TestChargementDuDossier:
    def test_un_fichier_valide_devient_jouable(self, tmp_path, modele):
        (tmp_path / "essai.md").write_text(renomme(modele, "essai_local"), encoding="utf-8")
        charge = smd.charger_dossier(tmp_path)
        assert not charge.anomalies, "\n" + smd.formater(charge.anomalies)
        assert "essai_local" in charge.scenarios
        assert "essai_local" in charge.scenarios_en
        assert "gobelin_eclaireur_essai_local" in charge.bestiaire, "le fichier amène ses créatures"

    def test_un_fichier_fautif_est_ecarte_sans_casser_les_autres(self, tmp_path, modele):
        (tmp_path / "bon.md").write_text(renomme(modele, "bon_scenario"), encoding="utf-8")
        (tmp_path / "casse.md").write_text("# vide, sans en-tête\n", encoding="utf-8")
        charge = smd.charger_dossier(tmp_path)
        assert "bon_scenario" in charge.scenarios, "un contributeur ne casse pas le jeu des autres"
        assert charge.anomalies

    def test_deux_fichiers_ne_peuvent_pas_partager_une_cle(self, tmp_path, modele):
        texte = renomme(modele, "doublon")
        (tmp_path / "a.md").write_text(texte, encoding="utf-8")
        (tmp_path / "b.md").write_text(texte, encoding="utf-8")
        charge = smd.charger_dossier(tmp_path)
        assert len(charge.scenarios) == 1
        assert any("déjà prise" in str(a) for a in charge.anomalies)

    def test_une_creature_ecartee_ne_reste_pas_orpheline(self, tmp_path, modele):
        """Retirer un scénario doit retirer ses créatures : une fiche orpheline
        traînerait au bestiaire sans qu'aucun scénario ne l'utilise."""
        charge = smd.Chargement()
        charge.scenarios["x"] = {}
        charge.bestiaire["bete_de_x"] = {}
        charge.origine["bete_de_x"] = "x"
        charge.retirer("x")
        assert charge.bestiaire == {}

    def test_le_chargement_est_rejouable(self, tmp_path, modele):
        """Défaut réparé au lot 3 : un second appel se prenait pour le cœur du jeu et
        écartait tous les fichiers. C'est ce qui rend un éditeur web possible."""
        (tmp_path / "essai.md").write_text(renomme(modele, "essai_local"), encoding="utf-8")
        premier = smd.charger_dossier(tmp_path)
        second = smd.charger_dossier(tmp_path)
        assert set(premier.scenarios) == set(second.scenarios) == {"essai_local"}
        assert not second.anomalies

    def test_un_dossier_absent_n_est_pas_une_erreur(self, tmp_path):
        charge = smd.charger_dossier(tmp_path / "inexistant")
        assert charge.scenarios == {} and charge.anomalies == []


class TestFrontiereAvecLeCoeur:
    def test_les_scenarios_de_fichier_ne_recouvrent_pas_ceux_du_code(self):
        assert not (getattr(scenario, "SCENARIOS_EXTERNES", set()) & scenario.SCENARIOS_DU_CODE)

    def test_les_huit_scenarios_livres_viennent_du_code(self):
        assert len(scenario.SCENARIOS_DU_CODE) == 8
