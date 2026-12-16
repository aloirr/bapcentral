#!/usr/bin/env bash
# Só diretórios privados de teste. PID, unidade, rede e restart são simulados.
# shellcheck source-path=SCRIPTDIR
set -euo pipefail
umask 077
[[ $EUID != 0 ]]
DIR=$(cd "$(dirname "$0")" && pwd)

if (($#)); then
    caso=$1
    # shellcheck source=instalar.sh
    source "$DIR/instalar.sh"
    # As únicas substituições apontam os caminhos fixos para a árvore da fixture.
    # shellcheck source=proxy.sh
    source ./proxy.sh
    # shellcheck source=preparar-https.sh
    source ./preparar-https.sh
    # Em erros de consulta, imprimir o valor correto antes de devolver falha.
    stat() {
        case $2 in
            %u:%g:%a:%h)
                local alvo
                case $3 in
                    ./unidade) alvo=unidade ;;
                    ./ativo) alvo=modelo ;;
                    *) alvo=arquivo ;;
                esac
                if [[ $caso == "$alvo-dono" ]]; then echo 1:0:644:1; return; fi
                command stat -c '0:0:%a:%h' "$3" || return 1
                [[ $caso != "$alvo-stat" ]] ;;
            %u:%g:%a)
                command stat -c '0:0:%a' "$3" || return 1
                [[ $caso:$3 != diretorio:. && $caso:$3 != binario:./caddy ]] ;;
            %U)
                if [[ $caso == usuario ]]; then echo outro; else echo bap-proxy; fi
                [[ $caso != consulta-usuario ]] ;;
            *) command stat "$@" ;;
        esac
    }
    # Simular a perda do arquivo entre a conferência e a abertura para leitura.
    sha256sum() {
        command sha256sum "$@" || return 1
        if [[ $caso == abertura && $etapa == caddy-arquivo-hash ]]; then mv Caddyfile retirado; fi
    }
    systemctl() {
        case "$*" in
            'show -p FragmentPath --value bap-proxy.service')
                if [[ $caso == caminho ]]; then echo outro; else echo "$unidade_proxy"; fi
                [[ $caso != consulta-caminho ]] ;;
            'show -p DropInPaths --all bap-proxy.service')
                case $caso in
                    ausente) return 0 ;;
                    complementos) echo DropInPaths=extra ;;
                    *) echo DropInPaths= ;;
                esac
                [[ $caso != consulta-complementos ]] ;;
            'show -p NeedDaemonReload --value bap-proxy.service')
                if [[ $caso == recarga ]]; then echo yes; else echo no; fi
                [[ $caso != consulta-recarga ]] ;;
            'show -p MainPID --value bap-proxy.service')
                if [[ $caso == pid ]]; then echo 0
                elif [[ $caso == pid-alterado && -n $proxy_pid ]]; then echo 55
                else echo "$pid"; fi
                [[ $caso != consulta-pid || -z $proxy_pid ]] ;;
            'is-active --quiet bap-proxy.service') [[ $caso != servico ]] ;;
            '--job-mode=fail restart bap-proxy.service')
                echo reinicio >>chamadas
                if [[ $caso == falha && $pid == 10 ]]; then return 1; fi
                pid=$((pid + 1))
                if [[ $pid == 11 && $caso == sinal ]]; then kill -TERM "$BASHPID"; fi
                if [[ $pid == 12 && $caso == recuo ]]; then return 1; fi ;;
            *) echo inesperado >>chamadas; return 1 ;;
        esac
    }
    sleep() { SECONDS=$((SECONDS + 130)); }
    recursos() { [[ $caso != recursos ]]; }
    web_preverificar() { [[ $caso != ocupado ]]; }
    banco_preverificar() { [[ $caso != postgres ]]; }
    existentes() {
        [[ ${anteriores[*]} == 'arturo.service bap-central.service bap-catalogo.service bap-placas.service bap-visitas.timer' ]] || return 1
        if [[ $pid == 11 && $caso == bap ]]; then return 1; fi
        if [[ $pid == 11 && $caso == identidade ]]; then echo mudou; else echo igual; fi
    }
    simular_concorrente() {
        : >inode_alheio
        cp -p Caddyfile outro
        mv -T outro Caddyfile
        command stat -c '%d:%i' Caddyfile >inode_alheio
    }
    # Falha de limpeza na chamada indireta pelo trap EXIT.
    # shellcheck disable=SC2329
    rm() {
        if [[ $caso == limpeza && ${!#} == *arturo-recuo* ]]; then return 1; fi
        command rm "$@"
    }
    proxy_caddy() {
        case $1 in
            version)
                echo consulta >>versoes
                case $caso in
                    moderno)
                        [[ $(wc -l <versoes) == 1 ]] || return 1
                        echo v2.11.2 ;;
                    desconhecido) echo v3.0.0 ;;
                    candidato) echo v2.11.0-rc.1 ;;
                    erro) echo 2.6.2; return 1 ;;
                    vazio) return 0 ;;
                    *) echo 2.6.2 ;;
                esac ;;
            validate)
                if [[ $caso == durante-recuo && $pid == 11 && ${!#} == *arturo-recuo* ]]; then
                    simular_concorrente
                elif [[ $caso == antes-troca && ${!#} == *arturo-novo* ]]; then
                    simular_concorrente
                fi
                [[ $caso != invalido || ${!#} != *arturo-novo* ]] ;;
            *) return 1 ;;
        esac
    }
    curl() {
        [[ ${!#} == "http://$proxy_host/v1/saude" ]] || return 1
        if [[ $pid == 11 ]]; then echo "308|https://$proxy_host/v1/saude"
        elif [[ $caso == resposta-http ]]; then echo '404|'
        else echo '200|'; fi
        [[ $caso != consulta-http ]]
    }
    proxy_https() {
        [[ $1 == 502 && $pid == 11 ]] || return 1
        echo sonda >>sondas
        case "$caso" in
            tls|recuo|durante-recuo) return 1 ;;
            final) [[ $(wc -l <sondas) == 1 ]] ;;
            troca-aceite)
                if [[ $(wc -l <sondas) == 2 ]]; then simular_concorrente; fi ;;
            concorrente)
                simular_concorrente
                return 1 ;;
        esac
    }
    pid=10
    # A identificação real confere o executável, o dono e a linha de comando.
    touch caddy
    chmod 0755 . caddy
    for numero in 10 11 12; do
        mkdir -p "proc/$numero"
        ln -s ../../caddy "proc/$numero/exe"
        printf '%s\0' ./caddy run --config ./Caddyfile --adapter caddyfile >"proc/$numero/cmdline"
    done
    case $caso in
        executavel) ln -sf ../../ativo proc/10/exe ;;
        comando) echo outro >>proc/10/cmdline ;;
        unidade-*|modelo-*|arquivo-*)
            case $caso in
                unidade-*) alvo=unidade ;;
                modelo-*) alvo=ativo ;;
                arquivo-*) alvo=Caddyfile ;;
            esac
            case $caso in
                *-hash) echo divergente >>"$alvo" ;;
                *-modo) chmod 0600 "$alvo" ;;
                *-vinculos) ln "$alvo" copia ;;
                *-tipo) mv "$alvo" arquivo-real; ln -s arquivo-real "$alvo" ;;
            esac ;;
    esac
    preparar_https
    exit 0
