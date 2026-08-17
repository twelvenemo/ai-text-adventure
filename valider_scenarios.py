"""
Contrôle d'INTÉGRITÉ DU GRAPHE des scénarios — à rejouer après toute écriture ou
retouche de scénario (REGLES_JEU.md §1.7bis, §1.13 ; docs/scenarios/README.md).

Pourquoi ce fichier existe : un scénario est un graphe écrit à la main, et ses
erreurs ne se voient pas à la lecture. Une transition qui pointe vers une scène
renommée, un déclencheur sans transition, un `max_attempts` sans `ECHEC_FINAL`, une
scène orpheline qu'aucun chemin n'atteint : rien de tout cela ne casse à l'import.
Ça casse en PARTIE, par un `KeyError` au milieu d'une narration, chez le joueur.
Ce contrôle déplace ces erreurs de la partie vers l'écriture.

Il vérifie, dans l'ordre :
- la déclaration du scénario (titre, ton connu, scène de départ existante) ;
- les champs de chaque scène (aucun champ inconnu — le piège de la faute de frappe,
  qui rend un champ silencieusement mort) ;
- les issues obligatoires par type de scène, et les cibles de transition ;
- l'atteignabilité : toute scène doit être atteinte depuis le départ, et END_VICTORY
  doit être atteignable ;
- les énigmes : déclencheurs, essais limités, objets requis réellement obtenables
  dans le scénario (une clé exigée mais jamais donnée est un blocage définitif) ;
- les tells de finisher (§1.7bis), DANS LES DEUX LANGUES : l'`intro` du bestiaire et
  tout `intro_override` d'un combat dont l'ennemi a une mise à mort cachée DOIVENT
  porter son tell, sans quoi l'indice disparaît et la faille devient du
  guess-the-verb — et l'anglais est la langue par défaut du jeu ;
- les fichiers attendus : vignette d'intro servie au menu, fiche de référence
  docs/scenarios/<clé>.md.

Deux niveaux de gravité, et la distinction est nette :
- ERREUR : le jeu casse, ou une règle de conception est violée. Sortie non nulle.
- AVERTISSEMENT : hygiène de contenu (fiche de référence absente, objet déclaré et
  jamais utilisé). Sortie nulle, sauf avec --strict.

Usage :
    python3 valider_scenarios.py                    # tout, résumé compact
    python3 valider_scenarios.py --scenario le_val_des_ecorches
    python3 valider_scenarios.py --strict           # les avertissements deviennent bloquants
    python3 valider_scenarios.py --verbeux          # détail scène par scène

Aucun appel LLM, aucune dépendance réseau : c'est un contrôle statique, instantané.
Le pendant côté modèle est `audit_matching.py` (le seul contrat qui dépend du LLM).
"""

import argparse
import sys
import unicodedata
from pathlib import Path

import scenario
from bestiaire import BESTIARY

# `translations` n'est PAS importé ici : ce module est appelé par `scenario_md.py`
# pendant l'import de `scenario.py` (chargement des scénarios externes), et
# `translations` importe `scenario`. Le miroir anglais arrive donc par paramètre
# (`scenario_en`), et l'import ne se fait qu'aux points d'entrée en ligne de commande.

RACINE = Path(__file__).parent

# ─── Tables du contrat ────────────────────────────────────────────────────────

CHAMPS_SCENARIO = {"title", "tone", "start", "scenes"}

# Champs autorisés par type de scène. Tout champ absent de cette table est une faute
# de frappe : le moteur l'ignorerait en silence (le piège le plus coûteux à trouver).
CHAMPS_AUTORISES = {
    "narration": {"type", "text", "transitions"},
    "narrative": {"type", "text", "transitions", "resolution", "reward", "penalty"},
    "combat": {"type", "transitions", "enemy_key", "intro_override"},
    "rest": {"type", "text", "transitions", "restore_fraction"},
    "enigme": {
        "type", "text", "transitions", "triggers", "max_attempts",
        "no_match_hint", "failure_hint", "riddle_master", "solution_words",
    },
}

