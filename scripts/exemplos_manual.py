"""Calcula, a partir dos JSONs, os vencedores e as somas dos exemplos do manual."""

import json
import random
import sys
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
JOGADORES = ["Ana", "Bruno", "Carla", "Diego"]  # ordem para a direita
CARTAS_DO_MANUAL = ["01", "65", "57", "39", "53", "55", "59", "64"]
ATRIBUTOS = json.loads((ROOT / "attributes.json").read_text(encoding="utf-8"))


JOGAVEIS = json.loads((ROOT / "game_config.json").read_text(encoding="utf-8"))["playable_attributes"]


@lru_cache
def carta(numero):
    return json.loads((ROOT / "cards" / f"{numero}.json").read_text(encoding="utf-8"))


def rodada(atributo, sentido, quem_escolheu, jogadas):
    """`jogadas`: {jogador: número da carta}. Devolve valores, empatados, vencedor e pontos."""
    assert sorted(jogadas) == JOGADORES and len(set(jogadas.values())) == 4
    cartas = {j: carta(n) for j, n in jogadas.items()}
    valores = {j: c["stats"][atributo] for j, c in cartas.items()}
    assert all(isinstance(v, (int, float)) for v in valores.values()), valores
    alvo = {"para cima": max, "para baixo": min}[sentido](valores.values())
    empatados = [j for j in JOGADORES if valores[j] == alvo]
    # Prioridade: quem escolheu o atributo e, depois, os vizinhos à direita dele.
    inicio = JOGADORES.index(quem_escolheu)
    ordem = JOGADORES[inicio:] + JOGADORES[:inicio]
    return {
        "atributo": atributo, "sentido": sentido, "quem_escolheu": quem_escolheu,
        "quem_deu_sentido": ordem[1], "jogadas": jogadas, "valores": valores,
        "pontos_das_cartas": {j: c["points"] for j, c in cartas.items()},
        "empatados": empatados, "vencedor": next(j for j in ordem if j in empatados),
        "pontos": sum(c["points"] for c in cartas.values()),
    }


def jogadas(*numeros):
    return dict(zip(JOGADORES, numeros))


EXEMPLOS = {
    "turno": rodada("top_speed", "para cima", "Ana", jogadas("53", "64", "55", "65")),
    "baixo": rodada("weight_kg", "para baixo", "Bruno", jogadas("57", "59", "01", "39")),
    # Queima boa: Diego queima o Gordini e joga o Charger, que veio do monte.
    "queima_boa": rodada("power", "para cima", "Ana", jogadas("39", "55", "53", "59")),
    # Queima cara: Diego queima o Charger e joga o Fusca, que veio do monte e não vence.
    "queima_cara": rodada("weight_kg", "para baixo", "Ana", jogadas("53", "57", "55", "01")),
    # Empate sem e com quem escolheu o atributo.
    "empate": rodada("production_years", "para baixo", "Ana", jogadas("01", "39", "53", "59")),
    "empate_escolheu": rodada("production_years", "para baixo", "Ana", jogadas("55", "39", "53", "01")),
}
QUEIMADAS_DOS_EXEMPLOS = {"queima_boa": "65", "queima_cara": "59"}
SORTEIO = jogadas("01", "59", "53", "57")  # carta comprada para definir quem começa

# Partida simulada com o baralho inteiro, pelas regras do manual. Os jogadores
# jogam ao acaso; só queimam as cartas abaixo, quando elas aparecem na mão.
SEMENTE = 9512
QUEIMAS_DA_PARTIDA = {"65": "Carla", "01": "Bruno", "59": "Diego", "55": "Diego"}


