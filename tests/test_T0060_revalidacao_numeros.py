"""T-0060 lote 2: revalidação de todos os números do Painel do Diretor
(painel_diretor, painel_cartoes, painel_rrm) e do Painel Executivo
(vc_painel, visão executiva) contra o farol de origem (R-20261127-180253:
"revalide todos os numeros").

Regras (docs/produto/03-regras.md):
- RN-GER-002: faturado = VND − DEV, pela data da NF; ticket pelo líquido.
- RN-GER-003: positivação = cliente com líquido > 0 no mês.
- RN-GER-005: a conta 000040 (teste) fica fora.
- RN-GER-006: estado do faturamento = filial da nota.
- RN-GER-007 (decisões 43 e 48): lista A (faturamento, volume,
  positivação, pedidos, ticket, UF, Farol de Metas, Diretor) CONTA HOJE:
  projeção = real ÷ DU passados (com hoje) × DU do mês. Lista B (peças,
  cadastros com compra, visitas, conversão, aderência, jornada, TMA...)
  fica até ontem, com o período no rótulo: projeção = real ÷ DU fechados ×
  DU do mês. Markup, desconto, saldo, inadimplência e estoque não mudam.
- Definição de pronto: o número do Diretor bate com o farol de origem.

Dado: as bases congeladas do repositório com hoje = 19/11/2026 (DU de NOV/26:
19; passados com hoje: 13; fechados até ontem: 12). O dia de Manaus da
máquina (rn.hoje_manaus) fica preso em 19/11 neste módulo, como na
produção (hoje do contexto = hoje de Manaus). Nada é gravado em
RELATORIOS/ (o histórico do Diretor vai para a cópia do conftest). Os
testes de função pura e os itens injetados usam códigos fictícios
(999901...), sem nome, CNPJ ou telefone (regra 6).

O que o lote 1 já testa (tests/test_T0060_painel_x_pedidos.py) não se
repete aqui: projeção do faturamento 164.717, positivação projetada 66,
peças do RRM até ontem, visitas do Diretor 989 e projeção 1.566, parcial de
RV. O desconto 15,0% × 15,1% é a T-0048 (xfail em
tests/test_T0036_analista_robo.py).

Número que não bate: xfail(strict=True) com o defeito, o dono, o arquivo e
a função. A matriz está em docs/testes/T-0060-revalidacao.md.
"""
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path
from types import SimpleNamespace

import pytest

import painel_cartoes as pcx
import painel_diretor as pdr
import painel_rrm as prm
import relatorios_nucleo as rn

RAIZ = Path(__file__).resolve().parent.parent
HOJE = date(2026, 11, 19)
ONTEM = date(2026, 11, 18)
PARAMS = {"ANO": "2026", "MÊS": "11"}
DU_MES, DU_A, DU_B = 19, 13, 12          # do mês · com hoje · até ontem
RESTA_A, RESTA_B = DU_MES - DU_A, DU_MES - DU_B
AM, PA, MA = "0101002", "0101005", "0101006"


# ------------------------------------------------------------ regra (teste)
def _liq(it):
    if it["tipo"] == "VND":
        return it["valor"]
    if it["tipo"] == "DEV":
        return -abs(it["valor"])
    return None


def _sem_40(it):
    return str(it.get("vend") or "").strip().zfill(6) != "000040"


def _notas(itens, de, ate):
    """VND/DEV com data da NF entre de e ate (inclusive), sem a 000040."""
    for it in itens:
        d = it.get("dt_nf")
        if d and de <= d <= ate and _sem_40(it) and _liq(it) is not None:
            yield it


def _ini(d):
    return d.replace(day=1)


def _fim(a, m):
    return date(a + (m == 12), m % 12 + 1, 1) - timedelta(days=1)


def _real(itens, de, ate):
    return sum(_liq(it) for it in _notas(itens, de, ate))


def _por_cliente(itens, de, ate):
    s = defaultdict(float)
    for it in _notas(itens, de, ate):
        s[it["cliente"]] += _liq(it)
    return s


def _positivados(itens, de, ate):
    return {c for c, v in _por_cliente(itens, de, ate).items() if v > 0.005}


def _pedidos(itens, de, ate):
    s = defaultdict(float)
    for it in _notas(itens, de, ate):
        if it.get("pedido"):
            s[(it["filial"], it["pedido"])] += _liq(it)
    return {k for k, v in s.items() if v > 0.005}


def _mes(itens, a, m):
    """(real, positivados) do mês fechado a/m."""
    de, ate = date(a, m, 1), _fim(a, m)
    return _real(itens, de, ate), _positivados(itens, de, ate)


# ------------------------------------------------------------ leitura
def _kpi(rel, rotulo, painel=None):
    ks = rel["kpis"] if painel is None else next(
        p for p in rel["paineis"] if p.get("titulo") == painel)["kpis"]
    return next(k for k in ks if str(k["rotulo"]).startswith(rotulo))


def _linhas(k):
    return {a: b for a, b, *_ in (k.get("linhas") or [])}


def _card(dire, chave):
    return next(c for c in dire["cards"] if c["chave"] == chave)


def _lin(card, rot):
    return dict(card["linhas"])[rot]


def _abs(car, chave, visao="abs"):
    return next(c for c in car[visao] if c["chave"] == chave)


def _rrm(r, visao, chave):
    return next(c for c in r[visao] if c["chave"] == chave)


def _placar(exe, farol):
    blocos = exe["painel_pre"]["painel"]["blocos"]
    cs = next(b for b in blocos if b.get("tipo") == "placar")["cartoes"]
    return next(c for c in cs if c["farol"] == farol)


def _num(s):
    return pdr._num(s)


# ------------------------------------------------------- montagem (dado real)
@pytest.fixture(scope="module")
def manaus_19():
    """O dia de Manaus da máquina = o hoje do contexto (como na produção)."""
    mp = pytest.MonkeyPatch()
    mp.setattr(rn, "hoje_manaus", lambda: HOJE)
    yield
    mp.undo()


