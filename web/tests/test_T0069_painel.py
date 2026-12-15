"""T-0069 (contrato §10.14.8 a §10.14.16, ADR 0006): filtro de tempo e realizado nos cartões do Painel Executivo.

Fixture 100% fictícia (`painel69_fixture`). Valor × regra: a web só soma a série que o PC mandou (`intervalo.agregar`) e
escolhe a visão pronta; as regras são a RN-GER-002/003/007 (núcleo). Os 7 tipos da soma têm o teste de paridade no PR dos testes."""
from copy import deepcopy
from datetime import date

import pytest
from conftest import guardado, por_farol, postar
import re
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
    assert pacotes.AVISO_TEMPO_RECUSADO in rel["mes_anterior"]["avisos"]
    assert pacotes.AVISO_TEMPO_RECUSADO not in (rel.get("avisos") or [])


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


# ------------------------------------------------------------------ intervalo.py (paridade com o núcleo: PR dos testes)
D = date.fromisoformat


def test_RN_GER_007_T0069_du_intervalo_feriado_fim_de_semana_virada_de_ano_e_grupo_b():
    cal = {"2026-12": {"du": 22, "feriados": ["2026-12-25"]}, "2027-01": {"du": 21, "feriados": ["2027-01-01"]}}
    assert intervalo.du_intervalo(D("2026-12-24"), D("2027-01-04"), cal) == 6      # 24, 28, 29, 30, 31 e 04/01 (25 e 01/01 feriados)
    assert intervalo.du_intervalo(D("2026-12-26"), D("2026-12-27"), cal) == 0      # sábado e domingo
    assert intervalo.du_intervalo(D("2026-12-28"), D("2026-12-31"), cal, "B", D("2026-12-30")) == 3     # grupo B: hoje fora
    with pytest.raises(ValueError):
        intervalo.du_intervalo(D("2026-11-30"), D("2026-12-01"), cal)              # mês sem calendário: o intervalo é recusado


def test_RN_GER_007_T0069_periodo_anterior_sao_os_n_du_antes_e_sem_calendario_nao_tem():
    s = serie()
    cal = pacote69()["relatorios"]["vc_painel"]["tempo"]["calendario"]
    n = intervalo.du_intervalo(D("2026-10-15"), D("2026-11-27"), cal)
    assert n == 32
    ini_ant, fim_ant = intervalo.periodo_anterior(D("2026-10-15"), n, cal)
    assert fim_ant == D("2026-10-14") and intervalo.du_intervalo(ini_ant, fim_ant, cal) == 32
    assert intervalo.du_intervalo(ini_ant + (D("2026-10-15") - D("2026-10-14")), fim_ant, cal) == 31
    assert intervalo.periodo_anterior(D("2025-10-15"), 32, cal) is None            # volta antes do 1º mês do calendário
    assert s["de"] == "2025-10-01"


def test_RN_GER_003_T0069_positivacao_no_intervalo_cliente_que_devolveu_nao_conta():
    """FT2: o cliente 9999 comprou em 05/10 e devolveu em 14/11: no intervalo que cobre os dois, líquido 0, fora; só com a compra, dentro."""
    s = serie()
    so_out = intervalo.agregar(s, "res.pos", D("2026-10-05"), D("2026-10-05"))
    dois = intervalo.agregar(s, "res.pos", D("2026-10-05"), D("2026-11-30"))
    d_dev = (D("2026-10-05") - D("2025-10-01")).days + 40
    so_ate_antes = intervalo.agregar(s, "res.pos", D("2026-10-05"), D("2025-10-01") + __import__("datetime").timedelta(days=d_dev - 1))
    assert so_out >= 1 and so_ate_antes >= 1
    com = {ln[2] for ln in s["indicadores"]["res.pos"]["linhas"] if ln[2] == 9999}
    assert com == {9999}
    s2 = deepcopy(s)
    s2["indicadores"]["res.pos"]["linhas"] = [ln for ln in s2["indicadores"]["res.pos"]["linhas"] if ln[2] == 9999]
    assert intervalo.agregar(s2, "res.pos", D("2026-10-05"), D("2026-10-05")) == 1
    assert intervalo.agregar(s2, "res.pos", D("2026-10-05"), D("2026-11-30")) == 0      # comprou e devolveu: não conta
    assert dois >= 0


def test_RN_GER_002_T0069_tipos_da_soma_na_fixture():
    s = serie()
    ini, fim = D("2026-11-02"), D("2026-11-06")
    fat = intervalo.agregar(s, "res.fat", ini, fim)
    assert fat == sum(ln[2] for ln in s["indicadores"]["res.fat"]["linhas"] if 0 <= ln[0] - (D("2026-11-02") - D("2025-10-01")).days <= 4)
    assert intervalo.agregar(s, "res.fat", ini, fim, "AM") < fat                    # um estado é parte do todo
    assert intervalo.agregar(s, "res.ticket", ini, fim) == pytest.approx(fat / intervalo.agregar(s, "res.pos", ini, fim))
    assert intervalo.agregar(s, "res.inad", ini, fim) is None                       # sem_intervalo
    assert 17.0 < intervalo.agregar(s, "res.markup", ini, fim) < 19.0        # razão: Σnum ÷ Σden × escala 100
    # o grupo B não conta hoje: visitas até 26/11 mesmo com o fim em 27/11
    assert intervalo.agregar(s, "prod.vis", D("2026-11-27"), D("2026-11-27")) == 0
    assert intervalo.agregar(s, "prod.vis", D("2026-11-26"), D("2026-11-27")) == intervalo.agregar(s, "prod.vis", D("2026-11-26"), D("2026-11-26"))


