"""T-0068: padrão ERP/FDV na BAP Central web mantendo 100% as cores e fontes da BAP AUTOPARTS.

Cobre todos os 10 pontos aprovados na simulação visual (1366 px e 390 px):
- Menu lateral único: logo BAP AUTOPARTS clicável para /, Início fixo no topo, grupos e itens em ordem alfabética pt-BR;
- Trilha clicável no topo (todo nível anterior com link; só o atual sem link);
- Zero cor/fonte do Macuxi e zero hex fora de :root;
- MENOS É MAIS (última linha de cartões esticada, alvos >= 44 px) e barra fixa no rodapé (.bc3-rodape);
- Tabela padrão: cada dado na sua coluna, datas dd/mm/aaaa sem quebra a 390 px, última coluna Ações com Editar + Ações ▾;
- Usuários: tabela padrão, filtros no topo, + Novo usuário na barra fixa do rodapé e modais em abas sobre a lista.
"""
from __future__ import annotations

import re
from pathlib import Path

import pytest
from conftest import postar, token_form
from edicao_fixture import pacote_editavel
from farol_fixture import pacote_tres_farois

from app import VERSAO, acesso, marca, render

CSS = Path(__file__).resolve().parents[1] / "app" / "static" / "estilo.css"
BC3_JS = Path(__file__).resolve().parents[1] / "app" / "static" / "bc3.js"
USUARIOS_JS = Path(__file__).resolve().parents[1] / "app" / "static" / "usuarios.js"


# ------------------------------------------------------------------ 1. Menu lateral único (alfabético pt-BR + Início fixo)
def test_T0068_chave_ptbr_normaliza_acentos_e_ordena_pos_antes_de_pre():
    grupos = ["Vendas", "Pré-venda", "Pós-venda", "Trade", "Conta", "Analista Comercial"]
    assert sorted(grupos, key=render.chave_ptbr) == [
        "Analista Comercial", "Conta", "Pós-venda", "Pré-venda", "Trade", "Vendas"
    ]
    itens = ["Usuários", "Trocar senha"]
    assert sorted(itens, key=render.chave_ptbr) == ["Trocar senha", "Usuários"]


def test_T0068_menu_lateral_unico_inicio_fixo_e_ordem_alfabetica_ptbr():
    no_pacote = {rid: {} for rid in render.FAROIS}
    nav = render.menu_lateral("admin", no_pacote, "painel", painel=True, admin=True)
    # Início fixo no topo
    assert nav[0]["nome"] == "Início" and nav[0].get("fixo") is True
    assert nav[0]["itens"][0]["href"] == "/painel" and nav[0]["itens"][0]["nome"] == "Painel Executivo"
    # Demais grupos (inclusive Conta) em ordem alfabética pt-BR
    nomes_grupos = [g["nome"] for g in nav[1:]]
    assert nomes_grupos == sorted(nomes_grupos, key=render.chave_ptbr)
    assert nomes_grupos == ["Analista Comercial", "Conta", "Diretoria", "Pós-venda", "Pré-venda", "Trade", "Vendas"]
    # Itens dentro de cada grupo em ordem alfabética pt-BR
    for g in nav[1:]:
        itens = [i["nome"] for i in g["itens"]]
        assert itens == sorted(itens, key=render.chave_ptbr), g["nome"]
    conta = next(g for g in nav if g["nome"] == "Conta")
    assert [i["nome"] for i in conta["itens"]] == ["Dados e robô", "Trocar senha", "Usuários"]


def test_T0068_menu_preserva_pagina_inicial_e_acesso_por_perfil():
    assert render.pagina_inicial("admin") == "/painel"
    assert render.pagina_inicial("diretor") == "/painel"
    assert render.pagina_inicial("gerente") == "/painel"
    assert render.pagina_inicial("analista") == "/farol/vc_saldo"
    assert render.pagina_inicial("pre_venda") == "/farol/pv_pedidos"
    assert render.pagina_inicial("pos_venda") == "/farol/pl_entregas"
    assert render.pagina_inicial("vendas") == "/farol/vc_visitas"


