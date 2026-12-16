#!/usr/bin/env bash
# Biblioteca para o cluster exclusivo já instalado. Não cria papéis, não troca
# senhas, nunca remove bancos. Somente o nome arturo_web admite conexões no HBA.
origem_oid='' copia_oid='' dados_070='' banco_tocado=0

oid_web() {
    bpg_psql -d postgres -c "SELECT oid FROM pg_database
        WHERE datname='arturo_web' AND datdba='arturo_migrator'::regrole"
}

banco_origem() {
    local estado
    origem_oid=$(oid_web)
    [[ $origem_oid =~ ^[1-9][0-9]*$ ]]
    estado=$(bpg_psql -d postgres <<'SQL'
SELECT current_user='arturo-web-pg' AND current_setting('server_version_num')='160016'
 AND current_setting('data_checksums')='on' AND current_setting('port')='55411'
 AND current_setting('data_directory')='/var/lib/arturo-web-pg'
 AND (SELECT datallowconn AND NOT datistemplate FROM pg_database WHERE datname='arturo_web')
 AND NOT EXISTS (SELECT FROM pg_tablespace WHERE spcname NOT IN ('pg_default','pg_global'))
 AND NOT EXISTS (SELECT FROM pg_database WHERE datname NOT IN
    ('postgres','template0','template1','arturo_web'))
 AND NOT EXISTS (SELECT FROM pg_roles WHERE rolname IN ('arturo_migrator','arturo_member','arturo_app')
    AND (rolsuper OR rolbypassrls OR rolreplication OR rolcreatedb OR rolcreaterole));
SQL
    )
    [[ $estado == t ]]
    esquema_anterior
}

# O original e a cópia coexistem. Reservar mais duas vezes o tamanho do
# banco para WAL e temporários, além da meta de WAL e dos 2 GiB do BAP.
margem_disponivel() {
    local livre=$1 tamanho=$2 wal=$3
    [[ $livre =~ ^[1-9][0-9]{0,16}$ && $tamanho =~ ^[1-9][0-9]{0,16}$ && $wal =~ ^[1-9][0-9]{0,16}$ ]] &&
        ((livre >= 2147483648 + 3 * tamanho + wal))
}

banco_espaco() {
    local dados=$1 livre tamanho wal
    [[ ! -L $dados && ! -L $dados/pg_wal &&
       $(stat -c %d "$dados") == "$(stat -c %d "$dados/pg_wal")" ]]
    livre=$(df --output=avail -B1 -- "$dados" | awk 'NR==2{print $1}')
    tamanho=$(bpg_psql -d postgres -c "SELECT pg_database_size('arturo_web')")
    wal=$(bpg_psql -d postgres -c "SELECT pg_size_bytes(current_setting('max_wal_size'))")
    margem_disponivel "$livre" "$tamanho" "$wal"
}

esquema_anterior() {
    local ok
    ok=$(bpg_psql -d arturo_web <<'SQL'
SELECT (SELECT array_agg(version ORDER BY version) FROM versions)=ARRAY[1,2,3]
 AND (SELECT count(*)=1 AND bool_and(username='aloirr') FROM accounts)
 AND has_database_privilege('arturo_app',current_database(),'connect')
 AND NOT has_database_privilege('arturo_app',current_database(),'create');
SQL
    ) && [[ $ok == t ]]
}

# Comparar o conteúdo, não apenas a quantidade de registros. Nenhuma linha
# de negócio sai do pipe. A migração revoga as sessões e acrescenta colunas.
assinatura_dados() {
    bpg_psql -d arturo_web <<'SQL' | sha256sum | cut -d' ' -f1
BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY;
SET LOCAL TIME ZONE 'UTC';
SELECT 'conta',row_to_json(t) FROM (SELECT id,username,salt,digest,created_at FROM accounts) t;
SELECT 'projeto',row_to_json(t) FROM projects t ORDER BY row_to_json(t)::text COLLATE "C";
SELECT 'tarefa',row_to_json(t) FROM tasks t ORDER BY row_to_json(t)::text COLLATE "C";
SELECT 'vinculo',row_to_json(t) FROM linked_accounts t ORDER BY row_to_json(t)::text COLLATE "C";
SELECT 'maestro',row_to_json(t) FROM maestro t ORDER BY row_to_json(t)::text COLLATE "C";
SELECT 'caderno',row_to_json(t) FROM notebooks t ORDER BY row_to_json(t)::text COLLATE "C";
SELECT 'execucao',row_to_json(t) FROM runs t ORDER BY row_to_json(t)::text COLLATE "C";
COMMIT;
SQL
}

