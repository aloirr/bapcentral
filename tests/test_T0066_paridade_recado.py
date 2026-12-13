"""T-0066 (B11, decisões de 30/11/2026; contrato visitas-nuvem v1.5): paridade entre o recado que o `scripts/coord.mjs`
grava e o que o site (`web/app/recados.py`) aceita como recado de retomada (RN-VIS-007), as frases do contrato v1.5 (§5
e §4.5) que a web não fixa por literal e os 409 do Retomar que os testes da web não pegam. O resto é de
`web/tests/test_T0066_retomar_recado.py` (RD-0349).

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
@pytest.mark.parametrize("assunto,passa", [("Retomar as visitas", True), ("Não retomar as visitas", False)])
def test_RN_VIS_007_o_leitor_aceita_o_recado_do_coord_mjs_pela_regra_do_assunto(web, monkeypatch, assunto, passa):
    """O caminho do recado real até o `Leitor`; os casos da regra do assunto ficam em web/tests/test_T0066_retomar_recado.py."""
    recados, _ = web
    r = recado_do_coord(assunto)
    lt = _leitor(recados, monkeypatch, [(r["id1"], r["texto1"])])
    lido = lt.ler(_desde(recados))
    if passa:
        assert lido == recados.Leitura("a", r["id1"], datetime(2026, 11, 30, 13, 18, 3, tzinfo=recados.MANAUS))
        assert lt.conferir(r["id1"], _desde(recados)).estado == "a"
    else:
        assert lido.estado == "b" and lt.conferir(r["id1"], _desde(recados)).estado == "b"


# ===================================================================================================== (2) web × contrato
# Contrato visitas-nuvem v1.5 com os ajustes (55a2d03; §5 "Textos sem o PC" e §4.5 "O recado de retomada"): as frases
# que ele fixa e que a web não fixa por literal nos testes dela (as outras ficam em web/tests). O texto é da web.
_A = REMETENTE.capitalize()
_FRASES_DO_CONTRATO = {
    "_SUPORTE": "Avise o suporte.",
    "RECADO_ACHADO": "Autorizado pelo recado de {quando}.",
    "RECADO_FALTA": f"Falta recado do {_A} com “retomar as visitas” no assunto, depois da pausa.",
    "RECADO_NAO_LEU": "Não deu para ler os recados agora.",
    "NAO_PAUSADA": "A nuvem não está pausada.",
    "PAUSA_MUDOU": "A pausa mudou; confira a tela e aperte Retomar de novo.",
}


@pytest.mark.parametrize("nome", sorted(_FRASES_DO_CONTRATO))
def test_RN_VIS_007_constantes_de_frase_da_web_iguais_ao_contrato(web, nome):
    _, visitas = web
    assert getattr(visitas, nome) == _FRASES_DO_CONTRATO[nome]


def test_RN_VIS_007_modelo_do_DADO_PESSOAL_igual_ao_contrato(web):
    _, visitas = web
    if "DADO_PESSOAL" in visitas.PAUSAM:
        assert visitas.CODIGOS["DADO_PESSOAL"][1] == "O Espelho da Máxima trouxe{q}; o site não guarda esse dado. {f}"
    else:
        assert visitas.CODIGOS["DADO_PESSOAL"][1] == "O Espelho da Máxima trouxe{q}; os valores sensíveis são descartados sem gravar. {f}"


def test_RN_VIS_008_login_barrado_e_teto_de_8_usam_a_mesma_constante(web):
    """§5: "a mesma constante LOGIN_BARRADO_TEXTO ... (não há constante à parte para o teto de acessos)"."""
    _, visitas = web
    assert not hasattr(visitas, "TETO_ACESSOS_TEXTO")
    assert [k for k, v in vars(visitas).items() if isinstance(v, str) and "volta sozinho" in v] == ["LOGIN_BARRADO_TEXTO"]


def test_RN_VIS_007_os_codigos_de_suporte_terminam_na_mesma_constante(web):
    _, visitas = web
    for c in ("TELA_MUDOU", "DESCOMPRESSAO_TETO", "ERRO_INTERNO"):
        assert visitas.CODIGOS[c][1].endswith(" " + visitas._SUPORTE), c


# ===================================================================================================== (3) o Retomar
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
    codigo = "DADO_PESSOAL" if "DADO_PESSOAL" in visitas.PAUSAM else "MAXIMA_SENHA"
    _pausar(tmp_path, codigo)
    gh = _GitHubQueMudaAPausa([(r["id1"], r["texto1"])], tmp_path, codigo)
    v = _visitas_lido(web, monkeypatch, tmp_path, gh)
    if "DADO_PESSOAL" in visitas.PAUSAM:
        assert _recusa(visitas, v, r["id1"], _agora(recados)) == visitas.RECADO_FALTA
        assert _retomadas(tmp_path) == []
    else:
        # T-0071: sem trava de recado do Alexandre — retoma direto em 1 clique sem ir ao GitHub
        assert v.retomar("", "admin", _agora(recados)) == "Retomado."
        assert gh.urls == [] and len(_retomadas(tmp_path)) == 1


def test_RN_VIS_007_retomar_de_outra_pausa_com_token_e_PAUSA_MUDOU_sem_ler_o_github(web, monkeypatch, tmp_path):
    """Pausa de outro código (MAXIMA_SENHA) com o token ligado: nunca lê o GitHub."""
    recados, visitas = web
    _pausar(tmp_path, "MAXIMA_SENHA")
    gh = GitHubFalso([])
    v = _visitas_lido(web, monkeypatch, tmp_path, gh)
    if "DADO_PESSOAL" in visitas.PAUSAM:
        lido, n = visitas.Visitas._ler, {"n": 0}

        def _ler_que_muda(self, agora_):
            n["n"] += 1
            if n["n"] == 2:
                _pausar(tmp_path, "MAXIMA_SENHA", _OUTRA_PAUSA)
            return lido(self, agora_)

        monkeypatch.setattr(visitas.Visitas, "_ler", _ler_que_muda)
        assert _recusa(visitas, v, "", _agora(recados)) == visitas.PAUSA_MUDOU
        assert gh.urls == [] and _retomadas(tmp_path) == []
    else:
        assert v.retomar("", "admin", _agora(recados)) == "Retomado."
        assert gh.urls == [] and len(_retomadas(tmp_path)) == 1


def test_RN_VIS_007_retomar_lido_com_falha_de_leitura_e_409_com_RECADO_NAO_LEU(web, monkeypatch, tmp_path):
    recados, visitas = web
    codigo = "DADO_PESSOAL" if "DADO_PESSOAL" in visitas.PAUSAM else "MAXIMA_SENHA"
    _pausar(tmp_path, codigo)
    v = _visitas_lido(web, monkeypatch, tmp_path, lambda url, token, timeout: (500, b""))
    if "DADO_PESSOAL" in visitas.PAUSAM:
        assert _recusa(visitas, v, f"R-20261130-131803-{REMETENTE}", _agora(recados)) == visitas.RECADO_NAO_LEU
        assert _retomadas(tmp_path) == []
    else:
        # T-0071: mesmo com GitHub 500, retoma em 1 clique sem depender de recado
        assert v.retomar("", "admin", _agora(recados)) == "Retomado."
        assert len(_retomadas(tmp_path)) == 1


def test_RN_VIS_007_retomar_sem_pausa_e_NAO_PAUSADA(web, tmp_path):
    recados, visitas = web
    _pausar(tmp_path, codigo=None)
    v = visitas.Visitas(tmp_path, leitor=recados.Leitor(""))
    assert _recusa(visitas, v, "", _agora(recados)) == visitas.NAO_PAUSADA