def test_T0068_logo_bap_clicavel_para_inicio_e_menu_nao_some_em_subtelas(com_painel):
    assert postar(com_painel, pacote_tres_farois()).status_code == 200
    for url in ("/painel", "/usuarios", "/farol/pv_pedidos", "/farol/pv_pedidos/parcial", "/visitas/atualizar"):
        h = com_painel.get(url).text
        lado = h.split('class="bc3-lado"')[1].split("</aside>")[0]
        assert '<a class="bc3-marca" href="/">' in lado and "BAP AUTOPARTS" in lado, url
        assert "Início · Painel Executivo" in lado, url
        assert lado.count('aria-current="page"') == 1, url


# ------------------------------------------------------------------ 2. Trilha clicável no topo
def _passos_trilha(html: str) -> list[tuple[str, str]]:
    m = re.search(r'<nav class="bc3-trilha" aria-label="Trilha">(.*?)</nav>', html, re.S)
    assert m, "trilha ausente na página"
    bloco = m.group(1)
    links = [(href, txt) for href, txt in re.findall(r'<a href="([^"]+)">([^<]+)</a>', bloco)]
    atual = re.findall(r'<span aria-current="page">([^<]+)</span>', bloco)
    assert len(atual) == 1, bloco
    return links + [("", atual[0])]


def test_T0068_trilha_clicavel_todo_nivel_anterior_com_link_e_atual_sem_link(com_painel):
    assert postar(com_painel, pacote_tres_farois()).status_code == 200
    # Painel Executivo -> só Início (nível atual, sem link)
    assert _passos_trilha(com_painel.get("/painel").text) == [("", "Início")]

    # Farol -> Início (link) › Grupo (link) › Farol (atual, sem link)
    passos_ped = _passos_trilha(com_painel.get("/farol/pv_pedidos").text)
    assert len(passos_ped) == 3
    assert passos_ped[0] == ("/", "Início")
    assert passos_ped[1][0].startswith("/farol/") and passos_ped[1][1] == "Pré-venda"
    assert passos_ped[2] == ("", "Pedidos")

    # Subpágina Parcial -> Início › Pré-venda › Pedidos › Parcial
    passos_par = _passos_trilha(com_painel.get("/farol/pv_pedidos/parcial").text)
    assert len(passos_par) == 4
    assert all(href for href, _ in passos_par[:-1])
    assert passos_par[2] == ("/farol/pv_pedidos", "Pedidos")
    assert passos_par[3] == ("", "Parcial")

    # Usuários -> Início › Conta › Usuários
    passos_u = _passos_trilha(com_painel.get("/usuarios").text)
    assert passos_u[0] == ("/", "Início")
    assert passos_u[1][0] and passos_u[1][1] == "Conta"
    assert passos_u[2] == ("", "Usuários")


# ------------------------------------------------------------------ 3. Identidade BAP (zero Macuxi, zero hex fora de :root)
def test_T0068_zero_hex_fora_do_root_e_identidade_bap_preservada():
    css = CSS.read_text(encoding="utf-8")
    fora = css[css.index("\n}") + 2:]
    assert not re.findall(r"#[0-9A-Fa-f]{3,8}\b", fora)
    assert "font-weight:800" not in css
    assert not re.search(r"[^-]color:var\(--atencao\)", css)
    # Paleta oficial BAP preservada
    assert marca.TOKENS["--verde-marca"] == "#59BA61"
    assert marca.TOKENS["--verde-escuro"] == "#2F7D32"
    assert marca.TOKENS["--faixa-fim"] == "#1B4D1F"
    assert "--fonte:Inter,\"Segoe UI\",Arial,sans-serif" in css


