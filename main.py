"""
Prototype de boucle de jeu pour l'AI Text Adventure.
Moteur de scénario : traverse un graphe de scènes réutilisables (combat / narrative /
rest / narration), chaque scène menant vers la suivante selon son issue (comme un livre
dont vous êtes le héros).

Les fonctions "pures" (apply_rest, apply_narrative_outcome, pick_enemy,
resolve_transition) ne font ni print() ni input() : elles mutent l'état et renvoient un
résumé, pour être réutilisables aussi bien par la boucle console ci-dessous que par une
interface web (app.py) sans dupliquer la logique de jeu.
"""

import random

from dotenv import load_dotenv

from bestiaire import BESTIARY, make_enemy
from combat import resolve_action, resolve_finisher
from llm_providers import get_provider
import scenario  # accès au registre TONES ; ATTENTION : plusieurs fonctions ont une
# variable locale `scenario` (le dict du scénario) qui masque ce module — d'où l'import
# nommé de scenario_tone ci-dessous, utilisable partout.
from scenario import (
    END_DEFEAT,
    END_FLEE,
    END_VICTORY,
    ENIGME_ECHEC_FINAL,
    ITEMS,
    SCENARIOS,
    scenario_tone,
)

load_dotenv()


def new_player() -> dict:
    return {
        "hp": 100,
        "max_hp": 100,
        "stamina": 100,
        "max_stamina": 100,
        "magic": 100,
        "max_magic": 100,
        "defended": False,
        "inventory": [],
    }


def add_item(player: dict, item_id: str) -> bool:
    """Ajoute un objet à l'inventaire. Renvoie False s'il y est déjà (rien n'est ajouté
    — permet de narrer "déjà fouillé" plutôt que de dupliquer l'objet)."""
    if item_id in player["inventory"]:
        return False
    player["inventory"].append(item_id)
    return True


def has_items(player: dict, item_ids: list) -> bool:
    return all(item_id in player["inventory"] for item_id in item_ids)


def format_inventory(player: dict) -> str:
    if not player["inventory"]:
        return "(vide)"
    return ", ".join(ITEMS.get(item_id, item_id) for item_id in player["inventory"])


def pick_enemy(scene: dict) -> dict:
    """Instancie l'ennemi d'une scène de combat : celui fixé par la scène, ou un
    ennemi aléatoire du bestiaire si absent."""
    enemy_key = scene.get("enemy_key") or random.choice(list(BESTIARY.keys()))
    return make_enemy(enemy_key)


def apply_rest(player: dict, scene: dict) -> dict:
    """Applique la restauration déterministe d'une scène de repos. Mute player en
    place et renvoie les montants restaurés (affichage console ou web)."""
    fraction = scene.get("restore_fraction", 0.5)
    stamina_gain = round(player["max_stamina"] * fraction)
    magic_gain = round(player["max_magic"] * fraction)
    player["stamina"] = min(player["max_stamina"], player["stamina"] + stamina_gain)
    player["magic"] = min(player["max_magic"], player["magic"] + magic_gain)
    return {"stamina_gain": stamina_gain, "magic_gain": magic_gain}


def apply_narrative_outcome(player: dict, scene: dict, outcome: str) -> dict:
    """Applique reward/penalty d'une scène narrative selon l'issue (REUSSITE/PARTIEL/
    ECHEC). Mute player en place et renvoie un résumé des montants appliqués."""
    reward = scene.get("reward")
    penalty = scene.get("penalty")
    reward_applied = None
    penalty_applied = None

    if outcome == "REUSSITE" and reward:
        pool_key = reward["resource"]
        player[pool_key] = min(player["max_" + pool_key], player[pool_key] + reward["amount"])
        reward_applied = (pool_key, reward["amount"])
    elif outcome == "PARTIEL":
        if reward:
            pool_key = reward["resource"]
            amount = reward["amount"] // 2
            player[pool_key] = min(player["max_" + pool_key], player[pool_key] + amount)
            reward_applied = (pool_key, amount)
        if penalty:
            amount = penalty["amount"] // 2
            player["hp"] = max(0, player["hp"] - amount)
            penalty_applied = amount
    elif outcome == "ECHEC" and penalty:
        player["hp"] = max(0, player["hp"] - penalty["amount"])
        penalty_applied = penalty["amount"]

    return {"reward_applied": reward_applied, "penalty_applied": penalty_applied}


