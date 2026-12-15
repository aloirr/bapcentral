#!/usr/bin/env bash
# Primeiro provisionamento unicamente do Arturo Web, sem comandos ou caminhos do operador.
set -euo pipefail
umask 077

trava() {
    local arq=$1
    if [[ ! -e $arq && ! -L $arq ]]; then (set -C; : >"$arq") || return 1; fi
    [[ -f $arq && ! -L $arq && $(stat -c '%u:%g:%a:%h' "$arq") =~ ^0:0:6[04][04]:1$ ]]
}
preparar_host() {
    ulimit -c 0
    export PATH=/usr/sbin:/usr/bin:/sbin:/bin LC_ALL=C
    [[ $# == 0 && $EUID == 0 && $- != *x* && $(uname -m) == x86_64 ]]
    readonly DIR=$PWD
    [[ $DIR =~ ^/run/arturo-web\.[A-Za-z0-9]{10}$ && $(stat -c '%u:%g:%a' "$DIR") == 0:0:700 ]]
    hostname -I | tr ' ' '\n' | grep -Fx 172.26.8.210 >/dev/null
    test -d /opt/bap/atual
    test -d /opt/arturo/current
    # shellcheck source=banco.sh
    source "$DIR/banco.sh"
    # shellcheck source=proxy.sh
    source "$DIR/proxy.sh"
    # shellcheck source=servico.sh
    source "$DIR/servico.sh"

    # O shell ubuntu já retém a trava do fluxo. Também excluir o operador local
    # do proxy e outras implantações Macuxi durante toda a conferência e o recuo.
    trava /run/lock/servicos-bap.lock
    trava /run/lock/macuxi-producao-vm.lock
    exec 8</run/lock/servicos-bap.lock 9</run/lock/macuxi-producao-vm.lock
    flock -n 8
    flock -n 9
}

recursos() {
    awk '/^MemAvailable:/{ok=($2>=1572864)} END{exit !ok}' /proc/meminfo
    for volume in /opt /var/lib; do
        df -Pk "$volume" | awk 'NR==2{ok=($4>=2097152)} END{exit !ok}'
    done
}

# As identidades das unidades e a saúde dos quatro servidores são invariantes.
permanentes=(arturo.service bap-central.service bap-catalogo.service bap-placas.service bap-visitas.timer)
anteriores=("${permanentes[@]}" bap-proxy.service)
bap_https() {
    local host=$1 rota=$2 esperado=$3 codigo
    codigo=$(curl -qs --noproxy '*' --max-time 4 --resolve "$host:443:127.0.0.1" \
        -o /dev/null -w '%{http_code}' "https://$host$rota") || return 1
    [[ $codigo == "$esperado" ]]
}
existentes() {
    local unidade rota codigo
    for unidade in "${anteriores[@]}"; do
        systemctl is-active --quiet "$unidade" || return 1
    done
    for rota in 3401/health 8101/saude 8102/saude 8103/saude; do
        codigo=$(curl -qs --max-time 4 --noproxy '*' -o /dev/null -w '%{http_code}' "http://127.0.0.1:$rota") || return 1
        [[ $codigo == 200 ]] || return 1
    done
    # Mesmas rotas de aceite de servicos-bap.sh. Só GET, sem placa e sem provedor.
    bap_https bapcentral.macuxifdv.com.br /login 200 || return 1
    bap_https bapcatalogo.macuxifdv.com.br /entrar 200 || return 1
    bap_https bapcatalogo.macuxifdv.com.br /api/placas/veiculo 405 || return 1
    bap_https bapcatalogo.macuxifdv.com.br /api/placas/saude 404 || return 1
    systemctl show -p Id -p MainPID -p ActiveState -p NRestarts -p InvocationID "${anteriores[@]}"
}
preservados() {
    local depois
    depois=$(existentes) && [[ -n $depois && $depois == "$antes" ]]
}

encerrar() {
    local rc=$? falha=0
    trap - EXIT
    trap '' HUP INT TERM PIPE
    # Cada recuo propaga o próprio estado. Uma saída já fechada não pode
    # abortar as ações seguintes nem converter a falha original em sucesso.
    set +e
    if ((rc == 0)) && ! preservados; then
        etapa=conferencia-final
        rc=1
    fi
    if ((rc != 0)); then
        printf 'Falha no Arturo Web, etapa %s. Conferindo recuo.\n' "$etapa" >&2
        proxy_recuar || falha=1
        web_recuar || falha=1
        banco_recuar || falha=1
        if ((falha)); then echo 'Recuo incompleto. Inspeção obrigatória antes de qualquer nova operação.' >&2; fi
        if ! preservados; then
            echo 'Falha na conferência do Arturo pessoal ou do BAP.' >&2
            exit 1
        fi
    fi
    echo 'Arturo pessoal e serviços BAP preservados.'
    if ((rc == 0)); then echo 'Arturo Web pronto na origem. O redirecionamento público permanece inalterado.'; fi
    exit "$rc"
}

# A senha só circula em memória e pipes. A saída privada do Node é capturada
# pelo Bash. O único arquivo de retorno contém dados públicos.
gerar_senha() {
    "$web_base/node" acesso.mjs origem <destinatario
}

conta_web() {
    printf '%s' "$senha" | python3 -I conferir-login.py "$1"
}

implantar() {
    local senha
    export -n senha
    antes=$(existentes)
    test -n "$antes"
    etapa=entrega
    trap encerrar EXIT
    trap 'exit 1' HUP INT TERM

    python3 -I entrega.py extrair
    etapa=recursos
    recursos
    web_preverificar
    etapa=caddy
    proxy_preverificar
    etapa=postgresql
    banco_preverificar
    preservados

    etapa=preparo
    web_preparar
    etapa=destinatario
    senha=$(gerar_senha)
    conta_web validar
    install -m 0600 retorno "$web_conf/retorno-publico"
    etapa=preparo
    banco_preparar
    etapa=banco
    banco_iniciar
    etapa=esquema-arturo
    web_migrar
    etapa=conta
    conta_web criar | banco_cadastrar
    etapa=servico
    web_iniciar
    etapa=login-local
    conta_web local
    preservados
    etapa=https
    proxy_ativar
    etapa=login-https
    conta_web https
    unset senha
    preservados
    etapa=habilitacao
    banco_habilitar
    web_habilitar
}

if [[ ${BASH_SOURCE[0]} == "$0" ]]; then
    preparar_host "$@"
    implantar
fi