@pytest.mark.parametrize("ini,fim,aviso", [
    (None, D("2026-11-01"), intervalo.AVISO_INTERVALO_DATA),
    (D("2026-11-10"), D("2026-11-01"), intervalo.AVISO_INTERVALO_INVERTIDO),
    (D("2026-11-01"), D("2026-11-28"), intervalo.AVISO_INTERVALO_FUTURO.format(dia="27/11")),
    (D("2025-10-15"), D("2026-10-15"), intervalo.AVISO_INTERVALO_LONGO.format(n=12)),
    (D("2025-09-01"), D("2025-09-30"), intervalo.AVISO_HISTORICO_INDISPONIVEL),
    (D("2025-10-15"), D("2026-10-14"), None),                                       # 12 meses exatos: vale
])
def test_T0069_conferencias_do_intervalo_na_ordem_do_contrato(ini, fim, aviso):
    t = pacote69()["relatorios"]["vc_painel"]["tempo"]
    assert intervalo.conferir_intervalo(ini, fim, t) == aviso


def test_T0069_formatos_e_variacao_zero_em_cinza():
    assert intervalo.formatar(1340000.0, "moeda_compacta") == "R$ 1,34 mi" and intervalo.formatar(None, "inteiro") == "—"
    assert intervalo.formatar(12.34, "decimal1") == "12,3" and intervalo.formatar(1.5, "horas") == "1h30" and intervalo.formatar(0.5, "minutos") == "30 min"
    assert intervalo.variacao(100.2, 100.0, "inteiro") == ("0%", "")                # arredonda para 0: sem verde nem vermelho
    assert intervalo.variacao(110.0, 100.0, "inteiro") == ("+10%", "ok")
    assert intervalo.variacao(90.0, 100.0, "inteiro") == ("−10%", "alerta")
    assert intervalo.variacao(15.0, 14.0, "pct1") == ("+1,0 p.p.", "ok")


# ------------------------------------------------------------------ a tela
def _corpo(h):
    return h.split("<main")[1]


def test_RN_GER_007_T0069_mes_atual_mostra_realizado_e_projecao_so_no_mes_atual(com_tempo):
    c = _corpo(com_tempo.get("/painel").text)
    assert "R$ 1,34 mi" in c and "Realizado" in c and "Projeção do mês" in c and "R$ 1,41 mi" in c
    assert c.count('class="anel ') == 6 or "anel-pct" in c and "MTD" not in c         # um anel só por cartão, sem o MTD
    assert "REGRA" not in c and "até o mesmo DU" in com_tempo.get("/painel").text      # a regra do comparativo: uma vez, no ⓘ
    assert re.findall(r'class="bc3-info"[^>]*title="[^"]*até o mesmo DU', com_tempo.get("/painel").text)
    fechado = _corpo(com_tempo.get("/painel?mes=ant").text)
    assert "Projeção do mês" not in fechado and "Realizado" not in fechado


def test_T0069_comparativo_com_zero_fica_cinza(com_tempo):
    c = _corpo(com_tempo.get("/painel").text)
    assert '<b class="t-neutro">0%</b>' in c


def test_T0069_pacote_antigo_mostra_o_valor_de_hoje_e_o_seletor_so_com_dois(admin):
    from painel39_fixture import pacote39
    assert postar(admin, pacote39()).status_code == 200
    h = admin.get("/painel").text
    assert "R$ 1,48 mi" in h and "Projeção do mês" not in h and 'value="mes"' not in h and 'value="intervalo"' not in h


def test_T0069_seletor_tem_as_quatro_opcoes_e_aplicar_no_rodape_do_bloco(com_tempo):
    h = com_tempo.get("/painel").text
    form = h.split('<form class="per-pop"')[1].split("</form>")[0]
    for v in ("atual", "ant", "mes", "intervalo"):
        assert f'name="periodo" value="{v}"' in form
    assert form.rstrip().endswith("</div>") and 'class="per-bar"' in form and "Aplicar" in form.split('class="per-bar"')[1]
    assert 'type="date" name="de"' in form and f'max="{HOJE.isoformat()}"' in form


def test_T0069_sem_serie_ou_sem_historico_as_opcoes_ficam_desligadas(admin):
    r, _ = por_farol(admin, pacote69())                                               # robô novo mandou o tempo, mas nem a série nem os meses
    assert r.status_code == 200
    form = admin.get("/painel").text.split('<form class="per-pop"')[1].split("</form>")[0]
    assert re.search(r'value="intervalo" disabled', form) and "Histórico ainda não disponível." in form


def test_T0069_mes_escolhido_mostra_so_realizado_e_o_carimbo_do_mes(com_tempo):
    h = com_tempo.get("/painel?periodo=mes&m=2026-09").text
    assert "<b>Set/26</b>" in h and "Fechado · 22 DU" in h and "Projeção do mês" not in _corpo(h)
    assert "02/11/2026 06:45" in h and not re.search(r'<p class="aviso[^>]*>[^<]*montado', _corpo(h))   # o carimbo do mês, no title


def test_T0069_mes_do_historico_fora_do_indice_volta_ao_mes_atual_com_aviso(com_tempo):
    h = com_tempo.get("/painel?periodo=mes&m=2025-01").text
    assert "Histórico ainda não disponível." in h and "<b>Nov/26</b>" in h


def test_T0069_intervalo_soma_a_serie_sem_anel_nem_percentual(com_tempo):
    h = com_tempo.get("/painel?periodo=intervalo&de=2026-10-15&ate=2026-11-27").text
    c = _corpo(h)
    assert "<b>15/10/26 a 27/11/26</b>" in h and "32 DU" in h
    cartoes = re.findall(r'<article class="rc[^"]*">.*?</article>', c, re.S)
    assert cartoes and any("FATURAMENTO" in cartao for cartao in cartoes)
    assert all('class="rc-aneis"' not in cartao and 'class="anel-pct"' not in cartao
               and 'class="rc-proj"' not in cartao for cartao in cartoes)
    assert "per. ant." in c
    s = serie()
    cal = pacote69()["relatorios"]["vc_painel"]["tempo"]["calendario"]
    esperado = intervalo.formatar(intervalo.agregar(s, "res.fat", D("2026-10-15"), D("2026-11-27"), None, cal), "moeda_compacta")
    assert esperado in c


