#!/usr/bin/env python3
"""Calcula points (1, 3 ou 5) de cada carta a partir da média dos atributos jogáveis.

Uso: python3 scripts/calcular_pontos.py [--dry-run]
Com --dry-run, só mostra o resultado, sem gravar.

1. Cada atributo de playable_attributes (game_config.json) vira uma nota de 0 a 100 pela posição
   do carro no baralho; empates dividem a posição. O sentido vem de "wins" em attributes.json.
2. A média é simples, só com os atributos preenchidos. score não entra.
3. Em cada grupo de 13 cartas (pela ordem dos números), as 3 maiores médias valem 5 pontos,
   as 4 seguintes valem 3 e as outras 6 valem 1.
4. Por fim, points_swaps (game_config.json) troca os pontos entre pares de cartas do mesmo grupo,
   por escolha editorial.
Os pontos são relativos: rode de novo sempre que um atributo jogável mudar.
"""
import json
import re
import sys
from pathlib import Path

from calcular_score import grades
from validate_cards import ND, validate

ROOT = Path(__file__).resolve().parent.parent
GROUPS = ["Volkswagen", "Chevrolet (GM)", "Ford", "Fiat", "Diversos"]  # na ordem dos números
TIERS = [(5, 3), (3, 4), (1, 6)]  # (pontos, quantidade de cartas em cada grupo)
MIN_ATTRIBUTES = 4


def main():
    if set(sys.argv[1:]) - {"--dry-run"}:
        sys.exit(__doc__)
    attributes = json.loads((ROOT / "attributes.json").read_text(encoding="utf-8"))
    config = json.loads((ROOT / "game_config.json").read_text(encoding="utf-8"))
    playable = config["playable_attributes"]
    paths = sorted((ROOT / "cards").glob("*.json"))
    texts = {p.name: p.read_text(encoding="utf-8") for p in paths}
    cards = {name: json.loads(text) for name, text in texts.items()}

    problems = []
    size = sum(count for _, count in TIERS)
    expected = [f"{i:02d}.json" for i in range(1, size * len(GROUPS) + 1)]
    if list(cards) != expected:
        problems.append(f"há {len(cards)} cartas; o baralho deve ter {len(expected)}, de 01 a {len(expected)}, sem vagas")
    for name, card in cards.items():
        problems += [f"{name}: {error}" for error in validate(card, list(attributes))[0]]
    if problems:
        sys.exit("Nada foi gravado:\n" + "\n".join(problems))
    missing = {n: [k for k in playable if c["stats"][k] == ND] for n, c in cards.items()}
    few = [n for n in cards if len(playable) - len(missing[n]) < MIN_ATTRIBUTES]
    if few:
        sys.exit(f"Nada foi gravado: menos de {MIN_ATTRIBUTES} atributos em {', '.join(few)}")

    table = [grades(cards, key, attributes[key]["wins"]) for key in playable]
    means = {}
    for name in cards:
        known = [grade[name] for grade in table if name in grade]
        means[name] = 100 * sum(known) / len(known)
    by_name = {card["name"]: name for name, card in cards.items()}
    swaps = config.get("points_swaps", [])
    for pair in swaps:
        if len(pair) != 2 or any(n not in by_name for n in pair):
            sys.exit(f"Nada foi gravado: troca inválida em points_swaps: {pair}")
        if len({expected.index(by_name[n]) // size for n in pair}) != 1:
            sys.exit(f"Nada foi gravado: a troca {pair} mistura grupos diferentes")
    values = [points for points, count in TIERS for _ in range(count)]
    points = {}
    for i, group in enumerate(GROUPS):
        order = sorted(expected[i * size:(i + 1) * size], key=lambda name: (-means[name], name))
        points.update(zip(order, values))
        print(f"\n{group}\nPos  Nº  Carta                  Média  Pontos")
        for position, name in enumerate(order, 1):
            note = f"  falta {', '.join(missing[name])}" if missing[name] else ""
            print(f"{position:3d}  {name[:2]}  {cards[name]['name']:<21} {means[name]:6.2f}  {points[name]}{note}")
        for a, b in zip(order, order[1:]):
            if points[a] != points[b] and abs(means[a] - means[b]) < 1e-9:
                print(f"AVISO: {a} e {b} empatam na média, mas ficam em faixas diferentes (ordem do número)")

    for a, b in swaps:
        first, second = by_name[a], by_name[b]
        points[first], points[second] = points[second], points[first]
        print(f"Troca editorial: {a} fica com {points[first]} e {b} com {points[second]}")

    if "--dry-run" in sys.argv[1:]:
        print("Simulação: nada foi gravado")
        return
    updated = {}
    for name, text in texts.items():
        updated[name], count = re.subn(r'(?m)^(    "points": )[^,\n]*,$', rf"\g<1>{points[name]},", text)
        if count != 1 or json.loads(updated[name]) != {**cards[name], "points": points[name]}:
            sys.exit(f"Nada foi gravado: campo points fora do formato em {name}")
    for name, text in updated.items():
        (ROOT / "cards" / name).write_text(text, encoding="utf-8")
    print(f"{len(updated)} carta(s) gravada(s)")


if __name__ == "__main__":
    main()
