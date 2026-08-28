# AI Text Adventure

[![tests](https://github.com/twelvenemo/ai-text-adventure/actions/workflows/tests.yml/badge.svg)](https://github.com/twelvenemo/ai-text-adventure/actions/workflows/tests.yml)
[![Python 3.12+](https://img.shields.io/badge/python-3.12%2B-blue)](https://www.python.org/)
[![Licence MIT](https://img.shields.io/badge/licence-MIT-green)](LICENSE)

Un jeu de rôle textuel où un modèle de langage tient le rôle du Maître du Jeu — **sans
jamais calculer quoi que ce soit**. Il lit ce que le joueur écrit, le classe, et raconte.
Tous les nombres (dégâts, jauges, issues, transitions) sont l'affaire du code Python.

Huit scénarios, bilingue anglais / français, jouable au navigateur ou au terminal.

![Le menu de sélection des scénarios](docs/captures/menu.jpg)

---

## Pourquoi ce n'est pas un « wrapper » de plus

Confier un jeu à un modèle de langage, c'est buter sur quatre problèmes concrets. Le
projet existe pour les résoudre, et c'est là que se trouve l'ingénierie.

### 1. Un modèle ne sait pas tenir des chiffres — alors il n'y touche pas

Chaque tour de combat se joue en **deux appels séparés**, jamais un seul :

```
1.  classification  →  {action_category, roll_outcome, intensity, resource_type}
                       ("j'enflamme ses gris-gris" → ATTACK / REUSSITE / MOYEN / MAGIE)

2.  le code Python  →  resolve_action() calcule les dégâts, les jauges, l'issue
                       (48 PV × 1.5 pour la faiblesse = 72, riposte 28 × 0.4 = 11)

3.  narration       →  le modèle raconte, informé du résultat mécanique RÉEL
                       (sévérité du coup, état des deux camps, issue du tour)
```

Le modèle n'est jamais en position d'inventer un nombre, et la narration ne peut pas
contredire la mécanique : elle reçoit le résultat déjà calculé. Cette séparation est
aussi ce qui rend le jeu **entièrement testable hors ligne** — 189 tests tournent en
moins de deux secondes sans toucher au réseau.

### 2. Un narrateur bavard vend la mèche — une garde déterministe l'en empêche

Sur une énigme, le modèle qui narre l'échec ne voit **jamais** la liste des solutions :
seul l'appel de matching les reçoit. La consigne ne suffit pourtant pas. Quand la
réponse fait partie du vocabulaire naturel du décor — « la trace » dans un scénario de
pistage — le narrateur la lâche quand même : **2 fois sur 10** en mesure réelle.

D'où une garde qui ne dépend d'aucune consigne : `solution_words` relit la narration,
relance jusqu'à deux fois, puis se replie sur un texte sobre. Zéro fuite sur dix
tirages après coup.

### 3. Les paliers gratuits sont étroits — la partie ne doit pas s'arrêter pour autant

Une chaîne de repli enchaîne trois fournisseurs (`groq:openai/gpt-oss-120b` →
`zai:glm-4.5-flash` → `gemini`) et distingue soigneusement deux erreurs :

| Erreur | Comportement | Pourquoi |
|---|---|---|
| Quota / crédit épuisé | bascule, et **mémorise** le délai de reprise | sinon chaque tour gaspille un appel sur un fournisseur mort |
| Erreur réelle (clé invalide, bug) | **remonte**, sans repli | un bug masqué par une bascule est un bug invisible |

Le délai est extrait de l'erreur elle-même (`Retry-After`, `try again in 2m59.5s`,
`retryDelay`), et le fournisseur principal reprend la main dès qu'il est disponible.
Le jeu tourne **à coût nul** sur trois fournisseurs gratuits.

### 4. Le contenu se dégrade en silence — alors il est devenu un contrat vérifiable

Un graphe de scènes ne « plante » pas : une faute de frappe dans un nom de champ, une
issue jamais produite, une transition vers une scène supprimée — le moteur n'en sait
rien, et c'est le joueur qui tombe dedans. `valider_scenarios.py` en fait un contrat :

```
$ python3 valider_scenarios.py
  les_cavernes_oubliees — 19 scènes
  ...
8 scénario(s), 97 scènes — 0 erreur(s), 0 avertissement(s)

Graphe intègre : toutes les transitions aboutissent, toutes les scènes sont atteintes,
toutes les issues sont déclarées.
```

Vérifié par injection : **20 fautes plausibles, 20 détectées et situées**. Le contrôle
va au-delà du graphe — il vérifie par exemple qu'une créature dont la mise à mort est
devinable **télégraphie sa faille** dans son texte d'introduction, **dans les deux
langues**. Cette règle-là était écrite depuis des mois et avait dérivé en silence : la
première exécution a trouvé deux créatures qui ne la respectaient pas.

![Une partie en cours](docs/captures/partie.jpg)

---

## Démarrer

Une clé d'API suffit — celle de Groq est gratuite et sans carte bancaire.

```bash
git clone https://github.com/twelvenemo/ai-text-adventure.git
cd ai-text-adventure
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

cp .env.example .env        # puis renseignez GROQ_API_KEY

python3 app.py              # interface web  → http://localhost:5000
python3 main.py             # ou console
```

Avec Docker : `docker compose up`.

Six fournisseurs sont pris en charge (`anthropic`, `openai`, `gemini`, `groq`, `zai`,
`ollama` en local), à déclarer au format `fournisseur:modèle` :

```bash
LLM_PROVIDER=groq:openai/gpt-oss-120b
LLM_FALLBACK_PROVIDERS=zai:glm-4.5-flash,gemini
```

---

## Écrire un scénario, sans toucher au code

Déposez un fichier `.md` dans `scenarios/` : il apparaît au menu. Le fichier porte le
graphe, la prose, sa traduction anglaise **et** ses créatures.

```markdown
---
key: le_puits_des_murmures
title: Le Puits des Murmures
tone: horrifique
start: intro
---

## scene: la_margelle
type: narrative
resolution: jugement
reward: {resource: stamina, amount: 15}
transitions: {REUSSITE: le_veilleur, PARTIEL: le_veilleur, ECHEC: la_chute}

La margelle est glissante de mousse et la corde du seau descend dans le noir sans
qu'on en devine le bout.

-- en --
The rim is slick with moss, and the bucket rope drops into the dark with no end in
sight.
```

Une seule règle de format : les lignes `clé: valeur` collées au titre sont de la
**mécanique**, la prose commence après la première ligne vide. Un fichier fautif est
**écarté, jamais fatal** — un contributeur ne casse pas le jeu des autres — et l'erreur
est toujours *située* :

```
scenarios/mon_scenario.md, ligne 34 — scène « la_margelle » :
    champ inconnu : « transition ».
    → Champs acceptés ici : enemy_key, penalty, resolution, reward, transitions, type…
```

Modèle annoté complet : [`scenarios/exemples/le_puits_des_murmures.md`](scenarios/exemples/le_puits_des_murmures.md).
Guide d'auteur : [`scenarios/README.md`](scenarios/README.md).
`python3 scenario_md.py --exporter <clé>` convertit un scénario existant pour partir de lui.

---

## Vérifier

```bash
pip install -r requirements-dev.txt
pytest                          # 189 tests, aucun appel réseau

python3 valider_scenarios.py    # intégrité du graphe des 8 scénarios
python3 translations.py         # complétude des traductions anglaises
python3 scenario_md.py --test   # aller-retour export → relecture du format
python3 audit_matching.py       # matching sémantique face au vrai modèle (réseau)
```

Le dernier sort du lot : c'est le seul contrat du jeu qui **dépend du modèle**, donc le
seul qui ne peut pas se vérifier hors ligne. Il se rejoue avant tout changement de
fournisseur — c'est ainsi que `gpt-oss-20b` a été écarté (46/48, deux faux négatifs) et
que `glm-4.5-flash` a été retenu (48/48).

---

## Le dépôt

| | |
|---|---|
| `main.py` | moteur console, et les fonctions pures partagées avec le web |
| `app.py` | interface Flask « table de jeu » : le journal s'accumule comme un livre qui s'écrit |
| `combat.py` | résolution déterministe — dégâts, ressources, ripostes, mises à mort |
| `llm_providers.py` | six fournisseurs, schémas d'appel d'outil, chaîne de repli |
| `scenario.py` | les 8 scénarios (97 scènes) et les objets |
| `bestiaire.py` | 18 créatures : forces et faiblesses cachées, personnalité, mise à mort |
| `translations.py` | miroir anglais complet + test de complétude |
| `scenario_md.py` | le format de contribution : analyseur, validation, export |
| `valider_scenarios.py` | le contrôle d'intégrité du graphe |
| `tests/` | 189 tests, sans réseau |

**[`REGLES_JEU.md`](REGLES_JEU.md)** est le journal de conception : chaque mécanique y
est datée, motivée, et souvent accompagnée du chiffre qui l'a décidée (simulations
Monte-Carlo d'équilibrage, taux de fuite mesurés, audits de matching). C'est le
document de référence du projet — il se lit par sections, pas d'un bout à l'autre.

Pour entrer dans le code sans lire le journal : **[`docs/architecture.md`](docs/architecture.md)**
(le tour de jeu, les contrats d'appel, où vit l'état, les invariants).

Voir aussi [`docs/`](docs/) : une fiche par scénario, l'étude comparative des
fournisseurs LLM, et l'étude du format de contribution.

---

## Licence

MIT — voir [LICENSE](LICENSE).
