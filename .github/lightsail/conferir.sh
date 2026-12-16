#!/usr/bin/env bash
set -euo pipefail
[[ $- != *x* ]]
destinatario=${ARTURO_WEB_DESTINATARIO:-}
unset ARTURO_WEB_DESTINATARIO
umask 077
export AWS_REGION=sa-east-1 AWS_DEFAULT_REGION=sa-east-1 AWS_PAGER="" AWS_MAX_ATTEMPTS=2
vm=macuxi-bap
pasta="${RUNNER_TEMP:?}/bap-${GITHUB_RUN_ID:?}-${GITHUB_RUN_ATTEMPT:?}"
um_ip() {
  python3 -c 'import ipaddress,sys; ip=ipaddress.IPv4Address(sys.argv[1]); sys.exit(not ip.is_global)' "$1"
}
lightsail() {
  aws lightsail "$@" --instance-name "$vm" --output json --cli-connect-timeout 6 --cli-read-timeout 12
}
estado() {
  lightsail get-instance-port-states |
    jq -ce '[.portStates[] | select(.state=="open" and (.protocol=="tcp" or .protocol=="all")
      and .fromPort<=22 and .toPort>=22) | [.fromPort,.toPort,.protocol,
      .cidrListAliases//[],.cidrs//[],.ipv6Cidrs//[]]]'
}
base='[[22,22,"tcp",["lightsail-connect"],[],[]]]'
regra() { printf 'fromPort=22,toPort=22,protocol=tcp,cidrs=[%s/32]' "$1"; }
fechar() {
  [[ -f "$pasta/origem" ]] || return 0
  local origem atual espera estavel=0
  origem=$(cat "$pasta/origem") || return 1
  um_ip "$origem" || return 1
  for espera in 1 2 3 5 8 10 10 10 10 10; do
    sleep "$espera"
    atual=$(estado) || { estavel=0; continue; }
    if [[ "$atual" == "$base" ]]; then
      # O Lightsail pode efetivar a abertura depois de expirar a chamada.
      # Não confirmar a restauração sem ter visto a regra desta execução.
      [[ -f "$pasta/observada" ]] || continue
      estavel=$((estavel+1))
      ((estavel >= 2)) || continue
      echo "Acesso SSH restrito ao console do Lightsail."
      return 0
    fi
    estavel=0
    if jq -e --arg cidr "$origem/32" 'any(.[]; .[0]==22 and .[1]==22 and .[2]=="tcp" and (.[4]|index($cidr)!=null))' <<<"$atual" >/dev/null; then
      touch "$pasta/observada"
      lightsail close-instance-public-ports --port-info "$(regra "$origem")" >/dev/null || continue
    elif [[ "$atual" == '[]' ]]; then
      lightsail open-instance-public-ports --port-info 'fromPort=22,toPort=22,protocol=tcp,cidrs=[],cidrListAliases=[lightsail-connect]' >/dev/null || continue
    fi
  done
  echo "::error::Revisar o firewall SSH da VM BAP." >&2
  return 1
}
if [[ ${1:-} == fechar ]]; then fechar; exit; fi
[[ $# == 0 && ( ${TESTAR_SSH:-} == true || ${TESTAR_SSH:-} == false ) ]]
operacao=${OPERACAO:-diagnostico}
[[ $operacao == arturo-implantar || -z $destinatario ]]
case "$operacao" in
  diagnostico) ;;
  preparar|configurar|copiar|ativar|visitas|recuar|encerrar|validar-copias|atualizar-bap|arturo-hml|arturo-implantar|arturo-preparar-envio|arturo-configurar-envio|arturo-provar-envio|arturo-atualizar|cuboprime-preparar|cuboprime-importar|cuboprime-implantar) [[ $TESTAR_SSH == true ]] ;;
  *) exit 1 ;;
esac
if [[ $operacao =~ ^(configurar|copiar|ativar|visitas)$ ]]; then
  [[ ${PACOTE_AGE:-} =~ ^YWdlLWVuY3J5cHRpb24ub3JnL3YxCi0[A-Za-z0-9+/=]+$ && ${#PACOTE_AGE} -lt 24576 ]]
elif [[ $operacao == arturo-configurar-envio ]]; then
  [[ ${PACOTE_AGE:-} =~ ^AE1[.][1-9][0-9]{8,15}[.][A-Za-z0-9_-]{683}[.][A-Za-z0-9_-]{683}$ ]]
else
  [[ -z ${PACOTE_AGE:-} ]]
fi
# Aceite do provedor e confirmação do titular são independentes.
case ${RECEBIMENTO_ARTURO-false} in
  true) [[ $operacao == arturo-atualizar ]] ;;
  false) [[ $operacao != arturo-atualizar ]] ;;
  *) exit 1 ;;
