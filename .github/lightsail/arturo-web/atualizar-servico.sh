#!/usr/bin/env bash
# Bibliotecas carregadas pelo atualizador sob as duas travas de preparar_host.
# shellcheck source-path=SCRIPTDIR
readonly mail_base=/opt/arturo-mail mail_conf=/etc/arturo-mail mail_run=/run/arturo-mail
readonly socket_mail=arturo-mail.socket modelo_mail=arturo-mail@.service
readonly prova=arturo-web-prova-0100.service migracao=arturo-web-esquema-0100.service
readonly rede=arturo-mail-rede-0100.service teste_envio=arturo-mail-prova-0100.service
# shellcheck source=instalar.sh
source ./instalar.sh
inicializar_atualizacao() {
    preparar_host
    readonly nova="$web_base/nova-0100" anterior="$web_base/anterior-070" recibo="$web_conf/recibo-0100"
}
declare -A criados=()
velha='' nova_id='' relacoes_web='' recarga=0 mail_ativado=0 transitorias=0

ausente() { [[ ! -e $1 && ! -L $1 ]]; }
identidade() { [[ ! -L $1 ]] && stat -c '%d:%i' -- "$1"; }
registrar() { criados[$1]=$(identidade "$1"); }
proprio() {
    [[ -n ${criados[$1]:-} && $(identidade "$1") == "${criados[$1]}" ]]
}

servico_seguro() {
    local atuais
    web_proprio servir || return 1
    atuais=$(relacoes_seguras arturo-web.service) || return 1
    [[ -n $atuais && $atuais == "$relacoes_web" &&
        $(systemctl show -p NeedDaemonReload --value arturo-web.service) == no ]]
}

processo_local() {
    local unidade=$1 porta=$2 executavel=$3 pid escutas
    pid=$(systemctl show -p MainPID --value "$unidade") || return 1
    escutas=$(ss -H -lntp "sport = :$porta") || return 1
    [[ $pid =~ ^[1-9][0-9]*$ && $escutas != *$'\n'* && $escutas == *" 127.0.0.1:$porta "* &&
       $escutas == *"pid=$pid,"* && /proc/$pid/exe -ef $executavel ]]
}

servico_original() {
    local caminho unidade
    [[ ! -L $web_base && $(stat -c '%U:%G:%a' "$web_base") == root:arturo-web:750 ]]
    [[ ! -L $web_conf && $(stat -c '%u:%g:%a' "$web_conf") == 0:0:700 ]]
    for caminho in "$web_conf"/{servico.url,migracao.url,manifesto.json,manifesto.json.sig,chave,issue}; do
        [[ -f $caminho && ! -L $caminho && $(stat -c '%u:%g:%a:%h' "$caminho") == 0:0:600:1 ]]
    done
    for caminho in "$web_base"/{node,iniciar.sh,versao}; do
        [[ ! -L $caminho && $(stat -c '%U:%G' "$caminho") == root:arturo-web ]]
    done
    [[ $(stat -c %a "$web_base/node") == 750 && $(stat -c %a "$web_base/iniciar.sh") == 640 ]]
    printf '%s  %s\n' "$web_hash" "$web_base/node" | sha256sum --check --status -
    cmp -s iniciar.sh "$web_base/iniciar.sh"
    velha=$(identidade "$web_base/versao")
    web_inode=$(identidade "$web_unit/arturo-web.service")
    bpg_identidade=$(identidade "$bpg_arquivo")
    bpg_bin="$bpg_dist/usr/lib/postgresql/16/bin"
    bpg_ambiente=("LD_LIBRARY_PATH=$bpg_dist/usr/lib/x86_64-linux-gnu")
    relacoes_web=$(relacoes_seguras arturo-web.service)
    servico_seguro
    web_proprio migrar
    bpg_proprio
    bpg_acesso | cmp -s - "$bpg_dados/pg_hba.conf"
    processo_local arturo-web.service 3411 "$web_base/node"
    processo_local "$bpg_unidade" 55411 "$bpg_bin/postgres"
    for unidade in arturo-web.service "$bpg_unidade"; do
        systemctl is-active --quiet "$unidade"
        [[ $(systemctl is-enabled "$unidade") == enabled ]]
    done
    [[ $(systemctl show -p ActiveState --value arturo-web-migrar.service) == inactive ]]
    for unidade in "${anteriores[@]}" arturo-web{,-migrar}.service; do
        [[ $(systemctl show -p NeedDaemonReload --value "$unidade") == no ]]
    done
    proxy_identificar
    proxy_confere "$proxy_novo"
    proxy_http "308|https://$proxy_host/v1/saude"
    python3 -I sonda.py anterior
}

