#!/usr/bin/env bash
# Apenas na macuxi-bap, via sudo. Não copia dados, não lê segredos no shell
# e não altera DNS nem Render. A primeira fase publica só a manutenção.
set -euo pipefail
umask 022
export PATH=/usr/sbin:/usr/bin:/sbin:/bin

falhar() { echo "$1" >&2; exit 1; }
[[ $EUID == 0 && $# == 1 ]] || falhar "Uso: sudo bash servicos-bap.sh preparar|ativar|visitas|recuar|saude"
hostname -I | tr ' ' '\n' | grep -Fx 172.26.8.210 >/dev/null || falhar "VM diferente da macuxi-bap."
exec 9>/run/lock/servicos-bap.lock
flock -n 9 || falhar "Outra operação BAP em curso."

base=/opt/bap/atual
conf=/etc/bap-proxy
caddy=/usr/local/lib/bap/caddy
central=bapcentral.macuxifdv.com.br
catalogo=bapcatalogo.macuxifdv.com.br
apps=(bap-central.service bap-catalogo.service bap-placas.service)
cron=(bap-visitas.timer bap-visitas.service)
unidades=/etc/systemd/system

exigir_parados() {
    local item
    for item in "${apps[@]}" "${cron[@]}"; do
        if systemctl is-active --quiet "$item"; then falhar "$item em execução. Operação interrompida."; fi
    done
}

# Extrai apenas o executável do pacote assinado pelo arquivo do Ubuntu.
# Instalar o pacote inteiro iniciaria também um serviço caddy genérico.
instalar_caddy() (
    local pasta
    pasta=$(mktemp -d)
    trap 'rm -rf -- "$pasta"' EXIT
    cd "$pasta"
    chmod 755 .
    apt-get update -qq
    DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends ca-certificates curl tini
    apt-get download caddy
    dpkg-deb --extract ./caddy_*.deb pacote
    install -D -m 0755 pacote/usr/bin/caddy "$caddy.novo"
    mv -f "$caddy.novo" "$caddy"
)

preparar_diretorios() {
    local nome usuario
    install -d -m 0711 /var/lib/bap
    install -d -m 0700 /etc/bap
    install -d -m 0755 "$conf"
    for nome in central catalogo placas visitas proxy; do
        usuario=bap-$nome
        if ! id "$usuario" >/dev/null 2>&1; then
            useradd --system --user-group --no-create-home --home-dir "/var/lib/bap/$nome" --shell /usr/sbin/nologin "$usuario"
        fi
        [[ $(id -u "$usuario") != 0 && $(id -gn "$usuario") == "$usuario" && $(getent passwd "$usuario" | cut -d: -f7) == /usr/sbin/nologin ]] || falhar "Conta de serviço inválida."
        install -d -m 0700 -o "$usuario" -g "$usuario" "/var/lib/bap/$nome"
    done
}

unidade() {
    local nome=$1 local_app=$2 comando=$3
    cat > "$unidades/bap-$nome.service" <<UNIT
[Unit]
Description=BAP $nome
After=network-online.target
Wants=network-online.target

[Service]
User=bap-$nome
Group=bap-$nome
WorkingDirectory=$local_app
EnvironmentFile=/etc/bap/$nome.env
ExecStart=/usr/bin/env TZ=America/Manaus HOME=/var/lib/bap/$nome PYTHONDONTWRITEBYTECODE=1 $comando
UMask=0077
NoNewPrivileges=true
PrivateTmp=true
ProtectSystem=strict
ProtectHome=true
ReadWritePaths=/var/lib/bap/$nome
UNIT
    if [[ $nome == visitas ]]; then
        cat >> "$unidades/bap-$nome.service" <<'UNIT'
Type=oneshot
TimeoutStartSec=60min
UNIT
    else
        cat >> "$unidades/bap-$nome.service" <<'UNIT'
Restart=on-failure
RestartSec=5

[Install]
WantedBy=multi-user.target
UNIT
    fi
}

preparar_unidades() {
    unidade central "$base/central/web" "BAP_WEB_DADOS=/var/lib/bap/central BAP_WEB_COOKIE_SEGURO=1 $base/venv/bin/python -m uvicorn app.main:criar_app --factory --host 127.0.0.1 --port 8101 --proxy-headers --forwarded-allow-ips 127.0.0.1 --no-access-log"
    unidade catalogo "$base/catalogo/servicos/login" "NODE_ENV=production PORT=8102 PASTA_DADOS=/var/lib/bap/catalogo ORIGEM_SITE=https://$catalogo RENDER_EXTERNAL_URL=https://$catalogo $base/node/bin/node server.mjs"
    unidade placas "$base/placas/servicos/placas" "NODE_ENV=production PORT=8103 PASTA_GUARDA=/var/lib/bap/placas ORIGEM_PERMITIDA=https://$catalogo CATALOGO_URL=https://$catalogo $base/node/bin/node server.mjs"
    unidade visitas "$base/visitas" "PLAYWRIGHT_BROWSERS_PATH=$base/browsers BAP_WEB_HOSTPORT=127.0.0.1:8101 /usr/bin/tini -- $base/venv-visitas/bin/python -m nuvem.visitas.rodar"
    cat > "$unidades/bap-visitas.timer" <<'UNIT'
[Unit]
Description=Visitas BAP de dez em dez minutos no horário de Manaus

[Timer]
OnCalendar=*-*-* 06..21:00/10:00 America/Manaus
AccuracySec=1s
Persistent=false

[Install]
WantedBy=timers.target
UNIT
    cat > "$unidades/bap-proxy.service" <<UNIT
[Unit]
Description=HTTPS exclusivo dos dois sites BAP
After=network-online.target
Wants=network-online.target

[Service]
User=bap-proxy
Group=bap-proxy
Environment=HOME=/var/lib/bap/proxy
ExecStart=$caddy run --config $conf/Caddyfile --adapter caddyfile
Restart=on-failure
RestartSec=5
AmbientCapabilities=CAP_NET_BIND_SERVICE
CapabilityBoundingSet=CAP_NET_BIND_SERVICE
NoNewPrivileges=true
PrivateTmp=true
ProtectSystem=strict
ProtectHome=true
ReadWritePaths=/var/lib/bap/proxy
UMask=0077

[Install]
WantedBy=multi-user.target
UNIT
    systemctl daemon-reload
}

preparar_proxy() {
    # Redes oficiais de https://www.cloudflare.com/ips/ . Nenhuma confiança em
    # X-Forwarded-For do visitante. Em loopback o IP é sempre fixo para a sonda.
    cat > "$conf/comum" <<'CADDY'
{
    admin off
    auto_https disable_redirects
    log default {
        exclude http.log.error
    }
}
(entrada) {
    header {
        Cache-Control "private, no-store"
        -Server
        defer
    }
    @fora not remote_ip 127.0.0.1 173.245.48.0/20 103.21.244.0/22 103.22.200.0/22 103.31.4.0/22 141.101.64.0/18 108.162.192.0/18 190.93.240.0/20 188.114.96.0/20 197.234.240.0/22 198.41.128.0/17 162.158.0.0/15 104.16.0.0/13 104.24.0.0/14 172.64.0.0/13 131.0.72.0/22 2400:cb00::/32 2606:4700::/32 2803:f800::/32 2405:b500::/32 2405:8100::/32 2a06:98c0::/29 2c0f:f248::/32
    respond @fora 403
    @local remote_ip 127.0.0.1
    request_header @local CF-Connecting-IP 127.0.0.1
}
(ip) {
    header_up X-Forwarded-For {http.request.header.CF-Connecting-IP}
    header_up -Forwarded
    header_up -X-Real-IP
}
http://bapcentral.macuxifdv.com.br, http://bapcatalogo.macuxifdv.com.br {
    redir https://{host}{uri} 308
}
CADDY
    cat "$conf/comum" - > "$conf/espera" <<'CADDY'
bapcentral.macuxifdv.com.br, bapcatalogo.macuxifdv.com.br {
    route {
        import entrada
        respond "Em manutenção" 503
    }
}
CADDY
    cat "$conf/comum" - > "$conf/ativo" <<'CADDY'
bapcentral.macuxifdv.com.br {
    route {
        import entrada
        reverse_proxy 127.0.0.1:8101 {
            import ip
        }
    }
}
bapcatalogo.macuxifdv.com.br {
    route {
        import entrada
        @placas path /api/placas/veiculo /api/placas/contar /api/placas/mais-vistos
        handle @placas {
            uri strip_prefix /api/placas
            reverse_proxy 127.0.0.1:8103 {
                import ip
                header_up -Cookie
                header_up -Authorization
                header_up -X-Chave-Interna
                header_down -Set-Cookie
            }
        }
        handle /api/placas* {
            respond 404
        }
        handle {
            reverse_proxy 127.0.0.1:8102 {
                import ip
            }
        }
    }
}
CADDY
    local modo
    for modo in espera ativo; do
        runuser -u bap-proxy -- "$caddy" validate --adapter caddyfile --config "$conf/$modo"
    done
}

mudar_proxy() {
    install -m 0644 "$conf/$1" "$conf/Caddyfile.novo"
    mv -f "$conf/Caddyfile.novo" "$conf/Caddyfile"
    systemctl enable bap-proxy.service
    systemctl restart bap-proxy.service
}

# Exige certificado válido para o nome correto na origem, sem depender do
# certificado da borda Cloudflare. Nunca imprime corpo, cabeçalho ou dados.
verificar_https() {
    local host=$1 caminho=$2 codigo=$3 limite=$((SECONDS + $4))
    while (( SECONDS < limite )); do
        if [[ $(curl --silent --max-time 5 --noproxy '*' --resolve "$host:443:127.0.0.1" -o /dev/null -w '%{http_code}' "https://$host$caminho") == "$codigo" ]]; then return 0; fi
        sleep 2
    done
    falhar "Sem confirmação de HTTPS e HTTP $codigo em $host."
}

conferir_ambiente() {
    local arq=/etc/bap/$1.env
    [[ -s $arq && -f $arq && ! -L $arq && $(stat -c %u:%g:%a "$arq") == 0:0:600 ]] || falhar "Arquivo de ambiente $1 ausente ou inseguro."
}

recuar() {
    systemctl disable --now bap-visitas.timer
    systemctl stop bap-visitas.service
    systemctl disable --now "${apps[@]}"
    mudar_proxy espera
}

verificar_saude_local() {
    local item porta
    for item in "${apps[@]}"; do
        systemctl is-active --quiet "$item" || falhar "$item inativo."
    done
    for porta in 8101 8102 8103; do
        curl -fsS --noproxy '*' --retry 15 --retry-delay 1 --retry-connrefused --max-time 5 "http://127.0.0.1:$porta/saude" -o /dev/null || falhar "Falha em 127.0.0.1:$porta/saude."
        [[ $(ss -H -ltn "sport = :$porta" | awk '{print $4}') == "127.0.0.1:$porta" ]] || falhar "Bind inseguro."
    done
    curl -fsS --noproxy '*' --max-time 5 http://127.0.0.1:8101/saude | python3 -c 'import sys,json; s=json.load(sys.stdin); sys.exit(0 if s.get("tz_ok") and s.get("pacote",{}).get("farois") and not s.get("aviso_pacote") else 1)' || falhar "Saúde do BAP Central inválida."
    # /saude do Catálogo também retorna 200 quando a loja está fechada.
    curl -fsS --noproxy '*' --max-time 5 http://127.0.0.1:8102/entrar -o /dev/null || falhar "Falha em 127.0.0.1:8102/entrar."
}

verificar_saude_https() {
    systemctl is-active --quiet bap-proxy.service || falhar "bap-proxy.service inativo."
    verificar_https "$central" /login 200 15
    verificar_https "$catalogo" /entrar 200 15
    # Só GET, sem placa e sem consulta a provedor externo. A rota exige POST.
    verificar_https "$catalogo" /api/placas/veiculo 405 10
    verificar_https "$catalogo" /api/placas/saude 404 10
}

case "$1" in
    preparar)
        exigir_parados
        if ! systemctl is-active --quiet bap-proxy.service && [[ -n $(ss -H -ltn '( sport = :80 or sport = :443 )') ]]; then
            falhar "Existe outro serviço HTTP ou HTTPS na VM."
        fi
        preparar_diretorios
        instalar_caddy
        preparar_unidades
        preparar_proxy
        mudar_proxy espera
        verificar_https "$central" /login 503 150
        verificar_https "$catalogo" /entrar 503 150
        echo "HTTPS preparado. Dois sites em manutenção."
        ;;
    ativar)
        exigir_parados
        for nome in central catalogo placas; do conferir_ambiente "$nome"; done
        for arquivo in "$base/catalogo/servicos/login/server.mjs" "$base/placas/servicos/placas/server.mjs"; do
            grep -Eq "srv\.listen\(porta, ['\"]127\.0\.0\.1['\"]," "$arquivo" || falhar "Bind local ausente."
        done
        [[ -z $(ss -H -ltn '( sport = :8101 or sport = :8102 or sport = :8103 )') ]] || falhar "Portas locais ocupadas."
        verificar_https "$central" /login 503 10
        verificar_https "$catalogo" /entrar 503 10
        trap 'recuar' EXIT
        systemctl enable --now "${apps[@]}"
        verificar_saude_local
        mudar_proxy ativo
        verificar_saude_https
        trap - EXIT
        echo "BAP Central, Catálogo e Placas ativos. Visitas desativado."
        ;;
    saude)
        verificar_saude_local
        verificar_saude_https
        ;;
    visitas)
        conferir_ambiente visitas
        systemctl is-active --quiet bap-central.service
        systemctl enable --now bap-visitas.timer
        ;;
    recuar)
        recuar
        ;;
    *) falhar "Operação desconhecida." ;;
esac
