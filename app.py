"""
Interface web (Flask) : un menu pour choisir le scenario, puis un écran de jeu en
"table de jeu" — un JOURNAL DE PARTIE où toute la narration s'accumule comme un livre
qui s'écrit (les scènes passées restent lisibles en défilant, estompées), la narration
en cours est mise en valeur (encadre + fondu), et une fiche permanente (jauges,
inventaire, ennemi) occupe la colonne latérale.

Réutilise intégralement le moteur de jeu existant (main.py / combat.py / bestiaire.py /
scenario.py) sans dupliquer la logique de résolution. L'état de la partie en cours vit
dans la session Flask (cookie signé) : "scenario_key", "current_scene_id", "player",
"enemy", "messages", "last_turn", "puzzle_attempts", "game_id".

Le journal, lui, vit CÔTÉ CLIENT (DOM + sessionStorage, clé par game_id) : le cookie de
session est limite à ~4 Ko, y stocker l'historique complet le ferait déborder. Chaque
POST /play répond en JSON :
- {"entries": [fragments HTML à AJOUTER au journal], "panel": fragment HTML de la fiche
  latérale, "form": "action" | "continue"} — le JS de scène.html ajoute les entrées au
  journal (il ne remplace plus l'écran), met à jour la fiche, règle le formulaire, et
  sauvegarde le journal dans sessionStorage pour survivre à un rafraichissement ;
- ou {"redirect": url} en fin de partie (le JS purge alors le journal sauvegardé).

Direction images (2026-07-27) : la seule image du jeu est la vignette épique HD de
chaque scénario sur la page de choix (menu). En partie, tout est du texte — plus
d'image d'ouverture dans le journal ni d'images de fin de combat.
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
    build_puzzle_turn,
    get_safe_puzzle_narrative,
    new_player,
    pick_enemy,
    resolve_transition,
)
from scenario import (
    END_DEFEAT,
    END_FLEE,
    END_VICTORY,
    SCENARIOS,
    intro_image_path,
    scenario_tone,
    tone_directive,
)
from translations import (
    DEFAULT_LANG,
    INTENSITY_DISPLAY,
    RESOURCE_DISPLAY,
    ROLL_DISPLAY,
    SUPPORTED_LANGS,
    UI,
    item_name,
    localize_enemy,
    localized_scene,
    scenario_title,
    t,
    tone_label,
    translate_resource_note,
)

load_dotenv()

app = Flask(__name__)
app.secret_key = os.getenv("FLASK_SECRET_KEY") or "dev-cle-non-secrete-a-changer-en-production"

provider = get_provider()

# Clé de fin -> (classe CSS de la page de fin, clé de traduction du message).
END_MESSAGES = {
    END_VICTORY: ("victoire", "end_victory"),
    END_DEFEAT: ("defaite", "end_defeat"),
    END_FLEE: ("fuite", "end_flee"),
}


def menu_lang() -> str:
    """Langue PRÉFÉRÉE du joueur (choisie sur le menu, mémorisée en session) — sert
    à afficher le menu et à lancer la partie suivante. Défaut : l'anglais."""
    lang = session.get("lang")
    return lang if lang in SUPPORTED_LANGS else DEFAULT_LANG


def current_lang() -> str:
    """Langue de la partie EN COURS : figée au lancement (`session["game_lang"]`,
    posée par POST /start) pour qu'une bascule ultérieure sur le menu ne mélange pas
    deux langues dans un journal déjà écrit. Hors partie, c'est la préférence du
    menu qui s'applique."""
    lang = session.get("game_lang")
    return lang if lang in SUPPORTED_LANGS else menu_lang()


def current_tone() -> str | None:
    """Ton de narration de la partie en cours — propriété FIXE du scénario joué
    (`scenario.TONES`, §1.14ter) : contrairement à la langue, le joueur ne le choisit pas,
    il n'y a donc rien à figer en session. Hors partie, pas de ton."""
    key = session.get("scenario_key")
    return scenario_tone(key) if key in SCENARIOS else None