sem_ocupantes() {
    local caminho unidade escutas
    # Uma tentativa interrompida da 0.8.0 também exige inspeção. Só observar
    # os nomes anteriores, sem incluí-los nas rotinas de limpeza nem de parada.
    for caminho in "$nova" "$anterior" "$recibo" "$mail_base" "$mail_run" "$web_base/iniciar-candidato.sh" \
        "$web_base/nova-080" "$web_conf/recibo-080" "$web_base/iniciar-080.sh" \
        "$web_unit"/arturo-mail{.socket,@.service}{,.d} "$web_unit/sockets.target.wants/$socket_mail"; do
        ausente "$caminho" || return 1
    done
    for unidade in "$prova" "$migracao" "$rede" "$teste_envio" "$socket_mail" arturo-mail@prova.service \
        arturo-web-{prova,esquema}-080.service arturo-mail-{rede,prova}-080.service; do
        [[ $(systemctl show -p LoadState --value "$unidade") == not-found ]] || return 1
    done
    escutas=$(ss -H -lnt 'sport = :3412') || return 1
    [[ -z $escutas ]] && instancias_ausentes
}

instancias_ausentes() {
    local lista
    lista=$(systemctl list-units --all --plain --no-legend 'arturo-mail@*.service') && [[ -z $lista ]]
}

preparar_copia() {
    mkdir -m 0700 "$nova"
    registrar "$nova"
    cp -R -- "$DIR/validado/." "$nova/"
    chgrp -R arturo-web "$nova"
    chmod -R u=rwX,g=rX,o= "$nova"
    (cd "$nova" && sha256sum -c --strict --status SHA256SUMS)
    nova_id=${criados[$nova]}
    mkdir -m 0700 "$recibo"
    registrar "$recibo"
    install -m 0600 "$DIR"/entrega/{manifesto.json,manifesto.json.sig,chave,issue} "$recibo/"
    install -m 0640 -g arturo-web iniciar-candidato.sh "$web_base/iniciar-candidato.sh"
    registrar "$web_base/iniciar-candidato.sh"
    mkdir -m 0755 "$mail_base"
    registrar "$mail_base"
    install -m 0755 "$web_base/node" "$mail_base/node"
    install -m 0644 "$nova/apps/api/src/mailer.mjs" "$mail_base/mailer.mjs"
    cmp -s "$mail_base/node" "$web_base/node"
    cmp -s "$mail_base/mailer.mjs" "$DIR/validado/apps/api/src/mailer.mjs"
    systemd-analyze verify "$DIR/$socket_mail" "$DIR/$modelo_mail"
}

# Reutilizar os limites da unidade aprovada. A prova autorizada carrega as
# credenciais. O teste de DNS/TLS durante a atualização não recebe nenhuma.
emissor_transitorio() {
    local modo=$1 unidade linha
    local -a opcoes=()
    if [[ $modo == envio ]]; then unidade=$teste_envio; else unidade=$rede; fi
    while IFS= read -r linha; do
        case $linha in
            LoadCredential=*) [[ $modo == envio ]] || continue ;;
            IPAddressDeny=*|IPAddressAllow=*|DynamicUser=*|UMask=*|NoNewPrivileges=*|Protect*=*|Private*=*|\
            Restrict*=*|InaccessiblePaths=*|CapabilityBoundingSet=*|LimitCORE=*|MemoryMax=*|TasksMax=*) ;;
            *) continue ;;
        esac
        opcoes+=(-p "$linha")
    done <"$modelo_mail"
    local -a comando=(systemd-run --quiet --collect --wait --pipe --service-type=exec --unit="$unidade"
        "${opcoes[@]}" -p RuntimeMaxSec=15s -p TimeoutStopSec=1s)
    if [[ $modo == envio ]]; then
        "${comando[@]}" /usr/bin/python3 -I - <envio.py >"$DIR/recibo-envio"
    else
        [[ $modo == rede ]]
        "${comando[@]}" -p IPAddressDeny=127.0.0.1/32 "$mail_base/node" --input-type=module -
    fi
}

