"""Render card fronts from the revised JSON and local artwork (Pillow)."""

import argparse
import json
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont


ROOT = Path(__file__).resolve().parents[1]
FONT_DIR = Path("/usr/share/fonts/truetype/paratype")
YEAR_FONT = Path("/usr/share/fonts/truetype/roboto/unhinted/RobotoCondensed-BoldItalic.ttf")
NAVY = "#061b26"
CREAM = "#fbefda"
PAPER = "#f1ddba"
RED = "#8e2118"
INK = "#182c34"
RULE = "#c4a87f"

# Header guides from 14-ajustes-template2.png, with right and bottom exclusive.
NAME_BOX = (52, 133, 580, 259)
YEAR_BOX = (53, 262, 292, 357)
VERSION_BOX = (303, 263, 573, 306)

STAT_ROWS = (
    "power", "top_speed", "zero_to_100", "fuel_economy",
    "trunk", "production_years", "weight_kg", "price_brl_2026",
)

TEMPLATE_ICON_BOXES = {
    "power": (103, 950, 152, 1021),
    "top_speed": (91, 1033, 163, 1098),
    "zero_to_100": (98, 1109, 158, 1177),
    "weight_kg": (101, 1266, 156, 1331),
}

# Maximum cutout size and ground line, calibrated against the wider scenes.
CUTOUT_FRAMING = {
    **dict.fromkeys(("03", "07", "08"), ((816, 400), 826)),
    **dict.fromkeys((
        "01", "04", "05", "06", "10", "11", "12", "13",
        "15", "16", "18", "23",
        "27", "28", "29", "30", "31", "32", "33", "34",
    ), ((678, 350), 812)),
    **dict.fromkeys(("21", "22", "35"), ((715, 370), 816)),
    "17": ((627, 316), 797),
    "19": ((653, 316), 796),
    "20": ((690, 318), 798),
    "24": ((640, 320), 797),
    "25": ((680, 334), 799),
    "26": ((674, 330), 799),
}
RIGHT_FACING_CUTOUTS = {"23", "31"}
PHOTO_ROTATIONS = {"17": -7, "19": -3, "20": -2, "24": -9, "25": -3, "26": -3}
GROUND_SHADOW_CARDS = {"17", "19", "20", "24", "25", "26"}


@lru_cache
def font(size, bold=True):
    return ImageFont.truetype(
        str(FONT_DIR / ("PTN77F.ttf" if bold else "PTN57F.ttf")), size
    )


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def number(value):
    return f"{value:,}".translate(str.maketrans(",.", ".,"))


def stat_text(value, unit):
    if value == "":  # carta em branco do template
        return "", ""
    if value is None or value == "N/D":
        return "N/D", ""
    if unit == "R$":
        return f"R$ {number(value)}", ""
    return number(value), unit


def fitted_font(draw, text, size, width):
    while draw.textlength(text, font(size)) > width:
        size -= 1
    return font(size)


def wrapped_lines(draw, text, face, width):
    lines = []
    line = ""
    for word in text.split():
        candidate = f"{line} {word}".strip()
        if line and draw.textlength(candidate, face) > width:
            lines.append(line)
            line = word
        else:
            line = candidate
    return [*lines, line]


def draw_box_text(canvas, text, face, box, color, *, stretch=False):
    ink_left, ink_top, ink_right, ink_bottom = face.getbbox(text)
    mask = Image.new("L", (ink_right - ink_left, ink_bottom - ink_top))
    ImageDraw.Draw(mask).text((-ink_left, -ink_top), text, fill=255, font=face)
    mask = mask.crop(mask.getbbox())
    left, top, right, bottom = box
    if stretch:
        mask = mask.resize((right - left, bottom - top), Image.Resampling.LANCZOS)
    else:
        mask.thumbnail((right - left, bottom - top), Image.Resampling.LANCZOS)
    x = (left + right - mask.width) // 2
    y = (top + bottom - mask.height) // 2
    canvas.paste(color, (x, y, x + mask.width, y + mask.height), mask)


def restore_sky_band(canvas, left, top, right, bottom):
    upper = canvas.crop((left, top, right, top + 1))
    lower = canvas.crop((left, bottom, right, bottom + 1))
    for y in range(top + 1, bottom):
        canvas.paste(Image.blend(upper, lower, (y - top) / (bottom - top)), (left, y))


