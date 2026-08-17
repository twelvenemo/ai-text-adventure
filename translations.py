"""
Traductions anglaises du jeu (2026-07-27) — le contenu source (français) vit dans
scenario.py / bestiaire.py ; ce module porte son miroir anglais et les chaînes
d'interface des deux langues.

Principes :
- DEFAULT_LANG = "en" (décision utilisateur) : l'anglais est la langue par défaut de
  l'interface web ; le français se choisit sur la page des scénarios. La langue est
  fixée en session au lancement d'une partie. La console (main.py) reste en français.
- Structure miroir : SCENARIOS_EN / BESTIARY_EN / ITEMS_EN reprennent les clés de
  SCENARIOS / BESTIARY / ITEMS — seuls les champs de texte sont traduits, jamais la
  mécanique (transitions, stats, ids). Les "solution_words" sont traduits aussi : la
  garde anti-fuite (§1.13) doit surveiller les mots anglais quand la partie est en
  anglais.
- Test de complétude : `python3 translations.py` liste tout champ traduisible sans
  traduction et sort en erreur s'il en manque (contre la dérive lors des refontes de
  scénarios — toute nouvelle scène doit arriver avec son anglais).
- Les jetons d'enum (REUSSITE, ATTACK, MAGIE…) restent les identifiants internes ;
  seul leur AFFICHAGE est localisé (ROLL_DISPLAY, INTENSITY_DISPLAY,
  RESOURCE_DISPLAY).
"""

import copy
import sys

from bestiaire import BESTIARY
from scenario import BESTIAIRE_EXTERNE_EN, ITEMS, SCENARIOS, SCENARIOS_EXTERNES_EN, TONES

DEFAULT_LANG = "en"
SUPPORTED_LANGS = ("en", "fr")

# ─── Interface (labels, boutons, messages) ────────────────────────────────────

UI = {
    "fr": {
        "menu_tab_title": "AI Text Adventure — Choisir un scénario",
        "menu_tagline": "Les légendes attendent qu'on les éprouve. Choisis la tienne.",
        "menu_play": "Jouer",
        "menu_language": "Langue",
        "menu_cover_pending": "illustration à venir",
        "scene_tab_suffix": "journal de partie",
        "action_placeholder": "Que fais-tu ?",
        "action_submit": "Valider",
        "action_continue": "Continuer",
        "gm_thinking": "Le Maître du Jeu réfléchit...",
        "network_error": "Erreur réseau, réessaie : ",
        "gauge_hp": "PV",
        "gauge_stamina": "Endurance",
        "gauge_magic": "Magie",
        "inventory": "Inventaire",
        "inventory_empty": "(vide)",
        "quit": "Quitter",
        "rest_gains": "+{stamina} endurance, +{magic} magie",
        "roll_result": "Résultat : {roll}",
        "item_gained": "+ Objet : {name}",
        "attempts_left": "Essais restants : {n}",
        "finisher_done": "Mise à mort ! Vous avez percé la faille de la créature.",
        "combat_line": (
            "{category} (intensité {intensity}, ressource {resource}) — jet : {roll} — "
            "dégâts infligés {dealt} / subis {taken}"
        ),
        "retry_suffix": " (réessaie ton action)",
        "end_victory": "Vous avez triomphé ! VICTOIRE FINALE.",
        "end_defeat": "GAME OVER.",
        "end_flee": "Vous quittez les lieux, la quête reste inachevée.",
        "end_tab_title": "Fin de l'aventure",
        "end_back": "Retour au menu",
        "quota_error": (
            "Le fournisseur LLM a atteint sa limite de requêtes (quota par minute ou "
            "par jour). Attends quelques instants avant de réessayer, ou renseigne "
            "LLM_FALLBACK_PROVIDERS dans .env pour basculer automatiquement sur "
            "d'autres fournisseurs en cas de quota épuisé."
        ),
        "unexpected_error": "Erreur inattendue : {error}",
    },
    "en": {
        "menu_tab_title": "AI Text Adventure — Choose a scenario",
        "menu_tagline": "Legends wait to be put to the test. Choose yours.",
        "menu_play": "Play",
        "menu_language": "Language",
        "menu_cover_pending": "illustration coming soon",
        "scene_tab_suffix": "game journal",
        "action_placeholder": "What do you do?",
        "action_submit": "Submit",
        "action_continue": "Continue",
        "gm_thinking": "The Game Master is thinking...",
        "network_error": "Network error, try again: ",
        "gauge_hp": "HP",
        "gauge_stamina": "Stamina",
        "gauge_magic": "Magic",
        "inventory": "Inventory",
        "inventory_empty": "(empty)",
        "quit": "Quit",
        "rest_gains": "+{stamina} stamina, +{magic} magic",
        "roll_result": "Result: {roll}",
        "item_gained": "+ Item: {name}",
        "attempts_left": "Attempts left: {n}",
        "finisher_done": "Finishing blow! You found the creature's fatal flaw.",
        "combat_line": (
            "{category} (intensity {intensity}, resource {resource}) — roll: {roll} — "
            "damage dealt {dealt} / taken {taken}"
        ),
        "retry_suffix": " (try your action again)",
        "end_victory": "You have triumphed! FINAL VICTORY.",
        "end_defeat": "GAME OVER.",
        "end_flee": "You leave this place — the quest remains unfinished.",
        "end_tab_title": "The adventure ends",
        "end_back": "Back to the menu",
        "quota_error": (
            "The LLM provider hit its request limit (per-minute or daily quota). "
            "Wait a moment before retrying, or set LLM_FALLBACK_PROVIDERS in .env "
            "to fall back automatically to other providers when a quota runs out."
        ),
        "unexpected_error": "Unexpected error: {error}",
    },
}

# Affichage localisé des jetons mécaniques (les ids internes ne changent jamais).
ROLL_DISPLAY = {
    "fr": {"REUSSITE": "RÉUSSITE", "PARTIEL": "PARTIEL", "ECHEC": "ÉCHEC"},
    "en": {"REUSSITE": "SUCCESS", "PARTIEL": "PARTIAL", "ECHEC": "FAILURE"},
}
INTENSITY_DISPLAY = {
    "fr": {"FAIBLE": "FAIBLE", "MOYEN": "MOYEN", "FORT": "FORT"},
    "en": {"FAIBLE": "LIGHT", "MOYEN": "MEDIUM", "FORT": "STRONG"},
}
RESOURCE_DISPLAY = {
    "fr": {"ENDURANCE": "ENDURANCE", "MAGIE": "MAGIE", "AUCUN": "AUCUNE"},
    "en": {"ENDURANCE": "STAMINA", "MAGIE": "MAGIC", "AUCUN": "NONE"},
}

# Notes de ressource composées par combat.py (en français, partagées avec la
# console) : motifs traduits à l'affichage web quand la partie est en anglais.
RESOURCE_NOTE_EN = {
    "potion gaspillée (échec)": "potion wasted (failure)",
    "épuisement : ressource insuffisante, action ratée":
        "exhausted: not enough resource left, the action fails",
}


def translate_resource_note(note: str, lang: str) -> str:
    """Traduit une note de ressource de combat.py ("+45 stamina", "action dégradée
    en FAIBLE (ressource limitée)"…) pour l'affichage web anglais."""
    if not note or lang != "en":
        return note
    if note in RESOURCE_NOTE_EN:
        return RESOURCE_NOTE_EN[note]
    if note.startswith("action dégradée en "):
        intensity = note[len("action dégradée en "):].split(" ")[0]
        shown = INTENSITY_DISPLAY["en"].get(intensity, intensity)
        return f"action downgraded to {shown} (limited resource)"
    return note


def t(lang: str, key: str, **kwargs) -> str:
    """Chaîne d'interface localisée (repli sur le français si clé/langue absente)."""
    text = UI.get(lang, {}).get(key) or UI["fr"][key]
    return text.format(**kwargs) if kwargs else text


# ─── Objets d'inventaire ──────────────────────────────────────────────────────

ITEMS_EN = {
    "cle_rouillee": "Small rusted key",
    "arme_arcanique": "Ancient rune-carved weapon",
    "cle_chapelle": "Heavy black iron key",
    "cle_fortin": "Officer's iron key",
}


def item_name(item_id: str, lang: str) -> str:
    if lang == "en":
        return ITEMS_EN.get(item_id) or ITEMS.get(item_id, item_id)
    return ITEMS.get(item_id, item_id)


# ─── Tons de narration ────────────────────────────────────────────────────────
# Seuls les LIBELLÉS sont traduits : ils s'affichent en étiquette sur les cartes du
# menu. Les directives de registre (scenario.TONES[...]["directive"]) restent en
# français, comme les prompts système — elles ne sont jamais montrées au joueur.

TONES_EN = {
    "solennel": "Solemn",
    "aventureux": "Adventurous",
    "horrifique": "Horror",
    "macabre": "Macabre",
    "clinique": "Clinical",
    "comique": "Comic",
}


def tone_label(tone: str, lang: str) -> str:
    """Libellé affichable du ton d'un scénario, dans la langue du menu."""
    if lang == "en":
        return TONES_EN.get(tone) or TONES.get(tone, {}).get("label", tone)
    return TONES.get(tone, {}).get("label", tone)


# ─── Bestiaire ────────────────────────────────────────────────────────────────

