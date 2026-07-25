# Journal de conception — AI Text Adventure

Ce fichier a deux objectifs :
1. **Section 1** : l'état consolidé des règles actuelles du jeu — la base de travail pour rédiger le cahier de règles final.
2. **Section 2** : le journal chronologique de chaque ajout/modification, pour comprendre pourquoi une règle existe et comment elle a évolué.

À mettre à jour à chaque changement de mécanique, pas seulement de code.

---

## 1. Règles actuelles du jeu (état consolidé)

### 1.1 Concept général

Jeu de rôle/aventure textuel avec surcouche graphique déterministe prévue (pixel art, non implémentée à ce stade). Le joueur progresse à travers un **scénario** : une suite ordonnée de **scènes** réutilisables (combat, narrative, repos). Un LLM joue le rôle du Maître du Jeu : il **classe** l'action et **évalue qualitativement** son efficacité et son coût, mais ne calcule jamais lui-même de points (PV, endurance, magie) — c'est le code qui applique des formules déterministes.

Choix de conception explicite : pas de simulation complète façon Donjons & Dragons (fiches de personnage, classes, inventaire, niveaux) — le projet reste un enchaînement de scènes légères et réutilisables, pour pouvoir grossir progressivement (ajouter des scénarios/scènes/ennemis) sans exploser le scope à chaque étape.

### 1.1bis Scènes et scénarios — graphe façon "livre dont vous êtes le héros"

