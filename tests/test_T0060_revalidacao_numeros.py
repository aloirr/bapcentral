"""T-0060 lote 2: revalidação dos números do Painel do Diretor e do Painel
Executivo contra o farol de origem.

RN-GER-002, RN-GER-003, RN-GER-005, RN-GER-006 e RN-GER-007. Matriz, regra
de cada número e defeitos: docs/testes/T-0060-revalidacao.md.
"""
import re
from collections import defaultdict
from datetime import date
from types import SimpleNamespace

import pytest

import painel_cartoes as pcx
import painel_diretor as pdr
import painel_rrm as prm
import relatorios_nucleo as rn
from regra_T0060 import (AM, DU_A, DU_B, DU_MES, HOJE, ONTEM, PARAMS, RAIZ,
                         RESTA_A, RESTA_B, card, fim, kpi, kpis, liq,
                         linha_card, linhas, mes_fechado, notas,
                         pedidos_entre, por_cliente_entre, positivados_entre,
                         real_entre)


def _defeito(reason):
    return pytest.mark.xfail(strict=True, raises=AssertionError,
                             reason=reason)


def _ini(d):
    return d.replace(day=1)


def _num(s):
    return pdr._num(s)


def _abs(car, chave, visao="abs"):
    return next(c for c in car[visao] if c["chave"] == chave)


def _rrm(r, visao, chave):
    return next(c for c in r[visao] if c["chave"] == chave)


def _placar(exe, farol):
    blocos = exe["painel_pre"]["painel"]["blocos"]
    cs = next(b for b in blocos if b.get("tipo") == "placar")["cartoes"]
    return next(c for c in cs if c["farol"] == farol)


# ------------------------------------------------------- montagem (dado real)
@pytest.fixture(scope="module")
def manaus_19():
    """O dia de Manaus da máquina = o hoje do contexto (como na produção)."""
    mp = pytest.MonkeyPatch()
    mp.setattr(rn, "hoje_manaus", lambda: HOJE)
    yield
    mp.undo()


@pytest.fixture(scope="module")
def d(base_19_11, manaus_19):
    b = base_19_11
    ctx, dire = b["ctx"], b["dir"]
    car = pcx.calcular(ctx, 2026, 11, dd=dire)
    rrm = prm.calcular(ctx, 2026, 11, dd=dire, dc=car)

    def mont(rid, hoje=HOJE):
        return rn.montar(rid, RAIZ, hoje=hoje, params=dict(PARAMS))
    return SimpleNamespace(
        ctx=ctx, itens=b["itens"], dir=dire, exe=b["exe"], car=car, rrm=rrm,
        ped=mont("pv_pedidos"), meta=mont("vc_meta"),
        vis18=mont("vc_visitas", ONTEM), mk=mont("vc_markup"),
        saldo=mont("vc_saldo"))


def _desafio(d):
    return _num(kpi(d.exe, "Desafio comercial")["valor"])


def _meta_pos(d):
    return _num(kpi(d.meta, "Positivação")["detalhe"].split("meta do mês")[-1])


# ===================================================================
# 1 · Painel do Diretor — RESULTADO DO MÊS (lista A, hoje conta)
# ===================================================================
def test_RN_GER_002_diretor_faturamento_valor_e_media_du(d):
    """O real (112.701, lote 1) no cartão e a média/DU = real ÷ 13."""
    real = real_entre(d.itens, _ini(HOJE), HOJE)
    c = card(d.dir, "fat")
    assert c["valor"] == pdr.moeda(real, True) == "R$ 113 mil"
    assert linha_card(c, "Média/DU") == pdr.moeda(real / DU_A, True) \
        == "R$ 8,7 mil"


def test_RN_GER_007_diretor_faturamento_gap_e_ating_projetado(d):
    """Desafio = FAT. META do Farol de Metas; GAP = desafio − real; % ating.
    proj. = projeção ÷ desafio."""
    real = real_entre(d.itens, _ini(HOJE), HOJE)
    proj = real / DU_A * DU_MES
    des = _desafio(d)
    assert des == 1500000
    c = card(d.dir, "fat")
    assert c["meta"] == pytest.approx(des)
    assert linha_card(c, "GAP meta") == pdr.moeda(des - real, True) \
        == "R$ 1,39 mi"
    assert linha_card(c, "% ating. proj.") == pdr.pct(proj / des) == "11%"
    assert kpi(d.exe, "Desafio comercial")["detalhe"] == \
        f"falta {rn.moeda(des - real)}"
    assert kpi(d.exe, "Ating. projetado")["valor"] == "11%"
    assert linhas(kpi(d.meta, "Faturamento"))["Projeção do mês"] == \
        f"{rn.moeda(proj)} (11%)"


def test_RN_GER_003_diretor_positivacao_media_gap_e_ating(d):
    """45 positivados (lote 1); média/DU 45 ÷ 13; meta 163 (Farol de Metas);
    GAP 163 − 45; % ating. proj. = 65,8 ÷ 163."""
    meta = _meta_pos(d)
    assert meta == 163
    c = card(d.dir, "pos")
    assert linha_card(c, "Média/DU") == pdr.br(45 / DU_A, 1) == "3,5"
    assert linha_card(c, "GAP meta") == pdr.br(meta - 45) == "118"
    assert linha_card(c, "% ating. proj.") == \
        pdr.pct(45 / DU_A * DU_MES / meta) == "40%"


