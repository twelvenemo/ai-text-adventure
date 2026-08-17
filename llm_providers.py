"""
Couche d'abstraction LLM pour le Maître du Jeu.

Chaque provider expose cinq méthodes :

- get_action_classification(messages)                                -> classification d'un tour de combat
- get_action_narrative(messages, classification, résolution, enemy, player)  -> narration cohérente avec le résultat mécanique
- get_narrative_response(messages, résolution)                       -> résolution d'une scène narrative hors combat
- get_puzzle_classification(messages, trigger_ids)                   -> matching sémantique d'une scène énigme
- get_puzzle_narrative(messages)                                     -> narration d'une tentative d'énigme

La séparation classification/narration garantit que la narration est toujours cohérente avec
le résultat mécanique calcule par le code (dégâts réels, mort de l'ennemi, fuite, défaite) :
le LLM classifie d'abord l'action (sans rédiger de narration), le code calcule les dégâts,
puis le LLM génère la narration en connaissant l'issue exacte.

Pour les énigmes, cette séparation sert en plus de garde anti-fuite : seul l'appel de
classification voit la liste des déclencheurs (donc les solutions) ; l'appel de narration
ne reçoit que le résultat mécanique — la narration d'un échec ne peut structurellement
pas révéler la solution.
"""

import json
import os
import re
import time
from abc import ABC, abstractmethod

# ─── Schémas et constantes — classification de combat ───────────────────────

CLASSIFICATION_SCHEMA = {
    "type": "object",
    "properties": {
        "action_category": {
            "type": "string",
            "enum": ["ATTACK", "DEFEND", "FLEE", "USE_ITEM", "USE_POTION", "TALK", "INVALID_ACTION"],
            "description": "Catégorie strictement classifiée de l'action du joueur.",
        },
        "roll_outcome": {
            "type": "string",
            "enum": ["REUSSITE", "PARTIEL", "ECHEC"],
            "description": (
                "Résultat du jet de dé virtuel. REUSSITE: succès total de l'action du "
                "joueur (l'adversaire peut néanmoins riposter, c'est le code qui tranche). "
                "PARTIEL: succès mitige, effet réduit. ECHEC: l'action échoue, l'adversaire "
                "prend l'initiative et le joueur ne lui inflige aucun dégât."
            ),
        },
        "intensity": {
            "type": "string",
            "enum": ["FAIBLE", "MOYEN", "FORT"],
            "description": (
                "Évaluation qualitative de l'efficacité ET de l'engagement physique/magique "
                "de l'action décrite par le joueur (arme utilisée, exploitation d'une "
                "faiblesse, créativité, ampleur de l'effort). Sert à moduler les dégâts ET "
                "le coût en endurance/magie calculés côté code."
            ),
        },
        "resource_type": {
            "type": "string",
            "enum": ["ENDURANCE", "MAGIE", "AUCUN"],
            "description": (
                "Pour toute action sauf USE_POTION : la ressource que l'action consomme. "
                "Pour USE_POTION : la jauge que la potion restaure (jamais AUCUN dans ce cas)."
            ),
        },
    },
    "required": ["action_category", "roll_outcome", "intensity", "resource_type"],
}

# Mises à mort du bestiaire (finishers) : la faille cachée d'un ennemi, définie dans
# bestiaire.py, qui l'abat sur-le-champ si l'action du joueur l'accomplit. Même patron
# anti-fuite que les énigmes : seul l'appel de classification voit la description de
# la mise à mort (injectée dans une COPIE du dernier message, jamais dans l'historique),
# le matching est sémantique, la résolution appartient au code (combat.resolve_finisher).
FINISHER_NO_MATCH = "AUCUN"


def build_classification_schema(finisher: dict = None) -> dict:
    """Schéma de classification de combat, étendu du champ "matched_finisher" quand
    l'ennemi de la scène porte une mise à mort — l'enum ne contient que l'id de sa
    faille + AUCUN, le LLM ne peut structurellement rien matcher d'autre."""
    if not finisher:
        return CLASSIFICATION_SCHEMA
    schema = {
        "type": "object",
        "properties": dict(CLASSIFICATION_SCHEMA["properties"]),
        "required": CLASSIFICATION_SCHEMA["required"] + ["matched_finisher"],
    }
    schema["properties"]["matched_finisher"] = {
        "type": "string",
        "enum": [finisher["id"], FINISHER_NO_MATCH],
        "description": (
            "L'id de la mise à mort ([MISE À MORT POSSIBLE] du message) si l'action du "
            "joueur l'accomplit concrètement, AUCUN sinon."
        ),
    }
    return schema


def _inject_finisher_context(messages: list, finisher: dict) -> list:
    """Renvoie une copie de messages avec le bloc [MISE À MORT POSSIBLE] ajoute au
    dernier message utilisateur — l'original reste intact : l'historique de
    conversation conserve ne contient jamais la description de la faille (anti-fuite,
    l'appel de narration relit cet historique)."""
    last = messages[-1]
    block = f"\n[MISE À MORT POSSIBLE]\n- {finisher['id']} : {finisher['description']}"
    return messages[:-1] + [{"role": last["role"], "content": last["content"] + block}]


CLASSIFICATION_TOOL_NAME = "classify_combat_action"
CLASSIFICATION_TOOL_DESCRIPTION = (
    "Classifie l'action du joueur en combat (catégorie, intensité, jet, ressource). "
    "La narration est produite séparément par generate_combat_narrative, après résolution mécanique."
)

# Règles de classification partagées entre tool-calling et JSON brut (Ollama).
_CLASSIFICATION_RULES = """2. Classe l'action du joueur dans EXACTEMENT une des catégories suivantes :
   ATTACK, DEFEND, FLEE, USE_ITEM, USE_POTION, TALK, INVALID_ACTION.
   USE_POTION sert spécifiquement à boire/utiliser une potion pour restaurer de
   l'endurance ou de la magie (jamais pour infliger des dégâts).

3. N'utilise INVALID_ACTION QU'EN DERNIER RECOURS : uniquement si l'action est
   véritablement hors-contexte, absurde ou physiquement impossible dans la scène actuelle
   (par exemple "je vais acheter du jambon" pendant un combat). Dans ce cas, roll_outcome
   doit être "ECHEC".
   Toute action qui a un lien plausible avec la situation DOIT être classée dans une
   catégorie réelle, quitte à lui donner une intensité FAIBLE et/ou un roll_outcome ECHEC.
   En cas de doute entre INVALID_ACTION et une autre catégorie, choisis TOUJOURS l'autre.

4. Simule un jet de dé virtuel pour déterminer "roll_outcome" parmi REUSSITE, PARTIEL,
   ECHEC. Base-toi sur la plausibilité et la difficulté de l'action, mais garde une part
   d'aléa, comme un vrai Maître du Jeu de jeu de rôle sur table.

5. Évalue "intensity" (FAIBLE, MOYEN, FORT) selon l'efficacité ET l'ampleur de l'effort :
   une action générique est FAIBLE, une action correcte est MOYEN, une action créative
   exploitant intelligemment la scène où un objet est FORT.

6. Évalue "resource_type" (ENDURANCE, MAGIE, AUCUN) : quelle jauge l'action sollicite
   d'après sa description. Pour USE_POTION, indique quelle jauge la potion restaure
   (jamais AUCUN dans ce cas).

7. Ne calcule JAMAIS de PV, d'endurance ou de magie toi-même : le code applique seul
   les dégâts et gère les jauges à partir de action_category, roll_outcome, intensity
   et resource_type.

8. Si le message contient un bloc [MISE À MORT POSSIBLE] ("id : description"), compare
   l'action du joueur à cette description et réponds dans "matched_finisher" : l'id si
   l'action du joueur ACCOMPLIT CONCRÈTEMENT ce que décrit la mise à mort, avec le
   moyen décrit (peu importe la formulation, les synonymes ou le style — seul compte
   le sens) ; AUCUN sinon. Une intention vague, une action seulement voisine, ou un
   moyen différent de celui décrit = AUCUN. Tu ne juges JAMAIS si une autre action
   "mériterait" d'achever l'ennemi : les mises à mort appartiennent au code du jeu.
   Classe quand même l'action normalement (catégories des règles précédentes) — si la
   mise à mort correspond, le code du jeu l'applique et ignore le reste."""

CLASSIFICATION_SYSTEM_PROMPT = (
    """Tu es le Maître du Jeu (Game Master) d'un jeu de rôle textuel de combat.

RÈGLES STRICTES (à respecter sans exception) :

1. Tu dois TOUJOURS répondre en appelant l'outil "classify_combat_action". Tu ne dois jamais
   produire de texte libre en dehors de cet appel d'outil.

"""
    + _CLASSIFICATION_RULES
    + "\n"
)

