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
# Os cartões do pacote REAL (painel_rrm.calcular do main), na mesma ordem. Cada um:
# chave, visão, título, formato, base do mês cheio, meta, tem projeção, grupo (RN-GER-007), sentido da meta ("up" real ÷ meta; "down" meta ÷ real)
CARTOES = (
    ("fat", "res", "Faturamento líquido", "moeda_compacta", 1_480_000.0, 1_500_000.0, True, "A", "up"),
    ("pos", "res", "Positivação", "inteiro", 158.0, 163.0, True, "A", "up"),
    ("ped", "res", "Pedidos faturados", "inteiro", 171.0, None, True, "A", "up"),
    ("ticket", "res", "Ticket por cliente", "moeda_compacta", 9_367.0, None, False, "A", "up"),
    ("pecas", "res", "Faturamento de peças", "moeda_compacta", 620_000.0, 650_000.0, True, "A", "up"),
    ("markup", "res", "Markup", "pct1", 18.0, 15.0, False, "A", "up"),
    ("desc", "res", "Desconto comercial", "pct1", 12.0, 15.0, False, "A", "down"),
    ("top30", "res", "TOP 30 que comprou", "inteiro", 24.0, 30.0, False, "A", "up"),
    ("cad", "res", "Cadastros com compra", "inteiro", 38.0, 42.0, True, "A", "up"),
    ("inad", "res", "Inadimplência", "moeda_compacta", 412_000.0, None, False, "A", "up"),
    ("vis", "prod", "Visitas", "inteiro", 437.0, 440.0, True, "B", "up"),
    ("convv", "prod", "% Conversão nos visitados", "pct1", 41.0, None, False, "B", "up"),
    ("prim", "prod", "% 1ª visita", "pct1", 12.0, None, False, "B", "up"),
    ("fora", "prod", "% Fora de rota", "pct0", 14.0, 20.0, False, "B", "down"),
    ("jorn", "prod", "Jornada líquida", "horas", 7.6, 8.0, False, "B", "up"),
    ("ini", "prod", "1º cliente", "horas", 8.3, 8.0, False, "B", "down"),
    ("ult", "prod", "Último cliente", "horas", 16.8, 17.0, False, "B", "up"),
    ("alm", "prod", "Intervalo de almoço", "horas", 1.4, 1.5, False, "B", "down"),
    ("tma", "prod", "TMA · atendimento", "minutos", 0.30, 0.33, False, "B", "down"),
    ("tmd", "prod", "TMD · deslocamento", "minutos", 0.22, 0.25, False, "B", "down"),
    ("fat", "du", "Faturamento por DU", "moeda_compacta", 67_000.0, None, False, "A", "up"),
    ("pos", "du", "Positivação por DU", "decimal1", 7.2, None, False, "A", "up"),
    ("ped", "du", "Pedidos faturados por DU", "decimal1", 7.8, None, False, "A", "up"),
    ("vis", "du", "Visitas por DU", "decimal1", 19.9, None, False, "B", "up"),
    ("pecas", "du", "Faturamento de peças por DU", "moeda_compacta", 28_000.0, None, False, "A", "up"),
    ("cad", "du", "Cadastros com compra por DU", "decimal2", 1.73, None, False, "A", "up"),
)
RAZAO = ("ticket", "markup", "desc", "convv", "prim", "fora", "jorn", "ini", "ult", "alm", "tma", "tmd")
SEM_INTERVALO = {"res.top30": "ranking", "res.cad": "mensal", "res.inad": "foto", "prod.convv": "mensal", "prod.prim": "mensal"}
MTD = {"fat": 1_340_000.0, "pos": 149.0, "ped": 163.0, "pecas": 560_000.0, "vis": 366.0, "cad": 36.0}      # nov/26 até 27/11 (grupo B até 26/11)
SOMAS = ("fat", "pos", "ped", "pecas", "vis", "cad")                                                      # os que comparam MTD × MTD no mês atual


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


def _spec(chave: str, visao: str):
    return next(c for c in CARTOES if c[0] == chave and c[1] == visao)