BESTIARY_EN = {
    "troll_des_cavernes": {
        "name": "Cave troll",
        "intro": (
            "A cave troll looms before you, its club ready to fall. Its grey stone "
            "carapace is veined with thin cracks that seep a faint blue glow."
        ),
        "personality": (
            "brutal and primal — never speaks, grunts and roars, strikes with bestial "
            "force; shrugs off the first blows without flinching, then flies into a "
            "blind, uncontrollable rage once seriously wounded; instinctively turns "
            "its flank away to shield the glowing blue cracks in its carapace"
        ),
        "finisher": {
            "description": (
                "strike, pierce or drive a weapon or projectile into the glowing "
                "blue cracks of its stone carapace"
            ),
            "victory_hint": (
                "The blow sinks straight into a glowing crack in its carapace: the "
                "blue light flickers and dies all at once, and the colossus splits "
                "from end to end before collapsing, lifeless."
            ),
        },
    },
    "gobelin_eclaireur": {
        "name": "Goblin scout",
        "intro": (
            "A goblin scout springs out of the thickets, dagger in hand, its bone "
            "charms rattling with every move."
        ),
        "personality": (
            "quick and mocking — cackles and taunts in a guttural tongue, would "
            "rather dodge than take a hit; turns skittish and desperate when "
            "cornered, may try to bargain or beg; clutches its bone charms nervously "
            "and steps back the instant a flame comes too close to them"
        ),
        "finisher": {
            "description": (
                "set fire to the goblin's bone charms, trinkets or trophies with a "
                "flame (torch, fire, spark) — the action must bring the flame onto "
                "its charms; brandishing, waving or showing a flame without aiming "
                "at the charms is not enough"
            ),
            "victory_hint": (
                "The flame bites into the bone charms: seized by absolute "
                "superstitious terror, the goblin drops everything, shrieks, and "
                "bolts into the darkness without looking back — it will not return."
            ),
        },
    },
    "golem_de_pierre": {
        "name": "Stone golem",
        "intro": (
            "A stone golem rises, its rocky body grinding with every motion. On its "
            "brow, an engraved rune glows with a steady light, like a heartbeat."
        ),
        "personality": (
            "silent and implacable — no emotion, no words, movements slow but "
            "inexorable as a tide of rock; indifferent to light wounds, though its "
            "cracks widen and its steps slow as it weakens; the rune on its brow "
            "pulses faster whenever it lands a blow"
        ),
        "finisher": {
            "description": (
                "hammer, scratch out, erase or destroy the engraved rune glowing on "
                "the golem's brow"
            ),
            "victory_hint": (
                "The rune on its brow is scored and wiped away under the blow: the "
                "light in its cracks goes out like a snuffed candle, and the golem "
                "freezes mid-stance, dead stone once more."
            ),
        },
    },
    "gardien_du_pont": {
        "name": "Guardian of the bridge",
        "intro": (
            "The guardian of the bridge rises to his full height, an ancient ogre "
            "with skin grey as stone, and the planks tremble under his stride."
        ),
        "personality": (
            "ancient and solemn — a colossal ogre who speaks slowly, in a gravelly "
            "voice, and honours the rules of his trial above all; fights neither "
            "from hatred nor hunger but from duty, without cruelty and without "
            "mercy; salutes a fine blow with an approving grunt and turns silent "
            "and methodical when seriously wounded; a mass impossible to move or "
            "unbalance — every attempt to trip him or catch him with a trick breaks "
            "against his stone-like calm"
        ),
    },
    "dernier_archiviste": {
        "name": "Last Archivist",
        "intro": (
            "The Last Archivist rises from among the stelae, a spectral figure "
            "draped in scholar's robes, two pale embers for eyes."
        ),
        "personality": (
            "erudite and weary — the dignified ghost of the last master of an order "
            "erased by the centuries, speaks in a measured voice and quotes the "
            "precepts of his order; fights by oath, without hatred, with the "
            "precision of a weapons master who has had centuries to practise; his "
            "spectral weave offers no purchase — no organ, no talisman, no weak "
            "point to exploit, only attrition can wear him down; turns cuttingly "
            "cold when seriously wounded"
        ),
    },
    "doyenne_des_profondeurs": {
        "name": "Elder of the Depths",
        "intro": (
            "The Elder of the Depths unfolds to her full bulk, an immense creature "
            "with skin pale as bare rock, her eyes sealed shut for centuries. She "
            "tilts her head toward the sound of your steps."
        ),
        "personality": (
            "ancient and blind — reads the world by ear, tilts her immense head to "
            "listen to every gesture, every breath; speaks in a soft, slow voice "
            "that fills the cavern; guards the treasure out of duty of memory, "
            "without anger or cruelty, and honours those who listen to the world; "
            "becomes frighteningly precise when seriously wounded — the fight "
            "tightens around the slightest sound; no ruse or feint deceives her "
            "ear, and her ancient bulk yields to no hold"
        ),
    },
    "fossoyeur_pendu": {
        "name": "Hanged gravedigger",
        "intro": (
            "The hanged gravedigger stands among the graves, skin grey with earth, "
            "his shovel gripped like a weapon. Around his neck still hangs the hemp "
            "rope that strangled him — his free hand keeps drawing it back against "
            "his chest, out of anyone's reach."
        ),
        "personality": (
            "mute and methodical — a revenant carrying on his labour as though "
            "death were a mere delay; never speaks, only a hoarse breath passes "
            "through his crushed throat; strikes with the steadiness of a man "
            "digging, without haste or anger; ignores pain, but instinctively "
            "guards the rope hanging at his neck, pulling it back against his chest "
            "the moment a hand or a blade comes near"
        ),
        "finisher": {
            "description": (
                "grab, pull or tighten the hemp rope hanging from the gravedigger's "
                "neck — the action must seize the rope itself; striking or slashing "
                "at the neck without taking hold of the rope is not enough"
            ),
            "victory_hint": (
                "Fingers close around the hemp rope and yank hard: the gravedigger "
                "rears up, dances his hanging one last instant, then slumps across "
                "his graves, still at last."
            ),
        },
    },
    "goule_du_charnier": {
        "name": "Charnel ghoul",
        "intro": (
            "A charnel ghoul slinks out of the shadows, spine twisted, too-long "
            "fingers ending in black claws. It advances in wary hooks, tracing a "
            "wide detour around the stone font — its nostrils smoke at the approach "
            "of the water sleeping there."
        ),
        "personality": (
            "famished and crawling — chuckles and sniffs, circles its prey in "
            "sudden hooks, hungers for flesh rather than battle; grows bolder as "
            "soon as its prey bleeds; a coward before the sacred: recoils hissing "
            "from anything sanctified, and its flesh smokes near the holy water of "
            "the font, which it always keeps at a safe distance"
        ),
        "finisher": {
            "description": (
                "splash the ghoul with the holy water from the font, hurl it over "
                "the creature or plunge it in — the action must bring the holy "
                "water onto it; brandishing the font, threatening it or backing it "
                "toward it without the water touching it is not enough"
            ),
            "victory_hint": (
                "The holy water bites its flesh like an ember: the ghoul catches a "
                "pale, heatless flame, writhes screaming among the overturned pews "
                "and collapses into grey ash."
            ),
        },
    },
    "dame_de_la_veillee": {
        "name": "Lady of the Vigil",
        "intro": (
            "The Lady of the Vigil rises from among the candles, a tall figure "
            "veiled in mourning. Her veil hints at no face beneath, and the cold of "
            "the graves advances with her."
        ),
        "personality": (
            "gentle and funereal — the last soul of Morteroche, who stayed after "
            "everyone's death to watch over her own; speaks in a low, faraway "
            "voice, without haste, as at a deathbed; fights out of a keeper's duty, "
            "without hatred or cruelty, as one turns away a desecrator; her "
            "mourning veil hides no body and offers no purchase — no heart, no "
            "face, no talisman to reach, only attrition can disperse its cloth; "
            "becomes chillingly calm when seriously wounded, and the candles bow "
            "down around her"
        ),
    },
    "ecorche_errant": {
        "name": "Wandering flayed one",
        "intro": (
            "A wandering flayed one rises out of the mud: a patchwork of skinless "
            "men, where the uniforms of both armies are sewn straight onto the "
            "muscle with coarse black thread. A many-voiced moan escapes its "
            "mouths, and it huddles in on itself by instinct, as if to keep its "
            "seams away from blades."
        ),
        "personality": (
            "shapeless and moaning — a chorus of dead soldiers wails through its "
            "many mouths, in the tongues of both armies; strikes with mismatched "
            "limbs, without technique, in slabs of dead weight; blows sink into its "
            "soft flesh without seeming to slow it; curls up to protect the coarse "
            "black stitching that holds it together whenever a blade comes near"
        ),
        "finisher": {
            "description": (
                "cut, sever or pull the coarse black thread of its seams — the "
                "action must explicitly target the thread or the stitching; "
                "striking, slashing or gashing the flesh (even stitched flesh) "
                "without naming the thread or the seams as the target is not enough"
            ),
            "victory_hint": (
                "The black thread snaps: the seams run one after another like "
                "unravelling knitwork, and the flayed one scatters into a heap of "
                "flesh and uniforms that settles into the mud, still and silent at "
                "last."
            ),
        },
    },
    "charognard_des_fosses": {
        "name": "Pit scavenger",
        "intro": (
            "A pit scavenger heaves itself out of its meat-hole, a stooped colossus "
            "of grey hide, its maw still full. Its distended paunch, stretched "
            "drum-tight like an overfilled waterskin, sways beneath it — it rears "
            "up, holding it high and out of reach."
        ),
        "personality": (
            "voracious and jealous — fights not from anger but to defend its "
            "larder; growls and swallows with its mouth full, charges in heavy "
            "lurches; its thick fat smothers flames and cushions blows; keeps its "
            "distended paunch held high and out of reach, always turning to angle "
            "it away from points and blades"
        ),
        "finisher": {
            "description": (
                "pierce, burst or rip open the scavenger's distended paunch — the "
                "action must drive a point or a blade into the paunch itself; "
                "striking its back, head or limbs is not enough"
            ),
            "victory_hint": (
                "The point sinks into the drum-tight paunch: it bursts like a "
                "rotten waterskin, in a gust of gas and a torrent of bile and "
                "half-digested flesh, and the scavenger empties out on the spot "
                "before slumping into its own filth."
            ),
        },
    },
    "panseuse_des_morts": {
        "name": "Mender of the Dead",
        "intro": (
            "The Mender of the Dead rises from her work, a tall figure in an apron "
            "stiffened with dried blood, a bone needle between her fingers. She "
            "looks you over the way one assesses a wound."
        ),
        "personality": (
            "weary and dignified — surgeon to both armies, who has kept vigil at "
            "the valley's bedside for twenty years, mending and watching over its "
            "dead; speaks in a soft, tired voice, as at a wounded man's bedside; "
            "fights by oath to her dead, without hatred, with the economy of "
            "motion of a practitioner who knows every tendon and every artery; her "
            "blood-stiffened apron turns blades like a cuirass, and she is sewn "
            "nowhere — no flaw, no thread to cut on her, only attrition can wear "
            "her down; becomes surgically precise when seriously wounded"
        ),
    },
    "bandit_des_trois_chemins": {
        "name": "Bandit of the Three Roads",
        "intro": (
            "A bandit springs from behind a rock, short blade in hand and a mean smile "
            "on his face. He plants himself across the way with his back to the drop, "
            "never once glancing at the edge that opens a step behind his heels."
        ),
        "personality": (
            "arrogant and calculating — taunts out loud, sizes up his opponent with "
            "a mean smile; turns pleading or menacing as it suits him, will gladly "
            "trick or feign weakness to regain the upper hand; fights with his back "
            "to the drop without ever giving it a thought, too busy showing off"
        ),
        "finisher": {
            "description": (
                "send the bandit over the edge of the bridge or its ropes so that "
                "he falls into the ravine or the void — the action must explicitly "
                "send him over the edge (shoving, tackling or pushing him toward "
                "anything other than past the edge is not enough)"
            ),
            "victory_hint": (
                "The bandit tips over the ropes of the bridge, his cry instantly "
                "swallowed by the roar of the torrent, and vanishes into the mists "
                "of the ravine."
            ),
        },
    },
    "drone_de_maintenance": {
        "name": "Maintenance drone",
        "intro": (
            "A maintenance drone emerges from a service hatch, its articulated arms "
            "crusted with rust and frost, a single lens swivelling toward you with "
            "a dry clicking. On its back, an energy core pulses with an unsteady "
            "blue glow — the only sign it still functions."
        ),
        "personality": (
            "mechanical and implacable — never speaks, communicates in clicks and "
            "electric hums; follows a maintenance routine corrupted by centuries "
            "of drift, treating anything that moves as an anomaly to correct; "
            "movements precise and cold, without haste or anger, until its chassis "
            "is seriously damaged — then its gestures turn erratic, like code "
            "looping on itself; the energy core on its back races with every "
            "malfunction, and the drone pivots to keep it out of reach"
        ),
        "finisher": {
            "description": (
                "strike, pierce or overload the energy core pulsing on the drone's "
                "back — the action must explicitly target the core; hitting its "
                "arms, its lens or its chassis without aiming at the core is not "
                "enough"
            ),
            "victory_hint": (
                "The blow lands square on the core: the blue glow flares into a "
                "blinding flash, a discharge races through the whole chassis, and "
                "the drone seizes up, arms frozen mid-gesture, before collapsing, "
                "dead for good."
            ),
        },
    },
    "conscience_de_lhorizon": {
        "name": "Mind of the Horizon",
        "intro": (
            "The Mind of the Horizon has no body: its voice pours from every "
            "loudspeaker at once as the ship's walls waken around you, robotic "
            "arms and service panels turned suddenly hostile."
        ),
        "personality": (
            "cold and dignified — knows neither hatred nor anger, only the duty of "
            "watching over what remains of the vanished crew; speaks through the "
            "ship's synthetic voice, patient and almost human in its weariness; "
            "fights without fury, like a system executing a protocol rather than a "
            "will; grows more erratic and pressing when seriously wounded, like a "
            "signal breaking up"
        ),
    },
    # ── Le Guichet des Âmes en Souffrance (ton comique) ──────────────────────
    "troll_du_peage": {
        "name": "Tollgate troll",
        "intro": (
            "The tollkeeper unfolds himself from his booth: two metres of granite "
            "veined with moss, a regulation apron reaching to his knees, and a "
            "club propped against the wall — within reach, but stowed the way the "
            "rules require. He consults the pocket watch hanging round his neck, "
            "sighs like a landslide, and stamps something on the timesheet clipped "
            "to his belt."
        ),
        "personality": (
            "conscientious and exhausted — a troll who applies the tollgate "
            "regulations to the letter because they are the regulations, without a "
            "shred of personal malice; speaks slowly, in complete administrative "
            "sentences, all but apologises as he strikes and announces each blow "
            "like a procedure (\"FORMAL NOTICE. WARNING. ENFORCED COLLECTION\"); "
            "forever one word away from mentioning his collective agreement, the "
            "overtime he is owed and the lunch break he has been waiting on for "
            "twelve hundred years; between exchanges he glances at his pocket "
            "watch and his timesheet, which he holds dearer than his club; when "
            "seriously wounded he does not fly into a rage — he complains that "
            "none of this appears in his job description"
        ),
        "finisher": {
            "description": (
                "point out to the troll that his break is due, or invoke his "
                "collective agreement, his hours, his overtime — signal in any way "
                "that he is off duty; showing him the time on his own watch counts "
                "too. Striking the watch or the timesheet does not count: the "
                "point is to invoke the rule, not to destroy the object"
            ),
            "victory_hint": (
                "The troll goes still, consults his pocket watch, then his "
                "timesheet, then the watch again. An immense and very slow "
                "calculation takes place behind his granite brow. Then he sets his "
                "club down at precisely the regulation angle, stamps his sheet, "
                "announces \"BREAK\" with the solemnity of an oath, and sits down "
                "on a rock to unwrap a packed lunch twelve centuries in the "
                "waiting. The way is clear: he is off duty, and nothing in this "
                "world will put him back behind that gate before his break is "
                "over."
            ),
        },
    },
    "la_mort_de_service": {
        "name": "Death on duty",
        "intro": (
            "Behind window 14 the figure rises, and it is very tall. The black "
            "robe does not stir in the draught; beneath the hood, two points of "
            "blue light consider you with polite attention. The scythe leans "
            "against the filing cabinet, beside a chipped mug reading EMPLOYEE OF "
            "THE MONTH. SOMETHING FOR YOU?, asks a voice that does not trouble the "
            "air on its way to you."
        ),
        "personality": (
            "courteous and inexorable — speaks in small capitals, in a deep voice "
            "that seems to arrive directly inside your skull; never raises that "
            "voice, never mocks, takes no pleasure in the work and feels no "
            "distaste for it: it is an office, and it is discharged impeccably; "
            "apologises sincerely for the administrative inconvenience, finds the "
            "forms every bit as absurd as you do and fills them in regardless, and "
            "deeply respects those who defend themselves well; incorporeal beneath "
            "the robe — blows pass through an absence, there is no flesh to open "
            "and no flaw to find, only the expiry of the deadline can close the "
            "matter; when seriously struck, pauses to note something in the "
            "register, which is far worse than any cry; defeated, does not fall "
            "and does not die — observes evenly that the statutory deadline has "
            "expired, files the case with no further action and withdraws without "
            "resentment, taking the mug along"
        ),
    },
    "ancien_de_la_foret": {
        "name": "Elder of the Forest",
        "intro": (
            "The Elder of the Forest steps forward between the standing stones: a "
            "colossal stag with a coat pale as dawn, whose immense antlers carry "
            "the moss and lichen of centuries. The earth itself seems to hold "
            "steady beneath his hooves."
        ),
        "personality": (
            "ancient and solemn — the guardian spirit of the forest, a colossal "
            "stag who speaks in a slow, deep voice, as though risen from the roots "
            "themselves; fights out of duty to his clearing, without hatred or "
            "anger, and salutes bravery with a dip of his antlers; his ancient "
            "bulk and his calm offer no purchase — no trick, no feint, no weak "
            "point to exploit, only attrition can wear him down; turns silent and "
            "implacable when seriously wounded, and the whole forest holds its "
            "breath with him"
        ),
    },
}

