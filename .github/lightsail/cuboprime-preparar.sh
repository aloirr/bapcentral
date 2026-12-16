#!/usr/bin/env bash
# Instala apenas o runtime do jogo. Nenhuma credencial sai do host.
set -euo pipefail
umask 077
[[ $EUID == 0 && $# == 0 && $(uname -m) == x86_64 ]]
runtime=/opt/cuboprime-runtime
dados=/var/lib/cuboprime
conta=cuboprime
exec 9>/run/lock/cuboprime-implantar.lock
flock -n 9
[[ ! -e /opt/cuboprime && ! -L /opt/cuboprime ]]
[[ $(systemctl show cuboprime.service -p LoadState --value) == not-found ]]
escutas=$(ss -H -ltn 'sport = :3286')
[[ -z $escutas ]]
for pasta in /opt /var/lib; do
  [[ $(realpath -e "$pasta") == "$pasta" && $(stat -c %u:%g:%a "$pasta") == 0:0:755 ]]
  (( $(df --output=avail -k "$pasta" | tail -n 1) > 524288 ))
done
(( $(awk '/^MemAvailable:/ { print $2 }' /proc/meminfo) > 393216 ))
echo 'e18f625c59096773a08eabc889e41a9b44a265478ca3ad36441b66f8216dde17  node.tar.xz' | sha256sum --check --status -
binario='33a44002e9325102d5c6b62ded489d780fa5de598991538bc3c83187718ce48f'
if [[ ! -e $runtime && ! -L $runtime ]]; then
  # Não assumir contas ou dados que já existiam antes desta preparação.
  [[ ! -e $dados && ! -L $dados ]]
  if getent passwd "$conta" >/dev/null || getent group "$conta" >/dev/null; then exit 1; fi
  tmp=$(mktemp -d /opt/.cubo.XXXXXXXX)
  trap 'rm -rf -- "$tmp"' EXIT
  tar --no-same-owner -xJf node.tar.xz -C "$tmp" --strip-components=1 \
    node-v24.24.0-linux-x64/bin/node node-v24.24.0-linux-x64/LICENSE
  echo "$binario  $tmp/bin/node" | sha256sum --check --status -
  openssl genpkey -algorithm EC -pkeyopt ec_paramgen_curve:P-256 -out "$tmp/migracao.pem"
  chmod 0600 "$tmp/migracao.pem"
  chmod 0755 "$tmp" "$tmp/bin" "$tmp/bin/node"
  chmod 0644 "$tmp/LICENSE"
  mv -T "$tmp" "$runtime"
  trap - EXIT
fi
for dir in "$runtime" "$runtime/bin"; do
  [[ ! -L $dir && $(stat -c %u:%g:%a "$dir") == 0:0:755 ]]
done
[[ -f $runtime/migracao.pem && ! -L $runtime/migracao.pem ]]
[[ $(stat -c %u:%g:%a:%h "$runtime/migracao.pem") == 0:0:600:1 ]]
echo "$binario  $runtime/bin/node" | sha256sum --check --status -
[[ $("$runtime/bin/node" --version) == v24.24.0 ]]
if ! getent passwd "$conta" >/dev/null; then
  useradd --system --user-group --no-create-home --home-dir "$dados" --shell /usr/sbin/nologin "$conta"
fi
[[ $(id -u "$conta") != 0 && $(id -Gn "$conta") == "$conta" ]]
[[ $(getent passwd "$conta" | cut -d: -f6-7) == "$dados:/usr/sbin/nologin" ]]
[[ $(passwd -S "$conta" | cut -d' ' -f2) == L ]]
if [[ ! -e $dados && ! -L $dados ]]; then
  mkdir -m 0700 "$dados"
  chown cuboprime:cuboprime "$dados"
fi
[[ ! -L $dados && $(stat -c %U:%G:%a "$dados") == cuboprime:cuboprime:700 ]]
primeiro=$(find "$dados" -mindepth 1 -print -quit)
[[ -z $primeiro ]]
# Diagnóstico sem expor configuração ou alterar o proxy compartilhado.
estado=$(systemctl show -p NeedDaemonReload --value bap-proxy.service)
case $estado in yes|no) echo "BAP proxy: NeedDaemonReload=$estado";; *) echo 'BAP proxy: estado inconclusivo';; esac
echo 'Cubo Prime preparado sem iniciar o serviço. Chave pública de migração (SPKI):'
openssl pkey -in "$runtime/migracao.pem" -pubout -outform DER | base64 -w0
echo
