"""
Interface web statique (Flask) : un menu pour choisir le scenario, puis un affichage
scene par scene (image + narration + formulaire d'action).

Reutilise integralement le moteur de jeu existant (main.py / combat.py / bestiaire.py /
scenario.py) sans dupliquer la logique de resolution. L'etat de la partie en cours vit
dans la session Flask (cookie signe) : "scenario_key", "current_scene_id", "player",
"enemy", "messages" (historique de conversation LLM pour la scene de combat en cours),
"last_turn" (dernier resultat a afficher sur la scene courante).

Le premier chargement d'une scene (GET /play) rend la page complete. Chaque soumission
d'action ensuite (POST /play) est faite en AJAX par le JS de scene.html : la reponse est
du JSON, soit {"redirect": url} (fin de partie), soit {"html": "..."} — un fragment
(_scene_body.html) que le JS injecte a la place du contenu courant, sans recharger la
page ni declencher le curseur de chargement du navigateur.
"""

import os

from dotenv import load_dotenv
from flask import Flask, abort, jsonify, redirect, render_template, request, session, url_for

from combat import resolve_action
from llm_providers import get_provider, is_quota_error
from main import (
    apply_narrative_outcome,
    apply_puzzle_attempt,
    apply_rest,
    build_combat_turn,
    build_narrative_turn,
    build_puzzle_narrative_turn,
    build_puzzle_turn,
    new_player,
    pick_enemy,
    resolve_transition,
)
from scenario import END_DEFEAT, END_FLEE, END_VICTORY, ITEMS, SCENARIOS, scene_image_path

load_dotenv()

app = Flask(__name__)
app.secret_key = os.getenv("FLASK_SECRET_KEY") or "dev-cle-non-secrete-a-changer-en-production"

provider = get_provider()

END_MESSAGES = {
    END_VICTORY: ("victoire", "Vous avez triomphe ! VICTOIRE FINALE."),
    END_DEFEAT: ("defaite", "GAME OVER."),
    END_FLEE: ("fuite", "Vous quittez les lieux, la quete reste inachevee."),
}


def friendly_error_message(exc: Exception) -> str:
    """Traduit une erreur d'appel LLM en message clair pour le joueur, plutot que le
    JSON brut renvoye par les SDK. Si LLM_FALLBACK_PROVIDER est configure, ce message
    n'apparait que si le provider de repli a LUI AUSSI echoue par quota (sinon le
    repli est transparent, voir llm_providers.FallbackProvider)."""
    if is_quota_error(exc):
        return (
            "Le(s) fournisseur(s) LLM configure(s) ont atteint leur limite de requetes "
            "(quota par minute ou par jour). Attends quelques instants avant de "
            "reessayer, ou renseigne LLM_FALLBACK_PROVIDER dans .env pour basculer "
            "automatiquement sur un autre fournisseur en cas de quota epuise."
        )
    return f"Erreur inattendue : {exc}"


def static_url_if_exists(rel: str):
    """URL d'un fichier statique, ou None s'il n'existe pas sur le disque — les
    nouvelles scenes (et les nouveaux ennemis) n'ont plus vocation a etre tous
    illustres (direction "peu d'images" : la narration porte la scene, le template
    n'affiche alors pas d'<img>)."""
    if not os.path.exists(os.path.join(app.static_folder, rel)):
        return None
    return url_for("static", filename=rel)


def image_url(scenario_key: str, scene_id: str, scene: dict):
    return static_url_if_exists("images/" + scene_image_path(scenario_key, scene_id, scene))


def current_scenario_and_scene():
    """Renvoie (scenario_key, scenario, scene_id, scene) pour la partie en cours, ou
    (None, None, None, None) si aucune partie n'est en cours dans la session."""
    scenario_key = session.get("scenario_key")
    if scenario_key is None or scenario_key not in SCENARIOS:
        return None, None, None, None
    scenario = SCENARIOS[scenario_key]
    scene_id = session["current_scene_id"]
    return scenario_key, scenario, scene_id, scenario["scenes"][scene_id]


