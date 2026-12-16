#!/usr/bin/env bash
# Janela explícita para o Caddy com admin off e sem recarga por sinal.
# Apenas o proxy muda de processo. Não instala o servidor nem inicializa banco.
# shellcheck source-path=SCRIPTDIR
set -euo pipefail
umask 077
readonly unidade_proxy=/etc/systemd/system/bap-proxy.service
readonly hash_unidade=b8c8fd4596594eb11be10f140a28a459b72d0a038831c71239752f6557a6e088

# Ler a propriedade por inteiro. Uma consulta sem erro também pode omiti-la.
ler_recarga() {
    local -n estado=$1
    proxy_passo consulta-recarga
    estado=$(systemctl show -p NeedDaemonReload --value bap-proxy.service) || return 1
    proxy_passo estado-recarga
    [[ $estado == yes || $estado == no ]]
}

# Outra unidade pode propagar o reinício mesmo sem mudar o arquivo do proxy.
# Conferir os dois sentidos em todas as fases, inclusive antes de um recuo.
relacoes_proxy() {
    local campos=Names,Wants,Requires,Requisite,BindsTo,Upholds,Conflicts,ConsistsOf,PropagatesStopTo,OnFailure,OnSuccess,RequiredBy,BoundBy,RequisiteOf,ConflictedBy,UpheldBy
    systemctl show -p "$campos" --all bap-proxy.service | python3 -I -c '
import sys

def exigir(ok):
    if not ok:
        sys.exit(1)

dados = {}
for linha in sys.stdin:
    chave, separador, valor = linha.rstrip("\n").partition("=")
    exigir(separador and chave not in dados)
    dados[chave] = sorted(valor.split())
exigir(set(dados) == set(sys.argv[1].split(",")))
exigir(dados["Names"] == ["bap-proxy.service"])
# Por padrão o systemd conflita a unidade com o desligamento da máquina.
exigir(dados["Conflicts"] in ([], ["shutdown.target"]))
for chave in dados.keys() - {"Names", "Wants", "Requires", "Conflicts"}:
    exigir(not dados[chave])
# A ordem das propriedades e dos destinos pode mudar durante a releitura.
for chave in sorted(dados):
    print(chave, *dados[chave])
' "$campos"
}

unidade_original() {
    local valor
    proxy_arquivo "$unidade_proxy" "$hash_unidade" unidade || return 1
    proxy_passo consulta-caminho
    valor=$(systemctl show -p FragmentPath --value bap-proxy.service) || return 1
    proxy_passo caminho
    [[ $valor == "$unidade_proxy" ]] || return 1
    ler_recarga valor || return 1
    proxy_passo recarga
    [[ $valor == "${1-no}" ]] || return 1
    proxy_passo consulta-complementos
    # Com --value, uma propriedade ausente também pode parecer uma lista vazia.
    valor=$(systemctl show -p DropInPaths --all bap-proxy.service) || return 1
    [[ $valor == DropInPaths=* ]] || return 1
    proxy_passo complementos
    [[ $valor == DropInPaths= ]] || return 1
    proxy_passo relacoes
    valor=$(relacoes_proxy) || return 1
    [[ -n $valor && ( -z $relacoes_iniciais || $valor == "$relacoes_iniciais" ) ]] || return 1
    relacoes_iniciais=$valor
}

# As referências abertas impedem o reuso de inodes após uma troca alheia.
mesmo_arquivo() {
    [[ -f $1 && ! -L $1 && $1 -ef /proc/self/fd/$2 ]]
}

# O gerente ainda pode desconhecer complementos novos em disco. Conferir
# também diretórios globais, por prefixo, geradores e unidades transitórias.
sem_sobreposicoes() {
    local caminhos
    caminhos=$(systemctl show -p UnitPath --all) || return 1
    python3 -I -c '
from pathlib import Path
import sys

def exigir(ok):
    if not ok:
        sys.exit(1)

linha = sys.argv[1]
exigir(linha.startswith("UnitPath=") and "\n" not in linha)
raizes = linha.removeprefix("UnitPath=").split()
exigir({"/etc/systemd/system", "/run/systemd/system", "/usr/lib/systemd/system"} <= set(raizes))
unidade = "bap-proxy.service"
for raiz in raizes:
    exigir(Path(raiz).is_absolute() and "\\" not in raiz)
    for nome in (unidade, unidade+".d", "bap-.service.d", "service.d",
                 unidade+".wants", unidade+".requires", unidade+".upholds"):
        if raiz == "/etc/systemd/system" and nome == unidade:
            continue
        try:
            (Path(raiz) / nome).lstat()
        except FileNotFoundError:
            continue
        sys.exit(1)
' "$caminhos"
}

