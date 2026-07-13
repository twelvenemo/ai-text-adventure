# Les Cavernes Oubliées (`les_cavernes_oubliees`)

> Documentation de référence du scénario — à mettre à jour à **chaque** modification de
> ce scénario dans `scenario.py` (voir [README.md](README.md)).

## Fiche

| | |
|---|---|
| Scènes | 15 (2 énigmes, 4 combats, 2 narratives, 1 repos, 6 narrations) |
| Ennemis | Gobelin éclaireur (60 PV), Troll des cavernes (150 PV, faiblesse cachée MAGIE) |
| Objets | Petite clé rouillée (`cle_rouillee`), Arme ancienne gravée de runes (`arme_arcanique`) |
| Particularités | Scénario de test du système énigme/inventaire (§1.13) ; seule **boucle de retour** du jeu |

## Schéma du graphe

```
                        ┌───────────────────┐
                        │ intro (narration) │
                        └─────────┬─────────┘
                                  ▼
                     ┌────────────────────────┐
                     │ eboulement (jugement)  │
                     │ +15 endurance / −10 PV │
                     └───┬────────────────┬───┘
              REUSSITE / PARTIEL        ECHEC
                         │                │
                         ▼                ▼
              ┌──────────────────┐  ┌──────────────────────────┐
              │ gobelin (combat) │  │ chemin_parallele (narr.) │
              └────────┬─────────┘  └────────────┬─────────────┘
                       │                         ▼
                       │            ┌────────────────────────────┐
                   victoire         │ gobelin_embuscade (combat) │
                       │            └────────────┬───────────────┘
                       │                     victoire
                       ▼                         │
              ┌──────────────────────────────────┴──┐
              │      cadavre_gobelin (ÉNIGME)       │
              │  fouiller  → +Petite clé rouillée   │
              │  continuer → rien                   │
              └──────────────────┬──────────────────┘
                                 ▼
                       ┌───────────────────┐
                       │ repos (+50% E/M)  │
                       └─────────┬─────────┘
                                 ▼
                    ┌─────────────────────────┐
                    │ corridor_piege (jugem.) │
                    │  +15 magie / −80 PV (!) │
                    └────────────┬────────────┘
                          toutes issues
                                 ▼
        ┌────────────────────────────────────────────┐
   ┌───►│              coffre (ÉNIGME)               │
   │    │  ouvrir_avec_cle (clé requise) → +arme     │
   │    │  forcer → réveille le troll                │
   │    │  rebrousser_chemin → demi-tour             │
   │    └───────┬──────────────┬──────────────┬──────┘
   │     ouvrir_avec_cle     forcer    rebrousser_chemin
   │            │              │              │
   │            ▼              ▼              ▼
   │   ┌────────────────┐ ┌───────────────┐ ┌────────────────────────┐
   │   │ troll (combat) │ │troll_embuscade│ │ retour_cadavre (narr.) │
   │   └───────┬────────┘ │   (combat)    │ └───────────┬────────────┘
   │       victoire       └───────┬───────┘             ▼
   │           │              victoire     ┌────────────────────────────┐
   │           ▼                  │        │ cadavre_gobelin_retour     │
   │   ┌──────────────────────┐   │        │ (ÉNIGME)  fouiller → +clé  │
   │   │ epilogue (narration) │◄──┘        │           repartir → rien  │
   │   └──────────┬───────────┘            └────────────┬───────────────┘
   │              ▼                          fouiller / repartir
   │        VICTOIRE FINALE                              ▼
   │                                       ┌────────────────────────┐
   └───────────────────────────────────────┤ retour_coffre (narr.)  │
                                           └────────────────────────┘
```

Issues implicites (défaite sur PV ≤ 0, fuite en combat) : voir [README.md](README.md).

## Acte 1 — l'entrée des cavernes

- **`intro`** (narration) : pose la légende du trésor. Aucun appel LLM.
- **`eboulement`** (narrative, mode `jugement`, +15 endurance / −10 PV) : premier
  embranchement. Une bonne méthode pour dégager le passage (REUSSITE/PARTIEL) mène au
  combat **`gobelin`** frontal, dont l'`intro_override` est ancré dans le boyau tout
  juste dégagé. Un ECHEC détourne vers **`chemin_parallele`** (narration de liaison)
  puis **`gobelin_embuscade`** — même ennemi, intro d'arrivée surprise. Embranchement
  *narratif* : les deux branches convergent ensuite.

