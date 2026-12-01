"""T-0069 (contrato §10.14.8 a §10.14.14): o pacote fictício do Painel Executivo com o filtro de tempo.

Sobre o pacote da T-0039 (`painel39_fixture`) acrescenta: `tempo` em cada cartão e no topo, `historico_meses`, a série diária
(`vc_painel_serie`, ids inteiros fictícios) e dois meses do histórico (`vc_painel_mes_*`). Hoje = 27/11/2026 (sexta).
Tudo inventado (regra 6): ids de cliente 1 a 40, nada de nome, CNPJ ou código do ERP.
"""
from __future__ import annotations

import calendar
from copy import deepcopy
from datetime import date, timedelta

from painel39_fixture import pacote39

HOJE = date(2026, 11, 27)
DE = date(2025, 10, 1)
UFS = ["AM", "MA", "PA", ""]
CHAVES = {"res": ["fat", "pos", "ped"], "prod": ["vis"], "du": ["fat"]}


def calendario(feriados: dict | None = None, ate: date = HOJE) -> dict:
    """14 meses (out/25 a nov/26), seg a sex menos os feriados dados ({"AAAA-MM": [iso]})."""
    out, d = {}, DE
    while d <= ate:
        k = f"{d.year:04d}-{d.month:02d}"
        fer = (feriados or {}).get(k, [])
        uteis = sum(1 for n in range(1, calendar.monthrange(d.year, d.month)[1] + 1) if date(d.year, d.month, n).weekday() < 5)
        out[k] = {"du": uteis - sum(1 for f in fer if date.fromisoformat(f).weekday() < 5), "feriados": list(fer)}
        d = (d.replace(day=28) + timedelta(days=4)).replace(day=1)
    return out


def tempo_topo(primeira_nota="2026-11-03") -> dict:
    return {"versao_tempo": 1, "hoje": "2026-11-27", "dados_ate_a": "2026-11-27", "dados_ate_b": "2026-11-26",
            "du": {"mes": 21, "passados_a": 20, "fechados_b": 19}, "primeira_nota_do_mes": primeira_nota,
            "calendario": calendario(), "intervalo": {"meses_max": 12, "de": DE.isoformat(), "ate": "2026-11-27"}}


def _val(v, t):
    return {"valor": v, "texto": t}


def tempo_cartao(c: dict, fechado: bool) -> dict:
    """O `tempo` de um cartão: o número que o cartão já mostra vira o realizado; a projeção só no mês atual."""
    tit = c["titulo"].replace(" · proj.", "")
    comp = [{"rotulo": f[0], "ano": 2026, "mes": 10, "ate_du": None if fechado else 20, "ate_data": None if fechado else "2026-10-28",
             "valor": 1.0, "texto": f[3], "var": ("0%" if f[1] == "+2%" else f[1]), "tom": ("" if f[1] == "+2%" else f[2])}
            for f in c["faixa"]]
    for i, k in enumerate(comp):
        k["mes"] = (10 - i) if not fechado else (9 - i)
        k["mes"] = k["mes"] if k["mes"] >= 1 else 12
        k["ate_data"] = None if fechado else f"2026-{k['mes']:02d}-28"
    meta = (c["aneis"][-1] if c["aneis"] else None)
    real = {"fat": "R$ 1,34 mi", "pos": "149", "ped": "163", "vis": "310"}.get(c.get("chave", ""), c["valor"])
    if c["titulo"].startswith("Faturamento por DU"):
        real = "R$ 66 mil"
    tem_proj = not fechado and c.get("chave") in ("fat", "pos", "ped", "vis") and not c["titulo"].startswith("Faturamento por DU")
    b = tem_proj and c["chave"] == "vis"
    return {"titulo": tit, "realizado": _val(1340000.0, c["valor"] if fechado else real),
            "projecao": _val(1410000.0, "405" if b else c["valor"]) if tem_proj else None,
            "meta": _val(1500000.0, meta[2]) if meta else None, "ating": float(meta[1]) if meta else None,
            "grupo": "B" if b else "A", "du": 22 if fechado else (19 if b else 20), "periodo": " · até 26/11" if b else "", "comparativo": comp}


def _chaves(cartoes: list, visao: str) -> None:
    for c, k in zip(cartoes, CHAVES[visao]):
        c["chave"] = k


