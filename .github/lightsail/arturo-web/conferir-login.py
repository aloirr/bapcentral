"""Primeira conta e aceite do Arturo. Nunca imprimir senha, cookie ou respostas."""

import hashlib
import http.client
import json
import os
import re
import secrets
import ssl
import stat
import sys
from http.cookies import CookieError, SimpleCookie

HOST = "arturo.macuxifdv.com.br"
USUARIO = "aloirr"
CHAVE = "__Host-arturo_session"
SAUDE = {
    "status": "ok", "modo": "operacao", "banco": "ok", "produto": "arturo",
    "versao": "0.7.0", "migracao_head": "003-studio.sql",
    "sha": "d3f26c9ac1631053ee651ff6e5155dbbc6650c3b842ba2690732e2e7056fd860",
}


def exigir(condicao, etapa):
    if not condicao:
        raise SystemExit("Arturo Web: falha em " + etapa + ".")


def ler_senha(entrada):
    senha = entrada.read(98).removesuffix(b"\n")
    exigir(re.fullmatch(rb"[!-~]{24,96}", senha) and re.search(rb"[A-Za-z]", senha)
           and re.search(rb"[0-9]", senha) and re.search(rb"[^A-Za-z0-9]", senha),
           "credencial inicial")
    return senha


def gerar(senha):
    # Contrato de apps/api/src/auth.ts. O sal é texto hexadecimal no scrypt do Node.
    sal = secrets.token_hex(16)
    resumo = hashlib.scrypt(senha, salt=sal.encode("ascii"), n=32768, r=8, p=3,
                            dklen=64, maxmem=64 * 1024 * 1024)
    return sal, resumo.hex()


class Origem(http.client.HTTPConnection):
    """TLS para o nome público diretamente no Caddy desta VM, sem DNS ou proxy."""

    def connect(self):
        super().connect()
        self.sock = ssl.create_default_context().wrap_socket(self.sock, server_hostname=HOST)


def consultar(modo, caminho, esperado, dados=None, cookie=None):
    cabecalhos = {"Host": HOST, "Connection": "close", "Cache-Control": "no-store"}
    if modo in ("local", "candidato"):
        porta = 3412 if modo == "candidato" else 3411
        conexao = http.client.HTTPConnection("127.0.0.1", porta, timeout=5)
        cabecalhos["X-Forwarded-Host"] = HOST
        cabecalhos["X-Forwarded-Proto"] = "https"
    else:
        exigir(modo == "https", "modo")
        conexao = Origem("127.0.0.1", 443, timeout=5)
    if cookie:
        cabecalhos["Cookie"] = cookie
    corpo = None
    if dados is not None:
        cabecalhos.update({"Origin": "https://" + HOST, "X-Arturo": "local",
                           "Content-Type": "application/json"})
        corpo = json.dumps(dados).encode()
    try:
        conexao.request("POST" if corpo else "GET", caminho, corpo, cabecalhos)
        resposta = conexao.getresponse()
        exigir(resposta.status == esperado, caminho)
        tipo = "text/html" if caminho == "/" else "application/json"
        exigir(resposta.headers.get_content_type() == tipo, caminho)
        exigir("no-store" in resposta.getheader("Cache-Control", "").lower(), caminho)
        limite = 4 * 1024 * 1024
        bruto = resposta.read(limite + 1)
        exigir(len(bruto) <= limite, caminho)
        conteudo = bruto.decode() if caminho == "/" else json.loads(bruto)
        return conteudo, resposta.headers.get_all("Set-Cookie", [])
    except (OSError, ValueError, http.client.HTTPException):
        raise SystemExit("Arturo Web: falha de comunicação ou resposta em " + caminho + ".") from None
    finally:
        conexao.close()


def conferir(modo, senha):
    def pedir(*args, **kwargs):
        return consultar(modo, *args, **kwargs)

    saude, _ = pedir("/v1/saude", 200)
    exigir(saude == SAUDE, "versão ou banco")
    html, _ = pedir("/", 200)
    raiz = re.search(r"<html\b[^>]*>", html, re.IGNORECASE)
    exigir(raiz and 'data-arturo="service"' in raiz[0]
           and 'data-registration="closed"' in raiz[0], "painel")
    cadastro, _ = pedir("/v1/register", 403, {})
    exigir(cadastro == {"message": "O cadastro pelo site está desativado."}, "cadastro fechado")
    pedir("/v1/workspace", 401)
    conta, cookies = pedir("/v1/login", 200, {"username": USUARIO, "password": senha.decode("ascii")})
    exigir(len(cookies) == 1, "cookie único")
    sessao = SimpleCookie(cookies[0])
    exigir(list(sessao) == [CHAVE] and re.fullmatch("[a-f0-9]{64}", sessao[CHAVE].value), "sessão")
    dados = sessao[CHAVE]
    cookie = CHAVE + "=" + dados.value
    try:
        exigir(conta == {"username": USUARIO}, "identidade")
        exigir(dados["secure"] is True and dados["httponly"] is True
               and dados["samesite"].lower() == "strict" and dados["path"] == "/"
               and dados["max-age"] == "43200" and not dados["domain"], "proteção da sessão")
        painel, _ = pedir("/v1/workspace", 200, cookie=cookie)
        exigir(painel.get("username") == USUARIO and "Meu projeto" in painel.get("projects", []),
               "projeto da conta")
    finally:
        saida, _ = pedir("/v1/logout", 200, {}, cookie)
        exigir(saida == {"ok": True}, "encerramento da sessão")
        pedir("/v1/workspace", 401, cookie=cookie)


def main():
    exigir(len(sys.argv) == 2 and sys.argv[1] in ("validar", "criar", "local", "https"), "modo")
    modo = sys.argv[1]
    senha = ler_senha(sys.stdin.buffer)
    if modo == "criar":
        # Exclusivamente pelo pipe privado para banco_cadastrar, nunca no terminal.
        exigir(stat.S_ISFIFO(os.fstat(1).st_mode), "canal de entrega")
        print(*gerar(senha), sep="\n")
    elif modo != "validar":
        conferir(modo, senha)
        print(f"Arturo Web ({modo}): versão, banco, cadastro fechado, login e saída conferidos.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, TypeError, LookupError, AttributeError, CookieError):
        raise SystemExit("Arturo Web: falha na validação da conta ou do painel.") from None