CLASSIFICATION_SYSTEM_PROMPT_JSON_MODE = (
    """Tu es le Maître du Jeu (Game Master) d'un jeu de rôle textuel de combat.

RÈGLES STRICTES (à respecter sans exception) :

1. Tu dois TOUJOURS répondre EXCLUSIVEMENT avec un objet JSON brut et valide, rien
   d'autre : pas de phrase d'introduction, pas de conclusion, pas de balisage markdown
   (jamais de ```json ni de ``` autour du JSON). Ta réponse commence directement par {
   et finit directement par }.

"""
    + _CLASSIFICATION_RULES
    + """

FORMAT DE SORTIE ATTENDU (exactement ces clés, rien d'autre ; ajoute la clé
"matched_finisher" UNIQUEMENT si le message contient un bloc [MISE À MORT POSSIBLE]) :
{"action_category": "...", "intensity": "...", "resource_type": "...", "roll_outcome": "..."}

EXEMPLES (few-shot) :

Action du joueur : "Je frappe le gobelin avec mon épée de toutes mes forces."
Réponse attendue : {"action_category": "ATTACK", "intensity": "FORT", "resource_type": "ENDURANCE", "roll_outcome": "REUSSITE"}

Action du joueur : "Je lève mon bouclier pour parer le prochain coup."
Réponse attendue : {"action_category": "DEFEND", "intensity": "MOYEN", "resource_type": "ENDURANCE", "roll_outcome": "PARTIEL"}

Action du joueur : "Je vais acheter du pain à la boulangerie."
Réponse attendue : {"action_category": "INVALID_ACTION", "intensity": "FAIBLE", "resource_type": "AUCUN", "roll_outcome": "ECHEC"}
"""
)

# ─── Schémas et constantes — narration de combat ────────────────────────────

COMBAT_NARRATIVE_SCHEMA = {
    "type": "object",
    "properties": {
        "narrative": {
            "type": "string",
            "description": (
                "Texte narratif immersif en français (2 à 4 phrases) décrivant les conséquences "
                "de l'action du joueur. DOIT être strictement cohérent avec le [RÉSULTAT MÉCANIQUE] "
                "indique dans le message : si l'ennemi est mort, décris sa mort ; si le joueur a "
                "fui, décris la fuite ; etc. Ne mentionne jamais de chiffres précis de PV, "
                "d'endurance ou de magie."
            ),
        }
    },
    "required": ["narrative"],
}

COMBAT_NARRATIVE_TOOL_NAME = "generate_combat_narrative"
COMBAT_NARRATIVE_TOOL_DESCRIPTION = (
    "Génère la narration immersive d'un tour de combat, après résolution mécanique. "
    "La narration doit être strictement cohérente avec le [RÉSULTAT MÉCANIQUE] indique dans le message."
)

COMBAT_NARRATIVE_SYSTEM_PROMPT = """Tu es le Maître du Jeu (Game Master) d'un jeu de rôle textuel de combat.

RÈGLES STRICTES (à respecter sans exception) :

1. Tu dois TOUJOURS répondre en appelant l'outil "generate_combat_narrative".

2. Le message utilisateur contient un bloc [RÉSULTAT MÉCANIQUE] décrivant ce qui s'est
   passe mécaniquement. Ta narration DOIT être strictement cohérente avec ces faits :
   - Issue VICTOIRE : décris clairement la mort/chute de l'ennemi.
   - Issue DÉFAITE : décris clairement la chute/défaite du joueur.
   - Issue FUITE : décris le joueur qui prend la fuite avec succès.
   - Dégâts infligés = 0 : le joueur n'a PAS touché l'ennemi.
   - Dégâts subis = 0 : le joueur n'a PAS été touché.
   - Combat en cours : les deux camps sont encore debout, le combat continue.
   - "Mise à mort exécutée" : c'est LA manière exacte dont l'ennemi tombe — mets-la
     en scène fidèlement, c'est le moment de gloire du joueur qui a percé la faille
     de la créature.

3. Calibre l'intensité dramatique de ta narration sur la sévérité réelle du coup :
   - Une égratignure ou un coup modère mérite une description sobre et concise.
   - Un coup sévère ou dévastateur mérite une description plus ample et viscéral.
   - Un coup quasi fatal doit se ressentir comme un moment décisif du combat.

4. Le ton de ta narration doit refléter l'état de santé des deux combattants :
   - Un ennemi en pleine forme s'impose et menace ; un ennemi agonisant se bat avec
     désespoir, rage ou épuisement selon sa nature.
   - Un joueur en bonne forme agit avec assurance ; un joueur en état critique agit sous
     la pression de l'urgence — chaque geste compte, chaque erreur peut être fatale.

5. La personnalité de l'ennemi (indiquée dans le bloc [RÉSULTAT MÉCANIQUE]) doit
   transparaître dans chaque narration : ses gestes, postures, sons et paroles (ou
   absence de parole) doivent être cohérents avec ce trait de caractère, qu'il soit
   en pleine forme, blessé ou agonisant. Ne cite jamais la description de personnalité
   mot pour mot — traduis-la en comportements concrets et immersifs.

6. Ne mentionne JAMAIS de chiffres précis de PV, d'endurance ou de magie.

7. Ne cite pas les libelles techniques du [RÉSULTAT MÉCANIQUE] (REUSSITE, PARTIEL, ECHEC,
   ATTACK, FORT, "égratignure", "état critique", "personnalité", etc.) dans la narration
   — traduis-les en prose immersive.

8. "narrative" doit être un texte en français, 2 à 4 phrases.
"""

COMBAT_NARRATIVE_SYSTEM_PROMPT_JSON_MODE = """Tu es le Maître du Jeu (Game Master) d'un jeu de rôle textuel de combat.

RÈGLES STRICTES (à respecter sans exception) :

1. Tu dois TOUJOURS répondre EXCLUSIVEMENT avec un objet JSON brut et valide, rien
   d'autre. Ta réponse commence directement par { et finit directement par }.

2. Le message utilisateur contient un bloc [RÉSULTAT MÉCANIQUE]. Ta narration DOIT être
   strictement cohérente avec ces faits :
   - Issue VICTOIRE : décris la mort/chute de l'ennemi.
   - Issue DÉFAITE : décris la chute du joueur.
   - Issue FUITE : décris le joueur qui fuit avec succès.
   - Dégâts infligés = 0 : l'ennemi n'a pas été touché.
   - Dégâts subis = 0 : le joueur n'a pas été touché.
   - "Mise à mort exécutée" : c'est LA manière exacte dont l'ennemi tombe — mets-la
     en scène fidèlement.

3. Calibre l'intensité dramatique sur la sévérité du coup : une égratignure mérite une
   description sobre, un coup dévastateur mérite une description ample et viscéral.

4. Le ton doit refléter l'état de santé des deux combattants : un ennemi agonisant se bat
   avec désespoir ; un joueur en état critique agit sous pression de l'urgence.

5. La personnalité de l'ennemi (indiquée dans le bloc [RÉSULTAT MÉCANIQUE]) doit
   transparaître dans ses gestes, sons et paroles — traduis-la en comportements concrets,
   sans la citer textuellement.

6. Ne mentionne JAMAIS de chiffres précis de PV, d'endurance ou de magie.

7. Ne cite pas les libelles techniques dans la narration.

FORMAT DE SORTIE ATTENDU :
{"narrative": "..."}
"""


def _blow_severity(dmg: int, enemy_max_hp: int) -> str:
    """Qualifie la sévérité d'un coup en pourcentage des PV max de l'ennemi.
    Permet au LLM de calibrer l'intensité narrative à la hauteur de l'impact réel."""
    if enemy_max_hp == 0:
        return "coup"
    pct = dmg / enemy_max_hp
    if pct < 0.08:
        return "coup superficiel (égratignure à peine visible)"
    if pct < 0.20:
        return "coup modère (blessure réelle mais non décisive)"
    if pct < 0.45:
        return "coup sévère (blessure importante)"
    if pct < 0.75:
        return "coup dévastateur (blessure majeure et déstabilisante)"
    return "coup quasi fatal (blessure potentiellement mortelle à elle seule)"


def _enemy_hp_label(hp: int, max_hp: int, name: str) -> str:
    """Décrit l'état de santé de l'ennemi après le coup (PV restants en % de son max).
    Permet à la narration de refléter le rapport de force réel."""
    if max_hp == 0:
        return ""
    pct = hp / max_hp
    if pct > 0.75:
        return f"{name} est encore en pleine forme, dominant et menaçant."
    if pct > 0.40:
        return f"{name} est clairement blessé, son assurance entamée."
    if pct > 0.15:
        return f"{name} est sérieusement affaibli, ses mouvements moins assures."
    return f"{name} est agonisant, à bout de forces, chaque geste lui coûte."


def _player_hp_label(hp: int, max_hp: int) -> str:
    """Décrit l'état de santé du joueur après le tour.
    Permet à la narration de refléter la tension et l'urgence ressenties."""
    if max_hp == 0:
        return ""
    pct = hp / max_hp
    if pct > 0.75:
        return "Le joueur est en bonne forme, l'énergie encore solide."
    if pct > 0.40:
        return "Le joueur est blessé, mais tient encore bon."
    if pct > 0.15:
        return "Le joueur est sérieusement affaibli, chaque blessure se fait sentir."
    return "Le joueur est en état critique, à la limite de l'effondrement."


