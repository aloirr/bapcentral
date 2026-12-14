"""Transferência direta Render → Lightsail. Entrada por stdin, sem dados nos logs do CI."""
import concurrent.futures
import hashlib
import json
import os
import pwd
import re
import shutil
import stat
import subprocess
import sys
import tarfile
import tempfile
import time
from pathlib import Path, PurePosixPath

BASE = Path('/var/lib/bap-migracao')
DADOS = Path('/var/lib/bap')
CONFIG = Path('/etc/bap')
CAMPOS = {
    'central': ('BAP_WEB_TOKEN', 'BAP_WEB_LEITURA_TOKEN', 'SESSION_SECRET',
                'BAP_VISITAS_TOKEN', 'BAP_WEB_PACOTE_MAX_MB'),
    'catalogo': ('CHAVE_INTERNA', 'SESSAO_SEGREDO'),
    'placas': ('CHAVE_INTERNA', 'API_PLACAS_TOKEN'),
    'visitas': ('BAP_MAXIMA_USUARIO', 'BAP_MAXIMA_SENHA', 'BAP_VISITAS_TOKEN'),
}
DISCOS = ('central', 'catalogo', 'placas')
ORIGENS = {
    'central': '69b7f610322dc0dc3bd8b99b801008558d7e2724a38efac29d72c299447c7f21',
    'catalogo': '96a6545b3e869cea97f5bb7113f0a33affd7afe09c058dc54bed7c146504234d',
    'placas': '748143e34951ec374de697e14968e1ec1a9f740df30131161472f317242c5657',
}
HOST = 'ssh.oregon.render.com'
HOST_KEY = 'ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIFON8eay2FgHDBIVOLxWn/AWnsDJhCVvlY1igWEFoLD2'


def exigir(ok):
    if not ok:
        raise RuntimeError('Pré-condição da transferência não satisfeita')


def gravar(arquivo, texto):
    with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=arquivo.parent, delete=False) as f:
        f.write(texto)
        f.flush()
        os.fsync(f.fileno())
    os.replace(f.name, arquivo)


def campo(valor):
    exigir(isinstance(valor, str) and valor and not re.search(r'[\x00-\x1f]', valor))
    return '"' + valor.replace('\\', '\\\\').replace('"', '\\"') + '"'


def configurar():
    pacote = json.load(sys.stdin)
    exigir(time.time() - 1800 < pacote['gerado'] <= time.time() + 60)
    exigir(re.fullmatch(r'[a-f0-9]{32}', pacote['corte']))
    exigir(not (BASE / 'pronta').exists())
    env = pacote['variaveis']
    exigir(env['central']['BAP_VISITAS_TOKEN'] == env['visitas']['BAP_VISITAS_TOKEN'])
    exigir(env['catalogo']['CHAVE_INTERNA'] == env['placas']['CHAVE_INTERNA'])
    exigir(set(pacote['ids']) == set(DISCOS))
    exigir(all(re.fullmatch(r'srv-[a-z0-9]+', i) for i in pacote['ids'].values()))
    exigir(len(set(pacote['ids'].values())) == len(DISCOS))
    for n, sid in pacote['ids'].items():
        exigir(hashlib.sha256(sid.encode()).hexdigest() == ORIGENS[n])
    CONFIG.mkdir(mode=0o700, exist_ok=True)
    exigir(not CONFIG.is_symlink() and CONFIG.stat().st_uid == 0)
    linhas = {nome: ''.join(f'{k}={campo(env[nome][k])}\n' for k in chaves)
              for nome, chaves in CAMPOS.items()}
    for nome, texto in linhas.items():
        gravar(CONFIG / (nome + '.env'), texto)
    gravar(BASE / 'corte', pacote['corte'])
    gravar(BASE / 'ids', json.dumps(pacote['ids']))
    gravar(BASE / 'hosts', f'{HOST} {HOST_KEY}\n')