# Comparar os mesmos arquivos abertos, inclusive os dois candidatos ao rename.
conferir_troca() {
    preservados
    systemctl is-active --quiet bap-proxy.service
    proxy_http '200|'
    proxy_identificar
    [[ $proxy_pid == "$inicial" ]]
    unidade_original "$1"
    proxy_confere "$proxy_base"
    proxy_arquivo "$recuo" "$proxy_base" arquivo
    proxy_arquivo "$novo" "$proxy_novo" arquivo
    mesmo_arquivo "$recuo" 4
    mesmo_arquivo "$novo" 7
    mesmo_arquivo "$proxy_dir/Caddyfile" 5
}

# A unidade é Type=simple. Aguardar o exec e as sondas antes de aceitar o PID.
reiniciar_proxy() {
    local anterior=$proxy_pid limite
    unidade_original && proxy_confere "$1" && mesmo_arquivo "$proxy_dir/Caddyfile" "$3" || return 1
    systemctl --job-mode=fail restart bap-proxy.service || return 1
    limite=$((SECONDS + 18))
    while ((SECONDS < limite)); do
        if systemctl is-active --quiet bap-proxy.service && proxy_identificar &&
            [[ $proxy_pid != "$anterior" ]] && proxy_http "$2" && preservados; then
            proxy_mesmo_processo && proxy_confere "$1" && unidade_original &&
                mesmo_arquivo "$proxy_dir/Caddyfile" "$3" || return 1
            return 0
        fi
        sleep 1
    done
    return 1
}

# O arquivo de recuo é validado antes do primeiro rename. Mesmo uma interrupção
# entre o rename e o reinício passa pela identificação do inode desta execução.
repor_https() {
    ((troca)) || return 0
    if mesmo_arquivo "$novo" 7; then
        mesmo_arquivo "$proxy_dir/Caddyfile" 5 && proxy_confere "$proxy_base"
        return
    fi
    # Validar a cópia antes da última conferência do arquivo ativo. Outro
    # operador pode ter substituído o Caddyfile durante a validação do Caddy.
    [[ -n $recuo ]] && proxy_validar_arquivo "$recuo" "$proxy_base" &&
        proxy_confere "$proxy_novo" &&
        mesmo_arquivo "$recuo" 4 && mesmo_arquivo "$proxy_dir/Caddyfile" 7 &&
        mv -T "$recuo" "$proxy_dir/Caddyfile" && proxy_confere "$proxy_base" || return 1
    if [[ $proxy_pid == "$inicial" ]] && proxy_mesmo_processo &&
        proxy_http '200|' && preservados && unidade_original; then
        return 0
    fi
    reiniciar_proxy "$proxy_base" '200|' 4
}

finalizar_https() {
    local rc=$? falha=0
    trap - EXIT
    trap '' HUP INT TERM PIPE
    set +e
    if ((rc != 0)); then
        printf 'Arturo HTTPS: falha em %s.\n' "$etapa" >&2
        repor_https || falha=1
        if [[ -n $antes ]] && ! preservados; then falha=1; fi
        if ((falha)); then
            echo 'Arturo HTTPS: recuo incerto, inspeção obrigatória.' >&2
            exit 1
        fi
        if ((troca)) && mesmo_arquivo "$proxy_dir/Caddyfile" 4; then
            echo 'Arturo HTTPS: configuração anterior restabelecida.'
        fi
    fi
    if [[ -n $novo && ( -e $novo || -L $novo ) ]]; then
        mesmo_arquivo "$novo" 7 && rm -f -- "$novo" || falha=1
    fi
    if [[ -n $recuo && ( -e $recuo || -L $recuo ) ]]; then
        mesmo_arquivo "$recuo" 4 && rm -f -- "$recuo" || falha=1
    fi
    if ((falha)); then
        if ((rc == 0)); then
            echo 'Arturo HTTPS: configuração aplicada, limpeza pendente, inspeção obrigatória.' >&2
        else
            echo 'Arturo HTTPS: limpeza pendente, inspeção obrigatória.' >&2
        fi
        exit 1
    fi
    if ((rc == 0)); then
        echo 'Arturo pessoal e serviços BAP preservados.'
        echo 'Arturo HTTPS: certificado, redirecionamento e destino 502 conferidos.'
    fi
    exit "$rc"
}