def partida(semente):
    sorte = random.Random(semente)
    baralho = [f"{n:02d}" for n in range(1, 66)]
    cartas = {n: carta(n) for n in baralho}
    sem_vazio = [a for a in JOGAVEIS if all(isinstance(c["stats"][a], (int, float)) for c in cartas.values())]
    sorte.shuffle(baralho)
    maos = {j: [baralho.pop() for _ in range(3)] for j in JOGADORES}
    ganhas = {j: [] for j in JOGADORES}
    queimadas = {j: [] for j in JOGADORES}
    vez, rodadas, repoe = 0, 0, True
    while any(maos.values()):
        atributo, sentido = sorte.choice(sem_vazio), sorte.choice(["para cima", "para baixo"])
        for j in JOGADORES:
            alvo = next((n for n in maos[j] if QUEIMAS_DA_PARTIDA.get(n) == j), None)
            if repoe and alvo and baralho:
                maos[j].remove(alvo)
                queimadas[j].append(alvo)
                maos[j].append(baralho.pop())
        jogada = {j: maos[j].pop(sorte.randrange(len(maos[j]))) for j in JOGADORES}
        r = rodada(atributo, sentido, JOGADORES[vez], jogada)
        ganhas[r["vencedor"]] += jogada.values()
        rodadas += 1
        repoe = repoe and len(baralho) >= len(JOGADORES)
        if repoe:
            for j in JOGADORES:
                maos[j].append(baralho.pop())
        vez = (vez + 1) % len(JOGADORES)
    soma = lambda ns: sum(cartas[n]["points"] for n in ns)
    todas = [n for m in (ganhas, queimadas) for ns in m.values() for n in ns] + baralho
    assert sorted(todas) == sorted(cartas), "carta perdida ou repetida"
    return {
        "rodadas": rodadas, "sobra": len(baralho), "ganhas": ganhas, "queimadas": queimadas,
        "ganhos": {j: soma(ganhas[j]) for j in JOGADORES},
        "perdas": {j: soma(queimadas[j]) for j in JOGADORES},
        "total": {j: soma(ganhas[j]) - soma(queimadas[j]) for j in JOGADORES},
    }


def rodadas_sem_queima(jogadores, cartas=65):
    """Conta as rodadas seguindo a regra do fim, sem usar a divisão direta."""
    monte, mao, total = cartas - 3 * jogadores, 3, 0
    while mao:
        total, mao = total + 1, mao - 1
        if mao == 2 and monte >= jogadores:
            monte, mao = monte - jogadores, 3
    return total


def buscar():
    """Procura partidas em que Diego lidera e perde a liderança ao revelar as queimadas."""
    for semente in range(20000):
        p = partida(semente)
        g, t = p["ganhos"], p["total"]
        if (sorted(p["queimadas"]["Diego"]) == ["55", "59"] and p["queimadas"]["Carla"] == ["65"]
                and p["queimadas"]["Bruno"] == ["01"] and max(g, key=g.get) == "Diego" and max(t, key=t.get) == "Carla"
                and len(set(g.values())) == 4 == len(set(t.values()))
                and max(g.values()) - min(g.values()) < 25 and t["Carla"] - t["Diego"] >= 2):
            print(semente, p["rodadas"], p["sobra"], g, p["perdas"], t)
            return


if __name__ == "__main__":
    if sys.argv[1:] == ["buscar"]:
        sys.exit(buscar())
    for nome, r in EXEMPLOS.items():
        print(f"\n{nome}: {ATRIBUTOS[r['atributo']]['label']}, {r['sentido']} ({r['quem_escolheu']} / {r['quem_deu_sentido']})")
        for j in JOGADORES:
            print(f"  {j:6} {carta(r['jogadas'][j])['name']:18} {r['valores'][j]:>7}  vale {r['pontos_das_cartas'][j]}")
        print(f"  empatados {r['empatados']} -> vence {r['vencedor']}, +{r['pontos']} pontos")
    p = partida(SEMENTE)
    print("\npartida", {k: p[k] for k in ("rodadas", "sobra", "queimadas", "ganhos", "perdas", "total")})
    print("rodadas", {n: rodadas_sem_queima(n) for n in range(2, 7)})
