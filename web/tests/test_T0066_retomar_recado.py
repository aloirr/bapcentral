"""T-0066 (RN-VIS-007 e RN-VIS-010): o "Retomar" da pausa DADO_PESSOAL lê sozinho o recado do Alexandre no repositório de recados,
e nenhuma tela do site manda o usuário ao PC. O GitHub é sempre um dublê (`recados._http`) e o relógio do cache é `recados._mono`:
nenhum teste usa a rede. Tudo fictício: ids e assuntos inventados, nenhum nome, CNPJ, telefone ou e-mail; o token abaixo não existe."""
import base64
import hashlib
import json
import logging
import re
from datetime import datetime
from pathlib import Path

import pytest

from app import recados, visitas
from app.recados import Leitor, Leitura
from app.visitas import MANAUS
from conftest import token_form

TOKEN_LEITURA = "github_pat_FICTICIO_para_teste_0123456789abcdef"
AGORA = datetime(2026, 11, 30, 13, 20, 0, tzinfo=MANAUS)            # segunda-feira, em Manaus
DESDE = datetime(2026, 11, 30, 12, 31, 0, tzinfo=MANAUS)            # o início da pausa
CORPO_SECRETO = "TEXTO-DO-CORPO-FICTICIO"
ASSUNTO = "Retomar as visitas, decisão B11"


def iid(h, m, s=0, n=None, dia="20261130", de="alexandre"):
    return f"R-{dia}-{h:02d}{m:02d}{s:02d}" + (f"-{n}" if n else "") + f"-{de}"


def arquivo(id_, assunto, de="alexandre", quebra="\n"):
    """O recado no formato do `coord.mjs enviar` (cabeçalho YAML e `# assunto`): a paridade do parser com o que o time grava."""
    return quebra.join(["---", f"id: {id_}", f"de: {de}", "para: [gerente-projetos]", "cc: [po]", "tipo: aviso", "prioridade: normal",
                        "tarefa: T-0066", "responde_a: null", "encerra: false", "contrato: null", "criado_em: 2026-11-30T13:18:03-04:00",
                        "---", f"# {assunto}", "", f"## Contexto\n{CORPO_SECRETO}\n"])


class GitHub:
    """O dublê do api.github.com (árvore e blobs). Conta as chamadas e guarda o token que chegou no header."""

    def __init__(self):
        self.arquivos: list[tuple[str, str]] = []        # (caminho, sha)
        self.blobs: dict[str, str] = {}
        self.chamadas: list[str] = []
        self.tokens: list[str] = []
        self.tempos: list[float] = []
        self.arvore_falha = None                         # None | status HTTP | Exception | "json"
        self.blobs_falham: set[str] = set()
        self.truncated = False

    def recado(self, id_, assunto=ASSUNTO, de="alexandre", destinos=("gerente-projetos", "po"), quebra="\n"):
        texto = arquivo(id_, assunto, de, quebra)
        sha = hashlib.sha1(texto.encode()).hexdigest()
        self.blobs[sha] = texto
        for d in destinos:
            self.arquivos.append((f"recados/{d}/{id_}.md", sha))
        return sha

    def tirar(self, id_):
        self.arquivos = [(c, s) for c, s in self.arquivos if not c.endswith(f"/{id_}.md")]

    def __call__(self, url, token, timeout):
        self.chamadas.append(url)
        self.tokens.append(token)
        self.tempos.append(timeout)
        if "/git/trees/" in url:
            assert url.startswith("https://api.github.com/repos/aloirr/bapcentral-recados/git/trees/main?recursive=1")
            f = self.arvore_falha
            if isinstance(f, Exception):
                raise f
            if isinstance(f, int):
                return f, b""
            if f == "json":
                return 200, b"{nao e json"
            return 200, json.dumps({"sha": "0" * 40, "truncated": self.truncated, "tree": [
                {"path": c, "type": "blob", "sha": s} for c, s in self.arquivos]}).encode()
        sha = url.rsplit("/", 1)[1]
        assert url == f"https://api.github.com/repos/aloirr/bapcentral-recados/git/blobs/{sha}"
        if sha in self.blobs_falham:
            return 500, b""
        return 200, json.dumps({"encoding": "base64", "content": base64.encodebytes(self.blobs[sha].encode()).decode()}).encode()

    def blobs_lidos(self):
        return [u for u in self.chamadas if "/git/blobs/" in u]

    def arvores_lidas(self):
        return [u for u in self.chamadas if "/git/trees/" in u]


