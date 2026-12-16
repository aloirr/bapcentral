#!/usr/bin/env bash
# Comando fechado do executor. O tar de transporte é montado no executor com
# nomes fixos. O tar.zst interno permanece opaco até a segunda conferência.
set -euo pipefail
umask 077
[[ ( $# == 0 || ( $# == 1 && ( $1 == https || $1 == https-reler || $1 == atualizar || $1 == provar-envio || $1 == preparar-envio || $1 == configurar-envio ) ) ) && $(id -un) == ubuntu ]]
exec 8>>"$HOME/.bap-migracao.lock"
flock -n 8
sudo -n /usr/bin/env -i PATH=/usr/sbin:/usr/bin:/sbin:/bin /bin/bash -c '
    set -euo pipefail
    umask 077
    ulimit -c 0
    d=$(mktemp -d /run/arturo-web.XXXXXXXXXX)
    trap "rm -rf -- \"$d\"" EXIT
    trap "" PIPE
    trap "exit 1" HUP INT TERM
    cd "$d"
    tar --no-same-owner --no-same-permissions -xf -
    # Perder a sessão nunca deve interromper o recuo por um erro de escrita.
    # O resultado local é privativo de root. Só voltam marcadores e o retorno público validado.
    # Exigir a sequência completa da fase e rejeitar erro explícito mesmo com saída zero.
    conferir_marcos() {
        grep -aFxf esperado resultado >marcos || rc=1
        if grep -aEx "$@" -e "Arturo PostgreSQL: falha na distribuição isolada\." resultado >>marcos; then
            rc=1
        else
            [[ $? == 1 ]] || rc=1
        fi
        cmp -s esperado marcos || rc=1
        cat marcos
    }
    rc=0
    if [[ ${1:-} == preparar-envio || ${1:-} == configurar-envio ]]; then
        [[ $# == 1 && ! -e entrega && ! -e destinatario && ! -e postgresql ]]
        if [[ $1 == preparar-envio ]]; then
            [[ ! -e envelope && ! -L envelope ]]
        else
            [[ -f envelope && ! -L envelope ]]
        fi
        systemctl is-active --quiet arturo-web.service
        timeout 60 python3 -I -B provisionar.py "$1" </dev/null
        exit 0
    fi
    if [[ ${1:-} == atualizar || ${1:-} == provar-envio ]]; then
        [[ $# == 1 && ! -e destinatario && ! -e postgresql && ! -e preparar-https.sh && -d entrega ]]
        timeout --kill-after=180s 340s /bin/bash atualizar.sh "$1" </dev/null >resultado 2>&1 || rc=$?
        echo "Arturo 0.10.0: entregas, banco e serviços anteriores conferidos." >esperado
        if [[ $1 == provar-envio ]]; then
            echo "Arturo 0.10.0: mensagem de teste aceita pelo provedor. Aguardar confirmação do titular." >>esperado
        else
            cat >>esperado <<"MARCOS"
Arturo 0.10.0: credenciais locais, isolamento e transporte do envio conferidos.
Arturo 0.10.0: cópia migrada, dados preservados e sessões revogadas.
Arturo 0.10.0: primeiro acesso sem sessão conferido em porta isolada.
Arturo 0.10.0: HTTPS, painel e cadastro fechado conferidos.
MARCOS
        fi
        echo "Arturo pessoal e serviços BAP preservados." >>esperado
        # Rejeitar inclusive falhas desconhecidas ou marcos do outro modo.
        grep -aE "^(Arturo 0\.10\.0:|Arturo pessoal e serviços BAP)" resultado >recebidos || rc=1
        cmp -s esperado recebidos || rc=1
        conferir_marcos \
            -e "Arturo 0\.10\.0: falha em (origem|entregas|recursos|servicos|banco|credenciais|(pasta|destino|remetente|chave)-envio|comprovante|envio|parada|copia|migracao|candidato|troca|abertura|https|aceite)\." \
            -e "Arturo 0\.10\.0: (estado anterior conferido|recuo incerto, inspeção obrigatória|abertura iniciada, inspeção obrigatória)\."
        exit "$rc"
    fi
    if [[ ${1:-} == https || ${1:-} == https-reler ]]; then
        [[ $# == 1 && ! -e destinatario && ! -e entrega ]]
        opcao=()
        if [[ $1 == https-reler ]]; then opcao=(https-reler); fi
        timeout --kill-after=180s 340s /bin/bash preparar-https.sh "${opcao[@]}" </dev/null >resultado 2>&1 || rc=$?
        # Só o modo autorizado admite um destes dois marcos, exatamente uma vez.
        : >esperado
        grep -aE "^Arturo HTTPS: (systemd|releitura)" resultado >decisao || [[ $? == 1 ]] || rc=1
        if [[ $1 == https-reler ]]; then
            grep -aFx -e "Arturo HTTPS: systemd relido e conferido." \
                -e "Arturo HTTPS: releitura dispensada." decisao >esperado || rc=1
            [[ $(wc -l <esperado) == 1 ]] || rc=1
        fi
        cmp -s esperado decisao || rc=1
        cat >>esperado <<"MARCOS"
Arturo HTTPS: pré-requisitos conferidos.
Arturo HTTPS: Caddy reiniciado e rotas BAP conferidas.
Arturo pessoal e serviços BAP preservados.
Arturo HTTPS: certificado, redirecionamento e destino 502 conferidos.
MARCOS
        # Mesmo uma falha de nome desconhecido invalida os marcos de sucesso.
        # Somente os motivos literais abaixo podem sair da VM.
        if grep -aq "^Arturo HTTPS: falha em " resultado; then
            rc=1
        else
            [[ $? == 1 ]] || rc=1
        fi
        conferir_marcos \
            -e "Arturo HTTPS: falha em caddy-(unidade|modelo|arquivo)-(tipo|stat|dono|modo|vinculos|hash)\." \
            -e "Arturo HTTPS: falha em caddy-consulta-(caminho|recarga|complementos|pid|usuario|http)\." \
            -e "Arturo HTTPS: falha em caddy-(inicial|caminho|recarga|estado-recarga|complementos|relacoes|servico|diretorio|binario)\." \
            -e "Arturo HTTPS: falha em caddy-(pid|pid-alterado|usuario|executavel|comando|abertura|resposta-http)\." \
            -e "Arturo HTTPS: falha em (antes-releitura|releitura|apos-releitura)\." \
            -e "Arturo HTTPS: configuração anterior restabelecida\." \
            -e "Arturo HTTPS: falha em (servicos|recursos|postgresql|caddy|versao|arquivos|reinicio|certificado|aceite)\." \
            -e "Arturo HTTPS: (configuração aplicada, )?limpeza pendente, inspeção obrigatória\." \
            -e "Arturo HTTPS: recuo incerto, inspeção obrigatória\."
        exit "$rc"
    fi
    [[ $# == 0 && ! -e preparar-https.sh ]]
    timeout --kill-after=180s 340s /bin/bash instalar.sh </dev/null >resultado 2>&1 || rc=$?
    if grep -aq "^Arturo HTTPS:" resultado; then rc=1; else [[ $? == 1 ]] || rc=1; fi
    cat >esperado <<"MARCOS"
Arturo Web: manifesto Ed25519, revisão e inventário validados.
Arturo Web (local): versão, banco, cadastro fechado, login e saída conferidos.
Arturo Web (https): versão, banco, cadastro fechado, login e saída conferidos.
Arturo pessoal e serviços BAP preservados.
Arturo Web pronto na origem. O redirecionamento público permanece inalterado.
MARCOS
    conferir_marcos \
        -e "Falha no Arturo Web, etapa [a-z-]+\. Conferindo recuo\." \
        -e "Recuo incompleto\. Inspeção obrigatória antes de qualquer nova operação\." \
        -e "Falha na conferência do Arturo pessoal ou do BAP\." \
        -e "Caddy sem recarga segura\. Pré-provisione o bloco HTTPS do Arturo\."
    if ((rc == 0)); then
        # A anotação do run é pública. Nunca repassar texto arbitrário do SSH.
        # Exigir uma única linha ASCII de 124 bytes terminada por LF.
        export LC_ALL=C
        [[ $(wc -c <retorno) == 125 ]] &&
            IFS= read -r resposta <retorno &&
            [[ $resposta =~ ^VM1[.][0-9a-f]{32}[.][A-Za-z0-9_-]{87}$ ]] &&
            printf "::notice title=Arturo Web::%s\n" "$resposta" || rc=1
    fi
    if ((rc != 0)); then
        echo "Arturo Web falhou. Confira pré-requisitos, travas e estado antes de qualquer nova operação." >&2
    fi
    exit "$rc"
' -- "$@"
# Não soltar a trava do ubuntu enquanto o instalador ainda estiver em execução.
flock -u 8
