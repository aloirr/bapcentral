"""T-0039 (SIMULAÇÃO, regra 10): gera as páginas e o Excel de exemplo do Painel Executivo com supervisor, mês fechado e
Exportar Excel. Dados 100% FICTÍCIOS (supervisores e números inventados). Uso: python gerar.py <pasta-de-saída>
Grava <saida>/p1..p4.html (CSS e JS embutidos) e o Excel de exemplo; `fotografar.mjs` tira os PNG."""
from __future__ import annotations

import sys
import re
from copy import deepcopy
from pathlib import Path

WEB = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(WEB))
sys.path.insert(0, str(WEB / "tests"))

from conftest import _aba, _cartao  # noqa: E402
from painel22_fixture import pacote_completo  # noqa: E402
import simular_farol  # noqa: E402

SUPS = ["Supervisor Alfa", "Supervisor Beta", "Supervisor Gama"]       # nomes inventados (regra 6)
UFS = ("AM", "MA", "PA")


def _brl(mil: float) -> str:
    if mil >= 1000:
        return f"R$ {mil / 1000:.2f} mi".replace(".", ",")
    return (f"R$ {mil:.0f} mil" if mil >= 100 else f"R$ {mil:.1f} mil").replace(".", ",")


def _cnt(n: float) -> str:
    return str(int(round(n)))


def _dec(x: float) -> str:
    return f"{x:.1f}".replace(".", ",")


def _tom(p: float) -> str:
    return "ok" if p >= 100 else ("atencao" if p >= 80 else "alerta")


def _var(p: float) -> str:
    return f"{'+' if p >= 0 else '-'}{abs(p):.0f}%"


def _mk(titulo, fmt, total, vals, *, sem_pct=False, leg, pcts=None, aneis=(), aneis_uf=None, faixa=(), leg_barras="", fx_fmt=None):
    """Um cartão da BAP (com barras por estado) e os 3 cartões por estado (sem barras), no formato do PC.
    `vals` = valor de cada estado (soma = total); `pcts` = % da meta de cada estado (None = só a participação no total);
    `faixa` = [(rótulo, variação %, valor anterior)]."""
    ff = fx_fmt or fmt
    fx = lambda k: [[r, _var(v), "ok" if v >= 0 else "alerta", ff(a * k)] for r, v, a in faixa]
    barras = [[u, vals[u], fmt(vals[u]), ("" if sem_pct else f"{pcts[u]:.0f}%" if pcts else f"{vals[u] * 100 / total:.0f}%"),
               (_tom(pcts[u]) if pcts else "")] for u in UFS]
    bap = _cartao(titulo, fmt(total), leg, aneis, uf_bars=barras, faixa=fx(1))
    bap["estados"]["legenda"] = leg_barras
    ufs = {}
    for u in UFS:
        k = vals[u] / total
        an = [(r, p, s) for r, p, s in (aneis_uf(u) if aneis_uf else [])]
        c = _cartao(titulo, fmt(vals[u]), leg, an, faixa=fx(k))
        c["estados"] = None
        ufs[u] = c
    return bap, ufs