def test_RN_GER_002_diretor_ticket_valor_media_mom_e_m3m(d):
    """Ticket = líquido ÷ positivados; MoM contra out; M3M contra a média
    dos tickets de ago, set e out."""
    real = real_entre(d.itens, _ini(HOJE), HOJE)
    tk = real / 45
    tks = {}
    for m in (8, 9, 10):
        f_, p_ = mes_fechado(d.itens, 2026, m)
        tks[m] = f_ / len(p_)
    c = card(d.dir, "ticket")
    assert c["valor"] == pdr.moeda(tk, True) == "R$ 2,5 mil"
    assert linha_card(c, "Média/DU") == (f"{pdr.moeda(real / DU_A, True)} ÷ "
                                         f"{pdr.br(45 / DU_A, 1)}")
    mom = tk / tks[10] - 1
    m3m = tk / (sum(tks.values()) / 3) - 1
    assert linha_card(c, "MoM") == f"+{pdr.br(mom * 100)}% vs out" \
        == "+19% vs out"
    assert linha_card(c, "M3M") == f"−{pdr.br(abs(m3m) * 100)}% vs ago–out"


def _fracao_ate_ontem(d):
    return real_entre(d.itens, _ini(HOJE), ONTEM) / real_entre(
        d.itens, _ini(HOJE), fim(2026, 11))


def test_RN_GER_007_diretor_markup_igual_ao_farol_e_media_du_ate_ontem(d):
    """Markup = o do Farol de Markup, sem projeção; média/DU = margem do
    farol × (faturado até ontem ÷ do mês) ÷ 12 DU."""
    margem = _num(kpi(d.mk, "Margem")["valor"])
    c = card(d.dir, "markup")
    assert c["valor"] == kpi(d.mk, "Markup")["valor"] == "26,9%"
    assert linha_card(c, "Projeção") == "26,9%"
    assert linha_card(c, "Média/DU") == pdr.moeda(
        margem * _fracao_ate_ontem(d) / DU_B, True)
    assert kpi(d.exe, "Markup")["valor"] == "26,9%"


def test_RN_GER_007_diretor_desconto_media_du_ate_ontem(d):
    """Média/DU = R$ de desconto do Farol de Saldo × (faturado até ontem ÷
    do mês) ÷ 12. O % (15,0 × 15,1) é a T-0048."""
    dc_rs = _num(kpi(d.saldo, "Desconto comercial")["detalhe"])
    assert linha_card(card(d.dir, "desconto"), "Média/DU") == pdr.moeda(
        dc_rs * _fracao_ate_ontem(d) / DU_B, True)


@_defeito(
    "DEFEITO T-0060 lote 2 (D11): o título do bloco 1 (RESULTADO DO MÊS) "
    "mostra os DU do grupo B ('· 12 de 19 DU') ao lado do faturamento e da "
    "positivação, que contam hoje (13 de 19, como o cabeçalho); dono "
    "modulo-farois, arquivo painel_diretor.py, função _du_titulo")
def test_RN_GER_007_diretor_titulo_do_bloco_1_com_os_du_do_grupo_A(d):
    assert pdr._du_titulo(d.dir) == f"· {DU_A} de {DU_MES} DU"


# ===================================================================
# 2 · Painel do Diretor — EXECUÇÃO NO PDV (lista B, até ontem)
# ===================================================================
def test_RN_GER_007_diretor_visitas_media_gap_e_ating(d):
    """989 visitas até 18/11 (lote 1); média/DU 989 ÷ 12; meta 1.620 (Farol
    de Visita); GAP 631; % ating. proj. = 1.566 ÷ 1.620."""
    c = card(d.dir, "visitas")
    assert c["meta"] == 1620
    assert c["titulo"] == "Visitas · até 18/11"
    assert linha_card(c, "Média/DU") == pdr.br(989 / DU_B, 1) == "82,4"
    assert linha_card(c, "GAP meta") == "631"
    assert linha_card(c, "% ating. proj.") == pdr.pct(
        989 / DU_B * DU_MES / 1620)


def test_RN_GER_007_diretor_aderencia_igual_ao_farol_de_visita_ate_ontem(d):
    """Aderência = Farol de Visita até 18/11 (565 de 1.007 = 56%); média/DU
    = 565 ÷ 12 de 1.007 ÷ 12."""
    k = kpi(d.vis18, "Aderência")
    assert k["valor"] == "56%"
    assert "565 visitados de 1.007 programados" in k["detalhe"]
    c = card(d.dir, "aderencia")
    assert c["titulo"] == "Aderência à rota · até 18/11"
    assert c["numero"] == 56
    assert linha_card(c, "Média/DU") == \
        f"{pdr.br(565 / DU_B, 1)} de {pdr.br(1007 / DU_B, 1)}" == \
        "47,1 de 83,9"
    assert linha_card(c, "GAP meta") == "34,0 p.p."


def test_RN_GER_007_diretor_jornada_igual_ao_farol_de_visita(d):
    c = card(d.dir, "jornada")
    assert c["valor"] == "7h04"
    assert kpi(d.vis18, "Jornada líquida")["valor"] == "07:04"
    assert linha_card(c, "% ating. proj.") == pdr.pct(c["numero"] / 8) \
        == "88%"


def test_RN_GER_007_diretor_conversao_e_1a_visita_media_du_ate_ontem(d):
    """% conversão = convertidos ÷ visitados (a regra traz "N de M");
    média/DU = convertidos ÷ 12. O mesmo número no RRM e nos cartões."""
    c = card(d.dir, "conv_visitados")
    n, m = (int(x.replace(".", "")) for x in re.search(
        r"\(([\d\.]+) de ([\d\.]+);", c["regra"]).groups())
    assert c["numero"] == pytest.approx(n / m)
    assert c["valor"] == pdr.pct(n / m) == "8%"
    assert linha_card(c, "Média/DU") == f"{pdr.br(n / DU_B, 1)} convertidos"
    assert _rrm(d.rrm, "prod", "convv")["valor"] == pcx.pc(n / m * 100, 1) \
        == "7,8%"
    assert _abs(d.car, "convv")["valor"] == "8%"
    p_ = card(d.dir, "primeira_visita")
    n1 = int(re.search(r"\(([\d\.]+) de", p_["regra"]).group(1))
    assert p_["numero"] == pytest.approx(n1 / m)
    assert linha_card(p_, "Média/DU") == f"{pdr.br(n1 / DU_B, 1)} 1ª visita"


