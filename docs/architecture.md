# Architecture

Comment le jeu est construit, en une lecture. Le *pourquoi* de chaque décision, daté et
chiffré, est dans [`REGLES_JEU.md`](../REGLES_JEU.md) — ce document-ci n'en est que la
carte.

## Le principe

> Le modèle de langage **classe** et **raconte**. Le code Python **calcule**.

Tout découle de là. Le modèle ne voit jamais une jauge qu'il pourrait modifier, ne
produit jamais un nombre, ne choisit jamais une transition. Il reçoit du texte libre et
rend une catégorie ; puis il reçoit un résultat déjà calculé et le met en mots.

Conséquence pratique : **la totalité de la mécanique est testable sans réseau**, et une
partie ne peut pas dériver parce que le modèle a eu une idée.

## Les modules

```mermaid
graph TD
    app[app.py<br/>interface web Flask] --> main
    console[main.py<br/>moteur console] --> main
    main[fonctions pures<br/>new_player, apply_rest, resolve_puzzle,<br/>apply_puzzle_attempt, resolve_transition]
    app --> combat
    console --> combat
    combat[combat.py<br/>dégâts, ripostes, ressources]
    app --> llm
    console --> llm
    llm[llm_providers.py<br/>6 fournisseurs + chaîne de repli]
    main --> scenario
    combat --> bestiaire
    scenario[scenario.py<br/>8 scénarios, 97 scènes] --> md[scenario_md.py<br/>scénarios de fichier]
    bestiaire[bestiaire.py<br/>18 créatures]
    app --> tr[translations.py<br/>miroir anglais]
    valid[valider_scenarios.py<br/>contrat de graphe] -.contrôle.-> scenario
    valid -.contrôle.-> bestiaire
```

`main.py` est à la fois le moteur console **et** la bibliothèque de fonctions pures que
l'interface web réutilise : les deux interfaces partagent exactement la même mécanique,
sans duplication. C'est ce qui garantit qu'une partie se déroule pareil au terminal et
au navigateur.

## Un tour de jeu

Cinq types de scène. Deux ne coûtent aucun appel au modèle (`narration`, `rest`), trois
en coûtent :

| Type | Appels | Ce que le modèle décide |
|---|---|---|
| `narration` | — | rien : le texte est écrit, l'unique issue est `continue` |
| `rest` | — | rien : la restauration est une fraction fixe |
| `narrative` | 1 | l'issue (`REUSSITE`/`PARTIEL`/`ECHEC`) **et** la narration, en un appel |
| `enigme` | 2 | quel déclencheur correspond (s'il y en a un), puis la narration |
| `combat` | 2 | la catégorie d'action et son intensité, puis la narration |

### Le combat, en détail

```
   « j'approche ma torche de ses gris-gris »
                    │
                    ▼
   ┌────────────────────────────────────────┐
   │ 1. get_action_classification()         │   appel d'outil FORCÉ, schéma strict
   │    → ATTACK / REUSSITE / MOYEN / MAGIE │   (+ matched_finisher, si l'ennemi
   │                                        │    en a un : le schéma est construit
   └────────────────────────────────────────┘    dynamiquement pour l'inclure)
                    │
                    ▼
   ┌────────────────────────────────────────┐
   │ 2. resolve_action()  — Python seul     │   dégâts = % des PV max × faiblesse
   │    enemy_dmg=72, player_dmg=11         │   × jet ; riposte ; jauges ; issue
   │    next_scene_trigger="none"           │
   └────────────────────────────────────────┘
                    │
                    ▼
   ┌────────────────────────────────────────┐
   │ 3. get_action_narrative()              │   reçoit build_resolution_context() :
   │    → « Les gris-gris s'embrasent… »    │   personnalité de l'ennemi, sévérité
   └────────────────────────────────────────┘   du coup, état des deux camps, issue
```

L'étape 3 reçoit le résultat **réel** : la narration ne peut pas décrire un coup
dévastateur sur une égratignure, ni tuer un ennemi qui tient encore debout.

### La mise à mort cachée (*finisher*)

Chaque créature non-boss a une faille qui l'abat en un geste, **déterministe** : aucun
jet, aucun coût, aucune riposte. La récompense, c'est la connaissance — un dé qui
pourrait la rater saboterait la progression par la connaissance.

Elle se devine par un *tell* semé dans le texte d'introduction de la créature (« il
agrippe ses gris-gris sitôt qu'une flamme s'approche »). Le tell est une **donnée de la
fiche**, pas une convention : `valider_scenarios.py` vérifie qu'il figure bien dans
l'intro, dans les deux langues, y compris quand une scène remplace cette intro.