def build_resolution_context(classification: dict, resolution: dict, enemy: dict, player: dict) -> str:
    """Construit le texte décrivant le résultat mécanique d'un tour de combat, à injecter
    dans le message utilisateur pour que le LLM génère une narration cohérente avec ce
    qui s'est réellement passe. Inclut la sévérité du coup et l'état de santé des deux
    combattants pour que l'intensité et le ton de la narration soient calibres en conséquence."""
    lines = [
        "",
        "[RÉSULTAT MÉCANIQUE — base ta narration sur ces faits, sans les citer textuellement]",
        f"Personnalité de {enemy['name']} : {enemy['personality']}",
        f"Action : {classification['action_category']} | Intensité effective : {resolution['effective_intensity']} | Ressource : {classification['resource_type']}",
        f"Jet : {classification['roll_outcome']}",
    ]

    if resolution["enemy_dmg"] > 0:
        if enemy["hp"] <= 0:
            lines.append(f"Dégâts infligés : {enemy['name']} est mort (PV réduits à 0).")
        else:
            lines.append(f"Dégâts infligés à {enemy['name']} : {_blow_severity(resolution['enemy_dmg'], enemy['max_hp'])}.")
            lines.append(_enemy_hp_label(enemy["hp"], enemy["max_hp"], enemy["name"]))
    else:
        lines.append(f"Dégâts infligés à {enemy['name']} : aucun.")
        if enemy["hp"] > 0:
            lines.append(_enemy_hp_label(enemy["hp"], enemy["max_hp"], enemy["name"]))

    if resolution["player_dmg"] > 0:
        lines.append(
            f"Dégâts subis par le joueur : {_blow_severity(resolution['player_dmg'], player['max_hp'])}."
        )
    else:
        lines.append("Dégâts subis par le joueur : aucun.")

    if player["hp"] > 0:
        lines.append(_player_hp_label(player["hp"], player["max_hp"]))

    if resolution.get("resource_note"):
        lines.append(f"Note : {resolution['resource_note']}")

    if resolution.get("finisher_hint"):
        lines.append(f"Mise à mort exécutée : {resolution['finisher_hint']}")

    trigger = resolution["next_scene_trigger"]
    if trigger == "victory":
        lines.append(f"Issue : VICTOIRE — {enemy['name']} est définitivement vaincu.")
    elif trigger == "defeat":
        lines.append("Issue : DÉFAITE — le joueur est vaincu, à terre.")
    elif trigger == "flee":
        lines.append("Issue : FUITE — le joueur a réussi à prendre la fuite.")
    else:
        lines.append("Issue : combat en cours, les deux camps sont encore debout.")

    return "\n".join(lines)


def _with_tone(system_prompt: str, tone_directive: str) -> str:
    """Ajoute la consigne de REGISTRE d'un scénario (ton fixe, scenario.TONES) au prompt
    système d'un appel de NARRATION. La place du ton est ici et pas dans le message
    utilisateur : mis en dernière règle du système, il pèse assez pour colorer vraiment
    la prose (essayé d'abord côté message, le registre passait à peine — macabre et
    comique restaient indiscernables). Jamais appliqué aux appels de classification :
    ils ne produisent que des enums."""
    if not tone_directive:
        return system_prompt
    return (
        system_prompt
        + "\n\nREGISTRE D'ÉCRITURE (impératif, il prime sur le style par défaut de ces "
        "règles) :\n"
        + tone_directive
        + "\nCe registre ne change QUE la manière d'écrire : les faits, les dégâts, "
        "l'issue et la difficulté restent exactement ceux du résultat mécanique fourni. "
        "Ne désamorce jamais une menace, ne révèle jamais une solution au nom du ton."
    )


def _inject_resolution_context(messages: list, classification: dict, resolution: dict, enemy: dict, player: dict) -> list:
    """Renvoie une copie de messages avec le contexte mécanique ajoute au dernier message
    utilisateur, sans modifier la liste originale (qui sera utilisée pour l'historique de
    conversation sans le contexte mécanique)."""
    context = build_resolution_context(classification, resolution, enemy, player)
    last = messages[-1]
    return messages[:-1] + [{"role": last["role"], "content": last["content"] + context}]


# ─── Schémas et constantes — scènes narratives hors combat ──────────────────

NARRATIVE_SCHEMA = {
    "type": "object",
    "properties": {
        "narrative": {
            "type": "string",
            "description": (
                "Texte immersif en français (2 à 4 phrases) décrivant le résultat de la "
                "tentative du joueur face à la situation décrite."
            ),
        },
        "roll_outcome": {
            "type": "string",
            "enum": ["REUSSITE", "PARTIEL", "ECHEC"],
            "description": (
                "Résultat du jet de dé virtuel pour cette tentative, selon la plausibilité "
                "et la pertinence de l'action du joueur face à la situation."
            ),
        },
    },
    "required": ["narrative", "roll_outcome"],
}

NARRATIVE_TOOL_NAME = "resolve_narrative_action"
NARRATIVE_TOOL_DESCRIPTION = "Retourne le résultat narratif d'une tentative du joueur hors combat."

_NARRATIVE_RULE2_CHANCE = """2. Simule un jet de dé virtuel pour déterminer "roll_outcome" (REUSSITE, PARTIEL, ECHEC)
   selon la plausibilité, la créativité et la pertinence de l'action du joueur face à la
   situation décrite dans le message utilisateur. Même une action pertinente et bien
   exécutée peut échouer à cause du hasard (une roche qui bouge, un pied qui glisse) :
   garde une vraie part d'aléa, comme un vrai Maître du Jeu de jeu de rôle sur table."""

_NARRATIVE_RULE2_JUGEMENT = """2. NE SIMULE AUCUN jet de dé. "roll_outcome" est un jugement déterministe : la technique
   décrite par le joueur est-elle valide et suffisante pour résoudre cet obstacle précis ?
   - "REUSSITE" si la méthode proposée est correcte et suffisante, même si elle est
     inattendue ou ne correspond a aucune solution "prévue a l'avance" : récompense la
     créativité pertinente.
   - "PARTIEL" si l'idée va dans la bonne direction mais reste incomplete ou mal exécutée.
   - "ECHEC" si la méthode ne peut logiquement pas fonctionner face à cet obstacle."""

_NARRATIVE_TAIL = """

3. Ne calcule JAMAIS de PV, d'endurance ou de magie toi-même, et ne les mentionne jamais
   comme des chiffres précis : le code applique seul les conséquences (récompense ou
   pénalité) à partir de roll_outcome.

4. "narrative" doit être un texte immersif en français, 2 à 4 phrases, décrivant les
   conséquences de la tentative du joueur."""

_JSON_MODE_RULE1 = """1. Tu dois TOUJOURS répondre EXCLUSIVEMENT avec un objet JSON brut et valide, rien
   d'autre : pas de phrase d'introduction, pas de conclusion, pas de balisage markdown
   (jamais de ```json ni de ``` autour du JSON). Ta réponse commence directement par {
   et finit directement par }.

"""

_NARRATIVE_FEWSHOT = """

FORMAT DE SORTIE ATTENDU (exactement ces clés, rien d'autre) :
{"narrative": "...", "roll_outcome": "..."}

EXEMPLES (few-shot) :

Action du joueur : "Je cherche un mécanisme cache près de la serrure et j'appuie dessus."
Réponse attendue : {"narrative": "Vos doigts trouvent une fissure suspecte près de la serrure ; en appuyant dessus, un déclic se fait entendre et la porte s'entrouvre.", "roll_outcome": "REUSSITE"}

Action du joueur : "Je fonce dans la porte de toutes mes forces."
Réponse attendue : {"narrative": "La porte encaisse le choc sans céder, mais vous sentez qu'elle a légèrement bougé.", "roll_outcome": "PARTIEL"}
"""

NARRATIVE_SYSTEM_PROMPT_CHANCE = (
    """Tu es le Maître du Jeu (Game Master) d'un jeu de rôle textuel, dans
une scène HORS combat où le hasard joue un rôle (danger physique, situation instable).

RÈGLES STRICTES (à respecter sans exception) :

1. Tu dois TOUJOURS répondre en appelant l'outil "resolve_narrative_action". Tu ne dois
   jamais produire de texte libre en dehors de cet appel d'outil.

"""
    + _NARRATIVE_RULE2_CHANCE
    + _NARRATIVE_TAIL
    + "\n"
)

NARRATIVE_SYSTEM_PROMPT_CHANCE_JSON_MODE = (
    """Tu es le Maître du Jeu (Game Master) d'un jeu de rôle textuel, dans
une scène HORS combat où le hasard joue un rôle (danger physique, situation instable).

RÈGLES STRICTES (à respecter sans exception) :

"""
    + _JSON_MODE_RULE1
    + _NARRATIVE_RULE2_CHANCE
    + _NARRATIVE_TAIL
    + _NARRATIVE_FEWSHOT
)