@pytest.fixture
def gh(monkeypatch):
    g = GitHub()
    rel = {"t": 1000.0}
    g.passa = lambda s: rel.__setitem__("t", rel["t"] + s)             # o relógio do cache de 60 s
    monkeypatch.setattr(recados, "_http", g)
    monkeypatch.setattr(recados, "_mono", lambda: rel["t"])
    return g


@pytest.fixture
def ambiente(amb, gh, monkeypatch):
    """O site com o token de leitura e o relógio em 30/11/2026 13h20 (Manaus). Peça este ANTES de `admin`."""
    monkeypatch.setenv("BAP_RECADOS_LEITURA_TOKEN", TOKEN_LEITURA)
    monkeypatch.setenv("BAP_VISITAS_TOKEN", "v" * 40)
    monkeypatch.setattr(visitas, "agora", lambda: AGORA)
    gh.dados = amb
    return gh


@pytest.fixture
def sem_token(monkeypatch):
    monkeypatch.delenv("BAP_RECADOS_LEITURA_TOKEN", raising=False)


def estado(pausado):
    return {"diagnostico": {"estado": "pendente", "em": None, "codigo": None}, "pausado": pausado, "pedido": None, "rodada_ativa": None,
            "login_barrado": None, "falhas_seguidas": {"fase": None, "n": 0}, "indice": {}, "pc": {},
            "tentativas_hoje": {"dia": "20261130", "total": 2, "por_motivo": {}}, "fechados_pc_em": None, "conhecidas": {},
            "avisos": {"lotes_sem_confirmar_vencidos": 0}}


def pausar(g, codigo="DADO_PESSOAL", desde="2026-11-30T12:31:00-04:00"):
    pasta = g.dados / "visitas"
    pasta.mkdir(parents=True, exist_ok=True)
    (pasta / "estado.json").write_text(json.dumps(estado({"codigo": codigo, "desde": desde})), encoding="utf-8")
    ev = {"id": "R20261130T114200", "evento": "LOTE_RECUSADO", "codigo": codigo, "dia": "20261126",
          "achados": [{"coluna": "CELULA", "tipo": "cpf", "n": 1}], "em": desde}
    (pasta / "rodadas.jsonl").write_text(json.dumps(ev) + "\n", encoding="utf-8")


def pedidos(g):
    arq = g.dados / "visitas" / "pedidos.jsonl"
    return [json.loads(x) for x in arq.read_text(encoding="utf-8").splitlines()] if arq.exists() else []


def pausa_atual(g):
    return json.loads((g.dados / "visitas" / "estado.json").read_text(encoding="utf-8"))["pausado"]


def barra(pag):
    return re.search(r'data-vz="diag-barra">(.*?)</div>', pag, re.S).group(1)


def botao(pag, id_):
    return re.search(rf'<button id="{id_}"[^>]*>', pag).group(0)


def retomar_ativo(pag):
    return " disabled" not in botao(pag, "bt-retomar")


def nota(pag):
    m = re.search(r'<span class="vz-nota">([^<]*)</span>', barra(pag))
    return m.group(1) if m else ""


def abrir(admin):
    return admin.get("/visitas/atualizar").text


def retomar(admin, recado=None):
    campos = {"csrf": token_form(admin, "/visitas/atualizar")}
    if recado is not None:
        campos["recado"] = recado
    return admin.post("/visitas/retomar", data=campos, follow_redirects=True).text


# ---------------------------------------------------------------- regras puras
@pytest.mark.parametrize("assunto", ["Retomar as visitas", "RETOMAR AS VISITAS", "retomar as visitas.", "Visitas: retomar",
                                     "Retomar as visitas, decisão B11", "Retomar as visitas (T-0066)", "ré-tomar visitas retomar"])
