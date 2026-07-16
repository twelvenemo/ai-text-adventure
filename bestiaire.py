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
    "fossoyeur_pendu": {
        "name": "Fossoyeur pendu",
        "intro": (
            "Le fossoyeur pendu se dresse entre les tombes, la peau grise de terre, sa "
            "pelle serree comme une arme. A son cou pend encore la corde de chanvre qui "
            "l'a etrangle — sa main libre la ramene sans cesse contre sa poitrine, loin "
            "de toute prise."
        ),
        "personality": (
            "muet et methodique — un revenant qui continue sa besogne comme si la mort "
            "n'etait qu'un contretemps ; ne parle jamais, seul un souffle rauque passe "
            "par sa gorge broyee ; frappe avec la regularite d'un homme qui creuse, "
            "sans hate ni colere ; ignore la douleur, mais protege d'instinct la corde "
            "qui pend a son cou, la ramenant contre sa poitrine des qu'une main ou une "
            "lame s'en approche"
        ),
        "max_hp": 100,
        "max_stamina": 60,
        "max_magic": 10,
        "attack": (14, 22),
        "weakness": "ENDURANCE",
        "strength": "MAGIE",
        "finisher": {
            "id": "serrer_la_corde",
            "description": (
                "agripper, tirer ou serrer la corde de chanvre qui pend au cou du "
                "fossoyeur — l'action doit saisir la corde elle-meme ; frapper ou "
                "trancher le cou sans passer par la corde ne suffit pas"
            ),
            "victory_hint": (
                "Les doigts se referment sur la corde de chanvre et tirent d'un coup "
                "sec : le fossoyeur se cabre, retrouve un instant la danse de sa "
                "pendaison, puis s'affaisse en travers de ses tombes, definitivement "
                "immobile."
            ),
        },
    },
    "goule_du_charnier": {
        "name": "Goule du charnier",
        "intro": (
            "Une goule du charnier se coule hors de l'ombre, echine tordue, doigts "
            "trop longs termines de griffes noires. Elle avance par crochets prudents, "
            "en decrivant un large detour pour eviter le benitier de pierre — ses "
            "naseaux fument a l'approche de l'eau qui y dort."
        ),
        "personality": (
            "affamee et rampante — glousse et renifle, tourne autour de sa proie par "
            "crochets brusques, cherche les chairs plutot que le combat ; s'enhardit "
            "des que sa proie saigne ; couarde face au sacre : recule en sifflant "
            "devant tout ce qui est sanctifie, et ses chairs fument a l'approche de "
            "l'eau benite du benitier, qu'elle garde toujours a bonne distance"
        ),
        "max_hp": 130,
        "max_stamina": 70,
        "max_magic": 15,
        "attack": (16, 25),
        "weakness": "MAGIE",
        "strength": "ENDURANCE",
        # Finisher environnemental de fait : la goule n'apparait que dans la nef de la
        # chapelle de Morteroche (les_brumes_de_morteroche), ou trone le benitier — le
        # jour ou elle ressurgit ailleurs, prevoir un "finisher_override" par scene
        # (meme patron que "intro_override").
        "finisher": {
            "id": "eau_benite",
            "description": (
                "asperger la goule avec l'eau benite du benitier, la lui jeter dessus "
                "ou l'y plonger — l'action doit porter l'eau benite sur elle ; "
                "brandir le benitier, la menacer ou l'acculer vers lui sans que l'eau "
                "la touche ne suffit pas"
            ),
            "victory_hint": (
                "L'eau benite mord ses chairs comme une braise : la goule s'embrase "
                "d'une flamme pale et sans chaleur, se tord en hurlant entre les bancs "
                "renverses et s'effondre en cendres grises."
            ),
        },
    },
    "dame_de_la_veillee": {
        "name": "Dame de la Veillee",
        "intro": (
            "La Dame de la Veillee se leve d'entre les cierges, haute silhouette "
            "voilee de deuil. Son voile ne laisse deviner aucun visage, et le froid "
            "des tombes s'avance avec elle."
        ),
        "personality": (
            "douce et funebre — derniere ame de Morteroche, restee apres la mort de "
            "tous pour veiller les siens ; parle d'une voix grave et lointaine, sans "
            "hate, comme au chevet d'un mourant ; combat par devoir de veilleuse, "
            "sans haine ni cruaute, comme on ecarte un profanateur ; son voile de "
            "deuil ne cache aucun corps et n'offre aucune prise — nul coeur, nul "
            "visage, nul talisman a atteindre, seule l'usure peut dissiper son "
            "etoffe ; devient d'un calme glacant quand elle est serieusement blessee, "
            "et les cierges se couchent autour d'elle"
        ),
        # Pas de "finisher" : boss du scenario d'horreur (les_brumes_de_morteroche),
        # une dure a cuire sans faille — sa voie intelligente est l'enigme de la peur
        # (le combat est evitable). Calibree entre la doyenne (180) et l'archiviste
        # (190), profil spectral comme l'archiviste (magie haute, endurance basse).
        "max_hp": 185,
        "max_stamina": 50,
        "max_magic": 85,
        "attack": (22, 33),
        "weakness": "MAGIE",
        "strength": "ENDURANCE",
    },
    "ecorche_errant": {
        "name": "Ecorche errant",
        "intro": (
            "Un ecorche errant se dresse dans la boue : un patchwork d'hommes sans "
            "peau, ou les uniformes des deux armees sont cousus a meme les muscles "
            "par un gros fil noir. Une plainte a plusieurs voix sort de ses bouches, "
            "et il se recroqueville d'instinct, comme pour soustraire ses coutures "
            "aux lames."
        ),
        "personality": (
            "informe et gemissant — un choeur de soldats morts gemit par ses bouches "
            "multiples, dans les langues des deux armees ; frappe avec des membres "
            "depareilles, sans technique, par paquets de masse morte ; les coups "
            "s'enfoncent dans ses chairs molles sans paraitre le ralentir ; se "
            "recroqueville pour proteger les grosses coutures de fil noir qui le "
            "retiennent ensemble des qu'une lame s'en approche"
        ),
        "max_hp": 110,
        "max_stamina": 70,
        "max_magic": 10,
        "attack": (15, 23),
        "weakness": "MAGIE",
        "strength": "ENDURANCE",
        "finisher": {
            "id": "trancher_les_coutures",
            "description": (
                "trancher, couper ou tirer le gros fil noir de ses coutures — "
                "l'action doit viser explicitement le fil ou les coutures ; "
                "frapper, taillader ou entailler les chairs (meme des chairs "
                "cousues) sans nommer le fil ou les coutures comme cible ne suffit "
                "pas"
            ),
            "victory_hint": (
                "Le fil noir cede d'un coup sec : les coutures filent une a une "
                "comme une maille qui se defait, et l'ecorche s'eparpille en un "
                "fatras de chairs et d'uniformes qui s'affaisse dans la boue, enfin "
                "immobile et silencieux."
            ),
        },
    },
    "charognard_des_fosses": {
        "name": "Charognard des fosses",
        "intro": (
            "Un charognard des fosses se hisse de son trou a viande, colosse voute "
            "au cuir gris, la gueule encore pleine. Sa panse distendue, tendue a "
            "craquer comme une outre trop pleine, ballotte sous lui — il se redresse "
            "en la tenant haute, hors d'atteinte."
        ),
        "personality": (
            "vorace et jaloux — ne se bat pas par colere mais pour defendre son "
            "garde-manger ; grogne et deglutit la gueule pleine, charge par saccades "
            "pesantes ; ses graisses epaisses etouffent les flammes et amortissent "
            "les chocs ; garde sa panse distendue haute et hors d'atteinte, se "
            "tournant toujours pour l'ecarter des pointes et des lames"
        ),
        "max_hp": 140,
        "max_stamina": 80,
        "max_magic": 5,
        "attack": (17, 26),
        "weakness": "ENDURANCE",
        "strength": "MAGIE",
        "finisher": {
            "id": "crever_la_panse",
            "description": (
                "percer, crever ou eventrer la panse distendue du charognard — "
                "l'action doit porter une pointe ou une lame dans la panse "
                "elle-meme ; frapper son dos, sa tete ou ses membres ne suffit pas"
            ),
            "victory_hint": (
                "La pointe s'enfonce dans la panse tendue a craquer : elle creve "
                "comme une outre pourrie, dans un souffle de gaz et un torrent de "
                "bile et de chairs digerees, et le charognard se vide sur place "
                "avant de s'affaisser dans sa propre fange."
            ),
        },
    },
    "panseuse_des_morts": {
        "name": "Panseuse des morts",
        "intro": (
            "La Panseuse des morts se leve de son ouvrage, haute silhouette au "
            "tablier raidi de sang seche, une aiguille d'os entre les doigts. Elle "
            "vous regarde comme on evalue une blessure."
        ),
        "personality": (
            "lasse et digne — chirurgienne des deux armees restee au chevet du val "
            "depuis vingt ans pour recoudre et veiller ses morts ; parle d'une voix "
            "douce et fatiguee, comme au bord d'un lit de blesse ; combat par "
            "serment envers ses morts, sans haine, avec l'economie de gestes d'une "
            "praticienne qui connait chaque tendon et chaque artere ; son tablier "
            "raidi de sang seche devie les lames comme une cuirasse, et elle n'est "
            "cousue nulle part — nulle faille, nul fil a trancher sur elle, seule "
            "l'usure peut en venir a bout ; devient d'une precision chirurgicale "
            "quand elle est serieusement blessee"
        ),
        # Pas de "finisher" : boss du scenario gore (le_val_des_ecorches), une dure
        # a cuire sans faille — sa voie intelligente est l'enigme du sang (le combat
        # est evitable). Calibree entre l'archiviste (190) et le gardien (200).
        "max_hp": 195,
        "max_stamina": 60,
        "max_magic": 75,
        "attack": (23, 35),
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
