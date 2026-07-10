"""
Genere une image de substitution (placeholder) pour chaque scene de chaque scenario qui
n'a pas encore d'illustration, en attendant les illustrations definitives (voir
image_prompts.md pour les prompts nanobanana correspondants).

Par defaut, un fichier deja present est laisse tel quel — donc jamais ecrase, qu'il
s'agisse d'un ancien placeholder ou d'une vraie illustration deja mise en place. Utiliser
--force pour regenerer explicitement (et donc ecraser) des fichiers precis ; sans nom de
scene, --force refuse de s'executer pour eviter d'ecraser tout le dossier par erreur.
"""

import argparse
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from scenario import SCENARIOS

WIDTH, HEIGHT = 640, 360
BG_COLOR = (23, 19, 16)
BORDER_COLOR = (107, 86, 54)
TITLE_COLOR = (232, 220, 192)
SUBTITLE_COLOR = (168, 152, 120)

OUTPUT_DIR = Path(__file__).parent / "static" / "images"


def _load_font(size: int) -> ImageFont.ImageFont:
    for name in ("DejaVuSans-Bold.ttf", "DejaVuSans.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default()


def make_placeholder(scenario_key: str, scene_id: str, scene_type: str) -> Image.Image:
    img = Image.new("RGB", (WIDTH, HEIGHT), BG_COLOR)
    draw = ImageDraw.Draw(img)
    draw.rectangle([4, 4, WIDTH - 5, HEIGHT - 5], outline=BORDER_COLOR, width=4)

    font_title = _load_font(26)
    font_sub = _load_font(15)

    tag = "IMAGE A REMPLACER"
    draw.text((16, 14), tag, font=font_sub, fill=SUBTITLE_COLOR)

    title = scene_id.replace("_", " ").upper()
    tw = draw.textlength(title, font=font_title)
    draw.text(((WIDTH - tw) / 2, HEIGHT / 2 - 24), title, font=font_title, fill=TITLE_COLOR)

    subtitle = f"{scenario_key}  •  ({scene_type})"
    sw = draw.textlength(subtitle, font=font_sub)
    draw.text(((WIDTH - sw) / 2, HEIGHT / 2 + 14), subtitle, font=font_sub, fill=SUBTITLE_COLOR)

    return img


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--force",
        nargs="+",
        metavar="SCENE_ID",
        help=(
            "Ecrase explicitement le(s) placeholder(s) des scenes nommees, meme si le "
            "fichier existe deja. Aucun argument = aucune ecrasement (comportement par "
            "defaut, toujours sans danger)."
        ),
    )
    args = parser.parse_args()
    force_ids = set(args.force or [])

    created = 0
    skipped = 0
    for scenario_key, scenario in SCENARIOS.items():
        scenario_dir = OUTPUT_DIR / scenario_key
        scenario_dir.mkdir(parents=True, exist_ok=True)
        for scene_id, scene in scenario["scenes"].items():
            path = scenario_dir / f"{scene_id}.png"
            rel = path.relative_to(Path(__file__).parent)

            if path.exists() and scene_id not in force_ids:
                print(f"Ignore (existe deja) : {rel}")
                skipped += 1
                continue

            img = make_placeholder(scenario_key, scene_id, scene["type"])
            img.save(path)
            print(f"Cree : {rel}")
            created += 1

    print(f"\n{created} image(s) creee(s), {skipped} deja presente(s) et laissee(s) intacte(s).")


if __name__ == "__main__":
    main()