def test_RN_VIS_007_assunto_de_retomada_vale(assunto):
    assert recados.assunto_de_retomada(assunto) is True and recados.recado_de_retomada("alexandre", assunto) is True


@pytest.mark.parametrize("assunto", ["Não retomar as visitas", "Nao retomar as visitas", "NUNCA retomar as visitas", "Retomar as visitas, não agora",
                                     "Retomar a T-0064", "Visitas: decisão B11", "Retomada das visitas", "Retomar visita", "",
                                     "Decisão da pausa", "Retomar"])
def test_RN_VIS_007_assunto_que_nao_vale(assunto):
    assert recados.assunto_de_retomada(assunto) is False and recados.recado_de_retomada("alexandre", assunto) is False


def test_RN_VIS_007_so_o_alexandre_autoriza_e_a_palavra_solta_no_texto_nao_vale():
    assert recados.recado_de_retomada("gerente-projetos", "Retomar as visitas") is False
    assert recados.recado_de_retomada("po", "Retomar as visitas") is False
    assert recados.recado_de_retomada(" Alexandre ", "Retomar as visitas") is True
    de, assunto = recados.cabecalho(arquivo(iid(13, 18), "Decisão B11").replace(CORPO_SECRETO, "retomar as visitas"))
    assert (de, assunto) == ("alexandre", "Decisão B11") and recados.recado_de_retomada(de, assunto) is False


def test_RN_VIS_007_RE_RECADO_e_uma_so_e_aceita_o_sufixo():
    assert visitas.RE_RECADO is recados.RE_RECADO
    assert recados.RE_RECADO.pattern == r"^R-(\d{8})-(\d{6})(?:-(\d+))?-alexandre$"
    for ok in ("R-20261130-131803-alexandre", "R-20261130-131803-2-alexandre", "R-20261130-131803-17-alexandre"):
        assert recados.RE_RECADO.match(ok)
    for ruim in ("R-20261130-131803-po", "R-20261130-131803-alexandre.md", "R-20261130-131803--alexandre", "R-20261130-13180-alexandre",
                 "R-20261130-131803-a-alexandre", " R-20261130-131803-alexandre", "R-20261130-131803-alexandre\n2", "qualquer coisa"):
        assert not recados.RE_RECADO.match(ruim), ruim


def test_RN_VIS_007_a_data_vem_do_id_em_manaus():
    q = recados.quando_do_id("R-20261130-131803-2-alexandre")
    assert q == datetime(2026, 11, 30, 13, 18, 3, tzinfo=MANAUS) and q.utcoffset().total_seconds() == -4 * 3600
    assert visitas.dia_hora(q) == "30/11 13h18"
    assert recados.quando_do_id("R-20261331-131803-alexandre") is None and recados.quando_do_id("R-20261130-251803-alexandre") is None
    assert recados.quando_do_id("R-20261130-131803-po") is None and recados.quando_do_id(None) is None


@pytest.mark.parametrize("quebra", ["\n", "\r\n"])
def test_RN_VIS_007_paridade_o_parser_le_o_recado_no_formato_do_coord(quebra):
    assert recados.cabecalho(arquivo(iid(13, 18), "Retomar as visitas", quebra=quebra)) == ("alexandre", "Retomar as visitas")
    assert recados.cabecalho("﻿" + arquivo(iid(13, 18), "Retomar as visitas")) == ("alexandre", "Retomar as visitas")
    assert recados.cabecalho("# Retomar as visitas\ncorpo") == ("", "Retomar as visitas")
    assert recados.cabecalho("---\nde: alexandre\n---\ntexto solto\n# Retomar as visitas") == ("alexandre", "")      # só a 1ª linha do corpo
    assert recados.cabecalho("") == ("", "")


