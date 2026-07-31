# Fournisseurs LLM — étude comparative

> Étude ouverte le 2026-07-31 à la demande de Cédric (« étudie un nouveau fournisseur,
> j'ai entendu parler de KIMI »), après le constat que le rendu du **ton de narration**
> (REGLES_JEU.md §1.14ter) dépend fortement du modèle, et que les paliers gratuits en
> place se sont révélés trop étroits.
>
> Les règles générales du jeu restent dans `REGLES_JEU.md` ; la chaîne de replis et son
> fonctionnement sont documentés au §1.12. Ce fichier ne traite que du **choix du
> fournisseur et du modèle**.

## Ce qui a déclenché l'étude

Le projet demande **trois contrats** à son modèle, très inégalement difficiles :

1. **Le matching sémantique** (énigmes, finishers) — le plus critique : un faux négatif
   frustre le joueur qui a eu la bonne idée, un faux positif casse l'énigme.
2. **La garde anti-fuite** — ne pas lâcher la solution dans une narration d'échec.
3. **Le registre d'écriture** (ton fixe par scénario) — le plus fragile : c'est là que
   les modèles divergent le plus.

Le 2026-07-31, `llama-3.3-70b-versatile` (Groq, principal) tenait 1 et 2 mais **ignorait
3**. `gemini-2.5-flash` tenait 3 remarquablement, mais son quota gratuit s'est révélé
être de **20 requêtes par jour**, soit une dizaine de tours de jeu.

## Plafonds gratuits constatés (mesures directes, pas des articles)

| Modèle | Fournisseur | Plafond gratuit constaté | Nature |
|---|---|---|---|
| `gemini-2.5-flash` | Google | **20 requêtes / jour** (`GenerateRequestsPerDayPerProjectPerModel-FreeTier`) | journalier — bloquant |
| `llama-3.3-70b-versatile` | Groq | **100 000 tokens / jour** (TPD, palier `on_demand`) | journalier |
| `openai/gpt-oss-120b` | Groq | **8 000 tokens / minute** (TPM) | par minute — se contourne en espaçant |

Les quotas Groq sont **par modèle** : épuiser llama-3.3 ne bloque pas gpt-oss-120b.
C'est ce qui a permis de poursuivre les tests le jour où llama était à sec.

## Kimi (Moonshot AI)

### Intégration technique — triviale

L'API Kimi est **compatible OpenAI**, avec `base_url = https://api.moonshot.ai/v1`, et
supporte tout ce dont le projet a besoin :

- **`tool_choice` forcé par nom de fonction** — c'est exactement le mécanisme de
  `OpenAIProvider._call_tool()` (§1.11) ;
- `response_format` en `json_object` **et** `json_schema` ;
- streaming, contexte long (256k sur K2.6).

Un `KimiProvider(OpenAIProvider)` serait donc un calque de `GroqProvider` — une
quinzaine de lignes, `base_url` et clé mis à part, sans toucher au reste du code.

### Modèles disponibles

`kimi-k3`, `kimi-k2.7-code`, `kimi-k2.7-code-highspeed`, `kimi-k2.6`, `kimi-k2.5`, plus
la génération `moonshot-v1-{8k,32k,128k}`.

### Le point bloquant : il n'y a pas de palier gratuit

Moonshot demande **au moins 1 $ de recharge** pour ouvrir l'accès API. Les paliers sont
indexés sur le cumul rechargé :

| Palier | Recharge cumulée | RPM | TPD |
|---|---|---|---|
| Tier 0 | 1 $ | **3** | 1,5 M tokens / jour |
| Tier 1 | 10 $ | 200 | illimité |
| Tier 2 | 20 $ | 500 | illimité |

Tarifs indicatifs : K2.6 ≈ 0,95 $ / M tokens en entrée, 4 $ / M en sortie ; K2.5
≈ 0,60 $ / 3 $. Des crédits d'essai existent (montants variables selon les promotions —
à vérifier dans la console plutôt que dans les articles, qui se contredisent).

**Lecture pour ce projet** : le Tier 0 à 1 $ plafonne à **3 requêtes par minute**, soit
40 s par tour de jeu (deux appels) — inconfortable. Le Tier 1 à 10 $ (200 RPM, TPD
illimité) serait très confortable, et 1,5 M tokens couvriraient un usage personnel
pendant longtemps au tarif au token.

### Ce qui plaide pour Kimi

Sur *Text Arena*, **Kimi K3 est classé dans le top 10 en écriture créative *et* en suivi
d'instructions** — exactement le couple de qualités qui manque à llama-3.3 sur ce
projet. K2.6 est décrit comme demandant des contraintes plus explicites que les modèles
fermés, ce qui correspond bien à la manière dont les directives de ton sont écrites ici.