# ===================================================================
# 3 · Painel do Diretor — CARTEIRA E CRÉDITO
# ===================================================================
def test_RN_GER_007_diretor_inadimplencia_foto_do_dia_bate_com_farol_e_ufs(d):
    """Foto do dia (sem projeção) = Farol de Inadimplência = a soma dos
    estados do RRM."""
    c = card(d.dir, "inad")
    assert c["numero"] == 375007
    assert linha_card(c, "Projeção") == c["valor"] == "R$ 375 mil"
    assert kpi(d.exe, "Em atraso", "Inadimplência")["valor"] == "R$ 375.007"
    ufs = _rrm(d.rrm, "res", "inad")["estados"]["barras"]
    assert sum(b[1] for b in ufs) == pytest.approx(375007, abs=1)


def test_RN_GER_007_diretor_compraveis_projecao_com_hoje(d):
    """Compram (receita 6m > 0), têm limite e estão em dia, sem compra
    líquida no mês: 177. Projeção = 177 − (já compraram ÷ 13) × 6 DU."""
    pos = positivados_entre(d.itens, _ini(HOJE), HOJE)
    mes_liq = por_cliente_entre(d.itens, _ini(HOJE), fim(2026, 11))
    compr = ja = 0
    for c in d.ctx.base["clientes"]:
        if c.get("interno") or c.get("inativo"):
            continue
        if (c.get("receita_6m") or 0) > 0 and (c.get("limite_disp") or 0) > 0 \
                and (c.get("atraso") or 0) <= 0:
            if mes_liq.get(c["cod"], 0) <= 0.005:
                compr += 1
            elif c["cod"] in pos:
                ja += 1
    assert compr == 177
    c = card(d.dir, "compraveis")
    assert c["numero"] == compr
    assert c["projecao"] == pytest.approx(compr - ja / DU_A * RESTA_A)
    assert linha_card(c, "Média/DU") == f"{pdr.br(ja / DU_A, 1)} compraram"


def test_RN_GER_007_diretor_contas_chave_jul_a_out_e_projecao(d):
    """Contas-chave = ≥ R$ 10 mil líquidos de jul a out: 29. Compraram em nov
    até hoje: 5. Projeção = min(29, 5 ÷ 13 × 19 = 7,3); GAP 24; % 25%."""
    s = por_cliente_entre(d.itens, date(2026, 7, 1), date(2026, 10, 31))
    chave = {c for c, v in s.items() if v >= 10000}
    comp = chave & positivados_entre(d.itens, _ini(HOJE), HOJE)
    assert (len(chave), len(comp)) == (29, 5)
    c = card(d.dir, "contas_chave")
    proj = min(len(chave), len(comp) / DU_A * DU_MES)
    assert (c["numero"], c["meta"]) == (5, 29)
    assert c["projecao"] == pytest.approx(proj)
    assert linha_card(c, "Projeção") == "7"
    assert linha_card(c, "GAP meta") == "24"
    assert linha_card(c, "% ating. proj.") == pdr.pct(proj / 29) == "25%"
    assert linha_card(c, "Média/DU") == pdr.br(5 / DU_A, 1)


# ===================================================================
# 4 · Painel do Diretor — PREÇO E ESTOQUE (foto do dia)
# ===================================================================
def test_RN_GER_007_diretor_estoque_sem_preco_foto_do_dia(d):
    """Estoque > 0 com preço capital ou interior ≤ 0, a P. PEDIDO."""
    from openpyxl import load_workbook
    wb = load_workbook(RAIZ / "RELATORIOS" / "ESTOQUE_BAP.xlsx",
                       read_only=True, data_only=True)
    rows = wb.worksheets[0].iter_rows(values_only=True)
    h = {str(c): i for i, c in enumerate(next(rows))}

    def f(v):
        try:
            return float(v or 0)
        except (TypeError, ValueError):
            return 0.0
    v_sem = sum(f(r[h["ESTOQUE"]]) * f(r[h["PPEDIDO"]]) for r in rows
                if r and f(r[h["ESTOQUE"]]) > 0
                and (f(r[h["PRECO_CAPITAL"]]) <= 0
                     or f(r[h["PRECO_INTERIOR"]]) <= 0))
    wb.close()
    c = card(d.dir, "sem_preco")
    assert c["numero"] == pytest.approx(v_sem, abs=0.01)
    assert c["valor"] == linha_card(c, "Projeção") == pdr.moeda(v_sem, True)


# ===================================================================
# Painel · visão absoluta e por DU (painel_cartoes)
# ===================================================================
def test_RN_GER_007_cartoes_faturamento_positivacao_pedidos_e_ticket(d):
    real = real_entre(d.itens, _ini(HOJE), HOJE)
    assert len(pedidos_entre(d.itens, _ini(HOJE), HOJE)) == 58
    f = _abs(d.car, "fat")
    assert f["valor"] == pcx.reais(real)
    assert f["linha"] == (
        f"ating. {pcx.pc(real / 1.5e6 * 100)} "
        f"(proj. {pcx.pc(real / DU_A * DU_MES / 1.5e6 * 100)})")
    assert f["gap"] == f"gap {pcx.reais(1.5e6 - real)}"
    fat_out = mes_fechado(d.itens, 2026, 10)[0]
    assert f["vars"][0][:2] == (
        "out", pcx._var_pct(real / DU_A * DU_MES, fat_out)[0]) == \
        ("out", "+11%")
    assert _abs(d.car, "pos")["valor"] == "45"
    p_ = _abs(d.car, "ped")
    assert p_["valor"] == "58"
    assert p_["barras"][0][1] == pytest.approx(58 / DU_A * DU_MES)
    assert "58 notas" in kpi(d.ped, "Faturado")["detalhe"]
    assert _abs(d.car, "ticket")["valor"] == pcx.reais(real / 45)


