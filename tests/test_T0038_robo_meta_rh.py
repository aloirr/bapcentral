"""T-0038 (etapa 1) — robô: Exportar para o RH, PDFs por pessoa e fila de
envio da parcial (contrato relatorio.md §10.15; docs/desenho/T-0038.md).

Sem Outlook, sem rede e sem planilha real: `bap_visual` e `email_parcial`
viram módulos falsos (sys.modules) e o `relatorios_nucleo` tem as funções
de dado trocadas por monkeypatch. Dados 100% fictícios (regra 6): os e-mails
usam o domínio reservado `exemplo.invalid` e só existem na memória do teste.

Regras: RN-GER-001 (meta RH só no Exportar para o RH, no e-mail e na parcial
de RV), RN-GER-007 (na RV hoje fica fora: o período termina ontem), regra 6
(sem dado pessoal no pacote nem no log) e regra 9 (o e-mail sai do PC).
"""
import base64
import io
import json
import logging
import re
import sys
import zipfile
from datetime import date, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace

import pytest

import bap_automation as ba
import relatorios_nucleo as rn

HOJE = date(2026, 11, 30)               # segunda-feira; ontem = 29/11/2026
ONTEM = f"{HOJE - timedelta(days=1):%d/%m/%Y}"
BASE, TOKEN = "https://site-ficticio.invalid", "tok-ficticio"
RX_8_DIGITOS = re.compile(r"\d{8,}")

PESSOAS = [   # fictícias; e-mail só na memória do PC
    {"cargo": "GERENTE", "nome": "GERENTE FICTICIO ALFA", "cod": "",
     "email": "g.alfa@exemplo.invalid"},
    {"cargo": "SUPERVISOR", "nome": "SUPERVISOR FICTICIO BETA", "cod": "",
     "email": "s.beta@exemplo.invalid"},
    {"cargo": "VENDEDOR", "nome": "000123 - VENDEDOR FICTICIO GAMA",
     "cod": "123", "email": "v.gama@exemplo.invalid"},
    {"cargo": "VENDEDOR", "nome": "VENDEDOR FICTICIO DELTA", "cod": "456",
     "email": ""},                                   # sem e-mail cadastrado
]


def _sem_pessoal(texto: str) -> bool:
    """Regra 6 / §10.15.4: nenhum '@' e nenhuma sequência de 8 dígitos ou mais
    depois de tirar '.', '-', espaço e parênteses."""
    limpo = re.sub(r"[.\- ()]", "", texto)
    return "@" not in texto and not RX_8_DIGITOS.search(limpo)


def _xlsx_bytes() -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("[Content_Types].xml", "<Types/>")
        z.writestr("xl/workbook.xml", "<workbook/>")
    return buf.getvalue()


# ------------------------------------------------------------------ apoio
@pytest.fixture
def nucleo_falso(monkeypatch):
    """Troca as funções de dado do relatorios_nucleo: nada de planilha."""
    vistos = {"ctx": []}

    def contexto(raiz, hoje=None, log=None, params=None):
        ctx = SimpleNamespace(raiz=Path(raiz), hoje=hoje or HOJE, log=log,
                              params=dict(params or {}))
        vistos["ctx"].append(ctx)
        return ctx

    def exportar_rh(ctx, parcial=None):
        # o mesmo corte do rn._exportar_rh: resultado até ONTEM (RN-GER-007)
        return {"titulo": "Resultado da Equipe · RH", "competencia": "2026-11",
                "resultado_ate": f"{ctx.hoje - timedelta(days=1):%d/%m/%Y}",
                "tabelas": [{"titulo": "RV", "colunas": [{"nome": "META RH"}],
                             "linhas": [[777123.45]]}]}

    monkeypatch.setattr(rn, "Contexto", contexto)
    monkeypatch.setattr(rn, "exportar_rh", exportar_rh)
    monkeypatch.setattr(rn, "destinatarios_parcial",
                        lambda ctx, raiz=None: [dict(p) for p in PESSOAS])
    monkeypatch.setattr(rn, "meta_do_periodo",
                        lambda ctx: {"competencia": "2026-11", "acomp": {}})
    return vistos


@pytest.fixture
def visual_falso(monkeypatch):
    chamadas = []

    def _exportar_excel_rv(rel, arq):
        chamadas.append((rel, Path(arq)))
        Path(arq).write_bytes(_xlsx_bytes())
        return Path(arq)

    monkeypatch.setitem(sys.modules, "bap_visual",
                        SimpleNamespace(_exportar_excel_rv=_exportar_excel_rv))
    return chamadas


