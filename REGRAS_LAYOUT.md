# Regras de layout das cartas

Cada carta tem 1024 × 1536 px. As coordenadas partem do canto superior esquerdo, na ordem esquerda, topo, direita, base. O [gerador das cartas](scripts/render_molduras.py) aplica estas regras às 65 cartas.

## Onde fica cada coisa

| Caminho | Conteúdo |
|---|---|
| `cards/NN.json` | Dados de cada carta |
| `attributes.json` | Nome e unidade de cada atributo |
| `images/photos/NN.jpg` | Fotos em uso, uma por carta |
| `images/templates/initial.png` | Arte de base: textura da borda, faixa e ícones |
| `images/templates/current.png` | Template em branco, com o layout atual |
| `images/cards/NN.png` | Cartas prontas |
| `assets/fonts/*.zip` | Fontes, lidas direto dos pacotes |
| `preview3/` | Testes e comparativos, fora do Git |

## Como gerar

| Tarefa | Comando |
|---|---|
| Conferir os dados | `python3 scripts/validate_cards.py` |
| Gerar todas as cartas | `python3 scripts/render_molduras.py` |
| Gerar algumas cartas | `python3 scripts/render_molduras.py 1 4 14` |
| Refazer o template em branco | `python3 scripts/render_molduras.py --template` |
| Refazer o manual | `python3 scripts/gerar_manual.py --conferir` |
| Testar as fontes no nome, no ano e na versão | `python3 scripts/previa_fontes.py 3` |

- Mudou um dado ou uma foto: gere de novo a carta e o manual, que mostra cartas prontas.
- Mudou o layout ou uma fonte: teste em `preview3/`, aprove e só então gere as 65 cartas, o template e o manual.

## Cores

| Cor | Código | Uso |
|---|---|---|
| Azul-marinho | `#061b26` | Fundo, nome do jogo, nome do carro e versão |
| Azul do texto | `#182c34` | Valores da faixa e unidades |
| Creme | `#fbefda` | Textos sobre fundo escuro, etiqueta e borda da foto |
| Papel | `#f1ddba` | Fundo dos dados da tabela |
| Vermelho | `#8e2118` | Selo, ano, dados e cantoneiras |
| Ferrugem | `#b9481f` | Segunda listra |
| Ocre | `#c98a2b` | Terceira listra |
| Filete | `#c4a87f` | Contornos finos |

## Cabeçalho

| Elemento | Posição | Regra |
|---|---|---|
| Fundo | `(32, 30, 992, 352)` | Papel creme liso. |
| Número da carta | centro em `(118, 76)` | PT Sans Narrow Bold, creme, sobre a aba azul-marinho. Formato `#04/65`. |
| Nome do jogo | centro em `(512, 68)` | "Lendas de Garagem" em Kelvinized, azul-marinho, até 480 × 56 px, com uma estrela vermelha de cada lado e um fio embaixo. A fonte só tem um peso: o script afina os traços para tirar o negrito (`AFINA`). |
| Década (`decade`) | centro em `x = 898`; "ANOS" em `y = 57`, número em `y = 119` | Hightop, creme, sobre o selo vermelho. "ANOS" com 21 px de altura e número com 58 px. |
| Nome do carro (`name`) | `(54, 138, 800, 254)` | Super Retro Italic M54, azul-marinho, à esquerda e apoiado na base. Se não couber nos 746 px, a letra estreita até 62% e só depois perde altura. |
| Ano (`year`) | `(54, 268, 272, 346)` | Super Retro Italic M54, vermelho, à esquerda. |
| Listras | `(306, 268, 992, 352)` | Vermelho, ferrugem, ocre e azul-marinho, 21 px cada, com corte inclinado ao lado do ano. |
| Versão (`version`) | borda direita em `x = 968`, `y` de 280 a 338 | Super Retro Italic M54, azul-marinho, com maiúsculas de 32 px, em etiqueta creme com contorno. A largura acompanha o texto, até 330 px. Sem versão, sem etiqueta. |

A Super Retro só tem maiúsculas: "GSi" sai como "GSI". O script desenha os caracteres que faltam nela (`/`, `Ã`, `É`, `Ê` e `Í`). Ela também não tem vírgula nem `$`, então não serve para os dados.

