#!/usr/bin/env bash
# Executa em pasta descartável com pacote oficial. Nunca invoca sudo ou o systemd real.
set -euo pipefail
[[ $EUID != 0 ]]
umask 077
cd "$(dirname "$0")"
p=$(mktemp -d)
export p
trap 'rm -rf -- "$p"' EXIT
cp "${CUBO_NODE:?Informe o arquivo oficial do Node 24}" "$p/node.tar.xz"
# shellcheck disable=SC2016
sed -e 's/\$EUID == 0/1 == 1/' -e 's|/run/lock/|"$p"/|' \
    -e 's|/opt|"$p"/opt|g' -e 's|/var/lib|"$p"/var/lib|g' \
    -e "s|/proc/meminfo|$p/meminfo|" cuboprime-preparar.sh >"$p/ensaio"
cd "$p"
mkdir -p opt var/lib
echo 'MemAvailable: 900000 kB' >meminfo
systemctl() { case $* in *LoadState*) echo not-found;; *NeedDaemonReload*) echo no;; *) exit 1;; esac; }
ss() { if [[ -e ocupada ]]; then echo ocupado; fi; }
df() { echo 1100000; }
useradd() { [[ $* == *--system*'--shell /usr/sbin/nologin cuboprime' ]] && touch conta; }
getent() { [[ -e conta ]] || return 2; echo "cuboprime:x:905:905::$p/var/lib/cuboprime:/usr/sbin/nologin"; }
id() { if [[ $1 == -u ]]; then echo 905; else echo cuboprime; fi; }
passwd() { [[ $* == '-S cuboprime' ]] && echo 'cuboprime L'; }
chown() { [[ $1 == cuboprime:cuboprime && $2 == "$p/var/lib/cuboprime" ]]; }
stat() {
  case $2 in
    %u:%g:%a) echo 0:0:755;;
    %u:%g:%a:%h) echo "0:0:$(command stat -c %a:%h "$3")";;
    %U:%G:%a) echo "cuboprime:cuboprime:$(command stat -c %a "$3")";;
    *) return 1;;
  esac
}
export -f systemctl ss df useradd getent id passwd chown stat
for caso in ocupada conta; do
  touch "$caso"
  if bash ensaio >saida; then exit 1; fi
  [[ ! -e opt/cuboprime-runtime ]]
  rm -- "$caso"
done
bash ensaio >saida
[[ -e conta && -d var/lib/cuboprime && -z $(ls -A var/lib/cuboprime) ]]
if grep -q 'PRIVATE' saida; then exit 1; fi
tail -n 1 saida | base64 -d | openssl pkey -pubin -inform DER -pubcheck -noout
bash ensaio >repeticao
cmp saida repeticao
touch var/lib/cuboprime/salas.sqlite
if bash ensaio >/dev/null; then exit 1; fi
test -f var/lib/cuboprime/salas.sqlite
echo 'Preparação isolada, preservação da chave e recusa de conflito conferidas.'
