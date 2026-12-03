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


def test_RN_GER_021_FT1_primeira_nota_do_mes_none_sem_nota():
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


def test_RN_GER_007_calendario_sem_planner_marca_planner_false(tmp_path):
    cal = rn.calendario_planner(tmp_path, [(2026, 11)])
    item = cal["2026-11"]
    assert item["planner"] is False
    # sem Planner entram os feriados nacionais (02/11 e 20/11): 21 - 2 = 19
    assert item["du"] == 19
    assert item["du"] == rn.du_do_mes(
        2026, 11, [date.fromisoformat(f) for f in item["feriados"]])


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


def test_RN_GER_006_serie_por_estado_filial_da_nota_sem_000040():
    itens = [_it(date(2026, 11, 5), "C1", 100),
             _it(date(2026, 11, 5), "C2", 40, fil="0101004"),
             _it(date(2026, 11, 5), "C3", 999, vend="000040")]
    s = _serie(itens)
    a, b = date(2026, 11, 1), date(2026, 11, 30)
    assert rn.agregar_serie(s, "res.fat", a, b) == 140
    assert rn.agregar_serie(s, "res.fat", a, b, uf="RR") == 40
    assert rn.agregar_serie(s, "res.pos", a, b, uf="AM") == 1


def test_RN_GER_021_serie_mes_inteiro_bate_com_o_cartao_do_mes():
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


def test_RN_GER_021_serie_sem_codigo_do_erp_e_pseudonimo_muda_a_cada_pacote():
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


def test_RN_GER_021_tempo_no_mes_fechado_sem_projecao():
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
    # desconto: sem_intervalo (a razao dos itens diverge do cartao)
    assert rn.agregar_serie(s, "res.desc", a, b) is None


def test_RN_GER_021_markup_da_serie_usa_custo_do_item_como_o_vc_markup(monkeypatch):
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


# ---- testes (T-0069): criterios da RN-GER-021 que faltavam ----------------
import bap_dados
import pytest


def test_RN_GER_007_versao_cache_fica_27():
    # regra 3 do CLAUDE.md: regra nova de cache = marca nova no bloco
    assert bap_dados.VERSAO == 27


def test_RN_GER_007_calendario_com_planner_usa_os_feriados_do_mes(tmp_path):
    pasta = tmp_path / "SISTEMA BAP" / "PLANNER_MESES"
    pasta.mkdir(parents=True)
    (pasta / "planner_config_2026-11.json").write_text(json.dumps(
        {"feriados": ["02/11/2026", "2026-11-20", "2026-12-25"]}), "utf-8")
    cal = rn.calendario_planner(tmp_path, [(2026, 11)])
    item = cal["2026-11"]
    assert "planner" not in item
    # so os feriados do proprio mes; 21 dias de seg a sex - 2 = 19
    assert item["feriados"] == ["2026-11-02", "2026-11-20"]
    assert item["du"] == 19


def test_RN_GER_007_calendario_sem_planner_usa_feriados_nacionais(tmp_path):
    item = rn.calendario_planner(tmp_path, [(2026, 11)])["2026-11"]
    assert "2026-11-02" in item["feriados"]
    assert "2026-11-20" in item["feriados"]
    assert item["du"] == 19


# FT1 ---------------------------------------------------------------------
def test_RN_GER_021_FT1_dia_1o_sem_nota_abre_no_mes_anterior():
    # hoje = 01/12/2026: so notas de novembro -> None (a web abre em nov)
    itens = [_it(date(2026, 11, 30), "C1", 100)]
    assert rn.primeira_nota_do_mes(itens, 2026, 12) is None
    # devolucao e venda da conta 000040 no dia 1o nao abrem o mes
    itens += [_it(date(2026, 12, 1), "C1", -50, tipo="DEV"),
              _it(date(2026, 12, 1), "C2", 70, vend="000040")]
    assert rn.primeira_nota_do_mes(itens, 2026, 12) is None
    # a 1a venda valida do mes: abre em Mes atual
    itens.append(_it(date(2026, 12, 1), "C3", 10))
    assert rn.primeira_nota_do_mes(itens, 2026, 12) == date(2026, 12, 1)


