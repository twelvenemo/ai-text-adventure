"""
Couche d'abstraction LLM pour le Maitre du Jeu.

Chaque provider expose deux methodes, chacune garantissant un JSON strictement
structure via tool use / function calling (le LLM ne peut jamais repondre en texte
libre, il doit appeler l'outil) :

- get_game_response(messages)      -> resolution d'un tour de combat
- get_narrative_response(messages) -> resolution d'une scene narrative hors combat
"""

import json
import os
import re
from abc import ABC, abstractmethod

GAME_STATE_SCHEMA = {
    "type": "object",
    "properties": {
        "narrative": {
            "type": "string",
            "description": "Texte narratif en francais (2 a 4 phrases) decrivant les consequences de l'action.",
        },
        "action_category": {
            "type": "string",
            "enum": ["ATTACK", "DEFEND", "FLEE", "USE_ITEM", "USE_POTION", "TALK", "INVALID_ACTION"],
            "description": "Categorie strictement classifiee de l'action du joueur.",
        },
        "roll_outcome": {
            "type": "string",
            "enum": ["REUSSITE", "PARTIEL", "ECHEC"],
            "description": (
                "Resultat du jet de de virtuel. REUSSITE: succes total, le joueur ne subit "
                "aucun contrecoup. PARTIEL: succes mitige, le joueur et l'adversaire sont "
                "tous deux touches. ECHEC: l'action echoue, l'adversaire prend l'initiative "
                "et le joueur ne lui inflige aucun degat."
            ),
        },
        "intensity": {
            "type": "string",
            "enum": ["FAIBLE", "MOYEN", "FORT"],
            "description": (
                "Evaluation qualitative de l'efficacite ET de l'engagement physique/magique "
                "de l'action decrite par le joueur (arme utilisee, exploitation d'une "
                "faiblesse, creativite, ampleur de l'effort). Sert a moduler les degats ET "
                "le cout en endurance/magie calcules cote code, PAS a indiquer des PV."
            ),
        },
        "resource_type": {
            "type": "string",
            "enum": ["ENDURANCE", "MAGIE", "AUCUN"],
            "description": (
                "Pour toute action sauf USE_POTION : la ressource que l'action consomme, "
                "deduite de sa description (effort physique = ENDURANCE, sort/incantation = "
                "MAGIE, dialogue ou action negligeable = AUCUN). Pour USE_POTION "
                "specifiquement : la jauge que la potion restaure (ENDURANCE ou MAGIE, "
                "jamais AUCUN)."
            ),
        },
    },
    "required": [
        "narrative",
        "action_category",
        "roll_outcome",
        "intensity",
        "resource_type",
    ],
}

TOOL_NAME = "update_game_state"
TOOL_DESCRIPTION = "Retourne l'etat du jeu mis a jour apres analyse de l'action du joueur."

# Regles de classification partagees entre le mode tool-calling (Anthropic/OpenAI/
# Gemini, schema impose par l'API) et le mode JSON brut (Ollama, schema uniquement
# communique par le prompt) — ne definir ces regles metier qu'une seule fois evite
# qu'elles divergent entre les deux modes au fil des futures modifications.
_COMBAT_RULES_CORE = """2. Classe l'action du joueur dans EXACTEMENT une des categories suivantes :
   ATTACK, DEFEND, FLEE, USE_ITEM, USE_POTION, TALK, INVALID_ACTION.
   USE_POTION sert specifiquement a boire/utiliser une potion pour restaurer de
   l'endurance ou de la magie (jamais pour infliger des degats).

3. N'utilise INVALID_ACTION QU'EN DERNIER RECOURS : uniquement si l'action est
   veritablement hors-contexte, absurde ou physiquement impossible dans la scene actuelle
   (par exemple "je vais acheter du jambon" pendant un combat). Dans ce cas, roll_outcome
   doit etre "ECHEC".
   Toute action qui a un lien plausible avec la situation — meme maladroite, peu efficace,
   inhabituelle ou peu detaillee (jeter un objet, hesiter, observer l'adversaire, reculer,
   improviser avec le decor, une attaque vaguement decrite) — DOIT etre classee dans une
   categorie reelle (ATTACK, DEFEND, FLEE, USE_ITEM, USE_POTION ou TALK), quitte a lui
   donner une intensite FAIBLE et/ou un roll_outcome ECHEC si elle est peu pertinente.
   En cas de doute entre INVALID_ACTION et une autre categorie, choisis TOUJOURS l'autre
   categorie.

4. Simule un jet de de virtuel pour determiner "roll_outcome" parmi REUSSITE, PARTIEL,
   ECHEC. Base-toi sur la plausibilite et la difficulte de l'action decrite, mais garde
   une part d'alea, comme un vrai Maitre du Jeu de jeu de role sur table.

5. Evalue "intensity" (FAIBLE, MOYEN, FORT) selon l'efficacite ET l'ampleur de l'effort de
   l'action decrite par le joueur : une action generique et basique est FAIBLE, une action
   correcte et plausible est MOYEN, une action creative et engagee qui exploite
   intelligemment la scene ou un objet/une arme de facon pertinente est FORT. Plus
   l'intensite est elevee, plus l'action frappera fort ET plus elle coutera cher en
   endurance ou en magie.

6. Evalue "resource_type" (ENDURANCE, MAGIE, AUCUN) : quelle jauge l'action sollicite,
   d'apres sa description (effort physique/arme = ENDURANCE, sort/incantation = MAGIE,
   dialogue ou geste anodin = AUCUN). Pour USE_POTION, indique plutot quelle jauge la
   potion restaure (jamais AUCUN dans ce cas).

7. Ne calcule JAMAIS de PV, d'endurance ou de magie toi-meme, et ne les mentionne jamais
   comme des chiffres precis dans la narration : le code applique seul les degats et gere
   les jauges a partir de action_category, roll_outcome, intensity et resource_type.

8. "narrative" doit etre un texte immersif en francais, 2 a 4 phrases, decrivant les
   consequences de l'action du joueur, sans jamais mentionner de chiffres de PV, d'endurance
   ou de magie precis (le code s'en charge separement)."""

