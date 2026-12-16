"""T-0089 (RN-ROT-005): Calendário visual do Farol Roteirização, Cadastros sem JSON cru e BAP Planner Web."""
from __future__ import annotations

import json
import os
import stat
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from conftest import entrar, pacote_ficticio, postar, token_form
from lote2_fixture import pacote_lote2
from app import planner_web, render


@pytest.fixture
def usu_t89(admin):
    cache = {"admin": admin}

    def _de(perfil: str):
        if perfil not in cache:
            login = "t89." + perfil.replace("_", "")
            senha = "senha-t89-forte-1"
            r = admin.post(
                "/usuarios",
                data={"csrf": token_form(admin, "/usuarios"), "acao": "criar", "login": login, "perfil": perfil, "senha": senha},
            )
            assert r.status_code == 200
            c = TestClient(admin.app, base_url="https://testserver")
            assert entrar(c, login, senha).status_code == 303
            c.post(
                "/senha",
                data={"csrf": token_form(c, "/senha"), "atual": senha, "nova": "senha-t89-forte-2", "confirma": "senha-t89-forte-2"},
                follow_redirects=False,
            )
            cache[perfil] = c
        return cache[perfil]

    yield _de
    for k, c in cache.items():
        if k != "admin":
            c.close()


def _pacote_t89() -> dict:
    p = pacote_lote2()
    p["relatorios"]["cadastros_analista"] = {
        "titulo": "Cadastros do Analista",
        "alterado_em": "2026-12-15T06:35:00-04:00",
        "secoes": [
            {
                "secao": "planner",
                "rotulo": "Planner",
                "arquivo": "planner_config.json",
                "sha": "0123456789abcdef",
                "resumo": "Mês 2026-12 · 1 feriado · 18 zonas",
                "valor": {
                    "versao": 1,
                    "mes": "2026-12",
                    "feriados": ["2026-12-25"],
                    "parametros": {
                        "curva_s": 10000.0,
                        "curva_a": 5000.0,
                        "curva_b": 2000.0,
                        "curva_c": 1000.0,
                        "meses_curva": 3,
                        "dias_comprante": 90,
                        "churn_30": 30,
                        "churn_60": 60,
                        "churn_90": 90,
                        "inativo": 120,
                        "visitas_por_dia": 12,
                        "visitas_sexta": 10,
                        "excedentes_no_sabado": True,
                        "dias_cidade_base": 2,
                        "raio_base_km": 30,
                        "top_semanal": 10,
                        "raio_capital_km": 50,
                        "jornada_inicio": "08:00",
                        "jornada_fim": "18:00",
                        "jornada_fim_sexta": "17:00",
                        "jornada_liquida": "08h00",
                        "jornada_almoco_max": "01h30",
                    },
                    "rota_cidade": {
                        "000034": {
                            "2026-12-01": ["PA|BELÉM"],
                            "2026-12-03": ["PA|CASTANHAL"],
                        }
                    },
                    "total_zonas": 18,
                    "total_areas": 1091,
                    "total_rotas_fixas": 4,
                },
            }
        ],
    }
    return p


def test_RN_ROT_005_calendario_farol_grade_visual_e_modo_lista(admin):
    assert postar(admin, _pacote_t89()).status_code == 200
    r = admin.get("/farol/vc_planner?aba=calendario")
    assert r.status_code == 200
    assert "data-cal-farol" in r.text
    assert "SEMANA 1" in r.text
    assert "farol-cal-dados" in r.text
    assert "Editar no BAP Planner" in r.text

    r_lista = admin.get("/farol/vc_planner?aba=calendario&vis=lista")
    assert r_lista.status_code == 200
    assert "data-cal-farol" not in r_lista.text
    assert "tab-dados" in r_lista.text


def test_RN_ROT_005_cadastros_analista_sem_json_cru(admin):
    assert postar(admin, _pacote_t89()).status_code == 200
    r = admin.get("/cadastros-analista?secao=planner")
    assert r.status_code == 200
    assert "Curva S" in r.text
    assert "R$ 10.000,00" in r.text
    assert "Agenda de cidades cadastrada" in r.text
    assert "Abrir BAP Planner" in r.text
    assert '{"curva_s"' not in r.text
    assert "<pre" not in r.text