def current_tone_directive() -> str:
    """Consigne de registre à passer aux appels de narration (chaîne vide hors partie).
    C'est le provider qui la place dans le prompt système (llm_providers._with_tone)."""
    tone = current_tone()
    return tone_directive(tone) if tone else ""


def friendly_error_message(exc: Exception) -> str:
    """Traduit une erreur d'appel LLM en message clair pour le joueur, plutôt que le
    JSON brut renvoyé par les SDK. Le repli entre fournisseurs est transparent
    (llm_providers.FallbackProvider) : une erreur n'arrive ici que si TOUS les
    fournisseurs de la chaine ont échoué par quota (AllProvidersExhaustedError,
    message déjà rédigé pour le joueur) ou sur une vraie erreur inattendue."""
    if isinstance(exc, AllProvidersExhaustedError):
        return str(exc)
    if is_quota_error(exc):
        return t(current_lang(), "quota_error")
    return t(current_lang(), "unexpected_error", error=exc)


def llm_notice_entries() -> list:
    """Annonces du FallbackProvider (bascule de fournisseur, quota épuisé) accumulées
    pendant les appels LLM du tour, restituées comme entrées de journal discrètes."""
    pop_notices = getattr(provider, "pop_notices", None)
    if not pop_notices:
        return []
    return [{"type": "notice", "text": text} for text in pop_notices()]


def static_url_if_exists(rel: str):
    """URL d'un fichier statique, ou None s'il n'existe pas sur le disque — un
    scénario dont la vignette d'intro n'est pas encore générée s'affiche simplement
    sans image dans le menu."""
    if not os.path.exists(os.path.join(app.static_folder, rel)):
        return None
    return url_for("static", filename=rel)


def menu_image_url(scenario_key: str):
    """URL de la vignette épique HD d'un scénario pour la page de choix, ou None si
    elle n'est pas encore générée."""
    return static_url_if_exists("images/" + intro_image_path(scenario_key))


def current_scenario_and_scene():
    """Renvoie (scenario_key, scenario, scene_id, scène) pour la partie en cours, ou
    (None, None, None, None) si aucune partie n'est en cours dans la session. La scène
    renvoyée est LOCALISÉE dans la langue de la partie (textes traduits, mécanique
    identique) : tout le reste du code la manipule sans se soucier de la langue."""
    scenario_key = session.get("scenario_key")
    if scenario_key is None or scenario_key not in SCENARIOS:
        return None, None, None, None
    scenario = SCENARIOS[scenario_key]
    scene_id = session["current_scene_id"]
    return scenario_key, scenario, scene_id, localized_scene(scenario_key, scene_id, current_lang())


def pool_label(pool_key: str, lang: str) -> str:
    """Nom affichable d'une jauge de ressource ("stamina"/"magic") dans la langue."""
    return t(lang, "gauge_stamina" if pool_key == "stamina" else "gauge_magic").lower()


# ─── Journal de partie : construction des entrées ─────────────────────────────

def render_entry(e: dict) -> str:
    return render_template("_entry.html", e=e)


def render_entries(entries: list) -> list:
    return [render_entry(e) for e in entries]


def scene_opening_entries(scene: dict) -> list:
    """Entrées de journal à l'entrée d'une scène : texte d'ouverture, suivi des gains
    de repos le cas échéant. Le séparateur entre scènes est ajouté par l'appelant."""
    entries = []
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
                "text": t(current_lang(), "rest_gains",
                          stamina=last_turn["stamina_gain"], magic=last_turn["magic_gain"]),
            })
    return entries


