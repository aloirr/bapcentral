"""T-0067 - RN-ROT-004: a zona, os vendedores dela e os segmentos de cada um.

Funcoes puras novas do planner_nucleo.py (PLANO da T-0067, secao 1):
segmentos_livres_na_zona, conflitos_do_atendimento, supervisores_pela_equipe,
aplicar_zona, bairros_da_zona e rotulo_cidade.

RN-ROT-004:
- numa zona, cada segmento tem um vendedor so; vendedor sem segmento atende
  todos os que ninguem mais pegou, e so um vendedor da zona pode ficar assim;
- o supervisor da zona vem da equipe (o responde_a dos vendedores dela); so a
  zona sem vendedor de nenhuma equipe recebe supervisor escolhido a mao, e
  cada zona tem um supervisor so;
- o formato nao muda: zona.atendimento = [{vendedor, segmentos}] e
  pessoa.zonas_supervisor.

Tudo em memoria, com equipe e bairros ficticios (nenhum dado pessoal real).
"""
import copy

import planner_nucleo as nu

SEG = nu.SEGMENTOS
AUTO, MOTO, BAT = SEG[0], SEG[1], SEG[2]

# codigos ficticios
GER = "900001"
SUP_A, SUP_B, SUP_C, SUP_INATIVO = "900011", "900012", "900013", "900014"
V1, V2, V3, V4, V5 = "900101", "900102", "900103", "900104", "900105"


def _pessoa(cod, nome, cargo, chefe="", ativo=True, zonas_sup=None):
    p = {"cod_protheus": cod, "cod_maxima": "", "nome": nome, "cargo": cargo,
         "uf_base": "AM", "cidade_base": "MANAUS", "responde_a": chefe,
         "interior": False, "conta_supervisor": True, "ativo": ativo,
         "provisorio": False}
    if zonas_sup is not None:
        p["zonas_supervisor"] = list(zonas_sup)
    return p


def _zona(zid, atendimento=()):
    z = {"id": zid, "codigo": zid, "nome": f"ZONA {zid}", "uf": "AM",
         "vendedor": "", "visitas_por_dia": 0, "frequencia": 0,
         "atendimento": [dict(a, segmentos=list(a["segmentos"]))
                         for a in atendimento]}
    nu._sincronizar_titular(z)
    return z


def _cfg():
    """Equipe ficticia:
    - SUP_A (Supervisor Alfa) chefia V1 e V2; SUP_B (Supervisor Beta) chefia V3;
    - V4 responde ao gerente (nao a supervisor); V5 nao tem chefe;
    - SUP_C (Supervisor Gama) tem a zona Z-OUTRA a mao; SUP_INATIVO e inativo.
    Zonas: Z-EQ (V1 com AUTOPECAS), Z-VAZIA (sem vendedor), Z-OUTRA (sem
    vendedor, de SUP_C a mao)."""
    pessoas = [
        _pessoa(GER, "Gerente Ficticio", "GERENTE"),
        _pessoa(SUP_A, "Supervisor Alfa", "SUPERVISOR", GER, zonas_sup=["Z-X"]),
        _pessoa(SUP_B, "Supervisor Beta", "SUPERVISOR", GER, zonas_sup=["Z-Y"]),
        _pessoa(SUP_C, "Supervisor Gama", "SUPERVISOR", GER,
                zonas_sup=["Z-OUTRA", "Z-W"]),
        _pessoa(SUP_INATIVO, "Supervisor Delta", "SUPERVISOR", GER,
                ativo=False, zonas_sup=["Z-K"]),
        _pessoa(V1, "Vendedor Um", "VENDEDOR", SUP_A),
        _pessoa(V2, "Vendedor Dois", "VENDEDOR", SUP_A),
        _pessoa(V3, "Vendedor Tres", "VENDEDOR", SUP_B),
        _pessoa(V4, "Vendedor Quatro", "VENDEDOR", GER),
        _pessoa(V5, "Vendedor Cinco", "VENDEDOR", ""),
    ]
    zonas = [
        _zona("Z-EQ", [{"vendedor": V1, "segmentos": [AUTO]}]),
        _zona("Z-VAZIA"),
        _zona("Z-OUTRA"),
        _zona("Z-X"), _zona("Z-Y"), _zona("Z-W"), _zona("Z-K"),
    ]
    return {"versao": nu.VERSAO, "mes": "2026-12", "feriados": [],
            "parametros": dict(nu.PARAMETROS_PADRAO), "pessoas": pessoas,
            "zonas": zonas, "areas": {}, "excecoes": {}}


