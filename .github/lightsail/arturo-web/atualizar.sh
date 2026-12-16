#!/usr/bin/env bash
# Operação única 0.7.0 → 0.10.0. O receptor limpa a área privada de transporte.
# shellcheck source-path=SCRIPTDIR
set -euo pipefail
umask 077
# shellcheck source=atualizar-servico.sh
source ./atualizar-servico.sh

interrompido=0 abertura=0 etapa=origem
conferir_vizinhos() {
    preservados && proxy_mesmo_processo && proxy_confere "$proxy_novo" && bpg_proprio
}

restabelecer() {
    parar_novas || return 1
    if ((interrompido)); then
        parar_web && restaurar_versao && bpg_proprio && banco_restaurar || return 1
        esquema_anterior || return 1
    fi
    limpar_novas || return 1
    if ((interrompido)); then
        conferir_vizinhos && servico_seguro && web_iniciar && habilitar_web || return 1
    fi
    python3 -I sonda.py anterior && preservados
}

encerrar_atualizacao() {
    local rc=$? incerto=0
    trap - EXIT
    trap '' HUP INT TERM PIPE
    set +e
    if ((rc == 0)); then
        if conferir_vizinhos; then
            echo 'Arturo pessoal e serviços BAP preservados.'
            exit 0
        fi
        rc=1
    fi
    printf 'Arturo 0.10.0: falha em %s.\n' "$etapa"
    if ((abertura)); then
        # A porta pública pode ter recebido gravações. Congelar, conservar os
        # dois bancos e as duas versões e exigir decisão humana.
        parar_web || incerto=1
        parar_novas || incerto=1
        preservados || incerto=1
        if ((incerto == 0)); then
            echo 'Arturo 0.10.0: abertura iniciada, inspeção obrigatória.'
        else
            echo 'Arturo 0.10.0: recuo incerto, inspeção obrigatória.'
        fi
    elif restabelecer; then
        echo 'Arturo 0.10.0: estado anterior conferido.'
    else
        echo 'Arturo 0.10.0: recuo incerto, inspeção obrigatória.'
    fi
    exit "$rc"
}

atualizar() {
    anteriores+=("$bpg_unidade")
    if ! antes=$(existentes) || [[ -z $antes ]]; then
        echo 'Arturo 0.10.0: falha em origem.'
        return 1
    fi
    trap encerrar_atualizacao EXIT
    trap 'exit 1' HUP INT TERM
    etapa=entregas
    python3 -I entrega.py conferir-070
    python3 -I entrega.py extrair-atualizacao
    etapa=recursos
    recursos
    etapa=servicos
    servico_original
    sem_ocupantes
    etapa=banco
    banco_origem
    conferir_vizinhos
    echo 'Arturo 0.10.0: entregas, banco e serviços anteriores conferidos.'

    etapa=credenciais
    python3 -I sonda.py credenciais || {
        case $? in
            20) etapa='pasta-envio' ;;
            21) etapa='destino-envio' ;;
            22) etapa='remetente-envio' ;;
            23) etapa='chave-envio' ;;
        esac
        return 1
    }
    if [[ $1 == provar-envio ]]; then
        etapa=envio
        provar_envio
        conferir_vizinhos
        echo 'Arturo 0.10.0: mensagem de teste aceita pelo provedor. Aguardar confirmação do titular.'
        return 0
    fi
    etapa=comprovante
    python3 -I envio.py conferir
    etapa=recursos
    banco_espaco "$bpg_dados"
    etapa=envio
    preparar_copia
    habilitar_envio
    conferir_vizinhos
    echo 'Arturo 0.10.0: credenciais locais, isolamento e transporte do envio conferidos.'

    etapa=comprovante
    python3 -I envio.py conferir
    etapa=parada
    interrompido=1
    parar_web
    etapa=copia
    banco_copiar
    etapa=migracao
    executar_isolado migrar
    banco_migrado
    echo 'Arturo 0.10.0: cópia migrada, dados preservados e sessões revogadas.'
    etapa=candidato
    provar_copia
    conferir_vizinhos
    echo 'Arturo 0.10.0: primeiro acesso sem sessão conferido em porta isolada.'

    etapa=troca
    trocar_versao
    conferir_socket
    servico_seguro
    etapa=comprovante
    python3 -I envio.py conferir
    etapa=abertura
    abertura=1
    web_iniciar
    python3 -I sonda.py local
    etapa=https
    python3 -I sonda.py https
    conferir_vizinhos
    etapa=aceite
    habilitar_web
    echo 'Arturo 0.10.0: HTTPS, painel e cadastro fechado conferidos.'
}

if [[ ${BASH_SOURCE[0]} == "$0" ]]; then
    [[ $# == 1 && ( $1 == atualizar || $1 == provar-envio ) ]]
    inicializar_atualizacao
    # shellcheck source=atualizar-banco.sh
    source "$DIR/atualizar-banco.sh"
    atualizar "$1"
fi
