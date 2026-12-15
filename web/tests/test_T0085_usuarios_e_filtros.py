"""T-0085: tela Usuários em paridade ERP/FDV + todos os filtros de dimensão em cada aba da BAP Central."""
from __future__ import annotations

import json
import re
from pathlib import Path

from conftest import ADMIN, SENHA0, entrar, postar, token_form
from farol_fixture import pacote_tres_farois
from lote2_fixture import pacote_lote2

from app import acesso, tabelas, usuarios as mod_usuarios

CSS = Path(__file__).resolve().parents[1] / "app" / "static" / "estilo.css"
CAB_HTML = Path(__file__).resolve().parents[1] / "app" / "templates" / "_bc3_cab.html"
TABELA_HTML = Path(__file__).resolve().parents[1] / "app" / "templates" / "_tabela.html"
USUARIOS_HTML = Path(__file__).resolve().parents[1] / "app" / "templates" / "usuarios.html"


# ------------------------------------------------------------------ 1. Usuários (paridade ERP/FDV + RN-GER-022)
def test_T0085_criar_com_nome_opcional_e_confirmacao_senha(admin, amb):
    csrf = token_form(admin, "/usuarios")
    # Rejeita confirmação diferente
    r_err = admin.post("/usuarios", data={
        "csrf": csrf, "acao": "criar", "nome": "Carla Souza", "login": "carla.souza",
        "perfil": "vendas", "senha": "senha-forte-t85-1", "confirma": "outra-senha-1",
    })
    assert r_err.status_code == 400 and "A confirmação não confere." in r_err.text

    # Cria com nome opcional + confirmação correta
    r_ok = admin.post("/usuarios", data={
        "csrf": csrf, "acao": "criar", "nome": "  Carla   Souza ", "login": "carla.souza",
        "perfil": "vendas", "senha": "senha-forte-t85-1", "confirma": "senha-forte-t85-1",
    })
    assert r_ok.status_code == 200
    assert "Carla Souza" in r_ok.text and "carla.souza" in r_ok.text
    dados = json.loads((amb / "usuarios.json").read_text(encoding="utf-8"))["usuarios"]
    assert dados["carla.souza"]["nome"] == "Carla Souza"

    # Retrocompatibilidade: payload legado sem nome e sem confirma continua aceito
    r_leg = admin.post("/usuarios", data={
        "csrf": token_form(admin, "/usuarios"), "acao": "criar",
        "login": "legado.t85", "perfil": "gerente", "senha": "senha-forte-t85-2",
    })
    assert r_leg.status_code == 200 and "legado.t85" in r_leg.text


def test_T0085_editar_nome_e_perfil_com_travas_admin_e_registro(admin, amb):
    csrf = token_form(admin, "/usuarios")
    # Cria usuário de vendas com exceção (libera pv_pedidos)
    assert admin.post("/usuarios", data={
        "csrf": csrf, "acao": "criar", "nome": "Bruno Lima", "login": "bruno.lima",
        "perfil": "vendas", "senha": "senha-forte-t85-1", "confirma": "senha-forte-t85-1",
        "lista": "1", "farol": sorted(acesso.padrao_do_perfil("vendas") | {"pv_pedidos"}),
    }).status_code == 200

    # Edita nome e perfil para gerente -> limpa exceções antigas e registra acao="perfil"
    r_ed = admin.post("/usuarios", data={
        "csrf": token_form(admin, "/usuarios"), "acao": "editar",
        "login": "bruno.lima", "nome": "Bruno Lima Neto", "perfil": "gerente",
    })
    assert r_ed.status_code == 200 and "Dados de bruno.lima salvos." in r_ed.text
    assert "Bruno Lima Neto" in r_ed.text

    dados = json.loads((amb / "usuarios.json").read_text(encoding="utf-8"))["usuarios"]
    assert dados["bruno.lima"]["nome"] == "Bruno Lima Neto"
    assert dados["bruno.lima"]["perfil"] == "gerente"
    assert "acesso" not in dados["bruno.lima"]
    assert dados["bruno.lima"]["sessao"] >= 1

    jsonl = (amb / "usuarios_acesso.jsonl").read_text(encoding="utf-8")
    assert '"acao": "perfil"' in jsonl and '"antes": "vendas"' in jsonl

    # Trava 1: admin logado não pode tirar o próprio perfil de admin
    r_auto = admin.post("/usuarios", data={
        "csrf": token_form(admin, "/usuarios"), "acao": "editar",
        "login": ADMIN, "nome": "Admin Principal", "perfil": "gerente",
    })
    assert r_auto.status_code == 400 and "próprio perfil de admin" in r_auto.text

    # Trava 2: chamada direta ao domínio bloqueia rebaixar o último admin ativo
    from app.config import carregar
    u_store = mod_usuarios.Usuarios(carregar())
    import pytest
    with pytest.raises(mod_usuarios.Erro, match="último admin ativo"):
        u_store.editar(ADMIN, perfil="gerente", quem=ADMIN)

    # Com outro admin ativo, o rebaixamento do segundo admin é permitido
    assert admin.post("/usuarios", data={
        "csrf": token_form(admin, "/usuarios"), "acao": "criar",
        "login": "admin.dois", "perfil": "admin", "senha": "senha-forte-t85-3",
    }).status_code == 200
    assert admin.post("/usuarios", data={
        "csrf": token_form(admin, "/usuarios"), "acao": "editar",
        "login": "admin.dois", "nome": "Segundo Admin", "perfil": "gerente",
    }).status_code == 200


