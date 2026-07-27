# La Ruse du Gobelin (`la_ruse_du_gobelin`)

> Documentation de référence du scénario — à mettre à jour à **chaque** modification de
> ce scénario dans `scenario.py` (voir [README.md](README.md)).

## Fiche

| | |
|---|---|
| Scènes | 9 (1 narrative, 1 énigme, 3 combats, 4 narrations) |
| Ennemis | Gobelin éclaireur (60 PV, finisher : gris-gris), **Ancien de la forêt (175 PV, boss évitable)** |
| Objets | aucun |
| Particularités | Le **scénario d'initiation** (refonte 2026-07-27 sur le modèle du pont) : ennemi et boss les plus abordables du jeu ; embranchement qui change l'**intro du combat** (face-à-face vs surprise) ; **épreuve de l'Ancien** (énigme à 3 essais, réponse : **la trace**) dont l'indice est le geste même du joueur (il lit des traces depuis l'intro) ; premier usage de la garde anti-fuite **`solution_words`** (§1.13) ; aucun secret de bestiaire en récompense |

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
│    Gobelin, 60 PV     │ │        Gobelin, 60 PV          │
└───────────┬───────────┘ └───────────────┬────────────────┘
        victoire                      victoire
            │                             │
            ▼                             │
 ┌─────────────────────────┐              │
 │ butin_disparu (narration)│◄────────────┘
 │  la relique n'y est pas  │
 └────────────┬─────────────┘
              ▼
   ┌───────────────────────────────────────┐
   │     epreuve_de_lancien (ÉNIGME)       │
   │ « Je nais sous chaque pas… qui suis-je?»│
   │        3 essais (max_attempts)        │
   │  bonne_reponse → passage libre        │
   │  defier        → combat               │
   │  ECHEC_FINAL   → combat               │
   └───────┬──────────────┬────────────────┘
     bonne_reponse   defier / ECHEC_FINAL
           │                │
           │                ▼
           │      ┌───────────────────────┐
           │      │  ancien_combat (BOSS) │
           │      │ Ancien de la forêt 175│
           │      └───────────┬───────────┘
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

- **`intro`** (narration) : la relique sacrée du village a disparu de l'autel pendant
  la nuit ; dans le potager, des empreintes à trois griffes « racontent toute
  l'histoire » — premier indice de l'énigme finale.
- **`piste_forestiere`** (narrative, `jugement`, +15 magie / −10 PV) : « la forêt
  écrit tout, mais lire juste demande un œil exercé » (deuxième indice).
  REUSSITE/PARTIEL → **`confrontation`** (face-à-face dans un vallon de fougères) ;
  ECHEC → **`confrontation_surprise`** (le gobelin bondit d'un fourré).
- **`confrontation` / `confrontation_surprise`** (combat, `gobelin_eclaireur`) :
  60 PV, l'ennemi le plus faible du jeu. Les deux `intro_override` portent le tell des
  gris-gris (§1.7bis). Même ennemi que dans les Cavernes Oubliées.
- **`butin_disparu`** (narration) : la sacoche du gobelin ne contient pas la relique.
  Ses empreintes font l'**aller-retour** — à l'aller des foulées chargées, au retour
  une fuite éperdue (troisième indice : les traces racontent la terreur du voleur,
  cohérente avec sa couardise superstitieuse). La piste mène à une clairière aux
  pierres levées.

## L'épreuve de l'Ancien (`epreuve_de_lancien`)

Dans la clairière aux pierres levées, la relique repose entre les racines d'un chêne
immense — gardée par l'**Ancien de la forêt**, un cerf colossal au pelage pâle, qui
pose son épreuve :

> « Je nais sous chaque pas, et nul ne me porte ; je n'ai pas de voix, et je raconte
> tous les chemins ; qui sait me lire ne se perd jamais — toi-même, tu m'as suivie
> jusqu'ici. Qui suis-je ? Tu as trois chances. »

**Réponse : la trace** (l'empreinte, la piste) — l'indice est le geste même du joueur :
tout le scénario est une lecture de traces (le potager, la piste forestière,
l'aller-retour du gobelin), et l'énoncé le lui rappelle (« tu m'as suivie jusqu'ici »).

| Déclencheur | Action | Mène à |
|---|---|---|
| `bonne_reponse` | répondre la trace / les empreintes / la piste / les pas laissés au sol | `epilogue_sagesse` (aucun combat) |
| `defier` | attaquer l'Ancien, refuser l'épreuve, saisir la relique sans répondre | `ancien_combat` |
| `ECHEC_FINAL` (issue réservée) | 3 tentatives ratées (`max_attempts: 3`) | `ancien_combat` |

- La scène porte un **`riddle_master`** (persona de l'Ancien : voix lente montée des
  racines, digne et sans moquerie, pèse chaque réponse comme la forêt pèse les
  saisons) — il répond en personne à chaque proposition (§1.13).
- La scène porte des **`solution_words`** (`trace`, `empreinte`, `piste`) : garde
  anti-fuite déterministe (§1.13), née de cette épreuve — « trace » fait partie du
  vocabulaire naturel du décor et le narrateur le lâchait dans ~2 narrations d'échec
  sur 10 malgré la consigne. Relance de l'appel de narration (2 max) puis repli sobre.
- `no_match_hint` : l'Ancien incline ses bois, la lumière de la clairière baisse d'un
  ton ; `failure_hint` : il gratte le sol d'un sabot lourd et baisse ses bois.

## Le boss et les épilogues

- **`ancien_combat`** (combat, `ancien_de_la_foret`) : **175 PV**, endurance 85,
  magie 40, attaque 20–31, force cachée ENDURANCE, faiblesse cachée MAGIE. Le boss
  **le plus abordable du jeu** (sous la Doyenne, 180) — c'est le scénario
  d'initiation. **Pas de finisher** (§1.7bis) : dur à cuire, « sa masse ancienne et
  son calme n'offrent aucune prise » (tell dans la personnalité et l'`intro_override`),
  sa voie intelligente est l'énigme. Calibré par simulation Monte-Carlo (2026-07-27) :
  seul ~4 % de morts profil équilibré (Doyenne ~7 %, Conscience ~10 %) ; enchaînement
  gobelin → Ancien sans repos ~52 % équilibré / ~10 % avisé (drone → Conscience :
  ~75 %).
- **`epilogue_sagesse`** (narration) → `END_VICTORY` : « Rares sont ceux qui savent
  lire ce que le monde écrit à leurs pieds » — parole de sagesse, la relique reprise
  sans un coup. **Aucun secret de bestiaire** (retour utilisateur 2026-07-15).
- **`epilogue_combat`** (narration) → `END_VICTORY` : l'Ancien s'abat, la relique est
  reprise, mais la forêt se tait — victoire payée du silence des bois.

## Finishers en jeu dans ce scénario

- **Gobelin éclaireur** : `enflammer_les_gris_gris` — porter une flamme sur ses
  breloques d'os (terreur superstitieuse, il détale). Tell dans les deux
  `intro_override` et sa personnalité. Sa fuite « en lâchant tout » reste cohérente
  avec la suite (la sacoche fouillée dans `butin_disparu`).
- **Ancien de la forêt** : aucun (boss).
