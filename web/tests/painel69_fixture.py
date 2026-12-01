"""T-0069 (contrato §10.14.8 a §10.14.14): o pacote fictício do Painel Executivo com o filtro de tempo.

Sobre o pacote da T-0039 (`painel39_fixture`: painéis, supervisores) monta as 3 abas RRM de cada mês com números PRÓPRIOS por mês
(`abas_do_mes`), o `tempo` de cada cartão e do topo, `historico_meses`, a série diária (`vc_painel_serie`) e meses do histórico.
Mês atual = nov/26, hoje = 27/11/2026 (sexta), 20 de 21 DU. Tudo inventado (regra 6): ids inteiros, nada de nome, CNPJ ou código.

Regras que a fixture respeita (RN-GER-007): projeção = real ÷ DU passados (com hoje) × DU do mês no grupo A (faturamento, positivação,
pedidos); grupo B (visitas, clientes) conta até ontem: real ÷ 19 DU fechados × 21; razões e médias não têm projeção; no mês atual o
comparativo vai até o mesmo DU (MTD × MTD) e nas razões compara com o mês fechado; mês fechado não tem projeção.
"""
from __future__ import annotations

import calendar
from copy import deepcopy
from datetime import date, timedelta

from painel39_fixture import pacote39

from app import intervalo

HOJE = date(2026, 11, 27)
DE = date(2025, 10, 1)
UFS = ["AM", "MA", "PA", ""]
SHARE = {"AM": 0.46, "MA": 0.34, "PA": 0.20}
ROT = ("JAN", "FEV", "MAR", "ABR", "MAI", "JUN", "JUL", "AGO", "SET", "OUT", "NOV", "DEZ")
# chave, visão, título, formato, base do mês cheio, meta do mês, tem projeção, grupo, "maior é melhor"
CARTOES = (
    ("fat", "res", "Faturamento líquido", "moeda_compacta", 1_480_000.0, 1_500_000.0, True, "A"),
    ("pos", "res", "Positivação", "inteiro", 158.0, 163.0, True, "A"),
    ("ped", "res", "Pedidos faturados", "inteiro", 171.0, None, True, "A"),
    ("pecas", "res", "Peças vendidas", "inteiro", 9800.0, None, True, "A"),             # o "Volume" é em unidades
    ("vis", "prod", "Visitas", "inteiro", 437.0, 440.0, True, "B"),
    ("vdu", "prod", "Visitas por dia útil", "decimal1", 19.9, None, False, "B"),
    ("cli", "prod", "Clientes visitados", "inteiro", 220.0, None, False, "B"),
    ("km", "prod", "Km por cliente", "decimal1", 14.3, None, False, "B"),
    ("fdu", "du", "Faturamento por DU", "moeda_compacta", 67_000.0, None, False, "A"),
)
MTD = {"fat": 1_340_000.0, "pos": 149.0, "ped": 163.0, "pecas": 8940.0, "vis": 366.0, "cli": 214.0, "km": 14.2}      # nov/26 até 27/11 (grupo B até 26/11)
SOMAS = ("fat", "pos", "ped", "pecas", "vis", "cli")                                                      # os que comparam MTD × MTD no mês atual
CHAVES = {"res": ["fat", "pos", "ped", "pecas"], "prod": ["vis", "vdu", "cli", "km"], "du": ["fdu"]}


def calendario(feriados: dict | None = None, ate: date = HOJE) -> dict:
    """Meses de out/25 até `ate`, seg a sex menos os feriados dados ({"AAAA-MM": [iso]})."""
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


# ------------------------------------------------------------------ números por mês
def _f(ano: int, mes: int) -> float:
    """Variação própria de cada mês (determinística): cada mês tem números diferentes."""
    return 1 + (((ano * 12 + mes) * 7) % 11 - 5) / 50


def _du(ano: int, mes: int) -> int:
    return calendario(ate=date(ano, mes, 1))[f"{ano:04d}-{mes:02d}"]["du"]