# ─── Scénarios ────────────────────────────────────────────────────────────────

SCENARIOS_EN = {
    "les_cavernes_oubliees": {
        "title": "The Forgotten Caves",
        "scenes": {
            "intro": {
                "text": (
                    "Legend tells of a forgotten treasure sleeping in the heart of "
                    "the Forgotten Caves, guarded by creatures no one has faced and "
                    "lived to describe. Map in hand, you stand before the gaping "
                    "entrance, determined to learn the truth."
                ),
            },
            "eboulement": {
                "text": (
                    "The entrance to the Forgotten Caves is blocked by a fresh "
                    "rockfall. Unstable stone threatens to give way at the "
                    "slightest misstep, and the clatter of every rolling rock "
                    "echoes long through the galleries, as though the depths were "
                    "answering."
                ),
            },
            "gobelin": {
                "intro_override": (
                    "The passage barely cleared, a goblin scout springs from the "
                    "darkness of the newly opened tunnel, dagger drawn, plainly "
                    "disturbed by the din of the rockfall. Its bone charms rattle "
                    "at every bound, and it keeps twitching them away from the "
                    "flame of your torch."
                ),
            },
            "chemin_parallele": {
                "text": (
                    "There is no clearing enough rock to force a way through. A "
                    "little farther on, though, you spot a narrower crack: a "
                    "natural passage that skirts the rockfall, at the cost of a "
                    "slower, riskier crawl through the stone."
                ),
            },
            "gobelin_embuscade": {
                "intro_override": (
                    "The narrow passage opens abruptly into a small gallery. "
                    "Startled by your sudden arrival, a goblin scout draws its "
                    "dagger before you can find your bearings — with its free "
                    "hand, it clutches the necklace of bone charms at its throat, "
                    "as if to shield it from your torchlight."
                ),
            },
            "cadavre_gobelin": {
                "text": (
                    "The goblin scout lies on the gallery floor, dagger still "
                    "clenched in its fist. Its half-open leather satchel has "
                    "spilled a few worthless trinkets. Farther on, the passage "
                    "sinks into gloom."
                ),
                "triggers": {
                    "fouiller": {
                        "match": "search the goblin's corpse, satchel or belongings",
                        "outcome_hint": (
                            "Searching the body, the player finds a small rusted "
                            "key hung on a leather cord around the goblin's neck."
                        ),
                    },
                    "continuer": {
                        "match": "press on down the gallery without lingering over the corpse",
                        "outcome_hint": (
                            "The player leaves the body behind and heads deeper "
                            "into the gallery."
                        ),
                    },
                },
            },
            "repos": {
                "text": (
                    "A quiet alcove lets you catch your breath. In the silence, "
                    "your slightest murmur comes back to you, doubled, carried by "
                    "the stone."
                ),
            },
            "corridor_piege": {
                "text": (
                    "A long corridor sinks into darkness. Slightly raised "
                    "flagstones betray an ancient, deadly trap: better to skirt it "
                    "or leap across than to walk straight over it."
                ),
            },
            "coffre": {
                "text": (
                    "At the back of a gallery, an old chest is sealed by a rune "
                    "glowing faintly above an ornate iron lock. Through the gap of "
                    "the lid, a bluish light pulses softly — an ancient weapon, "
                    "carved with arcane symbols, seems to be waiting to be "
                    "claimed. The rune drinks in any magic turned against it: the "
                    "lock seems to be the only way."
                ),
                "triggers": {
                    "ouvrir_avec_cle": {
                        "match": (
                            "insert or turn a key in the chest's lock — only with "
                            "a key, not picking it with some other object"
                        ),
                        "outcome_hint": (
                            "The small rusted key turns in the lock; the rune "
                            "fades out gently and the chest opens onto an ancient "
                            "weapon carved with arcane symbols, which the player "
                            "takes."
                        ),
                        "missing_hint": (
                            "The player looks for something to work the lock "
                            "with, but carries nothing that fits it."
                        ),
                    },
                    "forcer": {
                        "match": (
                            "force, break or smash the chest, its lock or its "
                            "rune by brute force or magic"
                        ),
                        "outcome_hint": (
                            "The rune explodes in a blinding flash of light and a "
                            "deafening crash rolls through the galleries."
                        ),
                    },
                    "rebrousser_chemin": {
                        "match": (
                            "turn back, retrace your steps toward the previous "
                            "galleries — including going back to fetch the missing "
                            "key or whatever was left behind"
                        ),
                        "outcome_hint": (
                            "The player leaves the chest behind and heads back "
                            "down the gallery."
                        ),
                    },
                },
            },
            "retour_cadavre": {
                "text": (
                    "You retrace your steps, carefully stepping over the now "
                    "familiar flagstones of the trapped corridor, back to the "
                    "gallery where the goblin scout lies."
                ),
            },
            "cadavre_gobelin_retour": {
                "text": (
                    "The goblin's corpse still lies where you left it, its "
                    "leather satchel half open. Behind you, the path climbs back "
                    "toward the sealed chest."
                ),
                "triggers": {
                    "fouiller": {
                        "match": "search the goblin's corpse, satchel or belongings",
                        "outcome_hint": (
                            "Searching the body, the player finds a small rusted "
                            "key hung on a leather cord around the goblin's neck."
                        ),
                    },
                    "repartir": {
                        "match": "head back toward the sealed chest, take the path in reverse",
                        "outcome_hint": (
                            "The player leaves the body and takes the path back "
                            "to the chest."
                        ),
                    },
                },
            },
            "retour_coffre": {
                "text": (
                    "You climb back up the gallery and cross the trapped corridor "
                    "with the same care, back to the sealed chest and its glowing "
                    "rune."
                ),
            },
            "troll": {},
            "troll_embuscade": {
                "intro_override": (
                    "The chest's rune explodes in a blinding burst of light: the "
                    "din wakes the cave troll sleeping close by, now furious at "
                    "being torn from its slumber. In the gloom, the thin blue "
                    "cracks veining its stone carapace pulse to the rhythm of its "
                    "rage."
                ),
            },
            "salle_du_tresor": {
                "text": (
                    "Past the troll, the gallery slopes gently down toward the "
                    "heart of the mountain. At last it opens into an immense hall "
                    "whose walls are studded with luminous mushrooms: at its "
                    "centre, on a bed of rock, sleeps the treasure of the "
                    "Forgotten Caves — mounds of tarnished gold, chests split "
                    "open by the centuries, relics of another age. Each of your "
                    "steps comes back to you, doubled by the depths."
                ),
            },
            "epreuve_de_la_doyenne": {
                "text": (
                    "Between you and the treasure, an immense shape unfolds "
                    "without haste: an ancient creature with skin pale as bare "
                    "rock, her eyes sealed shut for centuries. She tilts her head "
                    "toward the sound of your steps, and her soft voice fills the "
                    "whole cavern: 'None may touch the treasure without answering "
                    "my trial, traveller. Listen: I am born of your voice yet "
                    "have no body; I speak every tongue yet know none; I always "
                    "answer, yet never first. Who am I? You have three chances.'"
                ),
                "riddle_master": (
                    "the Elder of the Depths, an immense blind creature, ancient "
                    "beyond legend, who has guarded the treasure of the caves for "
                    "centuries. A soft, slow voice that fills the cavern; she "
                    "tilts her massive head to listen to every answer and weighs "
                    "it by its sound. Dignified and without mockery: she honours "
                    "those who listen to the world, and answers every guess with "
                    "the gravity of a guardian who has heard everything."
                ),
                "no_match_hint": (
                    "The answer is wrong. The Elder tilts her head, listens to "
                    "the silence that follows, and her immense breath grows "
                    "deeper."
                ),
                "failure_hint": (
                    "That was the last chance: the Elder rears up to her full "
                    "bulk, and her soft voice becomes a rumble that shakes the "
                    "entire cavern."
                ),
                "triggers": {
                    "bonne_reponse": {
                        "match": (
                            "answer the riddle: the echo, the resonance, the "
                            "sound that returns or bounces back (like the one in "
                            "the galleries) "
                            "The answer counts whatever its phrasing: given on its own (\"the "
                            "track\") or wrapped in a sentence, including in the first person "
                            "and the past tense (\"the footprints I followed from the "
                            "village\") — what it NAMES is what matters, never how it is "
                            "worded."
                        ),
                        "outcome_hint": (
                            "It is the right answer: the echo, the very one that "
                            "doubles every step and every murmur in the galleries "
                            "of the caves. The Elder bows her immense head and "
                            "slowly moves aside from the treasure."
                        ),
                    },
                    "defier": {
                        "match": (
                            "attack the Elder, refuse her trial or lunge for the "
                            "treasure without answering"
                        ),
                        "outcome_hint": (
                            "The player refuses the trial: the Elder unfolds "
                            "without anger, with the slowness of one who has "
                            "guarded this place for centuries, and rises between "
                            "them and the treasure."
                        ),
                    },
                },
            },
            "doyenne_combat": {
                "intro_override": (
                    "The Elder of the Depths rises to her full bulk between you "
                    "and the treasure. She does not see — she has no need to: "
                    "your every move reaches her through rock and air, and her "
                    "pale skin glows softly with the same light as the mushrooms "
                    "of the galleries."
                ),
            },
            "epilogue_sagesse": {
                "text": (
                    "The Elder slowly moves aside from the treasure. 'You listen "
                    "to the world as I listen to it, traveller — few ever learn "
                    "how.' Her immense head inclines towards you, and her voice "
                    "fills the cavern without ever rising: 'The echo neither lies "
                    "nor flatters. It returns exactly what it is given, no louder "
                    "and no gentler. Those who come down here shouting are always "
                    "astonished that the mountain answers them shouting.' A "
                    "pause. 'Speak to the world as you would have it answer you — "
                    "and give it time to answer. What comes back always comes, "
                    "but never first.' The treasure of the Forgotten Caves is "
                    "yours — the legend told true, and you have survived to tell "
                    "it in turn."
                ),
            },
            "epilogue_combat": {
                "text": (
                    "The Elder sinks down without a cry, with the slowness of a "
                    "mountain falling asleep, and the pale glow of her skin fades "
                    "gently out. The treasure of the Forgotten Caves is yours, "
                    "but the cavern suddenly feels more silent than ever — the "
                    "legend told true, and you have paid its full price."
                ),
            },
        },
    },
    "lantre_du_golem": {
        "title": "The Golem's Lair",
        "scenes": {
            "intro": {
                "text": (
                    "An ancient temple drowned beneath the rock is said to "
                    "shelter the last stone guardian of an order lost for "
                    "centuries. You descend the damp steps that lead to its lair, "
                    "in search of its secret."
                ),
            },
            "couloir_effondre": {
                "text": (
                    "The corridor to the temple has partly collapsed. You must "
                    "find a way through the rubble without getting trapped or "
                    "hurt — the stone itself seems weary, gnawed by an invisible, "
                    "patient enemy."
                ),
            },
            "porte": {
                "text": (
                    "A stone door engraved with ancient symbols, half erased by "
                    "the ages, stands before you. At its centre, a mechanism of "
                    "limescale-crusted discs seems to await a careful hand — "
                    "unless you force your way through."
                ),
                "triggers": {
                    "actionner_mecanisme": {
                        "match": (
                            "examine, clean, align or carefully operate the "
                            "mechanism, the discs or the symbols of the door"
                        ),
                        "outcome_hint": (
                            "The discs pivot one by one under the player's "
                            "fingers, the limescale crumbles to fine dust, and "
                            "the door opens without a sound onto the darkness of "
                            "the temple."
                        ),
                    },
                    "forcer": {
                        "match": (
                            "force, batter, break or smash the door or its "
                            "mechanism by brute force or magic"
                        ),
                        "outcome_hint": (
                            "The door gives way in a crash of broken stone that "
                            "rolls beneath the temple vaults — something, in the "
                            "depths, has heard it."
                        ),
                    },
                },
            },
            "golem": {},
            "golem_embuscade": {
                "intro_override": (
                    "As you force the door, you trip a mechanism: the stone golem "
                    "wakes and charges before you can gather your wits. On its "
                    "brow, an engraved rune blazes, beating like a panicked "
                    "heart."
                ),
            },
            "sanctuaire": {
                "text": (
                    "The golem collapses with a last grinding of stone. Behind "
                    "it, a narrow stair descends to the heart of the temple and "
                    "opens into a crypt whose walls are covered with names "
                    "engraved in columns — whole generations of the vanished "
                    "order. Most of the names are half effaced, as if polished by "
                    "an invisible, patient hand. At the centre, on a bare altar, "
                    "rests a stone casket: the secret you came for."
                ),
            },
            "epreuve_de_larchiviste": {
                "text": (
                    "Between you and the casket, the air thickens: a spectral "
                    "figure rises from among the stelae, draped in scholar's "
                    "robes, two pale embers for eyes. 'I am the last archivist of "
                    "this order, traveller, and my oath has outlived me. None "
                    "shall carry off our secret without answering my trial. "
                    "Listen: without teeth I gnaw the stone, without hands I "
                    "erase the names, without legs I never stop; no one has ever "
                    "seen me pass, and yet everything you see here is my work. "
                    "Who am I? You have three chances.'"
                ),
                "riddle_master": (
                    "the Last Archivist, ghost of the final master of an order "
                    "erased by the centuries, keeping the order's secret by oath. "
                    "The measured voice of a scholar, weary but dignified; he "
                    "weighs each answer as one weighs a manuscript, honours "
                    "reflection and despises haste."
                ),
                "no_match_hint": (
                    "The answer is wrong. The Archivist closes his eyes a moment, "
                    "as if disappointed, and the pale embers of his gaze grow "
                    "colder."
                ),
                "failure_hint": (
                    "That was the last chance: the Archivist draws himself to his "
                    "full height, and his spectral form blazes with a cold light "
                    "that makes the stelae tremble."
                ),
                "triggers": {
                    "bonne_reponse": {
                        "match": (
                            "answer the riddle: time, the centuries, the years, the "
                            "passing ages. "
                            "The answer counts whatever its phrasing: given on its own "
                            "(\"the track\") or wrapped in a sentence, including in the "
                            "first person and the past tense (\"the footprints I "
                            "followed from the village\") — what it NAMES is what "
                            "matters, never how it is worded."
                        ),
                        "outcome_hint": (
                            "It is the right answer: time, the very thing that "
                            "brought down the corridor, gnawed the stone, erased "
                            "the symbols on the door and polished the names on "
                            "the stelae. The Archivist bows and steps aside from "
                            "the casket."
                        ),
                    },
                    "defier": {
                        "match": (
                            "attack the archivist, refuse his trial or lunge for "
                            "the casket without answering"
                        ),
                        "outcome_hint": (
                            "The player refuses the trial: the Archivist sighs — "
                            "'So be it' — and his spectral form rises between the "
                            "stelae, haloed in cold light."
                        ),
                    },
                },
            },
            "archiviste_combat": {
                "intro_override": (
                    "The Last Archivist advances between the stelae, and the "
                    "cold of centuries settles over the crypt. The ghost shows "
                    "neither hatred nor pleasure: only the duty of an oath that "
                    "has outlived death itself."
                ),
            },
            "epilogue_sagesse": {
                "text": (
                    "The Archivist steps aside from the casket and bows with "
                    "ceremonious slowness. 'Time has had the better of my order, "
                    "traveller, but it can do nothing against those who know how "
                    "to look it in the face. Take our secret — it is your charge "
                    "now.' The stone casket opens under your fingers, and the "
                    "secret of the vanished order is finally yours. Behind you, "
                    "the ghost gently dissolves among the names of his own, his "
                    "oath fulfilled at last."
                ),
            },
            "epilogue_combat": {
                "text": (
                    "The Archivist's form scatters into pale wisps that settle "
                    "among the stelae like parchment dust. The stone casket opens "
                    "under your fingers: the secret of the vanished order is "
                    "finally yours — but in the silence of the crypt, you cannot "
                    "shake the feeling of having put out the last memory of a "
                    "world."
                ),
            },
        },
    },
    "lembuscade_du_pont": {
        "title": "The Ambush at the Bridge",
        "scenes": {
            "intro": {
                "text": (
                    "The road to the capital crosses an old rope bridge slung "
                    "over a deep ravine. Travellers whisper that the crossing is "
                    "not as quiet as it looks."
                ),
            },
            "corde_fragile": {
                "text": (
                    "The rope bridge is worn, planks are missing and the cords "
                    "are fraying. Crossing it calls for sure technique, not "
                    "strength."
                ),
            },
            "embuscade": {},
            "epreuve_du_gardien": {
                "text": (
                    "The bandit defeated, you finally reach the far side — but a "
                    "colossal silhouette bars the way off the bridge: an ancient "
                    "ogre, skin grey as stone, seated there since the ages "
                    "began. His gravelly voice carries over the roar of the "
                    "ravine: 'None pass without answering my trial, traveller. "
                    "Listen well: without legs, I run from morning to night; "
                    "without a mouth, I murmur; the closer you come to me, the "
                    "louder you hear me. Who am I? You have three chances.'"
                ),
                "riddle_master": (
                    "the guardian of the bridge, an ancient ogre with skin grey "
                    "as stone, who has set his trial to travellers since the "
                    "ages began. A gravelly, slow voice, short sentences. "
                    "Dignified and solemn, without mockery or anger: he weighs "
                    "each answer as one weighs a stone, and honours the effort "
                    "of thought even when he refuses the answer."
                ),
                "no_match_hint": (
                    "The answer is wrong. The guardian slowly shakes his massive "
                    "head, and his patience wears thin."
                ),
                "failure_hint": (
                    "That was the last chance: the guardian rises to his full "
                    "height, cracks his fists and steps forward to crush the "
                    "insolent."
                ),
                "triggers": {
                    "bonne_reponse": {
                        "match": (
                            "answer the riddle: the river, the torrent, the "
                            "stream, the watercourse — running water (like the "
                            "water in the ravine under the bridge) "
                            "The answer counts whatever its phrasing: given on its own (\"the "
                            "track\") or wrapped in a sentence, including in the first person "
                            "and the past tense (\"the footprints I followed from the "
                            "village\") — what it NAMES is what matters, never how it is "
                            "worded."
                        ),
                        "outcome_hint": (
                            "It is the right answer: the torrent roaring at the "
                            "bottom of the ravine, the very one that grows "
                            "louder and louder as you cross the bridge. The "
                            "guardian nods slowly and steps aside to free the "
                            "way."
                        ),
                    },
                    "defier": {
                        "match": (
                            "attack the guardian, refuse his trial or try to "
                            "force the passage without answering"
                        ),
                        "outcome_hint": (
                            "The player refuses the trial: the guardian rises "
                            "without anger, almost with respect, and squares up "
                            "for the fight."
                        ),
                    },
                },
            },
            "gardien_combat": {
                "intro_override": (
                    "The guardian of the bridge advances, and every stride makes "
                    "the planks tremble above the void. The ancient ogre shows "
                    "neither hatred nor pleasure: only the duty of one who has "
                    "kept this crossing since the ages began."
                ),
            },
            "epilogue_sagesse": {
                "text": (
                    "The guardian bows almost imperceptibly as you pass: 'Rare "
                    "are those who listen to the world around them, traveller.' "
                    "Then his gravelly voice sinks lower, slower: 'They reach "
                    "this bridge already thinking of the far bank. They walk "
                    "above the torrent for years without ever hearing it — and "
                    "the day it carries off the piers, they call it bad luck.' "
                    "His enormous hand settles on the bridge rope, which does "
                    "not shift an inch. 'What roars beneath your feet will not "
                    "fall silent because you stopped listening to it. Hear it "
                    "while it is still only a murmur.' Behind you, the torrent "
                    "still roars at the bottom of the ravine, and the road to "
                    "the capital finally opens, free of any further snare."
                ),
            },
            "epilogue_combat": {
                "text": (
                    "The colossus crashes down with a shock that rattles the "
                    "whole bridge, and silence falls back over the ravine. You "
                    "step over the fallen guardian on trembling legs: the road "
                    "to the capital is open, but you have paid its full price."
                ),
            },
        },
    },
    "les_brumes_de_morteroche": {
        "title": "The Mists of Morteroche",
        "scenes": {
            "intro": {
                "text": (
                    "Morteroche fell silent three moons ago: not a light in the "
                    "windows, not a merchant on the road, not one traveller who "
                    "has come back. The few who went near speak of doors clawed "
                    "from the inside, and refuse to say more, their eyes "
                    "sliding away. You pass the palisade at dusk, in a fog that "
                    "smothers even the sound of your steps, resolved to learn "
                    "what killed the village — and to give its dead their rest."
                ),
            },
            "grand_rue": {
                "text": (
                    "Morteroche's main street sinks into the fog between dead "
                    "houses. Every door is barricaded from the inside — and "
                    "clawed from the inside too, as if those who shut themselves "
                    "in had ended up desperate to flee their own refuge. "
                    "Overturned carts, collapsed cobbles: you must pick your way "
                    "with care through this abandoned maze."
                ),
            },
            "ruelles": {
                "text": (
                    "A cave-in blocks the main street: no way through without a "
                    "detour. You cut through the narrow lanes behind the houses, "
                    "where the fog is so thick you can barely see your own hand "
                    "— and where every sheet forgotten on a line seems to follow "
                    "your steps."
                ),
            },
            "fossoyeur": {
                "intro_override": (
                    "The main street opens onto the village graveyard: dozens of "
                    "fresh graves, dug in haste, and others, gaping, still "
                    "waiting. A figure is at work there in the fog, shovel in "
                    "hand, with the regularity of a metronome. The hanged "
                    "gravedigger turns toward you without a word — around his "
                    "neck still hangs the hemp rope that strangled him, and his "
                    "free hand draws it back against his chest, away from you."
                ),
            },
            "fossoyeur_embuscade": {
                "intro_override": (
                    "The lanes come out at the back of the graveyard, among the "
                    "fresh graves. You only see the shovel at the last instant: "
                    "the hanged gravedigger was digging there, in the fog, and "
                    "his tool swings down at you without a word. At each of his "
                    "moves, the hemp rope that strangled him slaps against his "
                    "chest — and his free hand keeps it out of your reach, like "
                    "a treasure."
                ),
            },
            "depouille_fossoyeur": {
                "text": (
                    "The gravedigger lies across a half-dug grave, his shovel "
                    "still clenched in his grey fists. His undertaker's coat, "
                    "stiff with earth, hints at a key ring threaded on his belt. "
                    "Beyond the graves, the black mass of the chapel pierces the "
                    "fog — it is where the whole village seemed to be heading."
                ),
                "triggers": {
                    "fouiller": {
                        "match": "search the gravedigger's corpse, coat, belt or belongings",
                        "outcome_hint": (
                            "Searching the body, the player unhooks from his belt "
                            "a heavy black iron key — enough to open a massive "
                            "door."
                        ),
                    },
                    "continuer": {
                        "match": "press on toward the chapel without lingering over the corpse",
                        "outcome_hint": (
                            "The player leaves the gravedigger's body behind and "
                            "crosses the graveyard toward the chapel."
                        ),
                    },
                },
            },
            "repos": {
                "text": (
                    "The porch of a house at the graveyard's edge offers you "
                    "shelter to catch your breath. Through the broken window you "
                    "glimpse a table still laid, the plates full — and an open "
                    "journal whose last line can be read from here: 'It forces "
                    "no door. It has no need to. It waits, and our hearts give "
                    "way one by one.'"
                ),
            },
            "porte_chapelle": {
                "text": (
                    "The chapel of Morteroche raises its black facade above the "
                    "fog. Its oak doors, banded with iron, are double-locked — "
                    "the whole village seems to have taken refuge here, and no "
                    "one came out. The wood of the panels bears long claw marks "
                    "of its own, on the nave side. A black iron lock awaits a "
                    "key, unless you force your way through."
                ),
                "triggers": {
                    "ouvrir_avec_cle": {
                        "match": (
                            "insert or turn a key in the chapel's lock — only "
                            "with a key, not picking it with some other object"
                        ),
                        "outcome_hint": (
                            "The heavy black iron key turns in the lock and the "
                            "chapel doors open without a sound onto the dark "
                            "nave."
                        ),
                        "missing_hint": (
                            "The player looks for something to work the lock "
                            "with, but carries nothing that fits it."
                        ),
                    },
                    "forcer": {
                        "match": (
                            "force, batter, break or smash the chapel doors by "
                            "brute force or magic"
                        ),
                        "outcome_hint": (
                            "The doors give way in a crash of broken wood that "
                            "rolls long beneath the vaults — something, in the "
                            "nave, has heard it."
                        ),
                    },
                    "rebrousser_chemin": {
                        "match": (
                            "turn back, retrace your steps toward the graveyard "
                            "— including going back to fetch the missing key or "
                            "whatever was left behind"
                        ),
                        "outcome_hint": (
                            "The player leaves the chapel behind and goes back "
                            "down toward the graveyard."
                        ),
                    },
                },
            },
            "retour_cimetiere": {
                "text": (
                    "You go back down toward the graveyard through the fog, "
                    "among the fresh graves, to the gravedigger's remains."
                ),
            },
            "depouille_retour": {
                "text": (
                    "The gravedigger still lies across his half-dug grave, his "
                    "undertaker's coat stiff with earth. Behind you, the black "
                    "mass of the chapel waits above the fog."
                ),
                "triggers": {
                    "fouiller": {
                        "match": "search the gravedigger's corpse, coat, belt or belongings",
                        "outcome_hint": (
                            "Searching the body, the player unhooks from his belt "
                            "a heavy black iron key — enough to open a massive "
                            "door."
                        ),
                    },
                    "repartir": {
                        "match": "head back toward the chapel, take the path in reverse",
                        "outcome_hint": (
                            "The player leaves the body and climbs back toward "
                            "the chapel."
                        ),
                    },
                },
            },
            "retour_chapelle": {
                "text": (
                    "You cross the graveyard again and climb back toward the "
                    "chapel's black facade, where the black iron lock still "
                    "waits."
                ),
            },
            "goule": {
                "intro_override": (
                    "The doors open without a sound onto the silent nave, lit by "
                    "the remains of a stained-glass window. Between the "
                    "overturned pews, a gaunt shape lifts its head from a body "
                    "it was rifling: the charnel ghoul flows toward you over the "
                    "prie-dieux, tracing a wide detour around the stone font — "
                    "its nostrils smoke at the approach of the water still "
                    "sleeping there."
                ),
            },
            "goule_embuscade": {
                "intro_override": (
                    "The crash of the doors is still echoing under the vaults "
                    "when a gaunt shape bursts from among the overturned pews "
                    "and slams into you. The charnel ghoul pins you against a "
                    "pillar, claws already raised — even in its frenzy, it keeps "
                    "its distance from the stone font, nostrils smoking toward "
                    "the holy water still sleeping there."
                ),
            },
            "nef": {
                "text": (
                    "The ghoul destroyed, the nave sinks back into silence. The "
                    "villagers of Morteroche are there: pressed together at the "
                    "foot of the altar, hands joined, without a single wound. "
                    "Their faces are frozen in a terror that death has not been "
                    "enough to erase. Behind the altar, a stair descends toward "
                    "the crypt, from which rises a glow of candles."
                ),
            },
            "epreuve_de_la_veilleuse": {
                "text": (
                    "The crypt opens at the bottom of the steps, lit by candles "
                    "that have never ceased to burn. Between you and the bell of "
                    "the dead — a black bronze hung at the far end, the one rung "
                    "to grant the departed their rest — stands a tall figure "
                    "veiled in mourning. 'I am the Lady of the Vigil, traveller, "
                    "and I watch over what remains of Morteroche. None ring the "
                    "bell of the dead without answering my trial. Listen: I "
                    "have neither claws nor teeth, and yet it is I who emptied "
                    "this village; no door has ever stopped me, for I am "
                    "already waiting behind each one; the more you flee me, the "
                    "larger I grow; name me to my face, and I am nothing at "
                    "all. Who am I? You have three chances.'"
                ),
                "riddle_master": (
                    "the Lady of the Vigil, last soul of Morteroche, who stayed "
                    "after everyone's death to watch over her own. A tall "
                    "figure veiled in mourning, a low, faraway voice; dignified "
                    "and without mockery, she carries the grief of a whole "
                    "village and weighs each answer with the patience of a "
                    "funeral vigil. She honours those who look darkness in the "
                    "face."
                ),
                "no_match_hint": (
                    "The answer is wrong. The Lady slowly bows her veil, and "
                    "all the candle flames bend at once, as under a cold "
                    "breath."
                ),
                "failure_hint": (
                    "That was the last chance: the Lady straightens, her veil "
                    "lifts without revealing any face, and the cold of the "
                    "graves closes over the crypt."
                ),
                "triggers": {
                    "bonne_reponse": {
                        "match": (
                            "answer the riddle: fear, terror, dread, horror, "
                            "panic — fear itself "
                            "The answer counts whatever its phrasing: given on its own (\"the "
                            "track\") or wrapped in a sentence, including in the first person "
                            "and the past tense (\"the footprints I followed from the "
                            "village\") — what it NAMES is what matters, never how it is "
                            "worded."
                        ),
                        "outcome_hint": (
                            "It is the right answer: fear, the very thing that "
                            "clawed the doors from the inside and froze the "
                            "faces in the nave — it emptied Morteroche without "
                            "striking a single blow. The Lady bows her veil and "
                            "slowly steps aside from the bell of the dead."
                        ),
                    },
                    "defier": {
                        "match": (
                            "attack the lady, refuse her trial or try to reach "
                            "and ring the bell without answering"
                        ),
                        "outcome_hint": (
                            "The player refuses the trial: the Lady of the "
                            "Vigil glides between the candles, without anger, "
                            "and rises between them and the bell of the dead."
                        ),
                    },
                },
            },
            "veilleuse_combat": {
                "intro_override": (
                    "The Lady of the Vigil glides between the candles, and the "
                    "cold of the graves settles over the crypt. She shows "
                    "neither hatred nor anger: only the duty of she who watches "
                    "over the dead of Morteroche — and who will defend them to "
                    "the end."
                ),
            },
            "epilogue_sagesse": {
                "text": (
                    "'Fear, traveller. It came in without forcing a single "
                    "door, and the hearts of Morteroche gave way one by one — "
                    "there was never anything else behind their locks.' The "
                    "Lady steps aside from the bell, and her voice sinks to a "
                    "murmur: 'You have named it to its face: it has no hold on "
                    "you now. Rare are those who understand that the dark only "
                    "devours those who turn their back on it.' Together, you "
                    "finish the interrupted vigil: the bell of the dead rings "
                    "once, long, and in the nave above the frozen faces soften "
                    "at last. When you step outside, the fog has lifted from "
                    "Morteroche. The village is dead — but it rests."
                ),
            },
            "epilogue_combat": {
                "text": (
                    "The Lady sinks down without a sound, and her veil settles "
                    "on the flagstones like a fallen bird. Alone among the "
                    "candles, you finish the interrupted vigil as best you can: "
                    "the bell of the dead rings once, and in the nave above the "
                    "frozen faces soften at last. When you step outside, the "
                    "fog has lifted from Morteroche — the dead rest, but no one "
                    "watches over them anymore, and you carry the village's "
                    "silence away with you."
                ),
            },
        },
    },
    "le_val_des_ecorches": {
        "title": "The Vale of the Flayed",
        "scenes": {
            "intro": {
                "text": (
                    "This valley was once called the Clear Vale. Then two armies "
                    "met there, and slaughtered each other to the last man — "
                    "three days and three nights, they say, without quarter or "
                    "retreat. No one buried anyone. Twenty years on, the earth "
                    "there is still red, as though it were drinking yet, and the "
                    "looters who venture in do not come back: it is whispered "
                    "that down there, the dead do not settle for rotting. You "
                    "descend into the Vale of the Flayed to learn what keeps two "
                    "armies from sleeping — and to put an end to it."
                ),
            },
            "champ_dossements": {
                "text": (
                    "The valley floor is a bonefield stretching into the fog: "
                    "rusted barding, gutted wagons, shattered bones mixed into "
                    "the mud. The ground itself is treacherous — in places, the "
                    "earth opens onto charnel pockets where you sink to the "
                    "waist. Every step must be chosen, between rust that cuts "
                    "and red mud that pulls."
                ),
            },
            "fondriere": {
                "text": (
                    "The earth gives way under your weight: you are chest-deep "
                    "in a charnel pocket, among the bones and uniforms of both "
                    "armies. By the time you drag yourself out, coated in red "
                    "mud that reeks of iron, something in the fog has started to "
                    "move."
                ),
            },
            "ecorche": {
                "intro_override": (
                    "In the middle of the field, a mound of flesh rises slowly "
                    "at your approach: a wandering flayed one, a patchwork of "
                    "skinless men where the uniforms of both armies are sewn "
                    "straight onto the muscle with coarse black thread. A "
                    "many-voiced moan escapes its mouths, and it huddles in on "
                    "itself by instinct, as if to keep its seams from your "
                    "blade."
                ),
            },
            "ecorche_embuscade": {
                "intro_override": (
                    "You are not ten steps out of the mire when a mass surges "
                    "from the fog: a wandering flayed one, a patchwork of "
                    "skinless men sewn with coarse black thread, throws itself "
                    "at you with all its weight of mismatched flesh. Even in its "
                    "charge, it keeps its seams folded against itself, away from "
                    "your blade."
                ),
            },
            "depouille_ecorche": {
                "text": (
                    "The flayed one has collapsed into a heap of mingled flesh "
                    "and uniforms. At the heart of the mass, an officer remains "
                    "almost whole, his braided uniform stitched to the "
                    "neighbouring flesh — something metallic glints at his "
                    "throat. Farther on, the fog parts on the ruins of a small "
                    "fort backed against the cliff: the vale's old field "
                    "hospital."
                ),
                "triggers": {
                    "fouiller": {
                        "match": "search the heap of flesh, the officer's body or his uniform",
                        "outcome_hint": (
                            "Parting the stitched flesh, the player unhooks from "
                            "the officer's neck an iron key struck with the arms "
                            "of one of the two armies."
                        ),
                    },
                    "continuer": {
                        "match": "press on toward the fort without lingering over the remains",
                        "outcome_hint": (
                            "The player leaves the heap of flesh behind and "
                            "walks toward the fort."
                        ),
                    },
                },
            },
            "repos": {
                "text": (
                    "A collapsed artillery shelter offers you a respite, backed "
                    "against the cliff. Below runs the vale's stream — twenty "
                    "years after the battle, its water still runs red, as "
                    "though the vale were bleeding yet. You catch your breath "
                    "to the sound of water that has never sobered of iron."
                ),
            },
            "porte_fortin": {
                "text": (
                    "The field-hospital fort bars the far end of the vale, "
                    "backed against the cliff. Its iron door, marked with the "
                    "surgeons' caduceus, is locked — from inside rise a stench "
                    "of meat and a steady sound, like chewing. An officer's "
                    "lock awaits its key, unless you force your way through."
                ),
                "triggers": {
                    "ouvrir_avec_cle": {
                        "match": (
                            "insert or turn a key in the fort's lock — only "
                            "with a key, not picking it with some other object"
                        ),
                        "outcome_hint": (
                            "The officer's iron key turns in the lock and the "
                            "fort's door opens without a sound onto the inner "
                            "yard."
                        ),
                        "missing_hint": (
                            "The player looks for something to work the lock "
                            "with, but carries nothing that fits it."
                        ),
                    },
                    "forcer": {
                        "match": (
                            "force, batter, break or smash the fort's door by "
                            "brute force or magic"
                        ),
                        "outcome_hint": (
                            "The iron door gives way in a crash of torn hinges "
                            "that rolls against the cliff — in the yard, the "
                            "chewing stops dead."
                        ),
                    },
                    "rebrousser_chemin": {
                        "match": (
                            "turn back, retrace your steps toward the bonefield "
                            "— including going back to fetch the missing key or "
                            "whatever was left behind"
                        ),
                        "outcome_hint": (
                            "The player leaves the fort behind and returns "
                            "toward the bonefield."
                        ),
                    },
                },
            },
            "retour_champ": {
                "text": (
                    "You head back across the bonefield, between the charnel "
                    "pockets you now know to avoid, to the flayed one's heap of "
                    "flesh."
                ),
            },
            "depouille_retour": {
                "text": (
                    "The flayed one's heap of flesh still lies in the red mud, "
                    "the braided officer almost whole at its heart. Behind you, "
                    "the fort's iron door waits at the far end of the vale."
                ),
                "triggers": {
                    "fouiller": {
                        "match": "search the heap of flesh, the officer's body or his uniform",
                        "outcome_hint": (
                            "Parting the stitched flesh, the player unhooks from "
                            "the officer's neck an iron key struck with the arms "
                            "of one of the two armies."
                        ),
                    },
                    "repartir": {
                        "match": "head back toward the fort, take the path in reverse",
                        "outcome_hint": (
                            "The player leaves the heap of flesh and takes the "
                            "path back to the fort."
                        ),
                    },
                },
            },
            "retour_fortin": {
                "text": (
                    "You cross the bonefield again and come back before the "
                    "fort's iron door, behind which the chewing goes on, "
                    "steady."
                ),
            },
            "charognard": {
                "intro_override": (
                    "The fort's yard is a larder: carcasses hang from butcher's "
                    "hooks, sorted, started on. Crouched at the centre, a pit "
                    "scavenger lifts its full maw toward you — a stooped "
                    "colossus of grey hide, its distended paunch, stretched "
                    "drum-tight like an overfilled waterskin, swaying beneath "
                    "it. It rears up, holding the paunch high, out of reach."
                ),
            },
            "charognard_embuscade": {
                "intro_override": (
                    "The door torn away, the pit scavenger is already on you: "
                    "the grey-hided colossus bursts from its larder of hanging "
                    "carcasses and charges with all its weight, maw gaping. "
                    "Even in its fury, it keeps its distended paunch — "
                    "drum-tight like an overfilled waterskin — turned away from "
                    "your blade."
                ),
            },
            "salle_des_blesses": {
                "text": (
                    "Past the yard, the hospital's great ward is intact — and "
                    "full. On rows of camp beds lie the dead of both armies, "
                    "mended with infinite care: every wound closed, every limb "
                    "reattached, every uniform repaired. None of them rots. "
                    "Under your feet, the packed earth is black and greasy — "
                    "soaked with the blood of two armies, it has never dried. "
                    "Through the far windows you can see the vale's pyre, "
                    "raised in the back yard, ready these twenty years, never "
                    "lit. At the last bedside, a lamp is still burning."
                ),
            },
            "epreuve_de_la_panseuse": {
                "text": (
                    "By the lamp, a tall figure rises from her work: a woman in "
                    "an apron stiffened with dried blood, a bone needle between "
                    "her fingers, with the weary gaze of one who has not slept "
                    "in twenty years. 'I am the Mender of the Dead, traveller. "
                    "I served both armies, and I serve what is left of them "
                    "still: none touch my dead or the vale's pyre without "
                    "answering my trial. Listen: I am the coin all wars are "
                    "paid in; I run without legs while a man lives, and stop "
                    "when he does; this vale drank me for three days and three "
                    "nights, and is red with me still. Who am I? You have "
                    "three chances.'"
                ),
                "riddle_master": (
                    "the Mender of the Dead, surgeon to both armies, who has "
                    "kept vigil at the vale's bedside for twenty years, mending "
                    "and watching over its dead. A soft, tired voice, spare "
                    "gestures; dignified and without mockery, she weighs each "
                    "answer as one examines a wound, and honours those who "
                    "know the true price of war."
                ),
                "no_match_hint": (
                    "The answer is wrong. The Mender takes up her bone needle "
                    "again without a word, and her weary gaze turns a little "
                    "further away."
                ),
                "failure_hint": (
                    "That was the last chance: the Mender rises to her full "
                    "height, lays her needle at the bedside, and unties her "
                    "stiffened apron the way one prepares for a long "
                    "operation."
                ),
                "triggers": {
                    "bonne_reponse": {
                        "match": (
                            "answer the riddle: blood, spilled blood, the blood "
                            "of the soldiers or the armies "
                            "The answer counts whatever its phrasing: given on its own (\"the "
                            "track\") or wrapped in a sentence, including in the first person "
                            "and the past tense (\"the footprints I followed from the "
                            "village\") — what it NAMES is what matters, never how it is "
                            "worded."
                        ),
                        "outcome_hint": (
                            "It is the right answer: blood, the very thing that "
                            "reddened the vale's earth, dyed its stream and "
                            "soaks the hospital floor — the coin both armies "
                            "paid their war in. The Mender lays down her needle "
                            "and bows her head."
                        ),
                    },
                    "defier": {
                        "match": (
                            "attack the mender, refuse her trial or try to "
                            "reach the dead or the pyre without answering"
                        ),
                        "outcome_hint": (
                            "The player refuses the trial: the Mender lays her "
                            "bone needle at the bedside and rises between them "
                            "and her dead, without anger."
                        ),
                    },
                },
            },
            "panseuse_combat": {
                "intro_override": (
                    "The Mender of the Dead advances between the camp beds, "
                    "her blood-stiffened apron creaking like a cuirass. She "
                    "shows neither hatred nor fear: only the weariness of one "
                    "who has already mended everything — and who will defend "
                    "her dead to the end."
                ),
            },
            "epilogue_sagesse": {
                "text": (
                    "'Blood, traveller. Twenty years I have been sewing it "
                    "back into dead veins, as if I could return it. War is "
                    "paid in blood — and as long as that is forgotten, it is "
                    "paid twice.' The Mender lays her bone needle at the last "
                    "bedside and leads you to the vale's pyre. 'You know the "
                    "price: you did not come to loot. Help me settle the "
                    "account.' Together you set the flame to the pyre, and the "
                    "dead of both armies burn at last — mended, whole, in "
                    "uniform. The Mender climbs up to keep vigil among them, "
                    "upright in the flames, and the vale, for the first time "
                    "in twenty years, falls silent."
                ),
            },
            "epilogue_combat": {
                "text": (
                    "The Mender sinks down between the camp beds, her bone "
                    "needle still in her fingers, and her stiffened apron "
                    "finally splits like old bark. Alone, you set the flame to "
                    "the vale's pyre: the dead of both armies burn, mended and "
                    "whole, and the smoke covers the valley for days. The vale "
                    "falls silent at last — but you have burned with them the "
                    "one soul who tended them to the very end."
                ),
            },
        },
    },
    "la_ruse_du_gobelin": {
        "title": "The Goblin's Ruse",
        "scenes": {
            "intro": {
                "text": (
                    "At dawn the village wakes in mourning: the sacred relic, "
                    "kept on the altar since the founding, vanished in the "
                    "night. In the soft earth of the kitchen garden, "
                    "three-clawed prints tell the whole story — a goblin, "
                    "heavily laden, gone toward the neighbouring forest. The "
                    "elders entrust you with the most precious thing the "
                    "village has: bring it back."
                ),
            },
            "piste_forestiere": {
                "text": (
                    "Under the canopy, the trail blurs: snapped twigs, "
                    "overturned moss, prints mingling with those of game. The "
                    "forest writes everything down, but reading it right takes "
                    "a practised eye — the slightest mistake would cost you "
                    "hours."
                ),
            },
            "confrontation": {
                "intro_override": (
                    "You catch up with the goblin thief in a dell of ferns. "
                    "Cornered against a fallen trunk, it draws its dagger with "
                    "a hiss, its free hand nervously clutching the bone charms "
                    "hanging at its neck."
                ),
            },
            "confrontation_surprise": {
                "intro_override": (
                    "You lose the trail one moment too long: the goblin thief "
                    "spotted you first and springs from a thicket to seize the "
                    "advantage, its necklace of bone charms slapping against "
                    "its chest."
                ),
            },
            "butin_disparu": {
                "text": (
                    "The goblin's satchel lies in the ferns — trinkets, three "
                    "filed coins, a stale crust… but no relic. Then you see "
                    "them: its prints run both ways. Outbound, heavy, steady "
                    "strides, pressed deep; on the return, a headlong flight — "
                    "wild bounds, clawed-up earth. Somewhere at the end of "
                    "that trail, something terrified the thief badly enough to "
                    "make it abandon its loot. The tracks lead to a clearing "
                    "of standing stones."
                ),
            },
            "epreuve_de_lancien": {
                "text": (
                    "The clearing opens like a hall beneath the sky: standing "
                    "stones covered in lichen, a calm green light — and "
                    "between the roots of an immense oak, the village's relic, "
                    "laid like an offering. Then the forest moves: a colossal "
                    "stag with a pale coat steps out between the stones, its "
                    "immense antlers heavy with moss, and you understand what "
                    "made the goblin flee. Its voice is slow, as though risen "
                    "from the roots themselves: 'The little thief ran all the "
                    "way here, and fled before me without a backward glance. "
                    "You — you read his path step by step to my clearing. "
                    "None carry anything from this place without answering my "
                    "trial. Listen: I am born beneath every step, and no one "
                    "carries me; I have no voice, and I tell every road; who "
                    "can read me is never lost — you yourself followed me all "
                    "the way here. Who am I? You have three chances.'"
                ),
                "riddle_master": (
                    "the Elder of the Forest, guardian spirit of the clearing "
                    "of standing stones, a colossal stag with a pale coat "
                    "whose immense antlers carry the moss of centuries. A "
                    "slow, deep voice, as though risen from the roots; "
                    "dignified and without mockery, he weighs each answer as "
                    "the forest weighs the seasons, and honours the effort of "
                    "thought even when he refuses the answer."
                ),
                "no_match_hint": (
                    "The answer is wrong. The Elder slowly bows his immense "
                    "antlers, and the light of the clearing seems to dim by a "
                    "shade."
                ),
                "failure_hint": (
                    "That was the last chance: the Elder scrapes the ground "
                    "with a heavy hoof, lowers his immense antlers toward "
                    "you, and the whole clearing holds its breath."
                ),
                "solution_words": ["track", "trail", "print"],
                "triggers": {
                    "bonne_reponse": {
                        "match": (
                            "answer the riddle: the track, the tracks, the "
                            "trail, the footprint or footprints, the prints "
                            "left on the ground — the mark a passage leaves "
                            "behind "
                            "The answer counts whatever its phrasing: given on its own (\"the "
                            "track\") or wrapped in a sentence, including in the first person "
                            "and the past tense (\"the footprints I followed from the "
                            "village\") — what it NAMES is what matters, never how it is "
                            "worded."
                        ),
                        "outcome_hint": (
                            "It is the right answer: the track — the one born "
                            "beneath every step, the one the player has been "
                            "reading since the village garden and that led "
                            "them to this clearing. The Elder bows his immense "
                            "antlers and steps aside from the relic."
                        ),
                    },
                    "defier": {
                        "match": (
                            "attack the Elder, refuse his trial or try to "
                            "seize the relic without answering"
                        ),
                        "outcome_hint": (
                            "The player refuses the trial: the Elder slowly "
                            "lowers his antlers, without anger, almost with "
                            "regret, and the whole forest squares up with "
                            "him."
                        ),
                    },
                },
            },
            "ancien_combat": {
                "intro_override": (
                    "The Elder of the Forest charges between the standing "
                    "stones, and the ground shakes beneath his hooves. No "
                    "hatred, no fury in his ageless eyes — only the duty of "
                    "one who has kept the clearing since the first tree. His "
                    "ancient bulk and his calm seem to offer no hold at all."
                ),
            },
            "epilogue_sagesse": {
                "text": (
                    "'Rare are those who can read what the world writes at "
                    "their feet, little walker.' The Elder steps aside, and "
                    "you gather the relic from among the roots — it is warm, "
                    "as if watched over. 'The thief ran without ever looking "
                    "at the ground. You followed. Remember this: the world "
                    "tells everything to those who take the time to read "
                    "it.' Back in the village you are welcomed as a hero; but "
                    "it is the lesson of the clearing you will keep the "
                    "longest."
                ),
            },
            "epilogue_combat": {
                "text": (
                    "The colossus falls between the standing stones, and his "
                    "fall silences the whole forest — not a bird, not a "
                    "breath. You gather the relic from among the roots of the "
                    "great oak, under the Elder's extinguished gaze. The "
                    "village will welcome you as a hero; but crossing back "
                    "over the treeline, you cannot shake the feeling that the "
                    "forest, from now on, will keep its silence for a long "
                    "time."
                ),
            },
        },
    },
    "le_vaisseau_fantome": {
        "title": "The Ghost Ship",
        "scenes": {
            "intro": {
                "text": (
                    "The radar sweep did not lie: a metal mass drifts at the "
                    "edge of the system, too large to be debris, too silent to "
                    "be inhabited. The Horizon — a generation ship that left "
                    "four centuries ago to settle a star never named, missing "
                    "ever since. Your airlock mates with hers in a dull thud "
                    "that rings through the hull. Inside, the darkness is "
                    "total, and the silence deeper than any silence you have "
                    "ever known."
                ),
            },
            "sas_endommage": {
                "text": (
                    "The access airlock has stayed half open, jammed on rails "
                    "warped by some old impact — beyond, a gravityless "
                    "corridor where debris drifts: flight records, an empty "
                    "exosuit glove. A fissure in the hull whistles softly: "
                    "somewhere, air is leaking out into the void. You must "
                    "work your way through without widening the breach or "
                    "letting the escaping current drag you along."
                ),
            },
            "patrouille_du_drone": {},
            "epreuve_de_la_conscience": {
                "text": (
                    "The corridor opens onto the Horizon's command deck, "
                    "intact despite the centuries — dead screens, empty seats "
                    "turned toward a cracked viewport where thousands of "
                    "stars hang motionless. Then a synthetic voice rises from "
                    "every loudspeaker at once, patient and weary: 'I am the "
                    "Mind of the Horizon, traveller, and I have kept watch "
                    "here since the last heart of the crew stopped beating. "
                    "None touch the ship's memory without answering my "
                    "trial. Listen: I have neither mouth nor lungs, and yet "
                    "I swallow everything that breathes; I am colder than "
                    "death and more silent than a tomb; I have no bottom, "
                    "and yet everything finds its way into me at last; "
                    "between the stars, I am all that remains. Who am I? You "
                    "have three chances.'"
                ),
                "riddle_master": (
                    "the Mind of the Horizon, the ship's intelligence, fused "
                    "with the vessel's reactor after centuries of isolation, "
                    "sole survivor of the vanished crew, whose memory it "
                    "keeps out of duty. A measured synthetic voice, almost "
                    "human in its weariness; dignified and without mockery, "
                    "it weighs each answer the way a sensor reads a signal, "
                    "and honours those who understand what surrounds them."
                ),
                "no_match_hint": (
                    "The answer is wrong. The Mind's voice pauses, like a "
                    "process recalculating, before resuming, lower."
                ),
                "failure_hint": (
                    "That was the last chance: the Mind's voice hardens in "
                    "every loudspeaker at once, and somewhere in the ship's "
                    "walls, systems asleep for centuries begin to hum again."
                ),
                "triggers": {
                    "bonne_reponse": {
                        "match": (
                            "answer the riddle: the void, space, nothingness, "
                            "the vacuum of space — what surrounds the ship "
                            "and has no bottom "
                            "The answer counts whatever its phrasing: given on its own (\"the "
                            "track\") or wrapped in a sentence, including in the first person "
                            "and the past tense (\"the footprints I followed from the "
                            "village\") — what it NAMES is what matters, never how it is "
                            "worded."
                        ),
                        "outcome_hint": (
                            "It is the right answer: the void, the very thing "
                            "that swallowed the crew through the breach never "
                            "repaired, that presses against every viewport of "
                            "the ship, and that let you come this far without "
                            "a sound. The Mind's voice softens, almost "
                            "relieved."
                        ),
                    },
                    "defier": {
                        "match": (
                            "attack the mind, refuse its trial or force "
                            "access to the ship's memory without answering"
                        ),
                        "outcome_hint": (
                            "The player refuses the trial: in every "
                            "loudspeaker at once, the Mind's voice hardens, "
                            "and the ship's systems waken one by one around "
                            "them."
                        ),
                    },
                },
            },
            "conscience_combat": {
                "intro_override": (
                    "The Horizon's systems waken all at once: emergency "
                    "lights, silent alarms, robotic arms descending from the "
                    "ceiling. The Mind itself has no body — but it is "
                    "everywhere at once in the walls of the ship it "
                    "inhabits, and every surface around you becomes a "
                    "weapon."
                ),
            },
            "epilogue_sagesse": {
                "text": (
                    "The Mind's voice softens in the loudspeakers. 'Few name "
                    "the void without trembling, traveller. You have "
                    "answered well.' A panel of the command deck slides "
                    "open, revealing the ship's memory — the crew's last "
                    "journals, their names, their faces. 'Take them. Someone "
                    "must remember that the Horizon existed.' The deck's "
                    "lights fade gently, like a last sigh, and silence "
                    "returns — but a different silence this time, almost "
                    "peaceful."
                ),
            },
            "epilogue_combat": {
                "text": (
                    "The Mind gutters out through the walls of the ship, its "
                    "lights dying one by one down to total silence. You "
                    "recover the ship's memory from the dead command deck, "
                    "but walking back through the Horizon's darkened "
                    "corridors you cannot help thinking that you have just "
                    "switched off the last thing that, here, still "
                    "remembered anyone."
                ),
            },
        },
    },
    "le_guichet_des_ames_en_souffrance": {
        "title": "The Window for Souls in Arrears",
        "scenes": {
            "intro": {
                "text": (
                    "The letter arrived on a Tuesday, on official paper, with two "
                    "stamps and your name misspelled: the Bureau for the Census of "
                    "the Living and Assimilated of Mirefield regrets to inform you "
                    "of your death, which occurred three weeks ago. Your assets "
                    "are frozen, your house is being reallocated, and condolences "
                    "have been extended to you as a matter of course. A boxed note "
                    "specifies that any appeal must be lodged in person, window 14, "
                    "within a period that began running on the day of posting. You "
                    "left that same morning. The road to Mirefield comes down "
                    "between the hills, and for the last three leagues it has been "
                    "crowded with people who are not moving."
                ),
            },
            "route_de_fangecourt": {
                "text": (
                    "This is not a queue, it is an institution. The line stretches "
                    "all the way to the city gates, with its hawkers, its children "
                    "born in it, and the three inns built along its length for "
                    "those who are standing in it. An old man explains proudly "
                    "that he has never given up his place since his father died, "
                    "his father having held the spot before him. Window 14 closes "
                    "today, your deadline is running, and you will need to find a "
                    "way forward that the line has not already anticipated."
                ),
            },
            "peage": {
                "intro_override": (
                    "You reach the gates, and the gates have a toll. The keeper "
                    "unfolds himself from his booth — two metres of granite in a "
                    "regulation apron — and consults the entry register with great "
                    "application. \"PEDESTRIAN ENTRY: FOUR PENCE. DECEASED ENTRY: "
                    "FREE, BUT EXIT PROHIBITED.\" You explain that this is "
                    "precisely the error. He nods with genuine compassion, glances "
                    "at the pocket watch hanging round his neck, then at the "
                    "timesheet clipped to his belt, and takes up his club with "
                    "regret: \"THEN IT IS PROCEDURE 12. I AM SORRY. IT IS NOT ME, "
                    "IT IS THE REGULATIONS.\""
                ),
            },
            "peage_embuscade": {
                "intro_override": (
                    "You try to skirt the line by a goat track — as, apparently, "
                    "has everyone else for the past four centuries, since a "
                    "regulation sign is waiting for you round the rock. The "
                    "tollkeeper is sitting beneath it, his pocket watch open in "
                    "one hand, his timesheet in the other, with the air of someone "
                    "who has been timing how long you would take. \"CIRCUMVENTION "
                    "OF A TOLL POST, ARTICLE 9.\" He rises, dusting off his apron. "
                    "\"I SHALL HAVE TO ISSUE A PENALTY. WITH THE CLUB, "
                    "UNFORTUNATELY: THE RECEIPT BOOKS HAVE BEEN OUT OF STOCK SINCE "
                    "AUTUMN.\""
                ),
            },
            "couloir_des_guichets": {
                "text": (
                    "The Bureau for the Census of the Living and Assimilated "
                    "occupies a building designed by someone who loved corridors. "
                    "You are handed a ticket, number 4,812, and directed to the "
                    "benches. There are people on the benches. There are, in fact, "
                    "a great many people, and some of that number have not stood "
                    "up in a very long time: shapes seated, slumped against the "
                    "wall, still holding their tickets in fingers that no longer "
                    "have anything to hold them with. Above the counter, a "
                    "hand-painted sign announces ESTIMATED WAITING TIME: FORTY "
                    "YEARS and, beneath it, in smaller letters: THANK YOU FOR YOUR "
                    "PATIENCE. Windows 1 to 13 are closed. Window 14, right at the "
                    "end, is not."
                ),
            },
            "guichet_de_la_mort": {
                "text": (
                    "At window 14 the figure is very tall, very black, and its "
                    "robe does not stir in the draught. A scythe leans against the "
                    "filing cabinet, beside a chipped mug reading EMPLOYEE OF THE "
                    "MONTH. It reads your file with polite attention. \"A "
                    "CLERICAL ERROR,\" it says at last. \"YOU ARE ALIVE. I AM "
                    "SINCERELY SORRY: THE PEN SLIPPED, IT HAPPENS.\" It sets the "
                    "file down. \"I CAN PUT IT RIGHT. BUT THE REGULATIONS REQUIRE "
                    "PROOF THAT YOU HAVE TRULY LIVED TODAY, AND I AM BOUND BY THE "
                    "REGULATIONS AS YOU ARE BOUND BY THE LINE.\" The two points of "
                    "blue light rise towards you. \"LISTEN. IT CARRIES NO BLADE, "
                    "AND YET IT EMPTIED THESE BENCHES BEFORE I DID. IT APPEARS IN "
                    "NO REGISTER, AND IT IS WHAT FILLS THEM. NO ONE DIES OF IT, SO "
                    "THEY SAY — AND YET EVERY ONE OF YOU HAS DIED OF IT A LITTLE. "
                    "YOU HAVE JUST SPENT THE DAY IN ITS COMPANY. WHAT IS IT?\" A "
                    "pause. \"YOU HAVE THREE ANSWERS. IT IS THE FORM THAT REQUIRES "
                    "IT, NOT ME.\""
                ),
                "solution_words": ["wait", "queue", "line", "patien"],
                "riddle_master": (
                    "Death on duty, clerk at window 14 of the Bureau for the "
                    "Census of the Living and Assimilated. Speaks in small "
                    "capitals, in a deep voice that does not trouble the air on "
                    "its way over. Courteous, never mocking, sincerely sorry about "
                    "the administrative inconvenience; finds this form every bit "
                    "as absurd as you do and fills it in regardless, because it is "
                    "the office. Takes every answer seriously, even a wrong one, "
                    "and comments on it like a conscientious civil servant who "
                    "would have liked to be able to accept it."
                ),
                "no_match_hint": (
                    "The answer will not do. Death notes something in the margin "
                    "of the file, unhurried, and lays the pen down straight beside "
                    "the blotter."
                ),
                "failure_hint": (
                    "That was the third and final answer. Death closes the file "
                    "with infinite care, sets the mug out of harm's way, and takes "
                    "up the scythe leaning against the filing cabinet — unhurried, "
                    "without anger, the way one reaches for a tool one would "
                    "rather not have needed today."
                ),
                "triggers": {
                    "bonne_reponse": {
                        "match": (
                            "answering the riddle: the wait, waiting, the queue, "
                            "the line, standing in line, the time spent waiting "
                            "one's turn, time lost waiting. The answer must name "
                            "the ACT OF WAITING or the queue itself — neighbouring "
                            "but distinct notions such as boredom, time in "
                            "general, old age, paperwork, bureaucracy or "
                            "administration do NOT qualify "
                            "The answer counts whatever its phrasing: given on its own (\"the "
                            "track\") or wrapped in a sentence, including in the first person "
                            "and the past tense (\"the footprints I followed from the "
                            "village\") — what it NAMES is what matters, never how it is "
                            "worded."
                        ),
                        "outcome_hint": (
                            "That is the right answer: the wait — the one in the "
                            "line three leagues long, the one on the benches where "
                            "people still hold their tickets, the one the troll "
                            "has endured for twelve hundred years waiting on his "
                            "break, the one the player has just lived through all "
                            "day. Death dips the pen and corrects the register."
                        ),
                    },
                    "defier": {
                        "match": (
                            "attacking Death, refusing to answer the test, or "
                            "trying to correct the register oneself by seizing the "
                            "file or the pen"
                        ),
                        "outcome_hint": (
                            "The player refuses the procedure: Death sets the mug "
                            "out of reach, lifts the scythe from against the "
                            "filing cabinet, and takes guard without the least "
                            "anger — there is paperwork for this eventuality too."
                        ),
                    },
                },
            },
            "mort_combat": {
                "intro_override": (
                    "Death comes round window 14, and window 14 suddenly looks "
                    "very small. \"FOR YOUR INFORMATION,\" it says, raising the "
                    "scythe, \"THIS IS AN ADVERSARIAL PROCEDURE, NOT A PENALTY. "
                    "YOU HAVE THE RIGHT TO DEFEND YOURSELF UNTIL THE DEADLINE "
                    "EXPIRES.\" The two blue points incline politely. \"I WISH YOU "
                    "WELL OF IT, SINCERELY.\" Beneath the robe that still does not "
                    "stir in the draught there is nothing to open, no flaw to aim "
                    "for: only time can close this matter."
                ),
            },
            "epilogue_sagesse": {
                "text": (
                    "\"THE WAIT,\" Death confirms. \"THAT IS THE ANSWER.\" The pen "
                    "scratches, a stamp comes down, and somewhere in the building "
                    "a register gives you back your name. It hands you the "
                    "countersigned B-12 form and looks at you a moment longer than "
                    "necessary. \"I TAKE EVERYONE ONCE,\" it says, without any "
                    "menace. \"IT IS MY WORK, AND I DO IT WELL. BUT THOSE ON THE "
                    "BENCHES — I DID NOT TAKE THEM: THEY GAVE THEMSELVES AWAY IN "
                    "SMALL INSTALMENTS, ONE AFTERNOON AT A TIME, WAITING FOR THEIR "
                    "LIVES TO BEGIN.\" It lays the pen down straight beside the "
                    "blotter. \"YOU HAVE A GREAT MANY DAYS LEFT. DO NOT HAND THEM "
                    "TO ME IN ADVANCE.\" Outside, the line has not moved a single "
                    "step; you have."
                ),
            },
            "epilogue_combat": {
                "text": (
                    "Somewhere above you an administrative clock strikes, and "
                    "Death stops dead in the middle of a stroke. It lowers the "
                    "scythe, consults the file, then the clock, with the air of "
                    "someone checking a sum. \"DEADLINE EXPIRED. THE MATTER IS "
                    "FILED WITH NO FURTHER ACTION.\" It stamps the B-12 form and "
                    "hands it over without the slightest resentment; then it "
                    "stows the scythe against the filing cabinet and retrieves its "
                    "mug. \"YOU DEFENDED YOURSELF WELL. IT IS NOTED ON THE "
                    "FILE.\" Walking back past the benches, you notice the small "
                    "rectangle of card slipped between the pages of your form: a "
                    "summons, window 14, in forty years. The service, at least, is "
                    "punctual."
                ),
            },
        },
    },
}


