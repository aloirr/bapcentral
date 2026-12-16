#!/usr/bin/env bash
# Mesmo verificador no executor e na VM. A chave desta entrega é pública e de uso único.
set -euo pipefail
umask 077
[[ $# == 2 && ( $1 == obter || $1 == conferir ) ]]
arquivo=$2
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
cat >"$tmp/manifesto" <<'DADOS'
origem=aloirr/cuboprime
revisao=34552e3959052a646943356c687aa1fb31114a21489e034732d58c62e10209db
versao=1.0.4
arquivo=cuboprime-vm.tar.gz
sha256=c02c4899deadc20d4dfcaeea5961381d5fc080081dc98aa813e892baf627707f
DADOS
cat >"$tmp/publica" <<'CHAVE'
-----BEGIN PUBLIC KEY-----
MCowBQYDK2VwAyEALac8lIWbl9Z387kcILU/GbokyShNii65SNUxMVTdh5I=
-----END PUBLIC KEY-----
CHAVE
printf '%s' 'vWjsBLff7N0uj2pFFBmsh0/CCfH+DYmi4A8hiKjYAZbdUwkwJlF004dGcgLG5JDdBFnOX42TQ8ID+mese/kfBA==' | base64 -d >"$tmp/assinatura"
openssl pkeyutl -verify -rawin -pubin -inkey "$tmp/publica" -in "$tmp/manifesto" -sigfile "$tmp/assinatura" >/dev/null
if [[ $1 == obter ]]; then
  [[ ! -e $arquivo && ! -L $arquivo ]]
  curl --disable --proto '=https' --proto-redir '=https' --max-redirs 4 --max-time 85 \
    --max-filesize 99098305 -fsSL -o "$arquivo" \
    https://github.com/aloirr/cuboprime/releases/download/v1.0.4/cuboprime-vm.tar.gz
fi
[[ -f $arquivo && ! -L $arquivo && $(stat -c %s "$arquivo") == 99098305 ]]
[[ $(sha256sum <"$arquivo") == "$(sed -n 's/^sha256=//p' "$tmp/manifesto")  -" ]]
echo 'Cubo Prime 1.0.4 confirmado por manifesto Ed25519 e SHA-256.'
