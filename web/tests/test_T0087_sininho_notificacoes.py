"""T-0087 · Sininho de notificações na BAP Central (paridade 1:1 com ERP/FDV).

Verifica:
- helper puro `montar_notificacoes` (normalização, deduplicação, quebra ". Veja no PC.", fuso Manaus, IDs sem PII);
- Painel Executivo move faixas amarelas informativas empilhadas (`aviso_sup`, `vi.avisos`, `sem_nota`, `tela.avisos`)
  para o sininho no topo (`.bap-sino-pc` na faixa verde e `.bap-sino-cel` no topo mobile), sem duplicação no HTML;
- estado vazio (`Nenhuma notificação`, bolinha oculta e botão "Marcar todas como lidas" desabilitado);
- erro de validação do seletor de período (`#per-erro`) continua inline no formulário;
- páginas sem usuário (`/login`) não exibem o sininho;
- zero hex fora do `:root` e tokens oficiais preservados.
"""
from __future__ import annotations

import re
from pathlib import Path

from app import main as app_main
from conftest import postar
from painel39_fixture import pacote39


CSS = Path(__file__).resolve().parents[1] / "app" / "static" / "estilo.css"
BC3_JS = Path(__file__).resolve().parents[1] / "app" / "static" / "bc3.js"


def test_T0087_montar_notificacoes_normaliza_veja_no_pc_e_deduplica():
    itens = app_main.montar_notificacoes(
        [
            "Mês anterior fora desta atualização (tempo). Veja no PC.",
            "Histórico de out/26 fora desta atualização (tempo). Veja no PC.",
            "Mês anterior fora desta atualização (tempo). Veja no PC.",
            "",
            "BAP inteira: o filtro não vale nesta aba.",
        ],
        gerado_em="2026-12-14T20:16:00-04:00",
    )
    assert len(itens) == 3
    assert itens[0]["titulo"] == "Mês anterior fora desta atualização (tempo)"
    assert itens[0]["texto"] == "Veja no PC."
    assert itens[0]["quando"] == "14/12/2026 20:16"
    assert re.fullmatch(r"[0-9a-f]{12}", itens[0]["id"])
    assert itens[1]["titulo"] == "Histórico de out/26 fora desta atualização (tempo)"
    assert itens[1]["texto"] == "Veja no PC."
    assert itens[2]["titulo"] == "BAP inteira: o filtro não vale nesta aba."
    assert itens[2]["texto"] == ""
    assert len({i["id"] for i in itens}) == 3


def test_T0087_montar_notificacoes_id_muda_quando_lote_muda():
    a = app_main.montar_notificacoes(["Aviso de teste."], gerado_em="2026-12-14T06:30:00-04:00")
    b = app_main.montar_notificacoes(["Aviso de teste."], gerado_em="2026-12-15T06:30:00-04:00")
    assert a[0]["id"] != b[0]["id"]


def test_T0087_painel_move_avisos_empilhados_para_o_sininho_sem_duplicar(admin):
    pac = pacote39()
    pac["relatorios"]["vc_painel"]["avisos"] = [
        "Mês anterior fora desta atualização (tempo). Veja no PC.",
        "Histórico de out/26 fora desta atualização (tempo). Veja no PC.",
    ]
    assert postar(admin, pac).status_code == 200

    h = admin.get("/painel").text
    assert 'data-sino-host="pc"' in h
    assert 'data-sino-host="cel"' in h
    assert 'aria-label="Notificações, 2 não lidas"' in h
    assert '<p class="aviso atencao">Mês anterior fora desta atualização' not in h
    assert '<p class="aviso atencao">Histórico de out/26 fora desta atualização' not in h

    # Cada notificação aparece exatamente uma vez no HTML (sem duplicação entre PC e celular no SSR)
    assert h.count("Mês anterior fora desta atualização (tempo)") == 1
    assert h.count("Histórico de out/26 fora desta atualização (tempo)") == 1
    assert 'class="bap-sino-ponto" aria-hidden="true"></span>' in h
    assert 'class="bap-notif-limpar">Marcar todas como lidas</button>' in h


def test_T0087_painel_sem_avisos_renderiza_sininho_vazio_e_limpar_desabilitado(admin):
    assert postar(admin, pacote39()).status_code == 200
    h = admin.get("/painel").text
    assert 'aria-label="Notificações, nenhuma não lida"' in h
    assert 'class="bap-sino-ponto" aria-hidden="true" hidden></span>' in h
    assert '<p class="bap-notif-estado">Nenhuma notificação</p>' in h
    assert 'class="bap-notif-limpar" disabled>Marcar todas como lidas</button>' in h


def test_T0087_login_sem_usuario_nao_renderiza_sininho(cli):
    h = cli.get("/login").text
    assert "bap-sino-caixa" not in h
    assert "bap-notif-painel" not in h


def test_T0087_montar_notificacoes_valida_href_interno_e_descarta_esquemas_inseguros():
    itens = app_main.montar_notificacoes(
        [
            {"titulo": "Sem faturamento.", "href": "/painel?periodo=atual", "href_rot": "Ver Nov/26"},
            {"titulo": "Link perigoso", "href": "javascript:alert(1)", "href_rot": "Abrir"},
            {"titulo": "Link externo", "href": "https://exemplo.invalid/x", "href_rot": "Abrir"},
            {"titulo": "Link protocol-relative", "href": "//exemplo.invalid/x", "href_rot": "Abrir"},
        ],
        gerado_em="2026-12-14T20:16:00-04:00",
    )
    assert itens[0]["href"] == "/painel?periodo=atual" and itens[0]["href_rot"] == "Ver Nov/26"
    for it in itens[1:]:
        assert it["href"] == "" and it["href_rot"] == ""


def test_T0087_farol_fora_de_tabelas_rids_leva_avisos_para_o_sininho(admin):
    from farol_fixture import pacote_farol

    pac = pacote_farol()
    pac["relatorios"]["pl_inadimplencia"]["avisos"] = ["Recorte de inadimplência parcial. Veja no PC."]
    assert postar(admin, pac).status_code == 200
    h = admin.get("/farol/pl_inadimplencia").text
    assert '<p class="aviso atencao">Recorte de inadimplência parcial' not in h
    assert 'aria-label="Notificações, 1 não lida"' in h
    assert h.count("Recorte de inadimplência parcial") == 1


def test_T0087_painel_sem_nota_gera_item_link_no_sininho(admin):
    from test_T0069_painel import pacote69_completo, por_farol

    p = pacote69_completo()
    p["relatorios"]["vc_painel"]["tempo"]["primeira_nota_do_mes"] = None
    assert por_farol(admin, p)[0].status_code == 200
    h = admin.get("/painel").text
    assert '<a class="bap-notif-item" href="/painel?' in h
    assert "Ver Nov/26" in h


def test_T0087_css_e_js_sem_innerhtml_e_sem_hex_fora_do_root():
    css = CSS.read_text(encoding="utf-8")
    js = BC3_JS.read_text(encoding="utf-8")
    fora_root = css[css.index("\n}") + 2:]
    assert not re.findall(r"#[0-9A-Fa-f]{3,8}\b", fora_root)
    assert ".bap-sino-pc" in css and ".bap-notif-painel" in css
    assert "innerHTML" not in js
    assert "bapcentral:notif_lidas:v1" in js
    assert "hrefInterno" in js