def test_RN_GER_007_cartoes_pecas_e_cadastros_ate_ontem(d):
    """Peças (B) = líquido das linhas de peças até 18/11; projeção ÷ 12 × 19.
    Cadastros com compra (B), regra dos cartões = dtcad da TABELA_BAP no mês
    até 18/11 e positivado até 18/11: 5; projeção 5 ÷ 12 × 19."""
    ctx = d.ctx
    pecas = sum(liq(it) for it in notas(d.itens, _ini(HOJE), ONTEM)
                if rn._eh_pecas(ctx, it["cod"]))
    assert round(pecas) == 10674
    pos18 = positivados_entre(d.itens, _ini(HOJE), ONTEM)
    cad = sum(1 for cod, c in ctx.tabela["clientes"].items()
              if (dc := rn._dia(c.get("dtcad")))
              and _ini(HOJE) <= dc <= ONTEM and cod in pos18)
    assert cad == 5
    pc_ = _abs(d.car, "pecas")
    assert pc_["valor"] == pcx.reais(pecas)
    assert pc_["barras"][0][1] == pytest.approx(pecas / DU_B * DU_MES)
    cd = _abs(d.car, "cad")
    assert cd["valor"] == "5"
    assert cd["barras"][0][1] == pytest.approx(5 / DU_B * DU_MES)
    assert _rrm(d.rrm, "res", "cad")["valor"] == "5"


def test_RN_GER_007_cartoes_por_du_grupo_A_com_hoje_grupo_B_ate_ontem(d):
    real = real_entre(d.itens, _ini(HOJE), HOJE)
    f = _abs(d.car, "fat", "du")
    assert f["valor"] == pcx.reais(real / DU_A)
    assert f["gap"] == f"gap {pcx.reais((1.5e6 - real) / RESTA_A)}/DU nos " \
        f"{RESTA_A} DU"
    p_ = _abs(d.car, "pos", "du")
    assert p_["gap"] == f"gap {pdr.br((163 - 45) / RESTA_A, 1)}/DU nos 6 DU"
    assert _abs(d.car, "ped", "du")["valor"] == pdr.br(58 / DU_A, 1)
    v = _abs(d.car, "vis", "du")
    assert v["valor"] == pdr.br(989 / DU_B, 1)
    assert v["gap"] == f"gap {pdr.br((1620 - 989) / RESTA_B, 1)}/DU nos 7 DU"
    assert _abs(d.car, "cad", "du")["valor"] == pdr.br(5 / DU_B, 2)
    nec = rn.moeda((1.5e6 - real) / RESTA_A)
    assert kpi(d.exe, "Ating. projetado")["detalhe"] == f"nec. {nec}/dia"
    assert linhas(kpi(d.meta, "Faturamento"))["Nec./dia"] == nec


def test_RN_GER_007_cartoes_top30_comprou_ate_hoje(d):
    """TOP 30 = os 30 maiores líquidos de jul a out entre os clientes de AM,
    RR, PA e MA; compraram em nov até hoje: 5."""
    s = por_cliente_entre(d.itens, date(2026, 7, 1), date(2026, 10, 31))
    cands = [c for c, v in s.items() if v > 0.005 and str(
        (d.ctx.cliente(c) or {}).get("uf") or "").upper() in pcx.UFS_TOP30]
    top = sorted(cands, key=lambda c: -s[c])[:30]
    nov = por_cliente_entre(d.itens, _ini(HOJE), HOJE)
    assert sum(1 for c in top if nov.get(c, 0) > 0.005) == 5
    assert set(d.car["top30"]) == set(top)
    assert _abs(d.car, "top30")["valor"] == "5 de 30"
    assert _rrm(d.rrm, "res", "top30")["valor"] == "5 de 30"


def test_RN_GER_002_pedidos_em_aberto_cartoes_executivo_e_farol_de_pedidos(d):
    """Pedidos em aberto (VEA digitados no mês): 10 pedidos, R$ 12.696, 3
    atrasados, iguais no Farol de Pedidos, no Executivo e nos cartões."""
    vea = [it for it in d.ctx.tabela["itens"] if it["tipo"] == "VEA"
           and it.get("dt_pedido") and it["dt_pedido"] >= _ini(HOJE)]
    n = len({(i["filial"], i["pedido"]) for i in vea})
    v = sum(i["valor"] or 0 for i in vea)
    assert (n, round(v)) == (10, 12696)
    assert kpi(d.ped, "Em aberto")["valor"] == "10"
    assert "3 atrasado" in kpi(d.ped, "Em aberto")["detalhe"]
    k = kpi(d.exe, "Pedidos em aberto")
    assert k["valor"] == rn.moeda(v)
    assert linhas(k)["Pedidos"] == "10" and linhas(k)["Atrasados"] == "3"
    assert _abs(d.car, "ped")["extra"] == \
        f"+ 10 pedidos em aberto ({pcx.reais(v)})"
    pl = _placar(d.exe, "Pedidos em aberto")
    assert (pl["rotulo"], pl["impacto"]) == ("10 pedidos", pytest.approx(v))


@_defeito(
    "DEFEITO T-0060 lote 2 (D12a): o subtítulo dos cartões diz 'novembro "
    "até 18/11' (grupo B) para todos, mas faturamento, positivação, pedidos "
    "e TOP 30 contam até 19/11 (o RRM já diz 'até 19/11 (13 de 19 dias "
    "úteis)'); dono modulo-farois, arquivo painel_cartoes.py, função "
    "subtitulo (e calcular, que devolve só dados_ate)")