@pytest.fixture(scope="module")
def d(manaus_19):
    ctx = rn.Contexto(RAIZ, HOJE, None, dict(PARAMS))
    itens = [it for it in ctx.tabela["itens"] if not it.get("_ped")]
    dire = pdr.calcular(ctx, 2026, 11, gravar_hist=False)
    car = pcx.calcular(ctx, 2026, 11, dd=dire)
    rrm = prm.calcular(ctx, 2026, 11, dd=dire, dc=car)

    def mont(rid, hoje=HOJE):
        return rn.montar(rid, RAIZ, hoje=hoje, params=dict(PARAMS))
    return SimpleNamespace(
        ctx=ctx, itens=itens, dir=dire, car=car, rrm=rrm,
        exe=mont("vc_painel"), ped=mont("pv_pedidos"),
        meta=mont("vc_meta"), vis19=mont("vc_visitas"),
        vis18=mont("vc_visitas", ONTEM), mk=mont("vc_markup"),
        saldo=mont("vc_saldo"))


def _desafio(d):
    return _num(_kpi(d.exe, "Desafio comercial")["valor"])


def _meta_pos(d):
    k = _kpi(d.meta, "Positivação")
    return _num(k["detalhe"].split("meta do mês")[-1])


# ===================================================================
# 1 · Painel do Diretor — RESULTADO DO MÊS (lista A, hoje conta)
# ===================================================================
def test_RN_GER_002_diretor_faturamento_valor_e_media_du(d):
    """Real = VND − DEV de 01/11 a 19/11 (hoje conta) = R$ 112.701; média/DU
    = real ÷ 13 = R$ 8.669 ("R$ 8,7 mil")."""
    real = _real(d.itens, _ini(HOJE), HOJE)
    assert round(real) == 112701
    c = _card(d.dir, "fat")
    assert c["numero"] == pytest.approx(real)
    assert c["valor"] == pdr.moeda(real, True) == "R$ 113 mil"
    assert _lin(c, "Média/DU") == pdr.moeda(real / DU_A, True) == "R$ 8,7 mil"
    # o mesmo real no Farol de Pedidos, no Executivo e no Farol de Metas
    assert _kpi(d.ped, "Faturado")["valor"] == rn.moeda(real)
    assert _kpi(d.exe, "Real")["valor"] == rn.moeda(real)
    assert _kpi(d.meta, "Faturamento")["valor"] == rn.moeda(real)


def test_RN_GER_007_diretor_faturamento_gap_e_ating_projetado(d):
    """Desafio = FAT. META do Farol de Metas (R$ 1.500.000); GAP = desafio −
    real = R$ 1.387.299 ("R$ 1,39 mi"); % ating. proj. = 164.717 ÷ 1,5 mi
    = 11%."""
    real = _real(d.itens, _ini(HOJE), HOJE)
    proj = real / DU_A * DU_MES
    des = _desafio(d)
    assert des == 1500000
    c = _card(d.dir, "fat")
    assert c["meta"] == pytest.approx(des)
    assert _lin(c, "GAP meta") == pdr.moeda(des - real, True) == "R$ 1,39 mi"
    assert _lin(c, "% ating. proj.") == pdr.pct(proj / des) == "11%"
    # o Executivo e o Metas dizem o mesmo
    assert _kpi(d.exe, "Desafio comercial")["detalhe"] == \
        f"falta {rn.moeda(des - real)}"
    assert _kpi(d.exe, "Ating. projetado")["valor"] == "11%"
    assert _linhas(_kpi(d.meta, "Faturamento"))["Projeção do mês"] == \
        f"{rn.moeda(proj)} (11%)"


def test_RN_GER_003_diretor_positivacao_media_gap_e_ating(d):
    """45 positivados até 19/11; média/DU 45 ÷ 13 = 3,5; meta 163 (Farol de
    Metas); GAP 163 − 45 = 118; % ating. proj. = 65,8 ÷ 163 = 40%."""
    pos = _positivados(d.itens, _ini(HOJE), HOJE)
    assert len(pos) == 45
    meta = _meta_pos(d)
    assert meta == 163
    c = _card(d.dir, "pos")
    assert c["valor"] == "45"
    assert _lin(c, "Média/DU") == pdr.br(45 / DU_A, 1) == "3,5"
    assert _lin(c, "GAP meta") == pdr.br(meta - 45) == "118"
    assert _lin(c, "% ating. proj.") == pdr.pct(45 / DU_A * DU_MES / meta) \
        == "40%"
    # Metas e Executivo
    assert _kpi(d.meta, "Positivação")["valor"] == "45"
    assert _kpi(d.exe, "Positivados", "Positivação")["valor"] == "45"


def test_RN_GER_002_diretor_ticket_valor_media_mom_e_m3m(d):
    """Ticket = líquido ÷ positivados = 112.701 ÷ 45 = R$ 2.504; MoM contra
    out (148.970 ÷ 71); M3M contra a média dos tickets de ago, set e out."""
    real = _real(d.itens, _ini(HOJE), HOJE)
    tk = real / 45
    assert round(tk) == 2504
    tks = {}
    for m in (8, 9, 10):
        f_, p_ = _mes(d.itens, 2026, m)
        tks[m] = f_ / len(p_)
    assert round(tks[10] * 71) == 148970
    c = _card(d.dir, "ticket")
    assert c["valor"] == pdr.moeda(tk, True) == "R$ 2,5 mil"
    assert _lin(c, "Média/DU") == (f"{pdr.moeda(real / DU_A, True)} ÷ "
                                   f"{pdr.br(45 / DU_A, 1)}")
    mom = tk / tks[10] - 1
    m3m = tk / (sum(tks.values()) / 3) - 1
    assert _lin(c, "MoM") == f"+{pdr.br(mom * 100)}% vs out" == "+19% vs out"
    assert _lin(c, "M3M") == f"−{pdr.br(abs(m3m) * 100)}% vs ago–out"


