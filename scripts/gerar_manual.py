"""Gera o manual do jogo em manual/: manual.html (autossuficiente), manual.pdf (A5) e manual.md.

Uso: python3 scripts/gerar_manual.py [--conferir]
Os três saem das mesmas páginas; edite os textos aqui, não nos arquivos gerados.
"""

import base64
import html
import io
import re
import shutil
import subprocess
import sys
import tempfile
from functools import lru_cache
from html.parser import HTMLParser
from math import cos, hypot, pi, sin
from pathlib import Path

from PIL import Image

from exemplos_manual import (
    ATRIBUTOS, EXEMPLOS, JOGADORES, JOGAVEIS, QUEIMADAS_DOS_EXEMPLOS, ROOT, SEMENTE, SORTEIO,
    carta, partida, rodadas_sem_queima,
)

SAIDA = ROOT / "manual"
PT = Path("/usr/share/fonts/truetype/paratype")
ROBOTO = Path("/usr/share/fonts/truetype/roboto/unhinted")
FONTES = [
    ("Estreita", 700, "normal", PT / "PTN77F.ttf"),
    ("Texto", 400, "normal", PT / "PTS55F.ttf"),
    ("Texto", 700, "normal", PT / "PTS75F.ttf"),
    ("Ano", 700, "italic", ROBOTO / "RobotoCondensed-BoldItalic.ttf"),
]


NOME_DO_JOGO = "Lendas de Garagem"
CARTAS = ROOT / "images" / "cards"  # cartas prontas, geradas por render_molduras.py


def b64(dados):
    return base64.b64encode(dados).decode()


def fontes_css():
    return "\n".join(
        f"@font-face{{font-family:'{n}';font-weight:{p};font-style:{e};"
        f"src:url(data:font/ttf;base64,{b64(f.read_bytes())})}}"
        for n, p, e, f in FONTES
    )


CSS = """
@page{size:148mm 210mm;margin:0}
:root{--navy:#061b26;--cream:#fbefda;--paper:#f1ddba;--red:#8e2118;--ink:#182c34;--rule:#c4a87f;--rust:#b9481f;--ochre:#c98a2b;
--listras:linear-gradient(var(--red) 25%,var(--rust) 0 50%,var(--ochre) 0 75%,var(--navy) 0)}
*{box-sizing:border-box;margin:0;padding:0}
html{-webkit-print-color-adjust:exact;print-color-adjust:exact}
body{font:10pt/1.36 Texto,sans-serif;color:var(--ink);background:#fff}
.pagina{width:148mm;height:210mm;padding:11mm 12mm 9mm;position:relative;overflow:hidden;break-after:page;background:#fff}
.pagina:last-child{break-after:auto}
@media screen{body{background:#777}.pagina{margin:6mm auto}}
h1{font:700 23pt/1 Estreita;color:var(--navy);display:flex;align-items:center;gap:3mm}
h1 .n{background:var(--red);color:var(--cream);min-width:10mm;height:10mm;border-radius:2mm;display:grid;place-items:center;font-size:19pt}
.filete{height:3.2mm;margin:2mm 0 2.6mm;position:relative}
.filete:before{content:"";position:absolute;inset:0 -12mm 0 0;background:var(--listras);clip-path:polygon(1.4mm 0,100% 0,100% 100%,0 100%)}
.rodape{position:absolute;left:12mm;right:12mm;bottom:6.5mm;font:700 9.5pt/1 Estreita;display:flex;justify-content:space-between;color:var(--ink)}
.rodape span:first-child:before{content:"★";color:var(--red);margin-right:1.4mm}
svg{display:block}

/* Turno */
.fluxo{position:relative;margin-top:3.5mm;padding-right:12.5mm}
.etapa{display:grid;grid-template-columns:15mm 1fr;column-gap:4.5mm;height:19.3mm;position:relative}
.etapa .icone{width:15mm;height:15mm;position:relative;z-index:1}
.etapa .liga{position:absolute;left:5.5mm;top:15mm;width:4mm;height:4.3mm}
.etapa h2{font:700 13.5pt/1.1 Estreita;color:var(--red);display:flex;align-items:baseline;gap:2mm}
.etapa .quem{font:700 9.5pt/1 Estreita;color:var(--ink);margin-left:auto;border:.3mm solid var(--rule);border-radius:1mm;padding:.8mm 1.6mm}
.etapa p{margin-top:.6mm}
.volta{position:absolute;right:0;top:0;width:10mm;height:131mm}
.nota{background:var(--cream);border-radius:2mm;padding:2.6mm 4mm 2.6mm 6mm;margin-top:3.6mm;position:relative}
.nota:before{content:"";position:absolute;left:2.4mm;top:2.6mm;bottom:2.6mm;width:1.5mm;background:linear-gradient(90deg,var(--red) 33.3%,var(--rust) 0 66.6%,var(--ochre) 0)}

/* Textos e blocos */
p+p{margin-top:1.6mm}
h3{font:700 14pt/1.1 Estreita;color:var(--red);margin:4mm 0 1.6mm}
ol,ul{list-style:none}
.passos li{display:grid;grid-template-columns:6.5mm 1fr;column-gap:2.5mm;margin-bottom:1.5mm}
.passos li>b:first-child{font:700 12pt/6mm Estreita;background:var(--red);color:var(--cream);width:6mm;height:6mm;border-radius:3mm;text-align:center}
.passos li>span{padding-top:.4mm}
.pontos{margin:1.6mm 0}
.pontos li{padding-left:5mm;position:relative;margin-bottom:.8mm}
.pontos li:before{content:"";position:absolute;left:1mm;top:1.7mm;width:1.8mm;height:1.8mm;background:var(--red)}
.indice{columns:2;column-gap:8mm}
.indice li{display:flex;justify-content:space-between;border-bottom:.3mm solid var(--rule);padding:1mm 0;break-inside:avoid}
.nota.junto{margin-top:2.6mm;padding:2mm 4mm 2mm 6mm}
table{border-collapse:collapse;width:100%;font:700 11pt/1 Estreita}
th,td{border:.3mm solid var(--rule);padding:1.8mm 2mm;text-align:center}
thead th{background:var(--navy);color:var(--cream);border-color:var(--navy)}
tbody th{text-align:left;background:var(--cream)}
tr.fim td,tr.fim th{border-top:.8mm solid var(--navy);font-size:13pt;background:var(--paper)}

/* Carta reduzida */
.mesa4{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:3mm;margin:2.6mm 0}
.jog{font:700 11pt/1 Estreita;color:var(--navy);text-align:center;height:5.6mm}
.carta{border:.6mm solid var(--navy);border-radius:2mm;background:var(--cream);overflow:hidden;position:relative}
.carta .nome{font:700 11pt/1.02 Estreita;color:var(--navy);height:9.6mm;padding:0 1.4mm;display:flex;align-items:center}
.carta .linha{display:flex;justify-content:space-between;align-items:center;padding:0 1mm 0 0;height:6mm;background:var(--listras)}
.carta .ano{font:italic 700 12.5pt/6mm Ano;color:var(--red);height:6mm;padding:0 2.2mm 0 1.4mm;background:var(--cream);clip-path:polygon(0 0,100% 0,calc(100% - 1.4mm) 100%,0 100%)}
.carta .pts{font:700 9.5pt/1 Estreita;border:.3mm solid var(--navy);background:var(--cream);color:var(--navy);border-radius:.8mm;padding:.5mm .8mm;white-space:nowrap}
.carta img{display:block;width:100%;height:13.4mm;object-fit:cover}
.carta .foto{position:relative;background:var(--navy);padding:.7mm}
.carta .foto img{border:.4mm solid var(--cream)}
.carta .foto:after{content:"";position:absolute;inset:.5mm;--c:var(--red) 1.5mm,transparent 0;background:linear-gradient(135deg,var(--c)) 0 0,linear-gradient(225deg,var(--c)) 100% 0,linear-gradient(315deg,var(--c)) 100% 100%,linear-gradient(45deg,var(--c)) 0 100%;background-size:3mm 3mm;background-repeat:no-repeat}
.carta .atr{background:var(--navy);color:var(--cream);padding:0 1mm;height:6mm;display:flex;align-items:center;gap:1mm;font:700 9.5pt/1 Estreita;white-space:nowrap}
.carta .atr.longo{letter-spacing:-.06mm;gap:.6mm;padding:0 .7mm}
.alta .carta img{height:21mm}
.baixa .carta img{height:11.4mm}
.carta .atr svg{width:4.2mm;height:4.2mm;flex:none}
.carta .val{background:#fff;border:.7mm solid var(--red);margin:.9mm;border-radius:1mm;text-align:center;font:700 14pt/1.15 Estreita;color:var(--navy);white-space:nowrap}
.carta .val small{font-size:9.5pt}
.jogada .selo{font:700 10pt/5.4mm Estreita;height:5.4mm;margin-top:1.8mm;text-align:center;color:var(--ink)}
.jogada.vence .carta{outline:1mm solid var(--red);outline-offset:.4mm}
.jogada.vence .selo{background:var(--red);color:var(--cream);border-radius:1mm}

/* Sentido e queima */
.par{display:grid;grid-template-columns:1fr 1fr;gap:4mm}
.quadro{border:.4mm solid var(--rule);border-radius:2mm;padding:2.4mm 2.4mm 2mm;background:#fff}
.quadro h4{font:700 12pt/1.1 Estreita;color:var(--navy);display:flex;align-items:center;gap:1.6mm;margin-bottom:1.6mm}
.quadro h4 svg{width:5mm;height:6mm;flex:none}
.duas{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:2.4mm}
.conta{font:700 11pt/1.2 Estreita;border-top:.3mm solid var(--rule);margin-top:1.8mm;padding-top:1.6mm;text-align:center;color:var(--navy)}

/* Capa, componentes e anatomia */
.capa{padding:8mm}
.capa .fundo{background:var(--navy);border:2.2mm solid var(--navy);border-radius:5mm;height:100%;position:relative;overflow:hidden;color:var(--cream);text-align:center}
.capa .topo{background:linear-gradient(var(--cream),var(--paper));height:45mm;border-radius:3.2mm 3.2mm 0 0;padding-top:9mm;color:var(--red);font:14pt/1 DejaVu Sans,sans-serif;letter-spacing:3mm;text-indent:3mm}
.capa h1{display:block;color:var(--navy);font-size:38pt;letter-spacing:0;text-indent:0;text-transform:uppercase;margin-top:6mm;white-space:nowrap}
.capa .faixa{height:14mm;background:var(--listras);display:flex;align-items:center;justify-content:flex-end;padding-right:6mm}
.capa .sub{font:700 17pt/1 Estreita;color:var(--navy);background:var(--cream);border:.5mm solid var(--navy);border-radius:1.4mm;padding:1.7mm 3.4mm;text-transform:uppercase}
.capa .cantos{position:absolute;left:2mm;right:2mm;top:61mm;bottom:2mm;border:.7mm solid var(--cream);--c:var(--red) 6mm,transparent 0;background:linear-gradient(135deg,var(--c)) 0 0,linear-gradient(225deg,var(--c)) 100% 0,linear-gradient(315deg,var(--c)) 100% 100%,linear-gradient(45deg,var(--c)) 0 100%;background-size:9mm 9mm;background-repeat:no-repeat}
.capa .leque img{position:absolute;width:57mm;left:35.3mm;top:71mm;border-radius:2.6mm;transform-origin:50% 130%;box-shadow:0 0 0 .3mm var(--rule)}
.capa .pe{position:absolute;left:0;right:0;bottom:7mm;font:700 14pt/1.3 Estreita}
.anat{position:relative;height:96mm;margin-top:1mm}
.anat>img{position:absolute;left:0;top:0;width:64mm;height:96mm;border-radius:2.4mm}
.anat>svg{position:absolute;left:0;top:0;width:124mm;height:96mm}
.anat .ch{position:absolute;left:80.5mm;width:43.5mm;line-height:1.3}
.anat .ch b{font:700 12.5pt/1.1 Estreita;color:var(--red);display:block}
.atrs{display:grid;grid-template-columns:1fr 1fr;gap:1.7mm 4mm}
.atrs div{display:grid;grid-template-columns:7.4mm 1fr;column-gap:2mm;align-items:center;line-height:1.22;font-size:9.5pt}
.atrs svg{width:7.4mm;height:7.4mm}
.atrs b{font:700 11pt/1.1 Estreita;color:var(--navy);display:block}

.folgada h3{margin:7.4mm 0 2.6mm}
.folgada .passos li{margin-bottom:2.2mm}
.folgada .nota{margin-top:4mm}
.folgada td,.folgada th{padding:2.6mm 2mm}

/* Resumo */
.mini{display:grid;grid-template-columns:10.6mm 1fr;gap:0 3mm;align-items:center;min-height:12.2mm;line-height:1.25}
.mini .icone{width:10.6mm;height:10.6mm}
.mini b{font:700 11.5pt/1 Estreita;color:var(--red)}
.resumo .quadro{padding:2.4mm 3mm;line-height:1.3}
.resumo .quadro b.t{font:700 12pt/1 Estreita;color:var(--red);display:block;margin-bottom:1.2mm}
"""

