# Prompts d'illustration — Nano Banana (Gemini image generation)

Direction images (2026-07-16) : **intro + fins + quelques planches d'ambiance** par
scénario.

1. **Intro HD** — l'image du choix du scénario (vignette du menu) et la première
   entrée du journal. C'est la vitrine du scénario : la seule image générée et servie
   en haute définition.
2. **Réussite** — affichée sur la scène d'épilogue, quand le scénario est terminé avec
   succès. (Les scénarios sur le modèle du pont ont deux épilogues chacun, sagesse /
   combat, donc deux images de réussite.)
3. **Mort** — affichée à la défaite (PV à 0), quelle que soit la scène. Une par
   scénario, ancrée dans son décor.
4. **Ambiance** (nouveau, 2026-07-16) — une ou deux scènes fortes par scénario, bien
   choisies pour poser l'atmosphère en cours de partie. Priorité aux scènes où
   **l'indice de l'énigme est dans le décor** (le torrent sous le pont, les portes
   griffées de Morteroche, la salle des blessés du val…) : l'image devient un indice
   de plus. Les fichiers suivent la convention `scene_image_path()`
   (`<scenario>/<scene_id>.png`) pour être branchables sans mapping.

**33 images au total** : 6 intros, 11 réussites, 6 morts, 10 ambiances. Plus besoin de
`generate_placeholders.py` : une image absente n'affiche simplement rien
(`static_url_if_exists()`).

**Changement de style (2026-07-16)** : fini la peinture numérique façon D&D — style
**photoréaliste cinématographique**, comme des photogrammes d'un film de dark fantasy
en prises de vue réelles (créatures rendues comme des effets pratiques crédibles).
Toutes les planches sont à régénérer, **y compris les 4 images du pont déjà
générées** (mélanger peinture épique et photoréalisme jurerait).