def test_RN_GER_007_diretor_markup_igual_ao_farol_e_media_du_ate_ontem(d):
    """Markup = o do Farol de Markup (26,9%), sem projeção; média/DU =
    margem do farol × (faturado até ontem ÷ faturado do mês) ÷ 12 DU."""
    k_mk = _kpi(d.mk, "Markup")
    margem = _num(_kpi(d.mk, "Margem")["valor"])
    f_ont = _real(d.itens, _ini(HOJE), ONTEM) / _real(
        d.itens, _ini(HOJE), _fim(2026, 11))
    c = _card(d.dir, "markup")
    assert c["valor"] == k_mk["valor"] == "26,9%"
    assert _lin(c, "Projeção") == "26,9%"
    assert _lin(c, "Média/DU") == pdr.moeda(margem * f_ont / DU_B, True)
    assert _kpi(d.exe, "Markup")["valor"] == "26,9%"


def test_RN_GER_007_diretor_desconto_media_du_ate_ontem(d):
    """Média/DU do desconto = R$ de desconto do Farol de Saldo × (faturado até
    ontem ÷ do mês) ÷ 12. O % (15,0 × 15,1) é a T-0048."""
    k_dc = _kpi(d.saldo, "Desconto comercial")
    dc_rs = _num(k_dc["detalhe"])
    f_ont = _real(d.itens, _ini(HOJE), ONTEM) / _real(
        d.itens, _ini(HOJE), _fim(2026, 11))
    c = _card(d.dir, "desconto")
    assert _lin(c, "Média/DU") == pdr.moeda(dc_rs * f_ont / DU_B, True)


@pytest.mark.xfail(strict=True, reason=(
    "DEFEITO T-0060 lote 2 (D11): o título do bloco 1 (RESULTADO DO MÊS) "
    "mostra os DU do grupo B ('· 12 de 19 DU') ao lado do faturamento e da "
    "positivação, que contam hoje (13 de 19, como o cabeçalho); dono "
    "modulo-farois, arquivo painel_diretor.py, função _du_titulo"))
def test_RN_GER_007_diretor_titulo_do_bloco_1_com_os_du_do_grupo_A(d):
    assert d.dir["ndp_a"] == DU_A
    assert pdr._du_titulo(d.dir) == f"· {DU_A} de {DU_MES} DU"


# ===================================================================
# 2 · Painel do Diretor — EXECUÇÃO NO PDV (lista B, até ontem)
# ===================================================================
def test_RN_GER_007_diretor_visitas_media_gap_e_ating(d):
    """989 visitas até 18/11 (lote 1); média/DU 989 ÷ 12 = 82,4; meta 1.620
    (Farol de Visita); GAP 631; % ating. proj. = 1.566 ÷ 1.620 = 97%."""
    c = _card(d.dir, "visitas")
    assert c["numero"] == 989 and c["meta"] == 1620
    assert c["titulo"] == "Visitas · até 18/11"
    assert _lin(c, "Média/DU") == pdr.br(989 / DU_B, 1) == "82,4"
    assert _lin(c, "GAP meta") == "631"
    assert _lin(c, "% ating. proj.") == pdr.pct(989 / DU_B * DU_MES / 1620)


def test_RN_GER_007_diretor_aderencia_igual_ao_farol_de_visita_ate_ontem(d):
    """Aderência = Farol de Visita até 18/11 (565 de 1.007 = 56%); média/DU
    = 565 ÷ 12 de 1.007 ÷ 12."""
    k = _kpi(d.vis18, "Aderência")
    assert k["valor"] == "56%"
    assert "565 visitados de 1.007 programados" in k["detalhe"]
    c = _card(d.dir, "aderencia")
    assert c["titulo"] == "Aderência à rota · até 18/11"
    assert c["numero"] == 56
    assert _lin(c, "Média/DU") == \
        f"{pdr.br(565 / DU_B, 1)} de {pdr.br(1007 / DU_B, 1)}" == \
        "47,1 de 83,9"
    assert _lin(c, "GAP meta") == "34,0 p.p."


def test_RN_GER_007_diretor_jornada_igual_ao_farol_de_visita(d):
    c = _card(d.dir, "jornada")
    assert c["valor"] == "7h04"
    assert _kpi(d.vis18, "Jornada líquida")["valor"] == "07:04"
    assert _lin(c, "% ating. proj.") == pdr.pct(c["numero"] / 8) == "88%"


def test_RN_GER_007_diretor_conversao_e_1a_visita_media_du_ate_ontem(d):
    """% conversão = convertidos ÷ visitados (a regra traz "N de M");
    média/DU = convertidos ÷ 12. O mesmo número no RRM (7,8%) e nos
    cartões (8%)."""
    import re
    c = _card(d.dir, "conv_visitados")
    n, m = (int(x.replace(".", "")) for x in re.search(
        r"\(([\d\.]+) de ([\d\.]+);", c["regra"]).groups())
    assert c["numero"] == pytest.approx(n / m)
    assert c["valor"] == pdr.pct(n / m) == "8%"
    assert _lin(c, "Média/DU") == f"{pdr.br(n / DU_B, 1)} convertidos"
    assert _rrm(d.rrm, "prod", "convv")["valor"] == pcx.pc(n / m * 100, 1) \
        == "7,8%"
    assert _abs(d.car, "convv")["valor"] == "8%"
    p_ = _card(d.dir, "primeira_visita")
    n1 = int(re.search(r"\(([\d\.]+) de", p_["regra"]).group(1))
    assert p_["numero"] == pytest.approx(n1 / m)
    assert _lin(p_, "Média/DU") == f"{pdr.br(n1 / DU_B, 1)} 1ª visita"


# ===================================================================
# 3 · Painel do Diretor — CARTEIRA E CRÉDITO
# ===================================================================
def test_RN_GER_007_diretor_inadimplencia_foto_do_dia_bate_com_farol_e_ufs(d):
    """Foto do dia (sem projeção): R$ 375.007 = Farol de Inadimplência = a
    soma dos estados do RRM."""
    c = _card(d.dir, "inad")
    assert c["numero"] == 375007
    assert _lin(c, "Projeção") == c["valor"] == "R$ 375 mil"
    assert _kpi(d.exe, "Em atraso", "Inadimplência")["valor"] == "R$ 375.007"
    ufs = _rrm(d.rrm, "res", "inad")["estados"]["barras"]
    assert sum(b[1] for b in ufs) == pytest.approx(375007, abs=1)


