# Le Puits des Murmures — scénario d'exemple, annoté

> Modèle de scénario complet : sept scènes, les cinq types utiles, l'épreuve finale sur
> le « modèle du pont » (REGLES_JEU.md §1.9ter). Copiez ce fichier dans `scenarios/`
> pour le voir apparaître au menu, ou repartez de lui pour écrire le vôtre.
>
> Toute ligne commençant par « > » est un commentaire : elle n'arrive jamais dans le jeu.
>
> Une seule règle de format : les lignes « clé: valeur » collées au titre sont de la
> MÉCANIQUE, tout ce qui suit la première ligne vide est de la PROSE.

---
key: le_puits_des_murmures
title: Le Puits des Murmures
title_en: The Well of Whispers
tone: horrifique
start: intro
---

> Une scène « narration » ne coûte aucun appel au modèle : elle pose le décor et attend.
> Son unique issue est « continue ».

## scene: intro
type: narration
transitions: {continue: la_margelle}

Le hameau de Sombreloire a été vidé en une saison, et ses habitants n'ont laissé qu'une
consigne, gravée au couteau sur la porte de la dernière maison : ne pas boire au puits.
Vous arrivez au crépuscule, la gorge sèche, et le puits est au milieu de la place.

-- en --
The hamlet of Sombreloire emptied out in a single season, and its people left behind
just one instruction, carved with a knife on the door of the last house: do not drink
from the well. You arrive at dusk, your throat dry, and the well stands in the middle
of the square.

> Une scène « narrative » est une tentative UNIQUE, jugée par le modèle. Trois issues
> obligatoires : REUSSITE, PARTIEL, ECHEC. « resolution: jugement » supprime le hasard —
> seule compte la pertinence de la méthode (« chance » simule un jet de dé).

## scene: la_margelle
type: narrative
resolution: jugement
reward: {resource: stamina, amount: 15}
penalty: {amount: 12}
transitions: {REUSSITE: le_veilleur, PARTIEL: le_veilleur, ECHEC: la_chute}

La margelle est glissante de mousse et la corde du seau descend dans le noir sans qu'on
en devine le bout. Le seau lui-même est resté à la surface, plein d'une eau immobile où
votre visage vous regarde en tremblant. Il faut descendre, et la corde est le seul
chemin.

-- en --
The rim is slick with moss, and the bucket rope drops into the dark with no end in
sight. The bucket itself has stayed at the surface, full of still water in which your
own face looks back at you, trembling. You must go down, and the rope is the only way.

## scene: la_chute
type: narration
transitions: {continue: le_veilleur}

La mousse cède, la corde file entre vos doigts et vous tombez les dix derniers pieds.
Vous vous relevez dans une eau noire qui vous monte aux genoux, indemne, et parfaitement
immobile — car quelque chose, dans le noir, vient de se relever aussi.

-- en --
The moss gives way, the rope tears through your fingers, and you fall the last ten feet.
You get up in black water that reaches your knees, unhurt and perfectly still — because
something in the dark has just stood up as well.