def _zona_de(cfg, zid):
    return next(z for z in cfg["zonas"] if z["id"] == zid)


def _pessoa_de(cfg, cod):
    return next(p for p in cfg["pessoas"] if p["cod_protheus"] == cod)


def _quem_tem_a_zona(cfg, zid):
    return sorted(p["cod_protheus"] for p in cfg["pessoas"]
                  if zid in (p.get("zonas_supervisor") or []))


# --------------------------------------------------------------------------
# segmentos_livres_na_zona
# --------------------------------------------------------------------------
def test_RN_ROT_004_livres_zona_vazia_sao_todos_na_ordem():
    assert nu.segmentos_livres_na_zona(_zona("Z"), V1) == SEG


def test_RN_ROT_004_livres_tira_os_dos_outros_vendedores():
    z = _zona("Z", [{"vendedor": V1, "segmentos": [AUTO]},
                    {"vendedor": V2, "segmentos": [BAT, MOTO]}])
    livres = nu.segmentos_livres_na_zona(z, V3)
    assert livres == [s for s in SEG if s not in (AUTO, MOTO, BAT)]


def test_RN_ROT_004_livres_mantem_os_do_proprio_vendedor():
    z = _zona("Z", [{"vendedor": V1, "segmentos": [AUTO]},
                    {"vendedor": V2, "segmentos": [MOTO]}])
    assert nu.segmentos_livres_na_zona(z, V1) == [s for s in SEG if s != MOTO]


def test_RN_ROT_004_livres_vazio_quando_outro_tem_todos():
    z = _zona("Z", [{"vendedor": V1, "segmentos": []},
                    {"vendedor": V2, "segmentos": [MOTO]}])
    assert nu.segmentos_livres_na_zona(z, V2) == []
    assert nu.segmentos_livres_na_zona(z, V3) == []


def test_RN_ROT_004_livres_o_proprio_com_todos_nao_bloqueia():
    z = _zona("Z", [{"vendedor": V1, "segmentos": []},
                    {"vendedor": V2, "segmentos": [MOTO]}])
    assert nu.segmentos_livres_na_zona(z, V1) == [s for s in SEG if s != MOTO]


def test_RN_ROT_004_livres_nao_muda_a_zona():
    z = _zona("Z", [{"vendedor": V1, "segmentos": [AUTO]}])
    antes = copy.deepcopy(z)
    nu.segmentos_livres_na_zona(z, V2)
    assert z == antes


# --------------------------------------------------------------------------
# conflitos_do_atendimento
# --------------------------------------------------------------------------
def test_RN_ROT_004_atendimento_valido_sem_conflito():
    at = [{"vendedor": V1, "segmentos": [AUTO, MOTO]},
          {"vendedor": V2, "segmentos": [BAT]},
          {"vendedor": V3, "segmentos": []}]
    assert nu.conflitos_do_atendimento(at) == []


def test_RN_ROT_004_atendimento_vazio_sem_conflito():
    assert nu.conflitos_do_atendimento([]) == []


def test_RN_ROT_004_um_so_com_todos_sem_conflito():
    assert nu.conflitos_do_atendimento([{"vendedor": V1, "segmentos": []}]) == []