def com_tempo(corpo: dict, fechado: bool) -> None:
    """Põe `chave` e `tempo` em todo cartão das 3 abas e dos recortes por estado de um corpo (mês atual ou fechado)."""
    for ch, vis in (("resultado", "res"), ("produtividade", "prod"), ("por_dia_util", "du")):
        a = corpo["abas"][ch]
        d = a["painel"]["blocos"][0]["dados"]
        _chaves(d[vis], vis)
        for c in d[vis]:
            c["tempo"] = tempo_cartao(c, fechado)
        for r in ((a.get("recortes") or {}).get("uf") or {}).values():
            _chaves(r["cartoes"], vis)
            for c in r["cartoes"]:
                c["tempo"] = tempo_cartao(c, fechado)


def serie() -> dict:
    """14 meses de série diária fictícia: 40 clientes, 4 pedidos por cliente-dia no máximo; um cliente que compra e devolve."""
    dias = (HOJE - DE).days
    ind: dict = {k: {"linhas": []} for k in ("res.fat", "res.pos", "res.ped", "prod.vis", "prod.cli", "prod.km")}
    for n in range(dias + 1):
        d = DE + timedelta(days=n)
        if d.weekday() >= 5:
            continue
        for u in range(3):
            ind["res.fat"]["linhas"].append([n, u, 1000.0 * (u + 1) + (n % 7) * 10])
            ind["prod.vis"]["linhas"].append([n, u, 3 + u])
            ind["prod.km"]["linhas"].append([n, u, 12.0 + u, 1.0])
        cli = 1 + (n * 7) % 40
        ind["res.pos"]["linhas"].append([n, n % 3, cli, 500.0 + n % 5])
        ind["res.ped"]["linhas"].append([n, n % 3, 1 + n, 500.0 + n % 5])
        ind["prod.cli"]["linhas"].append([n, n % 3, cli])
    d_ant = (date(2026, 10, 5) - DE).days
    ind["res.pos"]["linhas"] += [[d_ant, 0, 99, 1000.0], [d_ant + 40, 0, 99, -1000.0]]        # cliente 99: compra em out, devolve em nov
    meta = lambda t, g, f, **k: {"titulo": t, "tipo": k.pop("tipo"), "grupo": g, "formato": f, **k}
    ind["res.fat"].update(meta("Faturamento líquido", "A", "moeda_compacta", tipo="soma"))
    ind["res.pos"].update(meta("Positivação", "A", "inteiro", tipo="distintos_positivos"))
    ind["res.ped"].update(meta("Pedidos faturados", "A", "inteiro", tipo="distintos_positivos"))
    ind["prod.vis"].update(meta("Visitas", "B", "inteiro", tipo="soma"))
    ind["prod.cli"].update(meta("Clientes visitados", "B", "inteiro", tipo="distintos"))
    ind["prod.km"].update(meta("Km por cliente", "B", "decimal1", tipo="razao"))
    ind["res.ticket"] = meta("Ticket por cliente", "A", "moeda_compacta", tipo="divisao", num="res.fat", den="res.pos")
    ind["du.fat"] = meta("Faturamento por DU", "A", "moeda_compacta", tipo="por_du", base="res.fat")
    ind["prod.vdu"] = meta("Visitas por dia útil", "B", "decimal1", tipo="por_du", base="prod.vis")
    ind["res.inad"] = {"titulo": "Inadimplência", "tipo": "sem_intervalo", "motivo": "foto"}
    return {"titulo": "Painel Executivo · série diária", "versao_serie": 1, "ano": 2026, "mes": 11, "de": DE.isoformat(),
            "ate": "2026-11-27", "ate_b": "2026-11-26", "ufs": UFS, "indicadores": ind}


def historico(meses=((2026, 9), (2026, 8))) -> list:
    rot = ("JAN", "FEV", "MAR", "ABR", "MAI", "JUN", "JUL", "AGO", "SET", "OUT", "NOV", "DEZ")
    cal = calendario()
    itens = [{"ano": 2026, "mes": 10, "rotulo": "OUT/2026", "du": cal["2026-10"]["du"], "fechado": True,
              "montado_em": "2026-11-30T06:12:00-04:00", "rid": None}]
    for a, m in meses:
        itens.append({"ano": a, "mes": m, "rotulo": f"{rot[m - 1]}/{a}", "du": cal[f"{a}-{m:02d}"]["du"], "fechado": True,
                      "montado_em": "2026-11-02T06:45:00-04:00", "rid": f"vc_painel_mes_{a}_{m:02d}"})
    return itens


