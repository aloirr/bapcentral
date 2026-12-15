#!/usr/bin/env bash
# A primeira instalação jamais adota unidades, contas ou dados existentes.
readonly web_base=/opt/arturo-web web_conf=/etc/arturo-web web_unit=/etc/systemd/system
readonly web_node=/opt/arturo/node/bin/node
readonly web_hash=a7ec1b37e6ff9d187e4198c5b6df9a4eb1c74dd31804fb3bac55cc4ceca1ac01
web_iniciado=0 web_habilitado=0 web_inode=''

web_preverificar() {
    local item tipo conta escutas
    for item in "$web_base" "$web_conf" "$web_unit"/arturo-web{,-migrar}.service{,.d} \
        "$web_unit/multi-user.target.wants/arturo-web.service"; do
        [[ ! -e $item && ! -L $item ]] || return 1
    done
    for item in arturo-web.service arturo-web-migrar.service; do
        [[ $(systemctl show -p LoadState --value "$item") == not-found ]] || return 1
    done
    for tipo in passwd group; do
        for conta in arturo-web arturo-migrator; do
            if getent "$tipo" "$conta" >/dev/null; then return 1; else [[ $? == 2 ]] || return 1; fi
        done
    done
    escutas=$(ss -H -lnt 'sport = :3411') && [[ -z $escutas ]] || return 1
    printf '%s  %s\n' "$web_hash" "$web_node" | sha256sum --check --status -
}

web_unidade() {
    local tipo=exec conta=arturo-web cred=servico
    if [[ $1 == migrar ]]; then tipo=oneshot conta=arturo-migrator cred=migracao; fi
    cat <<UNIT
[Unit]
Description=Arturo Web ($1)
Requires=arturo-web-pg.service
After=arturo-web-pg.service

[Service]
Type=$tipo
User=$conta
Group=arturo-web
UMask=0077
NoNewPrivileges=yes
ProtectSystem=strict
ProtectHome=yes
PrivateTmp=yes
PrivateDevices=yes
ProtectKernelTunables=yes
ProtectKernelModules=yes
ProtectControlGroups=yes
RestrictSUIDSGID=yes
RestrictAddressFamilies=AF_UNIX AF_INET AF_INET6
IPAddressDeny=any
IPAddressAllow=localhost
InaccessiblePaths=-/opt/arturo -/opt/bap -/var/lib/arturo -/var/lib/bap
CapabilityBoundingSet=
LimitCORE=0
MemoryMax=384M
TasksMax=64
TimeoutStartSec=90
TimeoutStopSec=30
LoadCredential=banco:$web_conf/$cred.url
WorkingDirectory=$web_base/versao
ExecStart=/bin/bash $web_base/iniciar.sh $1
UNIT
    if [[ $1 == servir ]]; then
        printf 'Restart=on-failure\nRestartSec=5\n\n[Install]\nWantedBy=multi-user.target\n'
    fi
}

web_proprio() {
    local modo=$1 unidade=arturo-web.service extensoes
    if [[ $modo == migrar ]]; then unidade=arturo-web-migrar.service; fi
    extensoes=$(systemctl show -p DropInPaths --value "$unidade") || return 1
    [[ ! -L $web_unit/$unidade && -z $extensoes &&
       $(systemctl show -p FragmentPath --value "$unidade") == "$web_unit/$unidade" ]] || return 1
    if [[ $modo == servir ]]; then
        [[ -n $web_inode && $(stat -c '%d:%i' "$web_unit/$unidade") == "$web_inode" ]] || return 1
    fi
    web_unidade "$modo" | cmp -s - "$web_unit/$unidade"
}

web_preparar() {
    web_preverificar
    mkdir -m 0700 "$web_base" "$web_conf"
    useradd --system --user-group --no-create-home --home-dir /nonexistent --shell /usr/sbin/nologin arturo-web
    useradd --system --gid arturo-web --no-create-home --home-dir /nonexistent --shell /usr/sbin/nologin arturo-migrator
    install -m 0750 -g arturo-web "$web_node" "$web_base/node"
    printf '%s  %s\n' "$web_hash" "$web_base/node" | sha256sum --check --status -
    install -m 0640 -g arturo-web "$DIR/iniciar.sh" "$web_base/iniciar.sh"
    cp -R -- "$DIR/validado" "$web_base/versao"
    chgrp -R arturo-web "$web_base"
    chmod -R u=rwX,g=rX,o= "$web_base"
    # Somente recibo da versão. A senha inicial permanece em /run até o aceite.
    install -m 0600 "$DIR"/entrega/{manifesto.json,manifesto.json.sig,chave,issue} "$web_conf/"
}

web_migrar() {
    (set -C; web_unidade servir >"$web_unit/arturo-web.service"
        web_unidade migrar >"$web_unit/arturo-web-migrar.service")
    chmod 0644 "$web_unit"/arturo-web{,-migrar}.service
    web_inode=$(stat -c '%d:%i' "$web_unit/arturo-web.service")
    systemd-analyze verify "$web_unit"/arturo-web{,-migrar}.service
    systemctl daemon-reload
    web_proprio migrar
    systemctl start arturo-web-migrar.service
    [[ $(systemctl show -p Result --value arturo-web-migrar.service) == success ]]
}

web_iniciar() {
    local escutas limite=$((SECONDS+30))
    web_proprio servir
    escutas=$(ss -H -lnt 'sport = :3411')
    [[ -z $escutas ]]
    web_iniciado=1
    systemctl start arturo-web.service
    until curl -qfsS --noproxy '*' -H 'Host: arturo.macuxifdv.com.br' -H 'X-Forwarded-Proto: https' \
        --max-time 3 http://127.0.0.1:3411/v1/saude -o /dev/null 2>/dev/null; do
        ((SECONDS < limite)) || return 1
        sleep 1
    done
    escutas=$(ss -H -lntp 'sport = :3411')
    local pid
    pid=$(systemctl show -p MainPID --value arturo-web.service)
    [[ $pid =~ ^[1-9][0-9]+$ && $escutas != *$'\n'* && $escutas == *" 127.0.0.1:3411 "* &&
        $escutas == *"pid=$pid,"* && /proc/$pid/exe -ef $web_base/node ]]
}

web_habilitar() {
    web_proprio servir
    systemctl is-active --quiet arturo-web.service
    web_habilitado=1
    systemctl enable arturo-web.service
    systemctl is-enabled --quiet arturo-web.service
}

web_recuar() {
    local rc=0
    [[ $web_iniciado == 1 ]] || return 0
    web_proprio servir || return 1
    if [[ $web_habilitado == 1 ]]; then
        systemctl disable arturo-web.service && web_habilitado=0 || rc=1
    fi
    systemctl stop arturo-web.service || rc=1
    return "$rc"
}
