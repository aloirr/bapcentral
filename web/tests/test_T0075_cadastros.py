"""T-0075: abertura de listas, edição sobre a origem e ações restritas à aba."""
import re

from conftest import postar
from test_T0025_ddr_campanhas_expositores import _pacote_t25, usu
from edicao_fixture import pacote_editavel
from app import render


def test_RN_GER_014_entrada_na_lista_respeita_perfil(admin, usu):
    assert postar(admin, _pacote_t25()).status_code == 200
    caminho = "/farol/farol_pv?aba=lista"
    menu = admin.get("/painel").text
    assert f'href="{caminho}"' in menu
    assert 'class="tab tab-dados' in admin.get(caminho).text
    restrito = usu("diretor").get(caminho)
    assert restrito.status_code == 200
    assert 'class="tab tab-dados' not in restrito.text


def test_T0075_edicao_com_mesma_chave_e_retorno(admin):
    assert postar(admin, pacote_editavel()).status_code == 200
    lista = admin.get("/farol/pv_pedidos?aba=lista").text
    assert '<dialog class="editor"' in lista
    link = re.search(r'href="(/farol/pv_pedidos/editar[^"]+)"', lista)
    assert link
    form = admin.get(link.group(1).replace("&amp;", "&"))
    assert form.status_code == 200
    assert 'id="f-editar" data-editor=' in form.text
    assert 'name="chave"' in form.text and '<button type="submit">Salvar</button>' in form.text


def test_T0075_usuarios_apenas_um_submit_por_aba(admin):
    html = admin.get("/usuarios").text
    assert 'data-u-submit="farois" hidden disabled' in html
    assert 'data-u-submit="dados">' in html
    assert "Manter senha atual" not in html and "Nova senha (opcional)" not in html


def test_T0075_trilha_cadastros_e_grupo_nao_troca_farol():
    nav = render.menu_lateral("admin", dict.fromkeys(render.FAROIS), "pv_pedidos", admin=True)
    cadastro = render.trilha_da_pagina(nav, "/cadastros-analista")
    assert cadastro == [{"rotulo": "Início", "href": "/"},
                        {"rotulo": "Cadastros do Analista", "href": ""}]
    caminho = "/farol/pv_pedidos"
    assert render.trilha_da_pagina(nav, caminho, "pv_pedidos")[1]["href"].startswith(caminho + "#menu-")
