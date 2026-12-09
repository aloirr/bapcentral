"""T-0072 — Testes da RN-SAL-001 (fator financeiro determinístico em R$ TABELA e % DESC.).

Regras verificadas:
- RN-SAL-001: fator financeiro por item/pedido sem quebra na barreira de 15%
  (ACRES_FIN != 0 prevalece em qualquer faixa; ACRES_FIN == 0 -> 0% para
  SEM ACRESCIMO, venda exata de tabela ou p_tab <= 0; fin_da_cond uniforme
  para pedidos Maxima; 0% para digitados direto no Protheus sem Maxima).
- Regra 3: bap_dados.VERSAO permanece em 27.
- Regra 6: dados 100% ficticios (zero nome, CNPJ, telefone ou e-mail real).
"""
import pytest

import bap_dados as bd
import relatorios_nucleo as rn


class _CtxFicticio:
    """Contexto minimo 100% ficticio para testar RN-SAL-001 em funcao pura."""

    def __init__(self, conds=None, fins=None, itens=None):
        self._conds = conds or {
            "010": "A VISTA -1,71%",
            "020": "30 DIAS 3%",
            "046": "60 DIAS SEM ACRESCIMO",
            "047": "60 DIAS SEM ACRÉSCIMO",
        }
        self._fins = fins or {
            "010": -1.71,
            "020": 3.0,
            "046": 12.0,
            "047": 12.0,
        }
        self.condicoes = {k: {"fin": v} for k, v in self._fins.items()}
        self.tabela = {"condpag_fin": dict(self._fins)}
        self.itens = itens or []
        self.autorizacoes = {}
        self.produtos = {}
        self.clientes = {}

    def cond(self, codigo):
        return self._conds.get(codigo, "")

    def fin_cond(self, codigo):
        return self._fins.get(codigo, 0.0)


def _item(p_tab=100.0, p_venda=85.0, qtd=10.0, acres=0.0, cond="020",
          maxima="", valor=None, tipo="VND", filial="01", pedido="P00001",
          nf="", cod="PROD001"):
    val = round(p_venda * qtd, 2) if valor is None else valor
    return {
        "p_tab": p_tab,
        "p_venda": p_venda,
        "qtd": qtd,
        "valor": val,
        "acres": acres,
        "cond": cond,
        "maxima": maxima,
        "tipo": tipo,
        "filial": filial,
        "pedido": pedido,
        "nf": nf,
        "cod": cod,
    }


def test_RN_SAL_001_acres_fin_prevalece_acima_e_abaixo_de_15_porcento():
    """ACRES_FIN != 0 vale em qualquer faixa de desconto (<= 15% e > 15%)."""
    # Abaixo de 15%: p_tab=100, acres=+3%, base=103, venda=92.70 -> desc=10.0%
    it_baixo = _item(p_tab=100.0, p_venda=92.70, qtd=1, acres=3.0, cond="020")
    assert rn.fator_financeiro_item(it_baixo, "30 DIAS 3%", 3.0) == pytest.approx(3.0)
    tab, fin, base, dcom = rn.base_item_com_financeiro(it_baixo, "30 DIAS 3%", 3.0)
    assert tab == pytest.approx(100.0)
    assert fin == pytest.approx(3.0)
    assert base == pytest.approx(103.0)
    assert dcom / base * 100.0 == pytest.approx(10.0, abs=1e-6)

    # Acima de 15%: p_tab=100, acres=+3%, base=103, venda=80.34 -> desc=22.0%
    # Antes da RN-SAL-001, d1 <= d0 descartava o acrescimo e virava ~19.7%.
    it_alto = _item(p_tab=100.0, p_venda=80.34, qtd=1, acres=3.0, cond="020")
    assert rn.fator_financeiro_item(it_alto, "30 DIAS 3%", 3.0) == pytest.approx(3.0)
    _, _, base_a, dcom_a = rn.base_item_com_financeiro(it_alto, "30 DIAS 3%", 3.0)
    assert base_a == pytest.approx(103.0)
    assert dcom_a / base_a * 100.0 == pytest.approx(22.0, abs=1e-6)

    # Estouro real em 15.6% (nao pode cair para 13.2% e esconder estouro)
    it_estouro = _item(p_tab=100.0, p_venda=86.932, qtd=1, acres=3.0, cond="020",
                       valor=86.932)
    s = rn.saldo_do_pedido(_CtxFicticio(), [it_estouro])
    assert s["fin_pct"] == pytest.approx(3.0)
    assert s["pcom"] == pytest.approx(15.6, abs=0.05)
    assert s["pcom"] > rn.TETO_DESCONTO + rn.TOLERANCIA_TETO


def test_RN_SAL_001_condicao_a_vista_negativa_nao_infla_desconto():
    """Condicao a vista (a = -1.71%) mantem o fator negativo <= 15% e > 15%."""
    # Preco a vista puro: 100 * (1 - 0.0171) = 98.29 -> desconto comercial 0.0%
    it_zero = _item(p_tab=100.0, p_venda=98.29, qtd=1, acres=-1.71, cond="010")
    s0 = rn.saldo_do_pedido(_CtxFicticio(), [it_zero])
    assert s0["fin_pct"] == pytest.approx(-1.71)
    assert s0["pcom"] == pytest.approx(0.0, abs=1e-4)

    # Pedido Maxima a vista com ACRES_FIN=0 e desconto comercial de 12.0%
    p_12 = round(100.0 * (1 - 0.0171) * 0.88, 2)  # 86.50
    it_12 = _item(p_tab=100.0, p_venda=p_12, qtd=1, acres=0.0, cond="010",
                  maxima="MX-10001")
    s12 = rn.saldo_do_pedido(_CtxFicticio(), [it_12])
    assert s12["fin_pct"] == pytest.approx(-1.71)
    assert s12["pcom"] == pytest.approx(12.0, abs=0.05)


