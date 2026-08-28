"""
Garde anti-fuite des énigmes (main.get_safe_puzzle_narrative).

Le narrateur reçoit la consigne de ne jamais nommer la solution, mais quand la réponse
fait partie du vocabulaire naturel du décor ("la trace" dans un scénario de pistage),
il la lâche quand même — environ 2 fois sur 10 avant la garde. Celle-ci est
DÉTERMINISTE : elle relit la narration, relance jusqu'à deux fois, puis se replie sur
un texte sobre bâti à partir des indices de la scène.
"""

from main import get_safe_puzzle_narrative

SCENE = {
    "text": "L'Ancien de la forêt attend votre réponse.",
    "solution_words": ["trace", "empreinte"],
    "no_match_hint": "L'Ancien ne bouge pas.",
}
RATE = {
    "status": "no_match",
    "trigger": None,
    "item_gained": None,
    "already_looted": False,
    "no_match_hint": "L'Ancien ne bouge pas.",
    "attempts_left": 2,
    "riddle_master": "l'Ancien de la forêt, solennel",
}
REUSSI = {
    "status": "success",
    "trigger": {"outcome_hint": "L'Ancien s'incline."},
    "item_gained": None,
    "already_looted": False,
    "attempts_left": None,
    "riddle_master": "l'Ancien de la forêt, solennel",
}


def combien_de_narrations(provider):
    return sum(1 for appel in provider.appels if appel[0] == "narration_enigme")


def test_une_narration_propre_passe_du_premier_coup(stub):
    provider = stub(puzzle_narratives=["L'Ancien vous fixe sans un mot."])
    texte = get_safe_puzzle_narrative(provider, SCENE, "je dis : le vent", RATE)
    assert texte == "L'Ancien vous fixe sans un mot."
    assert combien_de_narrations(provider) == 1


def test_une_fuite_declenche_une_relance(stub):
    provider = stub(puzzle_narratives=[
        "Ce n'est pas la trace que vous cherchez.",   # fuite
        "L'Ancien penche la tête, déçu.",             # propre
    ])
    texte = get_safe_puzzle_narrative(provider, SCENE, "je dis : le vent", RATE)
    assert "trace" not in texte.lower()
    assert combien_de_narrations(provider) == 2


def test_la_garde_ne_relance_que_deux_fois_puis_se_replie(stub):
    provider = stub(puzzle_narratives=["La trace, toujours la trace."])  # fuite à chaque appel
    texte = get_safe_puzzle_narrative(provider, SCENE, "je dis : le vent", RATE)
    assert texte == "L'Ancien ne bouge pas.", "repli sobre bâti sur l'indice de la scène"
    assert combien_de_narrations(provider) == 3


def test_la_garde_attrape_les_majuscules(stub):
    provider = stub(puzzle_narratives=["Une EMPREINTE, peut-être ?"])
    texte = get_safe_puzzle_narrative(provider, SCENE, "je dis : le vent", RATE)
    assert texte == "L'Ancien ne bouge pas."


def test_la_bonne_reponse_a_le_droit_de_nommer_la_solution(stub):
    """Une fois l'épreuve réussie, le mot n'est plus un secret — la garde ne doit pas
    censurer la scène de victoire."""
    provider = stub(puzzle_narratives=["« La trace », répète l'Ancien. « Oui. »"])
    texte = get_safe_puzzle_narrative(provider, SCENE, "je dis : la trace", REUSSI)
    assert "trace" in texte.lower()
    assert combien_de_narrations(provider) == 1


def test_une_scene_sans_mot_interdit_n_est_pas_gardee(stub):
    provider = stub(puzzle_narratives=["N'importe quel texte."])
    scene = {"text": "Un coffre.", "no_match_hint": "Rien."}
    assert get_safe_puzzle_narrative(provider, scene, "j'essaie", RATE) == "N'importe quel texte."
    assert combien_de_narrations(provider) == 1


def test_le_repli_annonce_aussi_la_derniere_tentative(stub):
    provider = stub(puzzle_narratives=["trace"])
    summary = dict(RATE, attempts_left=0, failure_hint="L'Ancien baisse ses bois.")
    texte = get_safe_puzzle_narrative(provider, SCENE, "je dis : le vent", summary)
    assert texte == "L'Ancien ne bouge pas. L'Ancien baisse ses bois."


def test_le_repli_anglais_ne_retombe_pas_en_francais(stub):
    provider = stub(puzzle_narratives=["trace"])
    summary = dict(RATE, no_match_hint=None)
    texte = get_safe_puzzle_narrative(provider, SCENE, "I say: the wind", summary, lang="en")
    assert texte == "The attempt leads nowhere."


def test_la_narration_ne_voit_jamais_les_declencheurs(stub):
    """Anti-fuite structurel : l'appel de narration reçoit la situation, l'action et le
    résultat mécanique — jamais la liste des solutions (c'est l'appel de matching, et
    lui seul, qui les voit)."""
    provider = stub(puzzle_narratives=["L'Ancien attend."])
    scene = dict(SCENE, triggers=[{"id": "bonne_reponse", "match": "la trace, les empreintes"}])
    get_safe_puzzle_narrative(provider, scene, "je dis : le vent", RATE)
    envoye = provider.appels[0][1][0]["content"]
    assert "bonne_reponse" not in envoye
    assert "match" not in envoye