CHAMPS_REQUIS = {
    "narration": {"text", "transitions"},
    "narrative": {"text", "transitions"},
    "combat": {"transitions"},
    "rest": {"text", "transitions"},
    "enigme": {"text", "transitions", "triggers"},
}

# Issues que le moteur produit pour un type de scène donné : celles qu'il FAUT
# déclarer, et celles qu'on peut ajouter. Une issue non déclarée = KeyError en partie ;
# une issue déclarée en trop = branche morte, souvent le signe d'un renommage oublié.
ISSUES_REQUISES = {
    "narration": {"continue"},
    "narrative": {"REUSSITE", "PARTIEL", "ECHEC"},
    "combat": {"victory", "flee"},
    "rest": {"continue"},
}
# "defeat" est implicite (main.resolve_transition retombe sur END_DEFEAT), mais peut
# être déclaré pour envoyer ailleurs qu'à la mort.
ISSUES_OPTIONNELLES = {"narrative": {"defeat"}, "combat": {"defeat"}}

CHAMPS_TRIGGER = {"id", "match", "requires_items", "gives_item", "outcome_hint", "missing_hint"}

RESOLUTIONS = {"chance", "jugement"}
RESSOURCES = {"hp", "stamina", "magic"}

FINS = {scenario.END_VICTORY, scenario.END_DEFEAT, scenario.END_FLEE}

# ─── Tells des finishers (§1.7bis) ────────────────────────────────────────────
# La règle « tout intro_override doit porter le tell » n'est vérifiable que si l'on
# dit, ici, à quoi se reconnaît le tell de chaque créature. C'est la trace
# vérifiable de la règle : ajouter un ennemi à finisher SANS l'inscrire ici est une
# erreur, pour que la table ne puisse pas prendre du retard sur le bestiaire.
# Au moins un de ces mots doit apparaître (accents et casse indifférents).
# Les deux langues sont contrôlées : l'anglais est la langue PAR DÉFAUT du jeu
# (translations.DEFAULT_LANG), un tell perdu dans le miroir anglais est perdu pour
# la majorité des parties.
TELLS = {
    "troll_des_cavernes": {"fr": ["fissure"], "en": ["crack"]},
    "gobelin_eclaireur": {"fr": ["gris-gris", "gris gris", "breloque"], "en": ["charm", "trinket"]},
    "golem_de_pierre": {"fr": ["rune"], "en": ["rune"]},
    "bandit_des_trois_chemins": {
        "fr": ["vide", "ravin", "bord", "precipice"],
        "en": ["drop", "void", "edge", "ravine", "chasm"],
    },
    "fossoyeur_pendu": {"fr": ["corde", "chanvre"], "en": ["rope", "hemp"]},
    "goule_du_charnier": {"fr": ["benitier", "eau benite"], "en": ["font", "holy water"]},
    "ecorche_errant": {"fr": ["couture", "fil noir"], "en": ["seam", "stitch", "thread"]},
    "charognard_des_fosses": {"fr": ["panse"], "en": ["paunch", "belly"]},
    "drone_de_maintenance": {"fr": ["noyau"], "en": ["core"]},
    "troll_du_peage": {
        "fr": ["gousset", "pointage", "pause", "horaire"],
        "en": ["watch", "timesheet", "break", "hours"],
    },
}

LANGUES = ("fr", "en")


def _plie(texte: str) -> str:
    """Minuscules sans accents : le tell est cherché dans une prose accentuée, la
    table des mots n'a pas à porter les accents pour être juste."""
    decompose = unicodedata.normalize("NFD", texte.lower())
    return "".join(c for c in decompose if unicodedata.category(c) != "Mn")


def _mots_du_tell(enemy_key: str, lang: str) -> list:
    return TELLS.get(enemy_key, {}).get(lang, [])


def _porte_un_tell(texte: str, enemy_key: str, lang: str) -> bool:
    plie = _plie(texte)
    return any(_plie(mot) in plie for mot in _mots_du_tell(enemy_key, lang))


# ─── Rapport ──────────────────────────────────────────────────────────────────


