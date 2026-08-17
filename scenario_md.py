"""
Scénarios écrits dans un FICHIER MARKDOWN — analyseur, validation et export
(lots 1 et 2 de docs/etude_scenario_markdown.md ; REGLES_JEU.md §1.1ter).

Objectif : ajouter un scénario complet sans toucher au code. Un fichier `.md` déposé
dans `scenarios/` devient un scénario jouable, à égalité avec ceux de `scenario.py` —
même moteur, même combat, même chaîne LLM, qui ignorent tout de son origine.

FORMAT — une seule règle à retenir :
    les lignes « clé: valeur » collées au titre sont de la MÉCANIQUE,
    tout ce qui vient après la première ligne vide est de la PROSE.

    ---
    key: le_phare_du_bout_du_monde
    title: Le Phare du Bout du Monde
    title_en: The Lighthouse at the End of the World
    tone: horrifique
    start: intro
    ---

    ## scene: intro
    type: narration
    transitions: {continue: la_greve}

    La lampe du phare s'est éteinte il y a trois nuits, et personne n'est redescendu.

    -- en --
    The lighthouse lamp went out three nights ago, and no one has come back down.

Les noms de champs sont EXACTEMENT ceux de `scenario.py` (`type`, `transitions`,
`max_attempts`, `solution_words`…) : le contributeur lit `REGLES_JEU.md` et les fiches
de `docs/scenarios/` sans avoir à traduire un second vocabulaire.

L'ANGLAIS EST OBLIGATOIRE (décision Cédric du 2026-08-17, §1.14bis) : chaque champ
traduisible doit fournir son miroir — suffixe `_en` pour les champs mécaniques
(`match_en`, `riddle_master_en`…), bloc `-- en --` pour la prose. Un fichier sans son
anglais est refusé, avec la liste exacte de ce qui manque.

Pas de YAML, et c'est délibéré : la mécanique se réduit à des scalaires, des listes
plates et des dictionnaires plats. Un analyseur de vingt lignes couvre la grammaire,
donne des messages situés (fichier, ligne, scène) — ce qui est TOUT l'enjeu du lot 2 —
et supprime au passage la question de `yaml.safe_load` (§4.5 de l'étude) : un fichier
de scénario ne peut structurellement rien exprimer d'autre que du texte. La valeur
d'une clé est lue TELLE QUELLE, ce qui règle le piège classique du YAML — une prose
qui contient un deux-points, un guillemet ou une apostrophe ne casse rien.

Un fichier invalide n'empêche JAMAIS le jeu de démarrer : il est écarté, bruyamment,
et les autres scénarios se chargent (`charger_dossier`). Le contrôle complet est ici :

    python3 scenario_md.py                 # valide scenarios/ et les exemples
    python3 scenario_md.py --exporter la_ruse_du_gobelin > mon_scenario.md
    python3 scenario_md.py --test          # aller-retour : export puis relecture

La validation du GRAPHE n'est pas réécrite ici : elle est déléguée à
`valider_scenarios.py` (lot 0), dont les constats sont re-situés sur la ligne du
fichier fautif. C'est la raison d'être de ce lot 0.
"""

import argparse
import re
import sys
import textwrap
import unicodedata
from pathlib import Path

RACINE = Path(__file__).parent
DOSSIER_SCENARIOS = RACINE / "scenarios"

# Fichiers de `scenarios/` qui ne sont pas des scénarios.
FICHIERS_IGNORES = {"README.md"}

# ─── Grammaire ────────────────────────────────────────────────────────────────

RE_TITRE = re.compile(r"^(#{2,3})\s+([^:]+?)\s*:\s*(.+?)\s*$")
RE_CHAMP = re.compile(r"^([a-z][a-z0-9_]*)\s*:\s*(.*)$")
RE_SUITE = re.compile(r"^\s{2,}(\S.*)$")
RE_BASCULE_EN = re.compile(r"^\s*--+\s*en\s*--+\s*$", re.IGNORECASE)
# Commentaires : une citation Markdown (« > … ») et le titre de niveau 1 du document
# sont ignorés partout. C'est ce qui permet un modèle ANNOTÉ (étude §4.4) et un fichier
# qui reste agréable à lire tel quel sur GitHub.
RE_COMMENTAIRE = re.compile(r"^\s*>|^#\s")
DELIMITEUR = "---"

