"""
Prototype de boucle de jeu pour l'AI Text Adventure.
Moteur de scenario : traverse un graphe de scenes reutilisables (combat / narrative /
rest / narration), chaque scene menant vers la suivante selon son issue (comme un livre
dont vous etes le heros).

Les fonctions "pures" (apply_rest, apply_narrative_outcome, pick_enemy,
resolve_transition) ne font ni print() ni input() : elles mutent l'etat et renvoient un
resume, pour etre reutilisables aussi bien par la boucle console ci-dessous que par une
interface web (app.py) sans dupliquer la logique de jeu.
"""

import random

from dotenv import load_dotenv

from bestiaire import BESTIARY, make_enemy
from combat import resolve_action, resolve_finisher
from llm_providers import get_provider
from scenario import END_DEFEAT, END_FLEE, END_VICTORY, ENIGME_ECHEC_FINAL, ITEMS, SCENARIOS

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
    """Ajoute un objet a l'inventaire. Renvoie False s'il y est deja (rien n'est ajoute
    — permet de narrer "deja fouille" plutot que de dupliquer l'objet)."""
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
    """Instancie l'ennemi d'une scene de combat : celui fixe par la scene, ou un
    ennemi aleatoire du bestiaire si absent."""
    enemy_key = scene.get("enemy_key") or random.choice(list(BESTIARY.keys()))
    return make_enemy(enemy_key)


def apply_rest(player: dict, scene: dict) -> dict:
    """Applique la restauration deterministe d'une scene de repos. Mute player en
    place et renvoie les montants restaures (affichage console ou web)."""
    fraction = scene.get("restore_fraction", 0.5)
    stamina_gain = round(player["max_stamina"] * fraction)
    magic_gain = round(player["max_magic"] * fraction)
    player["stamina"] = min(player["max_stamina"], player["stamina"] + stamina_gain)
    player["magic"] = min(player["max_magic"], player["magic"] + magic_gain)
    return {"stamina_gain": stamina_gain, "magic_gain": magic_gain}


def apply_narrative_outcome(player: dict, scene: dict, outcome: str) -> dict:
    """Applique reward/penalty d'une scene narrative selon l'issue (REUSSITE/PARTIEL/
    ECHEC). Mute player en place et renvoie un resume des montants appliques."""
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
    """Applique le resultat deterministe d'une tentative sur une scene enigme : verifie
    que le declencheur matche existe, que les objets requis sont dans l'inventaire, et
    applique l'eventuel gain d'objet. Mute player en place. Renvoie un resume :
    - status : "success" (transition), "missing_item" ou "no_match" (on reste sur la scene)
    - trigger : le declencheur concerne (None si no_match)
    - item_gained : id de l'objet ajoute a l'inventaire ce tour (None sinon)
    - already_looted : True si le declencheur donnait un objet deja possede
    - transition_outcome : l'id du declencheur si success, None sinon"""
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
    """Resout une tentative d'enigme en tenant le compte des essais rates (champ de
    scene "max_attempts", optionnel — sans lui, l'enigme se retente a l'infini).
    Renvoie (summary, attempts) : le resume de resolve_puzzle enrichi pour la narration
    (attempts_left, no_match_hint/failure_hint/riddle_master de la scene), avec
    transition_outcome force a ENIGME_ECHEC_FINAL quand la derniere tentative est
    epuisee."""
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


def build_puzzle_turn(scene: dict, action_text: str) -> str:
    """Message utilisateur pour l'appel de MATCHING d'enigme : situation, liste des
    declencheurs et action du joueur. Seul cet appel voit les declencheurs — jamais
    l'appel de narration, pour que la solution ne puisse pas fuir dans le texte."""
    lines = [f"[SITUATION] {scene['text']}", "[DECLENCHEURS]"]
    for trigger in scene["triggers"]:
        lines.append(f"- {trigger['id']} : {trigger['match']}")
    lines.append(f"[ACTION DU JOUEUR] {action_text}")
    return "\n".join(lines)


