"""T-0069 (RN-GER-021 e RN-GER-007): nucleo do filtro de tempo. Dados
ficticios."""
import json
import random
from datetime import date

import relatorios_nucleo as rn

FER = {"2026-11": {"du": 19, "feriados": ["2026-11-02", "2026-11-20"]},
       "2026-10": {"du": 22, "feriados": []},
       "2026-12": {"du": 23, "feriados": []}}


def _it(d, cli, v, tipo="VND", ped="P1", fil="0101002", vend="000010",
        cod="X"):
    return {"dt_nf": d, "cliente": cli, "valor": v, "tipo": tipo,
            "pedido": ped, "filial": fil, "vend": vend, "cod": cod}


class Ctx:
    class _T(dict):
        pass
    def __init__(self, itens):
        self.tabela = {"itens": itens, "categorias": {}}

    def produto(self, cod):
        return ""


def _serie(itens, de=date(2026, 10, 1), ate=date(2026, 11, 27)):
    return rn.serie_painel(Ctx(itens), de, ate, random.Random(1))


def test_primeira_nota_do_mes_none_sem_nota():
    itens = [_it(date(2026, 10, 5), "C1", 10)]
    assert rn.primeira_nota_do_mes(itens, 2026, 11) is None
    itens += [_it(date(2026, 11, 9), "C1", 5),
              _it(date(2026, 11, 3), "C2", 5, vend="000040"),
              _it(date(2026, 11, 4), "C2", -5, tipo="DEV"),
              _it(date(2026, 11, 6), "C2", 5)]
    assert rn.primeira_nota_do_mes(itens, 2026, 11) == date(2026, 11, 6)


def test_RN_GER_007_du_intervalo_feriado_e_fim_de_semana():
    # 02/11 (feriado) a 08/11: seg-feriado, ter-sex = 4 DU
    assert rn.du_intervalo(date(2026, 11, 2), date(2026, 11, 8), FER) == 4
    assert rn.du_do_mes(2026, 11, [date(2026, 11, 2), date(2026, 11, 20)]) \
        == 19


def test_RN_GER_007_du_intervalo_grupo_b_sem_hoje():
    ini, fim, ate_b = date(2026, 11, 23), date(2026, 11, 27), \
        date(2026, 11, 26)
    assert rn.du_intervalo(ini, fim, FER, "A", ate_b) == 5
    assert rn.du_intervalo(ini, fim, FER, "B", ate_b) == 4


def test_RN_GER_007_du_intervalo_virada_de_ano():
    cal = {"2026-12": {"feriados": ["2026-12-25"]}, "2027-01": {"feriados": []}}
    assert rn.du_intervalo(date(2026, 12, 28), date(2027, 1, 1), cal) == 5


def test_RN_GER_007_data_do_du_e_mes_curto():
    assert rn.data_do_du(2026, 11, 1, FER) == date(2026, 11, 3)
    assert rn.data_do_du(2026, 11, 3, FER) == date(2026, 11, 5)
    assert rn.data_do_du(2026, 11, 99, FER) == date(2026, 11, 30)


def test_calendario_du_bate_com_o_planner(tmp_path):
    cal = rn.calendario_planner(tmp_path, [(2026, 11)])
    assert cal["2026-11"]["planner"] is False
    assert cal["2026-11"]["du"] == 21


def test_RN_GER_003_positivacao_no_intervalo_liquido_positivo_uma_vez():
    itens = [_it(date(2026, 10, 5), "C1", 100, ped="A"),
             _it(date(2026, 11, 5), "C1", -100, tipo="DEV", ped="A"),
             _it(date(2026, 10, 6), "C2", 50, ped="B"),
             _it(date(2026, 11, 6), "C2", 70, ped="C")]
    s = _serie(itens)
    d = date
    assert rn.agregar_serie(s, "res.pos", d(2026, 10, 1), d(2026, 10, 31)) == 2
    # comprou em out e devolveu em nov: nao conta em out-nov
    assert rn.agregar_serie(s, "res.pos", d(2026, 10, 1), d(2026, 11, 30)) == 1
    assert rn.agregar_serie(s, "res.ticket", d(2026, 10, 1),
                            d(2026, 11, 30)) == 120.0


def test_RN_GER_002_pedido_devolvido_por_inteiro_sai_do_intervalo():
    itens = [_it(date(2026, 10, 5), "C1", 100, ped="A"),
             _it(date(2026, 11, 5), "C1", -100, tipo="DEV", ped="A"),
             _it(date(2026, 10, 6), "C2", 50, ped="B")]
    s = _serie(itens)
    assert rn.agregar_serie(s, "res.ped", date(2026, 10, 1),
                            date(2026, 11, 30)) == 1
    assert rn.agregar_serie(s, "res.ped", date(2026, 10, 1),
                            date(2026, 10, 31)) == 2


def test_RN_GER_005_serie_sem_interno_e_por_estado_filial_da_nota():
    itens = [_it(date(2026, 11, 5), "C1", 100),
             _it(date(2026, 11, 5), "C2", 40, fil="0101004"),
             _it(date(2026, 11, 5), "C3", 999, vend="000040")]
    s = _serie(itens)
    a, b = date(2026, 11, 1), date(2026, 11, 30)
    assert rn.agregar_serie(s, "res.fat", a, b) == 140
    assert rn.agregar_serie(s, "res.fat", a, b, uf="RR") == 40
    assert rn.agregar_serie(s, "res.pos", a, b, uf="AM") == 1


def test_serie_mes_inteiro_bate_com_o_cartao_do_mes():
    itens = [_it(date(2026, 10, 5), "C1", 100, ped="A"),
             _it(date(2026, 10, 9), "C1", -30, tipo="DEV", ped="A"),
             _it(date(2026, 10, 20), "C2", 50, ped="B")]
    s = _serie(itens)
    a, b = date(2026, 10, 1), date(2026, 10, 31)
    assert rn.agregar_serie(s, "res.fat", a, b) == 120
    assert rn.agregar_serie(s, "res.pos", a, b) == len(
        rn.clientes_positivados_ate(itens, b))
    assert rn.agregar_serie(s, "res.ped", a, b) == len(
        rn.pedidos_faturados_ate(itens, b))
    assert rn.agregar_serie(s, "du.fat", a, b, calendario=FER) == 120 / 22
    assert rn.agregar_serie(s, "res.inad", a, b) is None


def test_serie_sem_codigo_do_erp_e_pseudonimo_muda_a_cada_pacote():
    itens = [_it(date(2026, 11, 5), "CLI123", 100, ped="PED987")]
    s1 = _serie(itens)
    txt = json.dumps(s1)
    assert "CLI123" not in txt and "PED987" not in txt
    for ind in s1["indicadores"].values():
        for ln in ind.get("linhas") or []:
            assert all(isinstance(x, (int, float)) for x in ln)
    s2 = rn.serie_painel(Ctx(itens), date(2026, 10, 1), date(2026, 11, 27),
                         random.Random(2))
    assert s1["indicadores"]["res.pos"]["linhas"][0][2] != \
        s2["indicadores"]["res.pos"]["linhas"][0][2]
    assert 1 <= s1["indicadores"]["res.pos"]["linhas"][0][2] <= 10_000_000
