"""Render cards with complete photographs in the image area."""

import argparse
from pathlib import Path

from PIL import Image, ImageOps

from render_previews import NAVY, ROOT, draw_header, draw_panel, load_stat_icons, read_json


PHOTO_BOX = (32, 363, 992, 853)
PHOTO_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}


def place_photo(canvas, photo):
    left, top, right, bottom = PHOTO_BOX
    size = (right - left, bottom - top)
    oriented = ImageOps.exif_transpose(photo).convert("RGBA")
    fitted = ImageOps.contain(oriented, size, method=Image.Resampling.LANCZOS)
    panel = Image.new("RGBA", size, NAVY)
    panel.alpha_composite(
        fitted, ((size[0] - fitted.width) // 2, (size[1] - fitted.height) // 2)
    )
    canvas.alpha_composite(panel, (left, top))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--photos-dir", type=Path, required=True,
        help="Pasta com uma foto por carta, como 01.jpg ou 02.webp.",
    )
    parser.add_argument("--output-dir", type=Path, default=ROOT / "previews" / "fotos-inteiras")
    parser.add_argument(
        "cards", nargs="*", type=int,
        help="Números das cartas. Omitir para gerar todas as cartas do baralho.",
    )
    args = parser.parse_args()
    if not args.photos_dir.is_dir():
        parser.error(f"Pasta de fotos não encontrada: {args.photos_dir}")

    cards = {int(path.stem): path for path in (ROOT / "cards").glob("[0-9][0-9].json")}
    photos = {}
    for path in sorted(args.photos_dir.iterdir()):
        if path.is_file() and path.suffix.lower() in PHOTO_EXTENSIONS:
            photos.setdefault(path.stem, []).append(path)

    selection = list(dict.fromkeys(args.cards)) if args.cards else sorted(cards)
    errors = []
    jobs = []
    for number in selection:
        if number not in cards:
            errors.append(f"Carta {number} não encontrada.")
            continue
        card_path = cards[number]
        matches = photos.get(card_path.stem, [])
        output = args.output_dir / f"{card_path.stem}.png"
        if not matches:
            errors.append(f"Carta {card_path.stem} sem foto.")
        elif len(matches) > 1:
            errors.append(f"Carta {card_path.stem} com mais de uma foto: "
                          + ", ".join(p.name for p in matches))
        else:
            jobs.append((card_path, matches[0], output))
    if errors:
        parser.error("\n".join(errors))

    input_paths = {photo.resolve() for _, photo, _ in jobs}
    for _, _, output in jobs:
        if output.resolve() in input_paths:
            parser.error(f"A saída sobrescreveria uma foto de entrada: {output}")

    attributes = read_json(ROOT / "attributes.json")
    args.output_dir.mkdir(parents=True, exist_ok=True)
    with Image.open(ROOT / "images" / "templates" / "initial.png") as template:
        icons = load_stat_icons(template)
        for card_path, photo_path, output in jobs:
            canvas = template.convert("RGBA")
            with Image.open(photo_path) as photo:
                place_photo(canvas, photo)
            card = read_json(card_path)
            draw_header(canvas, card)
            draw_panel(canvas, card, attributes, icons)
            canvas.convert("RGB").save(output)
            print(output)


if __name__ == "__main__":
    main()
