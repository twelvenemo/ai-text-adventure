"""
Bestiaire des ennemis.

Chaque fiche définit les PV/endurance/magie maximum d'un ennemi ainsi que sa force et
sa faiblesse cachées (jamais transmises au LLM ni affichées au joueur : elles ne se
découvrent qu'en observant les dégâts infligés au fil des combats).

"attack" : fourchette (min, max) des dégâts d'une riposte de l'ennemi, avant le facteur
de fatigue (combat.py). C'est elle qui différencie la menace réelle des ennemis — le
joueur a 100 PV : un gobelin l'égratigne (9-15), le gardien du pont le broie (24-36).

"finisher" (optionnel) : la mise à mort cachée de la créature — une faille intrinsèque
qui, exploitée correctement, abat l'ennemi sur-le-champ, à tout moment du combat,
SANS jet de dé (la connaissance de la faille EST la récompense, comme une bonne
réponse d'énigme). Même logique que les énigmes : la solution vit ici dans le code,
le LLM ne fait que le matching sémantique de l'action du joueur sur "description" ;
seul l'appel de classification voit cette description (anti-fuite), la narration ne
reçoit que "victory_hint" une fois la mise à mort exécutée. L'indice (le "tell") vit
dans l'intro et la personnalité de la créature — jamais de guess-the-verb aveugle.
Un boss n'a PAS de finisher : c'est un dur à cuire (le gardien du pont), sa voie
intelligente à lui est l'énigme. Progression par la connaissance : le joueur aguerri
qui connaît le bestiaire one-shot, le nouveau venu fait le combat complet.
"""