class EmailFalso:
    """O email_parcial sem Outlook: conta as chamadas."""

    def __init__(self, outlook=True, erros=0, preparar_tamanho=200):
        self.outlook, self.erros, self.tam = outlook, erros, preparar_tamanho
        self.preparou, self.enviou, self.kw = [], [], []

    def preparar(self, raiz, params, pessoas, pasta=None, log=None):
        self.preparou.append((params, [p["nome"] for p in pessoas], pasta))
        pasta = Path(pasta) if pasta else Path(raiz) / "_pdfs_falsos"
        pasta.mkdir(parents=True, exist_ok=True)
        itens = []
        for n, p in enumerate(pessoas, 1):
            arq = pasta / f"parcial_{n}.pdf"
            arq.write_bytes(b"%PDF-1.4\n" + b"0" * self.tam + b"\n%%EOF\n")
            itens.append({"pessoa": p, "anexo": str(arq)})
        return itens

    def enviar(self, itens, revisar=False, log=None, **kw):
        self.enviou.append((len(itens), revisar))
        self.kw.append(kw)
        nomes = [i["pessoa"]["nome"] for i in itens]
        if kw.get("so_outlook") and not self.outlook:   # = email_parcial
            return {"enviados": [], "abertos": [], "eml": [],
                    "erros": [f"{n}: sem_outlook" for n in nomes],
                    "metodo": "sem_outlook"}
        return {"enviados": nomes[self.erros:],
                "erros": [(n, "falha fictícia") for n in nomes[:self.erros]]}

    def _outlook_pronto(self):
        return (object(), None) if self.outlook else (None, "sem Outlook")


@pytest.fixture
def email_falso(monkeypatch):
    def instalar(**kw):
        ep = EmailFalso(**kw)
        monkeypatch.setitem(sys.modules, "email_parcial", ep)
        return ep
    return instalar


class SiteFalso:
    """GET /api/envios e POST /api/envios/confirmar (contrato §10.15.2)."""

    def __init__(self, linhas, epoca="ep-1", confirma=200):
        self.linhas, self.epoca, self.confirma = linhas, epoca, confirma
        self.confirmados = []

    def get(self, url, params=None, headers=None, timeout=None):
        assert url == f"{BASE}/api/envios"
        assert headers["Authorization"] == f"Bearer {TOKEN}"
        ls = [dict(x) for x in self.linhas if x["seq"] > params["desde"]]
        return SimpleNamespace(status_code=200, json=lambda: {
            "epoca": self.epoca, "linhas": ls,
            "ate_seq": ls[-1]["seq"] if ls else params["desde"],
            "mais": False})

    def post(self, url, json=None, headers=None, timeout=None):
        assert url == f"{BASE}/api/envios/confirmar"
        self.confirmados.append(json)
        if self.confirma == 200:
            for r in json["resultados"]:
                for x in self.linhas:
                    if x["seq"] == r["seq"]:
                        x["status"] = r["status"]
        return SimpleNamespace(status_code=self.confirma)


def _pedido(seq=1, id_="8f2c4b1e9a0d4c7f", tipo="envio_parcial_meta",
            mes="2026-11"):
    return {"id": id_, "seq": seq, "tipo": tipo, "login": "admin1",
            "quando": "2026-11-30T09:10:00-04:00", "mes": mes,
            "status": "pendente"}


# ================================================== 1. rh_export_web (§10.15.4)
def test_RN_GER_001_rh_export_devolve_rotulo_e_xlsx_zip_valido(
        tmp_path, nucleo_falso, visual_falso):
    rh = ba.rh_export_web(tmp_path, HOJE)
    assert set(rh) == {"rotulo", "xlsx"}
    dados = base64.b64decode(rh["xlsx"], validate=True)
    assert dados.startswith(b"PK\x03\x04")
    assert zipfile.ZipFile(io.BytesIO(dados)).testzip() is None
    rel, arq = visual_falso[0]
    assert rel["area"] == rn.VEN                      # o mesmo .xlsx do PC
    assert not arq.exists()                          # temporário apagado
    assert not str(arq).startswith(str(Path(ba.__file__).parent))  # fora do repo
    ctx = nucleo_falso["ctx"][0]
    assert ctx.params == ba.params_farol_web("vc_meta", 2026, 11)


def test_RN_GER_007_rh_export_rotulo_competencia_e_periodo_ate_ontem(
        tmp_path, nucleo_falso, visual_falso):
    rot = ba.rh_export_web(tmp_path, HOJE)["rotulo"]
    assert rot == f"Competência NOV/26 · resultado até {ONTEM}"
    assert ONTEM == "29/11/2026"                     # hoje (30/11) fora (RV)
    assert f"{HOJE:%d/%m/%Y}" not in rot
    assert 1 <= len(rot) <= 80 and _sem_pessoal(rot)


def test_RN_GER_007_rh_export_aceita_datetime_e_usa_a_data(
        tmp_path, nucleo_falso, visual_falso):
    rot = ba.rh_export_web(tmp_path, datetime(2026, 11, 30, 9, 0))["rotulo"]
    assert rot.endswith(ONTEM)
    assert nucleo_falso["ctx"][0].hoje == HOJE


