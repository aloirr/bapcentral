"""T-0073 — Testes da tela Orçamento 2027 · BAP DISTRIBUIÇÃO (menu Diretoria › Orçamento 2027, /orcamento-2027).

Valida RN-DIR-001 (19 contas APR + 4 rubricas Trade & Marketing, 5 macroblocos, 4 KPIs na faixa,
% sobre Receita Líquida do pacote sem mexer em bap_dados.VERSAO=27, persistência atômica das travas
em JSON próprio da diretoria, cenários e CSV) e RBAC estrito (somente admin).
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from conftest import token_form

from app import VERSAO, orcamento_2027, render

CSS = Path(__file__).resolve().parents[1] / "app" / "static" / "estilo.css"


# ------------------------------------------------------------------ 1. Regras puras (RN-DIR-001)
def test_RN_DIR_001_base_oficial_19_contas_apr_e_4_trade_mkt():
    assert len(orcamento_2027.CONTAS_APR) == 19
    assert len(orcamento_2027.CONTAS_TRADE_MKT) == 4
    assert len(orcamento_2027.TODAS_CONTAS) == 23
    assert len(orcamento_2027.MACROBLOCOS) == 5

    assert sum(c.realizado_2026 for c in orcamento_2027.CONTAS_APR) == 2_887_650
    assert sum(c.apr_2027 for c in orcamento_2027.CONTAS_APR) == 2_250_751
    assert orcamento_2027.ORCADO_2026_REF_APR == 4_697_861

    # Nomes obrigatórios das 4 rubricas complementares de Trade e Marketing
    nomes_tm = {c.conta for c in orcamento_2027.CONTAS_TRADE_MKT}
    assert nomes_tm == {
        "TRADE PDV E EXPOSITORES BAP AUTOPARTS",
        "VERBA COOPERADA / BONIFICAÇÃO",
        "MARKETING, CATÁLOGO E OFICINAS",
        "BRINDES PROMOCIONAIS",
    }
    assert abs(sum(orcamento_2027.RATEIO_TRADE_MKT.values()) - 1.0) < 1e-9


def test_RN_DIR_001_realocacao_recomendada_neutra_no_teto_apr():
    assert sum(orcamento_2027.AJUSTES_REALOCACAO_RECOMENDADA.values()) == 0
    d = orcamento_2027.montar_orcamento(orcamento_2027.travas_padrao("realocacao_recomendada"))
    assert d["totais"]["apr_2027"] == 2_250_751
    assert d["totais"]["plano_2027"] == 2_250_751
    assert d["totais"]["delta_apr"] == 0
    assert d["alerta"]["tom"] == "ok"
    assert len(d["ks_faixa"]) == 4
    assert len(d["macroblocos"]) == 5
    # Trade & MKT financiado em R$ 80.000 e Viagens recompostas para R$ 96.000
    por_cod = {l["codigo"]: l for l in d["linhas"]}
    assert por_cod["viagens"]["plano_2027"] == 96_000
    assert sum(por_cod[c.codigo]["plano_2027"] for c in orcamento_2027.CONTAS_TRADE_MKT) == 80_000


def test_RN_DIR_001_simulacao_20p_16c_ultrapassa_teto_e_gera_alerta():
    d = orcamento_2027.montar_orcamento(orcamento_2027.travas_padrao("simular_20p_16c"))
    assert d["totais"]["delta_apr"] > 0
    assert d["alerta"]["tom"] == "alerta"
    assert "acima do teto APR" in d["alerta"]["titulo"]
    por_cod = {l["codigo"]: l for l in d["linhas"]}
    assert por_cod["alugueis_veiculos"]["plano_2027"] == 16 * 2_132 * 12
    assert por_cod["viagens"]["plano_2027"] == 120_000
    assert sum(por_cod[c.codigo]["plano_2027"] for c in orcamento_2027.CONTAS_TRADE_MKT) == 120_000


def test_RN_DIR_001_receita_liquida_lida_de_vc_painel_serie_res_fat():
    # Série de 10 dias com R$ 100.000/dia -> anualizada = R$ 36.500.000
    serie = {
        "de": "2026-11-01",
        "ate": "2026-11-10",
        "ufs": ["AM", "PA"],
        "indicadores": {
            "res.fat": {
                "tipo": "soma",
                "linhas": [[i, 0, 100_000.0] for i in range(10)],
            }
        },
    }
    valor, origem = orcamento_2027.extrair_receita_liquida_anual(serie)
    assert abs(valor - 36_500_000.0) < 1.0
    assert "Faturado líquido" in origem

    d = orcamento_2027.montar_orcamento(orcamento_2027.travas_padrao("original_apr"), serie=serie)
    esperado_pct = 2_250_751 / 36_500_000.0 * 100.0
    assert abs(d["receita_liquida"]["pct_plano"] - esperado_pct) < 1e-4


def test_RN_DIR_001_bap_dados_versao_permanece_27():
    raiz = Path(__file__).resolve().parents[2]
    bap_dados_txt = (raiz / "bap_dados.py").read_text(encoding="utf-8")
    assert re.search(r"^VERSAO\s*=\s*27\b", bap_dados_txt, re.M)


def test_RN_DIR_001_persistencia_atomica_travas_diretoria(tmp_path):
    salvo = orcamento_2027.salvar_travas(
        tmp_path,
        {
            "cenario": "personalizado",
            "headcount_equipe": 22,
            "frota_carros": 15,
            "custo_carro_mes": 2_400,
            "verba_viagens_ano": 110_000,
            "verba_trade_mkt": 95_000,
            "trava_teto_apr": False,
            "observacao_pauta": "Expansão AM/PA",
        },
        login="admin.teste",
    )
    arq = tmp_path / orcamento_2027.ARQUIVO_TRAVAS
    assert arq.is_file()
    lido = json.loads(arq.read_text(encoding="utf-8"))
    assert lido["headcount_equipe"] == 22
    assert lido["frota_carros"] == 15
    assert lido["verba_trade_mkt"] == 95_000
    assert lido["atualizado_por"] == "admin.teste"
    assert lido["atualizado_em"] == salvo["atualizado_em"]
    assert orcamento_2027.carregar_travas(tmp_path)["headcount_equipe"] == 22


# ------------------------------------------------------------------ 2. RBAC, rotas, CSRF, CSV e menu
def _cliente_perfil(admin, perfil: str):
    from fastapi.testclient import TestClient
    from conftest import entrar
    from app.main import criar_app

    login = f"u.{perfil}.t73"
    senha_ini = "Senha@2027!ini"
    senha_fim = "Senha@2027!fim"
    r = admin.post(
        "/usuarios",
        data={
            "csrf": token_form(admin, "/usuarios"),
            "acao": "criar",
            "login": login,
            "nome": f"Teste {perfil}",
            "perfil": perfil,
            "senha": senha_ini,
        },
        follow_redirects=False,
    )
    assert r.status_code in (200, 303), r.text
    c = TestClient(criar_app(), base_url="https://testserver")
    assert entrar(c, login, senha_ini).status_code == 303
    r_troca = c.post(
        "/senha",
        data={"atual": senha_ini, "nova": senha_fim, "confirma": senha_fim, "csrf": token_form(c, "/senha")},
        follow_redirects=False,
    )
    assert r_troca.status_code == 303
    return c


def test_T0073_rota_restrita_a_admin_e_menu_diretoria(admin):
    # Admin vê o menu Diretoria › Orçamento 2027 e acessa 200
    r_admin = admin.get("/orcamento-2027")
    assert r_admin.status_code == 200
    html = r_admin.text
    assert "Orçamento 2027 · BAP DISTRIBUIÇÃO" in html
    assert "Diretoria" in html
    assert "Aplicar realocação recomendada" in html
    assert "Original APR (sem ajuste)" in html
    assert "Simular 20p + 16 carros" in html
    assert 'id="orc-editor" aria-labelledby="orc-editor-titulo"' in html
    assert 'form="f-orc-travas"' in html and 'id="f-orc-travas"' in html
    assert "Exportar CSV" in html
    assert "Copiar pauta p/ APR" in html
    assert "TRADE PDV E EXPOSITORES BAP AUTOPARTS" in html
    assert "R$ 2.250.751" in html
    assert "R$ 2.887.650" in html

    # Demais perfis recebem 403 em GET, POST e CSV e não veem o link no menu
    for perfil in ("diretor", "gerente", "analista", "vendas", "pre_venda", "pos_venda", "trade"):
        with _cliente_perfil(admin, perfil) as c:
            assert c.get("/orcamento-2027").status_code == 403, perfil
            assert c.get("/orcamento-2027/csv").status_code == 403, perfil
            assert c.post("/orcamento-2027/salvar", data={"acao": "original_apr"}).status_code == 403, perfil
        nav = render.menu_lateral(perfil, {}, None, admin=False)
        assert "Diretoria" not in [g["nome"] for g in nav], perfil


def test_T0073_post_cenarios_travas_csrf_e_csv(admin, amb):
    # Sem CSRF -> 403
    assert admin.post("/orcamento-2027/salvar", data={"acao": "realocacao_recomendada"}).status_code == 403

    csrf = token_form(admin, "/orcamento-2027")
    r1 = admin.post(
        "/orcamento-2027/salvar",
        data={"csrf": csrf, "acao": "realocacao_recomendada"},
        follow_redirects=True,
    )
    assert r1.status_code == 200
    assert "Realocação recomendada" in r1.text
    assert (amb / orcamento_2027.ARQUIVO_TRAVAS).is_file()

    # Simular 20p + 16 carros
    csrf = token_form(admin, "/orcamento-2027")
    r2 = admin.post(
        "/orcamento-2027/salvar",
        data={"csrf": csrf, "acao": "simular_20p_16c"},
        follow_redirects=True,
    )
    assert r2.status_code == 200
    assert "acima do teto APR" in r2.text

    # Salvar travas personalizadas
    csrf = token_form(admin, "/orcamento-2027")
    r3 = admin.post(
        "/orcamento-2027/salvar",
        data={
            "csrf": csrf,
            "acao": "salvar_travas",
            "headcount_equipe": "19",
            "frota_carros": "14",
            "custo_carro_mes": "2200",
            "verba_viagens_ano": "90000",
            "verba_trade_mkt": "75000",
            "receita_liquida_alvo": "24000000",
            "observacao_pauta": "Ajuste Q1",
            "trava_teto_apr": "1",
        },
        follow_redirects=True,
    )
    assert r3.status_code == 200
    assert "Travas de execução salvas" in r3.text
    assert "R$ 24.000.000" in r3.text

    # Exportar CSV UTF-8 BOM com 23 contas + cabeçalho + TOTAL = 25 linhas
    r_csv = admin.get("/orcamento-2027/csv")
    assert r_csv.status_code == 200
    assert r_csv.content.startswith(b"\xef\xbb\xbf")
    linhas_csv = r_csv.content.decode("utf-8-sig").strip().splitlines()
    assert len(linhas_csv) == 25
    assert "TRADE PDV E EXPOSITORES BAP AUTOPARTS" in r_csv.text
    assert "BAP DISTRIBUIÇÃO;TOTAL;23 contas" in r_csv.text


# ------------------------------------------------------------------ 3. Segurança, validações, tokens CSS e versão
def test_RN_DIR_001_bloqueio_pii_trava_teto_e_int_lim(admin, amb):
    # _int_lim não multiplica float nem decimal com ponto
    assert orcamento_2027._int_lim(2132.0, 1000, 800, 10000) == 2132
    assert orcamento_2027._int_lim("2132.50", 1000, 800, 10000) == 2132
    assert orcamento_2027._int_lim("2.132", 1000, 800, 10000) == 2132
    assert orcamento_2027._int_lim("2.132,60", 1000, 800, 10000) == 2133

    # PII em observacao_pauta é rejeitada sem gravar
    for obs_pii in ("CPF 123.456.789-00", "CNPJ 12.345.678/0001-90", "email teste@exemplo.com", "fone 92 99123-4567"):
        csrf = token_form(admin, "/orcamento-2027")
        r = admin.post(
            "/orcamento-2027/salvar",
            data={
                "csrf": csrf,
                "acao": "salvar_travas",
                "headcount_equipe": "18",
                "frota_carros": "12",
                "custo_carro_mes": "2132",
                "verba_viagens_ano": "48000",
                "verba_trade_mkt": "0",
                "observacao_pauta": obs_pii,
                "trava_teto_apr": "1",
            },
            follow_redirects=True,
        )
        assert r.status_code == 200
        assert "dado pessoal" in r.text.lower()
        assert not (amb / orcamento_2027.ARQUIVO_TRAVAS).exists()

    # sanitizar_travas limpa PII em defesa em profundidade
    assert orcamento_2027.sanitizar_travas({"observacao_pauta": "CPF 123.456.789-00"})["observacao_pauta"] == ""

    # trava_teto_apr=True exige justificativa quando ultrapassa o teto APR
    csrf = token_form(admin, "/orcamento-2027")
    r_estouro = admin.post(
        "/orcamento-2027/salvar",
        data={
            "csrf": csrf,
            "acao": "salvar_travas",
            "headcount_equipe": "22",
            "frota_carros": "16",
            "custo_carro_mes": "2132",
            "verba_viagens_ano": "120000",
            "verba_trade_mkt": "100000",
            "observacao_pauta": "",
            "trava_teto_apr": "1",
        },
        follow_redirects=True,
    )
    assert r_estouro.status_code == 200
    assert "justificativa" in r_estouro.text.lower()
    assert not (amb / orcamento_2027.ARQUIVO_TRAVAS).exists()

    # Com justificativa válida, grava com permissão 0600
    csrf = token_form(admin, "/orcamento-2027")
    r_ok = admin.post(
        "/orcamento-2027/salvar",
        data={
            "csrf": csrf,
            "acao": "salvar_travas",
            "headcount_equipe": "22",
            "frota_carros": "16",
            "custo_carro_mes": "2132",
            "verba_viagens_ano": "120000",
            "verba_trade_mkt": "100000",
            "observacao_pauta": "Aditivo aprovado para cobertura AM/PA.",
            "trava_teto_apr": "1",
        },
        follow_redirects=True,
    )
    assert r_ok.status_code == 200
    assert "Travas de execução salvas." in r_ok.text
    arq = amb / orcamento_2027.ARQUIVO_TRAVAS
    assert arq.is_file()
    assert (arq.stat().st_mode & 0o777) == 0o600


def test_T0073_css_js_csv_e_versao():
    css = CSS.read_text(encoding="utf-8")
    fora = css[css.index("\n}") + 2:]
    assert not re.findall(r"#[0-9A-Fa-f]{3,8}\b", fora)
    assert "font-weight:800" not in css
    assert not re.search(r"(?<![a-z-])color:var\(--atencao\)", css)
    assert ".orc-grade{display:grid;grid-template-columns:repeat(12,minmax(0,1fr))" in css
    assert ".orc-sr-only" not in css
    js = (CSS.parent / "orcamento_2027.js").read_text(encoding="utf-8")
    assert "innerHTML" not in js
    # CSV sem sinal '+' ou '=' no início de células (proteção Excel)
    d = orcamento_2027.montar_orcamento(orcamento_2027.travas_padrao("original_apr"))
    csv_txt = orcamento_2027.gerar_csv(d).decode("utf-8-sig")
    for linha in csv_txt.splitlines()[1:]:
        for cel in linha.split(";"):
            assert not cel.startswith(("+", "=")), cel
    # Soma exata das 19 contas oficiais da APR (diferença de R$ 1 por arredondamento de centavos na planilha APR)
    assert sum(c.orcado_2026 for c in orcamento_2027.CONTAS_APR) == 4_697_862
    assert abs(sum(c.orcado_2026 for c in orcamento_2027.CONTAS_APR) - orcamento_2027.ORCADO_2026_REF_APR) == 1
    assert VERSAO == "0.29.0"