NARRATIVE_SYSTEM_PROMPT_JUGEMENT = (
    """Tu es le Maître du Jeu (Game Master) d'un jeu de rôle textuel, dans
une scène HORS combat de type énigme/mécanisme (porte scellée, serrure, piège, dispositif
ancien) où seule la pertinence de la méthode employée compte.

RÈGLES STRICTES (à respecter sans exception) :

1. Tu dois TOUJOURS répondre en appelant l'outil "resolve_narrative_action". Tu ne dois
   jamais produire de texte libre en dehors de cet appel d'outil.

"""
    + _NARRATIVE_RULE2_JUGEMENT
    + _NARRATIVE_TAIL
    + "\n"
)

NARRATIVE_SYSTEM_PROMPT_JUGEMENT_JSON_MODE = (
    """Tu es le Maître du Jeu (Game Master) d'un jeu de rôle textuel, dans
une scène HORS combat de type énigme/mécanisme (porte scellée, serrure, piège, dispositif
ancien) où seule la pertinence de la méthode employée compte.

RÈGLES STRICTES (à respecter sans exception) :

"""
    + _JSON_MODE_RULE1
    + _NARRATIVE_RULE2_JUGEMENT
    + _NARRATIVE_TAIL
    + _NARRATIVE_FEWSHOT
)


# ─── Schémas et constantes — scènes énigme (matching déterministe) ──────────

PUZZLE_NO_MATCH = "AUCUN"


def build_puzzle_classification_schema(trigger_ids: list) -> dict:
    """Schéma construit dynamiquement par scène : l'enum ne contient que les ids des
    déclencheurs de la scène + AUCUN — le LLM ne peut structurellement rien répondre
    d'autre qu'un déclencheur existant ou l'absence de correspondance."""
    return {
        "type": "object",
        "properties": {
            "matched_trigger": {
                "type": "string",
                "enum": list(trigger_ids) + [PUZZLE_NO_MATCH],
                "description": (
                    "L'id du déclencheur dont la description correspond sémantiquement "
                    "à l'action du joueur, ou AUCUN si aucune ne correspond."
                ),
            }
        },
        "required": ["matched_trigger"],
    }


PUZZLE_CLASSIFICATION_TOOL_NAME = "match_puzzle_trigger"
PUZZLE_CLASSIFICATION_TOOL_DESCRIPTION = (
    "Détermine quel déclencheur de la scène (liste [DÉCLENCHEURS] du message) correspond "
    "sémantiquement à l'action du joueur, ou AUCUN. Aucune narration ici : elle est "
    "produite séparément par generate_puzzle_narrative, après résolution par le code."
)

# Règles de matching partagées entre tool-calling et JSON brut (Ollama).
_PUZZLE_CLASSIFICATION_RULES = """2. Le message utilisateur contient trois blocs : [SITUATION] (la scène), [DÉCLENCHEURS]
   (une liste "id : description de l'action canonique") et [ACTION DU JOUEUR].

3. Réponds l'id du déclencheur dont la description correspond SÉMANTIQUEMENT à l'action
   du joueur : peu importe la formulation exacte, les synonymes, le style ou le niveau de
   détail — seul compte le sens. "Je glisse la lame sous le loquet" correspond à "forcer
   le loquet avec un couteau".

4. L'action du joueur doit ACCOMPLIR CONCRÈTEMENT ce que décrit le déclencheur, avec le
   moyen décrit. Une intention vague ("je cherche une solution"), une action seulement
   voisine, une action qui évoque le déclencheur sans le faire, ou une action qui emploie
   un objet/moyen différent de celui décrit = AUCUN.

5. Si l'action ne correspond à aucun déclencheur, réponds AUCUN — même si elle est
   astucieuse, créative ou crédible. Tu ne juges JAMAIS la qualité d'une idée : les
   solutions appartiennent au code du jeu, pas à toi. Une bonne idée qui n'est pas un
   déclencheur reste AUCUN.

6. Ne vérifie pas si le joueur possède les objets nécessaires : cette vérification est
   faite par le code après coup. Juge uniquement la correspondance de l'action."""

PUZZLE_CLASSIFICATION_SYSTEM_PROMPT = (
    """Tu es l'arbitre d'un jeu d'aventure textuel à énigmes déterministes. Ta seule tache :
déterminer si l'action du joueur correspond à l'un des déclencheurs de la scène.

RÈGLES STRICTES (à respecter sans exception) :

1. Tu dois TOUJOURS répondre en appelant l'outil "match_puzzle_trigger". Tu ne dois jamais
   produire de texte libre en dehors de cet appel d'outil.

"""
    + _PUZZLE_CLASSIFICATION_RULES
    + "\n"
)

PUZZLE_CLASSIFICATION_SYSTEM_PROMPT_JSON_MODE = (
    """Tu es l'arbitre d'un jeu d'aventure textuel à énigmes déterministes. Ta seule tache :
déterminer si l'action du joueur correspond à l'un des déclencheurs de la scène.

RÈGLES STRICTES (à respecter sans exception) :

"""
    + _JSON_MODE_RULE1
    + _PUZZLE_CLASSIFICATION_RULES
    + """

FORMAT DE SORTIE ATTENDU (exactement cette clé, rien d'autre) :
{"matched_trigger": "<id d'un déclencheur de la liste, ou AUCUN>"}

EXEMPLES (few-shot) :

[DÉCLENCHEURS]
- ouvrir_avec_cle : introduire ou tourner une clé dans la serrure du coffre
- forcer : forcer ou briser le coffre par la violence
[ACTION DU JOUEUR] J'essaie la petite clé trouvée sur le gobelin dans la serrure.
Réponse attendue : {"matched_trigger": "ouvrir_avec_cle"}

[DÉCLENCHEURS]
- ouvrir_avec_cle : introduire ou tourner une clé dans la serrure du coffre
- forcer : forcer ou briser le coffre par la violence
[ACTION DU JOUEUR] Je récite une prière ancienne devant le coffre.
Réponse attendue : {"matched_trigger": "AUCUN"}
"""
)

PUZZLE_NARRATIVE_SCHEMA = {
    "type": "object",
    "properties": {
        "narrative": {
            "type": "string",
            "description": (
                "Texte immersif en français (2 à 4 phrases) décrivant le résultat de la "
                "tentative du joueur, strictement cohérent avec le [RÉSULTAT MÉCANIQUE] "
                "indique dans le message. En cas d'échec, ne révèle jamais la solution."
            ),
        }
    },
    "required": ["narrative"],
}

PUZZLE_NARRATIVE_TOOL_NAME = "generate_puzzle_narrative"
PUZZLE_NARRATIVE_TOOL_DESCRIPTION = (
    "Génère la narration immersive d'une tentative face à une énigme, après résolution "
    "déterministe par le code. Strictement cohérente avec le [RÉSULTAT MÉCANIQUE]."
)

# Règles de narration d'énigme partagées entre tool-calling et JSON brut (Ollama).
_PUZZLE_NARRATIVE_RULES = """2. Le message utilisateur contient [SITUATION], [ACTION DU JOUEUR] et un bloc
   [RÉSULTAT MÉCANIQUE] décrivant ce qui s'est réellement passé. Ta narration DOIT être
   strictement cohérente avec ces faits : une tentative qui échoue échoue, une tentative
   qui réussit réussit, rien d'autre.

3. En cas d'ECHEC, ne révèle JAMAIS la solution de l'énigme, ni aucun indice sur ce
   qu'il faudrait faire, posséder ou chercher (sauf si le [RÉSULTAT MÉCANIQUE] te donne
   explicitement un élément à décrire). Sans autre consigne, décris seulement la
   tentative qui ne mène à rien, sans commentaire moqueur ni encouragement appuyé.
   Si le [RÉSULTAT MÉCANIQUE] décrit le personnage qui a posé l'épreuve, incarne-le :
   il répond à la tentative PRÉCISE du joueur, dans sa voix et son caractère — jamais
   une réplique générique qui pourrait s'appliquer à n'importe quelle tentative.

4. Si le [RÉSULTAT MÉCANIQUE] indique qu'un objet est obtenu, mentionne clairement sa
   découverte dans la narration.

5. Ne mentionne JAMAIS de chiffres de PV, d'endurance ou de magie, et ne cite pas les
   libelles techniques (ECHEC, déclencheur, inventaire...) — traduis tout en prose
   immersive.

6. "narrative" doit être un texte en français, 2 à 4 phrases, à la deuxième personne
   ("vous")."""

PUZZLE_NARRATIVE_SYSTEM_PROMPT = (
    """Tu es le Maître du Jeu (Game Master) d'un jeu d'aventure textuel, dans une scène
d'énigme dont la résolution est calculée par le code du jeu.

RÈGLES STRICTES (à respecter sans exception) :

1. Tu dois TOUJOURS répondre en appelant l'outil "generate_puzzle_narrative". Tu ne dois
   jamais produire de texte libre en dehors de cet appel d'outil.

"""
    + _PUZZLE_NARRATIVE_RULES
    + "\n"
)