NAVY, CREAM, PAPER, RED = "#061b26", "#fbefda", "#f1ddba", "#8e2118"


def svg(vb, corpo, classe=""):
    return f'<svg class="{classe}" viewBox="{vb}" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">{corpo}</svg>'


# Pictogramas dos atributos: traço creme sobre círculo vermelho, como na carta.
_PICTOS = {
    "power": '<path d="M22 8 12 22h7l-2 11 11-15h-7z" fill="C" stroke="none"/>',
    "top_speed": '<path d="M9 27a12 12 0 1 1 22 0M20 24l6-8"/><circle cx="20" cy="24" r="1.8" fill="C"/>',
    "zero_to_100": '<circle cx="20" cy="22" r="10"/><path d="M20 22v-6M17 8h6M20 8v4M28 13l2-2"/>',
    "fuel_economy": '<rect x="10" y="9" width="12" height="21" rx="2"/><path d="M13 14h6v4h-6zM8 31h16M22 20h3v7q2 3 4 0V15l-4-4"/>',
    "trunk": '<path d="M7 26v-6l6-2 5-6h9l5 7 2 7h-4M16 26h8M13 18 8 9l8-2"/><circle cx="13" cy="27" r="3"/><circle cx="27" cy="27" r="3"/>',
    "production_years": '<rect x="9" y="11" width="22" height="19" rx="2"/><path d="M9 17h22M15 8v5M25 8v5M14 22h2M19 22h2M24 22h2M14 26h2M19 26h2"/>',
    "weight_kg": '<path d="M13 16h14l4 15H9z" fill="C"/><circle cx="20" cy="12" r="3.4"/>',
    "price_brl_2026": '<rect x="7" y="13" width="26" height="15" rx="2"/><circle cx="20" cy="20.5" r="3.6"/><path d="M11 20.5h2M27 20.5h2"/>',
}


def picto(chave):
    corpo = _PICTOS[chave].replace('"C"', f'"{CREAM}"')
    return svg("0 0 40 40", f'<circle cx="20" cy="20" r="19" fill="{RED}" stroke="{CREAM}" stroke-width="1.2"/>'
               f'<g fill="none" stroke="{CREAM}" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">{corpo}</g>')


def br(valor):
    return f"{valor:,}".translate(str.maketrans(",.", ".,"))


def jpeg(im, largura=None, qualidade=90):
    if largura and im.width > largura:
        im = im.resize((largura, round(im.height * largura / im.width)), Image.Resampling.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=qualidade)
    return "data:image/jpeg;base64," + b64(buf.getvalue())


@lru_cache
def foto(numero):
    """Foto usada na carta, sem o cabeçalho e sem o painel."""
    with Image.open(ROOT / "reference_images" / "fotos" / f"{numero}.jpg") as im:
        return jpeg(im.convert("RGB"), 640)


@lru_cache
def carta_inteira(numero, largura=1024):
    """Carta renderizada."""
    with Image.open(CARTAS / f"{numero}.png") as im:
        im = im.convert("RGB")
    return jpeg(im, largura, 92)


def pontos(n):
    return f"{n} ponto" if n == 1 else f"{n} pontos"


def valor(numero, chave, unidade=True):
    v, u = carta(numero)["stats"][chave], ATRIBUTOS[chave]["unit"]
    if u == "R$":
        return f"R$ {br(v)}"
    return f"{br(v)} {u}" if unidade else br(v)


