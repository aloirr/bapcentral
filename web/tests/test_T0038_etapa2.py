"""T-0038 Etapa 2 (§10.15.6 e ADR 0007): Exportar RH no Painel Executivo, PDFs sanitizados de
Inadimplência e Rota da Semana, e adaptador opcional HTTP de e-mail com fallback para `/api/envios`."""
from __future__ import annotations

import base64
import io
import zipfile

import pytest
from fastapi.testclient import TestClient
from conftest import TOKEN, entrar, pacote_ficticio, postar, token_form

from app import email_http

PDF_OK = base64.b64encode(b"%PDF-1.4\n% ficticio\n%%EOF\n").decode("ascii")
XLSX_OK = base64.b64encode(b"PK\x03\x04ficticio-xlsx").decode("ascii")


@pytest.fixture
def usu(admin):
    cache = {"admin": admin}

    def _de(perfil: str):
        if perfil not in cache:
            login = "t38e2." + perfil.replace("_", "")
            senha = "senha-t38e2-forte-1"
            r = admin.post("/usuarios", data={"csrf": token_form(admin, "/usuarios"), "acao": "criar",
                                              "login": login, "perfil": perfil, "senha": senha})
            assert r.status_code == 200
            c = TestClient(admin.app, base_url="https://testserver")
            assert entrar(c, login, senha).status_code == 303
            c.post("/senha", data={"csrf": token_form(c, "/senha"), "atual": senha,
                                   "nova": "senha-t38e2-forte-2", "confirma": "senha-t38e2-forte-2"},
                   follow_redirects=False)
            cache[perfil] = c
        return cache[perfil]

    yield _de
    for k, c in cache.items():
        if k != "admin":
            c.close()


def _farol_min(titulo: str) -> dict:
    return {
        "forma": "farol",
        "titulo": titulo,
        "kpis": [{"rotulo": "Total", "valor": "10", "cor": "neutro", "detalhe": ""}],
        "painel": {"blocos": []},
        "avisos": [],
    }


def _pacote_etapa2() -> dict:
    p = pacote_ficticio()
    p["relatorios"]["vc_meta"] = {
        **_farol_min("Farol de Metas Equipe"),
        "rh_export": {"rotulo": "Competência DEZ/26 · resultado até 05/12/2026", "xlsx": XLSX_OK},
        "envio_parcial": {"ultimo": None},
    }
    p["relatorios"]["pl_inadimplencia"] = {
        **_farol_min("Farol de Inadimplência"),
        "pdfs_pessoas": {
            "rotulo": "Inadimplência DEZ/26 · posição 06/12/2026",
            "itens": [{"id": "p01", "rotulo": "Vendedor · FULANO FICTICIO", "pdf": PDF_OK}],
        },
    }
    p["relatorios"]["vc_planner"] = {
        **_farol_min("Farol Roteirização"),
        "pdfs_pessoas": {
            "rotulo": "Rota da semana 07/12 a 11/12",
            "itens": [{"id": "p01", "rotulo": "Vendedor · BELTRANO FICTICIO", "pdf": PDF_OK}],
        },
    }
    return p


def test_RN_GER_001_painel_rh_xlsx_so_admin_e_gerente(admin, usu):
    assert postar(admin, _pacote_etapa2()).status_code == 200
    for perfil in ("admin", "gerente"):
        c = usu(perfil)
        h = c.get("/painel").text
        assert "/painel/rh.xlsx" in h
        r = c.get("/painel/rh.xlsx")
        assert r.status_code == 200
        assert r.content.startswith(b"PK\x03\x04")
        assert "no-store" in r.headers.get("cache-control", "")
        assert "noindex" in r.headers.get("x-robots-tag", "")
    for perfil in ("analista", "diretor", "vendas", "pos_venda", "pre_venda", "trade"):
        c = usu(perfil)
        assert c.get("/painel/rh.xlsx").status_code == 403, perfil
        if perfil in ("analista", "diretor"):
            assert "/painel/rh.xlsx" not in c.get("/painel").text


def test_T0038_etapa2_pdfs_inadimplencia_e_rota_perfis_e_zip(admin, usu):
    assert postar(admin, _pacote_etapa2()).status_code == 200
    # Inadimplência: admin, gerente, analista, pos_venda veem; vendas/diretor/trade = 403
    for perfil in ("admin", "gerente", "analista", "pos_venda"):
        c = usu(perfil)
        r = c.get("/farol/pl_inadimplencia/pdfs")
        assert r.status_code == 200, perfil
        assert "FULANO FICTICIO" in r.text
        rp = c.get("/farol/pl_inadimplencia/pdfs/p01.pdf")
        assert rp.status_code == 200 and rp.content.startswith(b"%PDF")
        rz = c.get("/farol/pl_inadimplencia/pdfs.zip")
        assert rz.status_code == 200
        with zipfile.ZipFile(io.BytesIO(rz.content)) as z:
            assert any(n.endswith("_p01.pdf") for n in z.namelist())
    for perfil in ("vendas", "diretor", "trade"):
        assert usu(perfil).get("/farol/pl_inadimplencia/pdfs").status_code == 403

    # Rota da semana (vc_planner): admin, gerente, analista, vendas veem; pos_venda/diretor/trade = 403
    for perfil in ("admin", "gerente", "analista", "vendas"):
        c = usu(perfil)
        r = c.get("/farol/vc_planner/pdfs")
        assert r.status_code == 200, perfil
        assert "BELTRANO FICTICIO" in r.text
        rp = c.get("/farol/vc_planner/pdfs/p01.pdf")
        assert rp.status_code == 200 and rp.content.startswith(b"%PDF")
    for perfil in ("pos_venda", "diretor", "trade"):
        assert usu(perfil).get("/farol/vc_planner/pdfs").status_code == 403


def test_ADR0007_adaptador_http_opcional_e_fallback_fila_robo(admin, monkeypatch):
    assert postar(admin, _pacote_etapa2()).status_code == 200
    # Sem env vars -> inativo e proíbe Microsoft Graph / HTTP inseguro (regra 9)
    assert not email_http.configurado({})
    assert not email_http.url_valida("http://api.provedor.invalid/send")
    assert not email_http.url_valida("https://graph.microsoft.com/v1.0/me/sendMail")
    assert email_http.url_valida("https://api.provedor.invalid/v1/emails")

    # Provedor configurado, mas falha HTTP -> fallback automático para fila /api/envios
    monkeypatch.setenv("BAP_EMAIL_API_URL", "https://api.provedor.invalid/v1/emails")
    monkeypatch.setenv("BAP_EMAIL_API_KEY", "chave-ficticia-teste")
    monkeypatch.setenv("BAP_EMAIL_REMETENTE", "nao-responder@bap.invalid")
    monkeypatch.setattr(email_http, "enviar_pedido_http", lambda *a, **k: (False, "erro_rede"))

    r = admin.post("/farol/vc_meta/envio", data={"csrf": token_form(admin, "/farol/vc_meta")}, follow_redirects=False)
    assert r.status_code == 303
    fila = admin.get("/api/envios?desde=0", headers={"Authorization": f"Bearer {TOKEN}"}).json()
    assert len(fila["linhas"]) == 1 and fila["linhas"][0]["status"] == "pendente"