def test_RN_SAL_001_sem_acrescimo_e_preco_exato_tabela_zeram_financeiro():
    """SEM ACRESCIMO (com/sem acento) e venda no preco exato de tabela -> 0.0%."""
    it_sem = _item(p_tab=100.0, p_venda=90.0, qtd=1, acres=0.0, cond="046",
                   maxima="MX-10002")
    assert rn.fator_financeiro_item(it_sem, "60 DIAS SEM ACRESCIMO", 12.0) == 0.0
    assert rn.fator_financeiro_item(it_sem, "60 DIAS SEM ACRÉSCIMO", 12.0) == 0.0

    # Vendido no preco de tabela exato com ACRES_FIN == 0 -> nao inventa desconto
    it_exato = _item(p_tab=50.0, p_venda=50.0, qtd=2, acres=0.0, cond="020",
                     maxima="MX-10003")
    s = rn.saldo_do_pedido(_CtxFicticio(), [it_exato])
    assert s["fin_pct"] == 0.0
    assert s["base"] == pytest.approx(100.0)
    assert s["pcom"] == pytest.approx(0.0)


def test_RN_SAL_001_maxima_uniforme_vs_protheus_direto():
    """ACRES_FIN == 0: Maxima usa fin_da_cond; Protheus direto usa 0.0%."""
    ctx = _CtxFicticio()
    it_max = _item(p_tab=100.0, p_venda=80.0, qtd=1, acres=0.0, cond="020",
                   maxima="MX-20001")
    it_prot = _item(p_tab=100.0, p_venda=80.0, qtd=1, acres=0.0, cond="020",
                    maxima="")

    s_max = rn.saldo_do_pedido(ctx, [it_max])
    s_prot = rn.saldo_do_pedido(ctx, [it_prot])

    assert s_max["fin_pct"] == pytest.approx(3.0)
    assert s_max["base"] == pytest.approx(103.0)
    assert s_prot["fin_pct"] == 0.0
    assert s_prot["base"] == pytest.approx(100.0)
    assert s_prot["pcom"] == pytest.approx(20.0)


def test_RN_SAL_001_p_tab_zero_ou_negativo_nao_inventa_financeiro():
    """Itens com p_tab <= 0 usam valor como base e 0.0% de financeiro e desconto."""
    it_sem_tab = _item(p_tab=0.0, p_venda=45.0, qtd=2, acres=3.0, cond="020",
                       maxima="MX-30001")
    assert rn.fator_financeiro_item(it_sem_tab, "30 DIAS 3%", 3.0) == 0.0
    tab, fin, base, dcom = rn.base_item_com_financeiro(it_sem_tab, "30 DIAS 3%", 3.0)
    assert tab == pytest.approx(90.0)
    assert fin == 0.0
    assert base == pytest.approx(90.0)
    assert dcom == 0.0


def test_RN_SAL_001_tolerancia_teto_e_arredondamento_2_casas():
    """Mantem calculo exato em reais com TOLERANCIA_TETO = 0.05."""
    assert rn.TOLERANCIA_TETO == pytest.approx(0.05)
    # p_tab = 13.79, desconto 15% => 11.7215 -> arredonda p_venda = 11.72 (15.01%)
    it = _item(p_tab=13.79, p_venda=11.72, qtd=10, acres=0.0, cond="020", maxima="")
    s = rn.saldo_do_pedido(_CtxFicticio(), [it])
    assert 15.0 < s["pcom"] <= rn.TETO_DESCONTO + rn.TOLERANCIA_TETO
    assert s["saldo"] >= 0 or abs(s["saldo"]) < 0.05


def test_RN_SAL_001_paridade_base_do_item_e_saldo_do_pedido_e_versao_27():
    """base_do_item soma exatamente igual a saldo_do_pedido e bap_dados.VERSAO == 27."""
    assert bd.VERSAO == 27
    ctx = _CtxFicticio()
    itens = [
        _item(p_tab=100.0, p_venda=85.0, qtd=2, acres=3.0, cond="020", cod="P1"),
        _item(p_tab=50.0, p_venda=45.0, qtd=4, acres=0.0, cond="010", maxima="MX-1", cod="P2"),
        _item(p_tab=0.0, p_venda=30.0, qtd=1, acres=0.0, cond="020", cod="P3"),
    ]
    s = rn.saldo_do_pedido(ctx, itens)
    soma_base = sum(rn.base_do_item(ctx, i)[0] for i in itens)
    soma_dcom = sum(rn.base_do_item(ctx, i)[1] for i in itens)
    assert soma_base == pytest.approx(s["base"], abs=1e-9)
    assert soma_dcom == pytest.approx(s["dcom"], abs=1e-9)