def carta_reduzida(numero, chave):
    """Versão reduzida do layout da carta, só com o atributo comparado."""
    c = carta(numero)
    if chave is None:  # contagem final: destaca os pontos, sem atributo
        a, (n, _, u) = {"label": "Pontos da carta"}, pontos(c["points"]).partition(" ")
    else:
        a, (n, _, u) = ATRIBUTOS[chave], valor(numero, chave).partition(" ")
    nome = html.escape(c["name"])
    return f"""<div class="carta"><div class="nome">{nome}</div>
<div class="linha"><span class="ano">{c["year"]}</span><span class="pts">{pontos(c["points"])}</span></div>
<div class="foto"><img src="{foto(numero)}" alt="{nome}"></div><div class="atr{" longo" if len(a["label"]) > 14 else ""}">{picto(chave) if chave else ""}{html.escape(a["label"])}</div><div class="val">{n} <small>{u}</small></div></div>"""


def jogada(titulo, numero, chave, vence, selo=""):
    return (f'<div class="jogada{" vence" if vence else ""}"><div class="jog">{titulo}</div>{carta_reduzida(numero, chave)}'
            f'<div class="selo">{"★ VENCE" if vence else selo}</div></div>')


def mesa4(r):
    selo = lambda j: "empatou" if j in r["empatados"] else ""
    return '<div class="mesa4">' + "".join(
        jogada(j, r["jogadas"][j], r["atributo"], j == r["vencedor"], selo(j)) for j in JOGADORES) + "</div>"


def soma(r):
    return " + ".join(str(r["pontos_das_cartas"][j]) for j in JOGADORES) + f" = {r['pontos']} pontos"


# Ícones das sete etapas, em medalhões de 60 × 60.
def verso(x, y, giro=0, w=15, h=21):
    return (f'<g transform="translate({x} {y}) rotate({giro})"><rect x="{-w/2}" y="{-h/2}" width="{w}" height="{h}" rx="2" fill="{NAVY}" stroke="{CREAM}" stroke-width="1.6"/>'
            f'<path d="M{-w/2+3} {-h/2+3}L{w/2-3} {h/2-3}M{w/2-3} {-h/2+3}L{-w/2+3} {h/2-3}" stroke="{CREAM}" stroke-width="1.3"/></g>')


def frente(x, y, giro=0, w=15, h=21, borda=NAVY):
    return (f'<g transform="translate({x} {y}) rotate({giro})"><rect x="{-w/2}" y="{-h/2}" width="{w}" height="{h}" rx="2" fill="{CREAM}" stroke="{borda}" stroke-width="1.6"/>'
            f'<rect x="{-w/2+2.5}" y="{-h/2+3}" width="{w-5}" height="{h*.38}" fill="{RED}"/>'
            f'<path d="M{-w/2+3} {h*.14}h{w-6}M{-w/2+3} {h*.31}h{w-6}" stroke="{NAVY}" stroke-width="1.5"/></g>')


def seta(x1, y1, x2, y2, cor=RED, larg=3.4, p=5.5):
    d = hypot(x2 - x1, y2 - y1)
    ux, uy = (x2 - x1) / d, (y2 - y1) / d
    bx, by = x2 - ux * p, y2 - uy * p
    return (f'<path d="M{x1} {y1}L{bx:.2f} {by:.2f}" stroke="{cor}" stroke-width="{larg}" fill="none"/>'
            f'<path d="M{x2} {y2}L{bx - uy*p*.85:.2f} {by + ux*p*.85:.2f}L{bx + uy*p*.85:.2f} {by - ux*p*.85:.2f}z" fill="{cor}"/>')


ICONES = [
    # 1 atributo: balão de fala com o velocímetro
    f'<path d="M12 13h36q3 0 3 3v20q0 3-3 3H29l-9 9v-9h-8q-3 0-3-3V16q0-3 3-3z" fill="{CREAM}" stroke="{NAVY}" stroke-width="2"/>'
    f'<path d="M19 33a11.500 11.500 0 1 1 22 0" fill="none" stroke="{RED}" stroke-width="3" stroke-linecap="round"/><path d="M30 32l6-8" stroke="{NAVY}" stroke-width="2.6" stroke-linecap="round"/><circle cx="30" cy="32" r="2.400" fill="{NAVY}"/>',
    # 2 sentido: para cima e para baixo
    seta(21, 47, 21, 12, RED, 6, 12) + seta(39, 13, 39, 48, NAVY, 6, 12),
    # 3 queima: a carta fechada vai para a frente do jogador; outra vem do monte
    verso(18, 21) + seta(18, 51, 18, 35, RED, 4, 7)
    + verso(43, 22) + verso(41, 20) + seta(42, 35, 42, 51, NAVY, 4, 7),
    # 4 escolha: quatro cartas reveladas juntas
    frente(16, 31, -14, 13, 19) + frente(25.5, 28.5, -5, 13, 19) + frente(35, 28.5, 5, 13, 19) + frente(44.5, 31, 14, 13, 19),
    # 5 comparação
    frente(18, 27) + frente(42, 27) + f'<text x="30" y="51" text-anchor="middle" font-family="Estreita" font-weight="700" font-size="13.6" fill="{RED}">&gt; ou &lt;</text>',
    # 6 pontos: troféu
    f'<g fill="{CREAM}" stroke="{NAVY}" stroke-width="2.400" stroke-linejoin="round"><path d="M20 14h-8q0 14 11 14M40 14h8q0 14-11 14" fill="none"/>'
    f'<path d="M19 11h22v12q0 11-11 11T19 23z"/><path d="M28 34h4v8h-4zM20 42h20v5H20z"/></g>'
    f'<path d="M30 14.500l2.100 4.300 4.700.7-3.400 3.300.8 4.700-4.200-2.200-4.200 2.200.8-4.700-3.400-3.300 4.700-.7z" fill="{RED}"/>',
    # 7 reposição: mão de três cartas
    verso(18, 25, -16) + verso(30, 21.5) + verso(42, 25, 16)
    + f'<text x="30" y="53" text-anchor="middle" font-family="Estreita" font-weight="700" font-size="13.6" fill="{RED}">3 cartas</text>',
]


def medalhao(i):
    tracejado = ' stroke-dasharray="4 3"' if i == 2 else ""
    return svg("0 0 60 60", f'<rect x="1.500" y="1.500" width="57" height="57" rx="9" fill="{PAPER}" stroke="{NAVY}" stroke-width="2"{tracejado}/>{ICONES[i]}', "icone")


ETAPAS = [
    ("Atributo", "Jogador da vez", "Olhe suas cartas e anuncie um atributo em voz alta."),
    ("Sentido", "Vizinho da direita", "Anuncie <b>“para cima”</b>: o maior número vence. Ou anuncie <b>“para baixo”</b>: o menor número vence."),
    ("Queima (opcional)", "Cada jogador", "Ponha 1 carta da mão, fechada, à sua frente e compre outra. Máximo de 1 por rodada. Sem monte, não há queima."),
    ("Escolha", "Todos", "Escolham 1 carta da mão em segredo. Depois, revelem todas ao mesmo tempo."),
    ("Comparação", "Todos", "Comparem o atributo anunciado. O sentido define quem vence. Empatou? Veja a página 9."),
    ("Pontos", "Vencedor", "Recolha as cartas jogadas e some os pontos delas. Essas cartas não voltam ao jogo."),
    ("Reposição", "Todos", "Comprem até ter 3 cartas na mão. O monte não dá para todos? Veja a página 10. A vez passa para a direita."),
]


def pagina_turno(numero_pagina):
    linhas = ""
    for i, (nome, quem, texto) in enumerate(ETAPAS):
        liga = svg("0 0 40 43", seta(20, 4, 20, 41, NAVY, 5, 17), "liga") if i < 6 else ""
        linhas += (f'<div class="etapa">{medalhao(i)}{liga}<div><h2>{i+1}. {nome}<span class="quem">{quem}</span></h2>'
                   f"<p>{texto}</p></div></div>")
    # Retorno da etapa 7 para a 1, na margem direita (unidades em décimos de mm).
    volta = svg("0 0 100 1310",
                f'<path d="M0 1235H50Q70 1235 70 1215V95Q70 75 50 75H28" fill="none" stroke="{RED}" stroke-width="9"/>'
                f'<path d="M0 75L32 52V98z" fill="{RED}"/><rect x="38" y="395" width="64" height="520" fill="#fff"/>'
                f'<text transform="translate(83 655) rotate(-90)" text-anchor="middle" font-family="Estreita" font-weight="700" font-size="37" fill="{RED}">Próxima rodada: vez da direita</text>', "volta")
    return f"""<section class="pagina"><h1>Como executar um turno</h1><div class="filete"></div>
<p>Todos jogam em cada rodada. Sigam as 7 etapas nesta ordem.</p>
<div class="fluxo">{linhas}{volta}</div>
<div class="nota"><b>Atenção:</b> escolha o atributo com cuidado. Quem decide o sentido é o seu vizinho da direita. Uma carta de número baixo também pode vencer.</div>
<div class="rodape"><span>{NOME_DO_JOGO}</span><span>{numero_pagina}</span></div></section>"""


