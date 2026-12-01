"""T-0069 (contrato §10.14.8 a §10.14.16, ADR 0006): filtro de tempo e realizado nos cartões do Painel Executivo.

Fixture 100% fictícia (`painel69_fixture`). Valor × regra: a web só soma a série que o PC mandou (`intervalo.agregar`) e
escolhe a visão pronta; as regras são a RN-GER-002/003/007 (núcleo). Os 7 tipos da soma têm o teste de paridade no PR dos testes."""
from copy import deepcopy
from datetime import date

import pytest
from conftest import guardado, por_farol, postar
from painel69_fixture import HOJE, pacote69, pacote69_completo, serie

from app import intervalo, pacotes


@pytest.fixture
def com_tempo(admin):
    r, _ = por_farol(admin, pacote69_completo())
    assert r.status_code == 200, r.text
    return admin


def _rel(p):
    return p["relatorios"]["vc_painel"]


# ------------------------------------------------------------------ pacotes.py: chaves novas (§10.14.14)
def test_T0069_pacote_antigo_sem_tempo_continua_valido(admin):
    from painel39_fixture import pacote39
    assert pacotes.validar(pacote39()) == []
    assert postar(admin, pacote39()).status_code == 200


def test_T0069_pacote_novo_valido_e_guardado_inteiro(admin, amb):
    assert pacotes.validar(pacote69()) == []
    assert postar(admin, pacote69()).status_code == 200
    rel = guardado(amb)["relatorios"]["vc_painel"]
    assert rel["tempo"]["du"]["passados_a"] == 20 and len(rel["historico_meses"]) == 3
    c = rel["abas"]["resultado"]["painel"]["blocos"][0]["dados"]["res"][0]
    assert c["tempo"]["realizado"]["texto"] == "R$ 1,34 mi" and c["chave"] == "fat"
    assert not any("incompleto" in a for a in rel.get("avisos", []))


def test_T0069_aceitos_incluem_serie_e_meses_so_com_o_formato_certo():
    for rid in ("vc_painel_serie", "vc_painel_mes_2026_09"):
        assert pacotes.aceito(rid)
    for rid in ("vc_painel_mes_26_9", "vc_painel_mes_2026_09x", "vc_painel_outro", "../vc_painel_serie"):
        assert not pacotes.aceito(rid)


def test_T0069_tempo_de_cartao_invalido_tira_so_o_tempo_daquele_corpo(admin, amb):
    p = pacote69()
    cs = _rel(p)["abas"]["resultado"]["painel"]["blocos"][0]["dados"]["res"]
    del cs[0]["tempo"]["realizado"]                                       # sem realizado = inválido
    assert postar(admin, p).status_code == 200
    rel = guardado(amb)["relatorios"]["vc_painel"]
    todos = [c for a in rel["abas"].values() for c in a["painel"]["blocos"][0]["dados"][{"resultado": "res", "produtividade": "prod", "por_dia_util": "du"}[
        next(k for k, v in rel["abas"].items() if v is a)]]]
    assert all("tempo" not in c for c in todos)                           # o corpo atual volta ao jeito da T-0039
    assert all("tempo" in c for c in rel["mes_anterior"]["abas"]["resultado"]["painel"]["blocos"][0]["dados"]["res"])   # o mês anterior fica
    assert "tempo" in rel and pacotes.AVISO_TEMPO_RECUSADO in rel["avisos"]
    assert rel["mes_anterior"] and rel["supervisores"]                    # o resto do vc_painel fica


def test_T0069_projecao_em_mes_fechado_recusa_o_tempo_do_mes_anterior(admin, amb):
    p = pacote69()
    ma = _rel(p)["mes_anterior"]
    ma["abas"]["resultado"]["painel"]["blocos"][0]["dados"]["res"][0]["tempo"]["projecao"] = {"valor": 1.0, "texto": "R$ 1"}
    assert postar(admin, p).status_code == 200
    rel = guardado(amb)["relatorios"]["vc_painel"]
    assert "tempo" not in rel["mes_anterior"]["abas"]["resultado"]["painel"]["blocos"][0]["dados"]["res"][0]
    assert pacotes.AVISO_TEMPO_RECUSADO in rel["avisos"]