def _rrm(fechado: bool, com_uf: bool) -> dict:
    """As 3 abas RRM da BAP inteira. Fechado: sem anel MTD, sem "proj." e sem "projeção"; a legenda vem do PC
    ("real ÷ meta"); as comparações são com set/ago/jul (nas 3 abas). `com_uf`: os recortes por estado do PC."""
    k = 1.41 if fechado else 1.0                  # visitas do mês fechado (22 DU) x até agora (19 DU)
    cmp3 = (("set", 4, 1420), ("ago", -3, 1530), ("jul (bench.)", -6, 1570)) if fechado else \
           (("out", 3, 1440), ("set", -4, 1540), ("jul (bench.)", -6, 1570))
    lb_res = "atingimento da meta do mês (real ÷ meta)" if fechado else "atingimento da meta do mês (projeção ÷ meta)"
    fat_v = {"AM": 640.0, "MA": 535.0, "PA": 305.0} if fechado else {"AM": 650.0, "MA": 520.0, "PA": 310.0}
    fat_p = {"AM": 102, "MA": 97, "PA": 86} if fechado else {"AM": 104, "MA": 96, "PA": 78}
    fat = _mk("Faturamento líquido" if fechado else "Faturamento líquido · proj.", _brl, 1480.0, fat_v,
              leg="real ÷ meta" if fechado else "projeção do mês", pcts=fat_p, leg_barras=lb_res, faixa=cmp3,
              aneis=[("MÊS", 98.7, "R$ 1,50 mi")] if fechado else [("MTD", 68.0, "R$ 1,02 mi"), ("MÊS", 98.7, "R$ 1,50 mi")],
              aneis_uf=lambda u: [("MÊS", fat_p[u], _brl(fat_v[u] * 100 / fat_p[u]))])
    pos_v = {"AM": 69.0, "MA": 55.0, "PA": 34.0}
    pos_p = {"AM": 101, "MA": 95, "PA": 92}
    pos = _mk("Positivação", _cnt, 158.0, pos_v, leg="real ÷ meta" if fechado else "projeção do mês", pcts=pos_p, leg_barras=lb_res,
              faixa=(("set", 2, 155), ("ago", -1, 160), ("jul (bench.)", -4, 165)) if fechado else (("out", 2, 155), ("set", -1, 160), ("jul (bench.)", -4, 165)),
              aneis=[("MÊS", 97.0, "163")] if fechado else [("MTD", 69.0, "112"), ("MÊS", 97.0, "163")],
              aneis_uf=lambda u: [("MÊS", pos_p[u], _cnt(pos_v[u] * 100 / pos_p[u]))])
    ped_v = {"AM": 75.0, "MA": 60.0, "PA": 36.0}
    ped = _mk("Pedidos faturados" if fechado else "Pedidos faturados · proj.", _cnt, 171.0, ped_v,
              leg="real do mês" if fechado else "projeção do mês", pcts={"AM": 103, "MA": 94, "PA": 88}, leg_barras=lb_res,
              faixa=(("set", 5, 163), ("ago", 1, 169), ("jul (bench.)", -2, 174)) if fechado else (("out", 5, 163), ("set", 1, 169), ("jul (bench.)", -2, 174)))
    fx_p = (("set", 3, 425), ("ago", -2, 447), ("jul (bench.)", -9, 481)) if fechado else (("out", 3, 296), ("set", -2, 316), ("jul (bench.)", -9, 340))
    vis = _mk("Visitas", _cnt, 310.0 * k, {u: v * k for u, v in {"AM": 140.0, "MA": 100.0, "PA": 70.0}.items()}, leg="real do mês",
              leg_barras="participação no total da BAP", faixa=fx_p, aneis=[("MÊS", 70.5 * k if k == 1 else 99.5, _cnt(440 * k))],
              aneis_uf=lambda u: [("MÊS", 70.5, _cnt({"AM": 200, "MA": 140, "PA": 100}[u]))])
    dd = 19 if not fechado else 22
    vdu = _mk("Visitas por dia útil", _dec, 310.0 * k / dd, {u: v * k / dd for u, v in {"AM": 140.0, "MA": 100.0, "PA": 70.0}.items()},
              leg="média do mês", leg_barras="participação no total da BAP", faixa=(("set", 2, 15.9), ("ago", -1, 16.4), ("jul (bench.)", -8, 17.7)) if fechado else (("out", 2, 15.9), ("set", -1, 16.4), ("jul (bench.)", -8, 17.7)), fx_fmt=_dec)
    cli = _mk("Clientes visitados", _cnt, 212.0 * k, {u: v * k for u, v in {"AM": 96.0, "MA": 70.0, "PA": 46.0}.items()}, leg="no mês",
              leg_barras="participação no total da BAP", faixa=(("set", 1, 210), ("ago", -2, 216), ("jul (bench.)", -6, 226)) if fechado else (("out", 1, 210), ("set", -2, 216), ("jul (bench.)", -6, 226)))
    km = _mk("Km por cliente", _dec, 14.2, {"AM": 12.1, "MA": 15.8, "PA": 17.0}, leg="média por cliente visitado", sem_pct=True,
             leg_barras="participação no total da BAP", faixa=(("set", -1, 14.3), ("ago", 2, 13.9), ("jul (bench.)", 5, 13.5)) if fechado else (("out", -1, 14.3), ("set", 2, 13.9), ("jul (bench.)", 5, 13.5)), fx_fmt=_dec)
    du = _mk("Faturamento por DU", _brl, 1480.0 / 21, {u: v / 21 for u, v in fat_v.items()}, leg="média por dia útil do mês",
             leg_barras="participação no total da BAP", faixa=(("set", 4, 66), ("ago", -3, 71), ("jul (bench.)", -6, 75)) if fechado else (("out", 3, 69), ("set", -4, 73), ("jul (bench.)", -6, 75)))
    sub = ("visão absoluta · outubro fechado (22 dias úteis) · variação × mês anterior" if fechado
           else "visão absoluta · novembro até 27/11 (19 de 21 dias úteis) · variação × mês fechado")
    spec = (("resultado", "res", "Painel · resultado", [fat, pos, ped]),
            ("produtividade", "prod", "Painel · produtividade", [vis, vdu, cli, km]),
            ("por_dia_util", "du", "Painel · por dia útil", [du]))
    abas = {}
    for chave, vk, tit, cards in spec:
        a = _aba(vk, tit, [c[0] for c in cards])
        d = a["painel"]["blocos"][0]["dados"]
        d["sub"] = {vk: sub}
        d["dados_ate"] = "2026-10-31" if fechado else "2026-11-27"
        if fechado:
            d.update(comp="2026-10", mes=10)
        if com_uf:
            a["recortes"] = {"uf": {u: {"cartoes": [c[1][u] for c in cards]} for u in UFS}}
        abas[chave] = a
    return abas


