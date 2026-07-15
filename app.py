"""
Interface web (Flask) : un menu pour choisir le scenario, puis un ecran de jeu en
"table de jeu" — un JOURNAL DE PARTIE ou toute la narration s'accumule comme un livre
qui s'ecrit (les scenes passees restent lisibles en defilant, estompees), la narration
en cours est mise en valeur (encadre + fondu), et une fiche permanente (jauges,
inventaire, ennemi) occupe la colonne laterale.

Reutilise integralement le moteur de jeu existant (main.py / combat.py / bestiaire.py /
scenario.py) sans dupliquer la logique de resolution. L'etat de la partie en cours vit
dans la session Flask (cookie signe) : "scenario_key", "current_scene_id", "player",
"enemy", "messages", "last_turn", "puzzle_attempts", "game_id".

Le journal, lui, vit COTE CLIENT (DOM + sessionStorage, cle par game_id) : le cookie de
session est limite a ~4 Ko, y stocker l'historique complet le ferait deborder. Chaque
POST /play repond en JSON :
- {"entries": [fragments HTML a AJOUTER au journal], "panel": fragment HTML de la fiche
  laterale, "form": "action" | "continue"} — le JS de scene.html ajoute les entrees au
  journal (il ne remplace plus l'ecran), met a jour la fiche, regle le formulaire, et
  sauvegarde le journal dans sessionStorage pour survivre a un rafraichissement ;
- ou {"redirect": url} en fin de partie (le JS purge alors le journal sauvegarde).

Direction "peu d'images" : seules subsistent l'image epique d'ouverture du scenario
(premiere entree du journal) et les images de fin de combat (ennemi vaincu / heros
vaincu), inserees comme des illustrations dans le livre. Tout le reste est du texte.
"""

import os
import uuid

from dotenv import load_dotenv
from flask import Flask, abort, jsonify, redirect, render_template, request, session, url_for

from combat import resolve_action, resolve_finisher
from llm_providers import AllProvidersExhaustedError, get_provider, is_quota_error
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
    JSON brut renvoye par les SDK. Le repli entre fournisseurs est transparent
    (llm_providers.FallbackProvider) : une erreur n'arrive ici que si TOUS les
    fournisseurs de la chaine ont echoue par quota (AllProvidersExhaustedError,
    message deja redige pour le joueur) ou sur une vraie erreur inattendue."""
    if isinstance(exc, AllProvidersExhaustedError):
        return str(exc)
    if is_quota_error(exc):
        return (
            "Le fournisseur LLM a atteint sa limite de requetes (quota par minute ou "
            "par jour). Attends quelques instants avant de reessayer, ou renseigne "
            "LLM_FALLBACK_PROVIDERS dans .env pour basculer automatiquement sur "
            "d'autres fournisseurs en cas de quota epuise."
        )
    return f"Erreur inattendue : {exc}"


def llm_notice_entries() -> list:
    """Annonces du FallbackProvider (bascule de fournisseur, quota epuise) accumulees
    pendant les appels LLM du tour, restituees comme entrees de journal discretes."""
    pop_notices = getattr(provider, "pop_notices", None)
    if not pop_notices:
        return []
    return [{"type": "notice", "text": text} for text in pop_notices()]


def static_url_if_exists(rel: str):
    """URL d'un fichier statique, ou None s'il n'existe pas sur le disque — les
    nouvelles scenes (et les nouveaux ennemis) n'ont plus vocation a etre tous
    illustres (direction "peu d'images")."""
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


# ─── Journal de partie : construction des entrees ─────────────────────────────

def render_entry(e: dict) -> str:
    return render_template("_entry.html", e=e)


def render_entries(entries: list) -> list:
    return [render_entry(e) for e in entries]


def scene_opening_entries(scenario_key: str, scenario: dict, scene_id: str, scene: dict) -> list:
    """Entrees de journal a l'entree d'une scene : texte d'ouverture, precede de
    l'image epique du scenario s'il s'agit de sa scene de depart, suivi des gains de
    repos le cas echeant. Le separateur entre scenes est ajoute par l'appelant."""
    entries = []
    if scene_id == scenario["start"]:
        src = image_url(scenario_key, scene_id, scene)
        if src:
            entries.append({"type": "image", "src": src, "alt": scenario_key})

    if scene["type"] == "combat":
        enemy = session.get("enemy")
        text = scene.get("intro_override") or (enemy["intro"] if enemy else "")
    else:
        text = scene["text"]
    entries.append({"type": "scene", "text": text})

    if scene["type"] == "rest":
        last_turn = session.get("last_turn") or {}
        if last_turn.get("kind") == "rest":
            entries.append({
                "type": "result", "css": "reward",
                "text": f"+{last_turn['stamina_gain']} endurance, +{last_turn['magic_gain']} magie",
            })
    return entries