esac
modo_atualizacao=''
modo_emissor=''
case "$operacao" in
  arturo-preparar-envio) modo_emissor=preparar-envio ;;
  arturo-configurar-envio) modo_emissor=configurar-envio ;;
  arturo-atualizar) modo_atualizacao=atualizar ;;
  arturo-provar-envio) modo_atualizacao=provar-envio ;;
esac
# Exige a opção explícita do titular e a operação do Arturo. Nunca interpretar
# um destinatário ausente ou um diagnóstico como pedido de manutenção.
case ${SOMENTE_HTTPS_ARTURO-false} in
  true)
    [[ $operacao == arturo-implantar && -z $destinatario ]]
    operacao='arturo-https-manutencao'
    echo 'Arturo HTTPS: manutenção exclusiva solicitada.' ;;
  false) ;;
  *) exit 1 ;;
esac
case ${RELER_SYSTEMD_ARTURO-false} in
  true)
    [[ $operacao == arturo-https-manutencao ]]
    modo_https=https-reler ;;
  false) modo_https=https ;;
  *) exit 1 ;;
esac
mkdir -m 700 "$pasta"
limpar() {
  local rc=$?
  if [[ $operacao == cuboprime-* ]]; then rm -f -- "$pasta"/{cuboprime-vm.tar.gz,node.tar.xz} || rc=1; fi
  rm -f -- "$pasta"/{acesso,chave,chave-cert.pub,hosts,envelope,retorno,arturo.tar.gz,destinatario} || rc=1
  if [[ $operacao == arturo-implantar || -n $modo_atualizacao ]]; then rm -rf -- "$pasta/entrega" || rc=1; fi
  if [[ $operacao == arturo-implantar || $operacao == arturo-https-manutencao ]]; then
    rm -rf -- "$pasta/postgresql" || rc=1
  fi
  fechar || rc=1
  exit "$rc"
}
trap limpar EXIT
trap 'exit 1' HUP INT TERM
if [[ $operacao == arturo-hml ]]; then
  node "$(dirname "$0")/arturo.mjs" receber "$pasta/arturo.tar.gz"
fi
unset ARTURO_HML GH_TOKEN
if [[ $operacao == arturo-implantar || $operacao == arturo-https-manutencao || -n $modo_atualizacao || -n $modo_emissor ]]; then
  web=$(realpath "$(dirname "$0")/arturo-web")
  destino=$(python3 -I -c 'import shlex,sys; print("bash -c " + shlex.quote(sys.stdin.read()))' <"$web/receber.sh")
  # Os downloads juntos compartilham os 90 s da entrega original. Reservar
  # o restante do job para o transporte, o recuo e os dois fechamentos.
  prazo_arturo() {
    local restante=$((90 - SECONDS))
    ((restante > 0)) || { echo 'Arturo: tempo de preparo esgotado.' >&2; return 1; }
    (cd "$pasta" && timeout --kill-after=3 "$restante" python3 -I "$web/$1" "$2")
  }
fi
if [[ $operacao == arturo-implantar ]]; then
  # Apenas o ponto público do aparelho. A VM e o titular criam as chaves privadas localmente.
  printf '%s' "$destinatario" >"$pasta/destinatario"
  node "$web/acesso.mjs" validar <"$pasta/destinatario"
  prazo_arturo entrega.py preparar
elif [[ -n $modo_atualizacao ]]; then
  prazo_arturo entrega.py preparar-atualizacao
fi
unset destinatario ARTURO_WEB_CHAVE ARTURO_WEB_ISSUE
# Os pacotes fixos de banco são conferidos antes de solicitar qualquer acesso SSH.
if [[ $operacao == arturo-implantar || $operacao == arturo-https-manutencao ]]; then
  prazo_arturo postgresql.py obter
fi
if [[ -n $modo_emissor ]]; then
  arquivos=(provisionar.py envio.py)
  if [[ $modo_emissor == configurar-envio ]]; then
    printf '%s' "$PACOTE_AGE" >"$pasta/envelope"
    unset PACOTE_AGE
    timeout 30 python3 -I "$web/provisionar.py" origem <"$pasta/envelope"
    arquivos+=(-C "$pasta" envelope)
  fi
