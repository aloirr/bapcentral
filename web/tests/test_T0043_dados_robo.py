"""T-0043: Página 'Dados e robô' — hora de cada fonte (Manaus), última rodada, erros, sem PII e pedido de rodada."""
from __future__ import annotations

import gzip
import hashlib
import json
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient
from conftest import ADMIN, TOKEN, entrar, pacote_ficticio, postar, token_form

from app import VERSAO, dados_robo, pacotes, render

MANAUS = ZoneInfo("America/Manaus")


@pytest.fixture
def usu(admin):
    cache = {"admin": admin}

    def _de(perfil: str):
        if perfil not in cache:
            login = "t43." + perfil.replace("_", "")
            senha = "senha-t43-forte-1"
            r = admin.post("/usuarios", data={"csrf": token_form(admin, "/usuarios"), "acao": "criar",
                                              "login": login, "perfil": perfil, "senha": senha})
            assert r.status_code == 200
            c = TestClient(admin.app, base_url="https://testserver")
            assert entrar(c, login, senha).status_code == 303
            c.post("/senha", data={"csrf": token_form(c, "/senha"), "atual": senha,
                                   "nova": "senha-t43-forte-2", "confirma": "senha-t43-forte-2"},
                   follow_redirects=False)
            cache[perfil] = c
        return cache[perfil]

    yield _de
    for k, c in cache.items():
        if k != "admin":
            c.close()


def _pacote_com_robo(agora: datetime | None = None, *, erros=None, fontes=None, status="ok") -> dict:
    ref = (agora or datetime.now(MANAUS)).astimezone(MANAUS)
    ant = ref - timedelta(hours=30)
    p = pacote_ficticio(gerado_em=ref.isoformat(timespec="seconds"))
    p["robo"] = {
        "rodada_em": ref.isoformat(timespec="seconds"),
        "duracao_s": 38.4,
        "status": status,
        "farois_ok": 18,
        "farois_erro": len(erros or []),
        "fontes": fontes if fontes is not None else [
            {"id": "movimentos", "nome": "Movimentos Protheus", "atualizado_em": ref.isoformat(timespec="seconds"),
             "registros": 12450, "status": "ok", "erro": ""},
            {"id": "titulos", "nome": "Títulos em aberto", "atualizado_em": ant.isoformat(timespec="seconds"),
             "registros": 430, "status": "ok", "erro": ""},
            {"id": "ddr", "nome": "Farol DDR", "atualizado_em": "", "registros": 0, "status": "erro",
             "erro": "Planilha do mês não encontrada"},
        ],
        "erros": erros if erros is not None else [
            {"origem": "farol_pv", "mensagem": "Planilha FAROL_DDR_BAP do mês ausente"},
        ],
    }
    return p


def test_T0043_acesso_por_perfil_e_menu_lateral(admin, usu):
    assert postar(admin, _pacote_com_robo()).status_code == 200
    for perfil in ("gerente", "diretor"):
        c = usu(perfil)
        r = c.get("/dados-robo")
        assert r.status_code == 200, perfil
        assert "Dados e robô" in r.text
        assert "Pedir rodada do robô" not in r.text
    for perfil in ("vendas", "pre_venda", "pos_venda", "analista", "trade"):
        assert usu(perfil).get("/dados-robo").status_code == 403, perfil
    # Admin vê o botão de pedir rodada no rodapé fixo (regra 12: botões embaixo e juntos)
    h = admin.get("/dados-robo").text
    assert 'class="bc3-rodape"' in h
    topo, rodape = h.split('class="bc3-rodape"', 1)
    assert "Atualizar" in rodape and "Pedir rodada do robô" in rodape
    assert "Pedir rodada do robô" not in topo
    # Trilha clicável: Início › Conta › Dados e robô
    assert "Conta" in h and '<span aria-current="page">Dados e robô</span>' in h


def test_T0043_exibe_kpis_fontes_semaforo_manaus_e_erros(admin):
    agora = datetime(2026, 12, 6, 10, 30, 0, tzinfo=MANAUS)
    p = _pacote_com_robo(agora)
    assert postar(admin, p).status_code == 200
    r = admin.get("/dados-robo")
    assert r.status_code == 200
    h = r.text
    assert f"Web {VERSAO}" in h
    assert "Movimentos Protheus" in h and "12.450" in h
    assert "Títulos em aberto" in h and "Atrasada" in h
    assert "Farol DDR" in h and "Planilha do mês não encontrada" in h
    assert "Planilha FAROL_DDR_BAP do mês ausente" in h
    # Horário formatado em dd/mm/aaaa HH:MM (Manaus)
    assert "06/12/2026 10:30" in h


def test_T0043_sanitiza_dado_pessoal_nas_mensagens_do_robo(admin):
    p = _pacote_com_robo(
        erros=[
            {"origem": "robo", "mensagem": "Erro do cliente fulano@empresa.com.br CPF 123.456.789-01"},
            {"origem": "titulos", "mensagem": "Contato (92) 99123-4567 falhou"},
        ],
        fontes=[
            {"id": "movimentos", "nome": "Movimentos", "atualizado_em": "2026-12-06T09:00:00-04:00",
             "registros": 100, "status": "erro", "erro": "CNPJ 12.345.678/0001-99 rejeitado"},
        ],
    )
    assert postar(admin, p).status_code == 200
    h = admin.get("/dados-robo").text
    for pii in ("fulano@empresa.com.br", "123.456.789-01", "99123-4567", "12.345.678/0001-99"):
        assert pii not in h
    assert "mensagem omitida por conter dado sensível" in h


