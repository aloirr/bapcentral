"""Sondas fixas. Nenhuma solicita código, define senha ou imprime dados privados."""

import os
import re
import runpy
import socket
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent
acesso = runpy.run_path(str(BASE / "conferir-login.py"))
consultar = acesso["consultar"]
exigir = acesso["exigir"]
alvo = runpy.run_path(str(BASE / "entrega.py"))["ATUALIZACAO"]
envio = runpy.run_path(str(BASE / "envio-080.py"))
titular = envio["titular"]
credenciais = envio["credenciais"]


def transporte():
    # Uma requisição deliberadamente inválida exercita o socket, a unidade e a
    # recusa do protocolo. Sem hash nem código o mailer nunca chama o provedor.
    with socket.socket(socket.AF_UNIX) as cliente:
        cliente.settimeout(8)
        cliente.connect("/run/arturo-mail/confirm.sock")
        cliente.sendall(b"verificar\n")
        cliente.shutdown(socket.SHUT_WR)
        with cliente.makefile("rb") as resposta:
            exigir(resposta.read(4) == b"NO\n", "transporte")


def sondar(modo, conta=None):
    anterior = modo == "anterior"
    if anterior:
        modo = "https"

    def pedir(caminho, codigo, dados=None):
        resposta, cookies = consultar(modo, caminho, codigo, dados)
        exigir(not cookies, "sessão indevida")
        return resposta

    esperado = acesso["SAUDE"].copy()
    if not anterior:
        esperado.update(versao=alvo.versao, sha=alvo.sha, migracao_head=alvo.migracao)
    exigir(pedir("/v1/saude", 200) == esperado, "saúde")
    raiz = re.search(r"<html\b[^>]*>", pedir("/", 200), re.IGNORECASE)
    exigir(raiz and 'data-arturo="service"' in raiz[0]
           and 'data-registration="closed"' in raiz[0], "painel")
    exigir(pedir("/v1/register", 403, {}) == {"message": "O cadastro pelo site está desativado."},
           "cadastro")
    pedir("/v1/workspace", 401)
    if modo == "candidato":
        # Só em porta isolada. Após reabrir, o titular já pode ter confirmado.
        exigir(conta and pedir("/v1/login", 202, {"email": conta, "password": "x"}) == {"firstAccess": True},
               "primeiro acesso")
        pedir("/v1/workspace", 401)


def main():
    exigir(len(sys.argv) == 2 and os.geteuid() == 0, "operação")
    modo = sys.argv[1]
    if modo == "credenciais":
        credenciais()
    elif modo == "transporte":
        transporte()
    else:
        exigir(modo in ("anterior", "candidato", "local", "https"), "modo")
        sondar(modo, titular() if modo == "candidato" else None)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, LookupError, TypeError):
        raise SystemExit("Arturo Web: sonda indisponível.") from None
