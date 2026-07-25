# Le Vaisseau Fantôme (`le_vaisseau_fantome`)

> Documentation de référence du scénario — à mettre à jour à **chaque** modification de
> ce scénario dans `scenario.py` (voir [README.md](README.md)).

## Fiche

| | |
|---|---|
| Scènes | 7 (1 narrative, 1 énigme, 2 combats, 3 narrations) |
| Ennemis | Drone de maintenance (115 PV, finisher : le noyau énergétique), **Conscience de l'Horizon (188 PV, boss évitable)** |
| Objets | aucun |
| Particularités | **Premier scénario de science-fiction** (2026-07-24), construit sur le modèle du pont : énigme à essais limités (`max_attempts: 3`, `riddle_master`), boss évitable en acte final, deux épilogues (sagesse / combat). Aucun secret de bestiaire en récompense |

## Le pitch

L'Horizon, vaisseau-monde parti coloniser une étoile lointaine, dérive depuis quatre
siècles, porté disparu. Ce qui a mis fin à l'équipage n'est ni une créature ni un
accident : c'est **le vide** lui-même, et toute l'aventure sème cet indice jusqu'à
l'épreuve finale — le silence de l'intro, l'air qui fuit vers le vide au sas, et les
mots mêmes de la Conscience qui garde le poste de commandement.

## Schéma du graphe

```
           ┌───────────────────┐
           │ intro (narration) │  silence "plus profond qu'aucun silence" (indice n°1)
           └─────────┬─────────┘
                     ▼
   ┌──────────────────────────────┐
   │  sas_endommage (jugement)   │  l'air fuit "vers le vide" (indice n°2)
   │   +15 endurance / −10 PV    │
   └────────────┬─────────────────┘
            toutes issues
                     ▼
     ┌─────────────────────────────┐
     │ patrouille_du_drone (combat)│
     │  Drone de maintenance 115PV │
     └──────────────┬───────────────┘
                victoire
                     ▼
 ┌─────────────────────────────────────────┐
 │   epreuve_de_la_conscience (ÉNIGME)     │  indice n°3 : "j'avale tout ce qui
 │ « Je n'ai ni bouche ni poumons… »       │  respire", "je n'ai pas de fond",
 │        3 essais (max_attempts)          │  "entre les étoiles"
 │  bonne_reponse → passage libre          │
 │  defier        → combat                │
 │  ECHEC_FINAL   → combat                 │
 └───────┬──────────────┬──────────────────┘
   bonne_reponse   defier / ECHEC_FINAL
           │                │
           │                ▼
           │     ┌─────────────────────────────┐
           │     │   conscience_combat (BOSS)  │
           │     │ Conscience de l'Horizon 188 │
           │     └─────────────┬─────────────────┘
           │              victoire
           ▼                  ▼
┌────────────────────┐ ┌───────────────────┐
│  epilogue_sagesse  │ │  epilogue_combat  │
│    (narration)     │ │    (narration)    │
└─────────┬──────────┘ └─────────┬─────────┘
          ▼                      ▼
              VICTOIRE FINALE
```

Issues implicites (défaite sur PV ≤ 0, fuite en combat) : voir [README.md](README.md).

## Détail des scènes

- **`intro`** (narration) : découverte de l'épave de l'Horizon, dérivant depuis quatre
  siècles. Premier indice : un silence « plus profond qu'aucun silence que vous ayez
  jamais connu ».
- **`sas_endommage`** (narrative, `jugement`, +15 endurance / −10 PV) : se frayer un
  passage dans le sas coincé sans élargir la brèche. Deuxième indice : une fissure
  siffle, « de l'air fuit vers le vide ». Pas d'embranchement, seules les jauges
  varient.
- **`patrouille_du_drone`** (combat, `drone_de_maintenance`) : 115 PV, l'ennemi
  intermédiaire. Sa victoire mène à l'épreuve de la Conscience.

