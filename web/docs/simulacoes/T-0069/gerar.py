"""T-0069 (SIMULAÇÃO, regra 10): filtro de tempo do Painel Executivo (Mês atual, Mês anterior, Mês escolhido, Intervalo) e o
REALIZADO como número principal dos cartões, com a "Projeção do mês" só no mês atual. Dados 100% FICTÍCIOS.
Uso: python gerar.py <pasta-de-saída>  ->  a1..e1.html (CSS e JS embutidos). `fotografar.mjs` tira os PNG.
O seletor e a linha "Projeção do mês" são aplicados sobre o HTML do protótipo da T-0039 (é simulação; o código vem depois do "aprovado")."""
from __future__ import annotations

import re
import sys
from copy import deepcopy
from pathlib import Path

WEB = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(WEB))
sys.path.insert(0, str(WEB / "tests"))

from conftest import _aba, _cartao  # noqa: E402
from painel22_fixture import pacote_completo  # noqa: E402
import simular_farol  # noqa: E402

UFS = ("AM", "MA", "PA")
SEP = "⁣"        # marcador (invisível) entre o realizado e a projeção na legenda; o pós-processamento vira HTML


def _brl(mil: float) -> str:
    if mil <= 0:
        return "R$ 0"
    if mil >= 1000:
        return f"R$ {mil / 1000:.2f} mi".replace(".", ",")
    return (f"R$ {mil:.0f} mil" if mil >= 100 else f"R$ {mil:.1f} mil").replace(".", ",")


def _cnt(n: float) -> str:
    return str(int(round(n)))


def _dec(x: float) -> str:
    return f"{x:.1f}".replace(".", ",") if x else "—"


def _tom(p: float) -> str:
    return "ok" if p >= 100 else ("atencao" if p >= 80 else "alerta")


def _var(p: float) -> str:
    return f"{'+' if p >= 0 else '-'}{abs(p):.0f}%"


def _cartao_novo(titulo, fmt, vals, *, proj=None, pct=None, ring=None, comp=(), leg_barras, fx_fmt=None, rot_proj="Projeção do mês"):
    """`vals` = REALIZADO por estado (a soma é o total). `proj` = texto da projeção (só mês atual). `pct` = % por estado (meta).
    `ring` = (% , rótulo do anel) ou None. `comp` = [(rótulo, variação %, valor anterior)] como já era."""
    total = sum(vals.values())
    ff = fx_fmt or fmt
    fx = lambda k: [[r, _var(v), "ok" if v >= 0 else "alerta", ff(a * k)] for r, v, a in comp]
    barras = [[u, vals[u], fmt(vals[u]), (f"{pct[u]:.0f}%" if pct else ""), (_tom(pct[u]) if pct else "")] for u in UFS]
    leg = "Realizado" + (f"{SEP}{rot_proj}{SEP}{proj}" if proj else f"{SEP}{SEP}0")   # o "0" só passa pelo filtro da legenda (RD-0238); a implementação mostra "Realizado" sempre
    an = [("MÊS", ring[0], ring[1])] if ring else []
    c = _cartao(titulo, fmt(total), leg, an, uf_bars=barras, faixa=fx(1))
    c["estados"]["legenda"] = leg_barras
    return c


