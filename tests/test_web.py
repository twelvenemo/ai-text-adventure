"""
Parcours de l'interface web (app.py), sans réseau : le Maître du Jeu est un stub.

Ce que ces tests protègent en priorité, ce sont les deux règles qui ne se voient pas
en lisant le code : le tour se joue en DEUX temps (une soumission calcule et affiche,
la suivante seulement fait avancer le graphe), et la langue est FIGÉE au lancement de
la partie — sans quoi une bascule en cours de route mélange deux langues dans un
journal déjà écrit.
"""

import json

import pytest

import app as webapp
from bestiaire import make_enemy
from llm_providers import AllProvidersExhaustedError
from translations import localize_enemy


@pytest.fixture
def client(monkeypatch):
    webapp.app.config["TESTING"] = True
    with webapp.app.test_client() as client:
        yield client


@pytest.fixture
def mdj(monkeypatch, stub):
    """Remplace le fournisseur LLM du module par un stub scriptable."""
    def poser(**kwargs):
        provider = stub(**kwargs)
        monkeypatch.setattr(webapp, "provider", provider)
        return provider

    return poser


def commencer(client, cle="la_ruse_du_gobelin", lang="fr"):
    client.get(f"/?lang={lang}")
    return client.post(f"/start/{cle}")


def poser_scene(client, scene_id, enemy_key=None, lang="fr"):
    """Place la partie sur une scène précise, pour tester un type de scène sans
    rejouer tout le chemin qui y mène."""
    with client.session_transaction() as session:
        session["current_scene_id"] = scene_id
        session["last_turn"] = None
        session["messages"] = []
        session["puzzle_attempts"] = 0
        session["enemy"] = localize_enemy(make_enemy(enemy_key), lang) if enemy_key else None


def jouer(client, texte=""):
    reponse = client.post("/play", data={"action_text": texte})
    assert reponse.status_code == 200
    return json.loads(reponse.data)


class TestMenu:
    def test_le_menu_liste_les_scenarios(self, client):
        page = client.get("/")
        assert page.status_code == 200
        corps = page.data.decode()
        assert "The Goblin" in corps or "Ruse" in corps

    def test_le_menu_se_traduit(self, client):
        assert "Les Cavernes Oubliées" in client.get("/?lang=fr").data.decode()

    def test_un_scenario_inconnu_donne_404(self, client):
        assert client.post("/start/nexiste_pas").status_code == 404

    def test_le_lancement_redirige_vers_la_partie(self, client):
        reponse = commencer(client)
        assert reponse.status_code == 302
        assert "/play" in reponse.headers["Location"]

    def test_la_partie_sans_scenario_renvoie_au_menu(self, client):
        assert client.get("/play").status_code == 302


class TestDeuxTemps:
    def test_une_narration_avance_sur_continuer(self, client, mdj):
        mdj()
        commencer(client)
        charge = jouer(client)
        assert charge["form"] in ("action", "continue")
        with client.session_transaction() as session:
            assert session["current_scene_id"] == "piste_forestiere"

    def test_une_action_affiche_le_resultat_sans_avancer(self, client, mdj):
        mdj(narrative_responses=[{"narrative": "Vous relevez la piste.", "roll_outcome": "REUSSITE"}])
        commencer(client)
        jouer(client)  # intro -> piste_forestiere
        charge = jouer(client, "je lis les traces au sol")
        assert charge["form"] == "continue", "le résultat s'affiche, le graphe attend"
        assert any("piste" in entree for entree in charge["entries"])
        with client.session_transaction() as session:
            assert session["current_scene_id"] == "piste_forestiere"

    def test_la_soumission_suivante_fait_avancer(self, client, mdj):
        mdj(narrative_responses=[{"narrative": "Vous relevez la piste.", "roll_outcome": "REUSSITE"}])
        commencer(client)
        jouer(client)
        jouer(client, "je lis les traces au sol")
        jouer(client)  # "Continuer"
        with client.session_transaction() as session:
            assert session["current_scene_id"] == "confrontation"

    def test_une_action_vide_ne_consomme_pas_de_tour(self, client, mdj):
        provider = mdj()
        commencer(client)
        jouer(client)
        charge = jouer(client, "   ")
        assert charge["entries"] == []
        assert provider.appels == [], "aucun appel au modèle"


