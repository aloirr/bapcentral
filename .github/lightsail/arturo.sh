#!/usr/bin/env bash
# Executado como ubuntu. Nunca executa o instalador incluído no pacote.
set -euo pipefail
umask 077
test "$(id -un)" = ubuntu
hostname -I | tr ' ' '\n' | grep -Fxq 172.26.8.210
test -d /opt/bap/atual
test -d /opt/arturo/current
exec 8>>"$HOME/.bap-migracao.lock"
flock -n 8
awk '/^MemAvailable:/{ok=($2>=1572864)} END{exit !ok}' /proc/meminfo
unidade=arturo-hml-bbad725
if getent passwd "$unidade" >/dev/null; then exit 1; fi
servicos=(arturo.service bap-central.service bap-catalogo.service bap-placas.service bap-proxy.service bap-visitas.timer)
saude() {
  local nome porta
  for nome in "${servicos[@]}"; do
    systemctl is-active --quiet "$nome" || return 1
  done
  for porta in 8101/saude 8102/saude 8103/saude 3401/health; do
    [[ $(curl --noproxy '*' --max-time 5 -s -o /dev/null -w '%{http_code}' "http://127.0.0.1:$porta") == 200 ]] || return 1
  done
  systemctl show -p Id -p MainPID -p ActiveState -p NRestarts -p InvocationID "${servicos[@]}"
}
antes=$(saude)
test -n "$antes"
conferir() {
  local rc=$? depois
  if ! depois=$(saude) || [[ "$antes" != "$depois" ]]; then
    echo 'Falha na conferência dos serviços existentes.' >&2
    exit 1
  fi
  echo 'Saúde e identidade dos serviços anteriores preservadas.'
  if ((rc == 0)); then
    echo 'Homologação privada do Arturo concluída. Identidade simulada, primeiro acesso e retorno validados.'
  fi
  exit "$rc"
}
trap conferir EXIT
trap 'exit 1' HUP INT TERM

# A unidade transitória é a própria reversão. Mesmo sem SSH, o systemd limita
# o tempo e descarta o usuário, o /tmp privativo, o banco e a rede do ensaio.
sudo -n systemd-run --quiet --wait --collect --pipe --unit="$unidade" \
  -p DynamicUser=yes -p PrivateNetwork=yes -p TemporaryFileSystem=/tmp:rw,size=128M,mode=1777,nosuid,nodev -p ProtectSystem=strict \
  -p ProtectHome=yes -p PrivateDevices=yes -p NoNewPrivileges=yes -p UMask=0077 \
  -p MemoryMax=1G -p MemorySwapMax=0 -p CPUQuota=70% -p TasksMax=64 \
  -p RuntimeMaxSec=120 -p TimeoutStopSec=10 -p LimitCORE=0 \
  -p CapabilityBoundingSet= -p 'RestrictAddressFamilies=AF_INET AF_INET6' \
  -p 'InaccessiblePaths=-/var/lib/bap -/var/lib/arturo -/opt/bap -/opt/arturo/current -/run -/var/tmp' \
  /bin/bash -euo pipefail -c '
    cd /tmp
    echo "a7ec1b37e6ff9d187e4198c5b6df9a4eb1c74dd31804fb3bac55cc4ceca1ac01  /opt/arturo/node/bin/node" | sha256sum --quiet -c -
    head -c 9867252 > pacote
    echo "5af62699a4ed74af5487243a08acd5f3809f660f44b1d51cf33580fe56040413  pacote" | sha256sum --quiet -c -
    tar --no-same-owner --no-same-permissions -xzf pacote
    cd arturo-homologacao
    sha256sum --quiet -c SHA256SUMS
    "/opt/arturo/node/bin/node" --liftoff-only apps/api/src/homologar.mjs >resultado 2>&1
    grep -Fq "ARTURO HOMOLOGAÇÃO OK." resultado
  ' >/dev/null 2>&1 || { echo 'Falha na unidade temporária do Arturo.' >&2; exit 1; }