def test_T0069_intervalo_recusado_volta_ao_mes_atual_com_o_aviso_certo(com_tempo):
    h = com_tempo.get("/painel?periodo=intervalo&de=2026-11-20&ate=2026-11-28").text
    assert "O intervalo vai no máximo até hoje (27/11)." in h and "<b>Nov/26</b>" in h
    assert "A data inicial é depois da final" in com_tempo.get("/painel?periodo=intervalo&de=2026-11-20&ate=2026-11-10").text
    assert "Data inválida" in com_tempo.get("/painel?periodo=intervalo&de=ontem&ate=2026-11-10").text


def test_T0069_intervalo_nas_abas_de_painel_so_o_aviso_com_link_para_o_mes(com_tempo):
    h = com_tempo.get("/painel?aba=faturamento&periodo=intervalo&de=2026-10-15&ate=2026-11-27").text
    assert "No intervalo de datas, só Resultado, Produtividade e Por DU." in h and "periodo=atual" in h


def test_T0069_dia_1_abre_no_mes_anterior_so_sem_periodo_escolhido(admin):
    """FT1 com o estado real do dia 1º: sem nota no mês, `primeira_nota_do_mes` vazio, cartões zerados."""
    from painel69_fixture import pacote69_dia1
    r, _ = por_farol(admin, pacote69_dia1())
    assert r.status_code == 200, r.text
    h = admin.get("/painel").text
    assert "<b>Nov/26</b>" in h and "Ainda sem faturamento em Dez/26." in h and "periodo=atual" in h
    assert "Fechado" in h and "rrm-vazio" not in h
    esc = admin.get("/painel?periodo=atual").text                                    # escolha à mão: só "R$ 0" e o aviso (simulação 02)
    assert "<b>Dez/26</b>" in esc and "rrm-vazio" in esc and "mes=ant" in esc
    assert esc.count("Ainda sem faturamento em Dez/26.") == 1 and 'class="anel ' not in _corpo(esc) and "R$ 0" in _corpo(esc)
    assert "R$ 1,34 mi" not in _corpo(esc)


@pytest.mark.parametrize("aba", ["faturamento", "volume"])
def test_RN_GER_021_T0069_cabecalhos_realizado_e_projecao_do_mes_so_no_mes_atual(com_tempo, aba):
    """FT6 (7a): mês atual = REALIZADO + PROJEÇÃO DO MÊS; outros períodos = só REALIZADO, nunca REAL."""
    real = lambda h: re.search(r"(?<![A-Za-z.] )\bREAL\b(?!IZADO)", re.sub(r"<[^>]+>", " ", _corpo(h).split("<table")[1])) if "<table" in h else None
    atual = com_tempo.get(f"/painel?aba={aba}").text
    assert "REALIZADO" in atual and "PROJEÇÃO DO MÊS" in atual and not real(atual)
    for url in (f"/painel?aba={aba}&mes=ant", f"/painel?aba={aba}&periodo=mes&m=2026-09"):
        h = com_tempo.get(url).text
        assert "REALIZADO" in h and "PROJEÇÃO" not in h.split("<table")[1] and not real(h)


def test_T0069_constantes_do_ft6_voltam_ao_pc_se_esvaziadas(com_tempo, monkeypatch):
    from app import render
    monkeypatch.setattr(render, "ROTULOS_TABELA_MES_ATUAL", {})
    monkeypatch.setattr(render, "ROTULOS_TABELA_OUTROS", {})
    monkeypatch.setattr(render, "ROTULOS_TABELA_VOLUME_MES_ATUAL", {})
    monkeypatch.setattr(render, "ROTULOS_TABELA_VOLUME_OUTROS", {})
    assert "REALIZADO" not in com_tempo.get("/painel?aba=faturamento").text.split("<table")[1]


def test_T0069_excel_do_intervalo_e_do_mes_escolhido(com_tempo):
    r = com_tempo.get("/painel/exportar?aba=resultado&periodo=intervalo&de=2026-10-15&ate=2026-11-27")
    assert r.status_code == 200
    assert "PAINEL_EXECUTIVO_RESULTADO_2026-10-15_A_2026-11-27.xlsx" in r.headers["content-disposition"]
    import zipfile
    from io import BytesIO
    xml = zipfile.ZipFile(BytesIO(r.content)).read("xl/worksheets/sheet1.xml").decode()
    assert "15/10/2026 a 27/11/2026 (32 DU)" in xml and "per. ant." in xml
    m = com_tempo.get("/painel/exportar?aba=resultado&periodo=mes&m=2026-09")
    assert m.status_code == 200 and "2026-09" in m.headers["content-disposition"]
    assert com_tempo.get("/painel/exportar?aba=faturamento&periodo=intervalo&de=2026-10-15&ate=2026-11-27").status_code == 400


def test_T0069_sem_nome_na_url_e_no_log(com_tempo, caplog):
    h = com_tempo.get("/painel?periodo=intervalo&de=2026-10-15&ate=2026-11-27").text
    assert "Supervisor Alfa" not in "".join(re.findall(r'href="[^"]*"', h))
    assert "Supervisor" not in caplog.text


def test_T0069_versao_da_web():
    from app import VERSAO
    assert VERSAO == "0.28.0"


