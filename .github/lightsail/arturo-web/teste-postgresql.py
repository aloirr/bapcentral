"""Ensaio local do PostgreSQL, sem rede, root, systemd ou pacotes do sistema."""

import hashlib
import importlib.util
import os
import signal
import stat
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, Mock, call, patch

spec = importlib.util.spec_from_file_location("postgresql", Path(__file__).with_name("postgresql.py"))
pg = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pg)


class Distribuicao(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.raiz = Path(tmp.name)
        self.opt = self.raiz / "opt"
        self.opt.mkdir()
        self.entrada = self.raiz / "postgresql"
        self.destino = self.opt / "arturo-web-pg16"
        self.enterContext(patch.multiple(pg, ENTRADA=self.entrada, DESTINO=self.destino))
        self.arquivos = {"a.deb": b"primeiro", "b.deb": b"segundo"}
        self.lista = [("pool/" + nome, len(dados), hashlib.sha256(dados).hexdigest())
                      for nome, dados in self.arquivos.items()]

    def montar(self):
        self.entrada.mkdir()
        for nome, dados in self.arquivos.items():
            (self.entrada / nome).write_bytes(dados)
        self.enterContext(patch.object(pg, "PACOTES", self.lista))

    def cliente(self):
        self.enterContext(patch.object(pg, "PACOTES", self.lista[:1]))
        return self.enterContext(patch.object(pg.urllib.request, "build_opener")).return_value

    def resposta(self, url, dados=b"primeiro", status=200):
        r = MagicMock()
        r.__enter__.return_value = r
        r.url, r.status, r.read.return_value = url, status, dados
        return r

    def test_obter(self):
        cliente = self.cliente()
        urls = [base + "pool/a.deb" for base in pg.ORIGENS]
        self.assertTrue(all(u.startswith("https://") for u in urls))
        cliente.open.side_effect = [OSError, self.resposta(urls[1])]
        pg.obter()
        self.assertEqual(cliente.open.call_args_list, [call(u, timeout=20) for u in urls])
        self.assertEqual(pg.pacotes(), [b"primeiro"])
        self.assertRaises(FileExistsError, pg.obter)

    def test_falha_fechada(self):
        cliente = self.cliente()
        url = pg.ORIGENS[0] + "pool/a.deb"
        for r in (self.resposta(url, b"primeirO"), self.resposta(url, b"prim"),
                  self.resposta(url, b"primeiro!"), self.resposta(url, status=206),
                  self.resposta(url + "/outra")):
            cliente.open.return_value = r
            self.assertRaises(ValueError, pg.obter)
            self.entrada.rmdir()
        self.assertEqual(cliente.open.call_count, 5)
        cliente.open.side_effect = OSError
        self.assertRaises(OSError, pg.obter)
        self.assertIsNone(pg.SemRedirecionamento().redirect_request())

    def test_inventario(self):
        self.montar()
        self.assertEqual(pg.pacotes(), list(self.arquivos.values()))
        extra = self.entrada / "extra"
        extra.touch()
        self.assertRaises(ValueError, pg.pacotes)
        extra.unlink()
        b = self.entrada / "b.deb"
        copia = self.raiz / "copia"
        b.rename(copia)
        self.assertRaises(ValueError, pg.pacotes)
        b.symlink_to(copia)
        self.assertRaises(ValueError, pg.pacotes)
        b.unlink()
        b.hardlink_to(copia)
        self.assertRaises(ValueError, pg.pacotes)
        b.unlink()
        copia.rename(b)
        self.entrada.rename(copia)
        self.entrada.symlink_to(copia)
        self.assertRaises(ValueError, pg.pacotes)

    def test_ultimo_pacote_adulterado_bloqueia_toda_extracao(self):
        self.montar()
        for dados in (b"segundO", b"segundo!", b""):
            (self.entrada / "b.deb").write_bytes(dados)
            with patch.object(pg, "extrair") as extrair:
                self.assertRaises(ValueError, pg.provisionar, True)
                extrair.assert_not_called()
            self.assertEqual(list(self.opt.iterdir()), [])

    def test_extracao(self):
        usr = self.opt / "usr"
        for nome in ("share/postgresql/16/postgres.bki", "lib/postgresql/16/lib/plpgsql.so"):
            (usr / nome).parent.mkdir(parents=True)
            (usr / nome).touch()
        with patch.object(subprocess, "run") as rodar:
            pg.extrair([b"bytes verificados"], self.opt)
            args, kwargs = rodar.call_args
            self.assertEqual(args[0], ["/usr/bin/dpkg-deb", "--extract", "-", self.opt])
            self.assertEqual(kwargs["input"], b"bytes verificados")
            self.assertTrue(kwargs["check"])
        item = usr / "item"
        for alvo in ("/etc", "../../fora"):
            item.symlink_to(alvo)
            self.assertRaises(ValueError, pg.extrair, [], self.opt)
            item.unlink()
        item.touch()
        for modo in (0o777, 0o4755, 0o2755):
            item.chmod(modo)
            self.assertRaises(ValueError, pg.extrair, [], self.opt)
        item.unlink()
        (self.opt / "etc").mkdir()
        self.assertRaises(ValueError, pg.extrair, [], self.opt)

    def test_sonda(self):
        binarios = self.opt / "usr/lib/postgresql/16/bin"
        binarios.mkdir(parents=True)
        nomes = ["postgres", "initdb", "psql"]
        for nome in nomes:
            (binarios / nome).touch()
        with patch.object(os, "geteuid", return_value=0), patch.object(subprocess, "run") as rodar:
            rodar.side_effect = [Mock(stderr="", stdout=f"{n} (PostgreSQL) {pg.VERSAO}\n") for n in nomes]
            pg.verificar_execucao(self.opt)
            self.assertEqual([c.args[0] for c in rodar.call_args_list], [[binarios / n, "-V"] for n in nomes])
            for _, kwargs in rodar.call_args_list:
                self.assertEqual([kwargs[k] for k in ("user", "group", "extra_groups")], [65534, 65534, ()])
                self.assertEqual(kwargs["env"], {"LD_LIBRARY_PATH": str(self.opt / "usr/lib/x86_64-linux-gnu"),
                                                  "LC_ALL": "C", "PATH": "/usr/bin:/bin"})
                self.assertTrue(kwargs["check"])
            rodar.side_effect = None
            rodar.return_value = Mock(stderr="", stdout="postgres (PostgreSQL) 15.4\n")
            self.assertRaises(ValueError, pg.verificar_execucao, self.opt)

    def test_destino_exclusivo(self):
        self.montar()
        self.destino.symlink_to(self.opt / "ausente")
        self.assertRaises(ValueError, pg.provisionar, True)
        self.destino.unlink()

        def concorrer(dados, pasta):
            (pasta / "usr").mkdir()
            self.destino.mkdir()
            (self.destino / "existente").touch()

        with patch.object(pg, "extrair", side_effect=concorrer):
            self.assertRaises(FileExistsError, pg.provisionar, True)
        self.assertTrue((self.destino / "existente").is_file())
        self.assertEqual(list(self.opt.iterdir()), [self.destino])

    def test_interrupcao_na_sonda(self):
        self.montar()
        for sig in pg.SINAIS:
            self.addCleanup(signal.signal, sig, signal.getsignal(sig))
        for sig in pg.SINAIS:
            signal.signal(sig, pg.interromper)
            with patch.object(pg, "extrair"), patch.object(pg, "verificar_execucao",
                                                           side_effect=lambda _, s=sig: signal.raise_signal(s)):
                self.assertRaises(RuntimeError, pg.provisionar, False)
            self.assertEqual(list(self.opt.iterdir()), [])

    def test_primeiro_sinal_durante_a_limpeza(self):
        self.montar()
        for sig in pg.SINAIS:
            self.addCleanup(signal.signal, sig, signal.getsignal(sig))
            signal.signal(sig, pg.interromper)
        remover = tempfile.TemporaryDirectory.cleanup
        mascara = signal.pthread_sigmask(signal.SIG_BLOCK, ())

        def interromper(pasta, *args, **kwargs):
            signal.raise_signal(signal.SIGTERM)
            self.assertIn(signal.SIGTERM, signal.sigpending())
            return remover(pasta, *args, **kwargs)

        with patch.object(pg, "extrair", side_effect=lambda _, p: (p / "usr").mkdir()), \
                patch.object(pg, "verificar_execucao"), patch.object(tempfile.TemporaryDirectory, "cleanup", interromper):
            self.assertRaises(RuntimeError, pg.provisionar, False)
        self.assertEqual(signal.pthread_sigmask(signal.SIG_BLOCK, ()), mascara)
        self.assertEqual(list(self.opt.iterdir()), [])

    def test_ambiente(self):
        for modo in ("conferir", "instalar", "livre"):
            self.assertRaises(ValueError, pg.executar, modo)
        with patch.object(os, "geteuid", return_value=0), patch.object(os, "getegid", return_value=0):
            self.assertRaises(ValueError, pg.executar, "obter")
            self.assertRaises(ValueError, pg.executar, "conferir")
            self.enterContext(patch.object(os, "getcwd", return_value="/run/arturo-web.0123456789"))
            self.enterContext(patch.object(Path, "stat", return_value=Mock(st_uid=0, st_mode=0o700)))
            info = Mock(st_uid=0, st_mode=stat.S_IFDIR | 0o755)
            self.enterContext(patch.object(Path, "lstat", return_value=info))
            sistema = {"ID": "ubuntu", "VERSION_ID": "24.04"}
            self.enterContext(patch.object(pg.platform, "freedesktop_os_release", return_value=sistema))
            maquina = self.enterContext(patch.object(pg.platform, "machine", return_value="x86_64"))
            with patch.object(pg, "provisionar") as preparar:
                pg.executar("conferir")
                pg.executar("instalar")
                maquina.return_value = "aarch64"
                self.assertRaises(ValueError, pg.executar, "instalar")
                maquina.return_value = "x86_64"
                sistema["VERSION_ID"] = "22.04"
                self.assertRaises(ValueError, pg.executar, "instalar")
                sistema["VERSION_ID"] = "24.04"
                info.st_mode = stat.S_IFDIR | 0o775
                self.assertRaises(ValueError, pg.executar, "conferir")
                self.assertEqual(preparar.call_args_list, [call(False), call(True)])

    def test_instalar(self):
        if "ARTURO_PG_PACOTES" in os.environ:
            # Os bytes reais só entram por opção local e passam pela lista completa do produto.
            self.enterContext(patch.object(pg, "ENTRADA", Path(os.environ["ARTURO_PG_PACOTES"])))
        else:
            self.montar()
            self.enterContext(patch.object(pg, "extrair", side_effect=lambda _, p: (p / "usr").mkdir()))
            self.enterContext(patch.object(pg, "verificar_execucao"))
        pg.provisionar(False)
        self.assertEqual(list(self.opt.iterdir()), [])
        pg.provisionar(True)
        self.assertEqual(list(self.opt.iterdir()), [self.destino])
        self.assertEqual(list(self.destino.iterdir()), [self.destino / "usr"])
        self.assertEqual(stat.S_IMODE(self.destino.stat().st_mode), 0o755)
        self.assertRaises(ValueError, pg.provisionar, True)
        if "ARTURO_PG_PACOTES" in os.environ:
            env = {"PATH": os.environ["PATH"], "HOME": str(self.raiz), "LANG": "C.UTF-8",
                   "LD_LIBRARY_PATH": str(self.destino / "usr/lib/x86_64-linux-gnu"),
                   "ARTURO_PGBIN": str(self.destino / "usr/lib/postgresql/16/bin")}
            subprocess.run(["bash", Path(__file__).with_name("teste-banco.sh")], env=env, check=True, timeout=90)


if __name__ == "__main__":
    if os.geteuid() == 0:
        raise SystemExit("Execute os testes sem privilégios.")
    os.umask(0o077)
    unittest.main()
