"""
Bestiaire des ennemis.

Chaque fiche definit les PV/endurance/magie maximum d'un ennemi ainsi que sa force et
sa faiblesse cachees (jamais transmises au LLM ni affichees au joueur : elles ne se
decouvrent qu'en observant les degats infliges au fil des combats).

"attack" : fourchette (min, max) des degats d'une riposte de l'ennemi, avant le facteur
de fatigue (combat.py). C'est elle qui differencie la menace reelle des ennemis — le
joueur a 100 PV : un gobelin l'egratigne (9-15), le gardien du pont le broie (24-36).

"finisher" (optionnel) : la mise a mort cachee de la creature — une faille intrinseque
qui, exploitee correctement, abat l'ennemi sur-le-champ, a tout moment du combat,
SANS jet de de (la connaissance de la faille EST la recompense, comme une bonne
reponse d'enigme). Meme logique que les enigmes : la solution vit ici dans le code,
le LLM ne fait que le matching semantique de l'action du joueur sur "description" ;
seul l'appel de classification voit cette description (anti-fuite), la narration ne
recoit que "victory_hint" une fois la mise a mort executee. L'indice (le "tell") vit
dans l'intro et la personnalite de la creature — jamais de guess-the-verb aveugle.
Un boss n'a PAS de finisher : c'est un dur a cuire (le gardien du pont), sa voie
intelligente a lui est l'enigme. Progression par la connaissance : le joueur aguerri
qui connait le bestiaire one-shot, le nouveau venu fait le combat complet.
"""