fi

p=$(mktemp -d)
trap 'rm -rf -- "$p"' EXIT
cd "$p"
python3 -I - "$DIR/../servicos-bap.sh" <<'PY'
from pathlib import Path
import re
import sys

fonte = Path(sys.argv[1]).read_text()
comum, _, ativo = re.findall(r"<<'CADDY'\n(.+?)^CADDY$", fonte, re.S | re.M)
Path("ativo").write_text(comum + ativo)
unidade = fonte.split('bap-proxy.service" <<UNIT\n')[1].split("\nUNIT\n")[0]
Path("unidade").write_text(unidade.replace("$caddy", "/usr/local/lib/bap/caddy").replace("$conf", "/etc/bap-proxy") + "\n")
PY
chmod 0644 unidade ativo
sed -e 's|proxy_bin=/usr/local/lib/bap/caddy proxy_dir=/etc/bap-proxy$|proxy_bin=./caddy proxy_dir=.|' \
    -e 's|/proc/|./proc/|g' "$DIR/proxy.sh" >proxy.sh
sed 's|unidade_proxy=/etc/systemd/system/bap-proxy.service$|unidade_proxy=./unidade|' "$DIR/preparar-https.sh" >preparar-https.sh
grep -Fq 'proxy_bin=./caddy proxy_dir=.' proxy.sh
grep -Fq "./proc/\$proxy_pid/exe" proxy.sh
grep -Fq 'unidade_proxy=./unidade' preparar-https.sh
cat ativo "$DIR/virtualhost.caddy" >completo
# Nomes literais compartilhados com a prova do receptor no fim do teste.
motivos=({unidade,modelo,arquivo}-{tipo,stat,dono,modo,vinculos,hash}
         consulta-{caminho,recarga,complementos,pid,usuario,http}
         caminho recarga complementos servico diretorio binario pid pid-alterado usuario executavel comando abertura resposta-http)