class Rapport:
    """Collecte les anomalies en gardant leur localisation (scénario, scène), pour
    que le message dise toujours OÙ regarder — c'est tout l'intérêt de l'outil."""

    def __init__(self):
        self.erreurs = []
        self.avertissements = []

    def erreur(self, cle, sid, message):
        self.erreurs.append((cle, sid, message))

    def avertissement(self, cle, sid, message):
        self.avertissements.append((cle, sid, message))


def _situer(cle, sid):
    return f"{cle} / {sid}" if sid else cle


# ─── Contrôles ────────────────────────────────────────────────────────────────


def valider_bestiaire(rapport: Rapport) -> None:
    """Le bestiaire n'est pas un graphe, mais il porte la règle des tells : une
    créature à finisher dont l'intro ne télégraphie rien rend la faille indevinable."""
    import translations

    fiches = {"fr": BESTIARY, "en": translations.BESTIARY_EN}
    for enemy_key, fiche in BESTIARY.items():
        if not fiche.get("finisher"):
            continue
        if enemy_key not in TELLS:
            rapport.erreur(
                "bestiaire", enemy_key,
                "ennemi à finisher absent de la table TELLS de valider_scenarios.py : "
                "inscrire les mots de son tell, sans quoi la règle §1.7bis n'est plus "
                "vérifiable sur ses intro_override.",
            )
            continue
        for lang in LANGUES:
            traduite = fiches[lang].get(enemy_key)
            if traduite is None:
                continue  # miroir manquant : c'est le test de complétude de translations.py
            if not _porte_un_tell(traduite.get("intro", ""), enemy_key, lang):
                rapport.erreur(
                    "bestiaire", f"{enemy_key} [{lang}]",
                    f"son `intro` ne porte pas son tell ({', '.join(_mots_du_tell(enemy_key, lang))}) : "
                    "la faille devient du guess-the-verb (§1.7bis).",
                )
            if not _porte_un_tell(traduite.get("personality", ""), enemy_key, lang):
                rapport.avertissement(
                    "bestiaire", f"{enemy_key} [{lang}]",
                    "sa `personality` ne reprend pas son tell : l'indice ne sera pas "
                    "rappelé en cours de combat (§1.7bis, l'intro reste la garantie).",
                )

    utilises = {
        sc.get("enemy_key")
        for scn in scenario.SCENARIOS.values()
        for sc in scn["scenes"].values()
        if sc["type"] == "combat"
    }
    for enemy_key in BESTIARY:
        if enemy_key not in utilises:
            rapport.avertissement("bestiaire", enemy_key, "fiche jamais utilisée par un scénario.")


def valider_scene(cle: str, sid: str, sc: dict, ids: set, rapport: Rapport, scene_en: dict = None) -> None:
    type_scene = sc.get("type")
    if type_scene not in CHAMPS_AUTORISES:
        rapport.erreur(cle, sid, f"type de scène inconnu : « {type_scene} ».")
        return

    inconnus = set(sc) - CHAMPS_AUTORISES[type_scene]
    if inconnus:
        rapport.erreur(
            cle, sid,
            f"champ(s) inconnu(s) pour une scène « {type_scene} » : "
            f"{', '.join(sorted(inconnus))} — le moteur les ignore en silence.",
        )
    manquants = CHAMPS_REQUIS[type_scene] - set(sc)
    if manquants:
        rapport.erreur(cle, sid, f"champ(s) obligatoire(s) manquant(s) : {', '.join(sorted(manquants))}.")
    if "text" in sc and not str(sc["text"]).strip():
        rapport.erreur(cle, sid, "le champ `text` est vide.")

    valider_transitions(cle, sid, sc, type_scene, ids, rapport)

    if type_scene == "narrative":
        valider_narrative(cle, sid, sc, rapport)
    elif type_scene == "combat":
        valider_combat(cle, sid, sc, rapport, scene_en)
    elif type_scene == "rest":
        fraction = sc.get("restore_fraction", 0.5)
        if not isinstance(fraction, (int, float)) or not 0 < fraction <= 1:
            rapport.erreur(cle, sid, f"`restore_fraction` doit être dans ]0, 1] (lu : {fraction!r}).")
    elif type_scene == "enigme":
        valider_enigme(cle, sid, sc, rapport)