def build_puzzle_context(summary: dict) -> str:
    """Bloc [RESULTAT MECANIQUE] pour l'appel de narration d'enigme, construit a partir
    du resume de resolve_puzzle — sans jamais mentionner les autres declencheurs."""
    lines = ["", "[RESULTAT MECANIQUE — base ta narration sur ces faits, sans les citer textuellement]"]
    if summary["status"] == "success":
        lines.append("Issue : l'action du joueur debloque la situation — REUSSITE.")
        if summary["already_looted"]:
            lines.append("Le joueur a deja recupere ce qu'il y avait a prendre ici : decris qu'il ne trouve rien de nouveau.")
        else:
            hint = summary["trigger"].get("outcome_hint")
            if hint:
                lines.append(f"Ce qui se passe : {hint}")
            if summary["item_gained"]:
                lines.append(f"Objet obtenu : {ITEMS[summary['item_gained']]} — mentionne clairement sa decouverte.")
        if summary.get("riddle_master"):
            lines.append(f"Personnage qui a pose l'epreuve : {summary['riddle_master']}")
            lines.append(
                "Fais-le reagir dans sa voix a la formulation precise du joueur (ce "
                "qu'elle montre de lui, comment elle resonne avec l'epreuve) avant de "
                "decrire la suite."
            )
    elif summary["status"] == "missing_item":
        lines.append(
            "Issue : l'approche du joueur est la bonne, mais il ne possede pas ce qu'il "
            "faut pour la mener a bien — ECHEC."
        )
        hint = summary["trigger"].get("missing_hint")
        if hint:
            lines.append(f"Ce qui se passe : {hint}")
        lines.append("Ne revele pas ou trouver ce qui manque.")
    else:
        lines.append("Issue : l'action du joueur ne debloque pas la situation — ECHEC, sans consequence.")
        if summary.get("no_match_hint"):
            lines.append(f"Ce qui se passe : {summary['no_match_hint']}")
        if summary.get("riddle_master"):
            lines.append(f"Personnage qui a pose l'epreuve : {summary['riddle_master']}")
            lines.append(
                "Fais-le repondre EN PERSONNE, dans sa voix, a la tentative precise du "
                "joueur. Si c'est une proposition de reponse a l'enigme, il dit ce "
                "qu'elle lui evoque et en quoi elle ne satisfait pas les termes de son "
                "enigme — il peut reprendre et confronter les mots deja enonces dans la "
                "[SITUATION], mais sans apporter AUCUN element nouveau. Si ce n'est pas "
                "une proposition de reponse, il reagit a ce comportement selon son "
                "caractere. Ne revele JAMAIS la solution ni aucun indice qui ne figure "
                "pas deja dans l'enonce de l'enigme."
            )
        else:
            lines.append(
                "Decris la tentative qui ne mene a rien. Ne revele JAMAIS ce qu'il "
                "faudrait faire a la place, aucun indice."
            )

    # Essais limites (max_attempts) : informe la narration du compte a rebours, ou de
    # ce qui se produit une fois la derniere tentative epuisee (failure_hint).
    attempts_left = summary.get("attempts_left")
    if attempts_left is not None:
        if attempts_left > 0:
            lines.append(
                f"Il reste {attempts_left} tentative(s) au joueur — fais sentir que la "
                "marge se reduit, sans reveler la solution."
            )
        else:
            lines.append("Les essais du joueur sont epuises : c'etait la derniere tentative.")
            if summary.get("failure_hint"):
                lines.append(f"Ce qui se passe ensuite : {summary['failure_hint']}")
    return "\n".join(lines)


def build_puzzle_narrative_turn(scene: dict, action_text: str, summary: dict) -> str:
    """Message utilisateur pour l'appel de NARRATION d'enigme : situation, action et
    resultat mecanique calcule — sans la liste des declencheurs (anti-fuite)."""
    return (
        f"[SITUATION] {scene['text']}\n"
        f"[ACTION DU JOUEUR] {action_text}"
        + build_puzzle_context(summary)
    )


def resolve_transition(scene: dict, outcome: str) -> str:
    """Resout l'id de la scene suivante (ou une fin END_*) a partir de l'issue d'une
    scene. 'defeat' retombe sur END_DEFEAT si la scene ne le declare pas explicitement."""
    next_id = scene["transitions"].get(outcome)
    if next_id is None and outcome == "defeat":
        next_id = END_DEFEAT
    if next_id is None:
        raise ValueError(f"Aucune transition definie pour l'issue '{outcome}'")
    return next_id


