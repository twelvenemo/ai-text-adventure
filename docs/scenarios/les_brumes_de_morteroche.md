# Les Brumes de Morteroche (`les_brumes_de_morteroche`)

> Documentation de référence du scénario — à mettre à jour à **chaque** modification de
> ce scénario dans `scenario.py` (voir [README.md](README.md)).

## Fiche

| | |
|---|---|
| Scènes | 18 (1 narrative, 4 énigmes, 5 combats, 7 narrations, 1 repos) |
| Ennemis | Fossoyeur pendu (100 PV, finisher : la corde), Goule du charnier (130 PV, finisher : l'eau bénite), **Dame de la Veillée (185 PV, boss évitable)** |
| Objets | `cle_chapelle` (Lourde clé de fer noir) |
| Particularités | **Premier scénario d'horreur** (2026-07-16), construit d'emblée sur le modèle du pont : énigmes en chemin, **énigme à essais limités** (`max_attempts: 3`, `riddle_master`) et **boss évitable** en acte final, deux épilogues (sagesse / combat). Boucle de retour pour la clé (comme le coffre des cavernes). Aucun secret de bestiaire en récompense |

## Le pitch d'horreur

Morteroche s'est tue il y a trois lunes : tout le village est mort **en une nuit, sans
une blessure** — les portes barricadées et **griffées de l'intérieur**. Ce qui a tué le
village n'a jamais forcé une porte : c'est **la peur** elle-même, et toute l'aventure
sème cet indice jusqu'à l'épreuve finale.

## Schéma du graphe

```
        ┌───────────────────┐
        │ intro (narration) │  portes griffées de l'intérieur (indice n°1)
        └─────────┬─────────┘
                  ▼
   ┌────────────────────────────┐
   │   grand_rue (jugement)     │
   │  +15 endurance / −10 PV    │
   └───────┬──────────────┬─────┘
    REUSSITE/PARTIEL    ECHEC
           │              ▼
           │      ┌────────────────────┐
           │      │ ruelles (narration)│
           │      └─────────┬──────────┘
           ▼                ▼
 ┌───────────────────┐ ┌────────────────────────────┐
 │ fossoyeur (combat)│ │ fossoyeur_embuscade (combat)│
 └─────────┬─────────┘ └────────────┬───────────────┘
       victoire                 victoire
           └──────────┬─────────────┘
                      ▼
      ┌────────────────────────────────┐
      │ depouille_fossoyeur (ÉNIGME)   │
      │ fouiller → clé de la chapelle  │
      └───────────────┬────────────────┘
                      ▼
            ┌──────────────────┐
            │   repos (rest)   │  le journal : « nos cœurs cèdent » (indice n°2)
            └────────┬─────────┘
                     ▼
      ┌───────────────────────────────────┐
      │     porte_chapelle (ÉNIGME)       │◄────────────────────┐
      │ ouvrir_avec_cle → combat normal   │                     │
      │ forcer → embuscade                │      ┌──────────────┴───────────────┐
      │ rebrousser_chemin → cimetière     │─────►│ retour_cimetiere → depouille_│
      └──────┬─────────────────────┬──────┘      │ retour (ÉNIGME) → retour_    │
       ouvrir_avec_cle          forcer           │ chapelle (boucle de la clé)  │
              │                    │             └──────────────────────────────┘
              ▼                    ▼
     ┌────────────────┐ ┌──────────────────────────┐
     │ goule (combat) │ │ goule_embuscade (combat) │
     └───────┬────────┘ └────────────┬─────────────┘
         victoire                victoire
             └───────────┬───────────┘
                         ▼
              ┌─────────────────────┐
              │   nef (narration)   │  morts sans blessure, visages figés (indice n°3)
              └──────────┬──────────┘
                         ▼
     ┌──────────────────────────────────────┐
     │  epreuve_de_la_veilleuse (ÉNIGME)    │
     │ « Je n'ai ni griffes ni dents… »     │
     │       3 essais (max_attempts)        │
     └──────┬────────────────┬──────────────┘
      bonne_reponse    defier / ECHEC_FINAL
             │                │
             │                ▼
             │   ┌───────────────────────────┐
             │   │  veilleuse_combat (BOSS)  │
             │   │ Dame de la Veillée 185 PV │
             │   └────────────┬──────────────┘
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

- **`intro`** (narration) : Morteroche muette depuis trois lunes ; « portes griffées de
  l'intérieur » — **premier indice** de l'énigme de la peur (ce qui tuait était dedans).
- **`grand_rue`** (narrative, `jugement`, +15 endurance / −10 PV) : traverser le dédale
  du village mort. Reprise de l'indice (portes barricadées **et** griffées de
  l'intérieur : les enfermés fuyaient leur propre refuge). REUSSITE/PARTIEL →
  `fossoyeur` ; ECHEC → `ruelles` (narration) → `fossoyeur_embuscade`.
- **`fossoyeur` / `fossoyeur_embuscade`** (combat, `fossoyeur_pendu`) : 100 PV,
  attaque 14–22, force cachée MAGIE, **faiblesse cachée ENDURANCE** (contrairement aux
  autres : un cadavre se démembre, la magie glisse sur lui). Finisher
  `serrer_la_corde` (tell dans les deux intros : la corde de chanvre qu'il **ramène
  contre sa poitrine, loin de toute prise**).
- **`depouille_fossoyeur`** (énigme, sans limite) : fouiller la dépouille donne la
  **lourde clé de fer noir** (`cle_chapelle`) ; continuer sans fouiller ne la donne
  pas. Les deux issues mènent au repos.
- **`repos`** (rest, ×0.5) : le journal aperçu par la fenêtre — « Elle ne force aucune
  porte. Elle attend, et nos cœurs cèdent un à un. » — **deuxième indice**.
- **`porte_chapelle`** (énigme, sans limite) : trois déclencheurs —

| Déclencheur | Action | Mène à |
|---|---|---|
| `ouvrir_avec_cle` | tourner une clé dans la serrure (requiert `cle_chapelle`) | `goule` (combat normal) |
| `forcer` | défoncer/briser les portes par force ou magie | `goule_embuscade` (le fracas alerte la nef) |
| `rebrousser_chemin` | revenir vers le cimetière | `retour_cimetiere` → `depouille_retour` → `retour_chapelle` → `porte_chapelle` (boucle de la clé) |

- **`goule` / `goule_embuscade`** (combat, `goule_du_charnier`) : 130 PV, attaque
  16–25, faiblesse cachée MAGIE. Finisher `eau_benite` — **environnemental** : le
  bénitier de pierre est dans la nef (tell dans les deux intros : elle fait un large
  détour pour l'éviter, ses naseaux fument à l'approche de l'eau). Comme le bandit et
  son ravin : prévoir un `finisher_override` si elle ressurgit ailleurs un jour.
- **`nef`** (narration) : les villageois au pied de l'autel, **sans une blessure**,
  visages figés d'effroi — **troisième et dernier indice** avant l'épreuve.

## L'épreuve de la Veilleuse (`epreuve_de_la_veilleuse`)

La Dame de la Veillée garde la **cloche des morts** (celle qu'on sonne pour rendre le
repos aux défunts — l'objectif même posé par l'intro) et pose une énigme (3 essais,
`max_attempts`) :

> « Je n'ai ni griffes ni dents, et c'est pourtant moi qui ai vidé ce village ; aucune
> porte ne m'a jamais arrêtée, car j'attends déjà derrière chacune ; plus tu me fuis,
> plus je grandis ; nomme-moi en face, et je ne suis plus rien. Qui suis-je ? Tu as
> trois chances. »

**Réponse : la peur** (variantes acceptées : la terreur, l'effroi, l'épouvante, la
panique) — l'indice est dans le décor sur tout le parcours : les portes griffées de
l'intérieur (intro, grand-rue, porte de la chapelle), le journal du repos (« nos cœurs
cèdent un à un »), les morts de la nef sans une blessure, visages figés d'effroi.
« Nomme-moi en face, et je ne suis plus rien » annonce aussi la récompense narrative.

| Déclencheur | Action | Mène à |
|---|---|---|
| `bonne_reponse` | la peur / la terreur / l'effroi / l'épouvante / la panique | `epilogue_sagesse` (aucun combat) |
| `defier` | attaquer la Dame, refuser l'épreuve, courir sonner la cloche | `veilleuse_combat` |
| `ECHEC_FINAL` (issue réservée) | 3 tentatives ratées | `veilleuse_combat` |

La scène porte un **`riddle_master`** (persona : dernière âme de Morteroche, voix douce
et grave, digne et sans moquerie, pèse chaque réponse avec la patience d'une veillée
funèbre). Vérifié en matching réel (Groq) : « la mort », « le silence », « la brume »
ne matchent pas ; « la peur », « l'effroi », « la terreur » matchent.

## Le boss et les épilogues

- **`veilleuse_combat`** (combat, `dame_de_la_veillee`) : **185 PV**, endurance 50,
  magie 85, attaque 22–33, force cachée ENDURANCE, faiblesse cachée MAGIE. **Pas de
  finisher** (boss « dure à cuire » — son tell : « son voile ne cache aucun corps et
  n'offre aucune prise, nul cœur, nul visage, nul talisman »). Calibrée entre la
  Doyenne (180 PV) et l'Archiviste (190 PV), profil spectral (magie haute).
- **`epilogue_sagesse`** (narration) → `END_VICTORY` : la Dame nomme la peur et livre
  les paroles de sagesse (« l'obscurité ne dévore que ceux qui lui tournent le dos »),
  la veillée s'achève ensemble, la cloche sonne, la brume se lève — « le village est
  mort, mais il repose ». **Aucun secret de bestiaire** (retour utilisateur 2026-07-15).
- **`epilogue_combat`** (narration) → `END_VICTORY` : la Dame tombe « comme un oiseau
  abattu », le joueur achève la veillée seul — les morts reposent, mais plus personne
  ne les veille.

## Finishers en jeu dans ce scénario

- **Fossoyeur pendu** : `serrer_la_corde` (tell dans les deux intros de combat).
- **Goule du charnier** : `eau_benite` (environnemental — le bénitier de la nef ; tell
  dans les deux intros de combat).
- **Dame de la Veillée** : aucun (boss).
