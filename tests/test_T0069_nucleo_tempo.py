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


# ---- painel_rrm: tempo e comparativo (FT5) --------------------------------
import painel_rrm as pr


def _itens_comp():
    # out: 100 no DU 1 (01/10) e 50 em 30/10; nov: 80 em 03/11
    return [_it(date(2026, 10, 1), "C1", 100, ped="A"),
            _it(date(2026, 10, 30), "C2", 50, ped="B"),
            _it(date(2026, 11, 3), "C3", 80, ped="C")]


def test_RN_GER_021_comparativo_ate_o_mesmo_du_volume():
    s = _serie(_itens_comp())
    r = pr.comparativo_ate_du(s, "res.fat", 80.0, [(2026, 10)], ["out"], 1,
                              FER, lambda v: f"{v:.0f}", pr.v_pct)
    c = r[0]
    assert c["ate_du"] == 1 and c["ate_data"] == "2026-10-01"
    assert c["valor"] == 100.0           # so o dia 01/10, nao o mes cheio
    assert c["var"] == "−20%" and c["tom"] == "alerta"


def test_RN_GER_021_comparativo_razao_usa_mes_inteiro_e_zero_fica_cinza():
    s = _serie(_itens_comp())
    r = pr.comparativo_ate_du(s, "res.ticket", 75.0, [(2026, 10)], ["out"],
                              1, FER, lambda v: f"{v:.0f}", pr.v_pct)[0]
    assert r["ate_du"] is None and r["ate_data"] is None
    assert r["valor"] == 75.0 and r["tom"] == ""      # 0%: cinza


def test_RN_GER_007_comparativo_mes_curto_usa_mes_inteiro():
    s = _serie(_itens_comp())
    r = pr.comparativo_ate_du(s, "res.fat", 1.0, [(2026, 10)], ["out"], 40,
                              FER, str, pr.v_pct)[0]
    assert r["ate_data"] == "2026-10-31" and r["valor"] == 150.0


def test_RN_GER_007_tempo_realizado_e_projecao_grupo_a_conta_hoje():
    t = pr.tempo_do_cartao("fat", 1340000.0, 1410000.0, 1500000.0, 94.04,
                           "A", 20, "", [], pr.reais,
                           "Faturamento líquido · proj.")
    assert t["titulo"] == "Faturamento líquido"
    assert t["realizado"]["valor"] == 1340000.0
    assert t["projecao"]["valor"] == 1410000.0 and t["ating"] == 94.0


def test_RN_GER_007_tempo_grupo_b_sem_hoje_com_periodo():
    t = pr.tempo_do_cartao("pecas", 10.0, 12.0, None, None, "B", 19,
                           " · até 26/11", [], pr.br, "Peças")
    assert t["grupo"] == "B" and t["du"] == 19
    assert t["titulo"].endswith(" · até 26/11") and t["meta"] is None


def test_tempo_no_mes_fechado_sem_projecao():
    corpo = {"abas": [{"dados": {"res": [{"tempo": {
        "projecao": {"valor": 1}}}]}}], "avisos": []}
    r = rn.corpo_mes_historico(corpo, 2026, 9, "2026-11-02T06:45:00-04:00")
    assert r["fechado"] is True and r["rotulo"] == "SET/2026"
    assert r["titulo"] == "Painel Executivo · SET/2026"
    assert r["abas"][0]["dados"]["res"][0]["tempo"]["projecao"] is None
    assert corpo["abas"][0]["dados"]["res"][0]["tempo"]["projecao"] \
        == {"valor": 1}                   # nao mexe no original
    assert "mes_anterior" not in r


def test_RN_GER_005_conta_000040_fora_de_toda_a_serie():
    itens = [_it(date(2026, 11, 5), "C1", 100, ped="A"),
             _it(date(2026, 11, 5), "C9", 900, ped="Z", vend="000040")]
    s = _serie(itens)
    a, b = date(2026, 11, 1), date(2026, 11, 30)
    for k in ("res.fat", "res.pos", "res.ped", "res.pecas"):
        assert rn.agregar_serie(s, k, a, b) in (100, 1, 0)
    assert rn.agregar_serie(s, "res.fat", a, b) == 100
    assert rn.agregar_serie(s, "res.pos", a, b) == 1
    assert rn.agregar_serie(s, "res.ped", a, b) == 1
    assert rn.agregar_serie(s, "res.desc", a, b) == 0.0   # sem 900 na base


def test_markup_da_serie_usa_custo_do_item_como_o_vc_markup(monkeypatch):
    itens = [_it(date(2026, 11, 5), "C1", 150, ped="A"),
             _it(date(2026, 11, 6), "C2", 90, ped="B"),   # sem custo: fora
             _it(date(2026, 11, 7), "C9", 500, ped="Z", vend="000040")]
    for it in itens:
        it["qtd"] = 2
    ctx = Ctx(itens)
    ctx.comercial = {}
    custos = {"C1": (50.0, 0.0, "CD"), "C2": (0.0, 0.0, ""),
              "C9": (10.0, 0.0, "CD")}
    visto = []

    def fake(c, it):
        visto.append(it["cliente"])
        return custos[it["cliente"]]
    monkeypatch.setattr(rn, "_custo_do_item", fake)
    s = rn.serie_painel(ctx, date(2026, 11, 1), date(2026, 11, 30),
                        random.Random(1))
    assert "C9" not in visto                       # 000040 nem chega ao custo
    # custo = (50+0)*2 = 100; markup = (150-100)/100 = 50%
    assert rn.agregar_serie(s, "res.markup", date(2026, 11, 1),
                            date(2026, 11, 30)) == 50.0