def valider_transitions(cle, sid, sc, type_scene, ids, rapport) -> None:
    transitions = sc.get("transitions")
    if not isinstance(transitions, dict):
        return

    for issue, cible in transitions.items():
        if cible in FINS:
            continue
        if cible not in ids:
            proches = ", ".join(sorted(ids)[:8])
            rapport.erreur(
                cle, sid,
                f"la transition « {issue} » mène à « {cible} », qui n'existe pas. "
                f"Scènes déclarées : {proches}…",
            )

    if type_scene == "enigme":
        return  # ses issues sont les ids de déclencheurs : contrôlées par valider_enigme

    requises = ISSUES_REQUISES[type_scene]
    absentes = requises - set(transitions)
    if absentes:
        rapport.erreur(
            cle, sid,
            f"issue(s) obligatoire(s) non déclarée(s) pour une scène « {type_scene} » : "
            f"{', '.join(sorted(absentes))} — KeyError en partie si elle survient.",
        )
    en_trop = set(transitions) - requises - ISSUES_OPTIONNELLES.get(type_scene, set())
    if en_trop:
        rapport.erreur(
            cle, sid,
            f"issue(s) que le moteur ne produit jamais pour une scène « {type_scene} » : "
            f"{', '.join(sorted(en_trop))} — branche morte (renommage oublié ?).",
        )


def valider_narrative(cle, sid, sc, rapport) -> None:
    resolution = sc.get("resolution")
    if resolution is None:
        rapport.avertissement(cle, sid, "pas de `resolution` : repli implicite sur « chance ».")
    elif resolution not in RESOLUTIONS:
        rapport.erreur(cle, sid, f"`resolution` inconnue : « {resolution} » (attendu : {', '.join(sorted(RESOLUTIONS))}).")

    reward = sc.get("reward")
    if reward is not None:
        if reward.get("resource") not in RESSOURCES:
            rapport.erreur(cle, sid, f"`reward.resource` inconnue : {reward.get('resource')!r}.")
        if not isinstance(reward.get("amount"), int) or reward["amount"] <= 0:
            rapport.erreur(cle, sid, f"`reward.amount` doit être un entier positif (lu : {reward.get('amount')!r}).")

    penalty = sc.get("penalty")
    if penalty is not None:
        if not isinstance(penalty.get("amount"), int) or penalty["amount"] <= 0:
            rapport.erreur(cle, sid, f"`penalty.amount` doit être un entier positif (lu : {penalty.get('amount')!r}).")
        if "resource" in penalty:
            rapport.avertissement(cle, sid, "`penalty.resource` est ignoré : une pénalité coûte toujours des PV.")


def valider_combat(cle, sid, sc, rapport, scene_en=None) -> None:
    enemy_key = sc.get("enemy_key")
    if enemy_key is None:
        rapport.avertissement(cle, sid, "pas d'`enemy_key` : l'ennemi sera tiré au hasard dans le bestiaire.")
        return
    if enemy_key not in BESTIARY:
        rapport.erreur(cle, sid, f"`enemy_key` « {enemy_key} » absente du bestiaire.")
        return
    if not BESTIARY[enemy_key].get("finisher"):
        return

    for lang, override in _overrides(sc, scene_en):
        if not _porte_un_tell(override, enemy_key, lang):
            rapport.erreur(
                cle, f"{sid} [{lang}]",
                f"l'`intro_override` remplace l'intro de {enemy_key} sans reprendre son tell "
                f"({', '.join(_mots_du_tell(enemy_key, lang))}) : la mise à mort cachée "
                "devient indevinable ici (§1.7bis).",
            )


def _overrides(sc, scene_en):
    """Les `intro_override` d'une scène de combat, langue par langue — le miroir
    anglais compte autant que le français, c'est même lui que voit une partie par
    défaut. Un miroir absent n'est pas signalé ici : c'est le test de complétude de
    translations.py qui en a la charge."""
    if sc.get("intro_override"):
        yield "fr", sc["intro_override"]
    if (scene_en or {}).get("intro_override"):
        yield "en", scene_en["intro_override"]