def test_RN_ROT_004_conflito_segmento_com_dois_vendedores():
    at = [{"vendedor": V1, "segmentos": [AUTO, MOTO]},
          {"vendedor": V2, "segmentos": [AUTO]}]
    msgs = nu.conflitos_do_atendimento(at)
    assert msgs
    assert any(AUTO in m for m in msgs)
    assert not any(MOTO in m for m in msgs)


def test_RN_ROT_004_conflito_dois_vendedores_com_todos():
    at = [{"vendedor": V1, "segmentos": []},
          {"vendedor": V2, "segmentos": []}]
    assert nu.conflitos_do_atendimento(at)


def test_RN_ROT_004_conflito_mesmo_vendedor_duas_vezes():
    at = [{"vendedor": V1, "segmentos": [AUTO]},
          {"vendedor": V1, "segmentos": [MOTO]}]
    assert nu.conflitos_do_atendimento(at)


def test_RN_ROT_004_conflito_vendedor_vazio():
    assert nu.conflitos_do_atendimento([{"vendedor": "", "segmentos": [AUTO]}])
    assert nu.conflitos_do_atendimento(
        [{"vendedor": V1, "segmentos": [AUTO]}, {"vendedor": "", "segmentos": []}])


def test_RN_ROT_004_conflitos_nao_mudam_o_atendimento():
    at = [{"vendedor": V1, "segmentos": [AUTO]},
          {"vendedor": V2, "segmentos": [AUTO]}]
    antes = copy.deepcopy(at)
    nu.conflitos_do_atendimento(at)
    assert at == antes


# --------------------------------------------------------------------------
# supervisores_pela_equipe
# --------------------------------------------------------------------------
def _cods(pessoas):
    return [p["cod_protheus"] for p in pessoas]


def test_RN_ROT_004_supervisor_pela_equipe_um_so_sem_repetir():
    cfg = _cfg()
    at = [{"vendedor": V1, "segmentos": [AUTO]},
          {"vendedor": V2, "segmentos": []}]
    sups = nu.supervisores_pela_equipe(cfg, at)
    assert _cods(sups) == [SUP_A]
    assert isinstance(sups[0], dict) and sups[0]["nome"] == "Supervisor Alfa"


def test_RN_ROT_004_supervisores_pela_equipe_dois_por_nome():
    cfg = _cfg()
    # V3 (Beta) antes de V1 (Alfa) na zona: a saida vem pelo NOME
    at = [{"vendedor": V3, "segmentos": [AUTO]},
          {"vendedor": V1, "segmentos": []}]
    assert _cods(nu.supervisores_pela_equipe(cfg, at)) == [SUP_A, SUP_B]


def test_RN_ROT_004_vendedor_sem_chefe_nao_da_supervisor():
    cfg = _cfg()
    assert nu.supervisores_pela_equipe(
        cfg, [{"vendedor": V5, "segmentos": []}]) == []


def test_RN_ROT_004_chefe_que_nao_e_supervisor_nao_conta():
    cfg = _cfg()
    at = [{"vendedor": V4, "segmentos": []},
          {"vendedor": V3, "segmentos": [AUTO]}]
    assert _cods(nu.supervisores_pela_equipe(cfg, at)) == [SUP_B]


def test_RN_ROT_004_supervisor_pela_equipe_zona_sem_vendedor():
    assert nu.supervisores_pela_equipe(_cfg(), []) == []


# --------------------------------------------------------------------------
# aplicar_zona
# --------------------------------------------------------------------------
def test_RN_ROT_004_aplicar_grava_atendimento_e_titular_com_todos():
    cfg = _cfg()
    at = [{"vendedor": V1, "segmentos": [AUTO]},
          {"vendedor": V2, "segmentos": []}]
    assert nu.aplicar_zona(cfg, "Z-EQ", at) == []
    z = _zona_de(cfg, "Z-EQ")
    assert [a["vendedor"] for a in z["atendimento"]] == [V1, V2]
    assert [set(a["segmentos"]) for a in z["atendimento"]] == [{AUTO}, set()]
    assert z["vendedor"] == V2          # titular = quem tem TODOS