MOTS_SCENE = {"scene", "scenes"}
MOTS_TRIGGER = {"trigger", "triggers", "declencheur", "declencheurs"}

CHAMPS_ENTETE = {"key", "title", "tone", "start"}

# Champs mécaniques d'une scène (le texte, lui, s'écrit en prose sous la scène).
CHAMPS_SCENE = {
    "type", "transitions", "resolution", "reward", "penalty", "restore_fraction",
    "enemy_key", "max_attempts", "no_match_hint", "failure_hint", "riddle_master",
    "solution_words",
}
CHAMPS_TRIGGER = {"match", "outcome_hint", "missing_hint", "gives_item", "requires_items"}

# Champs qui exigent leur miroir anglais (suffixe _en).
TRADUISIBLES_SCENE = {"no_match_hint", "failure_hint", "riddle_master", "solution_words"}
TRADUISIBLES_TRIGGER = {"match", "outcome_hint", "missing_hint"}

# La prose d'une scène de combat EST son intro_override : le texte qu'on écrit sous un
# combat est ce que le joueur lit quand l'affrontement s'engage.
PROSE_PAR_TYPE = {"combat": "intro_override"}
PROSE_DEFAUT = "text"

LARGEUR_EXPORT = 88


def _fins(inverse: bool = False) -> dict:
    """Les fins de scénario s'écrivent avec leur nom lisible (`END_VICTORY`), jamais
    avec la valeur interne (`__victoire__`). L'import est différé : ce module est chargé
    depuis `scenario.py` lui-même (les constantes, elles, sont déjà définies)."""
    import scenario

    table = {
        "END_VICTORY": scenario.END_VICTORY,
        "END_DEFEAT": scenario.END_DEFEAT,
        "END_FLEE": scenario.END_FLEE,
    }
    return {v: k for k, v in table.items()} if inverse else table


def _plier(texte: str) -> str:
    """Minuscules sans accents — pour reconnaître « scène » comme « scene »."""
    decompose = unicodedata.normalize("NFD", texte.lower())
    return "".join(c for c in decompose if unicodedata.category(c) != "Mn")


# ─── Anomalies ────────────────────────────────────────────────────────────────


class Anomalie:
    """Un problème, TOUJOURS situé : fichier, ligne, et l'endroit du scénario. Un
    message qu'un non-programmeur ne peut pas localiser ne vaut rien (étude §4.3)."""

    def __init__(self, fichier, ligne, ou, message, aide=None):
        self.fichier = fichier
        self.ligne = ligne
        self.ou = ou
        self.message = message
        self.aide = aide

    def __str__(self):
        tete = f"{self.fichier}"
        if self.ligne:
            tete += f", ligne {self.ligne}"
        if self.ou:
            tete += f" — {self.ou}"
        texte = f"{tete} :\n    {self.message}"
        if self.aide:
            texte += f"\n    → {self.aide}"
        return texte


def formater(anomalies) -> str:
    return "\n".join(str(a) for a in anomalies)


# ─── Lecture des valeurs ──────────────────────────────────────────────────────


def _scalaire(brut: str):
    """Un entier, un flottant, ou la chaîne telle quelle — la prose n'est jamais
    réinterprétée : deux-points, guillemets et apostrophes y sont sans danger."""
    if re.fullmatch(r"-?\d+", brut):
        return int(brut)
    if re.fullmatch(r"-?\d+\.\d+", brut):
        return float(brut)
    return brut


