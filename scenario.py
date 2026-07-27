"""
Scenarios : chaque scenario est un graphe de scènes réutilisables, adressées par
identifiant — comme les paragraphes numérotés d'un "livre dont vous êtes le héros".
Chaque scène déclare vers quelle(s) scène(s) suivante(s) elle mène SELON SON ISSUE :
un échec ne mène pas forcement au même endroit qu'une réussite.

Structure d'un scenario :
{
    "start": "<id de la scène de départ>",
    "scènes": {
        "<id>": { ... définition de scène ..., "transitions": {"<issue>": "<id ou fin>"} },
        ...
    },
}

Types de scène (briques réutilisables, adressées par id) :
- "narration" : pur moment narratif (ouverture, transition, épilogue), sans appel LLM
                ni jauge modifiée. Affiche "text" et attend une touche pour continuer.
                Issue unique : continue. Sert à donner un vrai début et une vraie fin à
                chaque scenario sans le cout (latence/tokens) d'un appel LLM là où il
                n'apporte rien.
- "narrative" : moment hors combat (obstacle, énigme, dialogue), résolu par un appel
                LLM léger. Issues : REUSSITE, PARTIEL, ECHEC (defeat est implicite si la
                pénalité fait tomber les PV à 0). "reward"/"penalty"/"résolution" comme
                avant (voir REGLES_JEU.md).
- "combat"    : affrontement contre un ennemi du bestiaire ("enemy_key" optionnelle,
                sinon ennemi tire au hasard). Issues : victory, flee (defeat est
                implicite, voir plus bas). "intro_override" (optionnel) remplace le
                texte d'intro par défaut de l'ennemi (utile pour rejouer le même ennemi
                dans un contexte différent, ex: une embuscade suite à un échec ailleurs,
                ou une même créature dans une autre histoire).
- "rest"      : restauration déterministe (aucun appel LLM). Issue unique : continue.
- "énigme"    : énigme déterministe à déclencheurs (voir REGLES_JEU.md §1.13). La scène
                liste des "triggers" : chacun décrit la solution canonique qui le
                déclenche ("match"), d'éventuels objets requis ("requires_items",
                vérifies par le code dans l'inventaire), un objet donne ("gives_item")
                et des textes factuels pour la narration ("outcome_hint" en cas de
                réussite, "missing_hint" si l'approche est bonne mais l'objet manque).
                Le LLM ne fait que du matching sémantique (l'action du joueur
                accomplit-elle un déclencheur ?) puis de la narration informée du
                résultat — les solutions vivent ici, dans le code. Tant qu'aucun
                déclencheur valide ne matche, le joueur reste sur la scène et retente
                (rester bloque fait partie du jeu : la solution existe et se cherche).
                Issues : les ids des déclencheurs (les "transitions" sont indexées par
                ces ids).
                Champs optionnels de scène pour une énigme à essais limités :
                - "max_attempts" : nombre de tentatives ratées autorisées. Une fois
                  épuisées, l'issue devient ENIGME_ECHEC_FINAL (clé de transition
                  réservée, à déclarer dans "transitions") — permet une épreuve du type
                  "trois essais, sinon le combat".
                - "no_match_hint" : texte factuel pour la narration d'une tentative qui
                  ne matche aucun déclencheur (ex : la réaction du personnage qui a posé
                  la question).
                - "failure_hint" : texte factuel pour la narration de la DERNIÈRE
                  tentative ratée (ce qui se passe ensuite, ex : le gardien attaque).
                - "riddle_master" : description du personnage qui pose l'épreuve (voix,
                  caractère). S'il est présent, la narration le fait répondre EN
                  PERSONNE a la tentative précise du joueur — ce que sa proposition
                  évoque, en quoi elle ne satisfait pas les termes ÉNONCÉS de l'énigme
                  (jamais d'element nouveau : l'anti-fuite tient parce que l'énoncé est
                  public). Sans ce champ, narration d'échec sobre et impersonnelle.
                - "solution_words" : garde anti-fuite déterministe (2026-07-27). Liste
                  de mots (minuscules) qui trahiraient la solution s'ils apparaissaient
                  dans la narration d'une tentative RATÉE — utile quand la réponse fait
                  partie du vocabulaire naturel du décor (ex : « la trace » dans un
                  scénario de pistage, que le narrateur peut lâcher en racontant la
                  scène même s'il respecte la consigne). Le code relance l'appel de
                  narration (2 fois max) tant qu'un de ces mots apparaît, puis se
                  replie sur une narration sobre bâtie sur no_match_hint/failure_hint.
                  Jamais appliqué aux réussites (la solution est alors publique).

"image" (réserve, toujours None pour l'instant) : emplacement prévu pour une future
reference d'illustration par scène, quand la surcouche graphique sera ajoutée — avoir
des scènes identifiées par id (plutôt que par position dans une liste) est ce qui rend
cette extension possible sans nouvelle migration.

Fins de scenario — valeurs spéciales de transition, jamais des ids de scène :
- END_VICTORY : le scenario est termine avec succès.
- END_DEFEAT  : le joueur est vaincu (PV à 0, quelle qu'en soit la cause). Une scène
                n'a pas besoin de déclarer explicitement "defeat" dans ses transitions :
                le moteur (main.py) applique cette fin par défaut si l'issue est
                "defeat" et qu'aucune transition spécifique n'est définie.
- END_FLEE    : le joueur quitte les lieux (fuite réussie en combat).

Chaque scenario à un début (une scène "narration" d'ouverture qui pose le contexte),
un déroule (obstacles et combats, avec au moins un embranchement qui divergent selon
l'issue) et une fin (une scène "narration" d'épilogue avant la victoire finale).

Ajouter un scenario ou un embranchement = ajouter/relier des entrées ici ; aucun
changement de code n'est nécessaire.
"""

END_VICTORY = "__victoire__"
END_DEFEAT = "__defaite__"
END_FLEE = "__fuite__"

# Issue réservée des scènes "énigme" à essais limités (max_attempts) : jamais un id de
# déclencheur, toujours en MAJUSCULES pour s'en distinguer visuellement.
ENIGME_ECHEC_FINAL = "ECHEC_FINAL"

# Objets d'inventaire : id -> nom affichable. Seul le code ajoute/vérifie des objets
# (gives_item / requires_items des scènes "énigme") — jamais le LLM.
ITEMS = {
    "cle_rouillee": "Petite clé rouillée",
    "arme_arcanique": "Arme ancienne gravée de runes",
    "cle_chapelle": "Lourde clé de fer noir",
    "cle_fortin": "Clé de fer de l'officier",
}


def scene_image_path(scenario_key: str, scene_id: str, scene: dict) -> str:
    """Chemin (relatif à static/images/) de l'illustration d'une scène : celui fixe
    explicitement via le champ "image" de la scène, ou la convention par défaut
    "<scenario_key>/<scene_id>.png" sinon. Utilise par l'interface web (app.py) et par
    le générateur d'images de substitution (generate_placeholders.py)."""
    return scene.get("image") or f"{scenario_key}/{scene_id}.png"

