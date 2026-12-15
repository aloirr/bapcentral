"""T-0039 (contrato §10.14, §10.7.6): Painel Executivo com filtro por supervisor, mês anterior fechado e Exportar Excel.

Fixture 100% fictícia (`painel39_fixture`). Aqui se confere a forma, a validação das chaves novas (erro numa chave tira só
ela, com aviso), a tela (mês, supervisor exclusivo com estado, mês fechado, avisos), o Excel e o dado pessoal (regra 6).
Nenhuma regra de cálculo do Painel é testada aqui (é da T-0060): a web só escolhe a visão pronta que o PC mandou."""
import html as _html
import re
import zipfile
from copy import deepcopy
from io import BytesIO

import pytest
from conftest import guardado, postar
from painel39_fixture import (SUPS, V_ANT, V_ANT_SUP, V_BAP, V_SUP, V_UF, V_UF_ANT, pacote39, rel_painel39,
                              tem_projecao)
from test_abas import _cli_de

from app import exportar, pacotes

XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


@pytest.fixture
def com_painel39(admin):
    assert postar(admin, pacote39()).status_code == 200
    return admin


def _corpo(h):
    return h.split("<main")[1]


def _folhas(conteudo: bytes) -> dict:
    """{nome da folha: [textos de célula]} lido do próprio xlsx (sem biblioteca externa)."""
    z = zipfile.ZipFile(BytesIO(conteudo))
    nomes = re.findall(r'<sheet name="([^"]*)"', z.read("xl/workbook.xml").decode())
    out = {}
    for i, n in enumerate(nomes, 1):
        xml = z.read(f"xl/worksheets/sheet{i}.xml").decode()
        out[_html.unescape(n)] = [_html.unescape(t) for t in re.findall(r"<t[^>]*>(.*?)</t>", xml, re.S)]
    return out


def _baixar(cli, qs):
    r = cli.get("/painel/exportar?" + qs)
    assert r.status_code == 200, (qs, r.status_code)
    assert r.headers["content-type"].startswith(XLSX)
    return r, _folhas(r.content)


# ------------------------------------------------------------------ pacote: forma e validação (§10.14.1, §10.14.2)
def test_T0039_pacote_sem_as_chaves_novas_continua_valido(admin):
    p = pacote39()
    for k in ("rotulo", "supervisores", "por_supervisor", "mes_anterior"):
        del p["relatorios"]["vc_painel"][k]
    assert pacotes.validar(p) == []
    assert postar(admin, p).status_code == 200
    h = admin.get("/painel").text
    assert 'aria-label="Supervisor"' not in h and 'aria-label="Mês"' not in h and "ant" not in re.findall(r"mes=(\w+)", h)


def test_T0039_pacote_com_as_chaves_novas_e_guardado_inteiro(amb, admin):
    assert pacotes.validar(pacote39()) == []
    assert postar(admin, pacote39()).status_code == 200
    rel = guardado(amb)["relatorios"]["vc_painel"]
    assert rel["rotulo"] == "NOV/2026" and rel["supervisores"] == SUPS and set(rel["por_supervisor"]) == set(SUPS)
    ma = rel["mes_anterior"]
    assert ma["fechado"] is True and ma["rotulo"] == "OUT/2026" and ma["montado_em"].startswith("2026-11-30T06:12")
    assert "dados_ate" not in ma["abas"]["resultado"]["painel"]["blocos"][0]["dados"]          # o mês anterior também sai enxuto
    assert "avisos" not in rel or not any("fora desta atualização" in a for a in rel["avisos"])


def _limpo(mexe):
    rel = rel_painel39()
    mexe(rel)
    pacotes.limpar_painel(rel)
    return rel


def test_T0039_supervisores_acima_do_maximo_saem_as_duas_chaves_e_o_resto_fica():
    def mais_de_30(r):
        r["supervisores"] = [f"Sup {i}" for i in range(pacotes.MAX_RECORTES + 1)]
    rel = _limpo(mais_de_30)
    assert "supervisores" not in rel and "por_supervisor" not in rel
    assert pacotes.AVISO_SUPERVISOR_RECUSADO in rel["avisos"] and "mes_anterior" in rel and "abas" in rel and "paineis" in rel