def resolve_puzzle(player: dict, scene: dict, matched_id: str) -> dict:
    """Applique le résultat déterministe d'une tentative sur une scène énigme : vérifie
    que le déclencheur matché existe, que les objets requis sont dans l'inventaire, et
    applique l'éventuel gain d'objet. Mute player en place. Renvoie un résumé :
    - status : "success" (transition), "missing_item" ou "no_match" (on reste sur la scène)
    - trigger : le déclencheur concerné (None si no_match)
    - item_gained : id de l'objet ajouté à l'inventaire ce tour (None sinon)
    - already_looted : True si le déclencheur donnait un objet déjà possédé
    - transition_outcome : l'id du déclencheur si success, None sinon"""
    trigger = next((t for t in scene["triggers"] if t["id"] == matched_id), None)
    summary = {
        "status": "no_match",
        "trigger": trigger,
        "item_gained": None,
        "already_looted": False,
        "transition_outcome": None,
    }
    if trigger is None:
        return summary

    if not has_items(player, trigger.get("requires_items", [])):
        summary["status"] = "missing_item"
        return summary

    gives = trigger.get("gives_item")
    if gives:
        if add_item(player, gives):
            summary["item_gained"] = gives
        else:
            summary["already_looted"] = True

    summary["status"] = "success"
    summary["transition_outcome"] = trigger["id"]
    return summary


def apply_puzzle_attempt(player: dict, scene: dict, matched_id: str, attempts: int) -> tuple:
    """Résout une tentative d'énigme en tenant le compte des essais ratés (champ de
    scène "max_attempts", optionnel — sans lui, l'énigme se retente à l'infini).
    Renvoie (summary, attempts) : le résumé de resolve_puzzle enrichi pour la narration
    (attempts_left, no_match_hint/failure_hint/riddle_master de la scène), avec
    transition_outcome forcé à ENIGME_ECHEC_FINAL quand la dernière tentative est
    épuisée."""
    summary = resolve_puzzle(player, scene, matched_id)
    summary["attempts_left"] = None
    summary["riddle_master"] = scene.get("riddle_master")

    if summary["status"] != "success":
        attempts += 1
        if summary["status"] == "no_match":
            summary["no_match_hint"] = scene.get("no_match_hint")
        max_attempts = scene.get("max_attempts")
        if max_attempts:
            summary["attempts_left"] = max(0, max_attempts - attempts)
            if summary["attempts_left"] == 0:
                summary["transition_outcome"] = ENIGME_ECHEC_FINAL
                summary["failure_hint"] = scene.get("failure_hint")

    return summary, attempts


def narration_language_directive(lang: str) -> str:
    """Directive de langue de narration ajoutée aux messages LLM quand la partie
    n'est pas en français (jeu bilingue 2026-07-30). Les jetons mécaniques
    (catégories, jets, ids de déclencheurs) restent inchangés — seule la prose
    narrative change de langue. La console reste en français (valeur par défaut
    des builders) ; l'appel de CLASSIFICATION n'en a pas besoin : il ne produit
    que des enums, et la scène/l'ennemi qu'il reçoit sont déjà localisés."""
    if lang == "en":
        return (
            "\n[NARRATION LANGUAGE] English — write ALL narrative prose strictly "
            "in English (the game is played in English). Keep the JSON keys and "
            "enum values exactly as specified."
        )
    return ""


def build_puzzle_turn(scene: dict, action_text: str) -> str:
    """Message utilisateur pour l'appel de MATCHING d'énigme : situation, liste des
    déclencheurs et action du joueur. Seul cet appel voit les déclencheurs — jamais
    l'appel de narration, pour que la solution ne puisse pas fuir dans le texte."""
    lines = [f"[SITUATION] {scene['text']}", "[DECLENCHEURS]"]
    for trigger in scene["triggers"]:
        lines.append(f"- {trigger['id']} : {trigger['match']}")
    lines.append(f"[ACTION DU JOUEUR] {action_text}")
    return "\n".join(lines)


