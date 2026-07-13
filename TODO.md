# TODO — AI Text Adventure

> Fichier de suivi des tâches. Mettre à jour à chaque tâche terminée (déplacer dans « Fait » avec la date).

## À faire
- [ ] **Exploiter l'inventaire en combat** — les objets (ex : arme arcanique) ne sont pas encore connus du LLM de combat
- [ ] **Indices gradués sur les énigmes** — compteur de tentatives, narration d'échec qui souffle discrètement après N essais (REGLES_JEU.md §1.13)
- [ ] **Limiter les potions** — actuellement illimitées en combat (les faire passer par l'inventaire ?)
- [ ] **Étoffer le scénario au fil de l'eau** — nouvelle direction « scénario d'abord » : plus de scènes/énigmes, bestiaire étoffé au fur et à mesure, très peu d'images
- [ ] **Loguer les tentatives d'énigme non matchées** — pour enrichir les déclencheurs avec les bonnes idées des joueurs
- [ ] **Générer les vraies illustrations de scènes** — à réévaluer : la direction « peu d'images » réduit le besoin ; prompts disponibles dans `image_prompts.md`
- [ ] **Authentification web** — l'interface Flask n'a aucune protection (état en cookie de session)

## Fait

- [x] **Inventaire + scènes énigme déterministes** (2026-07-13) — nouveau type de scène `enigme` (solutions dans le code, LLM en matching sémantique + narration anti-fuite, deux appels), inventaire visible en temps réel (console + panneau web), `les_cavernes_oubliees` remanié : fouille du cadavre du gobelin → clé → serrure du coffre, avec boucle de retour si arrivé au coffre sans la clé. Testé : intégrité du graphe, 24 assertions web (provider factice), 11/11 en matching réel (Groq), anti-fuite vérifié. Voir REGLES_JEU.md §1.13

- [x] **Committer et pousser les images de mort** (2026-07-11)
- [x] **Optimiser les images de mort** (2026-07-11) — redimensionnées 2752×1536 → 640×360, converties RGBA → palette 256 couleurs (aucune perte visible, style pixel art) ; ~5 Mo → 110-150 Ko chacune. Originaux haute résolution conservés dans `images_sources/` (hors dépôt, voir `.gitignore`)