def test_T0039_supervisor_invalido_no_mes_fechado_avisa_so_naquela_competencia(admin):
    pacote = pacote39()
    anterior = pacote["relatorios"]["vc_painel"]["mes_anterior"]
    anterior["supervisores"].append("")
    assert postar(admin, pacote).status_code == 200
    aviso_tit = pacotes.AVISO_SUPERVISOR_RECUSADO.removesuffix(". Veja no PC.")
    assert aviso_tit not in admin.get("/painel").text
    ant_html = admin.get("/painel?mes=ant").text
    assert ant_html.count(aviso_tit) == 1 and "Veja no PC." in ant_html and 'class="bap-notif-painel"' in ant_html


@pytest.mark.parametrize("nome", ["_interno", "", "x" * 61])
def test_T0039_nome_de_supervisor_invalido_derruba_a_lista(nome):
    rel = _limpo(lambda r: r["supervisores"].append(nome))
    assert "supervisores" not in rel and "por_supervisor" not in rel


def test_T0039_por_supervisor_com_aba_fora_das_6_sai_so_aquele_supervisor():
    def mexe(r):
        r["por_supervisor"][SUPS[0]]["paineis"]["visitas"] = deepcopy(r["por_supervisor"][SUPS[0]]["paineis"]["resumo"])
    rel = _limpo(mexe)
    assert rel["supervisores"] == SUPS[1:] and set(rel["por_supervisor"]) == set(SUPS[1:])
    assert pacotes.AVISO_SUPERVISOR_RECUSADO in rel["avisos"]


def test_T0039_por_supervisor_numa_aba_so_bap_sai_so_aquele_supervisor():
    def mexe(r):
        r["paineis"]["markup"]["so_bap"] = True                 # no PC desta vez o Markup é da BAP inteira
    rel = _limpo(mexe)
    assert rel.get("supervisores") is None and "por_supervisor" not in rel          # todos tinham o Markup: nenhum sobra


def test_T0039_supervisor_com_chave_proibida_perde_as_chaves_com_aviso():
    def mexe(r):
        r["por_supervisor"][SUPS[1]]["paineis"]["resumo"]["edicao"] = {"x": 1}
    rel = _limpo(mexe)
    assert rel["supervisores"] == [SUPS[0], SUPS[2]] and SUPS[1] not in rel["por_supervisor"]


def test_T0039_supervisor_sem_entrada_em_por_supervisor_sai_da_lista():
    rel = _limpo(lambda r: r["por_supervisor"].pop(SUPS[2]))
    assert rel["supervisores"] == SUPS[:2] and pacotes.AVISO_SUPERVISOR_RECUSADO in rel["avisos"]


@pytest.mark.parametrize("mexe", [
    lambda m: m.update(fechado=False),
    lambda m: m.update(ano=2026, mes=9, rotulo="SET/2026"),                      # não é o mês exatamente anterior
    lambda m: m.update(ano=2026, mes=11, rotulo="NOV/2026"),                      # é o próprio mês do pacote
    lambda m: m.pop("montado_em"),
    lambda m: m.update(montado_em="ontem"),
    lambda m: m.update(montado_em="2026-11-30T06:12:00"),                          # sem fuso
    lambda m: m.update(montado_em="2026-11-30T06:12:00+00:00"),                    # fuso que não é o de Manaus
    lambda m: m.update(rotulo="OUT/26"),
    lambda m: m.update(mes_anterior={"fechado": True}),                           # aninhado
    lambda m: m["abas"].pop("resultado"),
    lambda m: m["paineis"]["resumo"].__setitem__("edicao", {"x": 1}),
])
def test_T0039_mes_anterior_com_erro_sai_sozinho_e_o_vc_painel_fica(mexe):
    rel = _limpo(lambda r: mexe(r["mes_anterior"]))
    assert "mes_anterior" not in rel and pacotes.AVISO_MES_ANTERIOR_RECUSADO in rel["avisos"]
    assert rel["supervisores"] == SUPS and "abas" in rel and "paineis" in rel and rel["rotulo"] == "NOV/2026"


def test_T0039_mes_anterior_nao_precisa_de_titulo():
    rel = _limpo(lambda r: r["mes_anterior"].pop("titulo", None))
    assert "mes_anterior" in rel and "titulo" not in rel["mes_anterior"]


def test_T0039_mes_anterior_de_janeiro_e_dezembro():
    assert pacotes.mes_anterior_de(2027, 1) == (2026, 12) and pacotes.mes_anterior_de(2026, 11) == (2026, 10)
    assert pacotes.mes_anterior_de(2026, 12) == (2026, 11)


