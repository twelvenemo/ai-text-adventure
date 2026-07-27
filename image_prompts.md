# Prompts d'illustration — Nano Banana (Gemini image generation)

Direction images (2026-07-27) : **une seule image par scénario** — la vignette épique
HD affichée sur la page de choix des scénarios (menu). En partie, tout est du texte :
plus d'image d'ouverture dans le journal, plus d'images de fin de combat, plus de
planches d'ambiance (les prompts correspondants ont été retirés le 2026-07-27 ; ils
restent dans l'historique git si la direction change).

**7 images au total** : une intro HD par scénario, servie par la convention
`static/images/<scenario_key>/intro.png` (`intro_image_path()` dans `scenario.py`).
Une vignette absente n'affiche simplement rien dans le menu
(`static_url_if_exists()`).

**Style photoréaliste cinématographique** (2026-07-16) : photogrammes d'un film de
dark fantasy en prises de vue réelles (créatures rendues comme des effets pratiques
crédibles). Les 4 vignettes déjà en place (cavernes, golem, pont, ruse) sont en
ancien style peinture épique : **toutes à régénérer**.

## Générateur et formats

- **Générateur : Nano Banana Pro** (Gemini 3 Pro Image) de préférence — sortie native
  2K/4K, ratio 16:9 réglable à part, et surtout **image de référence** : générer
  d'abord l'intro des Cavernes Oubliées, puis la passer en référence de style aux 6
  autres générations pour verrouiller la cohérence visuelle (même « film », même
  étalonnage).
- **Format** : générer en **16:9, 2K** (ex. 2048×1152), servir en 1920×1080.
- **Optimisation du poids** : un rendu photoréaliste se compresse mal en PNG —
  recompresser en **JPEG qualité ~85 ou WebP** si le PNG dépasse ~800 Ko. Attention :
  la convention `intro_image_path()` attend des `.png` — si on passe en
  `.jpg`/`.webp`, l'adapter dans `scenario.py`. Originaux pleine résolution à
  conserver dans `images_sources/` (hors dépôt).
- Si le ratio se règle hors du prompt, le fixer à **16:9** en plus de la mention dans
  le texte (la mention seule ne garantit pas le cadrage).

**Style commun** (déjà inclus dans chaque prompt, à garder identique partout — seule
exception : le Vaisseau Fantôme remplace `dark fantasy film` par
`dark science-fiction film`) :

> Photorealistic cinematic still from a live-action dark fantasy film, shot on a
> full-frame cinema camera with a 35mm lens, dramatic practical lighting, volumetric
> atmospheric haze, hyper-detailed weathered materials and fabrics, fantastical
> creatures rendered like grounded practical effects from a prestige fantasy
> production, subtle film grain, cinematic depth of field, no text, no UI elements,
> no watermark, 16:9 widescreen cinematic composition.

**Descripteur récurrent du joueur** (identique partout — seule exception : le
Vaisseau Fantôme le remplace par `a lone spacefarer in a worn pressure suit, a
cracked helmet lamp casting a pale beam`) :

> `a lone hooded adventurer in worn leather armor, carrying a lit torch in one hand and a short sword in the other`

---

## `les_cavernes_oubliees`
`(static/images/les_cavernes_oubliees/intro.png)` — **à générer en premier : image de référence de style pour les 6 autres.**

> Cinematic establishing shot, dramatic sense of scale: a lone hooded adventurer in worn leather armor, carrying a lit torch in one hand and a short sword in the other, standing small before a colossal gaping cave mouth carved into a mountainside, an old weathered map held open in the torchlight, a faint arcane blue glow emanating from deep within the darkness, dusk sky with the first stars, sense of legend and buried treasure ahead. Photorealistic cinematic still from a live-action dark fantasy film, shot on a full-frame cinema camera with a 35mm lens, dramatic practical lighting, volumetric atmospheric haze, hyper-detailed weathered materials and fabrics, fantastical creatures rendered like grounded practical effects from a prestige fantasy production, subtle film grain, cinematic depth of field, no text, no UI elements, no watermark, 16:9 widescreen cinematic composition.

## `lantre_du_golem`
`(static/images/lantre_du_golem/intro.png)`

> Cinematic establishing shot, dramatic sense of scale: a lone hooded adventurer in worn leather armor, carrying a lit torch in one hand and a short sword in the other, silhouetted at the top of a long flight of worn wet stone steps plunging down into a sunken ancient temple, colossal cracked pillars and moss-covered stone walls, shafts of pale light piercing the gloom from openings above, shallow standing water reflecting the torchlight far below, sense of forgotten history and a slumbering guardian. Photorealistic cinematic still from a live-action dark fantasy film, shot on a full-frame cinema camera with a 35mm lens, dramatic practical lighting, volumetric atmospheric haze, hyper-detailed weathered materials and fabrics, fantastical creatures rendered like grounded practical effects from a prestige fantasy production, subtle film grain, cinematic depth of field, no text, no UI elements, no watermark, 16:9 widescreen cinematic composition.

