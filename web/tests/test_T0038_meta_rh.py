"""T-0038: Farol de Metas no site: Exportar para o RH, PDF de cada pessoa e pedido de envio da parcial
(só admin e gerente; RN-GER-001, decisão 4 A; quem envia é o robô, o site só guarda o pedido).
Pacote fictício (nomes inventados, sem dado pessoal)."""
import base64
import io
import re
import zipfile
from copy import deepcopy

import pytest
from conftest import TOKEN, postar, token_form
from painel22_fixture import pacote_completo
from test_abas import _cli_de

from app import pacotes

OUTROS = ("diretor", "vendas", "pre_venda", "pos_venda", "analista", "trade")
RH, ZIP, PDFS = "/farol/vc_meta/rh.xlsx", "/farol/vc_meta/pdfs.zip", "/farol/vc_meta/pdfs"
H = {"Authorization": f"Bearer {TOKEN}"}
PDF = b"%PDF-1.4\n% ficticio\n"


def _xlsx_b64():
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        z.writestr("a.txt", "fictício")
    return base64.b64encode(b.getvalue()).decode()


def _pdfs(n=3):
    return {"rotulo": "Parcial de nov/2026",
            "itens": [{"id": f"p{i:02d}", "rotulo": f"Colaborador Fictício {i}",
                       "pdf": base64.b64encode(PDF + bytes([i])).decode()} for i in range(1, n + 1)]}


ENVIO = {"ultimo": {"id": "e1", "pedido_em": "2026-11-30T08:50:00-04:00", "login_pediu": "ger.ficticio",
                    "feito_em": "2026-11-30T09:10:00-04:00", "status": "enviado", "enviados": 18, "sem_email": 2,
                    "falhas": 0}}


def _pacote(**extra):
    p = deepcopy(pacote_completo())
    m = p["relatorios"]["vc_meta"]
    m["rh_export"] = {"rotulo": "Exportar para o RH · nov/2026", "xlsx": _xlsx_b64()}
    m["pdfs_pessoas"] = _pdfs()
    m["envio_parcial"] = deepcopy(ENVIO)
    m.update(extra)
    return p


@pytest.fixture
def com_rh(admin):
    assert postar(admin, _pacote()).status_code == 200
    return admin


def test_sem_parcial_em_imagem_no_farol_de_metas(com_rh):
    assert com_rh.get("/farol/vc_meta/parcial").status_code in (403, 404)
    assert "Parcial BAP" not in com_rh.get("/farol/vc_meta").text
    p = _pacote(parciais={"acum": {"rotulo": "x", "png": "AAAA"}})
    assert pacotes.validar(p)                                     # imagem no vc_meta não é mais aceita


@pytest.mark.parametrize("perfil", ("admin", "gerente"))
def test_RN_GER_001_downloads_de_admin_e_gerente(com_rh, perfil):
    c = _cli_de(com_rh, perfil)
    r = c.get(RH)
    assert r.status_code == 200 and zipfile.ZipFile(io.BytesIO(r.content)).testzip() is None
    assert "resultado_rh_202611_" in r.headers["content-disposition"] and r.headers["cache-control"] == "no-store"
    z = c.get(ZIP)
    assert z.status_code == 200
    arq = zipfile.ZipFile(io.BytesIO(z.content))
    assert len(arq.namelist()) == 3 and all(arq.read(n)[:4] == b"%PDF" for n in arq.namelist())
    one = c.get(PDFS + "/p02.pdf")
    assert one.status_code == 200 and one.content[:5] == b"%PDF-" and c.get(PDFS + "/p99.pdf").status_code == 404
    h = c.get("/farol/vc_meta").text
    for botao in ("Enviar parcial", "Gerar PDF", "Exportar para o RH"):
        assert botao in h
    assert h.index("Enviar parcial") < h.index("Gerar PDF") < h.index("Exportar para o RH")
    assert "Último envio" not in h                                 # §10.15.3: a linha fica na página dos PDFs
    pag = c.get(PDFS).text
    assert pag.count("Baixar PDF") == 3 and "Baixar todos (.zip)" in pag and "KB" in pag
    assert "Último envio: 30/11 09h10 · 18 enviados · 2 sem e-mail · 0 falhas" in pag
    assert "parcial_202611_p02.pdf" in one.headers["content-disposition"]
    assert "parcial_202611_p01.pdf" in arq.namelist()