def test_T0085_bloqueio_e_desbloqueio_conta_nao_admin(admin):
    csrf = token_form(admin, "/usuarios")
    assert admin.post("/usuarios", data={
        "csrf": csrf, "acao": "criar", "nome": "Vendedor Teste", "login": "vend.bloq",
        "perfil": "vendas", "senha": "senha-forte-t85-1", "confirma": "senha-forte-t85-1",
    }).status_code == 200

    # Sai de admin na mesma instância da app, troca senha do vendedor e erra MAX_ERROS vezes para bloquear
    assert admin.post("/sair", data={"csrf": token_form(admin, "/usuarios")}, follow_redirects=False).status_code == 303
    assert entrar(admin, "vend.bloq", "senha-forte-t85-1").status_code == 303
    assert admin.post("/senha", data={
        "atual": "senha-forte-t85-1", "nova": "senha-definitiva-1!", "confirma": "senha-definitiva-1!",
        "csrf": token_form(admin, "/senha"),
    }, follow_redirects=False).status_code == 303
    assert admin.post("/sair", data={"csrf": token_form(admin, "/senha")}, follow_redirects=False).status_code == 303
    for _ in range(mod_usuarios.MAX_ERROS):
        assert entrar(admin, "vend.bloq", "senha-errada-1!").status_code == 401

    # Admin entra novamente e vê KPI Bloqueados = 1, selo Bloqueado e botão Desbloquear
    assert entrar(admin, ADMIN, "nova-senha-forte-1").status_code == 303
    h = admin.get("/usuarios").text
    assert ">Bloqueados<" in h and 'value="bloqueado">Bloqueado<' in h
    linha = h.split('data-u-linha="vend.bloq"')[1].split("</tr>")[0]
    assert 'data-u-sit="bloqueado"' in h
    assert 'class="selo selo-alerta">Bloqueado<' in linha
    assert 'name="acao" value="desbloquear"' in linha

    # Desbloqueia e comprova login restaurado
    r_des = admin.post("/usuarios", data={
        "csrf": token_form(admin, "/usuarios"), "acao": "desbloquear", "login": "vend.bloq",
    })
    assert r_des.status_code == 200 and "vend.bloq desbloqueado." in r_des.text
    linha_ok = r_des.text.split('data-u-linha="vend.bloq"')[1].split("</tr>")[0]
    assert 'class="selo selo-ok">Ativo<' in linha_ok
    assert admin.post("/sair", data={"csrf": token_form(admin, "/usuarios")}, follow_redirects=False).status_code == 303
    assert entrar(admin, "vend.bloq", "senha-definitiva-1!").status_code == 303


def test_T0085_usuarios_layout_campos_obrigatorios_e_mobile(admin):
    h = admin.get("/usuarios").text
    # KPIs na faixa
    for k in ("Total", "Ativos", "Bloqueados", "Desativados"):
        assert k in h
    assert "Com exceções" not in h
    # Zero redundância e botão único Ações ▾
    assert "bc3-bt-editar" not in h
    assert '<span class="sr">Ações</span>' in h
    assert "Padrão do perfil" not in h
    assert 'placeholder="Nome ou usuário"' in h
    # Cartões móveis e botão ← Voltar nos modais
    assert 'class="u-lista-mob"' in h and 'data-u-card=' in h
    assert 'class="bc3-modal-voltar"' in h and "← Voltar" in h
    # Campos obrigatórios destacados com u-obrig e asterisco
    assert 'class="u-obrig"' in h and 'class="u-ast"' in h
    assert 'name="confirma"' in h