def test_RN_GER_007_cartoes_subtitulo_com_a_data_do_grupo_A(d):
    assert pcx.subtitulo(d.car).startswith("novembro até 19/11")


@_defeito(
    "DEFEITO T-0060 lote 2 (D12b): o rótulo/regra do faturamento diz 'até "
    "ontem', mas o real conta hoje (decisão 43); dono modulo-farois, "
    "arquivos painel_cartoes.py (calcular, card 'fat') e painel_rrm.py "
    "(calcular, ajuda do 'fat')")
def test_RN_GER_007_regra_do_faturamento_nao_diz_ate_ontem(d):
    assert "até ontem" not in _abs(d.car, "fat")["regra"]
    assert "até ontem" not in _rrm(d.rrm, "res", "fat")["ajuda"]


@_defeito(
    "DEFEITO T-0060 lote 2 (D13): '+ N pedidos em aberto (x por DU)' do "
    "cartão Pedidos faturados por DU divide pelos DU até ontem (ndp); "
    "pedidos são grupo A (ndp_a, com hoje); dono modulo-farois, arquivo "
    "painel_cartoes.py, função calcular (du_card 'ped')")
def test_RN_GER_007_pedidos_em_aberto_por_du_usa_os_du_com_hoje(d):
    # com os DU da base (12 × 13) os dois dão 0,8; com ndp = 6 a conta
    # errada aparece (10 ÷ 6 = 1,7 × 10 ÷ 13 = 0,8)
    r = pcx.calcular(d.ctx, 2026, 11, dd=dict(d.dir, ndp=6))
    assert _abs(r, "ped", "du")["extra"].endswith(
        f"({pdr.br(10 / DU_A, 1)} por DU)")


# ===================================================================
# RRM (painel_rrm): estados e anéis
# ===================================================================
def test_RN_GER_006_rrm_faturamento_por_estado_soma_a_projecao(d):
    """Estado = filial da nota; cada barra = real do estado ÷ 13 × 19; a
    soma dos estados = a projeção do Diretor; RR sem nota = R$ 0."""
    s = defaultdict(float)
    for it in notas(d.itens, _ini(HOJE), HOJE):
        s[rn.uf_da_filial(it["filial"]) or "?"] += liq(it)
    b = {x[0]: x[1] for x in _rrm(d.rrm, "res", "fat")["estados"]["barras"]}
    for uf in ("AM", "PA", "MA"):
        assert b[uf] == pytest.approx(s[uf] / DU_A * DU_MES)
    assert b["RR"] == 0
    assert sum(b.values()) == pytest.approx(card(d.dir, "fat")["projecao"])


def test_RN_GER_006_rrm_pedidos_por_estado_somam_a_projecao(d):
    b = {x[0]: x[1] for x in _rrm(d.rrm, "res", "ped")["estados"]["barras"]}
    assert sum(b.values()) == pytest.approx(58 / DU_A * DU_MES)
    assert _rrm(d.rrm, "res", "ped")["valor"] == "85"


def test_RN_GER_007_rrm_aneis_mtd_grupo_A_e_grupo_B(d):
    """MTD = real ÷ meta até a data: faturamento e positivação com 13 DU;
    peças e cadastros (B) com 12 DU."""
    real = real_entre(d.itens, _ini(HOJE), HOJE)

    def aneis(chave):
        return {x[0]: x[1:] for x in _rrm(d.rrm, "res", chave)["aneis"]}
    assert aneis("fat")["MTD"][0] == pytest.approx(
        real / (1.5e6 * DU_A / DU_MES) * 100)
    assert aneis("pos")["MTD"][1] == pdr.br(163 * DU_A / DU_MES) == "112"
    assert aneis("pecas")["MTD"][1] == "379 mil"       # 600.000 × 12 ÷ 19
    assert aneis("cad")["MTD"][1] == "114"             # 180 × 12 ÷ 19
    assert d.rrm["sub"]["res"].startswith(
        "visão absoluta · novembro até 19/11 (13 de 19 dias úteis)")


# ===================================================================
# Painel Executivo (vc_painel) e visão executiva
# ===================================================================
def test_RN_GER_002_executivo_devolucoes_m3m_e_volume(d):
    """Devoluções = DEV de 01/11 a 19/11, % do faturado líquido; M3M = média
    do líquido de ago, set e out; volume = unidades VND − DEV, ÷ 13 × 19."""
    real = real_entre(d.itens, _ini(HOJE), HOJE)
    nov = list(notas(d.itens, _ini(HOJE), HOJE))
    dev = sum(abs(it["valor"]) for it in nov if it["tipo"] == "DEV")
    assert round(dev) == 5552
    k = kpi(d.exe, "Devoluções", "Faturamento")
    assert k["valor"] == rn.moeda(dev)
    assert k["detalhe"] == f"{pdr.br(dev / real * 100, 1)}% do faturado"
    m3m = sum(mes_fechado(d.itens, 2026, m)[0] for m in (8, 9, 10)) / 3
    assert kpi(d.exe, "M3M", "Faturamento")["valor"] == rn.moeda(m3m)
    assert _placar(d.exe, "M3M · média 3 meses")["valor"] == \
        f"−{pdr.br(abs(real / DU_A * DU_MES / m3m - 1) * 100, 1)}%"
    vol = sum(it["qtd"] * (1 if it["tipo"] == "VND" else -1) for it in nov)
    assert round(vol) == 2497
    assert kpi(d.exe, "Volume", "Volume")["valor"] == pdr.br(vol)
    assert kpi(d.exe, "Projeção", "Volume")["valor"] == \
        pdr.br(vol / DU_A * DU_MES) == "3.649"


