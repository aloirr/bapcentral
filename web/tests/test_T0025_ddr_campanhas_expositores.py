"""T-0025 v2: Farol DDR (3 áreas), Campanhas BAP e Farol de Expositores na web;
TOTAL A PAGAR restrito (§10.9.4, RN-GER-015); Diretor só Resumo (RN-GER-014);
Parâmetros das campanhas pela web só admin (§10.9.5, ADR 0005, RN-GER-016).
"""
from __future__ import annotations

import hashlib
import io
import json
import zipfile

import pytest
from fastapi.testclient import TestClient
from conftest import entrar, pacote_ficticio, postar, token_form

from app import edicoes, render, tabelas


@pytest.fixture
def usu(admin):
    cache = {"admin": admin}

    def _de(perfil: str):
        if perfil not in cache:
            login = "t25." + perfil.replace("_", "")
            senha = "senha-t25-forte-1"
            r = admin.post("/usuarios", data={"csrf": token_form(admin, "/usuarios"), "acao": "criar",
                                              "login": login, "perfil": perfil, "senha": senha})
            assert r.status_code == 200
            c = TestClient(admin.app, base_url="https://testserver")
            assert entrar(c, login, senha).status_code == 303
            c.post("/senha", data={"csrf": token_form(c, "/senha"), "atual": senha,
                                   "nova": "senha-t25-forte-2", "confirma": "senha-t25-forte-2"},
                   follow_redirects=False)
            cache[perfil] = c
        return cache[perfil]

    yield _de
    for k, c in cache.items():
        if k != "admin":
            c.close()