# ------------------------------------------------------------------ 2. Todos os filtros em cada aba
def test_T0085_filtros_automaticos_por_segmento_e_zona(admin):
    p = pacote_lote2()
    assert postar(admin, p).status_code == 200

    # vc_planner > Por segmento no pacote só declarava VENDEDOR; deve derivar SEGMENTO automaticamente
    tb_seg = next(t for t in p["relatorios"]["vc_planner"]["tabelas"] if t["titulo"] == "Por segmento")
    assert tb_seg["filtros"] == [{"coluna": "VENDEDOR", "padrao": "TODOS OS VENDEDORES"}]
    tela_seg = tabelas.tabela_para_tela(tb_seg, {}, rid="vc_planner")
    nomes_seg = [f["nome"] for f in tela_seg["filtros"]]
    assert "SEGMENTO" in nomes_seg and "VENDEDOR" in nomes_seg
    assert tela_seg["padrao"] is True and tela_seg["filtros_ativos"] == 0

    # vc_planner > Por zona na fixture declara VENDEDOR/SUPERVISOR/UF e deve derivar ZONA automaticamente
    tb_zona = next(t for t in p["relatorios"]["vc_planner"]["tabelas"] if t["titulo"] == "Por zona")
    assert tb_zona["filtros"] == ["VENDEDOR", "SUPERVISOR", "UF"]
    tela_zona = tabelas.tabela_para_tela(tb_zona, {}, rid="vc_planner")
    nomes_zona = [f["nome"] for f in tela_zona["filtros"]]
    assert {"ZONA", "VENDEDOR", "UF"} <= set(nomes_zona) and "ZONA" in nomes_zona
    # vc_planner > Por supervisor na fixture vem com filtros=[]; deve derivar SUPERVISOR
    tb_sup = next(t for t in p["relatorios"]["vc_planner"]["tabelas"] if t["titulo"] == "Por supervisor")
    assert tb_sup["filtros"] == []
    tela_sup = tabelas.tabela_para_tela(tb_sup, {}, rid="vc_planner")
    assert "SUPERVISOR" in [f["nome"] for f in tela_sup["filtros"]]
    # Filtra via f<i> mantendo paridade na URL e no servidor
    f_uf = next(f for f in tela_zona["filtros"] if f["nome"] == "UF")
    uf_escolhida = f_uf["opcoes"][0]
    tela_filtrada = tabelas.tabela_para_tela(tb_zona, {f_uf["chave"]: [uf_escolhida]}, rid="vc_planner")
    assert tela_filtrada["filtros_ativos"] == 1
    assert tela_filtrada["padrao"] is False
    assert 0 < tela_filtrada["total_linhas"] < tela_zona["total_linhas"]


def test_T0085_respeita_oculto_subaba_vazia_e_menos_de_2_valores(admin):
    p = pacote_tres_farois()
    assert postar(admin, p).status_code == 200

    # Coluna oculta MÊS em Pedidos nunca vira filtro visível
    t_ped = next(t for t in p["relatorios"]["pv_pedidos"]["tabelas"] if t["titulo"] == "Pedidos")
    tela_ped = tabelas.tabela_para_tela(t_ped, {}, rid="pv_pedidos")
    assert "MÊS" not in [f["nome"] for f in tela_ped["filtros"]]

    # Solicitação BAP preserva filtros == []
    t_sol = next(t for t in p["relatorios"]["pv_pedidos"]["tabelas"] if t["titulo"] == "Solicitação BAP")
    _, tela_sol = tabelas.subabas_para_tela(t_sol, 0, {})
    assert tela_sol["filtros"] == []

    # Coluna com < 2 valores distintos não gera filtro inútil
    t_1val = {
        "titulo": "Por filial",
        "colunas": [{"nome": "FILIAL", "tipo": "texto"}, {"nome": "UF", "tipo": "texto"}],
        "linhas": [["MANAUS", "AM"], ["MANAUS", "AM"]],
        "filtros": [],
    }
    tela_1val = tabelas.tabela_para_tela(t_1val, {})
    assert tela_1val["filtros"] == []

    # Tabela vazia (Indicação) não mostra botão nem painel de filtros
    h_ind = admin.get("/farol/vc_visitas?aba=indicacao").text
    assert 'id="bc3-btn-filtros"' not in h_ind
    assert 'id="bc3-painel-filtros"' not in h_ind


