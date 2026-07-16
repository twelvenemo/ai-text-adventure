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
- "enigme"    : enigme deterministe a declencheurs (voir REGLES_JEU.md §1.13). La scene
                liste des "triggers" : chacun decrit la solution canonique qui le
                declenche ("match"), d'eventuels objets requis ("requires_items",
                verifies par le code dans l'inventaire), un objet donne ("gives_item")
                et des textes factuels pour la narration ("outcome_hint" en cas de
                reussite, "missing_hint" si l'approche est bonne mais l'objet manque).
                Le LLM ne fait que du matching semantique (l'action du joueur
                accomplit-elle un declencheur ?) puis de la narration informee du
                resultat — les solutions vivent ici, dans le code. Tant qu'aucun
                declencheur valide ne matche, le joueur reste sur la scene et retente
                (rester bloque fait partie du jeu : la solution existe et se cherche).
                Issues : les ids des declencheurs (les "transitions" sont indexees par
                ces ids).
                Champs optionnels de scene pour une enigme a essais limites :
                - "max_attempts" : nombre de tentatives ratees autorisees. Une fois
                  epuisees, l'issue devient ENIGME_ECHEC_FINAL (cle de transition
                  reservee, a declarer dans "transitions") — permet une epreuve du type
                  "trois essais, sinon le combat".
                - "no_match_hint" : texte factuel pour la narration d'une tentative qui
                  ne matche aucun declencheur (ex : la reaction du personnage qui a pose
                  la question).
                - "failure_hint" : texte factuel pour la narration de la DERNIERE
                  tentative ratee (ce qui se passe ensuite, ex : le gardien attaque).
                - "riddle_master" : description du personnage qui pose l'epreuve (voix,
                  caractere). S'il est present, la narration le fait repondre EN
                  PERSONNE a la tentative precise du joueur — ce que sa proposition
                  evoque, en quoi elle ne satisfait pas les termes ENONCES de l'enigme
                  (jamais d'element nouveau : l'anti-fuite tient parce que l'enonce est
                  public). Sans ce champ, narration d'echec sobre et impersonnelle.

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

# Issue reservee des scenes "enigme" a essais limites (max_attempts) : jamais un id de
# declencheur, toujours en MAJUSCULES pour s'en distinguer visuellement.
ENIGME_ECHEC_FINAL = "ECHEC_FINAL"