fi
if [[ $operacao == cuboprime-* ]]; then
  cubo=$(realpath "$(dirname "$0")")
  case $operacao in
    cuboprime-preparar)
      timeout 100 bash "$cubo/cuboprime-node.sh" "$pasta/node.tar.xz"
      envio=(cuboprime-preparar.sh -C "$pasta" node.tar.xz)
      comando='sudo -n bash ./cuboprime-preparar.sh';;
    cuboprime-importar|cuboprime-implantar)
      timeout 100 bash "$cubo/cuboprime.sh" obter "$pasta/cuboprime-vm.tar.gz"
      if [[ $operacao == cuboprime-importar ]]; then
        envio=(cuboprime-importar.sh cuboprime-salas.mjs)
        comando='sudo -n bash ./cuboprime-importar.sh'
      else
        envio=(cuboprime-instalar.sh cuboprime.service)
        comando='sudo -n bash ./cuboprime-instalar.sh'
      fi
      envio+=(cuboprime.sh -C "$pasta" cuboprime-vm.tar.gz);;
    *) exit 1;;
  esac
fi
identidade=$(aws sts get-caller-identity --query Arn --output text)
test "$identidade" = "arn:aws:sts::883332786767:assumed-role/macuxi-bap-lightsail/BAP-$GITHUB_RUN_ID-$GITHUB_RUN_ATTEMPT"
echo "Identidade OIDC confirmada."
test "$(estado)" = "$base" || { echo "::error::Regra SSH inicial divergente."; exit 1; }
lightsail get-instance-access-details --protocol ssh >"$pasta/acesso"
ip=$(jq -er '.accessDetails | select(.instanceName=="macuxi-bap" and .username=="ubuntu" and .protocol=="ssh") | .ipAddress' "$pasta/acesso")
um_ip "$ip"
jq -er '.accessDetails.privateKey' "$pasta/acesso" >"$pasta/chave"
jq -er '.accessDetails.certKey' "$pasta/acesso" >"$pasta/chave-cert.pub"
jq -er '.accessDetails.hostKeys[] | [.algorithm,.publicKey] | @tsv' "$pasta/acesso" |
  awk -v ip="$ip" '{print ip,$1,($2==$1?$3:$2)}' >"$pasta/hosts"
ssh-keygen -lf "$pasta/hosts" >/dev/null
ssh-keygen -Lf "$pasta/chave-cert.pub" >/dev/null
test "$(ssh-keygen -y -P '' -f "$pasta/chave" | ssh-keygen -lf - | awk '{print $2}')" = \
     "$(ssh-keygen -lf "$pasta/chave-cert.pub" | awk '{print $2}')"