provar_envio() {
    python3 -I envio.py permitir
    transitorias=1
    emissor_transitorio envio
    python3 -I envio.py registrar <"$DIR/recibo-envio"
    python3 -I sonda.py anterior
}

# Bloquear ainda o endereço de teste local, já verificado acessível. Não
# sondar metadados nem enviar chave, endereço ou código no teste de DNS e TLS.
testar_rede() {
    emissor_transitorio rede <<'NODE'
import { connect } from "node:net";
const bloqueado = await new Promise(resolve => {
    const s = connect({host: "127.0.0.1", port: 3411});
    s.once("connect", () => { s.destroy(); resolve(false); });
    s.once("error", e => resolve(["EPERM", "EACCES", "ETIMEDOUT"].includes(e.code)));
    s.setTimeout(1800, () => { s.destroy(); resolve(true); });
});
if (!bloqueado) process.exit(1);
const res = await fetch("https://api.resend.com/", {
    method: "HEAD", redirect: "manual", signal: AbortSignal.timeout(6500)
});
if (res.status < 200 || res.status >= 500) process.exit(1);
NODE
}

unidade_email() {
    local arq=$1 unidade=$1 extras
    if [[ $arq == "$modelo_mail" ]]; then unidade=arturo-mail@prova.service; fi
    proprio "$web_unit/$arq" && cmp -s "$arq" "$web_unit/$arq" || return 1
    extras=$(systemctl show -p DropInPaths --value "$unidade") || return 1
    [[ -z $extras && $(systemctl show -p FragmentPath --value "$unidade") == "$web_unit/$arq" ]]
}

habilitar_envio() {
    local arq
    transitorias=1
    testar_rede
    python3 -I sonda.py anterior
    for arq in "$modelo_mail" "$socket_mail"; do
        (set -C; cat "$arq" >"$web_unit/$arq")
        registrar "$web_unit/$arq"
        chmod 0644 "$web_unit/$arq"
    done
    recarga=1
    systemctl daemon-reload
    unidade_email "$modelo_mail"
    unidade_email "$socket_mail"
    mail_ativado=1
    systemctl --no-reload enable "$socket_mail"
    systemctl start "$socket_mail"
    conferir_socket
    python3 -I sonda.py transporte
}

conferir_socket() {
    systemctl is-active --quiet "$socket_mail"
    [[ $(systemctl is-enabled "$socket_mail") == enabled ]]
    [[ ! -L $mail_run && $(stat -c '%u:%g:%a' "$mail_run") == 0:0:755 ]]
    [[ -S $mail_run/confirm.sock && ! -L $mail_run/confirm.sock &&
       $(stat -c '%U:%a' "$mail_run/confirm.sock") == arturo-web:600 ]]
}

executar_isolado() {
    local modo=$1 nome usuario cred
    local -a opcoes=()
    case $modo in
        migrar)
            nome=$migracao usuario=arturo-migrator cred=migracao
            opcoes=(--wait -p "LoadCredential=recipient:$mail_conf/recipient") ;;
        provar) nome=$prova usuario=arturo-web cred=servico ;;
        *) return 1 ;;
    esac
    systemd-run --quiet --collect --unit="$nome" --service-type=exec --uid="$usuario" --gid=arturo-web \
        --working-directory="$nova" -p "LoadCredential=banco:$web_conf/$cred.url" "${opcoes[@]}" \
        -p UMask=0077 -p NoNewPrivileges=yes -p ProtectSystem=strict -p ProtectHome=yes \
        -p PrivateTmp=yes -p PrivateDevices=yes -p ProtectKernelTunables=yes -p ProtectKernelModules=yes \
        -p ProtectControlGroups=yes -p RestrictSUIDSGID=yes -p 'RestrictAddressFamilies=AF_UNIX AF_INET AF_INET6' \
        -p IPAddressDeny=any -p IPAddressAllow=localhost -p 'CapabilityBoundingSet=' \
        -p 'InaccessiblePaths=-/opt/arturo -/opt/bap -/var/lib/arturo -/var/lib/bap' \
        -p LimitCORE=0 -p MemoryMax=384M -p TasksMax=64 -p RuntimeMaxSec=80s -p TimeoutStopSec=10s \
        -p StandardOutput=null -p StandardError=null /bin/bash "$web_base/iniciar-candidato.sh" "$modo"
}

