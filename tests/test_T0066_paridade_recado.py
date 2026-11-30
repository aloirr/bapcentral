"""T-0066 (B11, decisões de 30/11/2026; contrato visitas-nuvem v1.5): paridade entre o recado que o `scripts/coord.mjs`
grava e o que o site (`web/app/recados.py`) aceita como recado de retomada (RN-VIS-007), a tela sem saída pelo PC e as
frases que o contrato v1.5 §5 fixa.

O recado vem do código REAL do `coord.mjs`: o teste recorta do comando `enviar` o `gerarId` e o `montar` e os roda no
node, com o `horaLocal` do `coord-lib.mjs` e um relógio fixo. Sem rede, sem gravar nada (nem no disco, nem no
repositório de recados): o GitHub é o dublê `recados._http`. Dados fictícios; o remetente é o nome fixo que o site exige.
"""
from __future__ import annotations

import base64
import hashlib
import json
import os
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path

import pytest

from tests.conftest import _web_do_checkout

RAIZ = Path(__file__).resolve().parent.parent
COORD = RAIZ / "scripts" / "coord.mjs"
COORD_LIB = RAIZ / "scripts" / "coord-lib.mjs"
REMETENTE = "alex" + "andre"            # o único remetente que o site aceita (recados.REMETENTE)
# 30/11/2026 13h18min03 em Manaus = 17h18min03 UTC
UTC_MS = int(datetime(2026, 11, 30, 17, 18, 3, tzinfo=timezone.utc).timestamp() * 1000)

precisa_node = pytest.mark.skipif(shutil.which("node") is None, reason="sem node (o CI tem o node 22)")


@pytest.fixture(scope="module")
def web():
    with _web_do_checkout("recados", "visitas") as (recados, visitas):
        yield recados, visitas


# ------------------------------------------------------------------------------- o recado do coord.mjs, de verdade
def _trecho_do_enviar() -> str:
    """`const t = agoraLocal();` ... `].join('\\n');` do comando `enviar`: o `gerarId` e o `montar`."""
    txt = COORD.read_text(encoding="utf-8")
    ini = txt.index("const t = agoraLocal();", txt.index("case 'enviar':"))
    fim = txt.index("].join('\\n');", ini) + len("].join('\\n');")
    trecho = txt[ini:fim]
    assert "const gerarId" in trecho and "const montar" in trecho, "o enviar do coord.mjs mudou de forma"
    return trecho


_JS = """
import { horaLocal } from %(lib)s;
const agoraLocal = () => horaLocal(new Date(%(ms)d), 'America/Manaus');
const e = JSON.parse(process.env.BAP_TESTE_RECADO);
const de = e.de, para = ['gerente-projetos'], cc = ['po'], tipo = 'aviso', prioridade = 'normal';
const o = { assunto: e.assunto, tarefa: 'T-0066' };
const corpo = '## Contexto\\nTexto ficticio.\\n';
%(trecho)s
const id1 = gerarId(new Set());
const id2 = gerarId(new Set([id1]));
console.log(JSON.stringify({ id1, id2, texto1: montar(id1), texto2: montar(id2) }));
"""


def recado_do_coord(assunto: str, de: str = REMETENTE) -> dict:
    """{id1, id2, texto1, texto2}: o 1º recado do segundo e o 2º no MESMO segundo (o `-2-` do `gerarId`)."""
    js = _JS % {"lib": json.dumps(COORD_LIB.as_uri()), "ms": UTC_MS, "trecho": _trecho_do_enviar()}
    env = dict(os.environ, BAP_TESTE_RECADO=json.dumps({"de": de, "assunto": assunto}))
    r = subprocess.run(["node", "--input-type=module", "-e", js], capture_output=True, text=True, env=env,
                       timeout=60, cwd=RAIZ)
    assert r.returncode == 0, r.stderr[-800:]
    return json.loads(r.stdout)


# ------------------------------------------------------------------------------- o GitHub de mentira
def _sha(texto: str) -> str:
    return hashlib.sha1(texto.encode("utf-8")).hexdigest()


class GitHubFalso:
    """Árvore `recados/<destino>/<id>.md` (o mesmo recado no para e no cc) e os blobs em base64, como a API devolve."""

    def __init__(self, recados_: list[tuple[str, str]]):
        self.blobs = {_sha(t): t for _, t in recados_}
        self.arvore = {"truncated": False, "tree": [
            {"type": "blob", "path": f"recados/{d}/{id_}.md", "sha": _sha(t)}
            for id_, t in recados_ for d in ("gerente-projetos", "po")]}
        self.urls = []

    def __call__(self, url, token, timeout):
        self.urls.append(url)
        if "/git/trees/" in url:
            return 200, json.dumps(self.arvore).encode()
        sha = url.rsplit("/", 1)[1]
        conteudo = base64.b64encode(self.blobs[sha].encode("utf-8")).decode("ascii")
        return 200, json.dumps({"encoding": "base64", "content": conteudo}).encode()


