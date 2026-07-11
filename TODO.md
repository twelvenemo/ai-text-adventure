# TODO — AI Text Adventure

> Fichier de suivi des tâches. Mettre à jour à chaque tâche terminée (déplacer dans « Fait » avec la date).

## À faire
- [ ] **Générer les vraies illustrations de scènes** — seules les images de mort sont faites ; prompts disponibles dans `image_prompts.md` (génération manuelle via nanobanana)
- [ ] **Limiter les potions** — actuellement illimitées en combat
- [ ] **Ajouter un inventaire** — objets ramassés dans les scènes, utilisables en combat ou en narration
- [ ] **Authentification web** — l'interface Flask n'a aucune protection (état en cookie de session)

## Fait

- [x] **Committer et pousser les images de mort** (2026-07-11)
- [x] **Optimiser les images de mort** (2026-07-11) — redimensionnées 2752×1536 → 640×360, converties RGBA → palette 256 couleurs (aucune perte visible, style pixel art) ; ~5 Mo → 110-150 Ko chacune. Originaux haute résolution conservés dans `images_sources/` (hors dépôt, voir `.gitignore`)