def mes_historico(ano: int, mes: int) -> dict:
    """O corpo de um mês do histórico: o do `mes_anterior` com o ano e o mês trocados e o `titulo` (§10.14.11)."""
    rot = ("JAN", "FEV", "MAR", "ABR", "MAI", "JUN", "JUL", "AGO", "SET", "OUT", "NOV", "DEZ")
    c = deepcopy(pacote69()["relatorios"]["vc_painel"]["mes_anterior"])
    c.update(ano=ano, mes=mes, rotulo=f"{rot[mes - 1]}/{ano}", montado_em="2026-11-02T06:45:00-04:00",
             titulo=f"Painel Executivo · {rot[mes - 1]}/{ano}")
    for a in c["abas"].values():
        a["painel"]["blocos"][0]["dados"].update(ano=ano, mes=mes)
    c.pop("supervisores", None)
    c.pop("por_supervisor", None)
    return c


def pacote69(primeira_nota="2026-11-03", historico_ok=True) -> dict:
    p = pacote39()
    rel = p["relatorios"]["vc_painel"]
    com_tempo(rel, False)
    com_tempo(rel["mes_anterior"], True)
    rel["tempo"] = tempo_topo(primeira_nota)
    if historico_ok:
        rel["historico_meses"] = historico()
    return p


def pacote69_completo(**kw) -> dict:
    """Pacote com a série e dois meses do histórico (set e ago), como o robô novo manda (formato 2)."""
    p = pacote69(**kw)
    p["relatorios"]["vc_painel_serie"] = serie()
    for a, m in ((2026, 9), (2026, 8)):
        p["relatorios"][f"vc_painel_mes_{a}_{m:02d}"] = mes_historico(a, m)
    return p


def pacote69_dia1() -> dict:
    """O estado real do dia 1º (FT1): mês novo sem nota (`primeira_nota_do_mes` vazio), cartões do mês atual zerados, sem
    anel, projeção, comparativo nem barras; o mês anterior segue fechado. Hoje = 01/12/2026 (terça)."""
    p = pacote69_completo(primeira_nota=None)
    rel = p["relatorios"]["vc_painel"]
    p["gerado_em"] = "2026-12-01T06:40:00-04:00"
    rel["rotulo"] = "DEZ/2026"
    for ch, vis in (("resultado", "res"), ("produtividade", "prod"), ("por_dia_util", "du")):
        a = rel["abas"][ch]
        d = a["painel"]["blocos"][0]["dados"]
        d.update(ano=2026, mes=12)
        for c in d[vis]:
            moeda = c["valor"].startswith("R$")
            c.update(valor="R$ 0" if moeda else "0", legenda="", aneis=[], faixa=[], estados=None)
            c["tempo"].update(realizado=_val(0.0, c["valor"]), projecao=None, meta=None, ating=None, comparativo=[], du=1)
        a["recortes"] = {}
    rel["tempo"]["calendario"] = calendario(ate=date(2026, 12, 1))
    ma = rel["mes_anterior"]                                    # em dezembro, o mês anterior é novembro
    ma.update(ano=2026, mes=11, rotulo="NOV/2026", montado_em="2026-12-01T06:12:00-04:00")
    for a in ma["abas"].values():
        a["painel"]["blocos"][0]["dados"].update(ano=2026, mes=11)
    cal = rel["tempo"]["calendario"]
    rot = ("JAN", "FEV", "MAR", "ABR", "MAI", "JUN", "JUL", "AGO", "SET", "OUT", "NOV", "DEZ")
    rel["historico_meses"] = [{"ano": 2026, "mes": m, "rotulo": f"{rot[m - 1]}/2026", "du": cal[f"2026-{m:02d}"]["du"], "fechado": True,
                               "montado_em": "2026-12-01T06:12:00-04:00", "rid": None if m == 11 else f"vc_painel_mes_2026_{m:02d}"}
                              for m in (11, 10, 9)]
    for k in [k for k in p["relatorios"] if k.startswith("vc_painel_mes_")]:
        del p["relatorios"][k]
    for m in (10, 9):
        p["relatorios"][f"vc_painel_mes_2026_{m:02d}"] = mes_historico(2026, m)
    p["relatorios"]["vc_painel_serie"].update(mes=12, ate="2026-12-01", ate_b="2026-11-30")
    rel["tempo"].update(hoje="2026-12-01", dados_ate_a="2026-12-01", dados_ate_b="2026-11-30",
                        du={"mes": 22, "passados_a": 1, "fechados_b": 0},
                        intervalo={"meses_max": 12, "de": DE.isoformat(), "ate": "2026-12-01"})
    return p