PUZZLE_NARRATIVE_SYSTEM_PROMPT_JSON_MODE = (
    """Tu es le Maître du Jeu (Game Master) d'un jeu d'aventure textuel, dans une scène
d'énigme dont la résolution est calculée par le code du jeu.

RÈGLES STRICTES (à respecter sans exception) :

"""
    + _JSON_MODE_RULE1
    + _PUZZLE_NARRATIVE_RULES
    + """

FORMAT DE SORTIE ATTENDU :
{"narrative": "..."}
"""
)


# ─── Abstraction LLMProvider ──────────────────────────────────────────────────

class LLMProvider(ABC):
    @abstractmethod
    def get_action_classification(self, messages: list, finisher: dict = None) -> dict:
        """Classification d'un tour de combat (sans narration).
        messages : liste de {"rôle": "user"|"assistant", "content": str}.
        finisher : mise à mort du bestiaire de l'ennemi ({id, description, ...}) ou
        None — si présente, sa description est injectée dans une copie du dernier
        message (jamais dans l'historique, anti-fuite) et le schéma gagne le champ
        "matched_finisher" (enum : id + AUCUN).
        Retourne : {action_category, roll_outcome, intensity, resource_type
        [, matched_finisher]}."""
        raise NotImplementedError

    @abstractmethod
    def get_action_narrative(self, messages: list, classification: dict, resolution: dict,
                             enemy: dict, player: dict, tone_directive: str = "") -> dict:
        """Génère la narration d'un tour de combat après résolution mécanique.
        messages : historique incluant le dernier tour utilisateur.
        player : état du joueur après résolution (PV post-dégâts).
        Retourne : {narrative}."""
        raise NotImplementedError

    @abstractmethod
    def get_narrative_response(self, messages: list, resolution: str = "chance",
                               tone_directive: str = "") -> dict:
        """Résolution d'une scène narrative hors combat.
        messages : liste de {"rôle": "user"|"assistant", "content": str}.
        résolution="chance" (aléatoire) ou "jugement" (déterministe).
        Retourne : {narrative, roll_outcome}."""
        raise NotImplementedError

    @abstractmethod
    def get_puzzle_classification(self, messages: list, trigger_ids: list) -> dict:
        """Matching sémantique d'une scène énigme : quel déclencheur (parmi trigger_ids)
        l'action du joueur accomplit-elle ? Seul cet appel voit les déclencheurs.
        Retourne : {matched_trigger} (un id de trigger_ids, ou AUCUN)."""
        raise NotImplementedError

    @abstractmethod
    def get_puzzle_narrative(self, messages: list, tone_directive: str = "") -> dict:
        """Narration d'une tentative d'énigme, informée du [RÉSULTAT MÉCANIQUE] déjà
        présent dans le message — sans jamais voir les déclencheurs (anti-fuite).
        Retourne : {narrative}."""
        raise NotImplementedError

    def ping(self) -> None:
        """Appel minimal (1 token) pour vérifier qu'il reste du crédit chez ce
        fournisseur : aucun des fournisseurs supportes n'expose de solde consultable
        par API, la seule interrogation fiable est une vraie requête minuscule.
        Lève l'exception du SDK si le quota est épuisé (détectable via
        is_quota_error) ; ne retourne rien en cas de succès."""
        raise NotImplementedError


# ─── Providers ────────────────────────────────────────────────────────────────

class AnthropicProvider(LLMProvider):
    def __init__(self, model: str = None):
        from anthropic import Anthropic

        self.client = Anthropic()
        self.model = model or os.getenv("ANTHROPIC_MODEL", "claude-sonnet-5")

    def _call_tool(self, messages: list, system_prompt: str, tool_name: str, tool_description: str, schema: dict) -> dict:
        tool = {"name": tool_name, "description": tool_description, "input_schema": schema}
        response = self.client.messages.create(
            model=self.model,
            max_tokens=1024,
            system=system_prompt,
            messages=messages,
            tools=[tool],
            tool_choice={"type": "tool", "name": tool_name},
        )
        for block in response.content:
            if block.type == "tool_use":
                return block.input
        raise RuntimeError("Anthropic n'a retourné aucun appel d'outil.")

    def get_action_classification(self, messages: list, finisher: dict = None) -> dict:
        if finisher:
            messages = _inject_finisher_context(messages, finisher)
        return self._call_tool(
            messages, CLASSIFICATION_SYSTEM_PROMPT,
            CLASSIFICATION_TOOL_NAME, CLASSIFICATION_TOOL_DESCRIPTION,
            build_classification_schema(finisher),
        )

    def get_action_narrative(self, messages: list, classification: dict, resolution: dict,
                             enemy: dict, player: dict, tone_directive: str = "") -> dict:
        return self._call_tool(
            _inject_resolution_context(messages, classification, resolution, enemy, player),
            _with_tone(COMBAT_NARRATIVE_SYSTEM_PROMPT, tone_directive),
            COMBAT_NARRATIVE_TOOL_NAME, COMBAT_NARRATIVE_TOOL_DESCRIPTION, COMBAT_NARRATIVE_SCHEMA,
        )

    def get_narrative_response(self, messages: list, resolution: str = "chance",
                               tone_directive: str = "") -> dict:
        system_prompt = (
            NARRATIVE_SYSTEM_PROMPT_JUGEMENT if resolution == "jugement" else NARRATIVE_SYSTEM_PROMPT_CHANCE
        )
        return self._call_tool(
            messages, _with_tone(system_prompt, tone_directive),
            NARRATIVE_TOOL_NAME, NARRATIVE_TOOL_DESCRIPTION, NARRATIVE_SCHEMA,
        )

    def get_puzzle_classification(self, messages: list, trigger_ids: list) -> dict:
        return self._call_tool(
            messages, PUZZLE_CLASSIFICATION_SYSTEM_PROMPT,
            PUZZLE_CLASSIFICATION_TOOL_NAME, PUZZLE_CLASSIFICATION_TOOL_DESCRIPTION,
            build_puzzle_classification_schema(trigger_ids),
        )

    def get_puzzle_narrative(self, messages: list, tone_directive: str = "") -> dict:
        return self._call_tool(
            messages, _with_tone(PUZZLE_NARRATIVE_SYSTEM_PROMPT, tone_directive),
            PUZZLE_NARRATIVE_TOOL_NAME, PUZZLE_NARRATIVE_TOOL_DESCRIPTION, PUZZLE_NARRATIVE_SCHEMA,
        )

    def ping(self) -> None:
        self.client.messages.create(
            model=self.model, max_tokens=1, messages=[{"role": "user", "content": "ping"}]
        )


class OpenAIProvider(LLMProvider):
    def __init__(self, model: str = None):
        from openai import OpenAI

        self.client = OpenAI()
        self.model = model or os.getenv("OPENAI_MODEL", "gpt-4o-mini")

    def _call_tool(self, messages: list, system_prompt: str, tool_name: str, tool_description: str, schema: dict) -> dict:
        from openai import BadRequestError

        tool = {
            "type": "function",
            "function": {"name": tool_name, "description": tool_description, "parameters": schema},
        }
        full_messages = [{"role": "system", "content": system_prompt}] + messages
        # Le modèle produit parfois un appel d'outil malformé (JSON cassé, valeur hors
        # enum) : l'API le rejette en 400 "tool_use_failed". Un unique nouvel essai
        # suffit en pratique — au-delà, on laisse remonter (le joueur peut réessayer).
        for attempt in (1, 2):
            try:
                response = self.client.chat.completions.create(
                    model=self.model,
                    messages=full_messages,
                    tools=[tool],
                    tool_choice={"type": "function", "function": {"name": tool_name}},
                )
                break
            except BadRequestError as exc:
                if attempt == 2 or getattr(exc, "code", None) != "tool_use_failed":
                    raise
        tool_calls = response.choices[0].message.tool_calls
        if not tool_calls:
            raise RuntimeError("OpenAI n'a retourné aucun appel d'outil.")
        return json.loads(tool_calls[0].function.arguments)

    def get_action_classification(self, messages: list, finisher: dict = None) -> dict:
        if finisher:
            messages = _inject_finisher_context(messages, finisher)
        return self._call_tool(
            messages, CLASSIFICATION_SYSTEM_PROMPT,
            CLASSIFICATION_TOOL_NAME, CLASSIFICATION_TOOL_DESCRIPTION,
            build_classification_schema(finisher),
        )

    def get_action_narrative(self, messages: list, classification: dict, resolution: dict,
                             enemy: dict, player: dict, tone_directive: str = "") -> dict:
        return self._call_tool(
            _inject_resolution_context(messages, classification, resolution, enemy, player),
            _with_tone(COMBAT_NARRATIVE_SYSTEM_PROMPT, tone_directive),
            COMBAT_NARRATIVE_TOOL_NAME, COMBAT_NARRATIVE_TOOL_DESCRIPTION, COMBAT_NARRATIVE_SCHEMA,
        )

    def get_narrative_response(self, messages: list, resolution: str = "chance",
                               tone_directive: str = "") -> dict:
        system_prompt = (
            NARRATIVE_SYSTEM_PROMPT_JUGEMENT if resolution == "jugement" else NARRATIVE_SYSTEM_PROMPT_CHANCE
        )
        return self._call_tool(
            messages, _with_tone(system_prompt, tone_directive),
            NARRATIVE_TOOL_NAME, NARRATIVE_TOOL_DESCRIPTION, NARRATIVE_SCHEMA,
        )

    def get_puzzle_classification(self, messages: list, trigger_ids: list) -> dict:
        return self._call_tool(
            messages, PUZZLE_CLASSIFICATION_SYSTEM_PROMPT,
            PUZZLE_CLASSIFICATION_TOOL_NAME, PUZZLE_CLASSIFICATION_TOOL_DESCRIPTION,
            build_puzzle_classification_schema(trigger_ids),
        )

    def get_puzzle_narrative(self, messages: list, tone_directive: str = "") -> dict:
        return self._call_tool(
            messages, _with_tone(PUZZLE_NARRATIVE_SYSTEM_PROMPT, tone_directive),
            PUZZLE_NARRATIVE_TOOL_NAME, PUZZLE_NARRATIVE_TOOL_DESCRIPTION, PUZZLE_NARRATIVE_SCHEMA,
        )

    def ping(self) -> None:
        # Hérité tel quel par GroqProvider et OllamaProvider (même client OpenAI).
        self.client.chat.completions.create(
            model=self.model, max_tokens=1, messages=[{"role": "user", "content": "ping"}]
        )