def test_RN_VIS_007_candidatos_so_do_alexandre_depois_da_pausa_do_mais_novo_ao_mais_antigo():
    g = GitHub()
    g.recado(iid(12, 30, 59))                                     # um segundo antes da pausa: fora
    g.recado(iid(12, 31, 0))                                      # no mesmo instante: vale
    g.recado(iid(13, 5))
    g.recado(iid(13, 5, n=2))                                     # o mesmo segundo, 2ª gravação: é o mais novo dos dois
    g.recado(iid(13, 18, 3), destinos=("gerente-projetos", "po", "todos"))      # 3 cópias, 1 id
    g.recado(iid(13, 6, de="po"))                                 # remetente não é o Alexandre: o id nem passa
    g.arquivos += [("lidos/gerente-projetos.txt", "a" * 40), ("recados/anexos/x.png", "b" * 40), (f"recados/{iid(13, 7)}.md", "c" * 40),
                   (f"recados/po/{iid(13, 8)}.txt", "d" * 40), (f"recados/po/sub/{iid(13, 9)}.md", "e" * 40)]
    arv = json.loads(g(f"{recados.API}/repos/{recados.REPO}/git/trees/main?recursive=1", "t", 4)[1])
    assert [c[0] for c in recados.candidatos(arv, DESDE)] == [iid(13, 18, 3), iid(13, 5, n=2), iid(13, 5), iid(12, 31, 0)]
    assert len(recados.entradas(arv)) == 5                          # as cópias por destino viram um id só


# ---------------------------------------------------------------- a leitura (estados a, b, c e d)
def leitor(g):
    return Leitor(TOKEN_LEITURA)


def test_RN_VIS_007_estado_a_acha_o_recado_e_so_le_o_necessario(gh):
    gh.recado(iid(13, 18, 3))
    gh.recado(iid(13, 10), "Resumo do dia")
    r = leitor(gh).ler(DESDE)
    assert r == Leitura("a", iid(13, 18, 3), datetime(2026, 11, 30, 13, 18, 3, tzinfo=MANAUS))
    assert len(gh.arvores_lidas()) == 1 and len(gh.blobs_lidos()) == 1                # o mais novo passou: não lê o resto
    assert set(gh.tokens) == {TOKEN_LEITURA} and max(gh.tempos) <= recados.TIMEOUT_S


def test_RN_VIS_007_estado_b_sem_recado_de_retomada_depois_da_pausa(gh):
    gh.recado(iid(12, 0), "Retomar as visitas")                  # antes da pausa
    gh.recado(iid(13, 0), "Não retomar as visitas")
    gh.recado(iid(13, 1), "Retomar a T-0064")
    gh.recado(iid(13, 2), "Retomar as visitas", de="po")
    assert leitor(gh).ler(DESDE) == Leitura("b")
    assert Leitor(TOKEN_LEITURA).ler(datetime(2026, 12, 1, 0, 0, tzinfo=MANAUS)) == Leitura("b")      # nenhum depois: b, sem ler blob


def test_RN_VIS_007_estado_c_sem_token_nao_chama_o_github(gh):
    assert Leitor("").ler(DESDE) == Leitura("c") and Leitor("   ").ler(DESDE) == Leitura("c")
    assert Leitor("").conferir(iid(13, 18), DESDE) == Leitura("c") and gh.chamadas == []


def test_RN_VIS_007_um_nao_retomar_posterior_e_ignorado(gh):
    gh.recado(iid(13, 0), "Retomar as visitas")
    gh.recado(iid(13, 10), "Não retomar as visitas")             # T3: nem cancela nem autoriza
    assert leitor(gh).ler(DESDE).recado == iid(13, 0)


@pytest.mark.parametrize("posicao,estado", [(8, "a"), (9, "b")])
def test_RN_VIS_007_ate_8_candidatos_o_9o_ja_nao_e_lido(gh, posicao, estado):
    for k in range(1, 11):                                        # 10 recados novos, do 13h01 ao 13h10; o 1º da lista é o 13h10
        gh.recado(iid(13, k), "Retomar as visitas" if k == 11 - posicao else f"Resumo {k}")
    r = leitor(gh).ler(DESDE)
    assert r.estado == estado and len(gh.blobs_lidos()) == 8
    assert (r.recado == iid(13, 11 - posicao)) is (estado == "a")


def test_RN_VIS_007_id_com_sufixo_e_o_mais_novo_do_mesmo_segundo(gh):
    gh.recado(iid(13, 18, 3), "Resumo do dia")
    gh.recado(iid(13, 18, 3, n=2), "Retomar as visitas")
    r = leitor(gh).ler(DESDE)
    assert r.estado == "a" and r.recado == iid(13, 18, 3, n=2) and len(gh.blobs_lidos()) == 1


