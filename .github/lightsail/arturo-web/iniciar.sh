#!/usr/bin/env bash
# Chamado somente pelas unidades. Nunca passe as URLs no comando.
set -euo pipefail
[[ $- != *x* && $# == 1 ]]
unset ARTURO_DATABASE_URL ARTURO_MIGRATION_URL ARTURO_ORIGIN NODE_OPTIONS NODE_PATH
case "$1" in
    migrar) papel=arturo_migrator ;;
    servir) papel=arturo_app ;;
    *) exit 2 ;;
esac
mapfile -t linhas < "${CREDENTIALS_DIRECTORY:?}/banco"
[[ ${#linhas[@]} == 1 && ${linhas[0]} =~ ^postgresql://$papel:[0-9a-f]{64}@127\.0\.0\.1:55411/arturo_web$ ]]
if [[ $1 == migrar ]]; then
    export ARTURO_MIGRATION_URL="${linhas[0]}"
    exec /opt/arturo-web/node apps/api/src/migrate.mjs
fi
export ARTURO_DATABASE_URL="${linhas[0]}" ARTURO_ORIGIN=https://arturo.macuxifdv.com.br PORT=3411
exec /opt/arturo-web/node apps/api/src/service.mjs