def test_RN_GER_001_rh_export_acima_do_teto_fica_fora_com_log_sem_dado_pessoal(
        tmp_path, nucleo_falso, visual_falso, monkeypatch, caplog):
    """§10.15.4: o teto do xlsx é conferido no pacote (_limitar_anexos_web):
    acima dele o rh_export sai sozinho, só com uma linha no log, sem aviso
    no farol e sem dado pessoal."""
    rh = ba.rh_export_web(tmp_path, HOJE)
    assert rh is not None
    monkeypatch.setattr(ba, "MAX_XLSX_B64", len(rh["xlsx"]) - 1)
    f = _farol_meta(rh_export=rh, pdfs_pessoas=_pdfs(1))
    with caplog.at_level(logging.DEBUG):
        novo, _avisos = ba._limitar_anexos_web("vc_meta", f)
    assert "rh_export" not in novo and novo["pdfs_pessoas"] == f["pdfs_pessoas"]
    assert (novo.get("avisos") or []) == []
    linhas = [r.getMessage() for r in caplog.records]
    assert len(linhas) == 1
    assert all(_sem_pessoal(m) and "777123" not in m for m in linhas)


@pytest.mark.parametrize("onde", ["exportar_rh", "excel"])
def test_RN_GER_001_rh_export_com_erro_devolve_none_e_nunca_levanta(
        tmp_path, nucleo_falso, monkeypatch, onde):
    def quebra(*a, **k):
        raise ValueError("v.gama@exemplo.invalid 12345678000199")
    if onde == "exportar_rh":
        monkeypatch.setattr(rn, "exportar_rh", quebra)
        monkeypatch.setitem(sys.modules, "bap_visual",
                            SimpleNamespace(_exportar_excel_rv=quebra))
    else:
        monkeypatch.setitem(sys.modules, "bap_visual",
                            SimpleNamespace(_exportar_excel_rv=quebra))
    linhas = []
    assert ba.rh_export_web(tmp_path, HOJE, log=linhas.append) is None
    assert linhas == ["Excel do RH web: fora do pacote (ValueError)."]


# ============================================ 2. pdfs_pessoas_web (§10.15.1)
def test_RN_GER_001_pdfs_pessoas_ids_rotulos_e_pdf(tmp_path, nucleo_falso,
                                                   email_falso):
    ep = email_falso()
    x = ba.pdfs_pessoas_web(tmp_path, HOJE)
    assert set(x) == {"rotulo", "itens"}
    assert x["rotulo"] == f"Parcial NOV/26 · resultado até {ONTEM}"
    # só quem tem e-mail (3 das 4 pessoas), na ordem do destinatarios_parcial
    assert [i["id"] for i in x["itens"]] == ["p01", "p02", "p03"]
    assert all(re.fullmatch(r"p\d{2}", i["id"]) for i in x["itens"])
    assert [set(i) for i in x["itens"]] == [{"id", "rotulo", "pdf"}] * 3
    assert [i["rotulo"] for i in x["itens"]] == [
        f"Gerente · {rn._curto_pessoa('GERENTE FICTICIO ALFA')}",
        f"Supervisor · {rn._curto_pessoa('SUPERVISOR FICTICIO BETA')}",
        f"Vendedor · {rn._curto_pessoa('000123 - VENDEDOR FICTICIO GAMA')}"
        " · cód. 000123"]
    for i in x["itens"]:
        assert base64.b64decode(i["pdf"], validate=True).startswith(b"%PDF")
        assert 1 <= len(i["rotulo"]) <= 80 and _sem_pessoal(i["rotulo"])
    assert _sem_pessoal(x["rotulo"])
    assert "@" not in json.dumps(x)                  # nenhum e-mail no anexo
    # a pasta temporária fica fora do repositório e é apagada
    pasta = ep.preparou[0][2]
    assert pasta is not None and not Path(pasta).exists()
    assert not str(pasta).startswith(str(Path(ba.__file__).parent))


def test_RN_GER_001_pdfs_pessoas_ninguem_com_email_fica_fora(
        tmp_path, nucleo_falso, email_falso, monkeypatch):
    ep = email_falso()
    monkeypatch.setattr(rn, "destinatarios_parcial",
                        lambda ctx, raiz=None: [dict(PESSOAS[3])])
    assert ba.pdfs_pessoas_web(tmp_path, HOJE) is None
    assert ep.preparou == []


def test_RN_GER_001_pdfs_pessoas_erro_devolve_none_log_sem_pessoal(
        tmp_path, nucleo_falso, email_falso, monkeypatch):
    ep = email_falso()

    def quebra(*a, **k):
        raise OSError("v.gama@exemplo.invalid")
    monkeypatch.setattr(ep, "preparar", quebra)
    linhas = []
    assert ba.pdfs_pessoas_web(tmp_path, HOJE, log=linhas.append) is None
    assert linhas == ["PDFs por pessoa web: fora do pacote (OSError)."]


