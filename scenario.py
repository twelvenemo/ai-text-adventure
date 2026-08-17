"""
Scenarios : chaque scénario est un graphe de scènes réutilisables, adressées par
identifiant — comme les paragraphes numérotés d'un "livre dont vous êtes le héros".
Chaque scène déclare vers quelle(s) scène(s) suivante(s) elle mène SELON SON ISSUE :
un échec ne mène pas forcément au même endroit qu'une réussite.

Structure d'un scénario :
{
    "start": "<id de la scène de départ>",
    "scenes": {
        "<id>": { ... définition de scène ..., "transitions": {"<issue>": "<id ou fin>"} },
        ...
    },
}

Types de scène (briques réutilisables, adressées par id) :
- "narration" : pur moment narratif (ouverture, transition, épilogue), sans appel LLM
                ni jauge modifiée. Affiche "text" et attend une touche pour continuer.
                Issue unique : continue. Sert à donner un vrai début et une vraie fin à
                chaque scénario sans le coût (latence/tokens) d'un appel LLM là où il
                n'apporte rien.
- "narrative" : moment hors combat (obstacle, énigme, dialogue), résolu par un appel
                LLM léger. Issues : REUSSITE, PARTIEL, ECHEC (defeat est implicite si la
                pénalité fait tomber les PV à 0). "reward"/"penalty"/"résolution" comme
                avant (voir REGLES_JEU.md).
- "combat"    : affrontement contre un ennemi du bestiaire ("enemy_key" optionnelle,
                sinon ennemi tiré au hasard). Issues : victory, flee (defeat est
                implicite, voir plus bas). "intro_override" (optionnel) remplace le
                texte d'intro par défaut de l'ennemi (utile pour rejouer le même ennemi
                dans un contexte différent, ex: une embuscade suite à un échec ailleurs,
                ou une même créature dans une autre histoire).
- "rest"      : restauration déterministe (aucun appel LLM). Issue unique : continue.
- "énigme"    : énigme déterministe à déclencheurs (voir REGLES_JEU.md §1.13). La scène
                liste des "triggers" : chacun décrit la solution canonique qui le
                déclenche ("match"), d'éventuels objets requis ("requires_items",
                vérifiés par le code dans l'inventaire), un objet donné ("gives_item")
                et des textes factuels pour la narration ("outcome_hint" en cas de
                réussite, "missing_hint" si l'approche est bonne mais l'objet manque).
                Le LLM ne fait que du matching sémantique (l'action du joueur
                accomplit-elle un déclencheur ?) puis de la narration informée du
                résultat — les solutions vivent ici, dans le code. Tant qu'aucun
                déclencheur valide ne matche, le joueur reste sur la scène et retente
                (rester bloqué fait partie du jeu : la solution existe et se cherche).
                RÈGLE D'ÉCRITURE DES "match" (2026-08-02, audit gpt-oss-120b) : décrire
                l'INTENTION du joueur, pas seulement le geste — un "match" qui ne dit
                que le mouvement rate le but ("revenir sur ses pas" refusait "je
                retourne chercher la clé", alors que la boucle existe pour ça). Et
                puisque le modèle peut lire une réponse enveloppée dans une phrase à la
                première personne au passé comme un récit d'action plutôt que comme une
                réponse ("les empreintes que j'ai suivies"), les "match" des épreuves
                précisent que la TOURNURE ne compte pas, seul le contenu désigné.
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
                  PERSONNE à la tentative précise du joueur — ce que sa proposition
                  évoque, en quoi elle ne satisfait pas les termes ÉNONCÉS de l'énigme
                  (jamais d'élément nouveau : l'anti-fuite tient parce que l'énoncé est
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

Images (direction 2026-07-27) : la seule image du jeu est la vignette épique HD de
chaque scénario sur la page de choix (intro_image_path). Les scènes ne portent plus
de champ "image" — en partie, tout est du texte.

Chaque scénario porte un "title" : le titre d'affichage accentué (menu et fiche
latérale) — la clé ne sert qu'au code et aux chemins (jamais dérivée en titre,
ses accents sont perdus).

Fins de scénario — valeurs spéciales de transition, jamais des ids de scène :
- END_VICTORY : le scénario est terminé avec succès.
- END_DEFEAT  : le joueur est vaincu (PV à 0, quelle qu'en soit la cause). Une scène
                n'a pas besoin de déclarer explicitement "defeat" dans ses transitions :
                le moteur (main.py) applique cette fin par défaut si l'issue est
                "defeat" et qu'aucune transition spécifique n'est définie.
- END_FLEE    : le joueur quitte les lieux (fuite réussie en combat).

Chaque scénario a un début (une scène "narration" d'ouverture qui pose le contexte),
un déroulé (obstacles et combats, avec au moins un embranchement qui diverge selon
l'issue) et une fin (une scène "narration" d'épilogue avant la victoire finale).

Ajouter un scénario ou un embranchement = ajouter/relier des entrées ici ; aucun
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


# Tons de narration (2026-07-31, REGLES_JEU.md §1.14ter) : chaque scénario porte un ton FIXE, écrit avec lui —
# le joueur ne le choisit pas. La "directive" est injectée telle quelle dans les messages
# des appels de NARRATION (main.narration_tone_directive), jamais dans la classification
# ni dans la mécanique : le ton change le registre d'écriture, jamais les faits, les
# dégâts ni les issues. Les directives restent rédigées en français (langue de travail
# des prompts, comme les prompts système) et valent donc pour les deux langues jouées ;
# seuls les "label" sont traduits (translations.TONES_EN), car eux s'affichent au menu.
TONES = {
    "solennel": {
        "label": "Solennel",
        "directive": (
            "Registre GRAVE et ample. Phrases longues et posées, vocabulaire soutenu, "
            "images tirées de la pierre, du temps, du serment et du devoir. Les êtres "
            "que rencontre le joueur gardent leur dignité, même hostiles, même vaincus : "
            "aucun n'est ridicule. La retenue vaut mieux que l'emphase — pas "
            "d'exclamations, pas de familiarité, pas de clins d'œil au lecteur."
        ),
    },
    "aventureux": {
        "label": "Aventureux",
        "directive": (
            "Registre d'AVENTURE classique, celui des vieux récits de donjons. Rythme "
            "vif, phrases nerveuses, plaisir de l'exploration et du danger ; le monde "
            "est vaste et vaut la peine d'être fouillé. Ton franc et chaleureux, sans "
            "cynisme ni gore complaisant : les coups font mal, les découvertes "
            "réjouissent. Jamais comique, mais jamais funèbre non plus."
        ),
    },
    "horrifique": {
        "label": "Horrifique",
        "directive": (
            "Registre d'HORREUR par la suggestion. La peur naît de ce qu'on ne voit "
            "pas : un détail qui cloche, un bruit qui s'arrête, une présence devinée. "
            "Sensoriel et concret (froid, odeur, souffle), phrases qui se resserrent "
            "quand la tension monte. Montrer moins que le lecteur n'imagine — jamais "
            "de description gratuitement sanglante, jamais de monstre expliqué."
        ),
    },
    "macabre": {
        "label": "Macabre",
        "directive": (
            "Registre MACABRE et charnel, sans détour : la mort est décrite pour ce "
            "qu'elle fait aux corps, crûment, dans une langue sèche et précise. Mais "
            "les morts sont traités avec gravité, jamais comme un décor amusant : "
            "l'horreur vient de ce qu'on leur a fait, pas d'une surenchère. Pas de "
            "sarcasme, pas de complaisance — le constat suffit."
        ),
    },
    "clinique": {
        "label": "Clinique",
        "directive": (
            "Registre FROID et technique, celui d'un rapport de bord. Phrases courtes, "
            "vocabulaire précis et mesuré (pression, relevé, avarie, silence), émotions "
            "notées comme des faits plutôt que commentées. Le vide et le silence "
            "pèsent plus que les mots. Aucune envolée lyrique, aucune familiarité — "
            "l'effroi naît de la neutralité même du constat."
        ),
    },
    "comique": {
        "label": "Comique",
        "directive": (
            "Registre COMIQUE à la Terry Pratchett. Le rire naît du SÉRIEUX des "
            "personnages : chacun poursuit sa logique interne avec un aplomb absolu, "
            "et c'est le monde qui la rend absurde. Comparaisons inattendues et très "
            "concrètes, bureaucratie appliquée aux choses cosmiques, digressions "
            "brèves. On se moque des situations et des institutions, JAMAIS des gens : "
            "les personnages restent dignes et attachants même ridicules. Le danger "
            "reste réel — un coup fait mal même quand la phrase fait sourire ; ne "
            "désamorce jamais une menace par une blague."
        ),
    },
}

# Ton appliqué quand un scénario n'en déclare pas (aucun aujourd'hui — garde-fou).
DEFAULT_TONE = "solennel"


def scenario_tone(scenario_key: str) -> str:
    """Ton de narration d'un scénario (id d'entrée de TONES)."""
    return SCENARIOS.get(scenario_key, {}).get("tone", DEFAULT_TONE)


def tone_directive(tone: str) -> str:
    """Consigne de registre à injecter dans un message de narration (texte brut)."""
    return TONES.get(tone, TONES[DEFAULT_TONE])["directive"]


def intro_image_path(scenario_key: str) -> str:
    """Chemin (relatif à static/images/) de la vignette épique HD d'un scénario sur
    la page de choix — la seule image du jeu (direction 2026-07-27). Convention :
    "<scenario_key>/<scène de départ>.jpg" (intro.jpg pour tous — 1920×1080, JPEG
    qualité 85 : le PNG photoréaliste pesait 7-9 Mo pièce, voir image_prompts.md ;
    originaux pleine résolution dans images_sources/, hors dépôt)."""
    return f"{scenario_key}/{SCENARIOS[scenario_key]['start']}.jpg"


SCENARIOS = {
    "les_cavernes_oubliees": {
        "title": "Les Cavernes Oubliées",
        "tone": "aventureux",
        "start": "intro",
        "scenes": {
            "intro": {
                "type": "narration",
                "text": (
                    "La légende raconte qu'un trésor oublié dort au cœur des Cavernes "
                    "Oubliées, gardé par des créatures que plus personne n'a affrontées et "
                    "survécu pour le raconter. Carte en main, vous vous tenez devant l'entrée "
                    "béante, décidé à découvrir la vérité."
                ),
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
                "transitions": {"victory": "cadavre_gobelin", "flee": END_FLEE},
            },
            "cadavre_gobelin": {
                "type": "enigme",
                "text": (
                    "Le gobelin éclaireur gît sur le sol de la galerie, sa dague encore "
                    "serrée dans son poing. Sa besace de cuir, à moitié ouverte, a "
                    "répandu quelques breloques sans valeur. Plus loin, le passage "
                    "s'enfonce dans la pénombre."
                ),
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
                    "le silence, le moindre de vos murmures vous revient, doublé, porté "
                    "par la pierre."
                ),
                "restore_fraction": 0.5,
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
                "reward": {"resource": "magic", "amount": 15},
                # Piège réellement mortel si déclenche (marcher dessus sans le contourner/sauter
                # par-dessus) : forte perte de PV, potentiellement fatale si le joueur est déjà
                # blessé (le combat contre le gobelin peut avoir entamé ses PV avant d'arriver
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
                        "match": (
                                "faire demi-tour, revenir sur ses pas vers les "
                                "galeries précédentes — y compris pour aller "
                                "chercher la clé qui manque ou ce qu'on a oublié "
                                "derrière soi"
                            ),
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
                    "corridor piège désormais repérées, jusqu'à la galerie où gît le "
                    "gobelin éclaireur."
                ),
                "transitions": {"continue": "cadavre_gobelin_retour"},
            },
            "cadavre_gobelin_retour": {
                "type": "enigme",
                "text": (
                    "La dépouille du gobelin gît toujours là où vous l'avez laissée, sa "
                    "besace de cuir à moitié ouverte. Derrière vous, le chemin remonte "
                    "vers le coffre scellé."
                ),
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
                "transitions": {"continue": "coffre"},
            },
            "troll": {
                "type": "combat",
                "enemy_key": "troll_des_cavernes",
                "transitions": {"victory": "salle_du_tresor", "flee": END_FLEE},
            },
            "troll_embuscade": {
                "type": "combat",
                "enemy_key": "troll_des_cavernes",
                "intro_override": (
                    "La rune du coffre explose en un éclat de lumière aveuglant : le vacarme "
                    "réveille le troll des cavernes qui dormait tout près, désormais furieux "
                    "d'avoir été tiré de son sommeil. Dans la pénombre, les fines fissures "
                    "bleues qui veinent sa carapace de pierre palpitent au rythme de sa rage."
                ),
                "transitions": {"victory": "salle_du_tresor", "flee": END_FLEE},
            },
            "salle_du_tresor": {
                "type": "narration",
                # Dernier indice de l'écho avant l'épreuve, au moment le plus attentif.
                "text": (
                    "Passé le troll, la galerie descend en pente douce vers le cœur de "
                    "la montagne. Elle débouche enfin sur une salle immense aux parois "
                    "constellées de champignons lumineux : au centre, sur un lit de "
                    "roche, dort le trésor des Cavernes Oubliées — monceaux d'or terni, "
                    "coffres éventrés par les siècles, reliques d'un autre âge. Chacun "
                    "de vos pas revient vers vous, doublé par les profondeurs."
                ),
                "transitions": {"continue": "epreuve_de_la_doyenne"},
            },
            "epreuve_de_la_doyenne": {
                "type": "enigme",
                "text": (
                    "Entre vous et le trésor, une forme immense se déploie sans hâte : "
                    "une créature ancienne à la peau pâle comme la roche nue, ses yeux "
                    "scellés depuis des siècles. Elle penche la tête vers le son de vos "
                    "pas, et sa voix douce emplit toute la caverne : 'Nul ne touche au "
                    "trésor sans répondre à mon épreuve, voyageur. Écoute : je nais de "
                    "ta voix sans avoir de corps ; je parle toutes les langues sans en "
                    "connaître aucune ; je réponds toujours, mais jamais la première. "
                    "Qui suis-je ? Tu as trois chances.'"
                ),
                "max_attempts": 3,
                "riddle_master": (
                    "la Doyenne des profondeurs, créature immense et aveugle, ancienne "
                    "au-delà des légendes, qui garde le trésor des cavernes depuis des "
                    "siècles. Voix douce et lente qui emplit la caverne ; elle penche "
                    "sa tête massive pour écouter chaque réponse et la soupèse au son. "
                    "Digne et sans moquerie : elle honore ceux qui écoutent le monde, "
                    "et répond à chaque proposition avec la gravité d'une gardienne "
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
                            "revient ou qui rebondit (comme celui des galeries) "
                            "La réponse est valable quelle que soit sa tournure : donnée seule "
                            "(« la trace ») ou enveloppée dans une phrase, y compris à la "
                            "première personne et au passé (« les empreintes que j'ai suivies "
                            "depuis le village ») — c'est ce qu'elle DÉSIGNE qui compte, jamais "
                            "sa formulation."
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
                    "et le trésor. Elle ne voit pas — elle n'en a nul besoin : chacun "
                    "de vos gestes lui parvient par le roc et par l'air, et sa peau "
                    "pâle luit doucement de la même lueur que les champignons des "
                    "galeries."
                ),
                "transitions": {"victory": "epilogue_combat", "flee": END_FLEE},
            },
            "epilogue_sagesse": {
                "type": "narration",
                # Récompense de la voie de la sagesse : une PAROLE tirée du thème de
                # l'énigme (§1.9ter) — sa dernière phrase reprend l'énoncé même de
                # l'épreuve (« je réponds toujours, mais jamais la première »). Le
                # secret de bestiaire qui figurait ici (la faille du golem) a été
                # retiré le 2026-07-31, retour utilisateur du 2026-07-15.
                "text": (
                    "La Doyenne s'écarte lentement du trésor. 'Tu écoutes le monde "
                    "comme je l'écoute, voyageur — rares sont ceux qui savent.' Sa "
                    "tête immense s'incline vers vous, et sa voix emplit la caverne "
                    "sans jamais s'élever : 'L'écho ne ment pas et ne flatte "
                    "personne. Il rend exactement ce qu'on lui donne, ni plus fort, "
                    "ni plus doux. Ceux qui descendent ici en criant s'étonnent "
                    "toujours que la montagne leur réponde en criant.' Un temps. "
                    "'Parle au monde comme tu veux qu'il te réponde — et laisse-lui "
                    "le temps de répondre. Ce qui revient arrive toujours, mais "
                    "jamais le premier.' Le trésor des Cavernes Oubliées est entre "
                    "vos mains — la légende disait vrai, et vous avez survécu pour "
                    "la raconter à votre tour."
                ),
                "transitions": {"continue": END_VICTORY},
            },
            "epilogue_combat": {
                "type": "narration",
                "text": (
                    "La Doyenne s'affaisse sans un cri, avec la lenteur d'une montagne "
                    "qui s'endort, et la lueur pâle de sa peau s'éteint doucement. Le "
                    "trésor des Cavernes Oubliées est entre vos mains, mais la caverne "
                    "vous semble soudain plus silencieuse que jamais — la légende "
                    "disait vrai, et vous l'aurez payée au prix fort."
                ),
                "transitions": {"continue": END_VICTORY},
            },
        },
    },
    "lantre_du_golem": {
        "title": "L'Antre du Golem",
        "tone": "solennel",
        "start": "intro",
        "scenes": {
            "intro": {
                "type": "narration",
                "text": (
                    "Un ancien temple englouti sous la roche abriterait, dit-on, le dernier "
                    "gardien de pierre d'un ordre disparu depuis des siècles. Vous descendez "
                    "les marches humides qui mènent à son antre, en quête de son secret."
                ),
                "transitions": {"continue": "couloir_effondre"},
            },
            "couloir_effondre": {
                "type": "narrative",
                # "La pierre lasse, rongée par un ennemi patient" : premier indice de
                # l'énigme du temps (epreuve_de_larchiviste) — l'indice est dans le décor.
                "text": (
                    "Le couloir menant au temple s'est partiellement effondré. Il faut trouver "
                    "un chemin à travers les gravats sans se retrouver bloqué ni se blesser — "
                    "la pierre elle-même semble lasse, rongée par un ennemi invisible et "
                    "patient."
                ),
                "resolution": "jugement",
                "reward": {"resource": "stamina", "amount": 15},
                "penalty": {"amount": 10},
                "transitions": {"REUSSITE": "porte", "PARTIEL": "porte", "ECHEC": "porte"},
            },
            "porte": {
                # Énigme déterministe (était un simple jugement avant la refonte
                # 2026-07-15) : deux voies assumées — la méthode ou la force — et le
                # deuxième indice du temps (les symboles à demi effacés par les âges).
                "type": "enigme",
                "text": (
                    "Une porte de pierre gravée de symboles anciens, à demi effacés par les "
                    "âges, se dresse devant vous. En son centre, un mécanisme de disques "
                    "croûtés de calcaire semble attendre une main attentive — à moins de "
                    "passer en force."
                ),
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
                            "les voûtes du temple — quelque chose, dans les profondeurs, "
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
                "transitions": {"victory": "sanctuaire", "flee": END_FLEE},
            },
            "golem_embuscade": {
                "type": "combat",
                "enemy_key": "golem_de_pierre",
                "intro_override": (
                    "En forçant la porte, vous déclenchez un mécanisme : le golem de pierre "
                    "se réveille et vous charge avant même que vous ayez repris vos esprits. "
                    "Sur son front, une rune gravée s'embrase, battant comme un cœur affolé."
                ),
                "transitions": {"victory": "sanctuaire", "flee": END_FLEE},
            },
            "sanctuaire": {
                "type": "narration",
                # Dernier indice du temps avant l'épreuve : les noms polis par une
                # main invisible et patiente.
                "text": (
                    "Le golem s'effondre dans un dernier grincement de pierre. Derrière lui, "
                    "un escalier étroit descend au cœur du temple et débouche dans une "
                    "crypte aux murs couverts de noms gravés en colonnes — des générations "
                    "entières de l'ordre disparu. La plupart des noms sont à demi effacés, "
                    "comme polis par une main invisible et patiente. Au centre, sur un autel "
                    "nu, repose un coffret de pierre : le secret que vous êtes venu chercher."
                ),
                "transitions": {"continue": "epreuve_de_larchiviste"},
            },
            "epreuve_de_larchiviste": {
                "type": "enigme",
                "text": (
                    "Entre vous et le coffret, l'air se condense : une silhouette spectrale "
                    "se lève d'entre les stèles, drapée de robes d'érudit, deux braises "
                    "pâles en guise de regard. 'Je suis le dernier archiviste de cet ordre, "
                    "voyageur, et mon serment m'a survécu. Nul n'emporte notre secret sans "
                    "répondre à mon épreuve. Écoute : sans dents je ronge la pierre, sans "
                    "mains j'efface les noms, sans jambes je ne m'arrête jamais ; nul ne "
                    "m'a jamais vu passer, et pourtant tout ce que tu vois ici est mon "
                    "œuvre. Qui suis-je ? Tu as trois chances.'"
                ),
                "max_attempts": 3,
                "riddle_master": (
                    "le Dernier Archiviste, spectre du dernier maître d'un ordre effacé "
                    "par les siècles, qui garde le secret de l'ordre par serment. Voix "
                    "posée d'érudit, las mais digne ; il pèse chaque réponse comme on "
                    "pèse un manuscrit, honore la réflexion et méprise la précipitation."
                ),
                "no_match_hint": (
                    "La réponse est fausse. L'Archiviste ferme les yeux un instant, comme "
                    "déçu, et les braises pâles de son regard se font plus froides."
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
                            "âges qui passent "
                            "La réponse est valable quelle que soit sa tournure : donnée seule "
                            "(« la trace ») ou enveloppée dans une phrase, y compris à la "
                            "première personne et au passé (« les empreintes que j'ai suivies "
                            "depuis le village ») — c'est ce qu'elle DÉSIGNE qui compte, jamais "
                            "sa formulation."
                        ),
                        "outcome_hint": (
                            "C'est la bonne réponse : le temps, celui-là même qui a "
                            "effondré le couloir, rongé la pierre, effacé les symboles de "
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
                "transitions": {"continue": END_VICTORY},
            },
            "epilogue_combat": {
                "type": "narration",
                "text": (
                    "La silhouette de l'Archiviste se disperse en volutes pâles qui "
                    "retombent parmi les stèles comme une poussière de parchemin. Le "
                    "coffret de pierre s'ouvre sous vos doigts : le secret de l'ordre "
                    "disparu est enfin vôtre — mais dans le silence de la crypte, vous ne "
                    "pouvez vous défaire du sentiment d'avoir éteint la dernière mémoire "
                    "d'un monde."
                ),
                "transitions": {"continue": END_VICTORY},
            },
        },
    },
    "lembuscade_du_pont": {
        "title": "L'Embuscade du Pont",
        "tone": "solennel",
        "start": "intro",
        "scenes": {
            "intro": {
                "type": "narration",
                "text": (
                    "La route vers la capitale passe par un vieux pont suspendu au-dessus "
                    "d'un ravin encaissé. Les voyageurs murmurent que la traversée n'est pas "
                    "aussi tranquille qu'elle en a l'air."
                ),
                "transitions": {"continue": "corde_fragile"},
            },
            "corde_fragile": {
                "type": "narrative",
                "text": (
                    "Le pont de corde est usé, certaines planches manquent et les cordages "
                    "s'effilochent. Le traverser demande une technique sûre, pas de la force."
                ),
                "resolution": "jugement",
                "reward": {"resource": "stamina", "amount": 15},
                "penalty": {"amount": 10},
                "transitions": {"REUSSITE": "embuscade", "PARTIEL": "embuscade", "ECHEC": "embuscade"},
            },
            "embuscade": {
                "type": "combat",
                "enemy_key": "bandit_des_trois_chemins",
                "transitions": {"victory": "epreuve_du_gardien", "flee": END_FLEE},
            },
            "epreuve_du_gardien": {
                "type": "enigme",
                "text": (
                    "Le bandit vaincu, vous atteignez enfin l'autre rive — mais une "
                    "silhouette colossale barre la sortie du pont : un ogre ancien, à la "
                    "peau grise comme la pierre, assis là depuis des âges. Sa voix "
                    "rocailleuse couvre le grondement du ravin : 'Nul ne passe sans "
                    "répondre à mon épreuve, voyageur. Écoute bien : sans jambes, je "
                    "cours du matin au soir ; sans bouche, je murmure ; plus tu "
                    "t'approches de moi, plus fort tu m'entends. Qui suis-je ? Tu as "
                    "trois chances.'"
                ),
                "max_attempts": 3,
                "riddle_master": (
                    "le gardien du pont, un ogre ancien à la peau grise comme la "
                    "pierre, qui pose son épreuve aux voyageurs depuis des âges. Voix "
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
                            "celle du ravin sous le pont) "
                            "La réponse est valable quelle que soit sa tournure : donnée seule "
                            "(« la trace ») ou enveloppée dans une phrase, y compris à la "
                            "première personne et au passé (« les empreintes que j'ai suivies "
                            "depuis le village ») — c'est ce qu'elle DÉSIGNE qui compte, jamais "
                            "sa formulation."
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
                    "des âges."
                ),
                "transitions": {"victory": "epilogue_combat", "flee": END_FLEE},
            },
            "epilogue_sagesse": {
                "type": "narration",
                # Récompense de la voie de la sagesse : une PAROLE tirée du thème de
                # l'énigme (§1.9ter), jamais un objet ni un bonus. Le secret de
                # bestiaire qui figurait ici (la faille du troll) a été retiré le
                # 2026-07-31 — retour utilisateur du 2026-07-15 : « ça facilite trop
                # le jeu », les finishers ne doivent se découvrir que par les tells.
                "text": (
                    "Le gardien s'incline imperceptiblement tandis que vous passez : "
                    "'Rares sont ceux qui écoutent le monde autour d'eux, voyageur.' "
                    "Puis sa voix rocailleuse descend, plus lente : 'Ils arrivent à "
                    "ce pont en pensant déjà à l'autre rive. Ils marchent des années "
                    "au-dessus du torrent sans jamais l'entendre — et le jour où il "
                    "emporte les piles, ils parlent de malchance.' Sa main énorme se "
                    "pose sur la corde du pont, qui ne bouge pas d'un pouce. 'Ce qui "
                    "gronde sous tes pieds ne se taira pas parce que tu as cessé d'y "
                    "prêter l'oreille. Écoute-le tant qu'il n'est encore qu'un "
                    "murmure.' Derrière vous, le torrent gronde toujours au fond du "
                    "ravin, et la route de la capitale s'ouvre enfin, sans autre "
                    "embûche."
                ),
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
                "transitions": {"continue": END_VICTORY},
            },
        },
    },
    "les_brumes_de_morteroche": {
        # Scenario d'horreur (2026-07-16) : un village mort en une nuit, sans une
        # blessure. Énigme finale : LA PEUR — l'indice est semé dans tout le décor
        # (portes griffées de l'intérieur, journal du refuge, visages figés de la nef).
        "title": "Les Brumes de Morteroche",
        "tone": "horrifique",
        "start": "intro",
        "scenes": {
            "intro": {
                "type": "narration",
                # Premier indice de l'énigme de la peur : des portes griffées de
                # l'intérieur — ce qui tuait était DEDANS, avec eux.
                "text": (
                    "Morteroche s'est tue il y a trois lunes : plus une lumière aux "
                    "fenêtres, plus un marchand sur la route, plus un voyageur qui en "
                    "revienne. Les rares qui s'en sont approchés parlent de portes "
                    "griffées de l'intérieur, et refusent d'en dire davantage, le "
                    "regard fuyant. Vous franchissez la palissade au crépuscule, dans "
                    "une brume qui étouffe jusqu'au son de vos pas, décidé à découvrir "
                    "ce qui a tué le village — et à rendre le repos à ses morts."
                ),
                "transitions": {"continue": "grand_rue"},
            },
            "grand_rue": {
                "type": "narrative",
                # Deuxième occurrence des portes griffées de l'intérieur : ceux qui
                # s'étaient enfermés fuyaient quelque chose qui était déjà avec eux.
                "text": (
                    "La grand-rue de Morteroche s'enfonce dans la brume entre les "
                    "maisons mortes. Toutes les portes sont barricadées de l'intérieur "
                    "— et griffées de l'intérieur aussi, comme si ceux qui s'étaient "
                    "enfermés avaient fini par vouloir fuir leur propre refuge. "
                    "Charrettes renversées, pavé effondré : il faut choisir sa route "
                    "avec soin dans ce dédale abandonné."
                ),
                "resolution": "jugement",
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
                    "main — et où chaque drap oublié sur un fil semble suivre vos pas."
                ),
                "transitions": {"continue": "fossoyeur_embuscade"},
            },
            "fossoyeur": {
                "type": "combat",
                "enemy_key": "fossoyeur_pendu",
                "intro_override": (
                    "La grand-rue débouche sur le cimetière du village : des dizaines "
                    "de tombes fraîches, creusées à la hâte, et d'autres, béantes, qui "
                    "attendent encore. Une silhouette y travaille dans la brume, pelle "
                    "en main, avec la régularité d'un métronome. Le fossoyeur pendu se "
                    "retourne vers vous sans un mot — à son cou pend toujours la corde "
                    "de chanvre qui l'a étranglé, et sa main libre la ramène contre sa "
                    "poitrine, loin de vous."
                ),
                "transitions": {"victory": "depouille_fossoyeur", "flee": END_FLEE},
            },
            "fossoyeur_embuscade": {
                "type": "combat",
                "enemy_key": "fossoyeur_pendu",
                "intro_override": (
                    "Les ruelles débouchent sur l'arrière du cimetière, au milieu des "
                    "tombes fraîches. Vous ne voyez la pelle qu'au dernier instant : le "
                    "fossoyeur pendu creusait là, dans la brume, et son outil s'abat "
                    "vers vous sans un mot. À chacun de ses gestes, la corde de chanvre "
                    "qui l'a étranglé claque contre sa poitrine — et sa main libre "
                    "l'écarte de votre portée, comme un trésor."
                ),
                "transitions": {"victory": "depouille_fossoyeur", "flee": END_FLEE},
            },
            "depouille_fossoyeur": {
                "type": "enigme",
                "text": (
                    "Le fossoyeur gît en travers d'une tombe à demi creusée, sa pelle "
                    "encore serrée dans ses poings gris. Sa veste de croque-mort, "
                    "raidie par la terre, laisse deviner un trousseau passé à sa "
                    "ceinture. Au-delà des tombes, la masse noire de la chapelle perce "
                    "la brume — c'est là que le village entier semblait converger."
                ),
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
                "transitions": {"continue": "porte_chapelle"},
            },
            "porte_chapelle": {
                "type": "enigme",
                "text": (
                    "La chapelle de Morteroche dresse sa façade noire au-dessus de la "
                    "brume. Ses portes de chêne, bardées de fer, sont fermées à double "
                    "tour — le village entier semble s'être réfugié ici, et personne "
                    "n'est ressorti. Le bois des battants porte lui aussi de longues "
                    "griffures, côté nef. Une serrure de fer noir attend une clé, à "
                    "moins de passer en force."
                ),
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
                            "Les portes cèdent dans un fracas de bois brisé qui roule "
                            "longuement sous les voûtes — quelque chose, dans la nef, "
                            "l'a entendu."
                        ),
                    },
                    {
                        "id": "rebrousser_chemin",
                        "match": (
                                "faire demi-tour, revenir sur ses pas vers le "
                                "cimetière — y compris pour aller chercher la clé "
                                "qui manque ou ce qu'on a oublié derrière soi"
                            ),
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
                    "tombes fraîches, jusqu'à la dépouille du fossoyeur."
                ),
                "transitions": {"continue": "depouille_retour"},
            },
            "depouille_retour": {
                "type": "enigme",
                "text": (
                    "Le fossoyeur gît toujours en travers de sa tombe à demi creusée, "
                    "sa veste de croque-mort raidie par la terre. Derrière vous, la "
                    "masse noire de la chapelle attend au-dessus de la brume."
                ),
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
                "transitions": {"continue": "porte_chapelle"},
            },
            "goule": {
                "type": "combat",
                "enemy_key": "goule_du_charnier",
                "intro_override": (
                    "Les portes s'ouvrent sans un bruit sur la nef silencieuse, "
                    "éclairée par les restes d'un vitrail. Entre les bancs renversés, "
                    "une forme décharnée relève la tête d'un corps qu'elle fouillait : "
                    "la goule du charnier se coule vers vous par-dessus les prie-Dieu, "
                    "en décrivant un large détour pour éviter le bénitier de pierre — "
                    "ses naseaux fument à l'approche de l'eau qui y dort encore."
                ),
                "transitions": {"victory": "nef", "flee": END_FLEE},
            },
            "goule_embuscade": {
                "type": "combat",
                "enemy_key": "goule_du_charnier",
                "intro_override": (
                    "Le fracas des portes résonne encore sous les voûtes quand une "
                    "forme décharnée jaillit d'entre les bancs renversés et vous "
                    "percute de plein fouet. La goule du charnier vous accule contre un "
                    "pilier, griffes déjà levées — même dans sa furie, elle garde ses "
                    "distances avec le bénitier de pierre, ses naseaux fumant vers "
                    "l'eau bénite qui y dort encore."
                ),
                "transitions": {"victory": "nef", "flee": END_FLEE},
            },
            "nef": {
                "type": "narration",
                # Dernier indice de la peur avant l'épreuve : morts sans une blessure,
                # visages figés d'effroi — leurs cœurs ont cédé, rien ne les a touchés.
                "text": (
                    "La goule abattue, la nef retombe dans son silence. Les villageois "
                    "de Morteroche sont là : serrés les uns contre les autres au pied "
                    "de l'autel, mains jointes, sans une blessure. Leurs visages sont "
                    "figés dans un effroi que la mort n'a pas suffi à effacer. "
                    "Derrière l'autel, un escalier descend vers la crypte, d'où monte "
                    "une lueur de cierges."
                ),
                "transitions": {"continue": "epreuve_de_la_veilleuse"},
            },
            "epreuve_de_la_veilleuse": {
                "type": "enigme",
                "text": (
                    "La crypte s'ouvre au bas des marches, éclairée de cierges qui "
                    "n'ont jamais cessé de brûler. Entre vous et la cloche des morts — "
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
                            "l'épouvante, la panique — la peur elle-même "
                            "La réponse est valable quelle que soit sa tournure : donnée seule "
                            "(« la trace ») ou enveloppée dans une phrase, y compris à la "
                            "première personne et au passé (« les empreintes que j'ai suivies "
                            "depuis le village ») — c'est ce qu'elle DÉSIGNE qui compte, jamais "
                            "sa formulation."
                        ),
                        "outcome_hint": (
                            "C'est la bonne réponse : la peur, celle-là même qui a "
                            "griffé les portes de l'intérieur et figé les visages de "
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
                    "au-dessus les visages figés se détendent enfin. Quand vous "
                    "ressortez, la brume s'est levée sur Morteroche. Le village est "
                    "mort — mais il repose."
                ),
                "transitions": {"continue": END_VICTORY},
            },
            "epilogue_combat": {
                "type": "narration",
                "text": (
                    "La Dame s'affaisse sans un bruit, et son voile se pose sur les "
                    "dalles comme un oiseau abattu. Seul parmi les cierges, vous "
                    "achevez la veillée interrompue tant bien que mal : la cloche des "
                    "morts sonne une fois, et dans la nef au-dessus les visages figés "
                    "se détendent enfin. Quand vous ressortez, la brume s'est levée "
                    "sur Morteroche — les morts reposent, mais plus personne ne les "
                    "veille, et vous emportez le silence du village avec vous."
                ),
                "transitions": {"continue": END_VICTORY},
            },
        },
    },
    "le_val_des_ecorches": {
        # Scenario gore (2026-07-16) : un champ de bataille jamais enseveli, où les
        # morts ne pourrissent pas — quelqu'un les recoud. Énigme finale : LE SANG —
        # l'indice sature le décor (terre rouge qui boit encore, ruisseau qui coule
        # rouge, sol de l'hôpital gorgé et jamais séché).
        "title": "Le Val des Écorchés",
        "tone": "macabre",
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
                    "descendez dans le Val des Écorchés pour comprendre ce qui "
                    "empêche deux armées de dormir — et y mettre fin."
                ),
                "transitions": {"continue": "champ_dossements"},
            },
            "champ_dossements": {
                "type": "narrative",
                "text": (
                    "Le fond du val est un champ d'ossements à perte de brume : "
                    "caparaçons rouillés, chariots éventrés, os brisés mêlés à la "
                    "boue. Le sol lui-même est traître — par endroits, la terre "
                    "s'ouvre sur des poches de charnier où l'on s'enfonce jusqu'à la "
                    "taille. Chaque pas se choisit, entre la rouille qui coupe et la "
                    "boue rouge qui aspire."
                ),
                "resolution": "jugement",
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
                "transitions": {"continue": "ecorche_embuscade"},
            },
            "ecorche": {
                "type": "combat",
                "enemy_key": "ecorche_errant",
                "intro_override": (
                    "Au milieu du champ, un tumulus de chairs se dresse lentement à "
                    "votre approche : un écorché errant, patchwork d'hommes sans peau "
                    "où les uniformes des deux armées sont cousus à même les muscles "
                    "par un gros fil noir. Une plainte à plusieurs voix sort de ses "
                    "bouches, et il se recroqueville d'instinct, comme pour "
                    "soustraire ses coutures à votre lame."
                ),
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
                "transitions": {"victory": "depouille_ecorche", "flee": END_FLEE},
            },
            "depouille_ecorche": {
                "type": "enigme",
                "text": (
                    "L'écorché s'est affaissé en un fatras de chairs et d'uniformes "
                    "mêlés. Au cœur de l'amas, un officier est resté presque entier, "
                    "son uniforme à galons cousu aux chairs voisines — quelque chose "
                    "de métallique luit à son cou. Plus loin, la brume s'ouvre sur "
                    "les ruines d'un fortin adossé à la falaise : l'ancien hôpital de "
                    "campagne du val."
                ),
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
                    "Un abri d'artillerie effondré vous offre un répit, adossé à la "
                    "falaise. En contrebas coule le ruisseau du val — vingt ans après "
                    "la bataille, son eau court toujours rouge, comme si le val "
                    "saignait encore. Vous reprenez votre souffle au bruit de cette "
                    "eau qui n'a jamais dessoûlé du fer."
                ),
                "restore_fraction": 0.5,
                "transitions": {"continue": "porte_fortin"},
            },
            "porte_fortin": {
                "type": "enigme",
                "text": (
                    "Le fortin de l'hôpital de campagne barre le fond du val, adossé "
                    "à la falaise. Sa porte de fer, marquée du caducée des "
                    "chirurgiens, est verrouillée — de l'intérieur montent un remugle "
                    "de viande et un bruit régulier, comme une mastication. Une "
                    "serrure d'officier attend sa clé, à moins de passer en force."
                ),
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
                            "La porte de fer cède dans un fracas de gonds arrachés "
                            "qui roule contre la falaise — dans la cour, la "
                            "mastication s'arrête net."
                        ),
                    },
                    {
                        "id": "rebrousser_chemin",
                        "match": (
                                "faire demi-tour, revenir sur ses pas vers le "
                                "champ d'ossements — y compris pour aller chercher "
                                "la clé qui manque ou ce qu'on a oublié derrière "
                                "soi"
                            ),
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
                "transitions": {"continue": "depouille_retour"},
            },
            "depouille_retour": {
                "type": "enigme",
                "text": (
                    "L'amas de chairs de l'écorché gît toujours dans la boue rouge, "
                    "l'officier à galons presque entier en son cœur. Derrière vous, "
                    "la porte de fer du fortin attend au fond du val."
                ),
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
                "transitions": {"continue": "porte_fortin"},
            },
            "charognard": {
                "type": "combat",
                "enemy_key": "charognard_des_fosses",
                "intro_override": (
                    "La cour du fortin est un garde-manger : des carcasses pendent à "
                    "des crocs de boucher, triées, entamées. Accroupi au centre, un "
                    "charognard des fosses lève sa gueule pleine vers vous — un "
                    "colosse voûté au cuir gris, dont la panse distendue, tendue à "
                    "craquer comme une outre trop pleine, ballotte sous lui. Il se "
                    "redresse en la tenant haute, hors d'atteinte."
                ),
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
                "transitions": {"victory": "salle_des_blesses", "flee": END_FLEE},
            },
            "salle_des_blesses": {
                "type": "narration",
                # Dernier indice du sang avant l'épreuve : le sol gorge du sang de
                # deux armées, jamais séché. Le bûcher du val est posé ici aussi.
                "text": (
                    "Passé la cour, la grande salle de l'hôpital est intacte — et "
                    "pleine. Sur des rangées de lits de camp reposent les morts des "
                    "deux armées, recousus avec un soin infini : chaque plaie "
                    "refermée, chaque membre rattaché, chaque uniforme réparé. Aucun "
                    "ne pourrit. Sous vos pas, la terre battue est noire et grasse — "
                    "gorgée du sang de deux armées, elle n'a jamais séché. Par les "
                    "fenêtres du fond, on aperçoit le bûcher du val, dressé dans la "
                    "cour arrière, prêt depuis vingt ans, jamais allumé. Au chevet du "
                    "dernier lit, une lampe brûle encore."
                ),
                "transitions": {"continue": "epreuve_de_la_panseuse"},
            },
            "epreuve_de_la_panseuse": {
                "type": "enigme",
                "text": (
                    "Près de la lampe, une haute silhouette se lève de son ouvrage : "
                    "une femme au tablier raidi de sang séché, une aiguille d'os "
                    "entre les doigts, le regard las de qui n'a pas dormi depuis "
                    "vingt ans. 'Je suis la Panseuse des morts, voyageur. J'ai servi "
                    "les deux armées, et je sers encore ce qu'il en reste : nul ne "
                    "touche à mes morts ni au bûcher du val sans répondre à mon "
                    "épreuve. Écoute : je suis la monnaie dont se paient toutes les "
                    "guerres ; je cours sans jambes tant que l'homme vit, et je "
                    "m'arrête avec lui ; ce val m'a bu trois jours et trois nuits, et "
                    "il en est rouge encore. Qui suis-je ? Tu as trois chances.'"
                ),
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
                            "répondre à l'énigme : le sang, le sang versé, le sang "
                            "des soldats ou des armées "
                            "La réponse est valable quelle que soit sa tournure : donnée seule "
                            "(« la trace ») ou enveloppée dans une phrase, y compris à la "
                            "première personne et au passé (« les empreintes que j'ai suivies "
                            "depuis le village ») — c'est ce qu'elle DÉSIGNE qui compte, jamais "
                            "sa formulation."
                        ),
                        "outcome_hint": (
                            "C'est la bonne réponse : le sang, celui-là même qui a "
                            "rougi la terre du val, teint son ruisseau et gorge le "
                            "sol de l'hôpital — la monnaie dont les deux armées ont "
                            "payé leur guerre. La Panseuse pose son aiguille et "
                            "incline la tête."
                        ),
                    },
                    {
                        "id": "defier",
                        "match": (
                            "attaquer la panseuse, refuser son épreuve ou tenter "
                            "d'atteindre les morts ou le bûcher sans répondre"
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
                    "bûcher du val. 'Tu connais le prix : tu n'es pas venu piller. "
                    "Aide-moi à solder les comptes.' Ensemble, vous portez la flamme "
                    "au bûcher, et les morts des deux armées brûlent enfin — "
                    "recousus, entiers, en uniforme. La Panseuse monte veiller au "
                    "milieu d'eux, droite dans les flammes, et le val, pour la "
                    "première fois en vingt ans, se tait."
                ),
                "transitions": {"continue": END_VICTORY},
            },
            "epilogue_combat": {
                "type": "narration",
                "text": (
                    "La Panseuse s'affaisse entre les lits de camp, son aiguille d'os "
                    "encore aux doigts, et son tablier raidi se fend enfin comme une "
                    "vieille écorce. Vous portez seul la flamme au bûcher du val : "
                    "les morts des deux armées brûlent, recousus et entiers, et la "
                    "fumée couvre le vallon des jours durant. Le val se tait enfin — "
                    "mais vous aurez brûlé avec eux la seule âme qui les a soignés "
                    "jusqu'au bout."
                ),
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
        "title": "La Ruse du Gobelin",
        "tone": "aventureux",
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
                            "laisse derrière lui "
                            "La réponse est valable quelle que soit sa tournure : donnée seule "
                            "(« la trace ») ou enveloppée dans une phrase, y compris à la "
                            "première personne et au passé (« les empreintes que j'ai suivies "
                            "depuis le village ») — c'est ce qu'elle DÉSIGNE qui compte, jamais "
                            "sa formulation."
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
        "title": "Le Vaisseau Fantôme",
        "tone": "clinique",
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
                "reward": {"resource": "stamina", "amount": 15},
                "penalty": {"amount": 10},
                "transitions": {"REUSSITE": "patrouille_du_drone", "PARTIEL": "patrouille_du_drone", "ECHEC": "patrouille_du_drone"},
            },
            "patrouille_du_drone": {
                "type": "combat",
                "enemy_key": "drone_de_maintenance",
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
                            "fond "
                            "La réponse est valable quelle que soit sa tournure : donnée seule "
                            "(« la trace ») ou enveloppée dans une phrase, y compris à la "
                            "première personne et au passé (« les empreintes que j'ai suivies "
                            "depuis le village ») — c'est ce qu'elle DÉSIGNE qui compte, jamais "
                            "sa formulation."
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
                "transitions": {"continue": END_VICTORY},
            },
        },
    },
    "le_guichet_des_ames_en_souffrance": {
        # Premier scénario du ton COMIQUE (§1.14ter), sur le modèle du pont :
        # 9 scènes, un combat intermédiaire, une épreuve à 3 essais, un boss
        # évitable, deux épilogues. L'énigme finale porte sur L'ATTENTE —
        # l'indice est dans tout le décor : la file qui commence à trois lieues
        # de la ville, les bancs où des squelettes tiennent encore leur ticket,
        # le panneau du temps d'attente estimé, le troll qui attend sa pause
        # depuis mille deux cents ans, et l'énoncé même de l'épreuve (« VOUS
        # VENEZ DE PASSER LA JOURNÉE EN SA COMPAGNIE »).
        # Règle de ton : le comique naît du SÉRIEUX des personnages — le troll
        # et la Mort font leur travail avec une dignité absolue, et c'est
        # l'administration qui est absurde, jamais eux.
        "title": "Le Guichet des Âmes en Souffrance",
        "tone": "comique",
        "start": "intro",
        "scenes": {
            "intro": {
                "type": "narration",
                # Premier indice de l'énigme : le délai, l'ancienneté de la
                # lettre, et le fait que tout le monde ici attend.
                "text": (
                    "La lettre est arrivée un mardi, sur papier officiel, avec "
                    "deux tampons et une faute d'orthographe à votre nom : le "
                    "Bureau du Recensement des Vivants et Assimilés de Fangecourt "
                    "a le regret de vous informer de votre décès, survenu il y a "
                    "trois semaines. Vos biens sont gelés, votre maison en cours "
                    "de réattribution, et vos condoléances vous ont été adressées "
                    "d'office. Un encadré précise que toute contestation doit "
                    "être déposée en personne, guichet 14, dans un délai qui a "
                    "commencé à courir le jour de l'envoi. Vous êtes parti le "
                    "matin même. La route de Fangecourt descend entre les "
                    "collines, et depuis trois lieues déjà, elle est encombrée de "
                    "gens qui ne bougent pas."
                ),
                "transitions": {"continue": "route_de_fangecourt"},
            },
            "route_de_fangecourt": {
                "type": "narrative",
                # Deuxième indice : la file elle-même, et ce qu'elle coûte.
                "text": (
                    "Ce n'est pas un embouteillage, c'est une institution. La file "
                    "s'étire jusqu'aux portes de la ville, avec ses marchands "
                    "ambulants, ses enfants nés dedans et ses trois auberges "
                    "bâties le long de la queue pour ceux qui font la queue. Un "
                    "vieillard vous explique avec fierté qu'il n'a jamais quitté "
                    "sa place depuis la mort de son père, lequel tenait le rang "
                    "avant lui. Le guichet 14 ferme dans la journée, votre délai "
                    "court, et il va falloir trouver une manière d'avancer que la "
                    "file n'ait pas déjà prévue."
                ),
                "resolution": "jugement",
                "reward": {"resource": "stamina", "amount": 15},
                "penalty": {"amount": 10},
                "transitions": {
                    "REUSSITE": "peage",
                    "PARTIEL": "peage",
                    "ECHEC": "peage_embuscade",
                },
            },
            "peage": {
                "type": "combat",
                "enemy_key": "troll_du_peage",
                # L'override porte le tell du finisher (montre, fiche de
                # pointage, convention collective) — règle §1.7bis.
                "intro_override": (
                    "Vous parvenez aux portes, et les portes ont un péage. Le "
                    "préposé se déplie de sa guérite — deux mètres de granit en "
                    "tablier réglementaire — et consulte le registre des entrées "
                    "avec application. « TARIF ENTRÉE PIÉTON : QUATRE SOUS. TARIF "
                    "ENTRÉE DÉFUNT : GRATUIT, MAIS SORTIE INTERDITE. » Vous "
                    "expliquez que justement, c'est une erreur. Il hoche la tête "
                    "avec une compassion sincère, jette un œil à la montre à "
                    "gousset pendue à son cou, puis à la fiche de pointage "
                    "accrochée à sa ceinture, et empoigne sa massue à regret : "
                    "« ALORS C'EST LA PROCÉDURE 12. JE SUIS DÉSOLÉ. CE N'EST PAS "
                    "MOI, C'EST LE RÈGLEMENT. »"
                ),
                "transitions": {"victory": "couloir_des_guichets", "flee": END_FLEE},
            },
            "peage_embuscade": {
                "type": "combat",
                "enemy_key": "troll_du_peage",
                # Même ennemi, arrivée par le mauvais côté : l'override porte
                # aussi le tell du finisher (§1.7bis).
                "intro_override": (
                    "Vous tentez de contourner la file par un sentier de "
                    "chèvres — comme, apparemment, tout le monde depuis quatre "
                    "siècles, puisqu'un panneau réglementaire vous y attend au "
                    "détour du rocher. Le préposé au péage est assis dessous, sa "
                    "montre à gousset ouverte dans une main, sa fiche de pointage "
                    "dans l'autre, avec l'air de quelqu'un qui a compté combien de "
                    "temps vous alliez mettre. « CONTOURNEMENT DE POSTE DE PÉAGE, "
                    "ARTICLE 9. » Il se lève en époussetant son tablier. « JE VAIS "
                    "DEVOIR VERBALISER. AVEC LA MASSUE, MALHEUREUSEMENT : LE "
                    "CARNET À SOUCHES EST EN RUPTURE DEPUIS L'AUTOMNE. »"
                ),
                "transitions": {"victory": "couloir_des_guichets", "flee": END_FLEE},
            },
            "couloir_des_guichets": {
                "type": "narration",
                # Troisième indice, le plus dense : les bancs, les tickets, le
                # panneau du temps d'attente. Tout dit l'attente sans la nommer
                # comme réponse.
                "text": (
                    "Le Bureau du Recensement des Vivants et Assimilés occupe un "
                    "bâtiment conçu par quelqu'un qui aimait les couloirs. On vous "
                    "remet un ticket, le numéro 4 812, et l'on vous indique les "
                    "bancs. Sur les bancs, il y a du monde. Il y a même beaucoup "
                    "de monde, et une partie de ce monde ne s'est pas levée depuis "
                    "très longtemps : des silhouettes assises, tassées contre le "
                    "mur, tenant encore leur ticket entre des doigts qui n'ont "
                    "plus de quoi le tenir. Au-dessus du comptoir, un panneau "
                    "peint à la main annonce TEMPS D'ATTENTE ESTIMÉ : QUARANTE "
                    "ANS, et, dessous, en plus petit : NOUS VOUS REMERCIONS DE "
                    "VOTRE PATIENCE. Les guichets 1 à 13 sont fermés. Le guichet "
                    "14, tout au bout, ne l'est pas."
                ),
                "transitions": {"continue": "guichet_de_la_mort"},
            },
            "guichet_de_la_mort": {
                "type": "enigme",
                # Dernier indice, dans l'énoncé même : « VOUS VENEZ DE PASSER LA
                # JOURNÉE EN SA COMPAGNIE ».
                "text": (
                    "Au guichet 14, la silhouette est très grande, très noire, et "
                    "sa robe ne bouge pas dans les courants d'air. Une faux est "
                    "appuyée contre le classeur, à côté d'un mug ébréché portant "
                    "la mention MEILLEUR EMPLOYÉ DU MOIS. Elle lit votre dossier "
                    "avec une attention polie. « ERREUR DE SAISIE, dit-elle "
                    "enfin. VOUS ÊTES VIVANT. J'EN SUIS SINCÈREMENT DÉSOLÉ : LA "
                    "PLUME A RIPÉ, CELA ARRIVE. » Elle repose le dossier. « JE "
                    "PEUX RECTIFIER. MAIS LE RÈGLEMENT DEMANDE UNE PREUVE QUE "
                    "VOUS AVEZ BIEN VÉCU AUJOURD'HUI, ET JE SUIS TENU AU "
                    "RÈGLEMENT COMME VOUS L'ÊTES À LA FILE. » Les deux points de "
                    "lumière bleue se lèvent vers vous. « ÉCOUTEZ. ELLE NE PORTE "
                    "AUCUNE LAME, ET POURTANT ELLE A VIDÉ CES BANCS AVANT MOI. "
                    "ELLE NE FIGURE SUR AUCUN REGISTRE, ET C'EST ELLE QUI LES "
                    "REMPLIT. ON NE MEURT PAS D'ELLE, DIT-ON — ET POURTANT VOUS "
                    "EN ÊTES TOUS MORTS UN PEU. VOUS VENEZ DE PASSER LA JOURNÉE "
                    "EN SA COMPAGNIE. QU'EST-CE ? » Un temps. « VOUS AVEZ TROIS "
                    "RÉPONSES. C'EST LE FORMULAIRE QUI L'EXIGE, PAS MOI. »"
                ),
                "max_attempts": 3,
                # Garde anti-fuite déterministe (§1.13) : le vocabulaire de
                # l'attente est PARTOUT dans ce scénario (file, queue, bancs,
                # patience) — le narrateur peut le lâcher en racontant la scène,
                # exactement comme « la trace » dans la_ruse_du_gobelin.
                "solution_words": ["attend", "attent", "queue", "patient", "file"],
                "riddle_master": (
                    "la Mort de service, préposée au guichet 14 du Bureau du "
                    "Recensement des Vivants et Assimilés. Parle en petites "
                    "capitales, d'une voix grave qui n'emprunte pas l'air pour "
                    "arriver. Courtoise, jamais moqueuse, sincèrement navrée des "
                    "désagréments administratifs ; elle trouve ce formulaire aussi "
                    "absurde que vous et le remplit quand même, parce que c'est "
                    "son office. Elle prend au sérieux chaque réponse, même "
                    "mauvaise, et la commente comme un fonctionnaire consciencieux "
                    "qui aurait aimé pouvoir la valider."
                ),
                "no_match_hint": (
                    "La réponse ne convient pas. La Mort note quelque chose dans "
                    "la marge du dossier, sans hâte, et repose sa plume bien "
                    "droite à côté du buvard."
                ),
                "failure_hint": (
                    "C'était la troisième et dernière réponse. La Mort referme le "
                    "dossier avec un soin infini, repose son mug hors de portée, "
                    "et prend la faux appuyée contre le classeur — sans hâte, sans "
                    "colère, comme on décroche un outil dont on se serait bien "
                    "passé aujourd'hui."
                ),
                "triggers": [
                    {
                        "id": "bonne_reponse",
                        "match": (
                            "répondre à l'énigme : l'attente, attendre, la file "
                            "d'attente, la queue, le temps passé à patienter, le "
                            "temps perdu à attendre son tour. La réponse doit "
                            "désigner le FAIT D'ATTENDRE ou la file elle-même — "
                            "des concepts voisins mais distincts comme l'ennui, "
                            "le temps en général, la vieillesse, la paperasse, la "
                            "bureaucratie ou l'administration ne conviennent PAS "
                            "La réponse est valable quelle que soit sa tournure : donnée seule "
                            "(« la trace ») ou enveloppée dans une phrase, y compris à la "
                            "première personne et au passé (« les empreintes que j'ai suivies "
                            "depuis le village ») — c'est ce qu'elle DÉSIGNE qui compte, jamais "
                            "sa formulation."
                        ),
                        "outcome_hint": (
                            "C'est la bonne réponse : l'attente — celle de la file "
                            "longue de trois lieues, celle des bancs où l'on "
                            "tient encore son ticket, celle du troll qui attend sa "
                            "pause depuis mille deux cents ans, celle que le "
                            "joueur vient de vivre toute la journée. La Mort "
                            "trempe sa plume et rectifie le registre."
                        ),
                    },
                    {
                        "id": "defier",
                        "match": (
                            "attaquer la Mort, refuser de répondre à l'épreuve, "
                            "ou tenter de rectifier soi-même le registre en "
                            "saisissant le dossier ou la plume"
                        ),
                        "outcome_hint": (
                            "Le joueur refuse la procédure : la Mort repose son "
                            "mug hors de portée, décroche la faux appuyée contre "
                            "le classeur, et se met en garde sans la moindre "
                            "colère — elle a de la paperasse pour ce cas de "
                            "figure aussi."
                        ),
                    },
                ],
                "transitions": {
                    "bonne_reponse": "epilogue_sagesse",
                    "defier": "mort_combat",
                    "ECHEC_FINAL": "mort_combat",
                },
            },
            "mort_combat": {
                "type": "combat",
                "enemy_key": "la_mort_de_service",
                # L'override porte le tell d'inébranlabilité du boss (rien à
                # entamer sous la robe), comme le gardien du pont et l'Ancien.
                "intro_override": (
                    "La Mort contourne le guichet 14, et le guichet 14 paraît "
                    "soudain très petit. « POUR INFORMATION, dit-elle en levant la "
                    "faux, CECI EST UNE PROCÉDURE CONTRADICTOIRE, PAS UNE "
                    "SANCTION. VOUS AVEZ LE DROIT DE VOUS DÉFENDRE JUSQU'À "
                    "L'EXPIRATION DU DÉLAI. » Les deux points bleus s'inclinent "
                    "poliment. « JE VOUS LE SOUHAITE SINCÈREMENT. » Sous la robe "
                    "qui ne bouge toujours pas dans les courants d'air, il n'y a "
                    "rien à entamer, aucune faille où viser : seul le temps peut "
                    "clore cette affaire."
                ),
                "transitions": {"victory": "epilogue_combat", "flee": END_FLEE},
            },
            "epilogue_sagesse": {
                "type": "narration",
                # Parole de sagesse : le comique tourne au grave sans se renier.
                # Aucun secret de bestiaire (retour utilisateur du 2026-07-15).
                "text": (
                    "« L'ATTENTE, confirme la Mort. C'EST LA RÉPONSE. » La plume "
                    "gratte, un tampon tombe, et quelque part dans le bâtiment un "
                    "registre vous rend votre nom. Elle vous tend le formulaire "
                    "B-12 contresigné, et vous regarde un instant de plus que "
                    "nécessaire. « JE PRENDS TOUT LE MONDE UNE FOIS, dit-elle "
                    "sans aucune menace. C'EST MON TRAVAIL, ET JE LE FAIS BIEN. "
                    "MAIS CEUX QUI SONT SUR CES BANCS, JE NE LES AI PAS PRIS : "
                    "ILS SE SONT DONNÉS EN PETITES PARTS, UN APRÈS-MIDI À LA "
                    "FOIS, EN ATTENDANT QUE LEUR VIE COMMENCE. » Elle repose sa "
                    "plume bien droite à côté du buvard. « VOUS AVEZ ENCORE "
                    "BEAUCOUP DE JOURS. NE ME LES DONNEZ PAS PAR AVANCE. » "
                    "Dehors, la file n'a pas avancé d'un pas ; vous, si."
                ),
                "transitions": {"continue": END_VICTORY},
            },
            "epilogue_combat": {
                "type": "narration",
                # Victoire mécanique, mais on ne « tue » pas la Mort : le délai
                # expire, le dossier est classé — cohérent avec sa personality.
                "text": (
                    "Quelque part au-dessus de vous, une horloge administrative "
                    "sonne, et la Mort s'arrête net au milieu d'un geste. Elle "
                    "abaisse la faux, consulte le dossier, puis l'horloge, avec "
                    "l'air de quelqu'un qui vérifie une addition. « DÉLAI EXPIRÉ. "
                    "L'AFFAIRE EST CLASSÉE SANS SUITE. » Elle appose un tampon "
                    "sur le formulaire B-12 et vous le tend, sans la moindre "
                    "rancune ; puis elle range sa faux contre le classeur et "
                    "récupère son mug. « VOUS VOUS ÊTES BIEN DÉFENDU. C'EST NOTÉ "
                    "AU DOSSIER. » En repassant devant les bancs, vous remarquez "
                    "le petit rectangle de carton glissé entre les pages de votre "
                    "formulaire : une convocation, guichet 14, dans quarante ans. "
                    "Le service, au moins, est ponctuel."
                ),
                "transitions": {"continue": END_VICTORY},
            },
        },
    },
}


# Garde-fou de cohérence (au chargement du module) : tout scénario doit déclarer un ton
# connu. Un ton oublié passerait sinon inaperçu — le scénario serait narré au registre
# par défaut sans que rien ne le signale.
for _key, _scen in SCENARIOS.items():
    if _scen.get("tone") not in TONES:
        raise ValueError(
            f"Scénario '{_key}' : ton manquant ou inconnu ({_scen.get('tone')!r}). "
            f"Tons disponibles : {', '.join(TONES)}"
        )


# ─── Scénarios écrits dans un fichier Markdown (2026-08-17, §1.1ter) ──────────
# `SCENARIOS` est consommé comme un dict ordinaire par app.py et main.py : un scénario
# venu d'un fichier s'y greffe sans qu'un seul consommateur ait à le savoir. Les
# fichiers vivent dans `scenarios/` ; leur miroir anglais est repris par translations.py
# (SCENARIOS_EXTERNES_EN), qui importe ce module — d'où le sens de la dépendance.
#
# Un fichier invalide est ÉCARTÉ, jamais fatal : le jeu démarre avec les autres, et
# l'anomalie est écrite sur la sortie d'erreur. Le contrôle complet, situé (fichier,
# ligne, scène), est `python3 scenario_md.py`.
from scenario_md import charger_dossier as _charger_dossier  # noqa: E402

# Les scénarios écrits ICI, figés avant le chargement : c'est à eux que se compare un
# fichier, jamais à `SCENARIOS` qui s'enrichit juste après (sans quoi un second
# chargement écarterait les fichiers déjà en place, se prenant lui-même pour le cœur).
SCENARIOS_DU_CODE = frozenset(SCENARIOS)

_charge = _charger_dossier()

# Un fichier ne peut pas prendre la place d'un scénario du cœur : sans cette garde, un
# `.md` déposé avec la clé `lembuscade_du_pont` remplacerait silencieusement le pont.
for _cle in sorted(set(_charge.scenarios) & SCENARIOS_DU_CODE):
    _charge.retirer(_cle)
    _charge.anomalies.append(
        f"scenarios/{_cle}.md : la clé « {_cle} » est déjà celle d'un scénario du code — "
        "fichier écarté (choisissez une autre clé)."
    )

SCENARIOS_EXTERNES = set(_charge.scenarios)
SCENARIOS_EXTERNES_EN = _charge.scenarios_en
SCENARIOS.update(_charge.scenarios)

# Les créatures qu'un fichier amène (§1.1ter, lot 3) rejoignent le bestiaire du jeu :
# `make_enemy` et le combat les instancient par le même chemin que celles du code, qui
# ignore leur origine. La garde des clés est en amont (`scenario_md.valider`) : une
# fiche ne peut pas écraser une fiche de bestiaire.py.
import bestiaire as _bestiaire  # noqa: E402

BESTIAIRE_EXTERNE = set(_charge.bestiaire)
BESTIAIRE_EXTERNE_EN = _charge.bestiaire_en
_bestiaire.BESTIARY.update(_charge.bestiaire)

if _charge.anomalies:
    import sys as _sys

    print(f"\n[scenarios/] {len(_charge.anomalies)} anomalie(s) — scénario(s) écarté(s) :",
          file=_sys.stderr)
    for _anomalie in _charge.anomalies:
        print(_anomalie, file=_sys.stderr)
    print("Contrôle complet : python3 scenario_md.py\n", file=_sys.stderr)
