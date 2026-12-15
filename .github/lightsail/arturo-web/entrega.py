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


def baixar(pasta):
    # A rede segue o ambiente do executor. URL fixa, TLS e nenhum token do GitHub.
    cliente = urllib.request.build_opener(Redirecionamento())
    for nome, limite in LIMITE.items():
        with cliente.open(ORIGEM + nome, timeout=20) as resposta:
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


def conferir(pasta):
    arquivos = {}
    for nome, limite in {**LIMITE, "chave": 44, "issue": 10}.items():
        p = pasta / nome
        exigir(not p.is_symlink() and p.is_file() and 0 < p.stat().st_size <= limite, "arquivo")
        arquivos[nome] = p.read_bytes()
    exigir(arquivos["chave"] == CHAVE and arquivos["issue"] == ISSUE, "confiança")
    manifesto = arquivos["manifesto.json"]
    assinatura(manifesto, arquivos["chave"], arquivos["manifesto.json.sig"])
    exigir(dt.datetime.fromisoformat(APROVACAO) <= dt.datetime.now(dt.UTC),
           "aprovação futura")
    versao = {"produto": "arturo", "versao": "0.7.0", "sha": SHA}
    esperado = {
        **versao, "pacote_arquivo": ARQUIVO, "pacote_sha256": PACOTE,
        "sha256sums_interno_sha256": SOMAS, "imagens_digests": {}, "mail_incluido": False,
        "migracao_head": "003-studio.sql", "issue_numero": int(ISSUE),
        "aprovado_por": "aloirr", "aprovado_em_utc": APROVACAO,
    }
    exigir(manifesto == canonico(esperado), "manifesto")
    exigir(arquivos["SHA256SUMS"] == f"{PACOTE}  {ARQUIVO}\n".encode(), "soma externa")
    exigir(resumo(arquivos[ARQUIVO]) == PACOTE, "pacote")

    # Só descomprima depois da assinatura e do hash fixado na revisão aprovada.
    conteudo = subprocess.run(["zstd", "-qdc"], input=arquivos[ARQUIVO], capture_output=True,
                              timeout=12, check=True).stdout
    with tarfile.open(fileobj=io.BytesIO(conteudo), mode="r:") as tar:
        exigir(tar.getnames() == ["SHA256SUMS", *CONTEUDO], "inventário")
        exigir(all(x.isreg() and 0 < x.size < 4_194_304 for x in tar), "tipo ou tamanho")
        saida = {n: tar.extractfile(n).read() for n in tar.getnames()}
    somas = b"".join(f"{resumo(saida[n])}  {n}\n".encode() for n in CONTEUDO)
    exigir(saida["SHA256SUMS"] == somas and resumo(somas) == SOMAS, "integridade interna")
    exigir(saida["versao.json"] == canonico({**versao, "migracao_head": "003-studio.sql"}), "versão")
    return saida


def preparar():
    pasta = Path("entrega")
    pasta.mkdir(mode=0o700)
    # Se o ambiente local informar valores opcionais, exigir coincidência com os valores fixos.
    for nome, esperado in (("ARTURO_WEB_CHAVE", CHAVE), ("ARTURO_WEB_ISSUE", ISSUE)):
        valor = os.environ.get(nome, "")
        exigir(not valor or valor.encode("ascii") == esperado, "configuração divergente")
    (pasta / "chave").write_bytes(CHAVE)
    (pasta / "issue").write_bytes(ISSUE)
    baixar(pasta)
    conferir(pasta)


def extrair():
    arquivos = conferir(Path("entrega"))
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
    if sys.argv[1:] not in (["preparar"], ["extrair"]):
        raise SystemExit(2)
    try:
        (preparar if sys.argv[1] == "preparar" else extrair)()
    except (OSError, ValueError, TypeError, KeyError, subprocess.SubprocessError, tarfile.TarError,
            RecursionError):
        raise SystemExit("Arturo Web: entrega, aprovação ou assinatura Ed25519 inválida ou ausente.") from None
    print("Arturo Web: manifesto Ed25519, revisão e inventário validados.")
