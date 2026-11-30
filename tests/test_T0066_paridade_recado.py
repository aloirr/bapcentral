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
    assert any(k == "CODIGOS" for _, k, _ in textos) and any(k == "LOGIN_BARRADO_TEXTO" for _, k, _ in textos)
    achados = [(m, k, p) for m, k, t in textos for p in PROIBIDAS if p in t.lower()]
    assert achados == []
    for nome in ("_PC", "_PC_RETOMA", "USE_O_PC"):                  # saem dos textos (v1.5)
        assert not hasattr(visitas, nome), nome


# ===================================================================================================== (3) web × contrato
# Contrato visitas-nuvem v1.5 com os ajustes de 9ce7686 (§5 "Textos sem o PC" e §4.5 "O recado de retomada"): as frases
# que ele fixa, literais. O texto é da web (fonte única); aqui só a conferência.
_A = REMETENTE.capitalize()
_FRASES_DO_CONTRATO = {
    "_SUPORTE": "Avise o suporte.",
    "LOGIN_BARRADO_TEXTO": "Amanhã o site volta sozinho.",            # login recusado E teto de 8 acessos (RN-VIS-005/008)
    "FECHO_LIDO": f"O admin retoma aqui quando o {_A} autorizar.",
    "FECHO_MANUAL": f"O admin retoma aqui com o número do recado do {_A}.",
    "RECADO_ACHADO": "Autorizado pelo recado de {quando}.",
    "RECADO_FALTA": f"Falta recado do {_A} com “retomar as visitas” no assunto, depois da pausa.",
    "RECADO_NAO_LEU": "Não deu para ler os recados agora.",
    "NAO_PAUSADA": "A nuvem não está pausada.",
    "PAUSA_MUDOU": "A pausa mudou; confira a tela e aperte Retomar de novo.",
}
_CODIGOS_DO_CONTRATO = {
    "TELA_MUDOU": "A tela da Máxima mudou. Avise o suporte.",
    "DESCOMPRESSAO_TETO": "Um dia não foi aceito pelo site ({d}): Excel grande demais. Avise o suporte.",
    "ERRO_INTERNO": "Algo deu errado. Avise o suporte.",
    "MAXIMA_CONFIRMACAO": "A Máxima pediu uma confirmação; o admin retoma aqui.",
    "MAXIMA_CAPTCHA": "A Máxima pediu uma confirmação; o admin retoma aqui.",
    "MAXIMA_BLOQUEIO": "A Máxima bloqueou o acesso do site; o admin retoma aqui.",
    "DADO_PESSOAL": "O Espelho da Máxima trouxe{q}; o site não guarda esse dado. {f}",
}


@pytest.mark.parametrize("nome", sorted(_FRASES_DO_CONTRATO))
def test_RN_VIS_007_constantes_de_frase_da_web_iguais_ao_contrato(web, nome):
    _, visitas = web
    assert getattr(visitas, nome) == _FRASES_DO_CONTRATO[nome]


@pytest.mark.parametrize("codigo", sorted(_CODIGOS_DO_CONTRATO))
def test_RN_VIS_007_textos_de_CODIGOS_iguais_ao_contrato(web, codigo):
    _, visitas = web
    assert visitas.CODIGOS[codigo][1] == _CODIGOS_DO_CONTRATO[codigo]


def test_RN_VIS_008_login_barrado_e_teto_de_8_usam_a_mesma_constante(web):
    """§5: "a mesma constante LOGIN_BARRADO_TEXTO ... (não há constante à parte para o teto de acessos)"."""
    _, visitas = web
    assert not hasattr(visitas, "TETO_ACESSOS_TEXTO")
    assert [k for k, v in vars(visitas).items() if isinstance(v, str) and "volta sozinho" in v] == ["LOGIN_BARRADO_TEXTO"]


def test_RN_VIS_007_os_codigos_de_suporte_terminam_na_mesma_constante(web):
    _, visitas = web
    for c in ("TELA_MUDOU", "DESCOMPRESSAO_TETO", "ERRO_INTERNO"):
        assert visitas.CODIGOS[c][1].endswith(" " + visitas._SUPORTE), c