def build_puzzle_context(summary: dict) -> str:
    """Bloc [RÉSULTAT MÉCANIQUE] pour l'appel de narration d'énigme, construit à partir
    du résumé de resolve_puzzle — sans jamais mentionner les autres déclencheurs."""
    lines = ["", "[RÉSULTAT MÉCANIQUE — base ta narration sur ces faits, sans les citer textuellement]"]
    if summary["status"] == "success":
        lines.append("Issue : l'action du joueur débloque la situation — REUSSITE.")
        if summary["already_looted"]:
            lines.append("Le joueur a déjà récupéré ce qu'il y avait à prendre ici : décris qu'il ne trouve rien de nouveau.")
        else:
            hint = summary["trigger"].get("outcome_hint")
            if hint:
                lines.append(f"Ce qui se passe : {hint}")
            if summary["item_gained"]:
                lines.append(f"Objet obtenu : {ITEMS[summary['item_gained']]} — mentionne clairement sa découverte.")
        if summary.get("riddle_master"):
            lines.append(f"Personnage qui a posé l'épreuve : {summary['riddle_master']}")
            lines.append(
                "Fais-le réagir dans sa voix à la formulation précise du joueur (ce "
                "qu'elle montre de lui, comment elle résonne avec l'épreuve) avant de "
                "décrire la suite."
            )
    elif summary["status"] == "missing_item":
        lines.append(
            "Issue : l'approche du joueur est la bonne, mais il ne possède pas ce qu'il "
            "faut pour la mener à bien — ECHEC."
        )
        hint = summary["trigger"].get("missing_hint")
        if hint:
            lines.append(f"Ce qui se passe : {hint}")
        lines.append("Ne révèle pas où trouver ce qui manque.")
    else:
        lines.append("Issue : l'action du joueur ne débloque pas la situation — ECHEC, sans conséquence.")
        if summary.get("no_match_hint"):
            lines.append(f"Ce qui se passe : {summary['no_match_hint']}")
        if summary.get("riddle_master"):
            lines.append(f"Personnage qui a posé l'épreuve : {summary['riddle_master']}")
            lines.append(
                "Fais-le répondre EN PERSONNE, dans sa voix, à la tentative précise du "
                "joueur. Si c'est une proposition de réponse à l'énigme, il dit ce "
                "qu'elle lui évoque et en quoi elle ne satisfait pas les termes de son "
                "énigme — il peut reprendre et confronter les mots déjà énoncés dans la "
                "[SITUATION], mais sans apporter AUCUN élément nouveau. Si ce n'est pas "
                "une proposition de réponse, il réagit à ce comportement selon son "
                "caractère. Ne révèle JAMAIS la solution ni aucun indice qui ne figure "
                "pas déjà dans l'énoncé de l'énigme. Même si tu crois avoir deviné la "
                "réponse, ne la nomme JAMAIS — ni pour l'opposer à la proposition du "
                "joueur, ni en comparaison, ni en périphrase : le personnage n'explique "
                "l'échec qu'avec les mots de son énoncé."
            )
        else:
            lines.append(
                "Décris la tentative qui ne mène à rien. Ne révèle JAMAIS ce qu'il "
                "faudrait faire à la place, aucun indice."
            )

    # Essais limités (max_attempts) : informe la narration du compte à rebours, ou de
    # ce qui se produit une fois la dernière tentative épuisée (failure_hint).
    attempts_left = summary.get("attempts_left")
    if attempts_left is not None:
        if attempts_left > 0:
            lines.append(
                f"Il reste {attempts_left} tentative(s) au joueur — fais sentir que la "
                "marge se réduit, sans révéler la solution."
            )
        else:
            lines.append("Les essais du joueur sont épuisés : c'était la dernière tentative.")
            if summary.get("failure_hint"):
                lines.append(f"Ce qui se passe ensuite : {summary['failure_hint']}")
    return "\n".join(lines)


def build_puzzle_narrative_turn(scene: dict, action_text: str, summary: dict, lang: str = "fr") -> str:
    """Message utilisateur pour l'appel de NARRATION d'énigme : situation, action et
    résultat mécanique calcule — sans la liste des déclencheurs (anti-fuite)."""
    return (
        f"[SITUATION] {scene['text']}\n"
        f"[ACTION DU JOUEUR] {action_text}"
        + build_puzzle_context(summary)
        + narration_language_directive(lang)
    )


def build_fallback_puzzle_narrative(summary: dict, lang: str = "fr") -> str:
    """Narration sobre et déterministe d'une tentative d'énigme ratée, bâtie sur les
    hints de la scène — repli quand la garde anti-fuite (solution_words) a épuisé ses
    relances LLM. Les hints viennent de la scène déjà localisée : seul le texte de
    dernier recours dépend de la langue."""
    default = "The attempt leads nowhere." if lang == "en" else "La tentative ne mène à rien."
    parts = [summary.get("no_match_hint") or default]
    attempts_left = summary.get("attempts_left")
    if attempts_left is not None and attempts_left == 0 and summary.get("failure_hint"):
        parts.append(summary["failure_hint"])
    return " ".join(parts)