## L'épreuve de la Conscience (`epreuve_de_la_conscience`)

L'intelligence de bord, fusionnée au réacteur du vaisseau après des siècles
d'isolement, garde la mémoire de l'équipage disparu et pose une énigme :

> « Je n'ai ni bouche ni poumons, et pourtant j'avale tout ce qui respire ; je suis
> plus froid que la mort et plus silencieux qu'une tombe ; je n'ai pas de fond, et
> pourtant chaque chose finit par m'y trouver ; entre les étoiles, je suis tout ce qui
> reste. Qui suis-je ? Tu as trois chances. »

**Réponse : le vide** (variantes acceptées : l'espace, le néant, le vide spatial) —
l'indice est semé dans tout le décor : le silence de l'intro, l'air qui fuit vers le
vide au sas, et l'énoncé même de l'épreuve (« j'avale tout ce qui respire », « je n'ai
pas de fond », « entre les étoiles »).

| Déclencheur | Action | Mène à |
|---|---|---|
| `bonne_reponse` | le vide / l'espace / le néant / le vide spatial | `epilogue_sagesse` (aucun combat) |
| `defier` | attaquer la Conscience, refuser l'épreuve, forcer l'accès sans répondre | `conscience_combat` |
| `ECHEC_FINAL` (issue réservée) | 3 tentatives ratées (`max_attempts: 3`) | `conscience_combat` |

La scène porte un **`riddle_master`** (persona : voix synthétique posée, presque
humaine dans sa lassitude, digne et sans moquerie, pèse chaque réponse comme un
capteur analyse un signal). Vérifié en matching réel (Groq, 10/10) : « le silence »,
« la mort », « les étoiles », « le froid » ne matchent pas ; « le vide », « l'espace »,
« le néant qui nous entoure », « le vide spatial » matchent.

## Le boss et les épilogues

- **`conscience_combat`** (combat, `conscience_de_lhorizon`) : **188 PV**, endurance
  45, magie 90, attaque 23–34, force cachée ENDURANCE, faiblesse cachée MAGIE.
  Personnalité : froide et digne, combat sans acharnement « comme un système qui
  applique un protocole plutôt qu'une volonté », devient erratique quand sérieusement
  blessée. **Pas de finisher** (boss « dur à cuire », incorporel — sa voie
  intelligente est l'énigme). Calibrée entre la Dame de la Veillée (185) et
  l'Archiviste (190) ; validée par simulation Monte-Carlo (8000 combats × 4 profils) :
  ~18 % de morts profil équilibré seul, ~8 % profil avisé qui exploite la faiblesse
  magie ; enchaînement drone → conscience sans repos ~75 % de morts (chemin combat
  volontairement punitif).
- **`epilogue_sagesse`** (narration) → `END_VICTORY` : la Conscience s'adoucit,
  révèle la mémoire de bord (derniers journaux de l'équipage) et s'éteint dans un
  silence « presque paisible ». **Aucun secret de bestiaire** (convention en place
  depuis 2026-07-15).
- **`epilogue_combat`** (narration) → `END_VICTORY` : la Conscience s'éteint à travers
  les parois du vaisseau ; le joueur récupère la mémoire de bord seul, avec le
  sentiment amer d'avoir éteint la dernière chose qui se souvenait de l'équipage.

## Finishers en jeu dans ce scénario

- **Drone de maintenance** : `griller_le_noyau` — frapper, percer ou surcharger le
  noyau énergétique visible sur son dos (tell dans l'intro : « un noyau énergétique
  pulse d'une lueur bleue irrégulière — le seul signe qu'il fonctionne encore »).
  Vérifié en matching réel (Groq, 5/5) : viser le noyau matche, viser le bras ou la
  lentille (ou tenter de le pousser dans le vide, absent de sa description) ne matche
  pas.
- **Conscience de l'Horizon** : aucun (boss).
