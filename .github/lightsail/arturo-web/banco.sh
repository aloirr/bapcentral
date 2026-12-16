#!/usr/bin/env bash
# Biblioteca do instalador. Nunca usa o cluster padrão, apt ou pg_ctlcluster.
# O chamador detém a trava, usa set -euo pipefail e cria /etc/arturo-web vazio (root 0700).
readonly bpg_nome=arturo-web-pg bpg_unidade=arturo-web-pg.service
readonly bpg_dados=/var/lib/arturo-web-pg bpg_socket=/run/arturo-web-pg
readonly bpg_arquivo=/etc/systemd/system/arturo-web-pg.service
readonly bpg_dist=/opt/arturo-web-pg16
bpg_ambiente=()
bpg_bin='' bpg_identidade='' bpg_iniciado=0 bpg_habilitado=0

bpg_porta_livre() {
    local escutas
    escutas=$(ss -H -lnt 'sport = :55411') && [[ -z $escutas ]]
}

bpg_livre() {
    local tipo item
    [[ $EUID == 0 && $- != *x* && -o pipefail ]] || return 1
    for item in "$bpg_dist" "$bpg_dados" "$bpg_socket" "$bpg_arquivo" "$bpg_arquivo.d" \
        /etc/systemd/system/multi-user.target.wants/arturo-web-pg.service \
        /etc/arturo-web/{servico,migracao}.url; do
        [[ ! -e $item && ! -L $item ]] || return 1
    done
    for tipo in passwd group; do
        if getent "$tipo" "$bpg_nome" >/dev/null; then return 1; else [[ $? == 2 ]] || return 1; fi
    done
    [[ $(systemctl show -p LoadState --value "$bpg_unidade") == not-found ]] || return 1
    bpg_porta_livre
}

# Dar preferência à instalação completa do sistema. Sem ela, a validação
# usa uma pasta descartável e não cria conta, serviço ou cluster.
banco_preverificar() {
    local versao pasta binario saida
    bpg_bin=''
    bpg_ambiente=()
    bpg_livre || return 1
    for versao in 17 16; do
        pasta=/usr/lib/postgresql/$versao/bin
        for binario in postgres initdb psql; do
            [[ -x $pasta/$binario ]] && saida=$("$pasta/$binario" -V) &&
                [[ $saida == "$binario (PostgreSQL) $versao."[0-9]* ]] || continue 2
        done
        bpg_bin=$pasta
        return 0
    done
    python3 -I "$DIR/postgresql.py" conferir || return 1
    bpg_bin="$bpg_dist/usr/lib/postgresql/16/bin"
    bpg_ambiente=("LD_LIBRARY_PATH=$bpg_dist/usr/lib/x86_64-linux-gnu")
}

bpg_executar() {
    local -a ambiente=()
    if [[ $1 == "$bpg_bin/"* ]]; then ambiente=("${bpg_ambiente[@]}"); fi
    runuser -u "$bpg_nome" -- /usr/bin/env -i PATH=/usr/bin:/bin LC_ALL=C "${ambiente[@]}" "$@"
}

bpg_configuracao() {
    cat <<'CONF'
listen_addresses = '127.0.0.1'
port = 55411
unix_socket_directories = '/run/arturo-web-pg'
unix_socket_permissions = 0700
password_encryption = 'scram-sha-256'
max_connections = 24
shared_buffers = '64MB'
jit = off
log_statement = 'none'
log_min_error_statement = 'panic'
log_parameter_max_length_on_error = 0
CONF
}

bpg_acesso() {
    cat <<'ACESSO'
local postgres,arturo_web all peer
host arturo_web arturo_app,arturo_migrator 127.0.0.1/32 scram-sha-256
ACESSO
}

