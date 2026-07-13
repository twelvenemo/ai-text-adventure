# TODO — AI Text Adventure

> Fichier de suivi des tâches. Mettre à jour à chaque tâche terminée (déplacer dans « Fait » avec la date).

## À faire
- [ ] **Exploiter l'inventaire en combat** — les objets (ex : arme arcanique) ne sont pas encore connus du LLM de combat
- [ ] **Indices gradués sur les énigmes** — compteur de tentatives, narration d'échec qui souffle discrètement après N essais (REGLES_JEU.md §1.13)
- [ ] **Limiter les potions** — actuellement illimitées en combat (les faire passer par l'inventaire ?)
- [ ] **Étoffer le scénario au fil de l'eau** — nouvelle direction « scénario d'abord » : plus de scènes/énigmes, bestiaire étoffé au fur et à mesure, très peu d'images
- [ ] **Loguer les tentatives d'énigme non matchées** — pour enrichir les déclencheurs avec les bonnes idées des joueurs
- [ ] **Générer les images d'intro épiques + images de mort manquantes** — seules images encore affichées (une intro par scénario + une mort par ennemi) ; il manque notamment l'intro des nouveaux scénarios remaniés et la mort du Gardien du pont ; prompts dans `image_prompts.md` (à élaguer des scènes qui ne s'affichent plus)
- [ ] **Authentification web** — l'interface Flask n'a aucune protection (état en cookie de session)

## Fait

- [x] **Équilibrer les combats pour créer de la tension** (2026-07-13) — l'ennemi frappe désormais à chaque tour (riposte ×0.4 sur une attaque réussie, pleine sinon, aucune si le coup l'abat ; boire une potion laisse une ouverture) ; dégâts par ennemi (`attack` au bestiaire : gobelin 9–15 → gardien 24–36) ; fin du one-shot (MOYEN 20–32 %, FORT 35–55 %, faiblesse ×1.5, force ×0.65) ; la narration reçoit la sévérité des coups subis. Validé par simulation Monte-Carlo (20 000 combats × 4 profils × 5 ennemis + enchaînements) : troll ~40 PV perdus, gardien ~55, enchaînement bandit→gardien ~60 % de morts. Voir REGLES_JEU.md §1.4, §1.6–1.9
- [x] **Réponses personnalisées aux propositions d'énigme** (2026-07-13) — nouveau champ de scène `riddle_master` (persona du personnage qui pose l'épreuve) : sur un échec, le personnage répond en personne à la proposition précise du joueur (ce qu'elle évoque, en quoi elle ne satisfait pas les termes énoncés de l'énigme — jamais d'élément nouveau, anti-fuite préservé) ; réaction personnalisée aussi sur la bonne réponse et la dernière tentative. Premier usage : le gardien du pont. Testé : 18 assertions stub + narrations réelles Groq 70B (anti-fuite vérifié). Voir REGLES_JEU.md §1.13
- [x] **Refonte de l'interface web : journal de partie « table de jeu »** (2026-07-13) — toute la narration s'accumule à l'écran (journal côté client, sessionStorage), narration courante encadrée + fondu, passé estompé, actions restituées « > … », fiche latérale permanente (jauges/inventaire/ennemi), images réduites à l'intro épique du scénario + fins de combat. POST /play renvoie des entrées de journal en JSON. Testé : 46 assertions stub + flux combat + rendu visuel Chrome headless. Voir REGLES_JEU.md §1.14
- [x] **L'épreuve du gardien : énigme à essais limités + boss évitable** (2026-07-13) — nouvelle mécanique `max_attempts` (compteur d'essais, issue réservée `ECHEC_FINAL`, hints de narration `no_match_hint`/`failure_hint`), nouvel ennemi Gardien du pont (200 PV, boss), `lembuscade_du_pont` remanié (4 → 7 scènes : énigme du torrent, boss évitable par la bonne réponse, deux épilogues). Correctif : images de mort manquantes tolérées. Testé : graphe, 20 assertions web, matching réel 10/10, narration du compte à rebours. Voir REGLES_JEU.md §1.13 et docs/scenarios/lembuscade_du_pont.md
- [x] **Inventaire + scènes énigme déterministes** (2026-07-13) — nouveau type de scène `enigme` (solutions dans le code, LLM en matching sémantique + narration anti-fuite, deux appels), inventaire visible en temps réel (console + panneau web), `les_cavernes_oubliees` remanié : fouille du cadavre du gobelin → clé → serrure du coffre, avec boucle de retour si arrivé au coffre sans la clé. Testé : intégrité du graphe, 24 assertions web (provider factice), 11/11 en matching réel (Groq), anti-fuite vérifié. Voir REGLES_JEU.md §1.13

- [x] **Committer et pousser les images de mort** (2026-07-11)
- [x] **Optimiser les images de mort** (2026-07-11) — redimensionnées 2752×1536 → 640×360, converties RGBA → palette 256 couleurs (aucune perte visible, style pixel art) ; ~5 Mo → 110-150 Ko chacune. Originaux haute résolution conservés dans `images_sources/` (hors dépôt, voir `.gitignore`)
