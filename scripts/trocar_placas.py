#!/usr/bin/env python3
"""Troca, nas fotos das cartas, a placa com o logo da revista ou da loja por uma placa preta de coleção.

O desenho segue a Figura 8 do Anexo I da Resolução Contran 969/2022 (veículos de coleção
de uso restrito ao território nacional): 400 x 130 mm, borda branca, faixa azul com BRASIL
e a bandeira, código QR, BR e sete caracteres brancos. O número é fictício: começa com
BRA, como nos modelos da resolução, e termina com o ano da carta.

As fotos originais ficam em `reference_images/fotos/antes_da_placa/` e são sempre a
entrada; o resultado vai para `reference_images/fotos/`. Só muda a área da placa.

Uso: python3 scripts/trocar_placas.py [números]
"""
import json
import shutil
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parent.parent
FOTOS = ROOT / "reference_images" / "fotos"
ANTES = FOTOS / "antes_da_placa"
PT = "/usr/share/fonts/truetype/paratype/"
# GL-Nummernschild-Eng (Gutenberg Labo), livre: equivale à FE Engschrift das placas.
FONTE_PLACA = str(ROOT / "scripts" / "fontes" / "gl-nummernschild-eng.ttf")

# Cantos da placa em pixels da foto: superior esquerdo, superior direito,
# inferior direito e inferior esquerdo.
PLACAS = {
    "01": ((328.7, 637.1), (419.5, 673.9), (419.6, 750.0), (326.7, 701.0)),
    "04": ((154.3, 325.6), (293.3, 376.4), (280.9, 440.4), (142.3, 385.9)),
    "05": ((169.1, 644.5), (345.8, 652.9), (362.9, 725.0), (184.8, 717.7)),
    "06": ((465.7, 526.4), (636.0, 548.3), (646.0, 629.9), (472.4, 604.0)),
    "08": ((326.4, 600.2), (498.3, 625.8), (511.8, 694.9), (345.4, 673.7)),
    "09": ((338.0, 637.0), (538.7, 637.0), (541.7, 717.6), (340.0, 717.6)),
    "11": ((166.2, 415.8), (289.9, 434.1), (309.5, 488.3), (185.7, 465.6)),
    "13": ((1256.8, 548.2), (1410.8, 541.2), (1398.6, 604.2), (1245.4, 613.7)),
    "14": ((162.3, 604.0), (268.4, 612.8), (279.7, 675.5), (172.0, 667.2)),
    "15": ((1511.1, 794.0), (1678.3, 764.7), (1659.2, 829.0), (1494.6, 863.9)),
    "16": ((179.0, 300.4), (258.9, 308.8), (263.3, 338.1), (181.9, 330.2)),
    "17": ((623.9, 804.1), (864.0, 776.9), (897.2, 857.7), (658.2, 880.1)),
    "18": ((681, 319.5), (748.5, 296.5), (743, 330.5), (676, 352.5)),
    "19": ((928.7, 373.3), (1040.0, 341.1), (1048.2, 388.2), (936.5, 422.8)),
    "20": ((254.7, 533.4), (405.9, 539.0), (405.9, 599.0), (255.4, 593.5)),
    "22": ((186.0, 549.8), (281.3, 565.0), (285.1, 619.8), (188.6, 601.4)),
    "23": ((158.4, 291.1), (240.7, 319.3), (247.0, 360.2), (159.4, 331.3)),
    "24": ((1435.1, 626.8), (1633.0, 620.1), (1634.1, 703.0), (1435.8, 711.5)),
    "25": ((212.2, 376.8), (340.6, 402.9), (333.0, 460.8), (205.7, 432.0)),
    "27": ((1500.8, 689.1), (1640.0, 694.4), (1620.4, 759.7), (1481.3, 757.2)),
    "28": ((1327.0, 548.3), (1456.9, 544.0), (1456.9, 602.2), (1328.3, 605.5)),
    "29": ((269.2, 650.3), (441.8, 636.2), (445.5, 705.3), (271.1, 718.5)),
    "31": ((718.7, 274.3), (800.4, 267.4), (803.7, 298.9), (720.6, 306.7)),
    "32": ((177.5, 383.5), (243.5, 407), (254.5, 454.5), (183, 430.5)),
    "33": ((1363.6, 667.6), (1537.0, 639.6), (1537.0, 711.6), (1363.8, 742.4)),
    "35": ((298.5, 602.4), (437.6, 622.6), (437.6, 705.2), (299.4, 677.8)),
    "36": ((1441.2, 674.4), (1608.9, 648.9), (1603.4, 714.1), (1432.5, 744.0)),
    "37": ((1707.5, 630.8), (1792.8, 619.8), (1775.0, 677.7), (1689.3, 688.6)),
    "40": ((117.1, 293.0), (175.0, 305.2), (179.0, 339.7), (119.9, 321.6)),
    "41": ((197.2, 575.6), (316.5, 587.7), (316.5, 664.5), (198.8, 651.8)),
    "42": ((468.5, 577.9), (667.1, 581.8), (665.7, 654.7), (468.6, 648.9)),
    "43": ((379.5, 496.9), (577.8, 510.8), (578.1, 583.9), (379.6, 566.8)),
    "44": ((242.3, 578.8), (402.7, 583.5), (395.8, 658.8), (240.4, 653.8)),
    "45": ((172.9, 578.0), (276.5, 598.1), (281.3, 664.5), (174.4, 639.8)),
    "46": ((1032.4, 535.0), (1154.9, 511.8), (1150.0, 579.5), (1029.0, 610.0)),
    "49": ((177.9, 669.0), (315.2, 652.1), (320.6, 720.8), (182.3, 735.1)),
    "50": ((968.6, 372.0), (1039.0, 362.3), (1027.8, 398.6), (960.3, 410.2)),
    "52": ((843.8, 303.7), (958.5, 294.3), (962.7, 342.1), (848.8, 354.5)),
    "53": ((346.2, 565.7), (604.3, 574.8), (604.1, 667.7), (345.8, 658.1)),
    "54": ((951.2, 354.3), (1028.4, 342.1), (1013.7, 389.3), (940.0, 403.7)),
    "55": ((78, 252.3), (139.6, 262.6), (139.6, 305), (78.6, 290.8)),
    "56": ((82.1, 375.5), (118.9, 375.5), (118.9, 408.8), (82.1, 408.8)),
    "57": ((169.9, 407.3), (199.1, 412.5), (207.2, 446.2), (176.6, 441.6)),
    "58": ((967.8, 417.6), (1088.5, 380.7), (1088.8, 428.0), (969.2, 469.5)),
    "59": ((773.2, 377.1), (911.4, 375.8), (905.6, 424.5), (766.1, 427.0)),
    "60": ((314.5, 612.4), (490.3, 619.7), (500.1, 694.9), (314.8, 684.0)),
    "61": ((138.4, 623.4), (259.5, 633.8), (259.5, 699.3), (137.6, 686.3)),
    "62": ((491.5, 714.8), (563.4, 722.8), (567.3, 782.9), (491.5, 765.6)),
    "63": ((276.2, 350.1), (383.4, 388.1), (377.8, 434.1), (269.8, 395.0)),
    "65": ((326.7, 462.8), (483.2, 482.8), (478.0, 540.7), (324.9, 516.1)),
}
# Desfoque em pixels da foto (padrão 0.5) e granulação (padrão 2).
DESFOQUE = {"01": 1.7, "46": 1.3, "62": 1.8, "15": 1.2, "49": 1.0}
GRAO = {"36": 5, "46": 3, "63": 5}
# Preto da placa onde o logo não tem letras pretas para servir de amostra.
PRETO = {"01": (24, 22, 30), "32": (26, 26, 28), "49": (22, 22, 26), "54": (52, 62, 66), "46": (30, 27, 34), "62": (12, 9, 12)}
# Branco da placa onde a placa antiga não tem branco para servir de amostra.
BRANCO = {"14": (212, 212, 206), "32": (178, 180, 182)}
# Algarismo fixo onde a ordem das cartas mudaria o número de uma placa já usada.
ALGARISMO = {"18": 4, "22": 3, "23": 2, "27": 2, "28": 3, "31": 1, "35": 1, "40": 4, "45": 2, "53": 2, "60": 3}
# Partes do carro que ficam na frente da placa.
NA_FRENTE = {
    "60": ((284, 570), (284, 601.5), (304, 604.4), (327, 607.9), (462.4, 613.6), (475.4, 617.3), (483.1, 628.9),
           (488.9, 634.9), (519.9, 638.3), (549, 638.3), (549, 570)),
}
# Reflexos vermelhos da placa antiga no para-choque, que perdem a cor.
REFLEXOS = {
    "06": ((465, 622), (700, 645), (740, 720), (490, 690)),
    "15": ((1490, 785), (1545, 785), (1535, 800), (1490, 800)),
    "17": ((625, 752), (905, 752), (905, 796), (625, 803)),
}


