"""
Scenarios : chaque scenario est un graphe de scenes reutilisables, adressees par
identifiant — comme les paragraphes numerotes d'un "livre dont vous etes le heros".
Chaque scene declare vers quelle(s) scene(s) suivante(s) elle mene SELON SON ISSUE :
un echec ne mene pas forcement au meme endroit qu'une reussite.

Structure d'un scenario :
{
    "start": "<id de la scene de depart>",
    "scenes": {
        "<id>": { ... definition de scene ..., "transitions": {"<issue>": "<id ou fin>"} },
        ...
    },
}

Types de scene (briques reutilisables, adressees par id) :
- "narration" : pur moment narratif (ouverture, transition, epilogue), sans appel LLM
                ni jauge modifiee. Affiche "text" et attend une touche pour continuer.
                Issue unique : continue. Sert a donner un vrai debut et une vraie fin a
                chaque scenario sans le cout (latence/tokens) d'un appel LLM la ou il
                n'apporte rien.
- "narrative" : moment hors combat (obstacle, enigme, dialogue), resolu par un appel
                LLM leger. Issues : REUSSITE, PARTIEL, ECHEC (defeat est implicite si la
                penalite fait tomber les PV a 0). "reward"/"penalty"/"resolution" comme
                avant (voir REGLES_JEU.md).
- "combat"    : affrontement contre un ennemi du bestiaire ("enemy_key" optionnelle,
                sinon ennemi tire au hasard). Issues : victory, flee (defeat est
                implicite, voir plus bas). "intro_override" (optionnel) remplace le
                texte d'intro par defaut de l'ennemi (utile pour rejouer le meme ennemi
                dans un contexte different, ex: une embuscade suite a un echec ailleurs,
                ou une meme creature dans une autre histoire).
- "rest"      : restauration deterministe (aucun appel LLM). Issue unique : continue.

"image" (reserve, toujours None pour l'instant) : emplacement prevu pour une future
reference d'illustration par scene, quand la surcouche graphique sera ajoutee — avoir
des scenes identifiees par id (plutot que par position dans une liste) est ce qui rend
cette extension possible sans nouvelle migration.

Fins de scenario — valeurs speciales de transition, jamais des ids de scene :
- END_VICTORY : le scenario est termine avec succes.
- END_DEFEAT  : le joueur est vaincu (PV a 0, quelle qu'en soit la cause). Une scene
                n'a pas besoin de declarer explicitement "defeat" dans ses transitions :
                le moteur (main.py) applique cette fin par defaut si l'issue est
                "defeat" et qu'aucune transition specifique n'est definie.
- END_FLEE    : le joueur quitte les lieux (fuite reussie en combat).

Chaque scenario a un debut (une scene "narration" d'ouverture qui pose le contexte),
un deroule (obstacles et combats, avec au moins un embranchement qui divergent selon
l'issue) et une fin (une scene "narration" d'epilogue avant la victoire finale).

Ajouter un scenario ou un embranchement = ajouter/relier des entrees ici ; aucun
changement de code n'est necessaire.
"""

END_VICTORY = "__victoire__"
END_DEFEAT = "__defaite__"
END_FLEE = "__fuite__"


def scene_image_path(scenario_key: str, scene_id: str, scene: dict) -> str:
    """Chemin (relatif a static/images/) de l'illustration d'une scene : celui fixe
    explicitement via le champ "image" de la scene, ou la convention par defaut
    "<scenario_key>/<scene_id>.png" sinon. Utilise par l'interface web (app.py) et par
    le generateur d'images de substitution (generate_placeholders.py)."""
    return scene.get("image") or f"{scenario_key}/{scene_id}.png"

