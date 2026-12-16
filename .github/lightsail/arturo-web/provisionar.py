"""Provisionamento inicial do emissor. A chave de abertura só existe na VM."""
import base64
import datetime as dt
import hashlib
import http.client
import json
import os
import re
import runpy
import stat
import subprocess
import sys
import tempfile
import time
from contextlib import closing
from pathlib import Path

envio = runpy.run_path(str(Path(__file__).with_name("envio.py")))
CONF = envio["CONF"]
PENDENTE = Path("/run/arturo-mail-inicial")
PRIVADA = PENDENTE / "receptor.pem"
REMETENTE = "778e7143ab15b7b1c7ede2300685b7d70fffe0d9bc1eb3e9abe6fa522f873006"
PRAZO = 86400
ROTULO = b"arturo-mail/v1/resend"


def exigir(condicao):
    if not condicao:
        raise ValueError


def openssl(*args, entrada=b""):
    return subprocess.run(["/usr/bin/openssl", *args], input=entrada, capture_output=True,
                          timeout=45, check=True).stdout


def publica(chave):
    # SubjectPublicKeyInfo DER para RSA-4096, expoente 65537. Nunca aceitar PEM privado.
    exigir(len(chave) == 550 and chave.startswith(bytes.fromhex(
        "30820222300d06092a864886f70d01010105000382020f003082020a0282020100"))
        and chave[33] >= 128 and chave.endswith(b"\x02\x03\x01\x00\x01"))
    openssl("pkey", "-pubin", "-inform", "DER", "-pubcheck", "-noout", entrada=chave)
    return chave


def conferir_pasta(pasta):
    m = pasta.lstat()
    exigir(stat.S_ISDIR(m.st_mode) and m.st_uid == m.st_gid == 0 and stat.S_IMODE(m.st_mode) == 0o700)


def vaga():
    if CONF.exists() or CONF.is_symlink():
        conferir_pasta(CONF)
        exigir(not any(CONF.iterdir()))


def idade():
    conferir_pasta(PENDENTE)
    exigir(list(PENDENTE.iterdir()) == [PRIVADA])
    m = PRIVADA.lstat()
    exigir(stat.S_ISREG(m.st_mode) and m.st_nlink == 1 and m.st_uid == m.st_gid == 0 and
           stat.S_IMODE(m.st_mode) == 0o600 and 0 < m.st_size < 8192)
    segundos = time.time() - m.st_mtime
    exigir(segundos >= 0)
    return segundos


def preparar():
    vaga()
    PENDENTE.mkdir(mode=0o700, exist_ok=True)
    conferir_pasta(PENDENTE)
    # Só reutilizar o receptor no começo da janela. Deixar tempo para instalar
    # uma remessa já emitida. Nunca substituir uma chave não expirada.
    if any(PENDENTE.iterdir()) and idade() >= PRAZO:
        PRIVADA.unlink()
    if not any(PENDENTE.iterdir()):
        with tempfile.NamedTemporaryFile(dir=PENDENTE) as tmp:
            openssl("genpkey", "-algorithm", "RSA", "-pkeyopt", "rsa_keygen_bits:4096", "-out", tmp.name)
            os.link(tmp.name, PRIVADA)
    exigir(idade() < 3600)
    return publica(openssl("pkey", "-in", str(PRIVADA), "-pubout", "-outform", "DER"))


def rsa(arquivo, mensagem, rotulo, cifrar=False):
    modo = ["-encrypt", "-pubin", "-keyform", "DER"] if cifrar else ["-decrypt"]
    return openssl("pkeyutl", *modo, "-inkey", str(arquivo),
                   "-pkeyopt", "rsa_padding_mode:oaep", "-pkeyopt", "rsa_oaep_md:sha256",
                   "-pkeyopt", "rsa_mgf1_md:sha256", "-pkeyopt", "rsa_oaep_label:" + rotulo.hex(),
                   entrada=mensagem)


def rotulo_contas(remessa):
    return b"arturo-mail/v1/contas/" + hashlib.sha256(remessa).digest()


def contas(dados):
    destino, remetente = dados.removesuffix(b"\n").split(b"\n")
    exigir(hashlib.sha256(destino).hexdigest() == envio["TITULAR"]
           and hashlib.sha256(remetente).hexdigest() == REMETENTE)
    return destino, remetente


def codificar(dados):
    exigir(len(dados) == 512)
    return base64.urlsafe_b64encode(dados).rstrip(b"=")


def decodificar(campo):
    exigir(re.fullmatch(rb"[A-Za-z0-9_-]{683}", campo))
    bruto = base64.urlsafe_b64decode(campo + b"=")
    exigir(codificar(bruto) == campo)
    return bruto


