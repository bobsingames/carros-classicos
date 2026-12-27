#!/usr/bin/env python3
"""Valida as cartas: campos, tipos, decade, production_years e sequência dos números.

Uso: python3 scripts/validate_cards.py [arquivo.json ...]
Sem argumentos, valida todas as cartas e também a sequência dos números.
"""
import datetime
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOP = ["number", "name", "brand", "version", "body_type", "points", "year", "launch_year", "end_year", "decade",
       "specs", "stats", "trivia"]
SPECS = ["engine", "fuel", "drivetrain", "displacement_cm3", "units_produced"]
FUELS = {"GASOLINA", "ÁLCOOL", "FLEX", "DIESEL"}
DRIVETRAINS = {"DIANTEIRA", "TRASEIRA", "INTEGRAL"}
INT_STATS = {"trunk", "production_years", "weight_kg", "price_brl_2026", "score"}
DECK_SIZE = 65
ND = "N/D"  # dado não disponível; aceito em stats e em specs.units_produced


def is_int(v):
    return isinstance(v, int) and not isinstance(v, bool)


def is_num(v):
    return is_int(v) or isinstance(v, float)


def validate(card, stat_keys):
    """Retorna (erros, campos sem dado)."""
    if not isinstance(card, dict):
        return ["a carta não é um objeto JSON"], []
    if list(card) != TOP:
        return [f"campos {list(card)} diferentes do esperado {TOP}"], []
    specs, stats = card["specs"], card["stats"]
    for name, obj, keys in (("specs", specs, SPECS), ("stats", stats, stat_keys)):
        if not isinstance(obj, dict) or list(obj) != keys:
            return [f"campos de {name} diferentes do esperado {keys}"], []

    errors, nulls = [], []

    def check(ok, msg):
        if not ok:
            errors.append(msg)

    for key in ("number", "name", "brand", "body_type", "decade", "trivia"):
        check(isinstance(card[key], str) and card[key].strip(), f"{key} deve ser texto não vazio")
    for label, value in (("version", card["version"]), ("specs.engine", specs["engine"])):
        if value is None:
            nulls.append(label)
        else:
            check(isinstance(value, str) and value.strip(), f"{label} deve ser texto não vazio")
    # points fica null até ser calculado.
    check(card["points"] is None or (is_num(card["points"]) and card["points"] >= 0),
          "points deve ser null ou número não negativo")
    for key, allowed in (("fuel", FUELS), ("drivetrain", DRIVETRAINS)):
        if specs[key] is None:
            nulls.append(f"specs.{key}")
        else:
            check(specs[key] in sorted(allowed), f"specs.{key} inválido: {specs[key]!r}")
    if specs["displacement_cm3"] is None:
        nulls.append("specs.displacement_cm3")
    else:
        check(is_int(specs["displacement_cm3"]) and specs["displacement_cm3"] > 0,
              "specs.displacement_cm3 deve ser inteiro positivo")
    units = specs["units_produced"]
    if units == ND:
        nulls.append("specs.units_produced")
    else:
        check(is_int(units) and units > 0, f"specs.units_produced deve ser inteiro positivo ou {ND!r}")
    for key in stat_keys:
        value = stats[key]
        if value == ND:
            check(key not in ("production_years", "weight_kg", "score"), f"stats.{key} não pode ser {ND}")
            nulls.append(f"stats.{key}")
        elif value is None:
            errors.append(f"stats.{key} é null; use {ND!r}")
        elif key in INT_STATS:
            check(is_int(value) and value > 0, f"stats.{key} deve ser inteiro positivo")
        else:
            check(is_num(value) and value > 0, f"stats.{key} deve ser número positivo")

    if is_int(stats["score"]):
        check(1 <= stats["score"] <= 100, "stats.score deve ficar entre 1 e 100")

    year, launch, end = card["year"], card["launch_year"], card["end_year"]
    if not (is_int(year) and is_int(launch) and (end is None or is_int(end))):
        errors.append("year e launch_year devem ser inteiros; end_year, inteiro ou null")
        return errors, nulls
    # end_year null significa "ainda em produção", portanto não conta como pendência.
    last = datetime.date.today().year if end is None else end
    check(launch <= year <= last, f"year {year} fora do intervalo {launch}-{last}")
    decade = f"ANOS {year % 100 // 10}0"
    check(card["decade"] == decade, f"decade deveria ser {decade!r}")
    expected = last - launch + 1
    check(stats["production_years"] == expected, f"production_years deveria ser {expected}")
    return errors, nulls


def main():
    stat_keys = list(json.loads((ROOT / "attributes.json").read_text(encoding="utf-8")))
    full = len(sys.argv) == 1
    paths = sorted((ROOT / "cards").glob("*.json")) if full else [Path(a) for a in sys.argv[1:]]
    failed, by_score = 0, {}
    for path in paths:
        try:
            card = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            errors, nulls, card = [f"não foi possível ler: {exc}"], [], None
        else:
            errors, nulls = validate(card, stat_keys)
        if full and isinstance(card, dict):
            expected = f"{path.stem}/{DECK_SIZE}"
            if card.get("number") != expected:
                errors.append(f"number {card.get('number')!r} deveria ser {expected!r}")
            if isinstance(card.get("stats"), dict):
                by_score.setdefault(card["stats"].get("score"), []).append(path.stem)
        failed += bool(errors)
        status = "ERRO" if errors else "ok"
        print(f"{path.name}: {status}" + (f" (sem dado: {', '.join(nulls)})" if nulls else ""))
        for error in errors:
            print(f"  - {error}")
    if full:
        expected = {f"{i:02d}" for i in range(1, DECK_SIZE + 1)}
        found = {p.stem for p in paths}
        for label, numbers in (("números vagos", expected - found), ("números além do baralho", found - expected)):
            if numbers:
                failed += 1
                print(f"ERRO: {label}: {', '.join(sorted(numbers))}")
        # O score é o desempate final do jogo, então não pode se repetir.
        for score, numbers in by_score.items():
            if len(numbers) > 1:
                failed += 1
                print(f"ERRO: score {score} repetido nas cartas {', '.join(numbers)}")
    print(f"{len(paths)} carta(s), {failed} problema(s)")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