def _farol_meta(**anexos):
    return dict({"forma": "farol", "titulo": "Farol de Metas", "kpis": [],
                 "avisos": []}, **anexos)


def _pdfs(n=3, tam=100):
    pdf = base64.b64encode(b"%PDF" + b"0" * tam).decode("ascii")
    return {"rotulo": "Parcial NOV/26",
            "itens": [{"id": f"p{i:02d}", "rotulo": f"Vendedor · V{i}",
                       "pdf": pdf} for i in range(1, n + 1)]}


@pytest.mark.parametrize("caso", ["por_item", "total", "quantidade"])
def test_RN_GER_001_pdfs_pessoas_acima_do_teto_sai_so_com_log(monkeypatch,
                                                             caplog, caso):
    """§10.15.1: acima do teto a chave fica fora, com UMA linha no log só com
    contagens, sem aviso no farol vc_meta (pedido do revisor, §10.15.5)."""
    if caso == "por_item":
        monkeypatch.setattr(ba, "MAX_PDF_PESSOA_B64", 50)
        pdfs = _pdfs(2, tam=100)
    elif caso == "total":
        monkeypatch.setattr(ba, "MAX_PDFS_PESSOAS_B64", 300)
        pdfs = _pdfs(3, tam=100)                     # 3 x 140 > 300
    else:
        pdfs = _pdfs(81, tam=10)
    f = _farol_meta(pdfs_pessoas=pdfs, rh_export={"rotulo": "x",
                                                  "xlsx": "UEsDBA=="})
    with caplog.at_level(logging.DEBUG):
        novo, _avisos = ba._limitar_anexos_web("vc_meta", f)
    assert "pdfs_pessoas" not in novo and "pdfs_pessoas" in f   # entrada intacta
    assert novo["rh_export"] == f["rh_export"]       # só o anexo acima sai
    assert (novo.get("avisos") or []) == []          # nenhum aviso no farol
    linhas = [r.getMessage() for r in caplog.records]
    assert len(linhas) >= 1
    assert all(_sem_pessoal(m) and "Vendedor · V" not in m for m in linhas)


def test_RN_GER_001_rh_export_acima_do_teto_sai_so_ele_so_com_log(
        monkeypatch, caplog):
    monkeypatch.setattr(ba, "MAX_XLSX_B64", 8)
    f = _farol_meta(rh_export={"rotulo": "x", "xlsx": "UEsDBBQABgAI"},
                    pdfs_pessoas=_pdfs(1))
    with caplog.at_level(logging.DEBUG):
        novo, _avisos = ba._limitar_anexos_web("vc_meta", f)
    assert "rh_export" not in novo and novo["pdfs_pessoas"] == f["pdfs_pessoas"]
    assert (novo.get("avisos") or []) == []          # nenhum aviso no farol
    assert len(caplog.records) >= 1


def _pdfs_b64(*tamanhos):
    """Itens com o `pdf` de exatamente N caracteres base64 (começa com %PDF)."""
    cab = base64.b64encode(b"%PDF").decode("ascii")          # 8 caracteres
    return {"rotulo": "Parcial NOV/26", "itens": [
        {"id": f"p{i:02d}", "rotulo": f"Vendedor · V{i}",
         "pdf": cab + "A" * max(n - len(cab), 0)}
        for i, n in enumerate(tamanhos, 1)]}


@pytest.mark.parametrize("tamanhos, fica", [
    ((1_999_999,), True),                      # por item: dentro do teto
    ((2_000_000,), True),                      # no limite exato
    ((2_000_001,), False),                     # por item: acima
    ((2_000_000,) * 6, True),                  # soma = 12.000.000
    ((2_000_000,) * 6 + (1,), False),          # soma = 12.000.001
    ((10,) * 80, True),                        # 80 itens: no teto
])
def test_RN_GER_001_tetos_pdfs_pessoas_em_caracteres_base64(tamanhos, fica):
    """§10.15.1 (decisão do PR #242): os tetos são em CARACTERES BASE64 —
    cada `pdf` até 2.000.000 e a soma até 12.000.000."""
    assert (ba.MAX_PDF_PESSOA_B64, ba.MAX_PDFS_PESSOAS_B64) == (2_000_000,
                                                               12_000_000)
    f = _farol_meta(pdfs_pessoas=_pdfs_b64(*tamanhos))
    novo, _avisos = ba._limitar_anexos_web("vc_meta", f)
    assert ("pdfs_pessoas" in novo) is fica
    assert (novo.get("avisos") or []) == []


# ================================================= 3. meta RH (RN-GER-001)
def test_RN_GER_001_vc_meta_fora_das_parciais_em_imagem():
    assert "vc_meta" not in ba.PARCIAIS_WEB
    assert ba.RID_META_WEB == "vc_meta"


