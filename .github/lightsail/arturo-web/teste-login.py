"""Testes locais. Sem rede, banco ou credenciais reais."""
import io
import re
import runpy
import secrets
import unittest
from pathlib import Path
from unittest.mock import patch

api = runpy.run_path(str(Path(__file__).with_name("conferir-login.py")))
conferir = api["conferir"]
CHAVE = api["CHAVE"]
SENHA = (secrets.token_hex(16) + "a1!").encode()


class Login(unittest.TestCase):
    def test_credencial(self):
        for n in (24, 96):
            valor = b"a1!" + b"b" * (n - 3)
            self.assertEqual(api["ler_senha"](io.BytesIO(valor + b"\n")), valor)
        for invalida in (b"a1!" * 7, b"a1!" * 33, b"1!" * 12, b"a!" * 12, b"a1" * 12,
                         SENHA + b" ", SENHA + b"\n\n", SENHA + b"\x00"):
            with self.assertRaises(SystemExit):
                api["ler_senha"](io.BytesIO(invalida))
        sal, resumo = api["gerar"](SENHA)
        self.assertTrue(re.fullmatch("[0-9a-f]{32}", sal))
        self.assertTrue(re.fullmatch("[0-9a-f]{128}", resumo))

    def ensaiar(self, alterar=None, rejeitar=False):
        token = CHAVE + "=" + secrets.token_hex(32)
        self.cookie = token + "; Path=/; SameSite=Strict; HttpOnly; Secure; Max-Age=43200"
        conta = {"username": "aloirr"}
        passos = [
            ("/v1/saude", 200, api["SAUDE"], []),
            ("/", 200, '<html data-arturo="service" data-registration="closed">', []),
            ("/v1/register", 403, {"message": "O cadastro pelo site está desativado."}, []),
            ("/v1/workspace", 401, {}, []),
            ("/v1/login", 200, conta, [self.cookie]),
            ("/v1/workspace", 200, {**conta, "projects": ["Meu projeto"]}, []),
            ("/v1/logout", 200, {"ok": True}, []),
            ("/v1/workspace", 401, {}, []),
        ]
        if alterar:
            alterar(passos)
        rotas = []

        def responder(modo, caminho, esperado, dados=None, cookie=None):
            indice = len(rotas)
            rota, codigo, retorno, cookies = passos[indice]
            rotas.append(rota)
            self.assertEqual((modo, caminho), ("https", rota))
            self.assertEqual(cookie, token if indice >= 5 else None)
            if rota == "/v1/login":
                self.assertEqual(dados, {**conta, "password": SENHA.decode()})
            api["exigir"](codigo == esperado, caminho)
            return retorno, cookies

        with patch.dict(conferir.__globals__, consultar=responder):
            if rejeitar:
                with self.assertRaises(SystemExit) as erro:
                    conferir("https", SENHA)
                self.assertNotIn(SENHA.decode(), str(erro.exception))
                self.assertNotIn(token, str(erro.exception))
            else:
                conferir("https", SENHA)
                self.assertEqual(len(rotas), 8)
        return rotas

    def test_login_e_revogacao(self):
        self.ensaiar()

    def test_falha_fechada(self):
        for i, erro in (
            (0, (200, {**api["SAUDE"], "sha": "0" * 64}, [])),
            (1, (200, '<html data-arturo="service" data-registration="open">', [])),
            (2, (403, {"message": "Proxy bloqueado"}, [])),
            (3, (200, {}, [])),
            (4, (302, {}, [])),
            (5, (200, {"username": "outra"}, [])),
            (6, (200, {"ok": False}, [])),
            (7, (200, {}, [])),
        ):
            with self.subTest(passo=i):
                def mudar(passos, i=i, erro=erro):
                    passos[i] = (passos[i][0], *erro)
                rotas = self.ensaiar(mudar, True)
                if i == 5:
                    self.assertIn("/v1/logout", rotas)

    def test_recusar_cookie_inseguro(self):
        for atributo in ("Secure", "HttpOnly", "SameSite=Strict", "Path=/", "Max-Age=43200"):
            with self.subTest(atributo=atributo):
                def mudar(passos, atributo=atributo):
                    passos[4][3][0] = self.cookie.replace("; " + atributo, "")
                    del passos[5]  # A sessão inválida exige logout imediato.
                self.ensaiar(mudar, True)


if __name__ == "__main__":
    unittest.main()