def _nth_du(ano: int, mes: int, n: int) -> date:
    d, k = date(ano, mes, 1), 0
    while True:
        k += d.weekday() < 5
        if k >= n or d.month != mes or (d + timedelta(days=1)).month != mes:
            return d
        d += timedelta(days=1)


def comp_meses(mes: int) -> list[int]:
    """Os 3 meses do comparativo, o benchmark por último: depois de julho, M−1 e M−2 (sem julho) e "jul (bench.)"; até julho, M−1 a M−3."""
    antes = [((mes - i - 2) % 12) + 1 for i in range(4)]
    if mes > 7:
        return [m for m in antes if m != 7][:2] + [7]
    return antes[:3]


def _rot(m: int) -> str:
    return ROT[m - 1].lower() + (" (bench.)" if m == 7 else "")


def real_do_mes(chave: str, ano: int, mes: int, atual: bool) -> float:
    if atual and chave in MTD:
        return MTD[chave]
    if chave == "vdu":
        return real_do_mes("vis", ano, mes, atual) / (19 if atual else _du(ano, mes))
    if chave == "fdu":
        return real_do_mes("fat", ano, mes, atual) / (20 if atual else _du(ano, mes))
    base = next(c[4] for c in CARTOES if c[0] == chave)
    return round(base * _f(ano, mes), 1 if chave == "km" else 0)


def _comparativo(c, atual: bool, ano: int, mes: int, real: float) -> list[dict]:
    chave, _v, _t, fmt = c[0], c[1], c[2], c[3]
    out = []
    for i, m in enumerate(comp_meses(mes)):
        a = ano if m < mes else ano - 1
        val = real_do_mes(chave, a, m, False)
        ate_du = ate_data = None
        if atual and chave in SOMAS:                          # FT5: até o mesmo DU (grupo A conta hoje: 20; grupo B não: 19)
            ate_du = 20 if c[7] == "A" else 19
            val = val * ate_du / _du(a, m)
            ate_data = _nth_du(a, m, ate_du).isoformat()
        if atual and chave == "ped" and i == 0:                # um comparativo que fecha igual: o 0% fica cinza
            val = real
        var, tom = intervalo.variacao(real, val, fmt)
        out.append({"rotulo": _rot(m), "ano": a, "mes": m, "ate_du": ate_du, "ate_data": ate_data, "valor": val,
                    "texto": intervalo.formatar(val, fmt), "var": var, "tom": tom})
    return out


def _tempo(c, atual: bool, ano: int, mes: int, share: float = 1.0, com_comp: bool = True) -> dict:
    chave, _v, tit, fmt, _b, meta, tem_proj, grupo = c
    real = real_do_mes(chave, ano, mes, atual)
    du_mes = 21 if atual else _du(ano, mes)
    proj = None
    if atual and tem_proj:                                    # RN-GER-007: real ÷ DU passados × DU do mês
        proj = real / (20 if grupo == "A" else 19) * 21
        proj = float(round(proj)) if chave != "fat" else round(proj, -3)
    ating = None
    if meta:
        ating = round((proj if proj is not None else real) / meta * 100, 1)
    periodo = " · até 26/11" if (atual and grupo == "B") else ""
    return {"titulo": tit, "realizado": {"valor": real * share, "texto": intervalo.formatar(real * share, fmt)},
            "projecao": {"valor": proj * share, "texto": intervalo.formatar(proj * share, fmt)} if proj is not None else None,
            "meta": {"valor": meta, "texto": intervalo.formatar(meta, fmt)} if meta and share == 1.0 else None,
            "ating": ating if share == 1.0 else None, "grupo": grupo, "du": (20 if grupo == "A" else 19) if atual else du_mes,
            "periodo": periodo, "comparativo": _comparativo(c, atual, ano, mes, real) if com_comp and share == 1.0 else []}