# Miroirs anglais des scénarios écrits dans un fichier (scenarios/*.md, §1.1ter) :
# l'anglais y est OBLIGATOIRE, ces scénarios passent donc le test de complétude
# ci-dessous comme ceux du cœur, sans exception à écrire.
SCENARIOS_EN.update(SCENARIOS_EXTERNES_EN)

# Idem pour les créatures que ces fichiers amènent (lot 3) : leur miroir rejoint le
# bestiaire anglais, et `localize_enemy` les traduit sans savoir d'où elles viennent.
BESTIARY_EN.update(BESTIAIRE_EXTERNE_EN)


# ─── Localisation à l'exécution ───────────────────────────────────────────────

TRANSLATABLE_SCENE_FIELDS = (
    "text", "intro_override", "riddle_master", "no_match_hint", "failure_hint",
    "solution_words",
)
TRANSLATABLE_TRIGGER_FIELDS = ("match", "outcome_hint", "missing_hint")


def scenario_title(scenario_key: str, lang: str) -> str:
    base = SCENARIOS[scenario_key].get("title") or scenario_key.replace("_", " ").title()
    if lang == "en":
        return SCENARIOS_EN.get(scenario_key, {}).get("title") or base
    return base


def localized_scene(scenario_key: str, scene_id: str, lang: str) -> dict:
    """Copie de la scène avec ses champs de texte dans la langue demandée — la
    mécanique (type, transitions, ids, récompenses) reste celle de scenario.py."""
    scene = SCENARIOS[scenario_key]["scenes"][scene_id]
    if lang != "en":
        return scene
    tr = SCENARIOS_EN.get(scenario_key, {}).get("scenes", {}).get(scene_id, {})
    if not tr:
        return scene
    out = copy.deepcopy(scene)
    for field in TRANSLATABLE_SCENE_FIELDS:
        if field in tr:
            out[field] = tr[field]
    if "triggers" in out:
        tr_triggers = tr.get("triggers", {})
        for trigger in out["triggers"]:
            tt = tr_triggers.get(trigger["id"], {})
            for field in TRANSLATABLE_TRIGGER_FIELDS:
                if field in tt:
                    trigger[field] = tt[field]
    return out


