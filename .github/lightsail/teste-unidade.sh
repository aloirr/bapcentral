#!/usr/bin/env bash
# Exercita o comando remoto sem sudo real, rede, serviços ou dados da VM.
set -euo pipefail
cd "$(dirname "$0")"
umask 077
p=$(mktemp -d)
trap 'rm -rf -- "$p"' EXIT
export HOME="$p"
# Somente as duas condições de diretório e a memória vêm de uma VM fictícia.
# shellcheck disable=SC2016
sed -e 's|^test -d /opt/.*|test -d "$HOME"|' -e 's|/proc/meminfo|"$HOME/meminfo"|' arturo.sh >"$p/remoto"
echo 'MemAvailable: 2097152 kB' >"$p/meminfo"
id() { echo ubuntu; }
hostname() { echo 172.26.8.210; }
getent() { return 2; }
systemctl() {
  case $1 in
    is-active) return 0;;
    show)
      echo conferiu >>"$HOME/estado"
      if [[ $caso == reinicio && -e $HOME/rodou ]]; then echo novo; else echo original; fi;;
    *) exit 2;;
  esac
}
curl() {
  [[ ${!#} == http://127.0.0.1:* ]] || exit 2
  if [[ $caso == indisponivel ]]; then echo 503; else echo 200; fi
}
sudo() {
  [[ $* == '-n systemd-run '* && $* == *'--unit=arturo-hml-bbad725 '* ]] || exit 2
  [[ $* == *'DynamicUser=yes'* && $* == *'PrivateNetwork=yes'* && $* == *'TemporaryFileSystem=/tmp:'* ]] || exit 2
  [[ $* == *'RuntimeMaxSec=120'* && $* == *'--collect'* && $* != *'executar.sh'* ]] || exit 2
  bash -n -c "${!#}" || exit 2
  touch "$HOME/rodou"
  [[ $caso != falha ]]
}
export -f id hostname getent systemctl curl sudo
for caso in ok reinicio falha indisponivel; do
  export caso
  rm -f "$p/rodou"
  : >"$p/estado"
  rc=0
  bash "$p/remoto" >"$p/log" 2>&1 || rc=$?
  if [[ $caso == ok ]]; then
    test "$rc" = 0
    grep -q 'concluída' "$p/log"
  else
    test "$rc" != 0
    if grep -q 'concluída' "$p/log"; then exit 1; fi
  fi
  if [[ $caso == indisponivel ]]; then
    test ! -e "$p/rodou"
  else
    test -e "$p/rodou"
    test "$(wc -l <"$p/estado")" = 2
  fi
  echo "OK unidade $caso"
done