class GroqProvider(OpenAIProvider):
    """GroqCloud : API compatible OpenAI, inférence très rapide (matériel LPU), tier
    gratuit historiquement bien plus généreux que les quotas Gemini rencontrés sur ce
    projet. Réutilise intégralement le chemin tool-calling hérité d'OpenAIProvider."""

    def __init__(self, model: str = None):
        from openai import OpenAI

        api_key = os.getenv("GROQ_API_KEY")
        if not api_key:
            raise RuntimeError(
                "GROQ_API_KEY manquante dans .env. Créé une clé gratuite sur "
                "https://console.groq.com/keys puis renseigne-la."
            )
        self.client = OpenAI(base_url="https://api.groq.com/openai/v1", api_key=api_key)
        self.model = model or os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")


def _strip_json_fencing(text: str) -> str:
    """Retire un éventuel balisage markdown (```json ... ``` ou ``` ... ```) autour du
    JSON — malgré la consigne de ne renvoyer que du JSON brut, certains petits modèles
    locaux l'entourent quand même d'un bloc de code."""
    text = text.strip()
    match = re.match(r"^```(?:json)?\s*\n?(.*?)\n?```$", text, re.DOTALL)
    return match.group(1).strip() if match else text


class OllamaProvider(OpenAIProvider):
    """Modèle local via Ollama. Utilise response_format=json_object au lieu du
    tool-calling force (peu fiable sur les petits modèles locaux)."""

    # Paramètres hors norme OpenAI ajoutes au corps de la requête JSON-mode. Aucun chez
    # Ollama ; ZaiProvider s'en sert pour couper le raisonnement.
    json_mode_extra_body = None

    def __init__(self, model: str = None):
        from openai import OpenAI

        base_url = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434/v1")
        self.client = OpenAI(base_url=base_url, api_key="ollama")
        self.model = model or os.getenv("OLLAMA_MODEL", "qwen2.5:3b")

    def _call_json_mode(self, messages: list, system_prompt: str) -> dict:
        full_messages = [{"role": "system", "content": system_prompt}] + messages
        extra = {"extra_body": self.json_mode_extra_body} if self.json_mode_extra_body else {}
        response = self.client.chat.completions.create(
            model=self.model,
            messages=full_messages,
            response_format={"type": "json_object"},
            **extra,
        )
        content = response.choices[0].message.content
        if not content:
            raise RuntimeError("Ollama n'a retourné aucun contenu.")
        return json.loads(_strip_json_fencing(content))

    def get_action_classification(self, messages: list, finisher: dict = None) -> dict:
        if finisher:
            messages = _inject_finisher_context(messages, finisher)
        result = self._call_json_mode(messages, CLASSIFICATION_SYSTEM_PROMPT_JSON_MODE)
        # Pas de schéma force en mode JSON : un petit modèle local peut halluciner un
        # id inexistant ou omettre la clé — rabattu sur AUCUN (jamais de mise à mort
        # par accident).
        if finisher and result.get("matched_finisher") != finisher["id"]:
            result["matched_finisher"] = FINISHER_NO_MATCH
        return result

    def get_action_narrative(self, messages: list, classification: dict, resolution: dict,
                             enemy: dict, player: dict, tone_directive: str = "") -> dict:
        return self._call_json_mode(
            _inject_resolution_context(messages, classification, resolution, enemy, player),
            _with_tone(COMBAT_NARRATIVE_SYSTEM_PROMPT_JSON_MODE, tone_directive),
        )

    def get_narrative_response(self, messages: list, resolution: str = "chance",
                               tone_directive: str = "") -> dict:
        system_prompt = (
            NARRATIVE_SYSTEM_PROMPT_JUGEMENT_JSON_MODE
            if resolution == "jugement"
            else NARRATIVE_SYSTEM_PROMPT_CHANCE_JSON_MODE
        )
        return self._call_json_mode(messages, _with_tone(system_prompt, tone_directive))

    def get_puzzle_classification(self, messages: list, trigger_ids: list) -> dict:
        # Pas de schéma force en mode JSON : un petit modèle local peut halluciner un id
        # inexistant — rabattu sur AUCUN (resolve_puzzle le traiterait de toute façon
        # comme un no_match, mais autant garder un contrat de sortie propre).
        result = self._call_json_mode(messages, PUZZLE_CLASSIFICATION_SYSTEM_PROMPT_JSON_MODE)
        if result.get("matched_trigger") not in list(trigger_ids) + [PUZZLE_NO_MATCH]:
            return {"matched_trigger": PUZZLE_NO_MATCH}
        return result

    def get_puzzle_narrative(self, messages: list, tone_directive: str = "") -> dict:
        return self._call_json_mode(
            messages, _with_tone(PUZZLE_NARRATIVE_SYSTEM_PROMPT_JSON_MODE, tone_directive)
        )


class ZaiProvider(OllamaProvider):
    """Z.ai (Zhipu AI) : les modèles `glm-*-flash` sont le **seul palier gratuit
    permanent** relevé sur le marché chinois — sans carte bancaire, de l'ordre de
    1 000 requêtes/jour (~500 tours de jeu) là où Gemini en offre 20. Voir
    [docs/fournisseurs_llm.md](docs/fournisseurs_llm.md).

    **Hérite d'`OllamaProvider`, pas d'`OpenAIProvider`, et ce n'est pas un détail** :
    l'API Z.ai ne supporte que `tool_choice="auto"` (sa documentation est explicite :
    « The default value is auto, and only auto is supported »), donc le chemin d'appel
    d'outil forcé du §1.11 lui est inaccessible. Elle accepte en revanche
    `response_format={"type": "json_object"}` — exactement le chemin déjà écrit pour les
    modèles locaux, prompts `*_JSON_MODE` et dé-balisage markdown compris.

    Conséquence à garder en tête : **aucun schéma contraint**, donc aucun enum forcé sur
    `matched_trigger` / `matched_finisher`. Les rabattements sur AUCUN d'`OllamaProvider`
    restent la seule protection, et ils transforment une hallucination d'id en **faux
    négatif** — l'anomalie qui frustre le joueur. D'où l'audit obligatoire avant toute
    mise en service :

        python3 audit_matching.py --fournisseur zai --modele glm-4.7-flash

    Les erreurs de quota n'ont demandé aucun traitement particulier : Z.ai renvoie
    HTTP 429 sur toute sa famille de limites (1113 solde, 1302 débit, 1305 surcharge,
    1308/1310 périodes), que `is_quota_error` détecte déjà."""

    # Coupe le raisonnement. Ces modèles raisonnent par défaut, ce qui multiplie la
    # latence — le premier risque de ce fournisseur — sans rien apporter à des contrats
    # JSON de deux clés.
    json_mode_extra_body = {"thinking": {"type": "disabled"}}

    # Modèle par défaut : `glm-4.5-flash`, PAS le 4.7 malgré son numéro. Mesuré le
    # 2026-08-17 sur une vraie narration d'énigme (4 appels chacun, raisonnement déjà
    # coupé) : 4,8 s par appel et aucun échec pour le 4.5, contre 16,1 s et un 429
    # « service surchargé » sur 4 pour le 4.7 — soit ~10 s par tour de jeu contre ~32 s.

    def __init__(self, model: str = None):
        from openai import OpenAI

        api_key = os.getenv("ZAI_API_KEY")
        if not api_key:
            raise RuntimeError(
                "ZAI_API_KEY manquante dans .env. Crée une clé gratuite (sans carte) sur "
                "https://z.ai/manage-apikey/apikey-list puis renseigne-la."
            )
        self.client = OpenAI(base_url="https://api.z.ai/api/paas/v4", api_key=api_key)
        self.model = model or os.getenv("ZAI_MODEL", "glm-4.5-flash")

    def ping(self) -> None:
        # Le ping hérité, mais sans raisonnement : une sonde d'un seul token n'a pas à
        # payer une chaîne de pensée en temps d'attente.
        self.client.chat.completions.create(
            model=self.model,
            max_tokens=1,
            messages=[{"role": "user", "content": "ping"}],
            extra_body=self.json_mode_extra_body,
        )


