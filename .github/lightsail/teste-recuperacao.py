"""Ensaia restauração isolada com três cópias fictícias e sem rede."""
import io
import json
from pathlib import Path
import tarfile
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import receber as r


class Recuperacao(unittest.TestCase):
    def setUp(self):
        local = TemporaryDirectory()
        self.addCleanup(local.cleanup)
        self.base = Path(local.name)
        self.pasta = self.base / 'copia-ficticia'
        self.pasta.mkdir()
        for nome in ('ativacao', 'ativo'):
            (self.base / nome).touch()
        (self.base / 'pronta').write_text(self.pasta.name)
        self.ativos = self.base / 'ativos'
        self.ativos.mkdir()
        (self.ativos / 'novo').write_text('após o corte')
        self.enterContext(patch.object(r, 'BASE', self.base))
        self.enterContext(patch.object(r, 'DADOS', self.ativos))
        self.espaco = self.enterContext(patch.object(r.shutil, 'disk_usage', return_value=SimpleNamespace(free=5 * 2**30)))
        self.manifesto = {}
        for disco in r.DISCOS:
            nome = 'veiculos.jsonl' if disco == 'placas' else 'usuarios.json'
            self.criar(disco, nome)

    def criar(self, disco, nome, dados=b'{"usuarios":["ficticio"]}'):
        pacote = self.pasta / (disco + '.tar.gz')
        with tarfile.open(pacote, 'w:gz') as tar:
            info = tarfile.TarInfo(nome)
            info.size = len(dados)
            tar.addfile(info, io.BytesIO(dados))
        self.manifesto[disco] = {'copia': r.resumo(pacote), 'disco': {nome: r.hashlib.sha256(dados).hexdigest()}}
        self.salvar()

    def salvar(self):
        (self.pasta / 'manifesto').write_text(json.dumps(self.manifesto))

    def tearDown(self):
        self.assertEqual(list(self.ativos.iterdir()), [self.ativos / 'novo'])
        self.assertEqual((self.ativos / 'novo').read_text(), 'após o corte')
        self.assertEqual({p.name for p in self.base.iterdir()}, {'ativacao','ativo','pronta','ativos','copia-ficticia'})

    def test_tres_copias(self):
        r.validar_copias()

    def test_pacote_truncado(self):
        (self.pasta / 'placas.tar.gz').write_bytes(b'')
        self.assertRaises(RuntimeError, r.validar_copias)

    def test_conteudo_diferente(self):
        self.manifesto['catalogo']['disco']['usuarios.json'] = '0' * 64
        self.salvar()
        self.assertRaises(RuntimeError, r.validar_copias)

    def test_sem_usuarios(self):
        self.criar('central', 'usuarios.json', b'{"usuarios":[]}')
        self.assertRaises(RuntimeError, r.validar_copias)

    def test_travessia(self):
        self.criar('placas', '../fora')
        self.assertRaises(RuntimeError, r.validar_copias)

    def test_espaco_insuficiente(self):
        self.espaco.return_value.free = 0
        self.assertRaises(RuntimeError, r.validar_copias)

    def test_disco_ausente(self):
        self.manifesto.pop('central')
        self.salvar()
        self.assertRaises(RuntimeError, r.validar_copias)

    def test_antes_da_ativacao(self):
        (self.base / 'ativo').unlink()
        try:
            self.assertRaises(RuntimeError, r.validar_copias)
        finally:
            (self.base / 'ativo').touch()


if __name__ == '__main__':
    unittest.main()