# Objets d'inventaire : id -> nom affichable. Seul le code ajoute/verifie des objets
# (gives_item / requires_items des scenes "enigme") — jamais le LLM.
ITEMS = {
    "cle_rouillee": "Petite cle rouillee",
    "arme_arcanique": "Arme ancienne gravee de runes",
    "cle_chapelle": "Lourde cle de fer noir",
    "cle_fortin": "Cle de fer de l'officier",
}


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
                # Le fracas repete par les galeries : premier indice de l'enigme de
                # l'echo (epreuve_de_la_doyenne) — l'indice est dans le decor.
                "text": (
                    "L'entree des Cavernes Oubliees est bloquee par un eboulement recent. "
                    "De la roche instable menace de ceder au moindre faux pas, et le "
                    "fracas de chaque pierre qui roule se repete longtemps dans les "
                    "galeries, comme si les profondeurs repondaient."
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
                    "vacarme de l'eboulement. Ses breloques d'os cliquettent a chacun de ses "
                    "bonds, et il les ecarte d'instinct de la flamme de votre torche."
                ),
                "image": None,
                "transitions": {"victory": "cadavre_gobelin", "flee": END_FLEE},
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
                    "que vous ayez pu reprendre vos reperes — de sa main libre, il agrippe le "
                    "collier de gris-gris d'os qui pend a son cou, comme pour le proteger de "
                    "la lueur de votre torche."
                ),
                "image": None,
                "transitions": {"victory": "cadavre_gobelin", "flee": END_FLEE},
            },
            "cadavre_gobelin": {
                "type": "enigme",
                "text": (
                    "Le gobelin eclaireur git sur le sol de la galerie, sa dague encore "
                    "serree dans son poing. Sa besace de cuir, a moitie ouverte, a "
                    "repandu quelques breloques sans valeur. Plus loin, le passage "
                    "s'enfonce dans la penombre."
                ),
                "image": None,
                "triggers": [
                    {
                        "id": "fouiller",
                        "match": "fouiller le cadavre, la besace ou les affaires du gobelin",
                        "gives_item": "cle_rouillee",
                        "outcome_hint": (
                            "En fouillant la depouille, le joueur decouvre une petite "
                            "cle rouillee pendue a un lacet de cuir autour du cou du "
                            "gobelin."
                        ),
                    },
                    {
                        "id": "continuer",
                        "match": "poursuivre sa route dans la galerie sans s'attarder sur le cadavre",
                        "outcome_hint": (
                            "Le joueur laisse la depouille derriere lui et s'enfonce "
                            "dans la galerie."
                        ),
                    },
                ],
                "transitions": {"fouiller": "repos", "continuer": "repos"},
            },
            "repos": {
                "type": "rest",
                # Second indice de l'enigme de l'echo, glisse dans le calme du repos.
                "text": (
                    "Une alcove tranquille vous permet de reprendre votre souffle. Dans "
                    "le silence, le moindre de vos murmures vous revient, double, porte "
                    "par la pierre."
                ),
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
                "type": "enigme",
                "text": (
                    "Au fond d'une galerie, un vieux coffre est scelle par une rune qui luit "
                    "faiblement au-dessus d'une serrure de fer ouvragee. A travers "
                    "l'entrebaillement, une lueur bleutee pulse doucement — une arme ancienne, "
                    "gravee de symboles arcaniques, semble attendre d'etre reclamee. La rune "
                    "absorbe toute magie dirigee contre elle : la serrure semble etre la seule "
                    "voie."
                ),
                "image": None,
                "triggers": [
                    {
                        "id": "ouvrir_avec_cle",
                        "match": (
                            "introduire ou tourner une cle dans la serrure du coffre — "
                            "uniquement avec une cle, pas du crochetage avec un autre objet"
                        ),
                        "requires_items": ["cle_rouillee"],
                        "gives_item": "arme_arcanique",
                        "outcome_hint": (
                            "La petite cle rouillee tourne dans la serrure ; la rune "
                            "s'eteint doucement et le coffre s'ouvre sur une arme "
                            "ancienne gravee de symboles arcaniques, que le joueur "
                            "recupere."
                        ),
                        "missing_hint": (
                            "Le joueur cherche de quoi actionner la serrure, mais il ne "
                            "possede rien qui puisse y entrer."
                        ),
                    },
                    {
                        "id": "forcer",
                        "match": (
                            "forcer, briser ou fracasser le coffre, sa serrure ou sa rune "
                            "par la force brute ou la magie"
                        ),
                        "outcome_hint": (
                            "La rune explose en un eclat de lumiere aveuglant et un "
                            "vacarme assourdissant se repercute dans les galeries."
                        ),
                    },
                    {
                        "id": "rebrousser_chemin",
                        "match": "faire demi-tour, revenir sur ses pas vers les galeries precedentes",
                        "outcome_hint": (
                            "Le joueur laisse le coffre derriere lui et rebrousse chemin "
                            "dans la galerie."
                        ),
                    },
                ],
                "transitions": {
                    "ouvrir_avec_cle": "troll",
                    "forcer": "troll_embuscade",
                    "rebrousser_chemin": "retour_cadavre",
                },
            },
            "retour_cadavre": {
                "type": "narration",
                "text": (
                    "Vous rebroussez chemin, enjambant avec precaution les dalles du "
                    "corridor piege desormais reperees, jusqu'a la galerie ou git le "
                    "gobelin eclaireur."
                ),
                "image": None,
                "transitions": {"continue": "cadavre_gobelin_retour"},
            },
            "cadavre_gobelin_retour": {
                "type": "enigme",
                "text": (
                    "La depouille du gobelin git toujours la ou vous l'avez laissee, sa "
                    "besace de cuir a moitie ouverte. Derriere vous, le chemin remonte "
                    "vers le coffre scelle."
                ),
                "image": None,
                "triggers": [
                    {
                        "id": "fouiller",
                        "match": "fouiller le cadavre, la besace ou les affaires du gobelin",
                        "gives_item": "cle_rouillee",
                        "outcome_hint": (
                            "En fouillant la depouille, le joueur decouvre une petite "
                            "cle rouillee pendue a un lacet de cuir autour du cou du "
                            "gobelin."
                        ),
                    },
                    {
                        "id": "repartir",
                        "match": "repartir vers le coffre scelle, reprendre le chemin en sens inverse",
                        "outcome_hint": (
                            "Le joueur quitte la depouille et reprend le chemin du "
                            "coffre."
                        ),
                    },
                ],
                "transitions": {"fouiller": "retour_coffre", "repartir": "retour_coffre"},
            },
            "retour_coffre": {
                "type": "narration",
                "text": (
                    "Vous remontez la galerie et retraversez le corridor piege avec la "
                    "meme prudence, jusqu'au coffre scelle et sa rune luisante."
                ),
                "image": None,
                "transitions": {"continue": "coffre"},
            },
            "troll": {
                "type": "combat",
                "enemy_key": "troll_des_cavernes",
                "image": None,
                "transitions": {"victory": "salle_du_tresor", "flee": END_FLEE},
            },
            "troll_embuscade": {
                "type": "combat",
                "enemy_key": "troll_des_cavernes",
                "intro_override": (
                    "La rune du coffre explose en un eclat de lumiere aveuglant : le vacarme "
                    "reveille le troll des cavernes qui dormait tout pres, desormais furieux "
                    "d'avoir ete tire de son sommeil. Dans la penombre, les fines fissures "
                    "bleues qui veinent sa carapace de pierre palpitent au rythme de sa rage."
                ),
                "image": None,
                "transitions": {"victory": "salle_du_tresor", "flee": END_FLEE},
            },
            "salle_du_tresor": {
                "type": "narration",
                # Dernier indice de l'echo avant l'epreuve, au moment le plus attentif.
                "text": (
                    "Passe le troll, la galerie descend en pente douce vers le coeur de "
                    "la montagne. Elle debouche enfin sur une salle immense aux parois "
                    "constellees de champignons lumineux : au centre, sur un lit de "
                    "roche, dort le tresor des Cavernes Oubliees — monceaux d'or terni, "
                    "coffres eventres par les siecles, reliques d'un autre age. Chacun "
                    "de vos pas revient vers vous, double par les profondeurs."
                ),
                "image": None,
                "transitions": {"continue": "epreuve_de_la_doyenne"},
            },
            "epreuve_de_la_doyenne": {
                "type": "enigme",
                "text": (
                    "Entre vous et le tresor, une forme immense se deploie sans hate : "
                    "une creature ancienne a la peau pale comme la roche nue, ses yeux "
                    "scelles depuis des siecles. Elle penche la tete vers le son de vos "
                    "pas, et sa voix douce emplit toute la caverne : 'Nul ne touche au "
                    "tresor sans repondre a mon epreuve, voyageur. Ecoute : je nais de "
                    "ta voix sans avoir de corps ; je parle toutes les langues sans en "
                    "connaitre aucune ; je reponds toujours, mais jamais la premiere. "
                    "Qui suis-je ? Tu as trois chances.'"
                ),
                "image": None,
                "max_attempts": 3,
                "riddle_master": (
                    "la Doyenne des profondeurs, creature immense et aveugle, ancienne "
                    "au-dela des legendes, qui garde le tresor des cavernes depuis des "
                    "siecles. Voix douce et lente qui emplit la caverne ; elle penche "
                    "sa tete massive pour ecouter chaque reponse et la soupese au son. "
                    "Digne et sans moquerie : elle honore ceux qui ecoutent le monde, "
                    "et repond a chaque proposition avec la gravite d'une gardienne "
                    "qui a tout entendu."
                ),
                "no_match_hint": (
                    "La reponse est fausse. La Doyenne penche la tete, ecoute le "
                    "silence qui suit, et son souffle immense se fait plus grave."
                ),
                "failure_hint": (
                    "C'etait la derniere chance : la Doyenne se dresse de toute sa "
                    "masse, et sa voix douce devient un grondement qui fait trembler "
                    "la caverne entiere."
                ),
                "triggers": [
                    {
                        "id": "bonne_reponse",
                        "match": (
                            "repondre a l'enigme : l'echo, la resonance, le son qui "
                            "revient ou qui rebondit (comme celui des galeries)"
                        ),
                        "outcome_hint": (
                            "C'est la bonne reponse : l'echo, celui-la meme qui double "
                            "chaque pas et chaque murmure dans les galeries des "
                            "cavernes. La Doyenne incline sa tete immense et s'ecarte "
                            "lentement du tresor."
                        ),
                    },
                    {
                        "id": "defier",
                        "match": (
                            "attaquer la doyenne, refuser son epreuve ou se jeter sur "
                            "le tresor sans repondre"
                        ),
                        "outcome_hint": (
                            "Le joueur refuse l'epreuve : la Doyenne se deploie sans "
                            "colere, avec la lenteur de qui garde ce lieu depuis des "
                            "siecles, et se dresse entre lui et le tresor."
                        ),
                    },
                ],
                "transitions": {
                    "bonne_reponse": "epilogue_sagesse",
                    "defier": "doyenne_combat",
                    "ECHEC_FINAL": "doyenne_combat",
                },
            },
            "doyenne_combat": {
                "type": "combat",
                "enemy_key": "doyenne_des_profondeurs",
                "intro_override": (
                    "La Doyenne des profondeurs se dresse de toute sa masse entre vous "
                    "et le tresor. Elle ne voit pas — elle n'en a nul besoin : chacun "
                    "de vos gestes lui parvient par le roc et par l'air, et sa peau "
                    "pale luit doucement de la meme lueur que les champignons des "
                    "galeries."
                ),
                "image": None,
                "transitions": {"victory": "epilogue_combat", "flee": END_FLEE},
            },
            "epilogue_sagesse": {
                "type": "narration",
                # Recompense de la voie de la sagesse : un secret de bestiaire — le
                # finisher du golem (bestiaire.py), utilisable dans lantre_du_golem.
                # Meme boucle que le gardien du pont qui revele la faille du troll.
                "text": (
                    "La Doyenne s'ecarte lentement du tresor. 'Tu ecoutes le monde "
                    "comme je l'ecoute, voyageur — rares sont ceux qui savent.' Sa "
                    "voix descend jusqu'au murmure : 'Un present pour ton oreille "
                    "juste. Si ta route croise un jour un gardien de pierre au coeur "
                    "d'un temple englouti, souviens-toi : la rune qui luit sur son "
                    "front est son ame meme. Efface-la, et il retournera au silence.' "
                    "Le tresor des Cavernes Oubliees est entre vos mains — la legende "
                    "disait vrai, et vous avez survecu pour la raconter a votre tour."
                ),
                "image": None,
                "transitions": {"continue": END_VICTORY},
            },
            "epilogue_combat": {
                "type": "narration",
                "text": (
                    "La Doyenne s'affaisse sans un cri, avec la lenteur d'une montagne "
                    "qui s'endort, et la lueur pale de sa peau s'eteint doucement. Le "
                    "tresor des Cavernes Oubliees est entre vos mains, mais la caverne "
                    "vous semble soudain plus silencieuse que jamais — la legende "
                    "disait vrai, et vous l'aurez payee au prix fort."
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
                # "La pierre lasse, rongee par un ennemi patient" : premier indice de
                # l'enigme du temps (epreuve_de_larchiviste) — l'indice est dans le decor.
                "text": (
                    "Le couloir menant au temple s'est partiellement effondre. Il faut trouver "
                    "un chemin a travers les gravats sans se retrouver bloque ni se blesser — "
                    "la pierre elle-meme semble lasse, rongee par un ennemi invisible et "
                    "patient."
                ),
                "resolution": "jugement",
                "image": None,
                "reward": {"resource": "stamina", "amount": 15},
                "penalty": {"amount": 10},
                "transitions": {"REUSSITE": "porte", "PARTIEL": "porte", "ECHEC": "porte"},
            },
            "porte": {
                # Enigme deterministe (etait un simple jugement avant la refonte
                # 2026-07-15) : deux voies assumees — la methode ou la force — et le
                # deuxieme indice du temps (les symboles a demi effaces par les ages).
                "type": "enigme",
                "text": (
                    "Une porte de pierre gravee de symboles anciens, a demi effaces par les "
                    "ages, se dresse devant vous. En son centre, un mecanisme de disques "
                    "croutes de calcaire semble attendre une main attentive — a moins de "
                    "passer en force."
                ),
                "image": None,
                "triggers": [
                    {
                        "id": "actionner_mecanisme",
                        "match": (
                            "examiner, nettoyer, aligner ou actionner avec soin le mecanisme, "
                            "les disques ou les symboles de la porte"
                        ),
                        "outcome_hint": (
                            "Les disques pivotent un a un sous les doigts du joueur, le "
                            "calcaire cede en fine poussiere, et la porte s'ouvre sans un "
                            "bruit sur les tenebres du temple."
                        ),
                    },
                    {
                        "id": "forcer",
                        "match": (
                            "forcer, defoncer, briser ou fracasser la porte ou son mecanisme "
                            "par la force brute ou la magie"
                        ),
                        "outcome_hint": (
                            "La porte cede dans un fracas de pierre brisee qui roule sous "
                            "les voutes du temple — quelque chose, dans les profondeurs, "
                            "l'a entendu."
                        ),
                    },
                ],
                "transitions": {
                    "actionner_mecanisme": "golem",
                    "forcer": "golem_embuscade",
                },
            },
            "golem": {
                "type": "combat",
                "enemy_key": "golem_de_pierre",
                "image": None,
                "transitions": {"victory": "sanctuaire", "flee": END_FLEE},
            },
            "golem_embuscade": {
                "type": "combat",
                "enemy_key": "golem_de_pierre",
                "intro_override": (
                    "En forcant la porte, vous declenchez un mecanisme : le golem de pierre "
                    "se reveille et vous charge avant meme que vous ayez repris vos esprits. "
                    "Sur son front, une rune gravee s'embrase, battant comme un coeur affole."
                ),
                "image": None,
                "transitions": {"victory": "sanctuaire", "flee": END_FLEE},
            },
            "sanctuaire": {
                "type": "narration",
                # Dernier indice du temps avant l'epreuve : les noms polis par une
                # main invisible et patiente.
                "text": (
                    "Le golem s'effondre dans un dernier grincement de pierre. Derriere lui, "
                    "un escalier etroit descend au coeur du temple et debouche dans une "
                    "crypte aux murs couverts de noms graves en colonnes — des generations "
                    "entieres de l'ordre disparu. La plupart des noms sont a demi effaces, "
                    "comme polis par une main invisible et patiente. Au centre, sur un autel "
                    "nu, repose un coffret de pierre : le secret que vous etes venu chercher."
                ),
                "image": None,
                "transitions": {"continue": "epreuve_de_larchiviste"},
            },
            "epreuve_de_larchiviste": {
                "type": "enigme",
                "text": (
                    "Entre vous et le coffret, l'air se condense : une silhouette spectrale "
                    "se leve d'entre les steles, drapee de robes d'erudit, deux braises "
                    "pales en guise de regard. 'Je suis le dernier archiviste de cet ordre, "
                    "voyageur, et mon serment m'a survecu. Nul n'emporte notre secret sans "
                    "repondre a mon epreuve. Ecoute : sans dents je ronge la pierre, sans "
                    "mains j'efface les noms, sans jambes je ne m'arrete jamais ; nul ne "
                    "m'a jamais vu passer, et pourtant tout ce que tu vois ici est mon "
                    "oeuvre. Qui suis-je ? Tu as trois chances.'"
                ),
                "image": None,
                "max_attempts": 3,
                "riddle_master": (
                    "le Dernier Archiviste, spectre du dernier maitre d'un ordre efface "
                    "par les siecles, qui garde le secret de l'ordre par serment. Voix "
                    "posee d'erudit, las mais digne ; il pese chaque reponse comme on "
                    "pese un manuscrit, honore la reflexion et meprise la precipitation."
                ),
                "no_match_hint": (
                    "La reponse est fausse. L'Archiviste ferme les yeux un instant, comme "
                    "decu, et les braises pales de son regard se font plus froides."
                ),
                "failure_hint": (
                    "C'etait la derniere chance : l'Archiviste se redresse de toute sa "
                    "hauteur, et sa silhouette spectrale s'embrase d'une lumiere froide "
                    "qui fait trembler les steles."
                ),
                "triggers": [
                    {
                        "id": "bonne_reponse",
                        "match": (
                            "repondre a l'enigme : le temps, les siecles, les annees, les "
                            "ages qui passent"
                        ),
                        "outcome_hint": (
                            "C'est la bonne reponse : le temps, celui-la meme qui a "
                            "effondre le couloir, ronge la pierre, efface les symboles de "
                            "la porte et poli les noms des steles. L'Archiviste s'incline "
                            "et s'ecarte du coffret."
                        ),
                    },
                    {
                        "id": "defier",
                        "match": (
                            "attaquer l'archiviste, refuser son epreuve ou se jeter sur le "
                            "coffret sans repondre"
                        ),
                        "outcome_hint": (
                            "Le joueur refuse l'epreuve : l'Archiviste soupire — 'Ainsi "
                            "soit-il' — et sa silhouette spectrale se dresse entre les "
                            "steles, aureolee d'une lumiere froide."
                        ),
                    },
                ],
                "transitions": {
                    "bonne_reponse": "epilogue_sagesse",
                    "defier": "archiviste_combat",
                    "ECHEC_FINAL": "archiviste_combat",
                },
            },
            "archiviste_combat": {
                "type": "combat",
                "enemy_key": "dernier_archiviste",
                "intro_override": (
                    "Le Dernier Archiviste s'avance entre les steles, et le froid des "
                    "siecles descend sur la crypte. Le spectre ne montre ni haine ni "
                    "plaisir : seulement le devoir d'un serment qui a survecu a la mort "
                    "elle-meme."
                ),
                "image": None,
                "transitions": {"victory": "epilogue_combat", "flee": END_FLEE},
            },
            "epilogue_sagesse": {
                "type": "narration",
                "text": (
                    "L'Archiviste s'ecarte du coffret et s'incline avec une lenteur "
                    "ceremonieuse. 'Le temps a eu raison de mon ordre, voyageur, mais il "
                    "ne peut rien contre ceux qui savent le regarder en face. Emporte "
                    "notre secret — il est desormais ta charge.' Le coffret de pierre "
                    "s'ouvre sous vos doigts, et le secret de l'ordre disparu est enfin "
                    "votre. Derriere vous, le spectre se dissout doucement parmi les noms "
                    "des siens, son serment enfin accompli."
                ),
                "image": None,
                "transitions": {"continue": END_VICTORY},
            },
            "epilogue_combat": {
                "type": "narration",
                "text": (
                    "La silhouette de l'Archiviste se disperse en volutes pales qui "
                    "retombent parmi les steles comme une poussiere de parchemin. Le "
                    "coffret de pierre s'ouvre sous vos doigts : le secret de l'ordre "
                    "disparu est enfin votre — mais dans le silence de la crypte, vous ne "
                    "pouvez vous defaire du sentiment d'avoir eteint la derniere memoire "
                    "d'un monde."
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
                "transitions": {"victory": "epreuve_du_gardien", "flee": END_FLEE},
            },
            "epreuve_du_gardien": {
                "type": "enigme",
                "text": (
                    "Le bandit vaincu, vous atteignez enfin l'autre rive — mais une "
                    "silhouette colossale barre la sortie du pont : un ogre ancien, a la "
                    "peau grise comme la pierre, assis la depuis des ages. Sa voix "
                    "rocailleuse couvre le grondement du ravin : 'Nul ne passe sans "
                    "repondre a mon epreuve, voyageur. Ecoute bien : sans jambes, je "
                    "cours du matin au soir ; sans bouche, je murmure ; plus tu "
                    "t'approches de moi, plus fort tu m'entends. Qui suis-je ? Tu as "
                    "trois chances.'"
                ),
                "image": None,
                "max_attempts": 3,
                "riddle_master": (
                    "le gardien du pont, un ogre ancien a la peau grise comme la "
                    "pierre, qui pose son epreuve aux voyageurs depuis des ages. Voix "
                    "rocailleuse et lente, phrases courtes. Digne et solennel, sans "
                    "moquerie ni colere : il pese chaque reponse comme on pese une "
                    "pierre, et honore l'effort de reflexion meme quand il refuse la "
                    "reponse."
                ),
                "no_match_hint": (
                    "La reponse est fausse. Le gardien secoue lentement sa tete massive "
                    "et sa patience s'amenuise."
                ),
                "failure_hint": (
                    "C'etait la derniere chance : le gardien se leve de toute sa "
                    "hauteur, fait craquer ses poings et s'avance pour ecraser "
                    "l'insolent."
                ),
                "triggers": [
                    {
                        "id": "bonne_reponse",
                        "match": (
                            "repondre a l'enigme : la riviere, le torrent, le cours "
                            "d'eau, le ruisseau, le fleuve — l'eau qui coule (comme "
                            "celle du ravin sous le pont)"
                        ),
                        "outcome_hint": (
                            "C'est la bonne reponse : le torrent qui gronde au fond du "
                            "ravin, celui-la meme qu'on entend de plus en plus fort en "
                            "traversant le pont. Le gardien hoche lentement la tete et "
                            "s'ecarte pour liberer le passage."
                        ),
                    },
                    {
                        "id": "defier",
                        "match": (
                            "attaquer le gardien, refuser son epreuve ou tenter de "
                            "forcer le passage sans repondre"
                        ),
                        "outcome_hint": (
                            "Le joueur refuse l'epreuve : le gardien se leve sans "
                            "colere, presque avec respect, et se met en garde pour le "
                            "combat."
                        ),
                    },
                ],
                "transitions": {
                    "bonne_reponse": "epilogue_sagesse",
                    "defier": "gardien_combat",
                    "ECHEC_FINAL": "gardien_combat",
                },
            },
            "gardien_combat": {
                "type": "combat",
                "enemy_key": "gardien_du_pont",
                "intro_override": (
                    "Le gardien du pont s'avance, et chaque pas fait trembler les "
                    "planches au-dessus du vide. L'ogre ancien ne montre ni haine ni "
                    "plaisir : seulement le devoir de celui qui garde ce passage depuis "
                    "des ages."
                ),
                "image": None,
                "transitions": {"victory": "epilogue_combat", "flee": END_FLEE},
            },
            "epilogue_sagesse": {
                "type": "narration",
                # Recompense de la voie de la sagesse : un secret du bestiaire — le
                # finisher du troll (bestiaire.py), utilisable dans les_cavernes_oubliees.
                # L'intelligence dans un scenario accelere la progression dans un autre.
                "text": (
                    "Le gardien s'incline imperceptiblement tandis que vous passez : "
                    "'Rares sont ceux qui ecoutent le monde autour d'eux, voyageur.' "
                    "Puis il se penche, et sa voix rocailleuse descend jusqu'au "
                    "murmure : 'Un present pour ta sagesse. Si ta route croise un jour "
                    "un vieux troll des cavernes, regarde les fissures bleues qui "
                    "veinent sa carapace : c'est sa vie meme qui luit la. Frappe au "
                    "coeur d'une fissure, et le colosse tombera d'un seul coup.' "
                    "Derriere vous, le torrent gronde toujours au fond du ravin, et la "
                    "route de la capitale s'ouvre enfin, sans autre embuche."
                ),
                "image": None,
                "transitions": {"continue": END_VICTORY},
            },
            "epilogue_combat": {
                "type": "narration",
                "text": (
                    "Le colosse s'effondre dans un fracas qui ebranle tout le pont, et "
                    "le silence retombe sur le ravin. Vous enjambez le gardien dechu, "
                    "les jambes tremblantes : la route de la capitale est ouverte, mais "
                    "vous l'aurez payee au prix fort."
                ),
                "image": None,
                "transitions": {"continue": END_VICTORY},
            },
        },
    },
    "les_brumes_de_morteroche": {
        # Scenario d'horreur (2026-07-16) : un village mort en une nuit, sans une
        # blessure. Enigme finale : LA PEUR — l'indice est seme dans tout le decor
        # (portes griffees de l'interieur, journal du refuge, visages figes de la nef).
        "start": "intro",
        "scenes": {
            "intro": {
                "type": "narration",
                # Premier indice de l'enigme de la peur : des portes griffees de
                # l'interieur — ce qui tuait etait DEDANS, avec eux.
                "text": (
                    "Morteroche s'est tue il y a trois lunes : plus une lumiere aux "
                    "fenetres, plus un marchand sur la route, plus un voyageur qui en "
                    "revienne. Les rares qui s'en sont approches parlent de portes "
                    "griffees de l'interieur, et refusent d'en dire davantage, le "
                    "regard fuyant. Vous franchissez la palissade au crepuscule, dans "
                    "une brume qui etouffe jusqu'au son de vos pas, decide a decouvrir "
                    "ce qui a tue le village — et a rendre le repos a ses morts."
                ),
                "image": None,
                "transitions": {"continue": "grand_rue"},
            },
            "grand_rue": {
                "type": "narrative",
                # Deuxieme occurrence des portes griffees de l'interieur : ceux qui
                # s'etaient enfermes fuyaient quelque chose qui etait deja avec eux.
                "text": (
                    "La grand-rue de Morteroche s'enfonce dans la brume entre les "
                    "maisons mortes. Toutes les portes sont barricadees de l'interieur "
                    "— et griffees de l'interieur aussi, comme si ceux qui s'etaient "
                    "enfermes avaient fini par vouloir fuir leur propre refuge. "
                    "Charrettes renversees, pave effondre : il faut choisir sa route "
                    "avec soin dans ce dedale abandonne."
                ),
                "resolution": "jugement",
                "image": None,
                "reward": {"resource": "stamina", "amount": 15},
                "penalty": {"amount": 10},
                "transitions": {"REUSSITE": "fossoyeur", "PARTIEL": "fossoyeur", "ECHEC": "ruelles"},
            },
            "ruelles": {
                "type": "narration",
                "text": (
                    "Un effondrement barre la grand-rue : impossible de passer sans un "
                    "detour. Vous coupez par les ruelles etroites derriere les maisons, "
                    "la ou la brume est si epaisse qu'on distingue a peine sa propre "
                    "main — et ou chaque drap oublie sur un fil semble suivre vos pas."
                ),
                "image": None,
                "transitions": {"continue": "fossoyeur_embuscade"},
            },
            "fossoyeur": {
                "type": "combat",
                "enemy_key": "fossoyeur_pendu",
                "intro_override": (
                    "La grand-rue debouche sur le cimetiere du village : des dizaines "
                    "de tombes fraiches, creusees a la hate, et d'autres, beantes, qui "
                    "attendent encore. Une silhouette y travaille dans la brume, pelle "
                    "en main, avec la regularite d'un metronome. Le fossoyeur pendu se "
                    "retourne vers vous sans un mot — a son cou pend toujours la corde "
                    "de chanvre qui l'a etrangle, et sa main libre la ramene contre sa "
                    "poitrine, loin de vous."
                ),
                "image": None,
                "transitions": {"victory": "depouille_fossoyeur", "flee": END_FLEE},
            },
            "fossoyeur_embuscade": {
                "type": "combat",
                "enemy_key": "fossoyeur_pendu",
                "intro_override": (
                    "Les ruelles debouchent sur l'arriere du cimetiere, au milieu des "
                    "tombes fraiches. Vous ne voyez la pelle qu'au dernier instant : le "
                    "fossoyeur pendu creusait la, dans la brume, et son outil s'abat "
                    "vers vous sans un mot. A chacun de ses gestes, la corde de chanvre "
                    "qui l'a etrangle claque contre sa poitrine — et sa main libre "
                    "l'ecarte de votre portee, comme un tresor."
                ),
                "image": None,
                "transitions": {"victory": "depouille_fossoyeur", "flee": END_FLEE},
            },
            "depouille_fossoyeur": {
                "type": "enigme",
                "text": (
                    "Le fossoyeur git en travers d'une tombe a demi creusee, sa pelle "
                    "encore serree dans ses poings gris. Sa veste de croque-mort, "
                    "raidie par la terre, laisse deviner un trousseau passe a sa "
                    "ceinture. Au-dela des tombes, la masse noire de la chapelle perce "
                    "la brume — c'est la que le village entier semblait converger."
                ),
                "image": None,
                "triggers": [
                    {
                        "id": "fouiller",
                        "match": "fouiller le cadavre, la veste, la ceinture ou les affaires du fossoyeur",
                        "gives_item": "cle_chapelle",
                        "outcome_hint": (
                            "En fouillant la depouille, le joueur detache de sa "
                            "ceinture une lourde cle de fer noir — de quoi ouvrir une "
                            "porte massive."
                        ),
                    },
                    {
                        "id": "continuer",
                        "match": "poursuivre sa route vers la chapelle sans s'attarder sur le cadavre",
                        "outcome_hint": (
                            "Le joueur laisse la depouille du fossoyeur derriere lui "
                            "et traverse le cimetiere vers la chapelle."
                        ),
                    },
                ],
                "transitions": {"fouiller": "repos", "continuer": "repos"},
            },
            "repos": {
                "type": "rest",
                # Deuxieme indice de la peur, glisse dans le calme du repos : le
                # journal — "elle ne force aucune porte, nos coeurs cedent un a un".
                "text": (
                    "Le porche d'une maison au seuil du cimetiere vous offre un abri "
                    "pour reprendre votre souffle. Par la fenetre brisee, vous "
                    "apercevez une table encore dressee, les assiettes pleines — et un "
                    "journal ouvert, dont la derniere ligne se lit d'ici : 'Elle ne "
                    "force aucune porte. Elle n'en a pas besoin. Elle attend, et nos "
                    "coeurs cedent un a un.'"
                ),
                "restore_fraction": 0.5,
                "image": None,
                "transitions": {"continue": "porte_chapelle"},
            },
            "porte_chapelle": {
                "type": "enigme",
                "text": (
                    "La chapelle de Morteroche dresse sa facade noire au-dessus de la "
                    "brume. Ses portes de chene, bardees de fer, sont fermees a double "
                    "tour — le village entier semble s'etre refugie ici, et personne "
                    "n'est ressorti. Le bois des battants porte lui aussi de longues "
                    "griffures, cote nef. Une serrure de fer noir attend une cle, a "
                    "moins de passer en force."
                ),
                "image": None,
                "triggers": [
                    {
                        "id": "ouvrir_avec_cle",
                        "match": (
                            "introduire ou tourner une cle dans la serrure de la "
                            "chapelle — uniquement avec une cle, pas du crochetage "
                            "avec un autre objet"
                        ),
                        "requires_items": ["cle_chapelle"],
                        "outcome_hint": (
                            "La lourde cle de fer noir tourne dans la serrure et les "
                            "portes de la chapelle s'ouvrent sans un bruit sur la nef "
                            "obscure."
                        ),
                        "missing_hint": (
                            "Le joueur cherche de quoi actionner la serrure, mais il "
                            "ne possede rien qui puisse y entrer."
                        ),
                    },
                    {
                        "id": "forcer",
                        "match": (
                            "forcer, defoncer, briser ou fracasser les portes de la "
                            "chapelle par la force brute ou la magie"
                        ),
                        "outcome_hint": (
                            "Les portes cedent dans un fracas de bois brise qui roule "
                            "longuement sous les voutes — quelque chose, dans la nef, "
                            "l'a entendu."
                        ),
                    },
                    {
                        "id": "rebrousser_chemin",
                        "match": "faire demi-tour, revenir sur ses pas vers le cimetiere",
                        "outcome_hint": (
                            "Le joueur laisse la chapelle derriere lui et redescend "
                            "vers le cimetiere."
                        ),
                    },
                ],
                "transitions": {
                    "ouvrir_avec_cle": "goule",
                    "forcer": "goule_embuscade",
                    "rebrousser_chemin": "retour_cimetiere",
                },
            },
            "retour_cimetiere": {
                "type": "narration",
                "text": (
                    "Vous redescendez vers le cimetiere a travers la brume, entre les "
                    "tombes fraiches, jusqu'a la depouille du fossoyeur."
                ),
                "image": None,
                "transitions": {"continue": "depouille_retour"},
            },
            "depouille_retour": {
                "type": "enigme",
                "text": (
                    "Le fossoyeur git toujours en travers de sa tombe a demi creusee, "
                    "sa veste de croque-mort raidie par la terre. Derriere vous, la "
                    "masse noire de la chapelle attend au-dessus de la brume."
                ),
                "image": None,
                "triggers": [
                    {
                        "id": "fouiller",
                        "match": "fouiller le cadavre, la veste, la ceinture ou les affaires du fossoyeur",
                        "gives_item": "cle_chapelle",
                        "outcome_hint": (
                            "En fouillant la depouille, le joueur detache de sa "
                            "ceinture une lourde cle de fer noir — de quoi ouvrir une "
                            "porte massive."
                        ),
                    },
                    {
                        "id": "repartir",
                        "match": "repartir vers la chapelle, reprendre le chemin en sens inverse",
                        "outcome_hint": (
                            "Le joueur quitte la depouille et remonte vers la "
                            "chapelle."
                        ),
                    },
                ],
                "transitions": {"fouiller": "retour_chapelle", "repartir": "retour_chapelle"},
            },
            "retour_chapelle": {
                "type": "narration",
                "text": (
                    "Vous retraversez le cimetiere et remontez vers la facade noire de "
                    "la chapelle, ou la serrure de fer noir attend toujours."
                ),
                "image": None,
                "transitions": {"continue": "porte_chapelle"},
            },
            "goule": {
                "type": "combat",
                "enemy_key": "goule_du_charnier",
                "intro_override": (
                    "Les portes s'ouvrent sans un bruit sur la nef silencieuse, "
                    "eclairee par les restes d'un vitrail. Entre les bancs renverses, "
                    "une forme decharnee releve la tete d'un corps qu'elle fouillait : "
                    "la goule du charnier se coule vers vous par-dessus les prie-Dieu, "
                    "en decrivant un large detour pour eviter le benitier de pierre — "
                    "ses naseaux fument a l'approche de l'eau qui y dort encore."
                ),
                "image": None,
                "transitions": {"victory": "nef", "flee": END_FLEE},
            },
            "goule_embuscade": {
                "type": "combat",
                "enemy_key": "goule_du_charnier",
                "intro_override": (
                    "Le fracas des portes resonne encore sous les voutes quand une "
                    "forme decharnee jaillit d'entre les bancs renverses et vous "
                    "percute de plein fouet. La goule du charnier vous acule contre un "
                    "pilier, griffes deja levees — meme dans sa furie, elle garde ses "
                    "distances avec le benitier de pierre, ses naseaux fumant vers "
                    "l'eau benite qui y dort encore."
                ),
                "image": None,
                "transitions": {"victory": "nef", "flee": END_FLEE},
            },
            "nef": {
                "type": "narration",
                # Dernier indice de la peur avant l'epreuve : morts sans une blessure,
                # visages figes d'effroi — leurs coeurs ont cede, rien ne les a touches.
                "text": (
                    "La goule abattue, la nef retombe dans son silence. Les villageois "
                    "de Morteroche sont la : serres les uns contre les autres au pied "
                    "de l'autel, mains jointes, sans une blessure. Leurs visages sont "
                    "figes dans un effroi que la mort n'a pas suffi a effacer. "
                    "Derriere l'autel, un escalier descend vers la crypte, d'ou monte "
                    "une lueur de cierges."
                ),
                "image": None,
                "transitions": {"continue": "epreuve_de_la_veilleuse"},
            },
            "epreuve_de_la_veilleuse": {
                "type": "enigme",
                "text": (
                    "La crypte s'ouvre au bas des marches, eclairee de cierges qui "
                    "n'ont jamais cesse de bruler. Entre vous et la cloche des morts — "
                    "un bronze noir suspendu au fond, celui qu'on sonne pour rendre "
                    "leur repos aux defunts — se tient une haute silhouette voilee de "
                    "deuil. 'Je suis la Dame de la Veillee, voyageur, et je veille ce "
                    "qui reste de Morteroche. Nul ne sonne la cloche des morts sans "
                    "repondre a mon epreuve. Ecoute : je n'ai ni griffes ni dents, et "
                    "c'est pourtant moi qui ai vide ce village ; aucune porte ne m'a "
                    "jamais arretee, car j'attends deja derriere chacune ; plus tu me "
                    "fuis, plus je grandis ; nomme-moi en face, et je ne suis plus "
                    "rien. Qui suis-je ? Tu as trois chances.'"
                ),
                "image": None,
                "max_attempts": 3,
                "riddle_master": (
                    "la Dame de la Veillee, derniere ame de Morteroche, restee apres "
                    "la mort de tous pour veiller les siens. Haute silhouette voilee "
                    "de deuil, voix douce et grave qui semble venir de tres loin ; "
                    "digne et sans moquerie, elle porte le chagrin de tout un village "
                    "et pese chaque reponse avec la patience d'une veillee funebre. "
                    "Elle honore ceux qui regardent l'obscurite en face."
                ),
                "no_match_hint": (
                    "La reponse est fausse. La Dame incline lentement son voile, et "
                    "toutes les flammes des cierges se couchent en meme temps, comme "
                    "sous un souffle froid."
                ),
                "failure_hint": (
                    "C'etait la derniere chance : la Dame se redresse, son voile se "
                    "souleve sans reveler aucun visage, et le froid des tombes se "
                    "referme sur la crypte."
                ),
                "triggers": [
                    {
                        "id": "bonne_reponse",
                        "match": (
                            "repondre a l'enigme : la peur, la terreur, l'effroi, "
                            "l'epouvante, la panique — la peur elle-meme"
                        ),
                        "outcome_hint": (
                            "C'est la bonne reponse : la peur, celle-la meme qui a "
                            "griffe les portes de l'interieur et fige les visages de "
                            "la nef — elle a vide Morteroche sans porter un seul coup. "
                            "La Dame incline son voile et s'ecarte lentement de la "
                            "cloche des morts."
                        ),
                    },
                    {
                        "id": "defier",
                        "match": (
                            "attaquer la dame, refuser son epreuve ou tenter "
                            "d'atteindre et de sonner la cloche sans repondre"
                        ),
                        "outcome_hint": (
                            "Le joueur refuse l'epreuve : la Dame de la Veillee glisse "
                            "entre les cierges, sans colere, et se dresse entre lui et "
                            "la cloche des morts."
                        ),
                    },
                ],
                "transitions": {
                    "bonne_reponse": "epilogue_sagesse",
                    "defier": "veilleuse_combat",
                    "ECHEC_FINAL": "veilleuse_combat",
                },
            },
            "veilleuse_combat": {
                "type": "combat",
                "enemy_key": "dame_de_la_veillee",
                "intro_override": (
                    "La Dame de la Veillee glisse entre les cierges, et le froid des "
                    "tombes descend sur la crypte. Elle ne montre ni haine ni colere : "
                    "seulement le devoir de celle qui veille les morts de Morteroche — "
                    "et qui les defendra jusqu'au bout."
                ),
                "image": None,
                "transitions": {"victory": "epilogue_combat", "flee": END_FLEE},
            },
            "epilogue_sagesse": {
                "type": "narration",
                # Recompense de la voie de la sagesse : paroles de la Dame — pas de
                # secret de bestiaire (retour utilisateur du 2026-07-15).
                "text": (
                    "'La peur, voyageur. Elle est entree sans forcer une seule porte, "
                    "et les coeurs de Morteroche ont cede un a un — il n'y a jamais "
                    "rien eu d'autre derriere leurs verrous.' La Dame s'ecarte de la "
                    "cloche, et sa voix descend jusqu'au murmure : 'Tu l'as nommee en "
                    "face : elle n'a plus de prise sur toi. Rares sont ceux qui "
                    "comprennent que l'obscurite ne devore que ceux qui lui tournent "
                    "le dos.' Ensemble, vous achevez la veillee interrompue : la "
                    "cloche des morts sonne une fois, longuement, et dans la nef "
                    "au-dessus les visages figes se detendent enfin. Quand vous "
                    "ressortez, la brume s'est levee sur Morteroche. Le village est "
                    "mort — mais il repose."
                ),
                "image": None,
                "transitions": {"continue": END_VICTORY},
            },
            "epilogue_combat": {
                "type": "narration",
                "text": (
                    "La Dame s'affaisse sans un bruit, et son voile se pose sur les "
                    "dalles comme un oiseau abattu. Seul parmi les cierges, vous "
                    "achevez la veillee interrompue tant bien que mal : la cloche des "
                    "morts sonne une fois, et dans la nef au-dessus les visages figes "
                    "se detendent enfin. Quand vous ressortez, la brume s'est levee "
                    "sur Morteroche — les morts reposent, mais plus personne ne les "
                    "veille, et vous emportez le silence du village avec vous."
                ),
                "image": None,
                "transitions": {"continue": END_VICTORY},
            },
        },
    },
    "le_val_des_ecorches": {
        # Scenario gore (2026-07-16) : un champ de bataille jamais enseveli, ou les
        # morts ne pourrissent pas — quelqu'un les recoud. Enigme finale : LE SANG —
        # l'indice sature le decor (terre rouge qui boit encore, ruisseau qui coule
        # rouge, sol de l'hopital gorge et jamais seche).
        "start": "intro",
        "scenes": {
            "intro": {
                "type": "narration",
                # Premier indice de l'enigme du sang : la terre rouge qui boit encore.
                "text": (
                    "On appelait autrefois ce vallon le Val Clair. Puis deux armees "
                    "s'y sont rencontrees, et s'y sont entretuees jusqu'au dernier "
                    "homme — trois jours et trois nuits, dit-on, sans quartier ni "
                    "retraite. Personne n'a enterre personne. Vingt ans plus tard, la "
                    "terre y est toujours rouge, comme si elle buvait encore, et les "
                    "pillards qui s'y aventurent ne reviennent pas : on murmure que "
                    "la-bas, les morts ne se contentent pas de pourrir. Vous "
                    "descendez dans le Val des Ecorches pour comprendre ce qui "
                    "empeche deux armees de dormir — et y mettre fin."
                ),
                "image": None,
                "transitions": {"continue": "champ_dossements"},
            },
            "champ_dossements": {
                "type": "narrative",
                "text": (
                    "Le fond du val est un champ d'ossements a perte de brume : "
                    "caparacons rouilles, chariots eventres, os brises meles a la "
                    "boue. Le sol lui-meme est traitre — par endroits, la terre "
                    "s'ouvre sur des poches de charnier ou l'on s'enfonce jusqu'a la "
                    "taille. Chaque pas se choisit, entre la rouille qui coupe et la "
                    "boue rouge qui aspire."
                ),
                "resolution": "jugement",
                "image": None,
                "reward": {"resource": "stamina", "amount": 15},
                "penalty": {"amount": 10},
                "transitions": {"REUSSITE": "ecorche", "PARTIEL": "ecorche", "ECHEC": "fondriere"},
            },
            "fondriere": {
                "type": "narration",
                "text": (
                    "La terre cede sous votre poids : vous voila jusqu'a la poitrine "
                    "dans une poche de charnier, parmi les os et les uniformes des "
                    "deux armees. Le temps de vous en extraire, couvert d'une boue "
                    "rouge qui empeste le fer, quelque chose dans la brume s'est mis "
                    "en mouvement."
                ),
                "image": None,
                "transitions": {"continue": "ecorche_embuscade"},
            },
            "ecorche": {
                "type": "combat",
                "enemy_key": "ecorche_errant",
                "intro_override": (
                    "Au milieu du champ, un tumulus de chairs se dresse lentement a "
                    "votre approche : un ecorche errant, patchwork d'hommes sans peau "
                    "ou les uniformes des deux armees sont cousus a meme les muscles "
                    "par un gros fil noir. Une plainte a plusieurs voix sort de ses "
                    "bouches, et il se recroqueville d'instinct, comme pour "
                    "soustraire ses coutures a votre lame."
                ),
                "image": None,
                "transitions": {"victory": "depouille_ecorche", "flee": END_FLEE},
            },
            "ecorche_embuscade": {
                "type": "combat",
                "enemy_key": "ecorche_errant",
                "intro_override": (
                    "Vous n'avez pas fait dix pas hors de la fondriere qu'une masse "
                    "surgit de la brume : un ecorche errant, patchwork d'hommes sans "
                    "peau cousus par un gros fil noir, se jette sur vous de tout son "
                    "poids de chairs depareillees. Meme dans sa charge, il garde ses "
                    "coutures repliees contre lui, loin de votre lame."
                ),
                "image": None,
                "transitions": {"victory": "depouille_ecorche", "flee": END_FLEE},
            },
            "depouille_ecorche": {
                "type": "enigme",
                "text": (
                    "L'ecorche s'est affaisse en un fatras de chairs et d'uniformes "
                    "meles. Au coeur de l'amas, un officier est reste presque entier, "
                    "son uniforme a galons cousu aux chairs voisines — quelque chose "
                    "de metallique luit a son cou. Plus loin, la brume s'ouvre sur "
                    "les ruines d'un fortin adosse a la falaise : l'ancien hopital de "
                    "campagne du val."
                ),
                "image": None,
                "triggers": [
                    {
                        "id": "fouiller",
                        "match": "fouiller l'amas de chairs, le corps de l'officier ou son uniforme",
                        "gives_item": "cle_fortin",
                        "outcome_hint": (
                            "En ecartant les chairs cousues, le joueur detache du cou "
                            "de l'officier une cle de fer frappee aux armes d'une des "
                            "deux armees."
                        ),
                    },
                    {
                        "id": "continuer",
                        "match": "poursuivre sa route vers le fortin sans s'attarder sur les restes",
                        "outcome_hint": (
                            "Le joueur laisse l'amas de chairs derriere lui et marche "
                            "vers le fortin."
                        ),
                    },
                ],
                "transitions": {"fouiller": "repos", "continuer": "repos"},
            },
            "repos": {
                "type": "rest",
                # Deuxieme indice du sang : le ruisseau qui coule rouge vingt ans apres.
                "text": (
                    "Un abri d'artillerie effondre vous offre un repit, adosse a la "
                    "falaise. En contrebas coule le ruisseau du val — vingt ans apres "
                    "la bataille, son eau court toujours rouge, comme si le val "
                    "saignait encore. Vous reprenez votre souffle au bruit de cette "
                    "eau qui n'a jamais desaoule du fer."
                ),
                "restore_fraction": 0.5,
                "image": None,
                "transitions": {"continue": "porte_fortin"},
            },
            "porte_fortin": {
                "type": "enigme",
                "text": (
                    "Le fortin de l'hopital de campagne barre le fond du val, adosse "
                    "a la falaise. Sa porte de fer, marquee du caducee des "
                    "chirurgiens, est verrouillee — de l'interieur montent un remugle "
                    "de viande et un bruit regulier, comme une mastication. Une "
                    "serrure d'officier attend sa cle, a moins de passer en force."
                ),
                "image": None,
                "triggers": [
                    {
                        "id": "ouvrir_avec_cle",
                        "match": (
                            "introduire ou tourner une cle dans la serrure du fortin "
                            "— uniquement avec une cle, pas du crochetage avec un "
                            "autre objet"
                        ),
                        "requires_items": ["cle_fortin"],
                        "outcome_hint": (
                            "La cle de fer de l'officier tourne dans la serrure et la "
                            "porte du fortin s'ouvre sans bruit sur la cour "
                            "interieure."
                        ),
                        "missing_hint": (
                            "Le joueur cherche de quoi actionner la serrure, mais il "
                            "ne possede rien qui puisse y entrer."
                        ),
                    },
                    {
                        "id": "forcer",
                        "match": (
                            "forcer, defoncer, briser ou fracasser la porte du fortin "
                            "par la force brute ou la magie"
                        ),
                        "outcome_hint": (
                            "La porte de fer cede dans un fracas de gonds arraches "
                            "qui roule contre la falaise — dans la cour, la "
                            "mastication s'arrete net."
                        ),
                    },
                    {
                        "id": "rebrousser_chemin",
                        "match": "faire demi-tour, revenir sur ses pas vers le champ d'ossements",
                        "outcome_hint": (
                            "Le joueur laisse le fortin derriere lui et retourne vers "
                            "le champ d'ossements."
                        ),
                    },
                ],
                "transitions": {
                    "ouvrir_avec_cle": "charognard",
                    "forcer": "charognard_embuscade",
                    "rebrousser_chemin": "retour_champ",
                },
            },
            "retour_champ": {
                "type": "narration",
                "text": (
                    "Vous rebroussez chemin a travers le champ d'ossements, entre les "
                    "poches de charnier desormais reperees, jusqu'a l'amas de chairs "
                    "de l'ecorche."
                ),
                "image": None,
                "transitions": {"continue": "depouille_retour"},
            },
            "depouille_retour": {
                "type": "enigme",
                "text": (
                    "L'amas de chairs de l'ecorche git toujours dans la boue rouge, "
                    "l'officier a galons presque entier en son coeur. Derriere vous, "
                    "la porte de fer du fortin attend au fond du val."
                ),
                "image": None,
                "triggers": [
                    {
                        "id": "fouiller",
                        "match": "fouiller l'amas de chairs, le corps de l'officier ou son uniforme",
                        "gives_item": "cle_fortin",
                        "outcome_hint": (
                            "En ecartant les chairs cousues, le joueur detache du cou "
                            "de l'officier une cle de fer frappee aux armes d'une des "
                            "deux armees."
                        ),
                    },
                    {
                        "id": "repartir",
                        "match": "repartir vers le fortin, reprendre le chemin en sens inverse",
                        "outcome_hint": (
                            "Le joueur quitte l'amas de chairs et reprend le chemin "
                            "du fortin."
                        ),
                    },
                ],
                "transitions": {"fouiller": "retour_fortin", "repartir": "retour_fortin"},
            },
            "retour_fortin": {
                "type": "narration",
                "text": (
                    "Vous retraversez le champ d'ossements et revenez devant la porte "
                    "de fer du fortin, derriere laquelle la mastication continue, "
                    "reguliere."
                ),
                "image": None,
                "transitions": {"continue": "porte_fortin"},
            },
            "charognard": {
                "type": "combat",
                "enemy_key": "charognard_des_fosses",
                "intro_override": (
                    "La cour du fortin est un garde-manger : des carcasses pendent a "
                    "des crocs de boucher, triees, entamees. Accroupi au centre, un "
                    "charognard des fosses leve sa gueule pleine vers vous — un "
                    "colosse voute au cuir gris, dont la panse distendue, tendue a "
                    "craquer comme une outre trop pleine, ballotte sous lui. Il se "
                    "redresse en la tenant haute, hors d'atteinte."
                ),
                "image": None,
                "transitions": {"victory": "salle_des_blesses", "flee": END_FLEE},
            },
            "charognard_embuscade": {
                "type": "combat",
                "enemy_key": "charognard_des_fosses",
                "intro_override": (
                    "La porte arrachee, le charognard des fosses est deja sur vous : "
                    "le colosse au cuir gris jaillit de son garde-manger de carcasses "
                    "suspendues et charge de tout son poids, la gueule beante. Meme "
                    "dans sa furie, il garde sa panse distendue — tendue a craquer "
                    "comme une outre trop pleine — tournee loin de votre lame."
                ),
                "image": None,
                "transitions": {"victory": "salle_des_blesses", "flee": END_FLEE},
            },
            "salle_des_blesses": {
                "type": "narration",
                # Dernier indice du sang avant l'epreuve : le sol gorge du sang de
                # deux armees, jamais seche. Le bucher du val est pose ici aussi.
                "text": (
                    "Passe la cour, la grande salle de l'hopital est intacte — et "
                    "pleine. Sur des rangees de lits de camp reposent les morts des "
                    "deux armees, recousus avec un soin infini : chaque plaie "
                    "refermee, chaque membre rattache, chaque uniforme repare. Aucun "
                    "ne pourrit. Sous vos pas, la terre battue est noire et grasse — "
                    "gorgee du sang de deux armees, elle n'a jamais seche. Par les "
                    "fenetres du fond, on apercoit le bucher du val, dresse dans la "
                    "cour arriere, pret depuis vingt ans, jamais allume. Au chevet du "
                    "dernier lit, une lampe brule encore."
                ),
                "image": None,
                "transitions": {"continue": "epreuve_de_la_panseuse"},
            },
            "epreuve_de_la_panseuse": {
                "type": "enigme",
                "text": (
                    "Pres de la lampe, une haute silhouette se leve de son ouvrage : "
                    "une femme au tablier raidi de sang seche, une aiguille d'os "
                    "entre les doigts, le regard las de qui n'a pas dormi depuis "
                    "vingt ans. 'Je suis la Panseuse des morts, voyageur. J'ai servi "
                    "les deux armees, et je sers encore ce qu'il en reste : nul ne "
                    "touche a mes morts ni au bucher du val sans repondre a mon "
                    "epreuve. Ecoute : je suis la monnaie dont se paient toutes les "
                    "guerres ; je cours sans jambes tant que l'homme vit, et je "
                    "m'arrete avec lui ; ce val m'a bu trois jours et trois nuits, et "
                    "il en est rouge encore. Qui suis-je ? Tu as trois chances.'"
                ),
                "image": None,
                "max_attempts": 3,
                "riddle_master": (
                    "la Panseuse des morts, chirurgienne des deux armees restee au "
                    "chevet du val depuis vingt ans pour recoudre et veiller ses "
                    "morts. Voix douce et fatiguee, gestes economes ; digne et sans "
                    "moquerie, elle pese chaque reponse comme on ausculte une plaie, "
                    "et honore ceux qui connaissent le vrai prix de la guerre."
                ),
                "no_match_hint": (
                    "La reponse est fausse. La Panseuse reprend son aiguille d'os "
                    "sans un mot, et son regard las se detourne un peu plus."
                ),
                "failure_hint": (
                    "C'etait la derniere chance : la Panseuse se leve de toute sa "
                    "hauteur, pose son aiguille au chevet du lit, et denoue son "
                    "tablier raidi comme on se prepare a une longue operation."
                ),
                "triggers": [
                    {
                        "id": "bonne_reponse",
                        "match": (
                            "repondre a l'enigme : le sang, le sang verse, le sang "
                            "des soldats ou des armees"
                        ),
                        "outcome_hint": (
                            "C'est la bonne reponse : le sang, celui-la meme qui a "
                            "rougi la terre du val, teint son ruisseau et gorge le "
                            "sol de l'hopital — la monnaie dont les deux armees ont "
                            "paye leur guerre. La Panseuse pose son aiguille et "
                            "incline la tete."
                        ),
                    },
                    {
                        "id": "defier",
                        "match": (
                            "attaquer la panseuse, refuser son epreuve ou tenter "
                            "d'atteindre les morts ou le bucher sans repondre"
                        ),
                        "outcome_hint": (
                            "Le joueur refuse l'epreuve : la Panseuse pose son "
                            "aiguille d'os au chevet du lit et se dresse entre lui et "
                            "ses morts, sans colere."
                        ),
                    },
                ],
                "transitions": {
                    "bonne_reponse": "epilogue_sagesse",
                    "defier": "panseuse_combat",
                    "ECHEC_FINAL": "panseuse_combat",
                },
            },
            "panseuse_combat": {
                "type": "combat",
                "enemy_key": "panseuse_des_morts",
                "intro_override": (
                    "La Panseuse des morts s'avance entre les lits de camp, son "
                    "tablier raidi de sang craquant comme une cuirasse. Elle ne "
                    "montre ni haine ni peur : seulement la lassitude de celle qui a "
                    "deja tout recousu — et qui defendra ses morts jusqu'au bout."
                ),
                "image": None,
                "transitions": {"victory": "epilogue_combat", "flee": END_FLEE},
            },
            "epilogue_sagesse": {
                "type": "narration",
                # Recompense de la voie de la sagesse : paroles de la Panseuse — pas
                # de secret de bestiaire (retour utilisateur du 2026-07-15).
                "text": (
                    "'Le sang, voyageur. Vingt ans que je le recouds dans des veines "
                    "mortes, comme si je pouvais le rendre. La guerre se paie en sang "
                    "— et tant qu'on l'oublie, elle se paie deux fois.' La Panseuse "
                    "pose son aiguille d'os au chevet du dernier lit et vous mene au "
                    "bucher du val. 'Tu connais le prix : tu n'es pas venu piller. "
                    "Aide-moi a solder les comptes.' Ensemble, vous portez la flamme "
                    "au bucher, et les morts des deux armees brulent enfin — "
                    "recousus, entiers, en uniforme. La Panseuse monte veiller au "
                    "milieu d'eux, droite dans les flammes, et le val, pour la "
                    "premiere fois en vingt ans, se tait."
                ),
                "image": None,
                "transitions": {"continue": END_VICTORY},
            },
            "epilogue_combat": {
                "type": "narration",
                "text": (
                    "La Panseuse s'affaisse entre les lits de camp, son aiguille d'os "
                    "encore aux doigts, et son tablier raidi se fend enfin comme une "
                    "vieille ecorce. Vous portez seul la flamme au bucher du val : "
                    "les morts des deux armees brulent, recousus et entiers, et la "
                    "fumee couvre le vallon des jours durant. Le val se tait enfin — "
                    "mais vous aurez brule avec eux la seule ame qui les a soignes "
                    "jusqu'au bout."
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
                    "dague, pret a defendre son butin, ses breloques d'os cliquetant "
                    "nerveusement a son cou."
                ),
                "image": None,
                "transitions": {"victory": "epilogue", "flee": END_FLEE},
            },
            "confrontation_surprise": {
                "type": "combat",
                "enemy_key": "gobelin_eclaireur",
                "intro_override": (
                    "Vous perdez la piste un instant de trop : le gobelin voleur vous a "
                    "reperes le premier et bondit d'un fourre pour vous prendre de vitesse, "
                    "son collier de gris-gris d'os claquant contre sa poitrine."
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