> ⚠️ L'affichage des images de réussite, de mort et d'ambiance reste à brancher dans
> `app.py` (voir TODO.md) — l'intro, elle, s'affiche déjà. Pour l'ambiance, le plus
> simple : afficher l'image de toute scène à son entrée quand le fichier existe
> (`static_url_if_exists()` tolère déjà l'absence).

## Générateur et formats

- **Générateur : Nano Banana Pro** (Gemini 3 Pro Image) de préférence — sortie native
  2K/4K, ratio 16:9 réglable à part, et surtout **image de référence** : générer
  d'abord l'intro des Cavernes Oubliées, puis la passer en référence de style aux 32
  autres générations pour verrouiller la cohérence visuelle (même « film », même
  étalonnage). Le Nano Banana standard convient aussi pour les images servies en petit
  (réussite / mort / ambiance).
- **Intro HD** : générer en **16:9, 2K** (ex. 2048×1152), servir en 1920×1080.
- **Réussite / mort / ambiance** : générer en 16:9 puis redimensionner **960×540**.
- **Optimisation du poids** : un rendu photoréaliste se compresse mal en PNG —
  recompresser en **JPEG qualité ~85 ou WebP** si le PNG dépasse ~800 Ko (intro) /
  ~400 Ko (autres). Attention : la convention `scene_image_path()` attend des `.png` —
  si on passe en `.jpg`/`.webp`, l'adapter lors du branchement dans `app.py`.
  Originaux pleine résolution à conserver dans `images_sources/` (hors dépôt).
- Si le ratio se règle hors du prompt, le fixer à **16:9** en plus de la mention dans
  le texte (la mention seule ne garantit pas le cadrage).

**Style commun** (déjà inclus dans chaque prompt, à garder identique partout) :

> Photorealistic cinematic still from a live-action dark fantasy film, shot on a
> full-frame cinema camera with a 35mm lens, dramatic practical lighting, volumetric
> atmospheric haze, hyper-detailed weathered materials and fabrics, fantastical
> creatures rendered like grounded practical effects from a prestige fantasy
> production, subtle film grain, cinematic depth of field, no text, no UI elements,
> no watermark, 16:9 widescreen cinematic composition.

**Descripteur récurrent du joueur** (identique dans tous les scénarios) :

> `a lone hooded adventurer in worn leather armor, carrying a lit torch in one hand and a short sword in the other`

---

## Scénario : `les_cavernes_oubliees`

**Descripteurs récurrents** : environnement grotte — `rough-hewn wet limestone cave walls, jagged rock formations, patches of faint bioluminescent fungus, damp earthy atmosphere` ; Doyenne — `an immense ancient blind cave guardian with pale rock-like skin faintly glowing like the cave fungus, sealed eyes, massive head tilted as if listening, solemn and dignified presence`.

### Intro HD
`(static/images/les_cavernes_oubliees/intro.png)`

> Cinematic establishing shot, dramatic sense of scale: a lone hooded adventurer in worn leather armor, carrying a lit torch in one hand and a short sword in the other, standing small before a colossal gaping cave mouth carved into a mountainside, an old weathered map held open in the torchlight, a faint arcane blue glow emanating from deep within the darkness, dusk sky with the first stars, sense of legend and buried treasure ahead. Photorealistic cinematic still from a live-action dark fantasy film, shot on a full-frame cinema camera with a 35mm lens, dramatic practical lighting, volumetric atmospheric haze, hyper-detailed weathered materials and fabrics, fantastical creatures rendered like grounded practical effects from a prestige fantasy production, subtle film grain, cinematic depth of field, no text, no UI elements, no watermark, 16:9 widescreen cinematic composition.

### Ambiance — le coffre scellé
`(static/images/les_cavernes_oubliees/coffre.png)`

> Cinematic close atmospheric shot: an ancient iron-bound chest at the end of a dark gallery, sealed by a faintly glowing arcane rune hovering above an ornate iron keyhole, a soft pulsing blue light leaking through the slightly open lid, rough-hewn wet limestone cave walls and patches of faint bioluminescent fungus around, torchlight flickering from off-frame, mood of temptation and hidden danger. Photorealistic cinematic still from a live-action dark fantasy film, shot on a full-frame cinema camera with a 35mm lens, dramatic practical lighting, volumetric atmospheric haze, hyper-detailed weathered materials and fabrics, fantastical creatures rendered like grounded practical effects from a prestige fantasy production, subtle film grain, cinematic depth of field, no text, no UI elements, no watermark, 16:9 widescreen cinematic composition.

### Ambiance — la salle du trésor
`(static/images/les_cavernes_oubliees/salle_du_tresor.png)`

> Cinematic wide shot: a vast cavern chamber deep inside a mountain, walls constellated with patches of faint bioluminescent fungus, at its center a bed of rock covered with heaps of ancient tarnished gold, broken chests and relics of another age, a tiny lone hooded adventurer in worn leather armor entering from a descending gallery, their every footstep almost visible in the still air, sense of immense age and of being listened to. Photorealistic cinematic still from a live-action dark fantasy film, shot on a full-frame cinema camera with a 35mm lens, dramatic practical lighting, volumetric atmospheric haze, hyper-detailed weathered materials and fabrics, fantastical creatures rendered like grounded practical effects from a prestige fantasy production, subtle film grain, cinematic depth of field, no text, no UI elements, no watermark, 16:9 widescreen cinematic composition.

### Réussite — voie de la sagesse
`(static/images/les_cavernes_oubliees/epilogue_sagesse.png)`

> An immense ancient blind cave guardian with pale rock-like skin faintly glowing like the cave fungus, sealed eyes, massive head tilted as if listening, solemnly stepping aside to reveal a vast glittering hoard of ancient tarnished gold and relics in a huge cavern chamber whose walls are constellated with patches of faint bioluminescent fungus, a lone hooded adventurer in worn leather armor walking past her with quiet dignity, ornate rune-etched sword at their side, mood of earned respect and wisdom rewarded. Photorealistic cinematic still from a live-action dark fantasy film, shot on a full-frame cinema camera with a 35mm lens, dramatic practical lighting, volumetric atmospheric haze, hyper-detailed weathered materials and fabrics, fantastical creatures rendered like grounded practical effects from a prestige fantasy production, subtle film grain, cinematic depth of field, no text, no UI elements, no watermark, 16:9 widescreen cinematic composition.

### Réussite — voie du combat
`(static/images/les_cavernes_oubliees/epilogue_combat.png)`

> An immense ancient blind cave guardian with pale rock-like skin collapsed unmoving beside a vast hoard of ancient tarnished gold and relics, the faint glow of her skin fading out, a battered lone hooded adventurer in worn leather armor standing over the treasure with an ornate rune-etched sword lowered, patches of bioluminescent fungus dimming across the cavern walls, heavy silence, mood of a hard-won pyrrhic victory. Photorealistic cinematic still from a live-action dark fantasy film, shot on a full-frame cinema camera with a 35mm lens, dramatic practical lighting, volumetric atmospheric haze, hyper-detailed weathered materials and fabrics, fantastical creatures rendered like grounded practical effects from a prestige fantasy production, subtle film grain, cinematic depth of field, no text, no UI elements, no watermark, 16:9 widescreen cinematic composition.

### Mort
`(static/images/les_cavernes_oubliees/mort.png)`

> A lone hooded adventurer in worn leather armor collapsed face-down on the floor of a dark cave, their torch guttering out beside them, short sword fallen just out of reach, rough-hewn wet limestone cave walls and jagged rock formations fading into deep darkness, only patches of faint bioluminescent fungus still glowing, somber and final game-over mood. Photorealistic cinematic still from a live-action dark fantasy film, shot on a full-frame cinema camera with a 35mm lens, dramatic practical lighting, volumetric atmospheric haze, hyper-detailed weathered materials and fabrics, fantastical creatures rendered like grounded practical effects from a prestige fantasy production, subtle film grain, cinematic depth of field, no text, no UI elements, no watermark, 16:9 widescreen cinematic composition.

---

## Scénario : `lantre_du_golem`

**Descripteurs récurrents** : temple — `a sunken ancient temple with damp moss-covered stone walls, cracked pillars, shallow standing water, shafts of pale light from above` ; golem — `a towering stone golem with glowing cracks of light across its rocky body` ; Archiviste — `a solemn spectral archivist, translucent ghost of an elderly scholar in flowing archivist robes, two pale ember-like eyes, surrounded by engraved memorial stelae with half-erased names`.

### Intro HD
`(static/images/lantre_du_golem/intro.png)`

> Cinematic establishing shot, dramatic sense of scale: a lone hooded adventurer in worn leather armor, carrying a lit torch in one hand and a short sword in the other, silhouetted at the top of a long flight of worn wet stone steps plunging down into a sunken ancient temple, colossal cracked pillars and moss-covered stone walls, shafts of pale light piercing the gloom from openings above, shallow standing water reflecting the torchlight far below, sense of forgotten history and a slumbering guardian. Photorealistic cinematic still from a live-action dark fantasy film, shot on a full-frame cinema camera with a 35mm lens, dramatic practical lighting, volumetric atmospheric haze, hyper-detailed weathered materials and fabrics, fantastical creatures rendered like grounded practical effects from a prestige fantasy production, subtle film grain, cinematic depth of field, no text, no UI elements, no watermark, 16:9 widescreen cinematic composition.

### Ambiance — la porte aux disques
`(static/images/lantre_du_golem/porte.png)`

> Cinematic atmospheric shot: a massive ancient stone door engraved with symbols half-erased by the ages, at its center a mechanism of concentric stone discs crusted with pale limescale, a gauntleted hand reaching toward it in flickering torchlight, fine dust drifting in the beam, the darkness of the temple pressing in around the frame, mood of patience rewarded or force regretted. Photorealistic cinematic still from a live-action dark fantasy film, shot on a full-frame cinema camera with a 35mm lens, dramatic practical lighting, volumetric atmospheric haze, hyper-detailed weathered materials and fabrics, fantastical creatures rendered like grounded practical effects from a prestige fantasy production, subtle film grain, cinematic depth of field, no text, no UI elements, no watermark, 16:9 widescreen cinematic composition.

### Ambiance — la crypte aux noms
`(static/images/lantre_du_golem/sanctuaire.png)`

> Cinematic slow reveal shot: a deep crypt beneath a sunken temple, its walls covered floor to ceiling with columns of engraved names, most of them half-erased as if polished away by an invisible patient hand, a small bare stone altar at the center bearing a closed stone casket, a lone hooded adventurer in worn leather armor holding up a torch whose light barely reaches the ceiling, mood of centuries pressing down. Photorealistic cinematic still from a live-action dark fantasy film, shot on a full-frame cinema camera with a 35mm lens, dramatic practical lighting, volumetric atmospheric haze, hyper-detailed weathered materials and fabrics, fantastical creatures rendered like grounded practical effects from a prestige fantasy production, subtle film grain, cinematic depth of field, no text, no UI elements, no watermark, 16:9 widescreen cinematic composition.

### Réussite — voie de la sagesse
`(static/images/lantre_du_golem/epilogue_sagesse.png)`

> A solemn spectral archivist, translucent ghost of an elderly scholar in flowing archivist robes with two pale ember-like eyes, bowing ceremoniously and gently dissolving into motes of pale light among engraved memorial stelae with half-erased names, a lone hooded adventurer in worn leather armor holding an open small stone casket glowing softly, deep crypt chamber beneath a sunken ancient temple, mood of a centuries-old oath finally fulfilled and wisdom rewarded. Photorealistic cinematic still from a live-action dark fantasy film, shot on a full-frame cinema camera with a 35mm lens, dramatic practical lighting, volumetric atmospheric haze, hyper-detailed weathered materials and fabrics, fantastical creatures rendered like grounded practical effects from a prestige fantasy production, subtle film grain, cinematic depth of field, no text, no UI elements, no watermark, 16:9 widescreen cinematic composition.

### Réussite — voie du combat
`(static/images/lantre_du_golem/epilogue_combat.png)`

> The fading wisps of a defeated spectral archivist scattering like parchment dust among engraved memorial stelae in a deep crypt beneath a sunken ancient temple, a battered lone hooded adventurer in worn leather armor opening a small stone casket glowing softly on a bare altar, heavy silence, cold pale light, mood of a hard-won pyrrhic victory over the last memory of a vanished order. Photorealistic cinematic still from a live-action dark fantasy film, shot on a full-frame cinema camera with a 35mm lens, dramatic practical lighting, volumetric atmospheric haze, hyper-detailed weathered materials and fabrics, fantastical creatures rendered like grounded practical effects from a prestige fantasy production, subtle film grain, cinematic depth of field, no text, no UI elements, no watermark, 16:9 widescreen cinematic composition.

### Mort
`(static/images/lantre_du_golem/mort.png)`

> A lone hooded adventurer in worn leather armor fallen among rubble on the flooded stone floor of a sunken ancient temple, short sword sinking in the shallow water beside them, a towering stone golem with glowing cracks of light across its rocky body looming motionless above in the gloom, dust drifting through a single shaft of pale light, somber and final game-over mood. Photorealistic cinematic still from a live-action dark fantasy film, shot on a full-frame cinema camera with a 35mm lens, dramatic practical lighting, volumetric atmospheric haze, hyper-detailed weathered materials and fabrics, fantastical creatures rendered like grounded practical effects from a prestige fantasy production, subtle film grain, cinematic depth of field, no text, no UI elements, no watermark, 16:9 widescreen cinematic composition.

---

## Scénario : `lembuscade_du_pont`

**Descripteurs récurrents** : décor — `a worn rope bridge stretching across a deep misty mountain ravine, a white roaring torrent far below` (le torrent est la réponse de l'énigme : il doit être bien visible dès l'intro — l'indice est dans le décor) ; gardien — `an ancient ogre guardian, a colossal weathered grey-skinned figure in moss-grown stone-like armor, solemn and dignified bearing, carrying a massive worn stone club`.

### Intro HD
`(static/images/lembuscade_du_pont/intro.png)`

> Cinematic establishing shot, dramatic wide landscape: a worn rope bridge stretching across a deep misty mountain ravine, a white roaring torrent visible far below between the cliffs, a tiny lone hooded traveler in worn leather armor standing at the near edge of the bridge, and at the far end, half-veiled in mist, the barely discernible colossal silhouette of an ancient ogre guardian standing watch, overcast dramatic sky, sense of a perilous crossing and an ancient trial ahead. Photorealistic cinematic still from a live-action dark fantasy film, shot on a full-frame cinema camera with a 35mm lens, dramatic practical lighting, volumetric atmospheric haze, hyper-detailed weathered materials and fabrics, fantastical creatures rendered like grounded practical effects from a prestige fantasy production, subtle film grain, cinematic depth of field, no text, no UI elements, no watermark, 16:9 widescreen cinematic composition.

### Ambiance — la traversée
`(static/images/lembuscade_du_pont/corde_fragile.png)`

> Cinematic vertiginous shot looking down along worn rope-bridge planks: missing boards opening onto the dizzying drop of the ravine, frayed ropes straining in the wind, the white roaring torrent churning between the rocks far below, the weathered boots of a hooded traveler carefully testing the next plank at the edge of frame, spray and mist rising from the gorge, mood of held breath. Photorealistic cinematic still from a live-action dark fantasy film, shot on a full-frame cinema camera with a 35mm lens, dramatic practical lighting, volumetric atmospheric haze, hyper-detailed weathered materials and fabrics, fantastical creatures rendered like grounded practical effects from a prestige fantasy production, subtle film grain, cinematic depth of field, no text, no UI elements, no watermark, 16:9 widescreen cinematic composition.

### Réussite — voie de la sagesse
`(static/images/lembuscade_du_pont/epilogue_sagesse.png)`

> An ancient ogre guardian, a colossal weathered grey-skinned figure in moss-grown stone-like armor, bowing his head with solemn respect and stepping aside at the far end of a worn rope bridge, a lone hooded adventurer in worn leather armor walking past him with quiet dignity, mist parting over the deep ravine, a ray of soft light breaking through the overcast sky onto the road beyond, mood of earned respect and wisdom rewarded. Photorealistic cinematic still from a live-action dark fantasy film, shot on a full-frame cinema camera with a 35mm lens, dramatic practical lighting, volumetric atmospheric haze, hyper-detailed weathered materials and fabrics, fantastical creatures rendered like grounded practical effects from a prestige fantasy production, subtle film grain, cinematic depth of field, no text, no UI elements, no watermark, 16:9 widescreen cinematic composition.

### Réussite — voie du combat
`(static/images/lembuscade_du_pont/epilogue_combat.png)`

> An ancient ogre guardian, a colossal weathered grey-skinned figure in moss-grown stone-like armor, collapsed unmoving at the exit of a worn rope bridge, his massive worn stone club fallen beside him, a battered lone hooded adventurer in worn leather armor limping onward along the mountain road toward a distant capital city skyline, warm sunset light over the misty ravine, mood of a hard-won pyrrhic victory. Photorealistic cinematic still from a live-action dark fantasy film, shot on a full-frame cinema camera with a 35mm lens, dramatic practical lighting, volumetric atmospheric haze, hyper-detailed weathered materials and fabrics, fantastical creatures rendered like grounded practical effects from a prestige fantasy production, subtle film grain, cinematic depth of field, no text, no UI elements, no watermark, 16:9 widescreen cinematic composition.

### Mort
`(static/images/lembuscade_du_pont/mort.png)`

> A lone hooded adventurer in worn leather armor collapsed on the weathered wooden planks of a rope bridge, short sword fallen through a gap toward the ravine, mist swirling up from the deep gorge and the white roaring torrent far below, frayed ropes swaying in the wind, overcast fading light, somber and final game-over mood. Photorealistic cinematic still from a live-action dark fantasy film, shot on a full-frame cinema camera with a 35mm lens, dramatic practical lighting, volumetric atmospheric haze, hyper-detailed weathered materials and fabrics, fantastical creatures rendered like grounded practical effects from a prestige fantasy production, subtle film grain, cinematic depth of field, no text, no UI elements, no watermark, 16:9 widescreen cinematic composition.

---

## Scénario : `les_brumes_de_morteroche`

**Descripteurs récurrents** : village — `a dead abandoned mountain village drowned in thick pale fog, timber-and-stone houses with doors barricaded and claw-scratched from the inside, no light in any window` ; Dame — `a tall spectral lady of mourning entirely draped in a long black funeral veil that conceals no visible face, surrounded by candle flames, solemn and dignified sorrowful presence` ; ambiance — horreur gothique (nuit, brume, cierges).

### Intro HD
`(static/images/les_brumes_de_morteroche/intro.png)`

> Cinematic dark establishing shot: a lone hooded adventurer in worn leather armor, carrying a lit torch in one hand and a short sword in the other, standing at the open palisade gate of a dead abandoned mountain village drowned in thick pale fog at dusk, timber-and-stone houses with doors barricaded and claw-scratched from the inside, no light in any window, a black chapel silhouette looming on the far hill above the mist, crows absent and the air unnaturally still, gothic horror mood of dread and mystery. Photorealistic cinematic still from a live-action dark fantasy film, shot on a full-frame cinema camera with a 35mm lens, dramatic practical lighting, volumetric atmospheric haze, hyper-detailed weathered materials and fabrics, fantastical creatures rendered like grounded practical effects from a prestige fantasy production, subtle film grain, cinematic depth of field, no text, no UI elements, no watermark, 16:9 widescreen cinematic composition.

### Ambiance — la grand-rue
`(static/images/les_brumes_de_morteroche/grand_rue.png)`

> Cinematic tense tracking shot down the main street of a dead mountain village swallowed by thick pale fog, overturned carts and collapsed cobblestones, every house door barricaded with planks from the inside and covered in long desperate claw marks on the inner side visible through broken windows, a plate-laden dinner table abandoned mid-meal glimpsed through one window, torchlight barely piercing the fog, gothic horror mood of something that was already inside. Photorealistic cinematic still from a live-action dark fantasy film, shot on a full-frame cinema camera with a 35mm lens, dramatic practical lighting, volumetric atmospheric haze, hyper-detailed weathered materials and fabrics, fantastical creatures rendered like grounded practical effects from a prestige fantasy production, subtle film grain, cinematic depth of field, no text, no UI elements, no watermark, 16:9 widescreen cinematic composition.

### Ambiance — la nef
`(static/images/les_brumes_de_morteroche/nef.png)`

> Cinematic wide interior shot of a dark chapel nave lit by the remains of a stained-glass window: the villagers of a dead mountain town huddled together at the foot of the altar, hands joined, without a single wound, their faces frozen in an expression of terror that death did not erase, overturned pews, a stone holy-water font in the foreground, behind the altar a stairway descending toward a faint candle glow, gothic horror mood of dread and pity. Photorealistic cinematic still from a live-action dark fantasy film, shot on a full-frame cinema camera with a 35mm lens, dramatic practical lighting, volumetric atmospheric haze, hyper-detailed weathered materials and fabrics, fantastical creatures rendered like grounded practical effects from a prestige fantasy production, subtle film grain, cinematic depth of field, no text, no UI elements, no watermark, 16:9 widescreen cinematic composition.

### Réussite — voie de la sagesse
`(static/images/les_brumes_de_morteroche/epilogue_sagesse.png)`

> A tall spectral lady of mourning draped in a long black funeral veil solemnly stepping aside beside a great dark bronze bell in a candlelit stone crypt, bowing with dignity to a lone hooded adventurer in worn leather armor, the candle flames standing tall and warm again, above through the crypt stairs the first clear moonlight breaking as the fog lifts off the village, mood of fear faced and peace restored to the dead. Photorealistic cinematic still from a live-action dark fantasy film, shot on a full-frame cinema camera with a 35mm lens, dramatic practical lighting, volumetric atmospheric haze, hyper-detailed weathered materials and fabrics, fantastical creatures rendered like grounded practical effects from a prestige fantasy production, subtle film grain, cinematic depth of field, no text, no UI elements, no watermark, 16:9 widescreen cinematic composition.

### Réussite — voie du combat
`(static/images/les_brumes_de_morteroche/epilogue_combat.png)`

> A long black funeral veil lying empty on the stone floor of a candlelit crypt like a fallen bird, a battered lone hooded adventurer in worn leather armor ringing a great dark bronze bell alone among the candles, wisps of pale mist dissolving upward, mood of a hard-won pyrrhic victory and heavy silence — the dead at rest but no one left to watch over them. Photorealistic cinematic still from a live-action dark fantasy film, shot on a full-frame cinema camera with a 35mm lens, dramatic practical lighting, volumetric atmospheric haze, hyper-detailed weathered materials and fabrics, fantastical creatures rendered like grounded practical effects from a prestige fantasy production, subtle film grain, cinematic depth of field, no text, no UI elements, no watermark, 16:9 widescreen cinematic composition.

### Mort
`(static/images/les_brumes_de_morteroche/mort.png)`

> A lone hooded adventurer in worn leather armor collapsed among fresh open graves in a fog-drowned village cemetery at night, dropped torch guttering out in the wet grass, short sword out of reach, the black silhouette of a chapel looming above the mist and pale shapes gathering at the edge of the torchlight, gothic horror somber and final game-over mood. Photorealistic cinematic still from a live-action dark fantasy film, shot on a full-frame cinema camera with a 35mm lens, dramatic practical lighting, volumetric atmospheric haze, hyper-detailed weathered materials and fabrics, fantastical creatures rendered like grounded practical effects from a prestige fantasy production, subtle film grain, cinematic depth of field, no text, no UI elements, no watermark, 16:9 widescreen cinematic composition.

---

## Scénario : `le_val_des_ecorches`

**Descripteurs récurrents** : décor — `a fog-drowned battlefield valley strewn with rusted armor, shattered wagons and bones half-sunk in red mud, the earth stained a deep rust-red` ; Panseuse — `a tall gaunt battlefield surgeon woman in a long apron stiffened dark with dried blood, a bone needle in her fingers, weary dignified bearing` ; ambiance — horreur de guerre teintée de gore.

### Intro HD
`(static/images/le_val_des_ecorches/intro.png)`

> Cinematic dark establishing shot: a lone hooded adventurer in worn leather armor, carrying a lit torch in one hand and a short sword in the other, standing at the rim of a fog-drowned battlefield valley strewn with rusted armor, shattered wagons and bones half-sunk in red mud, the earth stained a deep rust-red as if still drinking, banners of two long-dead armies rotting on broken spears, a fortified field-hospital ruin looming against the far cliff, grim war-horror mood of a debt unpaid. Photorealistic cinematic still from a live-action dark fantasy film, shot on a full-frame cinema camera with a 35mm lens, dramatic practical lighting, volumetric atmospheric haze, hyper-detailed weathered materials and fabrics, fantastical creatures rendered like grounded practical effects from a prestige fantasy production, subtle film grain, cinematic depth of field, no text, no UI elements, no watermark, 16:9 widescreen cinematic composition.

### Ambiance — le champ d'ossements
`(static/images/le_val_des_ecorches/champ_dossements.png)`

> Cinematic low ground-level shot across a fog-drowned battlefield: rusted breastplates and broken wheels half-swallowed by red mud, bones and rotted uniforms of two different armies tangled together, a treacherous dark opening in the earth where the ground has collapsed into a charnel pocket, the boots of a hooded traveler picking a careful path between the debris, grim war-horror mood of ground that remembers. Photorealistic cinematic still from a live-action dark fantasy film, shot on a full-frame cinema camera with a 35mm lens, dramatic practical lighting, volumetric atmospheric haze, hyper-detailed weathered materials and fabrics, fantastical creatures rendered like grounded practical effects from a prestige fantasy production, subtle film grain, cinematic depth of field, no text, no UI elements, no watermark, 16:9 widescreen cinematic composition.

### Ambiance — la salle des blessés
`(static/images/le_val_des_ecorches/salle_des_blesses.png)`

> Cinematic slow interior shot of a preserved field-hospital ward: long rows of army cots each bearing a dead soldier meticulously sewn back together with dark thread, every wound closed and every uniform mended with infinite care, the beaten-earth floor black and greasy with old blood that never dried, a single oil lamp burning at the bedside of the last cot, through the far windows the pale shape of a great unlit funeral pyre in the courtyard, grim tender war-horror mood. Photorealistic cinematic still from a live-action dark fantasy film, shot on a full-frame cinema camera with a 35mm lens, dramatic practical lighting, volumetric atmospheric haze, hyper-detailed weathered materials and fabrics, fantastical creatures rendered like grounded practical effects from a prestige fantasy production, subtle film grain, cinematic depth of field, no text, no UI elements, no watermark, 16:9 widescreen cinematic composition.

### Réussite — voie de la sagesse
`(static/images/le_val_des_ecorches/epilogue_sagesse.png)`

> A great funeral pyre blazing at night in the courtyard of a ruined field hospital, rows of carefully mended soldiers of two armies laid upon it in uniform, a tall gaunt battlefield surgeon woman in a blood-stiffened apron standing upright and serene amid the flames watching over her dead, a lone hooded adventurer in worn leather armor standing vigil below with head bowed, embers rising into a clearing sky over the valley, mood of a debt finally paid and rest earned. Photorealistic cinematic still from a live-action dark fantasy film, shot on a full-frame cinema camera with a 35mm lens, dramatic practical lighting, volumetric atmospheric haze, hyper-detailed weathered materials and fabrics, fantastical creatures rendered like grounded practical effects from a prestige fantasy production, subtle film grain, cinematic depth of field, no text, no UI elements, no watermark, 16:9 widescreen cinematic composition.

### Réussite — voie du combat
`(static/images/le_val_des_ecorches/epilogue_combat.png)`

> A great funeral pyre burning alone at night over a fog-drowned battlefield valley, thick smoke rolling across rows of empty field-hospital cots, a battered lone hooded adventurer in worn leather armor lighting it with a torch, a bone needle and a folded blood-stiffened apron laid on the last cot in the foreground, mood of a hard-won pyrrhic victory and mourning. Photorealistic cinematic still from a live-action dark fantasy film, shot on a full-frame cinema camera with a 35mm lens, dramatic practical lighting, volumetric atmospheric haze, hyper-detailed weathered materials and fabrics, fantastical creatures rendered like grounded practical effects from a prestige fantasy production, subtle film grain, cinematic depth of field, no text, no UI elements, no watermark, 16:9 widescreen cinematic composition.

### Mort
`(static/images/le_val_des_ecorches/mort.png)`

> A lone hooded adventurer in worn leather armor sinking lifeless into the red mud of a fog-drowned battlefield among rusted armor and bones, dropped torch hissing out, dark stitched-together silhouettes shambling closer through the mist from all sides, the earth drinking again, grim war-horror somber and final game-over mood. Photorealistic cinematic still from a live-action dark fantasy film, shot on a full-frame cinema camera with a 35mm lens, dramatic practical lighting, volumetric atmospheric haze, hyper-detailed weathered materials and fabrics, fantastical creatures rendered like grounded practical effects from a prestige fantasy production, subtle film grain, cinematic depth of field, no text, no UI elements, no watermark, 16:9 widescreen cinematic composition.

---

## Scénario : `la_ruse_du_gobelin`

**Descripteurs récurrents** : gobelin — `a small wiry goblin thief with mottled grey-green skin, ragged leather straps and bone trinkets, clutching a stolen ornate golden relic` ; forêt — `a dense dark forest with thick undergrowth, dappled light filtering through the canopy`.

### Intro HD
`(static/images/la_ruse_du_gobelin/intro.png)`

> Cinematic establishing shot: a village elder in simple robes solemnly entrusting a quest to a lone hooded adventurer in worn leather armor at the edge of a dense dark forest, worried villagers gathered around an empty stone shrine in the background, warm soft morning light on the village side contrasting with the deep looming shadows of the forest, sense of an urgent pursuit about to begin. Photorealistic cinematic still from a live-action dark fantasy film, shot on a full-frame cinema camera with a 35mm lens, dramatic practical lighting, volumetric atmospheric haze, hyper-detailed weathered materials and fabrics, fantastical creatures rendered like grounded practical effects from a prestige fantasy production, subtle film grain, cinematic depth of field, no text, no UI elements, no watermark, 16:9 widescreen cinematic composition.

### Ambiance — la piste forestière
`(static/images/la_ruse_du_gobelin/piste_forestiere.png)`

> Cinematic close tracking shot through dense dark forest undergrowth: small clawed footprints and a snapped twig trail winding between mossy roots, a torn scrap of ragged leather strap caught on a bramble, dappled light filtering through the canopy onto the forest floor, the gloved hand of a tracker brushing the leaves aside at the edge of frame, mood of a hunt through hostile territory. Photorealistic cinematic still from a live-action dark fantasy film, shot on a full-frame cinema camera with a 35mm lens, dramatic practical lighting, volumetric atmospheric haze, hyper-detailed weathered materials and fabrics, fantastical creatures rendered like grounded practical effects from a prestige fantasy production, subtle film grain, cinematic depth of field, no text, no UI elements, no watermark, 16:9 widescreen cinematic composition.

### Réussite
`(static/images/la_ruse_du_gobelin/epilogue.png)`

> An ornate golden relic restored to its place on a small stone shrine at the heart of a village, villagers celebrating joyfully around it, a lone hooded adventurer in worn leather armor standing back with quiet satisfaction, warm sunset light, triumphant and heartwarming mood. Photorealistic cinematic still from a live-action dark fantasy film, shot on a full-frame cinema camera with a 35mm lens, dramatic practical lighting, volumetric atmospheric haze, hyper-detailed weathered materials and fabrics, fantastical creatures rendered like grounded practical effects from a prestige fantasy production, subtle film grain, cinematic depth of field, no text, no UI elements, no watermark, 16:9 widescreen cinematic composition.

### Mort
`(static/images/la_ruse_du_gobelin/mort.png)`

> A lone hooded adventurer in worn leather armor collapsed in a forest clearing at dusk, short sword fallen into the undergrowth, in the background the small silhouette of a wiry goblin thief slipping away between the dark trees clutching a stolen ornate golden relic, last dappled light fading through the canopy, somber and final game-over mood. Photorealistic cinematic still from a live-action dark fantasy film, shot on a full-frame cinema camera with a 35mm lens, dramatic practical lighting, volumetric atmospheric haze, hyper-detailed weathered materials and fabrics, fantastical creatures rendered like grounded practical effects from a prestige fantasy production, subtle film grain, cinematic depth of field, no text, no UI elements, no watermark, 16:9 widescreen cinematic composition.
