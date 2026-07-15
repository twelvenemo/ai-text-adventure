# L'Antre du Golem (`lantre_du_golem`)

> Documentation de référence du scénario — à mettre à jour à **chaque** modification de
> ce scénario dans `scenario.py` (voir [README.md](README.md)).

## Fiche

| | |
|---|---|
| Scènes | 10 (1 narrative, 2 énigmes, 3 combats, 4 narrations) |
| Ennemis | Golem de pierre (170 PV, faiblesse cachée MAGIE), **Dernier Archiviste (190 PV, boss évitable)** |
| Objets | aucun |
| Particularités | Refonte 2026-07-15 sur le modèle du pont — la porte devient une **énigme déterministe** à deux voies assumées, **énigme à essais limités** (`max_attempts: 3`, `riddle_master`) et **boss évitable** en acte final, deux épilogues (sagesse / combat). Aucun secret de bestiaire en récompense (retour utilisateur du 2026-07-15) |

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
     ┌──────────────────────────┐
     │      porte (ÉNIGME)      │
     │ actionner_mecanisme →    │
     │   combat normal          │
     │ forcer → embuscade       │
     └───┬────────────────┬─────┘
 actionner_mecanisme    forcer
         │                │
         ▼                ▼
  ┌────────────────┐ ┌─────────────────────────┐
  │ golem (combat) │ │ golem_embuscade (combat)│
  └───────┬────────┘ └────────────┬────────────┘
      victoire                victoire
         │                        │
         ▼                        │
  ┌───────────────────────┐       │
  │ sanctuaire (narration)│◄──────┘
  └───────────┬───────────┘
              ▼
 ┌────────────────────────────────────┐
 │   epreuve_de_larchiviste (ÉNIGME)  │
 │ « Sans dents je ronge la pierre…  »│
 │        3 essais (max_attempts)     │
 │ bonne_reponse → passage libre      │
 │ defier / ECHEC_FINAL → combat      │
 └──────┬──────────────┬──────────────┘
  bonne_reponse   defier / ECHEC_FINAL
        │                │
        │                ▼
        │    ┌──────────────────────────┐
        │    │ archiviste_combat (BOSS) │
        │    │ Dernier Archiviste 190 PV│
        │    └────────────┬─────────────┘
        │             victoire
        ▼                 ▼
┌────────────────────┐ ┌───────────────────┐
│  epilogue_sagesse  │ │  epilogue_combat  │
│    (narration)     │ │    (narration)    │
└─────────┬──────────┘ └─────────┬─────────┘
          ▼                      ▼
              VICTOIRE FINALE
```

Issues implicites (défaite sur PV ≤ 0, fuite en combat) : voir [README.md](README.md).

## Détail des scènes

- **`intro`** (narration) : un temple englouti abriterait le dernier gardien de pierre
  d'un ordre disparu depuis des siècles — premier indice du temps.
- **`couloir_effondre`** (narrative, `jugement`, +15 endurance / −10 PV) : trouver un
  chemin à travers les gravats. « La pierre elle-même semble lasse, rongée par un
  ennemi invisible et patient » — indice de l'énigme finale dans le décor.
- **`porte`** (**énigme**, sans limite d'essais — était un jugement avant la refonte) :
  symboles « à demi effacés par les âges » (indice), mécanisme de disques croûtés de
  calcaire. Deux voies assumées :

| Déclencheur | Action | Mène à |
|---|---|---|
| `actionner_mecanisme` | examiner/nettoyer/aligner/actionner le mécanisme avec soin | `golem` (combat normal) |
| `forcer` | défoncer, briser, forcer par la force ou la magie | `golem_embuscade` (le fracas alerte le temple) |

  Toute autre action est un `no_match` : on reste sur la scène (la sortie existe
  toujours — forcer est un choix valide et coûteux, comme le coffre des cavernes).
- **`golem` / `golem_embuscade`** (combat, `golem_de_pierre`) : 170 PV, force cachée
  ENDURANCE, faiblesse cachée MAGIE. Finisher `detruire_la_rune` (tell : la rune du
  front « pulse comme un battement de cœur » dans l'intro du bestiaire, et « s'embrase,
  battant comme un cœur affolé » dans l'`intro_override` de l'embuscade).
- **`sanctuaire`** (narration) : la crypte aux murs couverts de noms « à demi effacés,
  comme polis par une main invisible et patiente » (dernier indice), le coffret de
  pierre au centre.

## L'épreuve de l'Archiviste (`epreuve_de_larchiviste`)

Le spectre du dernier maître de l'ordre garde le coffret et pose une énigme (3 essais,
`max_attempts`) :

> « Sans dents je ronge la pierre, sans mains j'efface les noms, sans jambes je ne
> m'arrête jamais ; nul ne m'a jamais vu passer, et pourtant tout ce que tu vois ici
> est mon œuvre. Qui suis-je ? Tu as trois chances. »

**Réponse : le temps** (variantes acceptées : les siècles, les années, les âges) —
l'indice est dans le décor sur tout le parcours : l'ordre « disparu depuis des
siècles », la pierre « rongée par un ennemi invisible et patient », les symboles
« à demi effacés par les âges », les noms « polis par une main invisible et
patiente ». « Tout ce que tu vois ici est mon œuvre » invite explicitement à relire
le décor.

| Déclencheur | Action | Mène à |
|---|---|---|
| `bonne_reponse` | le temps / les siècles / les années / les âges | `epilogue_sagesse` (aucun combat) |
| `defier` | attaquer l'Archiviste, refuser l'épreuve, se jeter sur le coffret | `archiviste_combat` |
| `ECHEC_FINAL` (issue réservée) | 3 tentatives ratées | `archiviste_combat` |

La scène porte un **`riddle_master`** (persona : voix posée d'érudit, las mais digne,
pèse chaque réponse comme on pèse un manuscrit) — vérifié en réel : sur « c'est la
mort ! », il confronte la proposition clause par clause sans fuiter la solution.
Demander un indice consomme un essai. **Caveat connu** : la réponse étant « le temps »,
la narration de pression peut employer des idiomes du type « le temps est compté » —
occurrence fortuite (le narrateur ne connaît structurellement pas la solution), jugée
acceptable.

## Le boss et les épilogues

- **`archiviste_combat`** (combat, `dernier_archiviste`) : **190 PV**, endurance 40,
  magie 90, attaque 22–34, force cachée ENDURANCE, faiblesse cachée MAGIE. **Pas de
  finisher** (boss « dur à cuire » — son tell : « sa trame spectrale n'offre aucune
  prise, nul organe, nul talisman, nul point faible »). Calibré par simulation
  (2026-07-15) : seul ~17 % de morts profil avisé — entre la Doyenne (13 %) et le
  gardien du pont (18 %). L'enchaînement golem → Archiviste tout au combat est mortel
  pour l'essentiel des joueurs : l'énigme est la vraie porte.
- **`epilogue_sagesse`** (narration) → `END_VICTORY` : l'Archiviste s'incline (« le
  temps ne peut rien contre ceux qui savent le regarder en face »), remet le secret et
  se dissout parmi les noms des siens, son serment accompli. **Aucun secret de
  bestiaire** (retour utilisateur : les failles ne se découvrent que par les tells).
- **`epilogue_combat`** (narration) → `END_VICTORY` : le spectre se disperse « comme
  une poussière de parchemin » — le secret est gagné, mais on a éteint la dernière
  mémoire d'un monde.

## Finishers en jeu dans ce scénario

- **Golem de pierre** : `detruire_la_rune` (tell dans les deux intros de combat).
- **Dernier Archiviste** : aucun (boss).