echo "Certificado SSH temporário e chaves de host conferidos."
[[ $TESTAR_SSH == true ]] || exit 0
origem=$(curl -4fsS --max-time 10 https://checkip.amazonaws.com)
um_ip "$origem"
test "$(estado)" = "$base"
if [[ $operacao == arturo-implantar || $operacao == arturo-https-manutencao || -n $modo_atualizacao || -n $modo_emissor ]]; then
  ((SECONDS < 105)) || { echo 'Arturo: janela insuficiente para abrir e fechar o SSH.' >&2; exit 1; }
fi
printf '%s\n' "$origem" >"$pasta/origem"
AWS_MAX_ATTEMPTS=1 lightsail open-instance-public-ports --port-info "$(regra "$origem")" >/dev/null
sleep 6
estado | jq -e --arg cidr "$origem/32" '
  length>0 and all(.[]; .[0]==22 and .[1]==22 and .[2]=="tcp" and .[5]==[])
  and ([.[][3][]] | unique)==["lightsail-connect"] and ([.[][4][]]|unique)==[$cidr]' >/dev/null
touch "$pasta/observada"
conectar() {
  timeout "$1" ssh -F /dev/null -i "$pasta/chave" -T -o IdentitiesOnly=yes -o BatchMode=yes \
      -o StrictHostKeyChecking=yes -o UserKnownHostsFile="$pasta/hosts" -o GlobalKnownHostsFile=/dev/null \
      -o ConnectTimeout=10 -o ConnectionAttempts=2 -o LogLevel=QUIET "ubuntu@$ip" "$2"
}
if [[ -n $modo_emissor ]]; then
  # Sem release, comandos de entrada, reinícios ou envio. Somente a chave pública pode retornar.
  tar -cf - -C "$web" "${arquivos[@]}" | conectar 90 "$destino -- $modo_emissor" >"$pasta/retorno"
  if [[ $modo_emissor == preparar-envio ]]; then
    python3 -I "$web/provisionar.py" publica <"$pasta/retorno" >>"${GITHUB_OUTPUT:?}"
    mv "$pasta/retorno" "$RUNNER_TEMP/receptor.der"
    echo 'Arturo: receptor do emissor preparado na VM.'
  else
    [[ ! -s $pasta/retorno ]]
    echo 'Arturo: configuração privada conferida na VM. Prova de envio pendente.'
  fi
  exit 0
fi
if [[ $operacao == cuboprime-* ]]; then
  # O pacote traz somente a aplicação. O instalador vem da main do BAP.
  destino=$(cat <<'REMOTO'
set -euo pipefail
umask 077
test "$(id -un)" = ubuntu
d=$(mktemp -d)
trap 'rm -rf -- "$d"' EXIT
cd "$d"
tar -xf - --no-same-owner --no-same-permissions
REMOTO
  )
  # O comando e os membros do tar vêm exclusivamente da lista fixa acima.
  tar -cf - -C "$cubo" "${envio[@]}" | conectar 360 "$destino
$comando"
  exit 0
fi
if [[ $operacao == arturo-https-manutencao ]]; then
  # O único argumento é um dos dois nomes literais definidos acima.
  tar -cf - -C "$web" banco.sh proxy.sh virtualhost.caddy servico.sh instalar.sh preparar-https.sh \
      postgresql.py -C "$pasta" postgresql |
      conectar 570 "$destino -- $modo_https"
  exit 0
fi
if [[ -n $modo_atualizacao ]]; then
  # Apenas os quatro arquivos assinados, as âncoras públicas e o código desta revisão.
  tar -cf - -C "$web" banco.sh proxy.sh servico.sh instalar.sh iniciar.sh entrega.py conferir-login.py \
      atualizar.sh atualizar-banco.sh atualizar-servico.sh iniciar-candidato.sh sonda.py envio.py \
      arturo-mail.socket arturo-mail@.service -C "$pasta" entrega |
      conectar 570 "$destino -- $modo_atualizacao"
  exit 0
fi
if [[ $operacao == arturo-implantar ]]; then
  # O receptor, as unidades e as sondas vêm exclusivamente desta revisão da main.
  # Nem o operador nem a release podem substituir os scripts da instalação.
  tar -cf - -C "$web" banco.sh proxy.sh virtualhost.caddy servico.sh iniciar.sh instalar.sh \
      acesso.mjs conferir-login.py entrega.py postgresql.py -C "$pasta" destinatario entrega postgresql |
      conectar 570 "$destino"
  exit 0
fi
if [[ $operacao == arturo-hml ]]; then
  # Só código da revisão aprovada. A entrada padrão leva apenas o tar conferido.
  destino=$(python3 -c 'import shlex,sys; print("bash -c " + shlex.quote(sys.stdin.read()))' <"$(dirname "$0")/arturo.sh")
  conectar 255 "$destino" <"$pasta/arturo.tar.gz"
  exit 0
fi
if [[ $operacao != diagnostico ]]; then
  cd "$(dirname "$0")"
  # O comando é fixo, sem shell fornecido pelo operador. Só o envelope cifrado segue via stdin.
  printf %s "${PACOTE_AGE:-}" > "$pasta/envelope"
  destino=$(cat <<'REMOTO'
set -eu
umask 077
test "$(id -un)" = ubuntu
d=$(mktemp -d)
cd "$d"
trap 'rm -f -- envelope migrar.sh receber.py preparar-bap.sh servicos-bap.sh atualizar-bap.sh; rmdir "$d"' EXIT
tar -xf -
bash migrar.sh
REMOTO
  )
  tar -cf - migrar.sh receber.py preparar-bap.sh servicos-bap.sh atualizar-bap.sh -C "$pasta" envelope |
    conectar 580 "$destino $operacao"
  exit 0
fi
# O diagnóstico deve expandir HOME no servidor.
# shellcheck disable=SC2016
conectar 35 'test "$(id -un)" = ubuntu && test -x "$HOME/bap-preparo/venv/bin/python" && test -d "$HOME/bap-preparo/bapcentral/web" && test -d "$HOME/bap-preparo/bapajudacatalogo/servicos"' >/dev/null
echo "SSH e diretórios BAP conferidos."
