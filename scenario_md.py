"""
Scénarios écrits dans un FICHIER MARKDOWN — analyseur, validation et export
(lots 1 et 2 de docs/etude_scenario_markdown.md ; REGLES_JEU.md §1.1ter).

Objectif : ajouter un scénario complet sans toucher au code. Un fichier `.md` déposé
dans `scenarios/` devient un scénario jouable, à égalité avec ceux de `scenario.py` —
même moteur, même combat, même chaîne LLM, qui ignorent tout de son origine.

FORMAT — une seule règle à retenir :
    les lignes « clé: valeur » collées au titre sont de la MÉCANIQUE,
    tout ce qui vient après la première ligne vide est de la PROSE.

    Une prose peut se découper en blocs nommés d'après le champ qu'ils remplissent —
    « -- personality -- », « -- victory_hint -- » — et « -- en -- » bascule en anglais
    à l'intérieur du bloc courant. Un texte long reste ainsi du texte, jamais une
    valeur de champ à indenter.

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

Un fichier peut aussi AMENER SES CRÉATURES (lot 3) — un scénario d'horreur qui ne peut
pas créer son propre monstre est bridé :

    ## enemy: veilleur_du_phare
    name: Veilleur du phare
    max_hp: 120
    attack: [14, 22]
    weakness: MAGIE

    Un homme en ciré ruisselant se dresse entre vous et l'escalier. (intro)

    -- personality --
    silencieux et méthodique — ne parle jamais…

    ### finisher: briser_la_lentille
    tell: [lentille, verre]

    briser la lentille de la lampe qu'il protège de son corps (description)

Les noms de champs sont EXACTEMENT ceux de `scenario.py` et de `bestiaire.py` (`type`,
`transitions`, `max_attempts`, `solution_words`, `max_hp`, `weakness`…) : le
contributeur lit `REGLES_JEU.md` et les fiches de `docs/scenarios/` sans avoir à
traduire un second vocabulaire.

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
# « -- en -- » bascule la langue ; « -- personality -- » ouvre le bloc de prose qui
# remplira ce champ (et revient au français). Les tirets seuls (`---`) sont le
# délimiteur d'en-tête : le nom est obligatoire, sans quoi rien ne les distinguerait.
RE_BASCULE = re.compile(r"^\s*--+\s*([a-z][a-z0-9_]*)\s*--+\s*$", re.IGNORECASE)
# Commentaires : une citation Markdown (« > … ») et le titre de niveau 1 du document
# sont ignorés partout. C'est ce qui permet un modèle ANNOTÉ (étude §4.4) et un fichier
# qui reste agréable à lire tel quel sur GitHub.
RE_COMMENTAIRE = re.compile(r"^\s*>|^#\s")
DELIMITEUR = "---"

MOTS_SCENE = {"scene", "scenes"}
MOTS_TRIGGER = {"trigger", "triggers", "declencheur", "declencheurs"}
MOTS_ENEMY = {"enemy", "enemies", "ennemi", "ennemis", "creature", "creatures"}
MOTS_FINISHER = {"finisher", "finishers", "mise_a_mort"}

CHAMPS_ENTETE = {"key", "title", "tone", "start"}

# Champs mécaniques d'une scène (le texte, lui, s'écrit en prose sous la scène).
CHAMPS_SCENE = {
    "type", "transitions", "resolution", "reward", "penalty", "restore_fraction",
    "enemy_key", "max_attempts", "no_match_hint", "failure_hint", "riddle_master",
    "solution_words",
}
CHAMPS_TRIGGER = {"match", "outcome_hint", "missing_hint", "gives_item", "requires_items"}
# Une fiche de créature : les stats de bestiaire.py, à l'identique.
CHAMPS_ENEMY = {"name", "max_hp", "max_stamina", "max_magic", "attack", "weakness", "strength"}
CHAMPS_FINISHER = {"tell"}

# Champs qui exigent leur miroir anglais (suffixe _en).
TRADUISIBLES_SCENE = {"no_match_hint", "failure_hint", "riddle_master", "solution_words"}
TRADUISIBLES_TRIGGER = {"match", "outcome_hint", "missing_hint"}
TRADUISIBLES_ENEMY = {"name"}

# Champs dont le miroir anglais reste dans la fiche FRANÇAISE au lieu de partir dans le
# miroir : les mots du tell servent au CONTRÔLE (§1.7bis), pas au jeu — `valider_scenarios`
# doit pouvoir les lire sans importer `translations`.
SUR_PLACE_FINISHER = {"tell"}

# La prose d'une scène de combat EST son intro_override : le texte qu'on écrit sous un
# combat est ce que le joueur lit quand l'affrontement s'engage.
PROSE_PAR_TYPE = {"combat": "intro_override"}
PROSE_DEFAUT = "text"

# Le champ que remplit la prose principale d'une section, et les blocs nommés qu'elle
# peut ouvrir ensuite (« -- personality -- »). Un texte long reste du texte.
PROSE_PRINCIPALE = {"scene": PROSE_DEFAUT, "enemy": "intro", "finisher": "description"}
BLOCS_PROSE = {"enemy": {"personality"}, "finisher": {"victory_hint"}}
BLOC_PRINCIPAL = ""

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
        self.genre = genre            # "scene" | "trigger" | "enemy" | "finisher"
        self.id = identifiant
        self.ligne = ligne
        self.champs = {}              # clé -> (valeur, ligne)
        self.prose = {}               # bloc -> langue -> [(texte, ligne)]

    def ajouter_prose(self, bloc, langue, texte, ligne):
        self.prose.setdefault(bloc, {"fr": [], "en": []})[langue].append((texte, ligne))

    def blocs_prose(self):
        return [b for b in self.prose if b != BLOC_PRINCIPAL]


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
    parent = None            # le dernier titre de niveau 2 : une sous-section s'y rattache
    langue = "fr"
    bloc = BLOC_PRINCIPAL
    dans_mecanique = False
    derniere_cle = None

    # Une sous-section n'a de sens que sous sa section mère.
    genres = {**{m: "scene" for m in MOTS_SCENE}, **{m: "trigger" for m in MOTS_TRIGGER},
              **{m: "enemy" for m in MOTS_ENEMY}, **{m: "finisher" for m in MOTS_FINISHER}}
    PARENT = {"trigger": ("scene", "la scène"), "finisher": ("enemy", "la créature")}

    for i in range(depart, len(lignes)):
        ligne = lignes[i]
        brut = ligne.strip()
        numero = i + 1

        if RE_COMMENTAIRE.match(ligne):
            continue

        titre = RE_TITRE.match(ligne)
        if titre:
            niveau, mot, identifiant = titre.groups()
            genre = genres.get(_plier(mot.strip()))
            if genre is None:
                anomalies.append(Anomalie(
                    fichier, numero, None,
                    f"titre de section inconnu : « {mot.strip()} ».",
                    "Sections reconnues : « ## scene: <id> », « ### trigger: <id> », "
                    "« ## enemy: <clé> » et « ### finisher: <id> ».",
                ))
                continue
            attendu = PARENT.get(genre)
            if attendu and parent != attendu[0]:
                anomalies.append(Anomalie(
                    fichier, numero, f"{'déclencheur' if genre == 'trigger' else 'mise à mort'} "
                    f"« {identifiant} »",
                    f"cette section doit venir juste après {attendu[1]} à laquelle elle "
                    "appartient.",
                ))
            if genre in ("scene", "enemy"):
                parent = genre
            courante = Section(genre, identifiant.strip(), numero)
            sections.append(courante)
            langue, bloc, dans_mecanique, derniere_cle = "fr", BLOC_PRINCIPAL, True, None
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
                courante.ajouter_prose(bloc, langue, brut, numero)
                continue
            cle, valeur_brute = champ.groups()
            if cle in courante.champs:
                anomalies.append(Anomalie(
                    fichier, numero, _ou(courante), f"le champ « {cle} » est déclaré deux fois."))
            courante.champs[cle] = (valeur_brute, numero)
            derniere_cle = cle
            continue

        bascule = RE_BASCULE.match(ligne)
        if bascule:
            nom = _plier(bascule.group(1))
            if nom == "en":
                langue = "en"
            elif nom in BLOCS_PROSE.get(courante.genre, set()):
                bloc, langue = nom, "fr"
            else:
                autorises = BLOCS_PROSE.get(courante.genre, set())
                anomalies.append(Anomalie(
                    fichier, numero, _ou(courante),
                    f"bloc de texte inconnu ici : « -- {bascule.group(1)} -- ».",
                    ("« -- en -- » bascule en anglais ; "
                     + (f"blocs disponibles ici : {', '.join(sorted(autorises))}."
                        if autorises else "cette section n'a pas d'autre bloc de texte.")),
                ))
            continue
        courante.ajouter_prose(bloc, langue, brut, numero)

    return sections


ETIQUETTES = {"scene": "scène", "trigger": "déclencheur", "enemy": "créature",
              "finisher": "mise à mort"}


def _ou(section) -> str:
    return f"{ETIQUETTES[section.genre]} « {section.id} »"


def _prose(section, langue, bloc=BLOC_PRINCIPAL) -> str:
    """Les lignes d'un paragraphe sont recollées par une espace ; une ligne vide
    sépare deux paragraphes."""
    paragraphes, courant = [], []
    for texte, _ in section.prose.get(bloc, {}).get(langue, []):
        if texte:
            courant.append(texte)
        elif courant:
            paragraphes.append(" ".join(courant))
            courant = []
    if courant:
        paragraphes.append(" ".join(courant))
    return "\n\n".join(paragraphes)


# ─── Construction du scénario ─────────────────────────────────────────────────


class Lecture:
    """Ce qu'un fichier a produit : le scénario, son miroir anglais, les créatures
    qu'il amène — et les numéros de ligne, qui servent à re-situer sur le fichier les
    constats du contrôle de graphe (`valider_scenarios.py`, qui ignore tout des .md)."""

    def __init__(self, cle, scenario, scenario_en, bestiaire, bestiaire_en,
                 lignes_scene, lignes_ennemi, anomalies=None):
        self.cle = cle
        self.avertissements = []   # hygiène : n'écarte pas le fichier, mais se dit
        self.scenario = scenario
        self.scenario_en = scenario_en
        self.bestiaire = bestiaire
        self.bestiaire_en = bestiaire_en
        self.lignes_scene = lignes_scene
        self.lignes_ennemi = lignes_ennemi
        self.anomalies = anomalies if anomalies is not None else []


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


def _aide_champ(section, base, autorises) -> str:
    """Un nom de champ qui est en réalité du TEXTE (`description`, `personality`, le
    `text` d'une scène) est la confusion la plus naturelle du format : on répond alors
    où l'écrire, pas seulement que le champ n'existe pas."""
    if base in BLOCS_PROSE.get(section.genre, set()):
        return (f"« {base} » est du texte, pas un champ : écrivez-le sous une ligne "
                f"« -- {base} -- », après la prose principale de la section.")
    principal = PROSE_PRINCIPALE.get(section.genre)
    if base == principal or (section.genre == "scene" and base in PROSE_PAR_TYPE.values()):
        return (f"« {base} » est le texte de cette section : laissez une ligne vide "
                "après la mécanique, puis écrivez-le directement.")
    liste = ", ".join(sorted(autorises))
    blocs = BLOCS_PROSE.get(section.genre, set())
    if blocs:
        liste += f" (le texte, lui, s'écrit en prose : {', '.join(sorted(blocs))})"
    return f"Champs acceptés ici : {liste}."


def _champs_section(section, autorises, traduisibles, fichier, anomalies, sur_place=frozenset()):
    """Trie les champs d'une section entre mécanique (français, langue de référence)
    et miroir anglais, en refusant les champs inconnus — la faute de frappe silencieuse
    est le piège n°1 (§1.1bis). Les champs `sur_place` gardent leur miroir dans la
    structure française (voir SUR_PLACE_FINISHER)."""
    fr, en = {}, {}
    for cle, (brut, ligne) in section.champs.items():
        base = cle[:-3] if cle.endswith("_en") else cle
        if base not in autorises:
            anomalies.append(Anomalie(
                fichier, ligne, _ou(section),
                f"champ inconnu : « {cle} ».",
                _aide_champ(section, base, autorises),
            ))
            continue
        if base in sur_place:
            fr[cle] = _valeur(brut, (fichier, ligne, _ou(section)), anomalies)
            if not cle.endswith("_en"):
                _exiger_miroir(section, cle, sur_place, fichier, anomalies)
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


def _poser_prose(section, bloc, champ, fr, en, fichier, anomalies, quoi):
    """Range un bloc de prose dans son champ, français et anglais. L'anglais est
    obligatoire : une prose sans miroir est une anomalie, jamais un silence."""
    prose_fr, prose_en = _prose(section, "fr", bloc), _prose(section, "en", bloc)
    if prose_fr:
        fr[champ] = prose_fr
        if prose_en:
            en[champ] = prose_en
        else:
            anomalies.append(Anomalie(
                fichier, section.ligne, _ou(section),
                f"{quoi} n'a pas sa version anglaise.",
                "Après la prose française, une ligne « -- en -- » puis la "
                "traduction (l'anglais est obligatoire, REGLES_JEU §1.14bis).",
            ))
    elif prose_en:
        anomalies.append(Anomalie(
            fichier, section.ligne, _ou(section),
            f"{quoi} n'existe qu'en anglais, pas en français.",
            "Le français est la langue source : c'est lui qui porte le contenu.",
        ))


def _construire(sections, entete, fichier, anomalies):
    """Des sections analysées vers les dicts attendus par le moteur : le scénario
    français (structure de scenario.SCENARIOS), son miroir anglais (structure de
    translations.SCENARIOS_EN), et les fiches de créatures que le fichier amène
    (structure de bestiaire.BESTIARY et de translations.BESTIARY_EN)."""
    scenes, scenes_en, lignes_scene = {}, {}, {}
    bestiaire, bestiaire_en, lignes_ennemi = {}, {}, {}
    scene_courante = enemy_courant = None

    for section in sections:
        if section.genre == "scene":
            if section.id in scenes:
                anomalies.append(Anomalie(
                    fichier, section.ligne, _ou(section),
                    f"la scène « {section.id} » est déclarée deux fois."))
            fr, en = _champs_section(section, CHAMPS_SCENE, TRADUISIBLES_SCENE, fichier, anomalies)
            champ_prose = PROSE_PAR_TYPE.get(fr.get("type"), PROSE_DEFAUT)
            _poser_prose(section, BLOC_PRINCIPAL, champ_prose, fr, en, fichier, anomalies,
                         "le texte de cette scène")
            scenes[section.id] = fr
            scenes_en[section.id] = en
            lignes_scene[section.id] = section.ligne
            scene_courante, enemy_courant = section.id, None
            continue

        if section.genre == "enemy":
            if section.id in bestiaire:
                anomalies.append(Anomalie(
                    fichier, section.ligne, _ou(section),
                    f"la créature « {section.id} » est déclarée deux fois."))
            fr, en = _champs_section(section, CHAMPS_ENEMY, TRADUISIBLES_ENEMY, fichier, anomalies)
            if isinstance(fr.get("attack"), list):
                fr["attack"] = tuple(fr["attack"])  # comme au bestiaire : random.randint(*attack)
            _poser_prose(section, BLOC_PRINCIPAL, "intro", fr, en, fichier, anomalies,
                         "l'introduction de cette créature")
            _poser_prose(section, "personality", "personality", fr, en, fichier, anomalies,
                         "la personnalité de cette créature")
            bestiaire[section.id] = fr
            bestiaire_en[section.id] = en
            lignes_ennemi[section.id] = section.ligne
            scene_courante, enemy_courant = None, section.id
            continue

        if section.genre == "finisher":
            if enemy_courant is None:
                continue  # déjà signalé au découpage
            fiche = bestiaire[enemy_courant]
            if "finisher" in fiche:
                anomalies.append(Anomalie(
                    fichier, section.ligne, _ou(section),
                    f"la créature « {enemy_courant} » déclare deux mises à mort.",
                    "Une créature n'a qu'une faille cachée (§1.7bis).",
                ))
            fr, en = _champs_section(section, CHAMPS_FINISHER, frozenset(), fichier, anomalies,
                                     sur_place=SUR_PLACE_FINISHER)
            fr["id"] = section.id
            _poser_prose(section, BLOC_PRINCIPAL, "description", fr, en, fichier, anomalies,
                         "la description de cette mise à mort")
            _poser_prose(section, "victory_hint", "victory_hint", fr, en, fichier, anomalies,
                         "le récit de cette mise à mort")
            fiche["finisher"] = fr
            bestiaire_en[enemy_courant]["finisher"] = en
            lignes_ennemi[f"{enemy_courant}.finisher"] = section.ligne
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
    return Lecture(cle, scenario, scenario_en, bestiaire, bestiaire_en,
                   lignes_scene, lignes_ennemi)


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


def analyser(texte: str, fichier: str) -> Lecture:
    """Analyse un fichier de scénario ; renvoie une `Lecture` portant ses anomalies —
    la validation du GRAPHE et des fiches est séparée (`valider`)."""
    anomalies = []
    lignes = texte.splitlines()
    entete, depart = _lire_entete(lignes, fichier, anomalies)
    sections = _decouper(lignes, depart, fichier, anomalies)
    lecture = _construire(sections, entete, fichier, anomalies)
    lecture.anomalies = anomalies
    _valider_entete(entete, lecture.cle, fichier, anomalies)
    if not lecture.scenario["scenes"]:
        anomalies.append(Anomalie(
            fichier, 1, None, "le fichier ne déclare aucune scène.",
            "Une scène s'ouvre par « ## scene: <id> ».",
        ))
    return lecture


def valider(lecture: Lecture, fichier: str):
    """Validation du graphe et des fiches de créatures — DÉLÉGUÉE à
    valider_scenarios.py (lot 0), dont les constats sont re-situés sur la ligne du
    fichier. L'import est différé : ce module est chargé depuis `scenario.py`, qui est
    en cours d'import à ce moment-là."""
    import valider_scenarios as V

    rapport = V.Rapport()
    cle = lecture.cle or fichier

    # Une créature du fichier ne peut pas écraser une fiche du bestiaire : la même clé
    # ailleurs changerait silencieusement un ennemi des scénarios du cœur. La comparaison
    # porte sur les fiches DU CODE, pas sur le bestiaire courant : ce fichier a pu déjà
    # être chargé, et se refuserait lui-même au passage suivant.
    for enemy_key in sorted(set(lecture.bestiaire) & V.BESTIAIRE_DU_CODE):
        lecture.anomalies.append(Anomalie(
            fichier, lecture.lignes_ennemi[enemy_key], f"créature « {enemy_key} »",
            f"« {enemy_key} » est déjà une créature du bestiaire du jeu.",
            "Choisissez une autre clé : une fiche de fichier ne remplace jamais une "
            "fiche de bestiaire.py.",
        ))
    # Le bestiaire vu par ce scénario : celui du jeu, augmenté de ses propres créatures.
    # Il est passé en paramètre, jamais injecté : un fichier refusé ne doit rien laisser.
    bestiaire = {**V.BESTIARY, **lecture.bestiaire}

    for enemy_key, fiche in lecture.bestiaire.items():
        V.valider_fiche(cle, enemy_key, fiche, rapport, lecture.bestiaire_en.get(enemy_key),
                        bestiaire=bestiaire)
    V.valider_scenario(cle, lecture.scenario, rapport, fichiers=False,
                       scenario_en=lecture.scenario_en, bestiaire=bestiaire)

    # Une créature écrite pour rien : ni faute de graphe ni faute de fiche, mais presque
    # toujours le signe d'une `enemy_key` oubliée dans la scène de combat.
    combattues = {sc.get("enemy_key") for sc in lecture.scenario["scenes"].values()
                  if sc.get("type") == "combat"}
    for enemy_key in sorted(set(lecture.bestiaire) - combattues):
        rapport.avertissement(cle, enemy_key,
                              "créature déclarée qu'aucune scène de combat n'utilise "
                              "(`enemy_key` oubliée ?).")

    for _, ou, message in rapport.erreurs:
        lecture.anomalies.append(_situer(lecture, fichier, ou, message))
    for _, ou, message in rapport.avertissements:
        lecture.avertissements.append(_situer(lecture, fichier, ou, message))
    return lecture.avertissements


def _situer(lecture, fichier, ou, message) -> Anomalie:
    """Un constat de `valider_scenarios` (qui ne connaît que des noms) reposé sur la
    ligne du fichier : c'est toute la raison d'être de la délégation."""
    nom = str(ou).split(" [")[0].split(", ")[0]
    if nom in lecture.lignes_scene:
        return Anomalie(fichier, lecture.lignes_scene[nom], f"scène « {nom} »", message)
    if nom in lecture.lignes_ennemi:
        return Anomalie(fichier, lecture.lignes_ennemi[nom], f"créature « {nom} »", message)
    # constat de niveau scénario (ton, titre, départ) : c'est l'en-tête
    return Anomalie(fichier, 1, "en-tête", message)


def analyser_fichier(chemin: Path) -> Lecture:
    """La `Lecture` d'un fichier du disque, validation comprise."""
    # Nom court pour les messages. Un fichier hors du dépôt (dossier temporaire d'un
    # éditeur, chemin donné à la main) n'est pas relatif à la racine : on garde alors
    # son seul nom plutôt que d'échouer — le nom du fichier suffit à situer la faute.
    if chemin.is_absolute():
        try:
            fichier = str(chemin.relative_to(RACINE))
        except ValueError:
            fichier = chemin.name
    else:
        fichier = str(chemin)
    try:
        texte = chemin.read_text(encoding="utf-8")
    except OSError as exc:
        return Lecture(None, {}, {}, {}, {}, {}, {},
                       [Anomalie(fichier, None, None, f"illisible : {exc}")])
    lecture = analyser(texte, fichier)
    if not lecture.anomalies:  # inutile de valider un graphe qu'on n'a pas su lire
        valider(lecture, fichier)
    return lecture


class Chargement:
    """Ce qu'un dossier de scénarios apporte au jeu : des scénarios, leur miroir
    anglais, les créatures qu'ils amènent — et les anomalies des fichiers écartés."""

    def __init__(self):
        self.scenarios = {}
        self.scenarios_en = {}
        self.bestiaire = {}
        self.bestiaire_en = {}
        self.origine = {}     # clé de créature -> clé du scénario qui l'amène
        self.anomalies = []

    def retirer(self, cle_scenario):
        """Écarte un scénario ET les créatures qu'il amenait : une fiche orpheline
        resterait au bestiaire du jeu sans qu'aucun scénario ne l'utilise."""
        self.scenarios.pop(cle_scenario, None)
        self.scenarios_en.pop(cle_scenario, None)
        for enemy_key in [k for k, v in self.origine.items() if v == cle_scenario]:
            self.origine.pop(enemy_key)
            self.bestiaire.pop(enemy_key, None)
            self.bestiaire_en.pop(enemy_key, None)


def charger_dossier(dossier=DOSSIER_SCENARIOS) -> Chargement:
    """Charge tous les scénarios d'un dossier. Un fichier invalide est ÉCARTÉ, pas
    fatal : le jeu démarre avec les scénarios valides, et les anomalies sont rendues à
    l'appelant (qui les affiche). Un contributeur ne casse jamais le jeu des autres."""
    charge = Chargement()
    dossier = Path(dossier)
    if not dossier.is_dir():
        return charge
    for chemin in sorted(dossier.glob("*.md")):
        if chemin.name in FICHIERS_IGNORES:
            continue
        lecture = analyser_fichier(chemin)
        if lecture.anomalies:
            charge.anomalies.extend(lecture.anomalies)
            continue
        if lecture.cle in charge.scenarios:
            charge.anomalies.append(Anomalie(
                str(chemin.name), 1, "en-tête",
                f"la clé « {lecture.cle} » est déjà prise par un autre fichier de ce dossier.",
                "Deux scénarios ne peuvent pas partager la même clé : elle sert "
                "d'identifiant dans le menu, la session et les chemins d'image.",
            ))
            continue
        prises = set(lecture.bestiaire) & set(charge.bestiaire)
        if prises:
            charge.anomalies.append(Anomalie(
                str(chemin.name), lecture.lignes_ennemi[sorted(prises)[0]], "en-tête",
                f"créature(s) déjà déclarée(s) par un autre fichier : {', '.join(sorted(prises))}.",
                "Une clé de créature est unique dans tout le jeu — préfixez-la du nom "
                "de votre scénario si besoin.",
            ))
            continue
        charge.scenarios[lecture.cle] = lecture.scenario
        charge.scenarios_en[lecture.cle] = lecture.scenario_en
        charge.bestiaire.update(lecture.bestiaire)
        charge.bestiaire_en.update(lecture.bestiaire_en)
        charge.origine.update({k: lecture.cle for k in lecture.bestiaire})
    return charge


# ─── Export : d'un scénario du code vers le format ────────────────────────────


def _ligne_champ(cle, valeur) -> str:
    if isinstance(valeur, dict):
        rendu = ", ".join(f"{k}: {v}" for k, v in valeur.items())
        return f"{cle}: {{{rendu}}}"
    if isinstance(valeur, (list, tuple)):  # une fourchette d'attaque est un tuple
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


def _bloc_bilingue(champ, texte_fr, texte_en, principal=False) -> list:
    """Un bloc de prose et son miroir : « -- champ -- » sauf pour la prose principale,
    qui n'a pas de nom, puis « -- en -- »."""
    if not texte_fr:
        return []
    out = [] if principal else ["", f"-- {champ} --"]
    out += _bloc_prose(texte_fr)
    if texte_en:
        out += ["", "-- en --"] + _bloc_prose(texte_en)
    return out


ORDRE_ENEMY = ("name", "max_hp", "max_stamina", "max_magic", "attack", "weakness", "strength")


def exporter_ennemi(enemy_key: str) -> str:
    """Rend une fiche de `bestiaire.py` dans le format fichier — même service que
    `exporter` pour les scénarios : partir d'une créature qui marche plutôt que d'une
    page blanche, et éprouver le format sur les 18 fiches réelles (`--test`)."""
    import translations
    import valider_scenarios as V

    fiche = V.BESTIARY[enemy_key]
    tr = translations.BESTIARY_EN.get(enemy_key, {})

    out = [f"## enemy: {enemy_key}"]
    for champ in ORDRE_ENEMY:
        if champ in fiche:
            out.append(_ligne_champ(champ, fiche[champ]))
            if champ in TRADUISIBLES_ENEMY and champ in tr:
                out.append(_ligne_champ(f"{champ}_en", tr[champ]))
    out.append("")
    out += _bloc_bilingue("intro", fiche.get("intro"), tr.get("intro"), principal=True)
    out += _bloc_bilingue("personality", fiche.get("personality"), tr.get("personality"))
    out.append("")

    finisher = fiche.get("finisher")
    if finisher:
        tr_f = tr.get("finisher", {})
        out.append(f"### finisher: {finisher['id']}")
        # Le tell vit dans la table de `valider_scenarios` pour les créatures du code ;
        # dans le fichier, il fait partie de la fiche — sans lui, la règle §1.7bis ne
        # serait plus vérifiable sur une créature que le jeu ne connaît pas.
        out.append(_ligne_champ("tell", V.mots_du_tell(enemy_key, "fr")))
        out.append(_ligne_champ("tell_en", V.mots_du_tell(enemy_key, "en")))
        out.append("")
        out += _bloc_bilingue("description", finisher.get("description"),
                              tr_f.get("description"), principal=True)
        out += _bloc_bilingue("victory_hint", finisher.get("victory_hint"),
                              tr_f.get("victory_hint"))
        out.append("")
    return "\n".join(out).rstrip() + "\n"


def exporter(cle: str, avec_ennemis: bool = False) -> str:
    """Rend un scénario de `scenario.py` dans le format fichier — sert de convertisseur
    pour partir d'un scénario existant plutôt que d'une page blanche (étude §4.4), et
    de test d'aller-retour du format (`--test`).

    `avec_ennemis` y ajoute les fiches des créatures utilisées : un modèle à retoucher,
    qu'il faudra RENOMMER (une fiche de fichier ne remplace pas une fiche du jeu)."""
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
            out += _bloc_bilingue(champ_prose, sc[champ_prose], sc_en.get(champ_prose),
                                  principal=True)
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

    if avec_ennemis:
        vus = []
        for sc in scn["scenes"].values():
            if sc.get("type") == "combat" and sc.get("enemy_key") not in vus:
                vus.append(sc["enemy_key"])
        for enemy_key in vus:
            out += ["", f"> À RENOMMER : « {enemy_key} » est déjà une créature du jeu.",
                    ""]
            out.append(exporter_ennemi(enemy_key).rstrip())
    return "\n".join(out).rstrip() + "\n"


def aller_retour(cle: str) -> list:
    """Exporte un scénario du code, le relit, et compare : le format doit être capable
    de porter un scénario réel SANS RIEN PERDRE, dans les deux langues."""
    import scenario
    import translations

    lu = analyser(exporter(cle), f"<export {cle}>")
    if lu.anomalies:
        return [str(a) for a in lu.anomalies]

    ecarts = []
    if lu.cle != cle:
        ecarts.append(f"clé relue « {lu.cle} » au lieu de « {cle} »")
    attendu = scenario.SCENARIOS[cle]
    for champ in ("title", "tone", "start"):
        if lu.scenario[champ] != attendu[champ]:
            ecarts.append(f"{champ} : {lu.scenario[champ]!r} ≠ {attendu[champ]!r}")
    ecarts += _comparer(lu.scenario["scenes"], attendu["scenes"], "fr")
    attendu_en = translations.SCENARIOS_EN.get(cle, {})
    if lu.scenario_en["title"] != attendu_en.get("title"):
        ecarts.append(f"title_en : {lu.scenario_en['title']!r} ≠ {attendu_en.get('title')!r}")
    ecarts += _comparer(lu.scenario_en["scenes"], attendu_en.get("scenes", {}), "en")
    return ecarts


def aller_retour_ennemi(enemy_key: str) -> list:
    """Même épreuve pour une fiche de créature : exportée puis relue, elle doit revenir
    identique — tell compris, qui n'existait jusqu'ici que dans la table du contrôle."""
    import translations
    import valider_scenarios as V

    # Une fiche ne s'écrit pas seule : on la relit dans un scénario minimal valide.
    texte = _SQUELETTE.format(enemy=enemy_key) + exporter_ennemi(enemy_key)
    lu = analyser(texte, f"<export {enemy_key}>")
    if lu.anomalies:
        return [str(a) for a in lu.anomalies]

    ecarts = []
    relue = lu.bestiaire.get(enemy_key, {})
    attendue = dict(V.BESTIARY[enemy_key])
    if attendue.get("finisher"):
        attendue["finisher"] = dict(attendue["finisher"],
                                    tell=V.mots_du_tell(enemy_key, "fr"),
                                    tell_en=V.mots_du_tell(enemy_key, "en"))
    for champ in sorted(set(relue) | set(attendue)):
        if relue.get(champ) != attendue.get(champ):
            ecarts.append(f"[fr] {enemy_key}.{champ} : {relue.get(champ)!r} ≠ {attendue.get(champ)!r}")
    relue_en = lu.bestiaire_en.get(enemy_key, {})
    attendue_en = translations.BESTIARY_EN.get(enemy_key, {})
    for champ in sorted(set(relue_en) | set(attendue_en)):
        if relue_en.get(champ) != attendue_en.get(champ):
            ecarts.append(f"[en] {enemy_key}.{champ} : {relue_en.get(champ)!r} ≠ {attendue_en.get(champ)!r}")
    return ecarts


# Le plus petit scénario valide qui livre un combat : de quoi relire une fiche seule.
_SQUELETTE = """---
key: epreuve_de_fiche
title: Épreuve de fiche
title_en: Sheet check
tone: aventureux
start: le_combat
---

## scene: le_combat
type: combat
enemy_key: {enemy}
transitions: {{victory: END_VICTORY, flee: END_FLEE}}

"""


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
    ap.add_argument("--exporter-ennemi", metavar="CLE", help="rendre une fiche du bestiaire")
    ap.add_argument("--avec-ennemis", action="store_true",
                    help="avec --exporter : joindre les fiches des créatures du scénario")
    ap.add_argument("--test", action="store_true",
                    help="aller-retour sur tous les scénarios et toutes les fiches du code")
    ap.add_argument("--dossier", default=str(DOSSIER_SCENARIOS), help="dossier à valider")
    args = ap.parse_args()

    if args.exporter:
        import scenario
        if args.exporter not in scenario.SCENARIOS:
            print(f"Scénario inconnu : « {args.exporter} ». "
                  f"Connus : {', '.join(sorted(scenario.SCENARIOS))}")
            return 2
        sys.stdout.write(exporter(args.exporter, avec_ennemis=args.avec_ennemis))
        return 0

    if args.exporter_ennemi:
        from bestiaire import BESTIARY
        if args.exporter_ennemi not in BESTIARY:
            print(f"Créature inconnue : « {args.exporter_ennemi} ». "
                  f"Connues : {', '.join(sorted(BESTIARY))}")
            return 2
        sys.stdout.write(exporter_ennemi(args.exporter_ennemi))
        return 0

    if args.test:
        import scenario
        from bestiaire import BESTIARY
        echecs = 0
        for cle in scenario.SCENARIOS:
            if cle in getattr(scenario, "SCENARIOS_EXTERNES", ()):
                continue  # déjà un fichier : l'aller-retour n'apprendrait rien
            ecarts = aller_retour(cle)
            print(f"  {'✗' if ecarts else '✓'} {cle}")
            for e in ecarts[:5]:
                print(f"      {e}")
            echecs += bool(ecarts)
        externes = getattr(scenario, "BESTIAIRE_EXTERNE", set())
        for enemy_key in BESTIARY:
            if enemy_key in externes:
                continue  # déjà une fiche de fichier
            ecarts = aller_retour_ennemi(enemy_key)
            print(f"  {'✗' if ecarts else '✓'} {enemy_key} (créature)")
            for e in ecarts[:5]:
                print(f"      {e}")
            echecs += bool(ecarts)
        print(f"\nAller-retour : {'ÉCHEC' if echecs else 'identique'} "
              f"({echecs} en écart)")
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

    total, remarques = 0, 0
    for chemin in fichiers:
        lecture = analyser_fichier(chemin)
        nom = chemin.relative_to(RACINE) if chemin.is_absolute() else chemin
        if lecture.anomalies:
            print(f"  ✗ {nom}\n{formater(lecture.anomalies)}\n")
            total += len(lecture.anomalies)
        else:
            creatures = (f", {len(lecture.bestiaire)} créature(s)" if lecture.bestiaire else "")
            print(f"  ✓ {nom} — « {lecture.cle} »{creatures}")
        if lecture.avertissements:
            # Le fichier reste jouable : ce sont des remarques d'hygiène (équilibrage,
            # indice pas rappelé), pas des refus.
            print(f"    à regarder :\n{formater(lecture.avertissements)}\n")
            remarques += len(lecture.avertissements)
    suite = f", {remarques} remarque(s)" if remarques else ""
    print(f"\n{len(fichiers)} fichier(s), {total} anomalie(s){suite}")
    return 1 if total else 0


if __name__ == "__main__":
    sys.exit(main_md())