## Foto

A foto ocupa `(54, 372, 970, 839)`, com borda creme de 9 px nas laterais e 8 px em cima e embaixo, e cantoneiras vermelhas de 46 px.

- **Arquivo:** `images/photos/NN.jpg`, na proporção 960 × 490, já recortado. Prefira pelo menos 916 px de largura, o tamanho da janela.
- **Enquadramento:** carro inteiro, de frente em três quartos. Evite traseira, perfil e partes cortadas.
- **Modelo:** confira se a geração e a versão batem com a carta. Um Monza Classic, por exemplo, não serve para o SL/E.
- **Cenário:** limpo, sem logotipo de loja nem marca-d'água. Se o carro é bom e o cenário não, troque o fundo por um estúdio liso com sombra no piso.
- **Direitos:** as fotos são meramente ilustrativas e não temos direito sobre elas. O manual traz esse aviso. Para vender ou publicar o jogo, é preciso ter licença ou arte própria.

### Placas

Placa com logotipo de revista ou loja vira a placa preta de veículo de coleção (Resolução Contran 969/2022, Anexo I, Figura 8). O número é fictício e não se repete: `BRA`, um algarismo, `S` e o final do ano da carta, como `BRA2S76`. Fotos sem placa, ou com placa de outro tipo, podem ficar como estão.

Para trocar a placa de uma foto nova, marque os quatro cantos em `PLACAS`, no [script das placas](scripts/trocar_placas.py), e execute `python3 scripts/trocar_placas.py NN`. Informe sempre o número da carta. O script parte da foto sem a troca, em `reference_images/antes_da_placa`, e não funciona sem essa pasta.

## Painel

| Elemento | Posição | Regra |
|---|---|---|
| Faixa Motor / Lançamento / Tração | `(61, 857, 965, 944)`; textos em `x = 185`, `474` e `792` | Títulos em Racing Sans One, azul-marinho, os três do mesmo tamanho e com base em `y = 889`. Valores em Barlow Condensed Regular, com maiúsculas de 24 px e base em `y = 926`. Se o valor não couber, usa 20 px; depois, 17 px em mais de uma linha. |
| Pontos de vitória | `(57, 960, 502, 1020)` | PT Sans Narrow Bold, creme, em caixa vermelha. |
| Desempenho geral | `(522, 960, 967, 1020)` | PT Sans Narrow Bold, creme, em caixa só com contorno. |
| Títulos da tabela | `x = 175`; 8 linhas de 44 px, a primeira centrada em `y = 1052` | Racing Sans One, creme, com maiúsculas de 20 px. |
| Dados da tabela | centro em `x = 756`, nas mesmas linhas | Barlow Condensed Bold, vermelho, com algarismos de 26 px. A unidade usa a mesma fonte e o mesmo tamanho; só muda a cor. |
| Você sabia? | etiqueta em `(59, 1397, 213, 1436)`; texto a partir de `(233, 1395)` | Etiqueta em PT Sans Narrow Bold e texto em PT Sans Narrow Regular. O texto começa em 27 px e diminui até caber em 711 × 88 px. |

Ordem da tabela: potência, velocidade máxima, 0-100 km/h, consumo, porta-malas, anos em produção, peso e preço em 2026.

Os números aparecem como estão no JSON, com vírgula decimal e ponto de milhar: `8.0` sai como "8,0" e `8` sai como "8". Dado sem fonte sai como "N/D".

## Fontes

As constantes ficam no início do [gerador das cartas](scripts/render_molduras.py).

| Constante | Fonte | Pacote | Uso comercial |
|---|---|---|---|
| `JOGO` | Kelvinized | `kelvinized.zip` | Pago |
| `DECADA` | Hightop Demo | `hightop.zip` | Proibido sem licença paga |
| `TITULO` | Super Retro Italic M54 | `super_retro_m54.zip` | Exige doação ou licença |
| `ROTULO` | Racing Sans One | `racing_sans_one.zip` | Livre (OFL) |
| `VALOR` e `DADO` | Barlow Condensed Regular e Bold | `barlow_condensed.zip` | Livre (OFL) |
| — | PT Sans Narrow | instalada no sistema | Livre (OFL) |

Resolva as licenças pagas antes de imprimir o jogo para venda.