def test_RN_ROT_004_aplicar_titular_e_o_primeiro_sem_todos():
    cfg = _cfg()
    at = [{"vendedor": V2, "segmentos": [MOTO]},
          {"vendedor": V1, "segmentos": [AUTO]}]
    assert nu.aplicar_zona(cfg, "Z-EQ", at) == []
    assert _zona_de(cfg, "Z-EQ")["vendedor"] == V2


def test_RN_ROT_004_aplicar_zona_sem_vendedor_limpa_titular():
    cfg = _cfg()
    assert nu.aplicar_zona(cfg, "Z-EQ", []) == []
    z = _zona_de(cfg, "Z-EQ")
    assert z["atendimento"] == [] and z["vendedor"] == ""


def test_RN_ROT_004_aplicar_nao_mexe_nas_outras_zonas():
    cfg = _cfg()
    outras = copy.deepcopy([z for z in cfg["zonas"] if z["id"] != "Z-VAZIA"])
    assert nu.aplicar_zona(cfg, "Z-VAZIA",
                           [{"vendedor": V3, "segmentos": [MOTO]}]) == []
    assert [z for z in cfg["zonas"] if z["id"] != "Z-VAZIA"] == outras


def test_RN_ROT_004_zona_sem_equipe_recebe_supervisor_a_mao_so_nele():
    cfg = _cfg()
    assert nu.aplicar_zona(cfg, "Z-VAZIA", [], supervisor=SUP_B) == []
    assert _quem_tem_a_zona(cfg, "Z-VAZIA") == [SUP_B]
    # as outras zonas dele continuam
    assert "Z-Y" in _pessoa_de(cfg, SUP_B)["zonas_supervisor"]


def test_RN_ROT_004_zona_com_vendedor_sem_chefe_aceita_supervisor_a_mao():
    cfg = _cfg()
    at = [{"vendedor": V5, "segmentos": []}]
    assert nu.aplicar_zona(cfg, "Z-VAZIA", at, supervisor=SUP_B) == []
    assert _quem_tem_a_zona(cfg, "Z-VAZIA") == [SUP_B]
    assert _zona_de(cfg, "Z-VAZIA")["vendedor"] == V5


def test_RN_ROT_004_zona_sem_equipe_mesmo_supervisor_regravado():
    cfg = _cfg()
    assert nu.aplicar_zona(cfg, "Z-OUTRA", [], supervisor=SUP_C) == []
    assert _quem_tem_a_zona(cfg, "Z-OUTRA") == [SUP_C]


def test_RN_ROT_004_zona_com_equipe_ignora_supervisor_a_mao():
    cfg = _cfg()
    # sobra de antes: a zona estava a mao no Alfa e no Gama
    _pessoa_de(cfg, SUP_A)["zonas_supervisor"].append("Z-EQ")
    _pessoa_de(cfg, SUP_C)["zonas_supervisor"].append("Z-EQ")
    at = [{"vendedor": V1, "segmentos": [AUTO]},
          {"vendedor": V2, "segmentos": []}]
    assert nu.aplicar_zona(cfg, "Z-EQ", at, supervisor=SUP_C) == []
    assert _quem_tem_a_zona(cfg, "Z-EQ") == []
    # o supervisor da zona e o da equipe
    assert nu.supervisor_da_zona(cfg, "Z-EQ").get("cod_protheus") == SUP_A
    # as outras zonas a mao continuam
    assert _pessoa_de(cfg, SUP_A)["zonas_supervisor"] == ["Z-X"]
    assert _pessoa_de(cfg, SUP_C)["zonas_supervisor"] == ["Z-OUTRA", "Z-W"]