def test_T0085_badge_contagem_filtros_e_painel_no_fluxo_na_pagina(admin):
    p = pacote_lote2()
    assert postar(admin, p).status_code == 200

    # Estado padrão: botão Filtros sem badge numérico e painel hidden
    h0 = admin.get("/farol/vc_planner?aba=por-zona").text
    assert 'id="bc3-btn-filtros"' in h0
    assert 'class="bc3-badge-n"' not in h0
    assert 'id="bc3-painel-filtros" aria-label="Filtros da tabela" hidden' in h0
    # Todos os filtros ficam dentro do painel em fluxo
    assert 'class="bc3-f-rodape"' in h0 and ">Filtrar</button>" in h0 and ">Limpar</a>" in h0

    # Com filtro selecionado: badge mostra "1" e painel abre sem hidden
    m = re.search(r'<select name="(f\d+)".*?<option value="([^"]+)"', h0, re.S)
    assert m
    chave, val = m.group(1), m.group(2)
    h1 = admin.get(f"/farol/vc_planner?aba=por-zona&{chave}={val}").text
    assert '<span class="bc3-badge-n">1</span>' in h1
    assert 'id="bc3-painel-filtros" aria-label="Filtros da tabela">' in h1


def test_T0085_spans_12_colunas_painel_em_fluxo_e_botoes_juntos():
    for nomes in (
        ["UF", "CURVA"],
        ["ZONA", "VENDEDOR", "SUPERVISOR", "UF"],
        ["FILIAL", "UF", "CIDADE", "VENDEDOR", "ETAPA"],
    ):
        filts = [{"nome": n, "chave": f"f{i}", "i": i, "multi": False, "opcoes": ["A", "B"], "sel": [], "padrao": []}
                 for i, n in enumerate(nomes)]
        tabelas._spans_filtros(filts)
        # Cada linha formada deve somar exatamente 12 colunas
        soma = 0
        for f in filts:
            assert 2 <= f["col"] <= 12
            if soma + f["col"] > 12:
                assert soma == 12
                soma = 0
            soma += f["col"]
        assert soma == 12

    css = CSS.read_text(encoding="utf-8")
    # Painel de filtros no fluxo (sem position:absolute cobrindo tabela)
    bloco_t85 = css.split("/* ===================== T-0085:")[1]
    assert ".bc3-painel-filtros{" in bloco_t85
    regra_painel = bloco_t85.split(".bc3-painel-filtros{")[1].split("}")[0]
    assert "position:absolute" not in regra_painel
    assert ".bc3-f-rodape{display:flex;align-items:center;justify-content:flex-start" in bloco_t85
    # Confirma que botão Filtros está no cabeçalho e painel acima da grade
    assert 'id="bc3-btn-filtros"' in CAB_HTML.read_text(encoding="utf-8")
    assert 'id="bc3-painel-filtros"' in TABELA_HTML.read_text(encoding="utf-8")


def test_T0085_spans_evita_filtro_unico_em_12_colunas():
    filts = [{"nome": n, "chave": f"f{i}", "i": i, "multi": False, "opcoes": ["A", "B"], "sel": [], "padrao": []}
             for i, n in enumerate(["UF", "CIDADE", "VENDEDOR", "SUPERVISOR", "PRAZO"])]
    tabelas._spans_filtros(filts)
    assert all(f["col"] < 12 for f in filts)
    assert sum(f["col"] for f in filts[:3]) == 12
    assert sum(f["col"] for f in filts[3:]) == 12


def test_T0085_uf_linhas_nao_duplica_uf_no_painel_de_filtros(admin):
    p = pacote_tres_farois()
    assert postar(admin, p).status_code == 200
    h = admin.get("/farol/pv_pedidos?aba=pedidos").text
    painel = h.split('id="bc3-painel-filtros"')[1].split("</section>")[0]
    assert ">UF<" not in painel and ">ESTADO<" not in painel