def _cartao_pc(c, atual: bool, ano: int, mes: int, uf: str | None = None) -> dict:
    chave, visao, tit, fmt = c[0], c[1], c[2], c[3]
    share = SHARE[uf] if uf else 1.0
    t = _tempo(c, atual, ano, mes, share)
    pr = t["projecao"]
    valor = pr["texto"] if pr else t["realizado"]["texto"]
    barras = []
    if not uf:
        for i, u in enumerate(SHARE):
            tu = _tempo(c, atual, ano, mes, SHARE[u], False)
            v = (tu["projecao"] or tu["realizado"])["valor"]
            pct, tom = "", ""
            if visao == "res" and chave != "du":
                p = (t["ating"] if t["ating"] is not None else 100.0) + (5, -2, -20)[i]
                pct, tom = f"{p:.0f}%", ("ok" if p >= 100 else "atencao" if p >= 80 else "alerta")
            barras.append([u, v, intervalo.formatar(v, fmt), pct, tom])
    faixa = [[k["rotulo"], k["var"], k["tom"], k["texto"]] for k in t["comparativo"]]
    aneis = []
    if t["ating"] is not None:
        aneis = [["MÊS", t["ating"], t["meta"]["texto"]]]
    return {"chave": chave, "titulo": tit + (" · proj." if pr else ""), "valor": valor, "legenda": "projeção do mês" if pr else "",
            "aneis": aneis, "faixa": faixa, "estados": ({"barras": barras, "legenda": "valor = realizado"} if barras else None),
            "ajuda": "texto de ajuda de exemplo", "tempo": t}


def abas_do_mes(ano: int, mes: int, atual: bool) -> dict:
    """As 3 abas RRM de um mês: cartões da BAP e `recortes.uf` com os cartões de cada estado (AM, MA, PA)."""
    from conftest import _aba
    nomes = {"resultado": ("res", "Painel · resultado"), "produtividade": ("prod", "Painel · produtividade"),
             "por_dia_util": ("du", "Painel · por dia útil")}
    sub = (f"visão absoluta · novembro até 27/11 (20 de 21 dias úteis) · variação × mês fechado" if atual
           else f"visão absoluta · {ROT[mes - 1].lower()} fechado ({_du(ano, mes)} dias úteis) · variação × mês anterior")
    abas = {}
    for ch, (vis, tit) in nomes.items():
        cs = [c for c in CARTOES if c[1] == vis]
        a = _aba(vis, tit, [_cartao_pc(c, atual, ano, mes) for c in cs])
        d = a["painel"]["blocos"][0]["dados"]
        d.update(ano=ano, mes=mes, dados_ate=f"{ano}-{mes:02d}-{27 if atual else 28}", sub={vis: sub})
        a["kpis_export"] = [{"rotulo": k["titulo"], "valor": k["valor"], "detalhe": k["legenda"]} for k in d[vis]]
        a["recortes"] = {"uf": {u: {"cartoes": [_cartao_pc(c, atual, ano, mes, u) | {"estados": None, "faixa": [], "aneis": []}
                                               for c in cs]} for u in SHARE}}
        abas[ch] = a
    return abas


def _cartoes_de(corpo: dict):
    for a in corpo["abas"].values():
        d = a["painel"]["blocos"][0]["dados"]
        yield d[next(k for k in d if k in ("res", "prod", "du"))]
        for r in a["recortes"]["uf"].values():
            yield r["cartoes"]