def test_RN_ROT_004_conflito_de_atendimento_nao_grava_nada():
    cfg = _cfg()
    antes = copy.deepcopy(cfg)
    at = [{"vendedor": V1, "segmentos": [AUTO]},
          {"vendedor": V2, "segmentos": [AUTO]}]
    msgs = nu.aplicar_zona(cfg, "Z-VAZIA", at, supervisor=SUP_B)
    assert msgs and all(isinstance(m, str) and m for m in msgs)
    assert cfg == antes


def test_RN_ROT_004_dois_com_todos_nao_grava_nada():
    cfg = _cfg()
    antes = copy.deepcopy(cfg)
    at = [{"vendedor": V1, "segmentos": []},
          {"vendedor": V2, "segmentos": []}]
    assert nu.aplicar_zona(cfg, "Z-EQ", at)
    assert cfg == antes


def test_RN_ROT_004_vendedor_repetido_ou_vazio_nao_grava_nada():
    for at in ([{"vendedor": V1, "segmentos": [AUTO]},
                {"vendedor": V1, "segmentos": [MOTO]}],
               [{"vendedor": "", "segmentos": [AUTO]}]):
        cfg = _cfg()
        antes = copy.deepcopy(cfg)
        assert nu.aplicar_zona(cfg, "Z-EQ", at)
        assert cfg == antes


def test_RN_ROT_004_troca_a_mao_de_supervisor_em_zona_sem_equipe():
    cfg = _cfg()
    # Z-OUTRA (sem vendedor) esta a mao no Gama, ativo. Trocar para o Beta
    # NAO e conflito (decisao do gerente, T-0067): sai do Gama, fica so no Beta
    assert nu.aplicar_zona(cfg, "Z-OUTRA", [], supervisor=SUP_B) == []
    assert _quem_tem_a_zona(cfg, "Z-OUTRA") == [SUP_B]
    assert _pessoa_de(cfg, SUP_C)["zonas_supervisor"] == ["Z-W"]
    assert nu.supervisor_da_zona(cfg, "Z-OUTRA").get("cod_protheus") == SUP_B


def test_RN_ROT_004_zona_de_supervisor_inativo_nao_e_conflito():
    cfg = _cfg()
    # Z-K esta a mao no Delta, que esta inativo: o Beta pode pegar
    assert nu.aplicar_zona(cfg, "Z-K", [], supervisor=SUP_B) == []
    assert "Z-K" in _pessoa_de(cfg, SUP_B)["zonas_supervisor"]
    assert nu.supervisor_da_zona(cfg, "Z-K").get("cod_protheus") == SUP_B


def _formato(cfg):
    """As chaves (e o tipo dos campos da RN-ROT-004) de cada nivel do cfg."""
    return {
        "cfg": sorted(cfg),
        "zonas": [(z["id"], sorted(z)) for z in cfg["zonas"]],
        "atendimento": sorted({tuple(sorted(a)) for z in cfg["zonas"]
                               for a in z["atendimento"]}),
        "tipos_atendimento": sorted({(type(a["vendedor"]).__name__,
                                      type(a["segmentos"]).__name__)
                                     for z in cfg["zonas"]
                                     for a in z["atendimento"]}),
        "pessoas": [(p["cod_protheus"], sorted(p)) for p in cfg["pessoas"]],
        "zonas_supervisor": sorted({type(x).__name__ for p in cfg["pessoas"]
                                    for x in p.get("zonas_supervisor") or []}),
    }


def test_RN_ROT_004_formato_do_cfg_igual_antes_e_depois():
    cfg = _cfg()
    antes = _formato(cfg)
    assert nu.aplicar_zona(cfg, "Z-EQ",
                           [{"vendedor": V1, "segmentos": [AUTO]},
                            {"vendedor": V3, "segmentos": []}]) == []
    assert nu.aplicar_zona(cfg, "Z-VAZIA",
                           [{"vendedor": V2, "segmentos": [MOTO, BAT]}]) == []
    assert nu.aplicar_zona(cfg, "Z-OUTRA", [], supervisor=SUP_C) == []
    assert _formato(cfg) == antes
    assert {k for z in cfg["zonas"] for a in z["atendimento"] for k in a} \
        == {"vendedor", "segmentos"}