def test_T0039_mes_anterior_de_dezembro_aceito_quando_o_pacote_e_de_janeiro():
    def janeiro(r):
        for a in r["abas"].values():
            d = a["painel"]["blocos"][0]["dados"]
            d.update(ano=2027, mes=1)
        m = r["mes_anterior"]
        m.update(ano=2026, mes=12, rotulo="DEZ/2026")
    rel = _limpo(janeiro)
    assert rel["mes_anterior"]["rotulo"] == "DEZ/2026"


def test_T0039_rotulo_invalido_sai_e_a_tela_diz_mes_atual():
    rel = _limpo(lambda r: r.update(rotulo="novembro"))
    assert "rotulo" not in rel and "mes_anterior" in rel


def test_T0039_pacote_com_mes_anterior_invalido_chega_e_mostra_o_aviso(admin):
    p = pacote39()
    p["relatorios"]["vc_painel"]["mes_anterior"]["fechado"] = False
    assert postar(admin, p).status_code == 200
    h = admin.get("/painel").text
    aviso_tit = pacotes.AVISO_MES_ANTERIOR_RECUSADO.removesuffix(". Veja no PC.")
    assert aviso_tit in h and "Veja no PC." in h and 'class="bap-notif-painel"' in h and 'aria-label="Mês"' not in h and 'aria-label="Supervisor"' in h


# ------------------------------------------------------------------ tela (§10.14.2, §10.7.6)
def test_T0039_seletor_de_mes_usa_o_rotulo_e_o_fechado_leva_selo_e_carimbo_unico(com_painel39):
    atual = com_painel39.get("/painel").text
    # T-0069: o seletor de período único substitui o "Nov/26 | Out/26" (pacote sem `tempo`: só Mês atual e Mês anterior)
    assert re.search(r'<summary aria-label="Período"><b>Nov/26</b>', atual) and 'value="ant"' in atual and 'value="mes"' not in atual
    assert "30/11/2026 06:40" in atual and "Fechado" not in atual
    ant = com_painel39.get("/painel?mes=ant").text
    assert re.search(r'<summary aria-label="Período"><b>Out/26</b>', ant)
    assert "Fechado · 22 DU" in ant                                                   # o mês já está no seletor: o selo é curto
    assert "30/11/2026 06:12" in ant and "30/11/2026 06:40" not in ant                  # um carimbo só: o da montagem
    assert "Mês anterior montado em 30/11 às 06h12." in ant                             # o texto completo vai no title
    assert not re.search(r'<p class="aviso[^>]*>[^<]*montado', _corpo(ant))              # nunca numa linha solta do corpo


def test_RN_GER_007_T0039_mes_fechado_sem_hoje_e_sem_projecao(com_painel39):
    c = _corpo(com_painel39.get("/painel?mes=ant").text)
    assert "FATURAMENTO LÍQUIDO" in c and V_ANT in c
    assert "proj" not in c.lower() and "hoje" not in c.lower() and ">MTD<" not in c
    assert "real ÷ meta" in c and "set" in c and "ago" in c and "jul (bench.)" in c       # comparações vêm do PC (set/ago/jul)


def test_RN_GER_006_T0039_mes_fechado_tem_o_seletor_de_estado_do_mes_anterior(com_painel39):
    h = com_painel39.get("/painel?mes=ant").text
    assert 'aria-label="Filtro por estado"' in h and re.search(r'href="/painel\?[^"]*(uf=AM[^"]*mes=ant|mes=ant[^"]*uf=AM)', h)
    c = _corpo(com_painel39.get("/painel?mes=ant&uf=AM").text)
    assert V_UF_ANT["AM"] in c


def test_T0039_supervisor_vai_pelo_indice_e_o_nome_nunca_na_url(com_painel39):
    h = com_painel39.get("/painel?aba=faturamento&sup=1").text
    assert 'name="sup"' in h and '<option value="1" selected>' + SUPS[1] in h
    assert V_SUP[1] in _corpo(h)                                                        # o número é o do supervisor escolhido
    for nome in SUPS:
        assert not re.search(r'(href|action)="[^"]*' + re.escape(nome.split()[1]), h)
        assert nome.replace(" ", "+") not in h and nome.replace(" ", "%20") not in h
    assert com_painel39.get("/painel?aba=faturamento&sup=Supervisor+Beta").status_code == 200     # nome na URL: ignorado
    assert V_SUP[1] not in _corpo(com_painel39.get("/painel?aba=faturamento&sup=Supervisor+Beta").text)
    assert not any(v in _corpo(com_painel39.get("/painel?aba=faturamento&sup=9").text) for v in V_SUP)   # índice fora da lista: ignorado


