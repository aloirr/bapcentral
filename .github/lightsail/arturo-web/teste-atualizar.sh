#!/usr/bin/env bash
# Falhas injetadas sem root. Jamais chama o gerenciador de serviços do computador.
# shellcheck source-path=SCRIPTDIR
set -euo pipefail
umask 077
[[ $EUID != 0 ]]
DIR=$(cd "$(dirname "$0")" && pwd)
cd "$DIR"
if (($#)); then
    # shellcheck source=atualizar.sh
    source ./atualizar.sh
    caso=$1
    cd "$2"
    bpg_unidade=arturo-web-pg.service bpg_dados=$PWD
    passo() {
        echo "$1" >>passos
        if [[ $caso == sinal && $1 == provar ]]; then kill -TERM "$$"; fi
        [[ $1 != "$caso" ]]
    }
    # Funções de segurança e do trap EXIT são acionadas indiretamente.
    # shellcheck disable=SC2329
    systemctl() { exit 91; }
    existentes() { echo anterior; }
    # shellcheck disable=SC2329
    bpg_proprio() { return 0; }
    # shellcheck disable=SC2329
    preservados() { return 0; }
    conferir_vizinhos() {
        if [[ -e reaberto && $caso == vizinhos ]]; then return 1; fi
    }
    python3() {
        [[ $1 == -I && $# == 3 ]]
        if [[ $2 == sonda.py && $3 == credenciais && $caso == *-envio ]]; then
            passo credenciais
            case $caso in
                pasta-envio) return 20 ;;
                destino-envio) return 21 ;;
                remetente-envio) return 22 ;;
                chave-envio) return 23 ;;
            esac
        fi
        case $2 in
            entrega.py|sonda.py) passo "$3" ;;
            envio.py)
                [[ $3 == conferir ]]
                if [[ -f segundo ]]; then passo recibo3
                elif [[ -f primeiro ]]; then touch segundo; passo recibo2
                else touch primeiro; passo recibo1; fi ;;
            *) return 1 ;;
        esac
    }
    recursos() { passo recursos; }
    servico_original() { passo servicos; }
    sem_ocupantes() { passo ausente; }
    banco_origem() { passo origem; }
    banco_espaco() { passo espaco; }
    provar_envio() { passo mensagem; }
    preparar_copia() { passo preparo; }
    habilitar_envio() { passo emissor; }
    parar_web() {
        if [[ -f interromper ]]; then passo suspender; [[ $caso != falha_parar ]]
        else touch interromper; passo parar; fi
    }
    banco_copiar() { passo copiar; }
    executar_isolado() { passo "$1"; }
    banco_migrado() { passo dados; }
    provar_copia() { passo provar; }
    trocar_versao() { passo trocar; }
    conferir_socket() { passo socket; }
    servico_seguro() { if [[ ! -e recuando ]]; then passo unidade; fi; }
    web_iniciar() {
        if [[ $abertura == 1 ]]; then touch reaberto; passo abrir; [[ $caso != falha_parar ]]
        else passo restaurar; fi
    }
    habilitar_web() {
        if [[ $abertura == 1 ]]; then passo habilitar; else passo reabilitar; fi
    }
    # shellcheck disable=SC2329
    parar_novas() { touch recuando; passo encerrar; }
    # shellcheck disable=SC2329
    restaurar_versao() { passo versao; }
    # shellcheck disable=SC2329
    banco_restaurar() { passo banco; [[ $caso != recuo ]]; }
    # shellcheck disable=SC2329
    esquema_anterior() { passo esquema; }
    # shellcheck disable=SC2329
    limpar_novas() { passo limpar; }
    if [[ $caso == recuo ]]; then provar_copia() { return 1; }; fi
    case $caso in
        enviar|mensagem|*-envio) atualizar provar-envio ;;
        *) atualizar atualizar ;;
    esac
    exit 0
fi

