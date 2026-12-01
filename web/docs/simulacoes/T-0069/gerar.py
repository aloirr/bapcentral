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
SEP2 = "\u2064"        # marcador do comparativo "per. ant." na linha do número (intervalo)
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
    if round(p) == 0:
        return "0%"
    return f"{'+' if p > 0 else '-'}{abs(p):.0f}%"


# histórico fictício por mês (totais da BAP): usado nos comparativos, para os números baterem entre as telas
HIST = {"jun": dict(fat=1540, pos=163, ped=170, vis=452, du=22, cli=222, km=13.8), "mai": dict(fat=1590, pos=165, ped=176, vis=465, du=20, cli=226, km=13.4),
        "abr": dict(fat=1640, pos=170, ped=179, vis=480, du=21, cli=233, km=13.1), "jul": dict(fat=1570, pos=165, ped=174, vis=481, du=23, cli=226, km=13.5),
        "ago": dict(fat=1530, pos=160, ped=169, vis=447, du=21, cli=216, km=13.9), "set": dict(fat=1390, pos=155, ped=168, vis=425, du=21, cli=218, km=13.9),
        "out": dict(fat=1480, pos=158, ped=171, vis=437, du=22, cli=220, km=14.3), "nov": dict(fat=1520, pos=160, ped=170, vis=440, du=21, cli=214, km=14.2)}


def _comp(ind: str, cur: float, meses, ate_du: int = 0) -> list:
    """Comparativos: variação do valor do cartão (REALIZADO) sobre o fechamento de cada mês. [(rótulo, var %, valor anterior)]"""
    out = []
    for m in meses:
        h = HIST[m]
        ant = {"vdu": h["vis"] / h["du"], "fdu": h["fat"] / h["du"]}.get(ind, h.get(ind))
        rot = m + (" (bench.)" if m == "jul" and meses[-1] == "jul" else "")
        if ate_du:                                   # mês atual: o realizado do mês de comparação até o mesmo DU (MTD × MTD)
            ant = ant * ate_du / h["du"]
        out.append((rot, (cur / ant - 1) * 100, ant))
    return out


def _cartao_novo(titulo, fmt, vals, *, proj=None, pct=None, ring=None, comp=(), fx_fmt=None, rot_proj="Projeção do mês", valor=None, leg=""):
    """`vals` = REALIZADO por estado (a soma é o total). `proj` = texto da projeção (só mês atual). `pct` = % por estado (meta).
    `ring` = (% , texto) ou None. `comp` = [(rótulo, variação %, valor anterior)]. O "Realizado" só aparece com a projeção embaixo."""
    total = sum(vals.values())
    ff = fx_fmt or fmt
    fx = [[r, _var(v), ("neutro" if round(v) == 0 else "ok" if v > 0 else "alerta"), ff(a)] for r, v, a in comp]
    barras = [[u, vals[u], fmt(vals[u]), (f"{pct[u]:.0f}%" if pct else ""), (_tom(pct[u]) if pct else "")] for u in UFS]
    legenda = f"Realizado{SEP}{rot_proj}{SEP}{proj}" if proj else leg
    an = [("MÊS", ring[0], ring[1])] if ring else []
    return _cartao(titulo, valor or fmt(total), legenda, an, uf_bars=barras, faixa=fx)


