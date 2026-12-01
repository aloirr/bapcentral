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
    return {"rotulo": "Parcial NOV/26 · resultado até 29/11/2026",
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
def test_RN_GER_001_pdfs_pessoas_so_admin_gerente(com_rh, perfil):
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
    for botao in ("Enviar parcial", "PDF de cada pessoa", "Exportar para o RH"):
        assert botao in h
    assert h.index("Enviar parcial") < h.index("PDF de cada pessoa") < h.index("Exportar para o RH")
    assert "Enviar a parcial (Parcial NOV/26 · resultado até 29/11/2026) para 3 pessoas" in h
    assert "último envio" not in h                                 # §10.15.3: a linha fica na página dos PDFs
    pag = c.get(PDFS).text
    assert pag.count("Baixar PDF") == 3 and "Baixar todos (.zip)" in pag and " KB<" not in pag
    pag = re.sub(r"<[^>]+>", "", pag)                           # cada trecho da linha vai num span (sem quebra)
    assert "Parcial NOV/26 · resultado até 29/11/2026 · último envio 30/11 09h10" in pag
    assert "último envio 30/11 09h10 · 18 enviados · 2 sem e-mail" in pag and "falhas" not in pag
    assert "parcial_202611_p02.pdf" in one.headers["content-disposition"]
    assert "parcial_202611_p01.pdf" in arq.namelist()


@pytest.mark.parametrize("perfil", OUTROS)
def test_RN_GER_001_rh_export_so_admin_gerente_outros_sem_acesso(com_rh, perfil):
    c = _cli_de(com_rh, perfil)
    for url in (RH, ZIP, PDFS, PDFS + "/p01.pdf"):
        assert c.get(url).status_code in (403, 404), url
    h = c.get("/farol/vc_meta")
    for t in ("Enviar parcial", "PDF de cada pessoa", "Exportar para o RH", "rh.xlsx", "último envio"):
        assert t not in h.text
    r = c.post("/farol/vc_meta/envio", data={"csrf": token_form(c, "/senha")}, follow_redirects=False)
    assert r.status_code in (403, 404)
    assert com_rh.get("/api/envios?desde=0", headers=H).json()["linhas"] == []


def test_envio_parcial_409_pendente_mesmo_mes(com_rh):
    csrf = token_form(com_rh, "/farol/vc_meta")
    r = com_rh.post("/farol/vc_meta/envio", data={"csrf": csrf}, follow_redirects=True)
    assert r.status_code == 200
    h = com_rh.get("/farol/vc_meta").text
    assert h.count("Envio pedido; aguardando o PC.") == 1 and "Enviar parcial" not in h     # um aviso só; o botão some
    assert com_rh.get(PDFS).text.count("Envio pedido; aguardando o PC.") == 1
    r = com_rh.post("/farol/vc_meta/envio", data={"csrf": token_form(com_rh, "/farol/vc_meta/pdfs")},
                    headers={"accept": "application/json"})
    assert r.status_code == 409
    r = com_rh.post("/farol/vc_meta/envio", data={"csrf": token_form(com_rh, "/farol/vc_meta/pdfs")},
                    follow_redirects=True)                      # navegador: volta à página com o aviso
    assert r.status_code == 200 and "Envio pedido; aguardando o PC." in r.text                                    # §10.15.2: pendente do mesmo mês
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
        assert "último envio" not in admin.get(PDFS).text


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


def test_anexos_herdados_junto_do_farol(admin):
    from datetime import datetime, timedelta
    from zoneinfo import ZoneInfo
    from conftest import por_farol
    agora = lambda h: (datetime.now(ZoneInfo("America/Manaus")) - timedelta(hours=h)).replace(microsecond=0).isoformat()  # noqa: E731
    p = _pacote()
    p["gerado_em"] = agora(20)
    assert por_farol(admin, p)[0].status_code == 200
    p2 = deepcopy(p)
    p2["gerado_em"] = agora(0)
    r, _ = por_farol(admin, p2, omitir=("vc_meta",), manter=("vc_meta",))
    assert r.status_code == 200 and r.json()["herdados"] == ["vc_meta"]
    assert admin.get(RH).status_code == 200 and admin.get(ZIP).status_code == 200
    assert admin.get(PDFS + "/p01.pdf").content[:4] == b"%PDF"


def test_envio_sem_a_chave_envio_parcial_sem_botao_e_409(admin):
    p = _pacote()
    del p["relatorios"]["vc_meta"]["envio_parcial"]
    assert postar(admin, p).status_code == 200
    h = admin.get("/farol/vc_meta").text
    assert "Enviar parcial" not in h and "PDF de cada pessoa" in h        # os PDFs seguem pelo anexo próprio
    assert "Enviar parcial" not in admin.get(PDFS).text
    r = admin.post("/farol/vc_meta/envio", data={"csrf": token_form(admin, "/farol/vc_meta")})
    assert r.status_code == 409
    assert admin.get("/api/envios?desde=0", headers=H).json()["linhas"] == []


def test_anexo_grande_demais_e_invalido():
    assert pacotes._rh_ok("vc_meta", {"rotulo": "x", "xlsx": _xlsx_b64()})
    assert not pacotes._rh_ok("vc_meta", {"rotulo": "x", "xlsx": "UEsDBA" + "A" * pacotes.MAX_XLSX_B64})
    assert pacotes._envio_ok("vc_meta", {"ultimo": {**ENVIO["ultimo"], "status": "em_andamento"}})
    grande = {"rotulo": "x", "itens": [{"id": "p01", "rotulo": "a", "pdf": base64.b64encode(PDF + b"x" * pacotes.MAX_PDF_B64).decode()}]}
    assert not pacotes._pdfs_ok("vc_meta", grande)
    assert not pacotes._pdfs_ok("vc_meta", {"rotulo": "x", "itens": _pdfs(81)["itens"]})


def test_envio_parcial_em_andamento_aceita_feito_em_nulo():
    u = {**ENVIO["ultimo"], "status": "em_andamento", "feito_em": None}
    assert pacotes._envio_ok("vc_meta", {"ultimo": u})
    assert not pacotes._envio_ok("vc_meta", {"ultimo": {**u, "status": "enviado"}})


def test_pdfs_total_acima_do_teto_em_caracteres_base64(monkeypatch):
    monkeypatch.setattr(pacotes, "MAX_PDFS_TOTAL_B64", 60)
    assert not pacotes._pdfs_ok("vc_meta", _pdfs(3))
    assert pacotes._pdfs_ok("vc_meta", _pdfs(1))


def test_enviar_parcial_depende_da_chave_envio_parcial(admin):
    p = _pacote()
    del p["relatorios"]["vc_meta"]["pdfs_pessoas"]
    p["relatorios"]["vc_meta"]["envio_parcial"] = {"ultimo": None}        # o robô novo manda null quando nunca houve envio
    assert postar(admin, p).status_code == 200
    h = admin.get("/farol/vc_meta").text
    assert "Enviar parcial" in h and "PDF de cada pessoa" not in h
    assert "Enviar a parcial do mês para cada colaborador com e-mail cadastrado?" in h
    assert admin.get(PDFS).status_code == 404
    assert admin.post("/farol/vc_meta/envio", data={"csrf": token_form(admin, "/farol/vc_meta")},
                      follow_redirects=False).status_code == 303
    assert len(admin.get("/api/envios?desde=0", headers=H).json()["linhas"]) == 1


def test_409_redireciona_so_para_dentro_do_farol_de_metas(com_rh):
    com_rh.post("/farol/vc_meta/envio", data={"csrf": token_form(com_rh, "/farol/vc_meta")})
    for ref, destino in (("https://exemplo.invalido/farol/vc_meta", "/farol/vc_meta"), ("//exemplo.invalido/farol/vc_meta", "/farol/vc_meta"),
                         ("/farol/vc_meta/pdfs", "/farol/vc_meta/pdfs"), ("/painel", "/farol/vc_meta"), ("", "/farol/vc_meta")):
        r = com_rh.post("/farol/vc_meta/envio", data={"csrf": token_form(com_rh, "/farol/vc_meta")},
                        headers={"referer": ref}, follow_redirects=False)
        assert r.status_code == 303 and r.headers["location"] == destino, ref