def test_RN_GER_001_meta_rh_so_nos_anexos_rh_export_e_pdfs_pessoas(
        tmp_path, nucleo_falso, visual_falso, email_falso):
    email_falso()
    rel = {"titulo": "Farol de Metas",
           "kpis": [{"rotulo": "Faturamento", "valor": "R$ 1,00"}],
           "tabelas": [
               {"titulo": "Equipe", "colunas": [{"nome": "VENDEDOR"},
                                                {"nome": "META"}],
                "linhas": [["V1", 10.0]]},
               {"titulo": "Acomp. RH", "colunas": [{"nome": "VENDEDOR"},
                                                   {"nome": "META RH"}],
                "linhas": [["V1", 777123.45]]}]}
    rh = {"vc_meta": ba.rh_export_web(tmp_path, HOJE)}
    pdfs = {"vc_meta": ba.pdfs_pessoas_web(tmp_path, HOJE)}
    env = {"vc_meta": {"ultimo": {"id": "8f2c4b1e9a0d4c7f", "status": "enviado",
                                  "enviados": 3, "sem_email": 1, "falhas": 0}}}
    pac = ba.montar_pacote_web({"vc_meta": rel}, 2026, 11, rh_exports=rh,
                               pdfs_pessoas=pdfs, envios=env, cortar=False)
    meta = pac["relatorios"]["vc_meta"]
    assert meta["rh_export"] == rh["vc_meta"]
    assert meta["pdfs_pessoas"] == pdfs["vc_meta"]
    assert "parciais" not in meta                    # vc_meta sem imagem
    resto = json.dumps({k: v for k, v in meta.items()
                        if k not in ("rh_export", "pdfs_pessoas")},
                       ensure_ascii=False)
    for proibido in ("META RH", "Acomp. RH", "777123", "meta RH", "RV"):
        assert proibido not in resto, proibido
    assert [t["titulo"] for t in meta["tabelas"]] == ["Equipe"]


def test_RN_GER_001_anexos_so_no_vc_meta(monkeypatch):
    monkeypatch.setattr(ba, "selecionar_farol_web",
                        lambda rid, rel, *a, **k: {"forma": "farol",
                                                   "titulo": rid, "kpis": []})
    x = {"rotulo": "x", "xlsx": "UEsDBA=="}
    res = {"vc_meta": {"titulo": "m"}, "pv_pedidos": {"titulo": "p"}}
    rels = ba.montar_pacote_web(res, 2026, 11, rh_exports={"vc_meta": x},
                                pdfs_pessoas={"vc_meta": _pdfs(1)},
                                envios={"vc_meta": {"ultimo": {}}},
                                cortar=False)["relatorios"]
    assert "rh_export" in rels["vc_meta"]
    assert not {"rh_export", "pdfs_pessoas", "envio_parcial"} & set(
        rels["pv_pedidos"])


# ============================================== 4. fila de envio (§10.15.2)
def _feitos(raiz):
    arq = Path(raiz) / ba.PASTA_ENVIOS_WEB / ba.ARQ_FEITOS_ENVIOS_WEB
    return [json.loads(x) for x in arq.read_text("utf-8").splitlines()]


def test_RN_GER_001_pedido_novo_prepara_e_envia_uma_vez_sem_revisar(
        tmp_path, nucleo_falso, email_falso, caplog):
    ep = email_falso()
    site = SiteFalso([_pedido()])
    linhas = []
    with caplog.at_level(logging.DEBUG):
        cont = ba.sincronizar_envios_web(tmp_path, BASE, TOKEN, sessao=site,
                                         log=linhas.append)
    assert len(ep.preparou) == 1 and ep.enviou == [(3, False)]
    assert ep.kw == [{"so_outlook": True}]              # sem janela no robô
    pasta = ep.preparou[0][2]                           # PDFs em pasta temporária
    assert pasta is not None and not Path(pasta).exists()
    assert ep.preparou[0][0] == {"ANO": 2026, "MÊS": 11}    # o mês do pedido
    assert (cont["enviados"], cont["sem_email"], cont["falhas"]) == (3, 1, 0)
    assert cont["aplicadas"] == 1 and cont["confirmado"] is True
    assert site.confirmados[-1]["resultados"] == [
        {"seq": 1, "status": "aplicada", "motivo": ""}]
    # o em_andamento é gravado ANTES do envio; depois, o resultado
    assert [f["status"] for f in _feitos(tmp_path)] == ["em_andamento",
                                                       "enviado"]
    ult = _feitos(tmp_path)[-1]
    assert ult["pedido_em"] == "2026-11-30T09:10:00-04:00"
    assert ult["login_pediu"] == "admin1"
    # log só com contagens: sem nome, sem e-mail, sem token
    tudo = "\n".join(linhas + [r.getMessage() for r in caplog.records])
    assert "@" not in tudo and "FICTICIO" not in tudo and TOKEN not in tudo
    assert "3 enviado(s), 1 sem e-mail, 0 falha(s)" in tudo


