# Prompts d'illustration — Nano Banana (Gemini image generation)

Direction « peu d'images » (2026-07-15) : **trois planches par scénario**, rien d'autre.

1. **Intro épique HD** — l'image du choix du scénario (vignette du menu) et la première
   entrée du journal. C'est la vitrine du scénario : la seule image générée et servie
   en haute définition.
2. **Réussite** — affichée sur la scène d'épilogue, quand le scénario est terminé avec
   succès. (Les scénarios refondus sur le modèle du pont — `lembuscade_du_pont`,
   `les_cavernes_oubliees`, `lantre_du_golem` — ont deux épilogues chacun, sagesse /
   combat, donc deux images de réussite.)
3. **Mort** — affichée à la défaite (PV à 0), quelle que soit la scène. Une par
   scénario, ancrée dans son décor. Remplace les anciennes images de mort par ennemi
   (`static/images/enemies/*_mort.png`) et `hero_mort.png`.

**15 images au total.** Les prompts des anciennes scènes intermédiaires et des morts
par ennemi ont été retirés (les fichiers existants sur disque ne sont plus affichés).
Plus besoin de `generate_placeholders.py` : une image absente n'affiche simplement rien
(`static_url_if_exists()`).

**Changement de style (2026-07-15)** : fini le pixel art — style **peinture numérique
épique façon couvertures de livres D&D**. Toutes les planches sont à régénérer, y
compris les intros déjà en place (mélanger pixel art et peinture épique jurerait).

> ⚠️ L'affichage des images de réussite et de mort par scénario reste à brancher dans
> `app.py` (voir TODO.md) — l'intro, elle, s'affiche déjà.

## Générateur et formats

- **Générateur : Nano Banana Pro** (Gemini 3 Pro Image) de préférence — sortie native
  2K/4K, ratio 16:9 réglable à part, et surtout **image de référence** : générer
  d'abord l'intro des Cavernes Oubliées, puis la passer en référence de style aux 14
  autres générations pour verrouiller la cohérence visuelle. Le Nano Banana standard
  convient aussi pour les images de réussite/mort (servies en petit).
- **Intro HD** : générer en **16:9, 2K** (ex. 2048×1152), servir en 1920×1080.
- **Réussite / mort** : générer en 16:9 puis redimensionner **960×540** (une peinture
  détaillée devient boueuse à 640×360, contrairement au pixel art).
- **Optimisation du poids** : la conversion palette 256 du 2026-07-11 était adaptée au
  pixel art, pas à une peinture numérique (dégradés massacrés) — recompresser en
  **JPEG qualité ~85 ou WebP** si le PNG dépasse ~800 Ko (intro) / ~400 Ko
  (réussite/mort). Attention : la convention `scene_image_path()` attend des `.png` —
  si on passe en `.jpg`/`.webp`, l'adapter lors du branchement dans `app.py`.
  Originaux pleine résolution à conserver dans `images_sources/` (hors dépôt).
- Si le ratio se règle hors du prompt, le fixer à **16:9** en plus de la mention dans
  le texte (la mention seule ne garantit pas le cadrage).

**Style commun** (déjà inclus dans chaque prompt, à garder identique partout) :

> Epic high-fantasy digital painting in the style of classic Dungeons & Dragons
> rulebook cover art, dramatic cinematic lighting, painterly detail, rich textures,
> atmospheric depth and grand sense of scale, no text, no UI elements, no watermark,
> 16:9 widescreen cinematic composition.

**Descripteur récurrent du joueur** (identique dans tous les scénarios) :

> `a lone hooded adventurer in worn leather armor, carrying a lit torch in one hand and a short sword in the other`

---

## Scénario : `les_cavernes_oubliees`

**Descripteurs récurrents** : environnement grotte — `rough-hewn wet limestone cave walls, jagged rock formations, patches of faint bioluminescent fungus, damp earthy atmosphere` ; Doyenne — `an immense ancient blind cave guardian with pale rock-like skin faintly glowing like the cave fungus, sealed eyes, massive head tilted as if listening, solemn and dignified presence`.

