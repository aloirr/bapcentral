"""T-0040 (§10.16): Troca de loja de coleta pela web em /dados-robo (só admin), fila e API do robô."""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from conftest import TOKEN, entrar, pacote_ficticio, postar, token_form

from app import dados_robo


@pytest.fixture
def usu(admin):
    cache = {"admin": admin}

    def _de(perfil: str):
        if perfil not in cache:
            login = "t40." + perfil.replace("_", "")
            senha = "senha-t40-forte-1"
            r = admin.post("/usuarios", data={"csrf": token_form(admin, "/usuarios"), "acao": "criar",
                                              "login": login, "perfil": perfil, "senha": senha})
            assert r.status_code == 200
            c = TestClient(admin.app, base_url="https://testserver")
            assert entrar(c, login, senha).status_code == 303
            c.post("/senha", data={"csrf": token_form(c, "/senha"), "atual": senha,
                                   "nova": "senha-t40-forte-2", "confirma": "senha-t40-forte-2"},
                   follow_redirects=False)
            cache[perfil] = c
        return cache[perfil]

    yield _de
    for k, c in cache.items():
        if k != "admin":
            c.close()


def test_T0040_troca_loja_so_admin_e_fluxo_robo(admin, usu):
    assert postar(admin, pacote_ficticio()).status_code == 200
    # Perfis não-admin não veem o formulário e recebem 403 no POST
    for perfil in ("gerente", "diretor"):
        c = usu(perfil)
        h = c.get("/dados-robo").text
        assert "f-loja-coleta" not in h
        r = c.post("/dados-robo/loja-coleta", data={"csrf": token_form(c, "/dados-robo"), "loja": "MANAUS"})
        assert r.status_code == 403

    # Admin consegue enviar pedido de troca e barra PII no motivo
    r_pii = admin.post("/dados-robo/loja-coleta", data={
        "csrf": token_form(admin, "/dados-robo"),
        "loja": "BELÉM",
        "motivo": "Falar com 92 99123-4567",
    }, follow_redirects=True)
    assert r_pii.status_code == 200
    assert "não pode conter CPF" in r_pii.text

    # Pedido válido
    r_ok = admin.post("/dados-robo/loja-coleta", data={
        "csrf": token_form(admin, "/dados-robo"),
        "loja": "BELÉM",
        "motivo": "Ajuste semanal de estoque",
    }, follow_redirects=False)
    assert r_ok.status_code == 303

    # Robô consulta via Bearer token (sem token = 401)
    assert admin.get("/api/robo/loja-coleta").status_code == 401
    fila = admin.get("/api/robo/loja-coleta?desde=0", headers={"Authorization": f"Bearer {TOKEN}"})
    assert fila.status_code == 200
    d = fila.json()
    assert len(d["linhas"]) == 1
    assert d["linhas"][0]["loja"] == "BELÉM"
    assert d["linhas"][0]["status"] == "pendente"

    # Confirmação do robô
    conf = admin.post("/api/robo/loja-coleta/confirmar",
                      headers={"Authorization": f"Bearer {TOKEN}"},
                      json={"epoca": d["epoca"], "resultados": [
                          {"seq": d["linhas"][0]["seq"], "status": "aplicada", "loja_anterior": "MANAUS"}
                      ]})
    assert conf.status_code == 200 and conf.json()["confirmados"] == 1
    h_depois = admin.get("/dados-robo").text
    assert "BELÉM" in h_depois and "aplicada" in h_depois
    assert dados_robo.LOJAS_COLETA[0] == "MANAUS"