def get_safe_puzzle_narrative(
    provider,
    scene: dict,
    action_text: str,
    summary: dict,
    lang: str = "fr",
    tone_directive: str = "",
) -> str:
    """Appel de narration d'énigme avec garde anti-fuite déterministe (solution_words,
    voir scenario.py) : sur une tentative RATÉE, si la narration contient un mot de la
    solution, on relance l'appel (2 fois max) puis on se replie sur une narration sobre.
    Les consignes anti-fuite du prompt restent la première ligne de défense — cette
    garde couvre le cas où la réponse fait partie du vocabulaire naturel du décor et
    échappe au narrateur malgré la consigne (constaté sur l'épreuve de l'Ancien :
    ~2 fuites sur 10 tirages Groq avant la garde). La scène reçue est déjà localisée :
    ses solution_words sont donc ceux de la langue jouée. Laisse remonter les exceptions
    du provider (gérées par l'appelant, console comme web)."""
    messages = [
        {"role": "user", "content": build_puzzle_narrative_turn(scene, action_text, summary, lang)}
    ]
    narrative = provider.get_puzzle_narrative(messages, tone_directive)["narrative"]
    taboo = scene.get("solution_words") or []
    if summary["status"] == "success" or not taboo:
        return narrative
    for _ in range(2):
        if not any(word in narrative.lower() for word in taboo):
            return narrative
        narrative = provider.get_puzzle_narrative(messages, tone_directive)["narrative"]
    if any(word in narrative.lower() for word in taboo):
        return build_fallback_puzzle_narrative(summary, lang)
    return narrative


def resolve_transition(scene: dict, outcome: str) -> str:
    """Résout l'id de la scène suivante (ou une fin END_*) à partir de l'issue d'une
    scène. 'defeat' retombe sur END_DEFEAT si la scène ne le déclare pas explicitement."""
    next_id = scene["transitions"].get(outcome)
    if next_id is None and outcome == "defeat":
        next_id = END_DEFEAT
    if next_id is None:
        raise ValueError(f"Aucune transition définie pour l'issue '{outcome}'")
    return next_id


def build_combat_turn(player: dict, enemy: dict, action_text: str, lang: str = "fr") -> str:
    return (
        f"[JOUEUR] PV: {player['hp']}/{player['max_hp']} | "
        f"Endurance: {player['stamina']}/{player['max_stamina']} | "
        f"Magie: {player['magic']}/{player['max_magic']}\n"
        f"[ENNEMI] {enemy['name']} - PV: {enemy['hp']}/{enemy['max_hp']}\n"
        f"[ACTION DU JOUEUR] {action_text}"
        + narration_language_directive(lang)
    )


def build_narrative_turn(player: dict, scene_text: str, action_text: str, lang: str = "fr") -> str:
    return (
        f"[JOUEUR] Endurance: {player['stamina']}/{player['max_stamina']} | "
        f"Magie: {player['magic']}/{player['max_magic']}\n"
        f"[SITUATION] {scene_text}\n"
        f"[ACTION DU JOUEUR] {action_text}"
        + narration_language_directive(lang)
    )


def print_combat_result(player: dict, enemy: dict, result: dict, resolution: dict) -> None:
    print("\n--- MAÎTRE DU JEU ---")
    print(f"Narration  : {result['narrative']}")
    if resolution.get("finisher_hint"):
        print("MISE À MORT ! Vous avez percé la faille de la créature.")
    print(
        f"Catégorie  : {result['action_category']}  "
        f"(intensité demandée: {result['intensity']}, jouée: {resolution['effective_intensity']}, "
        f"ressource: {result['resource_type']})"
    )
    print(f"Résultat du jet : {result['roll_outcome']}")
    if resolution["resource_note"]:
        print(f"Note : {resolution['resource_note']}")
    print(f"Dégâts infligés: {resolution['enemy_dmg']}  |  Dégâts subis: {resolution['player_dmg']}")
    print(
        f"PV Joueur  : {player['hp']}/{player['max_hp']}  |  "
        f"Endurance: {player['stamina']}/{player['max_stamina']}  |  "
        f"Magie: {player['magic']}/{player['max_magic']}"
    )
    print(f"PV {enemy['name']} : {enemy['hp']}/{enemy['max_hp']}")
    if resolution["next_scene_trigger"] != "none":
        print(f"[TRIGGER SCÈNE] -> {resolution['next_scene_trigger']}")
    print("---------------------\n")


