"""Testa cabeçalhos e molduras novos para as cartas com foto (A, B e C)."""

import argparse
import io
import unicodedata
import zipfile
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont, ImageOps

from render_previews import (
    CREAM, NAVY, PAPER, RED, ROOT, RULE, STAT_ROWS, YEAR_FONT,
    draw_box_text, draw_panel, font, load_stat_icons, read_json,
)

GAME_NAME = "Lendas de Garagem"
SCALE = 3
INNER = (32, 30, 992, 1492)          # área útil dentro da borda creme
PHOTO = (54, 372, 970, 839)          # foto dentro da moldura, proporção 960 x 490
STRIP = (61, 857, 965, 944)          # faixa Motor / Lançamento / Tração do template
BADGE = [(819, 20), (977, 20), (977, 178), (898, 209), (819, 178)]
BADGE_LINE = [(825, 20), (825, 174), (898, 202), (971, 174), (971, 20)]
NAME = (54, 138, 800, 254)
YEAR = (54, 268, 268, 350)
OCHRE = "#c98a2b"
RUST = "#b9481f"
TITULO = ROOT / "assets" / "fonts" / "super_retro_m54.zip", "Super Retro Italic M54.ttf"
CORPO = 256                          # corpo em que os textos do cabeçalho são desenhados
APERTO = 0.62                        # quanto a letra pode estreitar antes de perder altura
LABEL_MAX = 330                      # largura máxima da etiqueta da versão C
BLANK_CARD = {
    "number": "", "name": "", "version": "", "points": "", "year": "",
    "launch_year": "", "decade": "ANOS", "trivia": "",
    "specs": {"engine": "", "drivetrain": ""},
    "stats": dict.fromkeys((*STAT_ROWS, "score"), ""),
}


def shapes(canvas, paint):
    """Desenha formas com bordas suavizadas; paint recebe (draw, s)."""
    layer = Image.new("RGBA", (canvas.width * SCALE, canvas.height * SCALE))
    paint(ImageDraw.Draw(layer), lambda *v: tuple(round(x * SCALE) for x in v))
    canvas.alpha_composite(layer.resize(canvas.size, Image.Resampling.LANCZOS))