def build_combat_turn(player: dict, enemy: dict, action_text: str) -> str:
    return (
        f"[JOUEUR] PV: {player['hp']}/{player['max_hp']} | "
        f"Endurance: {player['stamina']}/{player['max_stamina']} | "
        f"Magie: {player['magic']}/{player['max_magic']}\n"
        f"[ENNEMI] {enemy['name']} - PV: {enemy['hp']}/{enemy['max_hp']}\n"
        f"[ACTION DU JOUEUR] {action_text}"
    )


def build_narrative_turn(player: dict, scene_text: str, action_text: str) -> str:
    return (
        f"[JOUEUR] Endurance: {player['stamina']}/{player['max_stamina']} | "
        f"Magie: {player['magic']}/{player['max_magic']}\n"
        f"[SITUATION] {scene_text}\n"
        f"[ACTION DU JOUEUR] {action_text}"
    )


def print_combat_result(player: dict, enemy: dict, result: dict, resolution: dict) -> None:
    print("\n--- MAITRE DU JEU ---")
    print(f"Narration  : {result['narrative']}")
    if resolution.get("finisher_hint"):
        print("MISE A MORT ! Vous avez perce la faille de la creature.")
    print(
        f"Categorie  : {result['action_category']}  "
        f"(intensite demandee: {result['intensity']}, jouee: {resolution['effective_intensity']}, "
        f"ressource: {result['resource_type']})"
    )
    print(f"Resultat du jet : {result['roll_outcome']}")
    if resolution["resource_note"]:
        print(f"Note : {resolution['resource_note']}")
    print(f"Degats infliges: {resolution['enemy_dmg']}  |  Degats subis: {resolution['player_dmg']}")
    print(
        f"PV Joueur  : {player['hp']}/{player['max_hp']}  |  "
        f"Endurance: {player['stamina']}/{player['max_stamina']}  |  "
        f"Magie: {player['magic']}/{player['max_magic']}"
    )
    print(f"PV {enemy['name']} : {enemy['hp']}/{enemy['max_hp']}")
    if resolution["next_scene_trigger"] != "none":
        print(f"[TRIGGER SCENE] -> {resolution['next_scene_trigger']}")
    print("---------------------\n")


def run_combat_scene(provider, player: dict, scene: dict) -> str:
    """Boucle de combat jusqu'a victoire/defaite/fuite. Renvoie l'issue brute
    ('victory', 'defeat', 'flee' ou 'quit') — c'est le graphe de scenario (§run_scenario)
    qui decide ce que cette issue signifie pour la suite."""
    enemy = pick_enemy(scene)
    messages = []

    print(scene.get("intro_override") or enemy["intro"])
    print(f"PV Joueur : {player['hp']}  |  PV {enemy['name']} : {enemy['hp']}")
    print("Tape ton action (texte libre), ou 'quit' pour arreter.\n")

    while True:
        action_text = input("> ").strip()
        if action_text.lower() in ("quit", "exit"):
            return "quit"
        if not action_text:
            continue

        messages.append({"role": "user", "content": build_combat_turn(player, enemy, action_text)})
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
            narrative_result = provider.get_action_narrative(messages, classification, resolution, enemy, player)
            narrative = narrative_result["narrative"]
        except Exception as exc:
            print(f"[ERREUR narration] {exc}")
            narrative = "[Narration indisponible pour ce tour.]"

        result = {**classification, "narrative": narrative}
        messages.append({"role": "assistant", "content": narrative})

        print_combat_result(player, enemy, result, resolution)

        if resolution["next_scene_trigger"] == "defeat":
            print("Vous etes vaincu.")
            return "defeat"
        if resolution["next_scene_trigger"] == "victory":
            print(f"Vous avez vaincu {enemy['name']}.")
            return "victory"
        if resolution["next_scene_trigger"] == "flee":
            print("Vous avez pris la fuite du combat.")
            return "flee"


