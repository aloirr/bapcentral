"""T-0039 (contrato §10.14): pacote fictício do Painel Executivo com `rotulo`, `supervisores`, `por_supervisor` e `mes_anterior`.
Supervisores e números 100% inventados (regra 6), mas com a forma e o formato do que o PC manda ("R$ 1,48 mi", "R$ 518 mil").
Cada recorte tem um valor próprio (constantes V_*), para o teste saber de onde o número veio.

O `mes_anterior` espelha o que o PC devolve para um mês fechado: sem projeção, sem "hoje", sem anel MTD, série até OUT.
Nada disso é reescrito pela web (o contrato proíbe): a fixture já nasce assim."""
import re
from copy import deepcopy

from conftest import _aba, _cartao
from painel22_fixture import pacote_completo, painel_completo

SUPS = ["Supervisor Alfa", "Supervisor Beta", "Supervisor Gama"]
PAINEIS_SUP = ("resumo", "faturamento", "volume", "positivacao", "itens", "markup")

V_BAP, V_ANT = "R$ 1,48 mi", "R$ 1,52 mi"                           # Real da BAP inteira: mês atual (projeção) e mês fechado
V_SUP = ["R$ 666 mil", "R$ 518 mil", "R$ 296 mil"]                  # Real de cada supervisor no mês atual
V_ANT_SUP = ["R$ 684 mil", "R$ 532 mil", "R$ 304 mil"]              # e no mês fechado
V_UF = {"AM": "R$ 650 mil", "PA": "R$ 310 mil"}                     # cartão por estado (RRM) no mês atual
V_UF_ANT = {"AM": "R$ 640 mil", "PA": "R$ 345 mil"}                 # e no mês fechado
DESAFIO_SUP = ["R$ 675 mil", "R$ 525 mil", "R$ 300 mil"]

_CMP_ATUAL = [["out", "+3%", "ok", "R$ 1,44 mi"], ["set", "-4%", "alerta", "R$ 1,54 mi"], ["jul (bench.)", "-6%", "alerta", "R$ 1,57 mi"]]
_CMP_FECHADO = [["set", "+4%", "ok", "R$ 1,46 mi"], ["ago", "-3%", "alerta", "R$ 1,57 mi"], ["jul (bench.)", "-6%", "alerta", "R$ 1,62 mi"]]
_LEG_META = "atingimento da meta do mês (projeção ÷ meta)"
_LEG_META_FECHADO = "atingimento da meta do mês (real ÷ meta)"


def _barras_uf(valores, textos, pcts=None):
    tom = lambda p: "ok" if p >= 100 else ("atencao" if p >= 80 else "alerta")
    total = sum(valores)
    return [[u, v, t, (f"{p}%" if pcts else f"{v * 100 / total:.0f}%"), (tom(p) if pcts else "")]
            for u, v, t, p in zip(("AM", "MA", "PA"), valores, textos, pcts or (0, 0, 0))]