def test_RN_GER_006_T0039_supervisor_esconde_o_estado_e_estado_desliga_o_supervisor(com_painel39):
    com_sup = com_painel39.get("/painel?aba=faturamento&sup=1").text
    assert 'aria-label="Filtro por estado"' not in com_sup and "bc3-uf-off" not in com_sup           # escondido, não aceso
    com_uf = com_painel39.get("/painel?aba=resultado&uf=AM").text
    assert re.search(r'<select name="sup"[^>]* disabled', com_uf) and "Supervisor Alfa" not in com_uf
    assert "rrm-recorte" in _corpo(com_uf)
    ambos = com_painel39.get("/painel?aba=faturamento&sup=1&uf=AM").text                              # exclusivos: vale o supervisor
    assert V_SUP[1] in _corpo(ambos) and 'aria-label="Filtro por estado"' not in ambos


def test_T0039_aba_que_nao_segue_o_filtro_mostra_a_bap_inteira_com_o_aviso_unico(com_painel39):
    for aba in ("resultado", "produtividade", "visitas", "preco", "inadimplencia"):
        c = _corpo(com_painel39.get(f"/painel?aba={aba}&sup=1").text)
        assert c.count(exportar.AVISO_FILTRO_NAO_VALE) == 1 and not any(v in c for v in V_SUP), aba
    for aba in ("resumo", "faturamento", "volume", "positivacao", "itens", "markup"):
        c = _corpo(com_painel39.get(f"/painel?aba={aba}&sup=1").text)
        assert exportar.AVISO_FILTRO_NAO_VALE not in c, aba
    assert "BAP inteira: o filtro não vale nesta aba." == exportar.AVISO_FILTRO_NAO_VALE
    so_bap_uf = _corpo(com_painel39.get("/painel?aba=visitas&uf=AM").text)                          # estado numa aba só da BAP
    assert so_bap_uf.count(exportar.AVISO_FILTRO_NAO_VALE) == 1


def test_T0039_supervisor_sem_corpo_numa_aba_mostra_traco_e_nunca_o_numero_da_bap(amb, admin):
    p = pacote39()
    del p["relatorios"]["vc_painel"]["por_supervisor"][SUPS[1]]["paineis"]["volume"]
    assert postar(admin, p).status_code == 200
    c = _corpo(admin.get("/painel?aba=volume&sup=1").text)
    assert "Sem dados deste supervisor nesta aba." in c and V_BAP not in c and V_SUP[1] not in c
    assert V_SUP[1] in _corpo(admin.get("/painel?aba=faturamento&sup=1").text)


def test_T0039_mes_anterior_com_supervisor_usa_o_por_supervisor_do_mes_anterior(com_painel39):
    c = _corpo(com_painel39.get("/painel?aba=faturamento&sup=2&mes=ant").text)
    assert V_ANT_SUP[2] in c and V_SUP[2] not in c and V_ANT not in c


def test_T0039_rodape_fixo_tem_um_botao_e_nenhum_botao_solto_no_topo(com_painel39):
    h = com_painel39.get("/painel?aba=faturamento&sup=1").text
    assert h.count("Exportar Excel") == 1 and 'class="bc3-rodape" role="toolbar"' in h
    assert "Exportar Excel" not in h.split('class="bc3-rodape"')[0]
    assert re.search(r'href="/painel/exportar\?aba=faturamento&amp;sup=1"|href="/painel/exportar\?aba=faturamento&sup=1"', h)


def test_T0039_perfis_sem_o_painel_nao_veem_a_tela_nem_baixam_o_excel(com_painel39):
    for perfil, esperado in (("diretor", 200), ("gerente", 200), ("vendas", 403), ("pre_venda", 403)):
        c = _cli_de(com_painel39, perfil)
        assert c.get("/painel?sup=1").status_code == esperado, perfil
        assert c.get("/painel/exportar?aba=resultado").status_code == esperado, perfil