def test_T0069_indicador_que_vira_sem_intervalo_sai_do_cartao_e_entra_no_aviso(admin):
    p = pacote69_completo()
    indicadores = p["relatorios"]["vc_painel_serie"]["indicadores"]
    dados = _rel(p)["abas"]["resultado"]["painel"]["blocos"][0]["dados"]
    dados["res"] = [c for c in dados["res"] if indicadores["res." + c["chave"]]["tipo"] != "sem_intervalo"]
    indicadores["res.pos"] = {"titulo": "Positivação", "tipo": "sem_intervalo", "motivo": "mensal"}
    indicadores["res.ticket"]["den"] = "res.fat"
    assert por_farol(admin, p)[0].status_code == 200
    c = _corpo(admin.get("/painel?periodo=intervalo&de=2026-10-15&ate=2026-11-27").text)
    assert "POSITIVAÇÃO" not in c and "Positivação não se soma em intervalo de datas. Veja por mês." in c and "não se somam" not in c


def _rotulos_da_faixa(c):
    return [m for m in re.findall(r'<span class="fr">([^<]*)</span> <b class="t-', c)]


def test_RN_GER_007_T0069_produtividade_do_mes_atual_tem_os_cartoes_do_pacote_real_e_anel_de_projecao(com_tempo):
    """Os cartões são os que o `painel_rrm.calcular` manda (mesma ordem); o anel de Visitas é projeção ÷ meta (405 ÷ 440 = 92%)."""
    from painel69_fixture import CARTOES
    h = com_tempo.get("/painel?aba=produtividade").text
    c = _corpo(h)
    titulos = re.findall(r'<div class="rc-rot">([^<]*)</div>', c)
    assert titulos == [t.upper() for _, v, t, *_ in CARTOES if v == "prod"]
    assert "Proj. do mês (até 26/11)" in c and "<b>405</b>" in c           # 366 ÷ 19 DU fechados × 21 (grupo B, hoje fora)
    assert "92%" in c and "83%" not in c                                      # anel = projeção ÷ meta, não real ÷ meta (366 ÷ 440)
    assert not re.search(r'class="rot-b[^"]*">[^<]+<', c)                     # as barras de Produtividade não levam %


def test_T0069_resultado_e_por_du_tem_os_mesmos_cartoes_e_a_ordem_do_pacote_real(com_tempo):
    from painel69_fixture import CARTOES
    for aba, vis in (("resultado", "res"), ("por_dia_util", "du")):
        c = _corpo(com_tempo.get(f"/painel?aba={aba}").text)
        assert re.findall(r'<div class="rc-rot">([^<]*)</div>', c) == [t.upper() for _, v, t, *_ in CARTOES if v == vis]
    assert [c[0] for c in CARTOES if c[1] == "res"] == ["fat", "pos", "ped", "ticket", "pecas", "markup", "desc", "top30", "cad", "inad"]


def test_RN_GER_007_T0069_projecao_do_grupo_a_usa_os_du_com_hoje(com_tempo):
    c = _corpo(com_tempo.get("/painel").text)
    assert "R$ 1,34 mi" in c and "R$ 1,41 mi" in c                          # 1,34 mi ÷ 20 × 21
    assert "<b>156</b>" in c and "<b>171</b>" in c                           # 149 ÷ 20 × 21 e 163 ÷ 20 × 21


@pytest.mark.parametrize("url,esperado", [
    ("/painel?aba=resultado", ["out", "set", "jul (bench.)"]),
    ("/painel?aba=resultado&mes=ant", ["set", "ago", "jul (bench.)"]),
    ("/painel?aba=resultado&periodo=mes&m=2026-09", ["ago", "jun", "jul (bench.)"]),
    ("/painel?aba=resultado&periodo=mes&m=2026-08", ["jun", "mai", "jul (bench.)"]),
])
def test_T0069_rotulos_do_comparativo_acompanham_o_mes_mostrado(com_tempo, url, esperado):
    c = _corpo(com_tempo.get(url).text)
    assert _rotulos_da_faixa(c)[:3] == esperado


def test_T0069_cada_mes_tem_numeros_proprios(com_tempo):
    def fat(url):
        return re.search(r'<div class="rc-valor"[^>]*>(R\$ [^<]*)</div>', _corpo(com_tempo.get(url).text)).group(1)
    assert len({fat("/painel?aba=resultado&mes=ant"), fat("/painel?aba=resultado&periodo=mes&m=2026-09"),
                fat("/painel?aba=resultado&periodo=mes&m=2026-08")}) == 3


@pytest.mark.parametrize("url", ["/painel?aba=resultado", "/painel?aba=produtividade", "/painel?aba=por_dia_util", "/painel?mes=ant",
                                 "/painel?periodo=mes&m=2026-09", "/painel?aba=produtividade&periodo=intervalo&de=2026-10-15&ate=2026-11-27"])
def test_T0069_periodo_supervisor_e_filiais_aparecem_sempre(com_tempo, url):
    h = com_tempo.get(url).text
    assert 'aria-label="Período"' in h and 'aria-label="Supervisor"' in h
    nav = re.search(r'<nav class="bc3-uf"[^>]*aria-label="Filtro por estado".*?</nav>', h, re.S).group(0)
    assert all(u in nav for u in ("BAP", "AM", "MA", "PA"))


def test_T0069_aba_rrm_sem_recortes_mostra_as_filiais_desligadas(admin):
    p = pacote69_completo()
    p["relatorios"]["vc_painel"]["abas"]["produtividade"]["recortes"] = {}
    assert por_farol(admin, p)[0].status_code == 200
    h = admin.get("/painel?aba=produtividade").text
    assert 'class="bc3-uf bc3-uf-off"' in h and ">MA<" in h


def test_T0069_faixa_vazia_so_quando_algum_cartao_tem_comparativo(com_tempo):
    c = _corpo(com_tempo.get("/painel?periodo=intervalo&de=2026-10-15&ate=2026-11-27").text)
    assert 'class="rc-faixa vazia"' not in c and 'class="rc-faixa"' not in c