@pytest.mark.parametrize("perfil", OUTROS)
def test_RN_GER_001_outros_perfis_sem_botao_e_sem_acesso(com_rh, perfil):
    c = _cli_de(com_rh, perfil)
    for url in (RH, ZIP, PDFS, PDFS + "/p01.pdf"):
        assert c.get(url).status_code in (403, 404), url
    h = c.get("/farol/vc_meta")
    for t in ("Enviar parcial", "Gerar PDF", "Exportar para o RH", "rh.xlsx", "Último envio"):
        assert t not in h.text
    r = c.post("/farol/vc_meta/envio", data={"csrf": token_form(c, "/senha")}, follow_redirects=False)
    assert r.status_code in (403, 404)
    assert com_rh.get("/api/envios?desde=0", headers=H).json()["linhas"] == []


def test_fila_de_envios_grava_nao_duplica_e_o_robo_confirma(com_rh):
    csrf = token_form(com_rh, "/farol/vc_meta")
    r = com_rh.post("/farol/vc_meta/envio", data={"csrf": csrf}, follow_redirects=True)
    assert r.status_code == 200 and "Pedido registrado; o robô envia na próxima rodada." in r.text
    assert "aguardando o PC" in com_rh.get("/farol/vc_meta").text
    r = com_rh.post("/farol/vc_meta/envio", data={"csrf": token_form(com_rh, "/farol/vc_meta")},
                    headers={"accept": "application/json"})
    assert r.status_code == 409                                    # §10.15.2: pendente do mesmo mês
    assert com_rh.post("/farol/vc_meta/envio", data={"csrf": "errado"}).status_code == 403
    assert com_rh.get("/api/envios?desde=0").status_code == 401
    assert com_rh.post("/api/envios/confirmar", json={}).status_code == 401
    d = com_rh.get("/api/envios?desde=0", headers=H).json()
    assert len(d["linhas"]) == 1
    p = d["linhas"][0]
    assert p["tipo"] == "envio_parcial_meta" and p["seq"] == 1 and p["mes"] == "2026-11" and p["login"] == "admin.teste"
    assert p["status"] == "pendente" and re.fullmatch(r"[0-9a-f]{16}", p["id"]) and p["quando"].endswith("-04:00")
    ok = com_rh.post("/api/envios/confirmar", headers=H,
                     json={"epoca": d["epoca"], "resultados": [{"seq": 1, "status": "aplicada"}]})
    assert ok.json()["gravados"] == 1
    assert com_rh.get("/api/envios?desde=0", headers=H).json()["linhas"][0]["status"] == "aplicada"
    # confirmado: um pedido novo é aceito (seq 2); a fila das edições não recebe nada
    com_rh.post("/farol/vc_meta/envio", data={"csrf": token_form(com_rh, "/farol/vc_meta")})
    assert [x["seq"] for x in com_rh.get("/api/envios?desde=0", headers=H).json()["linhas"]] == [1, 2]
    assert com_rh.get("/api/edicoes?desde=0", headers=H).json()["linhas"] == []