@lru_cache
def paper(size, tone):
    noise = Image.effect_noise(size, 26).filter(ImageFilter.GaussianBlur(0.8))
    stain = Image.effect_noise((size[0] // 24, size[1] // 24), 14).resize(size, Image.Resampling.BICUBIC)
    grain = ImageChops.add(noise, stain, scale=2)
    base = Image.new("RGB", size, tone)
    shade = Image.merge("RGB", [grain.point(lambda v: 128 + (v - 128) // 5)] * 3)
    return ImageChops.add(base, shade, scale=1, offset=-128).convert("RGBA")


def rounded_mask(size, box, radius):
    mask = Image.new("L", (size[0] * 2, size[1] * 2))
    ImageDraw.Draw(mask).rounded_rectangle([v * 2 for v in box], radius * 2, fill=255)
    return mask.resize(size, Image.Resampling.LANCZOS)


def clear_scene(canvas, template, header_fill, below_fill):
    """Troca o cenário do template, mantendo título, número, selo e faixa."""
    clean = canvas.copy()
    clean.paste(header_fill, (0, 0))
    ImageDraw.Draw(clean).rectangle((32, 850, 992, 1492), fill=below_fill)
    keep = Image.new("L", canvas.size)
    draw = ImageDraw.Draw(keep)
    draw.rectangle((200, 0, 822, 120), fill=255)
    clean.paste(template, (0, 0), keep)
    # O fio do título é redesenhado mais acima, como nas cartas atuais.
    clean.paste(paper(canvas.size, title_tone(template)).crop((200, 118, 822, 127)), (200, 118))
    clean.paste(template, (0, 0), rounded_mask(canvas.size, STRIP, 22))

    def marks(draw, s):
        draw.rounded_rectangle(s(-60, -60, 208, 127), 18 * SCALE, fill=NAVY)
        draw.rounded_rectangle(s(-60, -60, 203, 122), 15 * SCALE, outline=CREAM, width=SCALE)
        draw.polygon([s(*p) for p in BADGE], fill=RED)
        draw.line([s(*p) for p in BADGE_LINE], fill=CREAM, width=2 * SCALE, joint="curve")
    shapes(clean, marks)
    canvas.paste(clean, (0, 0), rounded_mask(canvas.size, INNER, 48))


def title_tone(template):
    return template.convert("RGB").crop((230, 88, 790, 104)).resize((1, 1), Image.Resampling.BOX).getpixel((0, 0))


def put_photo(canvas, photo, box=PHOTO, radius=10):
    left, top, right, bottom = box
    art = ImageOps.fit(ImageOps.exif_transpose(photo).convert("RGB"),
                       (right - left, bottom - top), Image.Resampling.LANCZOS)
    canvas.paste(art, (left, top), rounded_mask(art.size, (0, 0, art.width - 1, art.height - 1), radius))


def cut_photo_window(canvas, box=PHOTO, radius=2):
    """Deixa a área da foto transparente, com o mesmo recorte de put_photo."""
    left, top, right, bottom = box
    window = rounded_mask(canvas.size, (left, top, right - 1, bottom - 1), radius)
    canvas.putalpha(ImageChops.subtract(canvas.getchannel("A"), window))


def name_text(canvas, text, box, color):
    """Ocupa a altura toda; a largura varia só entre 72% e 125% do desenho da fonte."""
    left, top, right, bottom = box
    l, t, r, b = font(256).getbbox(text)
    natural = (r - l) * (bottom - top) / (b - t)
    width = round(min(right - left, natural * 1.25))
    draw_box_text(canvas, text, font(256), (left, top, left + width, bottom), color, stretch=True)
    return left + width


def year_text(canvas, year, box, color):
    draw_box_text(canvas, str(year), ImageFont.truetype(str(YEAR_FONT), 256), box, color, stretch=True)


@lru_cache
def title_font():
    """Fonte do nome, do ano e da versão no desenho C, lida direto do pacote."""
    pacote, arquivo = TITULO
    with zipfile.ZipFile(pacote) as z:
        return ImageFont.truetype(io.BytesIO(z.read(arquivo)), CORPO)


def draw_line(face, text):
    """Texto numa máscara folgada: começa em x = CORPO, com a linha de base em 2 * CORPO."""
    mask = Image.new("L", (round(face.getlength(text)) + 2 * CORPO, 3 * CORPO))
    ImageDraw.Draw(mask).text((CORPO, 2 * CORPO), text, fill=255, font=face, anchor="ls")
    return mask


@lru_cache
def has_glyph(face, char):
    """Não vale desenho vazio, quadrado de 'faltando' nem letra acentuada sem o acento."""
    if char == " ":
        return True
    glyph = draw_line(face, char)
    base = unicodedata.normalize("NFD", char)[0]
    fakes = ["\uffff"] + ([base] if base != char else [])
    return bool(glyph.getbbox()) and all(glyph.tobytes() != draw_line(face, f).tobytes() for f in fakes)


def patched_glyph(face, char):
    """Completa um caractere que a fonte não tem. Devolve a máscara e o avanço."""
    base = unicodedata.normalize("NFD", char)[0]
    spare = font(CORPO)
    if char == "/":
        # Barra com a altura das maiúsculas e a espessura próxima à das hastes.
        _, top, _, _ = draw_line(face, "H").getbbox()
        left, _, right, _ = draw_line(face, "I").getbbox()
        height, thick = 2 * CORPO - top, round((right - left) * 0.55)
        lean = round(height * 0.5)
        mask = Image.new("L", (3 * CORPO, 3 * CORPO))
        ImageDraw.Draw(mask).polygon([(CORPO, 2 * CORPO), (CORPO + thick, 2 * CORPO),
                                      (CORPO + thick + lean, top), (CORPO + lean, top)], fill=255)
        return mask, thick + lean * 0.6
    if base == char or not has_glyph(face, base):
        return draw_line(spare, char), spare.getlength(char)
    # Letra da própria fonte com o acento da PT Sans, engrossado e centrado logo acima.
    mask = draw_line(face, base)
    left, top, right, _ = mask.crop((0, 0, mask.width, 2 * CORPO)).getbbox()
    whole, plain = draw_line(spare, char), draw_line(spare, base).getbbox()
    accent = whole.crop((0, 0, whole.width, plain[1] - 2))
    accent = ImageOps.expand(accent.crop(accent.getbbox()), 6).filter(ImageFilter.MaxFilter(9))
    accent = accent.crop(accent.getbbox())
    slant = round((2 * CORPO - top) * 0.06)
    mask.paste(255, (round((left + right - accent.width) / 2) + slant, top - accent.height - 8), accent)
    return mask, face.getlength(base)


def line_mask(face, text):
    """Máscara justa do texto e a posição da linha de base dentro dela."""
    if all(has_glyph(face, c) for c in text):
        mask = draw_line(face, text)
    else:
        mask, x = Image.new("L", (CORPO * (len(text) + 3) * 2, 3 * CORPO)), CORPO
        for char in text:
            glyph, advance = ((draw_line(face, char), face.getlength(char)) if has_glyph(face, char)
                              else patched_glyph(face, char))
            mask.paste(255, (round(x) - CORPO, 0), glyph)
            x += advance
    box = mask.getbbox()
    return mask.crop(box), 2 * CORPO - box[1]


def fit_mask(mask, width, height):
    """Ocupa a altura; estreita até APERTO e só então encolhe a letra."""
    natural = mask.width * height / mask.height
    if natural * APERTO > width:
        height = round(height * width / (natural * APERTO))
    return mask.resize((round(min(width, natural)), height), Image.Resampling.LANCZOS)


def title_text(canvas, text, box, color, face=None):
    """Nome e ano do desenho C: à esquerda, apoiados na base da caixa."""
    left, top, right, bottom = box
    mask = fit_mask(line_mask(face or title_font(), str(text))[0], right - left, bottom - top)
    canvas.paste(color, (left, bottom - mask.height), mask)


def version_mask(text, face=None):
    """Versão com as maiúsculas em 32 px: acento e barra não encolhem o texto."""
    face = face or title_font()
    mask, base = line_mask(face, text)
    cap = line_mask(face, "H")[0].height
    fitted = fit_mask(mask, LABEL_MAX - 36, round(mask.height * 32 / cap))
    scale = fitted.height / mask.height
    return fitted, round(base * scale), round(cap * scale)


def version_width(card, height):
    l, t, r, b = font(256).getbbox(card["version"] or "")
    return min(330, round((r - l) * height / 178) + 44)


def star(cx, cy, size):
    points = [(0, -20), (5, -6), (19, -6), (8, 3), (12, 18), (0, 9), (-12, 18), (-8, 3), (-19, -6), (-5, -6)]
    return [(cx + x * size / 20, cy + y * size / 20) for x, y in points]


def common_marks(canvas, card):
    draw = ImageDraw.Draw(canvas)
    draw.line((258, 108, 766, 108), fill=NAVY, width=2)
    draw.text((893, 57), "ANOS", CREAM, font(29), anchor="mm")
    if card is BLANK_CARD:
        return
    draw.text((118, 76), f"#{card['number']}", CREAM, font(44), anchor="mm")
    draw.text((893, 119), card["decade"].split()[-1], CREAM, font(75), anchor="mm")


def design_a(canvas, template, card, photo):
    """Papel: cabeçalho em papel antigo e foto em passe-partout."""
    clear_scene(canvas, template, paper(canvas.size, title_tone(template)), NAVY)
    common_marks(canvas, card)
    version = (card["version"] or "").strip()
    pill = (290, 268, 290 + version_width(card, 30), 312)
    l, t, r, b = PHOTO

    def paint(draw, s):
        for y, start, cut in ((322, 334, 0), (333, 334, 26), (344, 334, 52)):
            draw.polygon([s(start, y), s(970 - cut, y), s(965 - cut, y + 5), s(start, y + 5)], fill=RED)
        draw.polygon([s(*p) for p in star(308, 335, 17)], fill=NAVY)
        if version:
            draw.rounded_rectangle(s(*pill), 9 * SCALE, fill=NAVY)
        draw.rounded_rectangle(s(l - 13, t - 11, r + 13, b + 9), 18 * SCALE, fill=NAVY)
        draw.rounded_rectangle(s(l - 10, t - 8, r + 10, b + 6), 16 * SCALE, fill=CREAM)
        draw.rounded_rectangle(s(l - 3, t - 3, r + 3, b + 3), 12 * SCALE, fill=RED)
    shapes(canvas, paint)
    put_photo(canvas, photo)
    name_text(canvas, card["name"], NAME, NAVY)
    year_text(canvas, card["year"], YEAR, RED)
    if version:
        draw_box_text(canvas, version, font(256), (pill[0] + 12, 275, pill[2] - 12, 305), CREAM)


def design_b(canvas, template, card, photo):
    """Placa: cabeçalho azul-marinho contínuo com o painel e filete creme."""
    clear_scene(canvas, template, Image.new("RGBA", canvas.size, NAVY), NAVY)
    common_marks(canvas, card)
    version = (card["version"] or "").strip()
    pill = (306, 274, 306 + version_width(card, 30), 344)
    l, t, r, b = PHOTO

    def paint(draw, s):
        draw.polygon([s(66, 266), s(296, 266), s(280, 352), s(50, 352)], fill=RED, outline=RULE)
        if version:
            draw.rounded_rectangle(s(*pill), 10 * SCALE, outline=RULE, width=2 * SCALE)
        start = pill[2] + 22 if version else 320
        for y in (296, 308, 320):
            draw.polygon([s(start, y), s(970, y), s(967, y + 4), s(start, y + 4)], fill=RULE)
        draw.rounded_rectangle(s(l - 10, t - 9, r + 10, b + 9), 17 * SCALE, fill=PAPER)
        draw.rounded_rectangle(s(l - 4, t - 4, r + 4, b + 4), 13 * SCALE, fill=NAVY)
    shapes(canvas, paint)
    put_photo(canvas, photo)
    name_text(canvas, card["name"], NAME, CREAM)
    year_text(canvas, card["year"], (80, 276, 264, 342), CREAM)
    if version:
        draw_box_text(canvas, version, font(256), (pill[0] + 14, 291, pill[2] - 14, 327), CREAM)


def design_c(canvas, template, card, photo, face=None):
    """Listras: faixas de época atravessam a carta e viram a base da foto.

    A fonte do nome, do ano e da versão é a TITULO; face troca por outra, para testes.
    Com BLANK_CARD, desenha o template: sem textos e com a janela da foto transparente.
    """
    blank = card is BLANK_CARD
    clear_scene(canvas, template, paper(canvas.size, title_tone(template)), NAVY)
    common_marks(canvas, card)
    version = (card["version"] or "").strip()
    text, base, cap = version_mask(version, face) if version else (None, 0, 0)
    label = LABEL_MAX if blank or not text else text.width + 36
    l, t, r, b = PHOTO

    shapes(canvas, lambda d, s: d.rectangle(s(32, 352, 992, 852), fill=NAVY))
    shapes(canvas, lambda d, s: d.rounded_rectangle(s(l - 9, t - 8, r + 9, b + 8), 5 * SCALE, fill=CREAM))
    if blank:
        cut_photo_window(canvas)
    else:
        put_photo(canvas, photo, radius=2)

    def corners(draw, s):
        for i, color in enumerate((RED, RUST, OCHRE, NAVY)):
            y = 268 + i * 21
            draw.polygon([s(306 - i * 5, y), s(992, y), s(992, y + 21), s(301 - i * 5, y + 21)], fill=color)
        for x, dx in ((l - 12, 1), (r + 12, -1)):
            for y, dy in ((t - 11, 1), (b + 11, -1)):
                draw.polygon([s(x, y), s(x + dx * 46, y), s(x, y + dy * 46)], fill=RED)
                draw.line([s(x + dx * 40, y + dy * 1), s(x + dx * 1, y + dy * 40)], fill=RULE, width=2 * SCALE)
        if version or blank:
            draw.rounded_rectangle(s(968 - label, 280, 968, 338), 10 * SCALE, fill=CREAM, outline=NAVY, width=3 * SCALE)
    shapes(canvas, corners)
    if blank:
        return
    title_text(canvas, card["name"], NAME, NAVY, face)
    title_text(canvas, card["year"], (54, 268, 272, 346), RED, face)
    if version:
        canvas.paste(NAVY, (968 - label + 18, 309 + cap // 2 - base), text)


DESIGNS = {"A": design_a, "B": design_b, "C": design_c}


def draw_title(canvas, template, title):
    """Troca o nome do jogo, que vem impresso no template."""
    canvas.paste(paper(canvas.size, title_tone(template)).crop((212, 34, 815, 104)), (212, 34))
    size = 50
    while font(size).getlength(title) > 480:
        size -= 1
    half = font(size).getlength(title) / 2

    def paint(draw, s):
        for x in (512 - half - 34, 512 + half + 34):
            draw.polygon([s(*p) for p in star(x, 67, 14)], fill=RED)
    shapes(canvas, paint)
    ImageDraw.Draw(canvas).text((512, 66 + size * 0.35), title, NAVY, font(size), anchor="ms")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cards", nargs="*", type=int, help="Números das cartas. Omitir para gerar todas.")
    parser.add_argument("--design", nargs="+", choices=DESIGNS, default=["C"],
                        help="Com um só desenho, os arquivos saem como NN.png.")
    parser.add_argument("--photos-dir", type=Path, default=ROOT / "reference_images" / "fotos")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "images" / "cards")
    parser.add_argument("--titulo", default=GAME_NAME, help="Nome do jogo no topo da carta.")
    parser.add_argument("--template", nargs="?", type=Path, const=ROOT / "templates" / "current.png",
                        help="Gera só o template em branco da versão C, com a janela da foto transparente.")
    args = parser.parse_args()
    attributes = read_json(ROOT / "attributes.json")
    with Image.open(ROOT / "templates" / "initial.png") as source:
        template = source.convert("RGBA")
    icons = load_stat_icons(template)
    if args.template:
        canvas = template.copy()
        design_c(canvas, template, BLANK_CARD, None)
        draw_panel(canvas, BLANK_CARD, attributes, icons)
        draw_title(canvas, template, args.titulo.upper())
        canvas.save(args.template)
        print(args.template)
        return
    args.output_dir.mkdir(parents=True, exist_ok=True)
    numbers = args.cards or sorted(int(p.stem) for p in (ROOT / "cards").glob("[0-9][0-9].json"))
    for number in numbers:
        card = read_json(ROOT / "cards" / f"{number:02d}.json")
        with Image.open(args.photos_dir / f"{number:02d}.jpg") as photo:
            for key in args.design:
                canvas = template.copy()
                DESIGNS[key](canvas, template, card, photo)
                draw_panel(canvas, card, attributes, icons)
                draw_title(canvas, template, args.titulo.upper())
                output = args.output_dir / (f"{number:02d}.png" if len(args.design) == 1 else f"{number:02d}-{key}.png")
                canvas.convert("RGB").save(output)
                print(output)


if __name__ == "__main__":
    main()
