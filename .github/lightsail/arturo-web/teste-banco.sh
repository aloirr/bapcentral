#!/usr/bin/env bash
# Ensaio sem root, sem systemd ativo e sem conexão externa. Usa um cluster descartável.
# shellcheck source-path=SCRIPTDIR
set -euo pipefail
umask 077
[[ $EUID != 0 && $- != *x* ]] || exit 1
unset PGPASSWORD PGSERVICE PGSERVICEFILE PGOPTIONS PGDATABASE PGUSER PGPASSFILE
cd "$(dirname "$0")"
# shellcheck source=banco.sh
source ./banco.sh
bin=${ARTURO_PGBIN:-/usr/lib/postgresql/16/bin}
psql=${ARTURO_PSQL:-$bin/psql}
[[ $bin == /* && $psql == /* && -x $psql && -x $bin/pg_ctl ]]
tmp=$(mktemp -d "${TMPDIR:-/tmp}/pg.XXXXXX")
trap 'if [[ -s $tmp/db/postmaster.pid ]]; then "$bin/pg_ctl" -D "$tmp/db" -m fast -w stop >/dev/null; fi; rm -rf -- "$tmp"' EXIT
[[ $tmp =~ ^/[[:alnum:]_./-]+$ ]]
porta=$(python3 -I -c 'import socket; s=socket.socket(); s.bind(("127.0.0.1",0)); print(s.getsockname()[1])')
"$bin/initdb" --version
"$bin/initdb" -D "$tmp/db" --locale=C --encoding=UTF8 --auth-local=peer \
    --auth-host=scram-sha-256 --data-checksums >/dev/null
bpg_configuracao >>"$tmp/db/postgresql.conf"
bpg_acesso >"$tmp/db/pg_hba.conf"
"$bin/pg_ctl" -D "$tmp/db" -l "$tmp/log" -o "-p $porta -k '$tmp'" -w start >/dev/null
bpg_psql() { "$psql" -X -w -qAt -v ON_ERROR_STOP=1 -h "$tmp" -p "$porta" "$@"; }
[[ $(bpg_psql -d postgres -c 'SHOW listen_addresses') == 127.0.0.1 ]]
[[ $(bpg_psql -d postgres -c 'SHOW data_checksums') == on ]]
bpg_papeis "$tmp" | bpg_psql -d postgres
if bpg_papeis "$tmp" >/dev/null 2>&1; then exit 1; fi
python3 -I - "$tmp" "$porta" <<'PY'
import pathlib, re, sys
tmp, porta = pathlib.Path(sys.argv[1]), sys.argv[2]
senhas = set()
with (tmp / "acesso").open("x") as f:
    for nome, papel in (("servico", "arturo_app"), ("migracao", "arturo_migrator")):
        arq = tmp / (nome + ".url")
        assert arq.stat().st_mode & 0o777 == 0o600
        url = arq.read_text().strip()
        achado = re.fullmatch(fr"postgresql://{papel}:([a-f0-9]{{64}})@127\.0\.0\.1:55411/arturo_web", url)
        assert achado
        senha = achado.group(1)
        senhas.add(senha)
        f.write(f"127.0.0.1:{porta}:arturo_web:{papel}:{senha}\n")
assert len(senhas) == 2
PY
cliente() {
    PGPASSFILE="$tmp/acesso" "$psql" -X -w -qAt -v ON_ERROR_STOP=1 \
        -h 127.0.0.1 -p "$porta" -U "$1" -d "$2" -c "$3"
}
[[ $(cliente arturo_app arturo_web 'SET ROLE arturo_member; SELECT current_user;') == arturo_member ]]
[[ $(cliente arturo_migrator arturo_web 'SELECT current_user;') == arturo_migrator ]]
if cliente arturo_app arturo_web 'SET ROLE arturo_migrator;' 2>/dev/null; then exit 1; fi
if cliente arturo_app postgres 'SELECT 1;' 2>/dev/null; then exit 1; fi
if PGPASSFILE=/dev/null "$psql" -Xw -h 127.0.0.1 -p "$porta" -U arturo_app -d arturo_web -c 'SELECT 1' 2>/dev/null; then exit 1; fi
echo 'OK SCRAM, permissões, papéis, banco e credenciais exclusivos'

# A unidade e as chamadas ao systemd são locais ao teste.
bpg_bin=$bin
bpg_servico >"$tmp/$bpg_unidade"
XDG_RUNTIME_DIR="$tmp" systemd-analyze --user --recursive-errors=no verify "$tmp/$bpg_unidade"
systemctl() { printf '%s\n' "$*" >>"$tmp/chamadas"; }
(
    ss() { echo 'ocupada'; }
    if bpg_porta_livre; then exit 1; fi
    ss() { return 1; }
    if bpg_porta_livre; then exit 1; fi
)
if banco_preverificar; then exit 1; fi
banco_recuar
[[ ! -e $tmp/chamadas ]]
bpg_iniciado=1
bpg_proprio() { return 1; }
if banco_recuar; then exit 1; fi
[[ ! -e $tmp/chamadas ]]
bpg_proprio() { return 0; }
bpg_habilitado=1
banco_recuar
banco_recuar
[[ $(<"$tmp/chamadas") == $'disable arturo-web-pg.service\nstop arturo-web-pg.service' ]]
echo 'OK unidade e recuo restrito ao PostgreSQL recém-criado'

bpg_iniciado=1
cliente arturo_migrator arturo_web '
CREATE TABLE versions(version integer PRIMARY KEY);
INSERT INTO versions VALUES (1),(2);
CREATE TABLE accounts(id uuid DEFAULT gen_random_uuid() PRIMARY KEY, username text UNIQUE, salt text, digest text);
CREATE TABLE projects(owner_id uuid REFERENCES accounts(id), name text);'
amostra() { printf '%032d\n%0128d\n' 7 8; }
if amostra | banco_cadastrar 2>/dev/null; then exit 1; fi
cliente arturo_migrator arturo_web 'INSERT INTO versions VALUES (3);'
if { amostra; printf 'extra'; } | banco_cadastrar; then exit 1; fi
if printf 'texto\nformato-invalido\n' | banco_cadastrar; then exit 1; fi
amostra | banco_cadastrar
if amostra | banco_cadastrar 2>/dev/null; then exit 1; fi
[[ $(cliente arturo_migrator arturo_web 'SELECT username,name FROM accounts JOIN projects ON id=owner_id;') == 'aloirr|Meu projeto' ]]
if grep -Eq 'SCRAM-SHA-256[$]|postgresql://|[a-f0-9]{64}' "$tmp/log"; then exit 1; fi
echo 'OK cadastro único, formato, esquema, sigilo e preservação de conta'