bpg_servico() {
    cat <<UNIT
[Unit]
Description=PostgreSQL exclusivo do Arturo Web
Before=arturo-web.service

[Service]
Type=exec
User=$bpg_nome
Group=$bpg_nome
UMask=0077
RuntimeDirectory=$bpg_nome
RuntimeDirectoryMode=0700
UNIT
    if [[ ${#bpg_ambiente[@]} == 1 ]]; then printf 'Environment=%s\n' "${bpg_ambiente[0]}"; fi
    cat <<UNIT
ExecStart=$bpg_bin/postgres -D $bpg_dados
KillMode=mixed
KillSignal=SIGINT
TimeoutStopSec=90
Restart=on-failure
RestartSec=5
NoNewPrivileges=yes
PrivateTmp=yes
PrivateDevices=yes
ProtectSystem=strict
ReadWritePaths=$bpg_dados
ProtectHome=yes
ProtectKernelModules=yes
ProtectKernelTunables=yes
ProtectControlGroups=yes
RestrictAddressFamilies=AF_UNIX AF_INET
RestrictSUIDSGID=yes
CapabilityBoundingSet=
LimitCORE=0
MemoryMax=512M
TasksMax=64

[Install]
WantedBy=multi-user.target
UNIT
}

bpg_proprio() {
    local extensoes
    extensoes=$(systemctl show -p DropInPaths --value "$bpg_unidade") || return 1
    [[ -n $bpg_identidade && ! -L $bpg_arquivo && -z $extensoes &&
       $(stat -c '%d:%i' "$bpg_arquivo") == "$bpg_identidade" &&
       $(systemctl show -p FragmentPath --value "$bpg_unidade") == "$bpg_arquivo" ]] &&
        bpg_servico | cmp -s - "$bpg_arquivo"
}

banco_preparar() {
    # Repetir apenas as proteções mutáveis. Não refazer a sonda temporária.
    [[ -n $bpg_bin ]] && bpg_livre || return 1
    [[ -d /etc/arturo-web && ! -L /etc/arturo-web &&
       $(stat -c '%u:%g:%a' /etc/arturo-web) == 0:0:700 ]] || return 1
    if [[ $bpg_bin == "$bpg_dist/usr/lib/postgresql/16/bin" ]]; then
        python3 -I "$DIR/postgresql.py" instalar || return 1
    fi
    useradd --system --user-group --home-dir "$bpg_dados" --no-create-home \
        --shell /usr/sbin/nologin "$bpg_nome" || return 1
    mkdir -m 0700 "$bpg_dados" && chown "$bpg_nome:$bpg_nome" "$bpg_dados" || return 1
    bpg_executar "$bpg_bin/initdb" -D "$bpg_dados" --locale=C --encoding=UTF8 \
        --auth-local=peer --auth-host=scram-sha-256 --data-checksums >/dev/null || return 1
    bpg_configuracao | bpg_executar tee -a "$bpg_dados/postgresql.conf" >/dev/null || return 1
    bpg_acesso | bpg_executar tee "$bpg_dados/pg_hba.conf" >/dev/null || return 1
    (set -C; bpg_servico >"$bpg_arquivo") || return 1
    chmod 0644 "$bpg_arquivo" || return 1
    bpg_identidade=$(stat -c '%d:%i' "$bpg_arquivo") || return 1
    systemd-analyze verify "$bpg_arquivo" && systemctl daemon-reload && bpg_proprio
}

bpg_psql() {
    bpg_executar "$bpg_bin/psql" -X -w -qAt -v ON_ERROR_STOP=1 -h "$bpg_socket" \
        -p 55411 -U "$bpg_nome" "$@" 2>/dev/null
}

# Senhas independentes ficam apenas nos arquivos de root. O psql recebe por pipe
# somente os verificadores SCRAM. Nenhuma URL vai para argv ou ambiente.
bpg_papeis() {
    python3 -I - "$1" <<'PY'
import base64, hashlib, hmac, os, secrets, sys

def b64(value):
    return base64.b64encode(value).decode("ascii")

def credencial(nome, papel):
    senha = secrets.token_hex(32)
    salt = secrets.token_bytes(16)
    chave = hashlib.pbkdf2_hmac("sha256", senha.encode(), salt, 4096)
    cliente = hashlib.sha256(hmac.digest(chave, b"Client Key", "sha256")).digest()
    servidor = hmac.digest(chave, b"Server Key", "sha256")
    url = f"postgresql://{papel}:{senha}@127.0.0.1:55411/arturo_web"
    fd = os.open(os.path.join(sys.argv[1], nome + ".url"), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w") as f:
        f.write(url + "\n")
        f.flush()
        os.fsync(f.fileno())
    return f"SCRAM-SHA-256$4096:{b64(salt)}${b64(cliente)}:{b64(servidor)}"

app = credencial("servico", "arturo_app")
mig = credencial("migracao", "arturo_migrator")
print(f"""CREATE ROLE arturo_member NOLOGIN NOSUPERUSER NOBYPASSRLS;
CREATE ROLE arturo_app LOGIN NOINHERIT NOSUPERUSER NOBYPASSRLS PASSWORD '{app}';
GRANT arturo_member TO arturo_app;
CREATE ROLE arturo_migrator LOGIN NOSUPERUSER NOBYPASSRLS PASSWORD '{mig}';
CREATE DATABASE arturo_web OWNER arturo_migrator;
REVOKE ALL ON DATABASE arturo_web FROM PUBLIC;
GRANT CONNECT ON DATABASE arturo_web TO arturo_app;""")
PY
}

banco_iniciar() {
    local limite pid
    [[ $bpg_iniciado == 0 ]] && bpg_proprio && bpg_porta_livre || return 1
    bpg_iniciado=1
    systemctl start "$bpg_unidade" || return 1
    limite=$((SECONDS+30))
    until [[ $(bpg_psql -d postgres -c 'SHOW data_directory') == "$bpg_dados" ]]; do
        ((SECONDS < limite)) || return 1
        sleep 1
    done
    pid=$(systemctl show -p MainPID --value "$bpg_unidade") || return 1
    [[ $pid =~ ^[1-9][0-9]*$ && $pid == "$(head -n 1 "$bpg_dados/postmaster.pid")" ]] || return 1
    bpg_papeis /etc/arturo-web | bpg_psql -d postgres >/dev/null
}

# A entrada é produzida localmente pelo verificador de login. Jamais aceita SQL.
banco_cadastrar() {
    local sal resumo
    [[ $- != *x* && $bpg_iniciado == 1 ]] && bpg_proprio || return 1
    IFS= read -r -n 33 sal && IFS= read -r -n 129 resumo || return 1
    if IFS= read -r -n 1 _; then return 1; fi
    [[ $sal =~ ^[0-9a-f]{32}$ && $resumo =~ ^[0-9a-f]{128}$ ]] || return 1
    bpg_psql -d arturo_web >/dev/null <<SQL
BEGIN;
SET LOCAL ROLE arturo_migrator;
SET LOCAL lock_timeout = '5s';
LOCK TABLE accounts, projects IN ACCESS EXCLUSIVE MODE;
DO \$\$
BEGIN
    IF current_database() <> 'arturo_web' OR current_user <> 'arturo_migrator'
       OR (SELECT array_agg(version ORDER BY version) FROM versions) IS DISTINCT FROM ARRAY[1,2,3]
       OR EXISTS (SELECT FROM accounts) OR EXISTS (SELECT FROM projects)
    THEN RAISE EXCEPTION 'Banco divergente ou ocupado'; END IF;
END \$\$;
WITH nova AS (
    INSERT INTO accounts(username,salt,digest) VALUES ('aloirr','$sal','$resumo') RETURNING id
) INSERT INTO projects(owner_id,name) SELECT id,'Meu projeto' FROM nova;
COMMIT;
SQL
}

banco_habilitar() {
    [[ $bpg_iniciado == 1 ]] && bpg_proprio && systemctl is-active --quiet "$bpg_unidade" || return 1
    bpg_habilitado=1
    systemctl enable "$bpg_unidade" && systemctl is-enabled --quiet "$bpg_unidade"
}

# Em recuo, conservar cluster, credenciais e conta para conferência do operador.
banco_recuar() {
    local rc=0
    [[ $bpg_iniciado == 1 ]] || return 0
    bpg_proprio || return 1
    if [[ $bpg_habilitado == 1 ]]; then
        systemctl disable "$bpg_unidade" && bpg_habilitado=0 || rc=1
    fi
    systemctl stop "$bpg_unidade" || rc=1
    if ((rc == 0)); then bpg_iniciado=0; fi
    return "$rc"
}