def test_RN_ROT_005_planner_web_acesso_edicao_e_fila_pc(admin, usu_t89, tmp_path):
    assert postar(admin, _pacote_t89()).status_code == 200

    # Perfis permitidos em leitura
    for p in ("admin", "gerente", "diretor", "analista"):
        r = usu_t89(p).get("/planner")
        assert r.status_code == 200, p
        assert "BAP Planner" in r.text
        assert "no-store" in r.headers.get("cache-control", "")
        assert "noindex" in r.headers.get("x-robots-tag", "")

    # Perfis bloqueados
    for p in ("vendas", "pos_venda", "pre_venda", "trade"):
        assert usu_t89(p).get("/planner").status_code == 403, p

    # Diretor só lê (POST bloqueado com 403)
    assert usu_t89("diretor").post("/planner/salvar", json={"mes": "2026-12"}).status_code == 403

    # Sem CSRF bloqueia com 403
    assert admin.post("/planner/salvar", json={"mes": "2026-12"}).status_code == 403

    # Captura CSRF da própria página /planner
    html = admin.get("/planner").text
    marker = 'id="pl-meta">'
    i0 = html.index(marker) + len(marker)
    i1 = html.index("</script>", i0)
    csrf_tok = json.loads(html[i0:i1])["csrf"]

    payload = {
        "mes": "2026-12",
        "parametros": {"curva_s": "12.500,00", "visitas_por_dia": 14, "visitas_sexta": 11, "excedentes_no_sabado": True},
        "feriados": [
            {"data": "2026-12-25", "desc": "Natal"},
            {"data": "2026-12-08", "desc": "Contato 92 99999-8888"},
        ],
        "rota_cidade": {"000034": {"2026-12-07": ["PA|CASTANHAL", "PA|SANTA IZABEL"]}},
        "zonas": [{"nome": "Z-01 · Norte", "vendedor": "Vendedor 01", "uf": "PA", "teto": 14, "cidades": "Belém, Castanhal"}],
        "rotas_fixas": [{"cliente": "Auto Peças Exemplo 01", "cidade": "Castanhal", "vendedor": "Vendedor 01", "dia_fixo": "Terça-feira", "frequencia": "Semanal"}],
    }
    rs = admin.post("/planner/salvar", headers={"X-CSRF-Token": csrf_tok}, json=payload)
    assert rs.status_code == 200
    body = rs.json()
    assert body["ok"] is True
    rev_id = body["id"]

    # Verifica permissão 0600 do arquivo gravado
    dados_dir = Path(os.environ["BAP_WEB_DADOS"])
    st_est = stat.S_IMODE((dados_dir / planner_web.ARQ_ESTADO).stat().st_mode)
    st_pend = stat.S_IMODE((dados_dir / planner_web.ARQ_PENDENTES).stat().st_mode)
    assert st_est == 0o600
    assert st_pend == 0o600

    # API do robô: exige BAP_WEB_TOKEN
    assert admin.get("/api/planner/pendentes").status_code == 401
    hdr_robo = {"Authorization": f"Bearer {os.environ['BAP_WEB_TOKEN']}"}
    rp = admin.get("/api/planner/pendentes", headers=hdr_robo)
    assert rp.status_code == 200
    pend_json = rp.json()
    assert pend_json["qtd"] == 1
    alt = pend_json["pendentes"][0]["alteracoes"]
    assert alt["parametros"]["curva_s"] == 12500.0
    assert alt["parametros"]["visitas_por_dia"] == 14
    # Anti-PII: descrição com telefone foi limpa
    fer_08 = next(f for f in alt["feriados"] if f["data"] == "2026-12-08")
    assert "99999-8888" not in fer_08["desc"]

    # Confirmação pelo PC esvazia a fila
    rc = admin.post("/api/planner/confirmar", headers=hdr_robo, json={"id": rev_id, "ok": True, "detalhe": "Aplicado com backup"})
    assert rc.status_code == 200
    assert rc.json()["status"] == "aplicado"
    assert admin.get("/api/planner/pendentes", headers=hdr_robo).json()["qtd"] == 0


def test_RN_ROT_005_menu_lateral_e_trilha_planner():
    nav = render.menu_lateral("admin", {"vc_planner": {}}, "planner", painel=True, admin=True)
    vendas = next(g for g in nav if g["nome"] == "Vendas")
    nomes = [i["nome"] for i in vendas["itens"]]
    assert "BAP Planner" in nomes
    assert nomes == sorted(nomes, key=render.chave_ptbr)
    trilha = render.trilha_da_pagina(nav, "/planner")
    assert [t["rotulo"] for t in trilha] == ["Início", "Vendas", "BAP Planner"]