def _cab(h):
    return h.split('<div class="bc3-ks">')[1].split("</header>")[0]


def test_RN_GER_021_T0069_cabecalho_do_faturamento_so_troca_os_rotulos_e_bate_com_o_cartao_do_resultado(com_tempo):
    """FT6: o PC manda `Real` e `Projeção`; a web só troca os rótulos. E o número é o do cartão do Resultado (número do Diretor = farol)."""
    corpo = __import__("json").loads(__import__("app.pacotes", fromlist=["x"]).json_compacto(pacote69_completo()["relatorios"]["vc_painel"]))
    card = next(c for c in corpo["abas"]["resultado"]["painel"]["blocos"][0]["dados"]["res"] if c["chave"] == "fat")
    cab = _cab(com_tempo.get("/painel?aba=faturamento").text)
    assert f"<small>REALIZADO · até 27/11</small><b>{card['tempo']['realizado']['texto']}</b>" in cab
    assert f"<small>PROJEÇÃO DO MÊS</small><b>{card['tempo']['projecao']['texto']}</b>" in cab
    assert "Real ·" not in cab and ">Projeção<" not in cab and "real do mês" not in cab and "projeção do mês" not in cab
    ant = _cab(com_tempo.get("/painel?aba=faturamento&mes=ant").text)
    assert "<small>REALIZADO</small>" in ant and "PROJEÇÃO" not in ant and "mês fechado" not in ant and "<small>Real</small>" not in ant


def test_RN_GER_021_T0069_cabecalho_do_volume_segue_o_volume_do_pc_so_com_rotulos_novos(com_tempo):
    """O PC manda `Volume` (unidades líquidas) e `Projeção`: a web não inventa número, só troca os rótulos."""
    cab = _cab(com_tempo.get("/painel?aba=volume").text)
    assert "<small>REALIZADO</small><b>8.940</b>" in cab and "<small>PROJEÇÃO DO MÊS</small><b>9.387</b>" in cab and "R$" not in cab
    ant = _cab(com_tempo.get("/painel?aba=volume&periodo=mes&m=2026-09").text)
    assert "<small>REALIZADO</small><b>9.380</b>" in ant and "PROJEÇÃO" not in ant


def test_T0069_filiais_das_abas_faturamento_e_volume_sao_bap_am_ma_pa(com_tempo):
    for aba in ("faturamento", "volume"):
        for extra in ("", "&mes=ant", "&periodo=mes&m=2026-09"):
            nav = re.search(r'<nav class="bc3-uf"[^>]*aria-label="Filtro por estado".*?</nav>', com_tempo.get(f"/painel?aba={aba}{extra}").text, re.S).group(0)
            assert all(u in nav for u in ("BAP", "AM", "MA", "PA"))


def test_T0069_selo_do_intervalo_e_o_mesmo_do_fechado(com_tempo):
    h = com_tempo.get("/painel?periodo=intervalo&de=2026-10-15&ate=2026-11-27").text
    assert '<span class="bc3-selo ok" title="Intervalo de datas">32 DU</span>' in h


def test_T0069_periodo_anterior_difere_do_periodo(com_tempo):
    c = _corpo(com_tempo.get("/painel?periodo=intervalo&de=2026-10-15&ate=2026-11-27").text)
    assert len(re.findall(r'per\. ant\.</span> <b class="t-(?:ok|alerta)">[+−]\d+%', c)) >= 3          # faturamento, peças... mudam


@pytest.mark.parametrize("bom,esperado", [("maior", "ok"), ("menor", "alerta")])
def test_T0069_bom_maior_ou_menor_decide_o_tom_do_per_ant(admin, bom, esperado):
    """Contrato §10.14.10: `bom` é "maior" (padrão) ou "menor". Subida com "menor" é vermelha; com "maior", verde."""
    p = pacote69_completo()
    p["relatorios"]["vc_painel_serie"]["indicadores"]["res.fat"]["bom"] = bom
    assert por_farol(admin, p)[0].status_code == 200
    c = _corpo(admin.get("/painel?periodo=intervalo&de=2026-10-15&ate=2026-11-27").text)
    card = c.split("FATURAMENTO LÍQUIDO")[1].split("</article>")[0]
    assert f'class="t-{esperado}">+' in card                                   # o período vende mais que o anterior (fixture com tendência)


def test_T0069_bom_invalido_recusa_a_serie():
    s = serie()
    s["indicadores"]["res.fat"]["bom"] = "talvez"
    assert pacotes.validar_serie(s)


def test_T0069_volume_em_unidades_no_grafico_e_na_tabela_e_projecao_com_o_tipo_do_real(com_tempo):
    """Fotos 10 e 11: o Volume é em unidades (números próprios, sem cópia do Faturamento) e a coluna PROJEÇÃO tem o MESMO tipo da REAL."""
    corpo = pacote69_completo()["relatorios"]["vc_painel"]["paineis"]
    for k in ("faturamento", "volume"):
        for b in corpo[k]["painel"]["blocos"]:
            if b["tipo"] == "tabela":
                tipos = {c["nome"]: c["tipo"] for c in b["colunas"]}
                assert tipos["PROJEÇÃO"] == tipos.get("REAL", tipos.get("VOLUME"))
    h = com_tempo.get("/painel?aba=volume").text
    c = _corpo(h)
    assert "REALIZADO" in c and "PROJEÇÃO DO MÊS" in c and "3.100" in c and "3.255" in c
    assert "R$ 200" not in c.split('<section class="graficos')[1].split("Por categoria")[0]     # o gráfico não é o do Faturamento
    fat = _corpo(com_tempo.get("/painel?aba=faturamento").text)
    assert "R$ 160" in fat and "3.100" not in fat
    ant = _corpo(com_tempo.get("/painel?aba=volume&mes=ant").text)
    assert "REALIZADO" in ant and "PROJEÇÃO" not in ant.split('<section class="graficos')[1]