def _abas(modo: str) -> tuple[dict, str]:
    """As 3 abas RRM da BAP inteira em cada situação. Devolve (abas, ate) com `ate` = última data dos dados."""
    M = {
        # modo: dados do período
        "atual": dict(fat=(590, 470, 280), proj_fat="R$ 1,48 mi", pf=(104, 96, 78), rf=(98.7, "R$ 1,50 mi"),
                      pos=(62, 50, 30), proj_pos="158", pp=(101, 95, 92), rp=(97.0, "163"),
                      ped=(68, 54, 33), proj_ped="171", pe=(103, 94, 88),
                      vis=(140, 100, 70), proj_vis="362", rv=(82.3, "440"), du_vis=18,
                      cli=(96, 70, 46), km=(12.1, 15.8, 17.0), du=19, dados_ate="2026-11-27",
                      cmp_fat=(("out", 3, 1440), ("set", -4, 1540), ("jul (bench.)", -6, 1570)),
                      cmp_pos=(("out", 2, 155), ("set", -1, 160), ("jul (bench.)", -4, 165)),
                      cmp_ped=(("out", 5, 163), ("set", 1, 169), ("jul (bench.)", -2, 174)),
                      cmp_vis=(("out", 3, 296), ("set", -2, 316), ("jul (bench.)", -9, 340)),
                      cmp_vdu=(("out", 2, 15.9), ("set", -1, 16.4), ("jul (bench.)", -8, 17.7)),
                      cmp_cli=(("out", 1, 210), ("set", -2, 216), ("jul (bench.)", -6, 226)),
                      cmp_km=(("out", -1, 14.3), ("set", 2, 13.9), ("jul (bench.)", 5, 13.5)),
                      cmp_du=(("out", 3, 69), ("set", -4, 73), ("jul (bench.)", -6, 75)), lb="valor = realizado · % = projeção ÷ meta do mês"),
        "dia1": dict(fat=(0, 0, 0), proj_fat="—", pf=(0, 0, 0), rf=(0.0, "R$ 1,60 mi"),
                     pos=(0, 0, 0), proj_pos="—", pp=(0, 0, 0), rp=(0.0, "168"),
                     ped=(0, 0, 0), proj_ped="—", pe=(0, 0, 0),
                     vis=(0, 0, 0), proj_vis="—", rv=(0.0, "460"), du_vis=0,
                     cli=(0, 0, 0), km=(0, 0, 0), du=1, dados_ate="2026-12-01",
                     cmp_fat=(("nov", -100, 1520), ("out", -100, 1480), ("jul (bench.)", -100, 1570)),
                     cmp_pos=(("nov", -100, 160), ("out", -100, 158), ("jul (bench.)", -100, 165)),
                     cmp_ped=(("nov", -100, 170), ("out", -100, 171), ("jul (bench.)", -100, 174)),
                     cmp_vis=(("nov", -100, 440), ("out", -100, 437), ("jul (bench.)", -100, 470)),
                     cmp_vdu=(("nov", -100, 16.5), ("out", -100, 15.9), ("jul (bench.)", -100, 17.7)),
                     cmp_cli=(("nov", -100, 214), ("out", -100, 212), ("jul (bench.)", -100, 226)),
                     cmp_km=(("nov", -100, 14.2), ("out", -100, 14.3), ("jul (bench.)", -100, 13.5)),
                     cmp_du=(("nov", -100, 72), ("out", -100, 67), ("jul (bench.)", -100, 75)), lb="valor = realizado · % = projeção ÷ meta do mês"),
        "fechado": dict(fat=(640, 535, 305), pf=(102, 97, 86), rf=(98.7, "R$ 1,50 mi"),
                        pos=(69, 55, 34), pp=(101, 95, 92), rp=(97.0, "163"),
                        ped=(75, 60, 36), pe=(103, 94, 88),
                        vis=(197, 141, 99), rv=(99.3, "440"), du_vis=22,
                        cli=(135, 99, 65), km=(12.1, 15.8, 17.0), du=22, dados_ate="2026-10-31",
                        cmp_fat=(("set", 4, 1420), ("ago", -3, 1530), ("jul (bench.)", -6, 1570)),
                        cmp_pos=(("set", 2, 155), ("ago", -1, 160), ("jul (bench.)", -4, 165)),
                        cmp_ped=(("set", 5, 163), ("ago", 1, 169), ("jul (bench.)", -2, 174)),
                        cmp_vis=(("set", 3, 425), ("ago", -2, 447), ("jul (bench.)", -9, 481)),
                        cmp_vdu=(("set", 2, 15.9), ("ago", -1, 16.4), ("jul (bench.)", -8, 17.7)),
                        cmp_cli=(("set", 1, 210), ("ago", -2, 216), ("jul (bench.)", -6, 226)),
                        cmp_km=(("set", -1, 14.3), ("ago", 2, 13.9), ("jul (bench.)", 5, 13.5)),
                        cmp_du=(("set", 4, 66), ("ago", -3, 71), ("jul (bench.)", -6, 75)), lb="valor = realizado · % = real ÷ meta do mês"),
        "escolhido": dict(fat=(690, 540, 340), pf=(106, 101, 108), rf=(104.7, "R$ 1,50 mi"),
                          pos=(72, 56, 37), pp=(103, 98, 99), rp=(101.2, "163"),
                          ped=(76, 61, 37), pe=(104, 99, 102),
                          vis=(214, 150, 106), rv=(106.8, "440"), du_vis=23,
                          cli=(102, 74, 50), km=(11.8, 15.1, 16.4), du=23, dados_ate="2026-07-31",
                          cmp_fat=(("jun", 2, 1540), ("mai", -1, 1590), ("abr", -4, 1640)),
                          cmp_pos=(("jun", 1, 163), ("mai", 0, 165), ("abr", -3, 170)),
                          cmp_ped=(("jun", 2, 170), ("mai", -1, 176), ("abr", -3, 179)),
                          cmp_vis=(("jun", 4, 452), ("mai", 1, 465), ("abr", -2, 480)),
                          cmp_vdu=(("jun", 3, 19.8), ("mai", 0, 20.4), ("abr", -2, 20.8)),
                          cmp_cli=(("jun", 2, 222), ("mai", 0, 226), ("abr", -3, 233)),
                          cmp_km=(("jun", -2, 13.8), ("mai", 1, 13.4), ("abr", 3, 13.1)),
                          cmp_du=(("jun", 2, 70), ("mai", -1, 72), ("abr", -4, 74)), lb="valor = realizado · % = real ÷ meta do mês"),
        "intervalo": dict(fat=(1150, 920, 530), pf=None, rf=None,
                          pos=(100, 80, 51), pp=None, rp=None,
                          ped=(130, 104, 62), pe=None,
                          vis=(235, 170, 123), rv=None, du_vis=32,
                          cli=(140, 105, 77), km=(12.0, 15.9, 16.9), du=32, dados_ate="2026-11-27",
                          cmp_fat=(("per. ant.", 3, 2520),), cmp_pos=(("per. ant.", 2, 227),), cmp_ped=(("per. ant.", 4, 285),),
                          cmp_vis=(("per. ant.", 1, 525),), cmp_vdu=(("per. ant.", -1, 16.6),), cmp_cli=(("per. ant.", 2, 316),),
                          cmp_km=(("per. ant.", -1, 14.1),), cmp_du=(("per. ant.", 2, 79),), lb="participação no total da BAP"),
    }[modo]
    d = lambda t: dict(zip(UFS, t))
    atual = modo in ("atual", "dia1")
    pj = lambda k: M.get(k) if atual else None
    lb_p = "participação no total da BAP"
    fat = _cartao_novo("Faturamento líquido", _brl, d(M["fat"]), proj=pj("proj_fat"), pct=d(M["pf"]) if M["pf"] else None, ring=M["rf"], comp=M["cmp_fat"], leg_barras=M["lb"] if M["pf"] else lb_p)
    pos = _cartao_novo("Positivação", _cnt, d(M["pos"]), proj=pj("proj_pos"), pct=d(M["pp"]) if M["pp"] else None, ring=M["rp"], comp=M["cmp_pos"], leg_barras=M["lb"] if M["pp"] else lb_p)
    ped = _cartao_novo("Pedidos faturados", _cnt, d(M["ped"]), proj=pj("proj_ped"), pct=d(M["pe"]) if M["pe"] else None, comp=M["cmp_ped"], leg_barras=M["lb"] if M["pe"] else lb_p)
    rot_v = f"Proj. do mês (até 26/11)" if modo == "atual" else "Projeção do mês"
    vis = _cartao_novo("Visitas", _cnt, d(M["vis"]), proj=pj("proj_vis"), ring=M["rv"], comp=M["cmp_vis"], leg_barras=lb_p, rot_proj=rot_v)
    dv = M["du_vis"] or 1
    vdu = _cartao_novo("Visitas por dia útil", _dec, {u: v / dv for u, v in d(M["vis"]).items()}, comp=M["cmp_vdu"], leg_barras=lb_p, fx_fmt=_dec)
    cli = _cartao_novo("Clientes visitados", _cnt, d(M["cli"]), comp=M["cmp_cli"], leg_barras=lb_p)
    km = _cartao_novo("Km por cliente", _dec, d(M["km"]), comp=M["cmp_km"], leg_barras=lb_p, fx_fmt=_dec)
    km["valor"] = _dec(sum(M["km"]) / 3 if any(M["km"]) else 0)             # média, não soma
    fdu = _cartao_novo("Faturamento por DU", _brl, {u: v / M["du"] for u, v in d(M["fat"]).items()}, comp=M["cmp_du"], leg_barras=lb_p)
    spec = (("resultado", "res", "Painel · resultado", [fat, pos, ped]),
            ("produtividade", "prod", "Painel · produtividade", [vis, vdu, cli, km]),
            ("por_dia_util", "du", "Painel · por dia útil", [fdu]))
    abas = {}
    for chave, vk, tit, cards in spec:
        a = _aba(vk, tit, cards)
        dd = a["painel"]["blocos"][0]["dados"]
        dd["sub"] = {vk: ""}
        dd["dados_ate"] = M["dados_ate"]
        abas[chave] = a
        a["kpis_export"] = [{"rotulo": c["titulo"], "valor": c["valor"], "detalhe": c["legenda"].replace(SEP, " ")} for c in cards]
    return abas, M["dados_ate"]