def last_turn_entries(last_turn: dict, enemy: dict) -> list:
    """Entrees de journal correspondant au resultat d'un tour deja resolu (stocke dans
    la session). Utilise a la fois au moment du POST (nouvelles entrees a ajouter) et
    au rechargement de la page (re-amorcage du journal si sessionStorage est vide)."""
    entries = []
    kind = last_turn.get("kind")

    if kind == "narrative":
        entries.append({"type": "narration", "text": last_turn["narrative"]})
        entries.append({"type": "result", "text": f"Resultat : {last_turn['roll_outcome']}"})
        if last_turn.get("reward_applied"):
            pool_key, amount = last_turn["reward_applied"]
            entries.append({"type": "result", "css": "reward", "text": f"+{amount} {pool_key}"})
        if last_turn.get("penalty_applied"):
            entries.append({"type": "result", "css": "penalty", "text": f"-{last_turn['penalty_applied']} PV"})

    elif kind == "enigme":
        entries.append({"type": "narration", "text": last_turn["narrative"]})
        if last_turn.get("item_gained_name"):
            entries.append({"type": "result", "css": "reward", "text": f"+ Objet : {last_turn['item_gained_name']}"})
        if last_turn.get("attempts_left") is not None and not last_turn.get("transition_outcome"):
            entries.append({"type": "result", "css": "penalty", "text": f"Essais restants : {last_turn['attempts_left']}"})

    elif kind == "combat":
        result = last_turn["result"]
        resolution = last_turn["resolution"]
        entries.append({"type": "narration", "text": result["narrative"]})
        if resolution.get("finisher_hint"):
            entries.append({"type": "result", "css": "reward", "text": "Mise a mort ! Vous avez perce la faille de la creature."})
        else:
            entries.append({
                "type": "result",
                "text": (
                    f"{result['action_category']} (intensite {resolution['effective_intensity']}, "
                    f"ressource {result['resource_type']}) — jet : {result['roll_outcome']} — "
                    f"degats infliges {resolution['enemy_dmg']} / subis {resolution['player_dmg']}"
                ),
            })
        if resolution.get("resource_note"):
            entries.append({"type": "result", "text": resolution["resource_note"]})

        # Illustration de fin de combat (si elle existe) : une ponctuation dramatique
        # inseree dans le livre, pas une image de scene.
        trigger = last_turn.get("transition_outcome")
        death_img = None
        if trigger == "victory" and enemy:
            death_img = static_url_if_exists(f"images/enemies/{enemy['key']}_mort.png")
        elif trigger == "defeat":
            death_img = static_url_if_exists("images/hero_mort.png")
        if death_img:
            entries.append({"type": "image", "src": death_img, "alt": "issue du combat"})

    return entries


def current_form_mode(scene: dict, last_turn: dict) -> str:
    """"continue" quand la seule soumission possible est le bouton Continuer (scene
    sans action, ou resultat de tour en attente de transition), "action" sinon."""
    if scene["type"] in ("narration", "rest"):
        return "continue"
    pending = last_turn or {}
    if pending.get("kind") == "narrative":
        return "continue"
    if pending.get("kind") in ("combat", "enigme") and pending.get("transition_outcome"):
        return "continue"
    return "action"


def render_sidebar() -> str:
    """Fragment HTML de la fiche laterale (titre, jauges, inventaire, ennemi)."""
    scenario_key, _, _, _ = current_scenario_and_scene()
    player = session["player"]
    return render_template(
        "_sidebar.html",
        scenario_key=scenario_key,
        player=player,
        enemy=session.get("enemy"),
        inventory_names=[ITEMS.get(item_id, item_id) for item_id in player.get("inventory", [])],
    )


def error_response(exc: Exception):
    """Reponse JSON pour une erreur d'appel LLM : une entree de journal (precedee des
    annonces de bascule eventuelles), l'etat du jeu n'est pas modifie, le joueur peut
    simplement retenter son action."""
    entries = llm_notice_entries()
    entries.append({"type": "error", "text": friendly_error_message(exc) + " (reessaie ton action)"})
    return jsonify(entries=render_entries(entries), panel=render_sidebar(), form="action")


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
    # Identifiant de partie : cle du journal sauvegarde cote client (sessionStorage),
    # pour qu'une nouvelle partie ne reaffiche jamais le journal de la precedente.
    session["game_id"] = uuid.uuid4().hex[:12]
    enter_scene(start_id, scenario["scenes"][start_id])
    return redirect(url_for("play"))


@app.route("/play", methods=["GET"])
def play():
    """Rendu complet de la page — au premier chargement ou a un rafraichissement. Le
    journal est amorce avec la scene courante (+ le dernier resultat en attente) ; si
    le client a un journal plus complet en sessionStorage, son JS le restaure."""
    scenario_key, scenario, scene_id, scene = current_scenario_and_scene()
    if scenario_key is None:
        return redirect(url_for("menu"))

    entries = scene_opening_entries(scenario_key, scenario, scene_id, scene)
    last_turn = session.get("last_turn") or {}
    if last_turn.get("kind") in ("narrative", "combat", "enigme"):
        entries += last_turn_entries(last_turn, session.get("enemy"))

    player = session["player"]
    return render_template(
        "scene.html",
        scenario_key=scenario_key,
        game_id=session.get("game_id", "legacy"),
        journal_seed="".join(render_entries(entries)),
        form_mode=current_form_mode(scene, session.get("last_turn")),
        player=player,
        enemy=session.get("enemy"),
        inventory_names=[ITEMS.get(item_id, item_id) for item_id in player.get("inventory", [])],
    )