@pytest.mark.parametrize("falha", [403, 404, 429, 500, 301, TimeoutError("lento"), OSError("rede"), "json"])
def test_RN_VIS_007_estado_d_qualquer_falha_da_lista_e_d_nunca_b(gh, falha):
    gh.recado(iid(13, 18, 3))
    gh.arvore_falha = falha
    assert leitor(gh).ler(DESDE) == Leitura("d") and gh.blobs_lidos() == []


def test_RN_VIS_007_arvore_truncada_ou_sem_lista_e_d(gh):
    gh.recado(iid(13, 18, 3))
    gh.truncated = True
    assert leitor(gh).ler(DESDE) == Leitura("d")
    gh.truncated = False
    gh.chamadas.clear()
    assert Leitor(TOKEN_LEITURA).ler(DESDE).estado == "a"


def test_RN_VIS_007_falha_parcial_lista_ok_e_blob_falha_e_d_nunca_b(gh):
    gh.recado(iid(13, 10), "Resumo do dia")
    sha = gh.recado(iid(13, 18, 3))                              # o certo, mas ilegível: não pode dizer "Falta recado"
    gh.blobs_falham.add(sha)
    assert leitor(gh).ler(DESDE) == Leitura("d")
    gh.blobs_falham.clear()
    gh.passa(61)
    assert Leitor(TOKEN_LEITURA).ler(DESDE).estado == "a"


def test_RN_VIS_007_blob_ilegivel_de_um_candidato_antes_do_achado_e_d(gh):
    sha_novo = gh.recado(iid(13, 18, 3), "Resumo do dia")
    gh.recado(iid(13, 10), "Retomar as visitas")
    gh.blobs_falham.add(sha_novo)
    assert leitor(gh).ler(DESDE) == Leitura("d")


def test_RN_VIS_007_blob_sem_base64_ou_sem_conteudo_e_d(gh, monkeypatch):
    gh.recado(iid(13, 18, 3))
    original = gh.__call__
    monkeypatch.setattr(recados, "_http", lambda u, t, to: (200, b'{"encoding": "utf-8", "content": "x"}') if "/blobs/" in u else original(u, t, to))
    assert leitor(gh).ler(DESDE) == Leitura("d")


def test_RN_VIS_010_cache_de_60_s_uma_chamada_em_duas_aberturas_e_a_falha_tambem(gh):
    gh.recado(iid(13, 18, 3))
    lt = leitor(gh)
    assert lt.ler(DESDE).estado == "a"
    gh.passa(20)
    assert lt.ler(DESDE).estado == "a" and len(gh.arvores_lidas()) == 1 and len(gh.blobs_lidos()) == 1     # a atualização de 20 s não relê
    gh.passa(41)                                                                                          # 61 s: relê a árvore, o blob vem da memória (por sha)
    assert lt.ler(DESDE).estado == "a" and len(gh.arvores_lidas()) == 2 and len(gh.blobs_lidos()) == 1
    gh.arvore_falha = 503                                                                                 # 61 s depois: a falha é guardada também
    gh.passa(61)
    assert lt.ler(DESDE).estado == "d" and len(gh.arvores_lidas()) == 3
    gh.arvore_falha = None
    gh.passa(30)
    assert lt.ler(DESDE).estado == "d" and len(gh.arvores_lidas()) == 3
    gh.passa(31)
    assert lt.ler(DESDE).estado == "a" and len(gh.arvores_lidas()) == 4


def test_RN_VIS_010_o_recado_novo_aparece_na_releitura_depois_de_1_minuto(gh):
    lt = leitor(gh)
    assert lt.ler(DESDE) == Leitura("b")
    gh.recado(iid(13, 18, 3))
    gh.passa(30)
    assert lt.ler(DESDE).estado == "b"                           # a leitura guardada ainda vale
    gh.passa(31)
    assert lt.ler(DESDE).estado == "a"