### Ce qui n'a pas pu être vérifié

Aucun test réel : cela suppose une clé API, donc une recharge. **Rien n'est intégré à ce
jour** — l'étude s'arrête au constat de faisabilité.

> À noter : plusieurs articles annoncent Kimi K2 comme disponible sur GroqCloud. La
> liste réelle des modèles du compte (`GET /openai/v1/models`) **ne le contient pas**.
> Ne pas se fier aux articles sur ce point.

## La piste immédiate : `openai/gpt-oss-120b` (déjà accessible)

Découvert en listant les modèles réellement offerts par la clé Groq existante. **Gratuit,
aucune inscription supplémentaire, quota distinct de celui de llama-3.3.**

Sur le scénario comique, il **rend le registre** là où llama-3.3 l'ignorait :

> « le coup […] découpe une large entaille, comme un formulaire rejeté qui aurait dû
> être corrigé […] la bataille bureaucratique continue entre les piles de papiers et les
> coups de massue »

Validation réelle sur les trois contrats du projet — **21/22 au total** :

| Contrat | Résultat |
|---|---|
| Matching, épreuve de l'attente (FR) | **8/8** — dont « l'ennui » → refusé, le cas corrigé le matin même : c'est la revalidation qui manquait |
| Matching, épreuve de l'attente (EN) | **2/2** |
| Matching, épreuve de l'Ancien (non-régression) | **2/3** — voir le point de vigilance ci-dessous |
| Finishers | **5/5**, dont les deux cas négatifs qui comptent : briser la montre du troll et le frapper ne déclenchent **pas** la pause |
| Garde anti-fuite `solution_words` | **4/4** narrations d'échec sans fuite |
| Registre | comique, solennel et clinique **nettement distincts** sur la même scène — ce que llama-3.3 ne faisait pas |

**Point de vigilance — plus strict que llama-3.3 sur les reformulations.** « Les
empreintes que j'ai suivies » a été **refusé** sur l'épreuve de l'Ancien, là où
llama-3.3 et Gemini l'acceptaient, alors même que le `match` du déclencheur cite
« l'empreinte, les empreintes de pas ». Un faux négatif de ce genre frustre le joueur
qui a eu la bonne idée. À surveiller sur les autres épreuves, et à corriger en
élargissant les `match` concernés (le remède est purement textuel, dans `scenario.py`).

Deux autres modèles du compte ont été écartés d'emblée : `qwen/qwen3.6-27b` et
`llama-3.1-8b-instant` échouent tous deux sur l'appel d'outil forcé
(`tool_use_failed`) — ils ne tiennent pas le contrat JSON strict du projet (§1.11).

## Configuration retenue (2026-07-31)

Les quotas Groq étant comptés **par modèle**, la chaîne de replis accepte désormais la
syntaxe `fournisseur:modèle` (§1.12) et peut donc enchaîner **deux modèles Groq** avec
une seule clé API — ce qui cumule leurs quotas :

```
LLM_PROVIDER=groq:openai/gpt-oss-120b
LLM_FALLBACK_PROVIDERS=groq:llama-3.3-70b-versatile,gemini
```

Lecture de cette chaîne :

1. **`gpt-oss-120b`** en principal — le registre est rendu, quota par minute ;
2. **`llama-3.3-70b`** en premier repli — même clé, quota journalier distinct : quand le
   premier sature, la partie continue, **avec un ton plat mais sans interruption** ;
3. **`gemini`** en dernier recours — excellent registre, mais 20 requêtes/jour.

Le compromis est explicite : on ne perd jamais la partie, on perd au pire le registre.

## Recommandation

1. **Fait, sans rien dépenser** : la chaîne ci-dessus. On récupère le registre *et* un
   quota utilisable, au prix d'une vigilance sur les faux négatifs de matching.
2. **Si le confort prime et qu'un budget est acceptable** : Kimi Tier 1 (10 $) est le
   meilleur candidat de l'étude — API compatible, intégration de quinze lignes, et un
   modèle réputé précisément sur les deux qualités qui manquent ici. À valider par un
   test réel avant de trancher. L'ajouter ne demanderait qu'une classe
   `KimiProvider(OpenAIProvider)` et une entrée `kimi:kimi-k3` dans la chaîne.
3. **À conserver dans tous les cas** : la chaîne de replis (§1.12) rend ces choix peu
   risqués — un fournisseur épuisé bascule sur le suivant sans casser la partie.
