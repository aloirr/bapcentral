"""T-0069 (RN-GER-021, RN-GER-011 e RN-GER-007): o robo leva o filtro de
tempo do Painel Executivo (contrato §10.14.10 a §10.14.13).

Pedido pelo modulo-robo (branch modulo-robo/T-0069-pacote, 52ce7cc). Dados
ficticios: codigos inventados, supervisor "SUP FICTICIO", sem rede (requests
falso) e com a pasta de dados e o cache em tmp_path."""
import gzip
import json
import random
from datetime import date

import pytest

import bap_automation as ba
import painel_rrm as pr
import relatorios_nucleo as rn

HOJE = date(2026, 12, 1)                 # M-2 = out/2026 ... M-13 = nov/2025
FER = {"2026-11": {"du": 19, "feriados": ["2026-11-02", "2026-11-20"]},
       "2026-10": {"du": 22, "feriados": []}}


def _it(d, cli, v, tipo="VND", ped="P1", fil="0101002", vend="000010"):
    return {"dt_nf": d, "cliente": cli, "valor": v, "tipo": tipo,
            "pedido": ped, "filial": fil, "vend": vend, "cod": "X"}


class Ctx:
    def __init__(self, itens):
        self.tabela = {"itens": itens, "categorias": {}}

    def produto(self, cod):
        return ""


def _serie(itens, rng=1):
    return rn.serie_painel(Ctx(itens), date(2026, 10, 1),
                           date(2026, 11, 27), random.Random(rng))


def _raiz_com_planner(tmp_path, sem=()):
    """Pasta de dados com o Planner de M-2 a M-13, menos os meses `sem`."""
    raiz = tmp_path / "dados"
    pasta = raiz / "SISTEMA BAP" / "PLANNER_MESES"
    pasta.mkdir(parents=True)
    for a, m in ba.meses_historico_web(HOJE.year, HOJE.month):
        if (a, m) not in sem:
            (pasta / f"planner_config_{a}-{m:02d}.json").write_text(
                json.dumps({"feriados": []}), "utf-8")
    return raiz


def _bloco(a, m, sup="SUP FICTICIO"):
    return {"ano": a, "mes": m, "montado_em": "2026-11-30T06:45:00-04:00",
            "abas": [{"dados": {"res": [{"chave": "fat", "valor": "R$ 1",
                                         "tempo": {"projecao": {"valor": 1}}}
                                        ]}}],
            "supervisores": [sup], "por_supervisor": {sup: {"abas": []}},
            "avisos": []}


@pytest.fixture
def montar_falso(monkeypatch):
    chamadas = []

    def fake(raiz, a, m, hoje=None, prazo=None, supervisores=None):
        chamadas.append((a, m))
        return _bloco(a, m), True, None, None
    monkeypatch.setattr(ba, "_montar_bloco_mes_fechado_web", fake)
    return chamadas


# ---- a serie: sem codigo do ERP, nome ou texto (RN-GER-011) ----------------
def test_RN_GER_011_serie_sem_codigo_do_erp_nem_texto():
    itens = [_it(date(2026, 11, 5), "CLI123456", 100, ped="PED987654"),
             _it(date(2026, 10, 7), "CLI654321", 50, ped="PED111222")]
    rel = {"_serie_painel": _serie(itens), "tempo": {"calendario": {}}}
    limpos = {"vc_painel": {"titulo": "x"}}
    ba._anexar_auxiliares_painel_web(limpos, rel, {})  # noqa: SLF001
    serie = limpos[ba.RID_SERIE_WEB]
    txt = json.dumps(limpos, ensure_ascii=False)
    for cod in ("CLI123456", "CLI654321", "PED987654", "PED111222", "000010"):
        assert cod not in txt
    assert "_serie_painel" not in limpos["vc_painel"]
    for ind in serie["indicadores"].values():
        for ln in ind.get("linhas") or []:
            assert all(isinstance(x, (int, float))
                       and not isinstance(x, bool) for x in ln)