# ------------------------------------------------------------------ 4. MENOS É MAIS + Barra fixa no rodapé + Datas nowrap
def test_T0068_css_menos_e_mais_rodape_fixo_e_datas_sem_quebra_390px():
    css = CSS.read_text(encoding="utf-8")
    # Última linha de cartões esticada (.rrm, .kpis, .placar)
    assert ".rrm>.rc:last-child:nth-child(3n+1){grid-column:1/-1}" in css
    assert ".kpis{display:flex;flex-wrap:wrap" in css and ".kpis>.kpi{flex:1 1 220px" in css
    assert ".placar{display:flex;flex-wrap:wrap" in css and ".placar>.pl-c{flex:1 1 220px" in css
    # Barra fixa generalizada para toda página com .bc3-rodape
    assert "main.bc3-corpo:has(.bc3-rodape)" in css
    assert ".bc3-rodape .bc3-exp>div{top:auto;bottom:calc(100% + 6px)" in css
    # Datas dd/mm/aaaa sempre inteiras mesmo a 390 px
    assert ".tab-dados td.data,.tab-dados th.data,.bc3-data{white-space:nowrap;font-variant-numeric:tabular-nums" in css
    bloco_cel = css.split("@media(max-width:700px){")[-1]
    assert ".tab-dados td.data,.tab-dados th.data,.bc3-data{white-space:nowrap!important" in bloco_cel
    # Modal tela cheia abaixo da barra do topo no celular (<= 700 px)
    assert ".bc3-modal-cx{width:100%;height:100%;max-height:calc(100dvh - 81px);border-radius:0}" in bloco_cel


def test_T0068_farol_botoes_no_rodape_e_busca_no_topo(admin):
    assert postar(admin, pacote_tres_farois()).status_code == 200
    h = admin.get("/farol/pv_pedidos?aba=pedidos").text
    assert 'class="bc3-rodape"' in h and 'role="toolbar"' in h
    topo, rodape = h.split('class="bc3-rodape"', 1)
    # Busca fica fora do rodapé; ações da página (Parcial e Exportar) ficam no rodapé fixo
    assert 'class="bc3-busca' in topo
    assert "Parcial Pedidos" not in topo and "Parcial Pedidos" in rodape
    assert 'class="bc3-exp"' not in topo and 'class="bc3-exp"' in rodape


# ------------------------------------------------------------------ 5. Tabela padrão: datas e última coluna Ações com Ações ▾
def test_T0068_tabela_farol_com_coluna_final_acoes_e_datas_nowrap(admin):
    assert postar(admin, pacote_editavel()).status_code == 200
    h = admin.get("/farol/pv_pedidos?aba=pedidos").text
    cab = re.findall(r"<th[^>]*>(.*?)</th>", h.split("<thead>")[1].split("</thead>")[0], re.S)
    # Última coluna é Ações
    assert cab[-1].strip() == "Ações"
    # Componente acessível Ações ▾ + Editar ao lado
    assert 'class="bt-ed"' in h and "Ações ▾</summary>" in h and 'role="menu"' in h
    # Colunas de data marcadas com classe data
    assert re.search(r'<td class="[^"]*\bdata\b[^"]*">\d{2}/\d{2}/\d{4}</td>', h)
    # JS fecha menus ao clicar fora e com Escape
    js = BC3_JS.read_text(encoding="utf-8")
    assert "data-acoes-menu" in js and "Escape" in js and "!d.contains(e.target)" in js


# ------------------------------------------------------------------ 6. Usuários: tabela padrão, rodapé e modais em abas
def test_T0068_usuarios_tabela_padrao_rodape_e_modal_em_abas(admin):
    h = admin.get("/usuarios").text
    # Colunas separadas na tabela padrão (último cabeçalho acessível via .sr)
    cab = [re.sub(r"<[^>]+>", "", c).strip() for c in re.findall(r"<th[^>]*>(.*?)</th>", h.split("<thead>")[1].split("</thead>")[0], re.S)]
    assert cab == ["Usuário", "Perfil", "Situação", "Exceções", "Alterado em", "Ações"]
    # Botão único Ações ▾ na última coluna (T-0085 removeu bc3-bt-editar duplicado)
    assert "Ações ▾</summary>" in h and "bc3-bt-editar" not in h
    # + Novo usuário no rodapé fixo (e único botão verde da página)
    assert h.count("bc3-bt-verde") == 1
    assert 'class="bc3-rodape"' in h
    assert "+ Novo usuário" in h.split('class="bc3-rodape"')[1]
    assert "+ Novo usuário" not in h.split('class="bc3-rodape"')[0]
    # Filtros no topo
    assert 'id="u-filtro-perfil"' in h and 'id="u-filtro-sit"' in h and 'id="u-filtro-busca"' in h
    # Modal de criação e modal de edição em abas (Dados / Faróis e acesso / Trocar senha)
    assert 'id="u-modal-novo"' in h and 'role="dialog"' in h and 'aria-modal="true"' in h
    assert 'data-u-tab="dados">Dados</button>' in h and 'data-u-tab="farois">Faróis e acesso</button>' in h
    assert 'data-u-tab="senha">Trocar senha</button>' in h
    assert 'class="bc3-modal-rodape"' in h
    # JS de usuários trata filtros, abas e modais
    ujs = USUARIOS_JS.read_text(encoding="utf-8")
    assert "u-filtro-perfil" in ujs and "selecionarAba" in ujs and "fecharModais" in ujs