for caso in "${motivos[@]}" ausente recursos ocupado postgres moderno desconhecido candidato erro vazio invalido \
            antes-troca falha bap identidade tls final sinal concorrente troca-aceite durante-recuo recuo limpeza sucesso; do
    mkdir "caso-$caso"
    (
        cd "caso-$caso"
        cp ../{ativo,unidade,proxy.sh,preparar-https.sh} .
        cp ativo Caddyfile
        chmod 0644 ativo unidade Caddyfile
        : >chamadas
        rc=0
        bash "$DIR/teste-https.sh" "$caso" >log 2>&1 || rc=$?
        case $caso in
            ausente) motivo=consulta-complementos ;;
            *) motivo=$caso ;;
        esac
        if [[ " ${motivos[*]} " == *" $motivo "* ]]; then
            [[ ! -s chamadas && ! -e versoes ]]
            grep -Fxq "Arturo HTTPS: falha em caddy-$motivo." log
        fi
        case $caso in
            falha|bap|identidade|sinal) grep -Fxq 'Arturo HTTPS: falha em reinicio.' log ;;
            tls|recuo) grep -Fxq 'Arturo HTTPS: falha em certificado.' log ;;
            final) grep -Fxq 'Arturo HTTPS: falha em aceite.' log ;;
        esac
        if [[ -e versoes ]]; then [[ $(wc -l <versoes) == 1 ]]; fi
        if [[ -e inode_alheio ]]; then [[ $(stat -c '%d:%i' Caddyfile) == "$(<inode_alheio)" ]]; fi
        if [[ $caso == sucesso ]]; then
            [[ $rc == 0 && $(wc -l <sondas) == 2 ]]
            grep -q 'certificado, redirecionamento e destino 502 conferidos' log
            cmp Caddyfile ../completo
        else
            [[ $rc != 0 ]]
            if [[ $caso == limpeza ]]; then
                grep -q 'configuração aplicada, limpeza pendente, inspeção obrigatória' log
            else
                grep -q 'Arturo HTTPS: falha em' log
            fi
            if grep -q 'destino 502 conferidos' log; then exit 1; fi
            case $caso in
                concorrente|troca-aceite|durante-recuo|limpeza) cmp Caddyfile ../completo ;;
                abertura) [[ ! -e Caddyfile ]] && cmp retirado ../ativo ;;
                arquivo-hash) grep -qx divergente Caddyfile ;;
                modelo-hash) cmp Caddyfile ../ativo ;;
                *) cmp Caddyfile ativo ;;
            esac
        fi
        case $caso in
            concorrente|troca-aceite|durante-recuo|recuo) grep -q 'recuo incerto' log ;;
            limpeza) [[ -n $(find . -name '.arturo-recuo.*' -print -quit) ]] ;;
            *)
                if grep -q 'recuo incerto' log; then exit 1; fi
                [[ -z $(find . -name '.arturo-*' -print -quit) ]] ;;
        esac
        case $caso in
            sucesso|concorrente|troca-aceite|durante-recuo|limpeza|falha) esperado=1 ;;
            bap|identidade|tls|final|sinal|recuo) esperado=2 ;;
            *) esperado=0 ;;
        esac
        [[ $(wc -l <chamadas) == "$esperado" ]]
        if grep -q inesperado chamadas; then exit 1; fi
        if [[ $esperado == 2 && $caso != recuo ]]; then grep -q 'configuração anterior restabelecida' log; fi
        echo "OK manutenção HTTPS $caso"
    )
done