def _cartoes(fechado: bool) -> dict:
    """Os cartões RRM das 3 abas, da BAP inteira. Fechado: sem anel MTD, sem "proj.", legendas do PC ("real ÷ meta")."""
    leg = _LEG_META_FECHADO if fechado else _LEG_META
    cmp3 = _CMP_FECHADO if fechado else _CMP_ATUAL
    fat = _barras_uf((650, 520, 310) if not fechado else (640, 535, 345), ("R$ 650 mil", "R$ 520 mil", "R$ 310 mil") if not fechado
                     else ("R$ 640 mil", "R$ 535 mil", "R$ 345 mil"), (104, 96, 78) if not fechado else (102, 97, 91))
    pos = _barras_uf((69, 55, 34), ("69", "55", "34"), (101, 95, 92))
    ped = _barras_uf((75, 60, 36), ("75", "60", "36"), (103, 94, 88))
    vis = _barras_uf((140, 100, 70), ("140", "100", "70"))
    du = _barras_uf((31, 25, 15), ("R$ 31 mil", "R$ 25 mil", "R$ 15 mil"))
    c = lambda *a, **k: _cartao(*a, **k)
    if fechado:
        res = [c("Faturamento líquido", V_ANT, "real ÷ meta", [("MÊS", 101.3, "R$ 1,50 mi")], uf_bars=fat, faixa=cmp3),
               c("Positivação", "158", "real ÷ meta", [("MÊS", 97.0, "163")], uf_bars=pos,
                 faixa=[["set", "+2%", "ok", "155"], ["ago", "-1%", "alerta", "160"], ["jul (bench.)", "-4%", "alerta", "165"]]),
               c("Pedidos faturados", "171", "real do mês", uf_bars=ped,
                 faixa=[["set", "+5%", "ok", "163"], ["ago", "+1%", "ok", "169"], ["jul (bench.)", "-2%", "alerta", "174"]])]
        prod = [c("Visitas", "437", "real do mês", [("MÊS", 70.5, "620")], uf_bars=vis,
                  faixa=[["set", "+3%", "ok", "425"], ["ago", "-2%", "alerta", "447"], ["jul (bench.)", "-9%", "alerta", "481"]])]
        dia = [c("Faturamento por DU", "R$ 69 mil", "média por dia útil do mês", uf_bars=du,
                 faixa=[["set", "+4%", "ok", "R$ 66 mil"], ["ago", "-3%", "alerta", "R$ 71 mil"], ["jul (bench.)", "-6%", "alerta", "R$ 75 mil"]])]
    else:
        res = [c("Faturamento líquido · proj.", V_BAP, "projeção do mês", [("MTD", 68.0, "R$ 1,02 mi"), ("MÊS", 98.7, "R$ 1,50 mi")],
                 uf_bars=fat, faixa=cmp3),
               c("Positivação", "158", "projeção do mês", [("MTD", 69.0, "112"), ("MÊS", 97.0, "163")], uf_bars=pos,
                 faixa=[["out", "+2%", "ok", "155"], ["set", "-1%", "alerta", "160"], ["jul (bench.)", "-4%", "alerta", "165"]]),
               c("Pedidos faturados · proj.", "171", "projeção do mês", uf_bars=ped,
                 faixa=[["out", "+5%", "ok", "163"], ["set", "+1%", "ok", "169"], ["jul (bench.)", "-2%", "alerta", "174"]])]
        prod = [c("Visitas", "310", "real do mês", [("MÊS", 70.5, "440")], uf_bars=vis,
                  faixa=[["out", "+3%", "ok", "301"], ["set", "-2%", "alerta", "316"], ["jul (bench.)", "-9%", "alerta", "340"]])]
        dia = [c("Faturamento por DU", "R$ 70 mil", "média por dia útil do mês", uf_bars=du,
                 faixa=[["out", "+3%", "ok", "R$ 68 mil"], ["set", "-4%", "alerta", "R$ 73 mil"], ["jul (bench.)", "-6%", "alerta", "R$ 75 mil"]])]
    for lista in (res, prod, dia):
        for k in lista:
            if k["estados"]:
                k["estados"]["legenda"] = leg if lista is res else "participação no total da BAP"
    return {"resultado": res, "produtividade": prod, "por_dia_util": dia}


def _abas(fechado: bool) -> dict:
    cs = _cartoes(fechado)
    abas = {"resultado": _aba("res", "Painel · resultado", cs["resultado"]),
            "produtividade": _aba("prod", "Painel · produtividade", cs["produtividade"]),
            "por_dia_util": _aba("du", "Painel · por dia útil", cs["por_dia_util"])}
    sub = ("visão absoluta · outubro fechado (22 dias úteis) · variação × mês anterior" if fechado
           else "visão absoluta · novembro até 27/11 (19 de 21 dias úteis) · variação × mês fechado")
    for chave, a in abas.items():
        d = a["painel"]["blocos"][0]["dados"]
        d["sub"] = {k: sub for k in d["sub"]}
        if fechado:
            d.update(comp="2026-10", mes=10, dados_ate="2026-10-31")
        a["kpis_export"] = [{"rotulo": k["titulo"], "valor": k["valor"], "detalhe": k["legenda"]} for k in cs[chave]]
    uf_v = V_UF_ANT if fechado else V_UF
    abas["resultado"]["recortes"] = {"uf": {u: {"cartoes": [_sem_estados(_cartao(
        "Faturamento líquido" if fechado else "Faturamento líquido · proj.", v, "real ÷ meta" if fechado else "projeção do mês",
        faixa=_CMP_FECHADO if fechado else _CMP_ATUAL))]} for u, v in uf_v.items()}}
    return abas


