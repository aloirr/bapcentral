"""Sem VM ou provedor. O validador de distribuição aceita somente os bytes da issue 75."""
import contextlib
import hashlib
import json
import os
import runpy
import secrets
import shutil
import socket
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

base = Path(__file__).resolve().parent
entrega = runpy.run_path(str(base / "entrega.py"))
alvo = entrega["ATUALIZACAO"]
sonda = runpy.run_path(str(base / "sonda.py"))
sondar = sonda["sondar"]
envio = sonda["envio"]


class Publicacao(unittest.TestCase):
    def test_confianca_incompleta_impede_download_e_gravacao(self):
        preparar = entrega["preparar"]
        candidato = alvo._replace(origem="https://teste.invalid/", chave=b"teste", aprovacao="2026-01-01T00:00:00Z")
        baixar = Mock(side_effect=AssertionError("download indevido"))
        with tempfile.TemporaryDirectory() as tmp, contextlib.chdir(tmp), \
                patch.dict(preparar.__globals__, baixar=baixar):
            for campo, vazio in (("origem", ""), ("chave", b""), ("aprovacao", "")):
                with self.subTest(campo=campo), self.assertRaisesRegex(ValueError, "publicação pendente"):
                    preparar(candidato._replace(**{campo: vazio}))
                self.assertEqual(list(Path(tmp).iterdir()), [])
            baixar.assert_not_called()


@contextlib.contextmanager
def pasta_de_envio():
    """Simula o proprietário root apenas nos metadados dos arquivos de teste."""
    conferir = sonda["credenciais"]
    conta = "titular@example.invalid"
    original = Path.lstat

    def meta(caminho):
        dados = list(original(caminho))
        dados[4] = dados[5] = 0
        return os.stat_result(dados)

    with tempfile.TemporaryDirectory() as tmp:
        pasta = Path(tmp) / "isolada"
        with patch.object(Path, "lstat", meta), patch.dict(
                conferir.__globals__, CONF=pasta, TITULAR=hashlib.sha256(conta.encode()).hexdigest()):
            yield pasta, conta, conferir