# O receptor real lê apenas um tar local. A fixture substitui o sudo, o usuário
# e o diretório de trabalho. Nenhum comando privilegiado é executado.
mkdir local
export HOME=$p/local
cat >local/id <<'SH'
#!/bin/sh
test "$1" = -un && echo ubuntu
SH
cat >local/sudo <<'SH'
#!/bin/bash
set -eu
[[ $1 == -n && $2 == /usr/bin/env && $3 == -i && $5 == /bin/bash &&
   $6 == -c && $8 == -- && ( $# == 8 || ( $# == 9 && $9 == https ) ) ]]
comando=${7/\/run\/arturo-web./\$HOME\/arturo-web.}
[[ $comando != *'/run/arturo-web.'* ]]
shift 8
exec /bin/bash -c "$comando" -- "$@"
SH
chmod 0700 local/id local/sudo
export PATH="$HOME:$PATH"
[[ $(command -v sudo) == "$HOME/sudo" ]]
printf '%s\n' 'cat prova' 'echo nao-publicar' >preparar-https.sh
for caso in sucesso truncado duplicado misto distribuicao desconhecido "${motivos[@]}"; do
    case "$caso" in
        sucesso) cp caso-sucesso/log prova ;;
        truncado) head -1 caso-sucesso/log >prova ;;
        duplicado) cat caso-sucesso/log caso-sucesso/log >prova ;;
        misto) cat caso-sucesso/log caso-recuo/log >prova ;;
        desconhecido)
            cp caso-sucesso/log prova
            echo 'Arturo HTTPS: falha em caddy-nao-publicar.' >>prova ;;
        distribuicao)
            cp caso-sucesso/log prova
            echo 'Arturo PostgreSQL: falha na distribuição isolada.' >>prova ;;
        *)
            cp caso-sucesso/log prova
            grep -Fx "Arturo HTTPS: falha em caddy-$caso." "caso-$caso/log" >>prova ;;
    esac
    rc=0
    tar -cf - preparar-https.sh prova | bash "$DIR/receber.sh" https >retorno 2>&1 || rc=$?
    if grep -Fq nao-publicar retorno; then exit 1; fi
    if [[ $caso == sucesso ]]; then
        [[ $rc == 0 ]]
        cmp prova retorno
    else
        [[ $rc != 0 ]]
        case "$caso" in
            truncado|duplicado|misto|desconhecido) : ;;
            *) cmp prova retorno ;;
        esac
    fi
    echo "OK receptor HTTPS $caso"
done

# Nem mesmo um retorno bem formado permite anunciar uma instalação contraditória.
cat >aceite <<'MARCOS'
Arturo Web: manifesto Ed25519, revisão e inventário validados.
Arturo Web (local): versão, banco, cadastro fechado, login e saída conferidos.
Arturo Web (https): versão, banco, cadastro fechado, login e saída conferidos.
Arturo pessoal e serviços BAP preservados.
Arturo Web pronto na origem. O redirecionamento público permanece inalterado.
MARCOS
printf 'VM1.%032d.%087d\n' 1 2 >modelo
for caso in sucesso incompleto duplicado distribuicao recuo erro; do
    cp aceite prova
    printf '%s\n' 'cat prova' 'echo nao-publicar' 'cp modelo retorno' >instalar.sh
    case "$caso" in
        incompleto) grep -v '(https)' aceite >prova ;;
        duplicado) cat aceite >>prova ;;
        distribuicao) echo 'Arturo PostgreSQL: falha na distribuição isolada.' >>prova ;;
        recuo) echo 'Falha no Arturo Web, etapa postgresql. Conferindo recuo.' >>prova ;;
        erro) echo 'exit 1' >>instalar.sh ;;
    esac
    rc=0
    tar -cf - instalar.sh prova modelo | bash "$DIR/receber.sh" >saida 2>&1 || rc=$?
    if grep -Fq nao-publicar saida; then exit 1; fi
    if [[ $caso == sucesso ]]; then
        [[ $rc == 0 ]]
        { cat aceite; printf '::notice title=Arturo Web::%s\n' "$(<modelo)"; } | cmp - saida
    else
        [[ $rc != 0 ]]
        if grep -Fq '::notice' saida; then exit 1; fi
    fi
    echo "OK receptor instalação $caso"
done