## Acte 2 — le cadavre et la clé (cœur du système énigme)

Les deux combats gobelin, en cas de victoire, mènent à **`cadavre_gobelin`** (énigme).
Le texte suggère la fouille sans la forcer (« sa besace de cuir, à moitié ouverte, a
répandu quelques breloques »). Deux déclencheurs :

| Déclencheur | Effet | Mène à |
|---|---|---|
| `fouiller` | +**Petite clé rouillée** (seul endroit du chemin aller où l'obtenir) | `repos` |
| `continuer` | rien — le joueur pressé passe à côté sans le savoir | `repos` |

Toute autre action est un `no_match` : narration d'échec neutre, on reste sur la scène.

- **`repos`** (rest) : restaure 50 % d'endurance et de magie.
- **`corridor_piege`** (narrative, `jugement`, +15 magie / −80 PV) : le moment le plus
  dangereux du scénario — déclencher le piège avec des PV déjà entamés peut tuer
  (fallback `END_DEFEAT`). Toutes les issues mènent à `coffre`.

## Acte 3 — le coffre scellé

**`coffre`** (énigme centrale), trois déclencheurs :

| Déclencheur | Condition | Effet | Mène à |
|---|---|---|---|
| `ouvrir_avec_cle` | clé rouillée dans l'inventaire | +**Arme ancienne gravée de runes** | `troll` (combat normal) |
| `forcer` | aucune | la rune explose, vacarme | `troll_embuscade` (combat plus brutal d'entrée) |
| `rebrousser_chemin` | aucune | demi-tour | `retour_cadavre` (la boucle) |

Cas d'échec (on **reste sur la scène** pour retenter) :

- **Serrure sans la clé** : le déclencheur matche mais l'inventaire est vide → échec
  « objet manquant », narré via le `missing_hint` sans dire où trouver la clé.
- **Toute autre idée** (crocheter, observer la rune, prier…) : `no_match`, narration
  d'échec sans indice. Blocage assumé — la sortie de secours est `rebrousser_chemin`.

`forcer` n'est **pas** un échec mais un choix valide et coûteux (il conserve l'ancien
embranchement « la rune réveille le troll »). Le joueur sans clé a donc trois issues
réelles : forcer, retourner chercher la clé, ou chercher encore.

## La boucle de retour

Construite pour pouvoir revenir chercher la clé oubliée :

`coffre` —`rebrousser_chemin`→ **`retour_cadavre`** (narration : on repasse le corridor
piégé *sans risque*, les dalles sont repérées) → **`cadavre_gobelin_retour`** →
**`retour_coffre`** (narration) → retour à **`coffre`**.

`cadavre_gobelin_retour` est une **seconde instance** de la fouille, nécessaire parce
que le graphe est unidirectionnel : la première instance transitionne vers `repos`,
celle-ci vers `retour_coffre`. Ses deux déclencheurs (`fouiller`, `repartir`) mènent au
même endroit — seul le contenu de l'inventaire change. Idempotence : refouiller en ayant
déjà la clé est détecté par `resolve_puzzle` (`already_looted`), la narration décrit une
dépouille déjà fouillée, sans dupliquer la clé. La boucle est parcourable à l'infini
sans casser l'état.

## Acte final

**`troll`** ou **`troll_embuscade`** (même ennemi, 150 PV, faiblesse cachée MAGIE —
l'arme arcanique du coffre est l'indice narratif qui pousse vers une action magique),
puis **`epilogue`** → `END_VICTORY`.

## Pistes d'évolution notées

- La clé n'a d'usage qu'au coffre, et l'arme arcanique n'a **aucun** effet mécanique
  (le combat ne connaît pas encore l'inventaire — voir TODO.md). Levier le plus
  intéressant pour étoffer : des objets ramassés en énigme qui changent réellement un
  combat ou en débloquent une autre.
