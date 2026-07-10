"""
Bestiaire des ennemis.

Chaque fiche definit les PV/endurance/magie maximum d'un ennemi ainsi que sa force et
sa faiblesse cachees (jamais transmises au LLM ni affichees au joueur : elles ne se
decouvrent qu'en observant les degats infliges au fil des combats).
"""

BESTIARY = {
    "troll_des_cavernes": {
        "name": "Troll des cavernes",
        "intro": "Un troll des cavernes surgit devant vous, sa massue prete a s'abattre.",
        "max_hp": 150,
        "max_stamina": 80,
        "max_magic": 20,
        "weakness": "MAGIE",
        "strength": "ENDURANCE",
    },
    "gobelin_eclaireur": {
        "name": "Gobelin eclaireur",
        "intro": "Un gobelin eclaireur bondit hors des fourres, dague a la main.",
        "max_hp": 60,
        "max_stamina": 50,
        "max_magic": 10,
        "weakness": "ENDURANCE",
        "strength": "MAGIE",
    },
    "golem_de_pierre": {
        "name": "Golem de pierre",
        "intro": "Un golem de pierre se dresse, son corps de roc grincant a chaque mouvement.",
        "max_hp": 170,
        "max_stamina": 40,
        "max_magic": 60,
        "weakness": "MAGIE",
        "strength": "ENDURANCE",
    },
    "bandit_des_trois_chemins": {
        "name": "Bandit des trois chemins",
        "intro": "Un bandit surgit de derriere un rocher, lame courte au poing et sourire mauvais.",
        "max_hp": 90,
        "max_stamina": 60,
        "max_magic": 30,
        "weakness": "MAGIE",
        "strength": "ENDURANCE",
    },
}


def make_enemy(key: str) -> dict:
    """Instancie un ennemi de combat (stats pleines) a partir de sa fiche bestiaire."""
    template = BESTIARY[key]
    return {
        "key": key,
        "name": template["name"],
        "intro": template["intro"],
        "hp": template["max_hp"],
        "max_hp": template["max_hp"],
        "stamina": template["max_stamina"],
        "max_stamina": template["max_stamina"],
        "magic": template["max_magic"],
        "max_magic": template["max_magic"],
        "weakness": template["weakness"],
        "strength": template["strength"],
    }