def draw_header(canvas, card):
    restore_sky_band(canvas, 252, 119, 773, 129)
    restore_sky_band(canvas, 281, 320, 453, 360)
    draw = ImageDraw.Draw(canvas)
    draw.line((258, 108, 766, 108), fill=NAVY, width=2)
    draw.text((118, 76), f"#{card['number']}", CREAM, font(44), anchor="mm")
    draw.text((893, 57), "ANOS", CREAM, font(29), anchor="mm")
    draw.text((893, 119), card["decade"].split()[-1], CREAM, font(75), anchor="mm")

    draw_box_text(canvas, card["name"], font(256), NAME_BOX, NAVY, stretch=True)
    draw_box_text(
        canvas, str(card["year"]), ImageFont.truetype(str(YEAR_FONT), 256),
        YEAR_BOX, RED, stretch=True,
    )

    version = (card["version"] or "").strip()
    if version:
        left, top, right, bottom = VERSION_BOX
        draw.rounded_rectangle((left, top, right - 1, bottom - 1), 9, fill=NAVY)
        draw_box_text(
            canvas, version, font(256), (left + 12, top + 7, right - 12, bottom - 7), CREAM,
        )

    draw.polygon(
        [(313, 317), (318, 330), (332, 330), (321, 339), (325, 354),
         (313, 345), (301, 354), (305, 339), (294, 330), (308, 330)],
        fill=NAVY,
    )
    for y, end in ((318, 535), (334, 510), (350, 485)):
        draw.polygon([(350, y), (end, y), (end - 5, y + 5), (350, y + 5)], fill=RED)


def age_photo(art):
    alpha = art.getchannel("A")
    muted = ImageEnhance.Color(art.convert("RGB")).enhance(0.73)
    # Warm highlights, slightly raised blacks and softer contrast.
    tone_curve = [
        min(255, round(value * scale + lift))
        for scale, lift in ((0.97, 11), (0.94, 9), (0.88, 8))
        for value in range(256)
    ]
    toned = muted.point(tone_curve)
    toned.putalpha(alpha)
    return toned


def draw_tire_contacts(canvas, car, x, y, right_facing, *, chassis_shadow=False):
    alpha = car.getchannel("A").point(lambda value: 255 if value >= 145 else 0)
    contacts = Image.new("RGBA", canvas.size)
    draw = ImageDraw.Draw(contacts)
    centers = []
    for left, right, radius, opacity in (
        (0.10, 0.23, 16, 130),
        (0.37, 0.70, 22, 168),
        (0.78, 0.94, 16, 168),
    ):
        if right_facing:
            left, right = 1 - right, 1 - left
        start, end = round(car.width * left), round(car.width * right)
        band = alpha.crop((start, 0, end, car.height))
        bounds = band.getbbox()
        if bounds:
            bottom = bounds[3]
            tread = band.crop((0, max(0, bottom - 4), band.width, bottom)).getbbox()
            center = x + start + (tread[0] + tread[2]) // 2
            ground = y + bottom
            centers.append((center, ground))
            lift = 3 if chassis_shadow else 0
            draw.ellipse(
                (center - radius, ground - 4, center + radius, ground + 6 + lift),
                fill=(20, 16, 12, opacity),
            )
    if chassis_shadow and len(centers) == 3:
        (far_x, far_y), (front_x, front_y), (rear_x, rear_y) = centers
        body = Image.new("RGBA", canvas.size)
        ImageDraw.Draw(body).polygon(
            [(far_x - 48, far_y - 29), (rear_x - 58, rear_y - 37),
             (rear_x + 22, rear_y), (front_x + 30, front_y + 9),
             (far_x - 29, far_y + 12)],
            fill=(24, 17, 12, 177),
        )
        canvas.alpha_composite(body.filter(ImageFilter.GaussianBlur(12)))
    canvas.alpha_composite(contacts.filter(ImageFilter.GaussianBlur(4)))


def place_car(canvas, art, card_id, *, photo_cutout=False):
    size, ground_y = CUTOUT_FRAMING.get(card_id, ((910, 469), 841))
    if card_id in PHOTO_ROTATIONS:
        art = art.rotate(PHOTO_ROTATIONS[card_id], Image.Resampling.BICUBIC, expand=True)
    car = art.crop(art.getchannel("A").getbbox())
    car.thumbnail(size, Image.Resampling.LANCZOS, reducing_gap=2)
    car = age_photo(car)
    x = (canvas.width - car.width) // 2
    y = ground_y - car.height

    shadow = Image.new("RGBA", canvas.size)
    shadow_points = (
        (0.07, y + car.height * 0.80),
        (0.84, y + car.height * 0.65),
        (0.96, y + car.height * 0.76),
        (0.62, ground_y + 3),
        (0.15, ground_y - 10),
    )
    right_facing = card_id in RIGHT_FACING_CUTOUTS
    ImageDraw.Draw(shadow).polygon(
        [(x + car.width * (1 - dx if right_facing else dx), sy) for dx, sy in shadow_points],
        fill=(24, 17, 12, 168),
    )
    chassis_shadow = photo_cutout and card_id in GROUND_SHADOW_CARDS
    if not chassis_shadow:
        canvas.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(11)))
    if photo_cutout:
        draw_tire_contacts(canvas, car, x, y, right_facing, chassis_shadow=chassis_shadow)
    canvas.alpha_composite(car, (x, y))