def pagina(titulo, corpo, numero, classe=""):
    return (f'<section class="pagina {classe}"><h1>{titulo}</h1><div class="filete"></div>{corpo}'
            f'<div class="rodape"><span>{NOME_DO_JOGO}</span><span>{numero}</span></div></section>')


def passos(*itens):
    return '<ol class="passos">' + "".join(f"<li><b>{i}</b><span>{t}</span></li>" for i, t in enumerate(itens, 1)) + "</ol>"


# ---------------------------------------------------------------- Desenhos da mesa
# Vista de cima, em décimos de mm. Ângulos em graus, crescentes no sentido
# anti-horário da página: Ana embaixo (-90), Bruno à direita (0), Carla, Diego.
ANGULO = dict(zip(JOGADORES, (-90, 0, 90, 180)))


def ponto(cx, cy, rx, ry, graus):
    return cx + rx * cos(graus * pi / 180), cy - ry * sin(graus * pi / 180)


def arco(cx, cy, rx, ry, de, ate, cor=RED, larg=9, p=26):
    """Arco com ponta em `ate`; de < ate corre no sentido anti-horário."""
    assert ate > de
    pts = [ponto(cx, cy, rx, ry, de + (ate - de) * i / 40) for i in range(41)]
    corte = next(i for i in range(40, 0, -1) if hypot(pts[i][0] - pts[40][0], pts[i][1] - pts[40][1]) >= p)
    linha = "L".join(f"{x:.1f} {y:.1f}" for x, y in pts[:corte + 1])
    (bx, by), (x, y) = pts[corte], pts[40]
    d = hypot(x - bx, y - by)
    nx, ny = -(y - by) / d * p * .75, (x - bx) / d * p * .75
    return (f'<path d="M{linha}" fill="none" stroke="{cor}" stroke-width="{larg}"/>'
            f'<path d="M{x:.1f} {y:.1f}L{bx+nx:.1f} {by+ny:.1f}L{bx-nx:.1f} {by-ny:.1f}z" fill="{cor}"/>')


def texto(x, y, t, tam=38, cor=NAVY, ancora="middle", giro=0):
    g = f' transform="rotate({giro} {x} {y})"' if giro else ""
    return (f'<text x="{x}" y="{y}" text-anchor="{ancora}" font-family="Estreita" font-weight="700" '
            f'font-size="{tam}" fill="{cor}"{g}>{t}</text>')


def grande(fn, x, y, giro, esc):
    return f'<g transform="translate({x:.1f} {y:.1f}) rotate({giro}) scale({esc})">{fn(0, 0)}</g>'


def leque(x, y, giro, esc=4.2):
    """Mão de 3 cartas fechadas; giro 0 = jogador de baixo."""
    return (f'<g transform="translate({x:.1f} {y:.1f}) rotate({giro}) scale({esc})">'
            f'{verso(-11, 2, -14)}{verso(0, 0)}{verso(11, 2, 14)}</g>')


def monte(x, y, esc=4.6):
    return "".join(grande(verso, x + d, y - d, 0, esc) for d in (0, 5, 10))


def tampo(cx, cy, rx, ry):
    return (f'<rect x="{cx-rx}" y="{cy-ry}" width="{2*rx}" height="{2*ry}" rx="70" fill="{PAPER}" stroke="{NAVY}" stroke-width="7"/>')


def placa(x, y, nome, extra="", larg=190):
    alt = 92 if extra else 54
    s = f'<rect x="{x-larg/2}" y="{y-alt/2}" width="{larg}" height="{alt}" rx="14" fill="{NAVY}"/>'
    s += texto(x, y - (6 if extra else -14), nome, 40, CREAM)
    return s + (texto(x, y + 34, extra, 35, CREAM) if extra else "")


def desenho_preparacao():
    cx, cy, rx, ry = 620, 400, 370, 262
    s = tampo(cx, cy, rx, ry) + monte(cx - 4, cy - 14)
    s += texto(cx, cy + 82, f"Monte: {65 - 12} cartas")
    for j, a in ANGULO.items():
        x, y = ponto(cx, cy, rx - 62, ry - 58, a)
        s += leque(x, y, -(a + 90), 3.6)
        x, y = ponto(cx, cy, rx + 122, ry + 44, a)
        s += placa(x, y, j)
        s += arco(cx, cy, 212, 150, a + 24, a + 66)
    s += texto(1112, 640, "À direita de Ana", 36, RED) + texto(1112, 678, "está Bruno.", 36, RED)
    return svg("0 0 1240 760", s, "fig-preparacao")


def desenho_prioridade():
    cx, cy, rx, ry = 620, 262, 330, 172
    s = tampo(cx, cy, rx, ry)
    s += texto(cx, cy - 6, "Prioridade", 42) + texto(cx, cy + 36, "para a direita", 38)
    for i, (j, a) in enumerate(ANGULO.items(), 1):
        x, y = ponto(cx, cy, rx - 52, ry - 44, a)
        s += f'<circle cx="{x:.0f}" cy="{y:.0f}" r="33" fill="{RED}"/>' + texto(round(x), round(y) + 15, f"{i}º", 42, CREAM)
        x, y = ponto(cx, cy, rx + 150, ry + 54, a)
        s += placa(x, y, j, "escolheu" if i == 1 else "", 200)
        if i < 4:
            s += arco(cx, cy, 262, 122, a + 21, a + 68)
    return svg("0 0 1240 536", s, "fig-empates")


def desenho_queima():
    s = tampo(620, 200, 616, 194)
    s += monte(230, 118, 4.4) + texto(230, 222, "Monte", 40)
    s += grande(verso, 790, 98, 0, 4.4) + texto(850, 86, "Carta queimada:", 38, NAVY, "start") + texto(850, 128, "fechada, à sua frente", 38, NAVY, "start")
    s += leque(620, 326, 0, 4.4) + texto(745, 350, "Sua mão", 40, NAVY, "start")
    s += seta(690, 262, 758, 162, RED, 11, 32) + seta(300, 172, 515, 290, NAVY, 11, 32)
    for x, y, n, c in ((680, 196, 1, RED), (430, 196, 2, NAVY)):
        s += f'<circle cx="{x}" cy="{y}" r="27" fill="{c}" stroke="{CREAM}" stroke-width="4"/>' + texto(x, y + 13, n, 38, CREAM)
    return svg("0 0 1240 400", s, "fig-queima")


def desenho_conta(a, b, c):
    s = ""
    for x, rot, v, cor in ((0, "Pontos ganhos", a, NAVY), (440, "Queimadas", b, NAVY), (880, "Total", c, RED)):
        s += (f'<rect x="{x+4}" y="4" width="352" height="172" rx="24" fill="{CREAM}" stroke="{cor}" stroke-width="{14 if cor == RED else 6}"/>'
              + texto(x + 180, 58, rot, 40, NAVY) + texto(x + 180, 146, v, 88, cor))
    s += texto(400, 118, "−", 90, RED) + texto(840, 118, "=", 90, RED)
    return svg("0 0 1240 180", s, "fig-contagem")


def desenho_componentes():
    s = ""
    for i, p in enumerate((1, 3, 5)):
        x = 206 + i * 414
        qtd = sum(carta(f"{n:02d}")["points"] == p for n in range(1, 66))
        for d in (16, 8, 0):
            s += f'<rect x="{x-88+d}" y="{22-d}" width="170" height="238" rx="18" fill="{CREAM}" stroke="{NAVY}" stroke-width="6"/>'
        for i, cor in enumerate((RED, "#b9481f", "#c98a2b", NAVY)):
            s += f'<rect x="{x-85}" y="{90+i*14}" width="164" height="14.5" fill="{cor}"/>'
        s += f'<circle cx="{x-3}" cy="118" r="56" fill="{RED}" stroke="{CREAM}" stroke-width="7"/>' + texto(x - 3, 144, p, 78, CREAM)
        s += texto(x - 3, 222, "ponto" if p == 1 else "pontos", 40)
        s += texto(x, 316, f"{qtd} cartas", 48, RED)
    return svg("0 0 1240 330", s, "fig-componentes")


