#!/usr/bin/env bash
# Somente para as unidades transitórias com credenciais do systemd.
set -euo pipefail
[[ $- != *x* && $# == 1 ]]
unset ARTURO_INITIAL_USER ARTURO_INITIAL_EMAIL ARTURO_ORIGIN ARTURO_DATABASE_URL ARTURO_MIGRATION_URL
unset NODE_PATH NODE_OPTIONS ARTURO_MAIL_SOCKET
if [[ $1 == migrar ]]; then
    mapfile -t valor <"${CREDENTIALS_DIRECTORY:?}/recipient"
    [[ ${#valor[@]} == 1 && -n ${valor[0]} ]]
    export ARTURO_INITIAL_USER=aloirr ARTURO_INITIAL_EMAIL="${valor[0]}"
    exec /bin/bash /opt/arturo-web/iniciar.sh migrar
fi
[[ $1 == provar ]]
mapfile -t valor <"${CREDENTIALS_DIRECTORY:?}/banco"
[[ ${#valor[@]} == 1 && ${valor[0]} =~ ^postgresql://arturo_app:[0-9a-f]{64}@127\.0\.0\.1:55411/arturo_web$ ]]
export ARTURO_DATABASE_URL="${valor[0]}" ARTURO_ORIGIN=https://arturo.macuxifdv.com.br PORT=3412
exec /opt/arturo-web/node apps/api/src/service.mjs