def test_RN_GER_007_diretor_compraveis_projecao_com_hoje(d):
    """Compram (receita 6m > 0), têm limite e estão em dia, sem compra
    líquida no mês: 177. Projeção = 177 − (já compraram ÷ 13) × 6 DU."""
    pos = _positivados(d.itens, _ini(HOJE), HOJE)
    mes_liq = _por_cliente(d.itens, _ini(HOJE), _fim(2026, 11))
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
    c = _card(d.dir, "compraveis")
    assert c["numero"] == compr
    assert c["projecao"] == pytest.approx(compr - ja / DU_A * RESTA_A)
    assert _lin(c, "Média/DU") == f"{pdr.br(ja / DU_A, 1)} compraram"


def test_RN_GER_005_diretor_contas_chave_jul_a_out_e_projecao(d):
    """Contas-chave = clientes com ≥ R$ 10 mil líquidos de jul a out (sem a
    000040): 29. Compraram em nov até hoje: 5. Projeção = min(29, 5 ÷ 13 ×
    19 = 7,3) = 7; GAP 24; % ating. = 7,3 ÷ 29 = 25%."""
    s = _por_cliente(d.itens, date(2026, 7, 1), date(2026, 10, 31))
    chave = {c for c, v in s.items() if v >= 10000}
    comp = chave & _positivados(d.itens, _ini(HOJE), HOJE)
    assert (len(chave), len(comp)) == (29, 5)
    c = _card(d.dir, "contas_chave")
    proj = min(len(chave), len(comp) / DU_A * DU_MES)
    assert (c["numero"], c["meta"]) == (5, 29)
    assert c["projecao"] == pytest.approx(proj)
    assert _lin(c, "Projeção") == "7"
    assert _lin(c, "GAP meta") == "24"
    assert _lin(c, "% ating. proj.") == pdr.pct(proj / 29) == "25%"
    assert _lin(c, "Média/DU") == pdr.br(5 / DU_A, 1)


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
    c = _card(d.dir, "sem_preco")
    assert c["numero"] == pytest.approx(v_sem, abs=0.01)
    assert c["valor"] == _lin(c, "Projeção") == pdr.moeda(v_sem, True)


# ===================================================================
# Painel · visão absoluta e por DU (painel_cartoes)
# ===================================================================
def test_RN_GER_007_cartoes_faturamento_positivacao_pedidos_e_ticket(d):
    real = _real(d.itens, _ini(HOJE), HOJE)
    peds = _pedidos(d.itens, _ini(HOJE), HOJE)
    assert len(peds) == 58
    f = _abs(d.car, "fat")
    assert f["valor"] == pcx.reais(real)
    assert f["linha"] == (f"ating. {pcx.pc(real / 1.5e6 * 100)} "
                          f"(proj. {pcx.pc(real / DU_A * DU_MES / 1.5e6 * 100)})")
    assert f["gap"] == f"gap {pcx.reais(1.5e6 - real)}"
    fat_out = _mes(d.itens, 2026, 10)[0]
    assert f["vars"][0][:2] == (
        "out", pcx._var_pct(real / DU_A * DU_MES, fat_out)[0]) == \
        ("out", "+11%")
    assert _abs(d.car, "pos")["valor"] == "45"
    p_ = _abs(d.car, "ped")
    assert p_["valor"] == "58"
    assert p_["barras"][0][1] == pytest.approx(58 / DU_A * DU_MES)
    # o mesmo número no Farol de Pedidos e no Executivo
    assert "58 notas" in _kpi(d.ped, "Faturado")["detalhe"]
    assert _kpi(d.exe, "Pedidos faturados", "Itens por pedido")["valor"] \
        == "58"
    assert _abs(d.car, "ticket")["valor"] == pcx.reais(real / 45)


def test_RN_GER_007_cartoes_pecas_e_cadastros_ate_ontem(d):
    """Peças (grupo B) = líquido das linhas de peças até 18/11: R$ 10.674;
    projeção ÷ 12 × 19. Cadastros com compra (B) = cadastrados no mês até
    18/11 que positivaram até 18/11: 5; projeção 5 ÷ 12 × 19 = 7,9."""
    ctx = d.ctx
    pecas = sum(_liq(it) for it in _notas(d.itens, _ini(HOJE), ONTEM)
                if rn._eh_pecas(ctx, it["cod"]))
    assert round(pecas) == 10674
    pos18 = _positivados(d.itens, _ini(HOJE), ONTEM)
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
    real = _real(d.itens, _ini(HOJE), HOJE)
    f = _abs(d.car, "fat", "du")
    assert f["valor"] == pcx.reais(real / DU_A)
    assert f["gap"] == f"gap {pcx.reais((1.5e6 - real) / RESTA_A)}/DU nos " \
        f"{RESTA_A} DU"
    p_ = _abs(d.car, "pos", "du")
    assert p_["gap"] == f"gap {pdr.br((163.25 - 45) / RESTA_A, 1)}/DU nos 6 DU"
    assert _abs(d.car, "ped", "du")["valor"] == pdr.br(58 / DU_A, 1)
    v = _abs(d.car, "vis", "du")
    assert v["valor"] == pdr.br(989 / DU_B, 1)
    assert v["gap"] == f"gap {pdr.br((1620 - 989) / RESTA_B, 1)}/DU nos 7 DU"
    assert _abs(d.car, "cad", "du")["valor"] == pdr.br(5 / DU_B, 2)
    # o nec./dia do faturamento é o mesmo no Executivo e no Metas
    nec = rn.moeda((1.5e6 - real) / RESTA_A)
    assert _kpi(d.exe, "Ating. projetado")["detalhe"] == f"nec. {nec}/dia"
    assert _linhas(_kpi(d.meta, "Faturamento"))["Nec./dia"] == nec