def valider_enigme(cle, sid, sc, rapport) -> None:
    triggers = sc.get("triggers")
    if not isinstance(triggers, list) or not triggers:
        rapport.erreur(cle, sid, "une scène « enigme » doit déclarer au moins un déclencheur.")
        return

    vus = set()
    for i, trigger in enumerate(triggers):
        tid = trigger.get("id")
        etiquette = tid or f"déclencheur n°{i + 1}"
        inconnus = set(trigger) - CHAMPS_TRIGGER
        if inconnus:
            rapport.erreur(cle, sid, f"déclencheur « {etiquette} » : champ(s) inconnu(s) {', '.join(sorted(inconnus))}.")
        if not tid:
            rapport.erreur(cle, sid, f"{etiquette} : pas d'`id`.")
            continue
        if tid in vus:
            rapport.erreur(cle, sid, f"deux déclencheurs portent l'id « {tid} ».")
        vus.add(tid)
        if tid in (scenario.ENIGME_ECHEC_FINAL, "AUCUN"):
            rapport.erreur(cle, sid, f"« {tid} » est une valeur réservée du matching : elle ne peut pas être un id de déclencheur.")
        if not str(trigger.get("match", "")).strip():
            rapport.erreur(cle, sid, f"déclencheur « {tid} » : `match` vide — rien à faire matcher au LLM.")
        if not str(trigger.get("outcome_hint", "")).strip():
            rapport.erreur(cle, sid, f"déclencheur « {tid} » : `outcome_hint` vide — la narration de réussite n'a aucun fait.")

        gives = trigger.get("gives_item")
        if gives is not None and gives not in scenario.ITEMS:
            rapport.erreur(cle, sid, f"déclencheur « {tid} » : `gives_item` « {gives} » absent de scenario.ITEMS.")
        requis = trigger.get("requires_items") or []
        for item in requis:
            if item not in scenario.ITEMS:
                rapport.erreur(cle, sid, f"déclencheur « {tid} » : `requires_items` « {item} » absent de scenario.ITEMS.")
        if requis and not str(trigger.get("missing_hint", "")).strip():
            rapport.erreur(
                cle, sid,
                f"déclencheur « {tid} » : `requires_items` sans `missing_hint` — quand l'objet "
                "manque, la narration n'a rien à dire au joueur.",
            )

    transitions = sc.get("transitions") or {}
    sans_transition = vus - set(transitions)
    if sans_transition:
        rapport.erreur(
            cle, sid,
            f"déclencheur(s) sans transition : {', '.join(sorted(sans_transition))} — "
            "KeyError dès qu'un joueur les déclenche.",
        )
    orphelines = set(transitions) - vus - {scenario.ENIGME_ECHEC_FINAL}
    if orphelines:
        rapport.erreur(
            cle, sid,
            f"transition(s) sans déclencheur correspondant : {', '.join(sorted(orphelines))}.",
        )

    max_attempts = sc.get("max_attempts")
    a_echec_final = scenario.ENIGME_ECHEC_FINAL in transitions
    if max_attempts is not None:
        if not isinstance(max_attempts, int) or max_attempts <= 0:
            rapport.erreur(cle, sid, f"`max_attempts` doit être un entier positif (lu : {max_attempts!r}).")
        if not a_echec_final:
            rapport.erreur(
                cle, sid,
                f"`max_attempts` sans transition « {scenario.ENIGME_ECHEC_FINAL} » : "
                "le joueur épuise ses essais et le moteur n'a nulle part où l'envoyer.",
            )
        if not str(sc.get("failure_hint", "")).strip():
            rapport.avertissement(cle, sid, "essais limités sans `failure_hint` : la dernière tentative ratée n'a rien à raconter.")
        if not str(sc.get("no_match_hint", "")).strip():
            rapport.avertissement(cle, sid, "essais limités sans `no_match_hint` : les tentatives ratées seront racontées à vide.")
    elif a_echec_final:
        rapport.erreur(
            cle, sid,
            f"transition « {scenario.ENIGME_ECHEC_FINAL} » sans `max_attempts` : "
            "issue jamais produite, branche morte.",
        )

    for mot in sc.get("solution_words") or []:
        if mot != mot.lower():
            rapport.erreur(
                cle, sid,
                f"`solution_words` : « {mot} » n'est pas en minuscules — la garde anti-fuite "
                "compare sur le texte en minuscules et ne le verra jamais.",
            )