# --------------------------------------------------------------------------
# bairros_da_zona e rotulo_cidade
# --------------------------------------------------------------------------
def _area(uf, cidade, bairro, clientes=1):
    return {"uf": uf, "cidade": cidade, "bairro": bairro,
            "chave": nu.chave_de_area(uf, cidade, bairro), "clientes": clientes}


def test_RN_ROT_004_bairros_da_zona_por_cidade_e_bairro():
    cfg = _cfg()
    areas = [_area("AM", "MANAUS", "BAIRRO ZETA", 3),
             _area("AM", "ITACOATIARA", "BAIRRO BETA", 2),
             _area("AM", "MANAUS", "BAIRRO ALFA", 5),
             _area("AM", "MANAUS", "BAIRRO FORA", 7),
             _area("AM", "MANAUS", "BAIRRO SEM ZONA", 1)]
    cfg["areas"] = {areas[0]["chave"]: "Z-EQ", areas[1]["chave"]: "Z-EQ",
                    areas[2]["chave"]: "Z-EQ", areas[3]["chave"]: "Z-OUTRA"}
    saida = nu.bairros_da_zona(cfg, areas, "Z-EQ")
    assert [(a["cidade"], a["bairro"]) for a in saida] == [
        ("ITACOATIARA", "BAIRRO BETA"), ("MANAUS", "BAIRRO ALFA"),
        ("MANAUS", "BAIRRO ZETA")]
    assert [a["clientes"] for a in saida] == [2, 5, 3]
    assert nu.bairros_da_zona(cfg, areas, "Z-VAZIA") == []


def test_RN_ROT_004_rotulo_cidade_sem_e_com_uf():
    a = _area("AM", "MANAUS", "BAIRRO ALFA")
    assert nu.rotulo_cidade(a, False) == "Manaus"
    assert nu.rotulo_cidade(a, True) == "Manaus/AM"


# --------------------------------------------------------------------------
# vendedor inativo nao da supervisor pela equipe (cadeira vaga)
# --------------------------------------------------------------------------
def _cfg_com_inativo():
    """_cfg() com V2 (equipe do Alfa) inativo e a zona Z-INAT so com ele."""
    cfg = _cfg()
    _pessoa_de(cfg, V2)["ativo"] = False
    cfg["zonas"].append(_zona("Z-INAT", [{"vendedor": V2, "segmentos": []}]))
    return cfg


def test_RN_ROT_004_supervisores_pela_equipe_ignora_vendedor_inativo():
    cfg = _cfg_com_inativo()
    assert nu.supervisores_pela_equipe(
        cfg, [{"vendedor": V2, "segmentos": []}]) == []
    at = [{"vendedor": V2, "segmentos": []},
          {"vendedor": V3, "segmentos": [MOTO]}]
    assert _cods(nu.supervisores_pela_equipe(cfg, at)) == [SUP_B]


def test_RN_ROT_004_ativo_mesma_equipe_do_inativo_ainda_conta():
    cfg = _cfg_com_inativo()
    at = [{"vendedor": V1, "segmentos": [AUTO]},
          {"vendedor": V2, "segmentos": []}]
    assert _cods(nu.supervisores_pela_equipe(cfg, at)) == [SUP_A]


def test_RN_ROT_004_zona_so_com_inativo_fica_sem_supervisor_pela_equipe():
    cfg = _cfg_com_inativo()
    z = _zona_de(cfg, "Z-INAT")
    assert nu.supervisores_pela_equipe(cfg, nu.atendimento_da_zona(z)) == []
    # zonas_da_equipe segue o mesmo criterio
    assert "Z-INAT" not in nu.zonas_da_equipe(cfg, SUP_A)
    assert "Z-EQ" in nu.zonas_da_equipe(cfg, SUP_A)
    assert nu.supervisor_da_zona(cfg, "Z-INAT") == {}