def test_RN_GER_007_cartoes_top30_comprou_ate_hoje(d):
    """TOP 30 = os 30 maiores líquidos de jul a out entre os clientes de AM,
    RR, PA e MA; compraram em nov até hoje: 5."""
    s = _por_cliente(d.itens, date(2026, 7, 1), date(2026, 10, 31))
    cands = [c for c, v in s.items() if v > 0.005 and str(
        (d.ctx.cliente(c) or {}).get("uf") or "").upper() in pcx.UFS_TOP30]
    top = sorted(cands, key=lambda c: -s[c])[:30]
    nov = _por_cliente(d.itens, _ini(HOJE), HOJE)
    n = sum(1 for c in top if nov.get(c, 0) > 0.005)
    assert n == 5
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
    assert _kpi(d.ped, "Em aberto")["valor"] == "10"
    assert "3 atrasado" in _kpi(d.ped, "Em aberto")["detalhe"]
    k = _kpi(d.exe, "Pedidos em aberto")
    assert k["valor"] == rn.moeda(v)
    assert _linhas(k)["Pedidos"] == "10" and _linhas(k)["Atrasados"] == "3"
    assert _abs(d.car, "ped")["extra"] == \
        f"+ 10 pedidos em aberto ({pcx.reais(v)})"
    pl = _placar(d.exe, "Pedidos em aberto")
    assert (pl["rotulo"], pl["impacto"]) == ("10 pedidos", pytest.approx(v))


@pytest.mark.xfail(strict=True, reason=(
    "DEFEITO T-0060 lote 2 (D12a): o subtítulo dos cartões diz 'novembro "
    "até 18/11' (grupo B) para todos, mas faturamento, positivação, pedidos "
    "e TOP 30 contam até 19/11 (o RRM já diz 'até 19/11 (13 de 19 dias "
    "úteis)'); dono modulo-farois, arquivo painel_cartoes.py, função "
    "subtitulo (e calcular, que devolve só dados_ate)"))
def test_RN_GER_007_cartoes_subtitulo_com_a_data_do_grupo_A(d):
    assert pcx.subtitulo(d.car).startswith("novembro até 19/11")


@pytest.mark.xfail(strict=True, reason=(
    "DEFEITO T-0060 lote 2 (D12b): o rótulo/regra do faturamento diz 'até "
    "ontem', mas o real conta hoje (decisão 43); dono modulo-farois, "
    "arquivos painel_cartoes.py (calcular, card 'fat') e painel_rrm.py "
    "(calcular, ajuda do 'fat')"))
def test_RN_GER_007_regra_do_faturamento_nao_diz_ate_ontem(d):
    assert "até ontem" not in _abs(d.car, "fat")["regra"]
    assert "até ontem" not in _rrm(d.rrm, "res", "fat")["ajuda"]


@pytest.mark.xfail(strict=True, reason=(
    "DEFEITO T-0060 lote 2 (D13): '+ N pedidos em aberto (x por DU)' do "
    "cartão Pedidos faturados por DU divide pelos DU até ontem (ndp); "
    "pedidos são grupo A (ndp_a, com hoje); dono modulo-farois, arquivo "
    "painel_cartoes.py, função calcular (du_card 'ped')"))
def test_RN_GER_007_pedidos_em_aberto_por_du_usa_os_du_com_hoje(d):
    # com os DU da base (12 × 13) os dois dão 0,8; com ndp = 6 a conta
    # errada aparece (10 ÷ 6 = 1,7 × 10 ÷ 13 = 0,8)
    dd = dict(d.dir, ndp=6)
    r = pcx.calcular(d.ctx, 2026, 11, dd=dd)
    assert _abs(r, "ped", "du")["extra"].endswith(
        f"({pdr.br(10 / DU_A, 1)} por DU)")


# ===================================================================
# RRM (painel_rrm): estados e anéis
# ===================================================================
def test_RN_GER_006_rrm_faturamento_por_estado_soma_a_projecao(d):
    """Estado = filial da nota; cada barra = real do estado ÷ 13 × 19; a
    soma dos estados = a projeção do Diretor; RR sem nota = R$ 0."""
    s = defaultdict(float)
    for it in _notas(d.itens, _ini(HOJE), HOJE):
        s[rn.uf_da_filial(it["filial"]) or "?"] += _liq(it)
    b = {x[0]: x[1] for x in _rrm(d.rrm, "res", "fat")["estados"]["barras"]}
    for uf in ("AM", "PA", "MA"):
        assert b[uf] == pytest.approx(s[uf] / DU_A * DU_MES)
    assert b["RR"] == 0
    assert sum(b.values()) == pytest.approx(_card(d.dir, "fat")["projecao"])


def test_RN_GER_006_rrm_pedidos_por_estado_somam_a_projecao(d):
    b = {x[0]: x[1] for x in _rrm(d.rrm, "res", "ped")["estados"]["barras"]}
    assert sum(b.values()) == pytest.approx(58 / DU_A * DU_MES)
    assert _rrm(d.rrm, "res", "ped")["valor"] == "85"


def test_RN_GER_007_rrm_aneis_mtd_grupo_A_e_grupo_B(d):
    """MTD = real ÷ meta até a data: faturamento e positivação com 13 DU;
    peças e cadastros (B) com 12 DU."""
    real = _real(d.itens, _ini(HOJE), HOJE)
    a = dict((x[0], x[1:]) for x in _rrm(d.rrm, "res", "fat")["aneis"])
    assert a["MTD"][0] == pytest.approx(real / (1.5e6 * DU_A / DU_MES) * 100)
    p_ = dict((x[0], x[1:]) for x in _rrm(d.rrm, "res", "pos")["aneis"])
    assert p_["MTD"][1] == pdr.br(163.25 * DU_A / DU_MES) == "112"
    pc_ = dict((x[0], x[1:]) for x in _rrm(d.rrm, "res", "pecas")["aneis"])
    assert pc_["MTD"][1] == "379 mil"          # 600.000 × 12 ÷ 19
    cd = dict((x[0], x[1:]) for x in _rrm(d.rrm, "res", "cad")["aneis"])
    assert cd["MTD"][1] == "114"               # 180 × 12 ÷ 19
    assert d.rrm["sub"]["res"].startswith(
        "visão absoluta · novembro até 19/11 (13 de 19 dias úteis)")


