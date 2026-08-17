# Écrire un scénario dans un fichier

Tout fichier `.md` déposé dans ce dossier devient un scénario jouable, à égalité avec
ceux écrits en Python : même moteur, même combat, même chaîne LLM. **Aucun code à
toucher.**

Le modèle annoté à copier : **[exemples/le_puits_des_murmures.md](exemples/le_puits_des_murmures.md)**
(sept scènes, les cinq types de scène, l'épreuve finale sur le modèle du pont). Il ne
s'affiche pas au menu tant qu'il reste dans `exemples/` — copiez-le ici pour le jouer.

```bash
python3 scenario_md.py                       # valide vos fichiers, dit où ça cloche
python3 scenario_md.py --exporter lembuscade_du_pont > mon_scenario.md
```

Partir d'un scénario existant avec `--exporter` est souvent plus rapide que la page
blanche : les huit scénarios du jeu s'exportent dans ce format sans rien perdre.

## La seule règle à retenir

> Les lignes `clé: valeur` **collées au titre** sont de la **mécanique**.
> Tout ce qui vient **après la première ligne vide** est de la **prose**.

La prose est lue telle quelle : deux-points, guillemets, tirets et apostrophes n'ont
aucun sens particulier, rien à échapper. Une ligne qui commence par `>` est un
commentaire, jamais du texte de jeu.

## L'en-tête

```markdown
---
key: le_puits_des_murmures
title: Le Puits des Murmures
title_en: The Well of Whispers
tone: horrifique
start: intro
---
```

- **`key`** — l'identifiant, en minuscules, chiffres et tirets bas. Il sert de nom de
  dossier pour la vignette : tout le reste est refusé. Une clé déjà utilisée par un
  scénario du jeu fait écarter le fichier.
- **`tone`** — le registre d'écriture, **fixe pour tout le scénario** (le joueur ne le
  choisit pas) : `solennel`, `aventureux`, `horrifique`, `macabre`, `clinique`,
  `comique`.
- **`start`** — la scène d'ouverture. Absent, c'est la première scène déclarée.

## L'anglais est obligatoire

Le jeu est bilingue et **l'anglais en est la langue par défaut**. Chaque texte s'écrit
donc deux fois :

- la **prose** : une ligne `-- en --` puis la traduction ;
- les **champs** : le même nom suffixé `_en` (`match_en`, `riddle_master_en`…).

Un fichier incomplet est refusé, avec la liste exacte de ce qui manque.

## Les scènes

Une scène s'ouvre par `## scene: <id>` et déclare son `type` et ses `transitions`. Les
issues possibles dépendent du type, et **toutes doivent être déclarées** — une issue
oubliée casse la partie au moment où elle survient.

| `type` | Ce que c'est | Issues à déclarer | Sa prose |
|---|---|---|---|
| `narration` | Un moment posé (ouverture, transition, épilogue). Aucun appel au modèle. | `continue` | le texte lu |
| `narrative` | Un obstacle, une tentative **unique**, jugée par le modèle. | `REUSSITE`, `PARTIEL`, `ECHEC` | la situation |
| `enigme` | Une énigme **déterministe** : la solution vit dans le fichier, le modèle ne fait que reconnaître l'intention du joueur, qui retente jusqu'à trouver. | un id par déclencheur | l'énoncé |
| `combat` | Un affrontement contre une créature du bestiaire. | `victory`, `flee` | **l'intro du combat** |
| `rest` | Une pause qui rend de l'endurance et de la magie. | `continue` | le texte lu |

Une transition mène vers l'id d'une autre scène ou vers une fin : `END_VICTORY`,
`END_DEFEAT`, `END_FLEE`. La défaite (PV à 0) est automatique — inutile de la déclarer.

Champs utiles selon le type :

- `narrative` : `resolution` (`jugement` supprime le hasard et ne juge que la pertinence
  de la méthode, `chance` simule un jet de dé), `reward: {resource: stamina, amount: 15}`,
  `penalty: {amount: 12}`.
- `rest` : `restore_fraction: 0.5`.
- `combat` : `enemy_key`. **La prose d'un combat est son texte d'introduction** — et elle
  doit reprendre le *tell* de la créature (voir plus bas).
- `enigme` : `max_attempts`, `no_match_hint`, `failure_hint`, `riddle_master`,
  `solution_words` (voir plus bas).

## Les déclencheurs d'énigme

Sous une scène `enigme`, chaque issue est un déclencheur :

```markdown
### trigger: bonne_reponse
match: désigner le reflet, l'image renvoyée par l'eau — la tournure ne compte pas, seul compte ce que le joueur désigne
match_en: naming the reflection, the image thrown back by water — the phrasing does not matter, only what the player names
outcome_hint: Le veilleur incline la tête : c'est la bonne réponse, et il s'écarte.
outcome_hint_en: The watchman bows his head: that is the right answer, and he steps aside.
```

- **`match`** décrit **l'intention** du joueur, pas le geste. Un `match` qui ne dit que
  le mouvement rate le but : « revenir sur ses pas » refusait « je retourne chercher la
  clé », alors que la boucle existait pour ça. Précisez que **la tournure ne compte
  pas** : le modèle peut lire « les empreintes que j'ai suivies » comme un récit
  d'action plutôt que comme une réponse.
- **`outcome_hint`** est ce qui se passe quand ça marche — des faits, que la narration
  mettra en scène.
- **`requires_items` / `gives_item` / `missing_hint`** gèrent les objets. Un objet exigé
  que rien ne donne dans le scénario est un blocage définitif : c'est refusé.

Une énigme à essais limités déclare `max_attempts: 3` **et** l'issue réservée
`ECHEC_FINAL` dans ses transitions — c'est le patron « trois essais, sinon le combat ».
`riddle_master` décrit le personnage qui pose l'épreuve : il répondra alors en personne
à chaque proposition. `solution_words` liste les mots (en minuscules) qui trahiraient la
solution : ils sont interdits dans la narration d'une tentative **ratée**, même si le
narrateur les a sur le bout de la langue.

## Deux règles de conception qui sont vérifiées

**Le tell des créatures.** Chaque créature non-boss a une mise à mort cachée, qu'un
joueur peut deviner **parce que son intro la télégraphie** (le troll détourne son flanc
pour protéger ses fissures, le gobelin agrippe ses gris-gris dès qu'une flamme
approche). Comme la prose d'un combat remplace l'intro d'origine, **elle doit reprendre
ce tell** — sans quoi la faille devient indevinable. C'est vérifié, dans les deux
langues.

**Un scénario doit pouvoir être gagné.** Toute scène doit être atteignable depuis le
départ, et au moins un chemin doit mener à `END_VICTORY`.

## Ce qu'un fichier ne peut pas encore faire

- **Créer une créature** : `enemy_key` doit désigner l'une des 18 fiches existantes
  (`bestiaire.py`). Un bestiaire déclaré dans le fichier est le lot suivant du chantier.
- **Créer un objet** : `gives_item` se limite aux objets de `scenario.ITEMS`.
- **Choisir sa vignette** : le menu affiche `static/images/<key>/<start>.jpg` si le
  fichier existe (1920×1080), et rien sinon — un scénario sans image s'affiche
  proprement.

## Avant de déposer

```bash
python3 scenario_md.py        # format, anglais, graphe, tells — tout, avec les lignes
python3 valider_scenarios.py  # relit l'ensemble du jeu, votre scénario compris
```

Un fichier invalide n'empêche jamais le jeu de démarrer : il est écarté, bruyamment, et
les autres scénarios se chargent normalement.