def _valeur(brut: str, contexte, anomalies):
    """`{a: b, c: d}` → dict plat, `[x, y]` → liste, sinon scalaire."""
    brut = brut.strip()
    fichier, ligne, ou = contexte
    if brut.startswith("{") and brut.endswith("}"):
        resultat = {}
        for part in brut[1:-1].split(","):
            if not part.strip():
                continue
            if ":" not in part:
                anomalies.append(Anomalie(
                    fichier, ligne, ou,
                    f"« {part.strip()} » n'a pas la forme « clé: valeur » dans les accolades.",
                    "Exemple : transitions: {REUSSITE: la_greve, ECHEC: les_rochers}",
                ))
                continue
            cle, val = part.split(":", 1)
            resultat[cle.strip()] = _scalaire(val.strip())
        return resultat
    if brut.startswith("[") and brut.endswith("]"):
        return [_scalaire(x.strip()) for x in brut[1:-1].split(",") if x.strip()]
    return _scalaire(brut)


# ─── Découpage du fichier ─────────────────────────────────────────────────────


class Section:
    def __init__(self, genre, identifiant, ligne):
        self.genre = genre            # "scene" | "trigger"
        self.id = identifiant
        self.ligne = ligne
        self.champs = {}              # clé -> (valeur, ligne)
        self.prose = {"fr": [], "en": []}


def _lire_entete(lignes, fichier, anomalies):
    """Front-matter délimité par --- ; renvoie (champs, index de la ligne suivante)."""
    champs = {}
    # Un titre de document et des commentaires peuvent précéder l'en-tête : le fichier
    # doit rester agréable à lire tel quel.
    debut = 0
    while debut < len(lignes) and (
        not lignes[debut].strip() or RE_COMMENTAIRE.match(lignes[debut])
    ):
        debut += 1
    if debut >= len(lignes) or lignes[debut].strip() != DELIMITEUR:
        anomalies.append(Anomalie(
            fichier, debut + 1, None,
            "le fichier ne commence pas par un en-tête.",
            "Avant la première scène, une ligne « --- », puis "
            "key/title/title_en/tone/start, puis une ligne « --- ».",
        ))
        return champs, 0
    for i in range(debut + 1, len(lignes)):
        if lignes[i].strip() == DELIMITEUR:
            return champs, i + 1
        brut = lignes[i].strip()
        if not brut:
            continue
        m = RE_CHAMP.match(brut)
        if not m:
            anomalies.append(Anomalie(
                fichier, i + 1, "en-tête",
                f"« {brut[:60]} » n'a pas la forme « clé: valeur ».",
            ))
            continue
        champs[m.group(1)] = (_valeur(m.group(2), (fichier, i + 1, "en-tête"), anomalies), i + 1)
    anomalies.append(Anomalie(
        fichier, debut + 1, "en-tête", "l'en-tête n'est jamais refermé.",
        "Il faut une seconde ligne « --- » après les champs de l'en-tête.",
    ))
    return champs, len(lignes)