# ===================================================================
# Painel Executivo (vc_painel) e visão executiva
# ===================================================================
def test_RN_GER_002_executivo_devolucoes_m3m_e_volume(d):
    """Devoluções = DEV de 01/11 a 19/11 (R$ 5.552), 4,9% do faturado
    líquido; M3M = média do líquido de ago, set e out; volume = unidades
    VND − DEV (2.497), projeção ÷ 13 × 19 = 3.649."""
    real = _real(d.itens, _ini(HOJE), HOJE)
    dev = sum(abs(it["valor"]) for it in _notas(d.itens, _ini(HOJE), HOJE)
              if it["tipo"] == "DEV")
    assert round(dev) == 5552
    k = _kpi(d.exe, "Devoluções", "Faturamento")
    assert k["valor"] == rn.moeda(dev)
    assert k["detalhe"] == f"{pdr.br(dev / real * 100, 1)}% do faturado"
    m3m = sum(_mes(d.itens, 2026, m)[0] for m in (8, 9, 10)) / 3
    assert _kpi(d.exe, "M3M", "Faturamento")["valor"] == rn.moeda(m3m)
    assert _placar(d.exe, "M3M · média 3 meses")["valor"] == \
        f"−{pdr.br(abs(real / DU_A * DU_MES / m3m - 1) * 100, 1)}%"
    vol = sum(it["qtd"] * (1 if it["tipo"] == "VND" else -1)
              for it in _notas(d.itens, _ini(HOJE), HOJE))
    assert round(vol) == 2497
    assert _kpi(d.exe, "Volume", "Volume")["valor"] == pdr.br(vol)
    assert _kpi(d.exe, "Projeção", "Volume")["valor"] == \
        pdr.br(vol / DU_A * DU_MES) == "3.649"


def test_RN_GER_003_executivo_positivacao_m3m_e_placar(d):
    """M3M de positivados = média de ago, set e out (líquido > 0)."""
    m3 = sum(len(_mes(d.itens, 2026, m)[1]) for m in (8, 9, 10)) / 3
    assert _kpi(d.exe, "M3M", "Positivação")["valor"] == pdr.br(m3)
    pl = _placar(d.exe, "Clientes")
    assert pl["valor"] == "45"
    assert pl["detalhe"].startswith(f"M3M {pdr.br(m3)}/mês")
    mr = _placar(d.exe, "Meta x Real")
    real = _real(d.itens, _ini(HOJE), HOJE)
    assert mr["impacto"] == pytest.approx(real / DU_A * DU_MES - 1.5e6)


@pytest.mark.xfail(strict=True, reason=(
    "DEFEITO T-0060 lote 2 (D7): 'Meta de positivação · falta 117' soma o "
    "que falta vendedor a vendedor (o cliente positivado por 2 vendedores "
    "conta 2 vezes: 46 × 45); o Farol de Metas e o Diretor dizem 163 − 45 "
    "= 118; dono modulo-farois, arquivo relatorios_nucleo.py, função "
    "painel_executivo (aba Positivação, tot_pos/kpis_pos)"))
def test_RN_GER_003_executivo_meta_de_positivacao_falta_igual_ao_metas(d):
    k = _kpi(d.exe, "Meta de positivação", "Positivação")
    assert k["detalhe"].endswith("falta 118")


@pytest.mark.xfail(strict=True, reason=(
    "DEFEITO T-0060 lote 2 (D1): Visitas no Executivo (aba Produtividade, "
    "do Farol de Visita, e placar da visão executiva, do acomp do Metas) "
    "mostram 1.074 (com o Espelho de hoje) e projeção 1.445; visitas são "
    "grupo B: 989 · até 18/11 e projeção 989 ÷ 12 × 19 = 1.566, como o "
    "Diretor; dono modulo-farois, arquivos relatorios_nucleo.py "
    "(farol_visitas, cartão Visitas) e visao_executiva.py (montar, "
    "cartão 5 Visitas)"))
def test_RN_GER_007_executivo_visitas_ate_ontem_igual_ao_diretor(d):
    k = _kpi(d.exe, "Visitas", "Produtividade")
    assert k["valor"] == "989"
    assert _linhas(k)["Projeção do mês"].startswith("1.566")
    assert _placar(d.exe, "Visitas")["valor"] == "989"


@pytest.mark.xfail(strict=True, reason=(
    "DEFEITO T-0060 lote 2 (D5): Aderência no Executivo (Produtividade, do "
    "Farol de Visita) vai até hoje: 55% (562 de 1.019, 'até 19/11'); grupo "
    "B: até ontem, 56% (565 de 1.007), como o Diretor; dono modulo-farois, "
    "arquivo relatorios_nucleo.py, função farol_visitas (cartão Aderência)"))
def test_RN_GER_007_executivo_aderencia_ate_ontem_igual_ao_diretor(d):
    k = _kpi(d.exe, "Aderência", "Produtividade")
    assert k["valor"] == "56%"
    assert k["rotulo"].endswith("até 18/11")


@pytest.mark.xfail(strict=True, reason=(
    "DEFEITO T-0060 lote 2 (D6): Conversão do Executivo = % CONV. do Farol "
    "de Visita (9,1%: por vendedor e com o dia de hoje) × '% Conversão nos "
    "visitados' do Diretor (7,8%: o cliente conta uma vez na BAP, até "
    "ontem); o mesmo indicador com 2 números; dono modulo-farois, arquivos "
    "relatorios_nucleo.py (painel_executivo, kpi 'Conversão'; farol_visitas, "
    "% CONV.) e painel_diretor.py (calcular, conv_visitados)"))