def pacote(modo: str) -> dict:
    p = pacote_completo()
    p["gerado_em"] = "2026-12-01T06:40:00-04:00" if modo == "dia1" else "2026-11-30T06:40:00-04:00"
    rel = p["relatorios"]["vc_painel"]
    rel["rotulo"] = "DEZ/2026" if modo == "dia1" else "NOV/2026"
    rel["abas"], _ = _abas(modo)
    rel.pop("por_supervisor", None)
    rel.pop("supervisores", None)
    return p


# ---------------------------------------------------------------- o seletor de período (simulação) e a linha de projeção
MESES = ["Janeiro", "Fevereiro", "Março", "Abril", "Maio", "Junho", "Julho", "Agosto", "Setembro", "Outubro", "Novembro", "Dezembro"]
CENAS = {   # modo: (rótulo do botão, opção marcada, quando, aviso)
    "atual": ("Mês atual", "atual", "30/11/2026 06:40", "19 de 21 DU", ""),
    "dia1": ("Mês atual", "atual", "01/12/2026 06:40", "1 de 22 DU", ""),
    "fechado": ("Mês anterior", "ant", "30/11/2026 06:12", "", "Fechado · 22 DU"),
    "escolhido": ("Mês escolhido", "mes", "30/11/2026 06:12", "", "Fechado · 23 DU"),
    "intervalo": ("Intervalo", "int", "30/11/2026 06:40", "", "Intervalo · 32 DU"),
}
BOTAO = {"atual": ("Mês atual", "Nov/26"), "dia1": ("Mês atual", "Dez/26"), "fechado": ("Mês anterior", "Out/26"),
         "escolhido": ("", "Jul/26"), "intervalo": ("", "15/10/26 a 27/11/26")}