def _escala(rel_paineis: dict, f: float, so_corpo: bool = False) -> dict:
    """Escala os números fictícios. `so_corpo`: a forma do contrato §10.14.1 (CorpoPainel = kpis + painel), só os 6 painéis do supervisor."""
    ps = deepcopy(rel_paineis)
    if so_corpo:
        ps = {k: {"kpis": ps[k]["kpis"], "painel": ps[k]["painel"]} for k in ("resumo", "faturamento", "volume", "positivacao", "itens", "markup")}
    for p in ps.values():
        for k in p.get("kpis") or []:
            k["valor"] = re.sub(r"R\$ (\d+) mil", lambda m: f"R$ {int(int(m.group(1)) * f)} mil", k["valor"])
        for blocos in [p.get("painel", {}).get("blocos", [])] + [r.get("painel", {}).get("blocos", []) for r in (p.get("recortes") or {}).values()]:
            for b in blocos:
                for s in (b.get("grafico") or {}).get("series", []):
                    s["valores"] = [round(x * f, 1) for x in s["valores"]]
                if b.get("tipo") == "tabela":
                    for ln in b["linhas"]:
                        ln[1], ln[2] = round(ln[1] * f, 1), round(ln[2] * f, 1)
                    if b.get("total"):
                        b["total"][1], b["total"][2] = round(b["total"][1] * f, 1), round(b["total"][2] * f, 1)
    return ps


def _kpis_export(abas: dict) -> None:
    for chave, vis in (("resultado", "res"), ("produtividade", "prod"), ("por_dia_util", "du")):
        d = abas[chave]["painel"]["blocos"][0]["dados"]
        abas[chave]["kpis_export"] = [{"rotulo": c["titulo"], "valor": c["valor"], "detalhe": c["legenda"]} for c in d[vis]]


def pacote() -> dict:
    p = pacote_completo()
    p["gerado_em"] = "2026-11-30T06:40:00-04:00"
    rel = p["relatorios"]["vc_painel"]
    for pn in rel["paineis"].values():                       # dado inventado mais realista: gráficos em R$ mil, % com 1 casa
        for blocos in [pn.get("painel", {}).get("blocos", [])] + [r.get("painel", {}).get("blocos", []) for r in (pn.get("recortes") or {}).values()]:
            for b in blocos:
                for sr in (b.get("grafico") or {}).get("series", []):
                    sr["valores"] = [x * 20000.0 for x in sr["valores"]]
                for c in b.get("colunas") or []:
                    if c["tipo"] == "pct":
                        c["tipo"] = "pct1"
    base_p = rel["paineis"]
    rel["rotulo"] = "NOV/2026"
    rel["abas"] = _rrm(False, True)
    _kpis_export(rel["abas"])
    rel["supervisores"] = SUPS
    fs = dict(zip(SUPS, (0.45, 0.35, 0.2)))
    rel["por_supervisor"] = {s: {"paineis": _escala(base_p, f, True)} for s, f in fs.items()}   # sem `abas`: o RRM é da BAP inteira
    ant = {"ano": 2026, "mes": 10, "fechado": True, "rotulo": "OUT/2026", "montado_em": "2026-11-30T06:12:00-04:00",
           "abas": _rrm(True, True), "paineis": _escala(base_p, 0.9), "supervisores": SUPS}
    _kpis_export(ant["abas"])
    ant["por_supervisor"] = {s: {"paineis": _escala(base_p, 0.9 * f, True)} for s, f in fs.items()}
    rel["mes_anterior"] = ant
    return p


def main(saida: Path) -> None:
    saida.mkdir(parents=True, exist_ok=True)
    pedidos = [("admin", "/painel?aba=faturamento&sup=1"),                       # p1: mês corrente + supervisor (índice 1 = "Supervisor Beta")
               ("admin", "/painel?aba=resultado&mes=ant"),                       # p2: mês anterior fechado
               ("admin", "/painel?aba=resultado&sup=1"),                         # p3: aba da BAP inteira com supervisor (aviso) e rodapé fixo
               ("admin", "/painel?aba=produtividade&mes=ant"),                   # p4: 4 cartões, última linha esticada
               ("admin", "/painel?aba=resultado&uf=AM"),                         # p5: estado escolhido (supervisor sem uso)
               ("admin", "/painel/exportar?aba=faturamento&sup=1"),
               ("admin", "/painel/exportar?aba=resultado&mes=ant&uf=AM")]              # o Excel: aba Faturamento, supervisor, mês corrente
    bruto: list = []
    pgs = simular_farol.paginas(pacote(), pedidos, bruto=bruto)
    for i, (st, html) in enumerate(pgs[:5], 1):
        assert st == 200, (i, st)
        (saida / f"p{i}.html").write_text(html, encoding="utf-8")
    assert pgs[5][0] == 200 and pgs[6][0] == 200
    (saida / "painel_executivo_exemplo.xlsx").write_bytes(bruto[5])
    (saida / "painel_executivo_exemplo_mes_fechado.xlsx").write_bytes(bruto[6])
    print("ok", saida)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