Le matching est gratuit : le champ `matched_finisher` est ajouté au schéma de
classification déjà envoyé — zéro appel supplémentaire.

## Les énigmes, et l'anti-fuite

Une scène `enigme` porte des déclencheurs (`triggers`) : un `match` en langue
naturelle, éventuellement un objet requis ou donné. Deux appels, et la séparation entre
eux est **la** garantie du jeu :

- l'appel de **matching** voit les déclencheurs — donc les solutions ;
- l'appel de **narration** ne les voit jamais : il reçoit la situation, l'action du
  joueur, et le résultat mécanique.

La consigne ne suffit pourtant pas. Quand la réponse appartient au vocabulaire naturel
du décor, le narrateur la lâche (2 fois sur 10 en mesure réelle). D'où
`solution_words` : une garde déterministe qui relit la narration, relance deux fois,
puis se replie sur un texte sobre bâti à partir des indices de la scène.

`max_attempts` ajoute un compte à rebours : la dernière tentative ratée bascule sur
l'issue réservée `ECHEC_FINAL` — typiquement le combat de boss que la bonne réponse
aurait évité.

## Où vit l'état

| Quoi | Où | Pourquoi |
|---|---|---|
| Partie en cours (scène, joueur, ennemi, essais) | session Flask (cookie signé) | tient dans les ~4 Ko du cookie |
| Journal de partie (toute la narration accumulée) | **côté client** — DOM + `sessionStorage` | le cookie déborderait ; le journal ne fait que s'ajouter |
| Langue de la partie | `session["game_lang"]`, figée au lancement | distincte de la préférence du menu : basculer en cours de partie mélangerait deux langues dans un journal déjà écrit |

Chaque `POST /play` répond en JSON — des fragments HTML à **ajouter** au journal, jamais
un remplacement d'écran.

Un tour se joue en **deux temps** : une soumission calcule et affiche le résultat sans
avancer ; c'est la suivante (« Continuer ») qui déclenche la transition. Sans quoi le
joueur ne lirait jamais le résultat de son action.

## Les fournisseurs

Six implémentations derrière une interface unique (`LLMProvider`), en deux familles :

- **appel d'outil forcé** — Anthropic, OpenAI, Groq : le schéma contraint la réponse,
  les valeurs d'enum sont garanties ;
- **mode `json_object`** — Ollama, Z.ai : l'API n'accepte pas `tool_choice` forcé. Les
  prompts `*_JSON_MODE` réécrivent le contrat en texte, avec dé-balisage et
  rabattements. On y perd l'enum contraint, **d'où l'audit obligatoire avant service**.

`FallbackProvider` les enchaîne. La distinction qui compte : une erreur de **quota**
fait basculer (et mémorise le délai de reprise, extrait de l'erreur), une erreur
**réelle** remonte — un bug masqué par un repli est un bug invisible.

## Ce que le code garantit, et qui ne se voit pas en le lisant

Ces invariants sont tenus par les tests (`tests/`) et par `valider_scenarios.py` :

- abattre un ennemi supprime sa riposte : **le tour de la victoire ne peut jamais être
  celui de la mort** ;
- une action ratée par épuisement de ressource ne prélève rien ;
- un objet ne se ramasse jamais deux fois ;
- toute scène est atteignable, et `END_VICTORY` joignable, dans chaque scénario ;
- une créature avec un *finisher* porte son *tell* dans son intro, dans les deux langues ;
- un `max_attempts` sans issue `ECHEC_FINAL` est une erreur bloquante ;
- une scène ajoutée sans son anglais rend le test de complétude rouge ;
- un fichier de scénario fautif est écarté, jamais fatal.

## Pour aller plus loin

- [`REGLES_JEU.md`](../REGLES_JEU.md) — journal de conception complet, par sections datées
- [`fournisseurs_llm.md`](fournisseurs_llm.md) — étude comparative, quotas mesurés, audits
- [`etude_scenario_markdown.md`](etude_scenario_markdown.md) — le format de contribution, sa conception
- [`scenarios/`](scenarios/) — une fiche de référence par scénario (graphe et transitions)