def _seletor(modo: str, aberto: bool) -> str:
    marca = CENAS[modo][1]
    atual_rot, ant_rot = ("Dez/26", "Nov/26") if modo == "dia1" else ("Nov/26", "Out/26")
    pre, txt = BOTAO[modo]
    op = lambda v, nome, extra="": (f'<label class="per-op{" on" if marca == v else ""}"><input type="radio" name="p" value="{v}"{" checked" if marca == v else ""}>'
                                    f'<span class="per-nome">{nome}</span>{extra}</label>')
    meses = "".join(f'<option value="{i + 1}"{" selected" if i + 1 == 7 else ""}>{m}</option>' for i, m in enumerate(MESES))
    return (f'<details class="per-sel"{" open" if aberto else ""}><summary aria-label="Período">'
            f'{f"<span>{pre}</span>" if pre else ""}<b>{txt}</b></summary>'
            '<form class="per-pop" method="get" action="/painel"><input type="hidden" name="aba" value="resultado">'
            + op("atual", "Mês atual", f"<small>{atual_rot}</small>") + op("ant", "Mês anterior", f"<small>{ant_rot}</small>")
            + op("mes", "Mês escolhido", f'<span class="per-campos"><select name="m" aria-label="Mês">{meses}</select>'
                                         '<select name="a" aria-label="Ano"><option>2026</option><option>2025</option></select></span>')
            + op("int", "Intervalo de datas", '<span class="per-campos"><input type="date" name="de" aria-label="De" value="2026-10-15" max="2026-11-30">'
                                              '<input type="date" name="ate" aria-label="Até" value="2026-11-27" max="2026-11-30"></span>')
            + '<div class="per-bar"><button type="submit" class="bt-principal bc3-bt">Aplicar</button></div></form></details>')