MM = 5  # pixels por milímetro no desenho de frente


def numero_da_placa(numero, ano):
    """BRA + algarismo + S + final do ano. O algarismo separa os carros do mesmo ano."""
    mesmos = [n for n in sorted(PLACAS) if ano_da_carta(n) == ano]
    return f"BRA{ALGARISMO.get(numero, mesmos.index(numero) + 1)}S{ano % 100:02d}"


def ano_da_carta(numero):
    return json.loads((ROOT / "cards" / f"{numero}.json").read_text(encoding="utf-8"))["year"]


def escreve(im, texto, fonte, caixa, cor=(255, 255, 255)):
    """Escreve preenchendo a caixa (x0, y0, x1, y1), em milímetros."""
    x0, y0, x1, y1 = (round(v * MM) for v in caixa)
    f = ImageFont.truetype(fonte, 400)
    t = Image.new("L", (int(f.getlength(texto)) + 100, 600), 0)
    ImageDraw.Draw(t).text((50, 450), texto, 255, f, anchor="ls")
    t = t.crop(t.getbbox()).resize((x1 - x0, y1 - y0), Image.Resampling.LANCZOS)
    im.paste(Image.new("RGB", t.size, cor), (x0, y0), t)


def desenho(texto):
    """Placa de frente, conforme a Figura 8 da resolução (medidas em milímetros)."""
    im = Image.new("RGB", (400 * MM, 130 * MM), (238, 240, 242))
    d = ImageDraw.Draw(im)
    m = lambda *v: tuple(round(x * MM) for x in v)
    dentro = Image.new("L", im.size, 0)
    ImageDraw.Draw(dentro).rounded_rectangle(m(7, 7, 393, 123), 9 * MM, fill=255)
    fundo = Image.new("RGB", im.size, (0, 0, 0))
    f = ImageDraw.Draw(fundo)
    f.rectangle(m(0, 0, 400, 37.7), fill=(0, 92, 190))
    im.paste(fundo, (0, 0), dentro)
    d.rounded_rectangle(m(7, 7, 393, 123), 9 * MM, outline=(120, 124, 130), width=3)
    escreve(im, "BRASIL", PT + "PTS75F.ttf", (170.5, 15, 229.5, 29))
    for x in (106, 276):  # furos oblongos com o parafuso
        d.rounded_rectangle(m(x, 9, x + 18, 15), 3 * MM, fill=(18, 20, 26))
        d.ellipse(m(x + 5.5, 8.5, x + 12.5, 15.5), fill=(176, 180, 186))
    # Bandeira, 28 x 20 mm.
    d.rounded_rectangle(m(360, 10.5, 390, 32), 2 * MM, fill=(245, 247, 248))
    d.rounded_rectangle(m(361, 11.5, 389, 31), 1.4 * MM, fill=(0, 146, 62))
    d.polygon([m(363.5, 21.25), m(375, 13.4), m(386.5, 21.25), m(375, 29.1)], fill=(255, 214, 0))
    d.ellipse(m(370.2, 16.45, 379.8, 26.05), fill=(0, 40, 116))
    d.arc(m(365, 19.5, 383, 36), 235, 292, fill=(245, 247, 248), width=5)
    # Código QR meramente ilustrativo: não contém dados.
    d.rectangle(m(11.5, 43, 34, 65.5), fill=(232, 234, 236))
    rng = np.random.default_rng(65)
    for i in range(21):
        for j in range(21):
            canto = min(i, 20 - i) < 7 and min(j, 20 - j) < 7 and not (i > 13 and j > 13)
            a, b = min(i, 20 - i), min(j, 20 - j)
            anel = max(abs(a - 3), abs(b - 3))
            if (anel in (0, 1, 3)) if canto else rng.random() < 0.48:
                d.rectangle(m(13 + i * 0.93, 44.5 + j * 0.93, 13.93 + i * 0.93, 45.43 + j * 0.93), fill=(70, 72, 76))
    escreve(im, "BR", PT + "PTN77F.ttf", (10.5, 100, 30, 120))
    escreve(im, texto, FONTE_PLACA, (38.6, 48.7, 350.6, 113.7))
    return im