def _decouper(lignes, depart, fichier, anomalies):
    """Le fichier après l'en-tête : une suite de sections, chacune avec son bloc
    mécanique (collé au titre) et sa prose (après la première ligne vide)."""
    sections = []
    courante = None
    scene_vue = False        # un déclencheur doit suivre une scène, pas ouvrir le fichier
    langue = "fr"
    dans_mecanique = False
    derniere_cle = None

    for i in range(depart, len(lignes)):
        ligne = lignes[i]
        brut = ligne.strip()
        numero = i + 1

        if RE_COMMENTAIRE.match(ligne):
            continue

        titre = RE_TITRE.match(ligne)
        if titre:
            niveau, mot, identifiant = titre.groups()
            mot_plie = _plier(mot.strip())
            if mot_plie in MOTS_SCENE:
                genre = "scene"
            elif mot_plie in MOTS_TRIGGER:
                genre = "trigger"
            else:
                anomalies.append(Anomalie(
                    fichier, numero, None,
                    f"titre de section inconnu : « {mot.strip()} ».",
                    "Seuls « ## scene: <id> » et « ### trigger: <id> » sont reconnus.",
                ))
                continue
            if genre == "trigger" and not scene_vue:
                anomalies.append(Anomalie(
                    fichier, numero, f"déclencheur « {identifiant} »",
                    "un déclencheur doit venir après la scène à laquelle il appartient.",
                ))
            scene_vue = scene_vue or genre == "scene"
            courante = Section(genre, identifiant.strip(), numero)
            sections.append(courante)
            langue, dans_mecanique, derniere_cle = "fr", True, None
            continue

        if courante is None:
            if brut:
                anomalies.append(Anomalie(
                    fichier, numero, None,
                    f"texte hors de toute scène : « {brut[:60]} ».",
                    "Tout texte doit se trouver sous un titre « ## scene: <id> ».",
                ))
            continue

        if dans_mecanique:
            if not brut:
                dans_mecanique = False
                continue
            suite = RE_SUITE.match(ligne)
            if suite and derniere_cle:
                valeur, ligne_cle = courante.champs[derniere_cle]
                courante.champs[derniere_cle] = (f"{valeur} {suite.group(1).strip()}", ligne_cle)
                continue
            champ = RE_CHAMP.match(brut)
            if not champ:
                # Récupération : c'était probablement de la prose écrite sans laisser la
                # ligne vide. On le dit UNE fois, et on lit la suite comme de la prose —
                # cinq fois le même reproche noierait le vrai message.
                anomalies.append(Anomalie(
                    fichier, numero, _ou(courante),
                    f"« {brut[:60]} » n'a pas la forme « clé: valeur ».",
                    "Les lignes de mécanique se collent au titre ; la prose commence "
                    "après la première ligne vide.",
                ))
                dans_mecanique = False
                courante.prose[langue].append((brut, numero))
                continue
            cle, valeur_brute = champ.groups()
            if cle in courante.champs:
                anomalies.append(Anomalie(
                    fichier, numero, _ou(courante), f"le champ « {cle} » est déclaré deux fois."))
            courante.champs[cle] = (valeur_brute, numero)
            derniere_cle = cle
            continue

        if RE_BASCULE_EN.match(ligne):
            langue = "en"
            continue
        courante.prose[langue].append((brut, numero))

    return sections


def _ou(section) -> str:
    return (f"scène « {section.id} »" if section.genre == "scene"
            else f"déclencheur « {section.id} »")


def _prose(section, langue) -> str:
    """Les lignes d'un paragraphe sont recollées par une espace ; une ligne vide
    sépare deux paragraphes."""
    paragraphes, courant = [], []
    for texte, _ in section.prose[langue]:
        if texte:
            courant.append(texte)
        elif courant:
            paragraphes.append(" ".join(courant))
            courant = []
    if courant:
        paragraphes.append(" ".join(courant))
    return "\n\n".join(paragraphes)


# ─── Construction du scénario ─────────────────────────────────────────────────


def _exiger_miroir(section, cle, traduisibles, fichier, anomalies):
    """L'anglais est obligatoire (décision du 2026-08-17) : tout champ traduisible
    présent doit avoir son jumeau `_en`."""
    if cle not in traduisibles:
        return
    if f"{cle}_en" not in section.champs:
        _, ligne = section.champs[cle]
        anomalies.append(Anomalie(
            fichier, ligne, _ou(section),
            f"« {cle} » n'a pas son miroir anglais « {cle}_en ».",
            "L'anglais est obligatoire pour un scénario externe (REGLES_JEU §1.14bis) : "
            "chaque champ traduisible s'écrit deux fois, une fois avec le suffixe _en.",
        ))


def _champs_section(section, autorises, traduisibles, fichier, anomalies):
    """Trie les champs d'une section entre mécanique (français, langue de référence)
    et miroir anglais, en refusant les champs inconnus — la faute de frappe silencieuse
    est le piège n°1 (§1.1bis)."""
    fr, en = {}, {}
    for cle, (brut, ligne) in section.champs.items():
        base = cle[:-3] if cle.endswith("_en") else cle
        if base not in autorises:
            anomalies.append(Anomalie(
                fichier, ligne, _ou(section),
                f"champ inconnu : « {cle} ».",
                f"Champs acceptés ici : {', '.join(sorted(autorises))}.",
            ))
            continue
        if cle.endswith("_en") and base not in traduisibles:
            anomalies.append(Anomalie(
                fichier, ligne, _ou(section),
                f"« {cle} » n'existe pas : « {base} » n'est pas un champ traduisible.",
            ))
            continue
        valeur = _valeur(brut, (fichier, ligne, _ou(section)), anomalies)
        if cle == "transitions" and isinstance(valeur, dict):
            fins = _fins()
            valeur = {issue: fins.get(cible, cible) for issue, cible in valeur.items()}
        if cle.endswith("_en"):
            en[base] = valeur
        else:
            fr[cle] = valeur
            _exiger_miroir(section, cle, traduisibles, fichier, anomalies)
    return fr, en


