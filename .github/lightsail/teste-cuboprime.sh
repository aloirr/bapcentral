#!/usr/bin/env bash
# Ensaio descartável da primeira instalação. Não usa sudo, rede, serviços ou dados reais.
set -euo pipefail
cd "$(dirname "$0")"
umask 077
pacote=$(realpath "${CUBO_PACOTE:?Informe o pacote local assinado}")
bash cuboprime.sh conferir "$pacote"
p=$(mktemp -d)
trap 'rm -rf -- "$p"' EXIT
cp cuboprime.sh cuboprime.service "$p/"
sed 's/^versao=1.0.4$/versao=1.0.5/' cuboprime.sh >"$p/adulterado"
if bash "$p/adulterado" conferir "$pacote" >/dev/null 2>&1; then exit 1; fi
cp "$pacote" "$p/cuboprime-vm.tar.gz"
printf 'false' | dd of="$p/cuboprime-vm.tar.gz" conv=notrunc status=none
if bash cuboprime.sh conferir "$p/cuboprime-vm.tar.gz" >/dev/null 2>&1; then exit 1; fi
cp "$pacote" "$p/cuboprime-vm.tar.gz"
# Substituir somente os caminhos absolutos e os pré-requisitos de sistema.
# shellcheck disable=SC2016
sed -e 's/\$EUID == 0/1 == 1/' -e 's|^app=.*|app=$p/app|' -e 's|^dados=.*|dados=$p/dados|' \
    -e 's|^unidade=.*|unidade=$p/cuboprime-test.service|' \
    -e 's|/run/lock/|"$p"/|' -e 's|/opt/cuboprime-runtime/bin/node|node|' -e '/^echo "33a44002/d' cuboprime-instalar.sh >"$p/teste"
cd "$p"
export p
mkdir dados
echo preservado >dados/salas.sqlite
id() { if [[ $1 == -u ]]; then echo 986; else echo cuboprime; fi; }
stat() {
  if [[ $2 == '%U:%G:%a' ]]; then
    if [[ -d $3 ]]; then echo cuboprime:cuboprime:700; else echo cuboprime:cuboprime:600; fi
  else command stat "$@"; fi
}
chown() { [[ $3 == "$p/app" ]]; }
ss() {
  if [[ $2 == -ltnp ]]; then echo 'LISTEN 0 511 127.0.0.1:3286 users:(("node",pid=42,fd=20))'
  elif [[ $caso == ocupado ]]; then echo ocupado; fi
}
systemctl() {
  echo "$*" >>"$p/registro"
  [[ $* == *cuboprime.service* || $1 == daemon-reload ]] || return 1
  if [[ $* == *LoadState* ]]; then echo not-found; fi
  if [[ $* == *MainPID* ]]; then echo 42; fi
  if [[ $1 == start && $caso == inicio ]]; then return 1; fi
  return 0
}
curl() {
  case ${!#} in
    http://127.0.0.1:3286/healthz) return 0;;
    http://127.0.0.1:3286/) cat "$p/app/publico/index.html";;
    http://127.0.0.1:3286/online/version.json) cat "$p/app/publico/online/version.json";;
    http://127.0.0.1:3286/android/Cubo-Prime-1.0.4.apk)
      [[ $caso != apk ]] && cat "$p/app/publico/android/Cubo-Prime-1.0.4.apk";;
    *) return 1;;
  esac
}
export -f id stat chown ss systemctl curl
for caso in ocupado inicio apk sucesso repetido; do
  export caso
  : >registro
  rc=0
  bash teste || rc=$?
  [[ $(cat dados/salas.sqlite) == preservado ]]
  case $caso in
    sucesso) [[ $rc == 0 ]]; grep -q '^enable cuboprime.service' registro;;
    repetido) [[ $rc != 0 && ! -s registro && -d app ]];;
    *) [[ $rc != 0 && ! -e app && ! -e cuboprime-test.service ]]
       if [[ $caso != ocupado ]]; then grep -q '^disable --now cuboprime.service' registro; fi;;
  esac
  echo "Cubo Prime OK $caso"
done