def test_RN_GER_001_mesmo_id_nao_reenvia(tmp_path, nucleo_falso, email_falso):
    ep = email_falso()
    site = SiteFalso([_pedido()])
    ba.sincronizar_envios_web(tmp_path, BASE, TOKEN, sessao=site,
                              log=lambda m: None)
    # o site recomeça a fila (época nova) e devolve o mesmo id pendente
    site2 = SiteFalso([_pedido(seq=1)], epoca="ep-2")
    cont = ba.sincronizar_envios_web(tmp_path, BASE, TOKEN, sessao=site2,
                                     log=lambda m: None)
    assert ep.enviou == [(3, False)]                 # uma vez só
    assert cont["aplicadas"] == 1 and cont["enviados"] == 0
    assert site2.confirmados[-1]["resultados"][0]["status"] == "aplicada"


def test_RN_GER_001_confirmacao_falhou_nao_reenvia_na_rodada_seguinte(
        tmp_path, nucleo_falso, email_falso):
    ep = email_falso()
    site = SiteFalso([_pedido()], confirma=500)
    c1 = ba.sincronizar_envios_web(tmp_path, BASE, TOKEN, sessao=site,
                                   log=lambda m: None)
    assert c1["confirmado"] is False
    # perde o estado local da fila (pior caso): o pedido volta pendente
    (tmp_path / ba.PASTA_ENVIOS_WEB / ba.ARQ_ESTADO_ENVIOS_WEB).unlink()
    site.confirma = 200
    ba.sincronizar_envios_web(tmp_path, BASE, TOKEN, sessao=site,
                              log=lambda m: None)
    assert ep.enviou == [(3, False)]
    assert site.confirmados[-1]["resultados"][0]["status"] == "aplicada"


def _interrompido(raiz, id_="8f2c4b1e9a0d4c7f"):
    ba._gravar_feito_envio_web(raiz, {"id": id_, "status": "em_andamento"})


def test_RN_GER_001_pedido_em_andamento_nao_reenvia_e_vira_falha(
        tmp_path, nucleo_falso, email_falso):
    ep = email_falso()
    _interrompido(tmp_path)
    site = SiteFalso([_pedido()])
    cont = ba.sincronizar_envios_web(tmp_path, BASE, TOKEN, sessao=site,
                                     log=lambda m: None)
    assert ep.preparou == [] and ep.enviou == []
    assert cont["erros"] == 1
    assert site.confirmados[-1]["resultados"] == [
        {"seq": 1, "status": "erro",
         "motivo": "interrompido; confira no Outlook"}]
    assert _feitos(tmp_path)[-1]["status"] == "falha"
    assert ba._envio_parcial_web(tmp_path)["vc_meta"]["ultimo"][
        "status"] == "falha"


def test_RN_GER_001_interrompido_reconfirma_erro_mesmo_apos_falha_de_confirmacao(
        tmp_path, nucleo_falso, email_falso):
    email_falso()
    _interrompido(tmp_path)
    site = SiteFalso([_pedido()], confirma=500)
    ba.sincronizar_envios_web(tmp_path, BASE, TOKEN, sessao=site,
                              log=lambda m: None)
    (tmp_path / ba.PASTA_ENVIOS_WEB / ba.ARQ_ESTADO_ENVIOS_WEB).unlink()
    site.confirma = 200
    ba.sincronizar_envios_web(tmp_path, BASE, TOKEN, sessao=site,
                              log=lambda m: None)
    assert site.confirmados[-1]["resultados"][0] == {
        "seq": 1, "status": "erro",
        "motivo": "interrompido; confira no Outlook"}


def test_RN_GER_001_sem_outlook_classico_so_outlook_e_status_sem_outlook(
        tmp_path, nucleo_falso, email_falso):
    """§10.15.2: sem Outlook clássico o robô não abre janela: chama o enviar
    só com so_outlook=True (sem plano B, ver test_T0038_email_so_outlook) e
    confirma ERRO com status sem_outlook."""
    ep = email_falso(outlook=False)
    site = SiteFalso([_pedido()])
    cont = ba.sincronizar_envios_web(tmp_path, BASE, TOKEN, sessao=site,
                                     log=lambda m: None)
    assert ep.enviou == [(3, False)] and ep.kw == [{"so_outlook": True}]
    assert cont["erros"] == 1 and cont["enviados"] == 0
    assert site.confirmados[-1]["resultados"] == [
        {"seq": 1, "status": "erro",
         "motivo": "Outlook clássico indisponível"}]
    assert _feitos(tmp_path)[-1]["status"] == "sem_outlook"
    # o mesmo id de novo: reconfirma erro e não tenta de novo
    site2 = SiteFalso([_pedido()], epoca="ep-2")
    ba.sincronizar_envios_web(tmp_path, BASE, TOKEN, sessao=site2,
                              log=lambda m: None)
    assert len(ep.enviou) == 1
    assert site2.confirmados[-1]["resultados"][0]["status"] == "erro"


