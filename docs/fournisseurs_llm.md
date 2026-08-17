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

> **Périmée depuis le 2026-08-17** : Groq a retiré toute la famille llama
> (`llama-3.3-70b-versatile` répond `404 model_not_found`) et `zai:glm-4.5-flash` a pris
> sa place. Chaîne courante :
>
> ```
> LLM_PROVIDER=groq:openai/gpt-oss-120b
> LLM_FALLBACK_PROVIDERS=zai:glm-4.5-flash,gemini
> ```

## Changer de modèle : ce qu'il faut refaire

Changer de modèle ne se limite pas à éditer `.env`. Le jeu demande **trois contrats**
à son LLM (voir en tête de ce fichier), et seul le premier est réellement fragile d'un
modèle à l'autre.

### 1. Rejouer l'audit du matching — obligatoire

```bash
python3 audit_matching.py --modele openai/gpt-oss-120b   # ou --rapide
```

`audit_matching.py` (racine du dépôt) rejoue 48 formulations réelles de joueur sur les
18 scènes énigme et **sort en erreur** dès qu'un cas échoue. Il distingue trois natures
d'anomalie, par gravité croissante :

| Anomalie | Ce que vit le joueur | Remède |
|---|---|---|
| **Faux négatif** | Il a la bonne idée et se fait refuser — sur une épreuve, un essai perdu sur trois | Élargir le `match` : décrire l'**intention**, pas le geste ; ne pas laisser la **tournure** peser |
| **Faux positif** | Une réponse fausse est acceptée, l'énigme ne veut plus rien dire | Resserrer le `match` en excluant les concepts voisins |
| **Mauvais déclencheur** | L'action l'emmène dans une autre branche du scénario sans qu'il comprenne | Départager les `match` concurrents |

La batterie contient **les deux familles de cas**, et c'est délibéré : plusieurs pièges
anti-faux-positif reprennent volontairement la tournure autorisée avec un contenu faux
(« le vent que j'ai senti sur la piste », « la boue que j'ai piétinée »). Sans eux, on
peut « réparer » des faux négatifs en élargissant les `match` jusqu'à vider les énigmes
de leur sens sans s'en apercevoir.

### 2. Vérifier les `match` élargis pour un modèle précis

Deux élargissements datent du 2026-08-02, et ils ne se valent pas :

- **Le but des boucles de retour** (« y compris pour aller chercher la clé qui
  manque ») — **à conserver quel que soit le modèle**. Ce n'était pas une faiblesse de
  `gpt-oss-120b` : le `match` décrivait un geste sans son intention, n'importe quel
  modèle pouvait le rater. C'est une correction intrinsèque.
- **La clause sur la tournure** des huit `match` de `bonne_reponse` (« c'est ce que la
  réponse DÉSIGNE qui compte, jamais sa formulation ») — **à réévaluer**. Elle compense
  un comportement observé chez `gpt-oss-120b` : llama-3.3 et Gemini acceptaient « les
  empreintes que j'ai suivies » sans elle. Elle est *a priori* inoffensive ailleurs
  (elle ne dit rien sur le contenu, et les pièges anti-faux-positif le confirment), mais
  ce n'est pas garanti pour un modèle futur : si l'audit signale des faux positifs de
  forme après un changement, c'est la première clause à interroger.

### 3. Contrôler le reste

- **Garde anti-fuite** (`solution_words`, §1.13) : la relance automatique protège déjà,
  mais un modèle plus bavard la déclenchera plus souvent — donc plus de replis sobres.
  À surveiller sur l'épreuve de l'Ancien et celle de l'attente, les deux dont la réponse
  appartient au vocabulaire naturel du décor.
- **Registre** (§1.14ter) : à vérifier à l'œil sur une scène, en comparant deux tons
  éloignés (comique / clinique). C'est le contrat le plus inégal d'un modèle à l'autre,
  mais aussi le moins grave — un ton plat n'empêche pas de jouer.
