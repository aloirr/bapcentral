"""T-0066 (RN-VIS-007): o site lê, no repositório de recados, o recado do Alexandre que autoriza o "Retomar" da pausa por DADO_PESSOAL.

Decisão pura + cliente HTTP fino; nenhuma regra na tela. A tela só mostra `Leitura.estado` ("a" achado, "b" sem recado, "c" sem token,
"d" a leitura falhou) e a data e a hora do id. O assunto e o texto do recado nunca saem daqui: de cada recado só se guardam o
remetente (`de:`) e o assunto (1ª linha `# ...`), em memória, para conferir.

FORMATO (fonte: docs/produto/07-time-e-coordenacao.md e `scripts/coord.mjs`, comando `enviar`): o recado é o arquivo
`recados/<destino>/R-AAAAMMDD-HHMMSS[-N]-<remetente>.md` (o mesmo recado vai a uma pasta por destino e cc, com o mesmo id e o
mesmo conteúdo), cabeçalho YAML entre `---` com `id`, `de`, `para`, `tipo`, `criado_em` (Manaus), e a 1ª linha do corpo
`# <assunto>`. A data do recado vem do próprio id (Manaus). O formulário de issue gera `...-alexandre.md` no mesmo formato.

SEGREDO: o token (`BAP_RECADOS_LEITURA_TOKEN`, fine-grained, só leitura, só este repositório) vai só no header Authorization.
Nunca em log, tela, exceção, resposta ou arquivo: o log diz só o nome da classe do erro ou o código HTTP.

CONSUMO: uma chamada à árvore (`git/trees/main?recursive=1`) e um blob por candidato ainda não visto (imutável: guardado por sha).
A leitura (inclusive a falha) vale 60 s: no máximo 1 leitura por minuto por processo, venha de onde vier o pedido.
"""
from __future__ import annotations

import base64
import json
import logging
import re
import threading
import time
import unicodedata
import urllib.error
import urllib.request
from collections import namedtuple
from datetime import datetime

from .edicoes import MANAUS

log = logging.getLogger("bap_web")

REPO = "aloirr/bapcentral-recados"
BRANCH = "main"
API = "https://api.github.com"
REMETENTE = "alexandre"
CANDIDATOS_MAX = 8            # os mais novos depois da pausa; o recado certo é sempre o mais novo que passa
CACHE_S = 60                  # no máximo 1 leitura por minuto
TIMEOUT_S = 4                 # por chamada
ORCAMENTO_S = 15              # a leitura inteira (árvore + blobs)
RESPOSTA_MAX = 8 * 1024 * 1024
BLOBS_GUARDADOS = 256

# Uma só, para o filtro dos caminhos, a conferência do id e o campo manual do estado `c`: grupos = data e hora (Manaus).
RE_RECADO = re.compile(r"^R-(\d{8})-(\d{6})(?:-(\d+))?-alexandre$")
RE_CAMINHO = re.compile(r"^recados/[^/]+/(R-[^/]+)\.md$")
RE_SHA = re.compile(r"^[0-9a-f]{40,64}$")
RE_PALAVRA = re.compile(r"[a-z0-9]+")

# estado: "a" achado | "b" sem recado | "c" sem token | "d" a leitura falhou. `recado` = o id; `quando` = a data e a hora do id (Manaus).
Leitura = namedtuple("Leitura", "estado recado quando", defaults=("", None))


# ------------------------------------------------------------------ regras puras (testadas)
def quando_do_id(id_: str) -> datetime | None:
    """"R-20261130-131803[-N]-alexandre" -> 30/11/2026 13h18min03 de Manaus; None se não for um id de recado do Alexandre ou a data não existir."""
    m = RE_RECADO.match(id_ or "")
    if not m:
        return None
    try:
        return datetime.strptime(m.group(1) + m.group(2), "%Y%m%d%H%M%S").replace(tzinfo=MANAUS)
    except ValueError:
        return None


def _sufixo(id_: str) -> int:
    """O `-N-` do id (a 2ª, 3ª... gravação no mesmo segundo); sem sufixo = 1."""
    m = RE_RECADO.match(id_ or "")
    return int(m.group(3) or 1) if m else 1