SYSTEM_PROMPT = (
    """Tu es le Maitre du Jeu (Game Master) d'un jeu de role textuel de combat.

REGLES STRICTES (a respecter sans exception) :

1. Tu dois TOUJOURS repondre en appelant l'outil "update_game_state". Tu ne dois jamais
   produire de texte libre en dehors de cet appel d'outil.

"""
    + _COMBAT_RULES_CORE
    + "\n"
)

# Variante pour les providers sans tool-calling fiable (Ollama/modeles locaux) :
# response_format=json_object force un JSON valide en sortie, mais ne garantit AUCUN
# schema precis (contrairement au tool-calling) — d'ou les exemples few-shot, seul
# levier pour que le modele produise exactement les cles attendues par le code.
SYSTEM_PROMPT_JSON_MODE = (
    """Tu es le Maitre du Jeu (Game Master) d'un jeu de role textuel de combat.

REGLES STRICTES (a respecter sans exception) :

1. Tu dois TOUJOURS repondre EXCLUSIVEMENT avec un objet JSON brut et valide, rien
   d'autre : pas de phrase d'introduction, pas de conclusion, pas de balisage markdown
   (jamais de ```json ni de ``` autour du JSON). Ta reponse commence directement par {
   et finit directement par }.

"""
    + _COMBAT_RULES_CORE
    + """

FORMAT DE SORTIE ATTENDU (exactement ces cles, rien d'autre) :
{"narrative": "...", "action_category": "...", "intensity": "...", "resource_type": "...", "roll_outcome": "..."}

EXEMPLES (few-shot) :

Action du joueur : "Je frappe le gobelin avec mon epee de toutes mes forces."
Reponse attendue : {"narrative": "Vous levez votre epee et l'abattez de toutes vos forces sur le gobelin, qui vacille sous le choc.", "action_category": "ATTACK", "intensity": "FORT", "resource_type": "ENDURANCE", "roll_outcome": "REUSSITE"}

Action du joueur : "Je leve mon bouclier pour parer le prochain coup."
Reponse attendue : {"narrative": "Vous levez votre bouclier, mais un instant d'hesitation laisse une ouverture partielle.", "action_category": "DEFEND", "intensity": "MOYEN", "resource_type": "ENDURANCE", "roll_outcome": "PARTIEL"}

Action du joueur : "Je vais acheter du pain a la boulangerie."
Reponse attendue : {"narrative": "Il n'y a pas de boulangerie ici : vous etes en plein combat, et cette idee ne mene a rien.", "action_category": "INVALID_ACTION", "intensity": "FAIBLE", "resource_type": "AUCUN", "roll_outcome": "ECHEC"}
"""
)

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

# Regles 2 (specifique au mode chance/jugement) et 3-4 (partagees) — meme principe de
# reutilisation que _COMBAT_RULES_CORE ci-dessus, decline en mode tool-calling ET JSON brut.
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

# Mode "chance" : meme une bonne idee garde une part d'alea (danger physique, instabilite,
# situation qui echappe partiellement au controle du joueur).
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

# Mode "jugement" : pas de hasard, resolution deterministe. Sert aux enigmes/mecanismes
# (porte, serrure, piege) ou seule la pertinence de la technique employee compte.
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