# ---------------------------------------------------------------- Páginas
def rotulo(chave):
    return ATRIBUTOS[chave]["label"].replace("máx.", "máxima")


def capa():
    leq = "".join(f'<img src="{carta_inteira(n, 760)}" alt="" style="transform:rotate({g}deg)">'
                  for n, g in (("01", -17), ("39", 0), ("59", 17)))
    return f"""<section class="pagina capa"><div class="fundo"><div class="topo">★★★<h1>{NOME_DO_JOGO}</h1></div>
<div class="faixa"><div class="sub">Manual do jogo</div></div><div class="cantos"></div>
<div class="leque">{leq}</div><div class="pe">65 carros produzidos no Brasil<br>2 a 6 jogadores</div></div></section>"""


def pagina_visao(n):
    indice = "".join(f"<li><span>{a}</span><b>{b}</b></li>" for a, b in (
        ("Anatomia da carta", 3), ("Preparação", 4), ("Turno", 5), ("Exemplo de turno", 6), ("Queima", 8),
        ("Empates", 9), ("Fim e pontuação", 10), ("Exemplo de contagem", 11), ("Dicas", 11), ("Resumo", 12)))
    return pagina("Visão geral", f"""
<p>Você joga com cartas de 65 carros produzidos no Brasil. Em cada rodada, todos comparam o mesmo atributo de suas cartas. O maior ou o menor número vence, conforme o sentido anunciado.</p>
<div class="nota"><b>Objetivo:</b> ter mais pontos ao final da partida.</div>
<h3 style="margin-top:5mm;font-size:18pt">Componentes</h3>
<p>Confira o conteúdo antes de jogar:</p>
<ul class="pontos"><li>65 cartas de carros</li><li>Este manual</li></ul>
<p style="margin:2.4mm 0 2.4mm">Cada carta vale 1, 3 ou 5 pontos. O baralho tem esta divisão:</p>
{desenho_componentes()}
<div class="nota junto">Uma carta pode ser forte em um atributo e fraca em outro. O valor em pontos não decide a rodada. Só o número do atributo anunciado decide.</div>
<h3 style="margin-top:4.6mm">Neste manual</h3><ul class="indice">{indice}</ul>""", n)


EXPLICA = {
    "power": "força do motor, em cv", "top_speed": "em km/h", "zero_to_100": "tempo de arrancada, em s",
    "fuel_economy": "distância por litro, em km/l", "trunk": "volume, em litros",
    "production_years": "tempo de fabricação", "weight_kg": "em kg", "price_brl_2026": "preço de novo, corrigido, em R$",
}


ALTURAS = (50, 205, 400, 595, 790)  # chamadas da anatomia, em décimos de mm


def pagina_anatomia(n):
    c = carta("53")
    e = 640 / 1024  # px da carta -> décimos de mm
    alvos = [((796, 240), ALTURAS[0]), ((170, 357), ALTURAS[1]), ((400, 961), ALTURAS[2]), ((967, 990), ALTURAS[3]), ((967, 1206), ALTURAS[4])]
    ch = [
        ("Nome", f"O carro desta carta: {c['name'].title().replace('Gte', 'GTE')}."),
        ("Ano", f"O ano do carro: {c['year']}. Serve também para definir quem começa."),
        ("Pontos", f"Quanto a carta vale para quem vence a rodada. Aqui, {pontos(c['points']).replace(' ', '&nbsp;')}."),
        ("Desempenho geral", "Nota que não se repete em nenhuma carta. Só serve para o desempate final."),
        ("Atributos", "Os 8 números que você compara com os dos outros jogadores."),
    ]
    s = blocos = ""
    for i, (((px, py), y), (t, d)) in enumerate(zip(alvos, ch), 1):
        x0, y0 = px * e, py * e
        s += (f'<path d="M{x0:.0f} {y0:.0f}H662L700 {y}H740" fill="none" stroke="#fff" stroke-width="13"/>'
              f'<path d="M{x0:.0f} {y0:.0f}H662L700 {y}H740" fill="none" stroke="{RED}" stroke-width="6"/>'
              f'<circle cx="{x0:.0f}" cy="{y0:.0f}" r="10" fill="{RED}" stroke="#fff" stroke-width="4"/>'
              f'<circle cx="762" cy="{y}" r="30" fill="{RED}"/>' + texto(762, y + 14, i, 42, CREAM))
        blocos += f'<div class="ch" style="top:{y/10-2.4}mm"><b>{t}</b>{d}</div>'
    atrs = "".join(f'<div>{picto(k)}<span><b>{ATRIBUTOS[k]["label"]}</b>{EXPLICA[k]}</span></div>' for k in JOGAVEIS)
    return pagina("Anatomia da carta", f"""<div class="anat"><img src="{carta_inteira('53')}" alt="Carta do Puma GTE">{svg("0 0 1240 960", s, "fig-anatomia")}{blocos}</div>
<h3>Os 8 atributos</h3><div class="atrs">{atrs}</div>
<p style="margin-top:3mm">As demais informações da carta são curiosidades. Não as use na comparação.</p>
<div class="nota junto"><b>Imagens:</b> as fotos são meramente ilustrativas e pertencem aos seus autores. Não temos nenhum direito sobre elas.</div>""", n)


def pagina_preparacao(n):
    anos = {j: carta(c)["year"] for j, c in SORTEIO.items()}
    primeiro = min(anos, key=anos.get)
    assert primeiro == "Ana" and len(set(anos.values())) == 4
    lista = f"Ana mostra {anos['Ana']}; " + "; ".join(f"{j}, {anos[j]}" for j in JOGADORES[1:])
    return pagina("Preparação da partida", passos(
        "<b>Embaralhe</b> as 65 cartas.",
        "<b>Defina quem começa.</b> Cada jogador compra 1 carta e mostra o ano. Quem tiver o carro mais antigo começa.",
        "<b>Devolva</b> essas cartas e embaralhe tudo de novo.",
        "<b>Dê 3 cartas</b> a cada jogador. Mantenha as suas em segredo.",
        "<b>Forme o monte</b> com o resto das cartas, fechado, no centro da mesa.",
    ) + f"""<div class="nota junto"><b>Exemplo:</b> {lista}. {primeiro} começa, com o {carta(SORTEIO[primeiro])["name"].title()}.</div>
<h3>Mesa com 4 jogadores</h3>{desenho_preparacao()}
<p style="margin-top:2mm">A vez passa sempre para a direita de quem está sentado: no sentido anti-horário, visto de cima.</p>""", n)


def nome(numero):
    especial = {"53": "Puma GTE", "57": "Gurgel BR-800", "39": "F-100", "59": "Dodge Charger R/T"}
    return especial.get(numero, carta(numero)["name"].title())


def pagina_exemplo(n):
    r = EXEMPLOS["turno"]
    j, v = r["jogadas"], r["vencedor"]
    ordem = sorted(JOGADORES, key=lambda x: -r["valores"][x])
    fila = ", ".join(br(r["valores"][x]) for x in ordem[1:3]) + f" e {br(r['valores'][ordem[3]])}"
    return pagina("Exemplo de um turno completo", f"""
<p>Ana, Bruno, Carla e Diego jogam. Eles estão sentados nessa ordem, para a direita. A&nbsp;vez é de {r["quem_escolheu"]}.</p>
<div style="height:2.6mm"></div>""" + passos(
        f"<b>Atributo:</b> {r['quem_escolheu']} anuncia “{rotulo(r['atributo']).lower()}”.",
        f"<b>Sentido:</b> {r['quem_deu_sentido']}, à direita de Ana, anuncia “{r['sentido']}”. O maior número vence.",
        "<b>Queima:</b> ninguém quer queimar.",
        "<b>Escolha:</b> cada um escolhe 1 carta em segredo. Todos revelam juntos.",
    ) + "<div class=\"alta\">" + mesa4(r) + "</div>" + passos(
        f"<b>Comparação:</b> {v} vence com {br(r['valores'][v])} km/h. Os outros têm {fila}.",
        f"<b>Pontos:</b> {v} recolhe as 4 cartas e soma {soma(r)}.",
        f"<b>Reposição:</b> cada um compra 1 carta e volta a ter 3. A vez passa para {r['quem_deu_sentido']}.",
    ).replace("<b>3</b>", "<b>7</b>").replace("<b>2</b>", "<b>6</b>").replace("<li><b>1</b>", "<li><b>5</b>")
      + f'<div class="nota junto"><b>Repare:</b> {v} soma também a própria carta. As 4 cartas jogadas valem para quem vence.</div>', n)