def test_T0039_excel_exige_login(cli):
    r = cli.get("/painel/exportar?aba=resultado", follow_redirects=False)
    assert r.status_code in (302, 303, 401, 403)


# ------------------------------------------------------------------ Excel (§10.14.3)
def test_T0039_excel_da_aba_atual_com_supervisor_leva_cartoes_do_supervisor_e_cabecalho_de_4_linhas(com_painel39):
    r, f = _baixar(com_painel39, "aba=faturamento&sup=1")
    assert set(f) >= {"Cartões", "Faturamento projetado", "Por filial", "Por categoria", "Por segmento"}
    cab = f["Cartões"][:4]
    assert cab == ["BAP AUTOPARTS · Painel Executivo · Faturamento", "Mês: NOV/2026", f"Supervisor: {SUPS[1]}",
                   "Dados do PC de: 30/11/2026 06:40"]
    assert V_SUP[1] in f["Cartões"] and V_SUP[0] not in f["Cartões"]
    nome = re.search(r'filename="([^"]+)"', r.headers["content-disposition"]).group(1)
    assert nome == "PAINEL_EXECUTIVO_FATURAMENTO_2026-11_SUPERVISOR.xlsx"
    assert all(s.split()[1] not in nome for s in SUPS)                                   # nome do arquivo sem supervisor


def test_RN_GER_006_T0039_excel_rrm_com_estado_usa_os_cartoes_do_recorte_e_nunca_o_kpis_export(com_painel39):
    r, f = _baixar(com_painel39, "aba=resultado&uf=AM")
    assert "Estado: AM" in f["Cartões"][:4] and V_UF["AM"] in f["Cartões"]
    assert V_BAP not in f["Cartões"]
    assert re.search(r'filename="PAINEL_EXECUTIVO_RESULTADO_2026-11_AM\.xlsx"', r.headers["content-disposition"])
    _, base = _baixar(com_painel39, "aba=resultado")
    assert V_BAP in base["Cartões"] and "BAP inteira" in base["Cartões"][:4]


def test_T0039_excel_de_aba_que_nao_segue_o_filtro_diz_bap_inteira_sem_o_nome_do_filtro(com_painel39):
    for qs, sem_sufixo in (("aba=resultado&sup=1", True), ("aba=visitas&sup=1", True), ("aba=visitas&uf=AM", True)):
        r, f = _baixar(com_painel39, qs)
        assert exportar.AVISO_FILTRO_NAO_VALE in f["Cartões"][:4], qs
        assert not any(t.startswith(("Supervisor:", "Estado:")) for t in f["Cartões"][:4]), qs
        assert "_SUPERVISOR" not in r.headers["content-disposition"] and "_AM" not in r.headers["content-disposition"], qs
    _, base = _baixar(com_painel39, "aba=resultado&sup=1")
    assert V_BAP in base["Cartões"]


def test_T0039_excel_do_mes_anterior_leva_fechado_e_a_hora_da_montagem(com_painel39):
    r, f = _baixar(com_painel39, "aba=resultado&mes=ant&uf=AM")
    assert f["Cartões"][1] == "Mês: OUT/2026 (fechado)" and f["Cartões"][3] == "Dados do PC de: 30/11/2026 06:12"
    assert V_UF_ANT["AM"] in f["Cartões"] and "2026-10" in r.headers["content-disposition"]
    _, g = _baixar(com_painel39, "aba=faturamento&mes=ant&sup=0")
    assert V_ANT_SUP[0] in g["Cartões"]


def test_T0039_excel_do_resumo_leva_placar_grafico_e_leitura_do_pc(com_painel39):
    _, f = _baixar(com_painel39, "aba=resumo")
    assert "Os faróis no mês" in f and "Entrega x resultado" in f and "Leitura" in f
    assert f["Os faróis no mês"][4:10] == ["FAROL", "SITUAÇÃO", "VALOR", "INDICADOR", "DETALHE", "IMPACTO R$"]
    assert "RUIM" in f["Os faróis no mês"] and "BOM" in f["Os faróis no mês"]                # tom alerta/ok
    assert "A projeção está 48% abaixo do desafio." in f["Leitura"]


def test_T0039_excel_do_preco_leva_o_hbarras_como_acrescimo_da_web(com_painel39):
    _, f = _baixar(com_painel39, "aba=preco")
    assert "Efeito preço por categoria" in f and "A" in f["Efeito preço por categoria"]


