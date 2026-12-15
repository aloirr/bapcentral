#!/usr/bin/env bash
# Só fixtures locais. Sem root, rede, processos Caddy ou chamadas a systemd.
set -euo pipefail
DIR=$(cd "$(dirname "$0")" && pwd)
export DIR
# shellcheck source=proxy.sh
source "$DIR/proxy.sh"
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
bap="$DIR/../servicos-bap.sh"
python3 -I - "$bap" "$tmp/ativo" <<'PY'
import pathlib, re, sys
texto = pathlib.Path(sys.argv[1]).read_text()
comum, _, ativo = re.findall(r"<<'CADDY'\n(.+?)^CADDY$", texto, re.M | re.S)
pathlib.Path(sys.argv[2]).write_text(comum + ativo)
PY
cat "$tmp/ativo" "$DIR/virtualhost.caddy" >"$tmp/novo"
printf '%s  %s\n' "$proxy_base" "$tmp/ativo" "$proxy_novo" "$tmp/novo" | sha256sum --check --status -

proxy_caddy() { [[ $1 == version ]]; echo "$versao_teste"; }
for versao_teste in v2.6.2 v2.9.1 v2.10.2 v2.11.0-rc.1 v3.0.0 desconhecida; do
    if proxy_recarga_suportada; then exit 1; fi
done
for versao_teste in v2.11.0 'v2.11.2 h1:exemplo'; do proxy_recarga_suportada; done

# Não basta receber parte da resposta se o cliente HTTP indicou falha.
curl() { echo 200; return 18; }
if proxy_https 200; then exit 1; fi

# Teste da máquina de estados. Os únicos arquivos usados estão em $tmp.
systemctl() { [[ $1 == show ]] && echo 20; }
stat() {
    case "$2" in
        %u:%g:%a) echo 0:0:755 ;;
        %d:%i) command stat -c '%d:%i' "$tmp/Caddyfile" ;;
        *) return 1 ;;
    esac
}
proxy_mesmo_processo() { [[ $proxy_pid == 20 ]]; }
proxy_confere() { printf '%s  %s\n' "$1" "$tmp/Caddyfile" | sha256sum --check --status -; }
proxy_http() {
    if proxy_confere "$proxy_novo"; then [[ $1 == "308|https://$proxy_host/v1/saude" ]]
    else [[ $1 == '200|' ]]; fi
}
proxy_https() { [[ $1 == "$saude" ]]; }
proxy_trocar() {
    proxy_confere "$1" || return 1
    if [[ $2 == "$proxy_novo" ]]; then
        cp "$tmp/novo" "$tmp/Caddyfile"
        proxy_inode=$(stat -c '%d:%i' "$tmp/Caddyfile")
    else cp "$tmp/ativo" "$tmp/Caddyfile"; fi
    echo "$2" >>"$tmp/trocas"
}
cp "$tmp/ativo" "$tmp/Caddyfile"
versao_teste=v2.6.2
if proxy_preverificar 2>/dev/null; then exit 1; fi
cp "$tmp/novo" "$tmp/Caddyfile"
saude=502
proxy_preverificar
saude=200
proxy_ativar
proxy_recuar
[[ ! -e $tmp/trocas ]]
printf 'divergente\n' >"$tmp/Caddyfile"
versao_teste=v2.11.2
if proxy_preverificar; then exit 1; fi
cp "$tmp/ativo" "$tmp/Caddyfile"
proxy_preverificar
proxy_ativar
proxy_recuar
cmp "$tmp/Caddyfile" "$tmp/ativo"
proxy_ativar
cp "$tmp/novo" "$tmp/alheio"
mv "$tmp/alheio" "$tmp/Caddyfile"
if proxy_recuar; then exit 1; fi
cmp "$tmp/Caddyfile" "$tmp/novo"
[[ $(wc -l <"$tmp/trocas") == 3 ]]
echo 'OK versão, modelo, HTTPS parcial, pré-provisão, ativação e recuo do Caddy.'