class GeminiProvider(LLMProvider):
    def __init__(self, model: str = None):
        from google import genai

        self.client = genai.Client()
        self.model = model or os.getenv("GEMINI_MODEL", "gemini-2.5-flash")

    def _call_tool(self, messages: list, system_prompt: str, tool_name: str, tool_description: str, schema: dict) -> dict:
        from google.genai import types

        tool = types.Tool(
            function_declarations=[
                types.FunctionDeclaration(name=tool_name, description=tool_description, parameters=schema)
            ]
        )
        contents = [
            types.Content(
                role="model" if m["role"] == "assistant" else "user",
                parts=[types.Part.from_text(text=m["content"])],
            )
            for m in messages
        ]
        response = self.client.models.generate_content(
            model=self.model,
            contents=contents,
            config=types.GenerateContentConfig(
                system_instruction=system_prompt,
                tools=[tool],
                tool_config=types.ToolConfig(
                    function_calling_config=types.FunctionCallingConfig(
                        mode="ANY",
                        allowed_function_names=[tool_name],
                    )
                ),
            ),
        )
        for part in response.candidates[0].content.parts:
            if part.function_call:
                return dict(part.function_call.args)
        raise RuntimeError("Gemini n'a retourné aucun appel de fonction.")

    def get_action_classification(self, messages: list, finisher: dict = None) -> dict:
        if finisher:
            messages = _inject_finisher_context(messages, finisher)
        return self._call_tool(
            messages, CLASSIFICATION_SYSTEM_PROMPT,
            CLASSIFICATION_TOOL_NAME, CLASSIFICATION_TOOL_DESCRIPTION,
            build_classification_schema(finisher),
        )

    def get_action_narrative(self, messages: list, classification: dict, resolution: dict,
                             enemy: dict, player: dict, tone_directive: str = "") -> dict:
        return self._call_tool(
            _inject_resolution_context(messages, classification, resolution, enemy, player),
            _with_tone(COMBAT_NARRATIVE_SYSTEM_PROMPT, tone_directive),
            COMBAT_NARRATIVE_TOOL_NAME, COMBAT_NARRATIVE_TOOL_DESCRIPTION, COMBAT_NARRATIVE_SCHEMA,
        )

    def get_narrative_response(self, messages: list, resolution: str = "chance",
                               tone_directive: str = "") -> dict:
        system_prompt = (
            NARRATIVE_SYSTEM_PROMPT_JUGEMENT if resolution == "jugement" else NARRATIVE_SYSTEM_PROMPT_CHANCE
        )
        return self._call_tool(
            messages, _with_tone(system_prompt, tone_directive),
            NARRATIVE_TOOL_NAME, NARRATIVE_TOOL_DESCRIPTION, NARRATIVE_SCHEMA,
        )

    def get_puzzle_classification(self, messages: list, trigger_ids: list) -> dict:
        return self._call_tool(
            messages, PUZZLE_CLASSIFICATION_SYSTEM_PROMPT,
            PUZZLE_CLASSIFICATION_TOOL_NAME, PUZZLE_CLASSIFICATION_TOOL_DESCRIPTION,
            build_puzzle_classification_schema(trigger_ids),
        )

    def get_puzzle_narrative(self, messages: list, tone_directive: str = "") -> dict:
        return self._call_tool(
            messages, _with_tone(PUZZLE_NARRATIVE_SYSTEM_PROMPT, tone_directive),
            PUZZLE_NARRATIVE_TOOL_NAME, PUZZLE_NARRATIVE_TOOL_DESCRIPTION, PUZZLE_NARRATIVE_SCHEMA,
        )

    def ping(self) -> None:
        from google.genai import types

        self.client.models.generate_content(
            model=self.model,
            contents="ping",
            config=types.GenerateContentConfig(max_output_tokens=1),
        )


# ─── Détection d'erreurs de quota ─────────────────────────────────────────────

def is_quota_error(exc: Exception) -> bool:
    """Détecte une erreur de quota/crédit/limite de requêtes, quel que soit le
    fournisseur — chacun a son propre format d'erreur (Anthropic, OpenAI, Gemini),
    mais tous mentionnent ces mots-clés dans le message ou le code de statut. Les
    crédits épuisés (et pas seulement les limites de débit) sont couverts :
    "insufficient_quota" (OpenAI), "credit balance is too low" (Anthropic)."""
    text = str(exc)
    lowered = text.lower()
    return (
        "429" in text
        or "resource_exhausted" in lowered
        or "rate_limit" in lowered
        or "quota" in lowered
        or "credit" in lowered
    )


def _retry_delay_seconds(exc: Exception) -> float:
    """Délai avant de retenter un fournisseur en quota épuisé, extrait au mieux de
    l'erreur elle-même : en-tête Retry-After (standard), "try again in 2m59.5s"
    (Groq), "retryDelay": "36s" (Gemini). À défaut, LLM_QUOTA_COOLDOWN (secondes,
    120 par défaut) — mieux vaut sous-estimer : un fournisseur retente trop tôt
    coûte un appel raté, un délai surestime prive le jeu d'un fournisseur revenu."""
    headers = getattr(getattr(exc, "response", None), "headers", None)
    if headers:
        retry_after = headers.get("retry-after")
        if retry_after:
            try:
                return float(retry_after)
            except ValueError:
                pass
    text = str(exc)
    match = re.search(r"try again in (?:(\d+)m)?([\d.]+)s", text, re.IGNORECASE)
    if match:
        return int(match.group(1) or 0) * 60 + float(match.group(2))
    match = re.search(r"retryDelay['\"]?\s*:\s*['\"]?([\d.]+)s?", text)
    if match:
        return float(match.group(1))
    return float(os.getenv("LLM_QUOTA_COOLDOWN", "120"))


class AllProvidersExhaustedError(RuntimeError):
    """Plus aucun fournisseur LLM n'a de crédit : tous ceux de la chaine ont leur
    quota épuisé. Le message (destine au joueur) liste chaque fournisseur et son
    délai de reprise estime ; `statuses` porte le détail structure."""

    def __init__(self, statuses: list):
        self.statuses = statuses
        details = " ; ".join(f"{s['provider']} : {s['detail']}" for s in statuses)
        super().__init__(
            f"Aucun fournisseur LLM n'a de crédit restant — {details}. Attends le "
            "délai indiqué, ou ajoute un fournisseur dans LLM_FALLBACK_PROVIDERS (.env)."
        )


# ─── FallbackProvider ─────────────────────────────────────────────────────────

