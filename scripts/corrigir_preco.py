#!/usr/bin/env python3
"""Corrige um preço de época para reais de novembro de 2026.

Uso: python3 scripts/corrigir_preco.py VALOR AAAA-MM
VALOR deve estar na moeda corrente do mês informado. O resultado é arredondado à centena.
Índices em inflacao.json: IGP-DI até 1979-03 e INPC depois.
"""
import json
import sys
from pathlib import Path

BASE = "2026-11"
# (último mês em que a moeda valia, nome, divisor até o real)
CURRENCIES = [
    ("1967-01", "Cr$ (antigo)", 2.75e15),
    ("1970-04", "NCr$", 2.75e12),
    ("1986-02", "Cr$", 2.75e12),
    ("1988-12", "Cz$", 2.75e9),
    ("1990-02", "NCz$", 2.75e6),
    ("1993-07", "Cr$ (1990)", 2.75e6),
    ("1994-06", "CR$", 2.75e3),
    (BASE, "R$", 1.0),
]


def correct(value, month):
    data = json.loads((Path(__file__).parent / "inflacao.json").read_text(encoding="utf-8"))
    rates = data["variacao_mensal_pct"]
    if not min(rates) <= month <= BASE:
        raise ValueError(f"mês fora do intervalo {min(rates)} a {BASE}")
    currency, divisor = next((name, div) for last, name, div in CURRENCIES if month <= last)
    factor = 1.0
    for key, pct in rates.items():
        if month < key <= BASE:
            factor *= 1 + pct / 100
    return currency, value * factor / divisor


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    name, result = correct(float(sys.argv[1]), sys.argv[2])
    print(f"{name} {float(sys.argv[1]):,.0f} em {sys.argv[2]} = R$ {result:,.0f} -> {round(result, -2):.0f}")