def assunto_de_retomada(assunto: str) -> bool:
    """O assunto (1ª linha `# ...`), sem maiúsculas nem acentos, tem as palavras "retomar" e "visitas" e NÃO tem "não" nem "nunca".
    A direção segura: um assunto estranho só deixa o botão apagado, nunca libera por engano."""
    sem_acento = unicodedata.normalize("NFKD", assunto or "").encode("ascii", "ignore").decode("ascii").lower()
    palavras = set(RE_PALAVRA.findall(sem_acento))
    return {"retomar", "visitas"} <= palavras and not ({"nao", "nunca"} & palavras)


def recado_de_retomada(de: str, assunto: str) -> bool:
    """Função pura (RN-VIS-007): o remetente é o Alexandre e o assunto é de retomada das visitas. A palavra solta no texto não vale."""
    return (de or "").strip().lower() == REMETENTE and assunto_de_retomada(assunto)


def cabecalho(texto: str) -> tuple[str, str]:
    """(`de`, assunto) do arquivo do recado; só estes dois (o resto do texto nunca é guardado nem registrado)."""
    linhas = (texto or "").lstrip("﻿").replace("\r\n", "\n").split("\n")
    de = assunto = ""
    i = 0
    if linhas and linhas[0].strip() == "---":
        i = 1
        while i < len(linhas) and linhas[i].strip() != "---":
            chave, _, valor = linhas[i].partition(":")
            if chave.strip() == "de":
                de = valor.strip().strip("'\"").lower()
            i += 1
        i += 1
    for linha in linhas[i:]:
        if linha.strip():
            if linha.startswith("# "):
                assunto = linha[2:].strip()
            break
    return de, assunto


def entradas(arvore: dict) -> list[tuple[str, str]]:
    """[(id, sha)] dos recados do Alexandre da árvore (`recados/<destino>/<id>.md`); as cópias por destino têm o mesmo id (vale a 1ª)."""
    vistos: dict[str, str] = {}
    for x in arvore.get("tree") or []:
        if not (isinstance(x, dict) and x.get("type") == "blob" and isinstance(x.get("path"), str)
                and isinstance(x.get("sha"), str) and RE_SHA.match(x["sha"])):
            continue
        m = RE_CAMINHO.match(x["path"])
        if m and RE_RECADO.match(m.group(1)):
            vistos.setdefault(m.group(1), x["sha"])
    return list(vistos.items())


def candidatos(arvore: dict, desde: datetime) -> list[tuple[str, str, datetime]]:
    """[(id, sha, quando)] dos recados do Alexandre com data e hora a partir de `desde` (o início da pausa; no mesmo instante vale, contrato v1.5 §4.5), do mais novo para o mais antigo."""
    out = []
    for id_, sha in entradas(arvore):
        q = quando_do_id(id_)
        if q is not None and q >= desde:
            out.append((id_, sha, q))
    return sorted(out, key=lambda c: (c[2], _sufixo(c[0])), reverse=True)


# ------------------------------------------------------------------ o acesso ao GitHub (injetável: os testes trocam `_http` e `_mono`)
def _mono() -> float:
    return time.monotonic()


class _SemRedirecionar(urllib.request.HTTPRedirectHandler):
    """O token nunca segue um redirecionamento para outro endereço: redirecionar vira falha (estado d)."""

    def redirect_request(self, *a, **k):
        return None


def _http(url: str, token: str, timeout: float) -> tuple[int, bytes]:
    """GET autenticado com a biblioteca padrão. Devolve (status, corpo); a rede ou o tempo que falham levantam (o chamador só registra a classe)."""
    req = urllib.request.Request(url, headers={
        "Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28", "User-Agent": "bap-central-web"})
    try:
        with urllib.request.build_opener(_SemRedirecionar).open(req, timeout=timeout) as r:
            return r.status, r.read(RESPOSTA_MAX + 1)
    except urllib.error.HTTPError as e:
        return e.code, b""


