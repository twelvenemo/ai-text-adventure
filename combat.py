"""
Moteur de resolution de combat, deterministe.

Le LLM classe l'action et l'evalue qualitativement (categorie, intensite, type de
ressource, resultat du jet) ; ce module applique seul les formules de degats et gere
les jauges de PV/endurance/magie. Les forces et faiblesses des ennemis restent
invisibles au joueur : seuls les nombres de degats resultants les laissent transparaitre.
"""

import random

# Degats infliges a l'ennemi = pourcentage aleatoire de ses PV max, selon l'intensite.
INTENSITY_DAMAGE_PERCENT = {
    "FAIBLE": (0.10, 0.18),
    "MOYEN": (0.25, 0.40),
    "FORT": (0.40, 0.65),
}
ROLL_MULTIPLIER = {"REUSSITE": 1.0, "PARTIEL": 0.6, "ECHEC": 0.0}
WEAKNESS_MULTIPLIER = 1.7
STRENGTH_MULTIPLIER = 0.5

# Cout en endurance/magie d'une action, croissant avec l'intensite : plus une action
# frappe fort, plus elle coute cher (regle de conception explicite du projet).
RESOURCE_COST = {"FAIBLE": 8, "MOYEN": 18, "FORT": 35}
INTENSITY_ORDER = ["FORT", "MOYEN", "FAIBLE"]

POTION_RESTORE = {"REUSSITE": 45, "PARTIEL": 20, "ECHEC": 0}

ENEMY_COUNTER_RANGE = (8, 18)
ENEMY_COUNTER_MIN_FACTOR = 0.4  # meme epuise, l'ennemi garde un minimum de mordant
ENEMY_COUNTER_RESOURCE_COST = 12  # endurance/magie que l'ennemi consomme a chaque riposte
DEFEND_MITIGATION = 0.5  # reduction des degats subis au tour suivant un DEFEND reussi

OFFENSIVE_CATEGORIES = ("ATTACK", "USE_ITEM")


def _pool_key(resource_type: str) -> str:
    return "stamina" if resource_type == "ENDURANCE" else "magic"


def _spend_resource(player: dict, resource_type: str, intensity: str):
    """Deduit le cout de l'intensite demandee, en la degradant si la jauge est trop
    basse. Renvoie l'intensite effectivement jouee, ou None si epuisement total
    (meme le cout FAIBLE est hors de portee)."""
    pool_key = _pool_key(resource_type)
    start = INTENSITY_ORDER.index(intensity)
    for candidate in INTENSITY_ORDER[start:]:
        cost = RESOURCE_COST[candidate]
        if player[pool_key] >= cost:
            player[pool_key] -= cost
            return candidate
    return None


def _damage_to_enemy(enemy: dict, intensity: str, resource_type: str, roll_outcome: str) -> int:
    low, high = INTENSITY_DAMAGE_PERCENT[intensity]
    raw = random.uniform(low, high) * enemy["max_hp"]
    if resource_type == enemy["weakness"]:
        raw *= WEAKNESS_MULTIPLIER
    elif resource_type == enemy["strength"]:
        raw *= STRENGTH_MULTIPLIER
    raw *= ROLL_MULTIPLIER[roll_outcome]
    return round(raw)


def _enemy_counter_attack(enemy: dict) -> int:
    """L'ennemi riposte en puisant dans son endurance puis sa magie ; plus il est
    fatigue, plus son coup faiblit (jamais en dessous d'un plancher)."""
    pool_key = "stamina" if enemy["stamina"] > 0 else ("magic" if enemy["magic"] > 0 else None)
    if pool_key is None:
        factor = ENEMY_COUNTER_MIN_FACTOR
    else:
        fraction = enemy[pool_key] / enemy["max_" + pool_key]
        factor = max(ENEMY_COUNTER_MIN_FACTOR, fraction)
        enemy[pool_key] = max(0, enemy[pool_key] - ENEMY_COUNTER_RESOURCE_COST)
    base = random.randint(*ENEMY_COUNTER_RANGE)
    return round(base * factor)


def resolve_action(
    player: dict, enemy: dict, action_category: str, intensity: str, resource_type: str, roll_outcome: str
) -> dict:
    """Met a jour player/enemy en place et renvoie un resume du tour pour l'affichage."""
    effective_intensity = intensity
    resource_note = None
    enemy_dmg = 0
    player_dmg = 0
    defended_next = False

    if action_category == "USE_POTION":
        pool_key = _pool_key(resource_type)
        restored = POTION_RESTORE[roll_outcome]
        player[pool_key] = min(player["max_" + pool_key], player[pool_key] + restored)
        resource_note = f"+{restored} {pool_key}" if restored else "potion gaspillee (echec)"

    elif action_category == "INVALID_ACTION":
        # Un tour gaspille sur une action hors-contexte/absurde n'immobilise pas
        # l'ennemi pour autant : il profite du tour perdu pour attaquer. Aucun cout de
        # ressource, aucun degat inflige (le joueur n'a rien tente de valable).
        player_dmg = _enemy_counter_attack(enemy)

    else:
        if resource_type != "AUCUN":
            effective_intensity = _spend_resource(player, resource_type, intensity)
            if effective_intensity is None:
                resource_note = "epuisement : ressource insuffisante, action ratee"
                roll_outcome = "ECHEC"
                effective_intensity = intensity
            elif effective_intensity != intensity:
                resource_note = f"action degradee en {effective_intensity} (ressource limitee)"

        if action_category in OFFENSIVE_CATEGORIES:
            enemy_dmg = _damage_to_enemy(enemy, effective_intensity, resource_type, roll_outcome)
            if roll_outcome != "REUSSITE":
                player_dmg = _enemy_counter_attack(enemy)
        elif action_category == "DEFEND":
            if roll_outcome == "REUSSITE":
                defended_next = True
            else:
                player_dmg = _enemy_counter_attack(enemy)
                if roll_outcome == "PARTIEL":
                    player_dmg = round(player_dmg * 0.5)
        elif action_category in ("FLEE", "TALK"):
            if roll_outcome == "PARTIEL":
                player_dmg = round(_enemy_counter_attack(enemy) * 0.5)
            elif roll_outcome == "ECHEC":
                player_dmg = _enemy_counter_attack(enemy)

    if player.get("defended"):
        player_dmg = round(player_dmg * DEFEND_MITIGATION)

    player["hp"] = max(0, player["hp"] - player_dmg)
    enemy["hp"] = max(0, enemy["hp"] - enemy_dmg)
    player["defended"] = defended_next

    if player["hp"] <= 0:
        trigger = "defeat"
    elif enemy["hp"] <= 0:
        trigger = "victory"
    elif action_category == "FLEE" and roll_outcome in ("REUSSITE", "PARTIEL"):
        trigger = "flee"
    else:
        trigger = "none"

    return {
        "enemy_dmg": enemy_dmg,
        "player_dmg": player_dmg,
        "effective_intensity": effective_intensity,
        "resource_note": resource_note,
        "next_scene_trigger": trigger,
    }