def last_turn_entries(last_turn: dict) -> list:
    """Entrées de journal correspondant au résultat d'un tour déjà résolu (stocke dans
    la session). Utilise à la fois au moment du POST (nouvelles entrées à ajouter) et
    au rechargement de la page (re-amorçage du journal si sessionStorage est vide)."""
    entries = []
    kind = last_turn.get("kind")
    lang = current_lang()

    if kind == "narrative":
        entries.append({"type": "narration", "text": last_turn["narrative"]})
        roll = ROLL_DISPLAY[lang].get(last_turn["roll_outcome"], last_turn["roll_outcome"])
        entries.append({"type": "result", "text": t(lang, "roll_result", roll=roll)})
        if last_turn.get("reward_applied"):
            pool_key, amount = last_turn["reward_applied"]
            entries.append({"type": "result", "css": "reward",
                            "text": f"+{amount} {pool_label(pool_key, lang)}"})
        if last_turn.get("penalty_applied"):
            entries.append({"type": "result", "css": "penalty",
                            "text": f"-{last_turn['penalty_applied']} {t(lang, 'gauge_hp')}"})

    elif kind == "enigme":
        entries.append({"type": "narration", "text": last_turn["narrative"]})
        if last_turn.get("item_gained_name"):
            entries.append({"type": "result", "css": "reward",
                            "text": t(lang, "item_gained", name=last_turn["item_gained_name"])})
        if last_turn.get("attempts_left") is not None and not last_turn.get("transition_outcome"):
            entries.append({"type": "result", "css": "penalty",
                            "text": t(lang, "attempts_left", n=last_turn["attempts_left"])})

    elif kind == "combat":
        result = last_turn["result"]
        resolution = last_turn["resolution"]
        entries.append({"type": "narration", "text": result["narrative"]})
        if resolution.get("finisher_hint"):
            entries.append({"type": "result", "css": "reward", "text": t(lang, "finisher_done")})
        else:
            entries.append({
                "type": "result",
                "text": t(
                    lang, "combat_line",
                    category=result["action_category"],
                    intensity=INTENSITY_DISPLAY[lang].get(
                        resolution["effective_intensity"], resolution["effective_intensity"]),
                    resource=RESOURCE_DISPLAY[lang].get(
                        result["resource_type"], result["resource_type"]),
                    roll=ROLL_DISPLAY[lang].get(result["roll_outcome"], result["roll_outcome"]),
                    dealt=resolution["enemy_dmg"], taken=resolution["player_dmg"],
                ),
            })
        if resolution.get("resource_note"):
            entries.append({"type": "result",
                            "text": translate_resource_note(resolution["resource_note"], lang)})

    return entries


def current_form_mode(scene: dict, last_turn: dict) -> str:
    """"continue" quand la seule soumission possible est le bouton Continuer (scène
    sans action, ou résultat de tour en attente de transition), "action" sinon."""
    if scene["type"] in ("narration", "rest"):
        return "continue"
    pending = last_turn or {}
    if pending.get("kind") == "narrative":
        return "continue"
    if pending.get("kind") in ("combat", "enigme") and pending.get("transition_outcome"):
        return "continue"
    return "action"


def render_sidebar() -> str:
    """Fragment HTML de la fiche latérale (titre, jauges, inventaire, ennemi)."""
    scenario_key, _, _, _ = current_scenario_and_scene()
    lang = current_lang()
    player = session["player"]
    return render_template(
        "_sidebar.html",
        scenario_title=scenario_title(scenario_key, lang) if scenario_key else "",
        player=player,
        enemy=session.get("enemy"),
        inventory_names=[item_name(item_id, lang) for item_id in player.get("inventory", [])],
        ui=UI[lang],
    )




def error_response(exc: Exception):
    """Réponse JSON pour une erreur d'appel LLM : une entrée de journal (précédée des
    annonces de bascule éventuelles), l'état du jeu n'est pas modifié, le joueur peut
    simplement retenter son action."""
    entries = llm_notice_entries()
    entries.append({"type": "error",
                    "text": friendly_error_message(exc) + t(current_lang(), "retry_suffix")})
    return jsonify(entries=render_entries(entries), panel=render_sidebar(), form="action")


def enter_scene(scene_id: str, scene: dict) -> None:
    """Applique les effets automatiques d'entrée dans une scène (restauration de repos,
    instanciation de l'ennemi) et réinitialise l'état propre à la scène précédente.
    L'ennemi instancié est localisé une fois pour toutes (nom, intro, personnalité,
    finisher) : la session porte donc déjà la bonne langue."""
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
        session["enemy"] = localize_enemy(pick_enemy(scene), current_lang())