def test_T0039_excel_formato_pct1_e_total_destacado(com_painel39):
    r, _ = _baixar(com_painel39, "aba=faturamento")
    z = zipfile.ZipFile(BytesIO(r.content))
    estilos = z.read("xl/styles.xml").decode()
    assert "0.0&quot;%&quot;" in estilos and 'fillId="3"' in estilos
    folha = z.read("xl/worksheets/sheet3.xml").decode()                       # "Por filial": a linha TOTAL é a última
    ultima = folha.split("<row ")[-1]
    assert "TOTAL" in ultima and re.search(r's="(9|1[0-5])"', ultima) and 's="12"' in ultima    # % PROJ. = pct1 com fundo verde


def test_T0039_excel_nao_leva_as_tabelas_so_exportar_nem_dado_pessoal(com_painel39):
    for aba in ("resumo", "faturamento", "visitas"):
        _, f = _baixar(com_painel39, f"aba={aba}")
        nomes = " ".join(f)
        assert "Top 30" not in nomes and "Equipe" not in nomes
    _, f = _baixar(com_painel39, "aba=faturamento&sup=2")
    assert not any(re.search(r"\d{3}\.?\d{3}\.?\d{3}|@", t) for ts in f.values() for t in ts)


def test_T0039_excel_de_aba_inexistente_e_400_sem_ecoar_o_nome(com_painel39):
    r = com_painel39.get("/painel/exportar?aba=Supervisor+Alfa")
    assert r.status_code == 400 and "Supervisor" not in r.text


def test_T0039_excel_sem_as_chaves_novas_ainda_sai_com_mes_atual(admin):
    p = pacote39()
    for k in ("rotulo", "supervisores", "por_supervisor", "mes_anterior"):
        del p["relatorios"]["vc_painel"][k]
    assert postar(admin, p).status_code == 200
    r, f = _baixar(admin, "aba=resultado")
    assert f["Cartões"][1] == "Mês: Mês atual" and "2026-11" in r.headers["content-disposition"]


def test_T0039_nome_de_supervisor_fora_do_log_de_acesso_e_de_erro(com_painel39, caplog):
    import logging
    with caplog.at_level(logging.DEBUG):
        assert com_painel39.get("/painel?aba=faturamento&sup=1").status_code == 200
        _baixar(com_painel39, "aba=faturamento&sup=1")
        p = pacote39()
        p["relatorios"]["vc_painel"]["por_supervisor"][SUPS[0]]["paineis"]["resumo"]["edicao"] = {"x": 1}
        assert postar(com_painel39, p).status_code == 200                      # o supervisor com erro sai sozinho; o pacote entra
    assert not any(s.split()[1] in caplog.text for s in SUPS)


# ------------------------------------------------------------------ revisão: entradas da URL, estado e supervisor exclusivos
@pytest.mark.parametrize("sup", ["%C2%B2", "%D9%A1", "-1", "99", "1e1", "abc", "1%20", ""])
def test_T0039_sup_que_nao_e_indice_valido_da_BAP_inteira_sem_erro(com_painel39, sup):
    h = com_painel39.get(f"/painel?aba=faturamento&sup={sup}")
    assert h.status_code == 200 and not any(v in _corpo(h.text) for v in V_SUP) and 'aria-label="Filtro por estado"' in h.text
    r = com_painel39.get(f"/painel/exportar?aba=faturamento&sup={sup}")
    assert r.status_code == 200 and "BAP inteira" in _folhas(r.content)["Cartões"][2] and "_SUPERVISOR" not in r.headers["content-disposition"]


@pytest.mark.parametrize("uf", ["ZZ", "MA", "A%22B", "AM%22", "a", "AMX", "%C3%81M", "AM%0D%0AX-Evil:1"])
def test_RN_GER_006_T0039_excel_com_estado_que_a_aba_nao_tem_sai_como_BAP_inteira(com_painel39, uf):
    r = com_painel39.get(f"/painel/exportar?aba=resultado&uf={uf}")
    cab = r.headers["content-disposition"]
    assert r.status_code == 200 and cab == 'attachment; filename="PAINEL_EXECUTIVO_RESULTADO_2026-11.xlsx"'
    f = _folhas(r.content)["Cartões"]
    assert f[2] == "BAP inteira" and V_BAP in f and not any(v in f for v in V_UF.values())
    assert "rrm-recorte" not in _corpo(com_painel39.get(f"/painel?aba=resultado&uf={uf}").text)                  # a tela faz o mesmo