@pytest.mark.parametrize("campo,ruim", [
    ("rh_export", {"rotulo": "x", "xlsx": base64.b64encode(b"nao e zip").decode()}),
    ("rh_export", {"rotulo": "x" * 81, "xlsx": "UEsDBA=="}),
    ("rh_export", {"rotulo": "fulano@exemplo.com", "xlsx": "UEsDBA=="}),
    ("rh_export", {"rotulo": "ref 12345678", "xlsx": "UEsDBA=="}),
    ("pdfs_pessoas", {"rotulo": "x", "itens": [{"id": "p01", "rotulo": "a", "pdf": base64.b64encode(b"nada").decode()}]}),
    ("pdfs_pessoas", {"rotulo": "x", "itens": [{"id": "p01", "rotulo": "a@b.c", "pdf": base64.b64encode(PDF).decode()}]}),
    ("pdfs_pessoas", {"rotulo": "x", "itens": [{"id": "zz", "rotulo": "a", "pdf": base64.b64encode(PDF).decode()}]}),
    ("pdfs_pessoas", {"rotulo": "x", "itens": []}),
    ("envio_parcial", {"ultimo": {**ENVIO["ultimo"], "status": "talvez"}}),
    ("envio_parcial", {"ultimo": {**ENVIO["ultimo"], "enviados": "18"}}),
    ("envio_parcial", {"ultimo": {**ENVIO["ultimo"], "extra": 1}}),
    ("rh_export", {"rotulo": "ref 1234-5678 9", "xlsx": "UEsDBA=="}),
    ("pdfs_pessoas", {"rotulo": "x", "itens": [{"id": "p1", "rotulo": "a", "pdf": base64.b64encode(PDF).decode()}]}),
])
def test_anexo_invalido_descarta_so_o_anexo_e_o_farol_entra(admin, campo, ruim):
    p = _pacote()
    p["relatorios"]["vc_meta"][campo] = ruim
    assert postar(admin, p).status_code == 200
    assert admin.get("/farol/vc_meta").status_code == 200
    chave = {"rh_export": RH, "pdfs_pessoas": ZIP}.get(campo)
    if chave:
        assert admin.get(chave).status_code == 404
    else:
        assert "Último envio" not in admin.get(PDFS).text


def test_anexos_em_outro_farol_sao_descartados_e_nao_vazam(admin):
    from farol_fixture import pacote_tres_farois
    p = pacote_tres_farois()
    outro = "vc_visitas"
    p["relatorios"][outro]["rh_export"] = {"rotulo": "x", "xlsx": _xlsx_b64()}
    p["relatorios"][outro]["pdfs_pessoas"] = _pdfs()
    assert postar(admin, p).status_code == 200
    h = admin.get(f"/farol/{outro}").text
    assert "rh_export" not in h and "pdfs_pessoas" not in h
    assert not pacotes._rh_ok(outro, {"rotulo": "x", "xlsx": _xlsx_b64()}) and not pacotes._pdfs_ok(outro, _pdfs())


def test_anexos_fora_do_json_do_farol_e_do_html(com_rh):
    h = com_rh.get("/farol/vc_meta").text
    for t in ("rh_export", "pdfs_pessoas", "envio_parcial", "ger.ficticio"):
        assert t not in h


def test_anexos_na_limpeza_e_heranca(admin):
    assert postar(admin, _pacote()).status_code == 200
    p2 = _pacote()
    del p2["relatorios"]["vc_meta"]["rh_export"], p2["relatorios"]["vc_meta"]["pdfs_pessoas"]
    assert postar(admin, p2).status_code == 200
    assert admin.get(RH).status_code == 404 and admin.get(ZIP).status_code == 404


def test_anexo_grande_demais_e_invalido():
    assert pacotes._rh_ok("vc_meta", {"rotulo": "x", "xlsx": _xlsx_b64()})
    assert not pacotes._rh_ok("vc_meta", {"rotulo": "x", "xlsx": "UEsDBA" + "A" * pacotes.MAX_XLSX_B64})
    assert pacotes._envio_ok("vc_meta", {"ultimo": {**ENVIO["ultimo"], "status": "em_andamento"}})
    grande = {"rotulo": "x", "itens": [{"id": "p01", "rotulo": "a", "pdf": base64.b64encode(PDF + b"x" * pacotes.MAX_PDF_BYTES).decode()}]}
    assert not pacotes._pdfs_ok("vc_meta", grande)
    assert not pacotes._pdfs_ok("vc_meta", {"rotulo": "x", "itens": _pdfs(81)["itens"]})