def test_RN_VIS_007_RE_RECADO_aceita_o_mesmo_que_o_padrao_do_contrato(web):
    """§4.5 escreve `^R-(\\d{8})-(\\d{6})(?:-\\d+)?-alexandre$`; a web captura também o sufixo. O que importa é aceitar e
    recusar os mesmos ids e dar a mesma data e hora."""
    import re
    recados, _ = web
    contrato = re.compile(r"^R-(\d{8})-(\d{6})(?:-\d+)?-" + REMETENTE + "$")
    ids = [f"R-20261130-131803-{REMETENTE}", f"R-20261130-131803-2-{REMETENTE}", f"R-20261130-131803-12-{REMETENTE}",
           f"R-20261130-131803--{REMETENTE}", f"R-20261130-131803-x-{REMETENTE}", "R-20261130-131803-po",
           f"R-2026113-131803-{REMETENTE}", f"R-20261130-131803-{REMETENTE}.md", f" R-20261130-131803-{REMETENTE}"]
    for i in ids:
        mc, mw = contrato.match(i), recados.RE_RECADO.match(i)
        assert bool(mc) == bool(mw), i
        if mc:
            assert mc.group(1, 2) == mw.group(1, 2)


# ===================================================================================================== (4) o 409 do Retomar
# §4.5: recusas 409 `{"erro": str}`: sem pausa = NAO_PAUSADA; a pausa mudou entre a tela e o clique = RECADO_FALTA para
# quem veio pelo recado lido e PAUSA_MUDOU para os outros (sem o token, ou pausa de outro código); com o token, o id que
# não passa = RECADO_FALTA e a falha de leitura = RECADO_NAO_LEU. Em toda recusa, nenhuma linha nova no `pedidos.jsonl`.
_PAUSA = "2026-11-30T12:31:00-04:00"
_OUTRA_PAUSA = "2026-11-30T13:19:45-04:00"


def _agora(recados):
    return datetime(2026, 11, 30, 13, 20, 0, tzinfo=recados.MANAUS)


def _pausar(pasta: Path, codigo="DADO_PESSOAL", desde=_PAUSA):
    (pasta / "visitas").mkdir(parents=True, exist_ok=True)
    estado = {"pausado": {"codigo": codigo, "desde": desde} if codigo else None,
              "diagnostico": {"estado": "ok", "em": None, "codigo": None}}
    (pasta / "visitas" / "estado.json").write_text(json.dumps(estado), encoding="utf-8")


def _retomadas(pasta: Path):
    arq = pasta / "visitas" / "pedidos.jsonl"
    linhas = arq.read_text(encoding="utf-8").splitlines() if arq.exists() else []
    return [json.loads(x) for x in linhas if json.loads(x).get("retomar")]


def _recusa(visitas, v, recado, agora_):
    with pytest.raises(visitas.ErroVisitas) as e:
        v.retomar(recado, "admin", agora_)
    assert e.value.status == 409
    return e.value.corpo["erro"]


class _GitHubQueMudaAPausa(GitHubFalso):
    """Na leitura do blob (o `conferir` do POST, já fora da 1ª trava), outra pausa chega."""

    def __init__(self, lista, pasta, codigo="DADO_PESSOAL"):
        super().__init__(lista)
        self.pasta, self.codigo = pasta, codigo

    def __call__(self, url, token, timeout):
        if "/git/blobs/" in url:
            _pausar(self.pasta, self.codigo, _OUTRA_PAUSA)
        return super().__call__(url, token, timeout)


def _visitas_lido(web, monkeypatch, tmp_path, http):
    recados, visitas = web
    monkeypatch.setattr(recados, "_http", http)
    monkeypatch.setattr(recados, "_mono", lambda: 1000.0)
    return visitas.Visitas(tmp_path, leitor=recados.Leitor("token-ficticio-de-leitura"))


@precisa_node
def test_RN_VIS_007_retomar_lido_com_a_pausa_mudando_no_meio_e_RECADO_FALTA(web, monkeypatch, tmp_path):
    recados, visitas = web
    r = recado_do_coord("Retomar as visitas")
    _pausar(tmp_path)
    v = _visitas_lido(web, monkeypatch, tmp_path, _GitHubQueMudaAPausa([(r["id1"], r["texto1"])], tmp_path))
    assert _recusa(visitas, v, r["id1"], _agora(recados)) == visitas.RECADO_FALTA
    assert _retomadas(tmp_path) == []


