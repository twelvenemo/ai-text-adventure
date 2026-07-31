# L'Embuscade du Pont (`lembuscade_du_pont`)

> Documentation de référence du scénario — à mettre à jour à **chaque** modification de
> ce scénario dans `scenario.py` (voir [README.md](README.md)).

## Fiche

| | |
|---|---|
| Scènes | 7 (1 narrative, 1 énigme, 2 combats, 3 narrations) |
| Ennemis | Bandit des trois chemins (90 PV, intermédiaire), **Gardien du pont (200 PV, boss évitable)** |
| Objets | aucun |
| Particularités | Première **énigme à essais limités** (`max_attempts: 3`, issue `ECHEC_FINAL`) ; premier usage de **`riddle_master`** (le gardien répond en personne aux propositions, §1.13) ; le boss le plus puissant du jeu, mais **évitable** par la bonne réponse ; deux épilogues (sagesse / combat) |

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
         │    Bandit, 90 PV   │
         └──────────┬─────────┘
                victoire
                     ▼
   ┌───────────────────────────────────────┐
   │     epreuve_du_gardien (ÉNIGME)       │
   │  « Sans jambes je cours… qui suis-je?»│
   │        3 essais (max_attempts)        │
   │  bonne_reponse → passage libre        │
   │  defier        → combat               │
   │  ECHEC_FINAL   → combat               │
   └───────┬──────────────┬────────────────┘
     bonne_reponse   defier / ECHEC_FINAL
           │                │
           │                ▼
           │      ┌───────────────────────┐
           │      │ gardien_combat (BOSS) │
           │      │ Gardien du pont 200 PV│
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

- **`intro`** (narration) : la route de la capitale passe par un vieux pont suspendu à
  la réputation douteuse.
- **`corde_fragile`** (narrative, `jugement`, +15 endurance / −10 PV) : traverser le
  pont usé demande de la technique. Pas d'embranchement, seules les jauges varient.
- **`embuscade`** (combat, `bandit_des_trois_chemins`) : 90 PV, l'ennemi intermédiaire.
  Sa victoire mène à l'épreuve du gardien.

## L'épreuve du gardien (`epreuve_du_gardien`)

Un ogre ancien barre la sortie du pont et pose une énigme :

> « Sans jambes, je cours du matin au soir ; sans bouche, je murmure ; plus tu
> t'approches de moi, plus fort tu m'entends. Qui suis-je ? Tu as trois chances. »

**Réponse : le torrent / la rivière du ravin** — l'indice est dans le décor : le
grondement du ravin est mentionné dès l'intro et dans le texte de la scène même.

| Déclencheur | Action | Mène à |
|---|---|---|
| `bonne_reponse` | répondre la rivière / le torrent / le cours d'eau / le ruisseau / l'eau qui coule | `epilogue_sagesse` (aucun combat) |
| `defier` | attaquer le gardien, refuser l'épreuve, forcer le passage | `gardien_combat` |
| `ECHEC_FINAL` (issue réservée) | 3 tentatives ratées (`max_attempts: 3`) | `gardien_combat` |

Comportement du compteur :

- Toute tentative qui ne matche rien — mauvaise réponse, action hors sujet, **ou demande
  d'indice** (le gardien est intraitable) — consomme un essai. « Essais restants : N »
  est affiché, et la narration fait monter la pression (`no_match_hint`).
- La scène porte un **`riddle_master`** (persona du gardien : voix rocailleuse, digne,
  pèse chaque réponse, honore l'effort de réflexion) : le gardien **répond en personne à
  chaque proposition** — ce qu'elle lui évoque, en quoi elle ne satisfait pas les termes
  énoncés de son énigme (qu'il peut reprendre mot à mot, sans jamais apporter d'élément
  nouveau). Réaction personnalisée aussi sur la bonne réponse et la dernière tentative
  (voir REGLES_JEU.md §1.13).
- Au troisième échec, la narration décrit le gardien qui passe à l'attaque
  (`failure_hint`) et la transition `ECHEC_FINAL` s'applique au « Continuer ».
- `defier` n'est pas un échec : c'est un choix assumé, narré avec le respect solennel du
  gardien (`outcome_hint`).

## Le boss et les épilogues

- **`gardien_combat`** (combat, `gardien_du_pont`) : **200 PV** (plus gros sac de PV du
  jeu), endurance 90, magie 40, **attaque 24–36** (les coups les plus lourds du
  bestiaire — le joueur a 100 PV), force cachée ENDURANCE, faiblesse cachée MAGIE.
  Personnalité : ancien et solennel, combat par devoir, sans haine ni pitié ; salue les
  beaux coups, devient silencieux et méthodique quand sérieusement blessé. Pas d'image
  de mort (direction « peu d'images »). **Pas de finisher** (REGLES_JEU.md §1.7bis) :
  c'est le boss « dur à cuire », impossible à déséquilibrer (son tell le dit) — sa voie
  intelligente est l'énigme.
- **`epilogue_sagesse`** (narration) → `END_VICTORY` : le gardien s'incline (« rares
  sont ceux qui écoutent le monde autour d'eux ») — la fin « maligne », sans embûche —
  et livre la **parole de sagesse** du scénario, tirée du thème du torrent : ceux qui
  traversent pensent déjà à l'autre rive et marchent des années au-dessus du torrent
  sans l'entendre ; le jour où il emporte les piles, ils parlent de malchance. « Ce qui
  gronde sous tes pieds ne se taira pas parce que tu as cessé d'y prêter l'oreille.
  Écoute-le tant qu'il n'est encore qu'un murmure. » **Aucun secret de bestiaire**
  (§1.9ter) : le gardien y révélait la faille du troll jusqu'au 2026-07-31.
- **`epilogue_combat`** (narration) → `END_VICTORY` : le colosse s'effondre, victoire
  payée au prix fort.

## Finishers en jeu dans ce scénario

- **Bandit des trois chemins** : `basculer_dans_le_vide` — le faire passer par-dessus
  le bord du pont, dans le ravin (l'action fondatrice de la mécanique, voir
  REGLES_JEU.md §1.7bis). One-shot déterministe, à tout moment du combat `embuscade`.
  Tell : sa personnalité « se bat le dos au vide sans jamais y penser ».
- **Gardien du pont** : aucun (boss).

## Pistes d'évolution notées

- Le combat contre le boss après 3 échecs commence avec les PV restants du combat
  contre le bandit — pas de repos entre les deux. C'est voulu (le chemin « combat »
  doit coûter cher) et c'est chiffré depuis l'équilibrage du 2026-07-13 : ~60 % de
  morts sur cet enchaînement en simulation (REGLES_JEU.md §1.8) — le boss évitable
  est une vraie menace, l'énigme une vraie porte de sortie.
- ~~Une récompense propre à la voie de la sagesse (objet, indice pour un autre
  scénario) renforcerait le choix « répondre plutôt que combattre ».~~ **Tranché le
  2026-07-31** : la récompense est une **parole de sagesse**, jamais un objet, un bonus
  ni un secret de bestiaire (§1.9ter). Le secret de bestiaire essayé le 2026-07-15 a
  été retiré — il facilitait trop le jeu (retour utilisateur).
