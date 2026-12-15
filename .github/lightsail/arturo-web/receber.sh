#!/usr/bin/env bash
# Comando fechado do executor. O tar de transporte é montado no executor com
# nomes fixos. O tar.zst interno permanece opaco até a segunda conferência.
set -euo pipefail
umask 077
[[ $# == 0 && $(id -un) == ubuntu ]]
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
    rc=0
    timeout --kill-after=180s 340s /bin/bash instalar.sh </dev/null >resultado 2>&1 || rc=$?
    grep -Ex \
        -e "Arturo Web: manifesto Ed25519, revisão e inventário validados\." \
        -e "Arturo Web \((local|https)\): versão, banco, cadastro fechado, login e saída conferidos\." \
        -e "Arturo pessoal e serviços BAP preservados\." \
        -e "Arturo Web pronto na origem\. O redirecionamento público permanece inalterado\." \
        -e "Falha no Arturo Web, etapa [a-z-]+\. Conferindo recuo\." \
        -e "Recuo incompleto\. Inspeção obrigatória antes de qualquer nova operação\." \
        -e "Falha na conferência do Arturo pessoal ou do BAP\." \
        -e "Caddy sem recarga segura\. Pré-provisione o bloco HTTPS do Arturo\." \
        -e "Faltam os binários locais completos do PostgreSQL 16 ou 17\." resultado || rc=1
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
'
# Não soltar a trava do ubuntu enquanto o instalador ainda estiver em execução.
flock -u 8