# ------------------------------------------------------------------ série diária (ids inteiros, 32 DU ≈ R$ 2,2 mi)
def serie() -> dict:
    dias = (HOJE - DE).days
    ind: dict = {k: {"linhas": []} for k in ("res.fat", "res.pecas", "res.pos", "res.ped", "prod.vis", "prod.cli", "prod.km")}
    for n in range(dias + 1):
        d = DE + timedelta(days=n)
        if d.weekday() >= 5:
            continue
        for u, sh in enumerate(SHARE.values()):
            tend = 0.85 + 0.15 * n / dias                                      # o período anterior vende menos: o "per. ant." difere do período
            ind["res.fat"]["linhas"].append([n, u, round(70_000 * sh * tend + (n % 7) * 100, 2)])
            ind["res.pecas"]["linhas"].append([n, u, round(450 * sh * 2 * tend)])
            ind["prod.vis"]["linhas"].append([n, u, (9, 7, 4)[u]])
            ind["prod.km"]["linhas"].append([n, u, 12.0 + u, 1.0])
        for j in range(6):
            cli = 1 + (n * 6 + j) % 200
            ind["res.pos"]["linhas"].append([n, (n + j) % 3, cli, 500.0 + n % 5])
            ind["res.ped"]["linhas"].append([n, (n + j) % 3, 1 + n * 6 + j, 500.0 + n % 5])
        for j in range(15):
            ind["prod.cli"]["linhas"].append([n, (n + j) % 3, 1 + (n * 15 + j) % 220])
    d_ant = (date(2026, 10, 5) - DE).days
    ind["res.pos"]["linhas"] += [[d_ant, 0, 9999, 1000.0], [d_ant + 40, 0, 9999, -1000.0]]        # cliente 9999: compra em out, devolve em nov
    meta = lambda t, g, f, **k: {"titulo": t, "tipo": k.pop("tipo"), "grupo": g, "formato": f, **k}
    ind["res.fat"].update(meta("Faturamento líquido", "A", "moeda_compacta", tipo="soma"))
    ind["res.pecas"].update(meta("Peças vendidas", "A", "inteiro", tipo="soma"))
    ind["res.pos"].update(meta("Positivação", "A", "inteiro", tipo="distintos_positivos"))
    ind["res.ped"].update(meta("Pedidos faturados", "A", "inteiro", tipo="distintos_positivos"))
    ind["prod.vis"].update(meta("Visitas", "B", "inteiro", tipo="soma"))
    ind["prod.cli"].update(meta("Clientes visitados", "B", "inteiro", tipo="distintos"))
    ind["prod.km"].update(meta("Km por cliente", "B", "decimal1", tipo="razao"))
    ind["res.ticket"] = meta("Ticket por cliente", "A", "moeda_compacta", tipo="divisao", num="res.fat", den="res.pos")
    ind["du.fdu"] = meta("Faturamento por DU", "A", "moeda_compacta", tipo="por_du", base="res.fat")
    ind["prod.vdu"] = meta("Visitas por dia útil", "B", "decimal1", tipo="por_du", base="prod.vis")
    ind["res.inad"] = {"titulo": "Inadimplência", "tipo": "sem_intervalo", "motivo": "foto"}
    return {"titulo": "Painel Executivo · série diária", "versao_serie": 1, "ano": 2026, "mes": 11, "de": DE.isoformat(),
            "ate": "2026-11-27", "ate_b": "2026-11-26", "ufs": UFS, "indicadores": ind}


def historico(meses=((2026, 9), (2026, 8))) -> list:
    cal = calendario()
    itens = [{"ano": 2026, "mes": 10, "rotulo": "OUT/2026", "du": cal["2026-10"]["du"], "fechado": True,
              "montado_em": "2026-11-27T06:12:00-04:00", "rid": None}]
    for a, m in meses:
        itens.append({"ano": a, "mes": m, "rotulo": f"{ROT[m - 1]}/{a}", "du": cal[f"{a}-{m:02d}"]["du"], "fechado": True,
                      "montado_em": "2026-11-02T06:45:00-04:00", "rid": f"vc_painel_mes_{a}_{m:02d}"})
    return itens


def mes_historico(ano: int, mes: int) -> dict:
    """O corpo de um mês do histórico: o do `mes_anterior` (painéis e supervisores) com os números PRÓPRIOS daquele mês (§10.14.11)."""
    c = deepcopy(pacote39()["relatorios"]["vc_painel"]["mes_anterior"])
    c.update(ano=ano, mes=mes, rotulo=f"{ROT[mes - 1]}/{ano}", montado_em="2026-11-02T06:45:00-04:00",
             titulo=f"Painel Executivo · {ROT[mes - 1]}/{ano}", abas=abas_do_mes(ano, mes, False))
    _com_ma(c["paineis"])
    return c