def test_RN_GER_003_executivo_positivacao_m3m_e_placar(d):
    """M3M de positivados = média de ago, set e out (líquido > 0)."""
    m3 = sum(len(mes_fechado(d.itens, 2026, m)[1]) for m in (8, 9, 10)) / 3
    assert kpi(d.exe, "M3M", "Positivação")["valor"] == pdr.br(m3)
    pl = _placar(d.exe, "Clientes")
    assert pl["valor"] == "45"
    assert pl["detalhe"].startswith(f"M3M {pdr.br(m3)}/mês")
    real = real_entre(d.itens, _ini(HOJE), HOJE)
    assert _placar(d.exe, "Meta x Real")["impacto"] == pytest.approx(
        real / DU_A * DU_MES - 1.5e6)


@_defeito(
    "DEFEITO T-0060 lote 2 (D7): 'Meta de positivação · falta 117' soma o "
    "que falta vendedor a vendedor (o cliente positivado por 2 vendedores "
    "conta 2 vezes: 46 × 45); o Farol de Metas e o Diretor dizem 163 − 45 "
    "= 118; dono modulo-farois, arquivo relatorios_nucleo.py, função "
    "painel_executivo (aba Positivação, tot_pos/kpis_pos)")
def test_RN_GER_003_executivo_meta_de_positivacao_falta_igual_ao_metas(d):
    k = kpi(d.exe, "Meta de positivação", "Positivação")
    assert k["detalhe"].endswith("falta 118")


@_defeito(
    "DEFEITO T-0060 lote 2 (D1): Visitas no Executivo (aba Produtividade, "
    "do Farol de Visita, e placar da visão executiva, do acomp do Metas) "
    "mostram 1.074 (com o Espelho de hoje) e projeção 1.445; visitas são "
    "grupo B: 989 · até 18/11 e projeção 989 ÷ 12 × 19 = 1.566, como o "
    "Diretor; dono modulo-farois, arquivos relatorios_nucleo.py "
    "(farol_visitas, cartão Visitas) e visao_executiva.py (montar, "
    "cartão 5 Visitas)")
def test_RN_GER_007_executivo_visitas_ate_ontem_igual_ao_diretor(d):
    k = kpi(d.exe, "Visitas", "Produtividade")
    assert k["valor"] == "989"
    assert linhas(k)["Projeção do mês"].startswith("1.566")
    assert _placar(d.exe, "Visitas")["valor"] == "989"


@_defeito(
    "DEFEITO T-0060 lote 2 (D5): Aderência no Executivo (Produtividade, do "
    "Farol de Visita) vai até hoje: 55% (562 de 1.019, 'até 19/11'); grupo "
    "B: até ontem, 56% (565 de 1.007), como o Diretor; dono modulo-farois, "
    "arquivo relatorios_nucleo.py, função farol_visitas (cartão Aderência)")
def test_RN_GER_007_executivo_aderencia_ate_ontem_igual_ao_diretor(d):
    k = kpi(d.exe, "Aderência", "Produtividade")
    assert k["valor"] == "56%"
    assert k["rotulo"].endswith("até 18/11")


@_defeito(
    "DEFEITO T-0060 lote 2 (D6): Conversão do Executivo = % CONV. do Farol "
    "de Visita (9,1%: por vendedor e com o dia de hoje) × '% Conversão nos "
    "visitados' do Diretor (7,8%: o cliente conta uma vez na BAP, até "
    "ontem); o mesmo indicador com 2 números; dono modulo-farois, arquivos "
    "relatorios_nucleo.py (painel_executivo, kpi 'Conversão'; farol_visitas, "
    "% CONV.) e painel_diretor.py (calcular, conv_visitados)")
def test_RN_GER_007_executivo_conversao_igual_ao_diretor(d):
    cvv = card(d.dir, "conv_visitados")["numero"]
    assert kpi(d.exe, "Conversão", "Produtividade")["valor"] == \
        rn.p(cvv * 100)


@_defeito(
    "DEFEITO T-0060 lote 2 (D8): o placar 'Devoluções' diz '4,7% do "
    "faturado' (÷ venda bruta R$ 118.254); a aba Faturamento diz 4,9% (÷ "
    "líquido R$ 112.701, RN-GER-002); dono modulo-farois, arquivo "
    "visao_executiva.py, função montar (cartão 12 Devoluções)")
def test_RN_GER_002_placar_devolucoes_pct_do_faturado_liquido(d):
    assert _placar(d.exe, "Devoluções")["rotulo"] == \
        kpi(d.exe, "Devoluções", "Faturamento")["detalhe"]


@_defeito(
    "DEFEITO T-0060 lote 2 (D9): o placar 'Ticket e IPP' = venda bruta ÷ "
    "pedidos com VND = R$ 2.039 (M3M R$ 3.151); o ticket por pedido é "
    "líquido ÷ pedidos faturados = R$ 1.943 (M3M R$ 2.821, RN-GER-002), "
    "como a aba Itens por pedido (lote 1); dono modulo-farois, arquivo "
    "visao_executiva.py, função montar (cartão 10 Ticket e IPP)")
def test_RN_GER_002_placar_ticket_por_pedido_pelo_liquido(d):
    real = real_entre(d.itens, _ini(HOJE), HOJE)
    n = len(pedidos_entre(d.itens, _ini(HOJE), HOJE))
    assert _placar(d.exe, "Ticket e IPP")["valor"] == f"R$ {pdr.br(real / n)}"


@_defeito(
    "DEFEITO T-0060 lote 2 (D10): na aba Preço, 'Faturamento NOV/26' mostra "
    "a venda bruta (R$ 118.254, sem tirar a devolução); vale qualquer das "
    "duas correções (decisão do Alexandre): o líquido R$ 112.701 com o "
    "rótulo 'Faturamento' (RN-GER-002) ou o bruto com o rótulo 'Venda'; "
    "dono modulo-farois, arquivo relatorios_nucleo.py, função farol_preco "
    "(kpi Faturamento)")