def seta_sentido(cima):
    return svg("0 0 50 60", seta(25, 58, 25, 2, RED, 13, 26) if cima else seta(25, 2, 25, 58, NAVY, 13, 26))


def pagina_baixo(n):
    r = EXEMPLOS["baixo"]
    v, q = r["vencedor"], r["quem_escolheu"]
    a, b = r["jogadas"][q], r["jogadas"][v]
    k = r["atributo"]
    va, vb = r["valores"][q], r["valores"][v]
    assert va > vb and r["pontos_das_cartas"][v] == 1
    quadro = lambda cima: (f'<div class="quadro"><h4>{seta_sentido(cima)}“{"Para cima" if cima else "Para baixo"}”: {"maior" if cima else "menor"} vence</h4><div class="duas">'
                           + jogada(q, a, k, cima) + jogada(v, b, k, not cima) + "</div></div>")
    return pagina("O sentido muda o vencedor", f"""
<p>Rodada seguinte. {q} tem um carro pesado e anuncia “{rotulo(k).lower()}”. {r["quem_deu_sentido"]}, à direita dele, anuncia “{r["sentido"]}”. Agora o menor número vence.</p>
{mesa4(r)}
<p>{v} vence com o carro mais leve: {valor(b, k)}. A carta dela vale só {pontos(1)}, mas ela recolhe {soma(r)}.</p>
<h3>As mesmas cartas, dois resultados</h3>
<div class="par">{quadro(True)}{quadro(False)}</div>""".replace("à direita dele", f"à direita de {q}"), n)


def pagina_queima(n):
    def bloco(chave, titulo):
        r, fora = EXEMPLOS[chave], QUEIMADAS_DOS_EXEMPLOS[chave]
        jog = "Diego"
        entra, perde, k = r["jogadas"][jog], carta(fora)["points"], r["atributo"]
        ganha = r["pontos"] if r["vencedor"] == jog else 0
        v = r["vencedor"]
        if ganha:
            fim = f"Diego vence e soma {ganha} pontos."
        else:
            fim = f"{v} vence com {valor(r['jogadas'][v], k)}. Diego não soma nada."
        saldo = ganha - perde
        return (f'<div class="quadro"><h4>{titulo}</h4><p style="line-height:1.28;height:9.4mm">{rotulo(k)}, “{r["sentido"]}”. {fim}</p><div class="duas" style="margin-top:1.6mm">'
                + jogada("Queima", fora, k, False, f"−{pontos(perde)}") + jogada("Compra e joga", entra, k, bool(ganha), "não vence")
                + f'</div><div class="conta">{ganha} − {perde} = {"+" if saldo > 0 else "−"}{abs(saldo)} pontos</div></div>')
    return pagina("Queima", f"""
<p>Queime para trocar uma carta ruim por outra do monte. Decida depois de ouvir o atributo e o sentido.</p>
<div style="height:2mm"></div>{desenho_queima()}<div style="height:2.4mm"></div>""" + passos(
        "<b>Ponha 1 carta</b> da mão, fechada, à sua frente. Não a mostre.",
        "<b>Compre 1 carta</b> do monte. Queime no máximo 1 carta por rodada.",
    ) + f"""<p>No final, você <b>perde</b> os pontos das suas queimadas. Sem cartas no monte, não há queima. Queimar também encurta a partida.</p>
<div class="par baixa" style="margin-top:2.4mm">{bloco("queima_boa", "Vale a pena")}{bloco("queima_cara", "Sai cara")}</div>""", n)


def pagina_empates(n):
    r, s = EXEMPLOS["empate"], EXEMPLOS["empate_escolheu"]
    e1, e2 = r["empatados"]
    k = r["atributo"]
    assert r["quem_escolheu"] not in r["empatados"] and s["vencedor"] == s["quem_escolheu"] == "Ana"
    return pagina("Empates", passos(
        "<b>Quem escolheu o atributo empatou?</b> Essa pessoa vence.",
        "<b>Não empatou?</b> Vence o empatado mais próximo, à direita de quem escolheu.",
    ) + f"""{desenho_prioridade()}
<h3 style="margin-top:2.6mm">Exemplo</h3><p>Ana anuncia “{rotulo(k).lower()}”. Bruno anuncia “{r["sentido"]}”.</p><div class="baixa">{mesa4(r)}</div>
<p>{e1} e {e2} empatam com {valor(r["jogadas"][e1], k)}. Ana não empatou. {r["vencedor"]} é a mais próxima à direita de Ana e vence: {soma(r)}.</p>
<div class="nota junto"><b>E se Ana empatar?</b> Ana joga o {nome(s["jogadas"]["Ana"])}, também com {valor(s["jogadas"]["Ana"], k)}. Ela empata com {s["empatados"][1]} e vence, porque escolheu o atributo.</div>""", n)


def pagina_fim(n):
    ns = range(2, 7)
    return pagina("Fim da partida e pontuação", f"""
<h3 style="margin-top:1mm">Quando acaba</h3><p>O fim começa quando o monte não dá para todos reporem.</p><div style="height:2mm"></div>""" + passos(
        "<b>Ninguém repõe.</b> Nem quem poderia comprar.",
        "<b>Joguem as cartas da mão.</b> Cada um tem 2 cartas: façam mais 2 rodadas.",
        "<b>Acabaram as cartas da mão?</b> A partida acaba.",
    ) + """<h3>Como contar</h3>""" + passos(
        "<b>Some</b> os pontos das cartas que você recolheu.",
        "<b>Revele</b> as cartas que você queimou.",
        "<b>Subtraia</b> os pontos das queimadas.",
    ) + f"""<div style="margin:5mm 0 3mm">{desenho_conta(*exemplo_conta())}</div>
<p>Este é o total de Diego no exemplo da página 11. Quem tiver o maior total vence.</p>
<div class="nota junto"><b>Empate no total:</b> vence quem queimou menos cartas. Ainda igual? Cada empatado mostra, entre as cartas que recolheu, a de maior Desempenho geral. O maior número vence.</div>
<h3>Quantas rodadas dura a partida</h3>
<table><thead><tr><th>Jogadores</th>{"".join(f"<th>{i}</th>" for i in ns)}</tr></thead>
<tbody><tr><th>Rodadas, sem queima</th>{"".join(f"<td>{rodadas_sem_queima(i)}</td>" for i in ns)}</tr></tbody></table>""", n, "folgada")


def exemplo_conta():
    p = partida(SEMENTE)
    return p["ganhos"]["Diego"], p["perdas"]["Diego"], p["total"]["Diego"]


def pagina_contagem(n):
    p = partida(SEMENTE)
    g, d, t = p["ganhos"], p["perdas"], p["total"]
    lider, campeao = max(g, key=g.get), max(t, key=t.get)
    assert (lider, campeao) == ("Diego", "Carla")
    linha = lambda rot, m, pre="", cl="": f'<tr{cl}><th>{rot}</th>' + "".join(f"<td>{pre if m[j] else ''}{m[j]}</td>" for j in JOGADORES) + "</tr>"
    q = p["queimadas"][lider]
    cartas = "".join(jogada("Queimada", c, None, False, f"−{pontos(carta(c)['points'])}") for c in q)
    c1 = p["queimadas"][campeao][0]
    cartas_l = "".join(f'<li>{nome(c)}: −{pontos(carta(c)["points"])}</li>' for c in q)
    return pagina("Exemplo de contagem", f"""
<p>A partida acabou. {lider} recolheu mais pontos e parece vencer. Então todos revelam as queimadas.</p>
<table style="margin-top:3mm"><thead><tr><th></th>{"".join(f"<th>{j}</th>" for j in JOGADORES)}</tr></thead><tbody>
{linha("Pontos ganhos", g)}{linha("Queimadas", d, "−")}{linha("Total", t, "", ' class="fim"').replace(f"<td>{t[campeao]}</td>", f"<td>★ {t[campeao]}</td>")}</tbody></table>
<div style="display:grid;grid-template-columns:60mm 1fr;gap:5mm;margin-top:3.6mm;align-items:center"><div class="duas" style="gap:3mm">{cartas}</div>
<div><p>{lider} queimou 2 cartas de 5 pontos:</p><ul class="pontos">{cartas_l}</ul>
<p>O total dele cai de {g[lider]} para {t[lider]}.</p><p><b>{campeao} vence com {t[campeao]} pontos.</b> Ela só queimou o {nome(c1)}, de {pontos(carta(c1)["points"])}.</p></div></div>
<h3 style="font-size:18pt;margin-top:6mm">Dicas para a primeira partida</h3>""".replace("O total dele", f"O total de {lider}").replace("Ela só", f"{campeao} só") + passos(
        "Pense nos dois sentidos antes de anunciar um atributo.",
        "Procure números muito altos ou muito baixos na sua mão.",
        "Prefira queimar cartas de 1 ponto. As de 5 custam caro.",
        "Evite jogar cartas de 5 pontos sem chance. Quem vence fica com elas.",
    ), n)


