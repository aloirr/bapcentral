"""T-0062: botões Enviar parcial e Gerar PDF na parcial dos três faróis; PNG, PDF e exportação funcionando.
Fixture fictícia (nenhum dado real)."""
import io
import re

import pytest
from conftest import postar
from test_T0026_parcial_exportar import _pacote
from test_abas import _cli_de

ABAS = {"pv_pedidos": "pedidos", "vc_visitas": "dia", "pl_entregas": "entregas"}
RIDS = tuple(ABAS)


def _pdf_abre(dados):
    assert dados[:5] == b"%PDF-" and b"%%EOF" in dados[-1024:]
    try:
        from pypdf import PdfReader
    except ImportError:
        return
    assert len(PdfReader(io.BytesIO(dados)).pages) >= 1


@pytest.fixture
def com_parciais(admin):
    assert postar(admin, _pacote()).status_code == 200
    return admin


@pytest.mark.parametrize("rid", RIDS)
@pytest.mark.parametrize("q", ("acum", "d1", "hoje"))
def test_parcial_png_e_pdf_abrem(com_parciais, rid, q):
    r = com_parciais.get(f"/farol/{rid}/parcial.png?q={q}")
    assert r.status_code == 200 and r.headers["content-type"].startswith("image/png")
    r = com_parciais.get(f"/farol/{rid}/parcial.pdf?q={q}")
    assert r.status_code == 200
    _pdf_abre(r.content)


@pytest.mark.parametrize("rid", RIDS)
def test_exportar_xlsx_e_pdf_dos_tres_farois(com_parciais, rid):
    from openpyxl import load_workbook
    r = com_parciais.get(f"/farol/{rid}/exportar?aba={ABAS[rid]}&formato=xlsx")
    assert r.status_code == 200
    assert len(load_workbook(io.BytesIO(r.content)).worksheets) >= 1
    r = com_parciais.get(f"/farol/{rid}/exportar?aba={ABAS[rid]}&formato=pdf")
    assert r.status_code == 200
    _pdf_abre(r.content)


@pytest.mark.parametrize("rid", RIDS)
def test_botoes_na_ordem_e_numa_barra_so(com_parciais, rid):
    h = com_parciais.get(f"/farol/{rid}/parcial").text
    assert h.count('class="parcial-barra"') == 1
    barra = h[h.index('class="parcial-barra"'):]
    barra = barra[:barra.index("</div>")]
    pos = [barra.index(t) for t in ("Enviar parcial", "Copiar imagem", "Baixar imagem", "Gerar PDF")]
    assert pos == sorted(pos)
    assert 'id="enviar"' in barra and "bc3-bt-verde" in barra.split("Enviar parcial")[0].split("<button")[-1]
    q0 = "hoje" if rid == "pl_entregas" else "acum"
    assert f'data-url="/farol/{rid}/parcial.png?q={q0}"' in barra
    assert len(re.findall(r"Gerar PDF", h)) == 1
    assert "Baixar PDF" not in h
    assert h.index("Período") < h.index("parcial-barra")          # abas em cima, ações embaixo


def test_RN_GER_018_perfil_sem_acesso_nao_ve_a_parcial_nem_baixa(com_parciais):
    vendas = _cli_de(com_parciais, "vendas")
    diretor = _cli_de(com_parciais, "diretor")
    assert vendas.get("/farol/pv_pedidos/parcial.pdf?q=acum").status_code == 403
    assert diretor.get("/farol/pl_entregas/parcial.pdf?q=acum").status_code == 403   # lista cliente
    assert diretor.get("/farol/pv_pedidos/parcial.pdf?q=acum").status_code == 200
    assert vendas.get("/farol/pv_pedidos/parcial").status_code == 403
    assert diretor.get("/farol/pl_entregas/parcial").status_code == 403
    assert diretor.get("/farol/pl_entregas/exportar?aba=entregas&formato=pdf").status_code == 403
    assert "Parcial para o WhatsApp" not in diretor.get("/farol/pl_entregas").text


def test_script_envia_com_web_share_e_nao_trata_cancelamento_como_erro():
    import pathlib
    js = (pathlib.Path(__file__).parent.parent / "app/static/parcial.js").read_text(encoding="utf-8")
    assert "navigator.canShare" in js and "navigator.share" in js and "AbortError" in js


# ----------------------------------------------------------------------------- 2ª rodada: paridade com o PC
def _linhas_xlsx(dados):
    from openpyxl import load_workbook
    ws = load_workbook(io.BytesIO(dados)).worksheets[0]
    return ws, [c.value for c in ws[1]]


def test_parcial_de_entregas_abre_em_hoje_e_hoje_vem_primeiro(com_parciais):
    h = com_parciais.get("/farol/pl_entregas/parcial").text
    abas = re.findall(r'<a href="/farol/pl_entregas/parcial\?q=(\w+)" class="(on)?"', h)
    assert [k for k, _ in abas] == ["hoje", "d1", "acum"] and abas[0][1] == "on"
    assert "parcial.png?q=hoje" in h
    # explícito vale
    assert "parcial.png?q=acum" in com_parciais.get("/farol/pl_entregas/parcial?q=acum").text


