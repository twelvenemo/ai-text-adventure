# L'Embuscade du Pont (`lembuscade_du_pont`)

> Documentation de référence du scénario — à mettre à jour à **chaque** modification de
> ce scénario dans `scenario.py` (voir [README.md](README.md)).

## Fiche

| | |
|---|---|
| Scènes | 4 (1 narrative, 1 combat, 2 narrations) |
| Ennemi | Bandit des trois chemins (90 PV, faiblesse cachée MAGIE) |
| Objets | aucun |
| Particularités | Scénario court volontaire (« petite histoire »), **sans embranchement** — démontre qu'un scénario complet tient en 4 scènes |

## Schéma du graphe

```
        ┌───────────────────┐
        │ intro (narration) │
        └─────────┬─────────┘
                  ▼
   ┌──────────────────────────┐
   │ corde_fragile (jugement) │
   │  +15 endurance / −10 PV  │
   └────────────┬─────────────┘
          toutes issues
                  ▼
      ┌────────────────────┐
      │ embuscade (combat) │
      └──────────┬─────────┘
             victoire
                  ▼
      ┌──────────────────────┐
      │ epilogue (narration) │
      └──────────┬───────────┘
                 ▼
           VICTOIRE FINALE
```

Issues implicites (défaite sur PV ≤ 0, fuite en combat) : voir [README.md](README.md).

## Détail des scènes

- **`intro`** (narration) : la route de la capitale passe par un vieux pont suspendu à
  la réputation douteuse.
- **`corde_fragile`** (narrative, `jugement`, +15 endurance / −10 PV) : traverser le
  pont usé demande de la technique, pas de la force. Aucun embranchement — toutes les
  issues mènent à `embuscade`, seules les jauges varient.
- **`embuscade`** (combat, `bandit_des_trois_chemins`) : 90 PV, force cachée ENDURANCE,
  faiblesse cachée MAGIE. Personnalité : arrogant et calculateur, provoque verbalement,
  peut feindre la faiblesse.
- **`epilogue`** (narration) → `END_VICTORY` : la voie vers la capitale est libre.