p=$(mktemp -d)
trap 'rm -rf -- "$p"' EXIT
cd "$p"
antes=(conferir-070 extrair-atualizacao recursos servicos ausente origem credenciais recibo1 espaco preparo emissor recibo2)
durante=(parar copiar migrar dados provar trocar socket unidade recibo3)
depois=(abrir local https habilitar)
ordem=("${antes[@]}" "${durante[@]}" "${depois[@]}")
printf '%s\n' "${ordem[@]}" >esperado
itens=(pasta-envio destino-envio remetente-envio chave-envio)
for caso in "${ordem[@]}" "${itens[@]}" sinal recuo vizinhos falha_parar enviar mensagem sucesso; do
    mkdir "$caso"
    rc=0
    bash "$DIR/teste-atualizar.sh" "$caso" "$p/$caso" >"$caso/log" 2>&1 || rc=$?
    if [[ $caso == enviar ]]; then
        test "$rc" = 0
        printf '%s\n' conferir-070 extrair-atualizacao recursos servicos ausente origem credenciais mensagem |
            cmp - enviar/passos
        test "$(wc -l <enviar/log)" = 3
        continue
    fi
    if [[ $caso == sucesso ]]; then
        test "$rc" = 0
        cmp esperado sucesso/passos
        test "$(wc -l <sucesso/log)" = 6
        continue
    fi
    test "$rc" = 1
    grep -Fq 'Arturo 0.10.0: falha em ' "$caso/log"
    if [[ $caso == *-envio ]]; then
        grep -Fxq "Arturo 0.10.0: falha em $caso." "$caso/log"
        ! grep -Exq 'mensagem|parar|copiar|migrar|abrir|recibo1' "$caso/passos" || exit 1
    fi
    if [[ $caso == recuo ]]; then
        grep -q 'recuo incerto' "$caso/log"
        ! grep -qx restaurar "$caso/passos" || exit 1
    elif [[ -f $caso/reaberto ]]; then
        if [[ $caso == falha_parar ]]; then grep -q 'recuo incerto' "$caso/log"
        else grep -q 'abertura iniciada' "$caso/log"; fi
        printf 'suspender\nencerrar\n' | cmp - <(tail -2 "$caso/passos")
        ! grep -qxE 'banco|restaurar|limpar|versao' "$caso/passos" || exit 1
    elif [[ -f $caso/interromper ]]; then
        grep -q 'estado anterior conferido' "$caso/log"
        printf '%s\n' encerrar suspender versao banco esquema limpar restaurar reabilitar anterior |
            cmp - <(tail -9 "$caso/passos")
    else
        ! grep -qxE 'parar|copiar|migrar|abrir' "$caso/passos" || exit 1
        grep -q 'estado anterior conferido' "$caso/log"
    fi
done
echo 'OK ordem, pré-requisitos, sinal, falhas antes e após a abertura e recuo incompleto'

# Emular o receptor sem sudo. Só os marcos exatos saem do canal de diagnóstico.
mkdir fachada entrega
export HOME=$p/fachada
cat >fachada/id <<'SH'
#!/bin/sh
test "$1" = -un && echo ubuntu
SH
cat >fachada/sudo <<'SH'
#!/bin/bash
set -eu
[[ $1 == -n && $2 == /usr/bin/env && $3 == -i && $5 == /bin/bash &&
   $6 == -c && $8 == -- && $# == 9 && ( $9 == atualizar || $9 == provar-envio ) ]]
comando=${7/\/run\/arturo-web./\$HOME\/arturo-web.}
[[ $comando != *'/run/arturo-web.'* ]]
shift 8
exec /bin/bash -c "$comando" -- "$@"
SH
chmod 0700 fachada/id fachada/sudo
export PATH="$HOME:$PATH"
[[ $(command -v sudo) == "$HOME/sudo" ]]
printf 'cat log\necho nao-publicar\n' >atualizar.sh
for caso in sucesso truncado duplicado misto desconhecido destinatario credenciais https sinal enviar invertido "${itens[@]}"; do
    modo=atualizar
    membros=(atualizar.sh log entrega)
    case "$caso" in
        sucesso) cp sucesso/log log ;;
        enviar) modo=provar-envio; cp enviar/log log ;;
        *-envio) modo=provar-envio; cp "$caso/log" log; echo 'Arturo 0.10.0: falha em chave-envio.nao-publicar.' >>log ;;
        invertido) modo=provar-envio; cp sucesso/log log ;;
        desconhecido) cp sucesso/log log; echo 'Arturo 0.10.0: falha em nao-publicar.' >>log ;;
        truncado) head -5 sucesso/log >log ;;
        duplicado) cat sucesso/log sucesso/log >log ;;
        misto) cat sucesso/log sinal/log >log ;;
        destinatario) cp sucesso/log log; touch destinatario; membros+=(destinatario) ;;
        *) cp "$caso/log" log ;;
    esac
    rc=0
    tar -cf - "${membros[@]}" | bash "$DIR/receber.sh" "$modo" >retorno 2>&1 || rc=$?
    if grep -Fq nao-publicar retorno; then exit 1; fi
    if [[ $caso == sucesso || $caso == enviar ]]; then test "$rc" = 0; cmp log retorno
    else
        test "$rc" != 0
        case "$caso" in
            credenciais|https|sinal) grep -q 'falha em' retorno ;;
            *-envio) cmp "$caso/log" retorno ;;
        esac
    fi