def test_RN_VIS_007_conferir_o_id_mostrado_passa_mesmo_com_8_recados_novos_depois(gh):
    gh.recado(iid(13, 18, 3))
    lt = leitor(gh)
    assert lt.ler(DESDE).recado == iid(13, 18, 3)
    for k in range(19, 27):                                      # 8 recados novos depois (inclusive 2 que também passam)
        gh.recado(iid(13, k), "Retomar as visitas" if k < 21 else f"Resumo {k}")
    gh.passa(61)
    assert lt.conferir(iid(13, 18, 3), DESDE) == Leitura("a", iid(13, 18, 3), datetime(2026, 11, 30, 13, 18, 3, tzinfo=MANAUS))
    assert lt.ler(DESDE).recado == iid(13, 20)                   # a tela mostraria o mais novo; o id antigo continua aceito pelo arquivo dele


def test_RN_VIS_007_conferir_so_nega_o_que_deixou_de_passar(gh):
    gh.recado(iid(13, 18, 3))
    gh.recado(iid(13, 19), "Resumo do dia")
    gh.recado(iid(12, 0), "Retomar as visitas")
    lt = leitor(gh)
    assert lt.conferir(iid(13, 18, 3), DESDE).estado == "a"
    assert lt.conferir(iid(13, 18, 3), datetime(2026, 11, 30, 13, 18, 4, tzinfo=MANAUS)).estado == "b"      # pausa mais nova que o recado
    assert lt.conferir(iid(13, 18, 3), datetime(2026, 11, 30, 13, 18, 3, tzinfo=MANAUS)).estado == "a"      # no mesmo instante vale
    assert lt.conferir(iid(12, 0), DESDE).estado == "b"                                                      # antes da pausa
    assert lt.conferir(iid(13, 19), DESDE).estado == "b"                                                     # existe, mas o assunto não vale
    assert lt.conferir(iid(13, 30), DESDE).estado == "b"                                                     # não existe
    assert lt.conferir("qualquer coisa", DESDE).estado == "b" and lt.conferir("", DESDE).estado == "b"
    gh.tirar(iid(13, 18, 3))
    gh.passa(61)
    assert lt.conferir(iid(13, 18, 3), DESDE).estado == "b"                                                  # o recado saiu do repositório


def test_RN_VIS_007_conferir_falha_de_leitura_e_d(gh):
    gh.recado(iid(13, 18, 3))
    gh.arvore_falha = 500
    assert leitor(gh).conferir(iid(13, 18, 3), DESDE).estado == "d"
    gh.arvore_falha = None
    gh.passa(61)
    lt = leitor(gh)
    gh.blobs_falham.add(next(iter(gh.blobs)))
    assert lt.conferir(iid(13, 18, 3), DESDE).estado == "d"


def test_RN_VIS_007_o_token_vai_so_no_header_e_nao_aparece_em_log_nem_excecao(gh, caplog):
    caplog.set_level(logging.DEBUG)
    gh.recado(iid(13, 18, 3))
    lt = leitor(gh)
    gh.arvore_falha = TimeoutError(f"Bearer {TOKEN_LEITURA}")      # até uma exceção que cite o token não chega ao log
    assert lt.ler(DESDE).estado == "d"
    gh.arvore_falha = 403
    gh.passa(61)
    assert lt.ler(DESDE).estado == "d"
    assert TOKEN_LEITURA not in caplog.text and "Bearer" not in caplog.text and "TimeoutError" in caplog.text
    assert TOKEN_LEITURA not in repr(lt) and TOKEN_LEITURA not in str(Leitura("d"))
    for u in gh.chamadas:
        assert TOKEN_LEITURA not in u                              # nunca na URL
    assert set(gh.tokens) == {TOKEN_LEITURA}