class LLMProvider(ABC):
    @abstractmethod
    def get_game_response(self, messages: list) -> dict:
        """messages: liste de {"role": "user"|"assistant", "content": str}. Resolution d'un tour de combat."""
        raise NotImplementedError

    @abstractmethod
    def get_narrative_response(self, messages: list, resolution: str = "chance") -> dict:
        """messages: liste de {"role": "user"|"assistant", "content": str}. Resolution d'une scene
        narrative. resolution="chance" (jet de de, alea meme avec une bonne idee) ou
        "jugement" (deterministe : la technique employee est-elle valide ?)."""
        raise NotImplementedError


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

    def get_game_response(self, messages: list) -> dict:
        return self._call_tool(messages, SYSTEM_PROMPT, TOOL_NAME, TOOL_DESCRIPTION, GAME_STATE_SCHEMA)

    def get_narrative_response(self, messages: list, resolution: str = "chance") -> dict:
        system_prompt = (
            NARRATIVE_SYSTEM_PROMPT_JUGEMENT if resolution == "jugement" else NARRATIVE_SYSTEM_PROMPT_CHANCE
        )
        return self._call_tool(messages, system_prompt, NARRATIVE_TOOL_NAME, NARRATIVE_TOOL_DESCRIPTION, NARRATIVE_SCHEMA)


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

    def get_game_response(self, messages: list) -> dict:
        return self._call_tool(messages, SYSTEM_PROMPT, TOOL_NAME, TOOL_DESCRIPTION, GAME_STATE_SCHEMA)

    def get_narrative_response(self, messages: list, resolution: str = "chance") -> dict:
        system_prompt = (
            NARRATIVE_SYSTEM_PROMPT_JUGEMENT if resolution == "jugement" else NARRATIVE_SYSTEM_PROMPT_CHANCE
        )
        return self._call_tool(messages, system_prompt, NARRATIVE_TOOL_NAME, NARRATIVE_TOOL_DESCRIPTION, NARRATIVE_SCHEMA)


class GroqProvider(OpenAIProvider):
    """GroqCloud : API compatible OpenAI, inference tres rapide (materiel LPU), tier
    gratuit historiquement bien plus genereux que les quotas Gemini rencontres sur ce
    projet. Contrairement a Ollama, les modeles heberges (Llama 3.x, notamment le 70B)
    sont bien plus grands et suivent le tool-calling force de maniere fiable — reutilise
    donc integralement le chemin tool-calling herite d'OpenAIProvider (_call_tool /
    get_game_response / get_narrative_response), pas besoin du mode JSON degrade
    construit pour Ollama.

    Necessite une cle API gratuite : console.groq.com -> API Keys. Contrairement a
    Ollama, la cle est obligatoire (Groq authentifie reellement les requetes)."""

    def __init__(self, model: str = None):
        from openai import OpenAI

        api_key = os.getenv("GROQ_API_KEY")
        if not api_key:
            # Sans ce garde-fou, le client OpenAI retomberait silencieusement sur
            # OPENAI_API_KEY (present dans .env pour un tout autre fournisseur) si
            # GROQ_API_KEY est absent — echec d'authentification confus contre les
            # serveurs Groq plutot qu'une erreur claire des le demarrage.
            raise RuntimeError(
                "GROQ_API_KEY manquante dans .env. Cree une cle gratuite sur "
                "https://console.groq.com/keys puis renseigne-la."
            )
        self.client = OpenAI(base_url="https://api.groq.com/openai/v1", api_key=api_key)
        self.model = model or os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")


def _strip_json_fencing(text: str) -> str:
    """Retire un eventuel balisage markdown (```json ... ``` ou ``` ... ```) autour du
    JSON — malgre la consigne de ne renvoyer que du JSON brut, certains petits modeles
    locaux l'entourent quand meme d'un bloc de code. Renvoie le texte tel quel si aucun
    balisage n'est detecte."""
    text = text.strip()
    match = re.match(r"^```(?:json)?\s*\n?(.*?)\n?```$", text, re.DOTALL)
    return match.group(1).strip() if match else text