def test_RN_ROT_004_zonas_da_equipe_igual_a_supervisores_pela_equipe():
    cfg = _cfg_com_inativo()
    cfg["zonas"].append(_zona("Z-MISTA", [{"vendedor": V2, "segmentos": [AUTO]},
                                          {"vendedor": V3, "segmentos": []}]))
    for sup in (SUP_A, SUP_B, SUP_C):
        esperado = {z["id"] for z in cfg["zonas"]
                    if sup in _cods(nu.supervisores_pela_equipe(
                        cfg, nu.atendimento_da_zona(z)))}
        assert nu.zonas_da_equipe(cfg, sup) == esperado
    assert nu.zonas_da_equipe(cfg, SUP_A) == {"Z-EQ"}
    assert nu.zonas_da_equipe(cfg, SUP_B) == {"Z-MISTA"}


def test_RN_ROT_004_aplicar_zona_so_com_inativo_vale_supervisor_a_mao():
    cfg = _cfg_com_inativo()
    at = [{"vendedor": V2, "segmentos": []}]
    assert nu.aplicar_zona(cfg, "Z-INAT", at, supervisor=SUP_B) == []
    assert _quem_tem_a_zona(cfg, "Z-INAT") == [SUP_B]
    assert nu.supervisor_da_zona(cfg, "Z-INAT").get("cod_protheus") == SUP_B
    assert _zona_de(cfg, "Z-INAT")["vendedor"] == V2


# --------------------------------------------------------------------------
# segmentos_sem_vendedor
# --------------------------------------------------------------------------
def test_RN_ROT_004_segmentos_sem_vendedor_igual_livres_sem_codigo():
    casos = [
        [],
        [{"vendedor": V1, "segmentos": [AUTO]}],
        [{"vendedor": V1, "segmentos": [AUTO]},
         {"vendedor": V2, "segmentos": [MOTO, BAT]}],
        [{"vendedor": V1, "segmentos": [AUTO]},
         {"vendedor": V2, "segmentos": []}],
        [{"vendedor": V1, "segmentos": list(SEG)}],
    ]
    for at in casos:
        z = _zona("Z-T", at)
        assert nu.segmentos_sem_vendedor(z) == \
            nu.segmentos_livres_na_zona(z, "")
    assert nu.segmentos_sem_vendedor(_zona("Z-T")) == list(SEG)
    assert nu.segmentos_sem_vendedor(_zona("Z-T", casos[1])) == \
        [s for s in SEG if s != AUTO]
    assert nu.segmentos_sem_vendedor(_zona("Z-T", casos[3])) == []
    assert nu.segmentos_sem_vendedor(_zona("Z-T", casos[4])) == []


# --------------------------------------------------------------------------
# chaves_da_zona
# --------------------------------------------------------------------------
def test_RN_ROT_004_chaves_da_zona_todas_do_cfg_em_ordem():
    cfg = _cfg()
    cfg["areas"] = {
        "AM|MANAUS|BAIRRO B": "Z-EQ",
        "AM|MANAUS|BAIRRO A": "Z-EQ",
        "AM|MANAUS|FORA DA BASE": "Z-EQ",   # chave que a base nao tem mais
        "AM|MANAUS|BAIRRO C": "Z-VAZIA",
        "AM|MANAUS|BAIRRO D": "",
    }
    antes = copy.deepcopy(cfg)
    assert nu.chaves_da_zona(cfg, "Z-EQ") == [
        "AM|MANAUS|BAIRRO A", "AM|MANAUS|BAIRRO B", "AM|MANAUS|FORA DA BASE"]
    assert nu.chaves_da_zona(cfg, "Z-VAZIA") == ["AM|MANAUS|BAIRRO C"]
    assert nu.chaves_da_zona(cfg, "Z-OUTRA") == []
    assert cfg == antes          # so le o cfg