def test_RN_GER_011_pseudonimo_muda_a_cada_pacote():
    itens = [_it(date(2026, 11, 5), "C1", 100, ped="A"),
             _it(date(2026, 11, 6), "C2", 40, ped="B")]
    s1, s2 = _serie(itens, 1), _serie(itens, 2)
    ids1 = [ln[2] for ln in s1["indicadores"]["res.pos"]["linhas"]]
    ids2 = [ln[2] for ln in s2["indicadores"]["res.pos"]["linhas"]]
    assert ids1 != ids2
    a, b = date(2026, 11, 1), date(2026, 11, 30)
    for k in ("res.fat", "res.pos", "res.ped", "res.ticket"):
        assert rn.agregar_serie(s1, k, a, b) == rn.agregar_serie(s2, k, a, b)


# ---- historico M-2 a M-13 (RN-GER-021) --------------------------------------
def test_RN_GER_021_historico_um_mes_novo_por_rodada(tmp_path, montar_falso):
    raiz, cache = _raiz_com_planner(tmp_path), tmp_path / "cache"
    r1 = ba.montar_historico_painel(raiz, HOJE, None, 600, cache)
    assert [(x["ano"], x["mes"]) for x in r1] == [(2026, 10)]
    assert montar_falso == [(2026, 10)]
    r2 = ba.montar_historico_painel(raiz, HOJE, None, 600, cache)
    assert [(x["ano"], x["mes"]) for x in r2] == [(2026, 10), (2026, 9)]
    assert montar_falso == [(2026, 10), (2026, 9)]      # 1 por rodada
    assert r2[0]["rid"] == "vc_painel_mes_2026_10"
    assert r2[0]["corpo"]["fechado"] is True
    assert r2[0]["corpo"]["abas"][0]["dados"]["res"][0]["tempo"][
        "projecao"] is None                             # mes fechado


def test_RN_GER_021_historico_virada_do_mes_reaproveita_o_m1(tmp_path,
                                                            montar_falso):
    raiz, cache = _raiz_com_planner(tmp_path), tmp_path / "cache"
    # em novembro o M-1 era outubro; em 01/12 o M-1 vira novembro
    ba._gravar_cache_mes_anterior_web(                  # noqa: SLF001
        cache, raiz, date(2026, 11, 30), _bloco(2026, 10))
    ba._gravar_cache_mes_anterior_web(                  # noqa: SLF001
        cache, raiz, HOJE, _bloco(2026, 11))
    assert ba._ler_cache_hist_web(cache, raiz, 2026, 10)  # noqa: SLF001
    r = ba.montar_historico_painel(raiz, HOJE, None, 600, cache)
    assert (2026, 10) not in montar_falso
    assert [(x["ano"], x["mes"]) for x in r][:2] == [(2026, 10), (2026, 9)]


def test_RN_GER_021_historico_marca_nova_refaz(tmp_path, monkeypatch):
    raiz, cache = _raiz_com_planner(tmp_path), tmp_path / "cache"
    corpo = rn.corpo_mes_historico(_bloco(2026, 10), 2026, 10,
                                   "2026-11-30T06:45:00-04:00")
    assert ba._gravar_cache_hist_web(cache, raiz, corpo)  # noqa: SLF001
    assert ba._ler_cache_hist_web(cache, raiz, 2026, 10)  # noqa: SLF001
    monkeypatch.setattr(ba, "WEB_PAINEL_HIST_MARCA", "t0069-2")
    assert ba._ler_cache_hist_web(cache, raiz, 2026, 10) is None  # noqa: SLF001


def test_RN_GER_007_historico_mes_sem_planner_sai(tmp_path, montar_falso):
    raiz = _raiz_com_planner(tmp_path, sem={(2026, 8)})
    r = ba.montar_historico_painel(raiz, HOJE, None, 600, tmp_path / "c",
                                   max_novos=20)
    meses = [(x["ano"], x["mes"]) for x in r]
    assert (2026, 8) not in meses and (2026, 8) not in montar_falso
    assert len(meses) == 11
    cal = rn.calendario_planner(raiz, [(2026, 8), (2026, 9)])
    assert cal["2026-08"]["planner"] is False
    # o indice do lote tambem tira o mes, mesmo que ele venha na lista
    extra = r + [{"ano": 2026, "mes": 8, "du": 21, "rid": None,
                  "montado_em": "2026-11-30T06:45:00-04:00"}]
    idx = ba.historico_meses_do_lote(None, extra, cal)
    assert (2026, 8) not in [(h["ano"], h["mes"]) for h in idx]
    # e a serie perde as linhas do mes
    serie = rn.serie_painel(
        Ctx([_it(date(2026, 8, 5), "C1", 70), _it(date(2026, 9, 5), "C2", 30),
             _it(date(2026, 11, 5), "C3", 10)]),
        date(2026, 8, 1), date(2026, 11, 27), random.Random(1))
    cal_topo = {"2026-08": {"planner": False}, "2026-11": {"planner": False}}
    s2 = ba.serie_sem_meses_web(serie, cal_topo)
    fat = rn.agregar_serie(s2, "res.fat", date(2026, 8, 1),
                           date(2026, 11, 27))
    assert fat == 40                     # sem agosto; o mes do pacote fica