done
echo 'OK receptor fechado, saída privada, falhas, marcos faltantes, mistos e repetidos'

biblioteca=$DIR
# Resíduos da atualização anterior impedem o avanço, sem limpeza ou parada.
(
    cd "$biblioteca"
    # shellcheck source=atualizar-servico.sh
    source ./atualizar-servico.sh
    web_base=$p/residuos web_unit=$p/unidades web_conf=$p/configuracao
    preparar_host() { :; }
    inicializar_atualizacao
    ocupado=''
    ausente() { [[ $1 != "$ocupado" ]]; }
    ss() { :; }
    systemctl() {
        case $1 in
            show) if [[ $5 == "$ocupado" ]]; then echo loaded; else echo not-found; fi ;;
            list-units) return 0 ;;
            *) exit 92 ;;
        esac
    }
    sem_ocupantes
    for ocupado in "$web_base/nova-080" "$web_conf/recibo-080" "$web_base/iniciar-080.sh" \
        arturo-web-{prova,esquema}-080.service arturo-mail-{rede,prova}-080.service; do
        if sem_ocupantes; then exit 1; fi
    done
    ocupado=$mail_conf/prova-080
    sem_ocupantes
)
echo 'OK restos da 0.8.0 bloqueiam o avanço e o recibo antigo permanece isolado'

# Executar as funções reais de troca em caminhos descartáveis. Um objeto
# alheio não pode ser removido, mesmo que ocupe o nome que nós criamos.
(
    cd "$biblioteca"
    # shellcheck source=atualizar-servico.sh
    source ./atualizar-servico.sh
    cd "$p"
    web_base=$p/app web_unit=$p/unidades web_conf=$p/conf
    preparar_host() { :; }
    inicializar_atualizacao
    mkdir -p "$web_base/versao" "$nova" "$web_unit" "$recibo"
    touch "$web_base/versao/antiga" "$nova/nova"
    velha=$(identidade "$web_base/versao")
    registrar "$nova"
    nova_id=$(identidade "$nova")
    registrar "$recibo"
    trocar_versao
    [[ -e $anterior/antiga && -e $web_base/versao/nova ]]
    python3() { [[ $* == '-I entrega.py conferir-070' ]]; }
    restaurar_versao
    [[ -e $web_base/versao/antiga && -e $nova/nova ]]
    mv "$recibo" "$p/original"
    mkdir "$recibo"
    if limpar_novas; then exit 1; fi
    [[ -d $recibo ]]
    rmdir "$recibo"
    mv "$p/original" "$recibo"
    limpar_novas
    [[ ! -e $nova && ! -e $recibo && -e $web_base/versao/antiga ]]
)
echo 'OK troca e restauração de diretórios no mesmo volume, proteção por dispositivo e inode'

# Uma falha no link de inicialização não pode impedir a contenção da escrita.
(
    cd "$biblioteca"
    # shellcheck source=atualizar-servico.sh
    source ./atualizar-servico.sh
    servico_seguro() { return 0; }
    ss() { [[ $caso != porta ]] || echo ocupada; }
    systemctl() {
        case "$1" in
            --no-reload) [[ $caso != desabilitar ]] ;;
            is-enabled) if [[ $caso == consultar ]]; then echo enabled; else echo disabled; fi ;;
            stop) touch "$p/stop-$caso"; [[ $caso != parada ]] ;;
            show) echo inactive ;;
            *) return 1 ;;
        esac
    }
    for caso in desabilitar consultar parada porta; do
        if parar_web; then exit 1; fi
        [[ -e $p/stop-$caso ]]
    done
    caso=normal
    parar_web
    DIR=$p
    # shellcheck disable=SC2329
    systemd-run() { printf '%s\n' "$@" >"$p/argumentos"; cat >/dev/null; }
    emissor_transitorio envio
    test "$(grep -c '^LoadCredential=' "$p/argumentos")" = 3
    grep -qx DynamicUser=yes "$p/argumentos"
    grep -qx IPAddressDeny=link-local "$p/argumentos"
    emissor_transitorio rede </dev/null
    ! grep -q LoadCredential "$p/argumentos" || exit 1
    grep -qx IPAddressDeny=127.0.0.1/32 "$p/argumentos"
)
echo 'OK contenção de falhas independentes, leitura isolada e ausência de chave na prova de rede'