def test_RN_GER_006_T0039_estado_em_minuscula_vale_como_a_tela(com_painel39):
    f = _folhas(com_painel39.get("/painel/exportar?aba=resultado&uf=am").content)["Cartões"]
    assert f[2] == "Estado: AM" and V_UF["AM"] in f
    assert "rrm-recorte" in _corpo(com_painel39.get("/painel?aba=resultado&uf=am").text)


def test_T0039_excel_pelo_botao_preserva_aviso_de_estado_ignorado(com_painel39):
    pagina = com_painel39.get("/painel?aba=visitas&uf=AM").text
    assert exportar.AVISO_FILTRO_NAO_VALE in pagina
    link = re.search(r'href="(/painel/exportar[^"]+)"', pagina).group(1)
    arquivo = com_painel39.get(_html.unescape(link))
    assert arquivo.status_code == 200
    assert _folhas(arquivo.content)["Cartões"][2] == exportar.AVISO_FILTRO_NAO_VALE


def test_RN_GER_006_T0039_supervisor_e_estado_juntos_na_aba_rrm_vale_a_BAP_inteira_na_tela_e_no_excel(com_painel39):
    h = com_painel39.get("/painel?aba=resultado&sup=0&uf=AM").text
    c = _corpo(h)
    assert "rrm-recorte" not in c and c.count(exportar.AVISO_FILTRO_NAO_VALE) == 1 and 'aria-label="Filtro por estado"' not in h
    assert "uf=AM" not in h.split('class="bc3-rodape"')[1]                                       # o botão do Excel também não leva o estado
    r = com_painel39.get("/painel/exportar?aba=resultado&sup=0&uf=AM")
    f = _folhas(r.content)["Cartões"]
    assert f[2] == exportar.AVISO_FILTRO_NAO_VALE and V_BAP in f and not any(v in f for v in V_UF.values())
    assert "_AM" not in r.headers["content-disposition"] and "_SUPERVISOR" not in r.headers["content-disposition"]


def test_T0069_troca_de_periodo_mantem_o_supervisor_pelo_nome_sem_pôr_nome_na_url(admin):
    """O supervisor escolhido continua escolhido ao trocar de período: o índice da origem vira nome só na memória do servidor."""
    p = pacote39()
    ma = p["relatorios"]["vc_painel"]["mes_anterior"]
    ma["supervisores"] = SUPS[1:]                                  # no mês anterior o primeiro supervisor não existe
    del ma["por_supervisor"][SUPS[0]]
    assert postar(admin, p).status_code == 200
    h = admin.get("/painel?aba=faturamento&sup=1").text            # Beta: índice 1 hoje, índice 0 no mês anterior
    form = re.search(r'<form class="per-pop".*?</form>', h, re.S).group(0)
    assert 'name="sup" value="1"' in form and 'name="o" value="atual"' in form
    for nome in SUPS:
        assert nome.split()[1] not in "".join(re.findall(r'href="[^"]*"', h)) + form
    ant = admin.get("/painel?aba=faturamento&periodo=ant&sup=1&o=atual").text       # Beta no mês anterior: índice 0
    assert 'name="sup" value="0"' in ant and 'name="o" value="ant"' in ant and "Supervisor Beta" in ant
    volta = admin.get("/painel?aba=faturamento&periodo=atual&sup=0&o=ant").text      # de volta ao atual: índice 1
    assert 'name="sup" value="1"' in volta
    alfa = admin.get("/painel?aba=faturamento&periodo=ant&sup=0&o=atual").text       # Alfa não existe no mês anterior: Todos + aviso
    assert 'name="o"' not in alfa and "Sem dados deste supervisor nesta aba." in alfa


# ------------------------------------------------------------------ mês fechado: o que o PC devolve, sem projeção (RN-GER-007)
def test_RN_GER_007_T0039_a_fixture_do_mes_fechado_nao_fala_de_projecao_nem_de_hoje():
    ma = rel_painel39()["mes_anterior"]
    assert not tem_projecao(ma) and tem_projecao(rel_painel39()["paineis"])           # o mês atual fala; o fechado, nunca
    assert ma["paineis"]["faturamento"]["painel"]["blocos"][0]["grafico"]["rotulos"][-1] == "OUT"   # a série termina no mês fechado


