"""Entrega fixa do Arturo Web. Só a etapa no executor tem acesso à rede."""

import base64
import datetime as dt
import hashlib
import io
import json
import os
import subprocess
import sys
import tarfile
import tempfile
import urllib.request
from pathlib import Path
from typing import NamedTuple

SHA = "d3f26c9ac1631053ee651ff6e5155dbbc6650c3b842ba2690732e2e7056fd860"
ARQUIVO = f"arturo-v0.7.0-{SHA}.tar.zst"
PACOTE = "6413fd474159e2f162f02abda3c2a30550bde016df99c7d0bae4450efe9c6afc"
SOMAS = "4e95ec6e9cf02cbdb8dc8a333ad3283747934073cc46bf1b1980ebcd9ca5ca32"
# O commit que distribui os quatro arquivos é distinto da revisão do produto.
DISTRIBUICAO = "36c63ad9a5d951591b0446bc054096dacc653a918005e9f1b59826eacc2d67a1"
ORIGEM = f"https://raw.githubusercontent.com/aloirr/Arturo/{DISTRIBUICAO}/docs/servidor/v0.7.0/"
# Âncora pública da aprovação #57, fora da entrega e sujeita à revisão do BAP.
CHAVE = b"lozXNA5BAWbtIAOpVuGl8hDkmCfMf3VPTi6oHaun5S8="
ISSUE = b"57"
APROVACAO = "2026-12-15T15:58:45Z"
LIMITE = {ARQUIVO: 677651, "SHA256SUMS": 256, "manifesto.json": 2048, "manifesto.json.sig": 90}
CONTEUDO = (
    "AVISOS.txt", "apps/api/src/001-personal.sql", "apps/api/src/002-maestro.sql",
    "apps/api/src/003-studio.sql", "apps/api/src/migrate.mjs", "apps/api/src/service.mjs",
    "apps/web/dist/index.html", "versao.json",
)


class Pacote(NamedTuple):
    versao: str
    sha: str
    arquivo: str
    hash: str
    somas: str
    origem: str
    limites: dict
    conteudo: tuple
    chave: bytes
    issue: bytes
    aprovacao: str
    migracao: str
    email: bool


def original():
    return Pacote("0.7.0", SHA, ARQUIVO, PACOTE, SOMAS, ORIGEM, LIMITE, CONTEUDO,
                  CHAVE, ISSUE, APROVACAO, "003-studio.sql", False)


# Só o código do BAP escolhe a entrega. Os quatro arquivos vêm da revisão
# de distribuição. A tag do produto, a aprovação e a chave têm origens distintas.
REVISAO_DESTINO = "688f896d2e83382adcd574a3e5ac164904e784b012a46e270a4c8c8c3544f675"
ARQUIVO_DESTINO = f"arturo-v0.10.0-{REVISAO_DESTINO}.tar.zst"
ATUALIZACAO = Pacote(
    "0.10.0", REVISAO_DESTINO, ARQUIVO_DESTINO,
    "7399f84ae87f238d70f24bcd3c9cf7c35329321189ac21f15cf9e37af6465fcc",
    "6985ced8cd95ec6934e68e87c666cb8e347cc138c5578c0acba8614d77a7737d",
    "https://raw.githubusercontent.com/aloirr/Arturo/"
    "cd788f541c4295d8be8716f5ccb80fbdcb18d40f1665bbd8fb2d9a73d94e6143/docs/servidor/v0.10.0/",
    {ARQUIVO_DESTINO: 858148, "SHA256SUMS": 154, "manifesto.json": 604, "manifesto.json.sig": 89},
    tuple(sorted((*CONTEUDO, "apps/api/src/004-access.sql", "apps/api/src/mailer.mjs"))),
    b"YCAf8IfuQzn9Ek5J9r049cBwV1+KE68c1+93fS+HGTc=", b"75", "2026-12-16T13:22:00Z",
    "004-access.sql", True,
)


def exigir(ok, motivo):
    if not ok:
        raise ValueError(motivo)


