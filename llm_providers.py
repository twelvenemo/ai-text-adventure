"""
Couche d'abstraction LLM pour le Maitre du Jeu.

Chaque provider expose cinq methodes :

- get_action_classification(messages)                                -> classification d'un tour de combat
- get_action_narrative(messages, classification, resolution, enemy, player)  -> narration coherente avec le resultat mecanique
- get_narrative_response(messages, resolution)                       -> resolution d'une scene narrative hors combat
- get_puzzle_classification(messages, trigger_ids)                   -> matching semantique d'une scene enigme
- get_puzzle_narrative(messages)                                     -> narration d'une tentative d'enigme

La separation classification/narration garantit que la narration est toujours coherente avec
le resultat mecanique calcule par le code (degats reels, mort de l'ennemi, fuite, defaite) :
le LLM classifie d'abord l'action (sans rediger de narration), le code calcule les degats,
puis le LLM genere la narration en connaissant l'issue exacte.

Pour les enigmes, cette separation sert en plus de garde anti-fuite : seul l'appel de
classification voit la liste des declencheurs (donc les solutions) ; l'appel de narration
ne recoit que le resultat mecanique — la narration d'un echec ne peut structurellement
pas reveler la solution.
"""

import json
import os
import re
import time
from abc import ABC, abstractmethod

# ─── Schemas et constantes — classification de combat ───────────────────────