CSS = """
.bc3-faixa{overflow:visible}
.per-sel{position:relative}
.per-sel summary{list-style:none;cursor:pointer;display:flex;align-items:center;gap:6px;background:var(--c-00000026);color:var(--branco);border-radius:8px;min-height:30px;padding:3px 12px;font-size:12px;font-weight:600;white-space:nowrap}
.per-sel summary::-webkit-details-marker{display:none}
.per-sel summary span{opacity:.8;font-weight:500}
.per-sel summary::after{content:"▾";margin-left:4px;font-size:11px}
.per-pop{position:absolute;right:0;top:calc(100% + 6px);z-index:40;width:340px;background:var(--cartao);color:var(--texto);border-radius:12px;box-shadow:0 8px 28px var(--c-0002);padding:10px;display:flex;flex-direction:column;gap:4px}
.per-op{display:flex;align-items:center;flex-wrap:wrap;gap:6px 8px;padding:8px 10px;border-radius:8px;font-size:14px;font-weight:600;cursor:pointer}
.per-op.on{background:var(--c-f6faf6)}
.per-op input[type=radio]{accent-color:var(--faixa-fim);margin:0}
.per-op small{margin-left:auto;font-size:13px;font-weight:600;color:var(--suave)}
.per-campos{flex:1 1 100%;display:flex;gap:8px}
.per-campos select,.per-campos input{flex:1;min-width:0;min-height:34px;border:1px solid var(--grade);border-radius:8px;padding:2px 8px;font:inherit;font-size:13px;color:var(--texto);background:var(--cartao)}
.per-bar{display:flex;gap:8px;padding:6px 2px 0;border-top:1px solid var(--grade);margin-top:4px}
.aviso a{color:inherit;font-weight:700}
.rc-leg b{color:var(--texto);font-weight:700}
.rc-leg .rc-proj{display:block}
@media(max-width:700px){
  .per-sel summary{min-height:var(--alvo);width:100%;box-sizing:border-box}
  .bc3-filtros{position:relative}
  .per-sel{position:static}
  .per-pop{left:0;right:0;width:auto;top:calc(100% + 4px)}
  .per-bar .bc3-bt{flex:1;justify-content:center}
}
"""