## `lembuscade_du_pont`
`(static/images/lembuscade_du_pont/intro.png)` — le torrent est la réponse de l'énigme : il doit être **bien visible** (l'indice est dans le décor).

> Cinematic establishing shot, dramatic wide landscape: a worn rope bridge stretching across a deep misty mountain ravine, a white roaring torrent visible far below between the cliffs, a tiny lone hooded traveler in worn leather armor standing at the near edge of the bridge, and at the far end, half-veiled in mist, the barely discernible colossal silhouette of an ancient ogre guardian standing watch, overcast dramatic sky, sense of a perilous crossing and an ancient trial ahead. Photorealistic cinematic still from a live-action dark fantasy film, shot on a full-frame cinema camera with a 35mm lens, dramatic practical lighting, volumetric atmospheric haze, hyper-detailed weathered materials and fabrics, fantastical creatures rendered like grounded practical effects from a prestige fantasy production, subtle film grain, cinematic depth of field, no text, no UI elements, no watermark, 16:9 widescreen cinematic composition.

## `les_brumes_de_morteroche`
`(static/images/les_brumes_de_morteroche/intro.png)` — les portes griffées de l'intérieur sont l'indice de l'énigme de la peur.

> Cinematic dark establishing shot: a lone hooded adventurer in worn leather armor, carrying a lit torch in one hand and a short sword in the other, standing at the open palisade gate of a dead abandoned mountain village drowned in thick pale fog at dusk, timber-and-stone houses with doors barricaded and claw-scratched from the inside, no light in any window, a black chapel silhouette looming on the far hill above the mist, crows absent and the air unnaturally still, gothic horror mood of dread and mystery. Photorealistic cinematic still from a live-action dark fantasy film, shot on a full-frame cinema camera with a 35mm lens, dramatic practical lighting, volumetric atmospheric haze, hyper-detailed weathered materials and fabrics, fantastical creatures rendered like grounded practical effects from a prestige fantasy production, subtle film grain, cinematic depth of field, no text, no UI elements, no watermark, 16:9 widescreen cinematic composition.

## `le_val_des_ecorches`
`(static/images/le_val_des_ecorches/intro.png)` — la terre rouge « qui boit encore » est l'indice de l'énigme du sang.

> Cinematic dark establishing shot: a lone hooded adventurer in worn leather armor, carrying a lit torch in one hand and a short sword in the other, standing at the rim of a fog-drowned battlefield valley strewn with rusted armor, shattered wagons and bones half-sunk in red mud, the earth stained a deep rust-red as if still drinking, banners of two long-dead armies rotting on broken spears, a fortified field-hospital ruin looming against the far cliff, grim war-horror mood of a debt unpaid. Photorealistic cinematic still from a live-action dark fantasy film, shot on a full-frame cinema camera with a 35mm lens, dramatic practical lighting, volumetric atmospheric haze, hyper-detailed weathered materials and fabrics, fantastical creatures rendered like grounded practical effects from a prestige fantasy production, subtle film grain, cinematic depth of field, no text, no UI elements, no watermark, 16:9 widescreen cinematic composition.

## `la_ruse_du_gobelin`
`(static/images/la_ruse_du_gobelin/intro.png)` — les empreintes sont l'indice de l'énigme de la trace : elles doivent être **bien lisibles**.

> Cinematic establishing shot: a village elder in simple robes solemnly entrusting a quest to a lone hooded adventurer in worn leather armor at the edge of a dense dark forest, worried villagers gathered around an empty stone shrine in the background, a clear trail of small three-clawed footprints pressed into the dark garden soil leading from the shrine toward the forest shadows, warm soft morning light on the village side contrasting with the deep looming darkness of the trees, sense of an urgent pursuit about to begin. Photorealistic cinematic still from a live-action dark fantasy film, shot on a full-frame cinema camera with a 35mm lens, dramatic practical lighting, volumetric atmospheric haze, hyper-detailed weathered materials and fabrics, fantastical creatures rendered like grounded practical effects from a prestige fantasy production, subtle film grain, cinematic depth of field, no text, no UI elements, no watermark, 16:9 widescreen cinematic composition.

## `le_vaisseau_fantome`
`(static/images/le_vaisseau_fantome/intro.png)` — le vide entre les étoiles est l'indice de l'énigme : le vaisseau doit paraître minuscule dedans. Style et joueur : variantes SF (voir plus haut).

> Cinematic establishing shot in deep space: a tiny scout shuttle docking against the flank of a colossal centuries-dead generation ship adrift at the edge of a star system, its kilometers-long hull scarred and lightless, not a single window lit, the immense silhouette barely outlined against a dense field of cold stars, the shuttle's docking lights the only warmth in frame, overwhelming sense of scale, silence and four centuries of drift. Photorealistic cinematic still from a live-action dark science-fiction film, shot on a full-frame cinema camera with a 35mm lens, dramatic practical lighting, volumetric atmospheric haze, hyper-detailed weathered materials and fabrics, fantastical creatures rendered like grounded practical effects from a prestige fantasy production, subtle film grain, cinematic depth of field, no text, no UI elements, no watermark, 16:9 widescreen cinematic composition.
