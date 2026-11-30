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
    assert f'data-url="/farol/{rid}/parcial.png?q=acum"' in barra
    assert len(re.findall(r"Gerar PDF", h)) == 1
    assert "Baixar PDF" not in h
    assert h.index("Período") < h.index("parcial-barra")          # abas em cima, ações embaixo


def test_RN_GER_018_perfil_sem_acesso_nao_ve_a_parcial_nem_baixa(com_parciais):
    vendas = _cli_de(com_parciais, "vendas")
    diretor = _cli_de(com_parciais, "diretor")
    for rota in ("parcial.png", "parcial.pdf"):
        assert vendas.get(f"/farol/pv_pedidos/{rota}?q=acum").status_code == 403
        assert diretor.get(f"/farol/pl_entregas/{rota}?q=acum").status_code == 403   # lista cliente
        assert diretor.get(f"/farol/pv_pedidos/{rota}?q=acum").status_code == 200
    assert vendas.get("/farol/pv_pedidos/parcial").status_code == 403
    assert diretor.get("/farol/pl_entregas/parcial").status_code == 403
    assert diretor.get("/farol/pl_entregas/exportar?aba=entregas&formato=pdf").status_code == 403
    assert "Parcial para o WhatsApp" not in diretor.get("/farol/pl_entregas").text


def test_script_envia_com_web_share_e_nao_trata_cancelamento_como_erro():
    import pathlib
    js = (pathlib.Path(__file__).parent.parent / "app/static/parcial.js").read_text(encoding="utf-8")
    assert "navigator.canShare" in js and "navigator.share" in js and "AbortError" in js