BESTIARY = {
    "troll_des_cavernes": {
        "name": "Troll des cavernes",
        "intro": (
            "Un troll des cavernes surgit devant vous, sa massue prete a s'abattre. Sa "
            "carapace de pierre grise est veinee de fines fissures d'ou sourd une lueur "
            "bleutee."
        ),
        "personality": (
            "brutal et primaire — ne parle jamais, grogne et rugit, frappe avec une force "
            "bestiale ; encaisse les premiers coups sans broncher, puis entre dans une rage "
            "aveugle et incontrôlable quand il est serieusement blesse ; detourne "
            "instinctivement son flanc pour proteger les fissures bleues et luisantes de "
            "sa carapace"
        ),
        "max_hp": 150,
        "max_stamina": 80,
        "max_magic": 20,
        "attack": (18, 28),
        "weakness": "MAGIE",
        "strength": "ENDURANCE",
        "finisher": {
            "id": "frapper_les_fissures",
            "description": (
                "frapper, transpercer ou enfoncer une arme ou un projectile dans les "
                "fissures bleues luisantes de sa carapace de pierre"
            ),
            "victory_hint": (
                "Le coup s'enfonce droit dans une fissure luisante de sa carapace : la "
                "lueur bleue vacille puis s'eteint d'un seul coup, et le colosse se fend "
                "de part en part avant de s'effondrer, inerte."
            ),
        },
    },
    "gobelin_eclaireur": {
        "name": "Gobelin eclaireur",
        "intro": (
            "Un gobelin eclaireur bondit hors des fourres, dague a la main, ses "
            "breloques d'os cliquetant a chacun de ses mouvements."
        ),
        "personality": (
            "rapide et narquois — ricane et lance des provocations en langage gutturral, "
            "cherche a esquiver plutot qu'a encaisser les coups ; devient fuyant et "
            "desespere quand acule, peut tenter de negocier ou de supplier ; agrippe "
            "nerveusement ses gris-gris d'os et recule d'un pas sitot qu'une flamme "
            "s'approche trop pres d'eux"
        ),
        "max_hp": 60,
        "max_stamina": 50,
        "max_magic": 10,
        "attack": (9, 15),
        "weakness": "ENDURANCE",
        "strength": "MAGIE",
        "finisher": {
            "id": "enflammer_les_gris_gris",
            "description": (
                "mettre le feu aux gris-gris, breloques ou trophees d'os du gobelin "
                "avec une flamme (torche, feu, etincelle) — l'action doit porter la "
                "flamme sur ses breloques ; brandir, agiter ou montrer une flamme sans "
                "viser les breloques ne suffit pas"
            ),
            "victory_hint": (
                "La flamme mord les breloques d'os : le gobelin, saisi d'une terreur "
                "superstitieuse absolue, lache tout en hurlant et detale dans les "
                "tenebres sans se retourner — il ne reviendra pas."
            ),
        },
    },
    "golem_de_pierre": {
        "name": "Golem de pierre",
        "intro": (
            "Un golem de pierre se dresse, son corps de roc grincant a chaque mouvement. "
            "Sur son front, une rune gravee luit d'une lumiere reguliere, comme un "
            "battement de coeur."
        ),
        "personality": (
            "silencieux et implacable — aucune emotion, aucune parole, mouvements lents "
            "mais inexorables comme une maree de roc ; indifferent aux blessures legeres, "
            "mais ses craquelures s'elargissent et ses deplacements ralentissent a mesure "
            "qu'il s'affaiblit ; la rune de son front pulse plus vite quand il porte un "
            "coup"
        ),
        "max_hp": 170,
        "max_stamina": 40,
        "max_magic": 60,
        "attack": (20, 30),
        "weakness": "MAGIE",
        "strength": "ENDURANCE",
        "finisher": {
            "id": "detruire_la_rune",
            "description": (
                "marteler, rayer, effacer ou detruire la rune gravee qui luit sur le "
                "front du golem"
            ),
            "victory_hint": (
                "La rune du front se raye et s'efface sous le coup : la lumiere de ses "
                "craquelures s'eteint comme une bougie soufflee, et le golem se fige en "
                "pleine posture, redevenu pierre morte."
            ),
        },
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
            "silencieux et methodique quand il est serieusement blesse ; une masse "
            "impossible a deplacer ou a desequilibrer — toute tentative de le faire "
            "chuter ou de le surprendre par une ruse se brise sur son calme de pierre"
        ),
        # Pas de "finisher" : c'est LE boss du jeu, un dur a cuire sans faille — sa
        # voie intelligente est l'enigme (le combat lui-meme est evitable).
        "max_hp": 200,
        "max_stamina": 90,
        "max_magic": 40,
        "attack": (24, 36),
        "weakness": "MAGIE",
        "strength": "ENDURANCE",
    },
    "dernier_archiviste": {
        "name": "Dernier Archiviste",
        "intro": (
            "Le Dernier Archiviste se leve d'entre les steles, silhouette spectrale "
            "drapee de robes d'erudit, deux braises pales en guise de regard."
        ),
        "personality": (
            "erudit et las — spectre digne du dernier maitre d'un ordre efface par "
            "les siecles, parle d'une voix posee et cite les preceptes de son ordre ; "
            "combat par serment, sans haine, avec la precision d'un maitre d'armes "
            "qui a eu des siecles pour s'exercer ; sa trame spectrale n'offre aucune "
            "prise — nul organe, nul talisman, nul point faible a exploiter, seule "
            "l'usure peut en venir a bout ; devient d'une froideur cinglante quand il "
            "est serieusement blesse"
        ),
        # Pas de "finisher" : troisieme boss du jeu (lantre_du_golem), un dur a
        # cuire sans faille — sa voie intelligente est l'enigme du temps (le combat
        # est evitable). Calibre par simulation (2026-07-15).
        "max_hp": 190,
        "max_stamina": 40,
        "max_magic": 90,
        "attack": (22, 34),
        "weakness": "MAGIE",
        "strength": "ENDURANCE",
    },
    "doyenne_des_profondeurs": {
        "name": "Doyenne des profondeurs",
        "intro": (
            "La Doyenne des profondeurs se deploie de toute sa masse, creature "
            "immense a la peau pale comme la roche nue, ses yeux scelles depuis des "
            "siecles. Elle penche la tete vers le son de vos pas."
        ),
        "personality": (
            "ancienne et aveugle — lit le monde par l'ouie, penche sa tete immense "
            "pour ecouter chaque geste, chaque souffle ; parle d'une voix douce et "
            "lente qui emplit la caverne ; garde le tresor par devoir de memoire, "
            "sans colere ni cruaute, et honore ceux qui ecoutent le monde ; devient "
            "d'une precision effrayante quand elle est serieusement blessee — le "
            "combat se resserre autour du moindre bruit ; aucune ruse ni feinte ne "
            "trompe son oreille, et sa masse ancienne ne cede a aucune prise"
        ),
        # Pas de "finisher" : second boss du jeu (sous le gardien du pont), une
        # dure a cuire sans faille — sa voie intelligente est l'enigme de l'echo
        # (le combat est evitable). Calibree par simulation (2026-07-15) : seule,
        # ~13 % de morts profil avise, entre le troll (9 %) et le gardien (18 %).
        "max_hp": 180,
        "max_stamina": 70,
        "max_magic": 60,
        "attack": (21, 32),
        "weakness": "MAGIE",
        "strength": "ENDURANCE",
    },
    "bandit_des_trois_chemins": {
        "name": "Bandit des trois chemins",
        "intro": "Un bandit surgit de derriere un rocher, lame courte au poing et sourire mauvais.",
        "personality": (
            "arrogant et calculateur — provoque verbalement, jauge son adversaire avec un "
            "sourire mauvais ; adopte un ton suppliant ou menacant selon la situation, "
            "n'hesite pas a ruser ou a feindre la faiblesse pour reprendre l'avantage ; "
            "se bat le dos au vide sans jamais y penser, trop occupe a parader"
        ),
        "max_hp": 90,
        "max_stamina": 60,
        "max_magic": 30,
        "attack": (13, 20),
        "weakness": "MAGIE",
        "strength": "ENDURANCE",
        # Finisher environnemental de fait : le bandit n'apparait que sur le pont
        # (lembuscade_du_pont) — le jour ou il ressurgit ailleurs, prevoir un
        # "finisher_override" par scene (meme patron que "intro_override").
        "finisher": {
            "id": "basculer_dans_le_vide",
            "description": (
                "faire passer le bandit par-dessus le bord du pont ou les cordes pour "
                "qu'il tombe dans le ravin ou dans le vide — l'action doit "
                "explicitement l'envoyer dans le vide (le bousculer, le plaquer ou le "
                "pousser vers autre chose qu'au-dela du bord ne suffit pas)"
            ),
            "victory_hint": (
                "Le bandit bascule par-dessus les cordes du pont, son cri aussitot "
                "avale par le grondement du torrent, et disparait dans les brumes du "
                "ravin."
            ),
        },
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
        "finisher": template.get("finisher"),
    }