def valider_atteignabilite(cle: str, scn: dict, rapport: Rapport) -> None:
    scenes = scn["scenes"]
    depart = scn.get("start")
    if depart not in scenes:
        return  # déjà signalé par valider_scenario

    atteintes, a_voir = set(), [depart]
    while a_voir:
        sid = a_voir.pop()
        if sid in atteintes:
            continue
        atteintes.add(sid)
        for cible in (scenes[sid].get("transitions") or {}).values():
            if cible in scenes:
                a_voir.append(cible)

    for sid in sorted(set(scenes) - atteintes):
        rapport.erreur(cle, sid, "scène jamais atteinte depuis le départ (transition oubliée ou scène morte).")

    fins = {
        cible
        for sid in atteintes
        for cible in (scenes[sid].get("transitions") or {}).values()
        if cible in FINS
    }
    if scenario.END_VICTORY not in fins:
        rapport.erreur(cle, "", "aucun chemin ne mène à END_VICTORY : le scénario ne peut pas être gagné.")


def valider_objets(cle: str, scn: dict, rapport: Rapport) -> None:
    """Un objet exigé mais que le scénario ne donne jamais est un blocage définitif :
    l'inventaire est propre à la partie, rien ne peut venir d'ailleurs."""
    donnes, exiges = set(), {}
    for sid, sc in scn["scenes"].items():
        for trigger in sc.get("triggers") or []:
            if trigger.get("gives_item"):
                donnes.add(trigger["gives_item"])
            for item in trigger.get("requires_items") or []:
                exiges.setdefault(item, []).append(sid)

    for item, scenes in sorted(exiges.items()):
        if item not in donnes:
            rapport.erreur(
                cle, ", ".join(sorted(scenes)),
                f"l'objet « {item} » est exigé mais aucun déclencheur du scénario ne le "
                "donne : le joueur ne pourra jamais passer.",
            )


def valider_fichiers(cle: str, scn: dict, rapport: Rapport) -> None:
    vignette = RACINE / "static" / "images" / f"{cle}" / f"{scn.get('start')}.jpg"
    if not vignette.exists():
        rapport.erreur(cle, "", f"vignette d'intro absente : {vignette.relative_to(RACINE)} (servie au menu).")
    fiche = RACINE / "docs" / "scenarios" / f"{cle}.md"
    if not fiche.exists():
        rapport.avertissement(cle, "", f"fiche de référence absente : {fiche.relative_to(RACINE)} (voir docs/scenarios/README.md).")


def valider_scenario(cle: str, scn: dict, rapport: Rapport, verbeux: bool = False,
                     fichiers: bool = True, scenario_en: dict = None) -> None:
    """Valide un scénario — celui du code comme un candidat qui n'est pas encore
    chargé (`scenario_md.py` s'en sert sur un fichier en cours de lecture). `fichiers`
    couvre la vignette et la fiche de référence, hors sujet pour une contribution ;
    `scenario_en` est le miroir anglais, passé plutôt qu'importé (voir l'en-tête)."""
    inconnus = set(scn) - CHAMPS_SCENARIO
    if inconnus:
        rapport.erreur(cle, "", f"champ(s) de scénario inconnu(s) : {', '.join(sorted(inconnus))}.")
    if not str(scn.get("title", "")).strip():
        rapport.erreur(cle, "", "pas de `title` : le menu afficherait la clé, dont les accents sont perdus.")
    ton = scn.get("tone")
    if ton is None:
        rapport.avertissement(cle, "", f"pas de `tone` : repli sur « {scenario.DEFAULT_TONE} ».")
    elif ton not in scenario.TONES:
        rapport.erreur(cle, "", f"ton inconnu : « {ton} » (registres : {', '.join(sorted(scenario.TONES))}).")

    scenes = scn.get("scenes") or {}
    if not scenes:
        rapport.erreur(cle, "", "aucune scène.")
        return
    if scn.get("start") not in scenes:
        rapport.erreur(cle, "", f"la scène de départ « {scn.get('start')} » n'existe pas.")

    ids = set(scenes)
    collisions = ids & FINS
    if collisions:
        rapport.erreur(cle, "", f"id(s) de scène en collision avec une fin de scénario : {', '.join(sorted(collisions))}.")

    scenes_en = (scenario_en or {}).get("scenes", {})
    for sid in sorted(scenes):
        if verbeux:
            print(f"    · {sid} ({scenes[sid].get('type')})")
        valider_scene(cle, sid, scenes[sid], ids, rapport, scenes_en.get(sid))

    valider_atteignabilite(cle, scn, rapport)
    valider_objets(cle, scn, rapport)
    if fichiers:
        valider_fichiers(cle, scn, rapport)


