#!/usr/bin/env bash
# Importado pelo instalador com a trava servicos-bap.lock até o fim do recuo.
# O modelo ativo do BAP e o Caddyfile são conferidos antes de cada troca.
readonly proxy_bin=/usr/local/lib/bap/caddy proxy_dir=/etc/bap-proxy
readonly proxy_host=arturo.macuxifdv.com.br
readonly proxy_base=cea85d328c6d64671ca9fcfef6c71f6f9d8a9bd2886bd226489334a28a7a9f33
readonly proxy_novo=4800d8e90829ee6bc30158c323a2cd90e83874df38772ad51facf2e43195f65c
proxy_estado=indefinido proxy_trocado=0 proxy_pid='' proxy_inode=''

proxy_confere() {
    local arq
    for arq in "$proxy_dir/ativo" "$proxy_dir/Caddyfile"; do
        [[ -f "$arq" && ! -L "$arq" && $(stat -c '%u:%g:%a:%h' "$arq") == 0:0:644:1 ]] || return 1
    done
    printf '%s  %s\n' "$proxy_base" "$proxy_dir/ativo" "$1" "$proxy_dir/Caddyfile" |
        sha256sum --check --status -
}

proxy_mesmo_processo() {
    [[ $proxy_pid =~ ^[1-9][0-9]+$ &&
       $(systemctl show -p MainPID --value bap-proxy.service) == "$proxy_pid" &&
       $(stat -c '%U' "/proc/$proxy_pid") == bap-proxy &&
       /proc/$proxy_pid/exe -ef "$proxy_bin" ]] || return 1
    printf '%s\0' "$proxy_bin" run --config "$proxy_dir/Caddyfile" --adapter caddyfile |
        cmp -s - "/proc/$proxy_pid/cmdline"
}

proxy_caddy() {
    runuser -u bap-proxy -- env -i HOME=/var/lib/bap/proxy PATH=/usr/bin:/bin "$proxy_bin" "$@"
}

proxy_recarga_suportada() {
    # Caddy 2.6 a 2.10 ignora USR1. 2.11 lê o arquivo de "run --config".
    # Recusar versão desconhecida, de desenvolvimento ou de outra série maior.
    local versao
    versao=$(proxy_caddy version) || return 1
    [[ $versao =~ ^v2\.(1[1-9]|[2-9][0-9])\.[0-9]+([[:space:]]|$) ]]
}

proxy_http() {
    local resposta
    resposta=$(curl -q --silent --max-time 3 --noproxy '*' --resolve "$proxy_host:80:127.0.0.1" \
        -o /dev/null -w '%{http_code}|%{redirect_url}' "http://$proxy_host/v1/saude") || return 1
    [[ $resposta == "$1" ]]
}

proxy_https() {
    local resposta
    resposta=$(curl -q --silent --max-time 4 --noproxy '*' --resolve "$proxy_host:443:127.0.0.1" \
        -o /dev/null -w '%{http_code}' "https://$proxy_host/v1/saude") || return 1
    [[ $resposta == "$1" ]]
}

proxy_identificar() {
    [[ ! -L "$proxy_dir" && $(stat -c '%u:%g:%a' "$proxy_dir") == 0:0:755 &&
       ! -L "$proxy_bin" && $(stat -c '%u:%g:%a' "$proxy_bin") == 0:0:755 ]] || return 1
    proxy_pid=$(systemctl show -p MainPID --value bap-proxy.service) || return 1
    proxy_mesmo_processo
}

proxy_preverificar() {
    proxy_identificar || return 1
    if proxy_confere "$proxy_novo"; then
        # A porta 3411 precisa estar livre antes da instalação. O proxy já
        # ativo retorna 502 por HTTPS até que o serviço passe a responder.
        proxy_http "308|https://$proxy_host/v1/saude" && proxy_https 502 || return 1
        proxy_estado=previsto
        return 0
    fi
    proxy_confere "$proxy_base" || return 1
    if ! proxy_recarga_suportada; then
        echo 'Caddy sem recarga segura. Pré-provisione o bloco HTTPS do Arturo.' >&2
        return 1
    fi
    proxy_http '200|' || return 1
    proxy_estado=original
}

proxy_validar_arquivo() {
    [[ -f $1 && ! -L $1 && $(stat -c '%u:%g:%a:%h' "$1") == 0:0:644:1 ]] &&
        printf '%s  %s\n' "$2" "$1" | sha256sum --check --status - &&
        proxy_caddy validate --adapter caddyfile --config "$1" >/dev/null 2>&1 || return 1
}

proxy_trocar() {
    local de=$1 para=$2 tmp
    tmp=$(mktemp "$proxy_dir/.arturo.XXXXXXXX") || return 1
    if [[ $para == "$proxy_novo" ]]; then
        proxy_inode=$(stat -c '%d:%i' "$tmp") || return 1
    fi
    if ! (
        set -o pipefail
        if [[ $para == "$proxy_novo" ]]; then
            cat "$proxy_dir/ativo" "$DIR/virtualhost.caddy" > "$tmp" || exit 1
        else
            cat "$proxy_dir/ativo" > "$tmp" || exit 1
        fi
        chmod 0644 "$tmp" &&
        proxy_validar_arquivo "$tmp" "$para" &&
        proxy_mesmo_processo && proxy_recarga_suportada && proxy_confere "$de" &&
        mv -T "$tmp" "$proxy_dir/Caddyfile"
    ); then
        rm -f -- "$tmp"
        return 1
    fi
    proxy_mesmo_processo && proxy_confere "$para" &&
        systemctl kill --kill-who=main --signal=SIGUSR1 bap-proxy.service
}

proxy_ativar() {
    local prazo=$((SECONDS + 90))
    case "$proxy_estado" in
        original)
            proxy_trocado=1
            proxy_trocar "$proxy_base" "$proxy_novo" || return 1 ;;
        previsto) proxy_confere "$proxy_novo" || return 1 ;;
        *) return 1 ;;
    esac
    while (( SECONDS < prazo )); do
        proxy_mesmo_processo || return 1
        if proxy_http "308|https://$proxy_host/v1/saude" && proxy_https 200; then
            proxy_confere "$proxy_novo" || return 1
            return 0
        fi
        sleep 2
    done
    echo 'HTTPS da origem Arturo não confirmado.' >&2
    return 1
}

proxy_recuar() {
    local prazo=$((SECONDS + 20))
    [[ $proxy_trocado == 1 ]] || return 0
    if ! proxy_confere "$proxy_base"; then
        # Nunca desfazer uma troca feita por outro operador, mesmo se idêntica.
        [[ -n $proxy_inode && $(stat -c '%d:%i' "$proxy_dir/Caddyfile") == "$proxy_inode" ]] || return 1
        proxy_trocar "$proxy_novo" "$proxy_base" || return 1
    fi
    while (( SECONDS < prazo )); do
        proxy_mesmo_processo || return 1
        if proxy_http '200|'; then
            proxy_confere "$proxy_base" || return 1
            proxy_trocado=0
            return 0
        fi
        sleep 1
    done
    echo 'Recuo de HTTPS não confirmado. Conferir o Caddy da VM.' >&2
    return 1
}
