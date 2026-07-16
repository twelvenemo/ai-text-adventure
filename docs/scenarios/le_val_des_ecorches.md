# Le Val des Écorchés (`le_val_des_ecorches`)

> Documentation de référence du scénario — à mettre à jour à **chaque** modification de
> ce scénario dans `scenario.py` (voir [README.md](README.md)).

## Fiche

| | |
|---|---|
| Scènes | 18 (1 narrative, 4 énigmes, 5 combats, 7 narrations, 1 repos) |
| Ennemis | Écorché errant (110 PV, finisher : les coutures), Charognard des fosses (140 PV, finisher : la panse), **Panseuse des morts (195 PV, boss évitable)** |
| Objets | `cle_fortin` (Clé de fer de l'officier) |
| Particularités | **Scénario gore** (2026-07-16), sur le modèle du pont : énigmes en chemin, **énigme à essais limités** (`max_attempts: 3`, `riddle_master`) et **boss évitable** en acte final, deux épilogues (sagesse / combat). Boucle de retour pour la clé. Aucun secret de bestiaire en récompense |

## Le pitch gore

Deux armées se sont entretuées **jusqu'au dernier homme** dans le Val Clair — trois
jours et trois nuits, personne n'a enterré personne. Vingt ans plus tard, les morts ne
pourrissent pas : **quelqu'un les recoud**. Champ d'ossements, poches de charnier,
écorchés cousus de fil noir, garde-manger à crocs de boucher — et au bout, la Panseuse
des morts, chirurgienne des deux armées restée au chevet du val, digne au milieu du
carnage. L'énigme finale : **le sang**, et tout le décor le crie.

## Schéma du graphe

```
        ┌───────────────────┐
        │ intro (narration) │  la terre rouge « qui boit encore » (indice n°1)
        └─────────┬─────────┘
                  ▼
   ┌────────────────────────────┐
   │ champ_dossements (jugement)│
   │  +15 endurance / −10 PV    │
   └───────┬──────────────┬─────┘
    REUSSITE/PARTIEL    ECHEC
           │              ▼
           │     ┌──────────────────────┐
           │     │ fondriere (narration)│
           │     └──────────┬───────────┘
           ▼                ▼
 ┌───────────────────┐ ┌───────────────────────────┐
 │ ecorche (combat)  │ │ ecorche_embuscade (combat)│
 └─────────┬─────────┘ └────────────┬──────────────┘
       victoire                 victoire
           └──────────┬─────────────┘
                      ▼
      ┌────────────────────────────────┐
      │  depouille_ecorche (ÉNIGME)    │
      │ fouiller → clé de l'officier   │
      └───────────────┬────────────────┘
                      ▼
            ┌──────────────────┐
            │   repos (rest)   │  le ruisseau coule rouge (indice n°2)
            └────────┬─────────┘
                     ▼
      ┌───────────────────────────────────┐
      │      porte_fortin (ÉNIGME)        │◄────────────────────┐
      │ ouvrir_avec_cle → combat normal   │                     │
      │ forcer → embuscade                │      ┌──────────────┴───────────────┐
      │ rebrousser_chemin → champ         │─────►│ retour_champ → depouille_    │
      └──────┬─────────────────────┬──────┘      │ retour (ÉNIGME) → retour_    │
       ouvrir_avec_cle          forcer           │ fortin (boucle de la clé)    │
              │                    │             └──────────────────────────────┘
              ▼                    ▼
   ┌───────────────────┐ ┌──────────────────────────────┐
   │ charognard (combat│ │ charognard_embuscade (combat)│
   └─────────┬─────────┘ └────────────┬─────────────────┘
         victoire                 victoire
             └───────────┬────────────┘
                         ▼
           ┌──────────────────────────────┐
           │ salle_des_blesses (narration)│  sol gorgé de sang, jamais séché (indice n°3)
           └──────────────┬───────────────┘
                          ▼
     ┌──────────────────────────────────────┐
     │   epreuve_de_la_panseuse (ÉNIGME)    │
     │ « Je suis la monnaie dont se paient  │
     │      toutes les guerres… »           │
     │       3 essais (max_attempts)        │
     └──────┬────────────────┬──────────────┘
      bonne_reponse    defier / ECHEC_FINAL
             │                │
             │                ▼
             │   ┌────────────────────────────┐
             │   │   panseuse_combat (BOSS)   │
             │   │ Panseuse des morts 195 PV  │
             │   └────────────┬───────────────┘
             │            victoire
             ▼                ▼
   ┌────────────────────┐ ┌───────────────────┐
   │  epilogue_sagesse  │ │  epilogue_combat  │
   └─────────┬──────────┘ └─────────┬─────────┘
             ▼                      ▼
                 VICTOIRE FINALE
```

Issues implicites (défaite sur PV ≤ 0, fuite en combat) : voir [README.md](README.md).

## Détail des scènes

- **`intro`** (narration) : le Val Clair devenu Val des Écorchés ; « la terre y est
  toujours rouge, comme si elle buvait encore » — **premier indice** de l'énigme du
  sang, plus « trois jours et trois nuits » (repris mot pour mot dans l'énigme).
- **`champ_dossements`** (narrative, `jugement`, +15 endurance / −10 PV) : traverser
  le champ d'ossements entre la rouille qui coupe et les poches de charnier.
  REUSSITE/PARTIEL → `ecorche` ; ECHEC → `fondriere` (narration, on s'enfonce dans une
  poche de charnier) → `ecorche_embuscade`.
- **`ecorche` / `ecorche_embuscade`** (combat, `ecorche_errant`) : 110 PV, attaque
  15–23, force cachée ENDURANCE (les coups s'enfoncent dans ses chairs molles),
  faiblesse cachée MAGIE. Finisher `trancher_les_coutures` (tell dans les deux
  intros : le gros fil noir, et il **se recroqueville pour soustraire ses coutures aux
  lames**). Description resserrée après test réel : « taillader les chairs cousues »
  sans viser le fil ne matche pas (faux positif corrigé, leçon du 2026-07-15).
- **`depouille_ecorche`** (énigme, sans limite) : l'officier à galons cousu au cœur de
  l'amas — fouiller donne la **clé de fer de l'officier** (`cle_fortin`).
- **`repos`** (rest, ×0.5) : l'abri d'artillerie ; le ruisseau du val « court toujours
  rouge, comme si le val saignait encore » — **deuxième indice**.
- **`porte_fortin`** (énigme, sans limite) : l'hôpital de campagne fortifié, porte de
  fer au caducée, mastication derrière. Trois déclencheurs —

| Déclencheur | Action | Mène à |
|---|---|---|
| `ouvrir_avec_cle` | tourner une clé dans la serrure (requiert `cle_fortin`) | `charognard` (combat normal) |
| `forcer` | défoncer/briser la porte par force ou magie | `charognard_embuscade` (la mastication s'arrête net) |
| `rebrousser_chemin` | revenir vers le champ d'ossements | `retour_champ` → `depouille_retour` → `retour_fortin` → `porte_fortin` (boucle de la clé) |

- **`charognard` / `charognard_embuscade`** (combat, `charognard_des_fosses`) :
  140 PV, attaque 17–26, **faiblesse cachée ENDURANCE / force MAGIE** (ses graisses
  étouffent les flammes — profil rare, comme le gobelin et le fossoyeur). Finisher
  `crever_la_panse` (tell dans les deux intros : la panse « tendue à craquer comme une
  outre trop pleine », qu'il tient haute, hors d'atteinte).
- **`salle_des_blesses`** (narration) : les morts des deux armées recousus avec un
  soin infini sur leurs lits de camp ; « la terre battue est noire et grasse — gorgée
  du sang de deux armées, elle n'a jamais séché » — **troisième et dernier indice** ;
  le **bûcher du val** visible par les fenêtres, dressé depuis vingt ans, jamais
  allumé (l'objectif concret de la fin).

## L'épreuve de la Panseuse (`epreuve_de_la_panseuse`)

La Panseuse des morts garde ses morts et le bûcher du val, et pose une énigme
(3 essais, `max_attempts`) :

> « Je suis la monnaie dont se paient toutes les guerres ; je cours sans jambes tant
> que l'homme vit, et je m'arrête avec lui ; ce val m'a bu trois jours et trois nuits,
> et il en est rouge encore. Qui suis-je ? Tu as trois chances. »

**Réponse : le sang** — l'indice sature le décor : la terre rouge « qui boit encore »
(intro), la boue rouge qui empeste le fer (fondrière), le ruisseau qui coule rouge
(repos), le sol de l'hôpital gorgé et jamais séché (salle des blessés). « Ce val m'a
bu » invite explicitement à relire le décor.

| Déclencheur | Action | Mène à |
|---|---|---|
| `bonne_reponse` | le sang / le sang versé / le sang des soldats ou des armées | `epilogue_sagesse` (aucun combat) |
| `defier` | attaquer la Panseuse, refuser l'épreuve, courir vers les morts ou le bûcher | `panseuse_combat` |
| `ECHEC_FINAL` (issue réservée) | 3 tentatives ratées | `panseuse_combat` |

La scène porte un **`riddle_master`** (persona : voix douce et fatiguée, gestes
économes, digne et sans moquerie, pèse chaque réponse comme on ausculte une plaie).
Vérifié en matching réel (Groq) : « la mort », « la guerre », « l'eau du ruisseau » ne
matchent pas ; « le sang », « le sang versé par les soldats » matchent.

## Le boss et les épilogues

- **`panseuse_combat`** (combat, `panseuse_des_morts`) : **195 PV**, endurance 60,
  magie 75, attaque 23–35, force cachée ENDURANCE, faiblesse cachée MAGIE. **Pas de
  finisher** (boss « dure à cuire » — son tell : « son tablier raidi de sang séché
  dévie les lames comme une cuirasse, et elle n'est cousue nulle part — nul fil à
  trancher sur elle »). Calibrée entre l'Archiviste (190 PV) et le gardien du pont
  (200 PV) : c'est le deuxième plus gros morceau du jeu.
- **`epilogue_sagesse`** (narration) → `END_VICTORY` : la Panseuse nomme le sang et
  livre les paroles de sagesse (« La guerre se paie en sang — et tant qu'on l'oublie,
  elle se paie deux fois »), puis : « Tu connais le prix : tu n'es pas venu piller.
  Aide-moi à solder les comptes. » Le bûcher s'allume à deux, elle monte veiller au
  milieu de ses morts, et le val se tait. **Aucun secret de bestiaire** (retour
  utilisateur 2026-07-15).
- **`epilogue_combat`** (narration) → `END_VICTORY` : la Panseuse tombe, son aiguille
  d'os aux doigts ; le joueur allume le bûcher seul — le val se tait, « mais vous
  aurez brûlé avec eux la seule âme qui les a soignés jusqu'au bout ».

## Finishers en jeu dans ce scénario

- **Écorché errant** : `trancher_les_coutures` (tell dans les deux intros de combat).
- **Charognard des fosses** : `crever_la_panse` (tell dans les deux intros de combat).
- **Panseuse des morts** : aucun (boss).