def test_RN_GER_002_executivo_preco_faturamento_e_o_liquido_ou_rotulo_venda(
        d):
    real = real_entre(d.itens, _ini(HOJE), HOJE)
    bruto = sum(it["valor"] for it in notas(d.itens, _ini(HOJE), HOJE)
                if it["tipo"] == "VND")
    ks = kpis(d.exe, "Preço")
    fat = next((k for r_, k in ks.items() if r_.startswith("Faturamento")),
               None)
    venda = next((k for r_, k in ks.items() if r_.startswith("Venda")), None)
    assert (fat is not None and fat["valor"] == rn.moeda(real)) or (
        fat is None and venda is not None
        and venda["valor"] == rn.moeda(bruto))


# ===================================================================
# Farol de Metas × Diretor/RRM (peças, cadastros e visitas no grupo B)
# ===================================================================
def test_RN_GER_007_metas_positivacao_bate_com_o_diretor(d):
    k = linhas(kpi(d.meta, "Positivação"))
    assert k["Projeção do mês"] == "66 (40%)"
    assert k["Nec./dia"] == pdr.br((163.25 - 45) / RESTA_A, 1) == "19,7"
    assert k["Meta até a data"] == pdr.br(163.25 * DU_A / DU_MES)


@_defeito(
    "DEFEITO T-0060 lote 2 (D2): o cartão Visitas do Farol de Metas mostra "
    "1.074 'real até a data' (com hoje) e projeção 1.570 (1.074 ÷ 13 × 19, "
    "regra do grupo A); visitas são grupo B: 989 · até 18/11, projeção "
    "1.566 e nec./dia (1.620 − 989) ÷ 7 = 90,1; dono modulo-farois (com "
    "modulo-metas no real do acomp), arquivo relatorios_nucleo.py, função "
    "_cartoes_farol (hoje_b só chega na parcial de RV)")
def test_RN_GER_007_metas_visitas_ate_ontem(d):
    k = kpi(d.meta, "Visitas")
    assert k["valor"] == "989"
    assert linhas(k)["Projeção do mês"].startswith("1.566")
    assert linhas(k)["Nec./dia"] == "90,1"


@_defeito(
    "DEFEITO T-0060 lote 2 (D3): o cartão Peças do Farol de Metas mostra R$ "
    "11.015 (até hoje) e projeção R$ 16.099 (÷ 13 × 19); peças são grupo "
    "B: R$ 10.674 · até 18/11 (o RRM e os cartões), projeção R$ 16.900 e "
    "nec./dia (600.000 − 10.674) ÷ 7 = R$ 84.189; dono modulo-farois (com "
    "modulo-metas), arquivo relatorios_nucleo.py, função _cartoes_farol e "
    "GRUPO_B_FAROL (sem 'PEÇAS')")
def test_RN_GER_007_metas_pecas_ate_ontem_igual_ao_rrm(d):
    k = kpi(d.meta, "Peças")
    assert k["valor"] == "R$ 10.674"
    assert linhas(k)["Projeção do mês"].startswith("R$ 16.900")
    assert linhas(k)["Nec./dia"] == "R$ 84.189"


@_defeito(
    "DEFEITO T-0060 lote 2 (D4), aguarda decisão do Alexandre: cadastros "
    "com compra têm 2 números. Até 18/11, a regra dos cartões e do RRM "
    "(dtcad da TABELA_BAP, cliente positivado) dá 5; a do Farol de Metas "
    "(DATA_CADASTRO da BASE_CLIENTE, linha positivada) dá 4. A diferença é "
    "1 cliente cadastrado em 04/11 que não está na BASE_CLIENTE. O teste "
    "só confere que é um número só, até ontem; dono modulo-metas "
    "(meta_nucleo, cadastro_com_compra) com modulo-farois "
    "(painel_cartoes._da_tabela e painel_rrm._da_tabela_uf)")
def test_RN_GER_007_cadastros_com_compra_um_numero_so(d):
    assert kpi(d.meta, "Cad. com compra")["valor"] == \
        _abs(d.car, "cad")["valor"]


# ===================================================================
# Datas: último DU e o hoje do contexto
# ===================================================================
@_defeito(
    "DEFEITO T-0060 lote 2 (D14): no último DU (30/11, o mês ainda corre) o "
    "Executivo diz 'mês fechado' na Projeção (du_rest = 0) e no Volume "
    "(fator = 1); o Metas já mostra 'Falta hoje'; dono modulo-farois, "
    "arquivo relatorios_nucleo.py, funções painel_executivo (kpi Projeção) "
    "e a aba Volume (kpis_vol)")
def test_RN_GER_007_executivo_no_ultimo_du_nao_diz_mes_fechado(monkeypatch):
    ult = date(2026, 11, 30)
    monkeypatch.setattr(rn, "hoje_manaus", lambda: ult)
    exe = rn.montar("vc_painel", RAIZ, hoje=ult, params=dict(PARAMS))
    assert kpi(exe, "Projeção")["detalhe"] != "mês fechado"
    assert kpi(exe, "Projeção", "Volume")["detalhe"] != "mês fechado"


@_defeito(
    "DEFEITO T-0060 lote 2 (D15): o bloco meta@ (Farol de Metas, acomp) usa "
    "o dia da máquina (hoje_manaus), não o hoje do contexto: com o contexto "
    "em 19/11 e a máquina em 30/11, dias_restantes = 0 e o Metas, o "
    "Executivo e o Diretor mostram 'Desafio até a data R$ 1.500.000' e "
    "projeção = real; dono engenheiro-dados (bap_dados._bloco_meta e "
    "carregar) com modulo-farois (relatorios_nucleo.meta_do_periodo)")