def real_do_mes(chave: str, ano: int, mes: int, atual: bool, visao: str = "res") -> float:
    """O realizado do cartão no mês: no mês atual, o MTD; nos fechados, o mês inteiro com a variação própria de cada mês."""
    if visao == "du":                                         # por DU = realizado ÷ DU (com hoje no grupo A, sem hoje no B)
        base = "pecas" if chave == "pecas" else chave
        sp = _spec(chave, "du")
        den = (20 if sp[7] == "A" else 19) if atual else _du(ano, mes)
        if atual and base in MTD:
            return MTD[base] / den
        return round(real_do_mes(base, ano, mes, atual, "prod" if chave == "vis" else "res") / (_du(ano, mes) if not atual else den), 2)
    if chave == "ticket":
        return real_do_mes("fat", ano, mes, atual) / real_do_mes("pos", ano, mes, atual)
    if atual and chave in MTD:
        return MTD[chave]
    base = _spec(chave, visao)[4]
    return round(base * _f(ano, mes), 3 if chave in ("tma", "tmd") else (1 if chave in RAZAO else 0))


def _txt(chave: str, fmt: str, v: float) -> str:
    return f"{int(round(v))} de 30" if chave == "top30" else intervalo.formatar(v, fmt)


def _meta_txt(c) -> str:
    chave, fmt, meta = c[0], c[3], c[5]
    return {"markup": "mín. 15%", "desc": "teto 15%", "fora": "20%", "top30": "30"}.get(chave) or intervalo.formatar(meta, fmt)


def _ating(c, valor: float) -> float | None:
    meta = c[5]
    if not meta or not valor:
        return None
    return round((meta / valor if c[8] == "down" else valor / meta) * 100, 1)


def _comparativo(c, atual: bool, ano: int, mes: int, real: float) -> list[dict]:
    chave, visao, fmt = c[0], c[1], c[3]
    soma = atual and chave in SOMAS and visao != "du"
    out = []
    for i, m in enumerate(comp_meses(mes)):
        a = ano if m < mes else ano - 1
        val = real_do_mes(chave, a, m, False, visao)
        ate_du = ate_data = None
        if soma:                                              # FT5: até o mesmo DU (grupo A conta hoje: 20; grupo B não: 19)
            ate_du = 20 if c[7] == "A" else 19
            val = val * ate_du / _du(a, m)
            ate_data = _nth_du(a, m, ate_du).isoformat()
        if atual and chave == "ped" and visao == "res" and i == 0:    # um comparativo que fecha igual: o 0% fica cinza
            val = real
        var, tom = intervalo.variacao(real, val, fmt, c[8] == "up" and chave not in ("desc", "fora", "ini", "alm", "tma", "tmd"))
        out.append({"rotulo": _rot(m), "ano": a, "mes": m, "ate_du": ate_du, "ate_data": ate_data, "valor": val,
                    "texto": _txt(chave, fmt, val), "var": var, "tom": tom})
    return out


def _tempo(c, atual: bool, ano: int, mes: int, share: float = 1.0, com_comp: bool = True) -> dict:
    chave, visao, tit, fmt, _b, meta, tem_proj, grupo = c[:8]
    real = real_do_mes(chave, ano, mes, atual, visao)
    proj = None
    if atual and tem_proj:                                    # RN-GER-007: real ÷ DU passados × DU do mês
        proj = real / (20 if grupo == "A" else 19) * 21
        proj = float(round(proj)) if chave != "fat" else round(proj, -3)
    sh = share if (chave in SOMAS or visao == "du") else 1.0
    ating = _ating(c, proj if proj is not None else real)
    periodo = " · até 26/11" if (atual and grupo == "B") else ""
    return {"titulo": tit, "realizado": {"valor": real * sh, "texto": _txt(chave, fmt, real * sh)},
            "projecao": {"valor": proj * sh, "texto": _txt(chave, fmt, proj * sh)} if proj is not None else None,
            "meta": {"valor": meta, "texto": _meta_txt(c)} if meta and share == 1.0 else None,
            "ating": ating if share == 1.0 else None, "grupo": grupo, "du": (20 if grupo == "A" else 19) if atual else _du(ano, mes),
            "periodo": periodo, "comparativo": _comparativo(c, atual, ano, mes, real) if com_comp and share == 1.0 else []}