def _abas(modo: str) -> tuple[dict, str]:
    """As 3 abas RRM da BAP inteira em cada situação. Devolve (abas, ate) com `ate` = última data dos dados."""
    D = lambda t: dict(zip(UFS, t))
    atual = modo in ("atual", "dia1")
    if modo == "atual":      # 27/11 06:40: 20 de 21 DU com hoje (faturamento, positivação, pedidos); visitas até 26/11 = 19 DU fechados
        M = dict(fat=(590, 470, 280), pf=(99, 91, 74), rf=(93.8, "1,50 mi"), proj_fat="R$ 1,41 mi",
                 pos=(62, 50, 30), pp=(96, 97, 77), rp=(91.4, "163"), proj_pos="149",
                 ped=(68, 54, 33), pe=(102, 98, 87), proj_ped="163",
                 vis=(165, 118, 83), rv=(92.0, "440"), proj_vis="405", dv=19,
                 cli=(96, 70, 46), km=(12.1, 15.8, 17.0), du=20, ate="2026-11-27", meses=("out", "set", "jul"),
                 como="Número principal = realizado do mês. Barras: valor = realizado; % = projeção ÷ meta do mês. Mês atual: comparativo até o mesmo DU (com hoje; visitas e clientes sem hoje).")
    elif modo == "dia1":
        M = dict(fat=(0, 0, 0), pos=(0, 0, 0), ped=(0, 0, 0), vis=(0, 0, 0), dv=1, cli=(0, 0, 0), km=(0, 0, 0), du=1, ate="2026-12-01",
                 meses=(), como="Número principal = realizado do mês, ainda sem nota faturada.")
    elif modo == "fechado":
        M = dict(fat=(640, 535, 305), pf=(102, 97, 86), rf=(98.7, "1,50 mi"), pos=(69, 55, 34), pp=(101, 95, 92), rp=(97.0, "163"),
                 ped=(75, 60, 36), pe=(103, 94, 88), vis=(197, 141, 99), rv=(99.3, "440"), dv=22, cli=(96, 70, 54), km=(11.4, 15.1, 16.4), du=22,
                 ate="2026-10-31", meses=("set", "ago", "jul"), como="Número principal = realizado do mês fechado. Barras: valor = realizado; % = real ÷ meta do mês.")
    elif modo == "escolhido":
        M = dict(fat=(690, 540, 340), pf=(106, 101, 108), rf=(104.7, "1,50 mi"), pos=(72, 56, 37), pp=(103, 98, 99), rp=(101.2, "163"),
                 ped=(76, 61, 37), pe=(104, 99, 102), vis=(219, 154, 108), rv=(109.3, "440"), dv=23, cli=(102, 74, 50), km=(10.6, 13.9, 16.0), du=23,
                 ate="2026-07-31", meses=("jun", "mai", "abr"), como="Número principal = realizado do mês escolhido. Barras: valor = realizado; % = real ÷ meta do mês.")
    else:                    # intervalo 15/10 a 27/11: 32 DU; sem meta (é mensal)
        M = dict(fat=(1150, 920, 530), pos=(100, 80, 51), ped=(130, 104, 62), vis=(235, 170, 123), dv=32, cli=(140, 105, 77), km=(12.0, 15.9, 16.9),
                 du=32, ate="2026-11-27", meses=(), como="Número principal = realizado do intervalo. Barras: participação no total da BAP. Sem meta: ela é mensal.")
    ult = lambda t: sum(t)
    DU_IND = {"fat": 20, "pos": 20, "ped": 20, "vis": 19, "cli": 19} if modo == "atual" else {}      # hoje conta (20º DU) x hoje fora (19º DU), RN-GER-007
    mes = lambda ind, cur: _comp(ind, cur, M["meses"], DU_IND.get(ind, 0)) if M["meses"] else ()
    if modo == "intervalo":
        per = {"fat": 2520, "pos": 227, "ped": 285, "vis": 525, "vdu": 16.6, "cli": 316, "km": 14.1, "fdu": 79}
        leg_per = lambda ind, cur, f: f"per. ant.{SEP2}{_var((cur / per[ind] - 1) * 100)}{SEP2}{f(per[ind])}"
    km_v = sum(M["km"]) / 3
    kmf = lambda x: _dec(x)
    L = (lambda ind, cur, f: leg_per(ind, cur, f)) if modo == "intervalo" else (lambda *a: "")
    fat = _cartao_novo("Faturamento líquido", _brl, D(M["fat"]), proj=M.get("proj_fat"), pct=D(M["pf"]) if M.get("pf") else None, ring=M.get("rf"),
                       comp=mes("fat", ult(M["fat"])), leg=L("fat", ult(M["fat"]), lambda x: _brl(x / 1)))
    pos = _cartao_novo("Positivação", _cnt, D(M["pos"]), proj=M.get("proj_pos"), pct=D(M["pp"]) if M.get("pp") else None, ring=M.get("rp"),
                       comp=mes("pos", ult(M["pos"])), leg=L("pos", ult(M["pos"]), _cnt))
    ped = _cartao_novo("Pedidos faturados", _cnt, D(M["ped"]), proj=M.get("proj_ped"), pct=D(M["pe"]) if M.get("pe") else None,
                       comp=mes("ped", ult(M["ped"])), leg=L("ped", ult(M["ped"]), _cnt))
    vis = _cartao_novo("Visitas", _cnt, D(M["vis"]), proj=M.get("proj_vis"), ring=M.get("rv"), comp=mes("vis", ult(M["vis"])),
                       rot_proj="Proj. do mês (até 26/11)", leg=L("vis", ult(M["vis"]), _cnt))
    vd = ult(M["vis"]) / M["dv"]
    vdu = _cartao_novo("Visitas por dia útil", _dec, {u: v / M["dv"] for u, v in D(M["vis"]).items()}, comp=mes("vdu", vd), fx_fmt=_dec, leg=L("vdu", vd, _dec))
    cli = _cartao_novo("Clientes visitados", _cnt, D(M["cli"]), comp=mes("cli", ult(M["cli"])), leg="até 26/11" if modo == "atual" else L("cli", ult(M["cli"]), _cnt))
    km = _cartao_novo("Km por cliente", _dec, D(M["km"]), comp=mes("km", km_v), fx_fmt=_dec, valor=_dec(km_v), leg=L("km", km_v, _dec))
    fd = ult(M["fat"]) / M["du"]
    fdu = _cartao_novo("Faturamento por DU", _brl, {u: v / M["du"] for u, v in D(M["fat"]).items()}, comp=mes("fdu", fd), leg=L("fdu", fd, _brl))
    spec = (("resultado", "res", "Painel · resultado", [fat, pos, ped]),
            ("produtividade", "prod", "Painel · produtividade", [vis, vdu, cli, km]),
            ("por_dia_util", "du", "Painel · por dia útil", [fdu]))
    abas = {}
    for chave, vk, tit, cards in spec:
        a = _aba(vk, tit, cards)
        dd = a["painel"]["blocos"][0]["dados"]
        dd["sub"] = {vk: ""}
        dd["dados_ate"] = M["ate"]
        dd["como_ler"] = M["como"]
        abas[chave] = a
        a["kpis_export"] = [{"rotulo": c["titulo"], "valor": c["valor"], "detalhe": c["legenda"].replace(SEP, " ").replace(SEP2, " ")} for c in cards]
    return abas, M["ate"]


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
CENAS = {   # modo: (opção marcada, carimbo do dado, DU no mês atual, selo do período fechado, rótulo do botão)
    "atual": ("atual", "27/11/2026 06:40", "20 de 21 DU", "", "Nov/26"),
    "dia1": ("atual", "01/12/2026 06:40", "1 de 22 DU", "", "Dez/26"),
    "fechado": ("ant", "27/11/2026 06:12", "", "Fechado · 22 DU", "Out/26"),
    "escolhido": ("mes", "27/11/2026 06:12", "", "Fechado · 23 DU", "Jul/26"),
    "intervalo": ("int", "27/11/2026 06:40", "", "32 DU", "15/10/26 a 27/11/26"),
}