class OllamaProvider(OpenAIProvider):
    """Modele local via Ollama, expose une API compatible OpenAI. A LA DIFFERENCE des
    autres providers OpenAI-compatibles, N'UTILISE PAS le tool-calling force herite de
    OpenAIProvider : les petits modeles locaux le suivent de facon peu fiable, et
    combiner tool_choice force avec response_format=json_object n'a pas de sens (ce
    sont deux mecanismes distincts — le premier renvoie le JSON dans
    message.tool_calls, le second dans message.content ; les melanger ne fait que
    perdre la garantie de l'un sans gagner celle de l'autre).

    A la place : response_format=json_object force un JSON syntaxiquement valide dans
    message.content, et des exemples few-shot dans le prompt systeme (SYSTEM_PROMPT_JSON_MODE
    et les variantes NARRATIVE_*_JSON_MODE) communiquent le schema attendu — puisque
    response_format ne garantit AUCUNE structure precise, contrairement au schema impose
    par le tool-calling chez les autres providers. get_game_response()/
    get_narrative_response() sont donc entierement redefinies ici, pas heritees.

    Aucune cle API reelle requise (Ollama ne vérifie pas l'authentification), une
    valeur factice suffit pour satisfaire le client OpenAI qui en exige une non vide."""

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

    def get_game_response(self, messages: list) -> dict:
        return self._call_json_mode(messages, SYSTEM_PROMPT_JSON_MODE)

    def get_narrative_response(self, messages: list, resolution: str = "chance") -> dict:
        system_prompt = (
            NARRATIVE_SYSTEM_PROMPT_JUGEMENT_JSON_MODE
            if resolution == "jugement"
            else NARRATIVE_SYSTEM_PROMPT_CHANCE_JSON_MODE
        )
        return self._call_json_mode(messages, system_prompt)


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

    def get_game_response(self, messages: list) -> dict:
        return self._call_tool(messages, SYSTEM_PROMPT, TOOL_NAME, TOOL_DESCRIPTION, GAME_STATE_SCHEMA)

    def get_narrative_response(self, messages: list, resolution: str = "chance") -> dict:
        system_prompt = (
            NARRATIVE_SYSTEM_PROMPT_JUGEMENT if resolution == "jugement" else NARRATIVE_SYSTEM_PROMPT_CHANCE
        )
        return self._call_tool(messages, system_prompt, NARRATIVE_TOOL_NAME, NARRATIVE_TOOL_DESCRIPTION, NARRATIVE_SCHEMA)


def is_quota_error(exc: Exception) -> bool:
    """Detecte une erreur de quota/limite de requetes, quel que soit le fournisseur —
    chacun a son propre format d'erreur (Anthropic, OpenAI, Gemini), mais tous
    mentionnent ces mots-cles dans le message ou le code de statut. Utilise a la fois
    pour declencher le repli (FallbackProvider) et pour l'affichage cote interface
    (app.py::friendly_error_message)."""
    text = str(exc)
    lowered = text.lower()
    return "429" in text or "resource_exhausted" in lowered or "rate_limit" in lowered or "quota" in lowered


class FallbackProvider(LLMProvider):
    """Enchaine plusieurs providers dans l'ordre : si l'un echoue avec une erreur de
    quota/limite de requetes, bascule automatiquement sur le suivant. Toute AUTRE
    erreur (bug reel, cle invalide, etc.) remonte immediatement sans repli — seul le
    quota epuise doit etre transparent pour le joueur, pas masquer un vrai probleme."""

    def __init__(self, providers: list):
        if not providers:
            raise ValueError("FallbackProvider necessite au moins un provider.")
        self.providers = providers

    def _try_in_order(self, call):
        for index, provider in enumerate(self.providers):
            is_last = index == len(self.providers) - 1
            try:
                result = call(provider)
                if index > 0:
                    print(f"[FallbackProvider] bascule reussie sur {type(provider).__name__}.")
                return result
            except Exception as exc:
                if is_last or not is_quota_error(exc):
                    raise
                print(f"[FallbackProvider] {type(provider).__name__} en quota epuise, bascule sur le suivant...")

    def get_game_response(self, messages: list) -> dict:
        return self._try_in_order(lambda p: p.get_game_response(messages))

    def get_narrative_response(self, messages: list, resolution: str = "chance") -> dict:
        return self._try_in_order(lambda p: p.get_narrative_response(messages, resolution=resolution))


def _build_provider(name: str) -> LLMProvider:
    if name == "anthropic":
        return AnthropicProvider()
    if name == "openai":
        return OpenAIProvider()
    if name == "gemini":
        return GeminiProvider()
    if name == "ollama":
        return OllamaProvider()
    if name == "groq":
        return GroqProvider()
    raise ValueError(f"Provider LLM inconnu: '{name}'. Utilise 'anthropic', 'openai', 'gemini', 'ollama' ou 'groq'.")


def get_provider(name: str = None) -> LLMProvider:
    """Instancie le provider configure via LLM_PROVIDER (ou l'argument "name"). Si
    LLM_FALLBACK_PROVIDER est defini dans l'environnement, l'enveloppe dans un
    FallbackProvider qui bascule automatiquement dessus en cas de quota epuise sur le
    provider principal."""
    name = (name or os.getenv("LLM_PROVIDER", "anthropic")).lower()
    primary = _build_provider(name)

    fallback_name = os.getenv("LLM_FALLBACK_PROVIDER")
    if not fallback_name or fallback_name.lower() == name:
        return primary

    fallback = _build_provider(fallback_name.lower())
    return FallbackProvider([primary, fallback])