def test_T0069_indicadores_sem_intervalo_saem_e_um_aviso_so_diz_isso(com_tempo):
    """Decisão do gerente: no intervalo, os cartões sem valor (% Conversão, % 1ª visita) SAEM e um aviso único fica na área de alertas
    (o texto é o `AVISO_INTERVALO_SEM_INDICADOR` do contrato §10.7.6)."""
    h = com_tempo.get("/painel?aba=produtividade&periodo=intervalo&de=2026-10-15&ate=2026-11-27").text
    c = _corpo(h)
    assert "% CONVERSÃO NOS VISITADOS" not in c and "% 1ª VISITA" not in c and ">—<" not in c
    aviso = intervalo.AVISO_INTERVALO_SEM_INDICADORES.format(indicadores="% Conversão nos visitados e % 1ª visita")
    assert aviso == "% Conversão nos visitados e % 1ª visita não se somam em intervalo de datas. Veja por mês."
    assert c.count(aviso) == 1 and '<p class="aviso atencao">' + aviso not in c
    painel_notif = c.split('class="bap-notif-painel"', 1)[1].split('class="bap-notif-rodape"', 1)[0]
    assert aviso in painel_notif
    assert intervalo.AVISO_INTERVALO_SEM_INDICADOR not in c
    assert "rrm-sem" not in c
    mes = _corpo(com_tempo.get("/painel?aba=produtividade").text)
    assert "% CONVERSÃO NOS VISITADOS" in mes and "não se somam em intervalo" not in mes      # fora do intervalo, como o PC manda


def test_T0069_barras_com_maximo_zero_ficam_com_altura_zero():
    """Bug de foto 07 (era fixture): se o máximo da série é 0, nenhuma barra sobe (sem divisão por zero nem altura cheia)."""
    from app import render
    b = render._barras({"barras": [["AM", 0.0, "0%", "", ""], ["MA", 0.0, "0%", "", ""], ["PA", 0, "0%", "", ""]]})
    assert [x["alt"] for x in b["barras"]] == [0, 0, 0] and all(x["sem_barra"] for x in b["barras"])
    b = render._barras({"barras": [["AM", 14.0, "14%", "", ""], ["MA", 7.0, "7%", "", ""], ["PA", 0.0, "0%", "", ""]]})
    assert b["barras"][0]["alt"] > b["barras"][1]["alt"] > b["barras"][2]["alt"] == 0


def test_T0069_intervalo_cada_estado_tem_o_seu_valor_e_per_ant_difere_de_zero(com_tempo):
    c = _corpo(com_tempo.get("/painel?aba=resultado&periodo=intervalo&de=2026-10-15&ate=2026-11-27").text)
    fora = c.split("MARKUP")[1].split("</article>")[0]
    vals = re.findall(r'<div class="txt-b">([^<]*)</div>', fora)
    assert len(set(vals)) == 3 and "0,0%" not in vals                         # um valor por estado, nunca ~0% de uma razão de 18%
    assert re.search(r'per\. ant\.</span> <b class="t-(?:ok|alerta)">[+−]', fora)


def test_T0069_aviso_singular_so_para_indicador_que_soma_mas_nao_tem_dado_no_inicio(admin):
    """O `de` do indicador cai depois do início escolhido: o cartão fica com "—" e o aviso singular no title (nunca o plural)."""
    p = pacote69_completo()
    p["relatorios"]["vc_painel_serie"]["indicadores"]["prod.vis"]["de"] = "2026-11-01"
    assert por_farol(admin, p)[0].status_code == 200
    h = admin.get("/painel?aba=produtividade&periodo=intervalo&de=2026-10-15&ate=2026-11-27").text
    c = _corpo(h)
    assert f'<div class="rc-valor" title="{intervalo.AVISO_INTERVALO_SEM_INDICADOR}">—</div>' in c
    assert "VISITAS<" in c and '<p class="aviso atencao">' + intervalo.AVISO_INTERVALO_SEM_INDICADOR not in c


def test_T0069_lista_dos_indicadores_do_aviso_com_virgula_e_e():
    assert intervalo.lista_e(["A"]) == "A" and intervalo.lista_e(["A", "B"]) == "A e B" and intervalo.lista_e(["A", "B", "C"]) == "A, B e C"


def test_T0069_fixture_do_intervalo_tem_estado_com_zero_e_barra_de_altura_zero(com_tempo):
    c = _corpo(com_tempo.get("/painel?aba=produtividade&periodo=intervalo&de=2026-10-15&ate=2026-11-27").text)
    fora = c.split("% FORA DE ROTA")[1].split("</article>")[0]
    assert re.findall(r'<div class="txt-b">([^<]*)</div>', fora)[-1] == "0%"
    assert fora.count('<div class="barra"') == 2                               # AM e MA têm barra; o PA (0%) só o rótulo, altura 0
    assert pacote69_completo()["relatorios"]["vc_painel_serie"]["indicadores"]["prod.fora"]["linhas"][2][2] == 0.0


def test_T0069_titulos_dos_graficos_do_mes_fechado_sem_projetado(com_tempo):
    fech = com_tempo.get("/painel?aba=volume&mes=ant").text
    assert "Volume (unidades) · 2026" in fech and "projetado" not in fech.split("Volume (unidades) · 2026")[1].split("</h3>")[0]
    assert "Faturamento · 2026" in com_tempo.get("/painel?aba=faturamento&mes=ant").text