SCENARIOS = {
    "les_cavernes_oubliees": {
        "start": "intro",
        "scenes": {
            "intro": {
                "type": "narration",
                "text": (
                    "La legende raconte qu'un tresor oublie dort au coeur des Cavernes "
                    "Oubliees, garde par des creatures que plus personne n'a affrontees et "
                    "survecu pour le raconter. Carte en main, vous vous tenez devant l'entree "
                    "beante, decide a decouvrir la verite."
                ),
                "image": None,
                "transitions": {"continue": "eboulement"},
            },
            "eboulement": {
                "type": "narrative",
                "text": (
                    "L'entree des Cavernes Oubliees est bloquee par un eboulement recent. "
                    "De la roche instable menace de ceder au moindre faux pas."
                ),
                "resolution": "jugement",
                "image": None,
                "reward": {"resource": "stamina", "amount": 15},
                "penalty": {"amount": 10},
                "transitions": {"REUSSITE": "gobelin", "PARTIEL": "gobelin", "ECHEC": "chemin_parallele"},
            },
            "gobelin": {
                "type": "combat",
                "enemy_key": "gobelin_eclaireur",
                "intro_override": (
                    "A peine le passage degage, un gobelin eclaireur surgit de l'obscurite du "
                    "boyau nouvellement ouvert, dague au poing, visiblement derange par le "
                    "vacarme de l'eboulement."
                ),
                "image": None,
                "transitions": {"victory": "repos", "flee": END_FLEE},
            },
            "chemin_parallele": {
                "type": "narration",
                "text": (
                    "Impossible de degager assez de roche pour se frayer un passage. Vous "
                    "reperez cependant une fissure plus etroite un peu plus loin : un passage "
                    "naturel qui contourne l'eboulement, au prix d'une progression plus lente "
                    "et hasardeuse a travers la roche."
                ),
                "image": None,
                "transitions": {"continue": "gobelin_embuscade"},
            },
            "gobelin_embuscade": {
                "type": "combat",
                "enemy_key": "gobelin_eclaireur",
                "intro_override": (
                    "Le passage etroit debouche brusquement dans une petite galerie. Surpris "
                    "par votre arrivee inattendue, un gobelin eclaireur degaine sa dague avant "
                    "que vous ayez pu reprendre vos reperes."
                ),
                "image": None,
                "transitions": {"victory": "repos", "flee": END_FLEE},
            },
            "repos": {
                "type": "rest",
                "text": "Une alcove tranquille vous permet de reprendre votre souffle.",
                "restore_fraction": 0.5,
                "image": None,
                "transitions": {"continue": "corridor_piege"},
            },
            "corridor_piege": {
                "type": "narrative",
                "text": (
                    "Un long corridor s'enfonce dans l'obscurite. Des dalles legerement "
                    "surelevees trahissent la presence d'un piege ancien et mortel : mieux vaut "
                    "le contourner ou bondir par-dessus que de marcher droit dessus."
                ),
                "resolution": "jugement",
                "image": None,
                "reward": {"resource": "magic", "amount": 15},
                # Piege reellement mortel si declenche (marcher dessus sans le contourner/sauter
                # par-dessus) : forte perte de PV, potentiellement fatale si le joueur est deja
                # blesse (le combat contre le gobelin peut avoir entame ses PV avant d'arriver
                # ici). PARTIEL applique la moitie (voir apply_narrative_outcome).
                "penalty": {"amount": 80},
                "transitions": {"REUSSITE": "coffre", "PARTIEL": "coffre", "ECHEC": "coffre"},
            },
            "coffre": {
                "type": "narrative",
                "text": (
                    "Au fond d'une galerie, un vieux coffre est scelle par une rune qui luit "
                    "faiblement. A l'interieur, a travers l'entrebaillement, une lueur bleutee "
                    "pulse doucement — une arme ancienne, gravee de symboles arcaniques, semble "
                    "attendre d'etre reclamee. L'ouvrir de force ou tenter de dejouer la rune ?"
                ),
                "resolution": "jugement",
                "image": None,
                "reward": {"resource": "magic", "amount": 20},
                "penalty": {"amount": 15},
                "transitions": {
                    "REUSSITE": "troll",
                    "PARTIEL": "troll",
                    "ECHEC": "troll_embuscade",
                },
            },
            "troll": {
                "type": "combat",
                "enemy_key": "troll_des_cavernes",
                "image": None,
                "transitions": {"victory": "epilogue", "flee": END_FLEE},
            },
            "troll_embuscade": {
                "type": "combat",
                "enemy_key": "troll_des_cavernes",
                "intro_override": (
                    "La rune du coffre explose en un eclat de lumiere aveuglant : le vacarme "
                    "reveille le troll des cavernes qui dormait tout pres, desormais furieux "
                    "d'avoir ete tire de son sommeil."
                ),
                "image": None,
                "transitions": {"victory": "epilogue", "flee": END_FLEE},
            },
            "epilogue": {
                "type": "narration",
                "text": (
                    "Le silence retombe sur la caverne. Le tresor des Cavernes Oubliees est "
                    "enfin entre vos mains — la legende disait vrai, et vous avez survecu pour "
                    "la raconter a votre tour."
                ),
                "image": None,
                "transitions": {"continue": END_VICTORY},
            },
        },
    },
    "lantre_du_golem": {
        "start": "intro",
        "scenes": {
            "intro": {
                "type": "narration",
                "text": (
                    "Un ancien temple englouti sous la roche abriterait, dit-on, le dernier "
                    "gardien de pierre d'un ordre disparu depuis des siecles. Vous descendez "
                    "les marches humides qui menent a son antre, en quete de son secret."
                ),
                "image": None,
                "transitions": {"continue": "couloir_effondre"},
            },
            "couloir_effondre": {
                "type": "narrative",
                "text": (
                    "Le couloir menant au temple s'est partiellement effondre. Il faut trouver "
                    "un chemin a travers les gravats sans se retrouver bloque ni se blesser."
                ),
                "resolution": "jugement",
                "image": None,
                "reward": {"resource": "stamina", "amount": 15},
                "penalty": {"amount": 10},
                "transitions": {"REUSSITE": "porte", "PARTIEL": "porte", "ECHEC": "porte"},
            },
            "porte": {
                "type": "narrative",
                "text": (
                    "Une porte de pierre gravee de symboles anciens se dresse devant vous. "
                    "Un mecanisme semble pouvoir l'ouvrir, ou la forcer."
                ),
                "resolution": "jugement",
                "image": None,
                "reward": {"resource": "stamina", "amount": 15},
                "penalty": {"amount": 10},
                "transitions": {
                    "REUSSITE": "golem",
                    "PARTIEL": "golem",
                    "ECHEC": "golem_embuscade",
                },
            },
            "golem": {
                "type": "combat",
                "enemy_key": "golem_de_pierre",
                "image": None,
                "transitions": {"victory": "epilogue", "flee": END_FLEE},
            },
            "golem_embuscade": {
                "type": "combat",
                "enemy_key": "golem_de_pierre",
                "intro_override": (
                    "En forcant la porte, vous declenchez un mecanisme : le golem de pierre "
                    "se reveille et vous charge avant meme que vous ayez repris vos esprits."
                ),
                "image": None,
                "transitions": {"victory": "epilogue", "flee": END_FLEE},
            },
            "epilogue": {
                "type": "narration",
                "text": (
                    "Le golem s'effondre dans un dernier grincement de pierre. Au centre du "
                    "temple, le secret de l'ordre disparu vous attend enfin, intact apres "
                    "toutes ces siecles de silence."
                ),
                "image": None,
                "transitions": {"continue": END_VICTORY},
            },
        },
    },
    "lembuscade_du_pont": {
        "start": "intro",
        "scenes": {
            "intro": {
                "type": "narration",
                "text": (
                    "La route vers la capitale passe par un vieux pont suspendu au-dessus "
                    "d'un ravin encaisse. Les voyageurs murmurent que la traversee n'est pas "
                    "aussi tranquille qu'elle en a l'air."
                ),
                "image": None,
                "transitions": {"continue": "corde_fragile"},
            },
            "corde_fragile": {
                "type": "narrative",
                "text": (
                    "Le pont de corde est use, certaines planches manquent et les cordages "
                    "s'effilochent. Le traverser demande une technique sure, pas de la force."
                ),
                "resolution": "jugement",
                "image": None,
                "reward": {"resource": "stamina", "amount": 15},
                "penalty": {"amount": 10},
                "transitions": {"REUSSITE": "embuscade", "PARTIEL": "embuscade", "ECHEC": "embuscade"},
            },
            "embuscade": {
                "type": "combat",
                "enemy_key": "bandit_des_trois_chemins",
                "image": None,
                "transitions": {"victory": "epilogue", "flee": END_FLEE},
            },
            "epilogue": {
                "type": "narration",
                "text": (
                    "Le bandit gît vaincu pres des planches du pont. La voie vers la capitale "
                    "est de nouveau libre, et vous pouvez enfin reprendre votre route."
                ),
                "image": None,
                "transitions": {"continue": END_VICTORY},
            },
        },
    },
    "la_ruse_du_gobelin": {
        "start": "intro",
        "scenes": {
            "intro": {
                "type": "narration",
                "text": (
                    "Un gobelin eclaireur a derobe l'heirloom sacre du village pendant la "
                    "nuit et s'est enfui vers la foret voisine. Les anciens vous chargent de "
                    "le retrouver avant qu'il ne disparaisse pour de bon."
                ),
                "image": None,
                "transitions": {"continue": "piste_forestiere"},
            },
            "piste_forestiere": {
                "type": "narrative",
                "text": (
                    "Des traces se faufilent a travers les broussailles denses. Suivre la "
                    "bonne piste demande de lire correctement les indices laisses au sol."
                ),
                "resolution": "jugement",
                "image": None,
                "reward": {"resource": "magic", "amount": 15},
                "penalty": {"amount": 10},
                "transitions": {
                    "REUSSITE": "confrontation",
                    "PARTIEL": "confrontation",
                    "ECHEC": "confrontation_surprise",
                },
            },
            "confrontation": {
                "type": "combat",
                "enemy_key": "gobelin_eclaireur",
                "intro_override": (
                    "Vous rattrapez le gobelin voleur dans une clairiere. Acculé, il degaine sa "
                    "dague, pret a defendre son butin."
                ),
                "image": None,
                "transitions": {"victory": "epilogue", "flee": END_FLEE},
            },
            "confrontation_surprise": {
                "type": "combat",
                "enemy_key": "gobelin_eclaireur",
                "intro_override": (
                    "Vous perdez la piste un instant de trop : le gobelin voleur vous a "
                    "reperes le premier et bondit d'un fourre pour vous prendre de vitesse."
                ),
                "image": None,
                "transitions": {"victory": "epilogue", "flee": END_FLEE},
            },
            "epilogue": {
                "type": "narration",
                "text": (
                    "L'heirloom du village retrouve enfin sa place. Les anciens vous accueillent "
                    "en heros, et le gobelin voleur ne troublera plus la region de sitot."
                ),
                "image": None,
                "transitions": {"continue": END_VICTORY},
            },
        },
    },
}