def resumo(dados):
    return hashlib.sha256(dados).hexdigest()


def canonico(objeto):
    return (json.dumps(objeto, indent=2) + "\n").encode("ascii")


def decodificar(valor, tamanho):
    dados = base64.b64decode(valor, validate=True)
    exigir(len(dados) == tamanho and base64.b64encode(dados) == valor, "base64")
    return dados


class Redirecionamento(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise ValueError("destino")


def baixar(pasta, alvo=None):
    alvo = alvo or original()
    # A rede segue o ambiente do executor. URL fixa, TLS e nenhum token do GitHub.
    cliente = urllib.request.build_opener(Redirecionamento())
    for nome, limite in alvo.limites.items():
        with cliente.open(alvo.origem + nome, timeout=20) as resposta:
            dados = resposta.read(limite + 1)
            exigir(resposta.status == 200 and 0 < len(dados) <= limite, "download")
        (pasta / nome).write_bytes(dados)


def assinatura(manifesto, chave, assinatura):
    # SPKI da chave Ed25519 pública conferida pelo BAP.
    with tempfile.TemporaryDirectory() as tmp:
        raiz = Path(tmp)
        (raiz / "ed25519.der").write_bytes(bytes.fromhex("302a300506032b6570032100")
                                           + decodificar(chave, 32))
        (raiz / "assinatura").write_bytes(decodificar(assinatura.removesuffix(b"\n"), 64))
        (raiz / "manifesto").write_bytes(manifesto)
        subprocess.run(["openssl", "pkeyutl", "-verify", "-pubin", "-keyform", "DER", "-inkey",
                        "ed25519.der", "-rawin", "-in", "manifesto", "-sigfile", "assinatura"],
                       cwd=raiz, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                       stderr=subprocess.DEVNULL, check=True, timeout=8)


def validar_recibo(arquivos, alvo):
    exigir(arquivos["chave"] == alvo.chave and arquivos["issue"] == alvo.issue, "confiança")
    manifesto = arquivos["manifesto.json"]
    assinatura(manifesto, alvo.chave, arquivos["manifesto.json.sig"])
    exigir(dt.datetime.fromisoformat(alvo.aprovacao) <= dt.datetime.now(dt.UTC),
           "aprovação futura")
    versao = {"produto": "arturo", "versao": alvo.versao, "sha": alvo.sha}
    esperado = {
        **versao, "pacote_arquivo": alvo.arquivo, "pacote_sha256": alvo.hash,
        "sha256sums_interno_sha256": alvo.somas, "imagens_digests": {}, "mail_incluido": alvo.email,
        "migracao_head": alvo.migracao, "issue_numero": int(alvo.issue),
        "aprovado_por": "aloirr", "aprovado_em_utc": alvo.aprovacao,
    }
    exigir(manifesto == canonico(esperado), "manifesto")


def conferir_070(versao, recibo):
    alvo = original()
    validar_recibo({n: (recibo / n).read_bytes() for n in
                    ("manifesto.json", "manifesto.json.sig", "chave", "issue")}, alvo)
    somas = (versao / "SHA256SUMS").read_bytes()
    exigir(resumo(somas) == alvo.somas, "inventário anterior")
    caminhos = {str(p.relative_to(versao)) for p in versao.rglob("*") if not p.is_dir()}
    exigir(caminhos == {"SHA256SUMS", *alvo.conteudo}, "conteúdo anterior")
    exigir(all(not p.is_symlink() for p in versao.rglob("*")), "link na versão anterior")
    exigir(somas == b"".join(f"{resumo((versao / n).read_bytes())}  {n}\n".encode()
                              for n in alvo.conteudo), "integridade anterior")


def conferir(pasta, alvo=None):
    alvo = alvo or original()
    exigir(pasta.is_dir() and not pasta.is_symlink(), "diretório")
    if alvo == ATUALIZACAO:
        exigir({p.name for p in pasta.iterdir()} == {*alvo.limites, "issue", "chave"}, "arquivos extras")
    arquivos = {}
    for nome, limite in {**alvo.limites, "chave": 44, "issue": 10}.items():
        p = pasta / nome
        exigir(not p.is_symlink() and p.is_file() and 0 < p.stat().st_size <= limite, "arquivo")
        if alvo == ATUALIZACAO and nome in alvo.limites:
            exigir(p.stat().st_size == limite and p.stat().st_nlink == 1, "arquivo divergente")
        arquivos[nome] = p.read_bytes()
    validar_recibo(arquivos, alvo)
    exigir(arquivos["SHA256SUMS"] == f"{alvo.hash}  {alvo.arquivo}\n".encode(), "soma externa")
    exigir(resumo(arquivos[alvo.arquivo]) == alvo.hash, "pacote")

    # Só descomprima depois da assinatura e do hash fixado na revisão aprovada.
    conteudo = subprocess.run(["zstd", "-qdc"], input=arquivos[alvo.arquivo], capture_output=True,
                              timeout=12, check=True).stdout
    with tarfile.open(fileobj=io.BytesIO(conteudo), mode="r:") as tar:
        exigir(tar.getnames() == ["SHA256SUMS", *alvo.conteudo], "inventário")
        exigir(all(x.isreg() and 0 < x.size < 4_194_304 for x in tar), "tipo ou tamanho")
        saida = {n: tar.extractfile(n).read() for n in tar.getnames()}
    somas = b"".join(f"{resumo(saida[n])}  {n}\n".encode() for n in alvo.conteudo)
    exigir(saida["SHA256SUMS"] == somas and resumo(somas) == alvo.somas, "integridade interna")
    exigir(saida["versao.json"] == canonico({"produto": "arturo", "versao": alvo.versao,
                                            "sha": alvo.sha, "migracao_head": alvo.migracao}), "versão")
    return saida


def preparar(alvo=None):
    alvo = alvo or original()
    exigir(alvo.chave and alvo.origem and alvo.aprovacao, "publicação pendente")
    pasta = Path("entrega")
    pasta.mkdir(mode=0o700)
    # Se o ambiente local informar valores opcionais, exigir coincidência com os valores fixos.
    for nome, esperado in (("ARTURO_WEB_CHAVE", alvo.chave), ("ARTURO_WEB_ISSUE", alvo.issue)):
        valor = os.environ.get(nome, "")
        exigir(not valor or valor.encode("ascii") == esperado, "configuração divergente")
    (pasta / "chave").write_bytes(alvo.chave)
    (pasta / "issue").write_bytes(alvo.issue)
    baixar(pasta, alvo)
    conferir(pasta, alvo)


def extrair(alvo=None):
    arquivos = conferir(Path("entrega"), alvo)
    destino = Path("validado")
    destino.mkdir(mode=0o700)
    # Sem extractall, scripts de instalação, links ou nomes definidos pelo pacote.
    for nome, dados in arquivos.items():
        p = destino / nome
        p.parent.mkdir(parents=True, exist_ok=True)
        with p.open("xb") as f:
            f.write(dados)


if __name__ == "__main__":
    os.umask(0o077)
    operacoes = {
        "preparar": preparar, "extrair": extrair,
        "preparar-atualizacao": lambda: preparar(ATUALIZACAO),
        "extrair-atualizacao": lambda: extrair(ATUALIZACAO),
        "conferir-070": lambda: conferir_070(Path("/opt/arturo-web/versao"), Path("/etc/arturo-web")),
    }
    if len(sys.argv) != 2 or sys.argv[1] not in operacoes:
        raise SystemExit(2)
    try:
        operacoes[sys.argv[1]]()
    except (OSError, ValueError, TypeError, KeyError, subprocess.SubprocessError, tarfile.TarError,
            RecursionError):
        raise SystemExit("Arturo Web: entrega, aprovação ou assinatura Ed25519 inválida ou ausente.") from None
    if sys.argv[1] in ("preparar", "extrair"):
        print("Arturo Web: manifesto Ed25519, revisão e inventário validados.")