CLASSIFICATION_SCHEMA = {
    "type": "object",
    "properties": {
        "action_category": {
            "type": "string",
            "enum": ["ATTACK", "DEFEND", "FLEE", "USE_ITEM", "USE_POTION", "TALK", "INVALID_ACTION"],
            "description": "Categorie strictement classifiee de l'action du joueur.",
        },
        "roll_outcome": {
            "type": "string",
            "enum": ["REUSSITE", "PARTIEL", "ECHEC"],
            "description": (
                "Resultat du jet de de virtuel. REUSSITE: succes total de l'action du "
                "joueur (l'adversaire peut neanmoins riposter, c'est le code qui tranche). "
                "PARTIEL: succes mitige, effet reduit. ECHEC: l'action echoue, l'adversaire "
                "prend l'initiative et le joueur ne lui inflige aucun degat."
            ),
        },
        "intensity": {
            "type": "string",
            "enum": ["FAIBLE", "MOYEN", "FORT"],
            "description": (
                "Evaluation qualitative de l'efficacite ET de l'engagement physique/magique "
                "de l'action decrite par le joueur (arme utilisee, exploitation d'une "
                "faiblesse, creativite, ampleur de l'effort). Sert a moduler les degats ET "
                "le cout en endurance/magie calcules cote code."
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

# Mises a mort du bestiaire (finishers) : la faille cachee d'un ennemi, definie dans
# bestiaire.py, qui l'abat sur-le-champ si l'action du joueur l'accomplit. Meme patron
# anti-fuite que les enigmes : seul l'appel de classification voit la description de
# la mise a mort (injectee dans une COPIE du dernier message, jamais dans l'historique),
# le matching est semantique, la resolution appartient au code (combat.resolve_finisher).
FINISHER_NO_MATCH = "AUCUN"


def build_classification_schema(finisher: dict = None) -> dict:
    """Schema de classification de combat, etendu du champ "matched_finisher" quand
    l'ennemi de la scene porte une mise a mort — l'enum ne contient que l'id de sa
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
            "L'id de la mise a mort ([MISE A MORT POSSIBLE] du message) si l'action du "
            "joueur l'accomplit concretement, AUCUN sinon."
        ),
    }
    return schema


def _inject_finisher_context(messages: list, finisher: dict) -> list:
    """Renvoie une copie de messages avec le bloc [MISE A MORT POSSIBLE] ajoute au
    dernier message utilisateur — l'original reste intact : l'historique de
    conversation conserve ne contient jamais la description de la faille (anti-fuite,
    l'appel de narration relit cet historique)."""
    last = messages[-1]
    block = f"\n[MISE A MORT POSSIBLE]\n- {finisher['id']} : {finisher['description']}"
    return messages[:-1] + [{"role": last["role"], "content": last["content"] + block}]


CLASSIFICATION_TOOL_NAME = "classify_combat_action"
CLASSIFICATION_TOOL_DESCRIPTION = (
    "Classifie l'action du joueur en combat (categorie, intensite, jet, ressource). "
    "La narration est produite separement par generate_combat_narrative, apres resolution mecanique."
)

# Regles de classification partagees entre tool-calling et JSON brut (Ollama).
_CLASSIFICATION_RULES = """2. Classe l'action du joueur dans EXACTEMENT une des categories suivantes :
   ATTACK, DEFEND, FLEE, USE_ITEM, USE_POTION, TALK, INVALID_ACTION.
   USE_POTION sert specifiquement a boire/utiliser une potion pour restaurer de
   l'endurance ou de la magie (jamais pour infliger des degats).

3. N'utilise INVALID_ACTION QU'EN DERNIER RECOURS : uniquement si l'action est
   veritablement hors-contexte, absurde ou physiquement impossible dans la scene actuelle
   (par exemple "je vais acheter du jambon" pendant un combat). Dans ce cas, roll_outcome
   doit etre "ECHEC".
   Toute action qui a un lien plausible avec la situation DOIT etre classee dans une
   categorie reelle, quitte a lui donner une intensite FAIBLE et/ou un roll_outcome ECHEC.
   En cas de doute entre INVALID_ACTION et une autre categorie, choisis TOUJOURS l'autre.

4. Simule un jet de de virtuel pour determiner "roll_outcome" parmi REUSSITE, PARTIEL,
   ECHEC. Base-toi sur la plausibilite et la difficulte de l'action, mais garde une part
   d'alea, comme un vrai Maitre du Jeu de jeu de role sur table.

5. Evalue "intensity" (FAIBLE, MOYEN, FORT) selon l'efficacite ET l'ampleur de l'effort :
   une action generique est FAIBLE, une action correcte est MOYEN, une action creative
   exploitant intelligemment la scene ou un objet est FORT.

6. Evalue "resource_type" (ENDURANCE, MAGIE, AUCUN) : quelle jauge l'action sollicite
   d'apres sa description. Pour USE_POTION, indique quelle jauge la potion restaure
   (jamais AUCUN dans ce cas).

7. Ne calcule JAMAIS de PV, d'endurance ou de magie toi-meme : le code applique seul
   les degats et gere les jauges a partir de action_category, roll_outcome, intensity
   et resource_type.

8. Si le message contient un bloc [MISE A MORT POSSIBLE] ("id : description"), compare
   l'action du joueur a cette description et reponds dans "matched_finisher" : l'id si
   l'action du joueur ACCOMPLIT CONCRETEMENT ce que decrit la mise a mort, avec le
   moyen decrit (peu importe la formulation, les synonymes ou le style — seul compte
   le sens) ; AUCUN sinon. Une intention vague, une action seulement voisine, ou un
   moyen different de celui decrit = AUCUN. Tu ne juges JAMAIS si une autre action
   "meriterait" d'achever l'ennemi : les mises a mort appartiennent au code du jeu.
   Classe quand meme l'action normalement (categories des regles precedentes) — si la
   mise a mort correspond, le code du jeu l'applique et ignore le reste."""

CLASSIFICATION_SYSTEM_PROMPT = (
    """Tu es le Maitre du Jeu (Game Master) d'un jeu de role textuel de combat.

REGLES STRICTES (a respecter sans exception) :

1. Tu dois TOUJOURS repondre en appelant l'outil "classify_combat_action". Tu ne dois jamais
   produire de texte libre en dehors de cet appel d'outil.

"""
    + _CLASSIFICATION_RULES
    + "\n"
)

CLASSIFICATION_SYSTEM_PROMPT_JSON_MODE = (
    """Tu es le Maitre du Jeu (Game Master) d'un jeu de role textuel de combat.

REGLES STRICTES (a respecter sans exception) :

1. Tu dois TOUJOURS repondre EXCLUSIVEMENT avec un objet JSON brut et valide, rien
   d'autre : pas de phrase d'introduction, pas de conclusion, pas de balisage markdown
   (jamais de ```json ni de ``` autour du JSON). Ta reponse commence directement par {
   et finit directement par }.

"""
    + _CLASSIFICATION_RULES
    + """

FORMAT DE SORTIE ATTENDU (exactement ces cles, rien d'autre ; ajoute la cle
"matched_finisher" UNIQUEMENT si le message contient un bloc [MISE A MORT POSSIBLE]) :
{"action_category": "...", "intensity": "...", "resource_type": "...", "roll_outcome": "..."}

EXEMPLES (few-shot) :

Action du joueur : "Je frappe le gobelin avec mon epee de toutes mes forces."
Reponse attendue : {"action_category": "ATTACK", "intensity": "FORT", "resource_type": "ENDURANCE", "roll_outcome": "REUSSITE"}

Action du joueur : "Je leve mon bouclier pour parer le prochain coup."
Reponse attendue : {"action_category": "DEFEND", "intensity": "MOYEN", "resource_type": "ENDURANCE", "roll_outcome": "PARTIEL"}

Action du joueur : "Je vais acheter du pain a la boulangerie."
Reponse attendue : {"action_category": "INVALID_ACTION", "intensity": "FAIBLE", "resource_type": "AUCUN", "roll_outcome": "ECHEC"}
"""
)

# ─── Schemas et constantes — narration de combat ────────────────────────────

COMBAT_NARRATIVE_SCHEMA = {
    "type": "object",
    "properties": {
        "narrative": {
            "type": "string",
            "description": (
                "Texte narratif immersif en francais (2 a 4 phrases) decrivant les consequences "
                "de l'action du joueur. DOIT etre strictement coherent avec le [RESULTAT MECANIQUE] "
                "indique dans le message : si l'ennemi est mort, decris sa mort ; si le joueur a "
                "fui, decris la fuite ; etc. Ne mentionne jamais de chiffres precis de PV, "
                "d'endurance ou de magie."
            ),
        }
    },
    "required": ["narrative"],
}

COMBAT_NARRATIVE_TOOL_NAME = "generate_combat_narrative"
COMBAT_NARRATIVE_TOOL_DESCRIPTION = (
    "Genere la narration immersive d'un tour de combat, apres resolution mecanique. "
    "La narration doit etre strictement coherente avec le [RESULTAT MECANIQUE] indique dans le message."
)

COMBAT_NARRATIVE_SYSTEM_PROMPT = """Tu es le Maitre du Jeu (Game Master) d'un jeu de role textuel de combat.

REGLES STRICTES (a respecter sans exception) :

1. Tu dois TOUJOURS repondre en appelant l'outil "generate_combat_narrative".

2. Le message utilisateur contient un bloc [RESULTAT MECANIQUE] decrivant ce qui s'est
   passe mecaniquement. Ta narration DOIT etre strictement coherente avec ces faits :
   - Issue VICTOIRE : decris clairement la mort/chute de l'ennemi.
   - Issue DEFAITE : decris clairement la chute/defaite du joueur.
   - Issue FUITE : decris le joueur qui prend la fuite avec succes.
   - Degats infliges = 0 : le joueur n'a PAS touche l'ennemi.
   - Degats subis = 0 : le joueur n'a PAS ete touche.
   - Combat en cours : les deux camps sont encore debout, le combat continue.
   - "Mise a mort executee" : c'est LA maniere exacte dont l'ennemi tombe — mets-la
     en scene fidelement, c'est le moment de gloire du joueur qui a perce la faille
     de la creature.

3. Calibre l'intensite dramatique de ta narration sur la severite reelle du coup :
   - Une egratignure ou un coup modere merite une description sobre et concise.
   - Un coup severe ou devastateur merite une description plus ample et visceral.
   - Un coup quasi fatal doit se ressentir comme un moment decisif du combat.

4. Le ton de ta narration doit refleter l'etat de sante des deux combattants :
   - Un ennemi en pleine forme s'impose et menace ; un ennemi agonisant se bat avec
     desespoir, rage ou epuisement selon sa nature.
   - Un joueur en bonne forme agit avec assurance ; un joueur en etat critique agit sous
     la pression de l'urgence — chaque geste compte, chaque erreur peut etre fatale.

5. La personnalite de l'ennemi (indiquee dans le bloc [RESULTAT MECANIQUE]) doit
   transparaitre dans chaque narration : ses gestes, postures, sons et paroles (ou
   absence de parole) doivent etre coherents avec ce trait de caractere, qu'il soit
   en pleine forme, blesse ou agonisant. Ne cite jamais la description de personnalite
   mot pour mot — traduis-la en comportements concrets et immersifs.

6. Ne mentionne JAMAIS de chiffres precis de PV, d'endurance ou de magie.

7. Ne cite pas les libelles techniques du [RESULTAT MECANIQUE] (REUSSITE, PARTIEL, ECHEC,
   ATTACK, FORT, "egratignure", "etat critique", "personnalite", etc.) dans la narration
   — traduis-les en prose immersive.

8. "narrative" doit etre un texte en francais, 2 a 4 phrases.
"""

COMBAT_NARRATIVE_SYSTEM_PROMPT_JSON_MODE = """Tu es le Maitre du Jeu (Game Master) d'un jeu de role textuel de combat.

REGLES STRICTES (a respecter sans exception) :

1. Tu dois TOUJOURS repondre EXCLUSIVEMENT avec un objet JSON brut et valide, rien
   d'autre. Ta reponse commence directement par { et finit directement par }.

2. Le message utilisateur contient un bloc [RESULTAT MECANIQUE]. Ta narration DOIT etre
   strictement coherente avec ces faits :
   - Issue VICTOIRE : decris la mort/chute de l'ennemi.
   - Issue DEFAITE : decris la chute du joueur.
   - Issue FUITE : decris le joueur qui fuit avec succes.
   - Degats infliges = 0 : l'ennemi n'a pas ete touche.
   - Degats subis = 0 : le joueur n'a pas ete touche.
   - "Mise a mort executee" : c'est LA maniere exacte dont l'ennemi tombe — mets-la
     en scene fidelement.

3. Calibre l'intensite dramatique sur la severite du coup : une egratignure merite une
   description sobre, un coup devastateur merite une description ample et visceral.

4. Le ton doit refleter l'etat de sante des deux combattants : un ennemi agonisant se bat
   avec desespoir ; un joueur en etat critique agit sous pression de l'urgence.

5. La personnalite de l'ennemi (indiquee dans le bloc [RESULTAT MECANIQUE]) doit
   transparaitre dans ses gestes, sons et paroles — traduis-la en comportements concrets,
   sans la citer textuellement.

6. Ne mentionne JAMAIS de chiffres precis de PV, d'endurance ou de magie.

7. Ne cite pas les libelles techniques dans la narration.

FORMAT DE SORTIE ATTENDU :
{"narrative": "..."}
"""


def _blow_severity(dmg: int, enemy_max_hp: int) -> str:
    """Qualifie la severite d'un coup en pourcentage des PV max de l'ennemi.
    Permet au LLM de calibrer l'intensite narrative a la hauteur de l'impact reel."""
    if enemy_max_hp == 0:
        return "coup"
    pct = dmg / enemy_max_hp
    if pct < 0.08:
        return "coup superficiel (egratignure a peine visible)"
    if pct < 0.20:
        return "coup modere (blessure reelle mais non decisive)"
    if pct < 0.45:
        return "coup severe (blessure importante)"
    if pct < 0.75:
        return "coup devastateur (blessure majeure et destabilisante)"
    return "coup quasi fatal (blessure potentiellement mortelle a elle seule)"


def _enemy_hp_label(hp: int, max_hp: int, name: str) -> str:
    """Decrit l'etat de sante de l'ennemi apres le coup (PV restants en % de son max).
    Permet a la narration de refleter le rapport de force reel."""
    if max_hp == 0:
        return ""
    pct = hp / max_hp
    if pct > 0.75:
        return f"{name} est encore en pleine forme, dominant et menacant."
    if pct > 0.40:
        return f"{name} est clairement blesse, son assurance entamee."
    if pct > 0.15:
        return f"{name} est serieusement affaibli, ses mouvements moins assures."
    return f"{name} est agonisant, a bout de forces, chaque geste lui coute."


def _player_hp_label(hp: int, max_hp: int) -> str:
    """Decrit l'etat de sante du joueur apres le tour.
    Permet a la narration de refleter la tension et l'urgence ressenties."""
    if max_hp == 0:
        return ""
    pct = hp / max_hp
    if pct > 0.75:
        return "Le joueur est en bonne forme, l'energie encore solide."
    if pct > 0.40:
        return "Le joueur est blesse, mais tient encore bon."
    if pct > 0.15:
        return "Le joueur est serieusement affaibli, chaque blessure se fait sentir."
    return "Le joueur est en etat critique, a la limite de l'effondrement."


def build_resolution_context(classification: dict, resolution: dict, enemy: dict, player: dict) -> str:
    """Construit le texte decrivant le resultat mecanique d'un tour de combat, a injecter
    dans le message utilisateur pour que le LLM genere une narration coherente avec ce
    qui s'est reellement passe. Inclut la severite du coup et l'etat de sante des deux
    combattants pour que l'intensite et le ton de la narration soient calibres en consequence."""
    lines = [
        "",
        "[RESULTAT MECANIQUE — base ta narration sur ces faits, sans les citer textuellement]",
        f"Personnalite de {enemy['name']} : {enemy['personality']}",
        f"Action : {classification['action_category']} | Intensite effective : {resolution['effective_intensity']} | Ressource : {classification['resource_type']}",
        f"Jet : {classification['roll_outcome']}",
    ]

    if resolution["enemy_dmg"] > 0:
        if enemy["hp"] <= 0:
            lines.append(f"Degats infliges : {enemy['name']} est mort (PV reduits a 0).")
        else:
            lines.append(f"Degats infliges a {enemy['name']} : {_blow_severity(resolution['enemy_dmg'], enemy['max_hp'])}.")
            lines.append(_enemy_hp_label(enemy["hp"], enemy["max_hp"], enemy["name"]))
    else:
        lines.append(f"Degats infliges a {enemy['name']} : aucun.")
        if enemy["hp"] > 0:
            lines.append(_enemy_hp_label(enemy["hp"], enemy["max_hp"], enemy["name"]))

    if resolution["player_dmg"] > 0:
        lines.append(
            f"Degats subis par le joueur : {_blow_severity(resolution['player_dmg'], player['max_hp'])}."
        )
    else:
        lines.append("Degats subis par le joueur : aucun.")

    if player["hp"] > 0:
        lines.append(_player_hp_label(player["hp"], player["max_hp"]))

    if resolution.get("resource_note"):
        lines.append(f"Note : {resolution['resource_note']}")

    if resolution.get("finisher_hint"):
        lines.append(f"Mise a mort executee : {resolution['finisher_hint']}")

    trigger = resolution["next_scene_trigger"]
    if trigger == "victory":
        lines.append(f"Issue : VICTOIRE — {enemy['name']} est definitivement vaincu.")
    elif trigger == "defeat":
        lines.append("Issue : DEFAITE — le joueur est vaincu, a terre.")
    elif trigger == "flee":
        lines.append("Issue : FUITE — le joueur a reussi a prendre la fuite.")
    else:
        lines.append("Issue : combat en cours, les deux camps sont encore debout.")

    return "\n".join(lines)


def _inject_resolution_context(messages: list, classification: dict, resolution: dict, enemy: dict, player: dict) -> list:
    """Renvoie une copie de messages avec le contexte mecanique ajoute au dernier message
    utilisateur, sans modifier la liste originale (qui sera utilisee pour l'historique de
    conversation sans le contexte mecanique)."""
    context = build_resolution_context(classification, resolution, enemy, player)
    last = messages[-1]
    return messages[:-1] + [{"role": last["role"], "content": last["content"] + context}]


# ─── Schemas et constantes — scenes narratives hors combat ──────────────────

NARRATIVE_SCHEMA = {
    "type": "object",
    "properties": {
        "narrative": {
            "type": "string",
            "description": (
                "Texte immersif en francais (2 a 4 phrases) decrivant le resultat de la "
                "tentative du joueur face a la situation decrite."
            ),
        },
        "roll_outcome": {
            "type": "string",
            "enum": ["REUSSITE", "PARTIEL", "ECHEC"],
            "description": (
                "Resultat du jet de de virtuel pour cette tentative, selon la plausibilite "
                "et la pertinence de l'action du joueur face a la situation."
            ),
        },
    },
    "required": ["narrative", "roll_outcome"],
}

NARRATIVE_TOOL_NAME = "resolve_narrative_action"
NARRATIVE_TOOL_DESCRIPTION = "Retourne le resultat narratif d'une tentative du joueur hors combat."

_NARRATIVE_RULE2_CHANCE = """2. Simule un jet de de virtuel pour determiner "roll_outcome" (REUSSITE, PARTIEL, ECHEC)
   selon la plausibilite, la creativite et la pertinence de l'action du joueur face a la
   situation decrite dans le message utilisateur. Meme une action pertinente et bien
   executee peut echouer a cause du hasard (une roche qui bouge, un pied qui glisse) :
   garde une vraie part d'alea, comme un vrai Maitre du Jeu de jeu de role sur table."""

_NARRATIVE_RULE2_JUGEMENT = """2. NE SIMULE AUCUN jet de de. "roll_outcome" est un jugement deterministe : la technique
   decrite par le joueur est-elle valide et suffisante pour resoudre cet obstacle precis ?
   - "REUSSITE" si la methode proposee est correcte et suffisante, meme si elle est
     inattendue ou ne correspond a aucune solution "prevue a l'avance" : recompense la
     creativite pertinente.
   - "PARTIEL" si l'idee va dans la bonne direction mais reste incomplete ou mal executee.
   - "ECHEC" si la methode ne peut logiquement pas fonctionner face a cet obstacle."""

_NARRATIVE_TAIL = """

3. Ne calcule JAMAIS de PV, d'endurance ou de magie toi-meme, et ne les mentionne jamais
   comme des chiffres precis : le code applique seul les consequences (recompense ou
   penalite) a partir de roll_outcome.

4. "narrative" doit etre un texte immersif en francais, 2 a 4 phrases, decrivant les
   consequences de la tentative du joueur."""

_JSON_MODE_RULE1 = """1. Tu dois TOUJOURS repondre EXCLUSIVEMENT avec un objet JSON brut et valide, rien
   d'autre : pas de phrase d'introduction, pas de conclusion, pas de balisage markdown
   (jamais de ```json ni de ``` autour du JSON). Ta reponse commence directement par {
   et finit directement par }.

"""

_NARRATIVE_FEWSHOT = """

FORMAT DE SORTIE ATTENDU (exactement ces cles, rien d'autre) :
{"narrative": "...", "roll_outcome": "..."}

EXEMPLES (few-shot) :

Action du joueur : "Je cherche un mecanisme cache pres de la serrure et j'appuie dessus."
Reponse attendue : {"narrative": "Vos doigts trouvent une fissure suspecte pres de la serrure ; en appuyant dessus, un declic se fait entendre et la porte s'entrouvre.", "roll_outcome": "REUSSITE"}

Action du joueur : "Je fonce dans la porte de toutes mes forces."
Reponse attendue : {"narrative": "La porte encaisse le choc sans ceder, mais vous sentez qu'elle a legerement bouge.", "roll_outcome": "PARTIEL"}
"""

NARRATIVE_SYSTEM_PROMPT_CHANCE = (
    """Tu es le Maitre du Jeu (Game Master) d'un jeu de role textuel, dans
une scene HORS combat ou le hasard joue un role (danger physique, situation instable).

REGLES STRICTES (a respecter sans exception) :

1. Tu dois TOUJOURS repondre en appelant l'outil "resolve_narrative_action". Tu ne dois
   jamais produire de texte libre en dehors de cet appel d'outil.

"""
    + _NARRATIVE_RULE2_CHANCE
    + _NARRATIVE_TAIL
    + "\n"
)

NARRATIVE_SYSTEM_PROMPT_CHANCE_JSON_MODE = (
    """Tu es le Maitre du Jeu (Game Master) d'un jeu de role textuel, dans
une scene HORS combat ou le hasard joue un role (danger physique, situation instable).

REGLES STRICTES (a respecter sans exception) :

"""
    + _JSON_MODE_RULE1
    + _NARRATIVE_RULE2_CHANCE
    + _NARRATIVE_TAIL
    + _NARRATIVE_FEWSHOT
)

NARRATIVE_SYSTEM_PROMPT_JUGEMENT = (
    """Tu es le Maitre du Jeu (Game Master) d'un jeu de role textuel, dans
une scene HORS combat de type enigme/mecanisme (porte scellee, serrure, piege, dispositif
ancien) ou seule la pertinence de la methode employee compte.

REGLES STRICTES (a respecter sans exception) :

1. Tu dois TOUJOURS repondre en appelant l'outil "resolve_narrative_action". Tu ne dois
   jamais produire de texte libre en dehors de cet appel d'outil.

"""
    + _NARRATIVE_RULE2_JUGEMENT
    + _NARRATIVE_TAIL
    + "\n"
)

NARRATIVE_SYSTEM_PROMPT_JUGEMENT_JSON_MODE = (
    """Tu es le Maitre du Jeu (Game Master) d'un jeu de role textuel, dans
une scene HORS combat de type enigme/mecanisme (porte scellee, serrure, piege, dispositif
ancien) ou seule la pertinence de la methode employee compte.

REGLES STRICTES (a respecter sans exception) :

"""
    + _JSON_MODE_RULE1
    + _NARRATIVE_RULE2_JUGEMENT
    + _NARRATIVE_TAIL
    + _NARRATIVE_FEWSHOT
)


# ─── Schemas et constantes — scenes enigme (matching deterministe) ──────────

PUZZLE_NO_MATCH = "AUCUN"


def build_puzzle_classification_schema(trigger_ids: list) -> dict:
    """Schema construit dynamiquement par scene : l'enum ne contient que les ids des
    declencheurs de la scene + AUCUN — le LLM ne peut structurellement rien repondre
    d'autre qu'un declencheur existant ou l'absence de correspondance."""
    return {
        "type": "object",
        "properties": {
            "matched_trigger": {
                "type": "string",
                "enum": list(trigger_ids) + [PUZZLE_NO_MATCH],
                "description": (
                    "L'id du declencheur dont la description correspond semantiquement "
                    "a l'action du joueur, ou AUCUN si aucune ne correspond."
                ),
            }
        },
        "required": ["matched_trigger"],
    }


PUZZLE_CLASSIFICATION_TOOL_NAME = "match_puzzle_trigger"
PUZZLE_CLASSIFICATION_TOOL_DESCRIPTION = (
    "Determine quel declencheur de la scene (liste [DECLENCHEURS] du message) correspond "
    "semantiquement a l'action du joueur, ou AUCUN. Aucune narration ici : elle est "
    "produite separement par generate_puzzle_narrative, apres resolution par le code."
)

# Regles de matching partagees entre tool-calling et JSON brut (Ollama).
_PUZZLE_CLASSIFICATION_RULES = """2. Le message utilisateur contient trois blocs : [SITUATION] (la scene), [DECLENCHEURS]
   (une liste "id : description de l'action canonique") et [ACTION DU JOUEUR].

3. Reponds l'id du declencheur dont la description correspond SEMANTIQUEMENT a l'action
   du joueur : peu importe la formulation exacte, les synonymes, le style ou le niveau de
   detail — seul compte le sens. "Je glisse la lame sous le loquet" correspond a "forcer
   le loquet avec un couteau".

4. L'action du joueur doit ACCOMPLIR CONCRETEMENT ce que decrit le declencheur, avec le
   moyen decrit. Une intention vague ("je cherche une solution"), une action seulement
   voisine, une action qui evoque le declencheur sans le faire, ou une action qui emploie
   un objet/moyen different de celui decrit = AUCUN.

5. Si l'action ne correspond a aucun declencheur, reponds AUCUN — meme si elle est
   astucieuse, creative ou credible. Tu ne juges JAMAIS la qualite d'une idee : les
   solutions appartiennent au code du jeu, pas a toi. Une bonne idee qui n'est pas un
   declencheur reste AUCUN.

6. Ne verifie pas si le joueur possede les objets necessaires : cette verification est
   faite par le code apres coup. Juge uniquement la correspondance de l'action."""

PUZZLE_CLASSIFICATION_SYSTEM_PROMPT = (
    """Tu es l'arbitre d'un jeu d'aventure textuel a enigmes deterministes. Ta seule tache :
determiner si l'action du joueur correspond a l'un des declencheurs de la scene.

REGLES STRICTES (a respecter sans exception) :

1. Tu dois TOUJOURS repondre en appelant l'outil "match_puzzle_trigger". Tu ne dois jamais
   produire de texte libre en dehors de cet appel d'outil.

"""
    + _PUZZLE_CLASSIFICATION_RULES
    + "\n"
)

PUZZLE_CLASSIFICATION_SYSTEM_PROMPT_JSON_MODE = (
    """Tu es l'arbitre d'un jeu d'aventure textuel a enigmes deterministes. Ta seule tache :
determiner si l'action du joueur correspond a l'un des declencheurs de la scene.

REGLES STRICTES (a respecter sans exception) :

"""
    + _JSON_MODE_RULE1
    + _PUZZLE_CLASSIFICATION_RULES
    + """

FORMAT DE SORTIE ATTENDU (exactement cette cle, rien d'autre) :
{"matched_trigger": "<id d'un declencheur de la liste, ou AUCUN>"}

EXEMPLES (few-shot) :

[DECLENCHEURS]
- ouvrir_avec_cle : introduire ou tourner une cle dans la serrure du coffre
- forcer : forcer ou briser le coffre par la violence
[ACTION DU JOUEUR] J'essaie la petite cle trouvee sur le gobelin dans la serrure.
Reponse attendue : {"matched_trigger": "ouvrir_avec_cle"}

[DECLENCHEURS]
- ouvrir_avec_cle : introduire ou tourner une cle dans la serrure du coffre
- forcer : forcer ou briser le coffre par la violence
[ACTION DU JOUEUR] Je recite une priere ancienne devant le coffre.
Reponse attendue : {"matched_trigger": "AUCUN"}
"""
)

PUZZLE_NARRATIVE_SCHEMA = {
    "type": "object",
    "properties": {
        "narrative": {
            "type": "string",
            "description": (
                "Texte immersif en francais (2 a 4 phrases) decrivant le resultat de la "
                "tentative du joueur, strictement coherent avec le [RESULTAT MECANIQUE] "
                "indique dans le message. En cas d'echec, ne revele jamais la solution."
            ),
        }
    },
    "required": ["narrative"],
}

PUZZLE_NARRATIVE_TOOL_NAME = "generate_puzzle_narrative"
PUZZLE_NARRATIVE_TOOL_DESCRIPTION = (
    "Genere la narration immersive d'une tentative face a une enigme, apres resolution "
    "deterministe par le code. Strictement coherente avec le [RESULTAT MECANIQUE]."
)

# Regles de narration d'enigme partagees entre tool-calling et JSON brut (Ollama).
_PUZZLE_NARRATIVE_RULES = """2. Le message utilisateur contient [SITUATION], [ACTION DU JOUEUR] et un bloc
   [RESULTAT MECANIQUE] decrivant ce qui s'est reellement passe. Ta narration DOIT etre
   strictement coherente avec ces faits : une tentative qui echoue echoue, une tentative
   qui reussit reussit, rien d'autre.

3. En cas d'ECHEC, ne revele JAMAIS la solution de l'enigme, ni aucun indice sur ce
   qu'il faudrait faire, posseder ou chercher (sauf si le [RESULTAT MECANIQUE] te donne
   explicitement un element a decrire). Sans autre consigne, decris seulement la
   tentative qui ne mene a rien, sans commentaire moqueur ni encouragement appuye.
   Si le [RESULTAT MECANIQUE] decrit le personnage qui a pose l'epreuve, incarne-le :
   il repond a la tentative PRECISE du joueur, dans sa voix et son caractere — jamais
   une replique generique qui pourrait s'appliquer a n'importe quelle tentative.

4. Si le [RESULTAT MECANIQUE] indique qu'un objet est obtenu, mentionne clairement sa
   decouverte dans la narration.

5. Ne mentionne JAMAIS de chiffres de PV, d'endurance ou de magie, et ne cite pas les
   libelles techniques (ECHEC, declencheur, inventaire...) — traduis tout en prose
   immersive.

6. "narrative" doit etre un texte en francais, 2 a 4 phrases, a la deuxieme personne
   ("vous")."""

PUZZLE_NARRATIVE_SYSTEM_PROMPT = (
    """Tu es le Maitre du Jeu (Game Master) d'un jeu d'aventure textuel, dans une scene
d'enigme dont la resolution est calculee par le code du jeu.

REGLES STRICTES (a respecter sans exception) :

1. Tu dois TOUJOURS repondre en appelant l'outil "generate_puzzle_narrative". Tu ne dois
   jamais produire de texte libre en dehors de cet appel d'outil.

"""
    + _PUZZLE_NARRATIVE_RULES
    + "\n"
)

PUZZLE_NARRATIVE_SYSTEM_PROMPT_JSON_MODE = (
    """Tu es le Maitre du Jeu (Game Master) d'un jeu d'aventure textuel, dans une scene
d'enigme dont la resolution est calculee par le code du jeu.

REGLES STRICTES (a respecter sans exception) :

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
        messages : liste de {"role": "user"|"assistant", "content": str}.
        finisher : mise a mort du bestiaire de l'ennemi ({id, description, ...}) ou
        None — si presente, sa description est injectee dans une copie du dernier
        message (jamais dans l'historique, anti-fuite) et le schema gagne le champ
        "matched_finisher" (enum : id + AUCUN).
        Retourne : {action_category, roll_outcome, intensity, resource_type
        [, matched_finisher]}."""
        raise NotImplementedError

    @abstractmethod
    def get_action_narrative(self, messages: list, classification: dict, resolution: dict, enemy: dict, player: dict) -> dict:
        """Genere la narration d'un tour de combat apres resolution mecanique.
        messages : historique incluant le dernier tour utilisateur.
        player : etat du joueur apres resolution (PV post-degats).
        Retourne : {narrative}."""
        raise NotImplementedError

    @abstractmethod
    def get_narrative_response(self, messages: list, resolution: str = "chance") -> dict:
        """Resolution d'une scene narrative hors combat.
        messages : liste de {"role": "user"|"assistant", "content": str}.
        resolution="chance" (aleatoire) ou "jugement" (deterministe).
        Retourne : {narrative, roll_outcome}."""
        raise NotImplementedError

    @abstractmethod
    def get_puzzle_classification(self, messages: list, trigger_ids: list) -> dict:
        """Matching semantique d'une scene enigme : quel declencheur (parmi trigger_ids)
        l'action du joueur accomplit-elle ? Seul cet appel voit les declencheurs.
        Retourne : {matched_trigger} (un id de trigger_ids, ou AUCUN)."""
        raise NotImplementedError

    @abstractmethod
    def get_puzzle_narrative(self, messages: list) -> dict:
        """Narration d'une tentative d'enigme, informee du [RESULTAT MECANIQUE] deja
        present dans le message — sans jamais voir les declencheurs (anti-fuite).
        Retourne : {narrative}."""
        raise NotImplementedError

    def ping(self) -> None:
        """Appel minimal (1 token) pour verifier qu'il reste du credit chez ce
        fournisseur : aucun des fournisseurs supportes n'expose de solde consultable
        par API, la seule interrogation fiable est une vraie requete minuscule.
        Leve l'exception du SDK si le quota est epuise (detectable via
        is_quota_error) ; ne retourne rien en cas de succes."""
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
        raise RuntimeError("Anthropic n'a retourne aucun appel d'outil.")

    def get_action_classification(self, messages: list, finisher: dict = None) -> dict:
        if finisher:
            messages = _inject_finisher_context(messages, finisher)
        return self._call_tool(
            messages, CLASSIFICATION_SYSTEM_PROMPT,
            CLASSIFICATION_TOOL_NAME, CLASSIFICATION_TOOL_DESCRIPTION,
            build_classification_schema(finisher),
        )

    def get_action_narrative(self, messages: list, classification: dict, resolution: dict, enemy: dict, player: dict) -> dict:
        return self._call_tool(
            _inject_resolution_context(messages, classification, resolution, enemy, player),
            COMBAT_NARRATIVE_SYSTEM_PROMPT,
            COMBAT_NARRATIVE_TOOL_NAME, COMBAT_NARRATIVE_TOOL_DESCRIPTION, COMBAT_NARRATIVE_SCHEMA,
        )

    def get_narrative_response(self, messages: list, resolution: str = "chance") -> dict:
        system_prompt = (
            NARRATIVE_SYSTEM_PROMPT_JUGEMENT if resolution == "jugement" else NARRATIVE_SYSTEM_PROMPT_CHANCE
        )
        return self._call_tool(messages, system_prompt, NARRATIVE_TOOL_NAME, NARRATIVE_TOOL_DESCRIPTION, NARRATIVE_SCHEMA)

    def get_puzzle_classification(self, messages: list, trigger_ids: list) -> dict:
        return self._call_tool(
            messages, PUZZLE_CLASSIFICATION_SYSTEM_PROMPT,
            PUZZLE_CLASSIFICATION_TOOL_NAME, PUZZLE_CLASSIFICATION_TOOL_DESCRIPTION,
            build_puzzle_classification_schema(trigger_ids),
        )

    def get_puzzle_narrative(self, messages: list) -> dict:
        return self._call_tool(
            messages, PUZZLE_NARRATIVE_SYSTEM_PROMPT,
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
        tool = {
            "type": "function",
            "function": {"name": tool_name, "description": tool_description, "parameters": schema},
        }
        full_messages = [{"role": "system", "content": system_prompt}] + messages
        response = self.client.chat.completions.create(
            model=self.model,
            messages=full_messages,
            tools=[tool],
            tool_choice={"type": "function", "function": {"name": tool_name}},
        )
        tool_calls = response.choices[0].message.tool_calls
        if not tool_calls:
            raise RuntimeError("OpenAI n'a retourne aucun appel d'outil.")
        return json.loads(tool_calls[0].function.arguments)

    def get_action_classification(self, messages: list, finisher: dict = None) -> dict:
        if finisher:
            messages = _inject_finisher_context(messages, finisher)
        return self._call_tool(
            messages, CLASSIFICATION_SYSTEM_PROMPT,
            CLASSIFICATION_TOOL_NAME, CLASSIFICATION_TOOL_DESCRIPTION,
            build_classification_schema(finisher),
        )

    def get_action_narrative(self, messages: list, classification: dict, resolution: dict, enemy: dict, player: dict) -> dict:
        return self._call_tool(
            _inject_resolution_context(messages, classification, resolution, enemy, player),
            COMBAT_NARRATIVE_SYSTEM_PROMPT,
            COMBAT_NARRATIVE_TOOL_NAME, COMBAT_NARRATIVE_TOOL_DESCRIPTION, COMBAT_NARRATIVE_SCHEMA,
        )

    def get_narrative_response(self, messages: list, resolution: str = "chance") -> dict:
        system_prompt = (
            NARRATIVE_SYSTEM_PROMPT_JUGEMENT if resolution == "jugement" else NARRATIVE_SYSTEM_PROMPT_CHANCE
        )
        return self._call_tool(messages, system_prompt, NARRATIVE_TOOL_NAME, NARRATIVE_TOOL_DESCRIPTION, NARRATIVE_SCHEMA)

    def get_puzzle_classification(self, messages: list, trigger_ids: list) -> dict:
        return self._call_tool(
            messages, PUZZLE_CLASSIFICATION_SYSTEM_PROMPT,
            PUZZLE_CLASSIFICATION_TOOL_NAME, PUZZLE_CLASSIFICATION_TOOL_DESCRIPTION,
            build_puzzle_classification_schema(trigger_ids),
        )

    def get_puzzle_narrative(self, messages: list) -> dict:
        return self._call_tool(
            messages, PUZZLE_NARRATIVE_SYSTEM_PROMPT,
            PUZZLE_NARRATIVE_TOOL_NAME, PUZZLE_NARRATIVE_TOOL_DESCRIPTION, PUZZLE_NARRATIVE_SCHEMA,
        )

    def ping(self) -> None:
        # Herite tel quel par GroqProvider et OllamaProvider (meme client OpenAI).
        self.client.chat.completions.create(
            model=self.model, max_tokens=1, messages=[{"role": "user", "content": "ping"}]
        )


class GroqProvider(OpenAIProvider):
    """GroqCloud : API compatible OpenAI, inference tres rapide (materiel LPU), tier
    gratuit historiquement bien plus genereux que les quotas Gemini rencontres sur ce
    projet. Reutilise integralement le chemin tool-calling herite d'OpenAIProvider."""

    def __init__(self, model: str = None):
        from openai import OpenAI

        api_key = os.getenv("GROQ_API_KEY")
        if not api_key:
            raise RuntimeError(
                "GROQ_API_KEY manquante dans .env. Cree une cle gratuite sur "
                "https://console.groq.com/keys puis renseigne-la."
            )
        self.client = OpenAI(base_url="https://api.groq.com/openai/v1", api_key=api_key)
        self.model = model or os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")


def _strip_json_fencing(text: str) -> str:
    """Retire un eventuel balisage markdown (```json ... ``` ou ``` ... ```) autour du
    JSON — malgre la consigne de ne renvoyer que du JSON brut, certains petits modeles
    locaux l'entourent quand meme d'un bloc de code."""
    text = text.strip()
    match = re.match(r"^```(?:json)?\s*\n?(.*?)\n?```$", text, re.DOTALL)
    return match.group(1).strip() if match else text


class OllamaProvider(OpenAIProvider):
    """Modele local via Ollama. Utilise response_format=json_object au lieu du
    tool-calling force (peu fiable sur les petits modeles locaux)."""

    def __init__(self, model: str = None):
        from openai import OpenAI

        base_url = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434/v1")
        self.client = OpenAI(base_url=base_url, api_key="ollama")
        self.model = model or os.getenv("OLLAMA_MODEL", "qwen2.5:3b")

    def _call_json_mode(self, messages: list, system_prompt: str) -> dict:
        full_messages = [{"role": "system", "content": system_prompt}] + messages
        response = self.client.chat.completions.create(
            model=self.model,
            messages=full_messages,
            response_format={"type": "json_object"},
        )
        content = response.choices[0].message.content
        if not content:
            raise RuntimeError("Ollama n'a retourne aucun contenu.")
        return json.loads(_strip_json_fencing(content))

    def get_action_classification(self, messages: list, finisher: dict = None) -> dict:
        if finisher:
            messages = _inject_finisher_context(messages, finisher)
        result = self._call_json_mode(messages, CLASSIFICATION_SYSTEM_PROMPT_JSON_MODE)
        # Pas de schema force en mode JSON : un petit modele local peut halluciner un
        # id inexistant ou omettre la cle — rabattu sur AUCUN (jamais de mise a mort
        # par accident).
        if finisher and result.get("matched_finisher") != finisher["id"]:
            result["matched_finisher"] = FINISHER_NO_MATCH
        return result

    def get_action_narrative(self, messages: list, classification: dict, resolution: dict, enemy: dict, player: dict) -> dict:
        return self._call_json_mode(
            _inject_resolution_context(messages, classification, resolution, enemy, player),
            COMBAT_NARRATIVE_SYSTEM_PROMPT_JSON_MODE,
        )

    def get_narrative_response(self, messages: list, resolution: str = "chance") -> dict:
        system_prompt = (
            NARRATIVE_SYSTEM_PROMPT_JUGEMENT_JSON_MODE
            if resolution == "jugement"
            else NARRATIVE_SYSTEM_PROMPT_CHANCE_JSON_MODE
        )
        return self._call_json_mode(messages, system_prompt)

    def get_puzzle_classification(self, messages: list, trigger_ids: list) -> dict:
        # Pas de schema force en mode JSON : un petit modele local peut halluciner un id
        # inexistant — rabattu sur AUCUN (resolve_puzzle le traiterait de toute facon
        # comme un no_match, mais autant garder un contrat de sortie propre).
        result = self._call_json_mode(messages, PUZZLE_CLASSIFICATION_SYSTEM_PROMPT_JSON_MODE)
        if result.get("matched_trigger") not in list(trigger_ids) + [PUZZLE_NO_MATCH]:
            return {"matched_trigger": PUZZLE_NO_MATCH}
        return result

    def get_puzzle_narrative(self, messages: list) -> dict:
        return self._call_json_mode(messages, PUZZLE_NARRATIVE_SYSTEM_PROMPT_JSON_MODE)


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
        raise RuntimeError("Gemini n'a retourne aucun appel de fonction.")

    def get_action_classification(self, messages: list, finisher: dict = None) -> dict:
        if finisher:
            messages = _inject_finisher_context(messages, finisher)
        return self._call_tool(
            messages, CLASSIFICATION_SYSTEM_PROMPT,
            CLASSIFICATION_TOOL_NAME, CLASSIFICATION_TOOL_DESCRIPTION,
            build_classification_schema(finisher),
        )

    def get_action_narrative(self, messages: list, classification: dict, resolution: dict, enemy: dict, player: dict) -> dict:
        return self._call_tool(
            _inject_resolution_context(messages, classification, resolution, enemy, player),
            COMBAT_NARRATIVE_SYSTEM_PROMPT,
            COMBAT_NARRATIVE_TOOL_NAME, COMBAT_NARRATIVE_TOOL_DESCRIPTION, COMBAT_NARRATIVE_SCHEMA,
        )

    def get_narrative_response(self, messages: list, resolution: str = "chance") -> dict:
        system_prompt = (
            NARRATIVE_SYSTEM_PROMPT_JUGEMENT if resolution == "jugement" else NARRATIVE_SYSTEM_PROMPT_CHANCE
        )
        return self._call_tool(messages, system_prompt, NARRATIVE_TOOL_NAME, NARRATIVE_TOOL_DESCRIPTION, NARRATIVE_SCHEMA)

    def get_puzzle_classification(self, messages: list, trigger_ids: list) -> dict:
        return self._call_tool(
            messages, PUZZLE_CLASSIFICATION_SYSTEM_PROMPT,
            PUZZLE_CLASSIFICATION_TOOL_NAME, PUZZLE_CLASSIFICATION_TOOL_DESCRIPTION,
            build_puzzle_classification_schema(trigger_ids),
        )

    def get_puzzle_narrative(self, messages: list) -> dict:
        return self._call_tool(
            messages, PUZZLE_NARRATIVE_SYSTEM_PROMPT,
            PUZZLE_NARRATIVE_TOOL_NAME, PUZZLE_NARRATIVE_TOOL_DESCRIPTION, PUZZLE_NARRATIVE_SCHEMA,
        )

    def ping(self) -> None:
        from google.genai import types

        self.client.models.generate_content(
            model=self.model,
            contents="ping",
            config=types.GenerateContentConfig(max_output_tokens=1),
        )


# ─── Detection d'erreurs de quota ─────────────────────────────────────────────

def is_quota_error(exc: Exception) -> bool:
    """Detecte une erreur de quota/credit/limite de requetes, quel que soit le
    fournisseur — chacun a son propre format d'erreur (Anthropic, OpenAI, Gemini),
    mais tous mentionnent ces mots-cles dans le message ou le code de statut. Les
    credits epuises (et pas seulement les limites de debit) sont couverts :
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
    """Delai avant de retenter un fournisseur en quota epuise, extrait au mieux de
    l'erreur elle-meme : en-tete Retry-After (standard), "try again in 2m59.5s"
    (Groq), "retryDelay": "36s" (Gemini). A defaut, LLM_QUOTA_COOLDOWN (secondes,
    120 par defaut) — mieux vaut sous-estimer : un fournisseur retente trop tot
    coute un appel rate, un delai surestime prive le jeu d'un fournisseur revenu."""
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
    """Plus aucun fournisseur LLM n'a de credit : tous ceux de la chaine ont leur
    quota epuise. Le message (destine au joueur) liste chaque fournisseur et son
    delai de reprise estime ; `statuses` porte le detail structure."""

    def __init__(self, statuses: list):
        self.statuses = statuses
        details = " ; ".join(f"{s['provider']} : {s['detail']}" for s in statuses)
        super().__init__(
            f"Aucun fournisseur LLM n'a de credit restant — {details}. Attends le "
            "delai indique, ou ajoute un fournisseur dans LLM_FALLBACK_PROVIDERS (.env)."
        )


# ─── FallbackProvider ─────────────────────────────────────────────────────────

class FallbackProvider(LLMProvider):
    """Enchaine plusieurs providers dans l'ordre de preference : si l'un echoue avec
    une erreur de quota/credit epuise, bascule automatiquement sur le suivant et
    memorise le delai de reprise — le fournisseur epuise n'est plus appele avant
    l'expiration du delai (pas d'appel perdu a chaque tour), puis redevient
    prioritaire des qu'il est disponible (retour automatique au fournisseur
    principal). Quand TOUS sont marques epuises, le plus proche de la reprise est
    quand meme tente (sonde optimiste : le credit a pu revenir plus tot qu'annonce) ;
    si lui aussi echoue par quota, AllProvidersExhaustedError est levee avec l'etat
    de chaque fournisseur. Toute AUTRE erreur (bug reel, cle invalide, etc.) remonte
    immediatement sans repli. Les bascules sont annoncees sur stdout (console) et
    accumulees pour l'interface web via pop_notices()."""

    def __init__(self, providers: list):
        if not providers:
            raise ValueError("FallbackProvider necessite au moins un provider.")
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
        """Annonces (bascules, quotas epuises) accumulees depuis le dernier appel —
        videes a la lecture. L'interface web les restitue dans le journal."""
        notices, self.notices = self.notices, []
        return notices

    def status(self) -> list:
        """Etat connu de chaque fournisseur, sans depenser de credit : base sur les
        erreurs de quota deja rencontrees (aucun fournisseur supporte n'expose de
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
                    else f"quota/credit epuise, reessai possible dans ~{int(remaining) + 1} s"
                ),
            })
        return statuses

    def probe(self) -> list:
        """Interroge activement chaque fournisseur : un appel minimal (1 token, voir
        LLMProvider.ping) est le seul moyen fiable de savoir s'il reste du credit.
        Coute une requete minuscule par fournisseur ; met a jour l'etat de la chaine."""
        statuses = []
        for index, provider in enumerate(self.providers):
            label = self._label(provider)
            try:
                provider.ping()
            except NotImplementedError:
                statuses.append({"provider": label, "available": None, "detail": "sonde non supportee"})
                continue
            except Exception as exc:
                if is_quota_error(exc):
                    self.exhausted_until[index] = time.time() + _retry_delay_seconds(exc)
                    statuses.append({"provider": label, "available": False, "detail": "quota/credit epuise"})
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
            # Tous marques epuises : sonde optimiste sur le plus proche de la reprise
            # (les delais sont des estimations, le credit a pu revenir plus tot).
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
                self._notify(f"{self._label(provider)} : quota/credit epuise (reessai dans ~{int(delay)} s).")
                continue
            if index != self.active_index:
                self._notify(f"Le Maitre du Jeu utilise desormais {self._label(provider)}.")
                self.active_index = index
            self.exhausted_until[index] = 0.0
            return result
        raise AllProvidersExhaustedError(self.status())

    def get_action_classification(self, messages: list, finisher: dict = None) -> dict:
        return self._try_in_order(lambda p: p.get_action_classification(messages, finisher=finisher))

    def get_action_narrative(self, messages: list, classification: dict, resolution: dict, enemy: dict, player: dict) -> dict:
        return self._try_in_order(lambda p: p.get_action_narrative(messages, classification, resolution, enemy, player))

    def get_narrative_response(self, messages: list, resolution: str = "chance") -> dict:
        return self._try_in_order(lambda p: p.get_narrative_response(messages, resolution=resolution))

    def get_puzzle_classification(self, messages: list, trigger_ids: list) -> dict:
        return self._try_in_order(lambda p: p.get_puzzle_classification(messages, trigger_ids))

    def get_puzzle_narrative(self, messages: list) -> dict:
        return self._try_in_order(lambda p: p.get_puzzle_narrative(messages))


# ─── Factory ──────────────────────────────────────────────────────────────────

_PROVIDER_CLASSES = {
    "anthropic": AnthropicProvider,
    "openai": OpenAIProvider,
    "gemini": GeminiProvider,
    "ollama": OllamaProvider,
    "groq": GroqProvider,
}


def _build_provider(name: str) -> LLMProvider:
    if name not in _PROVIDER_CLASSES:
        raise ValueError(
            f"Provider LLM inconnu: '{name}'. Utilise {', '.join(sorted(_PROVIDER_CLASSES))}."
        )
    provider = _PROVIDER_CLASSES[name]()
    provider.provider_name = name
    return provider


def get_provider(name: str = None) -> LLMProvider:
    """Instancie la chaine de fournisseurs : LLM_PROVIDER (ou l'argument "name") en
    principal, puis LLM_FALLBACK_PROVIDERS (liste ordonnee separee par des virgules ;
    l'ancienne LLM_FALLBACK_PROVIDER a valeur unique reste acceptee) comme replis en
    cas de quota/credit epuise. Le tout est toujours enveloppe dans un
    FallbackProvider — meme seul, il apporte l'erreur claire "aucun credit restant"
    et le statut interrogeable (status()/probe()). Un repli qui ne peut pas
    s'instancier (cle API manquante, paquet absent) est ignore avec un avertissement
    plutot que d'empecher le jeu de demarrer."""
    primary_name = (name or os.getenv("LLM_PROVIDER", "anthropic")).lower()
    chain_names = [primary_name]
    raw = os.getenv("LLM_FALLBACK_PROVIDERS") or os.getenv("LLM_FALLBACK_PROVIDER") or ""
    for fallback_name in raw.split(","):
        fallback_name = fallback_name.strip().lower()
        if fallback_name and fallback_name not in chain_names:
            chain_names.append(fallback_name)

    providers = [_build_provider(primary_name)]
    for fallback_name in chain_names[1:]:
        try:
            providers.append(_build_provider(fallback_name))
        except Exception as exc:
            print(f"[FallbackProvider] repli '{fallback_name}' ignore (instanciation impossible : {exc})")
    return FallbackProvider(providers)