@app.route("/play", methods=["POST"])
def play_post():
    """Chaque scene a action (narrative/enigme/combat) se joue en deux temps : une
    soumission calcule le resultat et l'AJOUTE au journal sans avancer ; c'est la
    soumission suivante (bouton "Continuer" une fois le resultat lu, quand le tour est
    terminal) qui declenche la transition et ajoute l'ouverture de la scene suivante.
    narration/rest n'ont que le "Continuer". Reponse : JSON (voir le docstring de
    module)."""
    scenario_key, scenario, scene_id, scene = current_scenario_and_scene()
    if scenario_key is None:
        return jsonify(redirect=url_for("menu"))

    player = session["player"]
    action_text = request.form.get("action_text", "").strip()
    pending = session.get("last_turn")

    # ── Soumission "Continuer" : transition vers la scene suivante ──────────
    if current_form_mode(scene, pending) == "continue":
        if scene["type"] in ("narration", "rest"):
            outcome = "continue"
        else:
            outcome = pending["transition_outcome"]

        next_id = resolve_transition(scene, outcome)
        if next_id in END_MESSAGES:
            kind, message = END_MESSAGES[next_id]
            session["end"] = {"kind": kind, "message": message}
            return jsonify(redirect=url_for("end"))

        next_scene = scenario["scenes"][next_id]
        enter_scene(next_id, next_scene)
        entries = [{"type": "divider"}] + scene_opening_entries(scenario_key, scenario, next_id, next_scene)
        return jsonify(
            entries=render_entries(entries),
            panel=render_sidebar(),
            form=current_form_mode(next_scene, session.get("last_turn")),
        )

    # ── Soumission d'une action de jeu ──────────────────────────────────────
    if not action_text:
        return jsonify(entries=[], panel=render_sidebar(), form="action")

    entries = [{"type": "action", "text": action_text}]
    scene_type = scene["type"]

    if scene_type == "narrative":
        messages = [{"role": "user", "content": build_narrative_turn(player, scene["text"], action_text)}]
        try:
            result = provider.get_narrative_response(messages, resolution=scene.get("resolution", "chance"))
        except Exception as exc:
            return error_response(exc)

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

    elif scene_type == "enigme":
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
            # apply_puzzle_attempt a pu ajouter un objet avant que la narration echoue :
            # on le retire pour que la tentative rejouee reparte d'un etat propre (le
            # compteur d'essais, lui, n'est pas sauve dans ce cas).
            if summary and summary["item_gained"]:
                player["inventory"].remove(summary["item_gained"])
            return error_response(exc)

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

    elif scene_type == "combat":
        enemy = session["enemy"]
        messages = session["messages"]
        messages.append({"role": "user", "content": build_combat_turn(player, enemy, action_text)})
        finisher = enemy.get("finisher")
        try:
            classification = provider.get_action_classification(messages, finisher=finisher)
            if finisher and classification.get("matched_finisher") == finisher["id"]:
                resolution = resolve_finisher(player, enemy)
            else:
                resolution = resolve_action(
                    player, enemy,
                    classification["action_category"], classification["intensity"],
                    classification["resource_type"], classification["roll_outcome"],
                )
            narrative_result = provider.get_action_narrative(messages, classification, resolution, enemy, player)
        except Exception as exc:
            messages.pop()
            return error_response(exc)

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

    else:
        abort(500)

    entries += llm_notice_entries() + last_turn_entries(session["last_turn"], session.get("enemy"))
    return jsonify(
        entries=render_entries(entries),
        panel=render_sidebar(),
        form=current_form_mode(scene, session["last_turn"]),
    )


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


@app.route("/llm-status", methods=["GET"])
def llm_status():
    """Etat de credit des fournisseurs LLM de la chaine de repli. Par defaut : l'etat
    connu (gratuit, base sur les erreurs deja rencontrees). Avec ?probe=1 : chaque
    fournisseur est activement interroge par un appel minimal d'un token (aucun
    fournisseur n'expose de solde consultable par API — c'est la seule verification
    fiable), ce qui consomme une requete minuscule par fournisseur."""
    method_name = "probe" if request.args.get("probe") else "status"
    status_fn = getattr(provider, method_name, None)
    if status_fn is None:
        return jsonify(providers=[])
    return jsonify(providers=status_fn())


if __name__ == "__main__":
    # host="0.0.0.0" : indispensable en conteneur Docker (127.0.0.1 par defaut
    # n'accepterait que les connexions internes au conteneur, invisibles depuis
    # l'exterieur malgre le mapping de port dans docker-compose.yml).
    app.run(host="0.0.0.0", port=5000, debug=True)