### Intro épique HD
`(static/images/les_cavernes_oubliees/intro.png)`

> Epic key art, dramatic sense of scale: a lone hooded adventurer in worn leather armor, carrying a lit torch in one hand and a short sword in the other, standing small before a colossal gaping cave mouth carved into a mountainside, an old weathered map held open in the torchlight, a faint arcane blue glow emanating from deep within the darkness, dusk sky with the first stars, sense of legend and buried treasure ahead. Epic high-fantasy digital painting in the style of classic Dungeons & Dragons rulebook cover art, dramatic cinematic lighting, painterly detail, rich textures, atmospheric depth and grand sense of scale, no text, no UI elements, no watermark, 16:9 widescreen cinematic composition.

### Réussite — voie de la sagesse
`(static/images/les_cavernes_oubliees/epilogue_sagesse.png)`

> An immense ancient blind cave guardian with pale rock-like skin faintly glowing like the cave fungus, sealed eyes, massive head tilted as if listening, solemnly stepping aside to reveal a vast glittering hoard of ancient tarnished gold and relics in a huge cavern chamber whose walls are constellated with patches of faint bioluminescent fungus, a lone hooded adventurer in worn leather armor walking past her with quiet dignity, ornate rune-etched sword at their side, mood of earned respect and wisdom rewarded. Epic high-fantasy digital painting in the style of classic Dungeons & Dragons rulebook cover art, dramatic cinematic lighting, painterly detail, rich textures, atmospheric depth and grand sense of scale, no text, no UI elements, no watermark, 16:9 widescreen cinematic composition.

### Réussite — voie du combat
`(static/images/les_cavernes_oubliees/epilogue_combat.png)`

> An immense ancient blind cave guardian with pale rock-like skin collapsed unmoving beside a vast hoard of ancient tarnished gold and relics, the faint glow of her skin fading out, a battered lone hooded adventurer in worn leather armor standing over the treasure with an ornate rune-etched sword lowered, patches of bioluminescent fungus dimming across the cavern walls, heavy silence, mood of a hard-won pyrrhic victory. Epic high-fantasy digital painting in the style of classic Dungeons & Dragons rulebook cover art, dramatic cinematic lighting, painterly detail, rich textures, atmospheric depth and grand sense of scale, no text, no UI elements, no watermark, 16:9 widescreen cinematic composition.

### Mort
`(static/images/les_cavernes_oubliees/mort.png)`

> A lone hooded adventurer in worn leather armor collapsed face-down on the floor of a dark cave, their torch guttering out beside them, short sword fallen just out of reach, rough-hewn wet limestone cave walls and jagged rock formations fading into deep darkness, only patches of faint bioluminescent fungus still glowing, somber and final game-over mood. Epic high-fantasy digital painting in the style of classic Dungeons & Dragons rulebook cover art, dramatic cinematic lighting, painterly detail, rich textures, atmospheric depth and grand sense of scale, no text, no UI elements, no watermark, 16:9 widescreen cinematic composition.

---

## Scénario : `lantre_du_golem`

**Descripteurs récurrents** : temple — `a sunken ancient temple with damp moss-covered stone walls, cracked pillars, shallow standing water, shafts of pale light from above` ; golem — `a towering stone golem with glowing cracks of light across its rocky body` ; Archiviste — `a solemn spectral archivist, translucent ghost of an elderly scholar in flowing archivist robes, two pale ember-like eyes, surrounded by engraved memorial stelae with half-erased names`.

### Intro épique HD
`(static/images/lantre_du_golem/intro.png)`

> Epic key art, dramatic sense of scale: a lone hooded adventurer in worn leather armor, carrying a lit torch in one hand and a short sword in the other, silhouetted at the top of a long flight of worn wet stone steps plunging down into a sunken ancient temple, colossal cracked pillars and moss-covered stone walls, shafts of pale light piercing the gloom from openings above, shallow standing water reflecting the torchlight far below, sense of forgotten history and a slumbering guardian. Epic high-fantasy digital painting in the style of classic Dungeons & Dragons rulebook cover art, dramatic cinematic lighting, painterly detail, rich textures, atmospheric depth and grand sense of scale, no text, no UI elements, no watermark, 16:9 widescreen cinematic composition.

