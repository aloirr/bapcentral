#!/usr/bin/env bash
# Testar a ordem e o tratamento de erros em shells separados, sempre sem root.
# shellcheck source-path=SCRIPTDIR
set -euo pipefail
umask 077
[[ $EUID != 0 ]]
DIR=$(cd "$(dirname "$0")" && pwd)
if (($#)); then
    # shellcheck source=instalar.sh
    source "$DIR/instalar.sh"
    injetar=$1
    passo() { echo "$1" >>passos; [[ $1 != "$injetar" ]]; }
    systemctl() {
        [[ $1 == is-active ]] && return 0
        [[ $1 == show ]] || return 1
        if [[ $injetar == identidade && -f habilitado ]]; then echo alterado
        else echo original; fi
    }
    curl() {
        case ${!#} in
            http://127.0.0.1:*) echo 200 ;;
            https://bapcentral.macuxifdv.com.br/login)
                if [[ $injetar == quebra-https && -e ativo ]]; then echo 503; else echo 200; fi ;;
            https://bapcatalogo.macuxifdv.com.br/entrar) echo 200 ;;
            https://bapcatalogo.macuxifdv.com.br/api/placas/veiculo) echo 405 ;;
            https://bapcatalogo.macuxifdv.com.br/api/placas/saude) echo 404 ;;
            *) return 1 ;;
        esac
    }
    # Não propagar a senha ao ambiente de nenhum processo.
    web_conf=$PWD
    gerar_senha() {
        passo derivar || return 1
        node "$DIR/acesso.mjs" origem <destinatario
    }
    python3() {
        if [[ $3 != extrair ]]; then
            [[ $(cat) == "$senha" && ${#senha} == 46 ]] || return 1
            if env | grep -q '^senha='; then return 1; fi
        fi
        passo "$3"
    }
    recursos() { passo recursos; }
    web_preverificar() { passo caminhos; }
    proxy_preverificar() { passo caddy; }
    banco_preverificar() { passo pg; }
    web_preparar() { passo preparar; }
    banco_preparar() { passo criar-pg; }
    banco_iniciar() { passo iniciar-pg; }
    web_migrar() { passo esquema; }
    banco_cadastrar() { cat >/dev/null; passo conta; }
    web_iniciar() { passo iniciar-web; }
    proxy_ativar() { passo proxy; touch ativo; }
    banco_habilitar() { passo habilitar-pg; }
    web_habilitar() { passo habilitar-web; touch habilitado; }
    # Chamadas indiretas pelo trap EXIT de implantar.
    # shellcheck disable=SC2329
    proxy_recuar() { passo recuar-proxy; rm -f ativo; }
    # shellcheck disable=SC2329
    web_recuar() { passo recuar-web; }
    # shellcheck disable=SC2329
    banco_recuar() { passo recuar-pg; }
    implantar
    exit 0
fi
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
cd "$tmp"
node "$DIR/acesso.mjs" gerar | node "$DIR/acesso.mjs" publico >destinatario
ordem=(extrair recursos caminhos caddy pg preparar derivar validar criar-pg iniciar-pg esquema criar conta
       iniciar-web local proxy https habilitar-pg habilitar-web)
printf '%s\n' "${ordem[@]}" >esperado
printf '%s\n' recuar-proxy recuar-web recuar-pg >recuo
for caso in "${ordem[@]}" quebra-https identidade sucesso; do
    rm -f retorno retorno-publico
    : >passos
    rc=0
    bash "$DIR/teste-fluxo.sh" "$caso" >log 2>&1 || rc=$?
    if [[ $caso == sucesso ]]; then
        [[ $rc == 0 ]]
        cmp esperado passos
        cmp retorno retorno-publico
        [[ $(stat -c %a retorno-publico) == 600 ]]
        [[ ! -e senha ]]
        grep -q 'pronto na origem' log
    else
        [[ $rc != 0 ]]
        ! grep -q 'pronto na origem' log || exit 1
        tail -3 passos | cmp recuo -
        if [[ $caso == identidade ]]; then
            grep -q 'conferencia-final' log
        elif [[ $caso == quebra-https ]]; then
            [[ ! -e ativo ]]
            ! grep -qx habilitar-pg passos || exit 1
            grep -q 'serviços BAP preservados' log
        elif [[ $caso == criar ]]; then
            # O consumidor pode iniciar em paralelo, mas o pipe inteiro deve falhar.
            ! grep -qx iniciar-web passos || exit 1
        else
            [[ $(tail -4 passos | head -1) == "$caso" ]]
        fi
    fi
done
# A perda de ambos os leitores não pode matar o trap no primeiro printf.
rm -f retorno retorno-publico
: >passos
python3 -I - "$DIR/teste-fluxo.sh" <<'PY'
import os
import subprocess
import sys

leitor, escrita = os.pipe()
os.close(leitor)
try:
    r = subprocess.run(["bash", sys.argv[1], "https"], stdout=escrita, stderr=escrita, timeout=10)
    if r.returncode != 1:
        sys.exit("Saída inesperada com o SSH interrompido.")
finally:
    os.close(escrita)
PY
tail -3 passos | cmp recuo -
echo 'OK ordem, falhas, identidade, HTTPS do BAP, perda do SSH e recuo'