def place_car_scene(canvas, art):
    scene = age_photo(art.resize((960, 490), Image.Resampling.LANCZOS))
    mask = Image.new("L", scene.size, 255)
    transition = ImageDraw.Draw(mask)
    for y in range(24):
        transition.line((0, y, scene.width - 1, y), fill=round(y * 255 / 24))
    canvas.paste(scene, (32, 363), mask)


def draw_stat_icon(draw, key, x, y):
    """Draw a 40-pixel pictogram centered on the supplied coordinates."""
    def line(points, width=3):
        draw.line([(x + dx, y + dy) for dx, dy in points], CREAM, width, joint="curve")

    def box(left, top, right, bottom):
        return x + left, y + top, x + right, y + bottom

    match key:
        case "fuel_economy":
            draw.rounded_rectangle(box(-14, -17, 5, 14), 3, outline=CREAM, width=3)
            draw.rectangle(box(-10, -12, 1, -5), fill=CREAM)
            line([(-18, 15), (9, 15)])
            line([(5, 0), (9, 0), (11, 3), (11, 10), (14, 12), (17, 9), (17, -3), (12, -9)])
            line([(12, -9), (11, -13)])
        case "trunk":
            line([(-18, 9), (-18, 1), (-11, -1), (-5, -8), (8, -8), (15, -2), (18, 0), (18, 9)])
            line([(-7, 9), (7, 9)])
            draw.ellipse(box(-15, 5, -7, 13), outline=CREAM, width=3)
            draw.ellipse(box(7, 5, 15, 13), outline=CREAM, width=3)
            line([(-11, -1), (-17, -11), (-7, -16)])
        case "production_years":
            draw.rounded_rectangle(box(-16, -12, 16, 15), 3, outline=CREAM, width=3)
            line([(-16, -4), (16, -4)])
            for dx in (-8, 8):
                line([(dx, -17), (dx, -8)])
            for dx in (-8, 0, 8):
                for dy in (2, 8):
                    draw.rectangle(box(dx - 1, dy, dx + 1, dy + 2), fill=CREAM)
        case "price_brl_2026":
            draw.rounded_rectangle(box(-18, -11, 18, 11), 3, outline=CREAM, width=3)
            draw.ellipse(box(-5, -5, 5, 5), outline=CREAM, width=2)
            line([(-13, 0), (-9, 0)])
            line([(9, 0), (13, 0)])
        case "points":
            line([(-5, -9), (5, -9), (5, -3), (2, 2), (-2, 2), (-5, -3), (-5, -9)])
            line([(-5, -7), (-10, -7), (-9, -2), (-4, 0)], width=2)
            line([(5, -7), (10, -7), (9, -2), (4, 0)], width=2)
            line([(0, 2), (0, 8)])
            line([(-6, 9), (6, 9)])


def load_stat_icons(template):
    icons = {}
    for key in STAT_ROWS:
        if key in TEMPLATE_ICON_BOXES:
            icon = template.crop(TEMPLATE_ICON_BOXES[key]).convert("L")
            icon = icon.point(lambda value: max(0, min(255, (value - 108) * 3)))
            icon = icon.crop(icon.getbbox())
            icon.thumbnail((28, 29), Image.Resampling.LANCZOS)
            glyph = Image.new("RGBA", icon.size, CREAM)
            glyph.putalpha(icon)
        else:
            glyph = Image.new("RGBA", (40, 40))
            draw_stat_icon(ImageDraw.Draw(glyph), key, 20, 20)
            glyph = glyph.resize((31, 31), Image.Resampling.LANCZOS)
        icons[key] = glyph
    return icons


def draw_specs(canvas, card):
    """Valores da faixa; os títulos e os ícones já vêm impressos no template."""
    draw = ImageDraw.Draw(canvas)
    specs = card["specs"]
    for x, value, width in (
        (185, specs["engine"], 153),
        (474, str(card["launch_year"]), 169),
        (792, specs["drivetrain"], 154),
    ):
        if draw.textlength(value, font(32)) <= width:
            draw.text((x, 913), value, INK, font(32), anchor="lm")
        else:
            for size in range(26, 16, -1):
                face = font(size)
                lines = wrapped_lines(draw, value, face, width)
                if len(lines) <= 2 and max(draw.textlength(line, face) for line in lines) <= width:
                    break
            for row, line in enumerate(lines):
                draw.text((x, 913 + (row - (len(lines) - 1) / 2) * 24), line, INK, face, anchor="lm")