@app.route("/")
def menu():
    """Page de choix : la langue se choisit ici (?lang=fr|en, mémorisée en session).
    Par défaut, le jeu est en anglais (translations.DEFAULT_LANG)."""
    requested = request.args.get("lang")
    if requested in SUPPORTED_LANGS:
        session["lang"] = requested
    lang = menu_lang()

    entries = []
    for key, scenario in SCENARIOS.items():
        start_id = scenario["start"]
        entries.append(
            {
                "key": key,
                "title": scenario_title(key, lang),
                "tone": tone_label(scenario_tone(key), lang),
                "text": localized_scene(key, start_id, lang).get("text", ""),
                "image": menu_image_url(key),
            }
        )
    return render_template(
        "menu.html", entries=entries, lang=lang, langs=SUPPORTED_LANGS, ui=UI[lang]
    )


@app.route("/start/<scenario_key>", methods=["POST"])
def start(scenario_key: str):
    if scenario_key not in SCENARIOS:
        abort(404)
    scenario = SCENARIOS[scenario_key]
    start_id = scenario["start"]
    # La langue de la partie est FIXÉE ici, à partir de la préférence du menu : une
    # bascule ultérieure sur le menu ne doit pas mélanger deux langues dans un
    # journal déjà écrit (session["game_lang"] prime sur session["lang"]).
    lang = menu_lang()
    session.clear()
    session["lang"] = lang
    session["game_lang"] = lang
    session["scenario_key"] = scenario_key
    session["player"] = new_player()
    # Identifiant de partie : clé du journal sauvegardé côté client (sessionStorage),
    # pour qu'une nouvelle partie ne réaffiche jamais le journal de la précédente.
    session["game_id"] = uuid.uuid4().hex[:12]
    enter_scene(start_id, localized_scene(scenario_key, start_id, lang))
    return redirect(url_for("play"))


@app.route("/play", methods=["GET"])
def play():
    """Rendu complet de la page — au premier chargement ou à un rafraichissement. Le
    journal est amorcé avec la scène courante (+ le dernier résultat en attente) ; si
    le client a un journal plus complet en sessionStorage, son JS le restaure."""
    scenario_key, scenario, scene_id, scene = current_scenario_and_scene()
    if scenario_key is None:
        return redirect(url_for("menu"))

    entries = scene_opening_entries(scene)
    last_turn = session.get("last_turn") or {}
    if last_turn.get("kind") in ("narrative", "combat", "enigme"):
        entries += last_turn_entries(last_turn)

    lang = current_lang()
    player = session["player"]
    return render_template(
        "scene.html",
        scenario_title=scenario_title(scenario_key, lang),
        game_id=session.get("game_id", "legacy"),
        journal_seed="".join(render_entries(entries)),
        form_mode=current_form_mode(scene, session.get("last_turn")),
        player=player,
        enemy=session.get("enemy"),
        inventory_names=[item_name(item_id, lang) for item_id in player.get("inventory", [])],
        ui=UI[lang],
    )