def _aplicar(html: str, modo: str, aberto: bool) -> str:
    rot, marca, quando, du, selo = CENAS[modo]
    # 1) o seletor de período no lugar do "Nov/26 | Out/26"
    html = re.sub(r'<nav class="bc3-uf" aria-label="Mês">.*?</nav>', lambda m: _seletor(modo, aberto), html, count=1, flags=re.S)
    if "per-sel" not in html:                                   # pacote sem mês anterior: o nav nem existe; entra no início dos filtros
        html = html.replace('<div class="bc3-filtros">', '<div class="bc3-filtros">' + _seletor(modo, aberto), 1)
    # 1b) supervisor e filiais ao lado do período (como na T-0039)
    ufs = ('<form class="bc3-sel" method="get" action="/painel"><select name="sup" aria-label="Supervisor"><option>Todos os supervisores</option></select></form>'
           '<nav class="bc3-uf" aria-label="Filtro por estado"><a href="#" class="on">BAP</a><a href="#">AM</a><a href="#">MA</a><a href="#">PA</a></nav>')
    html = re.sub(r'(<details class="per-sel".*?</details>)', lambda m: m.group(1) + ufs, html, count=1, flags=re.S)
    # 2) carimbo da faixa: data/hora do dado + DU (mês atual) ou selo (período fechado)
    dia, hora = quando.split(" ")
    cel = f"{dia[:5]} {hora}"
    fim = f' · {du}' if du else f' · <span class="bc3-selo ok">{selo}</span>'
    html = re.sub(r'<span class="bc3-quando".*?</span></span>|<span class="bc3-quando".*?</span>(?=\s*\n)',
                  f'<span class="bc3-quando"><span class="d-pc">{quando}</span><span class="d-cel">{cel}</span>{fim}</span>', html, count=1, flags=re.S)
    # 3) legenda do cartão: "Realizado" e, no mês atual, a "Projeção do mês" na 2ª linha (mesma altura em todos os cartões)
    def leg(m):
        partes = m.group(2).split(SEP)
        if len(partes) == 3 and partes[1]:
            return f'<div class="rc-leg">{partes[0]}<span class="rc-proj">{partes[1]} <b>{partes[2]}</b></span></div>'
        return f'<div class="rc-leg">{partes[0]}</div>'
    html = re.sub(r'<div class="rc-leg"(?: title="([^"]*)")?>(.*?)</div>', leg, html, flags=re.S)
    # 4) dia 1º: o aviso de uma linha, com a saída para o mês fechado
    if modo == "dia1":
        html = html.replace('<section class="rrm', '<p class="aviso atencao">Ainda sem faturamento em dezembro. <a href="/painel?aba=resultado&amp;mes=ant">Ver novembro (fechado)</a></p>\n<section class="rrm', 1)
    # 5) rótulo do anel (um só): o selo "MÊS" some, a % é projeção ÷ meta (mês atual) ou real ÷ meta
    return html.replace("</style>", CSS + "</style>", 1)


def main(saida: Path) -> None:
    saida.mkdir(parents=True, exist_ok=True)
    for letra, modo, aberto in (("a", "atual", False), ("b", "dia1", False), ("c", "fechado", False), ("d", "escolhido", False), ("e", "intervalo", True)):
        pgs = simular_farol.paginas(pacote(modo), [("admin", "/painel?aba=resultado")])
        st, html = pgs[0]
        assert st == 200, (modo, st)
        (saida / f"{letra}1.html").write_text(_aplicar(html, modo, aberto), encoding="utf-8")
        # a aba Produtividade (4 cartões, última linha esticada) para conferir os dois tamanhos
        pg2 = simular_farol.paginas(pacote(modo), [("admin", "/painel?aba=produtividade")])
        (saida / f"{letra}2.html").write_text(_aplicar(pg2[0][1], modo, aberto), encoding="utf-8")
    print("ok", saida)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