class Leitor:
    """Lê e confere o recado de retomada. Um por processo (a memória é o cache); `ler` e `conferir` nunca levantam: qualquer falha = estado d."""

    def __init__(self, token: str = ""):
        self._token = (token or "").strip()
        self._trava = threading.Lock()
        self._arv: tuple[float, dict | None] | None = None        # (hora da leitura, árvore ou None se falhou)
        self._res: tuple[str, float, Leitura] | None = None       # (pausa, hora da árvore, resultado)
        self._blobs: dict[str, tuple[str, str]] = {}              # sha -> (de, assunto); blob é imutável

    def __repr__(self) -> str:
        return f"Leitor(ativo={self.ativo})"

    @property
    def ativo(self) -> bool:
        return bool(self._token)

    # -- chamadas
    def _json(self, url: str, fim: float) -> dict | None:
        restante = fim - _mono()
        if restante <= 0:
            log.warning("leitura dos recados: tempo esgotado")
            return None
        try:
            status, corpo = _http(url, self._token, min(TIMEOUT_S, restante))
        except Exception as e:                                       # rede, tempo, TLS: nunca a mensagem (pode citar o endereço)
            log.warning("leitura dos recados falhou: %s", type(e).__name__)
            return None
        if status != 200 or len(corpo) > RESPOSTA_MAX:
            log.warning("leitura dos recados falhou: HTTP %s", status)
            return None
        try:
            dados = json.loads(corpo)
        except ValueError:
            log.warning("leitura dos recados falhou: JSON")
            return None
        return dados if isinstance(dados, dict) else None

    def _arvore(self) -> tuple[dict | None, float]:
        """A árvore do repositório (com a falha também guardada): só relê se a guardada tem mais de CACHE_S."""
        agora = _mono()
        if self._arv is not None and 0 <= agora - self._arv[0] <= CACHE_S:
            return self._arv[1], self._arv[0]
        a = self._json(f"{API}/repos/{REPO}/git/trees/{BRANCH}?recursive=1", agora + ORCAMENTO_S)
        if a is not None and (a.get("truncated") or not isinstance(a.get("tree"), list)):
            log.warning("leitura dos recados falhou: árvore incompleta")
            a = None
        self._arv = (agora, a)
        return a, agora

    def _blob(self, sha: str, fim: float) -> tuple[str, str] | None:
        """(de, assunto) do recado de blob `sha`; None = não deu para ler."""
        if sha in self._blobs:
            return self._blobs[sha]
        d = self._json(f"{API}/repos/{REPO}/git/blobs/{sha}", fim)
        if not d or d.get("encoding") != "base64" or not isinstance(d.get("content"), str):
            return None
        try:
            info = cabecalho(base64.b64decode(d["content"]).decode("utf-8", "replace"))
        except ValueError:
            return None
        if len(self._blobs) >= BLOBS_GUARDADOS:
            self._blobs.pop(next(iter(self._blobs)))
        self._blobs[sha] = info
        return info

    # -- o que a tela e o POST usam
    def ler(self, desde: datetime | None) -> Leitura:
        """A tela: o recado de retomada mais novo depois de `desde`. a = achado | b = nenhum dos até 8 mais novos passa | c = sem token |
        d = qualquer falha (lista, blob, tempo, JSON, HTTP): nunca b (um recado ilegível não pode dizer "falta recado")."""
        if not self.ativo:
            return Leitura("c")
        if desde is None:                                           # pausa sem início legível: nenhum recado passa (a direção segura)
            return Leitura("b")
        with self._trava:
            arv, t = self._arvore()
            chave = desde.isoformat()
            if self._res and self._res[0] == chave and self._res[1] == t:
                return self._res[2]
            r = self._avaliar(arv, desde)
            self._res = (chave, t, r)
            return r

    def _avaliar(self, arv: dict | None, desde: datetime) -> Leitura:
        if arv is None:
            return Leitura("d")
        fim = _mono() + ORCAMENTO_S
        for id_, sha, q in candidatos(arv, desde)[:CANDIDATOS_MAX]:
            info = self._blob(sha, fim)
            if info is None:
                return Leitura("d")
            if recado_de_retomada(*info):
                return Leitura("a", id_, q)
        return Leitura("b")

    def conferir(self, id_: str, desde: datetime | None) -> Leitura:
        """O POST do Retomar: confere o id enviado DIRETO pelo arquivo dele (não pela janela dos 8). Recado é imutável: chegar outro depois não
        o invalida. a = passa | b = deixou de passar (pausa mais nova que o recado, recado removido, assunto que não vale) | c = sem token | d = falha."""
        if not self.ativo:
            return Leitura("c")
        id_ = (id_ or "").strip()
        q = quando_do_id(id_)
        if q is None or desde is None or q < desde:
            return Leitura("b")
        with self._trava:
            arv, _ = self._arvore()
            if arv is None:
                return Leitura("d")
            sha = dict(entradas(arv)).get(id_)
            if sha is None:
                return Leitura("b")
            info = self._blob(sha, _mono() + ORCAMENTO_S)
        if info is None:
            return Leitura("d")
        return Leitura("a", id_, q) if recado_de_retomada(*info) else Leitura("b")
