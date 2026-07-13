# L'Antre du Golem (`lantre_du_golem`)

> Documentation de référence du scénario — à mettre à jour à **chaque** modification de
> ce scénario dans `scenario.py` (voir [README.md](README.md)).

## Fiche

| | |
|---|---|
| Scènes | 6 (2 narratives, 2 combats, 2 narrations) |
| Ennemi | Golem de pierre (170 PV, faiblesse cachée MAGIE) |
| Objets | aucun |
| Particularités | Scénario linéaire avec un seul embranchement (la porte) ; le plus gros sac de PV du bestiaire |

## Schéma du graphe

```
        ┌───────────────────┐
        │ intro (narration) │
        └─────────┬─────────┘
                  ▼
   ┌───────────────────────────┐
   │ couloir_effondre (jugem.) │
   │  +15 endurance / −10 PV   │
   └─────────────┬─────────────┘
           toutes issues
                  ▼
        ┌───────────────────┐
        │  porte (jugement) │
        │ +15 end. / −10 PV │
        └───┬───────────┬───┘
  REUSSITE / PARTIEL  ECHEC
            │           │
            ▼           ▼
  ┌────────────────┐ ┌─────────────────────────┐
  │ golem (combat) │ │ golem_embuscade (combat)│
  └───────┬────────┘ └────────────┬────────────┘
      victoire                victoire
            │                     │
            ▼                     │
  ┌──────────────────────┐        │
  │ epilogue (narration) │◄───────┘
  └──────────┬───────────┘
             ▼
       VICTOIRE FINALE
```

Issues implicites (défaite sur PV ≤ 0, fuite en combat) : voir [README.md](README.md).

## Détail des scènes

- **`intro`** (narration) : un temple englouti abriterait le dernier gardien de pierre
  d'un ordre disparu.
- **`couloir_effondre`** (narrative, `jugement`, +15 endurance / −10 PV) : trouver un
  chemin à travers les gravats. Pas d'embranchement — toutes les issues mènent à
  `porte`, seule la jauge encaisse la différence.
- **`porte`** (narrative, `jugement`, +15 endurance / −10 PV) : le seul embranchement.
  Une méthode correcte pour actionner le mécanisme (REUSSITE/PARTIEL) mène au combat
  **`golem`** normal ; forcer maladroitement (ECHEC) mène à **`golem_embuscade`** —
  même ennemi, mais l'`intro_override` décrit le golem réveillé par le mécanisme qui
  charge avant que le joueur ait repris ses esprits.
- **`golem` / `golem_embuscade`** (combat, `golem_de_pierre`) : 170 PV, force cachée
  ENDURANCE, faiblesse cachée MAGIE. Personnalité : silencieux, implacable, ses
  craquelures s'élargissent à mesure qu'il s'affaiblit.
- **`epilogue`** (narration) → `END_VICTORY` : le secret de l'ordre disparu.