def _cartao_pc(c, atual: bool, ano: int, mes: int, uf: str | None = None) -> dict:
    chave, visao, tit, fmt = c[:4]
    share = SHARE[uf] if uf else 1.0
    t = _tempo(c, atual, ano, mes, share)
    pr = t["projecao"]
    valor = pr["texto"] if pr else t["realizado"]["texto"]
    barras = []
    if not uf:
        for i, u in enumerate(SHARE):
            tu = _tempo(c, atual, ano, mes, SHARE[u], False)
            v = (tu["projecao"] or tu["realizado"])["valor"]
            if chave not in SOMAS and visao != "du":
                v = (tu["realizado"]["valor"]) * (1 + (0.03, -0.02, -0.05)[i])
            pct, tom = "", ""
            if visao == "res" and c[5] and chave in SOMAS:
                p = (t["ating"] if t["ating"] is not None else 100.0) + (5, -2, -20)[i]
                pct, tom = f"{p:.0f}%", ("ok" if p >= 100 else "atencao" if p >= 80 else "alerta")
            barras.append([u, v, _txt(chave, fmt, v), pct, tom])
    faixa = [[k["rotulo"], k["var"], k["tom"], k["texto"]] for k in t["comparativo"]]
    aneis = [["MÊS", t["ating"], t["meta"]["texto"]]] if t["ating"] is not None else []
    return {"chave": chave, "titulo": tit + (" · proj." if pr and chave in ("fat", "ped", "pecas") else ""), "valor": valor,
            "legenda": "projeção do mês" if pr else "", "aneis": aneis, "faixa": faixa,
            "estados": ({"barras": barras, "legenda": "valor = realizado"} if barras else None),
            "ajuda": "texto de ajuda de exemplo", "tempo": t}


