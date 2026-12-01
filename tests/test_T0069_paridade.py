"""T-0069 (RN-GER-021, contrato §10.14.16, ADR 0006): paridade entre a soma
de referencia do PC (`relatorios_nucleo.agregar_serie`) e a da web
(`web/app/intervalo.agregar`), e entre os formatos de numero.

A web mora em `web/` (o Render so enxerga essa pasta), entao o modulo e
importado como pacote (`web/` no sys.path). Sem `web/app/intervalo.py` no branch, os
testes ficam pulados (pytest.skip com o motivo). `BAP_WEB_INTERVALO` aponta
a raiz de outro checkout (conferencia local contra o branch da web). Dados ficticios."""
import importlib
import os
import sys
import random
from datetime import date, timedelta
from pathlib import Path

import pytest

import painel_cartoes as pcx
import painel_rrm as pr
import relatorios_nucleo as rn

RAIZ = Path(__file__).resolve().parent.parent


@pytest.fixture()
def web():
    """`app.intervalo` da web, importado como pacote (`web/` no sys.path),
    como os outros testes da web; sai do sys.path e do sys.modules no fim.
    `BAP_WEB_INTERVALO` = a raiz de outro checkout (o worktree da web)."""
    base = Path(os.environ.get("BAP_WEB_INTERVALO") or RAIZ) / "web"
    if not (base / "app" / "intervalo.py").exists():
        pytest.skip("web/app/intervalo.py ainda nao esta neste branch")
    antes = set(sys.modules)
    sys.path.insert(0, str(base))
    try:
        yield importlib.import_module("app.intervalo")
    finally:
        sys.path.remove(str(base))
        for k in set(sys.modules) - antes:
            if k == "app" or k.startswith("app."):
                del sys.modules[k]


DE, ATE = date(2025, 10, 1), date(2026, 11, 27)
FILIAIS = ("0101002", "0101004", "0101005", "0101006", "0109999")  # AM RR PA MA ""


class Ctx:
    def __init__(self, itens):
        self.tabela = {"itens": itens, "categorias": {}}

    def produto(self, cod):
        return ""


def _calendario():
    cal, d = {}, date(DE.year, DE.month, 1)
    while d <= ATE:
        k = f"{d.year}-{d.month:02d}"
        fer = [f for f in ("2025-11-20", "2025-12-25", "2026-01-01",
                           "2026-11-02", "2026-11-20") if f.startswith(k)]
        cal[k] = {"du": rn.du_do_mes(d.year, d.month,
                                     [date.fromisoformat(f) for f in fer]),
                  "feriados": fer}
        d = date(d.year + (d.month == 12), d.month % 12 + 1, 1)
    return cal


def _serie_ficticia():
    """14 meses, 4 estados e "", vendas e devolucoes no mes seguinte,
    pedido devolvido por inteiro, a conta 000040; mais os tipos que a
    serie de vendas nao tem (distintos e razao de media), como no §10.14.10."""
    rng = random.Random(69)
    itens, n = [], (ATE - DE).days
    for i in range(1500):
        d = DE + timedelta(days=rng.randint(0, n))
        cli, ped = f"C{rng.randint(1, 120)}", f"P{i}"
        fil = rng.choice(FILIAIS)
        v = round(rng.uniform(50, 5000), 2)
        itens.append({"dt_nf": d, "cliente": cli, "valor": v, "tipo": "VND",
                      "pedido": ped, "filial": fil, "cod": "X",
                      "vend": "000040" if i % 97 == 0 else "000010"})
        if i % 9 == 0:                          # devolucao (inteira ou parte)
            dd = min(ATE, d + timedelta(days=rng.randint(0, 40)))
            itens.append({"dt_nf": dd, "cliente": cli, "tipo": "DEV",
                          "valor": v if i % 18 == 0 else round(v / 3, 2),
                          "pedido": ped, "filial": fil, "cod": "X",
                          "vend": "000010"})
    s = rn.serie_painel(Ctx(itens), DE, ATE, random.Random(1))
    s["indicadores"]["prod.visitados"] = {
        "titulo": "Clientes visitados", "tipo": "distintos", "grupo": "B",
        "formato": "inteiro",
        "linhas": [[rng.randint(0, n), rng.randint(0, 4),
                    rng.randint(1, 10_000_000) % 200 + 1] for _ in range(900)]}
    s["indicadores"]["prod.jorn"] = {
        "titulo": "Jornada média", "tipo": "razao", "grupo": "B",
        "formato": "horas",
        "linhas": [[rng.randint(0, n), rng.randint(0, 4),
                    round(rng.uniform(5, 60), 2), rng.randint(1, 8)]
                   for _ in range(400)]}
    s["indicadores"]["du.visitados"] = {
        "titulo": "Clientes visitados por DU", "tipo": "por_du",
        "base": "prod.visitados", "grupo": "B", "formato": "decimal1"}
    return s


def _intervalos(rng, k=20):
    n = (ATE - DE).days
    saida = [(date(2026, 10, 1), date(2026, 10, 31)),       # mes fechado
             (date(2025, 12, 15), date(2026, 1, 15)),       # virada de ano
             (date(2026, 11, 1), ATE)]                      # inclui hoje
    while len(saida) < k:
        a = rng.randint(0, n)
        b = rng.randint(a, min(n, a + 364))
        saida.append((DE + timedelta(days=a), DE + timedelta(days=b)))
    return saida


def test_RN_GER_021_paridade_agregar_nucleo_e_web(web):
    s, cal = _serie_ficticia(), _calendario()
    tipos = {ind["tipo"] for ind in s["indicadores"].values()}
    assert tipos == set(web.TIPOS)                  # os 7 tipos na fixture
    conferidos = 0
    for ini, fim in _intervalos(random.Random(21)):
        for uf in (None, "AM", "RR", "PA", "MA", "", "SP"):
            for chave in s["indicadores"]:
                if uf == "SP":
                    continue                        # fora de `ufs`: abaixo
                pc = rn.agregar_serie(s, chave, ini, fim, uf, cal)
                wb = web.agregar(s, chave, ini, fim, uf, cal)
                if pc is None or wb is None:
                    assert pc is None and wb is None, (chave, ini, fim, uf)
                else:
                    assert wb == pytest.approx(pc, abs=0.006), \
                        (chave, ini, fim, uf)
                conferidos += 1
    assert conferidos == 20 * 6 * len(s["indicadores"])
    # o mesmo numero do cartao do mes: a soma da web no mes fechado
    out = (date(2026, 10, 1), date(2026, 10, 31))
    assert web.agregar(s, "res.fat", *out) == pytest.approx(
        rn.agregar_serie(s, "res.fat", *out), abs=0.006)


_PC = {"moeda_compacta": pcx.reais,
       "moeda": lambda v: "—" if v is None else rn.moeda(v, 2),
       "inteiro": pcx.br,
       "decimal1": lambda v: pcx.br(v, 1),
       "decimal2": lambda v: pcx.br(v, 2),
       "pct0": pr.pc,
       "pct1": lambda v: pr.pc(v, 1),
       "horas": pr.hm,
       "minutos": pr.mins}

_VALORES = (None, 0, 0.4, 7, 999.5, 1234.56, 99_999.4, 100_000,
            1_534_000.0, -2_480.75)


def test_RN_GER_021_paridade_formatos_nucleo_e_web(web):
    assert set(_PC) == set(web.FORMATOS)
    for formato, fmt_pc in _PC.items():
        for v in _VALORES:
            assert web.formatar(v, formato) == fmt_pc(v), (formato, v)