def _construire(sections, entete, fichier, anomalies):
    """Des sections analysées vers les deux dicts attendus par le moteur : le
    scénario français (structure de scenario.SCENARIOS) et son miroir anglais
    (structure de translations.SCENARIOS_EN)."""
    scenes, scenes_en, lignes_scene = {}, {}, {}
    scene_courante = None

    for section in sections:
        if section.genre == "scene":
            if section.id in scenes:
                anomalies.append(Anomalie(
                    fichier, section.ligne, _ou(section),
                    f"la scène « {section.id} » est déclarée deux fois."))
            fr, en = _champs_section(section, CHAMPS_SCENE, TRADUISIBLES_SCENE, fichier, anomalies)
            champ_prose = PROSE_PAR_TYPE.get(fr.get("type"), PROSE_DEFAUT)
            prose_fr, prose_en = _prose(section, "fr"), _prose(section, "en")
            if prose_fr:
                fr[champ_prose] = prose_fr
                if prose_en:
                    en[champ_prose] = prose_en
                else:
                    anomalies.append(Anomalie(
                        fichier, section.ligne, _ou(section),
                        "le texte de cette scène n'a pas sa version anglaise.",
                        "Après la prose française, une ligne « -- en -- » puis la "
                        "traduction (l'anglais est obligatoire, REGLES_JEU §1.14bis).",
                    ))
            elif prose_en:
                anomalies.append(Anomalie(
                    fichier, section.ligne, _ou(section),
                    "cette scène n'a qu'un texte anglais, pas de texte français.",
                ))
            scenes[section.id] = fr
            scenes_en[section.id] = en
            lignes_scene[section.id] = section.ligne
            scene_courante = section.id
            continue

        # déclencheur
        if scene_courante is None:
            continue
        if _prose(section, "fr") or _prose(section, "en"):
            anomalies.append(Anomalie(
                fichier, section.ligne, _ou(section),
                "un déclencheur n'a pas de texte libre.",
                "Ce que le joueur lit vient de `outcome_hint` (réussite) et de "
                "`missing_hint` (objet manquant).",
            ))
        fr, en = _champs_section(section, CHAMPS_TRIGGER, TRADUISIBLES_TRIGGER, fichier, anomalies)
        fr["id"] = section.id
        scenes[scene_courante].setdefault("triggers", []).append(fr)
        if en:
            scenes_en[scene_courante].setdefault("triggers", {})[section.id] = en

    cle = entete.get("key", (None, None))[0]
    scenario = {
        "title": entete.get("title", ("", None))[0],
        "tone": entete.get("tone", (None, None))[0],
        "start": entete.get("start", (None, None))[0] or (next(iter(scenes), None)),
        "scenes": scenes,
    }
    scenario_en = {"title": entete.get("title_en", ("", None))[0], "scenes": scenes_en}
    return cle, scenario, scenario_en, lignes_scene


def _valider_entete(entete, cle, fichier, anomalies):
    inconnus = set(entete) - CHAMPS_ENTETE - {"title_en"}
    for champ in sorted(inconnus):
        anomalies.append(Anomalie(
            fichier, entete[champ][1], "en-tête", f"champ d'en-tête inconnu : « {champ} ».",
            f"Champs acceptés : {', '.join(sorted(CHAMPS_ENTETE))}, title_en.",
        ))
    if not cle:
        anomalies.append(Anomalie(
            fichier, 1, "en-tête", "l'en-tête ne déclare pas de `key`.",
            "La clé identifie le scénario dans le code et les chemins : "
            "minuscules, chiffres et tirets bas uniquement.",
        ))
    elif not re.fullmatch(r"[a-z0-9_]+", str(cle)):
        anomalies.append(Anomalie(
            fichier, entete["key"][1], "en-tête",
            f"la clé « {cle} » contient autre chose que des minuscules, des chiffres "
            "et des tirets bas.",
            "Elle sert de nom de dossier pour la vignette : tout le reste est refusé.",
        ))
    if "title_en" not in entete:
        anomalies.append(Anomalie(
            fichier, 1, "en-tête", "l'en-tête n'a pas de `title_en`.",
            "Le titre s'affiche au menu dans les deux langues (§1.14bis).",
        ))


