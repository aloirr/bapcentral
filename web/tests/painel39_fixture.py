"""T-0039 (contrato §10.14): pacote fictício do Painel Executivo com `rotulo`, `supervisores`, `por_supervisor` e `mes_anterior`.
Supervisores e números 100% inventados (regra 6). Os valores de cada recorte têm marca própria, para o teste saber de onde veio."""
from copy import deepcopy

from conftest import _aba, _cartao
from painel22_fixture import painel_completo, pacote_completo

SUPS = ["Supervisor Alfa", "Supervisor Beta", "Supervisor Gama"]
PAINEIS_SUP = ("resumo", "faturamento", "volume", "positivacao", "itens", "markup")


def _marca_kpis(corpo: dict, marca: str) -> dict:
    """Troca o valor dos kpis (e do primeiro gráfico) por `marca`, para saber de onde o número veio."""
    for k in corpo.get("kpis") or []:
        k["valor"] = f"{marca} {k['rotulo']}"
    return corpo


def _corpo_de(painel: dict, marca: str) -> dict:
    c = deepcopy({"kpis": painel["kpis"], "painel": painel["painel"]})
    return _marca_kpis(c, marca)


def _abas_fechado() -> dict:
    """As 3 abas RRM do mês fechado: sem anel MTD, sem 'proj.', comparação set/ago/jul, e recortes por estado."""
    cmp3 = [["set", "+4%", "ok", "R$ 1,42 mi"], ["ago", "-3%", "alerta", "R$ 1,53 mi"], ["jul (bench.)", "-6%", "alerta", "R$ 1,57 mi"]]
    res = [_cartao("Faturamento líquido", "R$ 1,48 mi", "real ÷ meta", [("MÊS", 98.7, "R$ 1,50 mi")], faixa=cmp3),
           _cartao("Positivação", "158", "real ÷ meta", [("MÊS", 97.0, "163")], faixa=cmp3)]
    abas = {"resultado": _aba("res", "Painel · resultado", res),
            "produtividade": _aba("prod", "Painel · produtividade", [_cartao("Visitas", "437", "real do mês", faixa=cmp3)]),
            "por_dia_util": _aba("du", "Painel · por dia útil", [_cartao("Faturamento por DU", "R$ 67 mil", faixa=cmp3)])}
    for c in res + [x for a in abas.values() for x in a["painel"]["blocos"][0]["dados"].get("prod", [])]:
        if c.get("estados"):
            c["estados"]["legenda"] = "atingimento da meta do mês (real ÷ meta)"          # a legenda do mês fechado vem do PC
    for a in abas.values():
        d = a["painel"]["blocos"][0]["dados"]
        for lista in (d.get("res"), d.get("prod"), d.get("du")):
            for c in lista or []:
                if c.get("estados"):
                    c["estados"]["legenda"] = "atingimento da meta do mês (real ÷ meta)"
        d.update(comp="2026-10", mes=10, dados_ate="2026-10-31")
        d["sub"] = {k: "visão absoluta · outubro fechado (22 dias úteis) · variação × mês anterior" for k in d["sub"]}
        a["kpis_export"] = [{"rotulo": "EXPORT-ANT", "valor": "R$ 9 mil", "detalhe": "só da BAP"}]
    abas["resultado"]["recortes"] = {"uf": {u: {"cartoes": [_cartao("Faturamento líquido", f"R$ 5{i}0 mil", "real ÷ meta", faixa=cmp3)]}
                                             for i, u in enumerate(("AM", "PA"))}}
    return abas


def rel_painel39() -> dict:
    rel = painel_completo()
    for pn in rel["paineis"].values():                                       # o PC manda o % com 1 casa (pct1)
        for b in (pn.get("painel") or {}).get("blocos") or []:
            for c in b.get("colunas") or []:
                if c["tipo"] == "pct":
                    c["tipo"] = "pct1"
    rel["rotulo"] = "NOV/2026"
    rel["abas"]["resultado"]["kpis_export"] = [{"rotulo": "EXPORT-BAP", "valor": "R$ 165 mil", "detalhe": "projeção do mês"}]
    rel["abas"]["resultado"]["recortes"] = {"uf": {u: {"cartoes": [_cartao("Faturamento líquido · proj.", f"R$ 1{i}0 mil UF-{u}", "projeção do mês")]}
                                                    for i, u in enumerate(("AM", "PA"))}}
    rel["supervisores"] = list(SUPS)
    rel["por_supervisor"] = {s: {"paineis": {k: _corpo_de(rel["paineis"][k], f"SUP{i}") for k in PAINEIS_SUP}}
                             for i, s in enumerate(SUPS)}
    ps = deepcopy(rel["paineis"])
    ant = {"ano": 2026, "mes": 10, "fechado": True, "rotulo": "OUT/2026", "montado_em": "2026-11-30T06:12:00-04:00",
           "abas": _abas_fechado(), "paineis": ps, "supervisores": list(SUPS)}
    for p in ps.values():
        for k in p.get("kpis") or []:
            k["valor"] = f"ANT {k['rotulo']}"
    ant["por_supervisor"] = {s: {"paineis": {k: _corpo_de(ps[k], f"ANTSUP{i}") for k in PAINEIS_SUP}} for i, s in enumerate(SUPS)}
    rel["mes_anterior"] = ant
    return rel


def pacote39() -> dict:
    p = pacote_completo()
    p["gerado_em"] = "2026-11-30T06:40:00-04:00"
    p["relatorios"]["vc_painel"] = rel_painel39()
    return p