def _com_projecao(paineis: dict) -> None:
    """Mês atual: as tabelas de Faturamento e Volume têm a coluna PROJEÇÃO depois de REAL (o mês fechado não tem)."""
    for k in ("faturamento", "volume"):
        for b in (paineis.get(k, {}).get("painel") or {}).get("blocos") or []:
            nomes = [c["nome"] for c in b.get("colunas") or []]
            if b.get("tipo") != "tabela" or "REAL" not in nomes:
                continue
            i = nomes.index("REAL") + 1
            b["colunas"].insert(i, {"nome": "PROJEÇÃO", "tipo": "moeda"})
            for ln in b["linhas"]:
                ln.insert(i, round(ln[i - 1] * 21 / 20, 1))
            if b.get("total"):
                b["total"].insert(i, round(b["total"][i - 1] * 21 / 20, 1))


def _com_ma(paineis: dict) -> None:
    """As filiais são sempre AM, MA e PA: o MA entra em todo painel que tem recortes por estado (o do PA, com outro valor)."""
    for pn in paineis.values():
        rec = pn.get("recortes")
        if rec and "PA" in rec and "MA" not in rec:
            ma = deepcopy(rec["PA"])
            for k in ma.get("kpis") or []:
                if k.get("rotulo") == "Real":
                    k["valor"] = "R$ 118 mil"
            rec["MA"] = ma


def pacote69(primeira_nota="2026-11-03", historico_ok=True) -> dict:
    p = pacote39()
    p["gerado_em"] = "2026-11-27T06:40:00-04:00"                 # o carimbo da tela: 27/11/2026 06:40, 20 de 21 DU
    rel = p["relatorios"]["vc_painel"]
    rel["abas"] = abas_do_mes(2026, 11, True)
    _com_projecao(rel["paineis"])
    _com_ma(rel["paineis"])
    _com_ma(rel["mes_anterior"]["paineis"])
    rel["mes_anterior"].update(abas=abas_do_mes(2026, 10, False), montado_em="2026-11-27T06:12:00-04:00")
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
    """O estado real do dia 1º (FT1): mês novo sem nota (`primeira_nota_do_mes` vazio), cartões do mês atual zerados, sem anel,
    projeção, comparativo nem barras; o mês anterior (novembro) segue fechado. Hoje = 01/12/2026 (terça)."""
    p = pacote69_completo(primeira_nota=None)
    rel = p["relatorios"]["vc_painel"]
    p["gerado_em"] = "2026-12-01T06:40:00-04:00"
    rel["rotulo"] = "DEZ/2026"
    rel["abas"] = abas_do_mes(2026, 12, True)
    for c in _cartoes_de(rel):
        for k in c:
            zero = "R$ 0" if k["valor"].startswith("R$") else "0"
            k.update(valor=zero, legenda="", aneis=[], faixa=[], estados=None)
            k["tempo"].update(realizado={"valor": 0.0, "texto": zero}, projecao=None, meta=None, ating=None, comparativo=[], du=1)
    rel["tempo"]["calendario"] = calendario(ate=date(2026, 12, 1))
    ma = rel["mes_anterior"]                                    # em dezembro, o mês anterior é novembro
    ma.update(ano=2026, mes=11, rotulo="NOV/2026", montado_em="2026-12-01T06:12:00-04:00", abas=abas_do_mes(2026, 11, False))
    cal = rel["tempo"]["calendario"]
    rel["historico_meses"] = [{"ano": 2026, "mes": m, "rotulo": f"{ROT[m - 1]}/2026", "du": cal[f"2026-{m:02d}"]["du"], "fechado": True,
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