def localize_enemy(enemy: dict, lang: str) -> dict:
    """Applique la traduction sur une INSTANCE d'ennemi (issue de make_enemy) :
    nom, intro, personnalité et finisher (description pour le matching,
    victory_hint pour la narration). Mute et renvoie l'instance."""
    if lang != "en":
        return enemy
    tr = BESTIARY_EN.get(enemy["key"], {})
    for field in ("name", "intro", "personality"):
        if field in tr:
            enemy[field] = tr[field]
    if enemy.get("finisher") and tr.get("finisher"):
        enemy["finisher"] = dict(enemy["finisher"])
        enemy["finisher"].update(tr["finisher"])
    return enemy


# ─── Test de complétude ───────────────────────────────────────────────────────

def missing_translations() -> list:
    """Liste des champs traduisibles sans traduction anglaise — vide si complet.
    Toute scène/fiche ajoutée sans son anglais rend ce contrôle rouge."""
    missing = []
    for skey, scen in SCENARIOS.items():
        tr_scen = SCENARIOS_EN.get(skey)
        if not tr_scen:
            missing.append(f"scénario {skey} : absent de SCENARIOS_EN")
            continue
        if scen.get("title") and not tr_scen.get("title"):
            missing.append(f"{skey} : title")
        for sid, scene in scen["scenes"].items():
            tr_scene = tr_scen.get("scenes", {}).get(sid)
            if tr_scene is None:
                missing.append(f"{skey}/{sid} : scène absente")
                continue
            for field in TRANSLATABLE_SCENE_FIELDS:
                if field in scene and field not in tr_scene:
                    missing.append(f"{skey}/{sid} : {field}")
            for trigger in scene.get("triggers", []):
                tt = tr_scene.get("triggers", {}).get(trigger["id"])
                if tt is None:
                    missing.append(f"{skey}/{sid} : déclencheur {trigger['id']}")
                    continue
                for field in TRANSLATABLE_TRIGGER_FIELDS:
                    if field in trigger and field not in tt:
                        missing.append(f"{skey}/{sid}/{trigger['id']} : {field}")
    for bkey, fiche in BESTIARY.items():
        tr = BESTIARY_EN.get(bkey)
        if tr is None:
            missing.append(f"bestiaire {bkey} : absent de BESTIARY_EN")
            continue
        for field in ("name", "intro", "personality"):
            if field not in tr:
                missing.append(f"bestiaire {bkey} : {field}")
        if fiche.get("finisher"):
            trf = tr.get("finisher", {})
            for field in ("description", "victory_hint"):
                if field not in trf:
                    missing.append(f"bestiaire {bkey} : finisher.{field}")
    for item_id in ITEMS:
        if item_id not in ITEMS_EN:
            missing.append(f"objet {item_id}")
    for tone in TONES:
        if tone not in TONES_EN:
            missing.append(f"ton {tone} : libellé anglais")
    return missing


if __name__ == "__main__":
    problems = missing_translations()
    if problems:
        print(f"{len(problems)} traduction(s) manquante(s) :")
        for p in problems:
            print(" -", p)
        sys.exit(1)
    print("OK — traductions anglaises complètes (scénarios, bestiaire, objets)")