### Réussite — voie de la sagesse
`(static/images/lantre_du_golem/epilogue_sagesse.png)`

> A solemn spectral archivist, translucent ghost of an elderly scholar in flowing archivist robes with two pale ember-like eyes, bowing ceremoniously and gently dissolving into motes of pale light among engraved memorial stelae with half-erased names, a lone hooded adventurer in worn leather armor holding an open small stone casket glowing softly, deep crypt chamber beneath a sunken ancient temple, mood of a centuries-old oath finally fulfilled and wisdom rewarded. Epic high-fantasy digital painting in the style of classic Dungeons & Dragons rulebook cover art, dramatic cinematic lighting, painterly detail, rich textures, atmospheric depth and grand sense of scale, no text, no UI elements, no watermark, 16:9 widescreen cinematic composition.

### Réussite — voie du combat
`(static/images/lantre_du_golem/epilogue_combat.png)`

> The fading wisps of a defeated spectral archivist scattering like parchment dust among engraved memorial stelae in a deep crypt beneath a sunken ancient temple, a battered lone hooded adventurer in worn leather armor opening a small stone casket glowing softly on a bare altar, heavy silence, cold pale light, mood of a hard-won pyrrhic victory over the last memory of a vanished order. Epic high-fantasy digital painting in the style of classic Dungeons & Dragons rulebook cover art, dramatic cinematic lighting, painterly detail, rich textures, atmospheric depth and grand sense of scale, no text, no UI elements, no watermark, 16:9 widescreen cinematic composition.

### Mort
`(static/images/lantre_du_golem/mort.png)`

> A lone hooded adventurer in worn leather armor fallen among rubble on the flooded stone floor of a sunken ancient temple, short sword sinking in the shallow water beside them, a towering stone golem with glowing cracks of light across its rocky body looming motionless above in the gloom, dust drifting through a single shaft of pale light, somber and final game-over mood. Epic high-fantasy digital painting in the style of classic Dungeons & Dragons rulebook cover art, dramatic cinematic lighting, painterly detail, rich textures, atmospheric depth and grand sense of scale, no text, no UI elements, no watermark, 16:9 widescreen cinematic composition.

---

## Scénario : `lembuscade_du_pont`