class Sonda(unittest.TestCase):
    def ensaiar(self, modo, trocar=None):
        saude = sonda["acesso"]["SAUDE"].copy()
        if modo != "anterior":
            saude.update(sha=alvo.sha, versao="0.10.0", migracao_head="004-access.sql")
        passos = [
            ("/v1/saude", 200, saude),
            ("/", 200, '<html data-arturo="service" data-registration="closed">'),
            ("/v1/register", 403, {"message": "O cadastro pelo site está desativado."}),
            ("/v1/workspace", 401, {}),
        ]
        if modo == "candidato":
            passos.extend([("/v1/login", 202, {"firstAccess": True}), ("/v1/workspace", 401, {})])
        conta = "titular@example.invalid"

        def consultar(canal, caminho, codigo, dados):
            self.assertEqual(canal, "https" if modo == "anterior" else modo)
            rota, status, resposta = passos.pop(0)
            self.assertEqual((caminho, codigo), (rota, status))
            if rota == "/v1/login":
                self.assertEqual(dados, {"email": conta, "password": "x"})
            if trocar and trocar[0] == rota:
                return trocar[1:]
            return resposta, []

        with patch.dict(sondar.__globals__, consultar=consultar):
            sondar(modo, conta)
        self.assertFalse(passos)

    def test_canais_e_primeiro_acesso(self):
        for modo in ("anterior", "candidato", "local", "https"):
            self.ensaiar(modo)

    def test_aceite_estrito(self):
        for troca in [
            ("/v1/saude", sonda["acesso"]["SAUDE"], []),
            ("/", "<html>", []),
            ("/v1/register", {"message": "Origem inválida."}, []),
            ("/v1/login", {"firstAccess": False}, []),
            ("/v1/login", {"firstAccess": True}, ["sessao=indevida"]),
            ("/v1/workspace", {}, ["sessao=indevida"]),
        ]:
            with self.subTest(rota=troca[0]), self.assertRaises(SystemExit):
                self.ensaiar("candidato", troca)

    def test_pre_voo_informa_apenas_o_item_sem_contatar_o_provedor(self):
        with pasta_de_envio() as (pasta, conta, conferir), patch("http.client.HTTPSConnection") as cliente:
            def recusa(codigo):
                with self.assertRaises(SystemExit) as falha:
                    conferir()
                self.assertEqual(falha.exception.code, codigo)

            recusa(20)
            pasta.mkdir(mode=0o700)
            for codigo, nome, conteudo in (
                (21, "recipient", conta), (22, "sender", "envio@example.invalid"),
                (23, "resend", "re_" + secrets.token_hex(20)),
            ):
                with self.subTest(item=nome):
                    recusa(codigo)
                    item = pasta / nome
                    item.write_text("invalido")
                    item.chmod(0o600)
                    recusa(codigo)
                    item.write_text(conteudo)
                    item.chmod(0o640)
                    recusa(codigo)
                    item.chmod(0o600)
            conferir()
            pasta.chmod(0o750)
            recusa(20)
            cliente.assert_not_called()

    def test_credenciais_locais(self):
        with pasta_de_envio() as (pasta, conta, conferir):
            pasta.mkdir(mode=0o700)
            chave = "re_" + secrets.token_hex(15)
            for arquivo, valor in {"sender": "envio@example.invalid", "recipient": conta,
                                   "resend": chave}.items():
                (pasta / arquivo).write_text(valor + "\n")
            conferir()
            # O selo fica só no servidor e depende da mesma configuração.
            id_msg = hashlib.sha256(b"envio").hexdigest()
            registro = envio["comprovante"](conferir(), 1800000000, id_msg)
            with patch("time.time", return_value=1800000010):
                envio["registrar"](registro)
                envio["vigente"]()
                self.assertEqual((pasta / "prova-0100").read_bytes(), registro)
                with self.assertRaises(SystemExit):
                    envio["permitir_prova"]()
                (pasta / "resend").write_text("re_" + secrets.token_hex(15))
                with self.assertRaises(SystemExit):
                    envio["vigente"]()
                (pasta / "resend").write_text(chave)
            for nome, valor in (("recipient", "outro@example.invalid"), ("sender", conta),
                                ("sender", "x\noutro"), ("resend", "curta")):
                caminho = pasta / nome
                anterior = caminho.read_bytes()
                caminho.write_text(valor)
                with self.assertRaises(SystemExit):
                    conferir()
                caminho.write_bytes(anterior)
            arquivo = pasta / "resend"
            (pasta / "link").hardlink_to(arquivo)
            with self.assertRaises(SystemExit):
                conferir()
            arquivo.unlink()
            arquivo.symlink_to(pasta / "link")
            with self.assertRaises(SystemExit):
                conferir()


class ProvaEnvio(unittest.TestCase):
    def setUp(self):
        self.dados = ("titular@example.invalid", "envio@example.invalid", "re_" + secrets.token_hex(24))
        self.instante = 1800000000
        self.id = b"eb4dfc93-3f2d-459a-b14f-379ea244f85c"
        self.msg = hashlib.sha256(self.id).hexdigest()

    def test_comprovante(self):
        conferir = envio["conferir"]
        registro = envio["comprovante"](self.dados, self.instante, self.msg)
        for valor in self.dados:
            self.assertNotIn(valor.encode(), registro)
        conferir(registro, self.dados, self.instante + 86399)
        for agora in (self.instante - 1, self.instante + 86400):
            with self.assertRaises(SystemExit):
                conferir(registro, self.dados, agora)
        for i in range(3):
            dados = list(self.dados)
            dados[i] += "x"
            with self.assertRaises(SystemExit):
                conferir(registro, dados, self.instante)
        for invalido in (registro[:-1], registro + b"extra", registro.replace(b"1800", b"1801"),
                         registro.replace(b"arturo-0100", b"arturo-080")):
            with self.assertRaises(SystemExit):
                conferir(invalido, self.dados, self.instante)

    def enviar(self, status, corpo):
        cliente = Mock()
        cliente.getresponse.return_value.status = status
        cliente.getresponse.return_value.read.return_value = corpo
        with patch("http.client.HTTPSConnection", return_value=cliente) as https, \
                patch("time.time", return_value=self.instante):
            try:
                return envio["emitir"](self.dados)
            finally:
                https.assert_called_once_with("api.resend.com", timeout=7)
                cliente.close.assert_called_once()
                cliente.request.assert_called_once()
                metodo, rota, dados, headers = cliente.request.call_args.args
                self.assertEqual((metodo, rota), ("POST", "/emails"))
                mensagem = json.loads(dados)
                self.assertEqual(mensagem["to"], [self.dados[0]])
                self.assertEqual(mensagem["from"], f"Arturo <{self.dados[1]}>")
                self.assertNotIn(self.dados[2].encode(), dados)
                self.assertNotRegex(mensagem["text"], r"[0-9]{6}|https?://")
                self.assertEqual(headers["Authorization"], "Bearer " + self.dados[2])

    def test_mesmo_aceite_nao_renova_o_prazo(self):
        resposta = json.dumps({"id": self.id.decode()}).encode()
        inicio = self.instante
        with tempfile.TemporaryDirectory() as tmp:
            pasta = Path(tmp)
            api = envio["registrar"].__globals__
            with patch.dict(api, CONF=pasta, credenciais=lambda: self.dados, privado=Path.read_bytes):
                with patch("time.time", return_value=inicio):
                    primeiro = self.enviar(200, resposta)
                    envio["registrar"](primeiro)
                for atraso in (3600, 86400):
                    self.instante = inicio + atraso
                    with patch("time.time", return_value=self.instante):
                        with self.assertRaises(SystemExit):
                            envio["registrar"](self.enviar(200, resposta))
                        self.assertEqual((pasta / "prova-0100").read_bytes(), primeiro)
                with patch("time.time", return_value=inicio + 86400):
                    with self.assertRaises(SystemExit):
                        envio["vigente"]()
                    self.assertEqual(envio["permitir_prova"](), self.msg)
                    novo = resposta.replace(b"eb4d", b"eb4e")
                    envio["registrar"](self.enviar(200, novo))
                    envio["vigente"]()

    def test_aceite_simulado(self):
        valido = b'{"id":"eb4dfc93-3f2d-459a-b14f-379ea244f85c"}'
        self.assertEqual(self.enviar(200, valido), envio["comprovante"](self.dados, self.instante, self.msg))
        for status, corpo in ((302, valido), (401, valido), (500, valido), (200, b"{}"),
                              (200, b'{"id":"falso"}'), (200, 4097 * b"x")):
            with self.assertRaises((SystemExit, KeyError)):
                self.enviar(status, corpo)