# ─── Analyse d'un fichier ─────────────────────────────────────────────────────


def analyser(texte: str, fichier: str):
    """Analyse un fichier de scénario. Renvoie (clé, scénario, miroir anglais,
    anomalies) — la validation du GRAPHE est séparée (`valider`)."""
    anomalies = []
    lignes = texte.splitlines()
    entete, depart = _lire_entete(lignes, fichier, anomalies)
    sections = _decouper(lignes, depart, fichier, anomalies)
    cle, scenario, scenario_en, lignes_scene = _construire(sections, entete, fichier, anomalies)
    _valider_entete(entete, cle, fichier, anomalies)
    if not scenario["scenes"]:
        anomalies.append(Anomalie(
            fichier, 1, None, "le fichier ne déclare aucune scène.",
            "Une scène s'ouvre par « ## scene: <id> ».",
        ))
    return cle, scenario, scenario_en, lignes_scene, anomalies


def valider(cle, scenario, scenario_en, lignes_scene, fichier, anomalies):
    """Validation du graphe — DÉLÉGUÉE à valider_scenarios.py (lot 0), dont les
    constats sont re-situés sur la ligne du fichier. L'import est différé : ce module
    est chargé depuis `scenario.py`, qui est en cours d'import à ce moment-là."""
    import valider_scenarios as V

    rapport = V.Rapport()
    V.valider_scenario(cle or fichier, scenario, rapport, fichiers=False, scenario_en=scenario_en)
    for _, ou, message in rapport.erreurs:
        sid = str(ou).split(" [")[0].split(", ")[0]
        if sid in lignes_scene:
            anomalies.append(Anomalie(fichier, lignes_scene[sid], f"scène « {sid} »", message))
        else:  # constat de niveau scénario (ton, titre, départ) : c'est l'en-tête
            anomalies.append(Anomalie(fichier, 1, "en-tête", message))
    return [(ou, m) for _, ou, m in rapport.avertissements]


def analyser_fichier(chemin: Path):
    """(clé, scénario, miroir anglais, anomalies) pour un fichier du disque."""
    fichier = str(chemin.relative_to(RACINE)) if chemin.is_absolute() else str(chemin)
    try:
        texte = chemin.read_text(encoding="utf-8")
    except OSError as exc:
        return None, None, None, [Anomalie(fichier, None, None, f"illisible : {exc}")]
    cle, scenario, scenario_en, lignes_scene, anomalies = analyser(texte, fichier)
    if not anomalies:  # inutile de valider un graphe qu'on n'a pas su lire
        valider(cle, scenario, scenario_en, lignes_scene, fichier, anomalies)
    return cle, scenario, scenario_en, anomalies


def charger_dossier(dossier=DOSSIER_SCENARIOS):
    """Charge tous les scénarios d'un dossier. Un fichier invalide est ÉCARTÉ, pas
    fatal : le jeu démarre avec les scénarios valides, et les anomalies sont rendues à
    l'appelant (qui les affiche). Un contributeur ne casse jamais le jeu des autres."""
    scenarios, traductions, anomalies = {}, {}, []
    dossier = Path(dossier)
    if not dossier.is_dir():
        return scenarios, traductions, anomalies
    for chemin in sorted(dossier.glob("*.md")):
        if chemin.name in FICHIERS_IGNORES:
            continue
        cle, scenario, scenario_en, problemes = analyser_fichier(chemin)
        if problemes:
            anomalies.extend(problemes)
            continue
        if cle in scenarios:
            anomalies.append(Anomalie(
                str(chemin.name), 1, "en-tête",
                f"la clé « {cle} » est déjà prise par un autre fichier de ce dossier.",
                "Deux scénarios ne peuvent pas partager la même clé : elle sert "
                "d'identifiant dans le menu, la session et les chemins d'image.",
            ))
            continue
        scenarios[cle] = scenario
        traductions[cle] = scenario_en
    return scenarios, traductions, anomalies