RESUMO = [
    "O jogador da vez anuncia um atributo.",
    "O vizinho da direita anuncia “para cima” (maior vence) ou “para baixo” (menor vence).",
    "Opcional: ponha 1 carta fechada à sua frente e compre outra. Máximo de 1 por rodada.",
    "Todos escolhem 1 carta em segredo e revelam juntos.",
    "Vence o maior ou o menor número, conforme o sentido.",
    "O vencedor recolhe as cartas jogadas e soma os pontos.",
    "Todos compram até ter 3 cartas. A vez passa para a direita.",
]


def pagina_resumo(n):
    linhas = "".join(f'<div class="mini">{re.sub("<text.*?</text>", "", medalhao(i))}<p><b>{i+1}. {e[0].split(" (")[0]}.</b> {t}</p></div>'
                     for i, (e, t) in enumerate(zip(ETAPAS, RESUMO)))
    return pagina("Resumo para a mesa", f"""
<p><b>Preparação:</b> cada um compra 1 carta; o ano mais antigo começa. Reembaralhe tudo. Dê 3 cartas a cada jogador. O resto forma o monte.</p>
<div style="height:2.4mm"></div>{linhas}
<div class="par" style="margin-top:3mm;gap:3mm">
<div class="quadro"><b class="t">Empate</b>Vence quem escolheu o atributo, se empatou. Senão, vence o empatado mais próximo à direita de quem escolheu.</div>
<div class="quadro"><b class="t">Queima</b>Sem cartas no monte, não há queima. No final, subtraia os pontos das suas queimadas.</div>
<div class="quadro"><b class="t">Fim</b>O monte não dá para todos? Ninguém repõe. Joguem as cartas da mão e contem os pontos.</div>
<div class="quadro"><b class="t">Total</b>Pontos ganhos − queimadas = total. O maior total vence. Empate: menos queimadas; depois, a carta recolhida de maior Desempenho geral.</div></div>""", n, "resumo")


# ---------------------------------------------------------------- Markdown
FIGURAS = {
    "componentes": "Três pilhas de cartas: 30 de 1 ponto, 20 de 3 pontos e 15 de 5 pontos",
    "anatomia": "Carta do Puma GTE com quatro chamadas: nome, ano, pontos e atributos",
    "preparacao": "Mesa vista de cima: Ana embaixo, Bruno à direita, Carla em cima e Diego à esquerda; a vez corre no sentido anti-horário",
    "queima": "A carta queimada vai fechada para a frente do jogador; outra carta vem do monte para a mão",
    "empates": "Prioridade para a direita: Ana, que escolheu o atributo, depois Bruno, Carla e Diego",
    "contagem": "Pontos ganhos menos queimadas é igual ao total",
}
VAZIAS = {"img", "br", "meta"}


class No:
    def __init__(self, tag="", attrs=()):
        self.tag, self.attrs, self.filhos = tag, dict(attrs), []
        self.classes = (self.attrs.get("class") or "").split()

    def texto(self):
        """Conteúdo em uma linha, com negrito em Markdown."""
        s = ""
        for f in self.filhos:
            if isinstance(f, str):
                s += f
            elif f.tag != "svg":
                miolo = f.texto()
                s += f"**{miolo}**" if f.tag == "b" and miolo else " " if f.tag == "br" else miolo
        return re.sub(r"\s+", " ", s.replace("\xa0", " ")).strip() if self.tag not in ("b", "span", "small") else s.replace("\xa0", " ")

    def achar(self, classe):
        for f in self.filhos:
            if isinstance(f, No):
                if classe in f.classes:
                    yield f
                else:
                    yield from f.achar(classe)


class Arvore(HTMLParser):
    def __init__(self, fonte):
        super().__init__()
        self.pilha = [No()]
        self.feed(fonte)
        assert len(self.pilha) == 1, "marcação sem fechar"
        self.raiz = self.pilha[0]

    def handle_starttag(self, tag, attrs):
        no = No(tag, attrs)
        self.pilha[-1].filhos.append(no)
        if tag not in VAZIAS:
            self.pilha.append(no)

    def handle_startendtag(self, tag, attrs):
        self.pilha[-1].filhos.append(No(tag, attrs))

    def handle_endtag(self, tag):
        assert self.pilha.pop().tag == tag, tag

    def handle_data(self, dado):
        self.pilha[-1].filhos.append(dado)


def ancora(titulo):
    return re.sub(r"[^\w\- ]", "", titulo.lower()).replace(" ", "-")


def tabela_md(linhas):
    cab, *resto = linhas
    linha = lambda c: "| " + " | ".join(c) + " |"
    return "\n".join([linha(cab), "|" + " --- |" * len(cab), *map(linha, resto)])


def cartas_md(no):
    """Cartas lado a lado viram uma tabela."""
    linhas = []
    for j in no.achar("jogada"):
        um = lambda c: next(j.achar(c)).texto()
        selo = um("selo")
        linhas.append([um("jog"), um("nome"), um("ano"), um("val"), um("pts"), f"**{selo}**" if "★" in selo else selo or "–"])
        atributo = um("atr")
    if atributo == "Pontos da carta":
        return tabela_md([["Situação", "Carta", "Ano", "Desconto"]] + [l[:3] + l[5:] for l in linhas])
    papel = "Jogador" if linhas[0][0] in JOGADORES else "Ação"
    return tabela_md([[papel, "Carta", "Ano", atributo, "Pontos", "Resultado"]] + linhas)


def blocos_md(no, titulos):
    for f in no.filhos:
        if not isinstance(f, No):
            continue
        c = f.classes
        fig = next((x[4:] for x in c if x.startswith("fig-")), None)
        if fig:
            yield f"![{FIGURAS[fig]}](img/{fig}.svg)"
        elif f.tag == "svg" or f.tag == "img" or "rodape" in c or "filete" in c:
            continue
        elif f.tag in ("h1", "h3", "h4"):
            yield {"h1": "## ", "h3": "### ", "h4": "#### "}[f.tag] + f.texto()
        elif f.tag == "p":
            yield f.texto()
        elif "nota" in c:
            yield "> " + f.texto()
        elif "conta" in c:
            yield f"Saldo: **{f.texto()}**"
        elif "indice" in c:
            linhas = []
            for li in f.filhos:
                rotulo_, pag = (x.texto() for x in li.filhos)
                linhas.append(f"- [{rotulo_}](#{ancora('Dicas para a primeira partida' if rotulo_ == 'Dicas' else titulos[int(pag)])})")
            yield "\n".join(linhas)
        elif f.tag == "ol":
            yield "\n".join(f"{li.filhos[0].texto()}. {li.filhos[1].texto()}" for li in f.filhos)
        elif f.tag == "ul":
            yield "\n".join(f"- {li.texto()}" for li in f.filhos)
        elif f.tag == "table":
            linhas = [[cel.texto() for cel in tr.filhos] for parte in f.filhos if isinstance(parte, No) for tr in parte.filhos if isinstance(tr, No)]
            yield tabela_md(linhas)
        elif "mesa4" in c or "duas" in c:
            yield cartas_md(f)
        elif "fluxo" in c:
            linhas = []
            for e in f.achar("etapa"):
                corpo = e.filhos[-1]
                quem = next(corpo.achar("quem")).texto()
                titulo = corpo.filhos[0].filhos[0]
                linhas.append(f"{titulo} ({quem.lower()})**: {corpo.filhos[1].texto()}".replace(". ", ". **", 1).replace(" (opcional) (", " (opcional; "))
            yield "\n".join(linhas)
            yield "Na próxima rodada, a vez é do vizinho da direita."
        elif "mini" in c:
            n, _, resto = f.texto().removeprefix("**").partition(". ")
            yield f"{n}. **{resto}"
        elif "ch" in c:
            yield "@" + f"**{f.filhos[0].texto()}:** " + "".join(x if isinstance(x, str) else x.texto() for x in f.filhos[1:]).replace("\xa0", " ").strip()
        elif "atrs" in c:
            yield tabela_md([["Atributo", "O que mostra"]] + [[d.filhos[1].filhos[0].texto(), "".join(d.filhos[1].filhos[1:])] for d in f.filhos])
        elif "quadro" in c and f.filhos[0].tag == "b":  # resumo
            yield f"**{f.filhos[0].texto()}:** " + "".join(x for x in f.filhos[1:]).strip()
        else:
            yield from blocos_md(f, titulos)