def remoto(nome, comando, saida):
    sid = json.loads((BASE / 'ids').read_text())[nome]
    exigir(re.fullmatch(r'srv-[a-z0-9]+', sid))
    subprocess.run(['ssh', '-F', '/dev/null', '-nT', '-i', str(BASE / 'render'),
                    '-o', 'IdentitiesOnly=yes', '-o', 'BatchMode=yes',
                    '-o', 'ForwardAgent=no', '-o', 'StrictHostKeyChecking=yes',
                    '-o', 'GlobalKnownHostsFile=/dev/null', '-o', 'ConnectTimeout=15',
                    '-o', f'UserKnownHostsFile={BASE}/hosts', f'{sid}@{HOST}', comando],
                   stdout=saida, stderr=subprocess.DEVNULL, check=True, timeout=180)


def resumo(arquivo):
    with arquivo.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def inventario(pasta):
    itens = {}
    for p in pasta.rglob('*'):
        exigir(not p.is_symlink())
        if p.is_file():
            itens[p.relative_to(pasta).as_posix()] = resumo(p)
        else:
            exigir(p.is_dir())
    return itens


def receber(nome, destino):
    arquivo = destino / (nome + '.tar.gz')
    pasta = destino / nome
    pasta.mkdir(mode=0o700)
    with arquivo.open('xb') as f:
        remoto(nome, 'cd /var/data && tar -czf - .', f)
    with tarfile.open(arquivo, 'r:gz') as tar:
        itens = tar.getmembers()
        exigir(0 < len(itens) <= 200000 and sum(m.size for m in itens) < 2**31)
        nomes = set()
        for m in itens:
            p = PurePosixPath(m.name)
            exigir(not p.is_absolute() and '..' not in p.parts and (m.isdir() or m.isfile()) and p not in nomes)
            nomes.add(p)
        tar.extractall(pasta, filter='data')
    arquivos = inventario(pasta)
    exigir(arquivos)
    if nome != 'placas':
        exigir(json.loads((pasta / 'usuarios.json').read_bytes())['usuarios'])
    else:
        exigir('veiculos.jsonl' in arquivos)
    exigir(arquivos == ler_origem(nome, destino))
    return {'disco': arquivos, 'copia': resumo(arquivo)}


def ler_origem(nome, destino):
    # Comprova todos os arquivos do disco de origem após a leitura, inclusive nomes com espaços.
    r = destino / (nome + '.somas')
    with r.open('xb') as f:
        remoto(nome, "cd /var/data && find . -type f -exec sha256sum -z -- {} +", f)
    origem = {}
    for item in r.read_bytes().split(b'\x00'):
        if item:
            exigir(item[64:68] == b'  ./')
            origem[item[68:].decode()] = item[:64].decode()
    return origem


def confirmar(operacao):
    recibo = json.load(sys.stdin)
    exigir(time.time() - 600 < recibo['gerado'] <= time.time() + 60)
    exigir(recibo['corte'] == (BASE / 'corte').read_text() and recibo['operacao'] == operacao)
    exigir(recibo['render_em_manutencao'] is True and recibo['agenda_render_pausada'] is True
           and recibo['execucao_anterior_encerrada'] is True)
    if operacao != 'copiar':
        exigir((BASE / 'pronta').is_file())
        exigir((BASE / 'corte-copiado').read_text() == recibo['corte'])


def copiar():
    confirmar('copiar')
    if (BASE / 'pronta').exists():
        # Repetir sem substituir ou apagar dados. A operação só vale antes da primeira ativação.
        pasta = anterior()
        for nome in DISCOS:
            origem = DADOS / nome
            dados = origem.stat()
            os.rename(origem, pasta / ('preservado-' + nome))
            origem.mkdir(mode=0o700)
            os.chown(origem, dados.st_uid, dados.st_gid)
        os.rename(BASE / 'pronta', pasta / 'anterior')
    for nome in DISCOS:
        alvo = DADOS / nome
        exigir(alvo.is_dir() and not alvo.is_symlink() and not any(alvo.iterdir()))
    exigir(shutil.disk_usage(BASE).free > 7 * 1024**3)
    exigir(not (BASE / 'ativacao').exists())
    destino = Path(tempfile.mkdtemp(dir=BASE, prefix='copia-'))
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
        tarefas = {n: pool.submit(receber, n, destino) for n in DISCOS}
        manifesto = {n: t.result() for n, t in tarefas.items()}
    gravar(destino / 'manifesto', json.dumps(manifesto))
    for nome in DISCOS:
        conta = pwd.getpwnam('bap-' + nome)
        src, dst = destino / nome, DADOS / nome
        exigir(dst.is_dir() and not dst.is_symlink() and src.stat().st_dev == dst.stat().st_dev)
        if any(dst.iterdir()):
            raise RuntimeError('Destino já ocupado. Cópia preservada, não sobrescrever.')
        for p in [*src.rglob('*'), src]:
            p.chmod(0o700 if p.is_dir() else 0o600)
            os.chown(p, conta.pw_uid, conta.pw_gid)
    for nome in DISCOS:
        os.replace(destino / nome, DADOS / nome)
    gravar(BASE / 'corte-copiado', (BASE / 'corte').read_text())
    gravar(BASE / 'pronta', destino.name)


