"""Assinatura efêmera de TESTE, nunca instalada ou gravada fora do temporário."""
import base64
import os
import runpy
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

api = runpy.run_path(str(Path(__file__).with_name("entrega.py")))
conferir = api["conferir"]


class Entrega(unittest.TestCase):
    def setUp(self):
        temporario = tempfile.TemporaryDirectory()
        self.addCleanup(temporario.cleanup)
        self.raiz = Path(temporario.name)
        self.pasta = self.raiz / "entrega"
        self.pasta.mkdir()
        self.pacote = self.pasta / api["ARQUIVO"]
        self.manifesto = self.pasta / "manifesto.json"
        self.chave = self.pasta / "chave"
        self.issue = self.pasta / "issue"
        self.issue.write_bytes(b"2147483647")
        self.openssl("genpkey", "-algorithm", "ED25519", "-out", "efemera")
        spki = self.openssl("pkey", "-in", "efemera", "-pubout", "-outform", "DER")
        self.chave.write_bytes(base64.b64encode(spki[-32:]))
        self.dados = {
            "produto": "arturo", "versao": "0.7.0", "sha": api["SHA"],
            "pacote_arquivo": api["ARQUIVO"], "pacote_sha256": api["PACOTE"],
            "sha256sums_interno_sha256": api["SOMAS"], "imagens_digests": {}, "mail_incluido": False,
            "migracao_head": "003-studio.sql", "issue_numero": 2147483647,
            "aprovado_por": "aloirr", "aprovado_em_utc": "2000-01-01T00:00:00Z",
        }
        self.assinar()
        self.pacote.write_bytes(b"arquivo invalido")
        (self.pasta / "SHA256SUMS").write_text(f"{api['PACOTE']}  {api['ARQUIVO']}\n")

    def openssl(self, *args):
        return subprocess.check_output(["openssl", *args], cwd=self.raiz, stderr=subprocess.DEVNULL)

    def assinar(self):
        self.manifesto.write_bytes(api["canonico"](self.dados))
        assinatura = self.openssl("pkeyutl", "-sign", "-inkey", "efemera", "-rawin",
                                  "-in", str(self.manifesto))
        (self.pasta / "manifesto.json.sig").write_bytes(base64.b64encode(assinatura) + b"\n")

    def test_troca_de_chave_ou_de_bytes(self):
        original = self.manifesto.read_bytes()
        self.manifesto.write_bytes(original + b" ")
        with self.assertRaises(subprocess.CalledProcessError):
            conferir(self.pasta)
        self.manifesto.write_bytes(original)
        self.chave.write_bytes(base64.b64encode(os.urandom(32)))
        with self.assertRaises(subprocess.CalledProcessError):
            conferir(self.pasta)

    def test_nem_assinante_pode_trocar_alvo(self):
        for campo, valor in (("sha", "a" * 64), ("aprovado_por", "outra"), ("issue_numero", 1),
                             ("aprovado_em_utc", "2999-01-01T00:00:00Z"), ("versao", "0.6.0"),
                             ("pacote_sha256", "e" * 64), ("comando", "invalido")):
            with self.subTest(campo=campo), patch.dict(self.dados, {campo: valor}):
                self.assinar()
                with self.assertRaisesRegex(ValueError, "manifesto|futura"):
                    conferir(self.pasta)

    def test_arquivo_invalido_e_link(self):
        with self.assertRaisesRegex(ValueError, "pacote"):
            conferir(self.pasta)
        self.pacote.unlink()
        self.pacote.symlink_to(self.manifesto)
        with self.assertRaisesRegex(ValueError, "arquivo"):
            conferir(self.pasta)

    def test_redirecionamentos(self):
        for url in ("http://github.com/a", "https://github.com.outro.test/a",
                    "https://github.com@outro.test/a", "https://127.0.0.1/a", "file:///tmp/x"):
            with self.assertRaisesRegex(ValueError, "destino"):
                api["Redirecionamento"]().redirect_request(None, None, 302, "", None, url)

    @unittest.skipUnless(os.environ.get("ARTURO_CANDIDATO"), "requer tar.zst local do servidor")
    def test_pacote_original(self):
        self.pacote.write_bytes(Path(os.environ["ARTURO_CANDIDATO"]).read_bytes())
        arquivos = conferir(self.pasta)
        self.assertEqual(list(arquivos), ["SHA256SUMS", *api["CONTEUDO"]])
        anterior = Path.cwd()
        try:
            os.chdir(self.raiz)
            api["extrair"]()
            self.assertEqual(Path("validado/versao.json").read_bytes(), arquivos["versao.json"])
            with self.assertRaises(FileExistsError):
                api["extrair"]()
        finally:
            os.chdir(anterior)


if __name__ == "__main__":
    os.umask(0o077)
    unittest.main()