@pytest.mark.parametrize("aba", ["resultado", "produtividade", "por_dia_util", "resumo", "faturamento", "volume", "visitas",
                                 "positivacao", "itens", "markup", "preco", "inadimplencia"])
def test_RN_GER_007_T0039_nenhuma_aba_do_mes_fechado_escreve_projecao_ou_hoje(com_painel39, aba):
    c = _corpo(com_painel39.get(f"/painel?aba={aba}&mes=ant").text)
    assert not tem_projecao(re.sub(r"<[^>]+>", " ", c)) and ">MTD<" not in c, aba
    assert V_BAP not in c                                                                 # o número do mês atual não vaza para o fechado


def test_T0039_celular_a_faixa_quebra_o_numero_em_vez_de_estourar_os_390_px():
    from pathlib import Path
    css = (Path(__file__).resolve().parents[1] / "app" / "static" / "estilo.css").read_text(encoding="utf-8")
    bloco = css[css.index("T-0039: filtros da faixa"):]
    assert ".painel-corpo .bc3-faixa .bc3-k{min-width:0}" in bloco and "overflow-wrap:anywhere" in bloco


def test_T0039_anel_unico_dispensa_o_rotulo_mes(com_painel39):
    ant = _corpo(com_painel39.get("/painel?aba=resultado&mes=ant").text)
    assert 'class="anel-rot"' not in ant                                                   # no mês fechado só há o anel do mês
    atual = _corpo(com_painel39.get("/painel?aba=resultado").text)
    assert ">MTD<" in atual and ">MÊS<" in atual                                           # com dois anéis, os dois levam rótulo


def test_RN_GER_007_1B06_mes_fechado_saneia_projecao_e_ritmo_de_hoje(admin):
    """1B-06 (V5): mesmo que um pacote legado mande 'projeção' ou 'No ritmo de hoje' no mês fechado,
    a web remove essas menções na tela e no Excel sem alterar o mês atual."""
    import copy, io, zipfile
    from conftest import pacote_ficticio, postar

    p = pacote_ficticio()
    vp = copy.deepcopy(rel_painel39())
    ma = vp["mes_anterior"]
    res_dados = ma["abas"]["resultado"]["painel"]["blocos"][0]["dados"]
    res_dados["como_ler"] = "Anel: atingimento (projeção ÷ meta). No ritmo de hoje fecha em R$ 1 mi."
    res_dados["res"][0]["legenda"] = "projeção do mês R$ 999 mil"
    res_dados["res"][0]["estados"]["legenda"] = "atingimento da meta do mês (projeção ÷ meta)"
    ma["paineis"]["resumo"]["painel"]["blocos"].append({
        "tipo": "insights",
        "linhas": [
            ["atencao", "No ritmo de hoje o faturamento fecha abaixo da meta."],
            ["ok", "Fechamento consolidado do mês anterior."],
        ],
    })
    ma["paineis"]["resumo"]["kpis"].append({"rotulo": "Projeção do mês", "valor": "R$ 999 mil", "cor": "neutro"})
    p["relatorios"]["vc_painel"] = vp
    assert postar(admin, p).status_code == 200

    h_res = admin.get("/painel?aba=resultado&mes=ant").text
    assert "projeção" not in h_res.lower() and "ritmo de hoje" not in h_res.lower()
    assert "real ÷ meta" in h_res

    h_sum = admin.get("/painel?aba=resumo&mes=ant").text
    assert "projeção" not in h_sum.lower() and "ritmo de hoje" not in h_sum.lower()
    assert "Fechamento consolidado do mês anterior." in h_sum

    rx = admin.get("/painel/exportar?aba=resumo&mes=ant")
    assert rx.status_code == 200
    with zipfile.ZipFile(io.BytesIO(rx.content)) as z:
        xml = "".join(z.read(n).decode("utf-8", "ignore") for n in z.namelist() if n.endswith(".xml"))
    assert "ritmo de hoje" not in xml.lower() and "projeção do mês" not in xml.lower()

    # Controle: mês atual preserva a projeção normalmente (RN-GER-007)
    h_atual = admin.get("/painel?aba=resultado").text
    assert "projeção" in h_atual.lower()