def _sha16(obj) -> str:
    return hashlib.sha256(json.dumps(obj, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()[:16]


def _col(nome, tipo="texto", oculta=False, **extra):
    c = {"nome": nome, "tipo": tipo}
    if oculta:
        c["oculta"] = True
    c.update(extra)
    return c


def _ddr_farol(rid: str, pessoa: str) -> dict:
    ed_spec = {
        "modulo": "farol",
        "acao": "Editar",
        "chaves": ["2026-10|Juliana|5"],
        "campos": [
            {"campo": "status", "rotulo": "STATUS", "coluna": "STATUS", "tipo": "lista",
             "opcoes": ["ENTREGUE", "PARCIAL", "NÃO ENTREGUE"]},
            {"campo": "motivo", "rotulo": "MOTIVO", "coluna": "MOTIVO", "tipo": "lista",
             "opcoes": ["Sem demanda", "Aguardando retorno"]},
        ],
    }
    return {
        "forma": "farol",
        "titulo": f"Farol DDR · {pessoa}",
        "kpis": [
            {"rotulo": "% até hoje", "valor": "96%", "cor": "ok"},
            {"rotulo": "Pontos ganhos", "valor": "48", "cor": "neutro", "detalhe": "de 50"},
        ],
        "painel": {"blocos": [{"tipo": "insights", "linhas": [["ok", "Rotina em dia."]]}]},
        "avisos": ["Sem filtro por estado: os cartões mostram a BAP inteira."],
        "tabelas": [
            {"titulo": "Hoje", "colunas": [_col(n, t) for n, t in (
                ("HORÁRIO", "texto"), ("ATIVIDADE", "texto"), ("PRIORIDADE", "texto"),
                ("PONTOS", "int"), ("STATUS", "texto"), ("MOTIVO", "texto"), ("FERRAMENTA BAP", "texto"))],
             "linhas": [["09:00", "Conferir pedidos", "ALTA", 10, "", "", "Farol de Pedidos"]],
             "tons": [""], "edicao": ed_spec},
            {"titulo": "Pendentes de marcação", "colunas": [_col(n, t) for n, t in (
                ("DATA", "data"), ("DIA", "texto"), ("HORÁRIO", "texto"), ("ATIVIDADE", "texto"),
                ("PRIORIDADE", "texto"), ("PONTOS", "int"), ("STATUS", "texto"), ("MOTIVO", "texto"),
                ("FERRAMENTA BAP", "texto"))],
             "linhas": [["2026-10-19", "SEG", "09:00", "Conferir pedidos", "ALTA", 10, "", "", "Farol de Pedidos"]],
             "tons": ["atencao"], "edicao": ed_spec},
            {"titulo": "Até hoje", "colunas": [_col(n, t) for n, t in (
                ("DATA", "data"), ("DIA", "texto"), ("HORÁRIO", "texto"), ("ATIVIDADE", "texto"),
                ("PRIORIDADE", "texto"), ("PONTOS", "int"), ("STATUS", "texto"), ("MOTIVO", "texto"),
                ("PONTOS GANHOS", "num"), ("FERRAMENTA BAP", "texto"))],
             "linhas": [["2026-10-19", "SEG", "09:00", "Conferir pedidos", "ALTA", 10, "ENTREGUE", "", 10.0, "Farol de Pedidos"]],
             "tons": ["ok"], "edicao": ed_spec},
        ],
    }


def _parametros_edicao_ficticio() -> dict:
    pontos = {
        "pontos_por_mil": {"VENDEDOR": 30.0, "SUPERVISOR": 15.0, "AUX. TÉCNICO": 10.0},
        "bonus_confronto": 200.0,
        "acel_vendedor": {"sku_pecas": 5.0, "cliente_novo": 20.0},
        "acel_supervisor": {"sku_novo": 2.0, "positivado": 5.0},
        "acel_aux": {"sla_entrega": 200.0, "sla_faturamento": 200.0},
        "trava_pct": 80.0,
        "sla_faturamento_dias": 2,
        "sla_faturamento_meta_pct": 90.0,
        "sla_entrega_meta_pct": 90.0,
        "categoria_pecas": "PEÇAS",
    }
    aux = [{"nome": "Assistente A", "supervisor": "SUP01"}]
    jogos = [{"semana": "2026-11-02", "tipo": "VENDEDOR", "a": "V01", "b": "V02"}]
    fora = ["000040"]
    relampago = [{"nome": "Relampago Nov", "dias": ["2026-11-20"], "bloco": 4000.0, "pts_vendedor": 250.0,
                  "pts_supervisor": 150.0, "meta_bap_dia": 100000.0, "bonus_vendedor": 400.0, "bonus_supervisor": 300.0}]
    equipe = [{"regiao": "AM", "supervisor": "Sup Um", "cod": "V01", "vendedor": "Vendedor Alfa", "meta": 80000.0}]
    return {
        "modulo": "champions",
        "rotulo": "Parâmetros das campanhas",
        "competencia": "2026-11",
        "alterado_em": "2026-11-20 10:00",
        "alterado_por": "admin",
        "secoes": [
            {"secao": "pontos", "rotulo": "Pontos e trava", "valor": pontos, "sha": _sha16(pontos)},
            {"secao": "aux", "rotulo": "Aux. Técnico", "valor": aux, "sha": _sha16(aux),
             "opcoes": {"supervisores": [["SUP01", "Sup Um"]]}},
            {"secao": "jogos", "rotulo": "Confrontos", "valor": jogos, "sha": _sha16(jogos),
             "opcoes": {"jogadores": [["V01", "Vendedor Alfa"], ["V02", "Vendedor Beta"]],
                        "semanas": ["2026-11-02", "2026-11-09"]}},
            {"secao": "fora", "rotulo": "Fora do jogo", "valor": fora, "sha": _sha16(fora)},
            {"secao": "relampago", "rotulo": "Campanha relâmpago", "valor": relampago, "sha": _sha16(relampago)},
            {"secao": "equipe_mes", "rotulo": "Equipe do mês", "valor": equipe, "sha": _sha16(equipe)},
        ],
    }


def _champions_farol() -> dict:
    chip_sit = {"LIBERADO": ["#E5F3DF", "#2F7D32"], "BLOQUEADO": ["#FBDDDA", "#B42318"]}
    cols_v = [_col(n, t, **({"chip": chip_sit} if n == "SITUAÇÃO" else {})) for n, t in (
        ("POS.", "int"), ("VENDEDOR", "texto"), ("SUPERVISOR", "texto"), ("FAT. BRUTO", "moeda"),
        ("DEVOLUÇÕES", "moeda"), ("FAT. LÍQUIDO", "moeda"), ("DESAFIO", "moeda"), ("% DESAFIO", "pct"),
        ("SITUAÇÃO", "texto"), ("PTS FATUR.", "int"), ("PEÇAS (UN.)", "int"), ("PTS PEÇAS", "int"),
        ("CLI. NOVOS", "int"), ("PTS CLI. NOVO", "int"), ("VITÓRIAS", "int"), ("PTS BÔNUS", "int"),
        ("PTS", "int"), ("PTS VÁLIDOS", "int"), ("PTS RELÂMPAGO", "int"), ("TOTAL A PAGAR", "int"))]
    cols_s = [_col(n, t, **({"chip": chip_sit} if n == "SITUAÇÃO" else {})) for n, t in (
        ("POS.", "int"), ("SUPERVISOR", "texto"), ("VENDEDORES", "int"), ("FAT. BRUTO", "moeda"),
        ("DEVOLUÇÕES", "moeda"), ("FAT. LÍQUIDO", "moeda"), ("DESAFIO", "moeda"), ("% DESAFIO", "pct"),
        ("SITUAÇÃO", "texto"), ("PTS FATUR.", "int"), ("SKU NOVOS", "int"), ("PTS SKU NOVO", "int"),
        ("POSITIVADOS", "int"), ("PTS POSIT.", "int"), ("VITÓRIAS", "int"), ("PTS BÔNUS", "int"),
        ("PTS", "int"), ("PTS VÁLIDOS", "int"), ("PTS RELÂMPAGO", "int"), ("TOTAL A PAGAR", "int"))]
    cols_a = [_col(n, t, **({"chip": chip_sit} if n == "SITUAÇÃO" else {})) for n, t in (
        ("POS.", "int"), ("AUX. TÉCNICO", "texto"), ("APOIA (SUPERVISOR)", "texto"), ("FAT. BRUTO", "moeda"),
        ("DEVOLUÇÕES", "moeda"), ("FAT. LÍQUIDO", "moeda"), ("DESAFIO", "moeda"), ("% DESAFIO", "pct"),
        ("SITUAÇÃO", "texto"), ("PTS FATUR.", "int"), ("SLA FATUR. %", "pct"), ("PTS SLA FATUR.", "int"),
        ("SLA ENTREGA %", "pct"), ("PTS SLA ENTREGA", "int"), ("PTS", "int"), ("PTS VÁLIDOS", "int"))]
    return {
        "forma": "farol",
        "titulo": "Campanhas BAP",
        "kpis": [
            {"rotulo": "Líder (vendedor)", "valor": "Vendedor Alfa", "cor": "ok", "detalhe": "1.200 pontos válidos"},
            {"rotulo": "Liberados", "valor": "2 de 2", "cor": "ok"},
            {"rotulo": "Total a pagar (pontos)", "valor": "9.876", "cor": "ok",
             "detalhe": "vendedores 6.543 + supervisores 3.333", "coluna": "TOTAL A PAGAR"},
        ],
        "painel": {"blocos": [{"tipo": "insights", "linhas": [["ok", "2 participantes liberados."]]}]},
        "avisos": ["Sem filtro por estado: os cartões mostram a BAP inteira."],
        "parametros_edicao": _parametros_edicao_ficticio(),
        "tabelas": [
            {"titulo": "Vendedores", "colunas": cols_v,
             "linhas": [[1, "Vendedor Alfa", "Sup Um", 100000.0, -5000.0, 95000.0, 80000.0, 118.8, "LIBERADO",
                         2850, 10, 50, 1, 20, 1, 200, 3120, 3120, 3423, 6543]],
             "tons": ["ok"],
             "total": [None, "TOTAL", None, 100000.0, -5000.0, 95000.0, 80000.0, None, None,
                       2850, 10, 50, 1, 20, 1, 200, 3120, 3120, 3423, 6543],
             "kpis_padrao": [
                 {"rotulo": "Pts no jogo", "valor": "3.120", "cor": "neutro"},
                 {"rotulo": "Total a pagar", "valor": "6.543", "cor": "ok", "coluna": "TOTAL A PAGAR"},
             ]},
            {"titulo": "Supervisores", "colunas": cols_s,
             "linhas": [[1, "Sup Um", 3, 250000.0, 0.0, 250000.0, 200000.0, 125.0, "LIBERADO",
                         3000, 5, 10, 4, 20, 1, 200, 3230, 3230, 103, 3333]],
             "tons": ["ok"],
             "total": [None, "TOTAL", 3, 250000.0, 0.0, 250000.0, 200000.0, None, None,
                       3000, 5, 10, 4, 20, 1, 200, 3230, 3230, 103, 3333],
             "kpis_padrao": [
                 {"rotulo": "Pts no jogo", "valor": "3.230", "cor": "neutro"},
                 {"rotulo": "Total a pagar", "valor": "3.333", "cor": "ok", "coluna": "TOTAL A PAGAR"},
             ]},
            {"titulo": "Aux. Técnico", "colunas": cols_a,
             "linhas": [[1, "Assistente A", "Sup Um", 250000.0, 0.0, 250000.0, 200000.0, 125.0, "LIBERADO",
                         2500, 95.0, 200, 92.0, 200, 2900, 2900]],
             "tons": ["ok"]},
            {"titulo": "Confrontos", "colunas": [_col(n, t) for n, t in (
                ("SEMANA", "texto"), ("TIPO", "texto"), ("JOGADOR A", "texto"), ("PTS A", "int"),
                ("JOGADOR B", "texto"), ("PTS B", "int"), ("RESULTADO", "texto"))],
             "linhas": [["02/11", "VENDEDOR", "Vendedor Alfa", 1200, "Vendedor Beta", 900, "VITÓRIA A"]],
             "tons": ["ok"]},
            {"titulo": "Pts por semana", "colunas": [_col(n, t) for n, t in (
                ("TIPO", "texto"), ("JOGADOR", "texto"), ("SEM. 02/11", "int"),
                ("SEM. 09/11", "int"), ("SOMA DAS SEMANAS", "int"))],
             "linhas": [["VENDEDOR", "Vendedor Alfa", 1200, 1920, 3120]], "tons": [""]},
            {"titulo": "Campanha relâmpago", "colunas": [_col(n, t, **({"chip": chip_sit} if n == "DESAFIO" else {})) for n, t in (
                ("DIA", "data"), ("CAMPANHA", "texto"), ("TIPO", "texto"), ("NOME", "texto"),
                ("SUPERVISOR", "texto"), ("PEDIDOS NO DIA", "moeda"), ("BLOCOS", "int"),
                ("PTS PEDIDOS", "int"), ("VENDEU NO DIA", "texto"), ("BAP NO DIA", "moeda"),
                ("META BAP", "moeda"), ("DESAFIO", "texto"), ("PTS DESAFIO", "int"), ("PTS", "int"))],
             "linhas": [["2026-11-20", "Relampago Nov", "VENDEDOR", "Vendedor Alfa", "Sup Um",
                         12000.0, 3, 750, "SIM", 120000.0, 100000.0, "LIBERADO", 400, 1150]],
             "tons": ["ok"]},
            {"titulo": "Regras", "colunas": [_col("GRUPO"), _col("REGRA"), _col("PTS", "int")],
             "linhas": [["FATURAMENTO", "Vendedor · a cada R$ 1.000", 30]], "tons": [""]},
        ],
    }


def _expositores_farol() -> dict:
    ed_exp = {
        "modulo": "expositores",
        "acao": "Editar",
        "novo": {"rotulo": "Novo expositor"},
        "chaves": ["EXP0001"],
        "campos": [
            {"campo": "status", "rotulo": "STATUS", "coluna": "STATUS", "tipo": "lista",
             "opcoes": ["Solicitado", "Contrato assinado", "Entregue"], "padrao": "Solicitado"},
            {"campo": "data", "rotulo": "DATA DA SOLICITAÇÃO", "coluna": "SOLICITAÇÃO", "tipo": "data",
             "opcoes": [], "padrao": "@hoje"},
            {"campo": "cliente", "rotulo": "CLIENTE", "coluna": "CLIENTE", "tipo": "texto",
             "opcoes": [], "caixa": True, "max": 120},
            {"campo": "descricao", "rotulo": "DESCRIÇÃO DO EXPOSITOR", "coluna": "DESCRIÇÃO DO EXPOSITOR",
             "tipo": "texto", "opcoes": [], "caixa": True, "max": 120},
            {"campo": "qtd", "rotulo": "QTD", "coluna": "QTD", "tipo": "lista",
             "opcoes": ["1", "2", "3"], "padrao": "1"},
            {"campo": "uf", "rotulo": "UF", "coluna": "UF", "tipo": "lista", "opcoes": ["AM", "PA", "MA"]},
            {"campo": "observacoes", "rotulo": "OBSERVAÇÕES", "coluna": "OBSERVAÇÕES", "tipo": "texto",
             "opcoes": [], "caixa": True, "multilinha": True, "max": 600},
        ],
    }
    return {
        "forma": "farol",
        "titulo": "Farol de Expositores",
        "kpis": [
            {"rotulo": "Expositores", "valor": "5", "cor": "neutro"},
            {"rotulo": "Entregues", "valor": "3", "cor": "ok"},
        ],
        "painel": {"blocos": [{"tipo": "insights", "linhas": [["ok", "3 expositores entregues."]]}]},
        "recortes": {"AM": {"kpis": [{"rotulo": "Expositores", "valor": "2", "cor": "neutro"}]}},
        "tabelas": [
            {"titulo": "Expositores", "colunas": [_col(n, t, o) for n, t, o in (
                ("STATUS", "texto", False), ("MÊS", "texto", True), ("SOLICITAÇÃO", "dia", False),
                ("ASSINATURA", "dia", False), ("DIAS", "int", False), ("CÓD. CLIENTE", "texto", False),
                ("CLIENTE", "texto", False), ("DESCRIÇÃO DO EXPOSITOR", "texto", False),
                ("CATEGORIA", "texto", False), ("QTD", "int", False), ("CIDADE", "texto", False),
                ("UF", "texto", False), ("OBSERVAÇÕES", "texto", False), ("ATUALIZADO", "dia", False))],
             "linhas": [["Solicitado", "NOV/26", "2026-11-10", "", None, "C001", "AUTO PECAS ALFA",
                         "EXPOSITOR BATERIAS", "BATERIAS", 1, "MANAUS", "AM", "Em preparo", "2026-11-10"]],
             "tons": ["atencao"], "uf_linhas": ["AM"], "edicao": ed_exp},
            {"titulo": "Por estado", "colunas": [_col(n, t) for n, t in (
                ("UF", "texto"), ("EXPOSITORES", "int"), ("ENTREGUES", "int"), ("CONTRATO ASSINADO", "int"),
                ("SOLICITADOS", "int"), ("CANCELADOS", "int"), ("DEVOLVIDOS", "int"),
                ("CLIENTES", "int"), ("CIDADES", "int"))],
             "linhas": [["AM", 2, 1, 0, 1, 0, 0, 2, 1]], "tons": [""],
             "total": ["TOTAL", 2, 1, 0, 1, 0, 0, 2, 1]},
            {"titulo": "Por status", "colunas": [_col("STATUS"), _col("REGISTROS", "int"), _col("EXPOSITORES", "int")],
             "linhas": [["Solicitado", 1, 1]], "tons": ["atencao"], "total": ["TOTAL", 1, 1]},
            {"titulo": "Cadastro de expositores", "colunas": [_col(n, t) for n, t in (
                ("EXPOSITOR", "texto"), ("CATEGORIA FOCO", "texto"), ("FILIAIS", "texto"),
                ("CADASTRADOS", "int"), ("EM USO", "int"), ("SALDO", "int"))],
             "linhas": [["EXPOSITOR BATERIAS", "BATERIAS", "AM 10", 10, 2, 8]], "tons": [""]},
        ],
    }


def _pacote_t25() -> dict:
    p = pacote_ficticio()
    p["relatorios"].update({
        "farol_pv": _ddr_farol("farol_pv", "Juliana"),
        "farol_vc": _ddr_farol("farol_vc", "Mayara"),
        "farol_pl": _ddr_farol("farol_pl", "Estefanie"),
        "vc_champions": _champions_farol(),
        "tm_expositores": _expositores_farol(),
    })
    return p


def test_T0025_pacote_os_5_farois_aceitos_e_perfis_RN_GER_014(admin, usu):
    assert postar(admin, _pacote_t25()).status_code == 200
    # Diretor: 200 no Resumo, 403 nas abas de tabela dos 5 faróis (RN-GER-014)
    diretor = usu("diretor")
    for rid, aba in (("farol_pv", "hoje"), ("farol_vc", "hoje"), ("farol_pl", "hoje"),
                     ("vc_champions", "vendedores"), ("tm_expositores", "expositores")):
        assert diretor.get(f"/farol/{rid}").status_code == 200, rid
        assert diretor.get(f"/farol/{rid}?aba={aba}").status_code == 403, rid
    # Cada perfil de área vê só os seus
    assert usu("pre_venda").get("/farol/farol_pv?aba=hoje").status_code == 200
    assert usu("pre_venda").get("/farol/farol_vc").status_code == 403
    assert usu("pre_venda").get("/farol/tm_expositores").status_code == 403
    assert usu("vendas").get("/farol/farol_vc?aba=hoje").status_code == 200
    assert usu("vendas").get("/farol/vc_champions?aba=vendedores").status_code == 200
    assert usu("vendas").get("/farol/farol_pv").status_code == 403
    assert usu("vendas").get("/farol/tm_expositores").status_code == 403
    assert usu("pos_venda").get("/farol/farol_pl?aba=hoje").status_code == 200
    assert usu("pos_venda").get("/farol/vc_champions").status_code == 403
    assert usu("gerente").get("/farol/tm_expositores?aba=expositores").status_code == 200


def test_RN_GER_015_total_a_pagar_restrito_html_busca_excel_pdf_e_resumo(admin, usu):
    assert postar(admin, _pacote_t25()).status_code == 200
    vendas = usu("vendas")
    gerente = usu("gerente")
    diretor = usu("diretor")

    # 1. Resumo: diretor, gerente e admin veem "Total a pagar (pontos)" (9.876); vendas NÃO vê
    for c in (admin, gerente, diretor):
        h_res = c.get("/farol/vc_champions").text
        assert "Total a pagar (pontos)" in h_res and "9.876" in h_res
    h_res_v = vendas.get("/farol/vc_champions").text
    assert "Total a pagar" not in h_res_v and "9.876" not in h_res_v

    # 2. Abas Vendedores e Supervisores: vendas não vê coluna, cartão, total, busca, Excel nem PDF
    for aba, segredo in (("vendedores", "6543"), ("supervisores", "3333")):
        h_v = vendas.get(f"/farol/vc_champions?aba={aba}").text
        assert "TOTAL A PAGAR" not in h_v
        assert "Total a pagar" not in h_v
        assert segredo not in h_v.replace(".", "")
        # PTS, PTS VÁLIDOS e PTS RELÂMPAGO continuam visíveis (P4 A)
        assert "PTS VÁLIDOS" in h_v and "PTS RELÂMPAGO" in h_v
        # Busca pelo número do TOTAL A PAGAR não encontra a linha para vendas
        h_busca = vendas.get(f"/farol/vc_champions?aba={aba}&busca={segredo}").text
        assert "Vendedor Alfa" not in h_busca and "Sup Um" not in h_busca
        # Excel para vendas não traz TOTAL A PAGAR
        rx = vendas.get(f"/farol/vc_champions/exportar?aba={aba}&formato=xlsx")
        assert rx.status_code == 200
        with zipfile.ZipFile(io.BytesIO(rx.content)) as z:
            xml = "".join(z.read(n).decode("utf-8", "ignore") for n in z.namelist() if n.endswith(".xml"))
        assert "TOTAL A PAGAR" not in xml and segredo not in xml
        # PDF para vendas não traz TOTAL A PAGAR
        rp = vendas.get(f"/farol/vc_champions/exportar?aba={aba}&formato=pdf")
        assert rp.status_code == 200
        assert b"TOTAL A PAGAR" not in rp.content

        # Admin e gerente veem tudo normalmente
        for c in (admin, gerente):
            h_ok = c.get(f"/farol/vc_champions?aba={aba}").text
            assert "TOTAL A PAGAR" in h_ok and "Total a pagar" in h_ok
            rx_ok = c.get(f"/farol/vc_champions/exportar?aba={aba}&formato=xlsx")
            with zipfile.ZipFile(io.BytesIO(rx_ok.content)) as z:
                xml_ok = "".join(z.read(n).decode("utf-8", "ignore") for n in z.namelist() if n.endswith(".xml"))
            assert "TOTAL A PAGAR" in xml_ok


def test_T0025_edicao_ddr_e_novo_expositor_so_admin(admin, usu, amb):
    assert postar(admin, _pacote_t25()).status_code == 200
    # Só admin edita DDR e Expositores
    assert usu("pre_venda").get("/farol/farol_pv/editar?tab=Hoje&chave=2026-10|Juliana|5").status_code == 403
    assert usu("gerente").get("/farol/tm_expositores/editar?tab=Expositores&novo=1").status_code == 403
    # Admin abre e salva edição de DDR
    url_ed = "/farol/farol_pv/editar?tab=Hoje&chave=2026-10%7CJuliana%7C5"
    r_g = admin.get(url_ed)
    assert r_g.status_code == 200
    r_p = admin.post("/farol/farol_pv/editar", data={
        "csrf": token_form(admin, url_ed), "tab": "Hoje", "chave": "2026-10|Juliana|5",
        "c_status": "ENTREGUE", "c_motivo": "",
    }, follow_redirects=False)
    assert r_p.status_code == 303
    # Admin cria Novo expositor (chave NOVO-xxxxxxxx)
    url_nv = "/farol/tm_expositores/editar?tab=Expositores&novo=1"
    r_ng = admin.get(url_nv)
    assert r_ng.status_code == 200 and "Novo expositor" in r_ng.text
    r_np = admin.post("/farol/tm_expositores/editar", data={
        "csrf": token_form(admin, url_nv), "tab": "Expositores", "novo": "1",
        "c_status": "Solicitado", "c_data": "24/11/2026", "c_cliente": "C002 - LOJA BETA",
        "c_descricao": "EXPOSITOR PECAS", "c_qtd": "2", "c_uf": "PA", "c_observacoes": "Urgente",
    }, follow_redirects=False)
    assert r_np.status_code == 303
    itens = [json.loads(x) for a in sorted((amb / "edicoes").glob("EDICOES_WEB_*.jsonl"))
             for x in a.read_text(encoding="utf-8").splitlines() if x.strip()]
    assert any(i["modulo"] == "farol" and i["valores"] == {"status": "ENTREGUE"} for i in itens)
    nv_reg = next(i for i in itens if i["modulo"] == "expositores")
    assert nv_reg["novo"] is True and edicoes.RE_CHAVE_NOVA.match(nv_reg["chave"])


def test_RN_GER_016_parametros_campanhas_so_admin_validacao_e_fila(admin, usu, amb):
    assert postar(admin, _pacote_t25()).status_code == 200
    # Botão "Parâmetros das campanhas" no rodapé só para admin
    h_adm = admin.get("/farol/vc_champions").text
    assert "/farol/vc_champions/parametros" in h_adm
    assert "/farol/vc_champions/parametros" not in usu("vendas").get("/farol/vc_champions").text
    assert "/farol/vc_champions/parametros" not in usu("gerente").get("/farol/vc_champions").text
    # 403 para não-admin
    for p in ("gerente", "diretor", "vendas", "analista"):
        assert usu(p).get("/farol/vc_champions/parametros").status_code == 403, p
    # Admin abre as 6 seções
    r = admin.get("/farol/vc_champions/parametros")
    assert r.status_code == 200
    for rot in edicoes.PARAMETROS_ROTULOS.values():
        assert rot in r.text
    # Listas de apoio aparecem na seção jogos
    rj = admin.get("/farol/vc_champions/parametros?secao=jogos")
    assert rj.status_code == 200 and "Vendedor Alfa" in rj.text and "2026-11-02" in rj.text

    # Rejeita seção > 32 KB (400)
    csrf = token_form(admin, "/farol/vc_champions/parametros?secao=fora")
    r_big = admin.post("/farol/vc_champions/parametros", data={
        "csrf": csrf, "secao": "fora", "valor_json": json.dumps(["A" * 40] * 1000),
    })
    assert r_big.status_code == 400 and "32 KB" in r_big.text

    # Rejeita texto com e-mail (400 + frase do contrato §10.9.1)
    r_pii = admin.post("/farol/vc_champions/parametros", data={
        "csrf": csrf, "secao": "fora", "valor_json": json.dumps(["teste@exemplo.com"]),
    })
    assert r_pii.status_code == 400 and "sem CPF, CNPJ, telefone ou e-mail." in r_pii.text

    # Salva alteração válida na seção pontos (trava_pct 80 -> 85) e verifica fila
    csrf_p = token_form(admin, "/farol/vc_champions/parametros?secao=pontos")
    pontos_novo = json.loads(json.dumps(_parametros_edicao_ficticio()["secoes"][0]["valor"]))
    pontos_novo["trava_pct"] = 85.0
    r_ok = admin.post("/farol/vc_champions/parametros", data={
        "csrf": csrf_p, "secao": "pontos", "valor_json": json.dumps(pontos_novo),
    }, follow_redirects=False)
    assert r_ok.status_code == 303
    itens = [json.loads(x) for a in sorted((amb / "edicoes").glob("EDICOES_WEB_*.jsonl"))
             for x in a.read_text(encoding="utf-8").splitlines() if x.strip()]
    reg = next(i for i in itens if i["modulo"] == "champions")
    assert reg["rid"] == "vc_champions" and reg["tabela"] == "Parâmetros das campanhas"
    assert reg["chave"] == "pontos"
    assert json.loads(reg["valores"]["valor"])["trava_pct"] == 85.0
    assert reg["antes"]["sha"] == _parametros_edicao_ficticio()["secoes"][0]["sha"]
    assert "valor" in reg["antes"]


def test_T0025_parametros_edicao_recusado_fora_de_vc_champions(admin):
    p = _pacote_t25()
    p["relatorios"]["farol_pv"]["parametros_edicao"] = _parametros_edicao_ficticio()
    r = postar(admin, p)
    assert r.status_code == 422
    assert "vc_champions" in str(r.json()) or "Campanhas" in str(r.json())
    assert tabelas.RESTRITAS[("vc_champions", "Vendedores")]["TOTAL A PAGAR"] == ("admin", "gerente", "diretor")