def _seletor(modo: str, aberto: bool) -> str:
    marca, _q, _d, _s, txt = CENAS[modo]
    atual_rot, ant_rot = ("Dez/26", "Nov/26") if modo == "dia1" else ("Nov/26", "Out/26")
    op = lambda v, nome, extra="": (f'<label class="per-op{" on" if marca == v else ""}"><input type="radio" name="p" value="{v}"{" checked" if marca == v else ""}>'
                                    f'<span class="per-nome">{nome}</span>{extra}</label>')
    meses = "".join(f'<option value="{i + 1}"{" selected" if i + 1 == 7 else ""}>{m}</option>' for i, m in enumerate(MESES))
    return (f'<details class="per-sel"{" open" if aberto else ""}><summary aria-label="Período"><b>{txt}</b></summary>'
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
.per-sel summary{list-style:none;cursor:pointer;display:flex;align-items:center;justify-content:space-between;gap:8px;background-color:var(--c-00000026);color:var(--branco);border-radius:8px;min-height:30px;padding:3px 10px;font-family:inherit;font-size:12px;font-weight:600;line-height:1.2;white-space:nowrap}
.per-sel summary::-webkit-details-marker{display:none}
.per-sel summary span{font-weight:400;opacity:1}
.per-sel summary::after{content:"";width:9px;height:9px;flex:none;border:solid var(--branco);border-width:0 2px 2px 0;transform:translateY(-2px) rotate(45deg) scale(.7)}
.per-pop{position:absolute;right:0;top:calc(100% + 6px);z-index:40;width:340px;background:var(--cartao);color:var(--texto);border-radius:12px;box-shadow:0 8px 28px var(--c-0002);padding:10px;display:flex;flex-direction:column;gap:4px}
.per-op{display:flex;align-items:center;flex-wrap:wrap;gap:6px 8px;min-height:44px;box-sizing:border-box;padding:6px 10px;border-radius:8px;font-size:14px;font-weight:600;cursor:pointer}
.per-op.on{background:var(--verde-claro)}
.per-op input[type=radio]{accent-color:var(--verde-escuro);margin:0;width:18px;height:18px}
.per-op small{margin-left:auto;font-size:13px;font-weight:600;color:var(--suave)}
.per-campos{flex:1 1 100%;display:flex;gap:8px}
.per-campos select,.per-campos input{flex:1;min-width:0;min-height:44px;box-sizing:border-box;border:1px solid var(--borda);border-radius:8px;padding:2px 8px;font:inherit;font-size:14px;color:var(--texto);background:var(--cartao)}
.per-bar{display:flex;gap:8px;padding:6px 2px 0;border-top:1px solid var(--borda);margin-top:4px}
.bc3-faixa .bc3-selo.ok{color:var(--faixa-texto)}
.anel-sub{font-size:12px}
.aviso a{color:inherit;font-weight:700}
.rc-leg b{color:var(--texto);font-weight:700}
.rc-leg .rc-proj{display:block}
.rc-leg .fr{color:var(--suave)}
.rc-leg .fr+b{margin:0 .3em}
.rc-topo,.rc-faixa{background:var(--ok-claro)}
.rc-faixa b{font-weight:600}
.rc-faixa b.t-neutro{color:var(--suave)}
.rc-leg b.t-ok,.rc-leg b.t-alerta{font-weight:600}
.rc-leg b.t-ok{color:var(--ok)}.rc-leg b.t-alerta{color:var(--al)}
@media(max-width:700px){
  .per-sel summary{min-height:var(--alvo);width:100%;box-sizing:border-box}
  .bc3-filtros{position:relative}
  .per-sel{position:static}
  .per-pop{left:0;right:0;width:auto;top:calc(100% + 4px)}
  .per-bar .bc3-bt{flex:1;justify-content:center}
}
"""
CSS_DIA1 = """
body.uma-tela .painel-corpo .rrm{flex:none;grid-auto-rows:auto;align-content:start;align-items:start}
.rrm .rc-faixa,.rrm .rc-filete,.rrm .rc-barras,.rrm .rc-legb,.rrm .rc-aneis,.rrm .rc-leg{display:none}
.rrm .rc{min-height:0}.rrm:not(.rrm-recorte) .rc-topo{height:auto;padding-bottom:14px}
"""
CSS_INT = ".rrm .rc-faixa{display:none}.rrm .rc-leg{height:auto}.rrm:not(.rrm-recorte) .rc-topo{height:auto;padding-bottom:14px}\n"


def _aplicar(html: str, modo: str, aberto: bool) -> str:
    marca, quando, du, selo, txt = CENAS[modo]
    html = re.sub(r'<nav class="bc3-uf" aria-label="Mês">.*?</nav>', lambda m: _seletor(modo, aberto), html, count=1, flags=re.S)
    if "per-sel" not in html:
        html = html.replace('<div class="bc3-filtros">', '<div class="bc3-filtros">' + _seletor(modo, aberto), 1)
    ufs = ('<form class="bc3-sel" method="get" action="/painel"><select name="sup" aria-label="Supervisor"><option>Todos os supervisores</option></select></form>'
           '<nav class="bc3-uf" aria-label="Filtro por estado"><a href="#" class="on">BAP</a><a href="#">AM</a><a href="#">MA</a><a href="#">PA</a></nav>')
    html = re.sub(r'(<details class="per-sel".*?</details>)', lambda m: m.group(1) + ufs, html, count=1, flags=re.S)
    dia, hora = quando.split(" ")
    fim = f' · {du}' if du else f' · <span class="bc3-selo ok">{selo}</span>'
    html = re.sub(r'<span class="bc3-quando".*?</span></span>|<span class="bc3-quando".*?</span>(?=\s*\n)',
                  f'<span class="bc3-quando"><span class="d-pc">{quando}</span><span class="d-cel">{dia[:5]} {hora}</span>{fim}</span>', html, count=1, flags=re.S)

    def leg(m):
        t = m.group(2)
        if SEP2 in t:
            r, v, f = t.split(SEP2)
            return f'<div class="rc-leg"><span class="fr">{r}</span> <b class="t-{"ok" if v.startswith("+") else "alerta"}">{v}</b> {f}</div>'
        partes = t.split(SEP)
        if len(partes) == 3:
            return f'<div class="rc-leg">{partes[0]}<span class="rc-proj">{partes[1]} <b>{partes[2]}</b></span></div>'
        return f'<div class="rc-leg">{partes[0]}</div>'
    html = re.sub(r'<div class="rc-leg"(?: title="([^"]*)")?>(.*?)</div>', leg, html, flags=re.S)
    html = re.sub(r'<div class="rc-legb">.*?</div>', "", html, flags=re.S)           # a legenda das barras vai uma vez só para o ⓘ do título
    if modo == "dia1":
        html = html.replace('<section class="rrm', '<p class="aviso atencao">Ainda sem faturamento em dezembro. <a href="/painel?aba=resultado&amp;mes=ant">Ver novembro (fechado)</a></p>\n<section class="rrm', 1)
    css = CSS + (CSS_DIA1 if modo == "dia1" else "") + (CSS_INT if modo == "intervalo" else "")
    return html.replace("</style>", css + "</style>", 1)


def main(saida: Path) -> None:
    saida.mkdir(parents=True, exist_ok=True)
    for letra, modo, aberto in (("a", "atual", False), ("b", "dia1", False), ("c", "fechado", False), ("d", "escolhido", False), ("e", "intervalo", True)):
        pgs = simular_farol.paginas(pacote(modo), [("admin", "/painel?aba=resultado"), ("admin", "/painel?aba=produtividade")])
        assert pgs[0][0] == 200 and pgs[1][0] == 200, modo
        (saida / f"{letra}1.html").write_text(_aplicar(pgs[0][1], modo, aberto), encoding="utf-8")
        (saida / f"{letra}2.html").write_text(_aplicar(pgs[1][1], modo, False), encoding="utf-8")      # Produtividade: seletor sempre fechado
    print("ok", saida)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