def coeficientes(destino, origem):
    a, b = [], []
    for (x, y), (u, v) in zip(destino, origem):
        a += [[x, y, 1, 0, 0, 0, -u * x, -u * y], [0, 0, 0, x, y, 1, -v * x, -v * y]]
        b += [u, v]
    return np.linalg.solve(np.array(a, float), np.array(b, float))


def folga(quad, px):
    """Afasta cada lado do quadrilátero `px` pixels para fora."""
    q = np.array(quad, float)
    retas = []
    for i in range(4):
        p, r = q[i], q[(i + 1) % 4]
        d = (r - p) / np.hypot(*(r - p))
        retas.append((p + np.array([d[1], -d[0]]) * px, d))
    novo = []
    for i in range(4):
        (p1, d1), (p2, d2) = retas[i - 1], retas[i]
        t = np.linalg.solve(np.array([d1, -d2]).T, p2 - p1)[0]
        novo.append(p1 + d1 * t)
    return np.array(novo)


def iluminacao(area, dentro):
    """Variação suave de luz sobre a placa, medida no vermelho do logo antigo."""
    alto, larg = dentro.shape
    yy, xx = np.mgrid[0:alto, 0:larg]
    X = np.stack([np.ones_like(xx), xx / larg - 0.5, yy / alto - 0.5], -1).astype(float)
    r = area[..., 0]
    vermelho = dentro & (r - area[..., 1:].max(2) > 45)
    claro = dentro & (area.min(2) > np.percentile(area.min(2)[dentro], 90))
    if vermelho.sum() < 60:
        return np.ones(dentro.shape)
    c = np.linalg.lstsq(X[vermelho], np.log(r[vermelho]), rcond=None)[0]
    c[1:] = np.clip(c[1:], -0.7, 0.7)
    luz = X @ c
    return np.exp(np.clip(luz - luz[claro].mean(), -0.5, 0.12))


