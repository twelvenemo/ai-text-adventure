"""
Fixtures partagées.

Aucun test de cette suite n'appelle un vrai fournisseur LLM : le Maître du Jeu est
remplacé par un StubProvider scriptable. C'est possible parce que le LLM ne décide
d'aucun nombre — il classe et il narre, le code applique les formules. Toute la
mécanique du jeu est donc testable hors ligne, et c'est le vrai intérêt de cette
séparation.

Le hasard (dégâts, ripostes) est neutralisé par la fixture `des_pipes`, qui remplace
le module `random` de combat.py : chaque tirage renvoie la borne demandée.
"""

import os
import sys
from pathlib import Path

import pytest

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE))

# Aucune clé API dans la suite : Ollama s'instancie sans secret, ce qui permet
# d'importer app.py (qui construit sa chaîne de fournisseurs à l'import) sans réseau.
os.environ["LLM_PROVIDER"] = "ollama"
os.environ.pop("LLM_FALLBACK_PROVIDERS", None)
os.environ.pop("LLM_FALLBACK_PROVIDER", None)

from main import new_player  # noqa: E402
from bestiaire import make_enemy  # noqa: E402


class StubProvider:
    """Maître du Jeu factice : rend les réponses qu'on lui a scriptées, et garde la
    trace de ce qu'on lui a demandé. Les listes sont consommées dans l'ordre ; la
    dernière valeur est répétée si les appels débordent."""

    def __init__(self, classifications=None, narratives=None, puzzle_matches=None,
                 puzzle_narratives=None, narrative_responses=None):
        self.classifications = list(classifications or [])
        self.narratives = list(narratives or ["Le coup part."])
        self.puzzle_matches = list(puzzle_matches or [])
        self.puzzle_narratives = list(puzzle_narratives or ["Rien ne bouge."])
        self.narrative_responses = list(narrative_responses or [])
        self.appels = []

    @staticmethod
    def _suivant(file):
        if not file:
            raise AssertionError("StubProvider : appel non scripté")
        return file.pop(0) if len(file) > 1 else file[0]

    def get_action_classification(self, messages, finisher=None):
        self.appels.append(("classification", messages, finisher))
        return self._suivant(self.classifications)

    def get_action_narrative(self, messages, classification, resolution, enemy, player,
                             tone_directive=""):
        self.appels.append(("narration_combat", messages))
        return {"narrative": self._suivant(self.narratives)}

    def get_narrative_response(self, messages, resolution="chance", tone_directive=""):
        self.appels.append(("narration", messages))
        return self._suivant(self.narrative_responses)

    def get_puzzle_classification(self, messages, trigger_ids):
        self.appels.append(("matching", messages, trigger_ids))
        return {"matched_trigger": self._suivant(self.puzzle_matches)}

    def get_puzzle_narrative(self, messages, tone_directive=""):
        self.appels.append(("narration_enigme", messages))
        return {"narrative": self._suivant(self.puzzle_narratives)}

    def ping(self):
        return None


class DesPipes:
    """Remplace `random` dans combat.py. `borne` choisit ce que rend chaque tirage :
    "haut" (le maximum), "bas" (le minimum) ou "milieu"."""

    def __init__(self, borne="haut"):
        self.borne = borne

    def _choisir(self, bas, haut):
        if self.borne == "bas":
            return bas
        if self.borne == "milieu":
            return (bas + haut) / 2
        return haut

    def uniform(self, bas, haut):
        return self._choisir(bas, haut)

    def randint(self, bas, haut):
        return round(self._choisir(bas, haut))

    def choice(self, sequence):
        return sequence[0]


@pytest.fixture
def joueur():
    return new_player()


@pytest.fixture
def troll():
    return make_enemy("troll_des_cavernes")


@pytest.fixture
def gobelin():
    return make_enemy("gobelin_eclaireur")


@pytest.fixture
def des_pipes(monkeypatch):
    """Fige le hasard de combat.py. Renvoie le dé, dont `borne` reste modifiable."""
    import combat

    des = DesPipes()
    monkeypatch.setattr(combat, "random", des)
    return des


@pytest.fixture
def stub():
    return StubProvider