def test_RN_VIS_007_retomar_manual_com_a_pausa_mudando_no_meio_e_PAUSA_MUDOU(web, monkeypatch, tmp_path):
    """Sem o token (modo manual): o id digitado no formato do coord.mjs (com o -2-) e outra pausa na 2ª leitura do estado."""
    recados, visitas = web
    _pausar(tmp_path)
    v = visitas.Visitas(tmp_path, leitor=recados.Leitor(""))
    lido, n = visitas.Visitas._ler, {"n": 0}

    def _ler_que_muda(self, agora_):
        n["n"] += 1
        if n["n"] == 2:                                   # a 1ª é a do começo do POST; a 2ª, a da gravação
            _pausar(tmp_path, desde=_OUTRA_PAUSA)
        return lido(self, agora_)

    monkeypatch.setattr(visitas.Visitas, "_ler", _ler_que_muda)
    erro = _recusa(visitas, v, f"R-20261130-131803-2-{REMETENTE}", _agora(recados))
    assert erro == visitas.PAUSA_MUDOU and erro != visitas.RECADO_FALTA
    assert _retomadas(tmp_path) == []


def test_RN_VIS_007_retomar_de_outra_pausa_com_token_e_PAUSA_MUDOU_sem_ler_o_github(web, monkeypatch, tmp_path):
    """Pausa de outro código (MAXIMA_SENHA) com o token ligado: não lê recado; a pausa que muda dá PAUSA_MUDOU."""
    recados, visitas = web
    _pausar(tmp_path, "MAXIMA_SENHA")
    gh = GitHubFalso([])
    v = _visitas_lido(web, monkeypatch, tmp_path, gh)
    lido, n = visitas.Visitas._ler, {"n": 0}

    def _ler_que_muda(self, agora_):
        n["n"] += 1
        if n["n"] == 2:
            _pausar(tmp_path, "MAXIMA_SENHA", _OUTRA_PAUSA)
        return lido(self, agora_)

    monkeypatch.setattr(visitas.Visitas, "_ler", _ler_que_muda)
    assert _recusa(visitas, v, "", _agora(recados)) == visitas.PAUSA_MUDOU
    assert gh.urls == [] and _retomadas(tmp_path) == []


@precisa_node
def test_RN_VIS_007_retomar_lido_id_que_nao_passa_e_RECADO_FALTA_e_falha_de_leitura_e_RECADO_NAO_LEU(web, monkeypatch, tmp_path):
    recados, visitas = web
    nao = recado_do_coord("Não retomar as visitas")
    _pausar(tmp_path)
    v = _visitas_lido(web, monkeypatch, tmp_path, GitHubFalso([(nao["id1"], nao["texto1"])]))
    assert _recusa(visitas, v, nao["id1"], _agora(recados)) == visitas.RECADO_FALTA
    v = _visitas_lido(web, monkeypatch, tmp_path, lambda url, token, timeout: (500, b""))
    assert _recusa(visitas, v, f"R-20261130-131803-{REMETENTE}", _agora(recados)) == visitas.RECADO_NAO_LEU
    assert _retomadas(tmp_path) == []


def test_RN_VIS_007_retomar_sem_pausa_e_NAO_PAUSADA(web, tmp_path):
    recados, visitas = web
    _pausar(tmp_path, codigo=None)
    v = visitas.Visitas(tmp_path, leitor=recados.Leitor(""))
    assert _recusa(visitas, v, "", _agora(recados)) == visitas.NAO_PAUSADA


@precisa_node
@pytest.mark.parametrize("modo", ["lido", "manual"])
def test_RN_VIS_007_retomar_que_passa_grava_a_origem(web, monkeypatch, tmp_path, modo):
    """O caminho feliz dos dois modos, com o id do coord.mjs (o -2- no manual): uma linha no `pedidos.jsonl` com a origem."""
    recados, visitas = web
    r = recado_do_coord("Retomar as visitas")
    _pausar(tmp_path)
    if modo == "lido":
        v, rid = _visitas_lido(web, monkeypatch, tmp_path, GitHubFalso([(r["id1"], r["texto1"])])), r["id1"]
    else:
        v, rid = visitas.Visitas(tmp_path, leitor=recados.Leitor("")), r["id2"]
    assert v.retomar(rid, "admin", _agora(recados)) == "Retomado."
    linhas = _retomadas(tmp_path)
    assert len(linhas) == 1 and linhas[0]["recado"] == rid and linhas[0]["origem"] == modo