def draw_stat(draw, y, label, value, unit):
    """Textos de uma linha da tabela de atributos, centrados em y."""
    draw.text((175, y), label, CREAM, font(31), anchor="lm")
    value_width = draw.textlength(value, font(37))
    unit_width = draw.textlength(unit, font(25))
    unit_gap = 9 if unit else 0
    x = 756 - (value_width + unit_gap + unit_width) / 2
    draw.text((x, y), value, RED, font(37), anchor="lm")
    if unit:
        draw.text((x + value_width + unit_gap, y + 3), unit, INK, font(25), anchor="lm")


def draw_panel(canvas, card, attributes, icons, draw_specs=draw_specs, draw_stat=draw_stat):
    draw = ImageDraw.Draw(canvas)
    draw.rounded_rectangle((32, 1350, 992, 1492), 59, fill=NAVY)
    draw.rectangle((32, 945, 992, 1410), fill=NAVY)
    draw_specs(canvas, card)

    draw.rounded_rectangle((57, 960, 502, 1020), 13, fill=RED, outline=RULE, width=2)
    draw.ellipse((76, 973, 108, 1005), outline=CREAM, width=2)
    draw_stat_icon(draw, "points", 92, 989)
    draw.text((122, 989), "PONTOS DE VITÓRIA", CREAM, font(29), anchor="lm")
    points, _ = stat_text(card["points"], "")
    draw.text((478, 989), points, CREAM, fitted_font(draw, points, 48, 105), anchor="rm")

    score = attributes["score"]
    draw.rounded_rectangle((522, 960, 967, 1020), 13, outline=RULE, width=2)
    draw.text((544, 989), score["label"].upper(), PAPER, font(26), anchor="lm")
    score_value, score_unit = stat_text(card["stats"]["score"], score["unit"])
    draw.text((945, 989), f"{score_value} {score_unit}".rstrip(), CREAM, font(37), anchor="rm")

    draw.rounded_rectangle((536, 1030, 967, 1382), 16, fill=PAPER)
    draw.rectangle((536, 1030, 557, 1382), fill=PAPER)
    for row, key in enumerate(STAT_ROWS):
        y = 1052 + row * 44
        if row:
            draw.line((59, y - 22, 555, y - 22), PAPER, 1)
            draw.line((556, y - 22, 953, y - 22), NAVY, 1)

        draw.ellipse((107, y - 20, 147, y + 20), fill=RED, outline=CREAM, width=1)
        glyph = icons[key]
        canvas.alpha_composite(glyph, (127 - glyph.width // 2, y - glyph.height // 2))
        attribute = attributes[key]
        draw_stat(draw, y, attribute["label"].upper(), *stat_text(card["stats"][key], attribute["unit"]))

    draw.rounded_rectangle((59, 1397, 213, 1436), 10, fill=RED)
    draw.text((136, 1416), "VOCÊ SABIA?", CREAM, font(25), anchor="mm")
    for size in range(27, 14, -1):
        face = font(size, bold=False)
        lines = wrapped_lines(draw, card["trivia"], face, 711)
        if len(lines) * (size + 2) <= 88:
            break
    for index, line in enumerate(lines):
        draw.text((233, 1395 + index * (size + 2)), line, CREAM, face, anchor="lt")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cards", nargs="+", type=int, help="Números das cartas, por exemplo 1 14")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "previews")
    args = parser.parse_args()
    attributes = read_json(ROOT / "attributes.json")

    with Image.open(ROOT / "images" / "templates" / "initial.png") as template:
        icons = load_stat_icons(template)
        args.output_dir.mkdir(parents=True, exist_ok=True)
        for card_number in args.cards:
            card_id = f"{card_number:02d}"
            card = read_json(ROOT / "cards" / f"{card_id}.json")
            canvas = template.convert("RGBA")
            art_dir = ROOT / "reference_images" / "edited"
            scene_name = "14-cena-frente-revisada.png" if card_id == "14" else f"{card_id}-cena.png"
            reframed_scene = art_dir / f"{card_id}-cena-reenquadrada.png"
            scene = reframed_scene if reframed_scene.is_file() else art_dir / scene_name
            if scene.is_file():
                with Image.open(scene) as art:
                    place_car_scene(canvas, art.convert("RGBA"))
            else:
                photo_names = ("foto-enquadramento", "foto-revisada", "foto")
                photo = next(
                    (path for suffix in photo_names
                     if (path := art_dir / f"{card_id}-{suffix}.png").is_file()),
                    None,
                )
                cutout = photo or art_dir / f"{card_id}.png"
                with Image.open(cutout) as art:
                    place_car(canvas, art.convert("RGBA"), card_id, photo_cutout=photo is not None)
            draw_header(canvas, card)
            draw_panel(canvas, card, attributes, icons)
            output = args.output_dir / f"{card_id}.png"
            canvas.convert("RGB").save(output)
            print(output)


if __name__ == "__main__":
    main()