def test_T0043_fallback_sem_bloco_robo_em_pacote_antigo(admin):
    assert postar(admin, pacote_ficticio()).status_code == 200
    r = admin.get("/dados-robo")
    assert r.status_code == 200
    assert "Última rodada (Manaus)" in r.text
    assert "Últimos lotes publicados" in r.text


def test_T0043_envio_por_farol_formato2_persiste_bloco_robo(admin):
    agora = datetime.now(MANAUS).replace(microsecond=0)
    lote = pacotes.nome_arquivo(agora.isoformat(timespec="seconds"))
    corpo_f = pacotes.json_compacto(pacote_ficticio()["relatorios"]["vc_painel"])
    sha = hashlib.sha256(corpo_f).hexdigest()
    r1 = admin.post(
        f"/api/pacote/{lote}/farol/vc_painel",
        content=gzip.compress(corpo_f),
        headers={"Authorization": f"Bearer {TOKEN}", "Content-Type": "application/json",
                 "Content-Encoding": "gzip", "X-BAP-SHA256": sha},
    )
    assert r1.status_code == 200
    fechar = {
        "versao_contrato": 1, "gerado_em": agora.isoformat(timespec="seconds"),
        "ano": agora.year, "mes": agora.month, "farois": {"vc_painel": sha},
        "robo": {
            "rodada_em": agora.isoformat(timespec="seconds"), "duracao_s": 19.2, "status": "ok",
            "fontes": [{"id": "movimentos", "nome": "Movimentos Protheus",
                        "atualizado_em": agora.isoformat(timespec="seconds"),
                        "registros": 980, "status": "ok", "erro": ""}],
            "erros": [],
        },
    }
    r2 = admin.post(f"/api/pacote/{lote}/fechar", json=fechar,
                    headers={"Authorization": f"Bearer {TOKEN}"})
    assert r2.status_code == 200
    h = admin.get("/dados-robo").text
    assert "Movimentos Protheus" in h and "980" in h and "Operando normalmente" in h


def test_T0043_pedir_rodada_so_admin_e_confirmacao_api_robo(admin, usu):
    assert postar(admin, _pacote_com_robo()).status_code == 200
    # Gerente não pode pedir rodada (decisão 5 A: só admin)
    ger = usu("gerente")
    csrf_g = token_form(ger, "/dados-robo")
    assert ger.post("/dados-robo/pedir", data={"csrf": csrf_g}).status_code == 403
    # Admin pede rodada
    csrf_a = token_form(admin, "/dados-robo")
    r = admin.post("/dados-robo/pedir", data={"csrf": csrf_a}, follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"] == "/dados-robo"
    # API do robô sem token -> 401
    assert admin.get("/api/robo/pedido").status_code == 401
    # API do robô com token vê pendente
    cab = {"Authorization": f"Bearer {TOKEN}"}
    p = admin.get("/api/robo/pedido", headers=cab).json()
    assert p["pendente"] is True and p["pedido"]["login"] == ADMIN
    # Robô confirma o pedido
    c = admin.post("/api/robo/pedido/confirmar", json={"id": p["pedido"]["id"]}, headers=cab).json()
    assert c["ok"] is True and c["pendente"] is False
    assert admin.get("/api/robo/pedido", headers=cab).json()["pendente"] is False


def test_T0043_helpers_manaus_e_idade():
    ref = datetime(2026, 12, 6, 12, 0, 0, tzinfo=MANAUS)
    assert dados_robo.fmt_manaus_br("2026-12-06T16:00:00+00:00") == "06/12/2026 12:00"
    assert dados_robo.fmt_idade("2026-12-06T11:45:00-04:00", ref)[0] == "há 15 min"
    assert dados_robo.fmt_idade("2026-12-04T12:00:00-04:00", ref)[0] == "há 2 dia(s)"
    assert render.PERFIS_DADOS_ROBO == ("admin", "gerente", "diretor")


def test_1B09_dados_robo_sem_codigo_interno_de_tarefa(admin):
    """1B-09 (regra 10: zero bastidor): a tela não mostra código de tarefa."""
    import re

    assert postar(admin, pacote_ficticio()).status_code == 200
    h = admin.get("/dados-robo").text
    assert "<h2>Loja de coleta</h2>" in h
    assert not re.search(r"\(?T-\d{4}\)?", h)


def test_1B09_dados_robo_responsivo_tempo_decorrido_390px(admin):
    """1B-09 (V5): em <= 700 px, oculta coluna Tempo decorrido (.u-col-pc) e exibe .u-tempo-mob abaixo da data."""
    from pathlib import Path

    assert postar(admin, _pacote_com_robo()).status_code == 200
    h = admin.get("/dados-robo").text
    assert 'id="dados-robo-tab-wrap"' in h
    assert '<th class="u-col-pc">Tempo decorrido</th>' in h
    assert '<span class="u-tempo-mob">' in h
    assert '<td class="u-col-pc">' in h
    css = (Path(__file__).resolve().parents[1] / "app" / "static" / "estilo.css").read_text(encoding="utf-8")
    bloco_cel = css.split("@media(max-width:700px){")[-1]
    assert ".u-tempo-mob{display:none" in css
    assert ".u-tempo-mob{display:block}" in bloco_cel
    assert "#dados-robo-tab-wrap .tab-dados th,#dados-robo-tab-wrap .tab-dados td{padding:8px 6px;font-size:12px}" in bloco_cel