# ---- cortes e formato 1 (RN-GER-021) ----------------------------------------
def _serie_grande(com_soma_grande=False):
    s = {"titulo": "Painel Executivo · série diária", "versao_serie": 1,
         "ano": 2026, "mes": 11, "de": "2026-10-01", "ate": "2026-11-27",
         "ate_b": "2026-11-26", "ufs": ["AM", ""],
         "indicadores": {
             "res.fat": {"titulo": "Faturamento líquido", "tipo": "soma",
                         "grupo": "A", "formato": "moeda_compacta",
                         "linhas": [[0, 0, 10.0]]},
             "prod.visitados": {"titulo": "Clientes visitados",
                                "tipo": "distintos", "grupo": "B",
                                "formato": "inteiro",
                                "linhas": [[d % 50, 0, 1000 + d]
                                           for d in range(3000)]}}}
    if com_soma_grande:
        s["indicadores"]["res.fat"]["linhas"] = [[d % 50, 0, 12345.67]
                                                 for d in range(3000)]
    return s


def _pacote_hist(serie):
    grande = {"ano": 2026, "mes": 9, "abas": [{"x": "y" * 20000}]}
    so_sup = {"ano": 2026, "mes": 10, "abas": [{"x": "y"}],
              "supervisores": ["SUP FICTICIO"],
              "por_supervisor": {"SUP FICTICIO": {"x": "y" * 20000}}}
    hist = [{"ano": 2026, "mes": 10, "rid": "vc_painel_mes_2026_10"},
            {"ano": 2026, "mes": 9, "rid": "vc_painel_mes_2026_09"},
            {"ano": 2026, "mes": 11, "rid": None}]
    return {"versao_contrato": 1, "gerado_em": "2026-12-01T06:45:00-04:00",
            "ano": 2026, "mes": 12,
            "relatorios": {"vc_painel": {"titulo": "x", "avisos": [],
                                         "historico_meses": hist,
                                         "tempo": {"hoje": "2026-12-01",
                                                   "intervalo": {"de": "x"}}},
                           ba.RID_SERIE_WEB: serie,
                           "vc_painel_mes_2026_10": so_sup,
                           "vc_painel_mes_2026_09": grande}}


def test_RN_GER_021_corte_serie_e_mes_do_historico():
    # 1. visitados viram sem_intervalo e a serie fica
    p = _pacote_hist(_serie_grande())
    novo = ba._cortar_auxiliares_painel_web(p, teto_mb=0.01)  # noqa: SLF001
    vis = novo["relatorios"][ba.RID_SERIE_WEB]["indicadores"]["prod.visitados"]
    assert vis == {"titulo": "Clientes visitados", "grupo": "B",
                   "tipo": "sem_intervalo", "motivo": "tamanho"}
    assert p["relatorios"][ba.RID_SERIE_WEB]["indicadores"][
        "prod.visitados"]["tipo"] == "distintos"        # entrada intacta
    # o mes perde o por_supervisor e fica; o mes grande sai
    m10 = novo["relatorios"]["vc_painel_mes_2026_10"]
    assert "por_supervisor" not in m10 and "supervisores" not in m10
    assert m10["avisos"] == [ba._aviso_painel_web(      # noqa: SLF001
        ba.AVISO_SUPERVISOR_FORA, "pacote grande")]
    assert "vc_painel_mes_2026_09" not in novo["relatorios"]
    painel = novo["relatorios"]["vc_painel"]
    assert [h["mes"] for h in painel["historico_meses"]] == [10, 11]
    fora = [a for a in painel["avisos"] if a.startswith("Histórico de")]
    assert fora == ["Histórico de set/26 fora desta atualização "
                    "(pacote grande). Veja no PC."]
    # 2. a serie que continua grande sai, com o aviso
    p = _pacote_hist(_serie_grande(com_soma_grande=True))
    novo = ba._cortar_auxiliares_painel_web(p, teto_mb=0.01)  # noqa: SLF001
    assert ba.RID_SERIE_WEB not in novo["relatorios"]
    assert ba._aviso_painel_web(ba.AVISO_SERIE_FORA,  # noqa: SLF001
                                "pacote grande") in \
        novo["relatorios"]["vc_painel"]["avisos"]