@pytest.mark.parametrize("caso", ["ninguem_com_email", "erro_no_preparar"])
def test_RN_GER_001_status_falha_confirma_erro_com_motivo_curto(
        tmp_path, nucleo_falso, email_falso, monkeypatch, caso):
    """§10.15.2/§10.15.3: pedido que termina em `falha` (nenhum enviado) vai
    ao site como ERRO com motivo curto, nunca como `aplicada`."""
    ep = email_falso()
    if caso == "ninguem_com_email":
        monkeypatch.setattr(rn, "destinatarios_parcial",
                            lambda ctx, raiz=None: [dict(PESSOAS[3])])
    else:
        def quebra(*a, **k):
            raise OSError("v.gama@exemplo.invalid")
        monkeypatch.setattr(ep, "preparar", quebra)
    site = SiteFalso([_pedido()])
    linhas = []
    cont = ba.sincronizar_envios_web(tmp_path, BASE, TOKEN, sessao=site,
                                     log=linhas.append)
    assert ep.enviou == []
    assert _feitos(tmp_path)[-1]["status"] == "falha"
    res = site.confirmados[-1]["resultados"][0]
    assert res["status"] == "erro", res
    assert 1 <= len(res["motivo"]) <= 80 and _sem_pessoal(res["motivo"])
    assert cont["erros"] == 1 and cont["aplicadas"] == 0
    assert all("@" not in m for m in linhas)


@pytest.mark.parametrize("erros, status, confirma, motivo", [
    (1, "parcial", "aplicada", ""),               # algum enviado, algum erro
    (3, "falha", "erro", "falha ao enviar"),      # zero enviados
])
def test_RN_GER_001_resultado_do_enviar_vira_status_e_confirmacao(
        tmp_path, nucleo_falso, email_falso, erros, status, confirma, motivo):
    """§10.15.2/§10.15.3: o retorno do email_parcial.enviar (simulado) decide
    o status do envio_parcial e o que o site recebe."""
    ep = email_falso(erros=erros)
    site = SiteFalso([_pedido()])
    ba.sincronizar_envios_web(tmp_path, BASE, TOKEN, sessao=site,
                              log=lambda m: None)
    assert ep.kw == [{"so_outlook": True}]
    assert _feitos(tmp_path)[-1]["status"] == status
    assert site.confirmados[-1]["resultados"] == [
        {"seq": 1, "status": confirma, "motivo": motivo}]
    ult = ba._envio_parcial_web(tmp_path)["vc_meta"]["ultimo"]
    assert (ult["status"], ult["enviados"], ult["falhas"]) == (
        status, 3 - erros, erros)


def test_RN_GER_001_tipo_desconhecido_vira_erro_sem_enviar(
        tmp_path, nucleo_falso, email_falso):
    ep = email_falso()
    site = SiteFalso([_pedido(tipo="outro_tipo")])
    cont = ba.sincronizar_envios_web(tmp_path, BASE, TOKEN, sessao=site,
                                     log=lambda m: None)
    assert ep.enviou == [] and ep.preparou == []
    assert cont["erros"] == 1
    assert site.confirmados[-1]["resultados"] == [
        {"seq": 1, "status": "erro", "motivo": "tipo de pedido desconhecido"}]
    # não conta como envio
    assert ba._envio_parcial_web(tmp_path) == {"vc_meta": {"ultimo": None}}


def test_RN_GER_001_executar_nunca_levanta_e_log_sem_pessoal(
        tmp_path, nucleo_falso, email_falso, monkeypatch):
    ep = email_falso()

    def quebra(*a, **k):
        raise RuntimeError("v.gama@exemplo.invalid")
    monkeypatch.setattr(ep, "enviar", quebra)
    linhas = []
    r = ba.executar_envio_parcial_web(tmp_path, _pedido(), log=linhas.append)
    assert r["status"] == "falha"
    assert linhas == ["Envios web: pedido com falha (RuntimeError)."]


def test_RN_GER_001_sincronizar_sem_rede_nunca_levanta(tmp_path):
    class Caiu:
        def get(self, *a, **k):
            raise ConnectionError("sem rede")
        post = get
    linhas = []
    cont = ba.sincronizar_envios_web(tmp_path, BASE, TOKEN, sessao=Caiu(),
                                     log=linhas.append)
    assert cont["aplicadas"] == 0 and cont["enviados"] == 0
    assert all(TOKEN not in m for m in linhas)