@pytest.mark.parametrize("mexe", [
    lambda t: t.pop("hoje"),
    lambda t: t["calendario"]["2026-11"].update(du=20),                   # a conta de DU não bate com o Planner
    lambda t: t["calendario"]["2026-11"].update(feriados=["2026-10-12"]),
    lambda t: t["intervalo"].update(meses_max=13),
])
def test_T0069_tempo_do_topo_invalido_sai_sozinho_com_aviso(admin, amb, mexe):
    p = pacote69()
    mexe(_rel(p)["tempo"])
    assert postar(admin, p).status_code == 200
    rel = guardado(amb)["relatorios"]["vc_painel"]
    assert "tempo" not in rel and "historico_meses" not in rel
    assert pacotes.AVISO_TEMPO_RECUSADO in rel["avisos"] and rel["mes_anterior"]


def test_T0069_versao_do_tempo_maior_ignora_tudo_sem_aviso(admin, amb):
    p = pacote69()
    _rel(p)["tempo"]["versao_tempo"] = 2
    assert postar(admin, p).status_code == 200
    rel = guardado(amb)["relatorios"]["vc_painel"]
    assert "tempo" not in rel and "historico_meses" not in rel and not rel.get("avisos")
    assert "tempo" not in rel["abas"]["resultado"]["painel"]["blocos"][0]["dados"]["res"][0]


@pytest.mark.parametrize("mexe", [
    lambda h: h.reverse(),
    lambda h: h[1].update(rid="vc_painel_mes_2026_08"),                   # rid diferente do ano/mês
    lambda h: h[0].update(rid="vc_painel_mes_2026_10"),                   # só o M−1 tem rid nulo
    lambda h: h.append(dict(h[1])),                                       # mês repetido
    lambda h: h[1].update(fechado=False),
])
def test_T0069_historico_invalido_sai_sozinho_com_aviso(admin, amb, mexe):
    p = pacote69()
    mexe(_rel(p)["historico_meses"])
    assert postar(admin, p).status_code == 200
    rel = guardado(amb)["relatorios"]["vc_painel"]
    assert "historico_meses" not in rel and "tempo" in rel
    assert any(a.startswith("Histórico de ") for a in rel["avisos"])


def test_T0069_serie_valida_e_recusada_so_ela(admin):
    assert pacotes.validar_serie(serie()) is None
    for mexe in (lambda s: s.update(versao_serie=2),
                 lambda s: s["indicadores"]["res.fat"]["linhas"].append([0, 0, "texto"]),     # texto em linhas
                 lambda s: s["indicadores"]["res.fat"]["linhas"].append([9999, 0, 1.0]),      # dia fora do período
                 lambda s: s["indicadores"]["res.fat"]["linhas"].append([0, 7, 1.0]),         # uf fora de `ufs`
                 lambda s: s["indicadores"]["res.pos"]["linhas"].append([0, 0, 0, 1.0]),      # id fora de 1 a 10.000.000
                 lambda s: s["indicadores"]["res.ticket"].update(den="res.nao_existe"),
                 lambda s: s["indicadores"]["res.fat"]["linhas"].append([0, 0, float("inf")]),
                 lambda s: s.update(ufs=["AM", "x"]),
                 lambda s: s.update(de="2024-01-01")):                                       # mais de 450 dias
        s = serie()
        mexe(s)
        assert pacotes.validar_serie(s), mexe
    s = pacote69_completo()
    s["relatorios"]["vc_painel_serie"]["indicadores"]["res.fat"]["linhas"].append([0, 0, "x"])
    r, _ = por_farol(admin, {**s, "relatorios": {"vc_painel": s["relatorios"]["vc_painel"]}})
    assert r.status_code == 200                                           # o vc_painel passa; a série recusada só a ela
    from painel69_fixture import pacote69_completo as _p
    import gzip, hashlib
    corpo = pacotes.json_compacto(s["relatorios"]["vc_painel_serie"])
    resp = admin.post("/api/pacote/20261130T064000/farol/vc_painel_serie", content=gzip.compress(corpo),
                      headers={"Authorization": "Bearer " + __import__("conftest").TOKEN, "Content-Type": "application/json",
                               "Content-Encoding": "gzip", "X-BAP-SHA256": hashlib.sha256(corpo).hexdigest()})
    assert resp.status_code == 422


def test_T0069_mes_do_historico_com_rid_diferente_do_corpo_e_recusado(admin):
    p = pacote69_completo()
    p["relatorios"]["vc_painel_mes_2026_09"]["mes"] = 8
    assert any("vc_painel_mes_2026_09" in e for e in pacotes.validar(p))


def test_T0069_farois_auxiliares_nao_entram_no_menu_nem_no_acesso(com_tempo):
    h = com_tempo.get("/").text
    assert "vc_painel_serie" not in h and "vc_painel_mes" not in h
    assert com_tempo.get("/farol/vc_painel_serie").status_code in (403, 404)
