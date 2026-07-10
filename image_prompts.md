# Prompts d'illustration — nanobanana (Gemini image generation)

Un prompt par scène, prêt à copier-coller. Format visé : **16:9 paysage** (ex. 640×360, 960×540 ou 1280×720 — même ratio, juste substituer le fichier dans `static/images/<scenario>/<scene_id>.png` une fois généré).

**Style commun à toutes les images** (déjà inclus dans chaque prompt ci-dessous, à garder identique pour la cohérence visuelle de l'ensemble) :

> Pixel art, 16-bit era retro RPG game art style, atmospheric and moody lighting, rich earthy color palette, highly detailed environment, no text, no UI elements, no watermark, 16:9 widescreen cinematic composition.

Si nanobanana propose un paramètre de ratio d'image séparé du prompt texte, fixe-le à **16:9** en plus du prompt (la mention dans le texte aide mais ne garantit pas le cadrage).

Chemin de destination indiqué entre parenthèses pour chaque scène (remplace directement le placeholder généré par `generate_placeholders.py`).

---

## Scénario : `les_cavernes_oubliees`

**Descripteurs récurrents** (à reprendre mot pour mot dans chaque prompt de ce scénario pour garantir la cohérence visuelle du joueur, des ennemis et de l'environnement d'une image à l'autre) :

- **Joueur** : `a lone hooded adventurer in worn leather armor, carrying a lit torch in one hand and a short sword in the other`
- **Gobelin** : `a small wiry goblin scout with mottled grey-green skin, ragged leather straps and bone trinkets, wielding a notched dagger`
- **Troll** : `a massive hulking cave troll with thick grey stone-like hide veined with faint glowing blue cracks, wielding a huge crude wooden club`
- **Environnement grotte** : `rough-hewn wet limestone cave walls, jagged rock formations, patches of faint bioluminescent fungus, damp earthy atmosphere`

### intro
`(static/images/les_cavernes_oubliees/intro.png)`

> A lone hooded adventurer in worn leather armor, carrying a lit torch in one hand and a short sword in the other, standing at the mouth of an ancient cave entrance carved into a mountainside, an old weathered map tucked at the belt, dusk light, sense of legend and mystery ahead. Pixel art, 16-bit era retro RPG game art style, atmospheric and moody lighting, rich earthy color palette, highly detailed environment, no text, no UI elements, no watermark, 16:9 widescreen cinematic composition.

### eboulement
`(static/images/les_cavernes_oubliees/eboulement.png)`

> A cave entrance corridor with rough-hewn wet limestone cave walls, jagged rock formations, patches of faint bioluminescent fungus, damp earthy atmosphere, partially blocked by a fresh rockslide, large unstable boulders and rubble, dust hanging in flickering torchlight, tense and precarious atmosphere. Pixel art, 16-bit era retro RPG game art style, atmospheric and moody lighting, rich earthy color palette, highly detailed environment, no text, no UI elements, no watermark, 16:9 widescreen cinematic composition.

### gobelin
`(static/images/les_cavernes_oubliees/gobelin.png)`

> The same freshly-cleared rockslide passage as moments before, rough-hewn wet limestone cave walls, jagged rock formations, patches of faint bioluminescent fungus, loose rubble and dust still settling on the ground, a small wiry goblin scout with mottled grey-green skin, ragged leather straps and bone trinkets, wielding a notched dagger, bursting out of the newly opened gap in the rockslide, startled and aggressive, sudden ambush moment right at the cleared passage, dynamic action pose. Pixel art, 16-bit era retro RPG game art style, atmospheric and moody lighting, rich earthy color palette, highly detailed environment, no text, no UI elements, no watermark, 16:9 widescreen cinematic composition.

### chemin_parallele
`(static/images/les_cavernes_oubliees/chemin_parallele.png)`

> A narrow natural crack in a rough-hewn wet limestone cave wall serving as a hidden bypass passage, jagged rock formations, patches of faint bioluminescent fungus, tight rocky crevice barely wide enough to squeeze through, dim torchlight filtering in, sense of a slower and riskier detour. Pixel art, 16-bit era retro RPG game art style, atmospheric and moody lighting, rich earthy color palette, highly detailed environment, no text, no UI elements, no watermark, 16:9 widescreen cinematic composition.

### gobelin_embuscade
`(static/images/les_cavernes_oubliees/gobelin_embuscade.png)`

> A small wiry goblin scout with mottled grey-green skin, ragged leather straps and bone trinkets, wielding a notched dagger, whirling around startled and aggressive, inside a small cramped cave chamber with rough-hewn wet limestone cave walls, jagged rock formations, patches of faint bioluminescent fungus, lit by a single torch, the adventurer having just emerged from a narrow side passage, sudden surprise-encounter moment. Pixel art, 16-bit era retro RPG game art style, atmospheric and moody lighting, rich earthy color palette, highly detailed environment, no text, no UI elements, no watermark, 16:9 widescreen cinematic composition.

### repos
`(static/images/les_cavernes_oubliees/repos.png)`

> A quiet stone alcove deep within a cave, rough-hewn wet limestone cave walls, jagged rock formations, patches of faint bioluminescent fungus, a lone hooded adventurer in worn leather armor resting seated against the rock wall, short sword laid beside them, a small torch flickering nearby, calm and peaceful respite moment. Pixel art, 16-bit era retro RPG game art style, atmospheric and moody lighting, rich earthy color palette, highly detailed environment, no text, no UI elements, no watermark, 16:9 widescreen cinematic composition.

### corridor_piege
`(static/images/les_cavernes_oubliees/corridor_piege.png)`

> A long dark stone corridor deep underground, rough-hewn wet limestone cave walls, jagged rock formations, faintly raised suspicious floor tiles etched with worn warning glyphs, a scattering of old bones and broken weapons near the tiles hinting at past victims of an ancient lethal trap mechanism, ominous and foreboding mood, dim torchlight from a distance casting long shadows. Pixel art, 16-bit era retro RPG game art style, atmospheric and moody lighting, rich earthy color palette, highly detailed environment, no text, no UI elements, no watermark, 16:9 widescreen cinematic composition.

### coffre
`(static/images/les_cavernes_oubliees/coffre.png)`

> An ancient wooden chest bound in iron, sealed by a faintly glowing magical rune, sitting in a dim underground stone chamber with rough-hewn wet limestone cave walls, jagged rock formations, patches of faint bioluminescent fungus, the lid slightly ajar revealing the hilt and blade of an ornate rune-etched weapon pulsing with soft blue arcane light from within, mysterious and alluring glow. Pixel art, 16-bit era retro RPG game art style, atmospheric and moody lighting, rich earthy color palette, highly detailed environment, no text, no UI elements, no watermark, 16:9 widescreen cinematic composition.

### troll
`(static/images/les_cavernes_oubliees/troll.png)`

> A massive hulking cave troll with thick grey stone-like hide veined with faint glowing blue cracks, wielding a huge crude wooden club, standing menacingly in a large cavern with rough-hewn wet limestone cave walls, jagged rock formations, patches of faint bioluminescent fungus, dramatic boss-reveal lighting from above, imposing and threatening presence. Pixel art, 16-bit era retro RPG game art style, atmospheric and moody lighting, rich earthy color palette, highly detailed environment, no text, no UI elements, no watermark, 16:9 widescreen cinematic composition.

### troll_embuscade
`(static/images/les_cavernes_oubliees/troll_embuscade.png)`

> The same massive hulking cave troll with thick grey stone-like hide veined with faint glowing blue cracks, wielding a huge crude wooden club, roaring furiously and abruptly awakened amid a burst of magical rune-light and flying dust and debris, rough-hewn wet limestone cave walls, jagged rock formations in the background, chaotic and violent action moment. Pixel art, 16-bit era retro RPG game art style, atmospheric and moody lighting, rich earthy color palette, highly detailed environment, no text, no UI elements, no watermark, 16:9 widescreen cinematic composition.

### epilogue
`(static/images/les_cavernes_oubliees/epilogue.png)`

> A lone hooded adventurer in worn leather armor standing triumphantly beside a glittering hoard of ancient treasure and the rune-etched magic weapon now in hand, deep in a cave chamber with rough-hewn wet limestone cave walls, jagged rock formations, patches of faint bioluminescent fungus, warm torchlight, calm and victorious aftermath mood. Pixel art, 16-bit era retro RPG game art style, atmospheric and moody lighting, rich earthy color palette, highly detailed environment, no text, no UI elements, no watermark, 16:9 widescreen cinematic composition.

---

## Scénario : `lantre_du_golem`

### intro
`(static/images/lantre_du_golem/intro.png)`

> An adventurer descending a long flight of worn wet stone steps into a sunken ancient temple, damp moss-covered walls, dim torchlight, sense of forgotten history and mystery. Pixel art, 16-bit era retro RPG game art style, atmospheric and moody lighting, rich earthy color palette, highly detailed environment, no text, no UI elements, no watermark, 16:9 widescreen cinematic composition.

### couloir_effondre
`(static/images/lantre_du_golem/couloir_effondre.png)`

> A partially collapsed stone corridor inside an ancient temple, rubble and cracked pillars blocking the path, dust hanging in dim light, precarious atmosphere. Pixel art, 16-bit era retro RPG game art style, atmospheric and moody lighting, rich earthy color palette, highly detailed environment, no text, no UI elements, no watermark, 16:9 widescreen cinematic composition.

### porte
`(static/images/lantre_du_golem/porte.png)`

> A massive ancient stone door covered in intricate carved mystical symbols, a subtle hidden mechanism visible on its surface, dim temple chamber lighting, mysterious and imposing. Pixel art, 16-bit era retro RPG game art style, atmospheric and moody lighting, rich earthy color palette, highly detailed environment, no text, no UI elements, no watermark, 16:9 widescreen cinematic composition.

### golem
`(static/images/lantre_du_golem/golem.png)`

> A towering stone golem guardian awakening amid ancient temple ruins, glowing cracks of light across its rocky body, imposing dramatic boss-reveal lighting. Pixel art, 16-bit era retro RPG game art style, atmospheric and moody lighting, rich earthy color palette, highly detailed environment, no text, no UI elements, no watermark, 16:9 widescreen cinematic composition.

### golem_embuscade
`(static/images/lantre_du_golem/golem_embuscade.png)`

> The same stone golem charging forward suddenly through a shattered stone doorway, debris and dust flying, chaotic and violent action moment, dramatic motion blur feel. Pixel art, 16-bit era retro RPG game art style, atmospheric and moody lighting, rich earthy color palette, highly detailed environment, no text, no UI elements, no watermark, 16:9 widescreen cinematic composition.

### epilogue
`(static/images/lantre_du_golem/epilogue.png)`

> The remains of a shattered stone golem scattered across an ancient temple's central chamber, a mysterious artifact resting on a pedestal of light, dust settling, calm victorious mood. Pixel art, 16-bit era retro RPG game art style, atmospheric and moody lighting, rich earthy color palette, highly detailed environment, no text, no UI elements, no watermark, 16:9 widescreen cinematic composition.

---

## Scénario : `lembuscade_du_pont`

### intro
`(static/images/lembuscade_du_pont/intro.png)`

> A worn rope bridge stretching across a deep misty mountain ravine, a lone traveler standing at its edge, dramatic wide landscape view, overcast atmospheric light. Pixel art, 16-bit era retro RPG game art style, atmospheric and moody lighting, rich earthy color palette, highly detailed environment, no text, no UI elements, no watermark, 16:9 widescreen cinematic composition.

### corde_fragile
`(static/images/lembuscade_du_pont/corde_fragile.png)`

> A close view of a rope bridge's frayed ropes and missing wooden planks midway across a deep ravine, vertiginous drop visible below, tense precarious mood. Pixel art, 16-bit era retro RPG game art style, atmospheric and moody lighting, rich earthy color palette, highly detailed environment, no text, no UI elements, no watermark, 16:9 widescreen cinematic composition.

### embuscade
`(static/images/lembuscade_du_pont/embuscade.png)`

> A bandit leaping out from behind rocks near a rope bridge, short curved blade drawn, ambush moment mid-crossing, dynamic action pose, misty ravine background. Pixel art, 16-bit era retro RPG game art style, atmospheric and moody lighting, rich earthy color palette, highly detailed environment, no text, no UI elements, no watermark, 16:9 widescreen cinematic composition.

### epilogue
`(static/images/lembuscade_du_pont/epilogue.png)`

> A now-clear rope bridge across a mountain ravine, a traveler continuing onward along the road toward a distant capital city skyline, warm sunset light. Pixel art, 16-bit era retro RPG game art style, atmospheric and moody lighting, rich earthy color palette, highly detailed environment, no text, no UI elements, no watermark, 16:9 widescreen cinematic composition.

---

## Scénario : `la_ruse_du_gobelin`

### intro
`(static/images/la_ruse_du_gobelin/intro.png)`

> A village elder handing an urgent quest to an adventurer at the edge of a dense forest, worried villagers gathered in the background, soft morning light. Pixel art, 16-bit era retro RPG game art style, atmospheric and moody lighting, rich earthy color palette, highly detailed environment, no text, no UI elements, no watermark, 16:9 widescreen cinematic composition.

### piste_forestiere
`(static/images/la_ruse_du_gobelin/piste_forestiere.png)`

> An adventurer crouched low, following faint tracks through dense forest undergrowth, dappled sunlight filtering through the canopy, focused tracking moment. Pixel art, 16-bit era retro RPG game art style, atmospheric and moody lighting, rich earthy color palette, highly detailed environment, no text, no UI elements, no watermark, 16:9 widescreen cinematic composition.

### confrontation
`(static/images/la_ruse_du_gobelin/confrontation.png)`

> A goblin thief cornered in a forest clearing, dagger drawn defensively, tense standoff with an unseen adversary, dappled forest light. Pixel art, 16-bit era retro RPG game art style, atmospheric and moody lighting, rich earthy color palette, highly detailed environment, no text, no UI elements, no watermark, 16:9 widescreen cinematic composition.

### confrontation_surprise
`(static/images/la_ruse_du_gobelin/confrontation_surprise.png)`

> A goblin thief leaping out from dense forest bushes to strike first in a surprise ambush, dynamic action pose, dappled forest light, sudden tension. Pixel art, 16-bit era retro RPG game art style, atmospheric and moody lighting, rich earthy color palette, highly detailed environment, no text, no UI elements, no watermark, 16:9 widescreen cinematic composition.

### epilogue
`(static/images/la_ruse_du_gobelin/epilogue.png)`

> Villagers celebrating joyfully as a stolen heirloom is returned at the edge of their village, warm sunset light, triumphant and heartwarming mood. Pixel art, 16-bit era retro RPG game art style, atmospheric and moody lighting, rich earthy color palette, highly detailed environment, no text, no UI elements, no watermark, 16:9 widescreen cinematic composition.

---

## Images de mort — partagées entre scénarios

Ces images s'affichent au moment du coup final (victoire ou défaite), avant que le joueur clique "Continuer". Elles ne sont pas liées à un scénario spécifique : un ennemi du bestiaire peut apparaître dans plusieurs scénarios, une seule image de mort par ennemi suffit. Chemin de destination : `static/images/enemies/<key>_mort.png` pour les ennemis, `static/images/hero_mort.png` pour le héros.

**Style commun** (identique au reste du projet) :
> Pixel art, 16-bit era retro RPG game art style, atmospheric and moody lighting, rich earthy color palette, highly detailed environment, no text, no UI elements, no watermark, 16:9 widescreen cinematic composition.

---

### Troll des cavernes — vaincu
`(static/images/enemies/troll_des_cavernes_mort.png)`

> A massive hulking cave troll with thick grey stone-like hide veined with faint glowing blue cracks, collapsed heavily on the floor of a dark cave, its huge crude wooden club fallen and broken beside it, patches of faint bioluminescent fungus glowing softly in the background, rough-hewn wet limestone cave walls, dust settling slowly in the dim torchlight, defeated aftermath mood. Pixel art, 16-bit era retro RPG game art style, atmospheric and moody lighting, rich earthy color palette, highly detailed environment, no text, no UI elements, no watermark, 16:9 widescreen cinematic composition.

### Gobelin éclaireur — vaincu
`(static/images/enemies/gobelin_eclaireur_mort.png)`

> A small wiry goblin scout with mottled grey-green skin, ragged leather straps and bone trinkets, lying still and defeated on the ground, notched dagger fallen beside it, dim and quiet atmosphere with neutral dark background suggesting either cave or forest undergrowth, subtle dramatic lighting from above, quiet aftermath mood. Pixel art, 16-bit era retro RPG game art style, atmospheric and moody lighting, rich earthy color palette, highly detailed environment, no text, no UI elements, no watermark, 16:9 widescreen cinematic composition.

### Golem de pierre — vaincu
`(static/images/enemies/golem_de_pierre_mort.png)`

> The shattered remains of a massive stone golem scattered across an ancient temple's stone floor, large rocky chunks and rubble spread wide, glowing cracks across the broken stones fading to darkness, dust and debris still settling in dim temple lighting, dramatic sense of a powerful guardian finally fallen, victorious aftermath mood. Pixel art, 16-bit era retro RPG game art style, atmospheric and moody lighting, rich earthy color palette, highly detailed environment, no text, no UI elements, no watermark, 16:9 widescreen cinematic composition.

### Bandit des trois chemins — vaincu
`(static/images/enemies/bandit_des_trois_chemins_mort.png)`

> A bandit in worn ragged clothes lying defeated on a dusty mountain road, short curved blade dropped beside him, a misty ravine and rope bridge visible in the background, overcast moody sky, quiet road atmosphere after a skirmish, subdued light, calm defeated aftermath. Pixel art, 16-bit era retro RPG game art style, atmospheric and moody lighting, rich earthy color palette, highly detailed environment, no text, no UI elements, no watermark, 16:9 widescreen cinematic composition.

### Héros — vaincu
`(static/images/hero_mort.png)`

> A lone hooded adventurer in worn leather armor collapsed on the ground, unconscious and defeated, their short sword fallen just out of reach, dramatic single light source from above casting long shadows, dark and somber atmosphere, sense of a hard-fought battle lost, game over mood. Pixel art, 16-bit era retro RPG game art style, atmospheric and moody lighting, rich earthy color palette, highly detailed environment, no text, no UI elements, no watermark, 16:9 widescreen cinematic composition.