> L'épreuve finale, sur le modèle du pont : une énigme à essais limités qui ouvre la
> voie intelligente (l'épilogue de sagesse), et le combat pour qui échoue ou provoque.
> « max_attempts » exige l'issue réservée ECHEC_FINAL dans les transitions.
> « solution_words » est la garde anti-fuite : ces mots ne peuvent pas apparaître dans
> la narration d'une tentative RATÉE, même si le narrateur les a sur le bout de la
> langue (§1.13).

## scene: le_veilleur
type: enigme
max_attempts: 3
riddle_master: un vieil homme noyé, patient et sans colère, qui parle lentement comme s'il avait tout son temps et considère l'épreuve comme une formalité qu'il regrette
riddle_master_en: a drowned old man, patient and without anger, who speaks slowly as though he had all the time in the world and treats the trial as a formality he regrets
no_match_hint: Le veilleur attend, immobile dans l'eau noire, et l'eau autour de lui ne fait pas un pli.
no_match_hint_en: The watchman waits, motionless in the black water, and the water around him does not stir.
failure_hint: Le veilleur baisse les yeux, presque désolé, et la corde qui pend à son cou se tend d'un coup.
failure_hint_en: The watchman lowers his eyes, almost sorry, and the rope hanging at his neck snaps taut.
solution_words: [reflet, reflète, miroir]
solution_words_en: [reflection, reflects, mirror]
transitions: {bonne_reponse: epilogue_sagesse, defier: le_noye, ECHEC_FINAL: le_noye}

Un homme se tient debout dans l'eau, au fond du puits, et il vous attend depuis
longtemps. « Trois fois par saison, quelqu'un descend, et trois fois je pose la même
question. » Sa voix ne fait aucun écho. « Sans jambes, je te suis partout où l'eau
dort ; sans voix, je te réponds ; et si tu me touches, je me brise sans mourir. Qui
suis-je ? Tu as trois chances, voyageur, et je ne triche pas. »

-- en --
A man stands in the water at the bottom of the well, and he has been waiting for you a
long time. "Three times a season, someone comes down, and three times I ask the same
question." His voice raises no echo. "Without legs, I follow you wherever water sleeps;
without a voice, I answer you; and if you touch me, I break without dying. What am I?
You have three chances, traveller, and I do not cheat."

### trigger: bonne_reponse
match: désigner le reflet, l'image renvoyée par l'eau ou par un miroir — la tournure ne compte pas, seul compte ce que le joueur désigne
match_en: naming the reflection, the image thrown back by water or by a mirror — the phrasing does not matter, only what the player names
outcome_hint: Le veilleur incline la tête : c'est la bonne réponse, et il s'écarte du passage noyé qui mène sous la place.
outcome_hint_en: The watchman bows his head: that is the right answer, and he steps aside from the drowned passage leading beneath the square.

### trigger: defier
match: attaquer le veilleur, le menacer, ou refuser l'épreuve pour passer en force
match_en: attacking the watchman, threatening him, or refusing the trial to force a way through
outcome_hint: Le veilleur accepte le refus sans un mot, comme une réponse parmi d'autres, et remonte lentement la corde à son cou.
outcome_hint_en: The watchman accepts the refusal without a word, as one answer among others, and slowly draws the rope at his neck.

> Une scène « combat » n'a pas de texte : la prose qu'on écrit dessous EST son
> « intro_override », le texte lu quand l'affrontement s'engage. Attention (§1.7bis) :
> il DOIT reprendre le tell de la créature — ici la corde de chanvre du fossoyeur, sans
> laquelle sa mise à mort cachée devient indevinable. `valider_scenarios.py` le vérifie.

## scene: le_noye
type: combat
enemy_key: fossoyeur_pendu
transitions: {victory: epilogue_combat, flee: END_FLEE}

L'eau noire se soulève d'un coup : le veilleur n'était pas seul à attendre au fond du
puits. Le fossoyeur pendu se redresse dans les remous, sa pelle serrée comme une arme,
et la corde de chanvre qui l'a étranglé pend toujours à son cou — sa main libre la
ramène contre sa poitrine sitôt que vous approchez.

-- en --
The black water heaves: the watchman was not the only one waiting at the bottom of the
well. The hanged gravedigger rises out of the swell, his shovel gripped like a weapon,
and the hemp rope that strangled him still hangs at his neck — his free hand draws it
back against his chest the moment you come near.

> Deux épilogues, et c'est l'invariant du modèle du pont : la voie intelligente doit
> valoir mieux que la victoire par les armes. Ici, une parole de sagesse (§1.9ter) —
> jamais un secret de bestiaire, qui faciliterait trop le jeu.

## scene: epilogue_sagesse
type: narration
transitions: {continue: END_VICTORY}

Le passage noyé remonte sous la place et débouche derrière la dernière maison, là où le
hameau gardait sa vraie source. Avant de vous laisser partir, le veilleur dit une seule
chose : « Ils n'ont pas été punis d'avoir bu. Ils ont été punis d'avoir cru que ce qui
leur répondait était quelqu'un d'autre. » Vous ne boirez plus jamais sans regarder ce
qui vous regarde.

-- en --
The drowned passage climbs back beneath the square and opens behind the last house,
where the hamlet kept its true spring. Before letting you go, the watchman says only
one thing: "They were not punished for drinking. They were punished for believing that
what answered them was somebody else." You will never drink again without looking at
what looks back.

## scene: epilogue_combat
type: narration
transitions: {continue: END_VICTORY}

Le fossoyeur retombe dans l'eau noire, et le puits redevient un puits. Vous remontez la
corde jusqu'à la place déserte, la gorge toujours sèche, sans savoir ce que le veilleur
aurait dit si vous l'aviez écouté jusqu'au bout — et cette question-là vous suivra plus
loin que Sombreloire.

-- en --
The gravedigger falls back into the black water, and the well becomes a well again. You
climb the rope to the empty square, your throat still dry, never knowing what the
watchman would have said had you heard him out — and that question will follow you
further than Sombreloire.