def test_T0068_usuarios_fluxo_completo_post_preservado(admin):
    csrf = token_form(admin, "/usuarios")
    r = admin.post("/usuarios", data={
        "csrf": csrf, "acao": "criar", "login": "t68.teste", "perfil": "vendas",
        "senha": "senha-forte-t68-1", "lista": "1",
        "farol": sorted(acesso.padrao_do_perfil("vendas") | {"pv_pedidos"}),
    })
    assert r.status_code == 200 and "t68.teste" in r.text and "1 farol liberado" in r.text
    # Alterado em com data dd/mm/aaaa na coluna própria
    linha = r.text.split('data-u-linha="t68.teste"')[1].split("</tr>")[0]
    assert re.search(r'<td class="u-col-pc data"[^>]*>\d{2}/\d{2}/\d{4}</td>', linha)
    # Trocar senha e desativar/ativar preservados
    r2 = admin.post("/usuarios", data={"csrf": token_form(admin, "/usuarios"), "acao": "senha",
                                       "login": "t68.teste", "senha": "outra-senha-forte-2"})
    assert r2.status_code == 200 and "Feito." in r2.text
    r3 = admin.post("/usuarios", data={"csrf": token_form(admin, "/usuarios"), "acao": "desativar", "login": "t68.teste"})
    assert r3.status_code == 200 and "Desativado" in r3.text
    r4 = admin.post("/usuarios", data={"csrf": token_form(admin, "/usuarios"), "acao": "ativar", "login": "t68.teste"})
    assert r4.status_code == 200


# ------------------------------------------------------------------ 7. Versão publicada no /saude
def test_T0068_versao_web_no_saude(cli):
    assert VERSAO == "0.28.0"
    assert cli.get("/saude").json()["versao"] == "0.28.0"


# ------------------------------------------------------------------ 8. Onda 2 (V5): UX-3C-05 + contraste + trilha + .rc-topo
def test_UX_3C_05_V5_parametros_grid_contraste_trilha_e_rc_topo():
    css = CSS.read_text(encoding="utf-8")
    js = (Path(__file__).resolve().parents[1] / "app" / "static" / "campanhas.js").read_text(encoding="utf-8")
    # Parâmetros das campanhas: grade 6/3/2 colunas + inputs 44px no mobile + folga da barra fixa
    assert "campos-criterios-grid" in js
    assert ".campos-param>.campos-criterios-grid{" in css
    assert "grid-template-columns:repeat(6,minmax(0,1fr))" in css
    assert "@media(max-width:1199px){\n  .campos-param>.campos-criterios-grid{grid-template-columns:repeat(3,minmax(0,1fr))}" in css
    assert "@media(max-width:767px){\n  .campos-param>.campos-criterios-grid{grid-template-columns:repeat(2,minmax(0,1fr))}" in css
    assert ".campos-param label{flex:1 1 140px}" in css
    assert ".campos-param input,.campos-param select{min-height:var(--alvo)}" in css
    # Trilha clicável sublinhada nos níveis anteriores
    assert ".bc3-trilha a{color:var(--faixa-texto);opacity:.92;text-decoration:underline;text-underline-offset:2px" in css
    # Contraste aprovado pelo design-de-marca (.bc3-selo-ok e .bc-usr-sair)
    assert ".bc3-faixa .bc3-selo.ok,.bc3-selo-ok{color:var(--faixa-texto);background:var(--c-00000026)" in css
    assert ".bc3-eu button,.bc-usr-sair{" in css and "color:var(--verde-escuro)" in css
    # .rc-topo alinhado (min-height: 120px)
    assert ".rc-topo{background:var(--ok-claro);padding:14px 16px 6px;display:flex;justify-content:space-between;align-items:flex-start;gap:.5rem;min-height:120px}" in css