**Descripteurs récurrents** : décor — `a worn rope bridge stretching across a deep misty mountain ravine, a white roaring torrent far below` (le torrent est la réponse de l'énigme : il doit être bien visible dès l'intro — l'indice est dans le décor) ; gardien — `an ancient ogre guardian, a colossal weathered grey-skinned figure in moss-grown stone-like armor, solemn and dignified bearing, carrying a massive worn stone club`.

### Intro épique HD
`(static/images/lembuscade_du_pont/intro.png)`

> Epic key art, dramatic wide landscape: a worn rope bridge stretching across a deep misty mountain ravine, a white roaring torrent visible far below between the cliffs, a tiny lone hooded traveler in worn leather armor standing at the near edge of the bridge, and at the far end, half-veiled in mist, the barely discernible colossal silhouette of an ancient ogre guardian standing watch, overcast dramatic sky, sense of a perilous crossing and an ancient trial ahead. Epic high-fantasy digital painting in the style of classic Dungeons & Dragons rulebook cover art, dramatic cinematic lighting, painterly detail, rich textures, atmospheric depth and grand sense of scale, no text, no UI elements, no watermark, 16:9 widescreen cinematic composition.

### Réussite — voie de la sagesse
`(static/images/lembuscade_du_pont/epilogue_sagesse.png)`

> An ancient ogre guardian, a colossal weathered grey-skinned figure in moss-grown stone-like armor, bowing his head with solemn respect and stepping aside at the far end of a worn rope bridge, a lone hooded adventurer in worn leather armor walking past him with quiet dignity, mist parting over the deep ravine, a ray of soft light breaking through the overcast sky onto the road beyond, mood of earned respect and wisdom rewarded. Epic high-fantasy digital painting in the style of classic Dungeons & Dragons rulebook cover art, dramatic cinematic lighting, painterly detail, rich textures, atmospheric depth and grand sense of scale, no text, no UI elements, no watermark, 16:9 widescreen cinematic composition.

### Réussite — voie du combat
`(static/images/lembuscade_du_pont/epilogue_combat.png)`

> An ancient ogre guardian, a colossal weathered grey-skinned figure in moss-grown stone-like armor, collapsed unmoving at the exit of a worn rope bridge, his massive worn stone club fallen beside him, a battered lone hooded adventurer in worn leather armor limping onward along the mountain road toward a distant capital city skyline, warm sunset light over the misty ravine, mood of a hard-won pyrrhic victory. Epic high-fantasy digital painting in the style of classic Dungeons & Dragons rulebook cover art, dramatic cinematic lighting, painterly detail, rich textures, atmospheric depth and grand sense of scale, no text, no UI elements, no watermark, 16:9 widescreen cinematic composition.

### Mort
`(static/images/lembuscade_du_pont/mort.png)`

> A lone hooded adventurer in worn leather armor collapsed on the weathered wooden planks of a rope bridge, short sword fallen through a gap toward the ravine, mist swirling up from the deep gorge and the white roaring torrent far below, frayed ropes swaying in the wind, overcast fading light, somber and final game-over mood. Epic high-fantasy digital painting in the style of classic Dungeons & Dragons rulebook cover art, dramatic cinematic lighting, painterly detail, rich textures, atmospheric depth and grand sense of scale, no text, no UI elements, no watermark, 16:9 widescreen cinematic composition.

---

## Scénario : `la_ruse_du_gobelin`

**Descripteurs récurrents** : gobelin — `a small wiry goblin thief with mottled grey-green skin, ragged leather straps and bone trinkets, clutching a stolen ornate golden relic` ; forêt — `a dense dark forest with thick undergrowth, dappled light filtering through the canopy`.

### Intro épique HD
`(static/images/la_ruse_du_gobelin/intro.png)`

> Epic key art: a village elder in simple robes solemnly entrusting a quest to a lone hooded adventurer in worn leather armor at the edge of a dense dark forest, worried villagers gathered around an empty stone shrine in the background, warm soft morning light on the village side contrasting with the deep looming shadows of the forest, sense of an urgent pursuit about to begin. Epic high-fantasy digital painting in the style of classic Dungeons & Dragons rulebook cover art, dramatic cinematic lighting, painterly detail, rich textures, atmospheric depth and grand sense of scale, no text, no UI elements, no watermark, 16:9 widescreen cinematic composition.

### Réussite
`(static/images/la_ruse_du_gobelin/epilogue.png)`

> An ornate golden relic restored to its place on a small stone shrine at the heart of a village, villagers celebrating joyfully around it, a lone hooded adventurer in worn leather armor standing back with quiet satisfaction, warm sunset light, triumphant and heartwarming mood. Epic high-fantasy digital painting in the style of classic Dungeons & Dragons rulebook cover art, dramatic cinematic lighting, painterly detail, rich textures, atmospheric depth and grand sense of scale, no text, no UI elements, no watermark, 16:9 widescreen cinematic composition.

### Mort
`(static/images/la_ruse_du_gobelin/mort.png)`

> A lone hooded adventurer in worn leather armor collapsed in a forest clearing at dusk, short sword fallen into the undergrowth, in the background the small silhouette of a wiry goblin thief slipping away between the dark trees clutching a stolen ornate golden relic, last dappled light fading through the canopy, somber and final game-over mood. Epic high-fantasy digital painting in the style of classic Dungeons & Dragons rulebook cover art, dramatic cinematic lighting, painterly detail, rich textures, atmospheric depth and grand sense of scale, no text, no UI elements, no watermark, 16:9 widescreen cinematic composition.