def run_combat_scene(provider, player: dict, scene: dict, tone: str | None = None) -> str:
    """Boucle de combat jusqu'à victoire/défaite/fuite. Renvoie l'issue brute
    ('victory', 'defeat', 'flee' ou 'quit') — c'est le graphe de scenario (§run_scenario)
    qui décide ce que cette issue signifie pour la suite."""
    enemy = pick_enemy(scene)
    messages = []

    print(scene.get("intro_override") or enemy["intro"])
    print(f"PV Joueur : {player['hp']}  |  PV {enemy['name']} : {enemy['hp']}")
    print("Tape ton action (texte libre), ou 'quit' pour arrêter.\n")

    while True:
        action_text = input("> ").strip()
        if action_text.lower() in ("quit", "exit"):
            return "quit"
        if not action_text:
            continue

        messages.append(
            {"role": "user", "content": build_combat_turn(player, enemy, action_text)}
        )
        finisher = enemy.get("finisher")

        try:
            classification = provider.get_action_classification(messages, finisher=finisher)
        except Exception as exc:
            print(f"[ERREUR classification] {exc}")
            messages.pop()
            continue

        if finisher and classification.get("matched_finisher") == finisher["id"]:
            resolution = resolve_finisher(player, enemy)
        else:
            resolution = resolve_action(
                player,
                enemy,
                classification["action_category"],
                classification["intensity"],
                classification["resource_type"],
                classification["roll_outcome"],
            )

        try:
            narrative_result = provider.get_action_narrative(
                messages, classification, resolution, enemy, player,
                scenario.tone_directive(tone) if tone else "",
            )
            narrative = narrative_result["narrative"]
        except Exception as exc:
            print(f"[ERREUR narration] {exc}")
            narrative = "[Narration indisponible pour ce tour.]"

        result = {**classification, "narrative": narrative}
        messages.append({"role": "assistant", "content": narrative})

        print_combat_result(player, enemy, result, resolution)

        if resolution["next_scene_trigger"] == "defeat":
            print("Vous êtes vaincu.")
            return "defeat"
        if resolution["next_scene_trigger"] == "victory":
            print(f"Vous avez vaincu {enemy['name']}.")
            return "victory"
        if resolution["next_scene_trigger"] == "flee":
            print("Vous avez pris la fuite du combat.")
            return "flee"


def run_narrative_scene(provider, player: dict, scene: dict, tone: str | None = None) -> str:
    """Résout une tentative unique face à une situation hors combat. Renvoie
    'REUSSITE'/'PARTIEL'/'ECHEC' (l'issue narrative brute), 'defeat' si la pénalité fait
    tomber les PV à 0, ou 'quit'."""
    print(scene["text"])
    action_text = input("> ").strip()
    if action_text.lower() in ("quit", "exit"):
        return "quit"

    messages = [
        {"role": "user", "content": build_narrative_turn(player, scene["text"], action_text)}
    ]
    try:
        result = provider.get_narrative_response(
            messages,
            resolution=scene.get("resolution", "chance"),
            tone_directive=scenario.tone_directive(tone) if tone else "",
        )
    except Exception as exc:
        print(f"[ERREUR] {exc}")
        return "ECHEC"

    outcome = result["roll_outcome"]
    print(f"\n{result['narrative']}")
    print(f"Résultat : {outcome}")

    summary = apply_narrative_outcome(player, scene, outcome)
    if summary["reward_applied"]:
        pool_key, amount = summary["reward_applied"]
        print(f"(+{amount} {pool_key})")
    if summary["penalty_applied"]:
        print(f"(-{summary['penalty_applied']} PV)")

    print(f"PV Joueur : {player['hp']}/{player['max_hp']}\n")
    return "defeat" if player["hp"] <= 0 else outcome