class FallbackProvider(LLMProvider):
    """Enchaine plusieurs providers dans l'ordre de préférence : si l'un échoue avec
    une erreur de quota/crédit épuisé, bascule automatiquement sur le suivant et
    mémorise le délai de reprise — le fournisseur épuisé n'est plus appelé avant
    l'expiration du délai (pas d'appel perdu à chaque tour), puis redevient
    prioritaire dès qu'il est disponible (retour automatique au fournisseur
    principal). Quand TOUS sont marques épuisés, le plus proche de la reprise est
    quand même tente (sonde optimiste : le crédit a pu revenir plus tôt qu'annonce) ;
    si lui aussi échoue par quota, AllProvidersExhaustedError est levée avec l'état
    de chaque fournisseur. Toute AUTRE erreur (bug réel, clé invalide, etc.) remonte
    immédiatement sans repli. Les bascules sont annoncées sur stdout (console) et
    accumulées pour l'interface web via pop_notices()."""

    def __init__(self, providers: list):
        if not providers:
            raise ValueError("FallbackProvider nécessite au moins un provider.")
        self.providers = providers
        self.exhausted_until = [0.0] * len(providers)
        self.active_index = 0
        self.notices = []

    @staticmethod
    def _label(provider) -> str:
        return getattr(provider, "provider_name", type(provider).__name__)

    def _notify(self, message: str) -> None:
        print(f"[FallbackProvider] {message}")
        self.notices.append(message)

    def pop_notices(self) -> list:
        """Annonces (bascules, quotas épuisés) accumulées depuis le dernier appel —
        vidées à la lecture. L'interface web les restitue dans le journal."""
        notices, self.notices = self.notices, []
        return notices

    def status(self) -> list:
        """État connu de chaque fournisseur, sans dépenser de crédit : base sur les
        erreurs de quota déjà rencontrées (aucun fournisseur supporte n'expose de
        solde consultable par API — pour une interrogation active, voir probe())."""
        now = time.time()
        statuses = []
        for provider, until in zip(self.providers, self.exhausted_until):
            remaining = until - now
            statuses.append({
                "provider": self._label(provider),
                "available": remaining <= 0,
                "detail": (
                    "disponible" if remaining <= 0
                    else f"quota/crédit épuisé, réessai possible dans ~{int(remaining) + 1} s"
                ),
            })
        return statuses

    def probe(self) -> list:
        """Interroge activement chaque fournisseur : un appel minimal (1 token, voir
        LLMProvider.ping) est le seul moyen fiable de savoir s'il reste du crédit.
        Coûte une requête minuscule par fournisseur ; met à jour l'état de la chaine."""
        statuses = []
        for index, provider in enumerate(self.providers):
            label = self._label(provider)
            try:
                provider.ping()
            except NotImplementedError:
                statuses.append({"provider": label, "available": None, "detail": "sonde non supportée"})
                continue
            except Exception as exc:
                if is_quota_error(exc):
                    self.exhausted_until[index] = time.time() + _retry_delay_seconds(exc)
                    statuses.append({"provider": label, "available": False, "detail": "quota/crédit épuisé"})
                else:
                    statuses.append({"provider": label, "available": False, "detail": f"erreur : {exc}"})
                continue
            self.exhausted_until[index] = 0.0
            statuses.append({"provider": label, "available": True, "detail": "disponible"})
        return statuses

    def _try_in_order(self, call):
        now = time.time()
        candidates = [i for i in range(len(self.providers)) if self.exhausted_until[i] <= now]
        if not candidates:
            # Tous marques épuisés : sonde optimiste sur le plus proche de la reprise
            # (les délais sont des estimations, le crédit a pu revenir plus tôt).
            candidates = [min(range(len(self.providers)), key=lambda i: self.exhausted_until[i])]
        for index in candidates:
            provider = self.providers[index]
            try:
                result = call(provider)
            except Exception as exc:
                if not is_quota_error(exc):
                    raise
                delay = _retry_delay_seconds(exc)
                self.exhausted_until[index] = time.time() + delay
                self._notify(f"{self._label(provider)} : quota/crédit épuisé (réessai dans ~{int(delay)} s).")
                continue
            if index != self.active_index:
                self._notify(f"Le Maître du Jeu utilise désormais {self._label(provider)}.")
                self.active_index = index
            self.exhausted_until[index] = 0.0
            return result
        raise AllProvidersExhaustedError(self.status())

    def get_action_classification(self, messages: list, finisher: dict = None) -> dict:
        return self._try_in_order(lambda p: p.get_action_classification(messages, finisher=finisher))

    def get_action_narrative(self, messages: list, classification: dict, resolution: dict,
                             enemy: dict, player: dict, tone_directive: str = "") -> dict:
        return self._try_in_order(
            lambda p: p.get_action_narrative(
                messages, classification, resolution, enemy, player, tone_directive
            )
        )

    def get_narrative_response(self, messages: list, resolution: str = "chance",
                               tone_directive: str = "") -> dict:
        return self._try_in_order(
            lambda p: p.get_narrative_response(messages, resolution=resolution, tone_directive=tone_directive)
        )

    def get_puzzle_classification(self, messages: list, trigger_ids: list) -> dict:
        return self._try_in_order(lambda p: p.get_puzzle_classification(messages, trigger_ids))

    def get_puzzle_narrative(self, messages: list, tone_directive: str = "") -> dict:
        return self._try_in_order(lambda p: p.get_puzzle_narrative(messages, tone_directive))


# ─── Factory ──────────────────────────────────────────────────────────────────

_PROVIDER_CLASSES = {
    "anthropic": AnthropicProvider,
    "openai": OpenAIProvider,
    "gemini": GeminiProvider,
    "ollama": OllamaProvider,
    "groq": GroqProvider,
    "zai": ZaiProvider,
}


def _split_entry(entry: str) -> tuple:
    """Découpe une entrée de chaîne "fournisseur[:modèle]" en (nom, modèle|None).

    Le découpage se fait sur le PREMIER ':' seulement : les identifiants de modèle
    en contiennent eux-mêmes (Ollama : "ollama:qwen2.5:3b" → ("ollama", "qwen2.5:3b")).
    Seul le nom du fournisseur est normalisé en minuscules — les identifiants de
    modèle sont sensibles à la casse chez certains fournisseurs."""
    name, _, model = entry.strip().partition(":")
    return name.strip().lower(), (model.strip() or None)


def _build_provider(entry: str) -> LLMProvider:
    """Instancie une entrée de chaîne, avec son modèle explicite s'il est précisé.

    Préciser le modèle permet de faire figurer PLUSIEURS FOIS le même fournisseur
    dans la chaîne avec des modèles différents (2026-07-31) — utile parce que les
    quotas Groq sont comptés **par modèle** : enchaîner deux modèles Groq cumule
    leurs quotas avec une seule clé API. Attention, tous les modèles ne tiennent pas
    le contrat d'appel d'outil forcé du §1.11 (qwen3.6-27b et llama-3.1-8b échouent
    en `tool_use_failed`, qui n'est PAS une erreur de quota et ne déclenche donc
    aucun repli) : n'y mettre que des modèles validés."""
    name, model = _split_entry(entry)
    if name not in _PROVIDER_CLASSES:
        raise ValueError(
            f"Provider LLM inconnu: '{name}'. Utilise {', '.join(sorted(_PROVIDER_CLASSES))}."
        )
    provider = _PROVIDER_CLASSES[name](model) if model else _PROVIDER_CLASSES[name]()
    # Le nom porte le modèle quand il est explicite : sans cela, une bascule entre
    # deux modèles du même fournisseur s'annoncerait « groq → groq » au joueur.
    provider.provider_name = f"{name}:{provider.model}" if model else name
    return provider


def get_provider(name: str = None) -> LLMProvider:
    """Instancie la chaine de fournisseurs : LLM_PROVIDER (ou l'argument "name") en
    principal, puis LLM_FALLBACK_PROVIDERS (liste ordonnée séparée par des virgules ;
    l'ancienne LLM_FALLBACK_PROVIDER à valeur unique reste acceptée) comme replis en
    cas de quota/crédit épuisé. Le tout est toujours enveloppe dans un
    FallbackProvider — même seul, il apporte l'erreur claire "aucun crédit restant"
    et le statut interrogeable (status()/probe()). Un repli qui ne peut pas
    s'instancier (clé API manquante, paquet absent) est ignore avec un avertissement
    plutôt que d'empêcher le jeu de démarrer.

    Chaque entrée s'écrit "fournisseur" (le modèle vient alors de l'environnement,
    ex. GROQ_MODEL) ou "fournisseur:modèle" pour le fixer explicitement. Cette
    seconde forme autorise le MÊME fournisseur plusieurs fois avec des modèles
    différents — la déduplication porte sur le couple, pas sur le nom seul :

        LLM_PROVIDER=groq:openai/gpt-oss-120b
        LLM_FALLBACK_PROVIDERS=groq:llama-3.3-70b-versatile,gemini

    Les quotas Groq étant comptés par modèle, une telle chaîne cumule deux quotas
    avec une seule clé API (voir docs/fournisseurs_llm.md)."""
    primary_entry = name or os.getenv("LLM_PROVIDER", "anthropic")
    raw = os.getenv("LLM_FALLBACK_PROVIDERS") or os.getenv("LLM_FALLBACK_PROVIDER") or ""
    fallback_entries = [e for e in raw.split(",") if e.strip()]

    primary = _build_provider(primary_entry)
    providers = [primary]
    # Déduplication sur le modèle EFFECTIF (après instanciation), pas sur le texte de
    # l'entrée : "groq:llama-3.3-70b-versatile" et "groq" tout court désignent le même
    # fournisseur si GROQ_MODEL vaut ce modèle — un doublon coûterait un appel perdu à
    # chaque bascule, puisque les deux entrées s'épuiseraient ensemble.
    seen = {(_split_entry(primary_entry)[0], primary.model)}
    for fallback_entry in fallback_entries:
        try:
            provider = _build_provider(fallback_entry)
        except Exception as exc:
            print(
                f"[FallbackProvider] repli '{fallback_entry.strip()}' ignore "
                f"(instanciation impossible : {exc})"
            )
            continue
        key = (_split_entry(fallback_entry)[0], provider.model)
        if key in seen:
            print(
                f"[FallbackProvider] repli '{fallback_entry.strip()}' ignore "
                f"(doublon : {key[0]} / {key[1]} est déjà dans la chaîne)"
            )
            continue
        seen.add(key)
        providers.append(provider)
    return FallbackProvider(providers)