def trocar(numero):
    destino = FOTOS / f"{numero}.jpg"
    antes = ANTES / f"{numero}.jpg"
    ANTES.mkdir(exist_ok=True)
    if not antes.exists():
        shutil.copy2(destino, antes)
    foto = Image.open(antes)
    extras = {"icc_profile": foto.info["icc_profile"]} if foto.info.get("icc_profile") else {}
    foto = foto.convert("RGB")

    escala = foto.width / 960
    quad = folga(PLACAS[numero], 0.3)
    m = 14
    x0, y0 = np.floor(quad.min(0)).astype(int) - m
    x1, y1 = np.ceil(quad.max(0)).astype(int) + m
    x0, y0, x1, y1 = max(0, x0), max(0, y0), min(foto.width, x1), min(foto.height, y1)
    area = np.asarray(foto.crop((x0, y0, x1, y1))).astype(float)
    alto, larg = area.shape[:2]

    # Deforma a placa em 6x e reduz, para as bordas saírem suaves.
    s = 6
    c = coeficientes((quad - [x0, y0]) * s, [(0, 0), (400 * MM, 0), (400 * MM, 130 * MM), (0, 130 * MM)])
    tam = (larg * s, alto * s)
    placa = desenho(numero_da_placa(numero, ano_da_carta(numero)))
    forma = Image.new("L", placa.size, 0)
    ImageDraw.Draw(forma).rounded_rectangle((0, 0, 400 * MM - 1, 130 * MM - 1), 13 * MM, fill=255)
    placa = placa.filter(ImageFilter.GaussianBlur(max(0.1, 400 * MM / np.hypot(*(quad[1] - quad[0])) * 0.22)))

    def deforma(im):
        im = im.transform(tam, Image.Transform.PERSPECTIVE, tuple(c), Image.Resampling.BICUBIC)
        im = im.resize((larg, alto), Image.Resampling.BOX)
        return np.asarray(im.filter(ImageFilter.GaussianBlur(DESFOQUE.get(numero, 0.5)))).astype(float) / 255
    tom, mascara = deforma(placa), deforma(forma)

    if numero in NA_FRENTE:
        frente = Image.new("L", foto.size, 0)
        ImageDraw.Draw(frente).polygon(NA_FRENTE[numero], fill=255)
        frente = frente.crop((x0, y0, x1, y1)).filter(ImageFilter.GaussianBlur(0.7))
        mascara = mascara * (1 - np.asarray(frente).astype(float) / 255)

    # As cores vêm da própria placa antiga: branco e preto das letras do logo.
    dentro = mascara > 0.95
    luz = area @ [0.3, 0.59, 0.11]
    px, lz = area[dentro], luz[dentro]
    branco = np.array(BRANCO[numero], float) if numero in BRANCO else np.median(px[lz >= np.percentile(lz, 95)], 0)
    preto = np.array(PRETO[numero], float) if numero in PRETO else np.median(px[lz <= np.percentile(lz, 4)], 0)
    branco = branco * 0.94
    # As letras pretas do logo pegam vermelho do fundo: usa um cinza quase preto.
    cinza = min(30.0, float(np.sort(preto)[:2].mean()))
    if numero not in PRETO:
        preto = np.clip(preto, cinza - 2, cinza + 4)
    branco[0] = min(branco[0], max(branco[1], branco[2]) * 1.02)
    nova = preto + (branco - preto) * tom * iluminacao(area, dentro)[..., None]

    grao = np.random.default_rng(int(numero)).normal(0, GRAO.get(numero, 2), (alto, larg))
    grao = Image.fromarray(np.clip(grao * 4 + 128, 0, 255).astype("uint8")).filter(ImageFilter.GaussianBlur(0.6))
    grao = (np.asarray(grao).astype(float) - 128) / 4 * 1.8
    nova += grao[..., None]

    # Tira o halo vermelho que sobra em volta da placa.
    perto = np.asarray(Image.fromarray((mascara * 255).astype("uint8")).filter(ImageFilter.MaxFilter(7))
                       .filter(ImageFilter.GaussianBlur(1))).astype(float) / 255
    excesso = np.clip(area[..., 0] - np.maximum(area[..., 1], area[..., 2]) - 12, 0, None)
    if numero in ("15", "62"):  # só onde a placa nova não passa do vermelho antigo
        area[..., 0] -= excesso * perto
    saida = area * (1 - mascara[..., None]) + nova * mascara[..., None]
    foto.paste(Image.fromarray(np.clip(saida, 0, 255).round().astype("uint8")), (int(x0), int(y0)))

    if numero in REFLEXOS:
        mk = Image.new("L", foto.size, 0)
        ImageDraw.Draw(mk).polygon(REFLEXOS[numero], fill=255)
        mk = np.asarray(mk.filter(ImageFilter.GaussianBlur(4))).astype(float) / 255
        a = np.asarray(foto).astype(float)
        a[..., 0] -= np.clip(a[..., 0] - np.maximum(a[..., 1], a[..., 2]) - 8, 0, None) * mk
        foto = Image.fromarray(a.round().astype("uint8"))
    foto.save(destino, quality=95, subsampling=0, **extras)


def main():
    numeros = [f"{int(n):02d}" for n in sys.argv[1:]] or list(PLACAS)
    fora = [n for n in numeros if n not in PLACAS]
    if fora:
        sys.exit(f"Sem placa com logo nas fotos: {', '.join(fora)}")
    for n in numeros:
        trocar(n)
    print(f"{len(numeros)} fotos atualizadas em {FOTOS}")


if __name__ == "__main__":
    main()
