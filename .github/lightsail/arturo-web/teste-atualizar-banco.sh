#!/usr/bin/env bash
# Ensaio opcional sem root, internet ou systemd. Exige as duas entregas
# públicas e um PostgreSQL 16.16 descartável, nunca um servidor existente.
# shellcheck source-path=SCRIPTDIR
set -euo pipefail
umask 077
[[ $EUID != 0 && $- != *x* && $# == 0 ]]
unset PGPASSWORD PGSERVICE PGSERVICEFILE PGOPTIONS PGDATABASE PGUSER PGPASSFILE
unset NODE_OPTIONS NODE_PATH ARTURO_INITIAL_USER ARTURO_INITIAL_EMAIL ARTURO_DATABASE_URL ARTURO_MIGRATION_URL
cd "$(dirname "$0")"
bin=${ARTURO_PGBIN:-/usr/lib/postgresql/16/bin}
psql=${ARTURO_PSQL:-$bin/psql}
[[ $bin == /* && $psql == /* && -x $psql && -x $bin/pg_ctl ]]
tmp=$(mktemp -d /tmp/arturo-0100.XXXXXXXX)
encerrar() {
    if [[ -n ${pid:-} ]]; then kill "$pid" 2>/dev/null || :; wait "$pid" || :; fi
    if [[ -s $tmp/db/postmaster.pid ]]; then "$bin/pg_ctl" -D "$tmp/db" -m fast -w stop >/dev/null; fi
    rm -rf -- "$tmp"
}
trap encerrar EXIT
python3 -I - "$tmp" <<'PY'
import os, runpy, sys
from pathlib import Path
api = runpy.run_path("entrega.py")
for nome, pacote in (("ARTURO_ENTREGA", api["original"]()), ("ARTURO_ENTREGA_DESTINO", api["ATUALIZACAO"])):
    origem = Path(os.environ[nome]).resolve(strict=True)
    local = Path(sys.argv[1]) / pacote.versao
    pasta = local / "entrega"
    pasta.mkdir(parents=True)
    for n in pacote.limites:
        (pasta / n).write_bytes((origem / n).read_bytes())
    (pasta / "chave").write_bytes(pacote.chave)
    (pasta / "issue").write_bytes(pacote.issue)
    os.chdir(local)
    api["extrair"](pacote)
    if not pacote.email:
        api["conferir_070"](local / "validado", pasta)
PY
# shellcheck source=banco.sh
source ./banco.sh
porta_livre() {
    python3 -I -c 'import socket; s=socket.socket(); s.bind(("127.0.0.1",0)); print(s.getsockname()[1])'
}
porta=$(porta_livre)
usuario=$(id -un)
[[ $usuario =~ ^[a-z_][a-z0-9_-]*$ ]]
"$bin/initdb" -D "$tmp/db" --locale=C --encoding=UTF8 --auth-local=peer \
    --auth-host=scram-sha-256 --data-checksums >/dev/null
bpg_configuracao >>"$tmp/db/postgresql.conf"
bpg_acesso >"$tmp/db/pg_hba.conf"
"$bin/pg_ctl" -D "$tmp/db" -l "$tmp/log" -o "-p $porta -k '$tmp'" -w start >/dev/null
bpg_psql() { "$psql" -X -w -qAt -v ON_ERROR_STOP=1 -h "$tmp" -p "$porta" "$@"; }
bpg_papeis "$tmp" | bpg_psql -d postgres
sed -e "s|/var/lib/arturo-web-pg|$tmp/db|g" -e "s|'55411'|'$porta'|g" \
    -e "s|'arturo-web-pg'|'$usuario'|g" atualizar-banco.sh >"$tmp/banco-teste.sh"
# shellcheck source=atualizar-banco.sh
source "$tmp/banco-teste.sh"
url() { sed "s/:55411\\//:$porta\\//" "$tmp/$1.url"; }
migrar() {
    local conexao
    conexao=$(url migracao)
    ARTURO_MIGRATION_URL="$conexao" node "$tmp/$1/validado/apps/api/src/migrate.mjs"
}
migrar 0.7.0
bpg_proprio() { [[ -s $tmp/db/postmaster.pid ]]; }
bpg_iniciado=1
printf '%032d\n%0128d\n' 7 8 | banco_cadastrar
bpg_psql -d arturo_web <<'SQL'
INSERT INTO sessions SELECT 'antiga',id,now()+interval '1 hour' FROM accounts;
INSERT INTO linked_accounts(owner_id,provider,label) SELECT id,'teste','local' FROM accounts;
INSERT INTO maestro SELECT id,'{}'::jsonb FROM accounts;
INSERT INTO tasks(owner_id,id,project_id,payload) SELECT owner_id,gen_random_uuid(),id,'{}' FROM projects;
INSERT INTO notebooks SELECT owner_id,id,'Anotação anterior',7 FROM projects;
INSERT INTO runs(owner_id,project_id,id,payload) SELECT owner_id,id,gen_random_uuid(),'{}' FROM projects;
SQL
banco_origem
limite=$((2147483648 + 3 * 100000000 + 1073741824))
margem_disponivel "$limite" 100000000 1073741824
if margem_disponivel "$((limite-1))" 100000000 1073741824; then exit 1; fi
if margem_disponivel 9999999999 x 1333; then exit 1; fi
# A máquina descartável pode ter menos que a reserva de produção.
df() { printf 'Avail\n9999999999\n'; }
banco_espaco "$tmp/db"
unset -f df
bpg_psql -d arturo_web -c "INSERT INTO accounts(username,salt,digest) VALUES ('outra','x','x')"
if esquema_anterior; then exit 1; fi
bpg_psql -d arturo_web -c "DELETE FROM accounts WHERE username='outra'"
banco_copiar
[[ $(bpg_psql -d arturo_web -c 'SELECT count(*) FROM sessions') == 1 ]]
if ARTURO_INITIAL_EMAIL=teste@example.invalid ARTURO_INITIAL_USER=outra migrar 0.10.0 2>/dev/null; then exit 1; fi
esquema_anterior
ARTURO_INITIAL_EMAIL=teste@example.invalid ARTURO_INITIAL_USER=aloirr migrar 0.10.0
banco_migrado
echo 'OK cópia do banco 16.16, migração assinada, vínculo único, sessões e conservação das sete tabelas'
porta_web=$(porta_livre)
ARTURO_DATABASE_URL=$(url servico) ARTURO_ORIGIN=https://arturo.macuxifdv.com.br PORT=$porta_web \
    node "$tmp/0.10.0/validado/apps/api/src/service.mjs" >"$tmp/web" 2>&1 &
pid=$!
python3 -I - "$porta_web" <<'PY'
import runpy, sys, time, socket
from unittest.mock import patch
port = int(sys.argv[1])
for _ in range(100):
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=0.2):
            break
    except OSError:
        time.sleep(0.1)
else:
    raise SystemExit("Arturo não iniciou no ensaio")
api = runpy.run_path("sonda.py")
import http.client
real = http.client.HTTPConnection
def local(host, p, timeout):
    assert host == "127.0.0.1" and p == 3412
    return real(host, port, timeout=timeout)
with patch.object(http.client, "HTTPConnection", local):
    api["sondar"]("candidato", "teste@example.invalid")
PY
kill "$pid"
wait "$pid" || [[ $? == 143 ]]
pid=''
banco_migrado
echo 'OK aplicação assinada com PostgreSQL real, primeiro acesso em loopback, sem cookie e sem ativação'
bpg_psql -d arturo_web -c 'UPDATE notebooks SET revision=8'
if conferir_dados; then exit 1; fi
original=$origem_oid
origem_oid=0
if banco_restaurar; then exit 1; fi
origem_oid=$original
banco_restaurar
[[ $(oid_web) == "$original" ]]
[[ $(bpg_psql -d arturo_web -c 'SELECT revision FROM notebooks') == 7 ]]
[[ $(bpg_psql -d postgres -c "SELECT datallowconn FROM pg_database WHERE datname='arturo_web_falha_0100'") == f ]]
echo 'OK alteração detectada, recuo por OID, sessões antigas revogadas e cópia em quarentena'