def _leitor(recados, monkeypatch, lista):
    monkeypatch.setattr(recados, "_http", GitHubFalso(lista))
    monkeypatch.setattr(recados, "_mono", lambda: 1000.0)
    return recados.Leitor("token-ficticio-de-leitura")


def _desde(recados):
    return datetime(2026, 11, 30, 12, 0, 0, tzinfo=recados.MANAUS)       # a pausa começou antes do recado


# ===================================================================================================== (1) o formato
@precisa_node
def test_RN_VIS_007_id_e_cabecalho_do_coord_mjs_passam_na_leitura_minima_do_site(web):
    recados, _ = web
    r = recado_do_coord("Retomar as visitas")
    assert r["id1"] == f"R-20261130-131803-{REMETENTE}"
    assert r["id2"] == f"R-20261130-131803-2-{REMETENTE}"          # 2 no mesmo segundo: o sufixo -2-
    quando = datetime(2026, 11, 30, 13, 18, 3, tzinfo=recados.MANAUS)
    for id_, texto in ((r["id1"], r["texto1"]), (r["id2"], r["texto2"])):
        assert recados.RE_RECADO.match(id_), id_
        assert recados.quando_do_id(id_) == quando
        assert recados.cabecalho(texto) == (REMETENTE, "Retomar as visitas")
        assert f"id: {id_}" in texto                                 # o id do arquivo é o do cabeçalho
    assert recados._sufixo(r["id1"]) == 1 and recados._sufixo(r["id2"]) == 2


@precisa_node
def test_RN_VIS_007_remetente_que_nao_e_o_do_site_fica_fora(web):
    recados, _ = web
    r = recado_do_coord("Retomar as visitas", de="po")
    assert not recados.RE_RECADO.match(r["id1"]) and not recados.RE_RECADO.match(r["id2"])
    assert recados.cabecalho(r["texto1"]) == ("po", "Retomar as visitas")
    assert recados.recado_de_retomada(*recados.cabecalho(r["texto1"])) is False


@precisa_node
@pytest.mark.parametrize("assunto,passa", [
    ("Retomar as visitas", True),
    ("RETOMAR AS VISITAS da pausa de hoje", True),
    ("Pode retomar as visitas", True),
    ("Não retomar as visitas", False),
    ("Nao retomar as visitas ainda", False),
    ("Nunca retomar visitas sem conferir", False),
    ("Retomar o robô", False),
    ("Visitas: relatório do mês", False),
])
def test_RN_VIS_007_o_leitor_aceita_o_recado_do_coord_mjs_pela_regra_do_assunto(web, monkeypatch, assunto, passa):
    recados, _ = web
    r = recado_do_coord(assunto)
    lt = _leitor(recados, monkeypatch, [(r["id1"], r["texto1"])])
    lido = lt.ler(_desde(recados))
    if passa:
        assert lido == recados.Leitura("a", r["id1"], datetime(2026, 11, 30, 13, 18, 3, tzinfo=recados.MANAUS))
        assert lt.conferir(r["id1"], _desde(recados)).estado == "a"
    else:
        assert lido.estado == "b" and lt.conferir(r["id1"], _desde(recados)).estado == "b"


@precisa_node
def test_RN_VIS_007_sufixo_2_no_mesmo_segundo_o_mais_novo_que_passa_vale(web, monkeypatch):
    recados, _ = web
    a = recado_do_coord("Relatorio das visitas")                     # 1º do segundo: não é de retomada
    b = recado_do_coord("Retomar as visitas")                        # 2º do mesmo segundo: -2-
    lista = [(a["id1"], a["texto1"]), (b["id2"], b["texto2"])]
    lt = _leitor(recados, monkeypatch, lista)
    assert lt.ler(_desde(recados)).recado == b["id2"]
    assert lt.conferir(b["id2"], _desde(recados)).estado == "a"
    assert lt.conferir(a["id1"], _desde(recados)).estado == "b"
    # a ordem do mesmo segundo é a do sufixo: o -2- (mais novo) é conferido antes do 1º
    ordem = [c[0] for c in recados.candidatos(GitHubFalso(lista).arvore, _desde(recados))]
    assert ordem == [b["id2"], a["id1"]]


@precisa_node
def test_RN_VIS_007_recado_de_antes_da_pausa_nao_vale(web, monkeypatch):
    recados, _ = web
    r = recado_do_coord("Retomar as visitas")
    lt = _leitor(recados, monkeypatch, [(r["id1"], r["texto1"])])
    depois = datetime(2026, 11, 30, 13, 18, 4, tzinfo=recados.MANAUS)
    assert lt.ler(depois).estado == "b" and lt.conferir(r["id1"], depois).estado == "b"


