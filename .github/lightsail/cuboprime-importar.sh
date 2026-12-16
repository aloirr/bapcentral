#!/usr/bin/env bash
# A VM obtém as salas diretamente da origem. O executor só transporta código.
set -euo pipefail
umask 077
[[ $EUID == 0 && $# == 0 ]]
runtime=/opt/cuboprime-runtime
dados=/var/lib/cuboprime
exec 9>/run/lock/cuboprime-implantar.lock
flock -n 9
[[ ! -e /opt/cuboprime && ! -L /opt/cuboprime ]]
[[ $(systemctl show cuboprime.service -p LoadState --value) == not-found ]]
[[ $(id -u cuboprime) != 0 && $(id -Gn cuboprime) == cuboprime ]]
[[ $(getent passwd cuboprime | cut -d: -f6-7) == "$dados:/usr/sbin/nologin" ]]
[[ $(passwd -S cuboprime | cut -d" " -f2) == L ]]
[[ $(realpath -e "$dados") == "$dados" && $(stat -c %U:%G:%a "$dados") == cuboprime:cuboprime:700 ]]
primeiro=$(find "$dados" -mindepth 1 -print -quit)
[[ -z $primeiro ]]
[[ -f $runtime/migracao.pem && ! -L $runtime/migracao.pem ]]
[[ $(stat -c %u:%g:%a:%h "$runtime/migracao.pem") == 0:0:600:1 ]]
for dir in "$runtime" "$runtime/bin"; do
  [[ ! -L $dir && $(stat -c %u:%g:%a "$dir") == 0:0:755 ]]
done
echo "33a44002e9325102d5c6b62ded489d780fa5de598991538bc3c83187718ce48f  $runtime/bin/node" | sha256sum --check --status -
bash cuboprime.sh conferir cuboprime-vm.tar.gz
tmp=$(mktemp -d /opt/.cubo-migracao.XXXXXXXX)
recepcao=''
limpar() {
  local rc=$?
  if [[ -n $recepcao ]]; then
    runuser -u cuboprime -- rm -rf -- "$recepcao" || rc=1
  fi
  rm -rf -- "$tmp" || rc=1
  exit "$rc"
}
trap limpar EXIT
trap 'exit 1' HUP INT TERM
tar -xzf cuboprime-vm.tar.gz --no-same-owner --no-same-permissions -C "$tmp" \
 ./servidor/importar.mjs ./Cubo-Prime/drizzle/0000_overrated_shaman.sql
install -m 0640 cuboprime-salas.mjs "$tmp/"
chown -R root:cuboprime "$tmp"
chmod -R u=rwX,g=rX,o= "$tmp"
cd "$tmp"
recepcao=$(runuser -u cuboprime -- mktemp -d "$dados/.transferir.XXXXXXXX")
timeout 70 runuser -u cuboprime -- env -i HOME="$dados" PATH=/usr/bin:/bin \
 "$runtime/bin/node" "$tmp/cuboprime-salas.mjs" "$tmp/servidor/importar.mjs" "$recepcao" < "$runtime/migracao.pem"
[[ $(stat -c %U:%G:%a "$dados/salas.sqlite") == cuboprime:cuboprime:600 ]]
rm -- "$runtime/migracao.pem"
