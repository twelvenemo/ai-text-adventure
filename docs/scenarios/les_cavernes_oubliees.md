# Les Cavernes Oubliées (`les_cavernes_oubliees`)

> Documentation de référence du scénario — à mettre à jour à **chaque** modification de
> ce scénario dans `scenario.py` (voir [README.md](README.md)).

## Fiche

| | |
|---|---|
| Scènes | 19 (4 énigmes, 5 combats, 2 narratives, 1 repos, 7 narrations) |
| Ennemis | Gobelin éclaireur (60 PV), Troll des cavernes (150 PV, faiblesse cachée MAGIE), **Doyenne des profondeurs (180 PV, boss évitable)** |
| Objets | Petite clé rouillée (`cle_rouillee`), Arme ancienne gravée de runes (`arme_arcanique`) |
| Particularités | Scénario de test du système énigme/inventaire (§1.13) ; seule **boucle de retour** du jeu ; refonte 2026-07-15 sur le modèle du pont — **énigme à essais limités** (`max_attempts: 3`, `riddle_master`) et **boss évitable** en acte final, deux épilogues (sagesse / combat) |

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
   │  ┌────────────────────────┐  │        │ (ÉNIGME)  fouiller → +clé  │
   │  │ salle_du_tresor (narr.)│◄─┘        │           repartir → rien  │
   │  └───────────┬────────────┘           └────────────┬───────────────┘
   │              ▼                          fouiller / repartir
   │ ┌─────────────────────────────────┐                ▼
   │ │  epreuve_de_la_doyenne (ÉNIGME) │  ┌────────────────────────┐
   └─┼─────────────────────────────────┼──┤ retour_coffre (narr.)  │
     │ « Je nais de ta voix sans corps │  └────────────────────────┘
     │  … qui suis-je ? » — 3 essais   │
     │ bonne_reponse → passage libre   │
     │ defier        → combat          │
     │ ECHEC_FINAL   → combat          │
     └──────┬──────────────┬───────────┘
      bonne_reponse   defier / ECHEC_FINAL
            │                │
            │                ▼
            │     ┌───────────────────────┐
            │     │ doyenne_combat (BOSS) │
            │     │    Doyenne, 180 PV    │
            │     └───────────┬───────────┘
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

## Acte 4 — le troll

**`troll`** ou **`troll_embuscade`** (même ennemi, 150 PV, faiblesse cachée MAGIE —
l'arme arcanique du coffre est l'indice narratif qui pousse vers une action magique ;
finisher `frapper_les_fissures`, révélé par le gardien du pont en récompense de la voie
de la sagesse), puis **`salle_du_tresor`** (narration : la salle aux champignons
lumineux, le trésor... et un dernier indice de l'écho).

## L'épreuve de la Doyenne (`epreuve_de_la_doyenne`)

Une créature immense et aveugle garde le trésor et pose une énigme (3 essais,
`max_attempts`) :

> « Je nais de ta voix sans avoir de corps ; je parle toutes les langues sans en
> connaître aucune ; je réponds toujours, mais jamais la première. Qui suis-je ?
> Tu as trois chances. »

**Réponse : l'écho** — l'indice est dans le décor, semé sur tout le parcours : le
fracas de l'éboulement « répété par les profondeurs », les murmures qui « reviennent,
doublés » au repos, chaque pas « doublé » dans la salle du trésor. Cohérence de la
créature : aveugle, la Doyenne lit le monde par l'ouïe — l'écho est son univers.

| Déclencheur | Action | Mène à |
|---|---|---|
| `bonne_reponse` | l'écho / la résonance / le son qui revient ou rebondit | `epilogue_sagesse` (aucun combat) |
| `defier` | attaquer la Doyenne, refuser l'épreuve, se jeter sur le trésor | `doyenne_combat` |
| `ECHEC_FINAL` (issue réservée) | 3 tentatives ratées | `doyenne_combat` |

La scène porte un **`riddle_master`** (persona de la Doyenne : voix douce et lente,
penche la tête pour écouter chaque réponse et la soupèse au son, digne, honore ceux qui
écoutent le monde) — vérifié en réel : sur « c'est le vent ! », elle confronte la
proposition clause par clause sans fuiter la solution. Demander un indice consomme un
essai (elle est intraitable, comme le gardien).

## Le boss et les épilogues

- **`doyenne_combat`** (combat, `doyenne_des_profondeurs`) : **180 PV**, endurance 70,
  magie 60, attaque 21–32, force cachée ENDURANCE, faiblesse cachée MAGIE. **Pas de
  finisher** (boss « dure à cuire » — son tell : « aucune ruse ni feinte ne trompe son
  oreille, sa masse ancienne ne cède à aucune prise »). Calibrée par simulation
  (2026-07-15) : seule ~13 % de morts profil avisé, entre le troll (9 %) et le gardien
  du pont (18 %) — le gardien reste le plus gros morceau du jeu.
- **`epilogue_sagesse`** (narration) → `END_VICTORY` : la Doyenne s'écarte (« tu écoutes
  le monde comme je l'écoute ») et livre la **parole de sagesse** du scénario, tirée du
  thème de l'écho : « L'écho ne ment pas et ne flatte personne. Il rend exactement ce
  qu'on lui donne, ni plus fort, ni plus doux. […] Parle au monde comme tu veux qu'il te
  réponde — et laisse-lui le temps de répondre. Ce qui revient arrive toujours, mais
  jamais le premier. » La dernière phrase reprend l'énoncé même de l'épreuve. **Aucun
  secret de bestiaire** (§1.9ter) : la Doyenne y révélait la faille du golem jusqu'au
  2026-07-31.
- **`epilogue_combat`** (narration) → `END_VICTORY` : la Doyenne s'affaisse « avec la
  lenteur d'une montagne qui s'endort » — victoire payée au prix fort.

## Finishers en jeu dans ce scénario

- **Gobelin éclaireur** : `enflammer_les_gris_gris` (tell : il agrippe ses breloques
  dès qu'une flamme approche).
- **Troll des cavernes** : `frapper_les_fissures` (tell : l'intro décrit ses fissures
  bleues, sa personnalité les protège ; révélé aussi par le gardien du pont).
- **Doyenne des profondeurs** : aucun (boss).

L'enchaînement « tout au combat » (gobelin → troll → Doyenne) est mortel pour
l'essentiel des joueurs (simulation 2026-07-15, même verdict que bandit → gardien sur
le pont) : les vraies portes sont l'énigme, les finishers, et le secret du gardien.

## Pistes d'évolution notées

- La clé n'a d'usage qu'au coffre, et l'arme arcanique n'a **aucun** effet mécanique
  (le combat ne connaît pas encore l'inventaire — voir TODO.md). Levier le plus
  intéressant pour étoffer : des objets ramassés en énigme qui changent réellement un
  combat ou en débloquent une autre.