def test_RN_VIS_007_o_cliente_http_manda_o_token_so_no_header_com_tempo_curto_e_sem_seguir_redirecionamento(monkeypatch):
    visto = {}

    class Resp:
        status = 200

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def read(self, n):
            return b"{}"

    class Opener:
        def open(self, req, timeout):
            visto.update(url=req.full_url, auth=req.get_header("Authorization"), accept=req.get_header("Accept"), timeout=timeout)
            return Resp()

    def monta(*handlers):
        visto["handlers"] = handlers
        return Opener()

    monkeypatch.setattr(recados.urllib.request, "build_opener", monta)
    assert recados._http("https://api.github.com/repos/aloirr/bapcentral-recados/git/trees/main?recursive=1", "tok", 4) == (200, b"{}")
    assert visto["auth"] == "Bearer tok" and visto["accept"] == "application/vnd.github+json" and visto["timeout"] == 4
    assert "tok" not in visto["url"] and visto["handlers"] == (recados._SemRedirecionar,)
    assert recados._SemRedirecionar().redirect_request(None, None, 301, "", {}, "https://outro.exemplo") is None


# ---------------------------------------------------------------- a tela e o POST (T-0071 / 1B-01: DADO_PESSOAL destrava sozinha; pausas ativas retomam em 1 clique sem recado)
def test_T0071_pausa_dado_pessoal_herdada_retoma_em_1_clique_sem_recado_e_sem_chamar_github(ambiente, admin):
    # 1B-01: pausa legada DADO_PESSOAL em disco destrava automaticamente na leitura sem chamar o GitHub
    pausar(ambiente, "DADO_PESSOAL")
    pag_livre = abrir(admin)
    assert 'id="bt-retomar"' not in pag_livre
    assert pausa_atual(ambiente) is None and ambiente.chamadas == []

    # Pausa ativa legítima (ex.: MAXIMA_BLOQUEIO) continua retomando em 1 clique sem recado e sem chamar GitHub
    pausar(ambiente, "MAXIMA_BLOQUEIO")
    pag = abrir(admin)
    assert retomar_ativo(pag) and nota(pag) == ""
    assert "Número do recado do Alexandre" not in pag and 'name="recado"' not in pag
    assert ambiente.chamadas == []
    assert botao(pag, "bt-retomar").index("bt-principal") > 0 and pag.index('id="bt-retomar"') < pag.index('id="bt-diag"')
    assert "Retomado." in retomar(admin)
    assert pausa_atual(ambiente) is None and ambiente.chamadas == []
    reg = pedidos(ambiente)[-1]
    assert reg["retomar"] is True and reg["codigo"] == "MAXIMA_BLOQUEIO" and reg["recado"] == "" and reg["perfil"] == "admin"


def test_RN_VIS_007_as_outras_pausas_nao_mudam_e_nunca_chamam_o_github(ambiente, admin):
    for codigo in ("MAXIMA_SENHA", "MAXIMA_CONFIRMACAO", "MAXIMA_CAPTCHA", "MAXIMA_BLOQUEIO", "TELA_MUDOU"):
        pausar(ambiente, codigo)
        pag = abrir(admin)
        assert retomar_ativo(pag) and 'name="recado"' not in pag and nota(pag) == "", codigo
        assert "PC" not in re.search(r'class="vz-faixa vz-pausa".*?</section>', pag, re.S).group(0), codigo
        assert "BAP Tools" not in pag
    assert ambiente.chamadas == []
    pausar(ambiente, "MAXIMA_SENHA")
    assert "O admin retoma" not in pag and f"Avise o Alexandre; {visitas._RETOMA} depois." in abrir(admin)
    retomar(admin)
    assert pausa_atual(ambiente) is None and ambiente.chamadas == []
    assert pedidos(ambiente)[-1]["retomar"] is True and "origem" not in pedidos(ambiente)[-1]


def test_T0071_so_o_admin_pode_retomar_e_nunca_chama_github(ambiente, admin):
    from test_T0045_visitas import logar
    pausar(ambiente, "MAXIMA_BLOQUEIO")
    ger = logar(None, admin, "ger.t66", "gerente")
    tg = ger.get("/visitas/atualizar").text
    assert "Desde 30/11 12h31" in tg and "Rodar diagnóstico" not in tg and ">Retomar<" not in tg
    assert ger.get("/visitas/atualizar", headers={"X-Requested-With": "fetch"}).status_code == 200
    assert ger.post("/visitas/retomar", data={"csrf": token_form(ger, "/visitas/atualizar")}).status_code == 403
    assert pausa_atual(ambiente) is not None
    assert ambiente.chamadas == []