def _sem_estados(c):
    c["estados"] = None
    return c


def _kpis(painel: dict, real: str, desafio: str, detalhe: str) -> None:
    """Os cartões da faixa de uma aba de painel (e dos recortes dela), com valores formatados como no PC."""
    for corpo in [painel, *(painel.get("recortes") or {}).values()]:
        for k in corpo.get("kpis") or []:
            if k["rotulo"] == "Real":
                k["valor"], k["detalhe"] = real, detalhe
            else:
                k["valor"] = desafio


def _corpo_de(painel: dict, real: str, desafio: str, detalhe: str) -> dict:
    c = deepcopy({"kpis": painel["kpis"], "painel": painel["painel"]})
    _kpis(c, real, desafio, detalhe)
    return c


# ---- o mês fechado: o que o PC devolve para um mês passado (sem projeção, série até OUT)
_TROCAS = {"Faturamento projetado": "Faturamento líquido", "% PROJ.": "% META", "ating. projetado": "ating. real",
           "proj. R$ 780 mil de R$ 1,5 mi": "real R$ 1,52 mi de R$ 1,5 mi", "No ritmo de hoje o mês fecha abaixo do desafio.": "O mês fechou acima do desafio.",
           "A projeção está 48% abaixo do desafio.": "O realizado ficou 1% acima do desafio.", "Projeção menos o desafio.": "Real menos o desafio.",
           "projeção do mês": "real do mês", "JUL": "JUN", "AGO": "JUL", "SET": "AGO", "OUT": "SET", "NOV": "OUT"}


def _fechar(o):
    """Percorre o que o PC mandaria para o mês fechado e tira "projeção" e "hoje"; a série do gráfico termina em OUT."""
    if isinstance(o, dict):
        return {k: _fechar(v) for k, v in o.items()}
    if isinstance(o, list):
        return [_fechar(v) for v in o]
    return _TROCAS.get(o, o) if isinstance(o, str) else o


def tem_projecao(o) -> bool:
    """True se alguma frase do dado fala de projeção ou de "hoje" (o mês fechado nunca fala)."""
    if isinstance(o, dict):
        return any(tem_projecao(v) for v in o.values())
    if isinstance(o, list):
        return any(tem_projecao(v) for v in o)
    return isinstance(o, str) and re.search(r"proje|hoje|proj\.", o, re.I) is not None


def rel_painel39() -> dict:
    rel = painel_completo()
    for pn in rel["paineis"].values():                                       # o PC manda o % com 1 casa (pct1)
        for b in (pn.get("painel") or {}).get("blocos") or []:
            for c in b.get("colunas") or []:
                if c["tipo"] == "pct":
                    c["tipo"] = "pct1"
            for sr in (b.get("grafico") or {}).get("series", []):                # gráficos em R$ mil, como no PC
                sr["valores"] = [x * 20000.0 for x in sr["valores"]]
        _kpis(pn, V_BAP, "R$ 1,50 mi", "projeção do mês")
    rel["rotulo"] = "NOV/2026"
    rel["abas"] = _abas(False)
    rel["supervisores"] = list(SUPS)
    rel["por_supervisor"] = {s: {"paineis": {k: _corpo_de(rel["paineis"][k], V_SUP[i], DESAFIO_SUP[i], "projeção do mês")
                                             for k in PAINEIS_SUP}} for i, s in enumerate(SUPS)}
    ps = _fechar(deepcopy(rel["paineis"]))
    for p in ps.values():
        _kpis(p, V_ANT, "R$ 1,50 mi", "real do mês")
    ant = {"ano": 2026, "mes": 10, "fechado": True, "rotulo": "OUT/2026", "montado_em": "2026-11-30T06:12:00-04:00",
           "abas": _abas(True), "paineis": ps, "supervisores": list(SUPS)}
    ant["por_supervisor"] = {s: {"paineis": {k: _corpo_de(ps[k], V_ANT_SUP[i], DESAFIO_SUP[i], "real do mês") for k in PAINEIS_SUP}}
                             for i, s in enumerate(SUPS)}
    rel["mes_anterior"] = ant
    return rel


def pacote39() -> dict:
    p = pacote_completo()
    p["gerado_em"] = "2026-11-30T06:40:00-04:00"
    p["relatorios"]["vc_painel"] = rel_painel39()
    return p