def valider_objets_globaux(rapport: Rapport) -> None:
    utilises = {
        trigger.get("gives_item")
        for scn in scenario.SCENARIOS.values()
        for sc in scn["scenes"].values()
        for trigger in sc.get("triggers") or []
    }
    for item in scenario.ITEMS:
        if item not in utilises:
            rapport.avertissement("scenario.ITEMS", item, "objet déclaré qu'aucun déclencheur ne donne.")


def main_validation() -> int:
    ap = argparse.ArgumentParser(description="Contrôle d'intégrité du graphe des scénarios.")
    ap.add_argument("--scenario", help="ne valider qu'un scénario (clé)")
    ap.add_argument("--strict", action="store_true", help="les avertissements deviennent bloquants")
    ap.add_argument("--verbeux", action="store_true", help="lister les scènes au fil du contrôle")
    args = ap.parse_args()

    if args.scenario and args.scenario not in scenario.SCENARIOS:
        print(f"Scénario inconnu : « {args.scenario} ». Connus : {', '.join(sorted(scenario.SCENARIOS))}")
        return 2

    cles = [args.scenario] if args.scenario else list(scenario.SCENARIOS)
    rapport = Rapport()

    if not args.scenario:
        valider_bestiaire(rapport)
        valider_objets_globaux(rapport)

    import translations  # ici seulement : voir la note d'import en tête de module

    externes = getattr(scenario, "SCENARIOS_EXTERNES", set())
    total_scenes = 0
    for cle in cles:
        scn = scenario.SCENARIOS[cle]
        nb = len(scn.get("scenes") or {})
        total_scenes += nb
        origine = " (fichier)" if cle in externes else ""
        print(f"  {cle} — {nb} scènes{origine}")
        # Un scénario venu d'un fichier n'a ni vignette ni fiche de référence à fournir.
        valider_scenario(cle, scn, rapport, verbeux=args.verbeux,
                         fichiers=cle not in externes,
                         scenario_en=translations.SCENARIOS_EN.get(cle))

    print(f"\n{'=' * 76}")
    print(f"{len(cles)} scénario(s), {total_scenes} scènes — "
          f"{len(rapport.erreurs)} erreur(s), {len(rapport.avertissements)} avertissement(s)")

    if rapport.erreurs:
        print("\nERREURS — le jeu casse ou une règle de conception est violée :")
        for cle, sid, message in rapport.erreurs:
            print(f"  ✗ {_situer(cle, sid)} :\n      {message}")
    if rapport.avertissements:
        print("\nAVERTISSEMENTS — hygiène de contenu, le jeu tourne :")
        for cle, sid, message in rapport.avertissements:
            print(f"  · {_situer(cle, sid)} :\n      {message}")

    if rapport.erreurs:
        return 1
    if rapport.avertissements and args.strict:
        print("\n--strict : les avertissements sont bloquants.")
        return 1
    print("\nGraphe intègre : toutes les transitions aboutissent, toutes les scènes sont "
          "atteintes, toutes les issues sont déclarées.")
    return 0


if __name__ == "__main__":
    sys.exit(main_validation())