def test_RN_VIS_010_html_da_atualizacao_traz_as_marcas_para_a_troca(ambiente, admin):
    pausar(ambiente, "MAXIMA_BLOQUEIO")
    pag = admin.get("/visitas/atualizar", headers={"X-Requested-With": "fetch"}).text
    assert 'data-atualiza="20"' in pag and '<div class="vz-slot" data-vz="diag-recado" data-vz-digitavel></div>' in pag
    assert 'data-vz="diag-barra"' in pag and 'id="bt-retomar"' in barra(pag)


# ---------------------------------------------------------------- nenhuma saída pelo PC
def textos_do_site():
    saidas = []
    for codigo in visitas.CODIGOS:
        for fecho in (visitas.FECHO_LIDO, visitas.FECHO_MANUAL):
            saidas.append(visitas.texto_do_codigo(codigo, {"dia": "20261126", "dias_faltando": ["20261126"], "proxima": "06h30", "erros_vendedor": 2,
                                                          "achados": [{"coluna": "CELULA", "tipo": "cpf", "n": 1}], "em": "2026-11-30T12:31:00-04:00",
                                                          "fecho": fecho}))
    saidas += list(visitas.TRAVADO.values()) + [visitas.LOGIN_BARRADO_TEXTO, visitas.NAO_PAUSADA, visitas.PAUSA_MUDOU, visitas.RECADO_ACHADO,
                                               visitas.RECADO_FALTA, visitas.RECADO_NAO_LEU, visitas.DIAG_INTRO, visitas.DIAG_AVISO, visitas.DIAG_TESTES,
                                               visitas.FECHO_LIDO, visitas.FECHO_MANUAL, visitas._CONF, visitas._RETOMA]
    saidas.append(visitas.validar_periodo("20261101", "20261130", AGORA.date())[2])
    return saidas


def test_RN_VIS_010_nenhum_texto_do_site_manda_o_usuario_ao_pc():
    for t in textos_do_site():
        assert not re.search(r"\bPC\b|BAP Tools|programa do|Atualizar visitas do", t), t
    for nome in ("_PC", "_PC_RETOMA", "USE_O_PC"):
        assert not hasattr(visitas, nome), nome
    assert visitas.validar_periodo("20261101", "20261130", AGORA.date())[2] == "No máximo 7 dias por pedido; faça mais de um pedido."


def test_RN_VIS_010_as_frases_novas_sem_o_pc():
    f = visitas.texto_do_codigo
    assert f("MAXIMA_SENHA", {}) == "A Máxima recusou a senha do site. Avise o Alexandre; o admin retoma aqui depois."
    assert f("MAXIMA_CONFIRMACAO", {}) == f("MAXIMA_CAPTCHA", {}) == "A Máxima pediu uma confirmação; o admin retoma aqui."
    assert f("MAXIMA_BLOQUEIO", {}) == "A Máxima bloqueou o acesso do site; o admin retoma aqui."
    assert f("DESCOMPRESSAO_TETO", {"dia": "20261126"}) == "Um dia não foi aceito pelo site (26/11): Excel grande demais. Avise o suporte."
    assert f("ERRO_INTERNO", {}) == "Algo deu errado. Avise o suporte."
    assert visitas.LOGIN_BARRADO_TEXTO == "Amanhã o site volta sozinho."
    ach = [{"coluna": "CELULA", "tipo": "cpf", "n": 1}]
    base = {"dia": "20261126", "achados": ach}
    assert f("DADO_PESSOAL", base).endswith("os valores sensíveis são descartados sem gravar. O admin retoma aqui.")


def test_RN_VIS_007_sem_inicio_da_pausa_nenhum_recado_passa_e_nao_chama_o_github(gh):
    gh.recado(iid(13, 18, 3))
    lt = leitor(gh)
    assert lt.ler(None) == Leitura("b") and lt.conferir(iid(13, 18, 3), None) == Leitura("b") and gh.chamadas == []
    assert recados._sufixo(iid(13, 18, 3)) == 1 and recados._sufixo(iid(13, 18, 3, n=7)) == 7
