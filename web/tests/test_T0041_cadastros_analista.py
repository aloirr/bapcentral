"""T-0041 (§10.17): Cadastros do Analista na web em modo SOMENTE LEITURA (6 abas sanitizadas sem PII)."""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from conftest import entrar, pacote_ficticio, postar, token_form

from app import cadastros_analista


@pytest.fixture
def usu(admin):
    cache = {"admin": admin}

    def _de(perfil: str):
        if perfil not in cache:
            login = "t41." + perfil.replace("_", "")
            senha = "senha-t41-forte-1"
            r = admin.post("/usuarios", data={"csrf": token_form(admin, "/usuarios"), "acao": "criar",
                                              "login": login, "perfil": perfil, "senha": senha})
            assert r.status_code == 200
            c = TestClient(admin.app, base_url="https://testserver")
            assert entrar(c, login, senha).status_code == 303
            c.post("/senha", data={"csrf": token_form(c, "/senha"), "atual": senha,
                                   "nova": "senha-t41-forte-2", "confirma": "senha-t41-forte-2"},
                   follow_redirects=False)
            cache[perfil] = c
        return cache[perfil]

    yield _de
    for k, c in cache.items():
        if k != "admin":
            c.close()


def _pacote_com_cadastros() -> dict:
    p = pacote_ficticio()
    p["relatorios"]["cadastros_analista"] = {
        "titulo": "Cadastros do Analista",
        "alterado_em": "2026-12-06T09:00:00-04:00",
        "secoes": [
            {"secao": "planner", "rotulo": "Planner", "arquivo": "planner_config.json",
             "sha": "0123456789abcdef", "resumo": "22 dias úteis", "valor": {"du_mes": 22, "feriados": 1}},
            {"secao": "transportadoras", "rotulo": "Transportadoras", "arquivo": "transportadoras_config.json",
             "sha": "fedcba9876543210", "resumo": "2 transportadoras",
             "valor": [{"nome": "TRANS FICTICIA", "uf": "AM", "pct": 3.5, "telefone": "92 99999-8888",
                        "obs": "contato joao@empresa.com"}]},
        ],
    }
    return p


def test_T0041_acesso_por_perfil_e_somente_leitura(admin, usu):
    assert postar(admin, _pacote_com_cadastros()).status_code == 200
    for perfil in ("admin", "gerente", "diretor", "analista"):
        r = usu(perfil).get("/cadastros-analista")
        assert r.status_code == 200, perfil
        assert "Somente leitura" in r.text
        assert "Cadastros do Analista" in r.text
        for _sid, rot, _desc in cadastros_analista.SECOES:
            assert rot in r.text
        assert "no-store" in r.headers.get("cache-control", "")
        assert "noindex" in r.headers.get("x-robots-tag", "")
    for perfil in ("vendas", "pos_venda", "pre_venda", "trade"):
        assert usu(perfil).get("/cadastros-analista").status_code == 403, perfil
    # Diretriz 06/12/2026: nenhuma rota POST de escrita ativa para T-0042
    assert admin.post("/cadastros-analista/planner").status_code in (404, 405)


def test_T0041_sanitizacao_pii_em_cadastros(admin):
    assert postar(admin, _pacote_com_cadastros()).status_code == 200
    r = admin.get("/cadastros-analista?secao=transportadoras")
    assert r.status_code == 200
    assert "TRANS FICTICIA" in r.text
    assert "99999-8888" not in r.text
    assert "joao@empresa.com" not in r.text
    assert "[removido]" in r.text