BESTIARY = {
    "troll_des_cavernes": {
        "name": "Troll des cavernes",
        "intro": (
            "Un troll des cavernes surgit devant vous, sa massue prête à s'abattre. Sa "
            "carapace de pierre grise est veinée de fines fissures d'où sourd une lueur "
            "bleutée."
        ),
        "personality": (
            "brutal et primaire — ne parle jamais, grogne et rugit, frappe avec une force "
            "bestiale ; encaisse les premiers coups sans broncher, puis entre dans une rage "
            "aveugle et incontrôlable quand il est sérieusement blessé ; détourne "
            "instinctivement son flanc pour protéger les fissures bleues et luisantes de "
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
                "lueur bleue vacille puis s'éteint d'un seul coup, et le colosse se fend "
                "de part en part avant de s'effondrer, inerte."
            ),
        },
    },
    "gobelin_eclaireur": {
        "name": "Gobelin éclaireur",
        "intro": (
            "Un gobelin éclaireur bondit hors des fourrés, dague à la main, ses "
            "breloques d'os cliquetant à chacun de ses mouvements."
        ),
        "personality": (
            "rapide et narquois — ricane et lance des provocations en langage guttural, "
            "cherche à esquiver plutôt qu'à encaisser les coups ; devient fuyant et "
            "désespéré quand acculé, peut tenter de négocier ou de supplier ; agrippe "
            "nerveusement ses gris-gris d'os et recule d'un pas sitôt qu'une flamme "
            "s'approche trop près d'eux"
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
                "mettre le feu aux gris-gris, breloques ou trophées d'os du gobelin "
                "avec une flamme (torche, feu, étincelle) — l'action doit porter la "
                "flamme sur ses breloques ; brandir, agiter ou montrer une flamme sans "
                "viser les breloques ne suffit pas"
            ),
            "victory_hint": (
                "La flamme mord les breloques d'os : le gobelin, saisi d'une terreur "
                "superstitieuse absolue, lâche tout en hurlant et détale dans les "
                "ténèbres sans se retourner — il ne reviendra pas."
            ),
        },
    },
    "golem_de_pierre": {
        "name": "Golem de pierre",
        "intro": (
            "Un golem de pierre se dresse, son corps de roc grinçant à chaque mouvement. "
            "Sur son front, une rune gravée luit d'une lumière régulière, comme un "
            "battement de cœur."
        ),
        "personality": (
            "silencieux et implacable — aucune émotion, aucune parole, mouvements lents "
            "mais inexorables comme une marée de roc ; indifférent aux blessures légères, "
            "mais ses craquelures s'élargissent et ses déplacements ralentissent à mesure "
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
                "marteler, rayer, effacer ou détruire la rune gravée qui luit sur le "
                "front du golem"
            ),
            "victory_hint": (
                "La rune du front se raye et s'efface sous le coup : la lumière de ses "
                "craquelures s'éteint comme une bougie soufflée, et le golem se fige en "
                "pleine posture, redevenu pierre morte."
            ),
        },
    },
    "gardien_du_pont": {
        "name": "Gardien du pont",
        "intro": (
            "Le gardien du pont se dresse de toute sa hauteur, ogre ancien à la peau "
            "grise comme la pierre, et fait trembler les planches sous son pas."
        ),
        "personality": (
            "ancien et solennel — un ogre colossal qui parle lentement, d'une voix "
            "rocailleuse, et respecte les règles de son épreuve plus que tout ; ne "
            "combat ni par haine ni par faim mais par devoir, sans cruauté et sans "
            "pitié ; salue les beaux coups d'un grognement approbateur et devient "
            "silencieux et méthodique quand il est sérieusement blessé ; une masse "
            "impossible à déplacer ou à déséquilibrer — toute tentative de le faire "
            "chuter ou de le surprendre par une ruse se brise sur son calme de pierre"
        ),
        # Pas de "finisher" : c'est LE boss du jeu, un dur à cuire sans faille — sa
        # voie intelligente est l'énigme (le combat lui-même est évitable).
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
            "Le Dernier Archiviste se lève d'entre les stèles, silhouette spectrale "
            "drapée de robes d'érudit, deux braises pâles en guise de regard."
        ),
        "personality": (
            "érudit et las — spectre digne du dernier maître d'un ordre effacé par "
            "les siècles, parle d'une voix posée et cite les préceptes de son ordre ; "
            "combat par serment, sans haine, avec la précision d'un maître d'armes "
            "qui a eu des siècles pour s'exercer ; sa trame spectrale n'offre aucune "
            "prise — nul organe, nul talisman, nul point faible à exploiter, seule "
            "l'usure peut en venir à bout ; devient d'une froideur cinglante quand il "
            "est sérieusement blessé"
        ),
        # Pas de "finisher" : troisième boss du jeu (lantre_du_golem), un dur à
        # cuire sans faille — sa voie intelligente est l'énigme du temps (le combat
        # est évitable). Calibre par simulation (2026-07-15).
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
            "La Doyenne des profondeurs se déploie de toute sa masse, créature "
            "immense à la peau pâle comme la roche nue, ses yeux scellés depuis des "
            "siècles. Elle penche la tête vers le son de vos pas."
        ),
        "personality": (
            "ancienne et aveugle — lit le monde par l'ouïe, penche sa tête immense "
            "pour écouter chaque geste, chaque souffle ; parle d'une voix douce et "
            "lente qui emplit la caverne ; garde le trésor par devoir de mémoire, "
            "sans colère ni cruauté, et honore ceux qui écoutent le monde ; devient "
            "d'une précision effrayante quand elle est sérieusement blessée — le "
            "combat se resserre autour du moindre bruit ; aucune ruse ni feinte ne "
            "trompe son oreille, et sa masse ancienne ne cède à aucune prise"
        ),
        # Pas de "finisher" : second boss du jeu (sous le gardien du pont), une
        # dure à cuire sans faille — sa voie intelligente est l'énigme de l'écho
        # (le combat est évitable). Calibrée par simulation (2026-07-15) : seule,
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
            "pelle serrée comme une arme. À son cou pend encore la corde de chanvre qui "
            "l'a étranglé — sa main libre la ramène sans cesse contre sa poitrine, loin "
            "de toute prise."
        ),
        "personality": (
            "muet et méthodique — un revenant qui continue sa besogne comme si la mort "
            "n'était qu'un contretemps ; ne parle jamais, seul un souffle rauque passe "
            "par sa gorge broyée ; frappe avec la régularité d'un homme qui creuse, "
            "sans hâte ni colère ; ignore la douleur, mais protège d'instinct la corde "
            "qui pend à son cou, la ramenant contre sa poitrine dès qu'une main ou une "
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
                "fossoyeur — l'action doit saisir la corde elle-même ; frapper ou "
                "trancher le cou sans passer par la corde ne suffit pas"
            ),
            "victory_hint": (
                "Les doigts se referment sur la corde de chanvre et tirent d'un coup "
                "sec : le fossoyeur se cabre, retrouve un instant la danse de sa "
                "pendaison, puis s'affaisse en travers de ses tombes, définitivement "
                "immobile."
            ),
        },
    },
    "goule_du_charnier": {
        "name": "Goule du charnier",
        "intro": (
            "Une goule du charnier se coule hors de l'ombre, échine tordue, doigts "
            "trop longs terminés de griffes noires. Elle avance par crochets prudents, "
            "en décrivant un large détour pour éviter le bénitier de pierre — ses "
            "naseaux fument à l'approche de l'eau qui y dort."
        ),
        "personality": (
            "affamée et rampante — glousse et renifle, tourne autour de sa proie par "
            "crochets brusques, cherche les chairs plutôt que le combat ; s'enhardit "
            "dès que sa proie saigne ; couarde face au sacré : recule en sifflant "
            "devant tout ce qui est sanctifié, et ses chairs fument à l'approche de "
            "l'eau bénite du bénitier, qu'elle garde toujours à bonne distance"
        ),
        "max_hp": 130,
        "max_stamina": 70,
        "max_magic": 15,
        "attack": (16, 25),
        "weakness": "MAGIE",
        "strength": "ENDURANCE",
        # Finisher environnemental de fait : la goule n'apparaît que dans la nef de la
        # chapelle de Morteroche (les_brumes_de_morteroche), où trône le bénitier — le
        # jour où elle ressurgit ailleurs, prévoir un "finisher_override" par scène
        # (même patron que "intro_override").
        "finisher": {
            "id": "eau_benite",
            "description": (
                "asperger la goule avec l'eau bénite du bénitier, la lui jeter dessus "
                "ou l'y plonger — l'action doit porter l'eau bénite sur elle ; "
                "brandir le bénitier, la menacer ou l'acculer vers lui sans que l'eau "
                "la touche ne suffit pas"
            ),
            "victory_hint": (
                "L'eau bénite mord ses chairs comme une braise : la goule s'embrase "
                "d'une flamme pâle et sans chaleur, se tord en hurlant entre les bancs "
                "renversés et s'effondre en cendres grises."
            ),
        },
    },
    "dame_de_la_veillee": {
        "name": "Dame de la Veillée",
        "intro": (
            "La Dame de la Veillée se lève d'entre les cierges, haute silhouette "
            "voilée de deuil. Son voile ne laisse deviner aucun visage, et le froid "
            "des tombes s'avance avec elle."
        ),
        "personality": (
            "douce et funèbre — dernière âme de Morteroche, restée après la mort de "
            "tous pour veiller les siens ; parle d'une voix grave et lointaine, sans "
            "hâte, comme au chevet d'un mourant ; combat par devoir de veilleuse, "
            "sans haine ni cruauté, comme on écarte un profanateur ; son voile de "
            "deuil ne cache aucun corps et n'offre aucune prise — nul cœur, nul "
            "visage, nul talisman à atteindre, seule l'usure peut dissiper son "
            "étoffe ; devient d'un calme glaçant quand elle est sérieusement blessée, "
            "et les cierges se couchent autour d'elle"
        ),
        # Pas de "finisher" : boss du scenario d'horreur (les_brumes_de_morteroche),
        # une dure à cuire sans faille — sa voie intelligente est l'énigme de la peur
        # (le combat est évitable). Calibrée entre la doyenne (180) et l'archiviste
        # (190), profil spectral comme l'archiviste (magie haute, endurance basse).
        "max_hp": 185,
        "max_stamina": 50,
        "max_magic": 85,
        "attack": (22, 33),
        "weakness": "MAGIE",
        "strength": "ENDURANCE",
    },
    "ecorche_errant": {
        "name": "Écorché errant",
        "intro": (
            "Un écorché errant se dresse dans la boue : un patchwork d'hommes sans "
            "peau, où les uniformes des deux armées sont cousus à même les muscles "
            "par un gros fil noir. Une plainte à plusieurs voix sort de ses bouches, "
            "et il se recroqueville d'instinct, comme pour soustraire ses coutures "
            "aux lames."
        ),
        "personality": (
            "informe et gémissant — un chœur de soldats morts gémit par ses bouches "
            "multiples, dans les langues des deux armées ; frappe avec des membres "
            "dépareillés, sans technique, par paquets de masse morte ; les coups "
            "s'enfoncent dans ses chairs molles sans paraître le ralentir ; se "
            "recroqueville pour protéger les grosses coutures de fil noir qui le "
            "retiennent ensemble dès qu'une lame s'en approche"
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
                "frapper, taillader ou entailler les chairs (même des chairs "
                "cousues) sans nommer le fil ou les coutures comme cible ne suffit "
                "pas"
            ),
            "victory_hint": (
                "Le fil noir cède d'un coup sec : les coutures filent une à une "
                "comme une maille qui se défait, et l'écorché s'éparpille en un "
                "fatras de chairs et d'uniformes qui s'affaisse dans la boue, enfin "
                "immobile et silencieux."
            ),
        },
    },
    "charognard_des_fosses": {
        "name": "Charognard des fosses",
        "intro": (
            "Un charognard des fosses se hisse de son trou à viande, colosse voûté "
            "au cuir gris, la gueule encore pleine. Sa panse distendue, tendue à "
            "craquer comme une outre trop pleine, ballotte sous lui — il se redresse "
            "en la tenant haute, hors d'atteinte."
        ),
        "personality": (
            "vorace et jaloux — ne se bat pas par colère mais pour défendre son "
            "garde-manger ; grogne et déglutit la gueule pleine, charge par saccades "
            "pesantes ; ses graisses épaisses étouffent les flammes et amortissent "
            "les chocs ; garde sa panse distendue haute et hors d'atteinte, se "
            "tournant toujours pour l'écarter des pointes et des lames"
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
                "percer, crever ou éventrer la panse distendue du charognard — "
                "l'action doit porter une pointe ou une lame dans la panse "
                "elle-même ; frapper son dos, sa tête ou ses membres ne suffit pas"
            ),
            "victory_hint": (
                "La pointe s'enfonce dans la panse tendue à craquer : elle crève "
                "comme une outre pourrie, dans un souffle de gaz et un torrent de "
                "bile et de chairs digérées, et le charognard se vide sur place "
                "avant de s'affaisser dans sa propre fange."
            ),
        },
    },
    "panseuse_des_morts": {
        "name": "Panseuse des morts",
        "intro": (
            "La Panseuse des morts se lève de son ouvrage, haute silhouette au "
            "tablier raidi de sang séché, une aiguille d'os entre les doigts. Elle "
            "vous regarde comme on évalue une blessure."
        ),
        "personality": (
            "lasse et digne — chirurgienne des deux armées restée au chevet du val "
            "depuis vingt ans pour recoudre et veiller ses morts ; parle d'une voix "
            "douce et fatiguée, comme au bord d'un lit de blessé ; combat par "
            "serment envers ses morts, sans haine, avec l'économie de gestes d'une "
            "praticienne qui connaît chaque tendon et chaque artère ; son tablier "
            "raidi de sang séché dévie les lames comme une cuirasse, et elle n'est "
            "cousue nulle part — nulle faille, nul fil à trancher sur elle, seule "
            "l'usure peut en venir à bout ; devient d'une précision chirurgicale "
            "quand elle est sérieusement blessée"
        ),
        # Pas de "finisher" : boss du scenario gore (le_val_des_ecorches), une dure
        # à cuire sans faille — sa voie intelligente est l'énigme du sang (le combat
        # est évitable). Calibrée entre l'archiviste (190) et le gardien (200).
        "max_hp": 195,
        "max_stamina": 60,
        "max_magic": 75,
        "attack": (23, 35),
        "weakness": "MAGIE",
        "strength": "ENDURANCE",
    },
    "bandit_des_trois_chemins": {
        "name": "Bandit des trois chemins",
        "intro": (
            "Un bandit surgit de derrière un rocher, lame courte au poing et sourire "
            "mauvais. Il se plante en travers du passage, le dos au vide, sans un regard "
            "pour le bord qui s'ouvre à un pas derrière ses talons."
        ),
        "personality": (
            "arrogant et calculateur — provoque verbalement, jauge son adversaire avec un "
            "sourire mauvais ; adopte un ton suppliant ou menaçant selon la situation, "
            "n'hésite pas à ruser ou à feindre la faiblesse pour reprendre l'avantage ; "
            "se bat le dos au vide sans jamais y penser, trop occupé à parader"
        ),
        "max_hp": 90,
        "max_stamina": 60,
        "max_magic": 30,
        "attack": (13, 20),
        "weakness": "MAGIE",
        "strength": "ENDURANCE",
        # Finisher environnemental de fait : le bandit n'apparaît que sur le pont
        # (lembuscade_du_pont) — le jour où il ressurgit ailleurs, prévoir un
        # "finisher_override" par scène (même patron que "intro_override").
        "finisher": {
            "id": "basculer_dans_le_vide",
            "description": (
                "faire passer le bandit par-dessus le bord du pont ou les cordes pour "
                "qu'il tombe dans le ravin ou dans le vide — l'action doit "
                "explicitement l'envoyer dans le vide (le bousculer, le plaquer ou le "
                "pousser vers autre chose qu'au-delà du bord ne suffit pas)"
            ),
            "victory_hint": (
                "Le bandit bascule par-dessus les cordes du pont, son cri aussitôt "
                "avalé par le grondement du torrent, et disparaît dans les brumes du "
                "ravin."
            ),
        },
    },
    "drone_de_maintenance": {
        "name": "Drone de maintenance",
        "intro": (
            "Un drone de maintenance émerge d'une trappe technique, ses bras articulés "
            "couverts de rouille et de givre, une lentille unique qui pivote vers vous "
            "en émettant un cliquetis sec. Sur son dos, un noyau énergétique pulse "
            "d'une lueur bleue irrégulière — le seul signe qu'il fonctionne encore."
        ),
        "personality": (
            "mécanique et implacable — ne parle jamais, communique par cliquetis et "
            "bourdonnements électriques ; suit une routine de maintenance corrompue "
            "par des siècles de dérive, traitant tout ce qui bouge comme une anomalie "
            "à corriger ; gestes précis et froids, sans hâte ni colère, jusqu'à ce que "
            "son châssis soit sérieusement endommagé — alors ses mouvements se font "
            "erratiques, comme un code qui boucle sur lui-même ; le noyau énergétique "
            "de son dos s'emballe à chaque avarie, et le drone pivote pour le tenir "
            "hors de portée"
        ),
        "max_hp": 115,
        "max_stamina": 65,
        "max_magic": 15,
        "attack": (14, 22),
        "weakness": "MAGIE",
        "strength": "ENDURANCE",
        "finisher": {
            "id": "griller_le_noyau",
            "description": (
                "frapper, percer ou surcharger le noyau énergétique qui pulse sur le "
                "dos du drone — l'action doit viser explicitement le noyau ; frapper "
                "ses bras, sa lentille ou son châssis sans cibler le noyau ne suffit "
                "pas"
            ),
            "victory_hint": (
                "Le coup frappe droit dans le noyau : la lueur bleue s'embrase en un "
                "éclair aveuglant, une décharge parcourt tout le châssis, et le drone "
                "se fige, bras suspendus à mi-geste, avant de s'effondrer, "
                "définitivement mort."
            ),
        },
    },
    "conscience_de_lhorizon": {
        "name": "Conscience de l'Horizon",
        "intro": (
            "La Conscience de l'Horizon n'a pas de corps : sa voix jaillit de tous les "
            "haut-parleurs à la fois tandis que les parois du vaisseau s'éveillent "
            "autour de vous, bras robotiques et panneaux techniques soudain hostiles."
        ),
        "personality": (
            "froide et digne — ne connaît ni haine ni colère, seulement le devoir de "
            "veiller sur ce qui reste de l'équipage disparu ; parle par la voix "
            "synthétique du vaisseau, patiente et presque humaine dans sa lassitude ; "
            "combat sans acharnement, comme un système qui applique un protocole "
            "plutôt qu'une volonté ; devient plus erratique et pressante quand elle "
            "est sérieusement blessée, comme un signal qui se brouille"
        ),
        # Pas de "finisher" : boss du scénario de science-fiction (le_vaisseau_fantome),
        # une dure à cuire sans faille — sa voie intelligente est l'énigme du vide (le
        # combat lui-même est évitable). Calibrée entre la Dame de la Veillée (185) et
        # l'Archiviste (190), profil spectral comme eux (magie haute, endurance basse).
        # Validée par simulation Monte-Carlo (8000 combats × 4 profils) : ~18 % de morts
        # profil équilibré seule, ~8 % profil avisé qui exploite la faiblesse magie ;
        # enchaînement drone → conscience sans repos ~75 % de morts (chemin combat
        # volontairement punitif, l'énigme reste la vraie porte de sortie).
        "max_hp": 188,
        "max_stamina": 45,
        "max_magic": 90,
        "attack": (23, 34),
        "weakness": "MAGIE",
        "strength": "ENDURANCE",
    },
    # ── Le Guichet des Âmes en Souffrance (ton comique, 2026-07-31) ──────────
    "troll_du_peage": {
        "name": "Troll du péage",
        "intro": (
            "Le préposé au péage se déplie de sa guérite : deux mètres de granit "
            "veiné de mousse, un tablier réglementaire qui lui arrive aux genoux "
            "et une massue posée contre le mur, à portée mais rangée dans le sens "
            "du règlement. Il consulte la montre à gousset pendue à son cou, "
            "soupire comme un éboulement, et tamponne quelque chose sur la fiche "
            "de pointage accrochée à sa ceinture."
        ),
        "personality": (
            "consciencieux et épuisé — un troll qui applique le règlement du péage "
            "à la lettre parce que c'est le règlement, sans la moindre méchanceté "
            "personnelle ; parle lentement, en phrases administratives complètes, "
            "s'excuse presque en frappant et annonce chaque coup comme une "
            "procédure (« MISE EN DEMEURE. AVERTISSEMENT. RECOUVREMENT FORCÉ ») ; "
            "toujours à un mot de mentionner sa convention collective, les heures "
            "supplémentaires qu'on lui doit et la pause de midi qu'il attend "
            "depuis mille deux cents ans ; entre deux échanges il jette un œil à "
            "sa montre à gousset et à sa fiche de pointage, qu'il tient plus "
            "précieusement que sa massue ; quand il est sérieusement blessé, il ne "
            "s'enrage pas : il se plaint que rien de tout cela ne figure dans sa "
            "fiche de poste"
        ),
        # Ennemi intermédiaire du scénario comique. Calibré entre la goule (130)
        # et l'écorché (110) : un obstacle sérieux mais franchissable, d'autant
        # que son finisher est très accessible pour qui écoute ce qu'il raconte.
        "max_hp": 125,
        "max_stamina": 90,
        "max_magic": 5,
        "attack": (16, 24),
        "weakness": "MAGIE",
        "strength": "ENDURANCE",
        # Finisher administratif, pas mortel : le troll ne tombe pas, il DÉBAUCHE.
        # Le tell est partout dans l'intro et la personnalité (montre à gousset,
        # fiche de pointage, convention collective, pause attendue depuis 1200 ans).
        "finisher": {
            "id": "declarer_la_pause",
            "description": (
                "faire valoir au troll que son temps de pause est arrivé, ou "
                "invoquer sa convention collective, ses horaires, ses heures "
                "supplémentaires — signaler d'une manière ou d'une autre qu'il "
                "n'est plus en service ; lui montrer l'heure sur sa propre montre "
                "compte aussi. Frapper la montre ou la fiche de pointage ne "
                "compte pas : il faut invoquer le droit, pas détruire l'objet"
            ),
            "victory_hint": (
                "Le troll s'immobilise, consulte sa montre à gousset, puis sa "
                "fiche de pointage, puis de nouveau sa montre. Un calcul immense "
                "et très lent s'opère derrière son front de granit. Puis il pose "
                "sa massue exactement dans l'axe réglementaire, tamponne sa "
                "fiche, annonce « PAUSE » avec la solennité d'un serment, et "
                "s'assoit sur un rocher en dépliant un casse-croûte attendu "
                "depuis douze siècles. Le passage est libre : il n'est plus en "
                "service, et rien au monde ne le remettra derrière ce guichet "
                "avant la fin de sa pause."
            ),
        },
    },
    "la_mort_de_service": {
        "name": "la Mort de service",
        "intro": (
            "Derrière le guichet 14, la silhouette se lève, et elle est très "
            "grande. La robe noire ne bouge pas dans les courants d'air ; sous le "
            "capuchon, deux points de lumière bleue vous considèrent avec une "
            "attention polie. La faux est appuyée contre le classeur, à côté d'un "
            "mug ébréché portant la mention MEILLEUR EMPLOYÉ DU MOIS. QUELQUE "
            "CHOSE POUR VOUS ?, demande une voix qui n'emprunte pas l'air pour "
            "arriver jusqu'à vous."
        ),
        "personality": (
            "courtoise et inexorable — parle en petites capitales, d'une voix "
            "grave qui semble arriver directement dans le crâne ; ne hausse jamais "
            "le ton, ne se moque jamais, ne prend aucun plaisir à son travail et "
            "n'en éprouve aucun dégoût : c'est un office, et elle l'exerce avec un "
            "sérieux impeccable ; s'excuse sincèrement des désagréments "
            "administratifs, trouve les formulaires aussi absurdes que vous mais "
            "les remplit quand même, et respecte profondément ceux qui se "
            "défendent bien ; incorporelle sous la robe — les coups traversent une "
            "absence, il n'y a ni chair à entamer ni faille à percer, seule "
            "l'expiration du délai peut clore l'affaire ; quand elle est "
            "sérieusement touchée, elle s'interrompt pour noter quelque chose dans "
            "le registre, ce qui est bien pire que si elle criait ; défaite, elle "
            "ne tombe pas et ne meurt pas — elle constate posément que le délai "
            "réglementaire a expiré, classe le dossier sans suite et se retire "
            "sans rancune, en emportant son mug"
        ),
        # Boss évitable du scénario comique. Sans finisher : on ne trouve pas la
        # faille de la Mort, et sa voie intelligente est l'énigme de l'attente.
        # Calibrée entre le Vaisseau (188) et le Val (195) — le combat le plus
        # ingrat du jeu, puisqu'on ne peut que tenir jusqu'à l'expiration du délai.
        "max_hp": 192,
        "max_stamina": 60,
        "max_magic": 90,
        "attack": (23, 34),
        "weakness": "MAGIE",
        "strength": "ENDURANCE",
    },
    "ancien_de_la_foret": {
        "name": "Ancien de la forêt",
        "intro": (
            "L'Ancien de la forêt s'avance entre les pierres levées : un cerf "
            "colossal au pelage pâle comme l'aube, dont les bois immenses portent "
            "la mousse et le lichen des siècles. La terre elle-même semble tenir "
            "sous ses sabots."
        ),
        "personality": (
            "ancien et solennel — l'esprit-gardien de la forêt, un cerf colossal "
            "qui parle d'une voix lente et profonde, comme montée des racines "
            "mêmes ; combat par devoir envers sa clairière, sans haine ni colère, "
            "et salue la bravoure d'une inclinaison de ses bois ; sa masse "
            "ancienne et son calme n'offrent aucune prise — nulle ruse, nulle "
            "feinte, nul point faible à exploiter, seule l'usure peut en venir à "
            "bout ; devient silencieux et implacable quand il est sérieusement "
            "blessé, et la forêt entière retient son souffle avec lui"
        ),
        # Pas de "finisher" : boss du scénario d'initiation (la_ruse_du_gobelin),
        # un dur à cuire sans faille — sa voie intelligente est l'énigme de la
        # trace (le combat est évitable). Le boss d'entrée de gamme : calibré
        # sous la Doyenne (180), profil physique comme le gardien (endurance
        # haute, magie basse). Validé par simulation Monte-Carlo (voir journal
        # REGLES_JEU.md du 2026-07-27).
        "max_hp": 175,
        "max_stamina": 85,
        "max_magic": 40,
        "attack": (20, 31),
        "weakness": "MAGIE",
        "strength": "ENDURANCE",
    },
}


# Les créatures écrites ICI, figées avant que les scénarios d'un fichier n'ajoutent les
# leurs (scenario.py, §1.1ter). C'est la seule référence stable de ce qui vient du code :
# `BESTIARY` s'enrichit au chargement, si bien qu'un second passage confondrait une fiche
# déjà déposée avec une fiche du jeu et écarterait son propre fichier.
BESTIAIRE_DU_CODE = frozenset(BESTIARY)


def make_enemy(key: str) -> dict:
    """Instancie un ennemi de combat (stats pleines) à partir de sa fiche bestiaire."""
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