parar_transitoria() {
    local estado
    estado=$(systemctl show -p LoadState --value "$1") || [[ $estado == not-found ]] || return 1
    [[ $estado != not-found ]] || return 0
    [[ $(systemctl show -p Transient --value "$1") == yes ]] || return 1
    systemctl stop "$1" && [[ $(systemctl show -p ActiveState --value "$1") == inactive ]]
}

provar_copia() {
    local escutas limite=$((SECONDS+25))
    executar_isolado provar
    while :; do
        escutas=$(ss -H -lntp 'sport = :3412')
        [[ -z $escutas ]] || break
        ((SECONDS < limite))
        sleep 1
    done
    processo_local "$prova" 3412 "$web_base/node"
    python3 -I sonda.py candidato
    parar_transitoria "$prova"
    banco_migrado
}

# O processo não deve voltar sozinho contra o banco errado após queda de energia.
parar_web() {
    local falha=0 escutas
    servico_seguro || return 1
    systemctl --no-reload disable arturo-web.service || falha=1
    [[ $(systemctl is-enabled arturo-web.service) == disabled ]] || falha=1
    systemctl stop arturo-web.service || falha=1
    [[ $(systemctl show -p ActiveState --value arturo-web.service) == inactive ]] || falha=1
    escutas=$(ss -H -lnt 'sport = :3411') || falha=1
    [[ -z $escutas && $falha == 0 ]]
}

habilitar_web() {
    servico_seguro && systemctl is-active --quiet arturo-web.service &&
        systemctl --no-reload enable arturo-web.service &&
        [[ $(systemctl is-enabled arturo-web.service) == enabled ]]
}

trocar_versao() {
    [[ $(identidade "$web_base/versao") == "$velha" ]]
    proprio "$nova"
    ausente "$anterior"
    mv -Tn "$web_base/versao" "$anterior"
    [[ $(identidade "$anterior") == "$velha" ]]
    mv -Tn "$nova" "$web_base/versao"
    [[ $(identidade "$web_base/versao") == "$nova_id" ]]
}

restaurar_versao() {
    if ! ausente "$anterior"; then
        [[ $(identidade "$anterior") == "$velha" ]] || return 1
        if ! ausente "$web_base/versao"; then
            [[ $(identidade "$web_base/versao") == "$nova_id" ]] && ausente "$nova" || return 1
            mv -Tn "$web_base/versao" "$nova" && proprio "$nova" || return 1
        fi
        mv -Tn "$anterior" "$web_base/versao" || return 1
    fi
    [[ $(identidade "$web_base/versao") == "$velha" ]] && python3 -I entrega.py conferir-070
}

parar_novas() {
    local unidade falha=0
    ((transitorias)) || return 0
    for unidade in "$prova" "$migracao" "$rede" "$teste_envio"; do
        parar_transitoria "$unidade" || falha=1
    done
    if ((mail_ativado)); then
        unidade_email "$socket_mail" && unidade_email "$modelo_mail" || return 1
        systemctl stop "$socket_mail" || return 1
        systemctl --no-reload disable "$socket_mail" || return 1
        local limite=$((SECONDS+10))
        until instancias_ausentes; do
            if ((SECONDS >= limite)); then
                systemctl stop 'arturo-mail@*.service' && instancias_ausentes || return 1
                break
            fi
            sleep 1
        done
        ausente "$mail_run/confirm.sock" && ausente "$web_unit/sockets.target.wants/$socket_mail" || return 1
        if [[ -d $mail_run && ! -L $mail_run ]]; then rmdir "$mail_run" || return 1; fi
    fi
    return "$falha"
}

limpar_novas() {
    local caminho
    for caminho in "$web_unit/$socket_mail" "$web_unit/$modelo_mail" "$web_base/iniciar-candidato.sh" \
        "$mail_base" "$recibo" "$nova"; do
        [[ -n ${criados[$caminho]:-} ]] || continue
        proprio "$caminho" || return 1
        rm -r --one-file-system -- "$caminho" || return 1
    done
    if ((recarga)); then
        systemctl daemon-reload || return 1
        sem_ocupantes
    fi
}
