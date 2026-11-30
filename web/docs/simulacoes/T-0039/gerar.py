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
BARRAS_UF = [["PA", 28600.0, "R$ 28,6 mil", "9%", "alerta"], ["MA", 87000.0, "R$ 87,0 mil", "110%", "ok"],
             ["AM", 49100.0, "R$ 49,1 mil", "95%", "atencao"], ["RR", 0.0, "R$ 0", "", ""]]
FX_ANT = [["set", "+4%", "ok", "R$ 1,42 mi"], ["ago", "-3%", "alerta", "R$ 1,53 mi"], ["jul (bench.)", "-6%", "alerta", "R$ 1,57 mi"]]


def _sem_estados(c):
    c["estados"] = None
    return c


def _rrm(f: float, fechado: bool, sup: bool, com_uf: bool) -> dict:
    """As 3 abas RRM (resultado, produtividade, por dia útil). `f` escala os números; `fechado` tira anéis MTD e a projeção."""
    def v(mil):
        x = mil * f
        return f"R$ {x / 1000:.2f} mi".replace(".", ",") if x >= 1000 else f"R$ {x:.0f} mil"
    barras = [[u, x * f, t if f == 1 else ("R$ %.1f mil" % (x * f / 1000)).replace(".", ",") if x else "R$ 0", pc, tom] for u, x, t, pc, tom in BARRAS_UF]  # o supervisor: só a parte dele nos estados
    if fechado:
        res = [_cartao("Faturamento líquido", v(1480), "realizado em outubro", [("MÊS", 98.7, v(1500))], uf_bars=barras, faixa=FX_ANT),
               _cartao("Positivação", str(round(158 * f)), "clientes no mês", [("MÊS", 97.0, str(round(163 * f)))], uf_bars=barras,
                       faixa=[["set", "+2%", "ok", str(round(155 * f))], ["ago", "-1%", "alerta", str(round(160 * f))], ["jul (bench.)", "-4%", "alerta", str(round(165 * f))]]),
               _cartao("Pedidos faturados", str(round(171 * f)), "realizado em outubro", uf_bars=barras,
                       faixa=[["set", "+5%", "ok", str(round(163 * f))], ["ago", "+1%", "ok", str(round(169 * f))], ["jul (bench.)", "-2%", "alerta", str(round(174 * f))]])]
        sub = "visão absoluta · outubro fechado (22 dias úteis) · variação × mês anterior"
    else:
        res = [_cartao("Faturamento líquido · proj.", v(165), "projeção do mês", [("MTD", 11.2 if f == 1 else 8.4, "1,03 mi" if f == 1 else v(300)), ("MÊS", 100.4 if f == 1 else 84.0, "1,50 mi" if f == 1 else v(412))], uf_bars=barras,
                       faixa=None if f == 1 else [["out", "-12%", "alerta", v(395)], ["set", "-18%", "alerta", v(420)], ["jul (bench.)", "-40%", "alerta", v(580)]]),
               _cartao("Positivação", str(round(45 * f * 3)), "projeção do mês 66", [("MTD", 40.0, "112"), ("MÊS", 93.0, "163")], uf_bars=barras,
                       faixa=[["out", "-7%", "alerta", "71"], ["set", "-9%", "alerta", "72"], ["jul (bench.)", "-48%", "alerta", "126"]]),
               _cartao("Pedidos faturados · proj.", str(round(85 * f * 3)), "projeção do mês", uf_bars=barras,
                       faixa=[["out", "+10%", "ok", "77"], ["set", "+1%", "ok", "84"], ["jul (bench.)", "-50%", "alerta", "168"]])]
        sub = "visão absoluta · novembro até 27/11 (19 de 21 dias úteis) · variação × mês fechado"
    f0 = [["out", "+3%", "ok", "290"], ["set", "-2%", "alerta", "300"], ["jul (bench.)", "-9%", "alerta", "322"]]
    prod = [_cartao("Visitas", str(round(310 * f)), "", [("MÊS", 70.0, str(round(440 * f)))], uf_bars=barras, faixa=f0),
            _cartao("Visitas por dia útil", "23,8", "média do mês", uf_bars=barras, faixa=f0),
            _cartao("Clientes visitados", str(round(212 * f)), "no mês", uf_bars=barras, faixa=f0),
            _cartao("Km por cliente", "14,2", "média do mês", uf_bars=barras, faixa=f0)]
    abas = {"resultado": _aba("res", "Painel · resultado", res), "produtividade": _aba("prod", "Painel · produtividade", prod),
            "por_dia_util": _aba("du", "Painel · por dia útil", [_cartao("Faturamento por DU", v(8.7 * 6), uf_bars=barras)])}
    for a in abas.values():
        d = a["painel"]["blocos"][0]["dados"]
        d["sub"] = {d_k: sub for d_k in d["sub"]}
        if fechado:
            d.update(comp="2026-10", mes=10, dados_ate="2026-10-31")
        else:
            d["dados_ate"] = "2026-11-27"
    if com_uf and not sup and not fechado:     # estado: visões prontas do PC (3 estados)
        for chave in ("resultado", "produtividade"):
            vis = "res" if chave == "resultado" else "prod"
            cs = abas[chave]["painel"]["blocos"][0]["dados"][vis]
            abas[chave]["recortes"] = {"uf": {uf: {"cartoes": [_sem_estados(deepcopy(c)) for c in cs]} for uf in ("AM", "MA", "PA")}}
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
    base_p = rel["paineis"]
    rel["abas"] = _rrm(1.0, False, False, True)
    _kpis_export(rel["abas"])
    rel["supervisores"] = SUPS
    fs = dict(zip(SUPS, (0.45, 0.35, 0.2)))
    rel["por_supervisor"] = {s: {"paineis": _escala(base_p, f, True)} for s, f in fs.items()}   # sem `abas`: o RRM é da BAP inteira
    ant = {"ano": 2026, "mes": 10, "fechado": True, "montado_em": "2026-11-30T06:12:00-04:00", "titulo": "Painel Executivo · OUT/2026", "abas": _rrm(1.0, True, False, False),
           "paineis": _escala(base_p, 0.9), "supervisores": SUPS}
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
               ("admin", "/painel/exportar?aba=faturamento&sup=1")]              # o Excel: aba Faturamento, supervisor, mês corrente
    bruto: list = []
    pgs = simular_farol.paginas(pacote(), pedidos, bruto=bruto)
    for i, (st, html) in enumerate(pgs[:5], 1):
        assert st == 200, (i, st)
        (saida / f"p{i}.html").write_text(html, encoding="utf-8")
    assert pgs[5][0] == 200
    (saida / "painel_executivo_exemplo.xlsx").write_bytes(bruto[5])
    print("ok", saida)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