class TestCombat:
    def test_un_tour_de_combat_entame_les_deux_camps(self, client, mdj, des_pipes):
        mdj(
            classifications=[{"action_category": "ATTACK", "roll_outcome": "REUSSITE",
                              "intensity": "MOYEN", "resource_type": "MAGIE"}],
            narratives=["Votre lame trouve son flanc."],
        )
        commencer(client)
        poser_scene(client, "confrontation", "gobelin_eclaireur")
        charge = jouer(client, "je frappe le gobelin")
        with client.session_transaction() as session:
            assert session["enemy"]["hp"] < session["enemy"]["max_hp"]
            assert session["player"]["magic"] == 100 - 18, "l'action a coûté sa jauge"
        assert any("flanc" in entree for entree in charge["entries"])

    def test_le_finisher_termine_le_combat(self, client, mdj):
        mdj(
            classifications=[{"action_category": "ATTACK", "roll_outcome": "REUSSITE",
                              "intensity": "FAIBLE", "resource_type": "AUCUN",
                              "matched_finisher": "enflammer_les_gris_gris"}],
            narratives=["Les gris-gris s'embrasent."],
        )
        commencer(client)
        poser_scene(client, "confrontation", "gobelin_eclaireur")
        jouer(client, "j'approche ma torche de ses gris-gris")
        with client.session_transaction() as session:
            assert session["enemy"]["hp"] == 0
            assert session["player"]["hp"] == 100, "la mise à mort ne coûte rien"
            assert session["last_turn"]["transition_outcome"] == "victory"

    def test_la_victoire_mene_a_la_scene_suivante(self, client, mdj):
        mdj(
            classifications=[{"action_category": "ATTACK", "roll_outcome": "REUSSITE",
                              "intensity": "FAIBLE", "resource_type": "AUCUN",
                              "matched_finisher": "enflammer_les_gris_gris"}],
            narratives=["Les gris-gris s'embrasent."],
        )
        commencer(client)
        poser_scene(client, "confrontation", "gobelin_eclaireur")
        jouer(client, "j'approche ma torche")
        jouer(client)
        with client.session_transaction() as session:
            assert session["current_scene_id"] == "butin_disparu"

    def test_la_defaite_termine_la_partie(self, client, mdj, des_pipes):
        mdj(
            classifications=[{"action_category": "INVALID_ACTION", "roll_outcome": "ECHEC",
                              "intensity": "FAIBLE", "resource_type": "AUCUN"}],
            narratives=["Le coup vous cueille."],
        )
        commencer(client)
        poser_scene(client, "confrontation", "gobelin_eclaireur")
        with client.session_transaction() as session:
            joueur = session["player"]
            joueur["hp"] = 1
            session["player"] = joueur
        jouer(client, "je récite un poème")
        charge = jouer(client)
        assert "redirect" in charge
        assert client.get("/end").status_code == 200


class TestEnigme:
    def test_un_declencheur_matche_donne_son_objet(self, client, mdj):
        mdj(puzzle_matches=["bonne_reponse"], puzzle_narratives=["L'Ancien incline ses bois."])
        commencer(client)
        poser_scene(client, "epreuve_de_lancien")
        charge = jouer(client, "je dis : la trace")
        with client.session_transaction() as session:
            assert session["last_turn"]["status"] == "success"
            assert session["last_turn"]["transition_outcome"] == "bonne_reponse"
        assert any("Ancien" in entree for entree in charge["entries"])

    def test_les_essais_rates_se_comptent(self, client, mdj):
        mdj(puzzle_matches=["AUCUN"], puzzle_narratives=["L'Ancien ne bouge pas."])
        commencer(client)
        poser_scene(client, "epreuve_de_lancien")
        jouer(client, "je dis : le vent")
        with client.session_transaction() as session:
            assert session["puzzle_attempts"] == 1
            assert session["last_turn"]["attempts_left"] == 2

    def test_les_essais_epuises_menent_au_combat_evitable(self, client, mdj):
        mdj(puzzle_matches=["AUCUN"], puzzle_narratives=["L'Ancien ne bouge pas."])
        commencer(client)
        poser_scene(client, "epreuve_de_lancien")
        for _ in range(3):
            jouer(client, "je dis : n'importe quoi")
        jouer(client)
        with client.session_transaction() as session:
            assert session["current_scene_id"] == "ancien_combat"


class TestLangue:
    def test_la_langue_est_figee_au_lancement(self, client, mdj):
        """Bascule sur le menu en cours de partie : le journal déjà écrit reste dans sa
        langue."""
        mdj()
        commencer(client, lang="fr")
        client.get("/?lang=en")  # le joueur change la préférence du menu
        with client.session_transaction() as session:
            assert session["game_lang"] == "fr"
        assert "Vous" in client.get("/play").data.decode() or "vous" in client.get("/play").data.decode()

    def test_une_partie_anglaise_reste_anglaise(self, client, mdj):
        mdj()
        commencer(client, lang="en")
        page = client.get("/play").data.decode()
        assert "you" in page.lower()


class TestErreurs:
    def test_un_quota_epuise_donne_un_message_lisible(self, client, mdj, monkeypatch):
        provider = mdj()

        def epuise(*args, **kwargs):
            raise AllProvidersExhaustedError([
                {"provider": "groq", "detail": "quota/crédit épuisé"},
            ])

        monkeypatch.setattr(provider, "get_narrative_response", epuise)
        commencer(client)
        jouer(client)
        charge = jouer(client, "je lis les traces")
        assert any("crédit restant" in entree for entree in charge["entries"])
        assert charge["form"] == "action", "le joueur peut retenter son action"

    def test_une_erreur_ne_fait_pas_avancer_la_partie(self, client, mdj, monkeypatch):
        provider = mdj()
        monkeypatch.setattr(provider, "get_narrative_response",
                            lambda *a, **k: (_ for _ in ()).throw(RuntimeError("boum")))
        commencer(client)
        jouer(client)
        jouer(client, "je lis les traces")
        with client.session_transaction() as session:
            assert session["current_scene_id"] == "piste_forestiere"
            assert session["player"]["hp"] == 100

    def test_l_etat_llm_est_consultable(self, client):
        reponse = client.get("/llm-status")
        assert reponse.status_code == 200
        assert "providers" in reponse.data.decode() or reponse.is_json


class TestFinDePartie:
    def test_quitter_purge_la_partie(self, client, mdj):
        mdj()
        commencer(client)
        client.post("/quit")
        with client.session_transaction() as session:
            assert "scenario_key" not in session