# ─── Export : d'un scénario du code vers le format ────────────────────────────


def _ligne_champ(cle, valeur) -> str:
    if isinstance(valeur, dict):
        rendu = ", ".join(f"{k}: {v}" for k, v in valeur.items())
        return f"{cle}: {{{rendu}}}"
    if isinstance(valeur, list):
        return f"{cle}: [{', '.join(str(v) for v in valeur)}]"
    return f"{cle}: {valeur}"


def _bloc_prose(texte: str) -> list:
    lignes = []
    for i, paragraphe in enumerate(texte.split("\n\n")):
        if i:
            lignes.append("")
        lignes.extend(textwrap.wrap(
            paragraphe, width=LARGEUR_EXPORT, break_long_words=False, break_on_hyphens=False))
    return lignes


def exporter(cle: str) -> str:
    """Rend un scénario de `scenario.py` dans le format fichier — sert de convertisseur
    pour partir d'un scénario existant plutôt que d'une page blanche (étude §4.4), et
    de test d'aller-retour du format (`--test`)."""
    import scenario
    import translations

    scn = scenario.SCENARIOS[cle]
    en = translations.SCENARIOS_EN.get(cle, {})
    scenes_en = en.get("scenes", {})

    out = [DELIMITEUR, f"key: {cle}", f"title: {scn['title']}"]
    if en.get("title"):
        out.append(f"title_en: {en['title']}")
    out += [f"tone: {scn['tone']}", f"start: {scn['start']}", DELIMITEUR, ""]

    for sid, sc in scn["scenes"].items():
        sc_en = scenes_en.get(sid, {})
        out.append(f"## scene: {sid}")
        champ_prose = PROSE_PAR_TYPE.get(sc.get("type"), PROSE_DEFAUT)
        out.append(f"type: {sc['type']}")
        for champ in sorted(CHAMPS_SCENE - {"type", "transitions"}):
            if champ in sc:
                out.append(_ligne_champ(champ, sc[champ]))
                if champ in TRADUISIBLES_SCENE and champ in sc_en:
                    out.append(_ligne_champ(f"{champ}_en", sc_en[champ]))
        lisibles = _fins(inverse=True)
        out.append(_ligne_champ(
            "transitions",
            {issue: lisibles.get(cible, cible) for issue, cible in sc["transitions"].items()},
        ))
        if sc.get(champ_prose):
            out.append("")
            out += _bloc_prose(sc[champ_prose])
            if sc_en.get(champ_prose):
                out += ["", "-- en --"] + _bloc_prose(sc_en[champ_prose])
        out.append("")
        for trigger in sc.get("triggers", []):
            tr_en = sc_en.get("triggers", {}).get(trigger["id"], {})
            out.append(f"### trigger: {trigger['id']}")
            for champ in ("match", "outcome_hint", "missing_hint", "requires_items", "gives_item"):
                if champ in trigger:
                    out.append(_ligne_champ(champ, trigger[champ]))
                    if champ in TRADUISIBLES_TRIGGER and champ in tr_en:
                        out.append(_ligne_champ(f"{champ}_en", tr_en[champ]))
            out.append("")
    return "\n".join(out).rstrip() + "\n"


def aller_retour(cle: str) -> list:
    """Exporte un scénario du code, le relit, et compare : le format doit être capable
    de porter un scénario réel SANS RIEN PERDRE, dans les deux langues."""
    import scenario
    import translations

    texte = exporter(cle)
    relu_cle, relu, relu_en, lignes, anomalies = analyser(texte, f"<export {cle}>")
    if anomalies:
        return [str(a) for a in anomalies]

    ecarts = []
    if relu_cle != cle:
        ecarts.append(f"clé relue « {relu_cle} » au lieu de « {cle} »")
    attendu = scenario.SCENARIOS[cle]
    for champ in ("title", "tone", "start"):
        if relu[champ] != attendu[champ]:
            ecarts.append(f"{champ} : {relu[champ]!r} ≠ {attendu[champ]!r}")
    ecarts += _comparer(relu["scenes"], attendu["scenes"], "fr")
    attendu_en = translations.SCENARIOS_EN.get(cle, {})
    if relu_en["title"] != attendu_en.get("title"):
        ecarts.append(f"title_en : {relu_en['title']!r} ≠ {attendu_en.get('title')!r}")
    ecarts += _comparer(relu_en["scenes"], attendu_en.get("scenes", {}), "en")
    return ecarts