def test_T0069_aviso_da_aba_um_titulo_singular_dois_ou_mais_plural():
    assert intervalo.aviso_sem_intervalo(["Positivação"]) == "Positivação não se soma em intervalo de datas. Veja por mês."
    assert intervalo.aviso_sem_intervalo(["A", "B"]) == "A e B não se somam em intervalo de datas. Veja por mês."
    assert intervalo.aviso_sem_intervalo(["A", "B", "C"]) == "A, B e C não se somam em intervalo de datas. Veja por mês."


def test_T0069_seletor_desabilita_mes_sem_farol_no_lote(admin):
    assert por_farol(admin, pacote69_completo(), omitir=("vc_painel_mes_2026_09",))[0].status_code == 200
    h = admin.get("/painel").text
    assert '<option value="9" data-anos="" disabled title="Histórico ainda não disponível.">Setembro</option>' in h
    assert '<option value="8" data-anos="2026">Agosto</option>' in h
    assert "Histórico ainda não disponível." in admin.get("/painel?periodo=mes&m=2026-09").text


@pytest.mark.parametrize(("origem", "titulo"), [
    ("ant", "Out/26"),
    ("mes:2026-09", "Set/26"),
    ("intervalo&orig_de=2026-10-15&orig_ate=2026-11-27", "15/10/26 a 27/11/26"),
])
def test_T0069_intervalo_invalido_preserva_periodo_e_datas_digitadas(com_tempo, origem, titulo):
    h = com_tempo.get(f"/painel?periodo=intervalo&de=2026-11-25&ate=2026-11-24&o={origem}").text
    assert f"<b>{titulo}</b>" in h and intervalo.AVISO_INTERVALO_INVERTIDO in h
    assert '<details class="per-sel" open>' in h
    assert 'name="de" aria-label="De" value="2026-11-25"' in h
    assert 'name="ate" aria-label="Até" value="2026-11-24"' in h


@pytest.mark.parametrize(("borda", "valor"), [("de", "2026-10-16"), ("ate", "2026-11-26")])
def test_T0069_serie_sem_cobertura_recusa_intervalo_na_tela_e_excel(admin, borda, valor):
    p = pacote69_completo()
    s = p["relatorios"]["vc_painel_serie"]
    deslocamento = (D(valor) - D(s["de"])).days if borda == "de" else 0
    s[borda] = valor
    ultimo = (D(s["ate"]) - D(s["de"])).days
    for indicador in s["indicadores"].values():
        if "linhas" in indicador:
            indicador["linhas"] = [[ln[0] - deslocamento, *ln[1:]] for ln in indicador["linhas"]
                                  if 0 <= ln[0] - deslocamento <= ultimo]
    assert por_farol(admin, p)[0].status_code == 200
    consulta = "?periodo=intervalo&de=2026-10-15&ate=2026-11-27"
    h = admin.get("/painel" + consulta + "&o=ant").text
    assert "<b>Out/26</b>" in h and intervalo.AVISO_HISTORICO_INDISPONIVEL in h
    assert "<b>15/10/26 a 27/11/26</b>" not in h
    r = admin.get("/painel/exportar" + consulta)
    assert r.status_code == 400 and r.json() == {"erro": intervalo.AVISO_HISTORICO_INDISPONIVEL}


def test_T0069_excel_do_botao_omite_cartoes_e_conserva_traco_no_inicio_sem_dados(admin):
    from html import unescape
    from io import BytesIO
    from zipfile import ZipFile

    p = pacote69_completo()
    p["relatorios"]["vc_painel_serie"]["indicadores"]["prod.vis"]["de"] = "2026-11-01"
    assert por_farol(admin, p)[0].status_code == 200
    h = admin.get("/painel?aba=produtividade&periodo=intervalo&de=2026-10-15&ate=2026-11-27").text
    url = re.search(r'href="(/painel/exportar[^"]+)"', h).group(1)
    r = admin.get(unescape(url))
    assert r.status_code == 200
    with ZipFile(BytesIO(r.content)) as xlsx:
        xml = xlsx.read("xl/worksheets/sheet1.xml").decode()
    assert "% CONVERSÃO NOS VISITADOS" not in xml and "% 1ª VISITA" not in xml
    assert re.search(r">VISITAS</t></is></c><c[^>]*><is><t[^>]*>—</t>", xml)


@pytest.mark.parametrize(("aba", "de", "ate", "titulo"), [
    ("resultado", "2026-10-15", "2026-11-27", "MARKUP"),
    ("por_dia_util", "2026-11-21", "2026-11-22", "FATURAMENTO POR DU"),
])
def test_T0069_traco_com_cobertura_completa_nao_alega_falta_de_dados(admin, aba, de, ate, titulo):
    p = pacote69_completo()
    s = p["relatorios"]["vc_painel_serie"]
    for linha in s["indicadores"]["res.markup"]["linhas"]:
        linha[3] = 0
    assert por_farol(admin, p)[0].status_code == 200
    h = admin.get(f"/painel?aba={aba}&periodo=intervalo&de={de}&ate={ate}").text
    cartao = next(c for c in re.findall(r'<article class="rc[^"]*">.*?</article>', h, re.S)
                  if f'class="rc-rot">{titulo}</div>' in c)
    assert '<div class="rc-valor">—</div>' in cartao
    assert intervalo.AVISO_INTERVALO_SEM_INDICADOR not in cartao