Un **scénario** (`scenario.py`, dict `SCENARIOS`) est un **graphe de scènes identifiées par id** (comme les paragraphes numérotés d'un livre-jeu), pas une simple liste séquentielle. Chaque scène déclare explicitement, via `transitions`, vers quelle scène suivante elle mène **selon son issue** — une réussite et un échec peuvent mener à des endroits différents.

```python
SCENARIOS = {
    "<scenario_key>": {
        "start": "<id de la scène de départ>",
        "scenes": {
            "<id>": {
                "type": "narration" | "combat" | "narrative" | "enigme" | "rest",
                ...             # champs spécifiques au type
                "image": None,  # réservé pour une future illustration par scène
                "transitions": {"<issue>": "<id de la scène suivante ou fin>"},
            },
            ...
        },
    },
}
```

Cinq types de scène, chacun une brique réutilisable et combinable sans écrire de nouveau code :

| Type | Rôle | Appel LLM | Issues possibles |
|---|---|---|---|
| `narration` | Pur moment narratif (ouverture, transition, épilogue) — donne un vrai début et une vraie fin à chaque scénario | Non — affiche le texte, attend une touche | `continue` |
| `combat` | Affrontement contre un ennemi du bestiaire (`enemy_key` optionnelle, sinon tirage aléatoire ; `intro_override` optionnel pour rejouer le même ennemi avec un texte d'intro différent, ex : une embuscade) | Oui — `get_game_response` (boucle multi-tours) | `victory`, `flee` (`defeat` implicite, voir plus bas) |
| `narrative` | Obstacle/énigme/dialogue hors combat, tentative **unique** | Oui — `get_narrative_response` | `REUSSITE`, `PARTIEL`, `ECHEC` (`defeat` implicite si la pénalité vide les PV) |
| `enigme` | Énigme **déterministe à déclencheurs** : les solutions vivent dans le code, le LLM ne fait que du matching sémantique + la narration ; le joueur **retente en boucle** tant qu'aucun déclencheur valide ne matche (voir §1.13) | Oui — deux appels (`get_puzzle_classification` puis `get_puzzle_narrative`) | l'id du déclencheur réussi (les `transitions` de la scène sont indexées par ces ids) |
| `rest` | Restauration d'endurance/magie | Non — déterministe | `continue` |

`narration` existe spécifiquement pour poser le contexte (scène `intro`) et clore l'histoire (scène `epilogue`) **sans payer le coût d'un appel LLM** là où il n'apporte rien (pas de décision du joueur à juger) — cohérent avec l'objectif de rythme rapide déjà établi (§1.8).

**Chaque scénario a un début, un déroulé et une fin** : une scène `narration` d'ouverture (pose le contexte/l'enjeu), une suite d'obstacles et de combats avec au moins un embranchement qui diverge réellement selon l'issue, et une scène `narration` d'épilogue avant `END_VICTORY`.

**Fins de scénario** — trois valeurs spéciales (jamais des ids de scène), exportées par `scenario.py` : `END_VICTORY`, `END_DEFEAT`, `END_FLEE`. Une scène n'a pas besoin de déclarer explicitement une transition pour l'issue `"defeat"` : si elle est absente, le moteur (`main.py::run_scenario`) applique `END_DEFEAT` par défaut (les PV à 0 mènent toujours à une fin de partie, quelle que soit la scène). `"quit"` interrompt immédiatement la partie, sans passer par les transitions.

Un scénario est tiré au hasard parmi `SCENARIOS` à chaque lancement (`main.py`), puis traversé à partir de sa scène `start` jusqu'à atteindre une fin.

**Champ `image` (réservé).** Chaque scène porte déjà un champ `image` (toujours `None` pour l'instant) — l'adressage par id (plutôt que par position dans une liste) est ce qui permettra, plus tard, d'associer une illustration à une scène précise sans nouvelle migration de structure.

**Scènes narratives — conséquences.** Chaque scène narrative définit `reward` (ressource + montant, gagné en cas de `REUSSITE`) et `penalty` (dégâts PV, subis en cas d'`ECHEC`). Sur `PARTIEL`, les deux s'appliquent à moitié — cohérent avec la philosophie "les deux camps sont touchés" déjà en place pour le combat (§1.6).

**Scènes narratives — deux modes de résolution (`resolution`, optionnel sur la scène) :**

| Mode | Comportement du LLM | Quand l'utiliser |
|---|---|---|
| `chance` (défaut) | Simule un jet de dé virtuel : même une action pertinente et bien exécutée peut échouer à cause du hasard | Danger physique, situation instable (ex : éboulement) |
| `jugement` | Aucun hasard simulé : `roll_outcome` est un jugement déterministe — la technique décrite est-elle valide pour résoudre CET obstacle précis ? | Énigme, mécanisme, serrure, porte scellée — le succès ne doit dépendre que de la pertinence de la méthode employée, pas de la chance |

Les deux modes partagent le même schéma JSON (`resolve_narrative_action` / `NARRATIVE_SCHEMA`) et le même code de récompense/pénalité — seul le prompt système envoyé au LLM change (`NARRATIVE_SYSTEM_PROMPT_CHANCE` vs `NARRATIVE_SYSTEM_PROMPT_JUGEMENT`).

### 1.2 Jauges (joueur et ennemis)

Le joueur et chaque ennemi possèdent trois jauges :

| Jauge | Rôle |
|---|---|
| **PV** (points de vie) | Détermine la victoire/défaite. À 0, le combat se termine. |
| **Endurance** | Consommée par les actions physiques. Se restaure par potion. |
| **Magie** | Consommée par les actions magiques. Se restaure par potion. |

Le joueur démarre à 100/100/100. Les valeurs par ennemi sont définies dans le bestiaire (§1.9).

### 1.3 Catégories d'action

Le LLM classe chaque action du joueur dans une catégorie stricte :

| Catégorie | Description |
|---|---|
| `ATTACK` | Action offensive directe |
| `DEFEND` | Action défensive |
| `FLEE` | Tentative de fuite |
| `USE_ITEM` | Utilisation d'un objet (offensif/défensif, hors potion) |
| `USE_POTION` | Utilisation d'une potion pour restaurer endurance ou magie — **action à part entière, peut rater** |
| `TALK` | Tentative de dialogue/négociation |
| `INVALID_ACTION` | Action hors-contexte, absurde ou impossible dans la scène (ex: "j'achète du jambon" en plein combat) |

### 1.4 Intensité (`intensity`)

Évaluation qualitative par le LLM de l'efficacité **et de l'ampleur de l'engagement** de l'action décrite — sert à la fois à moduler les dégâts **et** le coût en ressource. Plus l'action est puissante, plus elle coûte cher (règle de conception explicite : un coup dévastateur doit se payer).

| Valeur | Signification | Multiplicateur dégâts | Coût en ressource |
|---|---|---|---|
| `FAIBLE` | Action générique, basique | ×(0.10–0.18 des PV max ennemi) | 8 |
| `MOYEN` | Action correcte et plausible | ×(0.20–0.32) | 18 |
| `FORT` | Action créative, exploite intelligemment la scène ou un objet/arme | ×(0.35–0.55) | 35 |

Fourchettes recalibrées le 2026-07-13 (avant : MOYEN 0.25–0.40, FORT 0.40–0.65) : plus de mise à mort en un coup, un combat dure désormais 3–4 tours — la tension vient de l'échange de coups qui s'installe (§1.8).

Si la jauge n'a pas assez de réserve pour l'intensité demandée, l'action est **automatiquement dégradée** à l'intensité la plus haute que le joueur peut encore se permettre. Si même l'intensité `FAIBLE` est hors de portée, l'action échoue purement et simplement (épuisement, `roll_outcome` forcé à `ECHEC`, aucun coût prélevé puisqu'il n'y a plus rien à prélever).

### 1.5 Type de ressource (`resource_type`)

Le LLM indique quelle jauge l'action sollicite, déduite de sa description :

| Valeur | Signification |
|---|---|
| `ENDURANCE` | Action physique (arme, effort corporel) |
| `MAGIE` | Action magique (sort, incantation) |
| `AUCUN` | Aucun coût (dialogue, geste anodin) |

Pour `USE_POTION` spécifiquement, ce champ indique quelle jauge **la potion restaure** (jamais `AUCUN` dans ce cas).

### 1.6 Résultat du jet (`roll_outcome`)

Le LLM simule un jet de dé virtuel à trois issues :

| Valeur | Signification |
|---|---|
| `REUSSITE` | Succès total : le joueur inflige ses dégâts pleins — mais l'ennemi, s'il tient encore debout, riposte quand même (réduite, §1.8) |
| `PARTIEL` | Succès mitigé : les deux camps sont touchés (dégâts infligés réduits, riposte pleine) |
| `ECHEC` | L'action échoue : l'adversaire prend l'initiative, le joueur n'inflige aucun dégât et subit la riposte pleine |

### 1.7 Forces et faiblesses cachées des ennemis

Chaque ennemi du bestiaire a une **force** et une **faiblesse**, exprimées sur l'axe `ENDURANCE`/`MAGIE`. **Jamais transmises au LLM ni affichées au joueur** — elles ne se découvrent qu'en observant les écarts de dégâts au fil des combats (design intentionnel : partie de la magie du hasard/découverte du jeu).

- Toucher la **faiblesse** d'un ennemi : dégâts ×1.5
- Toucher la **force** d'un ennemi : dégâts ×0.65

Ratios resserrés le 2026-07-13 (avant : ×1.7 / ×0.5) : maintenant que chaque tour de combat coûte des PV (§1.8), taper la force d'un ennemi doit rester une leçon (combat plus long, donc plus douloureux), pas une condamnation — les forces/faiblesses sont cachées par design.

### 1.7bis Mises à mort cachées du bestiaire (finishers)

Chaque ennemi **non-boss** porte un champ **`finisher`** (bestiaire.py) : une faille intrinsèque à la créature qui, exploitée correctement, **l'abat sur-le-champ, à tout moment du combat, sans jet de dé** — la connaissance de la faille EST la récompense, comme une bonne réponse d'énigme (un dé qui pourrait la rater saboterait la progression par la connaissance). C'est la **progression par le savoir** du jeu : le joueur aguerri qui connaît le bestiaire one-shot dès le premier tour ; le nouveau venu fait le combat complet. Un **boss n'a pas de finisher** (le gardien du pont) : c'est un dur à cuire, sa voie intelligente à lui est l'énigme.

**Même philosophie que les énigmes (§1.13)** : la solution vit dans le code, le LLM ne fait que le matching sémantique — il ne juge jamais si une autre action « mériterait » d'achever l'ennemi. Mécanique :

- L'appel de classification de combat reçoit un paramètre `finisher` : sa description est injectée dans une **copie** du dernier message (bloc `[MISE A MORT POSSIBLE]`, jamais dans l'historique conservé — **anti-fuite** : l'appel de narration relit cet historique et ne voit donc jamais la description de la faille), et le schéma gagne un champ **`matched_finisher`** dont l'enum ne contient que l'id de la faille + `AUCUN` (`build_classification_schema`, même patron dynamique que les énigmes). **Zéro appel LLM supplémentaire.**
- Si matché, le code applique `combat.resolve_finisher()` : PV de l'ennemi à 0, victoire, aucun jet, aucun coût de ressource, aucune riposte. La narration reçoit le **`victory_hint`** de la fiche (« Mise à mort exécutée : … » dans le `[RESULTAT MECANIQUE]`) et met en scène la chute exacte. Une tentative qui ne matche pas n'est **pas punie** : elle se résout comme une action de combat normale (on peut explorer sans crainte, comme sur les énigmes).
- Les **descriptions doivent rendre la condition essentielle explicite** (leçon du test réel : « pousser le bandit » matchait « pousser contre un rocher » — il faut « par-dessus le bord, dans le vide » ; « approcher une flamme » matchait « brandir pour éblouir » — il faut « porter la flamme sur les breloques »). Validé 12/12 en matching réel Groq 70B après resserrage.

**La découverte n'est jamais du guess-the-verb** : chaque créature télégraphie sa faille par un **tell** dans son `intro` et sa `personality` (le troll détourne son flanc pour protéger ses fissures luisantes, la rune du golem pulse comme un cœur, le gobelin agrippe ses gris-gris dès qu'une flamme approche, le bandit se bat le dos au vide) — l'indice est dans le décor. **Règle (2026-07-15)** : tout **`intro_override`** d'une scène de combat dont l'ennemi a un finisher **doit porter le tell** — l'override remplace l'intro du bestiaire, et sans cette règle le tell disparaît (bug constaté : les deux combats gobelin des cavernes n'affichaient jamais les breloques d'os). La `personality` reste le renfort en cours de combat, mais l'intro déterministe est la garantie. En complément, **la voie de la sagesse est récompensée par des secrets de bestiaire** : le gardien du pont, si son énigme est résolue, murmure la faille du troll (`epilogue_sagesse`) — l'intelligence dans un scénario accélère la progression dans un autre.

| Ennemi | Finisher (id) | Faille |
|---|---|---|
| Troll des cavernes | `frapper_les_fissures` | Frapper/transpercer une fissure bleue luisante de sa carapace |
| Gobelin éclaireur | `enflammer_les_gris_gris` | Porter une flamme sur ses gris-gris d'os (terreur superstitieuse, il détale) |
| Golem de pierre | `detruire_la_rune` | Marteler/effacer la rune gravée qui luit sur son front |
| Bandit des trois chemins | `basculer_dans_le_vide` | Le faire passer par-dessus le bord du pont, dans le ravin (environnemental de fait — prévoir un `finisher_override` par scène s'il ressurgit ailleurs) |
| Gardien du pont | — | Aucun : boss « dur à cuire », inébranlable (son tell le dit) ; sa solution intelligente est l'énigme |
| Doyenne des profondeurs | — | Aucun : second boss (cavernes) — « aucune ruse ni feinte ne trompe son oreille » ; sa solution intelligente est l'énigme de l'écho |
| Dernier Archiviste | — | Aucun : troisième boss (antre du golem) — « sa trame spectrale n'offre aucune prise, nul organe, nul talisman » ; sa solution intelligente est l'énigme du temps |

### 1.8 Formule de dégâts et contre-attaque (calculées en Python, jamais par le LLM)

**Dégâts infligés à l'ennemi** (uniquement `ATTACK` / `USE_ITEM`) : pourcentage aléatoire des PV max de l'ennemi selon l'intensité **effective** (après dégradation éventuelle), multiplié par le facteur force/faiblesse, multiplié par le facteur du jet (`REUSSITE` ×1.0, `PARTIEL` ×0.6, `ECHEC` ×0).

**Contre-attaque de l'ennemi — l'ennemi frappe à chaque tour** (équilibrage 2026-07-13 ; avant, il ne frappait QUE sur `PARTIEL`/`ECHEC`, ce qui vidait le combat de toute tension). Sa riposte tire dans la fourchette **`attack` propre à chaque fiche du bestiaire** (§1.9 — un boss frappe bien plus fort qu'un gobelin ; repli sur 8–18 si le champ manque, ex. session web entamée avant l'ajout). L'ennemi puise dans son endurance puis sa magie à chaque riposte (coût fixe de 12) ; plus il est fatigué (jauge basse), plus sa riposte faiblit — avec un plancher (×0.4) pour qu'il garde toujours un minimum de mordant. Un combat qui s'éternise use l'ennemi, mais chaque tour de plus coûte des PV : s'éterniser n'est plus gratuit.

Résolution par catégorie (après application du coût en ressource) :

| Catégorie | REUSSITE | PARTIEL | ECHEC |
|---|---|---|---|
| `ATTACK` / `USE_ITEM` | Dégâts pleins à l'ennemi ; **riposte réduite (×0.4) subie** — l'ennemi vacille sous le coup mais reste dangereux. Exception : si le coup abat l'ennemi, aucune riposte | Dégâts réduits à l'ennemi + riposte pleine subie | 0 dégât infligé, riposte pleine subie |
| `USE_POTION` | Restaure 45 points de la jauge visée | Restaure 20 points | Potion gaspillée, 0 restauré |
| | **Boire laisse une ouverture : riposte pleine subie dans les trois cas** — la potion devient un choix tactique (quand s'offrir ce répit ?), plus un tour gratuit | | |
| `DEFEND` | Mitigation activée pour le tour suivant, 0 subi | Dégât subi réduit (moitié) | Dégât subi plein |
| `FLEE` | Fuite réussie, 0 subi | Fuite réussie mais dégât subi réduit | Fuite échouée, dégât subi plein |
| `TALK` | 0 subi | Dégât subi réduit (moitié) | Dégât subi plein |
| `INVALID_ACTION` | Aucun dégât infligé ni coût, **mais riposte pleine subie** dans tous les cas | | |

La mitigation `DEFEND` (×0.5) s'applique en plus, sur les dégâts subis au tour suivant — avec la riposte systématique, `DEFEND` gagne une vraie valeur tactique. Les PV ne descendent jamais sous 0. Le repos ne restaure **que** l'endurance et la magie (§1.1bis) : les PV perdus s'accumulent sur tout le scénario, chaque combat entame le capital.

**Calibrage visé** (vérifié par simulation Monte-Carlo, 20 000 combats par profil de joueur, jets 60 % RÉUSSITE / 25 % PARTIEL / 15 % ÉCHEC) : un joueur qui découvre la faiblesse et gère ses potions sort d'un combat contre le troll avec ~40 PV perdus (<2 % de morts) et du gardien du pont avec ~55 PV perdus (~7 %) ; le boss enchaîné après le bandit (voie de l'échec à l'énigme du pont) tue ~60 % des joueurs — c'est le boss évitable, prévenu trois fois. Marteler la force cachée d'un ennemi sans jamais boire de potion mène à l'épuisement puis à la mort (le cercle vicieux : plus de ressource → `ECHEC` forcés → ripostes pleines) — la sanction vient de l'absence d'adaptation, plus du mauvais choix d'élément seul. Plus de mise à mort en un coup par les dégâts (`FORT` + faiblesse plafonne à ~82 % des PV max) — la **seule** voie du one-shot est le finisher du bestiaire (§1.7bis), qui se gagne par la connaissance, pas par les dés.

### 1.9 Bestiaire

| Ennemi | PV max | Endurance max | Magie max | Attaque (`attack`) | Faiblesse (cachée) | Force (cachée) |
|---|---|---|---|---|---|---|
| Troll des cavernes | 150 | 80 | 20 | 18–28 | MAGIE | ENDURANCE |
| Gobelin éclaireur | 60 | 50 | 10 | 9–15 | ENDURANCE | MAGIE |
| Golem de pierre | 170 | 40 | 60 | 20–30 | MAGIE | ENDURANCE |
| Bandit des trois chemins | 90 | 60 | 30 | 13–20 | MAGIE | ENDURANCE |
| Gardien du pont | 200 | 90 | 40 | 24–36 | MAGIE | ENDURANCE |
| Doyenne des profondeurs | 180 | 70 | 60 | 21–32 | MAGIE | ENDURANCE |
| Dernier Archiviste | 190 | 40 | 90 | 22–34 | MAGIE | ENDURANCE |
| Fossoyeur pendu | 100 | 60 | 10 | 14–22 | ENDURANCE | MAGIE |
| Goule du charnier | 130 | 70 | 15 | 16–25 | MAGIE | ENDURANCE |
| Dame de la Veillée | 185 | 50 | 85 | 22–33 | MAGIE | ENDURANCE |
| Écorché errant | 110 | 70 | 10 | 15–23 | MAGIE | ENDURANCE |
| Charognard des fosses | 140 | 80 | 5 | 17–26 | ENDURANCE | MAGIE |
| Panseuse des morts | 195 | 60 | 75 | 23–35 | MAGIE | ENDURANCE |

Le champ **`attack`** (fourchette min–max des dégâts d'une riposte, avant facteur de fatigue, §1.8) est ce qui différencie la menace réelle des ennemis : le joueur a 100 PV — un gobelin l'égratigne, le gardien du pont le broie. Introduit par l'équilibrage du 2026-07-13 (avant, tous les ennemis partageaient la même fourchette 8–18).

Chaque ennemi possède également un champ **`personality`** — une description narrative de son caractère et de ses comportements en combat (réactions aux blessures, façon de s'exprimer ou non, posture face à la défaite). Ce champ est transmis au LLM lors de l'appel de narration (§1.11) pour que les gestes, sons et paroles de l'ennemi soient cohérents avec sa nature d'un tour à l'autre, sans jamais être cités mot pour mot.

| Ennemi | Personnalité |
|---|---|
| Troll des cavernes | Brutal et primaire — ne parle jamais, grogne et rugit, frappe avec une force bestiale ; encaisse les premiers coups sans broncher, puis entre dans une rage aveugle quand sérieusement blessé |
| Gobelin éclaireur | Rapide et narquois — ricane et provoque en langage gutturral, cherche à esquiver plutôt qu'encaisser ; devient fuyant et désespéré quand acculé, peut tenter de supplier |
| Golem de pierre | Silencieux et implacable — aucune émotion, aucune parole, mouvements lents mais inexorables ; indifférent aux blessures légères, mais ses craquelures s'élargissent à mesure qu'il s'affaiblit |
| Bandit des trois chemins | Arrogant et calculateur — provoque verbalement, jauge son adversaire avec un sourire mauvais ; peut feindre la faiblesse ou supplier selon la situation |
| Gardien du pont | Ancien et solennel — ogre colossal à la voix rocailleuse, respecte les règles de son épreuve plus que tout ; combat par devoir, sans haine ni pitié, salue les beaux coups d'un grognement et devient silencieux et méthodique quand sérieusement blessé |
| Doyenne des profondeurs | Ancienne et aveugle — lit le monde par l'ouïe, penche sa tête immense pour écouter chaque geste ; voix douce et lente qui emplit la caverne ; garde le trésor par devoir de mémoire, sans colère, honore ceux qui écoutent le monde ; d'une précision effrayante quand sérieusement blessée |
| Dernier Archiviste | Érudit et las — spectre digne du dernier maître d'un ordre effacé par les siècles, voix posée, cite les préceptes de son ordre ; combat par serment, sans haine, avec la précision d'un maître d'armes qui a eu des siècles pour s'exercer ; d'une froideur cinglante quand sérieusement blessé |
| Fossoyeur pendu | Muet et méthodique — revenant qui continue sa besogne comme si la mort n'était qu'un contretemps ; ne parle jamais, souffle rauque par sa gorge broyée ; frappe avec la régularité d'un homme qui creuse ; ignore la douleur mais protège d'instinct la corde qui pend à son cou (tell du finisher) |
| Goule du charnier | Affamée et rampante — glousse et renifle, tourne autour de sa proie par crochets brusques, s'enhardit dès que la proie saigne ; couarde face au sacré : recule en sifflant, ses chairs fument à l'approche de l'eau bénite du bénitier (tell du finisher) |
| Dame de la Veillée | Douce et funèbre — dernière âme de Morteroche, voix grave et lointaine, combat par devoir de veilleuse, sans haine ni cruauté ; son voile ne cache aucun corps et n'offre aucune prise (tell d'inébranlabilité — boss) ; d'un calme glaçant quand sérieusement blessée, les cierges se couchent autour d'elle |
| Écorché errant | Informe et gémissant — un chœur de soldats morts gémit par ses bouches multiples ; frappe par paquets de masse morte, sans technique ; les coups s'enfoncent dans ses chairs molles sans le ralentir ; se recroqueville pour protéger les coutures de fil noir qui le retiennent (tell du finisher) |
| Charognard des fosses | Vorace et jaloux — défend son garde-manger, grogne la gueule pleine, charge par saccades pesantes ; ses graisses étouffent les flammes et amortissent les chocs ; garde sa panse distendue haute et hors d'atteinte, tournée loin des pointes (tell du finisher) |
| Panseuse des morts | Lasse et digne — chirurgienne des deux armées restée vingt ans au chevet du val, voix douce et fatiguée, combat par serment envers ses morts, avec l'économie de gestes d'une praticienne ; son tablier raidi de sang dévie les lames comme une cuirasse, elle n'est cousue nulle part (tell d'inébranlabilité — boss) ; d'une précision chirurgicale quand sérieusement blessée |

Un ennemi peut être fixé par une scène de combat (`enemy_key`) ou tiré au hasard si absent (`bestiaire.make_enemy`). Seuls PV et nom sont visibles par le joueur ; endurance/magie/force/faiblesse/personnalité restent internes (la personnalité se découvre par l'observation des comportements narratifs, jamais par un affichage explicite). Un même ennemi peut réapparaître dans plusieurs scénarios ou plusieurs scènes d'un même scénario avec un `intro_override` différent — pas besoin de dupliquer sa fiche.

### 1.9bis Scénarios disponibles

Chaque scénario a un début (`narration`), un déroulé avec au moins un embranchement qui diverge réellement selon l'issue, et une fin (`narration` d'épilogue, puis `END_VICTORY`).

**Documentation par scénario** : chaque scénario a un fichier de référence dans `docs/scenarios/<clé>.md` (schéma du graphe, détail des scènes et transitions, objets, embranchements) — **à mettre à jour à chaque modification du scénario dans `scenario.py`**, et à créer pour tout nouveau scénario. Le tableau ci-dessous reste le résumé ; le détail vit dans ces fichiers.

| Scénario | Chemin | Embranchement | Ennemi final |
|---|---|---|---|
| `les_cavernes_oubliees` | intro → éboulement → Gobelin → **fouille de la dépouille** → repos → corridor piégé → **coffre scellé (énigme à clé)** → **Troll** → salle du trésor → **épreuve de la Doyenne (énigme à 3 essais)** → épilogue (sagesse ou combat) | `eboulement` : REUSSITE/PARTIEL → `gobelin` direct (le gobelin surgit du passage tout juste dégagé, `intro_override` ancré au même lieu que l'éboulement) ; ECHEC → `chemin_parallele` (narration) → `gobelin_embuscade` (même ennemi, arrivée surprise par un passage détourné). Les deux combats mènent (victoire) à `cadavre_gobelin` (énigme, §1.13) : fouiller la dépouille donne la **petite clé rouillée** ; poursuivre sans fouiller ne la donne pas. `corridor_piege` : pénalité 80 PV (piège potentiellement mortel) — toutes issues mènent à `coffre`, la mort étant gérée par le fallback `END_DEFEAT` sur PV ≤ 0 (§1.1bis). `coffre` (énigme) : trois déclencheurs — ouvrir la serrure avec la clé (requiert `cle_rouillee`, donne l'arme arcanique) → `troll` ; forcer/briser le coffre ou la rune → `troll_embuscade` (le vacarme réveille le troll) ; rebrousser chemin → `retour_cadavre` (narration) → `cadavre_gobelin_retour` (seconde instance de la fouille, mêmes déclencheurs mais transitions vers `retour_coffre` → `coffre`) — le joueur arrivé au coffre sans la clé peut donc revenir la chercher. Après le troll : `salle_du_tresor` (narration) → `epreuve_de_la_doyenne` (énigme, réponse : **l'écho** — indice semé dans tout le décor). Bonne réponse → `epilogue_sagesse` (la Doyenne révèle la **faille du golem** — secret de bestiaire) ; 3 échecs (`ECHEC_FINAL`) ou `defier` → `doyenne_combat` (boss 180 PV) → `epilogue_combat` | Doyenne des profondeurs (évitable) |
| `lantre_du_golem` | intro → couloir effondré → **porte scellée (énigme à deux voies)** → **Golem** → sanctuaire → **épreuve de l'Archiviste (énigme à 3 essais)** → épilogue (sagesse ou combat) | `porte` (énigme, sans limite d'essais) : `actionner_mecanisme` (méthode) → `golem` normal ; `forcer` → `golem_embuscade` (le fracas alerte le temple) ; no_match → on reste sur la scène. Après le golem : `sanctuaire` (narration, la crypte aux noms polis) → `epreuve_de_larchiviste` (énigme, réponse : **le temps** — indice semé dans tout le décor rongé du temple). Bonne réponse → `epilogue_sagesse` (aucun secret de bestiaire — retour utilisateur 2026-07-15) ; 3 échecs (`ECHEC_FINAL`) ou `defier` → `archiviste_combat` (boss 190 PV, spectre) → `epilogue_combat` | Dernier Archiviste (évitable) |
| `lembuscade_du_pont` | intro → pont fragile → Bandit → **épreuve du gardien (énigme à 3 essais)** → épilogue (sagesse ou combat) | Le bandit reste l'ennemi intermédiaire ; au bout du pont, le **Gardien du pont** (ogre ancien, boss) pose une énigme (réponse : le torrent sous le pont — l'indice est dans le décor). Bonne réponse → `epilogue_sagesse` (passage sans combat) ; 3 mauvaises réponses (`max_attempts`, issue `ECHEC_FINAL`) ou le défier (`defier`) → `gardien_combat` (boss 200 PV) → `epilogue_combat` | Gardien du pont (évitable) |
| `les_brumes_de_morteroche` | **(horreur)** intro → grand-rue → **Fossoyeur pendu** → fouille de la dépouille → repos → **porte de la chapelle (énigme à clé)** → **Goule du charnier** → nef → **épreuve de la Veilleuse (énigme à 3 essais)** → épilogue (sagesse ou combat) | `grand_rue` : REUSSITE/PARTIEL → `fossoyeur` ; ECHEC → `ruelles` → `fossoyeur_embuscade`. Fouiller la dépouille donne la **lourde clé de fer noir** (`cle_chapelle`). `porte_chapelle` (énigme) : ouvrir avec la clé → `goule` ; forcer → `goule_embuscade` ; rebrousser chemin → boucle de retour vers la dépouille (patron du coffre des cavernes). Après la goule : `nef` (narration, les morts sans blessure) → `epreuve_de_la_veilleuse` (énigme, réponse : **la peur** — indice semé dans tout le décor : portes griffées de l'intérieur, journal « nos cœurs cèdent », visages figés d'effroi). Bonne réponse → `epilogue_sagesse` (aucun secret de bestiaire) ; 3 échecs (`ECHEC_FINAL`) ou `defier` → `veilleuse_combat` (boss 185 PV) → `epilogue_combat` | Dame de la Veillée (évitable) |
| `le_val_des_ecorches` | **(gore)** intro → champ d'ossements → **Écorché errant** → fouille de l'amas → repos → **porte du fortin (énigme à clé)** → **Charognard des fosses** → salle des blessés → **épreuve de la Panseuse (énigme à 3 essais)** → épilogue (sagesse ou combat) | `champ_dossements` : REUSSITE/PARTIEL → `ecorche` ; ECHEC → `fondriere` → `ecorche_embuscade`. Fouiller l'amas donne la **clé de fer de l'officier** (`cle_fortin`). `porte_fortin` (énigme) : ouvrir avec la clé → `charognard` ; forcer → `charognard_embuscade` ; rebrousser chemin → boucle de retour vers la dépouille. Après le charognard : `salle_des_blesses` (narration, les morts recousus, le sol gorgé de sang) → `epreuve_de_la_panseuse` (énigme, réponse : **le sang** — indice semé dans tout le décor : terre rouge « qui boit encore », ruisseau rouge, sol jamais séché). Bonne réponse → `epilogue_sagesse` (le bûcher du val s'allume à deux — aucun secret de bestiaire) ; 3 échecs (`ECHEC_FINAL`) ou `defier` → `panseuse_combat` (boss 195 PV) → `epilogue_combat` | Panseuse des morts (évitable) |
| `la_ruse_du_gobelin` | intro → piste forestière → **Gobelin voleur** → épilogue | `piste_forestiere` : REUSSITE/PARTIEL → `confrontation` (face à face) ; ECHEC → `confrontation_surprise` (le gobelin attaque le premier) | Gobelin éclaireur |

Ajouter un scénario ou un embranchement = ajouter/relier des entrées dans `SCENARIOS` (`scenario.py`) — aucun changement de code n'est nécessaire.

### 1.10 Déclencheurs de fin de scène (`next_scene_trigger`, calculé en Python)

| Valeur | Condition |
|---|---|
| `defeat` | PV joueur ≤ 0 |
| `victory` | PV ennemi ≤ 0 |
| `flee` | Catégorie `FLEE` avec résultat `REUSSITE` ou `PARTIEL` |
| `none` | Le combat continue |

### 1.11 Contrats JSON stricts (LLM → code) — deux appels pour le combat

Le LLM ne peut **jamais** répondre en texte libre. Le combat se déroule en **deux appels LLM distincts** (classification puis narration), afin que la narration soit toujours cohérente avec le résultat mécanique réellement calculé.

**Combat — appel 1 : classification** (`classify_combat_action`) :

```json
{
  "action_category": "ATTACK | DEFEND | FLEE | USE_ITEM | USE_POTION | TALK | INVALID_ACTION",
  "roll_outcome": "REUSSITE | PARTIEL | ECHEC",
  "intensity": "FAIBLE | MOYEN | FORT",
  "resource_type": "ENDURANCE | MAGIE | AUCUN"
}
```

Le code applique immédiatement `combat.resolve_action()` sur ce résultat et calcule les dégâts réels, l'état des PV, et le déclencheur de fin (`victory` / `defeat` / `flee` / `none`).

**Combat — appel 2 : narration** (`generate_combat_narrative`) — reçoit le contexte mécanique calculé via `build_resolution_context()` injecté dans le message utilisateur :

```json
{
  "narrative": "texte immersif en français, 2-4 phrases, strictement cohérent avec le résultat mécanique (mort si victory, chute si defeat, etc.)"
}
```

Le contexte injecté par `build_resolution_context()` contient, dans l'ordre :
- La **personnalité** de l'ennemi (cadre d'interprétation de tous les faits qui suivent)
- La **sévérité qualitative du coup** infligé (égratignure / modéré / sévère / dévastateur / quasi fatal), calculée en % des PV max de l'ennemi
- L'**état de santé de l'ennemi** après le coup (en pleine forme / blessé / affaibli / agonisant)
- L'**état de santé du joueur** après le tour (en forme / blessé / affaibli / état critique)
- L'**issue du tour** (victory / defeat / flee / combat en cours)

Ces données permettent au LLM de calibrer l'intensité dramatique (une égratignure ≠ un coup quasi fatal), le ton (un ennemi agonisant se bat différemment d'un ennemi en pleine forme), et le comportement de l'ennemi (cohérent avec sa personnalité). Le contexte mécanique n'est pas stocké dans l'historique de conversation — seule la narration finale y figure.

**Narratif** (`resolve_narrative_action`, scènes `narrative`) — inchangé, un seul appel :

```json
{
  "narrative": "texte immersif en français, 2-4 phrases",
  "roll_outcome": "REUSSITE | PARTIEL | ECHEC"
}
```

**Énigme — appel 1 : matching** (`match_puzzle_trigger`, scènes `enigme`) — le schéma est construit **dynamiquement** à partir des déclencheurs de la scène (l'enum ne contient que les ids existants + `AUCUN`, le LLM ne peut structurellement rien répondre d'autre) :

```json
{
  "matched_trigger": "<id d'un déclencheur de la scène> | AUCUN"
}
```

Seul cet appel voit la liste des déclencheurs (`[DECLENCHEURS]` dans le message utilisateur). Le code applique ensuite `resolve_puzzle()` : vérification des objets requis, ajout d'objet à l'inventaire, décision `success` / `missing_item` / `no_match`.

**Énigme — appel 2 : narration** (`generate_puzzle_narrative`) — reçoit `[SITUATION]`, `[ACTION DU JOUEUR]` et le `[RESULTAT MECANIQUE]` calculé, mais **jamais la liste des déclencheurs** — la solution ne peut donc pas fuir dans la narration (principe anti-fuite, §1.13) :

```json
{
  "narrative": "texte immersif en français, 2-4 phrases, cohérent avec le résultat mécanique, sans jamais révéler la solution en cas d'échec"
}
```

Le code seul détient et modifie l'état réel des jauges — jamais le LLM. Les forces/faiblesses de l'ennemi ne sont jamais envoyées au LLM (ni dans le prompt système, ni dans l'état de tour, ni dans le contexte mécanique injecté).

### 1.12 Architecture technique

- `llm_providers.py` : couche d'abstraction (`LLMProvider` ABC), un provider par fournisseur (`AnthropicProvider`, `OpenAIProvider`, `GeminiProvider`, `GroqProvider`, `OllamaProvider`). Chaque provider factorise l'appel d'outil/function-calling forcé dans `_call_tool()`, utilisée par cinq méthodes publiques : `get_action_classification()` (appel 1 combat, sans narration), `get_action_narrative()` (appel 2 combat, narration informée du résultat mécanique via `_inject_resolution_context`), `get_narrative_response()` (scènes narratives hors combat), `get_puzzle_classification()` (appel 1 énigme, matching sémantique sur schéma dynamique) et `get_puzzle_narrative()` (appel 2 énigme, narration informée du résultat). `build_resolution_context()` construit le texte mécanique injecté dans le message avant l'appel de narration, sans modifier l'historique de conversation.
- `bestiaire.py` : fiches des ennemis (stats + force/faiblesse cachées + personnalité narrative) et fabrique `make_enemy()` — inclut les champs `key` (pour l'image de mort) et `personality` (transmis à `build_resolution_context()` pour guider la narration) dans l'instance.
- `combat.py` : moteur de résolution déterministe (`resolve_action()`) — dégâts, coût en ressource, dégradation d'intensité, contre-attaque, potions, déclencheurs de fin.
- `scenario.py` : scénarios (`SCENARIOS`), graphes de scènes `combat` / `narrative` / `rest` adressées par id, chacune avec ses `transitions` par issue ; expose aussi `END_VICTORY`/`END_DEFEAT`/`END_FLEE`. Ajouter un scénario ou un embranchement ne nécessite aucun changement de code.
- `main.py` : moteur de scénario **console** (`run_scenario`) qui traverse le graphe à partir de `scenario["start"]`, dispatche chaque scène vers `run_combat_scene`, `run_narrative_scene`, `run_rest_scene` ou `run_narration_scene`, résout la transition correspondant à l'issue renvoyée, et s'arrête sur une fin (`END_*`) ou un abandon (`quit`). Expose aussi des fonctions **pures** (sans `print()`/`input()`) réutilisées par l'interface web : `apply_rest`, `apply_narrative_outcome`, `pick_enemy`, `resolve_transition`.
- `app.py` : interface **web** (Flask) — même moteur de jeu que la console, aucune logique de résolution dupliquée. Voir §1.14.
- Sélection du provider via `LLM_PROVIDER` dans `.env` (`anthropic` / `openai` / `gemini` / `groq` / `ollama`), avec **chaîne de replis automatique** `LLM_FALLBACK_PROVIDERS` (liste ordonnée, séparée par des virgules ; l'ancienne `LLM_FALLBACK_PROVIDER` à valeur unique reste acceptée). `get_provider()` enveloppe **toujours** la chaîne dans un `FallbackProvider` (même un provider seul) : quota/crédit épuisé détecté (`is_quota_error`, couvre 429/rate_limit/quota/credit) → bascule sur le suivant, le provider épuisé est **mémorisé** avec un délai de reprise extrait de l'erreur (Retry-After, « try again in 2m30s » Groq, `retryDelay` Gemini ; sinon `LLM_QUOTA_COOLDOWN`, 120 s par défaut) et n'est plus appelé avant l'expiration — puis redevient prioritaire (retour automatique au principal). Tous épuisés → sonde optimiste sur le plus proche de la reprise, et en dernier ressort **`AllProvidersExhaustedError`** au message rédigé pour le joueur (chaque fournisseur et son délai). Interrogation du crédit : `status()` (état connu, gratuit) et `probe()` (appel minimal d'1 token par fournisseur via `ping()` — aucun fournisseur n'expose de solde par API) ; route web `GET /llm-status` (`?probe=1` pour la version active). Les bascules sont annoncées : stdout en console, entrées de journal `notice` (discrètes, italiques) sur le web via `pop_notices()`. Un repli qui ne peut pas s'instancier (clé manquante) est ignoré avec avertissement. Toute erreur non-quota remonte immédiatement sans repli.
- `.env` (clés API réelles + `FLASK_SECRET_KEY`, jamais commité) / `.gitignore` (exclut `.env`, `__pycache__/`, environnements virtuels).

### 1.13 Inventaire et scènes « énigme » déterministes

**Philosophie.** Nouvelle direction de conception (2026-07-13) : mettre le scénario au centre, réduire la place des images, et introduire de vraies énigmes. Le principe retenu résout la tension entre « l'IA jauge librement la crédibilité » (jeu mou, non rejouable) et « déterminisme pur à l'ancienne » (problème du *guess the verb*) : **la solution vit dans le code, le LLM sert d'interface en langage naturel**. Il ne juge jamais si une idée « mérite » de fonctionner — il détermine seulement si l'action du joueur correspond sémantiquement à un déclencheur défini par le scénario, puis romance le résultat calculé par le code. On peut rester bloqué longtemps sur une énigme : c'est voulu, la solution existe et se cherche.

**Inventaire.** Le joueur possède une liste d'objets (`player["inventory"]`, liste d'ids), visible en permanence (console : ligne `[Inventaire]` sur les scènes énigme et à chaque gain ; web : panneau dédié sous les jauges, mis à jour en temps réel). Les objets sont définis dans `scenario.ITEMS` (`id → nom affichable`). Seul le code ajoute ou vérifie des objets — le LLM ne peut ni en inventer, ni en consommer.

**Structure d'une scène `enigme`.** La scène porte une liste de `triggers` ; ses `transitions` sont indexées par les ids de déclencheurs :

```python
{
    "type": "enigme",
    "text": "...",                      # situation affichée au joueur
    "triggers": [
        {
            "id": "ouvrir_avec_cle",     # clé de transition si le déclencheur réussit
            "match": "introduire ou tourner une clé dans la serrure",  # solution canonique (matching sémantique)
            "requires_items": ["cle_rouillee"],   # optionnel : objets requis (vérifiés par le code)
            "gives_item": "arme_arcanique",       # optionnel : objet ajouté à l'inventaire
            "outcome_hint": "...",                # factuel, pour la narration de réussite
            "missing_hint": "...",                # factuel, pour la narration "bonne approche mais objet manquant"
        },
        ...
    ],
    "transitions": {"ouvrir_avec_cle": "troll", ...},
}
```

**Résolution d'une tentative** (`resolve_puzzle()`, `main.py`, fonction pure partagée console/web) :

| Cas | Condition | Effet |
|---|---|---|
| `success` | déclencheur matché **et** `requires_items` satisfaits | applique `gives_item` éventuel, transition = id du déclencheur |
| `missing_item` | déclencheur matché mais objet requis absent | échec, on reste sur la scène (le joueur retente) |
| `no_match` | aucun déclencheur matché (`AUCUN`) | échec sans conséquence, on reste sur la scène |

Idempotence : si `gives_item` désigne un objet déjà possédé (ex : refouiller le cadavre au retour), la tentative réussit quand même mais la narration décrit qu'il n'y a plus rien à prendre (`already_looted`).

**Principe anti-fuite.** Pour matcher, le LLM doit connaître les solutions — elles ne sont donc transmises **qu'à l'appel de classification** (bloc `[DECLENCHEURS]`). L'appel de narration ne reçoit que la situation, l'action du joueur et le résultat mécanique (avec les textes factuels `outcome_hint`/`missing_hint` préparés par le scénario) : la narration d'un échec ne peut structurellement pas révéler la solution. Même patron deux appels que le combat (§1.11).

**Échecs sans coût, blocage assumé.** Une tentative ratée d'énigme ne coûte ni PV ni ressource (contrairement aux scènes `narrative`) : la friction vient de la recherche de la bonne action, pas d'une usure. Des indices gradués selon le compteur de tentatives sont envisagés mais hors périmètre à ce stade.

**Réponses personnalisées (`riddle_master`, optionnel).** Champ de scène décrivant le personnage qui pose l'épreuve (apparence, voix, caractère). S'il est présent, la narration d'un `no_match` ne se contente plus d'une description sobre de la tentative : le personnage **répond en personne à la proposition précise du joueur** — ce qu'elle lui évoque, en quoi elle ne satisfait pas les termes de son énigme. Il est autorisé à reprendre et confronter **les mots déjà énoncés** de l'énigme (l'énoncé est public, dans le `text` de la scène), mais jamais à apporter un élément nouveau : le principe anti-fuite tient toujours, la consigne l'interdit explicitement (« aucun indice qui ne figure pas déjà dans l'énoncé »). Si l'action du joueur n'est pas une proposition de réponse (comportement hors-sujet), le personnage y réagit selon son caractère. Le champ est aussi transmis en cas de **réussite** (le personnage réagit à la formulation exacte du joueur avant la suite) et sur la **dernière tentative** (il répond à la proposition, puis `failure_hint` décrit la conséquence). Sans ce champ, la narration d'échec reste sobre et impersonnelle (cas des énigmes sans PNJ : coffre, fouille…). Transporté par `apply_puzzle_attempt()` dans le résumé mécanique, consignes construites dans `build_puzzle_context()` (`main.py`). Premier usage : le gardien du pont.

**Essais limités (`max_attempts`, optionnel).** Alternative au blocage infini pour les épreuves du type « trois essais, sinon… » (ex : la question d'un personnage). Chaque tentative ratée (`no_match` ou `missing_item`) incrémente un compteur (`apply_puzzle_attempt()`, `main.py` — console : variable locale ; web : `session["puzzle_attempts"]`, remis à zéro par `enter_scene`). Une fois les essais épuisés, l'issue devient **`ECHEC_FINAL`** (constante `ENIGME_ECHEC_FINAL` de `scenario.py`, clé de transition réservée — jamais un id de déclencheur, en MAJUSCULES pour s'en distinguer) que la scène doit déclarer dans ses `transitions`. Deux champs de scène accompagnent la narration : `no_match_hint` (réaction du personnage à une mauvaise réponse) et `failure_hint` (ce qui se produit à l'épuisement des essais). Le nombre d'essais restants est affiché au joueur (« Essais restants : N ») et transmis à la narration (« fais sentir que la marge se réduit, sans révéler la solution »). Premier usage : l'épreuve du gardien du pont (`lembuscade_du_pont`).

### 1.14 Interface web (Flask) — journal de partie et fiche latérale

`app.py` sert une interface « **table de jeu** » centrée sur la narration : un **journal de partie** où toute l'histoire s'accumule comme un livre qui s'écrit — les scènes passées restent lisibles en défilant vers le haut (estompées), la narration en cours est mise en valeur (liseré doré + fondu d'apparition) — et une **fiche latérale permanente** (titre du scénario, jauges, inventaire, ennemi en combat, bouton Quitter). Rendu serveur au chargement, puis mises à jour AJAX.

| Route | Rôle |
|---|---|
| `GET /` | Menu : liste les scénarios (`SCENARIOS`), avec la vignette et le texte de leur scène de départ, et un bouton "Jouer" par scénario. |
| `POST /start/<scenario_key>` | Initialise une nouvelle partie dans la session (joueur, scène de départ, `game_id`) et redirige vers `/play`. |
| `GET /play` | Rendu complet de la page (journal amorcé + fiche) — au premier chargement ou à un rafraîchissement. |
| `POST /play` | Appelée en `fetch()` par le JS à chaque soumission. Répond en **JSON** : `{"entries": [fragments HTML à AJOUTER au journal], "panel": fragment de la fiche latérale, "form": "action"\|"continue"}` — ou `{"redirect": url}` en fin de partie (le client purge alors le journal sauvegardé). |
| `GET /end` | Affiche le message de fin (victoire/défaite/fuite) et un lien vers le menu. |
| `POST /quit` | Abandonne la partie en cours (formulaire classique, pas d'AJAX), retour au menu. |

**État de la partie** : dans la session Flask (cookie signé via `FLASK_SECRET_KEY`) — `scenario_key`, `current_scene_id`, `player`, `enemy`, `messages`, `last_turn`, `puzzle_attempts`, `game_id`. **Le journal, lui, vit côté client** (DOM + `sessionStorage`, clé `ata-journal-<game_id>`) : le cookie de session est limité à ~4 Ko et ne peut pas porter l'historique complet. Le JS **ajoute** les entrées reçues au journal (il ne remplace plus l'écran) et le sauvegarde après chaque tour ; un rafraîchissement le restaure depuis `sessionStorage`, et à défaut le serveur amorce le journal avec la scène courante + le dernier résultat en attente (`last_turn`). Le `game_id` (uuid généré par `/start`) garantit qu'une nouvelle partie ne réaffiche jamais le journal de la précédente.

**Types d'entrées du journal** (`templates/_entry.html`) : `scene` (texte d'ouverture d'une scène) et `narration` (Maître du Jeu) — la **dernière** de ces deux catégories porte la classe `.current` (pleine couleur, liseré doré, fondu ; le reste est estompé et légèrement réduit) ; `action` (l'action du joueur, restituée « `> …` » en italique, comme les choix d'un livre-jeu) ; `result` (lignes mécaniques : jet, dégâts, `+ Objet`, essais restants — colorées reward/penalty) ; `image` (illustrations) ; `divider` (séparateur ◆ entre deux scènes) ; `notice` (annonce système discrète en italique — bascule de fournisseur LLM, quota épuisé — restituée via `llm_notice_entries()`/`pop_notices()`) ; `error` (erreur LLM — éphémère, non stockée dans `last_turn` ; en combat, le message utilisateur est retiré de l'historique en cas d'erreur, comme en console).

**Flux en deux temps** : inchangé sur le fond — une soumission calcule le résultat d'un tour et l'ajoute au journal sans avancer ; quand le tour est terminal, la soumission suivante (bouton « Continuer ») déclenche la transition et ajoute l'ouverture de la scène suivante. `current_form_mode()` décide du formulaire : champ + « Valider » (`action`) ou bouton « Continuer » seul (`continue` — le champ est masqué et son `required` levé). `narration`/`rest` n'ont que « Continuer ».

**Images (direction « peu d'images », précisée le 2026-07-15)** : **trois planches par scénario**, insérées comme des **entrées du journal** (des planches dans le livre, pleine largeur) — l'**intro épique HD** (vignette du menu + première entrée du journal, seule image servie en haute définition), une image de **réussite** (scène d'épilogue — `lembuscade_du_pont` en a deux) et une image de **mort** (`<scenario>/mort.png`, affichée à la défaite, ancrée dans le décor du scénario). Ce jeu remplace les images de fin de combat par ennemi (`enemies/<key>_mort.png`, `hero_mort.png`) : une victoire de combat en cours de scénario n'est plus illustrée. Toutes passent par `static_url_if_exists()` : une image absente n'affiche simplement rien — aucun scénario n'est obligé d'être illustré. Les prompts (13 images, génération Nano Banana) sont dans `image_prompts.md` — style **peinture numérique épique façon couvertures D&D** : le pixel art est abandonné, toutes les planches existantes sont à régénérer. **État d'implémentation** : l'intro s'affiche déjà ; l'affichage réussite/mort par scénario (et le retrait des images par ennemi) reste à brancher dans `app.py` — au TODO.

**Thème « grimoire arcanique » (2026-07-15)** : refonte purement visuelle de `style.css` (mêmes classes, même layout, même contrat JS) — nuit d'encre bleutée, or ancien, magie **violette** luminescente (jauges avec dégradé + lueur), titres en petites capitales, **lettrine enluminée** sur la narration courante (s'éteint quand `markCurrent` retire `.current`), séparateur ◆ entre filets dorés, cadres d'images à double liseré d'or (fin du rendu `pixelated`), panneau ennemi cerclé de braise. Hiérarchie : passé lavande éteinte (#767093), narration vivante ivoire (#f2ecdb). Vérifié en Chrome headless. Détail au journal du 2026-07-15.

**Mise en page** : `.scene-page` en `100vh` sans défilement de page ; grille deux colonnes (journal extensible + fiche de 260 px), **seul le journal défile** (défilement automatique en bas à chaque ajout). En dessous de 860 px de large : une seule colonne, fiche compacte au-dessus du journal.

**Client (`scene.html`)** : le garde-fou « capturer `FormData` AVANT de désactiver les champs » est conservé (incident du 2026-07-10) ; pendant l'appel, le bouton affiche « Le Maître du Jeu réfléchit... ».

### 1.15 Simplifications connues (non demandées à ce stade)

- Les potions sont utilisables sans limite de quantité (elles ne passent pas par l'inventaire).
- Les objets de l'inventaire (§1.13) ne sont pas encore exploités en combat (le LLM de combat ne connaît pas l'inventaire) ; l'arme arcanique du coffre reste un indice narratif, pas un bonus codé.
- Pas de retour en arrière **libre** dans le graphe — un retour se construit explicitement avec des scènes dédiées (ex : `retour_cadavre`/`cadavre_gobelin_retour`/`retour_coffre` dans `les_cavernes_oubliees`).
- Une scène narrative ne permet qu'une seule tentative (les scènes `enigme`, elles, bouclent jusqu'à un déclencheur réussi).
- Pas encore d'indices gradués sur les énigmes (compteur de tentatives envisagé, §1.13).
- Session web stockée dans un cookie signé (pas de stockage serveur) — suffisant pour un prototype local, mais une conversation de combat très longue pourrait approcher la limite de taille d'un cookie ; à surveiller si les scénarios s'allongent encore.
- Pas de vraie authentification/multi-joueur sur l'interface web — une session = une partie, prévu pour un usage local mono-utilisateur.

---

## 2. Journal chronologique des modifications

### 2026-07-04 — Conception initiale
- Définition du concept : jeu de rôle textuel, LLM en Maître du Jeu, classificateur d'intention strict.
- Catégories d'action définies : `ATTACK, DEFEND, FLEE, USE_ITEM, TALK, INVALID_ACTION`.
- Prototype créé dans `~/Documents/ai-text-adventure/` : `llm_providers.py` (Anthropic + OpenAI), `main.py` (boucle console), `requirements.txt`, `.env.example`.
- **Version initiale** : le LLM calculait lui-même `player_hp`/`enemy_hp` (dégâts 5–25 points) et `next_scene_trigger`. Limite identifiée dès le départ : peu fiable, PV pouvant dériver.

### 2026-07-04 — Ajout du provider Gemini
- `GeminiProvider` ajouté suivant le même pattern (function calling forcé, `mode="ANY"`).
- `google-genai` ajouté à `requirements.txt`.
- `.env` étendu avec `GEMINI_API_KEY` / `GEMINI_MODEL`.

### 2026-07-04 — Sécurisation des secrets
- Création de `.gitignore` (`.env`, `__pycache__/`, environnements virtuels) suite à la présence d'une clé API à l'apparence réelle dans `.env.example`.

### 2026-07-06 — Refonte du calcul de dégâts : introduction de l'intensité
- **Problème soulevé** : chaque action ne devrait pas infliger les mêmes dégâts avec la même force.
- **Décision** : le LLM ne calcule plus de PV du tout. Il évalue à la place une `intensity` (FAIBLE/MOYEN/FORT), qualitative. Le code applique une formule déterministe (`resolve_action` dans `main.py`) à partir de tables de dégâts de base par catégorie + multiplicateur d'intensité.
- Schéma JSON modifié : suppression de `player_hp`, `enemy_hp`, `next_scene_trigger` (déplacés côté code) ; ajout de `intensity`.

### 2026-07-06 — Refonte du jet de réussite : `roll_success` → `roll_outcome`
- **Problème soulevé** : un jet réussi (`roll_success = true`) infligeait quand même des dégâts au joueur sans explication — la contre-attaque ennemie était inconditionnelle, ce qui cassait l'intuition du joueur.
- **Décision** : remplacement du booléen `roll_success` par un résultat à trois issues `roll_outcome` (`REUSSITE` / `PARTIEL` / `ECHEC`), avec des conséquences distinctes par catégorie d'action (voir §1.5).
- Schéma JSON, prompt système et `resolve_action()` mis à jour en conséquence.

### 2026-07-06 — Création de ce journal
- Mise en place de `REGLES_JEU.md` pour tracer les règles et leur évolution en vue du cahier de règles final.

### 2026-07-06 — Bestiaire, jauges d'endurance/magie, forces/faiblesses cachées
- **Demande** : chaque ennemi doit avoir ses propres PV/magie/endurance et des forces/faiblesses cachées ; les actions du joueur doivent consommer endurance ou magie selon leur complexité ; les forces/faiblesses doivent moduler les dégâts ; des potions doivent restaurer endurance/magie et peuvent rater ; objectif d'équilibrage explicite : un troll tuable en un coup si tout est parfait, en ~3 coups normalement, avec un vrai risque de mort en cas d'enchaînement malchanceux — le tout sans rendre les combats longs/lassants.
- **Décision de conception** : les dégâts infligés à un ennemi sont désormais un **pourcentage de ses PV max** (et non une valeur absolue) modulé par l'intensité, le résultat du jet, et un facteur ×1.7 (faiblesse touchée) / ×0.5 (force touchée) — ce choix auto-équilibre le bestiaire quel que soit le total de PV d'un ennemi, sans tables de dégâts par créature.
- **Décision de conception** : `intensity` pilote désormais *aussi* le coût en ressource (plus l'action est puissante, plus elle coûte cher), au lieu d'un champ dédié séparé — évite la redondance dans le schéma JSON. Nouveau champ `resource_type` (ENDURANCE/MAGIE/AUCUN) indique quelle jauge est sollicitée (ou restaurée, pour `USE_POTION`).
- **Décision de conception** : si la jauge est insuffisante pour l'intensité demandée, l'action est dégradée à l'intensité la plus haute finançable plutôt que bloquée — en cas d'épuisement total, l'action échoue automatiquement (`ECHEC` forcé).
- **Décision de conception** : la contre-attaque ennemie puise dans l'endurance/la magie de l'ennemi et faiblit à mesure qu'il se fatigue (avec un plancher) — crée un rythme naturel qui empêche les combats de trop s'éterniser, sans logique de scripting complexe côté ennemi.
- Nouvelle catégorie d'action `USE_POTION` (action à part entière, peut échouer via `roll_outcome`).
- Nouveaux fichiers : `bestiaire.py` (3 ennemis : Troll des cavernes, Gobelin éclaireur, Golem de pierre) et `combat.py` (moteur de résolution extrait de `main.py`, qui grossissait trop pour rester dans un seul fichier).
- Schéma JSON et prompt système mis à jour (`llm_providers.py`) : ajout de `resource_type`, extension d'`intensity`, ajout de la catégorie `USE_POTION`. Les forces/faiblesses des ennemis ne sont **jamais** envoyées au LLM.
- Calibrage vérifié par simulation directe (`combat.resolve_action` sans LLM) : un coup `FORT` sur la faiblesse d'un troll (150 PV) avec `REUSSITE` a infligé 143 dégâts en test — conforme à l'objectif "quasi one-shot si tout est parfait".

### 2026-07-06 — Scénarios et scènes réutilisables
- **Problème soulevé** : un seul combat puis fin de partie ne suffit pas à faire un jeu ; il faut un déroulé/scénario. Question posée : se rapprocher d'un système façon Donjons & Dragons ?
- **Décision** : ne pas viser un D&D complet (fiches de personnage, classes, inventaire, niveaux — un projet bien plus large), mais une structure de **scénario linéaire à scènes réutilisables** (combat / narrative / repos), pensée pour grossir progressivement sans réécrire le moteur à chaque ajout — objectif explicite du projet : "concevoir avec des briques réutilisables".
- Nouveau fichier `scenario.py` : `SCENARIOS`, un dict de scénarios, chacun une liste ordonnée de scènes typées. Deux scénarios de démonstration : `les_cavernes_oubliees` (narrative → combat Gobelin → repos → narrative → combat Troll) et `lantre_du_golem` (narrative → combat Golem), prouvant que les mêmes briques se recombinent pour des scénarios courts ou longs.
- Scène `narrative` : introduit une **résolution LLM allégée**, distincte du combat — nouveau contrat JSON `resolve_narrative_action` (juste `narrative` + `roll_outcome`, sans notion de dégâts/ressource puisqu'il n'y a pas de combat). Récompense (`reward`) sur `REUSSITE`, pénalité en PV (`penalty`) sur `ECHEC`, les deux à moitié sur `PARTIEL` — cohérent avec la philosophie du combat où `PARTIEL` touche les deux camps.
- Scène `rest` : entièrement déterministe (aucun appel LLM), restaure une fraction des jauges max — sert aussi de respiration de rythme entre deux combats.
- `llm_providers.py` restructuré : chaque provider factorise l'appel d'outil forcé dans une méthode privée `_call_tool()`, réutilisée par `get_game_response()` (combat) et le nouveau `get_narrative_response()` (narratif) — évite la duplication entre les deux contrats JSON, en ligne avec l'objectif de briques réutilisables.
- `main.py` restructuré en moteur de scénario (`run_scenario`) qui dispatche vers `run_combat_scene` / `run_narrative_scene` / `run_rest_scene` ; la logique de combat proprement dite (`resolve_action`, bestiaire) est inchangée.
- Testé de bout en bout avec un provider factice (sans appel LLM réel) sur les deux scénarios : enchaînement des scènes, épuisement de ressource menant à une défaite, victoire sur un golem — comportements conformes aux règles.

### 2026-07-06 — Deux modes de résolution narrative : `chance` vs `jugement`
- **Problème soulevé** : la scène de la porte (`lantre_du_golem`) réutilisait le même système de résolution que le combat (jet de dé virtuel) — mais ouvrir une porte scellée n'est pas une question de chance : soit la technique employée par le joueur est la bonne, soit elle ne l'est pas. Conflater "juger la pertinence d'une technique" et "simuler un jet de dé" ne faisait pas sens pour ce type d'obstacle.
- **Décision** : les scènes narratives ont désormais un champ optionnel `resolution` (`scenario.py`) : `chance` (défaut, comportement inchangé — jet de dé, l'alea persiste même avec une bonne idée, adapté au danger physique/situation instable) ou `jugement` (nouveau — aucun hasard simulé, le LLM tranche de façon déterministe si la méthode décrite par le joueur est valide pour résoudre CET obstacle précis ; adapté aux énigmes/mécanismes/serrures).
- Les deux modes partagent le même contrat JSON (`resolve_narrative_action`) et le même code de récompense/pénalité — seul le prompt système change (`NARRATIVE_SYSTEM_PROMPT_CHANCE` vs `NARRATIVE_SYSTEM_PROMPT_JUGEMENT` dans `llm_providers.py`), sélectionné par `get_narrative_response(messages, resolution=...)`.
- Application : la scène de la porte (`lantre_du_golem`) et celle du coffre scellé par une rune (`les_cavernes_oubliees`) passent en `jugement` (mécanismes/énigmes).
- Vérifié par simulation directe (provider factice) : chaque scène transmet bien le mode attendu au LLM.

### 2026-07-06 — Uniformisation : toutes les scènes narratives passent en `jugement`
- **Correction demandée** : la scène `eboulement` (`les_cavernes_oubliees`) était restée en `chance` par choix initial (danger physique = aléa justifié même avec une bonne technique) ; l'utilisateur a demandé que toutes les scènes narratives des scénarios existants passent en `jugement`.
- **Effet** : les trois scènes narratives actuelles (`eboulement`, `coffre`, `porte`) sont désormais toutes en `jugement` — aucune scène narrative n'utilise plus le mode `chance` à ce stade. Le mode `chance` reste disponible dans le code (`NARRATIVE_SYSTEM_PROMPT_CHANCE`, `resolution: "chance"`) pour un futur obstacle où le hasard doit légitimement l'emporter sur une bonne technique, mais n'est plus exploité par les scénarios actuels.

### 2026-07-06 — Migration vers un graphe de scènes ("livre dont vous êtes le héros")
- **Problème constaté** : dans `lantre_du_golem`, échouer à ouvrir la porte menait quand même au combat contre le golem, exactement comme en cas de réussite — la scène narrative précédente n'avait aucune influence sur la suite du scénario, ce qui cassait la cohérence (comment le joueur se retrouve-t-il face au golem s'il n'a pas réussi à passer la porte ?).
- **Contexte donné par l'utilisateur** : le projet va évoluer vers un vrai système à embranchements façon "livre dont vous êtes le héros", et une future étape (hors scope actuel) mettra les scènes en image. Ces deux perspectives impliquent que les scènes doivent être adressables par un identifiant stable (pas une position dans une liste), avec des transitions explicites par issue — sinon il aurait fallu remigrer la structure une seconde fois au moment d'ajouter les embranchements ou les illustrations.
- **Décision** : `scenario.py` passe d'une **liste ordonnée de scènes** à un **graphe de scènes identifiées par id**. Chaque scène déclare son propre dict `transitions` (`{issue: id_scene_suivante}`). Trois fins de scénario globales et réutilisables (`END_VICTORY`, `END_DEFEAT`, `END_FLEE`) remplacent les anciens arrêts codés en dur dans la boucle.
- **Décision** : l'issue `"defeat"` n'a pas besoin d'être déclarée explicitement sur chaque scène — si absente des `transitions`, le moteur (`main.py::run_scenario`) applique `END_DEFEAT` par défaut. Réduit la répétition sans perdre la possibilité de la surcharger plus tard (ex: un "vaincu mais secouru" narratif).
- **Décision** : ajout d'un champ `image: None` (réservé) sur chaque scène — prépare la future surcouche graphique sans aucun impact sur la logique actuelle ; l'adressage par id est justement ce qui rend cette extension possible sans nouvelle migration.
- **Application concrète** : la scène `porte` (`lantre_du_golem`) mène maintenant vers deux scènes de combat différentes selon l'issue — `golem` (normal) sur `REUSSITE`/`PARTIEL`, `golem_embuscade` (même ennemi, `intro_override` narratif différent, PV du joueur déjà entamés par la pénalité) sur `ECHEC`. Nouveau champ de scène `intro_override` sur les scènes `combat`, pour rejouer un même ennemi du bestiaire dans un contexte narratif différent sans dupliquer sa fiche.
- `run_combat_scene`/`run_narrative_scene` ne décident plus eux-mêmes de la signification finale d'une issue (ils renvoient l'issue brute : `victory`/`flee`/`REUSSITE`/`PARTIEL`/`ECHEC`/`defeat`/`quit`) — c'est désormais `run_scenario` seul qui résout la transition et affiche le message de fin. Sépare clairement "résultat tactique de la scène" et "conséquence narrative au niveau du scénario".
- Vérifié par simulation directe (provider factice) : un échec forcé sur la scène `porte` route bien vers `golem_embuscade` (et non `golem`) ; une réussite route vers `golem` ; une pénalité narrative mortelle (PV à 0) déclenche bien `END_DEFEAT` via le fallback, sans transition `"defeat"` déclarée explicitement sur la scène.

### 2026-07-06 — Scénarios allongés : de vraies histoires (début / déroulé / fin)
- **Retour utilisateur** : après avoir terminé `lantre_du_golem`, le scénario s'est révélé beaucoup trop court et sans réelle histoire — juste un obstacle puis un combat. Demande explicite : allonger tous les scénarios, leur donner un vrai début/déroulé/fin, enrichir l'existant et créer de nouvelles petites histoires complètes.
- **Nouveau type de scène `narration`** : un pur moment narratif (ouverture, épilogue), sans appel LLM ni jauge modifiée — affiche un texte, attend une touche, transition unique `continue`. Ajouté spécifiquement pour donner un vrai début et une vraie fin à chaque scénario **sans payer le coût d'un appel LLM** là où il n'y a aucune décision du joueur à juger (poser le contexte, clore l'histoire) — cohérent avec l'objectif de rythme rapide déjà établi. `main.py::run_narration_scene` implémente cette brique.
- **`les_cavernes_oubliees` enrichi** (5 → 9 scènes) : ajout d'une scène `intro` (le hook de l'histoire : la légende du trésor), d'un `corridor_piege` (obstacle supplémentaire entre le repos et le coffre) et d'une scène `epilogue` avant la victoire. Le `coffre` gagne un vrai embranchement symétrique à celui de la porte du golem : `ECHEC` mène à `troll_embuscade` (le troll est réveillé en sursaut par l'explosion de la rune) plutôt qu'au combat normal.
- **`lantre_du_golem` enrichi** (2 → 6 scènes) : ajout d'`intro`, d'un `couloir_effondre` (obstacle avant la porte) et d'un `epilogue`.
- **Deux nouveaux scénarios courts** ("petites histoires" demandées explicitement), preuve que les briques existantes suffisent à raconter une histoire complète sans code nouveau :
  - `lembuscade_du_pont` (4 scènes, sans embranchement) : traversée d'un pont fragile, embuscade d'un bandit. Nouvel ennemi `bandit_des_trois_chemins` ajouté au bestiaire (PV 90, faiblesse MAGIE, force ENDURANCE) pour varier le cadre (route/forêt plutôt que grottes/temple).
  - `la_ruse_du_gobelin` (5 scènes, avec embranchement) : traque d'un gobelin voleur en forêt. Réutilise `gobelin_eclaireur` du bestiaire avec un `intro_override` différent (voleur traqué, pas éclaireur en embuscade) — démontre qu'un même ennemi peut servir plusieurs histoires sans dupliquer sa fiche. `piste_forestiere` : `ECHEC` mène à `confrontation_surprise` (le gobelin attaque le premier) plutôt qu'à la confrontation normale.
- **Vérification systématique de l'intégrité du graphe** (script ad hoc) : toutes les transitions de chaque scénario pointent vers un id de scène existant ou une fin valide (`END_*`), et toutes les scènes sont atteignables depuis `start`. Testé de bout en bout (provider factice) sur les 4 scénarios, y compris les branches d'échec (`troll_embuscade`, `confrontation_surprise`) — toutes menaient à une fin cohérente. Un premier test avec un "joueur" factice non-adaptatif (toujours la même ressource) a fini en défaite sur deux scénarios : confirmé comme un effet attendu de la mécanique de forces/faiblesses cachées (taper sur la force d'un ennemi sans jamais varier finit par échouer), pas un bug du nouveau contenu.

### 2026-07-06 — Interface web (Flask) : menu de scénario et images de substitution
- **Demande** : commencer à interfacer le moteur existant avec une interface graphique statique — un menu pour choisir le scénario, et des images vides par scène destinées à être remplacées par de vraies illustrations. Fournir tous les prompts d'image (nanobanana) pour chaque scène de chaque scénario.
- **Décisions validées par l'utilisateur** (questions posées avant de coder) : interface en **Flask + HTML/CSS** (plutôt que Pygame ou Tkinter) ; **prompts fournis pour génération manuelle** par l'utilisateur (pas de génération d'image automatisée via l'API, pour ne pas consommer son quota sans accord explicite) ; format d'image **paysage 16:9**.
- **Refactoring préalable** (`main.py`) : extraction de la logique pure de résolution — `apply_rest`, `apply_narrative_outcome`, `pick_enemy`, `resolve_transition` — auparavant mêlée aux `print()`/`input()` de la boucle console. Nécessaire pour que l'interface web partage exactement le même moteur de jeu que la console, sans dupliquer la logique de résolution (aucune des deux interfaces ne doit pouvoir diverger sur les règles).
- **Nouveau fichier `app.py`** : interface Flask à rendu serveur classique (pas de JS/AJAX), état de partie entièrement dans la session (cookie signé). Routes : `/` (menu), `/start/<scenario_key>`, `/play` (GET affiche, POST traite), `/end`, `/quit`. Voir §1.14 du présent document pour le détail des routes et du flux.
- **Décision de conception** : flux en deux temps pour les scènes `narrative`/`combat` — une soumission calcule et affiche le résultat sans avancer ; la soumission suivante ("Continuer") déclenche la transition. Corrige un défaut identifié en cours de conception : sans ce découpage, le coup final d'un combat (victoire/défaite) aurait fait sauter le joueur directement à la scène suivante sans jamais voir le résultat du dernier tour.
- **Convention d'image** : `scenario.scene_image_path()` résout le chemin de chaque scène (`image` explicite sur la scène, ou `<scenario_key>/<scene_id>.png` par défaut) — utilisée à la fois par `app.py` et par le générateur de placeholders, pour garantir que les deux restent toujours synchronisés sans duplication de la convention de nommage.
- **Nouveau fichier `generate_placeholders.py`** (Pillow) : génère une image de substitution 640×360 par scène (nom de la scène + type, sur fond sombre) dans `static/images/<scenario_key>/<scene_id>.png` — 24 images générées et vérifiées. À ne pas relancer aveuglément une fois une vraie illustration en place (écrase le fichier).
- **Nouveau fichier `image_prompts.md`** : un prompt d'illustration par scène (24 au total), style pixel art 16-bit cohérent sur l'ensemble, cadrage 16:9, en anglais (meilleure qualité de génération), avec le chemin de destination exact pour chaque image.
- **Limite connue** : testé par relecture attentive du code et génération réelle des 24 placeholders (Pillow disponible), mais **pas exécuté en conditions réelles** — Flask n'est pas installé dans cet environnement. À valider par l'utilisateur avec `pip install -r requirements.txt` puis `python app.py`.

### 2026-07-06 — Correction : `FLASK_SECRET_KEY` vide traité comme absent
- **Bug remonté** : `RuntimeError: The session is unavailable because no secret key was set` au lancement, alors qu'une valeur par défaut était pourtant codée dans `app.py`.
- **Cause** : `os.getenv("FLASK_SECRET_KEY", "défaut")` ne retombe sur le défaut que si la variable est **totalement absente** de `.env` — or `.env` contenait `FLASK_SECRET_KEY=` (clé présente, valeur vide). `getenv` renvoyait donc `""`, que Flask traite comme "pas de clé".
- **Correctif** : `os.getenv("FLASK_SECRET_KEY") or "défaut"` — l'opérateur `or` traite aussi bien l'absence que la chaîne vide comme "non défini".

### 2026-07-06 — Interface web, itération UX : AJAX, indicateur de réflexion, mise en page à l'écran
- **Demande** : soumission au clavier (Entrée) sans cliquer sur "Valider" ; tout en POST asynchrone pour éviter le curseur de chargement du navigateur ; un indicateur "réfléchit" pendant l'appel LLM ; saisie bloquée pendant ce temps ; toute l'interface de jeu tient sur un écran 16:10 sans ascenseur. Équilibrage/contenu des scénarios repoussés à plus tard — uniquement de l'UX ici.
- **Entrée clavier** : déjà couverte nativement par un `<form>` à un seul champ texte (Entrée soumet le formulaire) — confirmé en branchant l'écouteur JS sur l'évènement `submit` du formulaire plutôt que sur le clic du bouton, donc aucune touche à gérer séparément.
- **Décision de conception** : `/play` en POST ne renvoie plus une redirection (qui provoquait un rechargement complet de page, donc le curseur de chargement du navigateur) mais du **JSON** — soit `{"redirect": url}` (fin de partie), soit `{"html": "..."}` (fragment de scène à injecter). Le fragment (`templates/_scene_body.html`) est désormais un template à part, inclus une fois par `scene.html` au premier chargement (`GET /play`) et régénéré à l'identique par chaque `POST /play` — aucune duplication de la logique d'affichage entre les deux cas.
- **JS ajouté** (`scene.html`, bloc `scripts`) : intercepte la soumission du formulaire d'action, désactive le champ et le bouton, affiche "Le Maître du Jeu réfléchit..." (classe CSS `.thinking` en plus, curseur `wait`), envoie la requête en `fetch()`, puis remplace le contenu de `#scene-body` par le fragment reçu et réattache les évènements (`setupSceneForm()` rappelée après chaque mise à jour). Un `fetch()` ne déclenche pas le curseur de chargement de navigation du navigateur (contrairement à une soumission de formulaire classique suivie d'une redirection), ce qui répond directement à la demande.
- **Mise en page 16:10 sans ascenseur** : nouvelle classe `.scene-page` (appliquée uniquement sur `scene.html`, pas sur le menu ni la fin de partie qui peuvent rester des pages normales/défilables) — `height: 100vh`, disposition en colonne flexible, aucun défilement de la page elle-même. Seul le panneau de narration (`.narrative-panel`) peut défiler en interne si son contenu dépasse l'espace restant, en filet de sécurité plutôt qu'en usage normal. Image de scène plafonnée à `max-height: 32vh` (au lieu de occuper toute la largeur en 16:9 plein, ce qui aurait pu déborder sur un écran bas).
- **Bonus (non demandé mais trouvé en testant)** : les barres de jauge affichaient `width: 100.0%` (flottant Jinja `|round`) au lieu de `100%` — corrigé en chaînant `|round|int`.
- **Testé réellement cette fois** : `pip` et Flask se sont révélés disponibles dans l'environnement (contrairement à l'itération précédente) — cycle complet testé via le client de test Flask (`app.test_client()`) avec un provider factice : menu → démarrage → scène `narration` (transition immédiate) → scène `narrative` en deux temps (résultat affiché puis confirmation) → scène `combat` multi-tours jusqu'à victoire (deux temps sur le coup final) → épilogue → redirection `/end` → page de fin affichant bien "VICTOIRE FINALE". Aucune anomalie trouvée dans la logique Flask elle-même (une fausse alerte pendant les tests venait d'un script de test qui supposait à tort un nombre de coups fixe pour tuer un ennemi, alors que les dégâts sont volontairement aléatoires — voir §1.8).

### 2026-07-08 — Correctif combat : `INVALID_ACTION` ne laisse plus l'ennemi passif
- **Bug remonté** : face au gobelin, une action passive ("j'attends", "je ne fais rien") — probablement classée `INVALID_ACTION` par le LLM — ne déclenchait aucune riposte. L'ennemi attendait patiemment que le joueur agisse.
- **Cause** : `combat.resolve_action()` traitait `INVALID_ACTION` comme un no-op total (`pass`), hérité de la conception initiale où cette catégorie ne visait que les actions absurdes/hors-contexte (ex: "j'achète du jambon"). Un tour gaspillé — qu'il soit absurde ou simplement passif — ne devrait pourtant jamais immobiliser l'ennemi.
- **Correctif** : `INVALID_ACTION` déclenche désormais la contre-attaque de l'ennemi (aucun coût de ressource, aucun dégât infligé par le joueur — seule la riposte s'applique). Vérifié par appel direct de `resolve_action()`.

### 2026-07-08 — Correctif scénario : un échec à l'éboulement ne doit pas mener au même endroit qu'une réussite
- **Problème remonté** : sur `ECHEC` à la scène `eboulement`, le joueur atterrissait directement dans le combat `gobelin` — exactement comme en cas de réussite. Narrativement incohérent : échouer à franchir un éboulement qui bloque l'entrée de la caverne ne peut pas mener au même endroit (déjà en profondeur, face à un gobelin) que réussir à le franchir.
- **Décision** : nouvelle branche sur `ECHEC` — `chemin_parallele` (scène `narration`, sans appel LLM : le joueur repère une fissure étroite contournant l'éboulement) puis `gobelin_embuscade` (même ennemi que `gobelin`, mais `intro_override` reflétant une arrivée surprise par ce passage détourné, cohérent avec le fait que le joueur a pris un chemin plus risqué). `REUSSITE`/`PARTIEL` restent inchangés (`gobelin` direct). Même pattern que `porte`/`golem_embuscade` déjà en place — pas de nouvelle mécanique, juste une nouvelle combinaison des briques existantes (narration + combat + intro_override).
- `les_cavernes_oubliees` passe ainsi de 9 à 11 scènes.
- `generate_placeholders.py` relancé pour les 2 nouvelles scènes (26 images au total). `image_prompts.md` complété avec les prompts correspondants.
- Vérifié par simulation (intégrité du graphe + parcours AJAX complet forçant l'échec) : `eboulement` en `ECHEC` mène bien à `chemin_parallele` puis `gobelin_embuscade`, jamais directement à `gobelin`.

### 2026-07-08 — Incident : `generate_placeholders.py` a écrasé des illustrations déjà en place
- **Incident** : en relançant `generate_placeholders.py` pour créer les images des deux nouvelles scènes (`chemin_parallele`, `gobelin_embuscade`), le script a écrasé **toutes** les images du dossier `static/images/`, y compris celles que l'utilisateur avait déjà remplacées par de vraies illustrations. Le script écrasait sans condition (`img.save(path)` sur un chemin existant), malgré un avertissement explicite dans son propre docstring de ne pas le relancer aveuglément une fois de l'art en place. Aucune sauvegarde disponible (pas de dépôt git, pas de corbeille, rien à récupérer) — perte de travail confirmée.
- **Correctif** : `generate_placeholders.py` ne crée désormais **que les images manquantes** par défaut — un fichier déjà présent (ancien placeholder ou vraie illustration) n'est jamais touché. Un fichier ne peut être régénéré que via `--force <scene_id> [<scene_id> ...]`, en nommant explicitement la ou les scènes concernées — aucune option pour tout écraser d'un coup, afin qu'une commande lancée sans réfléchir ne puisse plus reproduire l'incident.
- **Leçon retenue** : ne plus jamais relancer un script d'écrasement de masse sur un dossier contenant potentiellement du travail utilisateur, même quand l'intention est de ne créer que quelques fichiers en plus.

### 2026-07-08 — Correctif prompt combat : `INVALID_ACTION` déclenché trop facilement
- **Bug remonté** : des actions de combat réelles et plausibles étaient parfois classées `INVALID_ACTION` par le LLM (provider Gemini configuré, `gemini-2.5-flash`), ce qui — depuis le correctif du même jour sur `combat.py` — inflige désormais une contre-attaque gratuite au joueur à chaque fois.
- **Diagnostic** : testé en direct contre l'API Gemini réelle. Deux causes identifiées :
  1. Le quota gratuit de `gemini-2.5-flash` est très restrictif (**5 requêtes/minute**) — un `429 RESOURCE_EXHAUSTED` a été déclenché en quelques tours de test seulement. Ça ne cause pas directement des `INVALID_ACTION` (une erreur d'API est gérée séparément, affichée comme "Erreur"), mais limite sévèrement le rythme de jeu jouable sur ce modèle.
  2. `gemini-2.5-flash` (modèle "économique"/rapide) suit parfois mal la consigne de classification sur des actions ambiguës ou peu détaillées (ex : hésitation, recul, geste vague) — reproduit en conditions réelles.
- **Correctif** : règle 3 du prompt système (`llm_providers.py`, `SYSTEM_PROMPT`) renforcée — `INVALID_ACTION` est désormais explicitement un dernier recours ; toute action ayant un lien plausible avec la situation (même maladroite, vague ou peu détaillée) doit être classée dans une vraie catégorie avec une intensité faible et/ou un jet raté plutôt qu'en `INVALID_ACTION`. Consigne explicite : "en cas de doute, choisis toujours l'autre catégorie."
- Vérifié en conditions réelles (API Gemini) : les mêmes formulations vagues qui déclenchaient `INVALID_ACTION` avant le correctif sont désormais classées `DEFEND` (catégorie réelle, intensité `FAIBLE`).
- **Point de vigilance non résolu** : le quota gratuit de `gemini-2.5-flash` (5 req/min) reste une contrainte réelle pour jouer confortablement. Si le problème persiste après ce correctif de prompt, envisager de passer `LLM_PROVIDER` sur `anthropic` ou `openai` (modèles plus capables, quotas généralement moins restrictifs) pour comparer.

### 2026-07-08 — Vraie cause du "il dit que je ne fais rien" : quota Gemini journalier épuisé, pas un bug de texte vide
- **Symptôme remonté** : sur l'interface web, deux actions qui fonctionnaient auparavant semblaient être envoyées vides — comme si le système ignorait la saisie du joueur.
- **Diagnostic** : reproduit en conditions réelles (client de test Flask + vraie API Gemini, session injectée directement dans une scène de combat pour économiser le quota). La vraie cause n'a rien à voir avec la saisie : le quota **journalier** gratuit de `gemini-2.5-flash` (`GenerateRequestsPerDayPerProjectPerModel-FreeTier`, 20 requêtes/jour) était épuisé — en bonne partie à cause des tests intensifs faits plus tôt dans la même journée pour diagnostiquer le bug `INVALID_ACTION` précédent. Chaque appel échouait donc avec une erreur 429, mais le message d'erreur affiché était le JSON brut renvoyé par le SDK Google — illisible et non actionnable, donnant l'impression que "rien ne se passe" plutôt qu'une vraie erreur.
- **Correctif** : nouvelle fonction `friendly_error_message()` (`app.py`) — détecte les erreurs de quota/limite de requêtes (mots-clés `429`, `RESOURCE_EXHAUSTED`, `rate_limit`, `quota`, insensible à la casse, couvre les trois fournisseurs sans dépendre de leurs classes d'exception spécifiques) et affiche un message clair et actionnable au joueur au lieu du JSON brut. Les autres erreurs restent affichées telles quelles (utile pour le débogage), préfixées de "Erreur inattendue".
- **Non résolu, hors du contrôle du code** : le quota journalier de Gemini free tier ne se réinitialise qu'après un certain délai (indiqué par l'API,~24h glissantes) — pas de contournement côté code, seule option immédiate : changer `LLM_PROVIDER` dans `.env` vers un autre fournisseur en attendant.

### 2026-07-08 — Clarification abonnement Gemini Pro vs quota API, puis repli automatique entre providers
- **Confusion clarifiée** : l'utilisateur paie un abonnement "Gemini Pro" (app grand public / Google One) et pensait que ça couvrait aussi l'usage de l'API développeur (`generativelanguage.googleapis.com`, utilisée par ce projet). Ce sont deux produits Google distincts avec une facturation séparée — confirmé en testant `gemini-2.5-pro` en direct : `limit: 0` en free tier (encore plus restreint que flash), preuve que la clé API n'a aucun quota payant lié malgré l'abonnement app. Même famille de confusion que Claude Pro / API Anthropic identifiée tout au début du projet.
- **Décision** : plutôt qu'un repli entre modèles Gemini (inutile ici, aucun des deux n'a de quota payant), implémentation d'un **repli entre fournisseurs**. Nouvelle classe `FallbackProvider` (`llm_providers.py`) : enchaîne une liste de providers dans l'ordre, ne bascule sur le suivant QUE si l'échec est une erreur de quota/limite de requêtes (`is_quota_error()`, mots-clés `429`/`RESOURCE_EXHAUSTED`/`rate_limit`/`quota`, partagée avec `app.py::friendly_error_message` pour éviter la duplication) — toute autre erreur (bug réel, clé invalide) remonte immédiatement sans repli, pour ne jamais masquer un vrai problème derrière un faux "quota".
- **Configuration** : nouvelle variable `.env` optionnelle `LLM_FALLBACK_PROVIDER` — si définie, `get_provider()` enveloppe le provider principal (`LLM_PROVIDER`) dans un `FallbackProvider` vers ce second fournisseur. Vide = comportement inchangé (aucun repli). Activée avec `LLM_FALLBACK_PROVIDER=openai` dans `.env` de l'utilisateur.
- **Limite connue de la détection** : `is_quota_error()` fait une recherche de mots-clés dans le texte de l'exception, pas une détection typée par classe d'erreur spécifique à chaque SDK — un message d'erreur non lié au quota qui contiendrait accidentellement le mot "quota" déclencherait un faux positif (repéré en écrivant le test de validation lui-même). Jugé acceptable pour un prototype : les vraies erreurs des SDK Anthropic/OpenAI/Gemini n'utilisent pas ce vocabulaire hors contexte de quota.
- **Testé en conditions réelles** (provider factice pour la logique de bascule + vrai appel API pour le bout en bout) : bascule confirmée sur quota (Gemini épuisé -> tentative OpenAI), non-bascule confirmée sur une vraie erreur simulée (remonte telle quelle). **Découverte en testant** : la clé OpenAI configurée échoue elle aussi actuellement, avec `insufficient_quota` (pas de moyen de paiement/crédits sur ce compte OpenAI — distinct du quota gratuit journalier de Gemini). Aucun des deux fournisseurs configurés n'a de quota utilisable pour l'instant ; il faut qu'au moins un provider ait un vrai accès payant pour que le jeu fonctionne (et pour que le repli ait un fournisseur fonctionnel vers lequel basculer).

### 2026-07-08 — Conteneurisation Docker + provider local Ollama (indépendance vis-à-vis des API payantes)
- **Demande** (Lead Dev/AMOA) : suite aux blocages de quota successifs (Gemini, OpenAI), migrer vers une architecture Docker Compose avec un modèle local via Ollama (`qwen2:1.5b`), pour une indépendance totale vis-à-vis des API externes payantes.
- **Réserve technique signalée avant implémentation** : `qwen2:1.5b` est un très petit modèle (1,5 milliard de paramètres). La mécanique de combat repose entièrement sur un tool-calling forcé avec schéma JSON strict et un jugement qualitatif nuancé (catégorie, intensité, type de ressource, résultat du jet) — une tâche déjà source de mauvaise classification avec `gemini-2.5-flash` (voir l'entrée du 2026-07-08 sur `INVALID_ACTION`). Un modèle 1,5B risque d'être encore moins fiable. Livré tel que spécifié, mais à tester sérieusement avant usage réel ; prévoir une variante Qwen plus grosse (7B+) si la classification part en vrille.
- **`llm_providers.py`** : nouvelle classe `OllamaProvider(OpenAIProvider)` — Ollama expose une API compatible OpenAI, donc `_call_tool()`/`get_game_response()`/`get_narrative_response()` sont hérités tels quels, sans dupliquer la logique de tool-calling. Seul `__init__` diffère : `base_url` pointant vers Ollama (`OLLAMA_BASE_URL`, `http://ollama:11434/v1` sous Docker Compose) et une clé API factice (Ollama n'authentifie pas les requêtes, mais le client OpenAI exige une valeur non vide). Enregistré comme provider `"ollama"` dans `_build_provider()`.
- **`app.py`** : `app.run()` doit désormais lier `host="0.0.0.0"` — indispensable en conteneur (le défaut `127.0.0.1` n'est joignable que depuis l'intérieur du conteneur, malgré le mapping de port dans `docker-compose.yml`). Sans ce correctif, l'app aurait démarré sans erreur mais aurait été totalement injoignable depuis l'hôte.
- **`Dockerfile`** : image `python:3.12-slim`, couche dépendances (`requirements.txt`) séparée du code pour profiter du cache Docker, `EXPOSE 5000`. **`.dockerignore`** : exclut `.venv/`, `__pycache__/` et surtout `.env` (les secrets ne doivent jamais être intégrés dans les couches de l'image — injectés à l'exécution via `env_file` dans `docker-compose.yml`).
- **`docker-compose.yml`** : deux services (`app`, `ollama`). Contraintes strictes respectées — volume nommé `ollama-data:/root/.ollama` (jamais de chemin relatif pour les données persistantes, conformément à la consigne), montage `/etc/localtime:/etc/localtime:ro` sur les deux services. `app` communique avec `ollama` via la résolution DNS interne de Compose (nom de service = nom d'hôte), d'où `OLLAMA_BASE_URL=http://ollama:11434/v1`.
- **`.env`/`.env.example`** : ajout de `OLLAMA_BASE_URL`/`OLLAMA_MODEL`. `LLM_PROVIDER` reste sur `gemini` pour l'instant (pas de bascule automatique vers `ollama` sans validation manuelle du modèle, vu la réserve de fiabilité ci-dessus) — activation par le Lead Dev une fois testé.
- **Procédure de lancement** : `docker compose up -d` puis, au tout premier lancement, `docker compose exec ollama ollama pull qwen2:1.5b` (forme recommandée, cible le service par son nom Compose plutôt que de deviner le nom exact du conteneur — alternative `docker exec -it <nom_conteneur> ollama pull qwen2:1.5b` si besoin, nom du conteneur consultable via `docker ps`).
- **Non testé de bout en bout** : Docker n'est pas disponible dans cet environnement d'exécution — `docker-compose.yml` vérifié uniquement par parsing YAML (structure conforme), pas par un `docker compose up` réel. À valider par l'utilisateur.

### 2026-07-10 — Narration cohérente avec le résultat mécanique : approche deux appels LLM
- **Problème soulevé** : le LLM générait sa narration avant que le code calcule les dégâts réels — il pouvait donc écrire "l'ennemi ne semble pas vouloir tomber" alors que le calcul venait de le tuer, ou inversement décrire une mort alors que l'ennemi avait encore des PV.
- **Cause racine** : dans l'ancien flux, `get_game_response()` demandait au LLM à la fois la classification ET la narration en un seul appel. Le LLM n'avait aucun moyen de connaître le résultat mécanique (calculé uniquement après sa réponse).
- **Décision** : séparation en deux appels distincts par tour de combat.
  1. `get_action_classification()` — le LLM classifie l'action (catégorie, intensité, jet, ressource) sans écrire de narration. Schéma : `{action_category, roll_outcome, intensity, resource_type}`.
  2. `combat.resolve_action()` — le code calcule les dégâts réels, l'état des jauges, et le déclencheur de fin (`victory`/`defeat`/`flee`/`none`).
  3. `get_action_narrative()` — le LLM reçoit le résultat mécanique réel via `build_resolution_context()` injecté dans le message utilisateur et génère une narration strictement cohérente avec ce qui s'est passé. Schéma : `{narrative}`.
- `build_resolution_context()` construit le texte mécanique (issue, dégâts infligés/subis, survie ou mort de l'ennemi) ; `_inject_resolution_context()` l'ajoute au dernier message utilisateur sans modifier l'historique de conversation (le contexte mécanique ne persiste pas entre les tours, seule la narration finale y figure).
- En cas d'échec du premier appel, le message utilisateur est retiré de l'historique et le joueur peut réessayer (état inchangé). En cas d'échec du second appel uniquement (après que `resolve_action()` a muté les jauges), les dégâts sont quand même appliqués et un placeholder narratif s'affiche — le jeu continue sans perte d'état cohérent.
- Tous les providers mis à jour (`AnthropicProvider`, `OpenAIProvider`, `GroqProvider`, `OllamaProvider`, `GeminiProvider`, `FallbackProvider`). L'ancienne méthode `get_game_response()` est supprimée. `main.py` et `app.py` mis à jour en conséquence.

### 2026-07-10 — Images de mort : ennemi vaincu et héros vaincu
- **Demande** : afficher une image de l'ennemi mort en cas de victoire, et une image du héros mort en cas de défaite, au moment où le joueur voit le résultat du coup final (avant de cliquer "Continuer").
- **Décision** : les images de mort sont stockées hors des dossiers de scénarios (`static/images/enemies/<key>_mort.png`, `static/images/hero_mort.png`) — un ennemi peut apparaître dans plusieurs scénarios, une seule image de mort suffit par ennemi.
- `bestiaire.make_enemy()` ajoute désormais le champ `key` à l'instance de l'ennemi (la clé du bestiaire), pour que `scene_context()` puisse résoudre le chemin de l'image de mort sans dépendre des noms de scénario.
- `scene_context()` (`app.py`) remplace l'image de scène par l'image de mort appropriée dès que `last_turn.get("transition_outcome")` est `"victory"` ou `"defeat"`, sans modifier le template `_scene_body.html` (qui reçoit simplement une valeur `image` différente).
- `generate_placeholders.py` génère 5 nouveaux placeholders (fond rouge sombre, visuellement distincts des images de scène) : 4 ennemis (`troll_des_cavernes_mort`, `gobelin_eclaireur_mort`, `golem_de_pierre_mort`, `bandit_des_trois_chemins_mort`) + 1 héros (`hero_mort`). Importe désormais `BESTIARY` pour itérer sur les ennemis automatiquement.
- `image_prompts.md` complété avec les 5 prompts d'illustration correspondants.

### 2026-07-10 — Narration adaptative : sévérité du coup et seuils de PV
- **Contexte** : la refonte en deux appels LLM (classification → calcul → narration) ouvre la possibilité d'enrichir le contexte mécanique transmis au LLM avant qu'il écrive. Jusqu'ici, `build_resolution_context()` indiquait seulement "blessé mais encore debout" ou "mort" — insuffisant pour que le LLM calibre l'intensité et le ton de la narration.
- **Amélioration 1 — sévérité du coup** : la fonction `_blow_severity()` exprime l'impact infligé en % des PV max de l'ennemi sous une étiquette qualitative (égratignure à peine visible / coup modéré / coup sévère / coup dévastateur / coup quasi fatal). Un coup à 5 % et un coup à 70 % ne doivent pas recevoir la même prose.
- **Amélioration 2 — état de santé des combattants** : `_enemy_hp_label()` décrit l'état de l'ennemi après le tour (en pleine forme et menaçant / clairement blessé / sérieusement affaibli / agonisant) ; `_player_hp_label()` fait de même pour le joueur (en forme / blessé / affaibli / état critique). Ces étiquettes guident le ton de la narration : un ennemi agonisant se bat avec désespoir ou rage, un joueur en état critique agit sous pression de l'urgence. Les deux étiquettes ne s'affichent pas quand l'état est déjà capturé par l'issue (mort, défaite).
- `build_resolution_context()` reçoit désormais le paramètre `player` (état post-résolution) en plus de `classification`, `resolution` et `enemy`. Signature en cascade mise à jour sur `_inject_resolution_context()`, `get_action_narrative()` dans le LLMProvider ABC, les cinq providers et le FallbackProvider, ainsi que les appelants dans `main.py` et `app.py`.
- Le prompt narratif (`COMBAT_NARRATIVE_SYSTEM_PROMPT`, `COMBAT_NARRATIVE_SYSTEM_PROMPT_JSON_MODE`) instruit le LLM d'utiliser ces informations pour calibrer l'intensité dramatique et le ton, sans jamais citer les libellés techniques.

### 2026-07-10 — Personnalité des ennemis dans la narration
- **Problème** : sans information sur le caractère d'un ennemi, le LLM pouvait décrire le troll comme "prudent et calculateur" ou le gobelin comme "implacable" — comportements totalement incohérents avec leur nature respective. La narration était générique d'un ennemi à l'autre.
- **Décision** : ajout d'un champ `personality` dans chaque fiche du bestiaire, décrivant le trait de caractère narratif et les comportements attendus en combat (réactions aux blessures, présence ou absence de paroles, posture face à la défaite). Ce champ est transmis en tête du contexte mécanique injecté avant l'appel de narration — comme cadre d'interprétation de toutes les données mécaniques qui suivent.
  - **Troll** : brutal et primaire, ne parle jamais, rage aveugle quand sérieusement blessé
  - **Gobelin** : narquois et fuyant, ricane et provoque, peut supplier quand acculé
  - **Golem** : silencieux et implacable, aucune émotion, craquelures visibles à mesure qu'il s'affaiblit
  - **Bandit** : arrogant et calculateur, provoque verbalement, peut feindre la faiblesse ou supplier
- Le prompt narratif interdit au LLM de citer la description de personnalité mot pour mot — elle doit se traduire en comportements concrets et immersifs (gestes, sons, paroles). La personnalité n'est pas affichée au joueur ; elle se découvre par l'observation des comportements au fil des combats.
- `make_enemy()` inclut désormais `personality` dans l'instance (en plus de `key` ajouté lors de la session précédente).

### 2026-07-10 — Ollama : upgrade `qwen2.5:3b` + passage en mode JSON (garde-fou technique)
- **Demande** (Lead Dev/AMOA) : upgrader le modèle local de `qwen2:1.5b` vers `qwen2.5:3b` (mieux à même de suivre des consignes de formatage strictes), et forcer `response_format: json_object` sur l'appel API pour fiabiliser la sortie JSON, avec des exemples few-shot dans le prompt système.
- **Incompatibilité technique identifiée avant implémentation** : `response_format: json_object` et le tool-calling forcé (`tool_choice`) sont deux mécanismes distincts et non cumulables — le premier renvoie le JSON dans `message.content`, le second dans `message.tool_calls`. Notre code ne lisait que `tool_calls` ; ajouter `response_format` sur la requête existante n'aurait rien changé (ou cassé le parsing si le modèle basculait effectivement sur `content`).
- **Exemple few-shot fourni à corriger** : utilisait l'ancien schéma (`"roll_success": true`, booléen) au lieu du schéma actuel (`"roll_outcome"` à trois valeurs + `intensity` + `resource_type`, absents de l'exemple donné). Corrigé pour matcher exactement `GAME_STATE_SCHEMA`/`NARRATIVE_SCHEMA` actuels.
- **Décision** : `OllamaProvider` n'hérite plus du chemin tool-calling d'`OpenAIProvider` — `get_game_response()`/`get_narrative_response()` entièrement redéfinies avec un chemin dédié `_call_json_mode()` (`response_format: json_object`, lecture de `message.content`, aucun `tools`/`tool_choice`). Nouveaux prompts `SYSTEM_PROMPT_JSON_MODE` / `NARRATIVE_SYSTEM_PROMPT_CHANCE_JSON_MODE` / `NARRATIVE_SYSTEM_PROMPT_JUGEMENT_JSON_MODE` : règles métier (`_COMBAT_RULES_CORE`, `_NARRATIVE_RULE2_*`, `_NARRATIVE_TAIL`) factorisées et partagées avec les prompts tool-calling existants (une seule source de vérité pour la logique de jeu, seule la consigne de format de sortie + les few-shot diffèrent), plus exemples few-shot corrects pour chaque schéma.
- **Robustesse ajoutée** : `_strip_json_fencing()` — retire un éventuel balisage markdown (` ```json ... ``` `) autour du JSON, au cas où le modèle l'ajouterait malgré la consigne contraire (comportement connu des petits modèles locaux).
- Testé : compilation + relecture du contenu des 4 prompts générés (numérotation cohérente, JSON des exemples valide, non-régression des prompts tool-calling existants). Pas de test contre un vrai Ollama (Docker indisponible dans cet environnement).

### 2026-07-10 — Pause du projet de conteneurisation Ollama ; clarification quota Gemini
- **Décision utilisateur** : mise en pause du projet de conteneurisation/IA locale ("plus tard") — fichiers (`Dockerfile`, `docker-compose.yml`, `.dockerignore`, `OllamaProvider`, prompts JSON-mode) **conservés tels quels**, non supprimés, simplement non actifs (`LLM_PROVIDER` reste sur `gemini` dans `.env`, n'a d'ailleurs jamais été basculé sur `ollama`). Priorité immédiate : utiliser Google AI Studio / API Gemini gratuite.
- **Piste explorée et invalidée** : passer sur `gemini-1.5-flash` pour un quota "généreux" (suggestion rapportée par l'utilisateur). Testé en direct : `404 NOT_FOUND` — modèle retiré de l'API. `ListModels` confirme qu'il n'apparaît plus au catalogue.
- **Investigation du vrai quota disponible sur ce compte** : `gemini-2.0-flash` et `gemini-2.0-flash-lite` testés en direct → limite gratuite de **0** requête sur ce projet (pas "épuisée", carrément indisponible en gratuit pour ces modèles sur ce compte). Seul `gemini-2.5-flash` a un quota gratuit réel (20 req/jour, confirmé §2026-07-08). **Pas d'alternative "plus généreuse" à essayer sans passer par la facturation payante.**
- **Bonne nouvelle constatée en testant** : le quota journalier de `gemini-2.5-flash` s'était reseté depuis le 2026-07-08 — fonctionnel de nouveau, vérifié par un appel réel. `.env` était déjà configuré dessus, aucun changement de code nécessaire pour rejouer immédiatement.
- **Point de vigilance qui reste valable** : 20 requêtes/jour se consomme vite (chaque tour de combat = 1 requête). Budgéter les tests/parties en conséquence tant que la facturation n'est pas activée sur au moins un fournisseur.

### 2026-07-10 — Ajout du provider GroqCloud
- **Suggestion utilisateur** : envisager Groq (API compatible OpenAI, inférence LPU très rapide, tier gratuit réputé plus généreux que les quotas Gemini rencontrés).
- **Décision** : `GroqProvider(OpenAIProvider)` (`llm_providers.py`) — à la différence d'`OllamaProvider`, réutilise intégralement le chemin tool-calling hérité (`_call_tool`/`get_game_response`/`get_narrative_response`), sans mode JSON dégradé : les modèles Groq (Llama 3.x, notamment le 70B) sont bien plus grands que `qwen2.5:3b` et suivent le tool-calling forcé de façon fiable. Modèle par défaut : `llama-3.3-70b-versatile` (`GROQ_MODEL`, `llama-3.1-8b-instant` en alternative plus légère si le quota gratuit du 70B s'avère trop serré).
- **Garde-fou ajouté** : contrairement à Ollama, Groq authentifie réellement les requêtes — `GroqProvider` lève une erreur claire et immédiate si `GROQ_API_KEY` est absente, plutôt que de laisser le client OpenAI retomber silencieusement sur `OPENAI_API_KEY` (présente dans `.env` pour un tout autre fournisseur) et échouer plus loin avec une erreur d'authentification confuse contre les serveurs Groq. Même classe de bug que le `FLASK_SECRET_KEY` vide corrigé le 2026-07-06 — device de garde appliqué preventivement cette fois.
- Enregistré comme provider `"groq"` dans `_build_provider()`. `.env`/`.env.example` mis à jour (`GROQ_API_KEY`, `GROQ_MODEL`).
- **Non testé en conditions réelles** : aucune clé API Groq disponible dans cet environnement — vérifié uniquement que l'instanciation échoue proprement sans clé (message d'erreur clair et actionnable). L'utilisateur doit créer une clé gratuite sur console.groq.com, la renseigner dans `.env`, puis passer `LLM_PROVIDER=groq` (ou `LLM_FALLBACK_PROVIDER=groq`, probablement plus judicieux vu qu'il a un vrai quota disponible contrairement à `openai` actuellement) pour valider en conditions réelles.

### 2026-07-10 — Bug critique corrigé : le formulaire d'action envoyait une requête VIDE
- **Symptôme remonté** : peu importe le texte tapé ("je ne fais rien" comme de vraies attaques), le Maître du Jeu semblait improviser une action sans rapport, y compris parfois un "coup final et décisif" hallucinné en pleine forme sur un ennemi qui n'était pas mort. Ressenti utilisateur : "le contexte de mes actions n'est pas pris en compte".
- **Fausse piste explorée en premier** : suspicion d'un problème de classification LLM (`INVALID_ACTION` mal géré, dérive narrative sur historique long). Testé intensivement en direct contre Gemini et Groq (message isolé, combat de 3-4 tours, ennemi quasi mort) via `provider.get_game_response()` directement — **aucune reproduction**, classification systématiquement correcte. Cette voie de test contournait entièrement le JavaScript du navigateur, donc ne pouvait structurellement pas révéler un bug front-end.
- **Diagnostic final, sur indication de l'utilisateur** : l'onglet Réseau du navigateur montrait **aucun payload** sur la requête `POST /play` — le formulaire partait vide, quel que soit le texte tapé.
- **Cause réelle** (`templates/scene.html`, fonction `onActionSubmit`) : le JS désactivait le champ de saisie (`input.disabled = true`) **avant** de construire `new FormData(form)`. Un champ HTML `disabled` est automatiquement exclu de `FormData` — comportement standard du DOM (seuls les contrôles "enabled" sont "successful" au sens de la spec HTML), pas un bug du navigateur. Résultat : `action_text` n'atteignait jamais le serveur, qui recevait une chaîne vide et l'envoyait telle quelle au LLM — qui inventait alors une action plausible à partir de rien plutôt que de refuser ou d'halluciner un "je ne fais rien" correctement classé.
- **Portée réelle du bug** : touchait **toutes** les actions du joueur sur l'interface web depuis l'introduction du flux AJAX (voir l'entrée du 2026-07-08 sur l'itération UX "thinking"), pas seulement les actions passives — le contenu du champ n'a probablement jamais été transmis correctement une fois ce flux en place.
- **Correctif** : capturer `new FormData(form)` **avant** de désactiver les champs (une seule inversion de deux lignes).
- **Vérifié en navigateur réel** (Chrome headless, `google-chrome --headless --dump-dom`, disponible dans cet environnement) : reproduction du bug ET validation du correctif sur une page de test isolée reproduisant exactement la séquence d'opérations du code réel — `disable` puis `FormData` → champ absent (`has action_text: false`) ; `FormData` puis `disable` → champ présent avec la bonne valeur. Confirme que la piste "classification LLM" testée en premier n'était pas la cause — la vraie cause était entièrement côté navigateur, invisible à toute investigation limitée au backend/API.

### 2026-07-10 — `les_cavernes_oubliees` : trois retouches narratives (continuité, piège létal, indice sur le coffre)
- **Demande utilisateur** : trois défauts narratifs remontés sur ce scénario. (1) Sur `ECHEC` à `eboulement`, le combat `gobelin` qui suit (branche REUSSITE/PARTIEL, pas la branche `chemin_parallele`) se déroulait dans une grotte générique, sans lien visuel/narratif avec le passage tout juste dégagé. (2) `corridor_piege` n'avait aucun véritable enjeu — sa pénalité (10 PV) passait inaperçue, alors que le texte évoquait un piège "ancien". (3) Le coffre scellé doit désormais laisser entrevoir un objet capable de tuer le troll suivant quasi instantanément.
- **Décision pour le point (1)** : nouveau champ `intro_override` sur la scène `gobelin` — le texte d'intro ancre explicitement le combat dans le passage du rockslide tout juste dégagé ("À peine le passage dégagé, un gobelin éclaireur surgit de l'obscurité du boyau nouvellement ouvert..."), plutôt qu'un texte de combat générique. Aucun changement de transition : seule la scène `gobelin` (issue REUSSITE/PARTIEL de `eboulement`) est concernée, `gobelin_embuscade` (issue ECHEC, via `chemin_parallele`) reste inchangée — c'est déjà une scène narrativement distincte.
- **Décision pour le point (2)** : `corridor_piege` reste une scène `narrative` en mode `jugement` (contourner/bondir par-dessus = bonne méthode, marcher dessus = mauvaise), mais le texte explicite désormais clairement ce choix, et la pénalité passe de 10 à **80 PV**. Choix technique : aucune nouvelle mécanique nécessaire — `apply_narrative_outcome` (`main.py`/`app.py`) applique déjà la pénalité en dégâts PV, et le fallback `END_DEFEAT` sur PV ≤ 0 (établi dans la migration en graphe du 2026-07-06) gère déjà la "mort brutale" si le joueur déclenche le piège avec des PV déjà entamés (ex : combat contre le gobelin qui a mal tourné juste avant). Les trois issues (`REUSSITE`/`PARTIEL`/`ECHEC`) gardent la même transition (`coffre`) — c'est la pénalité elle-même, pas un embranchement, qui porte le risque de mort, cohérent avec le mode `jugement` où l'issue reflète la pertinence de la méthode plutôt qu'un tirage de dé.
- **Décision pour le point (3), après clarification avec l'utilisateur (question posée avant de coder)** : option **"Narratif seul"** retenue parmi trois proposées — aucune nouvelle mécanique de combat (pas d'objet, pas d'inventaire, pas de bonus de dégâts codé en dur). Le texte de `coffre` est enrichi pour laisser entrevoir une arme aux symboles arcaniques baignée d'une lueur bleutée à l'intérieur du coffre, sans jamais nommer explicitement sa fonction. Ce choix s'appuie entièrement sur la mécanique déjà en place : la faiblesse cachée du troll est `MAGIE` (×1.7 aux dégâts, §1.7/§1.9), et un coup `FORT` + `REUSSITE` sur cette faiblesse peut déjà infliger plus de 100 % des PV max de l'ennemi (calibrage vérifié le 2026-07-06, §1.8) — donc un joueur qui décrit une action magique inspirée par cet indice narratif obtient déjà, avec le système existant, l'expérience d'un "coup qui tue le troll quasi instantanément", sans qu'aucune ligne de code ne soit ajoutée. Cohérent avec le principe déjà établi que les forces/faiblesses ne sont jamais révélées explicitement au joueur (§1.7) — l'indice reste une suggestion narrative, pas une confirmation.
- **`image_prompts.md` réécrit pour `les_cavernes_oubliees`** : introduction de quatre **descripteurs récurrents** (joueur, gobelin, troll, environnement grotte), repris mot pour mot dans les 11 prompts du scénario pour une cohérence visuelle stricte d'une image à l'autre (même personnage, mêmes ennemis, même style de grotte). Le prompt de la scène `gobelin` décrit désormais explicitement le même lieu que celui de `eboulement` (passage de rockslide fraîchement dégagé, gravats encore visibles) au lieu d'ombres de grotte génériques — cohérent avec le point (1). Le prompt de `corridor_piege` insiste sur des ossements et armes brisées près des dalles suspectes pour rendre le danger plus lisible visuellement. Le prompt de `coffre` montre le couvercle entrouvert laissant deviner l'arme runique lumineuse, cohérent avec le point (3).
- Vérifié : `python3 -m py_compile scenario.py` sans erreur ; script ad hoc de vérification d'intégrité du graphe (toutes les transitions de `les_cavernes_oubliees` pointent vers un id de scène existant ou une fin `END_*` valide) — aucune régression sur les 11 scènes.
- **Non fait à ce stade** : pas de régénération des placeholders (`generate_placeholders.py` ne touche de toute façon jamais un fichier déjà présent par défaut, voir l'incident du 2026-07-08) — les nouveaux prompts sont prêts pour une génération manuelle par l'utilisateur mais aucune image n'a été régénérée automatiquement.

### 2026-07-13 — Nouvelle direction « scénario d'abord » : inventaire + scènes énigme déterministes (§1.13)
- **Décision de conception (discussion avec l'utilisateur)** : recentrer le jeu sur le scénario, réduire la place des images au profit de l'imagination, introduire un inventaire visible en temps réel et de vraies énigmes. Tension identifiée entre « l'IA jauge la crédibilité » (jeu mou, résultats non reproductibles) et « déterminisme pur » (problème du *guess the verb* des vieux jeux textuels). Résolution retenue : **le code détient les solutions, le LLM fait du matching sémantique** — il ne juge jamais la crédibilité d'une idée, seulement sa correspondance avec un déclencheur du scénario, puis romance le résultat calculé. Rester bloqué sur une énigme est un comportement voulu.
- **Nouveau type de scène `enigme`** (§1.13) : liste de `triggers` (solution canonique `match`, `requires_items`, `gives_item`, `outcome_hint`/`missing_hint`), transitions indexées par id de déclencheur, boucle tant qu'aucun déclencheur valide ne matche. Résolution pure `resolve_puzzle()` dans `main.py`, partagée console/web comme les autres fonctions du moteur.
- **Inventaire** : `player["inventory"]` (ids d'objets, noms dans `scenario.ITEMS`), affiché en permanence (panneau web sous les jauges, ligne console). Seul le code y touche.
- **Deux appels LLM par tentative** (même patron que le combat, §1.11) : `get_puzzle_classification()` (schéma **dynamique** — l'enum ne contient que les ids de déclencheurs de la scène + `AUCUN`) puis `get_puzzle_narrative()` (informé du résultat mécanique, **sans** la liste des déclencheurs — anti-fuite : la narration d'un échec ne peut pas révéler la solution). Implémenté sur les cinq providers + `FallbackProvider`.
- **`les_cavernes_oubliees` remanié pour tester le système** : les deux combats gobelin mènent à `cadavre_gobelin` (fouiller → petite clé rouillée ; continuer → rien) ; `coffre` converti de `narrative` en `enigme` à trois déclencheurs (clé → `troll` ; forcer → `troll_embuscade`, conserve l'embranchement « rune qui explose » existant ; rebrousser chemin → boucle de retour `retour_cadavre` → `cadavre_gobelin_retour` → `retour_coffre` → `coffre`, permettant d'aller chercher la clé oubliée). L'ouverture à la clé donne l'objet `arme_arcanique` (narratif — l'indice sur la faiblesse MAGIE du troll reste porté par la narration, pas par une mécanique).
- **Micro-décisions** : la clé n'est pas consommée à l'ouverture ; un échec d'énigme ne coûte ni PV ni ressource ; indices gradués hors périmètre (compteur de tentatives envisagé plus tard).
- **Interface web** : panneau inventaire, échec d'énigme réaffichant le champ d'action (pas de bouton « Continuer »), et **tolérance aux scènes sans image** (`image_url()` renvoie `None` si le fichier n'existe pas, le template n'affiche pas de `<img>`) — première brique de la direction « peu d'images », les nouvelles scènes n'ont pas d'illustration.

### 2026-07-13 — Documentation de référence par scénario (`docs/scenarios/`)
- **Demande utilisateur** : consigner l'explication détaillée d'un scénario (schéma du graphe + transitions) dans un fichier à part entière, maintenu à chaque modification du scénario, et faire de même pour tous les scénarios présents et futurs.
- Création de `docs/scenarios/` : un fichier par scénario (`les_cavernes_oubliees.md`, `lantre_du_golem.md`, `lembuscade_du_pont.md`, `la_ruse_du_gobelin.md`) + un `README.md` (index, règle de maintenance, issues implicites communes). Chaque fichier : fiche (scènes/ennemis/objets/particularités), schéma ASCII du graphe, détail scène par scène.
- **Règle de maintenance établie** (§1.9bis) : mise à jour du fichier à chaque changement du scénario dans `scenario.py`, création du fichier pour tout nouveau scénario. Le tableau du §1.9bis reste le résumé ; le détail vit dans `docs/scenarios/`.

### 2026-07-13 — L'épreuve du gardien : énigme à essais limités + boss évitable (`lembuscade_du_pont`)
- **Demande utilisateur** : appliquer les nouveaux concepts à un scénario existant (`lembuscade_du_pont`) — un personnage pose une question et attend une réponse précise (recyclage du principe coffre/clé), avec un compteur de **3 essais** : bonne réponse → passage sans embûche ; mauvaises réponses épuisées → combat contre un ennemi puissant, boss de fin du scénario.
- **Nouvelle mécanique `max_attempts`** (§1.13) : champ optionnel des scènes `enigme` — chaque tentative ratée incrémente un compteur (`apply_puzzle_attempt()`, fonction pure partagée console/web ; état web dans `session["puzzle_attempts"]`, remis à zéro par `enter_scene`). Essais épuisés → issue réservée **`ECHEC_FINAL`** (constante `ENIGME_ECHEC_FINAL`), déclarée dans les `transitions` comme n'importe quelle issue. Nouveaux champs de narration : `no_match_hint` (réaction du personnage à une mauvaise réponse) et `failure_hint` (ce qui se produit au dernier échec). « Essais restants : N » affiché au joueur (console + web) et transmis à la narration. Les énigmes sans `max_attempts` (cavernes) restent illimitées — non-régression vérifiée.
- **Nouvel ennemi au bestiaire : Gardien du pont** (200 PV — plus gros sac de PV du jeu —, endurance 90, magie 40, faiblesse cachée MAGIE, force ENDURANCE). Personnalité : ogre ancien et solennel, combat par devoir sans haine ni pitié. Pas d'image de mort (direction « peu d'images ») — voir le correctif ci-dessous.
- **`lembuscade_du_pont` remanié** (4 → 7 scènes) : le bandit reste l'ennemi intermédiaire ; sa victoire mène à `epreuve_du_gardien` (énigme, 3 essais). L'énigme : « sans jambes je cours, sans bouche je murmure, plus tu t'approches plus fort tu m'entends » → **le torrent du ravin** — la réponse est dans le décor de la scène du pont. Trois issues : `bonne_reponse` → `epilogue_sagesse` (le boss est **évitable**, fin pacifique) ; `defier` (attaquer/forcer le passage, choix assumé) ou `ECHEC_FINAL` → `gardien_combat` → `epilogue_combat`. Demander un indice au gardien ne matche rien et consomme un essai — le gardien est intraitable, cohérent avec sa personnalité.
- **Correctif images de mort** : `scene_context()` (`app.py`) utilisait `url_for` sans vérifier l'existence du fichier — un ennemi sans image de mort (le gardien) aurait affiché une image cassée à sa défaite. Factorisation en `static_url_if_exists()`, partagée avec `image_url()` : si l'image de mort n'existe pas, l'image de scène (ou rien) reste affichée.
- **Vérifié** : intégrité du graphe (33 scènes, règle ajoutée : `max_attempts` ⇔ transition `ECHEC_FINAL` déclarée) ; 20 assertions web sur l'épreuve (bonne réponse, 3 échecs → boss, défi direct, reset du compteur entre scènes, non-régression cavernes) ; matching réel Groq 10/10 (variantes de la bonne réponse, mauvaises réponses, défi, demande d'indice rejetée) ; narration réelle du compte à rebours et du dernier échec cohérente, sans fuite de la solution.

### 2026-07-13 — Refonte de l'interface web : journal de partie « table de jeu » (§1.14)
- **Demande utilisateur** : recentrer l'interface sur la narration et l'imaginaire — retirer les images de chaque étape (ne garder que des intros épiques), afficher la **narration totale** à l'écran avec la narration en cours facilement distinguable, conserver l'inventaire et le reste. Quatre choix soumis à l'utilisateur (AskUserQuestion avec maquettes ASCII) : disposition **« table de jeu »** (journal + fiche latérale, plutôt que « livre » une colonne ou « théâtre » minimaliste) ; images **intro + fins de combat** (plutôt qu'intro seule ou menu seul) ; journal couvrant **toute la partie** (plutôt que par chapitre) ; mise en valeur **encadré + fondu** (plutôt que machine à écrire ou simple contraste).
- **Architecture** : le journal vit **côté client** (DOM + `sessionStorage` par `game_id`) — le cookie de session (~4 Ko) ne peut pas porter l'historique. `POST /play` renvoie désormais `{"entries", "panel", "form"}` (entrées à ajouter, fiche à remplacer, mode du formulaire) au lieu d'un fragment remplaçant l'écran. `_scene_body.html` supprimé, remplacé par `_entry.html` (types d'entrées : scene/narration/action/result/image/divider/error) et `_sidebar.html` (fiche latérale). Le moteur de jeu (main.py/combat.py/scenario.py) est inchangé.
- **Détails notables** : les erreurs LLM ne sont plus stockées dans `last_turn` (entrée de journal éphémère, l'état du jeu n'est pas touché) ; en combat, le message utilisateur est retiré de l'historique en cas d'erreur (aligné sur le comportement console) ; les actions du joueur sont restituées dans le journal (« `> …` ») — l'histoire se relit comme un livre-jeu, y compris les indices des scènes passées (utile pour les énigmes).
- **Vérifié** : 46 assertions stub (énigmes cavernes + épreuve du gardien + GET /play, adaptées au nouveau contrat JSON) ; flux combat complet (narration + détail mécanique + image de mort en entrée du journal + fiche à PV 0 + transition) ; chemin d'erreur LLM (entrée d'erreur propre, état intact) ; **rendu visuel réel** en Chrome headless — journal défilant avec séparateurs, passé estompé, narration courante encadrée, image épique d'intro pleine largeur, fiche latérale complète.

### 2026-07-13 — Réponses personnalisées aux propositions d'énigme (`riddle_master`, §1.13)
- **Demande utilisateur** : au lieu d'un refus générique, faire réagir le personnage qui pose l'énigme à la proposition précise du joueur — ce qu'elle évoque, pourquoi elle ne colle pas — pour donner de la profondeur et personnaliser l'expérience.
- **Nouveau champ de scène `riddle_master`** (optionnel) : description du personnage qui pose l'épreuve (voix, caractère). Transporté par `apply_puzzle_attempt()` dans le résumé mécanique, consignes construites dans `build_puzzle_context()`. Sur un échec, le personnage répond **en personne** à la tentative précise ; il peut reprendre et confronter **les mots déjà énoncés** de l'énigme (l'énoncé est public dans le `text` de la scène) mais jamais apporter d'élément nouveau — le principe anti-fuite (§1.13) tient inchangé. Réaction personnalisée aussi sur la réussite (il réagit à la formulation exacte) et la dernière tentative (réponse + `failure_hint`). Sans le champ, narration d'échec sobre d'avant (coffre, fouille — non-régression vérifiée).
- **Premier usage** : le gardien du pont (persona : voix rocailleuse et lente, digne, pèse chaque réponse comme on pèse une pierre, honore l'effort de réflexion).
- **Vérifié** : 18 assertions stub sur la construction des prompts ; narrations réelles Groq 70B — sur « c'est le vent ! », le gardien confronte la proposition clause par clause (« le vent peut courir du matin au soir, mais il a des bouches… ») sans fuiter la solution ; anti-fuite vérifié sur toutes les sorties.

### 2026-07-13 — Équilibrage des combats : la peur de perdre (§1.4, §1.6–1.9)
- **Demande utilisateur** : créer de la tension — le joueur prenait trop peu de dégâts et n'avait jamais peur de perdre.
- **Diagnostic** : l'ennemi ne frappait QUE sur `PARTIEL`/`ECHEC` (8–18 dégâts, fourchette unique pour tous les ennemis) — un joueur qui réussissait ses jets traversait les combats intact ; ~7 échecs consécutifs auraient été nécessaires pour mourir.
- **L'ennemi frappe à chaque tour** : riposte réduite (×0.4) sur une attaque RÉUSSIE (il vacille mais reste dangereux), pleine sinon ; aucune riposte si le coup l'abat. Boire une potion laisse une ouverture (riposte pleine) — la potion devient tactique. Note d'histoire : la contre-attaque inconditionnelle avait été retirée le 2026-07-06 car un jet réussi qui coûtait des PV « cassait l'intuition » — c'était un problème de narration muette, résolu depuis : le `[RESULTAT MECANIQUE]` transmet désormais la sévérité des dégâts subis (`_blow_severity`, réutilisé côté joueur) et la narration met en scène la riposte.
- **Dégâts par ennemi** : nouveau champ `attack` (min, max) au bestiaire (§1.9) — gobelin 9–15, bandit 13–20, troll 18–28, golem 20–30, gardien du pont 24–36 (le joueur a 100 PV). Repli 8–18 si le champ manque (session web entamée avant l'ajout).
- **Recalibrage joueur** : fin du one-shot — MOYEN 0.25–0.40 → 0.20–0.32, FORT 0.40–0.65 → 0.35–0.55, faiblesse ×1.7 → ×1.5, force ×0.5 → ×0.65 (taper la force cachée doit rester une leçon, pas une condamnation). Un combat dure désormais 3–4 tours.
- **Vérifié par simulation Monte-Carlo** (20 000 combats × 4 profils de joueur × 5 ennemis + enchaînements de scénario, sans LLM) : joueur avisé ~19 PV perdus contre le gobelin (0 % de morts), ~40 contre le troll (<2 %), ~55 contre le gardien (~7 %) ; enchaînement bandit → gardien (voie de l'échec à l'énigme) ~60 % de morts — boss évitable et prévenu ; profil « FORT en boucle sans potions » ~13 % de morts partout (le cercle vicieux de l'épuisement) ; schéma de classification et prompt combat relus — la narration reste pilotée par les faits, aucune contradiction.

### 2026-07-15 — Refonte d'`image_prompts.md` : trois planches par scénario, style épique HD façon D&D (§1.14)
- **Demande utilisateur** : remplacer les prompts existants par le jeu d'images cible — une **intro épique HD** pour le choix du scénario, une image de **réussite** à la fin du scénario et une image de **mort** ; génération **Nano Banana** (choix validé, Nano Banana Pro recommandé : 2K/4K natif, ratio 16:9 réglable, image de référence pour verrouiller la cohérence entre les planches). Deuxième précision en cours de tâche : **pas de pixel art** — style « epic HD D&D » (peinture numérique épique façon couvertures de livres D&D).
- **Décisions** : **13 images** — 4 intros HD (vignette du menu + première entrée du journal), 5 réussites (une par épilogue, `lembuscade_du_pont` en a deux : sagesse et combat), 4 morts **par scénario** ancrées dans leur décor. Les morts par scénario remplacent les images par ennemi (`enemies/*_mort.png`, `hero_mort.png`) ; les victoires de combat en cours de scénario ne sont plus illustrées. Le changement de style implique de régénérer aussi les planches déjà en place (mélanger pixel art et peinture jurerait).
- **Détails de conception** : le torrent — réponse de l'énigme du gardien — est explicitement bien visible dans l'intro du pont (l'indice est dans le décor, y compris visuellement) ; la mort de `la_ruse_du_gobelin` montre le gobelin s'enfuyant avec la relique ; descripteurs récurrents (joueur, gardien, gobelin, décors) repris mot pour mot d'un prompt à l'autre pour la cohérence visuelle.
- **Formats** : intro générée en 2K, servie en 1920×1080 ; réussite/mort en 960×540 (une peinture devient boueuse à 640×360, contrairement au pixel art) ; l'optimisation palette 256 du 2026-07-11 ne convient plus (dégradés) — JPEG ~85/WebP si le PNG est trop lourd, en adaptant alors la convention `.png` de `scene_image_path()`.
- **Reste à faire** (TODO) : générer les 13 images ; brancher l'affichage réussite/mort dans `app.py` et retirer les images par ennemi.

### 2026-07-15 — Bascule automatique entre fournisseurs LLM : chaîne de replis avec mémoire de quota (§1.12)
- **Demande utilisateur** : un système qui change de LLM automatiquement quand le crédit est épuisé, interroge s'il reste du crédit « si possible », et prévient clairement quand plus aucun LLM n'a de crédit.
- **Refonte du `FallbackProvider`** (qui ne gérait qu'un seul repli, sans état — le provider épuisé était retenté et facturé en erreur à chaque tour) : chaîne ordonnée de N providers (`LLM_FALLBACK_PROVIDERS`, liste séparée par des virgules ; l'ancienne `LLM_FALLBACK_PROVIDER` reste acceptée), mémorisation du provider épuisé avec **délai de reprise extrait de l'erreur** (en-tête Retry-After, « try again in 2m30.5s » de Groq, `retryDelay` de Gemini ; défaut `LLM_QUOTA_COOLDOWN`=120 s), **retour automatique au provider principal** dès l'expiration du délai, sonde optimiste quand tout est marqué épuisé (les délais sont des estimations), et **`AllProvidersExhaustedError`** au message rédigé pour le joueur quand tous échouent réellement (liste des fournisseurs + délais de reprise). `is_quota_error` étendu au mot-clé « credit » (couvre `insufficient_quota` OpenAI et « credit balance is too low » Anthropic). Erreur non-quota : remonte immédiatement, sans repli (inchangé).
- **Interrogation du crédit** : aucun des cinq fournisseurs n'expose de solde consultable par API — la seule vérification fiable est un appel minimal. Nouvelle méthode `ping()` (1 token) par provider, `probe()` sur la chaîne (interroge chacun, met à jour l'état), `status()` (état connu, gratuit). Route web `GET /llm-status` (JSON ; `?probe=1` pour la version active).
- **Visibilité pour le joueur** : les bascules sont annoncées — stdout en console (+ affichage de la chaîne au démarrage de main.py), nouveau type d'entrée de journal **`notice`** (discret, italique) sur le web, injecté via `llm_notice_entries()` dans la réponse du tour et dans `error_response`. `get_provider()` enveloppe désormais **toujours** la chaîne dans un `FallbackProvider` (même seul) : le message « aucun crédit restant » et le statut sont disponibles dans tous les cas. Un repli qui ne s'instancie pas (clé manquante) est ignoré avec un avertissement au lieu d'empêcher le démarrage.
- **Configuration réelle** : `.env` passé à `LLM_FALLBACK_PROVIDERS=gemini` derrière groq — les 20 req/jour de gemini redeviennent un secours utile puisque le nouveau système ne gaspille plus d'appel sur un fournisseur épuisé ; openai reste exclu (insufficient_quota permanent, aucun crédit sur le compte).
- **Vérifié** : 49 assertions stub (35 unitaires : détection quota/crédit, parsing des trois formats de délai, bascule, mémorisation sans rappel pendant le cooldown, retour au principal, erreur non-quota sans repli, tous-épuisés, sonde optimiste, probe, les 5 méthodes, parsing de la chaîne env avec doublons/replis cassés ; 14 web : annonce de bascule dans le journal, absence d'annonce au tour suivant, message « aucun crédit » avec état du jeu intact, /llm-status passif et actif). Construction de la vraie chaîne groq → gemini vérifiée avec le `.env` du projet.

### 2026-07-15 — Mises à mort cachées du bestiaire : la progression par la connaissance (§1.7bis)
- **Demande utilisateur** : partie d'un problème de cohérence scénaristique — « j'attrape le bandit pour le faire basculer par-dessus le pont » avait produit ~50 % de dégâts et une narration où le bandit *titube au bord du pont mais survit* (mécaniquement cohérent, scénaristiquement absurde). Décision après discussion : **un finisher par type d'ennemi**, à découvrir comme les forces/faiblesses et les énigmes, **réalisable à tout moment**, **pas de finisher sur un boss** (dur à cuire) — progression rapide pour les aguerris qui connaissent le jeu par cœur, lente pour les nouveaux.
- **Choix de conception validés** : déterministe (le finisher matché réussit à coup sûr — la connaissance est la récompense, un dé la saboterait) ; intrinsèque à la créature (le champ vit au bestiaire, pas dans la scène — `finisher_override` par scène prévu si un ennemi ressurgit ailleurs) ; découverte par **tells** dans `intro`/`personality` (jamais de guess-the-verb) ; tentative ratée non punie (résolution normale) ; anti-fuite comme les énigmes (seule la classification voit la description).
- **Implémentation** : champ `finisher` {id, description, victory_hint} au bestiaire + tells ajoutés aux fiches (fissures du troll dans l'intro, rune du golem « comme un battement de cœur », gobelin qui agrippe ses gris-gris face aux flammes, bandit « le dos au vide », gardien « impossible à déséquilibrer ») ; `build_classification_schema()` (enum dynamique id+AUCUN, zéro appel LLM en plus), `_inject_finisher_context()` (copie du dernier message), signature `get_action_classification(messages, finisher=None)` sur les cinq providers + FallbackProvider (coercition anti-hallucination en mode JSON Ollama) ; `combat.resolve_finisher()` (PV 0, victoire, ni jet ni coût ni riposte, `finisher_hint` → « Mise à mort exécutée » dans le contexte de narration) ; branché console (main.py) + web (app.py, ligne « Mise à mort ! » colorée reward dans le journal).
- **Récompense de la voie de la sagesse** : `epilogue_sagesse` du pont — le gardien murmure la faille du troll (secret de bestiaire inter-scénarios), concrétise la piste notée dans docs/scenarios/lembuscade_du_pont.md.
- **Vérifié** : 37 assertions stub (bestiaire complet, schéma dynamique sans mutation du schéma de base, injection anti-fuite avec original intact, resolve_finisher, contexte de narration, flux web complet dont non-régression du tour normal et enchaînement victoire → épreuve du gardien) ; **matching réel Groq 70B 12/12** après resserrage des descriptions (leçon : rendre la condition essentielle explicite — deux faux positifs corrigés : « pousser contre le rocher », « brandir la torche pour éblouir ») ; narration réelle de la mise à mort fidèle au victory_hint (chute dans le ravin, cri avalé par le torrent).

### 2026-07-15 — Refonte des Cavernes Oubliées : l'épreuve de la Doyenne (énigme + boss final évitable)
- **Demande utilisateur** : refaire `les_cavernes_oubliees` sur le modèle du pont — énigmes en chemin et boss final (application de la direction actée : tous les scénarios y passeront).
- **Nouvel acte final** (15 → 19 scènes, 33 → 37 au total) : la victoire sur le troll mène à `salle_du_tresor` (narration) puis `epreuve_de_la_doyenne` (énigme, `max_attempts: 3`, `riddle_master`). L'énigme : « je nais de ta voix sans avoir de corps ; je parle toutes les langues sans en connaître aucune ; je réponds toujours, mais jamais la première » → **l'écho**. L'indice est semé dans le décor sur tout le parcours (le fracas de l'éboulement « répété par les profondeurs », les murmures « doublés » au repos, chaque pas « doublé » dans la salle) — et la créature l'incarne : aveugle, elle lit le monde par l'ouïe. Trois issues : `bonne_reponse` → `epilogue_sagesse` ; `defier` ou `ECHEC_FINAL` → `doyenne_combat` → `epilogue_combat`. L'ancien `epilogue` unique disparaît.
- **Nouvel ennemi au bestiaire : Doyenne des profondeurs** (boss, pas de finisher, tell d'inébranlabilité « aucune ruse ni feinte ne trompe son oreille ») : 180 PV, endurance 70, magie 60, attaque 21–32, faiblesse cachée MAGIE, force ENDURANCE. **Calibrée par simulation Monte-Carlo** (20 000 combats, profil avisé, même méthode que le 2026-07-13) : seule ~13 % de morts — entre le troll (9 %) et le gardien du pont (18 %), qui reste le plus gros morceau du jeu. L'enchaînement « tout au combat » gobelin → troll → Doyenne est mortel pour l'essentiel des joueurs, même verdict que bandit → gardien : les vraies portes sont l'énigme, les finishers (gobelin, troll) et le secret du gardien.
- **Boucle des secrets de bestiaire bouclée** : le gardien du pont révèle la faille du troll (cavernes) ; la Doyenne révèle la **faille du golem** (`detruire_la_rune`, antre du golem) en récompense de la voie de la sagesse — chaque épreuve résolue accélère un autre scénario.
- **Vérifié** : intégrité du graphe (37 scènes, transitions/déclencheurs/ECHEC_FINAL/ennemis) ; 17 assertions web stub (parcours complet par la voie de la connaissance — finishers gobelin+troll, PV intacts —, bonne réponse → epilogue_sagesse → victoire finale, défi → boss, 3 échecs → boss, doyenne 180 PV sans finisher) ; **matching réel Groq 10/10** (variantes de « l'écho », mauvaises réponses, demande d'indice consommant un essai, défi) ; narration réelle du `riddle_master` : sur « c'est le vent ! », la Doyenne confronte la proposition clause par clause (« il n'est pas né de votre voix… ») sans fuiter la solution, compte à rebours à l'appui.

### 2026-07-15 — Thème « grimoire arcanique » : l'interface devient mystique (§1.14)
- **Demande utilisateur** : revoir l'interface graphique pour la rendre « plus mystique ».
- **Refonte purement visuelle** de `static/css/style.css` (aucun changement de mécanique : mêmes classes, même layout deux colonnes, même contrat JS/entrées du journal) : palette nuit d'encre bleutée + or ancien + violet arcanique (la magie passe du bleu au violet luminescent), fond en dégradés radiaux (halo violet au zénith, braise dorée à l'horizon, vignette), jauges-fioles luminescentes (dégradé + lueur par couleur), titres et boutons en petites capitales dorées avec halo, **lettrine enluminée** sur la narration courante (s'éteint quand l'entrée rejoint le passé), séparateurs ◆ entre filets dorés, cadres d'images à double liseré d'or, panneau ennemi cerclé de braise rouge, champ de saisie à halo violet au focus. Retrait du rendu `image-rendering: pixelated` (cohérent avec la direction peinture épique D&D). Hiérarchie du journal renforcée : passé lavande éteinte, narration vivante ivoire éclatant. Menu : cartes-grimoires avec élévation au survol, sous-titre « Les légendes attendent qu'on les éprouve. Choisis la tienne. »
- **Vérifié en rendu réel Chrome headless** (menu + partie garnie : narration passée/courante, action « > … », ligne de récompense, image, séparateur, fiche latérale complète avec ennemi) — une fausse alerte de contraste venait de la capture prise pendant le fondu d'apparition (0,7 s) : recapture après `--virtual-time-budget`, hiérarchie confirmée.

### 2026-07-15 — Correctif : les tells des finishers manquaient dans tous les `intro_override` (§1.7bis)
- **Signalement utilisateur** : dans les cavernes, la faille du gobelin n'est jamais narrée — on ne parle pas de son collier de gris-gris.
- **Diagnostic** : les tells vivaient dans l'`intro` du bestiaire et la `personality`, mais **toutes les scènes de combat à `intro_override` remplacent l'intro du bestiaire** — les deux combats gobelin des cavernes (et ceux de la ruse) n'affichaient donc jamais les breloques d'os ; même défaut pour `troll_embuscade` (fissures) et `golem_embuscade` (rune). Seule la `personality` (transmise à la narration LLM) pouvait laisser transparaître le tell, sans garantie.
- **Correctif** : les six `intro_override` concernés portent désormais le tell, tissé naturellement (gobelin cavernes : breloques qui cliquettent + écartées de la torche / collier agrippé face à la lueur ; troll d'embuscade : fissures bleues qui palpitent de rage ; golem d'embuscade : rune du front qui s'embrase ; gobelin de la ruse : breloques nerveuses / collier qui claque). **Règle ajoutée au §1.7bis** : tout `intro_override` d'un ennemi à finisher doit porter son tell — l'intro déterministe est la garantie, la personnalité le renfort.
- **Vérifié** : intégrité du graphe inchangée (17 assertions).

### 2026-07-15 — Refonte de l'Antre du Golem : la porte-énigme et l'épreuve de l'Archiviste (boss évitable)
- **Demande utilisateur** : refaire `lantre_du_golem` sur le même modèle (énigmes + boss final).
- **La porte devient une énigme déterministe** (6 → 10 scènes, 37 → 41 au total) : fini le jugement REUSSITE/ECHEC — deux voies assumées, `actionner_mecanisme` (méthode : examiner/nettoyer/aligner les disques) → `golem` normal, `forcer` → `golem_embuscade` (le fracas alerte le temple) ; toute autre idée reste sur la scène, sans limite d'essais (patron du coffre des cavernes).
- **Nouvel acte final** : la victoire sur le golem mène à `sanctuaire` (la crypte aux noms « polis par une main invisible et patiente ») puis `epreuve_de_larchiviste` (énigme, `max_attempts: 3`, `riddle_master`). L'énigme : « sans dents je ronge la pierre, sans mains j'efface les noms, sans jambes je ne m'arrête jamais ; nul ne m'a jamais vu passer, et pourtant tout ce que tu vois ici est mon œuvre » → **le temps**. L'indice est semé sur tout le parcours (l'ordre « disparu depuis des siècles », la pierre « rongée par un ennemi invisible et patient », les symboles « à demi effacés par les âges », les noms polis) — « tout ce que tu vois ici est mon œuvre » invite à relire le décor. Trois issues : `bonne_reponse` → `epilogue_sagesse` ; `defier` ou `ECHEC_FINAL` → `archiviste_combat` → `epilogue_combat`.
- **Nouvel ennemi au bestiaire : Dernier Archiviste** (boss, pas de finisher, tell « sa trame spectrale n'offre aucune prise ») : spectre érudit et las du dernier maître de l'ordre, 190 PV, endurance 40, magie 90, attaque 22–34, faiblesse cachée MAGIE (la magie disperse sa trame), force ENDURANCE (l'acier le traverse). **Calibré par simulation** : seul ~17 % de morts profil avisé — entre la Doyenne (13 %) et le gardien (18 %) ; l'enchaînement golem → Archiviste tout au combat reste mortel, l'énigme est la vraie porte.
- **Conformément au retour utilisateur du jour** : `epilogue_sagesse` ne révèle **aucun secret de bestiaire** — paroles de sagesse et remise du secret de l'ordre uniquement (« le temps ne peut rien contre ceux qui savent le regarder en face »).
- **Caveat noté** : la réponse étant « le temps », la narration de pression peut employer des idiomes fortuits (« le temps est compté ») — le narrateur ne connaît structurellement pas la solution, occurrence jugée acceptable (documenté dans docs/scenarios/lantre_du_golem.md).
- **Vérifié** : intégrité du graphe (41 scènes) ; 17 assertions web stub (porte méthodique → golem normal, porte forcée → embuscade, parcours voie de la connaissance PV intacts, bonne réponse → epilogue_sagesse → victoire, défi → boss, 3 échecs → boss, archiviste 190 PV sans finisher, pas de secret de bestiaire dans l'épilogue) ; **matching réel Groq 11/11** (variantes du temps, « érosion »/« mort »/« eau » refusées, demande d'indice consommant un essai, défi « je traverse le spectre », porte : méthode/force/prière) ; narration réelle du `riddle_master` : sur « c'est la mort ! », l'Archiviste confronte la proposition clause par clause sans révéler la solution.

### 2026-07-16 — Nouveau scénario d'horreur : Les Brumes de Morteroche (§1.9, §1.9bis)
- **Demande utilisateur** : créer une histoire d'horreur (une histoire de SF est notée au TODO pour plus tard).
- **`les_brumes_de_morteroche`** (18 scènes, 59 au total) — premier scénario d'horreur, construit d'emblée sur le modèle du pont : un village mort **en une nuit, sans une blessure**, portes barricadées **et griffées de l'intérieur**. Parcours : grand-rue (jugement, ECHEC → ruelles → embuscade) → **Fossoyeur pendu** au cimetière → fouille de la dépouille (donne la **lourde clé de fer noir**) → repos (le journal : « Elle ne force aucune porte. Elle attend, et nos cœurs cèdent un à un. ») → **porte de la chapelle** (énigme à clé, trois voies : clé / forcer → embuscade / boucle de retour vers la dépouille, patron du coffre des cavernes) → **Goule du charnier** dans la nef → la nef des morts figés d'effroi → **épreuve de la Veilleuse**.
- **L'épreuve de la Veilleuse** (énigme, `max_attempts: 3`, `riddle_master`) : « je n'ai ni griffes ni dents, et c'est pourtant moi qui ai vidé ce village ; aucune porte ne m'a jamais arrêtée, car j'attends déjà derrière chacune ; plus tu me fuis, plus je grandis ; nomme-moi en face, et je ne suis plus rien » → **la peur**. L'indice est semé sur tout le parcours (portes griffées de l'intérieur ×3, journal du repos, morts sans blessure aux visages figés). Bonne réponse → `epilogue_sagesse` (paroles de sagesse : « l'obscurité ne dévore que ceux qui lui tournent le dos », la cloche des morts sonne, la brume se lève — aucun secret de bestiaire) ; `defier` ou `ECHEC_FINAL` → `veilleuse_combat` → `epilogue_combat`.
- **Trois nouvelles fiches au bestiaire** : **Fossoyeur pendu** (100 PV, attaque 14–22, faiblesse cachée ENDURANCE — première créature avec ce profil depuis le gobelin ; finisher `serrer_la_corde`, tell : la corde de chanvre qu'il ramène contre sa poitrine, loin de toute prise) ; **Goule du charnier** (130 PV, attaque 16–25, faiblesse MAGIE ; finisher **environnemental** `eau_benite` — le bénitier de la nef, tell : large détour, naseaux qui fument ; prévoir `finisher_override` si elle ressurgit ailleurs, même note que le bandit) ; **Dame de la Veillée** (boss, **pas de finisher**, tell « son voile n'offre aucune prise » : 185 PV, endurance 50, magie 85, attaque 22–33 — calibrée entre la Doyenne 180 et l'Archiviste 190, profil spectral).
- **Vérifié** : intégrité du graphe (5 scénarios, 59 scènes : transitions, déclencheurs, ECHEC_FINAL, ennemis, objets, atteignabilité, tells dans tous les `intro_override` d'ennemis à finisher — contrôle §1.7bis automatisé) ; test web de fumée (menu, lancement, transition d'intro) ; **matching réel Groq 22/22** — énigme de la peur (« la peur/l'effroi/la terreur » acceptés ; « la mort », « le silence », « la brume » refusés ; défi et course à la cloche → `defier`), porte de la chapelle (clé / force / demi-tour ; crochetage → no_match, conforme au « uniquement avec une clé »), fouille, et les deux finishers avec leurs anti-fuites (trancher le cou ≠ la corde ; brandir le bénitier ≠ porter l'eau).
- Documentation : docs/scenarios/les_brumes_de_morteroche.md (+ tableau du README des scénarios remis à jour — comptes de scènes et boss des refontes du 2026-07-15).

### 2026-07-16 — Nouveau scénario gore : Le Val des Écorchés (§1.9, §1.9bis)
- **Demande utilisateur** : créer une histoire gore (dans la foulée du scénario d'horreur du même jour).
- **`le_val_des_ecorches`** (18 scènes, 77 au total) — scénario gore sur le modèle du pont : deux armées entretuées **jusqu'au dernier homme** il y a vingt ans, jamais ensevelies — les morts ne pourrissent pas, **quelqu'un les recoud**. Parcours : champ d'ossements (jugement, ECHEC → fondrière de charnier → embuscade) → **Écorché errant** (patchwork d'hommes cousus de fil noir) → fouille de l'amas (donne la **clé de fer de l'officier**) → repos (le ruisseau qui coule rouge) → **porte du fortin** (l'hôpital de campagne — énigme à clé, trois voies : clé / forcer → embuscade / boucle de retour) → **Charognard des fosses** dans la cour aux crocs de boucher → salle des blessés (les morts recousus avec un soin infini, le sol gorgé de sang jamais séché, le bûcher du val visible) → **épreuve de la Panseuse**.
- **L'épreuve de la Panseuse** (énigme, `max_attempts: 3`, `riddle_master`) : « je suis la monnaie dont se paient toutes les guerres ; je cours sans jambes tant que l'homme vit, et je m'arrête avec lui ; ce val m'a bu trois jours et trois nuits, et il en est rouge encore » → **le sang**. L'indice sature le décor (terre rouge « qui boit encore », boue qui empeste le fer, ruisseau rouge, sol de l'hôpital jamais séché). Bonne réponse → `epilogue_sagesse` (paroles de sagesse : « La guerre se paie en sang — et tant qu'on l'oublie, elle se paie deux fois » ; le bûcher du val s'allume à deux, la Panseuse monte veiller au milieu de ses morts — aucun secret de bestiaire) ; `defier` ou `ECHEC_FINAL` → `panseuse_combat` → `epilogue_combat`.
- **Trois nouvelles fiches au bestiaire** : **Écorché errant** (110 PV, attaque 15–23, faiblesse MAGIE / force ENDURANCE — les coups s'enfoncent dans ses chairs molles ; finisher `trancher_les_coutures`, tell : le gros fil noir qu'il replie contre lui) ; **Charognard des fosses** (140 PV, attaque 17–26, **faiblesse ENDURANCE / force MAGIE** — ses graisses étouffent les flammes, profil rare comme le gobelin et le fossoyeur ; finisher `crever_la_panse`, tell : la panse « tendue à craquer comme une outre trop pleine » gardée hors d'atteinte) ; **Panseuse des morts** (boss, **pas de finisher**, tell « son tablier dévie les lames comme une cuirasse, elle n'est cousue nulle part » : 195 PV, endurance 60, magie 75, attaque 23–35 — entre l'Archiviste 190 et le gardien 200, deuxième plus gros morceau du jeu).
- **Leçon des finishers reconfirmée** : premier passage du test réel 20/21 — « je taillade ses chairs cousues » matchait `trancher_les_coutures` (faux positif). Description resserrée (« l'action doit viser explicitement le fil ou les coutures ; taillader les chairs, même cousues, sans nommer le fil ne suffit pas ») → 21/21. Même méthode que les deux faux positifs corrigés le 2026-07-15.
- **Vérifié** : intégrité du graphe (6 scénarios, 77 scènes : transitions, déclencheurs, ECHEC_FINAL, ennemis, objets, atteignabilité, tells §1.7bis automatisés) ; test web de fumée (menu, lancement, transition d'intro) ; **matching réel Groq 21/21** — énigme du sang (« le sang / le sang versé » acceptés ; « la mort », « la guerre », « l'eau du ruisseau » refusés ; défi et course au bûcher → `defier`), porte du fortin (clé / force / demi-tour ; crochetage → no_match), fouille, et les deux finishers avec leurs anti-fuites (taillader les chairs ≠ le fil ; frapper le dos ≠ la panse).
- Documentation : docs/scenarios/le_val_des_ecorches.md, tableau du README des scénarios, image_prompts.md (4 planches, 23 images au total), TODO.md.

### 2026-07-16 — Refonte d'`image_prompts.md` : bascule photoréaliste + planches d'ambiance
- **Demande utilisateur** : passer tous les scénarios en style **photoréaliste** ; conserver le principe intro + fins, et ajouter « quelques images bien choisies pour mettre dans l'ambiance ».
- **Nouveau style commun** (remplace la peinture épique façon D&D du 2026-07-15) : photogrammes d'un film de dark fantasy en prises de vue réelles — caméra cinéma plein format, 35 mm, lumière pratique, brume volumétrique, matières usées hyper-détaillées, créatures rendues comme des **effets pratiques crédibles** (prothèses/animatroniques de production prestige), grain argentique léger, 16:9. Identique dans les 33 prompts pour verrouiller la cohérence (même « film », même étalonnage) ; l'intro des Cavernes reste l'image de référence de style à passer aux 32 autres générations.
- **Nouvelles planches d'ambiance (10)** — une ou deux scènes fortes par scénario, nommées par id de scène (convention `scene_image_path()`, branchables sans mapping), avec priorité aux scènes où **l'indice de l'énigme est dans le décor** (l'image devient un indice de plus) : cavernes `coffre` + `salle_du_tresor`, golem `porte` + `sanctuaire`, pont `corde_fragile` (le torrent au fond du ravin), Morteroche `grand_rue` (portes griffées de l'intérieur) + `nef` (les morts sans blessure), val `champ_dossements` + `salle_des_blesses` (le sol gorgé de sang, le bûcher par les fenêtres), ruse `piste_forestiere`.
- **Compte : 23 → 33 images** (6 intros, 11 réussites, 6 morts, 10 ambiances). **Tout l'existant est à régénérer, y compris les 4 images du pont** produites en style peinture épique. Formats inchangés (intro 2K/1080p, le reste 960×540, JPEG/WebP si PNG trop lourd) ; TODO.md mis à jour (génération + branchement `app.py` étendu aux planches d'ambiance : afficher l'image de toute scène dont le fichier existe).
- **Vérifié** : 33 chemins d'images, style commun présent dans chaque prompt, zéro reste de l'ancien style, et tous les ids d'ambiance correspondent à des scènes existantes du graphe (contrôle scripté).

### 2026-07-24 — Correctif : accents manquants dans tout le texte français
- **Signalement utilisateur** : le texte du jeu est difficile à lire, les accents sont absents.
- **Diagnostic** : `scenario.py`, `bestiaire.py`, `app.py`, `main.py`, `combat.py`, `llm_providers.py`, les templates HTML/CSS et quelques blocs d'exemple de ce fichier avaient été rédigés **sans aucun accent** — les fichiers étaient déjà en UTF-8 correct, le texte lui-même en était dépourvu. `TODO.md` et ce fichier (hors les blocs d'exemple copiés depuis `scenario.py`) étaient déjà corrects, rédigés plus tard.
- **Correctif** : restauration outillée (dictionnaire hunspell fr_FR filtré aux mots sans ambiguïté) puis relecture manuelle complète des six fichiers Python et des gabarits pour trancher chaque homographe ambigu (a/à, ou/où, la/là, et une trentaine de participes passés déguisés en présent, ex. « pose » vs « posé », « cede » vs « cédé »/« cède » selon le contexte). Les identifiants de code (clés de scène, slugs) n'ont jamais été touchés (comparaison AST avant/après).
- **Vérifié** : import des six modules, six scénarios et bestiaire intacts, parcours `/` → `/start` → `/play` via le client de test Flask, texte rendu correctement accentué.

### 2026-07-24 — Nouveau scénario de science-fiction : Le Vaisseau Fantôme (§1.9, §1.9bis)
- **Demande utilisateur** : créer une histoire de science-fiction sur le modèle du pont (piste notée au TODO depuis le 2026-07-16).
- **`le_vaisseau_fantome`** (7 scènes, 84 au total) — premier scénario de science-fiction, construit d'emblée sur le modèle du pont (le plus court des modèles, sans fouille/boucle de clé) : un vaisseau-monde disparu depuis quatre siècles, dérivant en silence. Ce qui a mis fin à l'équipage n'est ni une créature ni un accident : c'est **le vide** lui-même. Parcours : intro (silence « plus profond qu'aucun silence ») → `sas_endommage` (jugement, l'air qui fuit « vers le vide ») → **Drone de maintenance** → `epreuve_de_la_conscience`.
- **L'épreuve de la Conscience** (énigme, `max_attempts: 3`, `riddle_master`) : « je n'ai ni bouche ni poumons, et pourtant j'avale tout ce qui respire ; je suis plus froid que la mort et plus silencieux qu'une tombe ; je n'ai pas de fond, et pourtant chaque chose finit par m'y trouver ; entre les étoiles, je suis tout ce qui reste » → **le vide**. L'indice est semé sur tout le parcours (silence de l'intro, air qui fuit au sas, énoncé même de l'épreuve). Bonne réponse → `epilogue_sagesse` (la Conscience révèle la mémoire de bord et s'éteint dans un silence « presque paisible » — aucun secret de bestiaire) ; `defier` ou `ECHEC_FINAL` → `conscience_combat` → `epilogue_combat`.
- **Deux nouvelles fiches au bestiaire** : **Drone de maintenance** (115 PV, attaque 14–22, faiblesse MAGIE / force ENDURANCE ; finisher `griller_le_noyau`, tell : le noyau énergétique qui pulse sur son dos, « le seul signe qu'il fonctionne encore ») ; **Conscience de l'Horizon** (boss, **pas de finisher**, incorporelle — tell dans l'intro : elle « n'a pas de corps », elle est « partout à la fois dans les parois du vaisseau » : 188 PV, endurance 45, magie 90, attaque 23–34 — calibrée entre la Dame de la Veillée 185 et l'Archiviste 190, profil spectral comme eux).
- **Vérifié** : intégrité du graphe (7 scénarios, 84 scènes : transitions, déclencheurs, ECHEC_FINAL, ennemi connu, atteignabilité depuis `start`) ; simulation Monte-Carlo (8000 combats × 4 profils) : drone 1,6–4,3 % de morts selon profil, Conscience seule 7,7 % (profil avisé) à 31,5 % (profil prudent), 18,4 % au profil équilibré (comparable au gardien) ; enchaînement drone → Conscience sans repos ~75 % de morts (chemin combat volontairement punitif, l'énigme reste la vraie porte de sortie) ; **matching réel Groq 15/15** — énigme du vide (« le vide/l'espace/le néant » acceptés ; « le silence », « la mort », « les étoiles », « le froid » refusés) et finisher du drone (viser le noyau matche ; viser le bras, la lentille, ou le pousser dans le vide par la brèche — absent de sa description — ne matchent pas) ; narration réelle du `riddle_master` sur une mauvaise réponse (« le silence ») : la Conscience confronte la proposition sans révéler la solution.
- Documentation : docs/scenarios/le_vaisseau_fantome.md, tableau du README des scénarios, TODO.md.

### 2026-07-25 — Correctif : jetons d'enum accentués dans les prompts (régression du correctif accents)
- **Signalement utilisateur** : erreur 400 `tool_use_failed` en jeu sur une scène narrative du Vaisseau Fantôme — le modèle répondait `"roll_outcome": "RÉUSSITE"` alors que le schéma n'accepte que `REUSSITE`.
- **Diagnostic** : la restauration des accents du 2026-07-24 avait accentué les **littéraux d'enum cités dans les textes de prompt** (règles et exemples few-shot : `RÉUSSITE`, `ÉCHEC`, `DÉFEND`) alors que les schémas JSON étaient restés — correctement — sans accent. Le modèle imite les exemples, la validation refuse sa réponse.
- **Correctif** : tous les jetons cités dans les prompts, commentaires et contextes mécaniques réalignés sur les valeurs exactes des enums (`REUSSITE`, `ECHEC`, `DEFEND`) dans `llm_providers.py`, `main.py`, `combat.py`, `scenario.py`. Règle à retenir : **tout littéral que le modèle doit produire s'écrit exactement comme dans le schéma, accents compris** — les futurs passages d'orthographe ne doivent jamais toucher les jetons en capitales.
- **En plus** : le modèle produit parfois (~1 tirage sur 10 au pire) un appel d'outil malformé (JSON cassé) → même erreur 400 côté joueur. `OpenAIProvider._call_tool` (hérité par Groq/Ollama) fait désormais **une unique relance** sur `tool_use_failed` ; toute autre erreur 400 remonte immédiatement.
- **Vérifié** : imports, schémas et prompts sans jeton accentué (assertions scriptées) ; matching réel Groq — 10/10 tirages narratifs valides sur la scène fautive, classification `DEFEND` correcte ; relance testée sur client factice (3 cas : relance puis succès, autre 400 sans relance, double échec remonte après 2 tentatives).