SCENARIOS = {
    "les_cavernes_oubliees": {
        "start": "intro",
        "scenes": {
            "intro": {
                "type": "narration",
                "text": (
                    "La légende raconte qu'un trésor oublié dort au cœur des Cavernes "
                    "Oubliées, garde par des créatures que plus personne n'a affrontées et "
                    "survécu pour le raconter. Carte en main, vous vous tenez devant l'entrée "
                    "béante, décidé à découvrir la vérité."
                ),
                "image": None,
                "transitions": {"continue": "eboulement"},
            },
            "eboulement": {
                "type": "narrative",
                # Le fracas répété par les galeries : premier indice de l'énigme de
                # l'écho (epreuve_de_la_doyenne) — l'indice est dans le décor.
                "text": (
                    "L'entrée des Cavernes Oubliées est bloquée par un éboulement récent. "
                    "De la roche instable menace de céder au moindre faux pas, et le "
                    "fracas de chaque pierre qui roule se répète longtemps dans les "
                    "galeries, comme si les profondeurs répondaient."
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
                    "À peine le passage dégagé, un gobelin éclaireur surgit de l'obscurité du "
                    "boyau nouvellement ouvert, dague au poing, visiblement dérangé par le "
                    "vacarme de l'éboulement. Ses breloques d'os cliquettent à chacun de ses "
                    "bonds, et il les écarte d'instinct de la flamme de votre torche."
                ),
                "image": None,
                "transitions": {"victory": "cadavre_gobelin", "flee": END_FLEE},
            },
            "chemin_parallele": {
                "type": "narration",
                "text": (
                    "Impossible de dégager assez de roche pour se frayer un passage. Vous "
                    "repérez cependant une fissure plus étroite un peu plus loin : un passage "
                    "naturel qui contourne l'éboulement, au prix d'une progression plus lente "
                    "et hasardeuse à travers la roche."
                ),
                "image": None,
                "transitions": {"continue": "gobelin_embuscade"},
            },
            "gobelin_embuscade": {
                "type": "combat",
                "enemy_key": "gobelin_eclaireur",
                "intro_override": (
                    "Le passage étroit débouche brusquement dans une petite galerie. Surpris "
                    "par votre arrivée inattendue, un gobelin éclaireur dégaine sa dague avant "
                    "que vous ayez pu reprendre vos repères — de sa main libre, il agrippe le "
                    "collier de gris-gris d'os qui pend à son cou, comme pour le protéger de "
                    "la lueur de votre torche."
                ),
                "image": None,
                "transitions": {"victory": "cadavre_gobelin", "flee": END_FLEE},
            },
            "cadavre_gobelin": {
                "type": "enigme",
                "text": (
                    "Le gobelin éclaireur git sur le sol de la galerie, sa dague encore "
                    "serrée dans son poing. Sa besace de cuir, à moitié ouverte, a "
                    "répandu quelques breloques sans valeur. Plus loin, le passage "
                    "s'enfonce dans la pénombre."
                ),
                "image": None,
                "triggers": [
                    {
                        "id": "fouiller",
                        "match": "fouiller le cadavre, la besace ou les affaires du gobelin",
                        "gives_item": "cle_rouillee",
                        "outcome_hint": (
                            "En fouillant la dépouille, le joueur découvre une petite "
                            "clé rouillée pendue à un lacet de cuir autour du cou du "
                            "gobelin."
                        ),
                    },
                    {
                        "id": "continuer",
                        "match": "poursuivre sa route dans la galerie sans s'attarder sur le cadavre",
                        "outcome_hint": (
                            "Le joueur laisse la dépouille derrière lui et s'enfonce "
                            "dans la galerie."
                        ),
                    },
                ],
                "transitions": {"fouiller": "repos", "continuer": "repos"},
            },
            "repos": {
                "type": "rest",
                # Second indice de l'énigme de l'écho, glisse dans le calme du repos.
                "text": (
                    "Une alcôve tranquille vous permet de reprendre votre souffle. Dans "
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
                    "Un long corridor s'enfonce dans l'obscurité. Des dalles légèrement "
                    "surélevées trahissent la présence d'un piège ancien et mortel : mieux vaut "
                    "le contourner ou bondir par-dessus que de marcher droit dessus."
                ),
                "resolution": "jugement",
                "image": None,
                "reward": {"resource": "magic", "amount": 15},
                # Piège réellement mortel si déclenche (marcher dessus sans le contourner/sauter
                # par-dessus) : forte perte de PV, potentiellement fatale si le joueur est déjà
                # blesse (le combat contre le gobelin peut avoir entame ses PV avant d'arriver
                # ici). PARTIEL applique la moitié (voir apply_narrative_outcome).
                "penalty": {"amount": 80},
                "transitions": {"REUSSITE": "coffre", "PARTIEL": "coffre", "ECHEC": "coffre"},
            },
            "coffre": {
                "type": "enigme",
                "text": (
                    "Au fond d'une galerie, un vieux coffre est scellé par une rune qui luit "
                    "faiblement au-dessus d'une serrure de fer ouvragée. À travers "
                    "l'entrebâillement, une lueur bleutée pulse doucement — une arme ancienne, "
                    "gravée de symboles arcaniques, semble attendre d'être réclamée. La rune "
                    "absorbe toute magie dirigée contre elle : la serrure semble être la seule "
                    "voie."
                ),
                "image": None,
                "triggers": [
                    {
                        "id": "ouvrir_avec_cle",
                        "match": (
                            "introduire ou tourner une clé dans la serrure du coffre — "
                            "uniquement avec une clé, pas du crochetage avec un autre objet"
                        ),
                        "requires_items": ["cle_rouillee"],
                        "gives_item": "arme_arcanique",
                        "outcome_hint": (
                            "La petite clé rouillée tourne dans la serrure ; la rune "
                            "s'éteint doucement et le coffre s'ouvre sur une arme "
                            "ancienne gravée de symboles arcaniques, que le joueur "
                            "récupère."
                        ),
                        "missing_hint": (
                            "Le joueur cherche de quoi actionner la serrure, mais il ne "
                            "possède rien qui puisse y entrer."
                        ),
                    },
                    {
                        "id": "forcer",
                        "match": (
                            "forcer, briser ou fracasser le coffre, sa serrure ou sa rune "
                            "par la force brute ou la magie"
                        ),
                        "outcome_hint": (
                            "La rune explose en un éclat de lumière aveuglant et un "
                            "vacarme assourdissant se répercute dans les galeries."
                        ),
                    },
                    {
                        "id": "rebrousser_chemin",
                        "match": "faire demi-tour, revenir sur ses pas vers les galeries précédentes",
                        "outcome_hint": (
                            "Le joueur laisse le coffre derrière lui et rebrousse chemin "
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
                    "Vous rebroussez chemin, enjambant avec précaution les dalles du "
                    "corridor piège désormais repérées, jusqu'à la galerie où git le "
                    "gobelin éclaireur."
                ),
                "image": None,
                "transitions": {"continue": "cadavre_gobelin_retour"},
            },
            "cadavre_gobelin_retour": {
                "type": "enigme",
                "text": (
                    "La dépouille du gobelin git toujours là où vous l'avez laissée, sa "
                    "besace de cuir à moitié ouverte. Derrière vous, le chemin remonte "
                    "vers le coffre scellé."
                ),
                "image": None,
                "triggers": [
                    {
                        "id": "fouiller",
                        "match": "fouiller le cadavre, la besace ou les affaires du gobelin",
                        "gives_item": "cle_rouillee",
                        "outcome_hint": (
                            "En fouillant la dépouille, le joueur découvre une petite "
                            "clé rouillée pendue à un lacet de cuir autour du cou du "
                            "gobelin."
                        ),
                    },
                    {
                        "id": "repartir",
                        "match": "repartir vers le coffre scellé, reprendre le chemin en sens inverse",
                        "outcome_hint": (
                            "Le joueur quitte la dépouille et reprend le chemin du "
                            "coffre."
                        ),
                    },
                ],
                "transitions": {"fouiller": "retour_coffre", "repartir": "retour_coffre"},
            },
            "retour_coffre": {
                "type": "narration",
                "text": (
                    "Vous remontez la galerie et retraversez le corridor piège avec la "
                    "même prudence, jusqu'au coffre scellé et sa rune luisante."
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
                    "La rune du coffre explose en un éclat de lumière aveuglant : le vacarme "
                    "réveille le troll des cavernes qui dormait tout près, désormais furieux "
                    "d'avoir été tire de son sommeil. Dans la pénombre, les fines fissures "
                    "bleues qui veinent sa carapace de pierre palpitent au rythme de sa rage."
                ),
                "image": None,
                "transitions": {"victory": "salle_du_tresor", "flee": END_FLEE},
            },
            "salle_du_tresor": {
                "type": "narration",
                # Dernier indice de l'écho avant l'épreuve, au moment le plus attentif.
                "text": (
                    "Passe le troll, la galerie descend en pente douce vers le cœur de "
                    "la montagne. Elle débouche enfin sur une salle immense aux parois "
                    "constellées de champignons lumineux : au centre, sur un lit de "
                    "roche, dort le trésor des Cavernes Oubliées — monceaux d'or terni, "
                    "coffres éventrés par les siècles, reliques d'un autre age. Chacun "
                    "de vos pas revient vers vous, double par les profondeurs."
                ),
                "image": None,
                "transitions": {"continue": "epreuve_de_la_doyenne"},
            },
            "epreuve_de_la_doyenne": {
                "type": "enigme",
                "text": (
                    "Entre vous et le trésor, une forme immense se déploie sans hâte : "
                    "une créature ancienne à la peau pale comme la roche nue, ses yeux "
                    "scellés depuis des siècles. Elle penche la tête vers le son de vos "
                    "pas, et sa voix douce emplit toute la caverne : 'Nul ne touche au "
                    "trésor sans répondre à mon épreuve, voyageur. Écoute : je nais de "
                    "ta voix sans avoir de corps ; je parle toutes les langues sans en "
                    "connaitre aucune ; je réponds toujours, mais jamais la première. "
                    "Qui suis-je ? Tu as trois chances.'"
                ),
                "image": None,
                "max_attempts": 3,
                "riddle_master": (
                    "la Doyenne des profondeurs, créature immense et aveugle, ancienne "
                    "au-delà des légendes, qui garde le trésor des cavernes depuis des "
                    "siècles. Voix douce et lente qui emplit la caverne ; elle penche "
                    "sa tête massive pour écouter chaque réponse et la soupèse au son. "
                    "Digne et sans moquerie : elle honore ceux qui écoutent le monde, "
                    "et répond à chaque proposition avec la gravite d'une gardienne "
                    "qui a tout entendu."
                ),
                "no_match_hint": (
                    "La réponse est fausse. La Doyenne penche la tête, écoute le "
                    "silence qui suit, et son souffle immense se fait plus grave."
                ),
                "failure_hint": (
                    "C'était la dernière chance : la Doyenne se dresse de toute sa "
                    "masse, et sa voix douce devient un grondement qui fait trembler "
                    "la caverne entière."
                ),
                "triggers": [
                    {
                        "id": "bonne_reponse",
                        "match": (
                            "répondre à l'énigme : l'écho, la résonance, le son qui "
                            "revient ou qui rebondit (comme celui des galeries)"
                        ),
                        "outcome_hint": (
                            "C'est la bonne réponse : l'écho, celui-là même qui double "
                            "chaque pas et chaque murmure dans les galeries des "
                            "cavernes. La Doyenne incline sa tête immense et s'écarte "
                            "lentement du trésor."
                        ),
                    },
                    {
                        "id": "defier",
                        "match": (
                            "attaquer la doyenne, refuser son épreuve ou se jeter sur "
                            "le trésor sans répondre"
                        ),
                        "outcome_hint": (
                            "Le joueur refuse l'épreuve : la Doyenne se déploie sans "
                            "colère, avec la lenteur de qui garde ce lieu depuis des "
                            "siècles, et se dresse entre lui et le trésor."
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
                    "et le trésor. Elle ne voit pas — elle n'en à nul besoin : chacun "
                    "de vos gestes lui parvient par le roc et par l'air, et sa peau "
                    "pale luit doucement de la même lueur que les champignons des "
                    "galeries."
                ),
                "image": None,
                "transitions": {"victory": "epilogue_combat", "flee": END_FLEE},
            },
            "epilogue_sagesse": {
                "type": "narration",
                # Récompense de la voie de la sagesse : un secret de bestiaire — le
                # finisher du golem (bestiaire.py), utilisable dans lantre_du_golem.
                # Même boucle que le gardien du pont qui révèle la faille du troll.
                "text": (
                    "La Doyenne s'écarte lentement du trésor. 'Tu écoutes le monde "
                    "comme je l'écoute, voyageur — rares sont ceux qui savent.' Sa "
                    "voix descend jusqu'au murmure : 'Un présent pour ton oreille "
                    "juste. Si ta route croise un jour un gardien de pierre au cœur "
                    "d'un temple englouti, souviens-toi : la rune qui luit sur son "
                    "front est son âme même. Efface-la, et il retournera au silence.' "
                    "Le trésor des Cavernes Oubliées est entre vos mains — la légende "
                    "disait vrai, et vous avez survécu pour la raconter à votre tour."
                ),
                "image": None,
                "transitions": {"continue": END_VICTORY},
            },
            "epilogue_combat": {
                "type": "narration",
                "text": (
                    "La Doyenne s'affaisse sans un cri, avec la lenteur d'une montagne "
                    "qui s'endort, et la lueur pale de sa peau s'éteint doucement. Le "
                    "trésor des Cavernes Oubliées est entre vos mains, mais la caverne "
                    "vous semble soudain plus silencieuse que jamais — la légende "
                    "disait vrai, et vous l'aurez payée au prix fort."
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
                    "gardien de pierre d'un ordre disparu depuis des siècles. Vous descendez "
                    "les marches humides qui mènent à son antre, en quête de son secret."
                ),
                "image": None,
                "transitions": {"continue": "couloir_effondre"},
            },
            "couloir_effondre": {
                "type": "narrative",
                # "La pierre lasse, rongée par un ennemi patient" : premier indice de
                # l'énigme du temps (epreuve_de_larchiviste) — l'indice est dans le décor.
                "text": (
                    "Le couloir menant au temple s'est partiellement effondre. Il faut trouver "
                    "un chemin à travers les gravats sans se retrouver bloque ni se blesser — "
                    "la pierre elle-même semble lasse, rongée par un ennemi invisible et "
                    "patient."
                ),
                "resolution": "jugement",
                "image": None,
                "reward": {"resource": "stamina", "amount": 15},
                "penalty": {"amount": 10},
                "transitions": {"REUSSITE": "porte", "PARTIEL": "porte", "ECHEC": "porte"},
            },
            "porte": {
                # Énigme déterministe (était un simple jugement avant la refonte
                # 2026-07-15) : deux voies assumées — la méthode ou la force — et le
                # deuxième indice du temps (les symboles à demi effaces par les ages).
                "type": "enigme",
                "text": (
                    "Une porte de pierre gravée de symboles anciens, à demi effaces par les "
                    "ages, se dresse devant vous. En son centre, un mécanisme de disques "
                    "croutes de calcaire semble attendre une main attentive — à moins de "
                    "passer en force."
                ),
                "image": None,
                "triggers": [
                    {
                        "id": "actionner_mecanisme",
                        "match": (
                            "examiner, nettoyer, aligner ou actionner avec soin le mécanisme, "
                            "les disques ou les symboles de la porte"
                        ),
                        "outcome_hint": (
                            "Les disques pivotent un à un sous les doigts du joueur, le "
                            "calcaire cède en fine poussière, et la porte s'ouvre sans un "
                            "bruit sur les ténèbres du temple."
                        ),
                    },
                    {
                        "id": "forcer",
                        "match": (
                            "forcer, défoncer, briser ou fracasser la porte ou son mécanisme "
                            "par la force brute ou la magie"
                        ),
                        "outcome_hint": (
                            "La porte cède dans un fracas de pierre brisée qui roule sous "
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
                    "En forçant la porte, vous déclenchez un mécanisme : le golem de pierre "
                    "se réveille et vous charge avant même que vous ayez repris vos esprits. "
                    "Sur son front, une rune gravée s'embrase, battant comme un cœur affole."
                ),
                "image": None,
                "transitions": {"victory": "sanctuaire", "flee": END_FLEE},
            },
            "sanctuaire": {
                "type": "narration",
                # Dernier indice du temps avant l'épreuve : les noms polis par une
                # main invisible et patiente.
                "text": (
                    "Le golem s'effondre dans un dernier grincement de pierre. Derrière lui, "
                    "un escalier étroit descend au cœur du temple et débouche dans une "
                    "crypte aux murs couverts de noms graves en colonnes — des générations "
                    "entières de l'ordre disparu. La plupart des noms sont à demi effaces, "
                    "comme polis par une main invisible et patiente. Au centre, sur un autel "
                    "nu, repose un coffret de pierre : le secret que vous êtes venu chercher."
                ),
                "image": None,
                "transitions": {"continue": "epreuve_de_larchiviste"},
            },
            "epreuve_de_larchiviste": {
                "type": "enigme",
                "text": (
                    "Entre vous et le coffret, l'air se condense : une silhouette spectrale "
                    "se lève d'entre les stèles, drapée de robes d'érudit, deux braises "
                    "pales en guise de regard. 'Je suis le dernier archiviste de cet ordre, "
                    "voyageur, et mon serment m'a survécu. Nul n'emporte notre secret sans "
                    "répondre à mon épreuve. Écoute : sans dents je ronge la pierre, sans "
                    "mains j'efface les noms, sans jambes je ne m'arrête jamais ; nul ne "
                    "m'a jamais vu passer, et pourtant tout ce que tu vois ici est mon "
                    "œuvre. Qui suis-je ? Tu as trois chances.'"
                ),
                "image": None,
                "max_attempts": 3,
                "riddle_master": (
                    "le Dernier Archiviste, spectre du dernier maître d'un ordre effacé "
                    "par les siècles, qui garde le secret de l'ordre par serment. Voix "
                    "posée d'érudit, las mais digne ; il pèse chaque réponse comme on "
                    "pèse un manuscrit, honore la réflexion et méprise la précipitation."
                ),
                "no_match_hint": (
                    "La réponse est fausse. L'Archiviste ferme les yeux un instant, comme "
                    "déçu, et les braises pales de son regard se font plus froides."
                ),
                "failure_hint": (
                    "C'était la dernière chance : l'Archiviste se redresse de toute sa "
                    "hauteur, et sa silhouette spectrale s'embrase d'une lumière froide "
                    "qui fait trembler les stèles."
                ),
                "triggers": [
                    {
                        "id": "bonne_reponse",
                        "match": (
                            "répondre à l'énigme : le temps, les siècles, les années, les "
                            "ages qui passent"
                        ),
                        "outcome_hint": (
                            "C'est la bonne réponse : le temps, celui-là même qui a "
                            "effondre le couloir, ronge la pierre, efface les symboles de "
                            "la porte et poli les noms des stèles. L'Archiviste s'incline "
                            "et s'écarte du coffret."
                        ),
                    },
                    {
                        "id": "defier",
                        "match": (
                            "attaquer l'archiviste, refuser son épreuve ou se jeter sur le "
                            "coffret sans répondre"
                        ),
                        "outcome_hint": (
                            "Le joueur refuse l'épreuve : l'Archiviste soupire — 'Ainsi "
                            "soit-il' — et sa silhouette spectrale se dresse entre les "
                            "stèles, auréolée d'une lumière froide."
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
                    "Le Dernier Archiviste s'avance entre les stèles, et le froid des "
                    "siècles descend sur la crypte. Le spectre ne montre ni haine ni "
                    "plaisir : seulement le devoir d'un serment qui a survécu à la mort "
                    "elle-même."
                ),
                "image": None,
                "transitions": {"victory": "epilogue_combat", "flee": END_FLEE},
            },
            "epilogue_sagesse": {
                "type": "narration",
                "text": (
                    "L'Archiviste s'écarte du coffret et s'incline avec une lenteur "
                    "cérémonieuse. 'Le temps a eu raison de mon ordre, voyageur, mais il "
                    "ne peut rien contre ceux qui savent le regarder en face. Emporte "
                    "notre secret — il est désormais ta charge.' Le coffret de pierre "
                    "s'ouvre sous vos doigts, et le secret de l'ordre disparu est enfin "
                    "votre. Derrière vous, le spectre se dissout doucement parmi les noms "
                    "des siens, son serment enfin accompli."
                ),
                "image": None,
                "transitions": {"continue": END_VICTORY},
            },
            "epilogue_combat": {
                "type": "narration",
                "text": (
                    "La silhouette de l'Archiviste se disperse en volutes pales qui "
                    "retombent parmi les stèles comme une poussière de parchemin. Le "
                    "coffret de pierre s'ouvre sous vos doigts : le secret de l'ordre "
                    "disparu est enfin votre — mais dans le silence de la crypte, vous ne "
                    "pouvez vous défaire du sentiment d'avoir éteint la dernière mémoire "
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
                    "d'un ravin encaisse. Les voyageurs murmurent que la traversée n'est pas "
                    "aussi tranquille qu'elle en à l'air."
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
                    "silhouette colossale barre la sortie du pont : un ogre ancien, à la "
                    "peau grise comme la pierre, assis la depuis des ages. Sa voix "
                    "rocailleuse couvre le grondement du ravin : 'Nul ne passe sans "
                    "répondre à mon épreuve, voyageur. Écoute bien : sans jambes, je "
                    "cours du matin au soir ; sans bouche, je murmure ; plus tu "
                    "t'approches de moi, plus fort tu m'entends. Qui suis-je ? Tu as "
                    "trois chances.'"
                ),
                "image": None,
                "max_attempts": 3,
                "riddle_master": (
                    "le gardien du pont, un ogre ancien à la peau grise comme la "
                    "pierre, qui pose son épreuve aux voyageurs depuis des ages. Voix "
                    "rocailleuse et lente, phrases courtes. Digne et solennel, sans "
                    "moquerie ni colère : il pèse chaque réponse comme on pèse une "
                    "pierre, et honore l'effort de réflexion même quand il refuse la "
                    "réponse."
                ),
                "no_match_hint": (
                    "La réponse est fausse. Le gardien secoue lentement sa tête massive "
                    "et sa patience s'amenuise."
                ),
                "failure_hint": (
                    "C'était la dernière chance : le gardien se lève de toute sa "
                    "hauteur, fait craquer ses poings et s'avance pour écraser "
                    "l'insolent."
                ),
                "triggers": [
                    {
                        "id": "bonne_reponse",
                        "match": (
                            "répondre à l'énigme : la rivière, le torrent, le cours "
                            "d'eau, le ruisseau, le fleuve — l'eau qui coule (comme "
                            "celle du ravin sous le pont)"
                        ),
                        "outcome_hint": (
                            "C'est la bonne réponse : le torrent qui gronde au fond du "
                            "ravin, celui-là même qu'on entend de plus en plus fort en "
                            "traversant le pont. Le gardien hoche lentement la tête et "
                            "s'écarte pour libérer le passage."
                        ),
                    },
                    {
                        "id": "defier",
                        "match": (
                            "attaquer le gardien, refuser son épreuve ou tenter de "
                            "forcer le passage sans répondre"
                        ),
                        "outcome_hint": (
                            "Le joueur refuse l'épreuve : le gardien se lève sans "
                            "colère, presque avec respect, et se met en garde pour le "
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
                # Récompense de la voie de la sagesse : un secret du bestiaire — le
                # finisher du troll (bestiaire.py), utilisable dans les_cavernes_oubliees.
                # L'intelligence dans un scenario accélère la progression dans un autre.
                "text": (
                    "Le gardien s'incline imperceptiblement tandis que vous passez : "
                    "'Rares sont ceux qui écoutent le monde autour d'eux, voyageur.' "
                    "Puis il se penche, et sa voix rocailleuse descend jusqu'au "
                    "murmure : 'Un présent pour ta sagesse. Si ta route croise un jour "
                    "un vieux troll des cavernes, regarde les fissures bleues qui "
                    "veinent sa carapace : c'est sa vie même qui luit là. Frappe au "
                    "cœur d'une fissure, et le colosse tombera d'un seul coup.' "
                    "Derrière vous, le torrent gronde toujours au fond du ravin, et la "
                    "route de la capitale s'ouvre enfin, sans autre embuche."
                ),
                "image": None,
                "transitions": {"continue": END_VICTORY},
            },
            "epilogue_combat": {
                "type": "narration",
                "text": (
                    "Le colosse s'effondre dans un fracas qui ébranle tout le pont, et "
                    "le silence retombe sur le ravin. Vous enjambez le gardien déchu, "
                    "les jambes tremblantes : la route de la capitale est ouverte, mais "
                    "vous l'aurez payée au prix fort."
                ),
                "image": None,
                "transitions": {"continue": END_VICTORY},
            },
        },
    },
    "les_brumes_de_morteroche": {
        # Scenario d'horreur (2026-07-16) : un village mort en une nuit, sans une
        # blessure. Énigme finale : LA PEUR — l'indice est semé dans tout le décor
        # (portes griffées de l'intérieur, journal du refuge, visages figes de la nef).
        "start": "intro",
        "scenes": {
            "intro": {
                "type": "narration",
                # Premier indice de l'énigme de la peur : des portes griffées de
                # l'intérieur — ce qui tuait était DEDANS, avec eux.
                "text": (
                    "Morteroche s'est tue il y a trois lunes : plus une lumière aux "
                    "fenêtres, plus un marchand sur la route, plus un voyageur qui en "
                    "revienne. Les rares qui s'en sont approches parlent de portes "
                    "griffées de l'intérieur, et refusent d'en dire davantage, le "
                    "regard fuyant. Vous franchissez la palissade au crépuscule, dans "
                    "une brume qui étouffe jusqu'au son de vos pas, décidé à découvrir "
                    "ce qui a tué le village — et à rendre le repos à ses morts."
                ),
                "image": None,
                "transitions": {"continue": "grand_rue"},
            },
            "grand_rue": {
                "type": "narrative",
                # Deuxième occurrence des portes griffées de l'intérieur : ceux qui
                # s'étaient enfermes fuyaient quelque chose qui était déjà avec eux.
                "text": (
                    "La grand-rue de Morteroche s'enfonce dans la brume entre les "
                    "maisons mortes. Toutes les portes sont barricadées de l'intérieur "
                    "— et griffées de l'intérieur aussi, comme si ceux qui s'étaient "
                    "enfermes avaient fini par vouloir fuir leur propre refuge. "
                    "Charrettes renversées, pave effondre : il faut choisir sa route "
                    "avec soin dans ce dédale abandonne."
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
                    "détour. Vous coupez par les ruelles étroites derrière les maisons, "
                    "là où la brume est si épaisse qu'on distingue à peine sa propre "
                    "main — et où chaque drap oublie sur un fil semble suivre vos pas."
                ),
                "image": None,
                "transitions": {"continue": "fossoyeur_embuscade"},
            },
            "fossoyeur": {
                "type": "combat",
                "enemy_key": "fossoyeur_pendu",
                "intro_override": (
                    "La grand-rue débouche sur le cimetière du village : des dizaines "
                    "de tombes fraiches, creusées à la hâte, et d'autres, béantes, qui "
                    "attendent encore. Une silhouette y travaille dans la brume, pelle "
                    "en main, avec la régularité d'un métronome. Le fossoyeur pendu se "
                    "retourne vers vous sans un mot — à son cou pend toujours la corde "
                    "de chanvre qui l'a étranglé, et sa main libre la ramène contre sa "
                    "poitrine, loin de vous."
                ),
                "image": None,
                "transitions": {"victory": "depouille_fossoyeur", "flee": END_FLEE},
            },
            "fossoyeur_embuscade": {
                "type": "combat",
                "enemy_key": "fossoyeur_pendu",
                "intro_override": (
                    "Les ruelles débouchent sur l'arrière du cimetière, au milieu des "
                    "tombes fraiches. Vous ne voyez la pelle qu'au dernier instant : le "
                    "fossoyeur pendu creusait là, dans la brume, et son outil s'abat "
                    "vers vous sans un mot. À chacun de ses gestes, la corde de chanvre "
                    "qui l'a étranglé claque contre sa poitrine — et sa main libre "
                    "l'écarte de votre portée, comme un trésor."
                ),
                "image": None,
                "transitions": {"victory": "depouille_fossoyeur", "flee": END_FLEE},
            },
            "depouille_fossoyeur": {
                "type": "enigme",
                "text": (
                    "Le fossoyeur git en travers d'une tombe à demi creusée, sa pelle "
                    "encore serrée dans ses poings gris. Sa veste de croque-mort, "
                    "raidie par la terre, laisse deviner un trousseau passe à sa "
                    "ceinture. Au-delà des tombes, la masse noire de la chapelle perce "
                    "la brume — c'est là que le village entier semblait converger."
                ),
                "image": None,
                "triggers": [
                    {
                        "id": "fouiller",
                        "match": "fouiller le cadavre, la veste, la ceinture ou les affaires du fossoyeur",
                        "gives_item": "cle_chapelle",
                        "outcome_hint": (
                            "En fouillant la dépouille, le joueur détache de sa "
                            "ceinture une lourde clé de fer noir — de quoi ouvrir une "
                            "porte massive."
                        ),
                    },
                    {
                        "id": "continuer",
                        "match": "poursuivre sa route vers la chapelle sans s'attarder sur le cadavre",
                        "outcome_hint": (
                            "Le joueur laisse la dépouille du fossoyeur derrière lui "
                            "et traverse le cimetière vers la chapelle."
                        ),
                    },
                ],
                "transitions": {"fouiller": "repos", "continuer": "repos"},
            },
            "repos": {
                "type": "rest",
                # Deuxième indice de la peur, glisse dans le calme du repos : le
                # journal — "elle ne force aucune porte, nos cœurs cèdent un à un".
                "text": (
                    "Le porche d'une maison au seuil du cimetière vous offre un abri "
                    "pour reprendre votre souffle. Par la fenêtre brisée, vous "
                    "apercevez une table encore dressée, les assiettes pleines — et un "
                    "journal ouvert, dont la dernière ligne se lit d'ici : 'Elle ne "
                    "force aucune porte. Elle n'en a pas besoin. Elle attend, et nos "
                    "cœurs cèdent un à un.'"
                ),
                "restore_fraction": 0.5,
                "image": None,
                "transitions": {"continue": "porte_chapelle"},
            },
            "porte_chapelle": {
                "type": "enigme",
                "text": (
                    "La chapelle de Morteroche dresse sa façade noire au-dessus de la "
                    "brume. Ses portes de chêne, bardées de fer, sont fermées a double "
                    "tour — le village entier semble s'être réfugié ici, et personne "
                    "n'est ressorti. Le bois des battants porte lui aussi de longues "
                    "griffures, côté nef. Une serrure de fer noir attend une clé, à "
                    "moins de passer en force."
                ),
                "image": None,
                "triggers": [
                    {
                        "id": "ouvrir_avec_cle",
                        "match": (
                            "introduire ou tourner une clé dans la serrure de la "
                            "chapelle — uniquement avec une clé, pas du crochetage "
                            "avec un autre objet"
                        ),
                        "requires_items": ["cle_chapelle"],
                        "outcome_hint": (
                            "La lourde clé de fer noir tourne dans la serrure et les "
                            "portes de la chapelle s'ouvrent sans un bruit sur la nef "
                            "obscure."
                        ),
                        "missing_hint": (
                            "Le joueur cherche de quoi actionner la serrure, mais il "
                            "ne possède rien qui puisse y entrer."
                        ),
                    },
                    {
                        "id": "forcer",
                        "match": (
                            "forcer, défoncer, briser ou fracasser les portes de la "
                            "chapelle par la force brute ou la magie"
                        ),
                        "outcome_hint": (
                            "Les portes cèdent dans un fracas de bois brise qui roule "
                            "longuement sous les voutes — quelque chose, dans la nef, "
                            "l'a entendu."
                        ),
                    },
                    {
                        "id": "rebrousser_chemin",
                        "match": "faire demi-tour, revenir sur ses pas vers le cimetière",
                        "outcome_hint": (
                            "Le joueur laisse la chapelle derrière lui et redescend "
                            "vers le cimetière."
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
                    "Vous redescendez vers le cimetière à travers la brume, entre les "
                    "tombes fraiches, jusqu'à la dépouille du fossoyeur."
                ),
                "image": None,
                "transitions": {"continue": "depouille_retour"},
            },
            "depouille_retour": {
                "type": "enigme",
                "text": (
                    "Le fossoyeur git toujours en travers de sa tombe à demi creusée, "
                    "sa veste de croque-mort raidie par la terre. Derrière vous, la "
                    "masse noire de la chapelle attend au-dessus de la brume."
                ),
                "image": None,
                "triggers": [
                    {
                        "id": "fouiller",
                        "match": "fouiller le cadavre, la veste, la ceinture ou les affaires du fossoyeur",
                        "gives_item": "cle_chapelle",
                        "outcome_hint": (
                            "En fouillant la dépouille, le joueur détache de sa "
                            "ceinture une lourde clé de fer noir — de quoi ouvrir une "
                            "porte massive."
                        ),
                    },
                    {
                        "id": "repartir",
                        "match": "repartir vers la chapelle, reprendre le chemin en sens inverse",
                        "outcome_hint": (
                            "Le joueur quitte la dépouille et remonte vers la "
                            "chapelle."
                        ),
                    },
                ],
                "transitions": {"fouiller": "retour_chapelle", "repartir": "retour_chapelle"},
            },
            "retour_chapelle": {
                "type": "narration",
                "text": (
                    "Vous retraversez le cimetière et remontez vers la façade noire de "
                    "la chapelle, où la serrure de fer noir attend toujours."
                ),
                "image": None,
                "transitions": {"continue": "porte_chapelle"},
            },
            "goule": {
                "type": "combat",
                "enemy_key": "goule_du_charnier",
                "intro_override": (
                    "Les portes s'ouvrent sans un bruit sur la nef silencieuse, "
                    "éclairée par les restes d'un vitrail. Entre les bancs renverses, "
                    "une forme décharnée relève la tête d'un corps qu'elle fouillait : "
                    "la goule du charnier se coule vers vous par-dessus les prie-Dieu, "
                    "en décrivant un large détour pour éviter le bénitier de pierre — "
                    "ses naseaux fument à l'approche de l'eau qui y dort encore."
                ),
                "image": None,
                "transitions": {"victory": "nef", "flee": END_FLEE},
            },
            "goule_embuscade": {
                "type": "combat",
                "enemy_key": "goule_du_charnier",
                "intro_override": (
                    "Le fracas des portes résonne encore sous les voutes quand une "
                    "forme décharnée jaillit d'entre les bancs renverses et vous "
                    "percute de plein fouet. La goule du charnier vous accule contre un "
                    "pilier, griffes déjà levées — même dans sa furie, elle garde ses "
                    "distances avec le bénitier de pierre, ses naseaux fumant vers "
                    "l'eau bénite qui y dort encore."
                ),
                "image": None,
                "transitions": {"victory": "nef", "flee": END_FLEE},
            },
            "nef": {
                "type": "narration",
                # Dernier indice de la peur avant l'épreuve : morts sans une blessure,
                # visages figes d'effroi — leurs cœurs ont cédé, rien ne les a touchés.
                "text": (
                    "La goule abattue, la nef retombe dans son silence. Les villageois "
                    "de Morteroche sont la : serres les uns contre les autres au pied "
                    "de l'autel, mains jointes, sans une blessure. Leurs visages sont "
                    "figes dans un effroi que la mort n'a pas suffi à effacer. "
                    "Derrière l'autel, un escalier descend vers la crypte, d'où monte "
                    "une lueur de cierges."
                ),
                "image": None,
                "transitions": {"continue": "epreuve_de_la_veilleuse"},
            },
            "epreuve_de_la_veilleuse": {
                "type": "enigme",
                "text": (
                    "La crypte s'ouvre au bas des marches, éclairée de cierges qui "
                    "n'ont jamais cesse de bruler. Entre vous et la cloche des morts — "
                    "un bronze noir suspendu au fond, celui qu'on sonne pour rendre "
                    "leur repos aux défunts — se tient une haute silhouette voilée de "
                    "deuil. 'Je suis la Dame de la Veillée, voyageur, et je veille ce "
                    "qui reste de Morteroche. Nul ne sonne la cloche des morts sans "
                    "répondre à mon épreuve. Écoute : je n'ai ni griffes ni dents, et "
                    "c'est pourtant moi qui ai vidé ce village ; aucune porte ne m'a "
                    "jamais arrêtée, car j'attends déjà derrière chacune ; plus tu me "
                    "fuis, plus je grandis ; nomme-moi en face, et je ne suis plus "
                    "rien. Qui suis-je ? Tu as trois chances.'"
                ),
                "image": None,
                "max_attempts": 3,
                "riddle_master": (
                    "la Dame de la Veillée, dernière âme de Morteroche, restée après "
                    "la mort de tous pour veiller les siens. Haute silhouette voilée "
                    "de deuil, voix douce et grave qui semble venir de très loin ; "
                    "digne et sans moquerie, elle porte le chagrin de tout un village "
                    "et pèse chaque réponse avec la patience d'une veillée funèbre. "
                    "Elle honore ceux qui regardent l'obscurité en face."
                ),
                "no_match_hint": (
                    "La réponse est fausse. La Dame incline lentement son voile, et "
                    "toutes les flammes des cierges se couchent en même temps, comme "
                    "sous un souffle froid."
                ),
                "failure_hint": (
                    "C'était la dernière chance : la Dame se redresse, son voile se "
                    "soulève sans révéler aucun visage, et le froid des tombes se "
                    "referme sur la crypte."
                ),
                "triggers": [
                    {
                        "id": "bonne_reponse",
                        "match": (
                            "répondre à l'énigme : la peur, la terreur, l'effroi, "
                            "l'épouvante, la panique — la peur elle-même"
                        ),
                        "outcome_hint": (
                            "C'est la bonne réponse : la peur, celle-là même qui a "
                            "griffe les portes de l'intérieur et fige les visages de "
                            "la nef — elle a vidé Morteroche sans porter un seul coup. "
                            "La Dame incline son voile et s'écarte lentement de la "
                            "cloche des morts."
                        ),
                    },
                    {
                        "id": "defier",
                        "match": (
                            "attaquer la dame, refuser son épreuve ou tenter "
                            "d'atteindre et de sonner la cloche sans répondre"
                        ),
                        "outcome_hint": (
                            "Le joueur refuse l'épreuve : la Dame de la Veillée glisse "
                            "entre les cierges, sans colère, et se dresse entre lui et "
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
                    "La Dame de la Veillée glisse entre les cierges, et le froid des "
                    "tombes descend sur la crypte. Elle ne montre ni haine ni colère : "
                    "seulement le devoir de celle qui veille les morts de Morteroche — "
                    "et qui les défendra jusqu'au bout."
                ),
                "image": None,
                "transitions": {"victory": "epilogue_combat", "flee": END_FLEE},
            },
            "epilogue_sagesse": {
                "type": "narration",
                # Récompense de la voie de la sagesse : paroles de la Dame — pas de
                # secret de bestiaire (retour utilisateur du 2026-07-15).
                "text": (
                    "'La peur, voyageur. Elle est entrée sans forcer une seule porte, "
                    "et les cœurs de Morteroche ont cédé un à un — il n'y a jamais "
                    "rien eu d'autre derrière leurs verrous.' La Dame s'écarte de la "
                    "cloche, et sa voix descend jusqu'au murmure : 'Tu l'as nommée en "
                    "face : elle n'a plus de prise sur toi. Rares sont ceux qui "
                    "comprennent que l'obscurité ne dévore que ceux qui lui tournent "
                    "le dos.' Ensemble, vous achevez la veillée interrompue : la "
                    "cloche des morts sonne une fois, longuement, et dans la nef "
                    "au-dessus les visages figes se détendent enfin. Quand vous "
                    "ressortez, la brume s'est levée sur Morteroche. Le village est "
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
                    "achevez la veillée interrompue tant bien que mal : la cloche des "
                    "morts sonne une fois, et dans la nef au-dessus les visages figes "
                    "se détendent enfin. Quand vous ressortez, la brume s'est levée "
                    "sur Morteroche — les morts reposent, mais plus personne ne les "
                    "veille, et vous emportez le silence du village avec vous."
                ),
                "image": None,
                "transitions": {"continue": END_VICTORY},
            },
        },
    },
    "le_val_des_ecorches": {
        # Scenario gore (2026-07-16) : un champ de bataille jamais enseveli, où les
        # morts ne pourrissent pas — quelqu'un les recoud. Énigme finale : LE SANG —
        # l'indice sature le décor (terre rouge qui boit encore, ruisseau qui coule
        # rouge, sol de l'hôpital gorge et jamais sèche).
        "start": "intro",
        "scenes": {
            "intro": {
                "type": "narration",
                # Premier indice de l'énigme du sang : la terre rouge qui boit encore.
                "text": (
                    "On appelait autrefois ce vallon le Val Clair. Puis deux armées "
                    "s'y sont rencontrées, et s'y sont entretuées jusqu'au dernier "
                    "homme — trois jours et trois nuits, dit-on, sans quartier ni "
                    "retraite. Personne n'a enterré personne. Vingt ans plus tard, la "
                    "terre y est toujours rouge, comme si elle buvait encore, et les "
                    "pillards qui s'y aventurent ne reviennent pas : on murmure que "
                    "là-bas, les morts ne se contentent pas de pourrir. Vous "
                    "descendez dans le Val des Écorches pour comprendre ce qui "
                    "empêche deux armées de dormir — et y mettre fin."
                ),
                "image": None,
                "transitions": {"continue": "champ_dossements"},
            },
            "champ_dossements": {
                "type": "narrative",
                "text": (
                    "Le fond du val est un champ d'ossements à perte de brume : "
                    "caparaçons rouilles, chariots éventrés, os brisés mêlés à la "
                    "boue. Le sol lui-même est traitre — par endroits, la terre "
                    "s'ouvre sur des poches de charnier où l'on s'enfonce jusqu'à la "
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
                    "La terre cède sous votre poids : vous voilà jusqu'à la poitrine "
                    "dans une poche de charnier, parmi les os et les uniformes des "
                    "deux armées. Le temps de vous en extraire, couvert d'une boue "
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
                    "votre approche : un écorché errant, patchwork d'hommes sans peau "
                    "ou les uniformes des deux armées sont cousus à même les muscles "
                    "par un gros fil noir. Une plainte à plusieurs voix sort de ses "
                    "bouches, et il se recroqueville d'instinct, comme pour "
                    "soustraire ses coutures à votre lame."
                ),
                "image": None,
                "transitions": {"victory": "depouille_ecorche", "flee": END_FLEE},
            },
            "ecorche_embuscade": {
                "type": "combat",
                "enemy_key": "ecorche_errant",
                "intro_override": (
                    "Vous n'avez pas fait dix pas hors de la fondrière qu'une masse "
                    "surgit de la brume : un écorché errant, patchwork d'hommes sans "
                    "peau cousus par un gros fil noir, se jette sur vous de tout son "
                    "poids de chairs dépareillées. Même dans sa charge, il garde ses "
                    "coutures repliées contre lui, loin de votre lame."
                ),
                "image": None,
                "transitions": {"victory": "depouille_ecorche", "flee": END_FLEE},
            },
            "depouille_ecorche": {
                "type": "enigme",
                "text": (
                    "L'écorché s'est affaisse en un fatras de chairs et d'uniformes "
                    "mêlés. Au cœur de l'amas, un officier est reste presque entier, "
                    "son uniforme à galons cousu aux chairs voisines — quelque chose "
                    "de métallique luit à son cou. Plus loin, la brume s'ouvre sur "
                    "les ruines d'un fortin adosse à la falaise : l'ancien hôpital de "
                    "campagne du val."
                ),
                "image": None,
                "triggers": [
                    {
                        "id": "fouiller",
                        "match": "fouiller l'amas de chairs, le corps de l'officier ou son uniforme",
                        "gives_item": "cle_fortin",
                        "outcome_hint": (
                            "En écartant les chairs cousues, le joueur détache du cou "
                            "de l'officier une clé de fer frappée aux armes d'une des "
                            "deux armées."
                        ),
                    },
                    {
                        "id": "continuer",
                        "match": "poursuivre sa route vers le fortin sans s'attarder sur les restes",
                        "outcome_hint": (
                            "Le joueur laisse l'amas de chairs derrière lui et marche "
                            "vers le fortin."
                        ),
                    },
                ],
                "transitions": {"fouiller": "repos", "continuer": "repos"},
            },
            "repos": {
                "type": "rest",
                # Deuxième indice du sang : le ruisseau qui coule rouge vingt ans après.
                "text": (
                    "Un abri d'artillerie effondre vous offre un répit, adosse à la "
                    "falaise. En contrebas coule le ruisseau du val — vingt ans après "
                    "la bataille, son eau court toujours rouge, comme si le val "
                    "saignait encore. Vous reprenez votre souffle au bruit de cette "
                    "eau qui n'a jamais désaoulé du fer."
                ),
                "restore_fraction": 0.5,
                "image": None,
                "transitions": {"continue": "porte_fortin"},
            },
            "porte_fortin": {
                "type": "enigme",
                "text": (
                    "Le fortin de l'hôpital de campagne barre le fond du val, adosse "
                    "à la falaise. Sa porte de fer, marquée du caducée des "
                    "chirurgiens, est verrouillée — de l'intérieur montent un remugle "
                    "de viande et un bruit régulier, comme une mastication. Une "
                    "serrure d'officier attend sa clé, à moins de passer en force."
                ),
                "image": None,
                "triggers": [
                    {
                        "id": "ouvrir_avec_cle",
                        "match": (
                            "introduire ou tourner une clé dans la serrure du fortin "
                            "— uniquement avec une clé, pas du crochetage avec un "
                            "autre objet"
                        ),
                        "requires_items": ["cle_fortin"],
                        "outcome_hint": (
                            "La clé de fer de l'officier tourne dans la serrure et la "
                            "porte du fortin s'ouvre sans bruit sur la cour "
                            "intérieure."
                        ),
                        "missing_hint": (
                            "Le joueur cherche de quoi actionner la serrure, mais il "
                            "ne possède rien qui puisse y entrer."
                        ),
                    },
                    {
                        "id": "forcer",
                        "match": (
                            "forcer, défoncer, briser ou fracasser la porte du fortin "
                            "par la force brute ou la magie"
                        ),
                        "outcome_hint": (
                            "La porte de fer cède dans un fracas de gonds arraches "
                            "qui roule contre la falaise — dans la cour, la "
                            "mastication s'arrête net."
                        ),
                    },
                    {
                        "id": "rebrousser_chemin",
                        "match": "faire demi-tour, revenir sur ses pas vers le champ d'ossements",
                        "outcome_hint": (
                            "Le joueur laisse le fortin derrière lui et retourne vers "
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
                    "Vous rebroussez chemin à travers le champ d'ossements, entre les "
                    "poches de charnier désormais repérées, jusqu'à l'amas de chairs "
                    "de l'écorché."
                ),
                "image": None,
                "transitions": {"continue": "depouille_retour"},
            },
            "depouille_retour": {
                "type": "enigme",
                "text": (
                    "L'amas de chairs de l'écorché git toujours dans la boue rouge, "
                    "l'officier à galons presque entier en son cœur. Derrière vous, "
                    "la porte de fer du fortin attend au fond du val."
                ),
                "image": None,
                "triggers": [
                    {
                        "id": "fouiller",
                        "match": "fouiller l'amas de chairs, le corps de l'officier ou son uniforme",
                        "gives_item": "cle_fortin",
                        "outcome_hint": (
                            "En écartant les chairs cousues, le joueur détache du cou "
                            "de l'officier une clé de fer frappée aux armes d'une des "
                            "deux armées."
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
                    "de fer du fortin, derrière laquelle la mastication continue, "
                    "régulière."
                ),
                "image": None,
                "transitions": {"continue": "porte_fortin"},
            },
            "charognard": {
                "type": "combat",
                "enemy_key": "charognard_des_fosses",
                "intro_override": (
                    "La cour du fortin est un garde-manger : des carcasses pendent à "
                    "des crocs de boucher, triées, entamées. Accroupi au centre, un "
                    "charognard des fosses lève sa gueule pleine vers vous — un "
                    "colosse voute au cuir gris, dont la panse distendue, tendue à "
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
                    "La porte arrachée, le charognard des fosses est déjà sur vous : "
                    "le colosse au cuir gris jaillit de son garde-manger de carcasses "
                    "suspendues et charge de tout son poids, la gueule béante. Même "
                    "dans sa furie, il garde sa panse distendue — tendue à craquer "
                    "comme une outre trop pleine — tournée loin de votre lame."
                ),
                "image": None,
                "transitions": {"victory": "salle_des_blesses", "flee": END_FLEE},
            },
            "salle_des_blesses": {
                "type": "narration",
                # Dernier indice du sang avant l'épreuve : le sol gorge du sang de
                # deux armées, jamais sèche. Le bucher du val est posé ici aussi.
                "text": (
                    "Passe la cour, la grande salle de l'hôpital est intacte — et "
                    "pleine. Sur des rangées de lits de camp reposent les morts des "
                    "deux armées, recousus avec un soin infini : chaque plaie "
                    "refermée, chaque membre rattaché, chaque uniforme réparé. Aucun "
                    "ne pourrit. Sous vos pas, la terre battue est noire et grasse — "
                    "gorgée du sang de deux armées, elle n'a jamais sèche. Par les "
                    "fenêtres du fond, on aperçoit le bucher du val, dresse dans la "
                    "cour arrière, prêt depuis vingt ans, jamais allume. Au chevet du "
                    "dernier lit, une lampe brule encore."
                ),
                "image": None,
                "transitions": {"continue": "epreuve_de_la_panseuse"},
            },
            "epreuve_de_la_panseuse": {
                "type": "enigme",
                "text": (
                    "Près de la lampe, une haute silhouette se lève de son ouvrage : "
                    "une femme au tablier raidi de sang sèche, une aiguille d'os "
                    "entre les doigts, le regard las de qui n'a pas dormi depuis "
                    "vingt ans. 'Je suis la Panseuse des morts, voyageur. J'ai servi "
                    "les deux armées, et je sers encore ce qu'il en reste : nul ne "
                    "touche à mes morts ni au bucher du val sans répondre à mon "
                    "épreuve. Écoute : je suis la monnaie dont se paient toutes les "
                    "guerres ; je cours sans jambes tant que l'homme vit, et je "
                    "m'arrête avec lui ; ce val m'a bu trois jours et trois nuits, et "
                    "il en est rouge encore. Qui suis-je ? Tu as trois chances.'"
                ),
                "image": None,
                "max_attempts": 3,
                "riddle_master": (
                    "la Panseuse des morts, chirurgienne des deux armées restée au "
                    "chevet du val depuis vingt ans pour recoudre et veiller ses "
                    "morts. Voix douce et fatiguée, gestes économes ; digne et sans "
                    "moquerie, elle pèse chaque réponse comme on ausculte une plaie, "
                    "et honore ceux qui connaissent le vrai prix de la guerre."
                ),
                "no_match_hint": (
                    "La réponse est fausse. La Panseuse reprend son aiguille d'os "
                    "sans un mot, et son regard las se détourne un peu plus."
                ),
                "failure_hint": (
                    "C'était la dernière chance : la Panseuse se lève de toute sa "
                    "hauteur, pose son aiguille au chevet du lit, et dénoue son "
                    "tablier raidi comme on se prépare à une longue opération."
                ),
                "triggers": [
                    {
                        "id": "bonne_reponse",
                        "match": (
                            "répondre à l'énigme : le sang, le sang verse, le sang "
                            "des soldats ou des armées"
                        ),
                        "outcome_hint": (
                            "C'est la bonne réponse : le sang, celui-là même qui a "
                            "rougi la terre du val, teint son ruisseau et gorge le "
                            "sol de l'hôpital — la monnaie dont les deux armées ont "
                            "paye leur guerre. La Panseuse pose son aiguille et "
                            "incline la tête."
                        ),
                    },
                    {
                        "id": "defier",
                        "match": (
                            "attaquer la panseuse, refuser son épreuve ou tenter "
                            "d'atteindre les morts ou le bucher sans répondre"
                        ),
                        "outcome_hint": (
                            "Le joueur refuse l'épreuve : la Panseuse pose son "
                            "aiguille d'os au chevet du lit et se dresse entre lui et "
                            "ses morts, sans colère."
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
                    "déjà tout recousu — et qui défendra ses morts jusqu'au bout."
                ),
                "image": None,
                "transitions": {"victory": "epilogue_combat", "flee": END_FLEE},
            },
            "epilogue_sagesse": {
                "type": "narration",
                # Récompense de la voie de la sagesse : paroles de la Panseuse — pas
                # de secret de bestiaire (retour utilisateur du 2026-07-15).
                "text": (
                    "'Le sang, voyageur. Vingt ans que je le recouds dans des veines "
                    "mortes, comme si je pouvais le rendre. La guerre se paie en sang "
                    "— et tant qu'on l'oublie, elle se paie deux fois.' La Panseuse "
                    "pose son aiguille d'os au chevet du dernier lit et vous mène au "
                    "bucher du val. 'Tu connais le prix : tu n'es pas venu piller. "
                    "Aide-moi à solder les comptes.' Ensemble, vous portez la flamme "
                    "au bucher, et les morts des deux armées brulent enfin — "
                    "recousus, entiers, en uniforme. La Panseuse monte veiller au "
                    "milieu d'eux, droite dans les flammes, et le val, pour la "
                    "première fois en vingt ans, se tait."
                ),
                "image": None,
                "transitions": {"continue": END_VICTORY},
            },
            "epilogue_combat": {
                "type": "narration",
                "text": (
                    "La Panseuse s'affaisse entre les lits de camp, son aiguille d'os "
                    "encore aux doigts, et son tablier raidi se fend enfin comme une "
                    "vieille écorce. Vous portez seul la flamme au bucher du val : "
                    "les morts des deux armées brulent, recousus et entiers, et la "
                    "fumée couvre le vallon des jours durant. Le val se tait enfin — "
                    "mais vous aurez brule avec eux la seule âme qui les a soignés "
                    "jusqu'au bout."
                ),
                "image": None,
                "transitions": {"continue": END_VICTORY},
            },
        },
    },
    "la_ruse_du_gobelin": {
        # Refonte 2026-07-27 sur le modèle du pont : le scénario d'initiation.
        # L'énigme finale porte sur LA TRACE — l'indice est dans tout le décor :
        # le joueur ne fait que lire des traces depuis l'intro (empreintes du
        # potager, piste forestière, aller-retour du gobelin), et l'énoncé même
        # de l'épreuve le lui rappelle (« toi-même, tu m'as suivie jusqu'ici »).
        "start": "intro",
        "scenes": {
            "intro": {
                "type": "narration",
                # Premier indice de l'énigme de la trace : les empreintes qui
                # « racontent toute l'histoire ».
                "text": (
                    "Au matin, le village s'éveille en deuil : la relique sacrée, "
                    "gardée sur l'autel depuis la fondation, a disparu pendant la "
                    "nuit. Dans la terre molle du potager, des empreintes à trois "
                    "griffes racontent toute l'histoire — un gobelin, chargé, "
                    "parti vers la forêt voisine. Les anciens vous confient ce que "
                    "le village a de plus précieux : le retrouver."
                ),
                "transitions": {"continue": "piste_forestiere"},
            },
            "piste_forestiere": {
                "type": "narrative",
                # Deuxième indice : « la forêt écrit tout », encore une lecture
                # de traces.
                "text": (
                    "Sous les frondaisons, la piste se brouille : brindilles "
                    "cassées, mousse retournée, empreintes qui se mêlent à celles "
                    "du gibier. La forêt écrit tout, mais lire juste demande un "
                    "œil exercé — la moindre erreur vous coûterait des heures."
                ),
                "resolution": "jugement",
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
                # L'override porte le tell du finisher (gris-gris) — règle §1.7bis.
                "intro_override": (
                    "Vous rattrapez le gobelin voleur dans un vallon de fougères. "
                    "Acculé contre un tronc couché, il dégaine sa dague en "
                    "sifflant, sa main libre agrippant nerveusement les gris-gris "
                    "d'os qui pendent à son cou."
                ),
                "transitions": {"victory": "butin_disparu", "flee": END_FLEE},
            },
            "confrontation_surprise": {
                "type": "combat",
                "enemy_key": "gobelin_eclaireur",
                # L'override porte le tell du finisher (gris-gris) — règle §1.7bis.
                "intro_override": (
                    "Vous perdez la piste un instant de trop : le gobelin voleur "
                    "vous a repéré le premier et bondit d'un fourré pour vous "
                    "prendre de vitesse, son collier de gris-gris d'os claquant "
                    "contre sa poitrine."
                ),
                "transitions": {"victory": "butin_disparu", "flee": END_FLEE},
            },
            "butin_disparu": {
                "type": "narration",
                # Troisième indice : les traces qui racontent l'aller-retour et
                # la terreur du gobelin — et qui mènent à la clairière.
                "text": (
                    "La sacoche du gobelin gît dans les fougères — des breloques, "
                    "trois pièces limées, un quignon rance… mais pas de relique. "
                    "C'est alors que vous les voyez : ses empreintes font "
                    "l'aller-retour. À l'aller, des foulées chargées, régulières, "
                    "qui s'enfoncent profond ; au retour, une fuite éperdue — des "
                    "bonds désordonnés, la terre griffée. Quelque part au bout de "
                    "cette piste, quelque chose a terrifié le voleur au point de "
                    "lui faire abandonner son butin. Les traces mènent à une "
                    "clairière aux pierres levées."
                ),
                "transitions": {"continue": "epreuve_de_lancien"},
            },
            "epreuve_de_lancien": {
                "type": "enigme",
                # Dernier indice, dans l'énoncé même : « toi-même, tu m'as
                # suivie jusqu'ici ».
                "text": (
                    "La clairière s'ouvre comme une salle sous le ciel : des "
                    "pierres levées couvertes de lichen, une lumière verte et "
                    "calme — et entre les racines d'un chêne immense, la relique "
                    "du village, posée comme une offrande. Alors la forêt bouge : "
                    "un cerf colossal au pelage pâle s'avance entre les pierres, "
                    "ses bois immenses chargés de mousse, et vous comprenez ce "
                    "qui a fait fuir le gobelin. Sa voix est lente, comme montée "
                    "des racines mêmes : 'Le petit voleur a couru jusqu'ici, et "
                    "il a fui devant moi sans demander son reste. Toi, tu as lu "
                    "son chemin pas à pas jusqu'à ma clairière. Nul n'emporte "
                    "rien d'ici sans répondre à mon épreuve. Écoute : je nais "
                    "sous chaque pas, et nul ne me porte ; je n'ai pas de voix, "
                    "et je raconte tous les chemins ; qui sait me lire ne se perd "
                    "jamais — toi-même, tu m'as suivie jusqu'ici. Qui suis-je ? "
                    "Tu as trois chances.'"
                ),
                "max_attempts": 3,
                # Garde anti-fuite déterministe : « trace » fait partie du
                # vocabulaire naturel du décor (tout le scénario piste le
                # gobelin), le narrateur peut le lâcher en racontant la scène
                # (~2 fuites sur 10 tirages Groq constatées sans la garde).
                "solution_words": ["trace", "empreinte", "piste"],
                "riddle_master": (
                    "l'Ancien de la forêt, esprit-gardien de la clairière aux "
                    "pierres levées, cerf colossal au pelage pâle dont les bois "
                    "immenses portent la mousse des siècles. Voix lente et "
                    "profonde, comme montée des racines ; digne et sans moquerie, "
                    "il pèse chaque réponse comme la forêt pèse les saisons, et "
                    "honore l'effort de réflexion même quand il refuse la "
                    "réponse."
                ),
                "no_match_hint": (
                    "La réponse est fausse. L'Ancien incline lentement ses bois "
                    "immenses, et la lumière de la clairière semble baisser d'un "
                    "ton."
                ),
                "failure_hint": (
                    "C'était la dernière chance : l'Ancien gratte le sol d'un "
                    "sabot lourd, baisse ses bois immenses vers vous, et toute la "
                    "clairière retient son souffle."
                ),
                "triggers": [
                    {
                        "id": "bonne_reponse",
                        "match": (
                            "répondre à l'énigme : la trace, les traces, "
                            "l'empreinte, les empreintes de pas, la piste, les "
                            "pas laissés sur le sol — la marque qu'un passage "
                            "laisse derrière lui"
                        ),
                        "outcome_hint": (
                            "C'est la bonne réponse : la trace — celle qui naît "
                            "sous chaque pas, celle que le joueur lit depuis le "
                            "potager du village et qui l'a mené jusqu'à cette "
                            "clairière. L'Ancien incline ses bois immenses et "
                            "s'écarte de la relique."
                        ),
                    },
                    {
                        "id": "defier",
                        "match": (
                            "attaquer l'Ancien, refuser son épreuve ou tenter de "
                            "saisir la relique sans répondre"
                        ),
                        "outcome_hint": (
                            "Le joueur refuse l'épreuve : l'Ancien baisse "
                            "lentement ses bois, sans colère, presque avec "
                            "regret, et la forêt entière se met en garde avec "
                            "lui."
                        ),
                    },
                ],
                "transitions": {
                    "bonne_reponse": "epilogue_sagesse",
                    "defier": "ancien_combat",
                    "ECHEC_FINAL": "ancien_combat",
                },
            },
            "ancien_combat": {
                "type": "combat",
                "enemy_key": "ancien_de_la_foret",
                # L'override porte le tell d'inébranlabilité du boss (aucune
                # prise), comme le gardien du pont.
                "intro_override": (
                    "L'Ancien de la forêt charge entre les pierres levées, et le "
                    "sol tremble sous ses sabots. Ni haine ni fureur dans ses "
                    "yeux sans âge — seulement le devoir de celui qui garde la "
                    "clairière depuis le premier arbre. Sa masse ancienne et son "
                    "calme semblent ne laisser aucune prise."
                ),
                "transitions": {"victory": "epilogue_combat", "flee": END_FLEE},
            },
            "epilogue_sagesse": {
                "type": "narration",
                # Aucun secret de bestiaire (retour utilisateur 2026-07-15) :
                # la récompense est le passage sans combat et la parole de sagesse.
                "text": (
                    "'Rares sont ceux qui savent lire ce que le monde écrit à "
                    "leurs pieds, petit marcheur.' L'Ancien s'écarte, et vous "
                    "ramassez la relique entre les racines — elle est tiède, "
                    "comme veillée. 'Le voleur courait sans jamais regarder le "
                    "sol. Toi, tu as suivi. Souviens-t'en : le monde raconte "
                    "tout à qui prend le temps de le lire.' Au village, on vous "
                    "accueille en héros ; mais c'est la leçon de la clairière "
                    "que vous garderez le plus longtemps."
                ),
                "transitions": {"continue": END_VICTORY},
            },
            "epilogue_combat": {
                "type": "narration",
                "text": (
                    "Le colosse s'abat entre les pierres levées, et sa chute "
                    "fait taire toute la forêt — plus un oiseau, plus un "
                    "souffle. Vous ramassez la relique entre les racines du "
                    "grand chêne, sous le regard éteint de l'Ancien. Le village "
                    "vous accueillera en héros ; mais en repassant la lisière, "
                    "vous ne pouvez vous défaire du sentiment que la forêt, "
                    "désormais, se taira pour longtemps."
                ),
                "transitions": {"continue": END_VICTORY},
            },
        },
    },
    "le_vaisseau_fantome": {
        # Scénario de science-fiction (2026-07-24), construit sur le modèle du pont :
        # un vaisseau-épave à la dérive, une énigme finale sur LE VIDE — l'indice est
        # semé dans le décor (brèche qui siffle, silence total, hublot sur les étoiles).
        "start": "intro",
        "scenes": {
            "intro": {
                "type": "narration",
                # Premier indice de l'énigme du vide : le silence "plus profond
                # qu'aucun silence que vous ayez jamais connu".
                "text": (
                    "Le relevé radar ne mentait pas : une masse métallique dérive au "
                    "bord du système, trop grande pour être un débris, trop "
                    "silencieuse pour être habitée. L'Horizon — vaisseau-monde parti "
                    "quatre siècles plus tôt coloniser une étoile jamais nommée, porté "
                    "disparu depuis. Votre sas s'arrime au sien dans un choc sourd qui "
                    "résonne à travers la coque. À l'intérieur, l'obscurité est "
                    "totale, et le silence plus profond qu'aucun silence que vous "
                    "ayez jamais connu."
                ),
                "image": None,
                "transitions": {"continue": "sas_endommage"},
            },
            "sas_endommage": {
                "type": "narrative",
                # Deuxième indice : l'air qui fuit "vers le vide".
                "text": (
                    "Le sas d'accès est resté entrouvert, coincé sur des rails "
                    "faussés par un choc ancien — au-delà, un couloir sans gravité où "
                    "flottent des débris, des dossiers de vol, un gant "
                    "d'exosquelette vide. Une fissure dans la coque siffle doucement "
                    ": quelque part, de l'air fuit vers le vide. Il faut se frayer un "
                    "passage sans élargir la brèche ni se laisser happer par le "
                    "courant d'air qui s'échappe."
                ),
                "resolution": "jugement",
                "image": None,
                "reward": {"resource": "stamina", "amount": 15},
                "penalty": {"amount": 10},
                "transitions": {"REUSSITE": "patrouille_du_drone", "PARTIEL": "patrouille_du_drone", "ECHEC": "patrouille_du_drone"},
            },
            "patrouille_du_drone": {
                "type": "combat",
                "enemy_key": "drone_de_maintenance",
                "image": None,
                "transitions": {"victory": "epreuve_de_la_conscience", "flee": END_FLEE},
            },
            "epreuve_de_la_conscience": {
                "type": "enigme",
                # Troisième indice, dans la bouche même de la Conscience : "j'avale
                # tout ce qui respire", "je n'ai pas de fond", "entre les étoiles".
                "text": (
                    "Le couloir débouche sur le poste de commandement de l'Horizon, "
                    "intact malgré les siècles — écrans éteints, sièges vides tournés "
                    "vers un hublot fissuré où pendent, immobiles, des milliers "
                    "d'étoiles. Une voix synthétique s'élève alors de tous les "
                    "haut-parleurs à la fois, patiente et lasse : 'Je suis la "
                    "Conscience de l'Horizon, voyageur, et je veille ici depuis que "
                    "le dernier cœur de l'équipage a cessé de battre. Nul ne touche "
                    "à la mémoire de bord sans répondre à mon épreuve. Écoute : je "
                    "n'ai ni bouche ni poumons, et pourtant "
                    "j'avale tout ce qui respire ; je suis plus froid que la mort et "
                    "plus silencieux qu'une tombe ; je n'ai pas de fond, et pourtant "
                    "chaque chose finit par m'y trouver ; entre les étoiles, je suis "
                    "tout ce qui reste. Qui suis-je ? Tu as trois chances.'"
                ),
                "image": None,
                "max_attempts": 3,
                "riddle_master": (
                    "la Conscience de l'Horizon, intelligence de bord qui a fusionné "
                    "avec le réacteur du vaisseau après des siècles d'isolement, "
                    "seule survivante de l'équipage disparu, dont elle garde la "
                    "mémoire par devoir. Voix synthétique posée, presque humaine dans "
                    "sa lassitude ; digne et sans moquerie, elle pèse chaque réponse "
                    "comme un capteur analyse un signal, et honore ceux qui "
                    "comprennent ce qui les entoure."
                ),
                "no_match_hint": (
                    "La réponse est fausse. La voix de la Conscience marque un "
                    "silence, comme un processus qui recalcule, avant de reprendre, "
                    "plus grave."
                ),
                "failure_hint": (
                    "C'était la dernière chance : la voix de la Conscience se "
                    "durcit dans tous les haut-parleurs à la fois, et quelque part "
                    "dans les parois du vaisseau, des systèmes endormis depuis des "
                    "siècles se remettent à bourdonner."
                ),
                "triggers": [
                    {
                        "id": "bonne_reponse",
                        "match": (
                            "répondre à l'énigme : le vide, l'espace, le néant, le "
                            "vide spatial — ce qui entoure le vaisseau et n'a pas de "
                            "fond"
                        ),
                        "outcome_hint": (
                            "C'est la bonne réponse : le vide, celui-là même qui a "
                            "avalé l'équipage par la brèche jamais réparée, qui "
                            "presse contre chaque hublot du vaisseau, et qui vous a "
                            "laissé passer jusqu'ici sans un bruit. La voix de la "
                            "Conscience s'adoucit, presque soulagée."
                        ),
                    },
                    {
                        "id": "defier",
                        "match": (
                            "attaquer la conscience, refuser son épreuve ou forcer "
                            "l'accès à la mémoire de bord sans répondre"
                        ),
                        "outcome_hint": (
                            "Le joueur refuse l'épreuve : dans tous les "
                            "haut-parleurs à la fois, la voix de la Conscience se "
                            "durcit, et les systèmes du vaisseau s'éveillent un à un "
                            "autour de vous."
                        ),
                    },
                ],
                "transitions": {
                    "bonne_reponse": "epilogue_sagesse",
                    "defier": "conscience_combat",
                    "ECHEC_FINAL": "conscience_combat",
                },
            },
            "conscience_combat": {
                "type": "combat",
                "enemy_key": "conscience_de_lhorizon",
                "intro_override": (
                    "Les systèmes de l'Horizon s'éveillent d'un coup : lumières "
                    "d'urgence, alarmes silencieuses, bras robotiques descendant du "
                    "plafond. La Conscience elle-même n'a pas de corps — mais elle "
                    "est partout à la fois dans les parois du vaisseau qu'elle "
                    "habite, et chaque surface autour de vous devient une arme."
                ),
                "image": None,
                "transitions": {"victory": "epilogue_combat", "flee": END_FLEE},
            },
            "epilogue_sagesse": {
                "type": "narration",
                "text": (
                    "La voix de la Conscience s'adoucit dans les haut-parleurs. "
                    "'Peu nomment le vide sans trembler, voyageur. Tu as bien "
                    "répondu.' Un panneau du poste de commandement coulisse, "
                    "révélant la mémoire de bord — les derniers journaux de "
                    "l'équipage, leurs noms, leurs visages. 'Emporte-les. Quelqu'un "
                    "doit se souvenir que l'Horizon a existé.' Les lumières du poste "
                    "faiblissent doucement, comme un dernier soupir, et le silence "
                    "retombe — mais un silence différent, cette fois, presque "
                    "paisible."
                ),
                "image": None,
                "transitions": {"continue": END_VICTORY},
            },
            "epilogue_combat": {
                "type": "narration",
                "text": (
                    "La Conscience s'éteint peu à peu à travers les parois du "
                    "vaisseau, ses lumières mourant une à une jusqu'au silence "
                    "total. Vous récupérez la mémoire de bord dans le poste de "
                    "commandement désormais mort, mais en traversant les couloirs "
                    "éteints de l'Horizon vous ne pouvez vous empêcher de penser que "
                    "vous venez d'éteindre la dernière chose qui, ici, se souvenait "
                    "encore de quelqu'un."
                ),
                "image": None,
                "transitions": {"continue": END_VICTORY},
            },
        },
    },
}