@app.route("/play", methods=["POST"])
def play_post():
    """Chaque scène à action (narrative/énigme/combat) se joue en deux temps : une
    soumission calcule le résultat et l'AJOUTE au journal sans avancer ; c'est la
    soumission suivante (bouton "Continuer" une fois le résultat lu, quand le tour est
    terminal) qui déclenche la transition et ajoute l'ouverture de la scène suivante.
    narration/rest n'ont que le "Continuer". Réponse : JSON (voir le docstring de
    module)."""
    scenario_key, scenario, scene_id, scene = current_scenario_and_scene()
    if scenario_key is None:
        return jsonify(redirect=url_for("menu"))

    player = session["player"]
    action_text = request.form.get("action_text", "").strip()
    pending = session.get("last_turn")

    # ── Soumission "Continuer" : transition vers la scène suivante ──────────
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

        next_scene = localized_scene(scenario_key, next_id, current_lang())
        enter_scene(next_id, next_scene)
        entries = [{"type": "divider"}] + scene_opening_entries(next_scene)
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
    lang = current_lang()
    tone_directive = current_tone_directive()

    if scene_type == "narrative":
        messages = [{"role": "user",
                     "content": build_narrative_turn(player, scene["text"], action_text, lang)}]
        try:
            result = provider.get_narrative_response(
                messages,
                resolution=scene.get("resolution", "chance"),
                tone_directive=tone_directive,
            )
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
        trigger_ids = [trig["id"] for trig in scene["triggers"]]
        messages = [{"role": "user", "content": build_puzzle_turn(scene, action_text)}]
        attempts = session.get("puzzle_attempts", 0)
        summary = None
        try:
            matched = provider.get_puzzle_classification(messages, trigger_ids)["matched_trigger"]
            summary, attempts = apply_puzzle_attempt(player, scene, matched, attempts)
            narrative = get_safe_puzzle_narrative(
                provider, scene, action_text, summary, lang, tone_directive
            )
        except Exception as exc:
            # apply_puzzle_attempt a pu ajouter un objet avant que la narration échoue :
            # on le retire pour que la tentative rejouée reparte d'un état propre (le
            # compteur d'essais, lui, n'est pas sauvé dans ce cas).
            if summary and summary["item_gained"]:
                player["inventory"].remove(summary["item_gained"])
            return error_response(exc)

        session["player"] = player
        session["puzzle_attempts"] = attempts
        session["last_turn"] = {
            "kind": "enigme",
            "narrative": narrative,
            "status": summary["status"],
            "item_gained_name": item_name(summary["item_gained"], lang) if summary["item_gained"] else None,
            "attempts_left": summary["attempts_left"],
            "transition_outcome": summary["transition_outcome"],
        }

    elif scene_type == "combat":
        enemy = session["enemy"]
        messages = session["messages"]
        messages.append(
            {"role": "user", "content": build_combat_turn(player, enemy, action_text, lang)}
        )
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
            narrative_result = provider.get_action_narrative(
                messages, classification, resolution, enemy, player, tone_directive
            )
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

    entries += llm_notice_entries() + last_turn_entries(session["last_turn"])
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
    lang = current_lang()
    # "message" est une CLÉ de traduction (END_MESSAGES) : elle se traduit ici, à
    # l'affichage, et pas au moment où la fin est enregistrée en session.
    return render_template(
        "end.html",
        end_kind=end_info["kind"],
        end_message=t(lang, end_info["message"]),
        ui=UI[lang],
    )


@app.route("/quit", methods=["POST"])
def quit_game():
    """Abandon de la partie : la préférence de langue survit au retour au menu (la
    langue figée de la partie, elle, disparaît avec la partie)."""
    lang = menu_lang()
    session.clear()
    session["lang"] = lang
    return redirect(url_for("menu"))


@app.route("/llm-status", methods=["GET"])
def llm_status():
    """État de crédit des fournisseurs LLM de la chaine de repli. Par défaut : l'état
    connu (gratuit, base sur les erreurs déjà rencontrées). Avec ?probe=1 : chaque
    fournisseur est activement interrogé par un appel minimal d'un token (aucun
    fournisseur n'expose de solde consultable par API — c'est la seule vérification
    fiable), ce qui consomme une requête minuscule par fournisseur."""
    method_name = "probe" if request.args.get("probe") else "status"
    status_fn = getattr(provider, method_name, None)
    if status_fn is None:
        return jsonify(providers=[])
    return jsonify(providers=status_fn())


if __name__ == "__main__":
    # host="0.0.0.0" : indispensable en conteneur Docker (127.0.0.1 par défaut
    # n'accepterait que les connexions internes au conteneur, invisibles depuis
    # l'extérieur malgré le mapping de port dans docker-compose.yml).
    app.run(host="0.0.0.0", port=5000, debug=True)