@unittest.skipUnless(os.environ.get("ARTURO_ENTREGA_DESTINO"), "requer entrega publicada da issue 75")
class EntregaAtualizacao(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.raiz = Path(tmp.name)
        self.pasta = self.raiz / "entrega"
        origem = Path(os.environ["ARTURO_ENTREGA_DESTINO"]).resolve(strict=True)

        def local(pasta, pacote):
            self.assertEqual(pacote, alvo)
            for nome in pacote.limites:
                shutil.copyfile(origem / nome, pasta / nome)

        preparar = entrega["preparar"]
        with patch.dict(preparar.__globals__, baixar=local), contextlib.chdir(self.raiz), \
                patch.dict(os.environ, {}, clear=True):
            preparar(alvo)

    def test_serie_fechada(self):
        for p in self.pasta.iterdir():
            original = p.read_bytes()
            p.write_bytes(bytes([original[0] ^ 1]) + original[1:])
            with self.subTest(arquivo=p.name), self.assertRaises((ValueError, subprocess.CalledProcessError)):
                entrega["conferir"](self.pasta, alvo)
            p.write_bytes(original)
        with self.assertRaises(ValueError):
            entrega["conferir"](self.pasta)
        (self.pasta / "extra").touch()
        with self.assertRaises(ValueError):
            entrega["conferir"](self.pasta, alvo)

    def test_programa_de_envio_sem_rede(self):
        with contextlib.chdir(self.raiz):
            entrega["extrair"](alvo)
        programa = self.raiz / "validado/apps/api/src/mailer.mjs"
        # Mesmo par de descritores que o systemd entrega ao emissor. O conteúdo
        # é inválido e jamais pode entrar no caminho de envio.
        for nome in ("recipient", "sender", "resend"):
            (self.raiz / nome).write_text("invalido")
        a, b = socket.socketpair()
        with a, b:
            a.settimeout(8)
            a.sendall(b"verificar\n")
            a.shutdown(socket.SHUT_WR)
            p = subprocess.run(
                ["node", programa], timeout=8, check=True, stdin=b, stdout=b, stderr=subprocess.PIPE,
                env={"PATH": os.environ["PATH"], "CREDENTIALS_DIRECTORY": str(self.raiz)},
            )
            self.assertEqual(p.stderr, b"")
            b.close()
            self.assertEqual(a.recv(40), b"NO\n")
            self.assertEqual(a.recv(1), b"")


if __name__ == "__main__":
    os.umask(0o077)
    unittest.main()
