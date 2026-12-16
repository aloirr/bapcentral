#!/usr/bin/env bash
# Executado no runner antes da abertura da porta. Recebe só o caminho de saída.
set -euo pipefail
umask 077
[[ $# == 1 && ! -e $1 && ! -L $1 ]]
versao=node-v24.24.0-linux-x64
curl --disable -fsSL --proto '=https' --proto-redir '=https' --max-redirs 3 --max-time 80 \
  --max-filesize 65000000 -o "$1" "https://nodejs.org/dist/v24.24.0/$versao.tar.xz"
echo "e18f625c59096773a08eabc889e41a9b44a265478ca3ad36441b66f8216dde17  $1" | sha256sum --check --status -
