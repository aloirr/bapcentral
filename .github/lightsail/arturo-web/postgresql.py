"""PostgreSQL para o Arturo. O executor só baixa. A VM só confere e extrai."""

import hashlib
import http.client
import os
import platform
import re
import signal
import stat
import subprocess
import sys
import tempfile
import urllib.request
from contextlib import contextmanager
from pathlib import Path

# Ubuntu Noble amd64, main, InRelease de 15/12/2026 (noble para readline).
# O conjunto abaixo é a âncora da revisão. Nada do pacote do produto define URLs ou hashes.
ORIGENS = ("https://archive.ubuntu.com/ubuntu/", "https://snapshot.ubuntu.com/ubuntu/20261215T100000Z/")
PACOTES = (
    ("pool/main/p/postgresql-16/postgresql-16_16.16-0ubuntu0.24.04.1_amd64.deb", 15677940,
     "bf1f4e1f6b755ce4da092cfb0abe4ff997d3e72083f8232b6eaa1e20b1ad792c"),
    ("pool/main/p/postgresql-16/postgresql-client-16_16.16-0ubuntu0.24.04.1_amd64.deb", 1303328,
     "035f46ef7c74e717ee1136f6483640ddd7295b516086d5c1df9bf5f840044587"),
    ("pool/main/p/postgresql-16/libpq5_16.16-0ubuntu0.24.04.1_amd64.deb", 154610,
     "d6277585db71a9e280b94129cd391df0f983c2dbc970da7c845e8f81e4cd6fe3"),
    ("pool/main/i/icu/libicu74_74.2-1ubuntu3.3_amd64.deb", 10860936,
     "8f7ffb2b03dbad52edd6244b80ea17a08c6ac72852a0755c799cfa0ad29548d0"),
    ("pool/main/libx/libxml2/libxml2_2.9.14+dfsg-1.3ubuntu3.10_amd64.deb", 763592,
     "c5a065f85c1e6f605741e365e40cad71c3ceb0e85e2791400bd35b8896e12ad1"),
    ("pool/main/o/openldap/libldap2_2.6.10+dfsg-0ubuntu0.24.04.1_amd64.deb", 197620,
     "7f3f8e565401256f21d5aa562c9f92dbb63537b73aaea6283e4db5264f1598f4"),
    ("pool/main/r/readline/libreadline8t64_8.2-4build1_amd64.deb", 152856,
     "563977a16df03b611f5239cc1e9a0426e86479fcc616b5c9e200ea32063119e5"),
)
ENTRADA = Path("postgresql")
DESTINO = Path("/opt/arturo-web-pg16")
VERSAO = "16.16 (Ubuntu 16.16-0ubuntu0.24.04.1)"
SINAIS = (signal.SIGHUP, signal.SIGINT, signal.SIGTERM)