@pytest.mark.parametrize("rid", ("pv_pedidos", "vc_visitas"))
def test_parcial_dos_outros_farois_segue_em_acumulado(com_parciais, rid):
    h = com_parciais.get(f"/farol/{rid}/parcial").text
    assert [k for k in re.findall(r"parcial\?q=(\w+)\"", h)] == ["acum", "d1", "hoje"]
    assert "parcial.png?q=acum" in h


def test_RN_GER_013_com_fora_da_base_ligado_os_cartoes_da_aba_saem(admin):
    from test_T0029_ignorar_fora_da_base import _pacote_com_fora_da_base
    from app.tabelas import AVISO_CARTOES
    assert postar(admin, _pacote_com_fora_da_base()[0]).status_code == 200
    assert AVISO_CARTOES in admin.get("/farol/pv_pedidos?aba=pedidos&fora=1").text
    assert AVISO_CARTOES not in admin.get("/farol/pv_pedidos?aba=pedidos").text


def test_juntas_gerar_com_data_primeiro_e_analitico_na_lista_do_pc():
    from app import tabelas
    g = tabelas.GRADE
    for nome in ("Gerar separação CD", "Gerar reversa de lojas"):
        assert g[("pv_pedidos", nome)]["grade"][0] == "DATA"
    a = g[("pv_pedidos", "Analítico produto")]["grade"]
    assert a == ("PEDIDO", "DATA", "CIDADE", "FILIAL", "FORN.", "CÓD. PROD.", "QTD", "EST. FRW", "ATENDIDO", "FALTA")
    assert len(a) <= 10


OCULTA_ESPERADA = {"pv_pedidos": "CHAVE", "vc_visitas": "CHAVE", "pl_entregas": "TOM SLA"}


@pytest.mark.parametrize("rid", RIDS)
def test_exportar_xlsx_leva_as_colunas_ocultas_como_o_pc(com_parciais, rid):
    _, cab = _linhas_xlsx(com_parciais.get(f"/farol/{rid}/exportar?aba={ABAS[rid]}&formato=xlsx").content)
    assert len(cab) == len(set(cab)) and OCULTA_ESPERADA[rid] in cab


def test_xlsx_de_farol_sem_parcial_segue_sem_as_ocultas(admin):
    from fretes_fixture import pacote_fretes
    from app import tabelas
    assert postar(admin, pacote_fretes()).status_code == 200
    r = admin.get("/farol/pl_fretes/exportar?aba=notas&formato=xlsx")
    assert r.status_code == 200
    _, cab = _linhas_xlsx(r.content)
    assert "MÊS" not in cab                       # coluna oculta de "Notas com frete" (tabelas.COLUNAS)
    assert tabelas.COLUNAS["Notas com frete"][0][2] is True


def test_exportar_entregas_pinta_o_sla_pelo_tom(com_parciais):
    from openpyxl import load_workbook
    from app.tabelas import PALETA_TOM
    r = com_parciais.get("/farol/pl_entregas/exportar?aba=entregas&formato=xlsx")
    ws = load_workbook(io.BytesIO(r.content)).worksheets[0]
    cab = [c.value for c in ws[1]]
    j, jt = cab.index("SLA"), cab.index("TOM SLA")
    pintadas = 0
    for row in ws.iter_rows(min_row=2):
        tom = str(row[jt].value or "").strip().lower()
        if tom in PALETA_TOM and row[j].value not in (None, ""):
            fundo = PALETA_TOM[tom][0].lstrip("#").upper()
            assert row[j].fill.fgColor.rgb.endswith(fundo), (tom, row[j].fill.fgColor.rgb)
            pintadas += 1
    assert pintadas >= 1


def _pacote_de(gerado_em):
    p = _pacote()
    p["gerado_em"] = gerado_em
    return p


def test_pagina_da_parcial_mostra_a_hora_do_pacote_e_o_selo_so_quando_velho(admin):
    from datetime import datetime, timedelta, timezone
    from app import pacotes
    manaus = timezone(timedelta(hours=-4))
    agora = datetime.now(manaus)
    velho = (agora - timedelta(hours=pacotes.HERDA_HORAS + 4)).isoformat(timespec="seconds")
    novo = (agora - timedelta(hours=1)).isoformat(timespec="seconds")
    assert postar(admin, _pacote_de(velho)).status_code == 200
    h = admin.get("/farol/pv_pedidos/parcial").text
    assert 'class="bc3-quando"' in h and 'class="bc3-selo"' in h and "Desatualizado" in h
    assert postar(admin, _pacote_de(novo)).status_code == 200
    h = admin.get("/farol/pv_pedidos/parcial").text
    assert 'class="bc3-quando"' in h and 'class="bc3-selo"' not in h


def test_colunas_ocultas_so_no_excel_o_pdf_segue_legivel(com_parciais):
    assert b"TOM SLA" not in com_parciais.get("/farol/pl_entregas/exportar?aba=entregas&formato=pdf").content


def test_csp_da_parcial_aceita_blob_na_imagem(com_parciais):
    csp = com_parciais.get("/farol/pv_pedidos/parcial").headers["content-security-policy"]
    assert "img-src 'self' blob:" in csp and "default-src 'self'" in csp and "frame-ancestors 'none'" in csp