def gravar_markdown(paginas):
    pasta = SAIDA / "img"
    pasta.mkdir(exist_ok=True)
    titulos = {n: Arvore(re.search(r"<h1>.*?</h1>", p)[0]).raiz.filhos[0].texto() for n, p in enumerate(paginas, 1)}
    partes = [f"<!-- Gerado por scripts/gerar_manual.py. Edite os textos no script. -->", f"# {NOME_DO_JOGO}", "Manual do jogo",
              Arvore(re.search(r'<div class="pe">.*?</div>', paginas[0])[0].replace("<br>", ". ")).raiz.filhos[0].texto() + "."]
    for p in paginas[1:]:
        for fig, corpo in re.findall(r'<svg class="fig-(\w+)"(.*?</svg>)', p, re.S):
            (x, y, w, h) = map(int, re.search(r'viewBox="([^"]+)"', corpo)[1].split())
            fundo = f'<rect x="-40" y="-30" width="{w+80}" height="{h+60}" rx="24" fill="#fff"/>'
            if fig == "anatomia":
                fundo += f'<image href="{carta_inteira("53", 640)}" width="640" height="960"/>'
                for i, t in enumerate(("Nome", "Ano", "Pontos", "Desempenho geral", "Atributos")):
                    fundo += texto(812, ALTURAS[i] + 14, t, 42, RED, "start")
            corpo = re.sub(r'viewBox="[^"]+"', f'viewBox="-40 -30 {w+80} {h+60}" width="720"', corpo).replace(">", ">" + fundo, 1)
            corpo = corpo.replace('font-family="Estreita"', "font-family=\"'PT Sans Narrow','Arial Narrow',Arial,sans-serif\"")
            (pasta / f"{fig}.svg").write_text("<svg" + corpo.replace("><", ">\n<") + "\n", encoding="utf-8")
        chamadas = 0
        for b in blocos_md(Arvore(p).raiz, titulos):
            if b.startswith("@"):
                chamadas += 1
                b = f"{chamadas}. {b[1:]}"
            # Itens numerados soltos continuam a mesma lista.
            junta = re.match(r"\d\. ", b) and re.match(r"\d\. ", partes[-1]) and int(b[0]) == int(partes[-1].splitlines()[-1][0]) + 1
            if junta:
                partes[-1] += "\n" + b
            else:
                partes.append(b)
    link = lambda n: f"[{titulos[int(n)]}](#{ancora(titulos[int(n)])})"
    md = "\n\n".join(partes) + "\n"
    md = re.sub(r"Veja a página (\d+)", lambda m: "Veja " + link(m[1]), md)
    md = re.sub(r"no exemplo da página (\d+)", lambda m: "no " + link(m[1]), md)
    assert "página" not in md and "<" not in md.split("-->", 1)[1], "sobrou referência de página ou HTML"
    alvo = SAIDA / "manual.md"
    alvo.write_text(md, encoding="utf-8")
    return alvo


# Confere, no próprio navegador, se algo vaza da página, do cartão ou invade o rodapé.
CONFERE = """<script>
document.fonts.ready.then(()=>{const e=[];
document.querySelectorAll('.pagina').forEach((p,i)=>{const r=p.getBoundingClientRect(),f=p.querySelector('.rodape');
const lim=f?f.getBoundingClientRect().top:r.bottom;let base=0;
p.querySelectorAll('*').forEach(x=>{if(f&&(x===f||f.contains(x))||x.closest('.leque')||x.closest('svg')&&x.tagName!=='svg')return;
const b=x.getBoundingClientRect();if(!b.width)return;base=Math.max(base,b.bottom);
if(b.bottom>lim-4||b.right>r.right-20||b.left<r.left+20)e.push(`p${i+1} ${x.tagName}.${x.className.baseVal??x.className} fora: ${(b.bottom-lim).toFixed(0)}`);
if(x.matches('.carta,.carta *,.quadro,.quadro h4,td,th,.jog,.selo,.quem,.ch')&&x.tagName!=='svg'&&(x.scrollWidth>x.clientWidth+1&&x.clientWidth))e.push(`p${i+1} ${x.className||x.tagName} corta "${x.textContent.trim().slice(0,30)}"`);
const fs=parseFloat(getComputedStyle(x).fontSize)*.75;if(x.childNodes.length&&[...x.childNodes].some(n=>n.nodeType===3&&n.data.trim())&&fs<9.49)e.push(`p${i+1} fonte ${fs}`)});
p.querySelectorAll('svg text').forEach(x=>{const m=x.getBBox(),v=x.ownerSVGElement.viewBox.baseVal;const k=x.getScreenCTM();const h=parseFloat(x.getAttribute('font-size'))*Math.hypot(k.a,k.b)*.75;
if(h<9.4)e.push(`p${i+1} texto svg ${h.toFixed(1)}pt "${x.textContent}"`);
if(!x.getAttribute('transform')&&(m.x<v.x||m.x+m.width>v.x+v.width||m.y+m.height>v.y+v.height+12))e.push(`p${i+1} svg corta "${x.textContent}"`)});
e.push(`p${i+1} folga ${((lim-base)/3.7795).toFixed(1)}mm`)});
document.body.innerHTML='<pre id="r">'+e.join('\\n').replace(/</g,'&lt;')+'</pre>'})</script>"""


def chrome(*args):
    perfil = tempfile.mkdtemp(prefix="manual-chrome-")
    try:
        r = subprocess.run(["google-chrome", "--headless", "--disable-gpu", "--no-first-run",
                            "--disable-background-networking", "--disable-component-update", "--disable-sync",
                            "--disable-extensions", f"--user-data-dir={perfil}", *args],
                           capture_output=True, text=True, timeout=90)
    finally:
        shutil.rmtree(perfil, ignore_errors=True)
    if r.returncode:
        sys.exit(r.stderr)
    return r.stdout


def main():
    SAIDA.mkdir(exist_ok=True)
    paginas = [capa(), pagina_visao(2), pagina_anatomia(3), pagina_preparacao(4), pagina_turno(5), pagina_exemplo(6),
               pagina_baixo(7), pagina_queima(8), pagina_empates(9), pagina_fim(10), pagina_contagem(11), pagina_resumo(12)]
    doc = (f'<!DOCTYPE html><html lang="pt-BR"><head><meta charset="utf-8"><title>{NOME_DO_JOGO} – Manual do jogo</title>'
           f"<style>{fontes_css()}{CSS}</style></head><body>{''.join(paginas)}</body></html>")
    alvo, pdf = SAIDA / "manual.html", SAIDA / "manual.pdf"
    alvo.write_text(doc, encoding="utf-8")
    chrome("--no-pdf-header-footer", f"--print-to-pdf={pdf}", alvo.as_uri())
    md = gravar_markdown(paginas)
    print(alvo, pdf, md, sep="\n")
    if "--conferir" in sys.argv:
        with tempfile.TemporaryDirectory() as tmp:
            teste = Path(tmp) / "confere.html"
            teste.write_text(doc.replace("</body>", CONFERE + "</body>"), encoding="utf-8")
            saida = chrome("--virtual-time-budget=8000", "--window-size=900,1200", "--dump-dom", teste.as_uri())
        print(html.unescape(re.search(r'<pre id="r">(.*?)</pre>', saida, re.S)[1]))


if __name__ == "__main__":
    main()
