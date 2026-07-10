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
from combat import resolve_action
from llm_providers import get_provider
from scenario import END_DEFEAT, END_FLEE, END_VICTORY, SCENARIOS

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
    }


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

        try:
            classification = provider.get_action_classification(messages)
        except Exception as exc:
            print(f"[ERREUR classification] {exc}")
            messages.pop()
            continue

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
    scenario_key = random.choice(list(SCENARIOS.keys()))
    run_scenario(provider, scenario_key)


if __name__ == "__main__":
    main()
