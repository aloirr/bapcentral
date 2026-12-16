"""Assinatura efêmera de TESTE, nunca instalada ou gravada fora do temporário."""
import base64
import contextlib
import io
import os
import runpy
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, call, patch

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
        # Esta classe usa exclusivamente a aprovação e a chave fictícias.
        self.enterContext(patch.dict(conferir.__globals__, {
            "CHAVE": self.chave.read_bytes(), "ISSUE": self.issue.read_bytes(),
            "APROVACAO": self.dados["aprovado_em_utc"],
        }))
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
        original_chave = self.chave.read_bytes()
        self.chave.write_bytes(base64.b64encode(os.urandom(32)))
        with self.assertRaisesRegex(ValueError, "confiança"):
            conferir(self.pasta)
        self.chave.write_bytes(original_chave)
        self.issue.write_bytes(b"57")
        with self.assertRaisesRegex(ValueError, "confiança"):
            conferir(self.pasta)

    def test_nem_assinante_pode_trocar_alvo(self):
        for campo, valor in (("sha", "a" * 64), ("aprovado_por", "outra"), ("issue_numero", 1),
                             ("aprovado_em_utc", "2999-01-01T00:00:00Z"),
                             ("aprovado_em_utc", "2000-01-02T00:00:00Z"), ("versao", "0.6.0"),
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
        for url in (api["ORIGEM"] + "outro", "https://github.com/a", "https://raw.githubusercontent.com/",
                    "http://github.com/a", "https://github.com.outro.test/a",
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


class Distribuicao(unittest.TestCase):
    def test_quatro_arquivos_so_do_commit_fixo(self):
        self.assertEqual(api["ORIGEM"], "https://raw.githubusercontent.com/aloirr/Arturo/"
                         "36c63ad9a5d951591b0446bc054096dacc653a918005e9f1b59826eacc2d67a1/docs/servidor/v0.7.0/")
        self.assertEqual(set(api["LIMITE"]), {api["ARQUIVO"], "SHA256SUMS", "manifesto.json", "manifesto.json.sig"})
        cliente = Mock()

        def resposta(url, timeout):
            resultado = io.BytesIO(b"x")
            resultado.status = 200
            return resultado

        cliente.open.side_effect = resposta
        with tempfile.TemporaryDirectory() as tmp, patch("urllib.request.build_opener", return_value=cliente):
            api["baixar"](Path(tmp))
            self.assertEqual(cliente.open.call_args_list, [
                call(api["ORIGEM"] + nome, timeout=20) for nome in api["LIMITE"]
            ])

    def test_download_parcial_vazio_ou_grande_demais(self):
        for status, conteudo in ((206, b"x"), (200, b""), (200, b"x" * 677652)):
            with self.subTest(status=status, tamanho=len(conteudo)), tempfile.TemporaryDirectory() as tmp, \
                    patch("urllib.request.build_opener") as abrir:
                resposta = io.BytesIO(conteudo)
                resposta.status = status
                abrir.return_value.open.return_value = resposta
                with self.assertRaisesRegex(ValueError, "download"):
                    api["baixar"](Path(tmp))
                self.assertEqual(list(Path(tmp).iterdir()), [])

    def test_variavel_divergente_bloqueia_antes_da_rede(self):
        for nome, valor in (("ARTURO_WEB_ISSUE", "58"), ("ARTURO_WEB_CHAVE", "A" * 43 + "=")):
            with self.subTest(nome=nome), tempfile.TemporaryDirectory() as tmp, contextlib.chdir(tmp), \
                    patch.dict(os.environ, {nome: valor}, clear=True), patch("urllib.request.build_opener") as rede:
                with self.assertRaisesRegex(ValueError, "configuração divergente"):
                    api["preparar"]()
                rede.assert_not_called()

    @unittest.skipUnless(os.environ.get("ARTURO_ENTREGA"), "requer entrega assinada da issue 57")
    def test_entrega_aprovada_e_extracao_com_e_sem_variaveis(self):
        origem = Path(os.environ["ARTURO_ENTREGA"]).resolve(strict=True)

        def download_local(pasta, alvo):
            self.assertEqual(alvo, api["original"]())
            for nome in api["LIMITE"]:
                (pasta / nome).write_bytes((origem / nome).read_bytes())

        for ambiente in ({}, {"ARTURO_WEB_ISSUE": "57", "ARTURO_WEB_CHAVE": api["CHAVE"].decode()}):
            with self.subTest(configurada=bool(ambiente)), tempfile.TemporaryDirectory() as tmp, \
                    contextlib.chdir(tmp), patch.dict(os.environ, ambiente, clear=True), \
                    patch.dict(api["preparar"].__globals__, {"baixar": download_local}):
                api["preparar"]()
                self.assertEqual(Path("entrega/issue").read_bytes(), b"57")
                api["extrair"]()
                self.assertEqual(api["resumo"](Path("validado/SHA256SUMS").read_bytes()), api["SOMAS"])


if __name__ == "__main__":
    os.umask(0o077)
    unittest.main()