def test_RN_GER_007_acomp_do_metas_usa_o_hoje_do_contexto(monkeypatch):
    monkeypatch.setattr(rn, "hoje_manaus", lambda: date(2026, 11, 30))
    ctx = rn.Contexto(RAIZ, HOJE, None, dict(PARAMS))
    ac = rn.meta_do_periodo(ctx)["acomp"]
    assert (ac["dias_restantes"], ac["dias_restantes_b"]) == (RESTA_A,
                                                              RESTA_B)


# ===================================================================
# RN-GER-005: a conta 000040 fora em todos os números
# ===================================================================
CLI_40_NOV, CLI_40_OUT = "999901", "999902"


@pytest.fixture(scope="module")
def com_000040(manaus_19):
    """A base congelada + 2 notas fictícias da conta 000040: R$ 50.000 em
    10/11 (peças) e R$ 200.000 em 15/10. Nenhum número pode mudar."""
    ctx = rn.Contexto(RAIZ, HOJE, None, dict(PARAMS))
    its = ctx.tabela["itens"]
    base_nov = next(it for it in its if it["tipo"] == "VND"
                    and it.get("dt_nf") and it["dt_nf"].month == 11
                    and rn._eh_pecas(ctx, it["cod"]))
    extra = [dict(base_nov, cliente=CLI_40_NOV, vend="000040",
                  pedido="T40A", nf="T40A", valor=50000.0, qtd=1,
                  dt_nf=date(2026, 11, 10)),
             dict(base_nov, cliente=CLI_40_OUT, vend="000040",
                  pedido="T40B", nf="T40B", valor=200000.0, qtd=1,
                  dt_nf=date(2026, 10, 15))]
    ctx._b["tabela"] = dict(ctx.tabela, itens=list(its) + extra)
    return ctx


@pytest.fixture(scope="module")
def dir_000040(com_000040):
    return pdr.calcular(com_000040, 2026, 11, gravar_hist=False)


def test_RN_GER_005_diretor_faturamento_sem_a_000040(dir_000040, d):
    assert card(dir_000040, "fat")["numero"] == pytest.approx(
        card(d.dir, "fat")["numero"])
    assert card(dir_000040, "pos")["numero"] == 45


@_defeito(
    "DEFEITO T-0060 lote 2 (D16a): contas-chave do Diretor somam jul–out "
    "sem tirar a conta 000040 (o cliente de teste com R$ 200 mil entra: "
    "meta 30 × 29); dono modulo-farois, arquivo painel_diretor.py, função "
    "calcular (soma4)")
def test_RN_GER_005_diretor_contas_chave_sem_a_000040(dir_000040):
    assert card(dir_000040, "contas_chave")["meta"] == 29


@_defeito(
    "DEFEITO T-0060 lote 2 (D16b): o Real do Painel Executivo soma a conta "
    "000040 (R$ 162.701 × R$ 112.701 do Diretor e do Farol de Pedidos); "
    "dono modulo-farois, arquivo relatorios_nucleo.py, função "
    "painel_executivo (no_periodo sem _conta_valida; também visao_executiva"
    ".montar)")
def test_RN_GER_005_executivo_real_sem_a_000040(com_000040, d):
    exe = rn.painel_executivo(com_000040)
    assert kpi(exe, "Real")["valor"] == kpi(d.exe, "Real")["valor"]


def test_RN_GER_005_cartoes_pedidos_sem_a_000040(com_000040, d):
    assert pcx._da_tabela(com_000040, 2026, 11, HOJE)["ped"] == \
        pcx._da_tabela(d.ctx, 2026, 11, HOJE)["ped"]


@_defeito(
    "DEFEITO T-0060 lote 2 (D16c): peças e itens dos cartões somam a conta "
    "000040 (os pedidos não: usam pedidos_faturados_ate); dono "
    "modulo-farois, arquivo painel_cartoes.py, função _da_tabela")
def test_RN_GER_005_cartoes_pecas_e_itens_sem_a_000040(com_000040, d):
    a = pcx._da_tabela(com_000040, 2026, 11, HOJE)
    b = pcx._da_tabela(d.ctx, 2026, 11, HOJE)
    assert (a["pecas"], a["itens"]) == (pytest.approx(b["pecas"]),
                                        b["itens"])


def _ctx_ficticio(itens, uf="AM"):
    return SimpleNamespace(tabela={"itens": itens},
                           cliente=lambda c: {"cod": c, "uf": uf})


def _v(cli, d_, valor, vend="000101"):
    return {"dt_nf": d_, "tipo": "VND", "valor": valor, "cliente": cli,
            "filial": AM, "pedido": f"P{cli}", "nf": f"N{cli}",
            "vend": vend, "qtd": 1, "cod": "X1"}


@_defeito(
    "DEFEITO T-0060 lote 2 (D16d): o TOP 30 soma a conta 000040 no "
    "faturamento de jul–out; dono modulo-farois, arquivo painel_cartoes.py, "
    "função _liquido_por_cliente (usada por _top30)")
def test_RN_GER_005_top30_sem_a_000040():
    out = date(2026, 10, 5)
    itens = [_v(f"9990{i:02d}", out, 1000.0 + i) for i in range(30)]
    itens.append(_v("999999", out, 900000.0, vend="000040"))
    top = pcx._top30(_ctx_ficticio(itens), 2026, 11)
    assert "999999" not in top and len(top) == 30


@_defeito(
    "DEFEITO T-0060 lote 2 (D16e): positivou() conta a venda da 000040 "
    "(o cliente só da conta de teste sai da lista de compráveis do Diretor "
    "e entra como positivado no Executivo); dono modulo-farois, arquivo "
    "relatorios_nucleo.py, função positivou")
def test_RN_GER_005_positivou_sem_a_000040():
    ctx = _ctx_ficticio([_v("999901", date(2026, 11, 3), 500.0,
                            vend="000040")])
    assert rn.positivou(ctx, "999901", "2026-11") is False