def test_RN_GER_021_FT1_virada_de_ano_sem_nota_em_janeiro():
    itens = [_it(date(2026, 12, 30), "C1", 100),
             _it(date(2026, 1, 5), "C1", 100)]     # janeiro do ano anterior
    assert rn.primeira_nota_do_mes(itens, 2027, 1) is None


# FT2 ---------------------------------------------------------------------
def test_RN_GER_021_FT2_positivacao_do_intervalo_conta_o_cliente_uma_vez():
    itens = [_it(date(2026, 10, 5), "C1", 100, ped="A"),
             _it(date(2026, 10, 20), "C1", 30, ped="B"),
             _it(date(2026, 11, 3), "C1", 20, ped="C", fil="0101004"),
             # liquido 0 no intervalo: nao positiva
             _it(date(2026, 10, 7), "C2", 40, ped="D"),
             _it(date(2026, 11, 9), "C2", -40, tipo="DEV", ped="D"),
             _it(date(2026, 11, 10), "C3", 60, ped="E")]
    s = _serie(itens)
    a, b = date(2026, 10, 1), date(2026, 11, 27)
    assert rn.agregar_serie(s, "res.pos", a, b) == 2          # C1 e C3
    # por estado: C1 positiva no AM e no RR (filial da nota), uma vez em cada
    assert rn.agregar_serie(s, "res.pos", a, b, uf="AM") == 2
    assert rn.agregar_serie(s, "res.pos", a, b, uf="RR") == 1
    # ticket = faturamento liquido / positivacao do mesmo intervalo
    assert rn.agregar_serie(s, "res.fat", a, b) == 210
    assert rn.agregar_serie(s, "res.ticket", a, b) == 105.0


# FT3 ---------------------------------------------------------------------
def test_RN_GER_021_FT3_serie_nunca_passa_de_hoje_nem_antes_do_de():
    de, hoje = date(2025, 11, 1), date(2026, 11, 27)
    itens = [_it(date(2025, 10, 31), "C1", 7),       # antes do 13o mes
             _it(date(2025, 11, 1), "C1", 100),
             _it(date(2026, 11, 27), "C2", 50),
             _it(date(2026, 11, 28), "C3", 999)]     # depois de hoje
    s = rn.serie_painel(Ctx(itens), de, hoje, random.Random(1))
    assert s["ate"] == "2026-11-27" and s["ate_b"] == "2026-11-26"
    n_dias = (hoje - de).days
    for ind in s["indicadores"].values():
        for ln in ind.get("linhas") or []:
            assert 0 <= ln[0] <= n_dias
    assert rn.agregar_serie(s, "res.fat", de, hoje) == 150
    assert rn.agregar_serie(s, "res.pos", de, hoje) == 2


def test_RN_GER_021_FT3_intervalo_de_12_meses_soma_os_12_meses():
    # 12 meses: de 28/11/2025 a 27/11/2026 (= ini + 12 meses - 1 dia)
    itens = [_it(date(2025, 11, 27), "C1", 1000),    # 1 dia antes: fora
             _it(date(2025, 11, 28), "C1", 10),
             _it(date(2026, 6, 15), "C2", 20),
             _it(date(2026, 11, 27), "C3", 30)]
    s = rn.serie_painel(Ctx(itens), date(2025, 11, 1), date(2026, 11, 27),
                        random.Random(1))
    ini, fim = date(2025, 11, 28), date(2026, 11, 27)
    assert rn.agregar_serie(s, "res.fat", ini, fim) == 60
    assert rn.agregar_serie(s, "res.pos", ini, fim) == 3


# FT5 ---------------------------------------------------------------------
def _itens_ft5():
    # outubro: 100 em 01/10, 10 em 23/10 (17o DU), 40 em 26/10 (18o DU),
    # 50 em 30/10; novembro: 80 em 03/11
    return [_it(date(2026, 10, 1), "C1", 100, ped="A"),
            _it(date(2026, 10, 23), "C2", 10, ped="B"),
            _it(date(2026, 10, 26), "C3", 40, ped="C"),
            _it(date(2026, 10, 30), "C4", 50, ped="D"),
            _it(date(2026, 11, 3), "C5", 80, ped="E")]


