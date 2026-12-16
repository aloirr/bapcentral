"""Uma mensagem fixa, somente na operação de prova autorizada separadamente."""
import hashlib
import hmac
import http.client
import json
import os
import re
import stat
import sys
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path

CONF = Path("/etc/arturo-mail")
TITULAR = "8bb0ec05300cc4c52427ecae08053cb040610ef9b483721432d9623f58a504f0"


def exigir(condicao, etapa):
    if not condicao:
        raise SystemExit("Arturo Web: prova de envio indisponível.")


@contextmanager
def verificar_item(codigo):
    """O processo pai só recebe um código fixo. Nunca repasse a exceção do arquivo."""
    try:
        yield
    except (OSError, ValueError, SystemExit):
        raise SystemExit(codigo) from None


def privado(arquivo):
    meta = arquivo.lstat()
    exigir(stat.S_ISREG(meta.st_mode) and meta.st_uid == meta.st_gid == 0 and
           stat.S_IMODE(meta.st_mode) == 0o600 and meta.st_nlink == 1 and 0 < meta.st_size <= 257, "arquivo")
    return arquivo.read_bytes()


def credencial(nome, pasta=None):
    if pasta is None:
        bruto = privado(CONF / nome)
    else:
        # Credenciais efêmeras do systemd, já isoladas para esta unidade.
        bruto = (pasta / nome).read_bytes()
    valor = bruto.removesuffix(b"\n")
    exigir(re.fullmatch(rb"[\x21-\x7e]{1,256}", valor), "formato")
    return valor.decode("ascii")


def titular(pasta=None):
    if pasta is None:
        with verificar_item(20):
            meta = CONF.lstat()
            exigir(stat.S_ISDIR(meta.st_mode) and meta.st_uid == meta.st_gid == 0
                   and stat.S_IMODE(meta.st_mode) == 0o700, "diretório")
    with verificar_item(21):
        conta = credencial("recipient", pasta)
        exigir(hashlib.sha256(conta.encode()).hexdigest() == TITULAR, "destino")
    return conta


def credenciais(pasta=None):
    conta = titular(pasta)
    with verificar_item(22):
        remetente = credencial("sender", pasta)
        exigir(conta != remetente and len(remetente) <= 254 and re.fullmatch(
            r"[a-z0-9]+(?:[._+-][a-z0-9]+)*@(?:[a-z0-9](?:[a-z0-9-]*[a-z0-9])?\.)+[a-z]{2,63}",
            remetente), "remetente")
    with verificar_item(23):
        chave = credencial("resend", pasta)
        exigir(re.fullmatch(r"re_[A-Za-z0-9_-]{16,253}", chave), "envio")
    return conta, remetente, chave


def comprovante(configuracao, instante, mensagem):
    conta, remetente, chave = configuracao
    dados = f"arturo-0100\n{instante}\n{mensagem}\n{conta}\n{remetente}".encode()
    selo = hmac.digest(chave.encode(), dados, "sha256").hex()
    return f"arturo-0100 {instante} {mensagem} {selo}\n".encode()


def ler(bruto):
    formato = re.fullmatch(rb"arturo-0100 ([0-9]{10}) ([0-9a-f]{64}) [0-9a-f]{64}\n", bruto)
    exigir(formato, "recibo")
    return int(formato[1]), formato[2].decode("ascii")


def conferir(bruto, configuracao, agora):
    instante, mensagem = ler(bruto)
    exigir(0 <= agora - instante < 86400 and
           hmac.compare_digest(bruto, comprovante(configuracao, instante, mensagem)), "entrega")


def permitir_prova():
    # Um aceite repetido não renova o prazo. Mesmo após expirar, recusar a
    # reutilização do ID da mensagem anterior. Nunca registrar o ID em claro.
    config = credenciais()
    alvo = CONF / "prova-0100"
    if not alvo.exists() and not alvo.is_symlink():
        return None
    anterior = privado(alvo)
    instante, mensagem = ler(anterior)
    agora = int(time.time())
    exigir(agora >= instante, "relógio")
    exigir(agora - instante >= 86400 or not hmac.compare_digest(
        anterior, comprovante(config, instante, mensagem)), "prova vigente")
    return mensagem


def vigente():
    conferir(privado(CONF / "prova-0100"), credenciais(), int(time.time()))


def registrar(bruto):
    # Somente o recibo autenticado, nunca a resposta do provedor ou credenciais.
    alvo = CONF / "prova-0100"
    conferir(bruto, credenciais(), int(time.time()))
    exigir(ler(bruto)[1] != permitir_prova(), "prova repetida")
    with tempfile.NamedTemporaryFile(dir=CONF, delete=False) as tmp:
        caminho = Path(tmp.name)
        tmp.write(bruto)
        tmp.flush()
        os.fsync(tmp.fileno())
    try:
        os.replace(caminho, alvo)
    finally:
        caminho.unlink(missing_ok=True)
    vigente()


def emitir(configuracao):
    conta, remetente, chave = configuracao
    instante = int(time.time())
    mensagem = json.dumps({
        "from": f"Arturo <{remetente}>", "to": [conta],
        "subject": "Teste de entrega de e-mail do Arturo",
        "text": ("Este é um teste de envio do Arturo antes da atualização do painel.\n\n"
                 "Se você autorizou o teste, confirme o recebimento na conversa em que pediu a atualização. "
                 "Não compartilhe senhas nem códigos.\n\n"
                 "Se não reconhece o teste, ignore esta mensagem."),
    }).encode()
    # Sem redirecionamento ou repetição. Proteger também contra uma segunda
    # execução no mesmo dia com as mesmas credenciais.
    lote = f"prova-0100/{instante // 86400}/{remetente}/{conta}".encode()
    identificador = hmac.digest(chave.encode(), lote, "sha256").hex()
    cliente = http.client.HTTPSConnection("api.resend.com", timeout=7)
    try:
        cliente.request("POST", "/emails", mensagem, {
            "Authorization": "Bearer " + chave, "Content-Type": "application/json",
            "User-Agent": "Arturo/0.10.0", "Idempotency-Key": "arturo-0100-prova-" + identificador,
        })
        resposta = cliente.getresponse()
        exigir(resposta.status in (200, 201), "aceite")
        corpo = resposta.read(4097)
        exigir(len(corpo) <= 4096, "resposta")
        codigo = json.loads(corpo)["id"]
        exigir(re.fullmatch(r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}", codigo), "identificador")
    finally:
        cliente.close()
    return comprovante(configuracao, instante, hashlib.sha256(codigo.encode()).hexdigest())


def main():
    if sys.argv == ["-"] and os.geteuid() != 0:
        # Somente via stdin da unidade transitória. A saída vai ao tmpfs privado.
        pasta = Path(os.environ["CREDENTIALS_DIRECTORY"])
        exigir(pasta == Path("/run/credentials/arturo-mail-prova-0100.service"), "origem")
        sys.stdout.buffer.write(emitir(credenciais(pasta)))
        return
    exigir(os.geteuid() == 0, "operador")
    if sys.argv[1:] == ["permitir"]:
        permitir_prova()
    elif sys.argv[1:] == ["registrar"]:
        registrar(sys.stdin.buffer.read(258))
    elif sys.argv[1:] == ["conferir"]:
        vigente()
    else:
        raise SystemExit(2)


if __name__ == "__main__":
    try:
        main()
    except (OSError, TypeError, LookupError, ValueError, http.client.HTTPException):
        raise SystemExit("Arturo Web: prova de envio indisponível.") from None