def test_T0085_editar_rollback_jsonl_sessao_derrubada_e_permissoes(admin, amb, monkeypatch):
    from fastapi.testclient import TestClient
    from test_abas import _cli_de
    from app.config import carregar

    # 1. Cria conta de vendas, entra em /login e troca senha inicial em /senha
    assert admin.post("/usuarios", data={
        "csrf": token_form(admin, "/usuarios"), "acao": "criar",
        "login": "paulo.t85", "perfil": "vendas", "senha": "senha-forte-t85-1",
    }).status_code == 200
    cli_paulo = TestClient(admin.app, base_url="https://testserver")
    assert entrar(cli_paulo, "paulo.t85", "senha-forte-t85-1").status_code == 303
    assert cli_paulo.post("/senha", data={
        "atual": "senha-forte-t85-1", "nova": "senha-forte-t85-2", "confirma": "senha-forte-t85-2",
        "csrf": token_form(cli_paulo, "/senha"),
    }, follow_redirects=False).status_code == 303
    assert cli_paulo.get("/").status_code == 200

    # Admin edita perfil de vendas -> gerente -> sessão antiga de paulo cai (303 /login)
    assert admin.post("/usuarios", data={
        "csrf": token_form(admin, "/usuarios"), "acao": "editar",
        "login": "paulo.t85", "nome": "Paulo Silva", "perfil": "gerente",
    }).status_code == 200
    r_caiu = cli_paulo.get("/", follow_redirects=False)
    assert r_caiu.status_code == 303 and r_caiu.headers["location"] == "/login"

    # 2. Erro de permissão (não admin = 403) e CSRF inválido (403) em editar e desbloquear
    v = _cli_de(admin, "vendas")
    assert v.post("/usuarios", data={"acao": "editar", "login": "paulo.t85", "perfil": "gerente"}).status_code == 403
    assert v.post("/usuarios", data={"acao": "desbloquear", "login": "paulo.t85"}).status_code == 403
    assert admin.post("/usuarios", data={"csrf": "invalido", "acao": "editar", "login": "paulo.t85"}).status_code == 403
    assert admin.post("/usuarios", data={"csrf": "invalido", "acao": "desbloquear", "login": "paulo.t85"}).status_code == 403

    # 3. Conta bloqueada promovida para admin limpa o bloqueio
    cli_bloq = TestClient(admin.app, base_url="https://testserver")
    for _ in range(mod_usuarios.MAX_ERROS):
        assert entrar(cli_bloq, "paulo.t85", "errada").status_code == 401
    antes_promo = json.loads((amb / "usuarios.json").read_text(encoding="utf-8"))["usuarios"]["paulo.t85"]
    assert mod_usuarios.esta_bloqueado(antes_promo) is True
    assert admin.post("/usuarios", data={
        "csrf": token_form(admin, "/usuarios"), "acao": "editar",
        "login": "paulo.t85", "nome": "Paulo Admin", "perfil": "admin",
    }).status_code == 200
    dados_promo = json.loads((amb / "usuarios.json").read_text(encoding="utf-8"))["usuarios"]["paulo.t85"]
    assert dados_promo["perfil"] == "admin" and dados_promo["erros"] == 0 and dados_promo["bloqueado_ate"] == 0

    # 4. Erros de validação aparecem DENTRO do modal reaberto (Novo, Dados e Senha), nunca fora
    r_err = admin.post("/usuarios", data={
        "csrf": token_form(admin, "/usuarios"), "acao": "criar",
        "login": "erro.modal", "perfil": "vendas", "senha": "senha-forte-t85-1", "confirma": "diferente-1",
    })
    assert r_err.status_code == 400
    antes_novo, bloco_novo = r_err.text.split('id="u-modal-novo"', 1)
    assert 'role="alert"' not in antes_novo
    assert 'A confirmação não confere.' in bloco_novo.split('class="bc3-modal-rodape"')[0]

    r_err_ed = admin.post("/usuarios", data={
        "csrf": token_form(admin, "/usuarios"), "acao": "editar",
        "login": ADMIN, "nome": "Admin Principal", "perfil": "gerente",
    })
    assert r_err_ed.status_code == 400
    antes_ed, resto_ed = r_err_ed.text.split(f'data-u-modal="{ADMIN}"', 1)
    modal_ed = resto_ed.split('data-u-modal="', 1)[0]
    assert 'role="alert"' not in antes_ed
    assert 'data-u-painel="dados">' in modal_ed
    assert "próprio perfil de admin" in modal_ed.split('class="bc3-modal-corpo"', 1)[1].split('class="bc3-modal-rodape"', 1)[0]

    r_err_sen = admin.post("/usuarios", data={
        "csrf": token_form(admin, "/usuarios"), "acao": "senha",
        "login": "paulo.t85", "senha": "senha-nova-forte-1!", "confirma": "diferente-1!",
    })
    assert r_err_sen.status_code == 400
    antes_sen, resto_sen = r_err_sen.text.split('data-u-modal="paulo.t85"', 1)
    modal_sen = resto_sen.split('data-u-modal="', 1)[0]
    assert 'role="alert"' not in antes_sen
    assert 'data-u-painel="senha">' in modal_sen
    assert "A confirmação não confere." in modal_sen.split('class="bc3-modal-corpo"', 1)[1].split('class="bc3-modal-rodape"', 1)[0]

    # 5. Rollback em OSError durante Usuarios.editar: retorna 503, restaura memória viva/disco e grava desfeito no JSONL
    assert admin.post("/usuarios", data={
        "csrf": token_form(admin, "/usuarios"), "acao": "criar",
        "login": "marcos.rb", "nome": "Marcos Original", "perfil": "vendas",
        "senha": "senha-forte-t85-1", "lista": "1",
        "farol": sorted(acesso.padrao_do_perfil("vendas") | {"pv_pedidos"}),
    }).status_code == 200
    csrf_rb = token_form(admin, "/usuarios")
    with monkeypatch.context() as mp:
        mp.setattr(mod_usuarios, "gravar_json", lambda *a, **kw: (_ for _ in ()).throw(OSError("disco cheio")))
        r_503 = admin.post("/usuarios", data={
            "csrf": csrf_rb, "acao": "editar",
            "login": "marcos.rb", "nome": "Marcos Alterado", "perfil": "gerente",
        })
        assert r_503.status_code == 503

    h_pos = admin.get("/usuarios").text
    assert "Marcos Original" in h_pos and "Marcos Alterado" not in h_pos
    u_store = mod_usuarios.Usuarios(carregar())
    u_mem = u_store.obter("marcos.rb")
    assert u_mem["nome"] == "Marcos Original" and u_mem["perfil"] == "vendas" and "pv_pedidos" in u_mem["acesso"]["mais"]
    linhas_jsonl = [json.loads(ln) for ln in (amb / "usuarios_acesso.jsonl").read_text(encoding="utf-8").splitlines() if ln.strip()]
    lotes_perfil = [r["lote"] for r in linhas_jsonl if r.get("alvo") == "marcos.rb" and r.get("acao") == "perfil"]
    desfeitos = {r.get("lote") for r in linhas_jsonl if r.get("acao") == "desfeito"}
    assert lotes_perfil and set(lotes_perfil) <= desfeitos
    assert all(r.get("acao") != "perfil" for r in linhas_jsonl if r.get("alvo") == "marcos.rb" and r.get("lote") not in desfeitos)
    assert u_store.ultima_mudanca("marcos.rb") == {"quando": next(r["quando"] for r in linhas_jsonl if r.get("alvo") == "marcos.rb" and r.get("acao") == "criar"), "quem": ADMIN}