def abas_do_mes(ano: int, mes: int, atual: bool) -> dict:
    """As 3 abas RRM de um mês, com os MESMOS cartões e na mesma ordem do pacote real (painel_rrm.calcular), e `recortes.uf`."""
    from conftest import _aba
    nomes = {"resultado": ("res", "Painel · resultado"), "produtividade": ("prod", "Painel · produtividade"),
             "por_dia_util": ("du", "Painel · por dia útil")}
    sub = ("visão absoluta · novembro até 27/11 (20 de 21 dias úteis) · variação × mês fechado" if atual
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
    ind: dict = {}
    for k in ("res.fat", "res.pecas", "res.pos", "res.ped", "prod.vis", "res.markup", "res.desc", "prod.fora", "prod.jorn", "prod.ini",
              "prod.ult", "prod.alm", "prod.tma", "prod.tmd"):
        ind[k] = {"linhas": []}
    for n in range(dias + 1):
        d = DE + timedelta(days=n)
        if d.weekday() >= 5:
            continue
        tend = 0.85 + 0.15 * n / dias                                   # o período anterior vende menos: o "per. ant." difere do período
        for u, sh in enumerate(SHARE.values()):
            ind["res.fat"]["linhas"].append([n, u, round(70_000 * sh * tend + (n % 7) * 100, 2)])
            ind["res.pecas"]["linhas"].append([n, u, round(29_000 * sh * tend + (n % 5) * 50, 2)])
            ind["prod.vis"]["linhas"].append([n, u, round((9, 7, 4)[u] * tend, 2)])
            e = (1.03, 0.98, 0.95)[u] * (0.92 + 0.08 * n / dias)             # cada estado tem o seu valor e o período anterior difere
            ind["res.markup"]["linhas"].append([n, u, round(18.0 * e, 3), 100.0])        # num = venda − custo, den = custo (escala 100)
            ind["res.desc"]["linhas"].append([n, u, round(12.0 * e, 3), 100.0])
            ind["prod.fora"]["linhas"].append([n, u, 0.0 if u == 2 else round(14.0 * e, 3), 100.0])      # o PA com 0%: a barra tem altura 0
            for k, v in (("jorn", 7.6), ("ini", 8.3), ("ult", 16.8), ("alm", 1.4), ("tma", 0.30), ("tmd", 0.22)):
                ind[f"prod.{k}"]["linhas"].append([n, u, round(v * e * (12 + u), 4), 12.0 + u])
        for j in range(6):
            ind["res.pos"]["linhas"].append([n, (n + j) % 3, 1 + (n * 6 + j) % 200, 500.0 + n % 5])
            ind["res.ped"]["linhas"].append([n, (n + j) % 3, 1 + n * 6 + j, 500.0 + n % 5])
    d_ant = (date(2026, 10, 5) - DE).days
    ind["res.pos"]["linhas"] += [[d_ant, 0, 9999, 1000.0], [d_ant + 40, 0, 9999, -1000.0]]        # cliente 9999: compra em out, devolve em nov
    meta = lambda t, g, f, **k: {"titulo": t, "tipo": k.pop("tipo"), "grupo": g, "formato": f, **k}
    ind["res.fat"].update(meta("Faturamento líquido", "A", "moeda_compacta", tipo="soma"))
    ind["res.pos"].update(meta("Positivação", "A", "inteiro", tipo="distintos_positivos"))
    ind["res.ped"].update(meta("Pedidos faturados", "A", "inteiro", tipo="distintos_positivos"))
    ind["res.pecas"].update(meta("Faturamento de peças", "A", "moeda_compacta", tipo="soma"))
    ind["res.ticket"] = meta("Ticket por cliente", "A", "moeda_compacta", tipo="divisao", num="res.fat", den="res.pos")
    ind["res.markup"].update(meta("Markup", "A", "pct1", tipo="razao", escala=100))
    ind["res.desc"].update(meta("Desconto comercial", "A", "pct1", tipo="razao", escala=100, bom="menor"))
    ind["prod.vis"].update(meta("Visitas", "B", "inteiro", tipo="soma"))
    ind["prod.fora"].update(meta("% Fora de rota", "B", "pct0", tipo="razao", escala=100, bom="menor"))
    for k, t, f, b in (("jorn", "Jornada líquida", "horas", "maior"), ("ini", "1º cliente", "horas", "menor"), ("ult", "Último cliente", "horas", "maior"),
                       ("alm", "Intervalo de almoço", "horas", "menor"), ("tma", "TMA · atendimento", "minutos", "menor"),
                       ("tmd", "TMD · deslocamento", "minutos", "menor")):
        ind[f"prod.{k}"].update(meta(t, "B", f, tipo="razao", escala=1, bom=b))
    for k, (t, base, f, g) in {"fat": ("Faturamento por DU", "res.fat", "moeda_compacta", "A"), "pos": ("Positivação por DU", "res.pos", "decimal1", "A"),
                               "ped": ("Pedidos faturados por DU", "res.ped", "decimal1", "A"), "vis": ("Visitas por DU", "prod.vis", "decimal1", "B"),
                               "pecas": ("Faturamento de peças por DU", "res.pecas", "moeda_compacta", "A"),
                               "cad": ("Cadastros com compra por DU", "res.cad", "decimal2", "A")}.items():
        ind[f"du.{k}"] = meta(t, g, f, tipo="por_du", base=base)
    for k, mot in SEM_INTERVALO.items():
        ind[k] = {"titulo": next(c[2] for c in CARTOES if f"{c[1]}.{c[0]}" == k), "tipo": "sem_intervalo", "motivo": mot}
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
    _com_projecao(c["paineis"], False)
    return c


def _kpi(rot, valor, cor="neutro", det=""):
    return {"rotulo": rot, "valor": valor, "cor": cor, "detalhe": det}


def _com_projecao(paineis: dict, atual: bool = True) -> None:
    """Faturamento e Volume como o PC manda: kpis `Real`/`Projeção` (Faturamento) e `Volume`/`Projeção` (Volume, em unidades); no mês
    atual as tabelas têm a coluna PROJEÇÃO depois de REAL. A web só troca os rótulos (FT6)."""
    fat = [_kpi("Desafio comercial", "R$ 1,50 mi", "neutro", "falta R$ 160 mil" if atual else "R$ 20 mil acima"),
           _kpi("Real · até 27/11", "R$ 1,34 mi", "ok", "ating. 89% · R$ 67 mil/dia"),
           _kpi("Projeção", "R$ 1,41 mi" if atual else "R$ 1,52 mi", "info", "no ritmo de hoje" if atual else "mês fechado")]
    vol = [_kpi("Volume", "8.940" if atual else "9.380", "ok", "unidades líquidas (venda − devolução)"),
           _kpi("Projeção", "9.387" if atual else "9.380", "info", "no ritmo de hoje" if atual else "mês fechado")]
    if not atual:
        fat[1] = _kpi("Real", "R$ 1,52 mi", "ok", "ating. 101% · R$ 69 mil/dia")
    for k, ks in (("faturamento", fat), ("volume", vol)):
        pn = paineis.get(k) or {}
        if not pn:
            continue
        pn["kpis"] = deepcopy(ks)
        for r in (pn.get("recortes") or {}).values():
            r["kpis"] = [_kpi("Real" if k == "faturamento" else "Volume", r["kpis"][0]["valor"], "ok")]
    for b in ((paineis.get("faturamento") or {}).get("painel") or {}).get("blocos") or []:
        if b.get("tipo") == "barras":                                      # núcleo a358fb5: "Faturamento · {ano}" no mês fechado
            b["grafico"]["titulo"] = "Faturamento projetado · 2026" if atual else "Faturamento · 2026"
    _volume_em_unidades(paineis.get("volume"), atual)
    if not atual:
        return
    for b in (paineis.get("faturamento", {}).get("painel") or {}).get("blocos") or []:
        nomes = [c["nome"] for c in b.get("colunas") or []]
        if b.get("tipo") != "tabela" or "REAL" not in nomes:
            continue
        i = nomes.index("REAL") + 1
        b["colunas"].insert(i, {"nome": "PROJEÇÃO", "tipo": b["colunas"][i - 1]["tipo"]})      # a projeção tem o MESMO tipo do real
        for ln in b["linhas"]:
            ln.insert(i, round(ln[i - 1] * 21 / 20, 1))
        if b.get("total"):
            b["total"].insert(i, round(b["total"][i - 1] * 21 / 20, 1))


def _volume_em_unidades(pn: dict | None, atual: bool) -> None:
    """O Volume como o PC manda (relatorios_nucleo.py:9884-9897): gráfico em unidades ("num") e a tabela com VOLUME e PROJEÇÃO
    em unidades ("num"), PART. %, R$ e PREÇO MÉDIO. Números próprios, sem cópia do Faturamento."""
    if not pn:
        return
    for b in (pn.get("painel") or {}).get("blocos") or []:
        if b.get("tipo") == "barras":
            g = b["grafico"]
            g["titulo"] = "Volume (unidades, projetado) · 2026" if atual else "Volume (unidades) · 2026"      # núcleo a358fb5: sem "projetado" no mês fechado
            g["formato"] = "num"
            g["series"] = [{"nome": "unidades", "cor": "#62BB47", "valores": [8200, 9100, 8700, 9900, 9387] if atual else [8100, 8200, 9100, 8700, 9380]}]
        elif b.get("tipo") == "tabela":
            vol = [3100, 2950, 2890] if atual else [3120, 3090, 3170]
            tot = sum(vol)
            cols = [{"nome": "CATEGORIA", "tipo": "texto"}, {"nome": "VOLUME", "tipo": "num"}]
            if atual:
                cols.append({"nome": "PROJEÇÃO", "tipo": "num"})
            cols += [{"nome": "PART. %", "tipo": "pct1"}, {"nome": "R$", "tipo": "moeda"}, {"nome": "PREÇO MÉDIO", "tipo": "moeda2"}]
            def lin(nome, v):
                return ([nome, v] + ([round(v * 21 / 20)] if atual else []) + [round(v / tot * 100, 1), v * 62.7, 62.7])
            b["colunas"] = cols
            b["linhas"] = [lin(f"Item {i}", v) for i, v in enumerate(vol)]
            b["total"] = ["TOTAL", tot] + ([round(tot * 21 / 20)] if atual else []) + [100.0, tot * 62.7, 62.7]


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
    _com_projecao(rel["mes_anterior"]["paineis"], False)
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