def scene_context() -> dict:
    """Rassemble les variables de rendu pour la scene COURANTE (relit la session a
    l'appel, donc reflete tout changement fait juste avant par enter_scene/mutation)."""
    scenario_key, scenario, scene_id, scene = current_scenario_and_scene()
    player = session["player"]
    enemy = session.get("enemy")
    intro_text = scene.get("intro_override") or (enemy["intro"] if enemy else None)
    last_turn = session.get("last_turn")

    # Image par defaut de la scene courante ; remplacee par l'image de mort appropriee
    # des que le tour de combat revele une issue terminale (avant la transition de scene).
    img = image_url(scenario_key, scene_id, scene)
    if last_turn and last_turn.get("kind") == "combat":
        trigger = last_turn.get("transition_outcome")
        death_img = None
        if trigger == "victory" and enemy:
            death_img = static_url_if_exists(f"images/enemies/{enemy['key']}_mort.png")
        elif trigger == "defeat":
            death_img = static_url_if_exists("images/hero_mort.png")
        if death_img:
            img = death_img

    return {
        "scenario_key": scenario_key,
        "scene_id": scene_id,
        "scene": scene,
        "image": img,
        "player": player,
        "enemy": enemy,
        "intro_text": intro_text,
        "last_turn": last_turn,
        "inventory_names": [ITEMS.get(item_id, item_id) for item_id in player.get("inventory", [])],
    }


def render_scene_fragment():
    """JSON {"html": ...} avec le fragment de scene courant, pour une reponse AJAX."""
    return jsonify(html=render_template("_scene_body.html", **scene_context()))


def enter_scene(scene_id: str, scene: dict) -> None:
    """Applique les effets automatiques d'entree dans une scene (restauration de repos,
    instanciation de l'ennemi) et reinitialise l'etat propre a la scene precedente."""
    session["current_scene_id"] = scene_id
    session["enemy"] = None
    session["messages"] = []
    session["last_turn"] = None
    session["puzzle_attempts"] = 0

    if scene["type"] == "rest":
        player = session["player"]
        gains = apply_rest(player, scene)
        session["player"] = player
        session["last_turn"] = {"kind": "rest", **gains}
    elif scene["type"] == "combat":
        session["enemy"] = pick_enemy(scene)


@app.route("/")
def menu():
    entries = []
    for key, scenario in SCENARIOS.items():
        start_id = scenario["start"]
        start_scene = scenario["scenes"][start_id]
        entries.append(
            {
                "key": key,
                "title": key.replace("_", " ").title(),
                "text": start_scene.get("text", ""),
                "image": image_url(key, start_id, start_scene),
            }
        )
    return render_template("menu.html", entries=entries)


@app.route("/start/<scenario_key>", methods=["POST"])
def start(scenario_key: str):
    if scenario_key not in SCENARIOS:
        abort(404)
    scenario = SCENARIOS[scenario_key]
    start_id = scenario["start"]
    session.clear()
    session["scenario_key"] = scenario_key
    session["player"] = new_player()
    enter_scene(start_id, scenario["scenes"][start_id])
    return redirect(url_for("play"))


@app.route("/play", methods=["GET"])
def play():
    scenario_key, *_ = current_scenario_and_scene()
    if scenario_key is None:
        return redirect(url_for("menu"))
    return render_template("scene.html", **scene_context())