def test_RN_GER_007_executivo_conversao_igual_ao_diretor(d):
    cvv = _card(d.dir, "conv_visitados")["numero"]
    assert _kpi(d.exe, "Conversão", "Produtividade")["valor"] == \
        rn.p(cvv * 100)


@pytest.mark.xfail(strict=True, reason=(
    "DEFEITO T-0060 lote 2 (D8): o placar 'Devoluções' diz '4,7% do "
    "faturado' (÷ venda bruta R$ 118.254); a aba Faturamento diz 4,9% (÷ "
    "líquido R$ 112.701, RN-GER-002); dono modulo-farois, arquivo "
    "visao_executiva.py, função montar (cartão 12 Devoluções)"))
def test_RN_GER_002_placar_devolucoes_pct_do_faturado_liquido(d):
    assert _placar(d.exe, "Devoluções")["rotulo"] == \
        _kpi(d.exe, "Devoluções", "Faturamento")["detalhe"]


@pytest.mark.xfail(strict=True, reason=(
    "DEFEITO T-0060 lote 2 (D9): o placar 'Ticket e IPP' = venda bruta ÷ "
    "pedidos com VND = R$ 2.039 (M3M R$ 3.151); o ticket por pedido do "
    "Executivo (aba Itens por pedido) = líquido ÷ pedidos faturados = R$ "
    "1.943 (M3M R$ 2.821, RN-GER-002); dono modulo-farois, arquivo "
    "visao_executiva.py, função montar (cartão 10 Ticket e IPP)"))
def test_RN_GER_002_placar_ticket_por_pedido_pelo_liquido(d):
    real = _real(d.itens, _ini(HOJE), HOJE)
    assert _kpi(d.exe, "Ticket por pedido", "Itens por pedido")["valor"] == \
        rn.moeda(real / 58)
    assert _placar(d.exe, "Ticket e IPP")["valor"] == \
        f"R$ {pdr.br(real / 58)}"


@pytest.mark.xfail(strict=True, reason=(
    "DEFEITO T-0060 lote 2 (D10): na aba Preço, 'Faturamento NOV/26' mostra "
    "a venda bruta (R$ 118.254, sem tirar a devolução); faturado = líquido "
    "(R$ 112.701, RN-GER-002) ou o rótulo diz 'Venda'; dono modulo-farois, "
    "arquivo relatorios_nucleo.py, função farol_preco (kpi Faturamento)"))
def test_RN_GER_002_executivo_preco_faturamento_e_o_liquido(d):
    k = _kpi(d.exe, "Faturamento", "Preço")
    real = _real(d.itens, _ini(HOJE), HOJE)
    assert k["valor"] == rn.moeda(real)


# ===================================================================
# Farol de Metas × Diretor/RRM (peças, cadastros e visitas no grupo B)
# ===================================================================
def test_RN_GER_007_metas_faturamento_e_positivacao_batem_com_o_diretor(d):
    k = _linhas(_kpi(d.meta, "Positivação"))
    assert k["Projeção do mês"] == "66 (40%)"
    assert k["Nec./dia"] == pdr.br((163.25 - 45) / RESTA_A, 1) == "19,7"
    assert k["Meta até a data"] == pdr.br(163.25 * DU_A / DU_MES)


@pytest.mark.xfail(strict=True, reason=(
    "DEFEITO T-0060 lote 2 (D2): o cartão Visitas do Farol de Metas mostra "
    "1.074 'real até a data' (com hoje) e projeção 1.570 (1.074 ÷ 13 × 19, "
    "regra do grupo A); visitas são grupo B: 989 · até 18/11, projeção "
    "1.566 e nec./dia (1.620 − 989) ÷ 7 = 90,1; dono modulo-farois (com "
    "modulo-metas no real do acomp), arquivo relatorios_nucleo.py, função "
    "_cartoes_farol (hoje_b só chega na parcial de RV)"))
def test_RN_GER_007_metas_visitas_ate_ontem(d):
    k = _kpi(d.meta, "Visitas")
    assert k["valor"] == "989"
    assert _linhas(k)["Projeção do mês"].startswith("1.566")
    assert _linhas(k)["Nec./dia"] == "90,1"


@pytest.mark.xfail(strict=True, reason=(
    "DEFEITO T-0060 lote 2 (D3): o cartão Peças do Farol de Metas mostra R$ "
    "11.015 (até hoje) e projeção R$ 16.099 (÷ 13 × 19); peças são grupo "
    "B: R$ 10.674 · até 18/11 (o RRM e os cartões), projeção R$ 16.900 e "
    "nec./dia (600.000 − 10.674) ÷ 7 = R$ 84.189; dono modulo-farois (com "
    "modulo-metas), arquivo relatorios_nucleo.py, função _cartoes_farol e "
    "GRUPO_B_FAROL (sem 'PEÇAS')"))
def test_RN_GER_007_metas_pecas_ate_ontem_igual_ao_rrm(d):
    k = _kpi(d.meta, "Peças")
    assert k["valor"] == "R$ 10.674"
    assert _linhas(k)["Projeção do mês"].startswith("R$ 16.900")
    assert _linhas(k)["Nec./dia"] == "R$ 84.189"


@pytest.mark.xfail(strict=True, reason=(
    "DEFEITO T-0060 lote 2 (D4): cadastros com compra = 5 nos cartões e no "
    "RRM (cadastrados no mês que positivaram até 18/11) × 4 no Farol de "
    "Metas e no placar 'Novos e reativados' (cad. com compra 4 de 180, até "
    "hoje); o RRM compara o 5 com a meta 180 do Metas; um número só, até "
    "ontem (grupo B); dono modulo-metas (meta_nucleo, cadastro_com_compra "
    "por linha da carteira) com modulo-farois (painel_cartoes._da_tabela e "
    "painel_rrm._da_tabela_uf)"))
def test_RN_GER_007_cadastros_com_compra_um_numero_so(d):
    assert _kpi(d.meta, "Cad. com compra")["valor"] == \
        _abs(d.car, "cad")["valor"]