def _comparer(relu: dict, attendu: dict, langue: str) -> list:
    ecarts = []
    for sid in sorted(set(relu) | set(attendu)):
        a, b = relu.get(sid), attendu.get(sid)
        if a is None or b is None:
            ecarts.append(f"[{langue}] scène « {sid} » : présente d'un seul côté")
            continue
        for champ in sorted(set(a) | set(b)):
            if champ == "triggers":
                continue
            if a.get(champ) != b.get(champ):
                ecarts.append(f"[{langue}] {sid}.{champ} : {a.get(champ)!r} ≠ {b.get(champ)!r}")
        if a.get("triggers") != b.get("triggers"):
            ecarts.append(f"[{langue}] {sid}.triggers : {a.get('triggers')!r} ≠ {b.get('triggers')!r}")
    return ecarts


# ─── Entrée en ligne de commande ──────────────────────────────────────────────


def main_md() -> int:
    ap = argparse.ArgumentParser(description="Scénarios en fichier Markdown : validation, export.")
    ap.add_argument("--exporter", metavar="CLE", help="rendre un scénario du code dans le format")
    ap.add_argument("--test", action="store_true", help="aller-retour sur tous les scénarios du code")
    ap.add_argument("--dossier", default=str(DOSSIER_SCENARIOS), help="dossier à valider")
    args = ap.parse_args()

    if args.exporter:
        import scenario
        if args.exporter not in scenario.SCENARIOS:
            print(f"Scénario inconnu : « {args.exporter} ». "
                  f"Connus : {', '.join(sorted(scenario.SCENARIOS))}")
            return 2
        sys.stdout.write(exporter(args.exporter))
        return 0

    if args.test:
        import scenario
        echecs = 0
        for cle in scenario.SCENARIOS:
            if cle in getattr(scenario, "SCENARIOS_EXTERNES", ()):
                continue  # déjà un fichier : l'aller-retour n'apprendrait rien
            ecarts = aller_retour(cle)
            print(f"  {'✗' if ecarts else '✓'} {cle}")
            for e in ecarts[:5]:
                print(f"      {e}")
            echecs += bool(ecarts)
        print(f"\nAller-retour : {'ÉCHEC' if echecs else 'identique'} "
              f"({echecs} scénario(s) en écart)")
        return 1 if echecs else 0

    dossier = Path(args.dossier)
    fichiers = [c for c in sorted(dossier.glob("*.md")) if c.name not in FICHIERS_IGNORES] \
        if dossier.is_dir() else []
    # Les exemples ne sont pas chargés dans le jeu, mais ils sont validés : un modèle
    # que le format a dépassé serait pire que pas de modèle du tout.
    exemples = dossier / "exemples"
    if exemples.is_dir():
        fichiers += [c for c in sorted(exemples.glob("*.md")) if c.name not in FICHIERS_IGNORES]
    if not fichiers:
        print(f"Aucun scénario dans {dossier}/ — rien à valider.")
        return 0

    total = 0
    for chemin in fichiers:
        cle, _, _, anomalies = analyser_fichier(chemin)
        nom = chemin.relative_to(RACINE) if chemin.is_absolute() else chemin
        if anomalies:
            print(f"  ✗ {nom}\n{formater(anomalies)}\n")
            total += len(anomalies)
        else:
            print(f"  ✓ {nom} — « {cle} »")
    print(f"\n{len(fichiers)} fichier(s), {total} anomalie(s)")
    return 1 if total else 0


if __name__ == "__main__":
    sys.exit(main_md())