- **Contrat d'outil forcé** : certains modèles échouent en `tool_use_failed`
  (`qwen/qwen3.6-27b`, `llama-3.1-8b-instant`). Ce n'est **pas** une erreur de quota :
  aucun repli ne se déclenche, l'erreur remonte au joueur. Un modèle qui échoue ici est
  éliminé d'office.

## Les fournisseurs chinois à palier gratuit (étude 2026-08-17)

> Ouverte à la demande de Cédric (« j'ai entendu parler d'une IA chinoise gratuite, est-ce
> l'occasion de rendre le jeu complètement gratuit ? »). Prolonge l'étude Kimi du 31/07 :
> Moonshot est déjà un fournisseur chinois, mais **payant**.

**Rappel préalable : le jeu ne coûte déjà rien.** La chaîne en place (Groq × 2 + Gemini)
tourne intégralement sur des paliers gratuits. La question n'est donc pas le prix, mais
les **deux points faibles** de cette gratuité : des quotas étroits (8 000 tokens/minute
sur le principal, 20 requêtes/jour sur le dernier recours) et un registre inégal.

### Ce qui est réellement gratuit en août 2026

| Fournisseur | Palier gratuit | Verdict |
|---|---|---|
| **GLM / Z.ai** (Zhipu) | `glm-4.7-flash`, `glm-4.5-flash` **gratuits, sans expiration, sans carte** | **seul palier permanent** |
| DeepSeek | 5 M tokens offerts à l'inscription, puis payant (~0,14 $/M en entrée) | crédit d'essai |
| Qwen (Alibaba) | palier gratuit **fermé le 2026-04-15** ; ~1 M tokens/modèle, 90 jours, endpoint Singapour | crédit d'essai |
| Kimi (Moonshot) | aucun — 1 $ minimum (voir plus haut) | payant |
| MiniMax | aucun palier gratuit standard | payant |

Doubao (ByteDance), ERNIE (Baidu), Hunyuan (Tencent) annoncent des paliers gratuits, mais
conditionnés à une candidature ou à une campagne promotionnelle — pas exploitables ici.

**Seul GLM mérite donc l'étude.** Ordres de grandeur du palier gratuit : ~1 requête par
seconde, ~1 000 requêtes par jour. À comparer aux quotas actuels : un tour de jeu coûte
deux appels, soit **~500 tours par jour** contre les 10 tours que permet Gemini.

### Le point bloquant : `tool_choice` ne peut pas être forcé

L'API Z.ai est compatible OpenAI (`base_url = https://api.z.ai/api/paas/v4`), mais sa
documentation est explicite : *« The default value is auto, and **only auto is
supported** »*. Or tout le chemin `OpenAIProvider._call_tool()` (§1.11) repose sur
`tool_choice={"type": "function", "function": {"name": ...}}`.

**Un `ZaiProvider(OpenAIProvider)` — le calque de `GroqProvider` — ne marcherait donc
pas.** En revanche `response_format={"type": "json_object"}` est supporté, c'est-à-dire
**exactement le chemin déjà écrit pour Ollama** : `OllamaProvider._call_json_mode()`, avec
ses prompts `*_SYSTEM_PROMPT_JSON_MODE` et son dé-balisage markdown. L'intégration reste
donc d'une quinzaine de lignes, mais en héritant d'`OllamaProvider`, pas d'`OpenAIProvider`.

Conséquence à ne pas perdre de vue : **plus de schéma contraint**, donc plus d'enum forcé
sur `matched_trigger` / `matched_finisher`. Les garde-fous existent déjà (rabattement sur
`AUCUN` quand l'id est inconnu, lignes 1004 et 1029 de `llm_providers.py`), mais ils
transforment une hallucination d'id en **faux négatif** — c'est-à-dire précisément
l'anomalie qui frustre le joueur. D'où l'audit obligatoire ci-dessous.

### Le second risque : la latence — mesuré, et il départage les deux modèles

L'article qui donnait 26 s pour 200 tokens n'avait pas tort, **mais il parlait du 4.7**.
Mesure directe du 2026-08-17, sur une vraie narration d'énigme, raisonnement déjà coupé,
4 appels par modèle :

| Modèle | Moyenne par appel | Par tour de jeu | Échecs |
|---|---|---|---|
| **`glm-4.5-flash`** | **4,8 s** | ~10 s | **0 / 4** |
| `glm-4.7-flash` | 16,1 s | ~32 s | 1 / 4 (429 « surchargé ») |

**C'est `glm-4.5-flash` qu'il faut prendre, malgré son numéro inférieur** — d'où le
défaut retenu dans `ZaiProvider` et l'avertissement dans `.env.example` : « ne pas mettre
à jour vers le 4.7 ».

Deux remarques de terrain :

- `GET /models` **ne liste aucun modèle Flash** (il ne renvoie que les payants, de
  `glm-4.5` à `glm-5.3`) — pourtant les deux Flash répondent. Contrairement à Groq, la
  liste des modèles n'est donc pas une source fiable ici.
- Le code d'erreur **1305** (« service may be temporarily overloaded ») apparaît par
  intermittence sur le palier gratuit. Il remonte en HTTP 429, donc `is_quota_error` le
  traite comme un quota et bascule sur le repli suivant : le joueur ne voit rien.

### Résultats du test réel (2026-08-17)

Clé gratuite créée sans carte, `ZAI_API_KEY` dans `.env`, puis les trois contrats du
projet joués pour de vrai sur **`glm-4.5-flash`** :

| Contrat | Résultat |
|---|---|
| **Latence** | **4,8 s / appel**, ~10 s par tour, 0 échec sur 4 — acceptable (voir le tableau ci-dessus) |
| **Matching** (`audit_matching.py --fournisseur zai --modele glm-4.5-flash --pause 3`) | **48/48**, aucune anomalie — ni faux négatif, ni faux positif, **les 8 pièges de tournure refusés**, l'anglais compris |
| **Registre** | solennel, comique et clinique **nettement distincts** ; le **macabre reste plat**, indistinct du neutre |
| **Français** | 1 dérapage sur 16 narrations : un « now » anglais et un accord fautif dans la même phrase comique. Contre-mesure sur 12 tirages : **0 anglicisme** |
| **Fumée web** | partie réelle jouée de bout en bout sur GLM **seul, repli désactivé** — aucune erreur |

Le matching à 48/48 est le résultat marquant : c'est **mieux que `gpt-oss-120b`**, qui
avait laissé passer deux faux négatifs avant les correctifs du 2026-08-02. La crainte
attachée au mode JSON (pas d'enum contraint, donc une hallucination d'id se lit comme un
faux négatif) ne s'est pas matérialisée une seule fois.

**Réserve honnête sur le français** : la détection d'anglicismes est automatique, mais les
**fautes d'accord** ne le sont pas — « la concentration absolu » est passée sous le radar
et n'a été vue qu'à la relecture. La fréquence réelle des fautes de grammaire n'est donc
pas mesurée, seulement celle des mots anglais.

**Pause d'audit** : `--pause 3` suffit ici (Z.ai est limité à ~1 requête/seconde), contre
les 13 s par défaut calibrées sur les 8 000 tokens/minute de `gpt-oss-120b`.

À noter, sans enjeu réel pour un projet personnel mais autant l'écrire : les actions de
jeu partent sur des serveurs opérés en Chine.

### Où il est placé dans la chaîne

**En repli, devant `gemini`**, pas en principal : `gpt-oss-120b` reste plus rapide (~1 s)
et son registre est acquis. GLM prend le relais quand le quota par minute du principal
sature — 10 s par tour, mais la partie continue et le registre tient.

### Effet de bord découvert : `llama-3.3-70b-versatile` n'existe plus

La sonde `probe()` de la chaîne complète a révélé que **Groq a retiré toute la famille
llama** : `llama-3.3-70b-versatile` répond `404 model_not_found`. Le premier repli de la
chaîne était donc **mort**, et un 404 n'étant **pas** une erreur de quota, il serait
remonté au joueur au lieu de déclencher un repli.

Modèles réellement offerts par la clé Groq au 2026-08-17 : `openai/gpt-oss-120b`,
`openai/gpt-oss-20b`, `openai/gpt-oss-safeguard-20b`, `qwen/qwen3.6-27b`,
`groq/compound{,-mini}`, plus les modèles audio et les garde-fous de prompt.

L'entrée morte a été retirée. `openai/gpt-oss-20b`, remplaçant naturel *a priori* (même
famille, quota distinct, contrat d'outil forcé tenu en 0,8 s), a été **audité puis
écarté** : **46/48**, deux faux négatifs.

| Cas refusé | Attendu | Ce que dit le `match` |
|---|---|---|
| « ils sont morts d'**effroi** » (Veilleuse) | `bonne_reponse` | « la peur, la terreur, **l'effroi**, l'épouvante… » + clause sur la tournure |
| « je regarde dans sa **besace** » (cadavre du gobelin) | `fouiller` | « fouiller le cadavre, **la besace** ou les affaires du gobelin » |

**Le mot exact du joueur figure déjà dans le `match` dans les deux cas.** Ce ne sont donc
pas des `match` mal écrits — contrairement aux faux négatifs du 2026-08-02, il n'y a rien
à corriger dans `scenario.py`, et les élargir davantage n'exposerait qu'à des faux
positifs. C'est une faiblesse du modèle, et aucun faux positif ne vient la compenser :
`gpt-oss-20b` rejoint `qwen/qwen3.6-27b` et `llama-3.1-8b-instant` sur la liste des
écartés.

**Conséquence à retenir : le cumul de quotas Groq n'est plus exploitable.** Il ne reste
qu'un seul modèle Groq utilisable par ce projet (`gpt-oss-120b`) ; la chaîne à trois
maillons repose désormais sur trois fournisseurs distincts, ce qui est d'ailleurs plus
robuste qu'une double entrée chez le même.

## Recommandation

1. **Fait, sans rien dépenser** : la chaîne ci-dessus. On récupère le registre *et* un
   quota utilisable, au prix d'une vigilance sur les faux négatifs de matching.
2. **Fait le 2026-08-17, sans rien dépenser non plus** : `zai:glm-4.5-flash` en repli
   devant `gemini`. Validé en réel sur les trois contrats — **48/48 au matching**, 4,8 s
   par appel, registre distinct — et il apporte ~1 000 requêtes/jour là où Gemini en
   donne 20. **Prendre le 4.5, pas le 4.7** (trois fois plus lent malgré son numéro).
   La chaîne est désormais `groq:openai/gpt-oss-120b` → `zai:glm-4.5-flash` → `gemini`,
   le repli `groq:llama-3.3-70b-versatile` ayant disparu de chez Groq.
3. **Refermé le 2026-08-17** : `groq:openai/gpt-oss-20b` audité et **écarté** (46/48,
   deux faux négatifs sur des mots pourtant cités dans le `match`). La chaîne reste à
   trois maillons chez trois fournisseurs distincts.
4. **Si le confort prime et qu'un budget est acceptable** : Kimi Tier 1 (10 $) est le
   meilleur candidat de l'étude — API compatible, intégration de quinze lignes, et un
   modèle réputé précisément sur les deux qualités qui manquent ici. À valider par un
   test réel avant de trancher. L'ajouter ne demanderait qu'une classe
   `KimiProvider(OpenAIProvider)` et une entrée `kimi:kimi-k3` dans la chaîne.
5. **À conserver dans tous les cas** : la chaîne de replis (§1.12) rend ces choix peu
   risqués — un fournisseur épuisé bascule sur le suivant sans casser la partie.