def test_RN_GER_021_formato_1_sem_farois_auxiliares():
    p = _pacote_hist(_serie_grande())
    p["relatorios"]["vc_painel"]["cartoes"] = [{"chave": "fat", "tempo": {
        "realizado": {"valor": 1}}}]
    f1 = ba.pacote_formato1_web(p)
    rels = f1["relatorios"]
    assert set(rels) == {"vc_painel"}
    painel = rels["vc_painel"]
    assert "intervalo" not in painel["tempo"]
    assert painel["historico_meses"] == [{"ano": 2026, "mes": 11, "rid": None}]
    assert painel["cartoes"][0]["tempo"] == {"realizado": {"valor": 1}}
    assert ba.RID_SERIE_WEB in p["relatorios"]          # entrada intacta


# ---- envio: manter e 404 (RN-GER-021) ---------------------------------------
class _Resp:
    def __init__(self, cod):
        self.status_code = cod

    def json(self):
        return {"ok": True}


class _Requests:
    def __init__(self, recusa=None):
        self.recusa, self.posts = recusa or {}, []

    def post(self, url, data=None, headers=None, timeout=None):
        partes = url.split("/")
        rid = partes[-1] if "/farol/" in url else "fechar"
        corpo = json.loads(gzip.decompress(data) if rid != "fechar"
                           else data)
        self.posts.append((rid, corpo))
        return _Resp(self.recusa.get(rid, 200))

    def rids(self):
        return [r for r, _ in self.posts]


def _pacote_envio(gerado):
    p = _pacote_hist(_serie_grande())
    p["gerado_em"] = gerado
    p["relatorios"][ba.RID_SERIE_WEB]["indicadores"].pop("prod.visitados")
    p["relatorios"]["vc_painel_mes_2026_09"] = {"ano": 2026, "mes": 9,
                                                "abas": [{"x": "y"}]}
    p["relatorios"]["vc_painel_mes_2026_10"].pop("por_supervisor")
    return p


def test_RN_GER_021_manter_meses_sem_mudanca_exceto_1a_do_dia(tmp_path):
    rid = "vc_painel_mes_2026_10"
    g1, g2 = "2026-12-01T06:45:00-04:00", "2026-12-01T12:45:00-04:00"
    prontos = {rid: ("abc", b""), "vc_painel": ("zzz", b"")}
    est = {"dia": "2026-12-01", "farois": {rid: {"sha": "abc", "lote": g1}}}
    assert ba.rids_para_manter_web(prontos, {"dia": "2026-11-30",
                                             "farois": est["farois"]}, g2) == []
    assert ba.rids_para_manter_web(prontos, est, g2) == [rid]
    assert ba.rids_para_manter_web({rid: ("outro", b"")}, est, g2) == []
    velho = {"dia": "2026-12-01", "farois": {rid: {
        "sha": "abc", "lote": "2026-11-30T06:00:00-04:00"}}}
    assert ba.rids_para_manter_web(prontos, velho, "2026-12-01T08:01:00-04:00"
                                   ) == []                  # lote > 26 h
    # ponta a ponta: a 1a rodada do dia manda tudo; a 2a mantem os meses
    arq = tmp_path / "estado.json"
    req = _Requests()
    assert ba.enviar_pacote_por_farol(_pacote_envio(g1), "https://web.exemplo",
                                      "tk", lambda m: None, req, arq)
    assert rid in req.rids()
    req2 = _Requests()
    assert ba.enviar_pacote_por_farol(_pacote_envio(g2), "https://web.exemplo",
                                      "tk", lambda m: None, req2, arq)
    assert rid not in req2.rids()
    assert "vc_painel_mes_2026_09" not in req2.rids()
    fechar = [c for r, c in req2.posts if r == "fechar"][-1]
    assert set(fechar["manter"]) == {rid, "vc_painel_mes_2026_09"}