class SemRedirecionamento(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def exigir(ok):
    if not ok:
        raise ValueError


def validar(dados, tamanho, resumo):
    exigir(len(dados) == tamanho and hashlib.sha256(dados).hexdigest() == resumo)


def obter():
    exigir(os.geteuid() != 0)
    ENTRADA.mkdir(mode=0o700)
    cliente = urllib.request.build_opener(SemRedirecionamento)
    for caminho, tamanho, resumo in PACOTES:
        for origem in ORIGENS:
            url = origem + caminho
            try:
                with cliente.open(url, timeout=20) as r:
                    exigir(r.status == 200 and r.url == url)
                    dados = r.read(tamanho + 1)
            except (OSError, http.client.HTTPException):
                continue
            validar(dados, tamanho, resumo)
            with (ENTRADA / Path(caminho).name).open("xb") as saida:
                saida.write(dados)
            break
        else:
            raise OSError


def pacotes():
    exigir(not ENTRADA.is_symlink() and ENTRADA.is_dir())
    exigir({p.name for p in ENTRADA.iterdir()} == {Path(c).name for c, _, _ in PACOTES})
    arquivos = []
    for caminho, tamanho, resumo in PACOTES:
        p = ENTRADA / Path(caminho).name
        info = p.lstat()
        exigir(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and info.st_size == tamanho)
        dados = p.read_bytes()
        validar(dados, tamanho, resumo)
        arquivos.append(dados)
    return arquivos


def extrair(arquivos, pasta):
    # dpkg-deb -x não executa scripts nem registra pacotes. Só recebe os bytes já validados.
    for dados in arquivos:
        subprocess.run(
            ["/usr/bin/dpkg-deb", "--extract", "-", pasta], input=dados, check=True,
            env={"PATH": "/usr/bin:/bin", "LC_ALL": "C"}, timeout=30, umask=0o022,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
    exigir({p.name for p in pasta.iterdir()} == {"usr"})
    for p in pasta.rglob("*"):
        info = p.lstat()
        exigir(info.st_uid == os.geteuid() and info.st_gid == os.getegid())
        if stat.S_ISLNK(info.st_mode):
            exigir(not p.readlink().is_absolute() and p.resolve().is_relative_to(pasta / "usr"))
        else:
            exigir(stat.S_ISDIR(info.st_mode) or stat.S_ISREG(info.st_mode))
            exigir(not info.st_mode & 0o6022)
    exigir((pasta / "usr/share/postgresql/16/postgres.bki").is_file())
    exigir((pasta / "usr/lib/postgresql/16/lib/plpgsql.so").is_file())


def verificar_execucao(pasta):
    # Sonda sem root, sem servidor e sem arquivos de banco, inclusive na manutenção.
    libs = pasta / "usr/lib/x86_64-linux-gnu"
    ambiente = {"LC_ALL": "C", "PATH": "/usr/bin:/bin", "LD_LIBRARY_PATH": str(libs)}
    conta = {"user": 65534, "group": 65534, "extra_groups": ()} if os.geteuid() == 0 else {}
    for nome in ("postgres", "initdb", "psql"):
        programa = pasta / "usr/lib/postgresql/16/bin" / nome
        exigir(stat.S_ISREG(programa.lstat().st_mode))
        saida = subprocess.run(
            [programa, "-V"], env=ambiente, cwd="/", timeout=5, check=True, **conta,
            stdin=subprocess.DEVNULL, capture_output=True, text=True,
        )
        exigir(not saida.stderr and saida.stdout == f"{nome} (PostgreSQL) {VERSAO}\n")


@contextmanager
def temporario():
    # Adiar os sinais só na criação e na limpeza. Se o primeiro TERM chegar
    # durante a remoção, a operação ainda falha, mas só após concluir a limpeza.
    anterior = signal.pthread_sigmask(signal.SIG_BLOCK, SINAIS)
    try:
        with tempfile.TemporaryDirectory(prefix=".arturo-pg.", dir=DESTINO.parent) as tmp:
            try:
                signal.pthread_sigmask(signal.SIG_SETMASK, anterior)
                yield Path(tmp)
            finally:
                signal.pthread_sigmask(signal.SIG_BLOCK, SINAIS)
    finally:
        signal.pthread_sigmask(signal.SIG_SETMASK, anterior)


def provisionar(instalar):
    # Tudo em /opt. A sonda não persiste arquivos. O destino definitivo nunca é adotado.
    exigir(not os.path.lexists(DESTINO))
    arquivos = pacotes()
    with temporario() as pasta:
        extrair(arquivos, pasta)
        if instalar:
            # A conferência descartável precede a criação da conta. Nunca
            # reutilizar ou apagar uma instalação parcial em caso de falha.
            DESTINO.mkdir(mode=0o700)
            (pasta / "usr").rename(DESTINO / "usr")
            pasta = DESTINO
        pasta.chmod(0o755)
        verificar_execucao(pasta)


def executar(acao):
    os.umask(0o077)
    if acao == "obter":
        obter()
        print("Arturo PostgreSQL: pacotes do Ubuntu conferidos no executor.")
        return
    exigir(acao in ("conferir", "instalar") and os.geteuid() == os.getegid() == 0)
    exigir(re.fullmatch(r"/run/arturo-web\.[A-Za-z0-9]{10}", os.getcwd()))
    exigir(stat.S_IMODE(Path.cwd().stat().st_mode) == 0o700 and Path.cwd().stat().st_uid == 0)
    sistema = platform.freedesktop_os_release()
    exigir(sistema["ID"] == "ubuntu" and sistema["VERSION_ID"] == "24.04" and platform.machine() == "x86_64")
    pai = DESTINO.parent.lstat()
    exigir(stat.S_ISDIR(pai.st_mode) and pai.st_uid == 0 and not pai.st_mode & 0o022)
    provisionar(acao == "instalar")


def interromper(sinal, quadro):
    # Permitir a saída de TemporaryDirectory também se o timeout encerrar o grupo.
    for sig in SINAIS:
        signal.signal(sig, signal.SIG_IGN)
    raise RuntimeError


if __name__ == "__main__":
    try:
        for sig in SINAIS:
            signal.signal(sig, interromper)
        modo, = sys.argv[1:]
        executar(modo)
    except (KeyError, ValueError, OSError, RuntimeError, subprocess.SubprocessError):
        raise SystemExit("Arturo PostgreSQL: falha na distribuição isolada.") from None
