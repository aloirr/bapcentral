"""Provas offline com RSA real, credenciais fictícias e caminhos descartáveis."""
import datetime as dt
import hashlib
import os
import runpy
import subprocess
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

op = runpy.run_path(str(Path(__file__).with_name("provisionar.py")))
destino = b"titular@example.invalid"
remetente = b"emissor@example.invalid"
dados = destino + b"\n" + remetente + b"\n"
token = b"re_" + b"t" * 32
numero = b"12345678901"


def sha(conteudo):
    return hashlib.sha256(conteudo).hexdigest()


class Provisao(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.base = Path(self.tmp.name)
        self.pasta = self.base / "conf"
        self.pendente = self.base / "pendente"
        self.privada = self.pendente / "receptor.pem"
        self.receptor = self.base / "receptor.der"
        self.retorno = self.base / "remessa.rsa"
        self.addCleanup(os.umask, os.umask(0o077))
        original = Path.lstat

        def meta(arquivo):
            bruto = list(original(arquivo))
            bruto[4] = bruto[5] = 0
            return os.stat_result(bruto)

        self.enterContext(patch.object(Path, "lstat", meta))
        envio = op["envio"]
        self.enterContext(patch.dict(envio["credenciais"].__globals__, CONF=self.pasta, TITULAR=sha(destino)))
        self.enterContext(patch.dict(envio, TITULAR=sha(destino)))
        self.enterContext(patch.dict(op["preparar"].__globals__, CONF=self.pasta, PENDENTE=self.pendente,
                                     PRIVADA=self.privada, REMETENTE=sha(remetente)))

    def montar(self, segredo=token):
        self.retorno.write_bytes(op["rsa"](self.receptor, segredo, op["ROTULO"], cifrar=True))
        return op["montar"](numero, self.receptor, self.retorno, dados)

    def test_instalacao_exclusiva_selada_e_sem_sobrescrita(self):
        publica = op["preparar"]()
        self.assertEqual(publica, op["preparar"]())
        self.receptor.write_bytes(publica)
        with self.assertRaises(ValueError):
            op["publica"](self.privada.read_bytes())
        pacote = self.montar()
        for claro in (destino, remetente, token):
            self.assertNotIn(claro, pacote)
        with self.assertRaises(ValueError):
            op["montar"](numero, self.receptor, self.retorno, remetente + b"\n" + destino)
        for ruim in (self.montar(b"invalida"), pacote[:20] + b"!" + pacote[21:],
                     pacote[:700] + self.montar()[700:], pacote + b"\n", b"AE1.1.x.y"):
            with self.assertRaises((ValueError, subprocess.SubprocessError)):
                op["instalar"](ruim)
            self.assertFalse(self.pasta.exists())
        self.privada.chmod(0o640)
        with self.assertRaises(ValueError):
            op["instalar"](pacote)
        self.privada.chmod(0o600)
        with patch.object(op["time"], "time", return_value=time.time() + 86401), self.assertRaises(ValueError):
            op["instalar"](pacote)
        self.pasta.mkdir(mode=0o700)
        op["instalar"](pacote)
        self.assertEqual({p.name for p in self.pasta.iterdir()}, {"recipient", "sender", "resend"})
        self.assertFalse(self.pendente.exists())
        self.assertEqual(op["envio"]["credenciais"](), tuple(x.decode() for x in (destino, remetente, token)))
        for func, args in ((op["instalar"], (pacote,)), (op["preparar"], ())):
            with self.assertRaises(ValueError):
                func(*args)
        self.assertEqual((self.pasta / "resend").read_bytes(), token + b"\n")

    def test_recusa_link_ou_estado_alheio(self):
        self.pasta.symlink_to(self.base)
        with self.assertRaises(ValueError):
            op["preparar"]()
        self.pasta.unlink()
        self.pendente.mkdir(mode=0o700)
        estranho = self.pendente / "outro"
        estranho.write_text("preservar")
        with self.assertRaises(ValueError):
            op["preparar"]()
        self.assertEqual(estranho.read_text(), "preservar")

    def test_apenas_remessa_da_execucao_oficial_recente(self):
        quando = dt.datetime.now(dt.UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
        run = {"id": int(numero), "workflow_id": 451928487, "event": "workflow_dispatch", "head_branch": "main",
                   "path": ".github/workflows/capacidade-vm.yml", "repository": {"id": 1466065813},
                   "head_repository": {"id": 1466065813}, "actor": {"id": 29822524}, "triggering_actor": {"id": 29822524},
                   "head_sha": "b" * 40, "run_attempt": 1, "status": "completed", "conclusion": "success", "created_at": quando}
        objeto = b"x" * 512
        item = {"expired": False, "name": "arturo-remessa-" + sha(objeto), "workflow_run": run.copy()}
        itens = {"total_count": 1, "artifacts": [item]}

        def conferir(execucao=run, artefatos=itens):
            with patch.dict(op["confirmar"].__globals__, github=lambda p: artefatos if "/" in p else execucao):
                op["confirmar"](numero.decode(), objeto)

        conferir()
        for campo, valor in (("conclusion", "failure"), ("head_branch", "outra"), ("run_attempt", 2),
                             ("workflow_id", 1), ("head_repository", {"id": 0}), ("actor", {"id": 1}),
                             ("created_at", "2020-01-01T00:00:00Z")):
            with self.assertRaises(ValueError):
                conferir({**run, campo: valor})
        for alterado in (dict(item, expired=True), dict(item, name="outro"), dict(item, workflow_run=dict(run, id=3))):
            with self.assertRaises(ValueError):
                conferir(artefatos=dict(itens, artifacts=[alterado]))


if __name__ == "__main__":
    unittest.main()