preparar_https() {
    [[ $# == 0 || ( $# == 1 && $1 == https-reler ) ]] || return 1
    local recarga=no
    etapa=servicos antes='' novo='' recuo='' troca=0 relacoes_iniciais=''
    # Conservar o canal de resultado inclusive se uma validação redirecionar a saída.
    exec 6>&1
    trap 'finalizar_https >&6 2>&6' EXIT
    trap 'exit 1' HUP INT TERM
    # existentes inclui as quatro sondas HTTPS do BAP. A identidade do proxy é
    # verificada separadamente porque só ele pode trocar de PID nesta operação.
    anteriores=("${permanentes[@]}")
    antes=$(existentes)
    [[ -n $antes ]]
    etapa=recursos
    recursos
    web_preverificar
    etapa=postgresql
    banco_preverificar
    etapa=caddy-inicial
    if [[ ${1:-} == https-reler ]]; then ler_recarga recarga; fi
    unidade_original "$recarga"
    proxy_passo servico
    systemctl is-active --quiet bap-proxy.service
    proxy_identificar
    inicial=$proxy_pid
    proxy_confere "$proxy_base"
    proxy_passo abertura
    exec 5<"$proxy_dir/Caddyfile"
    proxy_http '200|'
    # O executável extraído dos pacotes Ubuntu 24.04 de Caddy 2.6.2
    # imprime exatamente "2.6.2". Erro de consulta nunca permite reinício.
    etapa=versao
    local versao
    versao=$(proxy_caddy version)
    [[ $versao == 2.6.2 ]]

    etapa=arquivos
    novo=$(mktemp "$proxy_dir/.arturo-novo.XXXXXXXX")
    exec 7<"$novo"
    recuo=$(mktemp "$proxy_dir/.arturo-recuo.XXXXXXXX")
    exec 4<"$recuo"
    cat <&5 >"$recuo"
    cat "$proxy_dir/ativo" "$DIR/virtualhost.caddy" >"$novo"
    chmod 0644 "$novo" "$recuo"
    proxy_validar_arquivo "$recuo" "$proxy_base"
    proxy_validar_arquivo "$novo" "$proxy_novo"
    if [[ $recarga == yes ]]; then
        # Alcance global, uma vez e apenas com autorização. A releitura não é
        # desfeita pelo recuo do Caddy. Qualquer divergência impede a troca.
        etapa='antes-releitura'
        [[ ${1:-} == https-reler ]]
        sem_sobreposicoes
        conferir_troca yes
        etapa=releitura
        systemctl daemon-reload
        etapa='apos-releitura'
        sem_sobreposicoes
        conferir_troca no
        echo 'Arturo HTTPS: systemd relido e conferido.'
    else
        conferir_troca no
        if [[ ${1:-} == https-reler ]]; then
            echo 'Arturo HTTPS: releitura dispensada.'
        fi
    fi
    etapa=arquivos
    echo 'Arturo HTTPS: pré-requisitos conferidos.'
    troca=1
    mv -T "$novo" "$proxy_dir/Caddyfile"

    etapa=reinicio
    reiniciar_proxy "$proxy_novo" "308|https://$proxy_host/v1/saude" 7
    echo 'Arturo HTTPS: Caddy reiniciado e rotas BAP conferidas.'
    etapa=certificado
    # O TLS deve validar cadeia e nome, mas a porta 3411 continua desocupada.
    local prazo=$((SECONDS + 120))
    until proxy_https 502; do
        ((SECONDS < prazo))
        proxy_mesmo_processo
        preservados
        sleep 2
    done
    etapa=aceite
    web_preverificar
    proxy_http "308|https://$proxy_host/v1/saude"
    proxy_https 502
    preservados
    proxy_confere "$proxy_novo"
    unidade_original
    proxy_mesmo_processo
    mesmo_arquivo "$proxy_dir/Caddyfile" 7
}

if [[ ${BASH_SOURCE[0]} == "$0" ]]; then
    # shellcheck source=instalar.sh
    source "$PWD/instalar.sh"
    preparar_host
    preparar_https "$@"
fi