def run_enigme_scene(provider, player: dict, scene: dict, tone: str | None = None) -> str:
    """Énigme déterministe : boucle jusqu'à ce que l'action du joueur matche un
    déclencheur dont les conditions d'inventaire sont remplies — ou, si la scène limite
    les essais (max_attempts), jusqu'à épuisement (issue ENIGME_ECHEC_FINAL). Le LLM ne
    fait que le matching sémantique et la narration — les solutions vivent dans
    scenario.py. Renvoie la clé de transition (id de déclencheur ou ECHEC_FINAL) ou
    'quit'."""
    print(scene["text"])
    print(f"[Inventaire] {format_inventory(player)}\n")

    trigger_ids = [t["id"] for t in scene["triggers"]]
    attempts = 0
    while True:
        action_text = input("> ").strip()
        if action_text.lower() in ("quit", "exit"):
            return "quit"
        if not action_text:
            continue

        messages = [{"role": "user", "content": build_puzzle_turn(scene, action_text)}]
        try:
            matched = provider.get_puzzle_classification(messages, trigger_ids)["matched_trigger"]
        except Exception as exc:
            print(f"[ERREUR classification] {exc}")
            continue

        summary, attempts = apply_puzzle_attempt(player, scene, matched, attempts)

        try:
            narrative = get_safe_puzzle_narrative(
                provider, scene, action_text, summary,
                tone_directive=scenario.tone_directive(tone) if tone else "",
            )
        except Exception:
            narrative = "[Narration indisponible pour ce tour.]"

        print(f"\n{narrative}")
        if summary["item_gained"]:
            print(f"(+ objet : {ITEMS[summary['item_gained']]})")
            print(f"[Inventaire] {format_inventory(player)}")
        if summary["attempts_left"] is not None and not summary["transition_outcome"]:
            print(f"[Essais restants : {summary['attempts_left']}]")

        if summary["transition_outcome"]:
            print()
            return summary["transition_outcome"]
        print()


def run_narration_scene(scene: dict) -> str:
    """Pur moment narratif (ouverture, transition, épilogue) : aucun appel LLM, aucune
    jauge modifiée. Affiche le texte et attend une touche. Renvoie 'continue' ou 'quit'."""
    print(scene["text"])
    action_text = input("\n(Appuie sur Entrée pour continuer, ou 'quit' pour arrêter...) ").strip()
    if action_text.lower() in ("quit", "exit"):
        return "quit"
    print()
    return "continue"


def run_rest_scene(player: dict, scene: dict) -> str:
    """Restauration déterministe, sans appel LLM. Renvoie toujours 'continue'."""
    print(scene["text"])
    gains = apply_rest(player, scene)
    print(f"(+{gains['stamina_gain']} endurance, +{gains['magic_gain']} magie)")
    print(f"Endurance: {player['stamina']}/{player['max_stamina']}  |  Magie: {player['magic']}/{player['max_magic']}\n")
    return "continue"


def run_scenario(provider, scenario_key: str) -> None:
    """Traverse le graphe de scènes d'un scenario, de sa scène de départ jusqu'à une
    fin (END_VICTORY/END_DEFEAT/END_FLEE) ou un abandon ('quit')."""
    player = new_player()
    scenario = SCENARIOS[scenario_key]
    scenes = scenario["scenes"]
    current_id = scenario["start"]
    tone = scenario_tone(scenario_key)  # ton fixe du scénario, injecté à chaque narration

    print(f"=== AI TEXT ADVENTURE - {scenario.get('title') or scenario_key} ===")
    print(f"PV Joueur : {player['hp']}/{player['max_hp']}\n")

    while True:
        scene = scenes[current_id]
        print(f"--- Scène: {current_id} ({scene['type']}) ---")

        if scene["type"] == "combat":
            outcome = run_combat_scene(provider, player, scene, tone)
        elif scene["type"] == "narrative":
            outcome = run_narrative_scene(provider, player, scene, tone)
        elif scene["type"] == "enigme":
            outcome = run_enigme_scene(provider, player, scene, tone)
        elif scene["type"] == "rest":
            outcome = run_rest_scene(player, scene)
        elif scene["type"] == "narration":
            outcome = run_narration_scene(scene)
        else:
            raise ValueError(f"Type de scène inconnu: {scene['type']}")

        if outcome == "quit":
            print("Partie interrompue.")
            return

        next_id = resolve_transition(scene, outcome)

        if next_id == END_VICTORY:
            print("\n=== Vous avez triomphé ! VICTOIRE FINALE. ===")
            return
        if next_id == END_DEFEAT:
            print("\nGAME OVER.")
            return
        if next_id == END_FLEE:
            print("\nVous quittez les lieux, la quête reste inachevée.")
            return

        current_id = next_id


def main() -> None:
    provider = get_provider()
    if hasattr(provider, "status"):
        chain = " -> ".join(s["provider"] for s in provider.status())
        print(f"[Fournisseurs LLM] {chain}")
    scenario_key = random.choice(list(SCENARIOS.keys()))
    run_scenario(provider, scenario_key)


if __name__ == "__main__":
    main()