def test_RN_ROT_005_seguranca_xss_mes_invalido_limites_e_bordas(admin, tmp_path):
    assert postar(admin, _pacote_t89()).status_code == 200
    r_tela = admin.get("/planner")
    assert r_tela.status_code == 200
    import re as _re
    m_meta = _re.search(r'id="pl-meta">(.*?)</script>', r_tela.text)
    assert m_meta
    csrf = json.loads(m_meta.group(1))["csrf"]

    # 1. Payload com tentativa de fechamento </script> e mês inválido 2026-99 + feriados vazios
    r_save = admin.post(
        "/planner/salvar",
        headers={"X-CSRF-Token": csrf},
        json={
            "mes": "2026-99",
            "parametros": {"visitas_por_dia": 11},
            "feriados": [],
            "rota_cidade": {},
            "zonas": [{"codigo": "Z1", "nome": "Zona </script><script>alert(1)</script>", "vendedor": "Equipe A", "uf": "PA", "teto": 11}],
            "rotas_fixas": [],
        },
    )
    assert r_save.status_code == 200 and r_save.json()["ok"] is True

    # /planner não pode conter </script><script> cru no JSON embutido
    r_pl2 = admin.get("/planner")
    assert r_pl2.status_code == 200
    assert "</script><script>" not in r_pl2.text
    assert "\\u003c/script\\u003e" in r_pl2.text

    # Zerar feriados na web deve refletir no Farol Roteirização (não reimportar 2026-12-25 do pacote)
    r_farol = admin.get("/farol/vc_planner?aba=calendario&mes=2026-99")
    assert r_farol.status_code == 200
    assert "</script><script>" not in r_farol.text

    cal_zerado = planner_web.montar_calendario_farol(
        {"colunas": [], "linhas": []},
        [],
        cadastros_pacote=_pacote_t89()["relatorios"]["cadastros_analista"],
        estado_web={"mes": "2026-12", "feriados": [], "parametros": {"visitas_por_dia": 12}},
    )
    cels = [c for s in cal_zerado["semanas"] for c in s["celulas"] if not c.get("fora")]
    assert not any(c["iso"] == "2026-12-25" and c["feriado"] for c in cels)

    # 2. Neutralização XSS também em montar_calendario_farol (detalhes_json)
    cal_xss = planner_web.montar_calendario_farol(
        {
            "colunas": [{"nome": "DATA"}, {"nome": "NOME"}, {"nome": "CIDADE"}],
            "linhas": [["2026-12-10", "Cliente </script><img src=x>", "Belém"]],
        },
        [0],
    )
    assert "</script>" not in cal_xss["detalhes_json"]
    assert "\\u003c/script\\u003e" in cal_xss["detalhes_json"]

    # 3. POST /api/planner/confirmar sem token -> 401
    r_no_tok = admin.post("/api/planner/confirmar", json={"id": "pw-x", "ok": True})
    assert r_no_tok.status_code == 401

    # 4. Payload grande demais -> 413 e JSON inválido -> 400
    r_413 = admin.post(
        "/planner/salvar",
        headers={"X-CSRF-Token": csrf, "Content-Type": "application/json"},
        content=b"{" + b" " * 530_000 + b"}",
    )
    assert r_413.status_code == 413
    r_400 = admin.post(
        "/planner/salvar",
        headers={"X-CSRF-Token": csrf, "Content-Type": "application/json"},
        content=b"{json-quebrado",
    )
    assert r_400.status_code == 400

    # 5. PII vindo na seção planner do pacote cadastros_analista é sanitizado
    pac_pii = {
        "secoes": [{
            "secao": "planner",
            "valor": {
                "mes": "2026-12",
                "telefone": "92999999999",
                "total_zonas": "invalido",
                "feriados": [{"data": "2026-02-31", "desc": "invalido"}, {"data": "2026-12-25", "desc": "Natal"}],
            },
        }]
    }
    est_pii = planner_web.carregar_estado(tmp_path / "isolado_pii", cadastros_pacote=pac_pii)
    assert est_pii["total_zonas_pc"] == 0
    assert [f["data"] for f in est_pii["feriados"]] == ["2026-12-25"]

