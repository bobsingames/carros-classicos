#!/usr/bin/env python3
"""Calcula stats.score ("Desempenho geral"): o quanto cada carro é bom em relação ao baralho.

Uso: python3 scripts/calcular_score.py [--check]
Com --check, só confere se os valores gravados estão atualizados.

1. Cada atributo vira uma nota de 0 a 1 pela posição do carro no baralho (empates dividem a
   posição). Assim, um preço em reais e um tempo em segundos pesam na mesma escala.
2. A nota do carro é a média ponderada pelos pesos abaixo. Atributo N/D sai da conta e o peso
   dele é redistribuído entre os demais, sem punir nem premiar a carta.
3. O resultado é esticado para a faixa de LOW (pior carta) a HIGH (melhor carta).
4. Não há empates: cartas que se igualariam descem o mínimo para ficarem distintas.
   A ordem das médias nunca muda.
A robustez vem de robustez.json (nota editorial de 1 a 5, editável) e entra direto como 0 a 1.
Peso não entra: já influencia aceleração e consumo, e contaria duas vezes.
O score é relativo: rode de novo sempre que uma carta ou um peso mudar.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WEIGHTS = {
    "zero_to_100": 15, "power": 10, "top_speed": 10,  # desempenho: 35
    "fuel_economy": 10, "trunk": 10,                  # uso diário: 20
    "robustness": 20, "production_years": 20,         # resistência e aceitação: 40
    "price_brl_2026": 5,                              # valor: 5
}
LOW, HIGH = 10, 100


def grades(cards, key, wins):
    """Nota de 0 (pior) a 1 (melhor) de cada carta que tem o atributo."""
    values = {name: c["stats"][key] for name, c in cards.items() if c["stats"][key] != "N/D"}
    result = {}
    for name, value in values.items():
        less = sum(v < value for v in values.values())
        equal = sum(v == value for v in values.values()) - 1
        grade = (less + equal / 2) / (len(values) - 1)
        result[name] = grade if wins == "higher" else 1 - grade
    return result


def robustness(cards):
    notes = json.loads((ROOT / "robustez.json").read_text(encoding="utf-8"))
    result = {name: notes[Path(name).stem]["nota"] for name in cards}
    invalid = [name for name, note in result.items() if note not in (1, 2, 3, 4, 5)]
    if invalid:
        sys.exit(f"robustez.json: nota deve ser de 1 a 5 em {', '.join(invalid)}")
    return {name: (note - 1) / 4 for name, note in result.items()}


def scores(cards, attributes):
    table = {key: grades(cards, key, attributes[key]["wins"]) for key in WEIGHTS if key != "robustness"}
    table["robustness"] = robustness(cards)
    raw = {}
    for name in cards:
        known = [key for key in WEIGHTS if name in table[key]]
        raw[name] = sum(WEIGHTS[k] * table[k][name] for k in known) / sum(WEIGHTS[k] for k in known)
    low, high = min(raw.values()), max(raw.values())
    order = sorted(raw, key=lambda name: (-raw[name], name))
    result, ceiling = {}, HIGH
    for position, name in enumerate(order):
        ideal = round(LOW + (HIGH - LOW) * (raw[name] - low) / (high - low))
        floor = LOW + len(order) - 1 - position  # reserva um valor para cada carta seguinte
        result[name] = max(min(ideal, ceiling), floor)
        ceiling = result[name] - 1
    return result


def main():
    attributes = json.loads((ROOT / "attributes.json").read_text(encoding="utf-8"))
    paths = sorted((ROOT / "cards").glob("*.json"))
    cards = {p.name: json.loads(p.read_text(encoding="utf-8")) for p in paths}
    result = scores(cards, attributes)
    outdated = [n for n, c in cards.items() if c["stats"].get("score") != result[n]]
    if "--check" in sys.argv[1:]:
        print(f"{len(cards)} carta(s), {len(outdated)} score(s) desatualizado(s)", *outdated)
        return 1 if outdated else 0
    for path in paths:
        card = cards[path.name]
        card["stats"]["score"] = result[path.name]
        path.write_text(json.dumps(card, ensure_ascii=False, indent=4) + "\n", encoding="utf-8")
    for name, value in sorted(result.items(), key=lambda item: -item[1]):
        print(f"{value:3d}  {name[:2]}  {cards[name]['name']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