def test_RN_GER_021_FT5_comparativo_ate_o_mesmo_du_com_e_sem_hoje():
    hoje, ontem = date(2026, 11, 27), date(2026, 11, 26)
    ini = date(2026, 11, 1)
    du_a = rn.du_intervalo(ini, hoje, FER, "A", ontem)   # com hoje
    du_b = rn.du_intervalo(ini, hoje, FER, "B", ontem)   # sem hoje
    assert (du_a, du_b) == (18, 17)
    s = _serie(_itens_ft5())
    fat = pr.comparativo_ate_du(s, "res.fat", 80.0, [(2026, 10)], ["out"],
                                du_a, FER, str, pr.v_pct)[0]
    pec = pr.comparativo_ate_du(s, "res.pecas", 80.0, [(2026, 10)], ["out"],
                                du_b, FER, str, pr.v_pct)[0]
    # grupo A (hoje conta): ate o 18o DU de outubro = 26/10
    assert fat["ate_du"] == 18 and fat["ate_data"] == "2026-10-26"
    assert fat["valor"] == 150
    # grupo B (hoje fora): ate o 17o DU de outubro = 23/10
    assert pec["ate_du"] == 17 and pec["ate_data"] == "2026-10-23"
    assert pec["valor"] == 110


def test_RN_GER_021_FT5_mes_fechado_compara_mes_cheio():
    s = _serie(_itens_ft5())
    r = pr.comparativo_ate_du(s, "res.fat", 80.0, [(2026, 10)], ["out"],
                              None, FER, str, pr.v_pct)[0]
    assert r["ate_du"] is None and r["ate_data"] is None
    assert r["valor"] == 200


def test_RN_GER_007_data_do_du_pula_feriado_na_virada_do_ano():
    cal = {"2026-12": {"feriados": ["2026-12-25"]}}
    assert rn.data_do_du(2026, 12, 18, cal) == date(2026, 12, 24)
    assert rn.data_do_du(2026, 12, 19, cal) == date(2026, 12, 28)


def test_RN_GER_007_grupo_b_na_serie_fica_sem_hoje():
    itens = [_it(date(2026, 11, 26), "C1", 10),
             _it(date(2026, 11, 27), "C2", 5)]       # hoje
    s = _serie(itens)
    a, b = date(2026, 11, 1), date(2026, 11, 27)
    assert rn.agregar_serie(s, "res.fat", a, b) == 15        # A: com hoje
    assert rn.agregar_serie(s, "res.pecas", a, b) == 10      # B: sem hoje
    assert rn.agregar_serie(s, "du.pecas", a, b, calendario=FER) == 10 / 17


# 000040 e dado pessoal -------------------------------------------------------
def test_RN_GER_005_cliente_000040_real_fica_vendedor_000040_sai():
    # o filtro e pelo vendedor de teste; o cliente real 000040 continua
    itens = [_it(date(2026, 11, 5), "000040", 100, ped="A"),
             _it(date(2026, 11, 5), "C9", 900, ped="Z", vend="40")]
    s = _serie(itens)
    a, b = date(2026, 11, 1), date(2026, 11, 30)
    assert rn.agregar_serie(s, "res.fat", a, b) == 100
    assert rn.agregar_serie(s, "res.pos", a, b) == 1


def test_RN_GER_021_serie_sem_nome_nem_cnpj():
    cnpj, nome = "11111111000111", "CLIENTE FICTICIO LTDA"
    it = _it(date(2026, 11, 5), cnpj, 100, ped="PED1")
    it.update({"nome": nome, "cnpj": cnpj, "vendedor_nome": "VENDEDOR X"})
    s = _serie([it])
    txt = json.dumps(s, ensure_ascii=False)
    for proibido in (cnpj, nome, "VENDEDOR X", "PED1", "000010"):
        assert proibido not in txt
    for ind in s["indicadores"].values():
        assert "_ids" not in ind
        for ln in ind.get("linhas") or []:
            assert all(isinstance(x, (int, float)) for x in ln)


# ---- etapa 2: ligado ao montar("vc_painel") na base congelada --------------
# O montar regrava RELATORIOS/painel_diretor_hist.json (congelado): a fixture
# guarda os bytes e restaura no fim, passe ou falhe.
from datetime import timedelta
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent       # raiz do repo
_HIST = RAIZ / "RELATORIOS" / "painel_diretor_hist.json"