def anterior():
    exigir(not (BASE / 'ativacao').exists())
    marca = BASE / 'pronta'
    nome = marca.read_text()
    exigir(re.fullmatch(r'copia-[a-z0-9_]+', nome))
    pasta = BASE / nome
    manifesto = json.loads((pasta / 'manifesto').read_text())
    for n in DISCOS:
        exigir(resumo(pasta / (n + '.tar.gz')) == manifesto[n]['copia'])
        exigir(inventario(DADOS / n) == manifesto[n]['disco'])
    return pasta


def conferir():
    confirmar('ativar')
    exigir(0 <= time.time() - (BASE / 'pronta').stat().st_mtime < 1800)
    pasta = anterior()
    manifesto = json.loads((pasta / 'manifesto').read_text())
    with tempfile.TemporaryDirectory(dir=BASE) as d:
        for n in DISCOS:
            exigir(ler_origem(n, Path(d)) == manifesto[n]['disco'])


def validar_copias():
    """Restaura o corte isoladamente. Os arquivos ativos podem ter mudado desde então."""
    exigir((BASE / 'ativo').is_file() and (BASE / 'ativacao').is_file())
    nome = (BASE / 'pronta').read_text()
    exigir(re.fullmatch(r'copia-[a-z0-9_]+', nome))
    pasta = BASE / nome
    exigir(pasta.is_dir() and not pasta.is_symlink())
    registro = pasta / 'manifesto'
    exigir(registro.is_file() and not registro.is_symlink())
    manifesto = json.loads(registro.read_text())
    exigir(set(manifesto) == set(DISCOS))
    for disco in DISCOS:
        pacote = pasta / (disco + '.tar.gz')
        exigir(pacote.is_file() and not pacote.is_symlink())
        exigir(resumo(pacote) == manifesto[disco]['copia'])
        with tempfile.TemporaryDirectory(dir=BASE) as destino, tarfile.open(pacote, 'r:gz') as tar:
            itens = tar.getmembers()
            exigir(0 < len(itens) <= 200000)
            tamanho = sum(m.size for m in itens)
            exigir(tamanho < 2**31 and shutil.disk_usage(BASE).free > tamanho + 2**30)
            nomes = set()
            for m in itens:
                p = PurePosixPath(m.name)
                exigir(not p.is_absolute() and '..' not in p.parts and p not in nomes)
                exigir(m.isdir() or m.isfile())
                nomes.add(p)
            tar.extractall(destino, filter='data')
            arquivos = inventario(Path(destino))
            exigir(arquivos and arquivos == manifesto[disco]['disco'])
            if disco == 'placas':
                exigir('veiculos.jsonl' in arquivos)
            else:
                exigir(json.loads((Path(destino) / 'usuarios.json').read_bytes())['usuarios'])


if __name__ == '__main__':
    os.umask(0o077)
    exigir(os.getuid() == 0 and BASE.is_dir() and not BASE.is_symlink()
           and BASE.stat().st_uid == 0 and stat.S_IMODE(BASE.stat().st_mode) == 0o700)
    if sys.argv[1] == 'validar-copias':
        validar_copias()
    elif sys.argv[1] == 'visitas':
        confirmar('visitas')
    elif sys.argv[1] == 'acesso':
        for disco in DISCOS:
            remoto(disco, 'cd /var/data && test -r . && command -v sha256sum && command -v tar',
                   subprocess.DEVNULL)
    else:
        {'configurar': configurar, 'copiar': copiar, 'conferir': conferir}[sys.argv[1]]()
