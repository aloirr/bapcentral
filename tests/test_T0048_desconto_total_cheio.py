"""T-0048: desconto comercial total do Painel do Diretor com 1 casa.

RN-GER-006 (número do Diretor bate com o farol de origem): o total do mês =
soma do DESC. COMERCIAL ÷ soma do VLR TABELA × 100 nas linhas do "Pedido a
pedido" do Farol de Saldo daquele MÊS (número cheio), sem reler o texto já
arredondado do cartão. Função pura: `painel_diretor.desconto_total_cheio`.

Dados só fictícios (valores inventados, sem cliente nem vendedor).
"""
import pytest

import painel_diretor as pd

COLS = ["MÊS", "PEDIDO", "DESC. COMERCIAL", "VLR TABELA"]
COLS_DICT = [{"nome": n} for n in COLS]


def _f_pct1(v):
    """O rótulo do cartão: 1 casa, vírgula decimal."""
    return f"{v:.1f}%".replace(".", ",")


def test_RN_GER_006_desconto_total_cheio_15_125_vira_15_1():
    linhas = [
        ["NOV/26", "900001", 100_000.0, 600_000.0],
        ["NOV/26", "900002", 21_000.0, 200_000.0],
        ["OUT/26", "900003", 50_000.0, 100_000.0],      # outro mês: fora
    ]
    v = pd.desconto_total_cheio(COLS, linhas, "NOV/26")
    assert v == pytest.approx(121_000 / 800_000 * 100)  # 15,125%
    assert v == pytest.approx(15.125)
    assert _f_pct1(v) == "15,1%"                         # não "15,0%"


def test_RN_GER_006_desconto_total_cheio_colunas_dict_e_texto_brl():
    linhas = [
        ["nov/26", "900001", "R$ 100.000,00", "R$ 600.000,00"],
        ["NOV/26", "900002", "21.000,00", 200_000],
    ]
    v = pd.desconto_total_cheio(COLS_DICT, linhas, "NOV/26")
    assert v == pytest.approx(15.125)


def test_RN_GER_006_desconto_total_cheio_sem_base_cai_no_valor_antigo():
    # sem as colunas: None (o Diretor mantém o valor do cartão do Saldo)
    assert pd.desconto_total_cheio(["MÊS", "PEDIDO"],
                                   [["NOV/26", "900001"]], "NOV/26") is None
    assert pd.desconto_total_cheio(None, None, "NOV/26") is None
    # tabela zerada: sem base para dividir
    linhas = [["NOV/26", "900001", 0.0, 0.0]]
    assert pd.desconto_total_cheio(COLS, linhas, "NOV/26") is None


def test_RN_GER_006_desconto_total_cheio_mes_sem_linhas():
    linhas = [["OUT/26", "900003", 50_000.0, 100_000.0]]
    assert pd.desconto_total_cheio(COLS, linhas, "NOV/26") is None
    assert pd.desconto_total_cheio(COLS, [], "NOV/26") is None