def test_T0069_erro_no_seletor_mantem_edicao_de_intervalo_e_reenvia_o_modo(com_tempo):
    h = com_tempo.get("/painel?periodo=intervalo&de=2026-11-01&ate=2026-11-28&o=ant").text
    f = h.split('<form class="per-pop"', 1)[1].split("</form>", 1)[0]
    aviso = intervalo.AVISO_INTERVALO_FUTURO.format(dia="27/11")
    assert "<b>Out/26</b>" in h and '<details class="per-sel" open>' in h
    assert f'id="per-erro" role="alert">{aviso}</p>' in f and h.count(aviso) == 1
    assert re.findall(r'name="periodo" value="([^"]+)" checked', f) == ["intervalo"]
    de, ate = (re.search(fr'<input[^>]*name="{campo}"[^>]*>', f).group() for campo in ("de", "ate"))
    assert 'value="2026-11-28"' in ate and 'max="2026-11-27"' in ate
    assert all('aria-describedby="per-erro"' in x and "disabled" not in x for x in (de, ate))
    assert all("disabled" in re.search(fr'<select name="{campo}"[^>]*>', f).group() for campo in ("aa", "mm"))
    modo = re.search(r'name="periodo" value="([^"]+)" checked', f).group(1)
    r = com_tempo.get("/painel", params={"periodo": modo, "de": "2026-11-01", "ate": "2026-11-27", "o": "ant"})
    assert "<b>01/11/26 a 27/11/26</b>" in r.text and 'id="per-erro"' not in r.text


@pytest.mark.parametrize(("consulta", "desligados"), [
    ("periodo=atual", ("mm", "aa", "de", "ate")),
    ("periodo=ant", ("mm", "aa", "de", "ate")),
    ("periodo=mes&m=2026-09", ("de", "ate")),
    ("periodo=intervalo&de=2026-10-15&ate=2026-11-27", ("mm", "aa")),
])
def test_T0069_seletor_ssr_desativa_so_campos_do_modo_inativo(com_tempo, consulta, desligados):
    h = com_tempo.get("/painel?" + consulta).text
    f = h.split('<form class="per-pop"', 1)[1].split("</form>", 1)[0]
    campos = {c: re.search(fr'<(?:input|select)[^>]*name="{c}"[^>]*>', f).group()
              for c in ("mm", "aa", "de", "ate")}
    assert {c for c, html in campos.items() if "disabled" in html} == set(desligados)
    assert all('value="' in campos[c] for c in ("de", "ate"))


def test_T0069_agregar_antes_do_inicio_da_serie_retorna_none():
    s = serie()
    cal = pacote69()["relatorios"]["vc_painel"]["tempo"]["calendario"]
    antes = date(2025, 7, 1)
    fim = date(2025, 7, 31)
    assert antes < date.fromisoformat(s["de"])
    for chave in ("res.fat", "res.pos", "prod.visitados", "res.ticket", "du.fat"):
        assert intervalo.agregar(s, chave, antes, fim, None, cal) is None


def test_T0069_rid_mes_fora_de_1_a_12_recusado_sem_500():
    assert not pacotes.aceito("vc_painel_mes_2026_00")
    assert not pacotes.aceito("vc_painel_mes_2026_13")
    assert pacotes.validar_relatorio("vc_painel_mes_2026_13", {}) == ["relatório não aceito: vc_painel_mes_2026_13"]
    assert pacotes._mes_anterior_erro({"fechado": True}, (2026, 13)) == "inválido"  # noqa: SLF001


def test_T0069_serie_ref_nao_str_e_ciclo_recusados_sem_500():
    cal = pacote69()["relatorios"]["vc_painel"]["tempo"]["calendario"]
    s_ref = serie()
    s_ref["indicadores"]["res.ticket"]["num"] = ["res.fat"]
    assert pacotes.validar_serie(s_ref) == "referência"
    assert intervalo.agregar(s_ref, "res.ticket", date(2026, 11, 1), date(2026, 11, 27), None, cal) is None

    s_ciclo = serie()
    s_ciclo["indicadores"]["res.a"] = {"titulo": "A", "tipo": "divisao", "num": "res.b", "den": "res.b", "grupo": "A", "formato": "moeda"}
    s_ciclo["indicadores"]["res.b"] = {"titulo": "B", "tipo": "por_du", "base": "res.a", "grupo": "A", "formato": "moeda"}
    assert pacotes.validar_serie(s_ciclo) == "ciclo"
    assert intervalo.agregar(s_ciclo, "res.a", date(2026, 11, 1), date(2026, 11, 27), None, cal) is None


def test_T0069_chaves_proibidas_recusadas_em_tempo_e_serie():
    p = pacote69()
    cartao_t = deepcopy(_rel(p)["abas"]["resultado"]["painel"]["blocos"][0]["dados"]["res"][0]["tempo"])
    cartao_t["_priv"] = 1
    assert pacotes.validar_tempo_cartao(cartao_t, False) == "chave proibida"
    topo_t = deepcopy(_rel(p)["tempo"])
    topo_t["edicao"] = {}
    assert pacotes.validar_tempo_topo(topo_t) == "chave proibida"
    s = serie()
    s["indicadores"]["res.fat"]["tabelas"] = []
    assert pacotes.validar_serie(s) == "chave proibida"


def test_T0069_parametro_mm_unicode_nao_da_500(com_tempo):
    r = com_tempo.get("/painel?periodo=mes&aa=2026&mm=%C2%B2")
    assert r.status_code == 200


def test_T0069_grupo_b_no_intervalo_mostra_ate_dd_mm_visivel(com_tempo):
    h = com_tempo.get("/painel?aba=produtividade&periodo=intervalo&de=2026-10-15&ate=2026-11-27").text
    cartao = next(c for c in re.findall(r'<article class="rc[^"]*">.*?</article>', h, re.S)
                  if 'class="rc-rot">VISITAS</div>' in c)
    leg_html = re.search(r'<div class="rc-leg"[^>]*>(.*?)</div>', cartao, re.S).group(1)
    assert "per. ant." in leg_html and "até 26/11" in leg_html


def test_T0069_intervalo_so_rrm_oculta_exportar_excel(com_tempo):
    h = com_tempo.get("/painel?aba=faturamento&periodo=intervalo&de=2026-10-15&ate=2026-11-27").text
    assert "Exportar Excel" not in h and "/painel/exportar" not in h