def run_narrative_scene(provider, player: dict, scene: dict) -> str:
    """Resout une tentative unique face a une situation hors combat. Renvoie
    'REUSSITE'/'PARTIEL'/'ECHEC' (l'issue narrative brute), 'defeat' si la penalite fait
    tomber les PV a 0, ou 'quit'."""
    print(scene["text"])
    action_text = input("> ").strip()
    if action_text.lower() in ("quit", "exit"):
        return "quit"

    messages = [{"role": "user", "content": build_narrative_turn(player, scene["text"], action_text)}]
    try:
        result = provider.get_narrative_response(messages, resolution=scene.get("resolution", "chance"))
    except Exception as exc:
        print(f"[ERREUR] {exc}")
        return "ECHEC"

    outcome = result["roll_outcome"]
    print(f"\n{result['narrative']}")
    print(f"Resultat : {outcome}")

    summary = apply_narrative_outcome(player, scene, outcome)
    if summary["reward_applied"]:
        pool_key, amount = summary["reward_applied"]
        print(f"(+{amount} {pool_key})")
    if summary["penalty_applied"]:
        print(f"(-{summary['penalty_applied']} PV)")

    print(f"PV Joueur : {player['hp']}/{player['max_hp']}\n")
    return "defeat" if player["hp"] <= 0 else outcome


def run_enigme_scene(provider, player: dict, scene: dict) -> str:
    """Enigme deterministe : boucle jusqu'a ce que l'action du joueur matche un
    declencheur dont les conditions d'inventaire sont remplies — ou, si la scene limite
    les essais (max_attempts), jusqu'a epuisement (issue ENIGME_ECHEC_FINAL). Le LLM ne
    fait que le matching semantique et la narration — les solutions vivent dans
    scenario.py. Renvoie la cle de transition (id de declencheur ou ECHEC_FINAL) ou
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

        narrative_messages = [
            {"role": "user", "content": build_puzzle_narrative_turn(scene, action_text, summary)}
        ]
        try:
            narrative = provider.get_puzzle_narrative(narrative_messages)["narrative"]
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
    """Pur moment narratif (ouverture, transition, epilogue) : aucun appel LLM, aucune
    jauge modifiee. Affiche le texte et attend une touche. Renvoie 'continue' ou 'quit'."""
    print(scene["text"])
    action_text = input("\n(Appuie sur Entree pour continuer, ou 'quit' pour arreter...) ").strip()
    if action_text.lower() in ("quit", "exit"):
        return "quit"
    print()
    return "continue"


def run_rest_scene(player: dict, scene: dict) -> str:
    """Restauration deterministe, sans appel LLM. Renvoie toujours 'continue'."""
    print(scene["text"])
    gains = apply_rest(player, scene)
    print(f"(+{gains['stamina_gain']} endurance, +{gains['magic_gain']} magie)")
    print(f"Endurance: {player['stamina']}/{player['max_stamina']}  |  Magie: {player['magic']}/{player['max_magic']}\n")
    return "continue"


def run_scenario(provider, scenario_key: str) -> None:
    """Traverse le graphe de scenes d'un scenario, de sa scene de depart jusqu'a une
    fin (END_VICTORY/END_DEFEAT/END_FLEE) ou un abandon ('quit')."""
    player = new_player()
    scenario = SCENARIOS[scenario_key]
    scenes = scenario["scenes"]
    current_id = scenario["start"]

    print(f"=== AI TEXT ADVENTURE - {scenario_key} ===")
    print(f"PV Joueur : {player['hp']}/{player['max_hp']}\n")

    while True:
        scene = scenes[current_id]
        print(f"--- Scene: {current_id} ({scene['type']}) ---")

        if scene["type"] == "combat":
            outcome = run_combat_scene(provider, player, scene)
        elif scene["type"] == "narrative":
            outcome = run_narrative_scene(provider, player, scene)
        elif scene["type"] == "enigme":
            outcome = run_enigme_scene(provider, player, scene)
        elif scene["type"] == "rest":
            outcome = run_rest_scene(player, scene)
        elif scene["type"] == "narration":
            outcome = run_narration_scene(scene)
        else:
            raise ValueError(f"Type de scene inconnu: {scene['type']}")

        if outcome == "quit":
            print("Partie interrompue.")
            return

        next_id = resolve_transition(scene, outcome)

        if next_id == END_VICTORY:
            print("\n=== Vous avez triomphe ! VICTOIRE FINALE. ===")
            return
        if next_id == END_DEFEAT:
            print("\nGAME OVER.")
            return
        if next_id == END_FLEE:
            print("\nVous quittez les lieux, la quete reste inachevee.")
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