# ===================================================================
# Datas: último DU e o hoje do contexto
# ===================================================================
@pytest.mark.xfail(strict=True, reason=(
    "DEFEITO T-0060 lote 2 (D14): no último DU (30/11, o mês ainda corre) o "
    "Executivo diz 'mês fechado' na Projeção (du_rest = 0) e no Volume "
    "(fator = 1); o Metas já mostra 'Falta hoje'; dono modulo-farois, "
    "arquivo relatorios_nucleo.py, funções painel_executivo (kpi Projeção) "
    "e a aba Volume (kpis_vol)"))
def test_RN_GER_007_executivo_no_ultimo_du_nao_diz_mes_fechado(monkeypatch):
    ult = date(2026, 11, 30)
    monkeypatch.setattr(rn, "hoje_manaus", lambda: ult)
    exe = rn.montar("vc_painel", RAIZ, hoje=ult, params=dict(PARAMS))
    assert _kpi(exe, "Projeção")["detalhe"] != "mês fechado"
    assert _kpi(exe, "Projeção", "Volume")["detalhe"] != "mês fechado"


@pytest.mark.xfail(strict=True, reason=(
    "DEFEITO T-0060 lote 2 (D15): o bloco meta@ (Farol de Metas, acomp) usa "
    "o dia da máquina (hoje_manaus), não o hoje do contexto: com o contexto "
    "em 19/11 e a máquina em 30/11, dias_restantes = 0 e o Metas, o "
    "Executivo e o Diretor mostram 'Desafio até a data R$ 1.500.000' e "
    "projeção = real; dono engenheiro-dados (bap_dados._bloco_meta e "
    "carregar) com modulo-farois (relatorios_nucleo.meta_do_periodo)"))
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


def test_RN_GER_005_diretor_faturamento_sem_a_000040(com_000040, d):
    dire = pdr.calcular(com_000040, 2026, 11, gravar_hist=False)
    com_000040.__dict__["_dir"] = dire
    assert _card(dire, "fat")["numero"] == pytest.approx(
        _card(d.dir, "fat")["numero"])
    assert _card(dire, "pos")["numero"] == 45


@pytest.mark.xfail(strict=True, reason=(
    "DEFEITO T-0060 lote 2 (D16a): contas-chave do Diretor somam jul–out "
    "sem tirar a conta 000040 (o cliente de teste com R$ 200 mil entra: "
    "meta 30 × 29); dono modulo-farois, arquivo painel_diretor.py, função "
    "calcular (soma4)"))
def test_RN_GER_005_diretor_contas_chave_sem_a_000040(com_000040):
    dire = com_000040.__dict__.get("_dir") or pdr.calcular(
        com_000040, 2026, 11, gravar_hist=False)
    assert _card(dire, "contas_chave")["meta"] == 29


@pytest.mark.xfail(strict=True, reason=(
    "DEFEITO T-0060 lote 2 (D16b): o Real do Painel Executivo soma a conta "
    "000040 (R$ 162.701 × R$ 112.701 do Diretor e do Farol de Pedidos); "
    "dono modulo-farois, arquivo relatorios_nucleo.py, função "
    "painel_executivo (no_periodo sem _conta_valida; também visao_executiva"
    ".montar)"))
def test_RN_GER_005_executivo_real_sem_a_000040(com_000040, d):
    exe = rn.painel_executivo(com_000040)
    assert _kpi(exe, "Real")["valor"] == _kpi(d.exe, "Real")["valor"]


@pytest.mark.xfail(strict=True, reason=(
    "DEFEITO T-0060 lote 2 (D16c): peças e itens dos cartões somam a conta "
    "000040 (pedidos não: usam pedidos_faturados_ate); dono modulo-farois, "
    "arquivo painel_cartoes.py, função _da_tabela"))
def test_RN_GER_005_cartoes_pecas_e_itens_sem_a_000040(com_000040, d):
    a = pcx._da_tabela(com_000040, 2026, 11, HOJE)
    b = pcx._da_tabela(d.ctx, 2026, 11, HOJE)
    assert a["ped"] == b["ped"]
    assert (a["pecas"], a["itens"]) == (pytest.approx(b["pecas"]),
                                        b["itens"])


def _ctx_ficticio(itens, uf="AM"):
    return SimpleNamespace(tabela={"itens": itens},
                           cliente=lambda c: {"cod": c, "uf": uf})


def _v(cli, d_, valor, vend="000101"):
    return {"dt_nf": d_, "tipo": "VND", "valor": valor, "cliente": cli,
            "filial": AM, "pedido": f"P{cli}", "nf": f"N{cli}",
            "vend": vend, "qtd": 1, "cod": "X1"}


@pytest.mark.xfail(strict=True, reason=(
    "DEFEITO T-0060 lote 2 (D16d): o TOP 30 soma a conta 000040 no "
    "faturamento de jul–out; dono modulo-farois, arquivo painel_cartoes.py, "
    "função _liquido_por_cliente (usada por _top30)"))
def test_RN_GER_005_top30_sem_a_000040():
    out = date(2026, 10, 5)
    itens = [_v(f"9990{i:02d}", out, 1000.0 + i) for i in range(30)]
    itens.append(_v("999999", out, 900000.0, vend="000040"))
    top = pcx._top30(_ctx_ficticio(itens), 2026, 11)
    assert "999999" not in top and len(top) == 30


@pytest.mark.xfail(strict=True, reason=(
    "DEFEITO T-0060 lote 2 (D16e): positivou() conta a venda da 000040 "
    "(o cliente só da conta de teste sai da lista de compráveis do Diretor "
    "e entra como positivado no Executivo); dono modulo-farois, arquivo "
    "relatorios_nucleo.py, função positivou"))
def test_RN_GER_005_positivou_sem_a_000040():
    ctx = _ctx_ficticio([_v("999901", date(2026, 11, 3), 500.0,
                            vend="000040")])
    assert rn.positivou(ctx, "999901", "2026-11") is False