def montar(numero, receptor, retorno, dados):
    # No Bash do operador, apenas a pública do BAP, a remessa já cifrada e os
    # dois endereços privados por stdin. Nunca recebe uma credencial do provedor.
    publica(receptor.read_bytes())
    remessa = retorno.read_bytes()
    exigir(re.fullmatch(rb"[1-9][0-9]{8,15}", numero) and len(remessa) == 512)
    identidade = rsa(receptor, b"\n".join(contas(dados)), rotulo_contas(remessa), cifrar=True)
    return b".".join((b"AE1", numero, codificar(remessa), codificar(identidade)))


def separar(pacote):
    marca, numero, remessa, identidade = pacote.split(b".")
    exigir(marca == b"AE1" and re.fullmatch(rb"[1-9][0-9]{8,15}", numero))
    return numero.decode("ascii"), decodificar(remessa), decodificar(identidade)


def github(caminho):
    # Consultas públicas, sem token, URL de entrada, desvio ou download de código.
    with closing(http.client.HTTPSConnection("api.github.com", timeout=7)) as cliente:
        cliente.request("GET", "/repos/aloirr/macuxierp/actions/runs/" + caminho,
                        headers={"User-Agent": "Arturo-emissor/1", "Accept": "application/vnd.github+json"})
        r = cliente.getresponse()
        bruto = r.read(65537)
        exigir(r.status == 200 and len(bruto) <= 65536)
        return json.loads(bruto)


def confirmar(numero, objeto):
    exigir(re.fullmatch(r"[1-9][0-9]{8,15}", numero))
    run = github(numero)
    exigir(run["id"] == int(numero) and run["workflow_id"] == 451928487
           and run["path"] == ".github/workflows/capacidade-vm.yml"
           and run["repository"]["id"] == run["head_repository"]["id"] == 1466065813
           and run["actor"]["id"] == run["triggering_actor"]["id"] == 29822524
           and run["event"] == "workflow_dispatch" and run["head_branch"] == "main"
           and run["run_attempt"] == 1 and run["status"] == "completed" and run["conclusion"] == "success")
    instante = dt.datetime.strptime(run["created_at"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=dt.UTC)
    exigir(0 <= time.time() - instante.timestamp() < PRAZO)
    itens = github(numero + "/artifacts")
    exigir(itens["total_count"] == 1)
    [item] = itens["artifacts"]
    exigir(item["expired"] is False and item["name"] == "arturo-remessa-" + hashlib.sha256(objeto).hexdigest()
           and item["workflow_run"]["id"] == run["id"] and item["workflow_run"]["head_sha"] == run["head_sha"])


def instalar(pacote):
    vaga()
    exigir(idade() < PRAZO)
    _, remessa, identidade = separar(pacote)
    destino, remetente = contas(rsa(PRIVADA, identidade, rotulo_contas(remessa)))
    segredo = rsa(PRIVADA, remessa, ROTULO)
    exigir(re.fullmatch(rb"re_[A-Za-z0-9_-]{16,253}", segredo))
    # Nada parcial no diretório final. Uma única troca na mesma partição, sem
    # sobrepor uma configuração, um comprovante ou uma entrada de outro serviço.
    with tempfile.TemporaryDirectory(dir=CONF.parent, prefix=".arturo-mail-") as tmp:
        pasta = Path(tmp)
        for nome, valor in (("recipient", destino), ("sender", remetente), ("resend", segredo)):
            with (pasta / nome).open("xb") as arquivo:
                arquivo.write(valor + b"\n")
                arquivo.flush()
                os.fsync(arquivo.fileno())
            envio["privado"](pasta / nome)
        envio["credenciais"](pasta)
        vaga()
        pasta.rename(CONF)
    envio["credenciais"]()
    PRIVADA.unlink()
    PENDENTE.rmdir()


def main(args):
    os.umask(0o077)
    if len(args) == 4 and args[0] == "montar":
        sys.stdout.buffer.write(montar(args[1].encode(), Path(args[2]), Path(args[3]), sys.stdin.buffer.read(513)))
    elif args == ["origem"]:
        numero, remessa, _ = separar(sys.stdin.buffer.read(1500))
        confirmar(numero, remessa)
    elif args == ["publica"]:
        chave = publica(sys.stdin.buffer.read(551))
        print("receptor=arturo-receptor-" + hashlib.sha256(chave).hexdigest())
    elif args == ["preparar-envio"] and os.geteuid() == 0:
        sys.stdout.buffer.write(preparar())
    elif args == ["configurar-envio"] and os.geteuid() == 0:
        instalar(Path("envelope").read_bytes())
    else:
        raise ValueError


if __name__ == "__main__":
    try:
        main(sys.argv[1:])
    except (OSError, TypeError, LookupError, ValueError, SystemExit, subprocess.SubprocessError,
            http.client.HTTPException):
        raise SystemExit("Arturo: falha no provisionamento do emissor. Conferir a etapa e a origem.") from None