banco_copiar() {
    local livre
    [[ $(oid_web) == "$origem_oid" ]]
    esquema_anterior
    dados_070=$(assinatura_dados)
    [[ $dados_070 =~ ^[0-9a-f]{64}$ ]]
    banco_tocado=1
    bpg_psql -d postgres -c 'ALTER DATABASE arturo_web ALLOW_CONNECTIONS false'
    livre=$(bpg_psql -d postgres -c "SELECT count(*) FROM pg_stat_activity WHERE datname='arturo_web'")
    [[ $livre == 0 ]]
    # O servidor copia todos os objetos e ACLs de esquema do modelo congelado.
    # A ACL do próprio banco precisa ser aplicada explicitamente antes de abrir.
    bpg_psql -d postgres <<'SQL'
CREATE DATABASE arturo_web_nova_0100 WITH TEMPLATE arturo_web OWNER arturo_migrator ALLOW_CONNECTIONS false;
REVOKE ALL ON DATABASE arturo_web_nova_0100 FROM PUBLIC;
GRANT CONNECT ON DATABASE arturo_web_nova_0100 TO arturo_app;
SQL
    copia_oid=$(bpg_psql -d postgres -c "SELECT oid FROM pg_database WHERE datname='arturo_web_nova_0100'")
    [[ $copia_oid =~ ^[1-9][0-9]*$ && $copia_oid != "$origem_oid" ]]
    bpg_psql -d postgres <<'SQL'
BEGIN;
ALTER DATABASE arturo_web RENAME TO arturo_web_anterior_070;
ALTER DATABASE arturo_web_nova_0100 RENAME TO arturo_web;
ALTER DATABASE arturo_web ALLOW_CONNECTIONS true;
COMMIT;
SQL
    [[ $(oid_web) == "$copia_oid" ]]
    esquema_anterior
    conferir_dados
}

conferir_dados() {
    local agora
    agora=$(assinatura_dados) && [[ -n $agora && $agora == "$dados_070" ]]
}

banco_migrado() {
    local ok
    [[ $(oid_web) == "$copia_oid" ]]
    conferir_dados
    ok=$(bpg_psql -d arturo_web <<'SQL'
SELECT (SELECT array_agg(version ORDER BY version) FROM versions)=ARRAY[1,2,3,4]
 AND (SELECT count(*)=1 AND bool_and(username='aloirr' AND is_admin AND email IS NOT NULL
     AND confirmed_at IS NULL AND failures=0 AND locked_until IS NULL) FROM accounts)
 AND (SELECT count(*)=1 AND bool_and(event='provisioned') FROM security_events)
 AND NOT EXISTS (SELECT FROM sessions) AND NOT EXISTS (SELECT FROM activations)
 AND NOT has_column_privilege('arturo_app','accounts','is_admin','UPDATE')
 AND NOT has_column_privilege('arturo_app','accounts','email','UPDATE');
SQL
    )
    [[ $ok == t ]]
}

# Acionado somente com os dois servidores web parados, antes da abertura.
# Resolver por OID mesmo se o shell receber TERM logo após o COMMIT de troca.
banco_restaurar() {
    local atual antiga
    ((banco_tocado)) || return 0
    atual=$(oid_web) || return 1
    if [[ $atual != "$origem_oid" ]]; then
        [[ -n $copia_oid && $atual == "$copia_oid" ]] || return 1
        antiga=$(bpg_psql -d postgres -c "SELECT oid FROM pg_database
            WHERE datname='arturo_web_anterior_070' AND NOT datallowconn") || return 1
        [[ $antiga == "$origem_oid" ]] || return 1
        bpg_psql -d postgres -c 'ALTER DATABASE arturo_web ALLOW_CONNECTIONS false' || return 1
        bpg_psql -d postgres <<'SQL' || return 1
BEGIN;
ALTER DATABASE arturo_web RENAME TO arturo_web_falha_0100;
ALTER DATABASE arturo_web_anterior_070 RENAME TO arturo_web;
COMMIT;
SQL
    fi
    [[ $(oid_web) == "$origem_oid" ]] || return 1
    bpg_psql -d postgres -c 'ALTER DATABASE arturo_web ALLOW_CONNECTIONS true' || return 1
    esquema_anterior && conferir_dados || return 1
    bpg_psql -d arturo_web -c 'DELETE FROM sessions' || return 1
    [[ $(bpg_psql -d arturo_web -c 'SELECT count(*) FROM sessions') == 0 ]]
}
