"""Gera a mesma carta com cada fonte de assets/fonts no nome, no ano e na versão.

As fontes são lidas direto dos .zip (ou de .ttf/.otf soltos). A saída vai para
preview3/fontes/: uma carta por fonte e um painel comparativo.
"""

import argparse
import io
import re
import zipfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps

import render_molduras as molduras
from render_previews import NAVY, ROOT, font, load_stat_icons, read_json

def fontes(pasta):
    for arquivo in sorted(pasta.iterdir()):
        if arquivo.suffix.lower() == ".zip":
            with zipfile.ZipFile(arquivo) as pacote:
                for nome in sorted(pacote.namelist()):
                    if nome.lower().endswith((".ttf", ".otf")):
                        yield Path(nome).stem, pacote.read(nome)
        elif arquivo.suffix.lower() in (".ttf", ".otf"):
            yield arquivo.stem, arquivo.read_bytes()


def carta(numero, dados, template, icones, atributos):
    """Desenha a carta da versão C com a fonte dada, ou com a adotada se for None."""
    card = read_json(ROOT / "cards" / f"{numero:02d}.json")
    canvas = template.copy()
    face = ImageFont.truetype(io.BytesIO(dados), molduras.CORPO) if dados else molduras.title_font()
    with Image.open(ROOT / "reference_images" / "fotos" / f"{numero:02d}.jpg") as foto:
        molduras.design_c(canvas, template, card, foto, face)
    molduras.card_panel(canvas, template, card, atributos, icones)
    molduras.draw_title(canvas, template, molduras.GAME_NAME)
    textos = f"{card['name']}{card['year']}{card['version'] or ''}"
    return canvas.convert("RGB"), sorted({c for c in textos if not molduras.has_glyph(face, c)})


def painel(cartas, largura=480, colunas=4):
    altura = largura * 3 // 2
    linhas = -(-len(cartas) // colunas)
    folha = Image.new("RGB", (colunas * (largura + 20) + 20, linhas * (altura + 66) + 20), "white")
    draw = ImageDraw.Draw(folha)
    for i, (nome, imagem) in enumerate(cartas):
        x, y = 20 + i % colunas * (largura + 20), 20 + i // colunas * (altura + 66)
        draw.text((x + largura / 2, y + 18), nome, NAVY, font(28), anchor="mm")
        folha.paste(ImageOps.contain(imagem, (largura, altura), Image.Resampling.LANCZOS), (x, y + 40))
    return folha


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("carta", nargs="?", type=int, default=3, help="Número da carta (padrão: 3).")
    parser.add_argument("--fontes", type=Path, default=ROOT / "assets" / "fonts")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "preview3" / "fontes")
    args = parser.parse_args()
    atributos = read_json(ROOT / "attributes.json")
    with Image.open(ROOT / "images" / "templates" / "initial.png") as origem:
        template = origem.convert("RGBA")
    icones = load_stat_icons(template)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    cartas = [("Atual", carta(args.carta, None, template, icones, atributos)[0])]
    for nome, dados in fontes(args.fontes):
        imagem, faltam = carta(args.carta, dados, template, icones, atributos)
        arquivo = args.output_dir / f"{args.carta:02d}-{re.sub(r'[^a-z0-9]+', '-', nome.lower()).strip('-')}.png"
        imagem.save(arquivo)
        cartas.append((nome, imagem))
        print(arquivo, f"(completados: {' '.join(faltam)})" if faltam else "")
    arquivo = args.output_dir / f"{args.carta:02d}-comparativo.png"
    painel(cartas).save(arquivo)
    print(arquivo)


if __name__ == "__main__":
    main()
