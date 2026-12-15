#!/usr/bin/env bash
# Sem acesso ao sistema de serviços da máquina. Usa só temporários e dublês.
# shellcheck source-path=SCRIPTDIR
set -euo pipefail
umask 077
[[ $EUID != 0 ]]
cd "$(dirname "$0")"
# shellcheck source=servico.sh
source ./servico.sh
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
web_unidade servir >"$tmp/arturo-web.service"
web_unidade migrar >"$tmp/arturo-web-migrar.service"
XDG_RUNTIME_DIR="$tmp" systemd-analyze --user --recursive-errors=no verify \
    "$tmp/arturo-web.service" "$tmp/arturo-web-migrar.service"
grep -qx 'User=arturo-web' "$tmp/arturo-web.service"
grep -qx 'User=arturo-migrator' "$tmp/arturo-web-migrar.service"
grep -qx 'LoadCredential=banco:/etc/arturo-web/servico.url' "$tmp/arturo-web.service"
grep -qx 'LoadCredential=banco:/etc/arturo-web/migracao.url' "$tmp/arturo-web-migrar.service"
for unidade in "$tmp"/*.service; do
    grep -qx 'Requires=arturo-web-pg.service' "$unidade"
    grep -qx 'ProtectSystem=strict' "$unidade"
    grep -qx 'IPAddressDeny=any' "$unidade"
    grep -qx 'NoNewPrivileges=yes' "$unidade"
done
echo 'OK unidades separadas, execução sem privilégios e dependências'

# A validação de credenciais deve falhar antes da chamada ao Node.
export CREDENTIALS_DIRECTORY="$tmp"
for invalido in 'postgresql://arturo_app:curta@127.0.0.1:55411/arturo_web' \
    "postgresql://arturo_migrator:$(openssl rand -hex 32)@127.0.0.1:55411/arturo_web" \
    "postgresql://arturo_app:$(openssl rand -hex 32)@127.0.0.1:5432/outro"; do
    printf '%s\n' "$invalido" >"$tmp/banco"
    rc=0
    bash iniciar.sh servir >"$tmp/log" 2>&1 || rc=$?
    [[ $rc == 1 && ! -s $tmp/log ]]
done
echo 'OK credencial trocada, destino incorreto e papel indevido recusados'

systemctl() { echo "$*" >>"$tmp/chamadas"; }
web_recuar
[[ ! -e $tmp/chamadas ]]
web_iniciado=1
web_proprio() { return 1; }
if web_recuar; then exit 1; fi
[[ ! -e $tmp/chamadas ]]
web_proprio() { [[ $1 == servir ]]; }
web_habilitado=1
web_recuar
[[ $(<"$tmp/chamadas") == $'disable arturo-web.service\nstop arturo-web.service' ]]
echo 'OK recuo restrito à unidade do Arturo desta operação'