def test_RN_ROT_004_chaves_da_zona_sem_areas():
    cfg = _cfg()
    cfg.pop("areas")
    assert nu.chaves_da_zona(cfg, "Z-EQ") == []


# --------------------------------------------------------------------------
# zonas_e_segmentos_por_pessoa(cfg) -> ({cod: zonas}, {cod: segmentos})
# --------------------------------------------------------------------------
def _cfg_por_pessoa():
    cfg = _cfg()
    _zona_de(cfg, "Z-X")["codigo"] = "Z-AM-09"   # codigo diferente do id
    # V1: AUTOPECAS em Z-EQ e BATERIA+MOTO em Z-VAZIA; V2 com TODOS em Z-VAZIA
    assert nu.aplicar_zona(cfg, "Z-VAZIA",
                           [{"vendedor": V1, "segmentos": [BAT, MOTO]},
                            {"vendedor": V2, "segmentos": []}]) == []
    # V3 (equipe do Beta) com TODOS em Z-Y
    assert nu.aplicar_zona(cfg, "Z-Y", [{"vendedor": V3, "segmentos": []}]) == []
    return cfg


def test_RN_ROT_004_por_pessoa_devolve_dois_dicts_de_todas_as_pessoas():
    cfg = _cfg_por_pessoa()
    saida = nu.zonas_e_segmentos_por_pessoa(cfg)
    assert isinstance(saida, tuple) and len(saida) == 2
    zonas, segs = saida
    cods = {p["cod_protheus"] for p in cfg["pessoas"]}
    assert set(zonas) == cods and set(segs) == cods


def test_RN_ROT_004_por_pessoa_vendedor_com_segmentos():
    zonas, segs = nu.zonas_e_segmentos_por_pessoa(_cfg_por_pessoa())
    assert zonas[V1] == "Z-EQ, Z-VAZIA"
    # na ordem de SEGMENTOS, sem repetir, juntando as zonas
    assert segs[V1] == ", ".join(s for s in SEG if s in {AUTO, MOTO, BAT})


def test_RN_ROT_004_por_pessoa_vendedor_com_todos():
    zonas, segs = nu.zonas_e_segmentos_por_pessoa(_cfg_por_pessoa())
    assert zonas[V3] == "Z-Y" and segs[V3] == "TODOS"
    assert zonas[V2] == "Z-VAZIA" and segs[V2] == "TODOS"


def test_RN_ROT_004_por_pessoa_vendedor_sem_zona_e_traco():
    zonas, segs = nu.zonas_e_segmentos_por_pessoa(_cfg_por_pessoa())
    assert zonas[V4] == "-" and segs[V4] == "-"


def test_RN_ROT_004_por_pessoa_supervisor_zonas_da_ficha_e_da_equipe():
    zonas, segs = nu.zonas_e_segmentos_por_pessoa(_cfg_por_pessoa())
    # Alfa: equipe (V1 em Z-EQ e Z-VAZIA, V2 em Z-VAZIA) + ficha (Z-X)
    assert zonas[SUP_A] == "Z-AM-09, Z-EQ, Z-VAZIA"
    # Beta: ficha (Z-Y) e equipe (V3 em Z-Y), sem repetir
    assert zonas[SUP_B] == "Z-Y"
    # Gama: so a ficha
    assert zonas[SUP_C] == "Z-OUTRA, Z-W"
    for sup in (SUP_A, SUP_B, SUP_C):
        assert segs[sup] == "-"
    assert zonas[GER] == "-" and segs[GER] == "-"


def test_RN_ROT_004_por_pessoa_equipe_inativa_nao_da_zona_ao_supervisor():
    zonas, _ = nu.zonas_e_segmentos_por_pessoa(_cfg_com_inativo())
    assert "Z-INAT" not in zonas[SUP_A].split(", ")
    assert zonas[SUP_A] == "Z-EQ, Z-X"
