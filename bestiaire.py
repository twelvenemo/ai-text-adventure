"""
Bestiaire des ennemis.

Chaque fiche definit les PV/endurance/magie maximum d'un ennemi ainsi que sa force et
sa faiblesse cachees (jamais transmises au LLM ni affichees au joueur : elles ne se
decouvrent qu'en observant les degats infliges au fil des combats).

"attack" : fourchette (min, max) des degats d'une riposte de l'ennemi, avant le facteur
de fatigue (combat.py). C'est elle qui differencie la menace reelle des ennemis — le
joueur a 100 PV : un gobelin l'egratigne (9-15), le gardien du pont le broie (24-36).
"""

BESTIARY = {
    "troll_des_cavernes": {
        "name": "Troll des cavernes",
        "intro": "Un troll des cavernes surgit devant vous, sa massue prete a s'abattre.",
        "personality": (
            "brutal et primaire — ne parle jamais, grogne et rugit, frappe avec une force "
            "bestiale ; encaisse les premiers coups sans broncher, puis entre dans une rage "
            "aveugle et incontrôlable quand il est serieusement blesse"
        ),
        "max_hp": 150,
        "max_stamina": 80,
        "max_magic": 20,
        "attack": (18, 28),
        "weakness": "MAGIE",
        "strength": "ENDURANCE",
    },
    "gobelin_eclaireur": {
        "name": "Gobelin eclaireur",
        "intro": "Un gobelin eclaireur bondit hors des fourres, dague a la main.",
        "personality": (
            "rapide et narquois — ricane et lance des provocations en langage gutturral, "
            "cherche a esquiver plutot qu'a encaisser les coups ; devient fuyant et "
            "desespere quand acule, peut tenter de negocier ou de supplier"
        ),
        "max_hp": 60,
        "max_stamina": 50,
        "max_magic": 10,
        "attack": (9, 15),
        "weakness": "ENDURANCE",
        "strength": "MAGIE",
    },
    "golem_de_pierre": {
        "name": "Golem de pierre",
        "intro": "Un golem de pierre se dresse, son corps de roc grincant a chaque mouvement.",
        "personality": (
            "silencieux et implacable — aucune emotion, aucune parole, mouvements lents "
            "mais inexorables comme une maree de roc ; indifferent aux blessures legeres, "
            "mais ses craquelures s'elargissent et ses deplacements ralentissent a mesure "
            "qu'il s'affaiblit"
        ),
        "max_hp": 170,
        "max_stamina": 40,
        "max_magic": 60,
        "attack": (20, 30),
        "weakness": "MAGIE",
        "strength": "ENDURANCE",
    },
    "gardien_du_pont": {
        "name": "Gardien du pont",
        "intro": (
            "Le gardien du pont se dresse de toute sa hauteur, ogre ancien a la peau "
            "grise comme la pierre, et fait trembler les planches sous son pas."
        ),
        "personality": (
            "ancien et solennel — un ogre colossal qui parle lentement, d'une voix "
            "rocailleuse, et respecte les regles de son epreuve plus que tout ; ne "
            "combat ni par haine ni par faim mais par devoir, sans cruaute et sans "
            "pitie ; salue les beaux coups d'un grognement approbateur et devient "
            "silencieux et methodique quand il est serieusement blesse"
        ),
        "max_hp": 200,
        "max_stamina": 90,
        "max_magic": 40,
        "attack": (24, 36),
        "weakness": "MAGIE",
        "strength": "ENDURANCE",
    },
    "bandit_des_trois_chemins": {
        "name": "Bandit des trois chemins",
        "intro": "Un bandit surgit de derriere un rocher, lame courte au poing et sourire mauvais.",
        "personality": (
            "arrogant et calculateur — provoque verbalement, jauge son adversaire avec un "
            "sourire mauvais ; adopte un ton suppliant ou menacant selon la situation, "
            "n'hesite pas a ruser ou a feindre la faiblesse pour reprendre l'avantage"
        ),
        "max_hp": 90,
        "max_stamina": 60,
        "max_magic": 30,
        "attack": (13, 20),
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
        "personality": template["personality"],
        "hp": template["max_hp"],
        "max_hp": template["max_hp"],
        "stamina": template["max_stamina"],
        "max_stamina": template["max_stamina"],
        "magic": template["max_magic"],
        "max_magic": template["max_magic"],
        "attack": template["attack"],
        "weakness": template["weakness"],
        "strength": template["strength"],
    }