# ===================================================================================================== (2) sem o PC
PROIBIDAS = ("atualizar visitas do pc", "programa do pc", "bap tools")


def _textos(v):
    if isinstance(v, str):
        yield v
    elif isinstance(v, dict):
        for x in v.values():
            yield from _textos(x)
    elif isinstance(v, (list, tuple, set, frozenset)):
        for x in v:
            yield from _textos(x)


def test_RN_VIS_007_nenhuma_frase_do_site_manda_o_usuario_ao_pc(web):
    """Contrato v1.5 §5 ("Sem saída pelo PC"): varre todas as constantes de texto de `visitas.py` e `recados.py`."""
    recados, visitas = web
    textos = [(m.__name__, k, t) for m in (visitas, recados) for k, v in vars(m).items()
              if not k.startswith("__") and isinstance(v, (str, dict, list, tuple, set, frozenset))
              for t in _textos(v)]
    assert any(k == "CODIGOS" for _, k, _ in textos) and any(k == "TETO_ACESSOS_TEXTO" for _, k, _ in textos)
    achados = [(m, k, p) for m, k, t in textos for p in PROIBIDAS if p in t.lower()]
    assert achados == []
    for nome in ("_PC", "_PC_RETOMA", "USE_O_PC"):                  # saem dos textos (v1.5)
        assert not hasattr(visitas, nome), nome


# ===================================================================================================== (3) web × contrato
_FIM_AMANHA = "; amanhã o site volta sozinho."


def _codigo(v, c):
    return v.CODIGOS[c][1]


@pytest.mark.parametrize("onde,obter,esperado,modo", [pytest.param(*p, id=p[0]) if type(p) is tuple else p for p in [
    ("TELA_MUDOU", lambda v: _codigo(v, "TELA_MUDOU"), "A tela da Máxima mudou. Avise o suporte.", "igual"),
    ("DESCOMPRESSAO_TETO", lambda v: _codigo(v, "DESCOMPRESSAO_TETO"),
     "Um dia não foi aceito pelo site ({d}): Excel grande demais. Avise o suporte.", "igual"),
    ("ERRO_INTERNO", lambda v: _codigo(v, "ERRO_INTERNO"), "Algo deu errado. Avise o suporte.", "igual"),
    ("MAXIMA_CONFIRMACAO", lambda v: _codigo(v, "MAXIMA_CONFIRMACAO"),
     "A Máxima pediu uma confirmação; o admin retoma aqui depois.", "igual"),
    ("MAXIMA_CAPTCHA", lambda v: _codigo(v, "MAXIMA_CAPTCHA"),
     "A Máxima pediu uma confirmação; o admin retoma aqui depois.", "igual"),
    ("MAXIMA_BLOQUEIO", lambda v: _codigo(v, "MAXIMA_BLOQUEIO"),
     "A Máxima bloqueou o acesso do site; o admin retoma aqui depois.", "igual"),
    ("DADO_PESSOAL", lambda v: _codigo(v, "DADO_PESSOAL"),
     "O Espelho da Máxima trouxe{q}; o site não guarda esse dado.", "comeca"),
    ("FECHO_LIDO", lambda v: v.FECHO_LIDO, f"o admin retoma aqui quando o {REMETENTE.capitalize()} autorizar.", "fecho"),
    ("FECHO_MANUAL", lambda v: v.FECHO_MANUAL,
     f"o admin retoma aqui com o número do recado do {REMETENTE.capitalize()}.", "fecho"),
    ("LOGIN_BARRADO_TEXTO", lambda v: v.LOGIN_BARRADO_TEXTO, _FIM_AMANHA, "termina"),
    pytest.param("TETO_ACESSOS_TEXTO", lambda v: v.TETO_ACESSOS_TEXTO, _FIM_AMANHA, "termina", marks=pytest.mark.xfail(
        strict=True, reason="T-0066: divergência aberta: a web diz '; amanhã volta sozinho.' e o contrato v1.5 §5 "
                            "'; amanhã o site volta sozinho.' (dono: modulo-web ou engenheiro-software)"),
        id="TETO_ACESSOS_TEXTO"),
]])
def test_RN_VIS_007_frases_da_web_iguais_ao_contrato_v1_5(web, onde, obter, esperado, modo):
    """Contrato visitas-nuvem v1.5 §5: as frases que ele fixa. RN-VIS-005 (login recusado), RN-VIS-008 (teto de 8
    acessos) e RN-VIS-007 (pausas e o fecho do DADO_PESSOAL). O fecho entra no meio do texto, depois de ". ": a
    maiúscula da 1ª letra é da web."""
    _, visitas = web
    texto = obter(visitas)
    if modo == "igual":
        assert texto == esperado
    elif modo == "comeca":
        assert texto.startswith(esperado)
    elif modo == "fecho":
        assert texto[:1].lower() + texto[1:] == esperado
    else:
        assert texto.endswith(esperado), texto