@pytest.fixture
def hist_intocado():
    antes = _HIST.read_bytes() if _HIST.exists() else None
    try:
        yield
    finally:
        if antes is None:
            if _HIST.exists():
                _HIST.unlink()
        elif not _HIST.exists() or _HIST.read_bytes() != antes:
            _HIST.write_bytes(antes)


def _cartoes(r):
    return {p["painel"]["blocos"][0]["visao"]:
            {c["chave"]: c for c in p["painel"]["blocos"][0]["dados"][
                p["painel"]["blocos"][0]["visao"]]}
            for p in r["paineis"][:3]}


@pytest.mark.parametrize("mes", (10, 9, 8))
@pytest.mark.parametrize("k", ("fat", "pos", "ped", "pecas", "ticket"))
def test_RN_GER_021_9_numero_do_diretor_bate_com_o_farol_no_mes_fechado(
        hist_intocado, mes, k):
    # (9) o realizado do cartao do mes fechado = a soma da serie no mes
    r = rn.montar("vc_painel", RAIZ, hoje=date(2026, 11, 27),
                  params={"ANO": "2026", "MÊS": str(mes)})
    s, c = r["_serie_painel"], _cartoes(r)["res"]
    ini = date(2026, mes, 1)
    fim = date(2026, mes + 1, 1) - timedelta(1)
    t = c[k]["tempo"]
    assert t["projecao"] is None         # mes fechado
    assert abs(t["realizado"]["valor"]
               - rn.agregar_serie(s, "res." + k, ini, fim)) < 0.01


def test_RN_GER_007_tempo_projecao_igual_ao_valor_nos_cartoes_de_volume(
        hist_intocado):
    r = rn.montar("vc_painel", RAIZ, hoje=date(2026, 11, 27))
    c = _cartoes(r)["res"]
    for k in ("fat", "ped", "pecas"):
        assert c[k]["tempo"]["projecao"]["texto"] == c[k]["valor"]
        assert c[k]["tempo"]["realizado"]["texto"] != c[k]["valor"]
    assert c["fat"]["tempo"]["titulo"] == "Faturamento líquido"
    t = r["tempo"]
    assert t["versao_tempo"] == 1 and len(t["calendario"]) == 14
    assert t["du"]["fechados_b"] <= t["du"]["passados_a"] <= t["du"]["mes"]
    assert "_serie_painel" in r


def test_RN_GER_021_comparativo_grupo_b_no_1o_du_sem_100_por_cento():
    # FT5: no 1o DU o grupo B tem 0 DU fechados: o comparativo sai "—",
    # sem −100% (nada de mes de comparacao ate o DU 0)
    s = _serie([_it(date(2026, 10, 5), "C1", 100)])
    r = pr.comparativo_ate_du(s, "res.pecas", 0.0, [(2026, 10)], ["out"], 0,
                              FER, str, pr.v_pct)[0]
    assert r["ate_du"] is None and r["ate_data"] is None
    assert r["texto"] == "—" and r["var"] == ""
    assert r["tom"] == "" and r["valor"] is None


def _titulos_dos_graficos(r):
    t = []

    def walk(o):
        if isinstance(o, dict):
            if "rotulos" in o and "titulo" in o:
                t.append(o["titulo"])
            for v in o.values():
                walk(v)
        elif isinstance(o, (list, tuple)):
            for v in o:
                walk(v)
    walk(r["paineis"])
    return t


def test_RN_GER_021_RN_GER_007_titulo_do_grafico_sem_projetado_no_mes_fechado(
        hist_intocado):
    # RN-GER-007: projecao so no mes corrente; RN-GER-021 (2): mes fechado
    # mostra so o realizado, e o titulo do grafico diz isso
    atual = _titulos_dos_graficos(
        rn.montar("vc_painel", RAIZ, hoje=date(2026, 11, 27)))
    assert "Volume (unidades, projetado) · 2026" in atual
    assert "Faturamento projetado · 2026" in atual
    fech = _titulos_dos_graficos(
        rn.montar("vc_painel", RAIZ, hoje=date(2026, 11, 27),
                  params={"ANO": "2026", "MÊS": "10"}))
    assert "Volume (unidades) · 2026" in fech
    assert "Faturamento · 2026" in fech
    assert not any("projetado" in x for x in fech)