@app.route("/play", methods=["POST"])
def play_post():
    """Chaque scene narrative/combat se joue en deux temps : une soumission calcule le
    resultat et le renvoie en JSON pour affichage sur la meme scene, sans avancer ;
    c'est la soumission SUIVANTE (le bouton "Continuer", une fois le resultat visible)
    qui declenche reellement la transition. Ca garantit que le joueur voit toujours le
    resultat d'un tour — y compris le coup final d'un combat — avant de passer a la
    scene suivante. narration/rest n'ont qu'une seule soumission possible ("Continuer")."""
    scenario_key, scenario, scene_id, scene = current_scenario_and_scene()
    if scenario_key is None:
        return jsonify(redirect=url_for("menu"))

    player = session["player"]
    action_text = request.form.get("action_text", "").strip()
    scene_type = scene["type"]
    pending = session.get("last_turn")

    if scene_type in ("narration", "rest"):
        outcome = "continue"

    elif scene_type == "narrative":
        if pending and pending.get("kind") == "narrative":
            outcome = pending["transition_outcome"]
        else:
            messages = [{"role": "user", "content": build_narrative_turn(player, scene["text"], action_text)}]
            try:
                result = provider.get_narrative_response(messages, resolution=scene.get("resolution", "chance"))
            except Exception as exc:
                session["last_turn"] = {"kind": "error", "message": friendly_error_message(exc)}
                return render_scene_fragment()

            outcome_raw = result["roll_outcome"]
            summary = apply_narrative_outcome(player, scene, outcome_raw)
            session["player"] = player
            session["last_turn"] = {
                "kind": "narrative",
                "narrative": result["narrative"],
                "roll_outcome": outcome_raw,
                "reward_applied": summary["reward_applied"],
                "penalty_applied": summary["penalty_applied"],
                "transition_outcome": "defeat" if player["hp"] <= 0 else outcome_raw,
            }
            return render_scene_fragment()

    elif scene_type == "enigme":
        if pending and pending.get("kind") == "enigme" and pending.get("transition_outcome"):
            outcome = pending["transition_outcome"]
        else:
            trigger_ids = [t["id"] for t in scene["triggers"]]
            messages = [{"role": "user", "content": build_puzzle_turn(scene, action_text)}]
            attempts = session.get("puzzle_attempts", 0)
            summary = None
            try:
                matched = provider.get_puzzle_classification(messages, trigger_ids)["matched_trigger"]
                summary, attempts = apply_puzzle_attempt(player, scene, matched, attempts)
                narrative_messages = [
                    {"role": "user", "content": build_puzzle_narrative_turn(scene, action_text, summary)}
                ]
                narrative = provider.get_puzzle_narrative(narrative_messages)["narrative"]
            except Exception as exc:
                # apply_puzzle_attempt a pu ajouter un objet avant que la narration
                # echoue : on le retire pour que la tentative rejouee reparte d'un etat
                # propre (le compteur d'essais, lui, n'est pas sauve dans ce cas).
                if summary and summary["item_gained"]:
                    player["inventory"].remove(summary["item_gained"])
                session["last_turn"] = {"kind": "error", "message": friendly_error_message(exc)}
                return render_scene_fragment()

            session["player"] = player
            session["puzzle_attempts"] = attempts
            session["last_turn"] = {
                "kind": "enigme",
                "narrative": narrative,
                "status": summary["status"],
                "item_gained_name": ITEMS.get(summary["item_gained"]) if summary["item_gained"] else None,
                "attempts_left": summary["attempts_left"],
                "transition_outcome": summary["transition_outcome"],
            }
            return render_scene_fragment()

    elif scene_type == "combat":
        if pending and pending.get("kind") == "combat" and pending.get("transition_outcome"):
            outcome = pending["transition_outcome"]
        else:
            enemy = session["enemy"]
            messages = session["messages"]
            messages.append({"role": "user", "content": build_combat_turn(player, enemy, action_text)})
            try:
                classification = provider.get_action_classification(messages)
                resolution = resolve_action(
                    player, enemy,
                    classification["action_category"], classification["intensity"],
                    classification["resource_type"], classification["roll_outcome"],
                )
                narrative_result = provider.get_action_narrative(messages, classification, resolution, enemy, player)
            except Exception as exc:
                session["last_turn"] = {"kind": "error", "message": friendly_error_message(exc)}
                return render_scene_fragment()

            result = {**classification, "narrative": narrative_result["narrative"]}
            messages.append({"role": "assistant", "content": result["narrative"]})
            session["messages"] = messages
            session["player"] = player
            session["enemy"] = enemy

            trigger = resolution["next_scene_trigger"]
            session["last_turn"] = {
                "kind": "combat",
                "result": result,
                "resolution": resolution,
                "transition_outcome": trigger if trigger != "none" else None,
            }
            return render_scene_fragment()

    else:
        abort(500)

    next_id = resolve_transition(scene, outcome)

    if next_id in END_MESSAGES:
        kind, message = END_MESSAGES[next_id]
        session["end"] = {"kind": kind, "message": message}
        return jsonify(redirect=url_for("end"))

    enter_scene(next_id, scenario["scenes"][next_id])
    return render_scene_fragment()


@app.route("/end", methods=["GET"])
def end():
    end_info = session.get("end")
    if end_info is None:
        return redirect(url_for("menu"))
    return render_template("end.html", end_info=end_info)


@app.route("/quit", methods=["POST"])
def quit_game():
    session.clear()
    return redirect(url_for("menu"))


if __name__ == "__main__":
    # host="0.0.0.0" : indispensable en conteneur Docker (127.0.0.1 par defaut
    # n'accepterait que les connexions internes au conteneur, invisibles depuis
    # l'exterieur malgre le mapping de port dans docker-compose.yml).
    app.run(host="0.0.0.0", port=5000, debug=True)
