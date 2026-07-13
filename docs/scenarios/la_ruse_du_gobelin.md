# La Ruse du Gobelin (`la_ruse_du_gobelin`)

> Documentation de référence du scénario — à mettre à jour à **chaque** modification de
> ce scénario dans `scenario.py` (voir [README.md](README.md)).

## Fiche

| | |
|---|---|
| Scènes | 5 (1 narrative, 2 combats, 2 narrations) |
| Ennemi | Gobelin éclaireur (60 PV, faiblesse cachée ENDURANCE) |
| Objets | aucun |
| Particularités | Un embranchement qui change l'**intro du combat** (face-à-face vs surprise) ; réutilise l'ennemi des Cavernes Oubliées avec des `intro_override` propres |

## Schéma du graphe

```
           ┌───────────────────┐
           │ intro (narration) │
           └─────────┬─────────┘
                     ▼
     ┌──────────────────────────────┐
     │ piste_forestiere (jugement)  │
     │      +15 magie / −10 PV      │
     └─────┬──────────────────┬─────┘
  REUSSITE / PARTIEL        ECHEC
           │                  │
           ▼                  ▼
┌───────────────────────┐ ┌────────────────────────────────┐
│ confrontation (combat)│ │ confrontation_surprise (combat)│
└───────────┬───────────┘ └───────────────┬────────────────┘
        victoire                      victoire
            │                             │
            ▼                             │
  ┌──────────────────────┐                │
  │ epilogue (narration) │◄───────────────┘
  └──────────┬───────────┘
             ▼
       VICTOIRE FINALE
```

Issues implicites (défaite sur PV ≤ 0, fuite en combat) : voir [README.md](README.md).

## Détail des scènes

- **`intro`** (narration) : un gobelin a dérobé l'heirloom sacré du village ; les
  anciens chargent le joueur de le retrouver dans la forêt voisine.
- **`piste_forestiere`** (narrative, `jugement`, +15 magie / −10 PV) : suivre la bonne
  piste demande de lire correctement les indices au sol. REUSSITE/PARTIEL →
  **`confrontation`** (le joueur rattrape le gobelin, face-à-face dans une clairière) ;
  ECHEC → **`confrontation_surprise`** (le gobelin a repéré le joueur le premier et
  bondit d'un fourré).
- **`confrontation` / `confrontation_surprise`** (combat, `gobelin_eclaireur`) : 60 PV,
  force cachée MAGIE, faiblesse cachée ENDURANCE. Personnalité : rapide et narquois,
  fuyant quand acculé. Même ennemi que dans les Cavernes Oubliées — seuls les
  `intro_override` changent.
- **`epilogue`** (narration) → `END_VICTORY` : l'heirloom retrouve sa place au village.
