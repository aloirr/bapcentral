#!/usr/bin/env bash
# Primeira implantação interna. Nunca modifica o banco, o proxy ou os serviços BAP.
set -euo pipefail
umask 077
[[ $EUID == 0 && $# == 0 ]]
app=/opt/cuboprime
dados=/var/lib/cuboprime
unidade=/etc/systemd/system/cuboprime.service
exec 9>/run/lock/cuboprime-implantar.lock
flock -n 9
[[ ! -e $app && ! -L $app && ! -e $unidade && ! -L $unidade ]]
[[ $(systemctl show cuboprime.service -p LoadState --value) == not-found ]]
[[ $(id -u cuboprime) != 0 && $(id -Gn cuboprime) == cuboprime ]]
[[ $(realpath -e "$dados") == "$dados" && $(stat -c %U:%G:%a "$dados") == cuboprime:cuboprime:700 ]]
db="$dados/salas.sqlite"
[[ -s $db && -f $db && ! -L $db && $(stat -c %U:%G:%a "$db") == cuboprime:cuboprime:600 ]]
echo "33a44002e9325102d5c6b62ded489d780fa5de598991538bc3c83187718ce48f  /opt/cuboprime-runtime/bin/node" | sha256sum --check --status -
[[ $(/opt/cuboprime-runtime/bin/node -p 'process.versions.node.split(".")[0]') == 24 ]]
escutas=$(ss -H -ltn 'sport = :3286')
[[ -z $escutas ]]
bash cuboprime.sh conferir cuboprime-vm.tar.gz
criado=0 servico=0
recuar() {
  local rc=$?
  trap - EXIT
  if (( servico )); then
    systemctl disable --now cuboprime.service || exit 1
    rm -f -- "$unidade"
    systemctl daemon-reload
  fi
  if (( criado )); then rm -rf -- "$app"; fi
  exit "$rc"
}
trap recuar EXIT
trap 'exit 1' HUP INT TERM
mkdir -m 0755 "$app"
criado=1
tar -xzf cuboprime-vm.tar.gz -C "$app" --no-same-owner --no-same-permissions
chown -R root:cuboprime "$app"
chmod -R u=rwX,g=rX,o= "$app"
install -m 0644 cuboprime.service "$unidade"
servico=1
systemctl daemon-reload
systemctl start cuboprime.service
url=http://127.0.0.1:3286
consulta() { curl --disable --noproxy '*' -fsS --max-time 5 "$url$1"; }
for tentativa in {1..15}; do
  if consulta /healthz >/dev/null 2>&1; then break; fi
  sleep 1
done
systemctl is-active --quiet cuboprime.service
pid=$(systemctl show cuboprime.service -p MainPID --value)
escutas=$(ss -H -ltnp 'sport = :3286')
[[ $pid -gt 1 && $escutas != *$'\n'* && $escutas == *'127.0.0.1:3286 '* && $escutas == *"pid=$pid,"* ]]
consulta /healthz >/dev/null
consulta /online/version.json | grep '"build"' >/dev/null
consulta / | grep 'Cubo-Prime-1.0.4.apk' >/dev/null
[[ $(consulta /android/Cubo-Prime-1.0.4.apk | sha256sum) == 'e59f2da0e931853217679a965d60d6ed930f0b703eb7a7390419cadd959c8db3  -' ]]
systemctl enable cuboprime.service
trap - EXIT HUP INT TERM
echo 'Cubo Prime disponível apenas em 127.0.0.1:3286. Conferir a migração antes do corte.'