def test_RN_GER_021_404_tira_o_mes_do_indice(tmp_path):
    req = _Requests(recusa={"vc_painel_mes_2026_09": 404})
    assert ba.enviar_pacote_por_farol(
        _pacote_envio("2026-12-01T06:45:00-04:00"), "https://web.exemplo",
        "tk", lambda m: None, req, tmp_path / "e.json")
    rids = req.rids()
    assert rids.index("vc_painel_mes_2026_09") < rids.index("vc_painel")
    painel = [c for r, c in req.posts if r == "vc_painel"][-1]
    assert [h["mes"] for h in painel["historico_meses"]] == [10, 11]
    fechar = [c for r, c in req.posts if r == "fechar"][-1]
    assert "vc_painel_mes_2026_09" not in fechar["farois"]


# ---- recorte por estado (RN-GER-021 e RN-GER-007) ---------------------------
def _topo():
    return {"calendario": FER, "hoje": "2026-11-27",
            "dados_ate_a": "2026-11-27", "dados_ate_b": "2026-11-26",
            "du": {"mes": 19}}


@pytest.mark.xfail(strict=True, reason=(
    "defeito T-0069: o nucleo (4bf5274) tirou painel_rrm._COM_PROJECAO e o "
    "bap_automation.tempo_do_estado_web ainda o usa: AttributeError engolido, "
    "tempo do estado = None em todo recorte; modulo-robo/modulo-farois"))
def test_RN_GER_021_recorte_uf_tem_tempo_do_estado():
    itens = [_it(date(2026, 11, 5), "C1", 100),
             _it(date(2026, 11, 6), "C2", 40, fil="0101004"),
             _it(date(2026, 10, 6), "C1", 70)]
    s = _serie(itens)
    t = pr.tempo_do_cartao("fat", 140.0, 147.8, None, None, "A", 18, "", [],
                           pr.reais, "Faturamento líquido · proj.")
    cartao = {"chave": "fat", "tempo": t}
    am = ba.tempo_do_estado_web(cartao, "AM", "res", s, _topo(), 2026, 11)
    real = rn.agregar_serie(s, "res.fat", date(2026, 11, 1),
                            date(2026, 11, 27), "AM", FER)
    assert real == 100 and am["realizado"]["valor"] == 100
    # projecao do mes atual (fat em _COM_PROJECAO): real / (18/19 DU)
    assert am["projecao"]["valor"] == pytest.approx(100 / (18 / 19))
    assert am["meta"] is None and am["ating"] is None
    # mes fechado: sem projecao
    out = ba.tempo_do_estado_web(cartao, "AM", "res", s, _topo(), 2026, 10)
    assert out["realizado"]["valor"] == 70 and out["projecao"] is None
    # sem_intervalo ou estado fora de `ufs`: None
    inad = {"chave": "inad", "tempo": t}
    assert ba.tempo_do_estado_web(inad, "AM", "res", s, _topo(), 2026, 11) \
        is None
    assert ba.tempo_do_estado_web(cartao, "SP", "res", s, _topo(), 2026, 11) \
        is None


# ---- log so com contagem (RN-GER-011) ---------------------------------------
def test_RN_GER_011_log_historico_so_contagem(tmp_path, montar_falso):
    raiz = _raiz_com_planner(tmp_path)
    msgs = []

    class Lg:
        def info(self, fmt, *a):
            msgs.append(fmt % a)

        def warning(self, fmt, *a):
            msgs.append(fmt % a)
    r = ba.montar_historico_painel(raiz, HOJE, Lg(), 600, tmp_path / "c")
    assert msgs == ["Histórico do Painel: 1 de 12 meses."]
    txt = "\n".join(msgs)
    assert "SUP FICTICIO" not in txt and r[0]["rotulo"] not in txt