def test_T0085_desativar_bloqueado_zera_bloqueio_e_nao_mostra_em_bloqueados(admin, amb):
    from fastapi.testclient import TestClient
    assert admin.post("/usuarios", data={
        "csrf": token_form(admin, "/usuarios"), "acao": "criar",
        "login": "alana.bloq", "perfil": "vendas", "senha": "senha-forte-t85-1",
    }).status_code == 200
    cli_alana = TestClient(admin.app, base_url="https://testserver")
    for _ in range(mod_usuarios.MAX_ERROS):
        assert entrar(cli_alana, "alana.bloq", "errada").status_code == 401
    antes_des = json.loads((amb / "usuarios.json").read_text(encoding="utf-8"))["usuarios"]["alana.bloq"]
    assert mod_usuarios.esta_bloqueado(antes_des) is True
    r_des = admin.post("/usuarios", data={
        "csrf": token_form(admin, "/usuarios"), "acao": "desativar", "login": "alana.bloq",
    })
    assert r_des.status_code == 200
    assert 'name="acao" value="desbloquear"' not in r_des.text.split('data-u-modal="alana.bloq"')[1].split('data-u-modal=')[0]
    from app.config import carregar
    assert mod_usuarios.esta_bloqueado(mod_usuarios.Usuarios(carregar()).obter("alana.bloq")) is False