# ============================================ 5. envio_parcial (§10.15.3)
def test_RN_GER_001_envio_parcial_ultimo_none_quando_nunca_houve(
        tmp_path, monkeypatch):
    """§10.15.3: a chave vai SEMPRE (sinal de que o robô atende a fila);
    sem pedido terminado, {"ultimo": None}."""
    nada = {"vc_meta": {"ultimo": None}}
    assert ba._envio_parcial_web(tmp_path) == nada
    _interrompido(tmp_path)                          # só em_andamento: ainda nada
    assert ba._envio_parcial_web(tmp_path) == nada
    monkeypatch.setattr(ba, "selecionar_farol_web",
                        lambda rid, rel, *a, **k: {"forma": "farol",
                                                   "titulo": rid, "kpis": []})
    rels = ba.montar_pacote_web({"vc_meta": {"titulo": "m"}}, 2026, 11,
                                envios=ba._envio_parcial_web(tmp_path),
                                cortar=False)["relatorios"]
    assert rels["vc_meta"]["envio_parcial"] == {"ultimo": None}


def test_RN_GER_001_envio_parcial_so_numeros_datas_e_login(
        tmp_path, nucleo_falso, email_falso):
    email_falso()
    ba.executar_envio_parcial_web(tmp_path, _pedido(id_="1" * 16),
                                  agora=datetime(2026, 11, 29, 9, 0))
    ba.executar_envio_parcial_web(tmp_path, _pedido(id_="2" * 16),
                                  agora=datetime(2026, 11, 30, 9, 31, 5))
    ult = ba._envio_parcial_web(tmp_path)["vc_meta"]["ultimo"]
    assert ult == {"id": "2" * 16, "pedido_em": "2026-11-30T09:10:00-04:00",
                   "login_pediu": "admin1",
                   "feito_em": "2026-11-30T09:31:05-04:00",
                   "status": "enviado", "enviados": 3, "sem_email": 1,
                   "falhas": 0}
    assert "@" not in json.dumps(ult) and "FICTICIO" not in json.dumps(ult)
    assert all(isinstance(ult[k], int) and ult[k] >= 0
               for k in ("enviados", "sem_email", "falhas"))


# ======================================= 6. corte por tamanho (§10.8.7)
def _pacote_grande():
    """vc_meta com PDFs (~300 mil), Excel do RH (~200 mil) e o envio_parcial;
    os 3 faróis com parcial em imagem (~100 mil cada)."""
    meta = _farol_meta(
        tabelas=[{"titulo": "Equipe", "colunas": [], "linhas": []}],
        pdfs_pessoas={"rotulo": "y", "itens": [
            {"id": "p01", "rotulo": "V", "pdf": "A" * 300_000}]},
        rh_export={"rotulo": "x", "xlsx": "B" * 200_000},
        envio_parcial={"ultimo": None})
    rels = {"vc_meta": meta}
    for rid in ("pv_pedidos", "vc_visitas", "pl_entregas"):
        rels[rid] = _farol_meta(parciais={"acum": {"rotulo": "Acumulado",
                                                   "png": "C" * 100_000}})
    return {"versao_contrato": 1, "relatorios": rels}


@pytest.mark.parametrize("limite, saem", [
    (600_000, {"pdfs_pessoas"}),                     # só um pouco acima
    (400_000, {"pdfs_pessoas", "rh_export"}),         # mais folga
    (200_000, {"pdfs_pessoas", "rh_export", "parciais"}),
])
def test_RN_GER_001_corte_do_pacote_pdfs_depois_rh_depois_parciais(
        limite, saem, caplog):
    """§10.15 (decisão aprovada, robô f5185dd): o corte por tamanho tira (a)
    os PDFs por pessoa, (b) o Excel do RH e só então (c) as parciais em
    imagem, conferindo o tamanho entre as etapas. O farol e o envio_parcial
    ficam sempre; os anexos do vc_meta saem só com log."""
    pac = _pacote_grande()
    with caplog.at_level(logging.DEBUG):
        novo = ba._cortar_pacote_web(pac, teto_mb=limite / (1024 * 1024))
    r = novo["relatorios"]
    m = r["vc_meta"]
    assert ("pdfs_pessoas" not in m) is ("pdfs_pessoas" in saem)
    assert ("rh_export" not in m) is ("rh_export" in saem)
    for rid in ("pv_pedidos", "vc_visitas", "pl_entregas"):
        assert ("parciais" not in r[rid]) is ("parciais" in saem), rid
    assert m["envio_parcial"] == {"ultimo": None}    # nunca cortado
    assert m["tabelas"] == pac["relatorios"]["vc_meta"]["tabelas"]
    assert (m.get("avisos") or []) == []             # anexo do vc_meta: só log
    assert "rh_export" in pac["relatorios"]["vc_meta"]   # entrada intacta


def test_RN_GER_001_corte_por_farol_nao_conta_nem_toca_anexos_que_cabem():
    meta = _farol_meta(rh_export={"rotulo": "x", "xlsx": "A" * 200_000},
                       pdfs_pessoas=_pdfs(2, tam=100_000))
    novo = ba._cortar_farol_web("vc_meta", meta, teto_mb=0.1)
    assert novo["rh_export"] == meta["rh_export"]
    assert novo["pdfs_pessoas"] == meta["pdfs_pessoas"]
