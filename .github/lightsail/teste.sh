#!/usr/bin/env bash
# Sem tráfego externo. A CA, os certificados e o firewall são locais e descartáveis.
set -euo pipefail
cd "$(dirname "$0")"
umask 077
export RUNNER_TEMP GITHUB_RUN_ATTEMPT=1 GITHUB_RUN_ID=7
RUNNER_TEMP=$(mktemp -d)
trap 'rm -rf -- "$RUNNER_TEMP"' EXIT
p=$RUNNER_TEMP
export p
ssh-keygen -q -t ed25519 -N '' -f "$p/ca"
ssh-keygen -q -t ed25519 -N '' -f "$p/cli"
ssh-keygen -q -s "$p/ca" -I teste -n ubuntu -V +5m "$p/cli.pub"
cat >"$p/aws" <<'FAKE'
#!/usr/bin/env bash
set -eu
echo "$2" >>"$p/chamadas"
case "$2" in
  get-caller-identity)
    if [[ $CASO == conta ]]; then echo 0
    elif [[ $* == *Account* ]]; then echo 883332786767
    else echo "arn:aws:sts::883332786767:assumed-role/macuxi-bap-lightsail/BAP-$GITHUB_RUN_ID-1"; fi;;
  get-open-id-connect-provider) echo '{"ClientIDList":["sts.amazonaws.com"]}';;
  get-static-ip) echo '{"staticIp":{"attachedTo":"macuxi-bap","isAttached":true,"ipAddress":"192.0.2.1"}}';;
  get-instance)
    jq -n --arg n "$CASO" '{instance:{name:(if $n=="outra" then "outra" else "macuxi-bap" end),state:{name:"running"},username:"ubuntu",isStaticIp:true,publicIpAddress:"192.0.2.1",arn:"arn:aws:lightsail:sa-east-1:883332786767:Instance/00000000-0000-0000-0000-000000000000"}}';;
  validate-template) jq empty oidc.json;;
  deploy) [[ $* == *"macuxi-bap-oidc"* && $* == *"Instancia=arn:aws:lightsail:"* ]];;
  get-role) echo arn:aws:iam::883332786767:role/macuxi-bap-lightsail;;
  get-instance-port-states)
    if [[ -f $p/pendente ]]; then
      echo consulta >>"$p/pendente"
      if [[ $(wc -l <"$p/pendente") == 4 ]]; then
        echo '["8.8.8.8/32"]' >"$p/estado"
        rm "$p/pendente"
      fi
    fi
    jq -n --argjson c "$(cat "$p/estado")" '{portStates:[{fromPort:22,toPort:22,protocol:"tcp",state:"open",cidrListAliases:["lightsail-connect"],cidrs:$c}]}' ;;
  get-instance-access-details)
    jq -n --rawfile k "$p/cli" --rawfile c "$p/cli-cert.pub" --rawfile pub "$p/ca.pub" --arg n "$CASO" \
      '{accessDetails:{ipAddress:"1.1.1.1",protocol:"ssh",instanceName:"macuxi-bap",username:"ubuntu",privateKey:$k,certKey:$c,
        hostKeys:(if $n=="semhost" then [] else [{algorithm:"ssh-ed25519",publicKey:$pub}] end)}}' ;;
  open-instance-public-ports)
    [[ $* == *"cidrs=[8.8.8.8/32]"* ]] || exit 3
    if [[ $CASO == tardia ]]; then touch "$p/pendente"; exit 1; fi
    if [[ $CASO == incerta ]]; then exit 1; fi
    echo '["8.8.8.8/32"]' >"$p/estado"
    [[ $CASO != interrupcao ]];;
  close-instance-public-ports)
    [[ $* == *"cidrs=[8.8.8.8/32]"* && $CASO != falhafechar ]] || exit 3
    echo '[]' >"$p/estado";;
  *) exit 2;;
esac
FAKE
cat >"$p/curl" <<'FAKE'
#!/bin/sh
case "$*" in
  *nodejs.org/dist/v24.24.0/node-v24.24.0-linux-x64.tar.xz)
    while [ "$1" != -o ]; do shift; done
    if [ "$CASO" = cubo_node_ruim ]; then echo erro >"$2"; else cp "$CUBO_NODE" "$2"; fi;;
  *github.com/aloirr/cuboprime/releases/download/v1.0.4/cuboprime-vm.tar.gz)
    while [ "$1" != -o ]; do shift; done
    if [ "$CASO" = cubo_invalido ]; then echo erro >"$2"; else cp "$CUBO_PACOTE" "$2"; fi;;
  *) echo 8.8.8.8;;
esac
FAKE
echo -e '#!/bin/sh\nexit 0' >"$p/sleep"
cat >"$p/ssh" <<'FAKE'
#!/bin/sh
echo ssh >>"$p/chamadas"
case "$CASO" in receptor_*|emissor_*)
  test -z "${ARTURO_WEB_DESTINATARIO:-}${ARTURO_HML:-}${GH_TOKEN:-}${PACOTE_AGE:-}" || exit 4
  case "$CASO" in receptor_*) modo=preparar-envio;; *) modo=configurar-envio;; esac
  case "$*" in
    *StrictHostKeyChecking=yes*ubuntu@1.1.1.1*provisionar.py*" -- $modo") :;;
    *) exit 6;;
  esac
  mkdir "$p/$CASO" && tar -xf - -C "$p/$CASO" || exit 8
  case "$CASO" in
    receptor_ok) cat "$p/publica";;
    receptor_privada|emissor_saida) echo inesperado;;
    emissor_ok) :;;
    *) exit 11;;
  esac
  exit 0;;
esac
case "$CASO" in cubo_ok|cubo_falha|cubo_preparo|cubo_importacao)
  test -z "${ARTURO_WEB_DESTINATARIO:-}${ARTURO_HML:-}${GH_TOKEN:-}${PACOTE_AGE:-}" || exit 4
  case "$*" in
    *migrar.sh*|*arturo*) exit 5;;
    *StrictHostKeyChecking=yes*ubuntu@1.1.1.1*"sudo -n bash ./cuboprime-instalar.sh"*) :;;
    *StrictHostKeyChecking=yes*ubuntu@1.1.1.1*"sudo -n bash ./cuboprime-preparar.sh"*) test "$CASO" = cubo_preparo || exit 6;;
    *StrictHostKeyChecking=yes*ubuntu@1.1.1.1*"sudo -n bash ./cuboprime-importar.sh"*) test "$CASO" = cubo_importacao || exit 6;;
    *) exit 6;;
  esac
  mkdir "$p/$CASO" && tar -xf - -C "$p/$CASO" || exit 8
  test "$CASO" != cubo_falha || exit 9;;
esac
case "$CASO" in nova_*|prova_*)
  case "$CASO" in nova_*) modo=atualizar;; *) modo=provar-envio;; esac
  test -z "${ARTURO_WEB_DESTINATARIO:-}${ARTURO_HML:-}${GH_TOKEN:-}${PACOTE_AGE:-}" || exit 4
  case "$*" in
    *migrar.sh*|*homologar.mjs*|*"$sentinela"*) exit 5;;
    *StrictHostKeyChecking=yes*ubuntu@1.1.1.1*atualizar.sh*" -- $modo") :;;
    *) exit 6;;
  esac
  mkdir "$p/$CASO" && tar -xf - -C "$p/$CASO" || exit 8
  case "$CASO" in nova_ok|prova_ok) :;; *) exit 9;; esac;;
esac
case "$CASO" in https_*)
  case "$CASO" in https_reler_*) modo=https-reler;; *) modo=https;; esac
  test -z "${ARTURO_WEB_DESTINATARIO:-}${ARTURO_HML:-}${GH_TOKEN:-}${PACOTE_AGE:-}" || exit 4
  case "$*" in
    *migrar.sh*|*homologar.mjs*|*"$sentinela"*) exit 5;;
    *StrictHostKeyChecking=yes*ubuntu@1.1.1.1*preparar-https.sh*" -- $modo") :;;
    *) exit 6;;
  esac
  tar -xf - -C "$p/manutencao" || exit 8
  case "$CASO" in https_ok|https_reler_ok) :;; *) exit 11;; esac;;
esac
case "$CASO" in web_*)
  test -z "${ARTURO_WEB_DESTINATARIO:-}${ARTURO_HML:-}${GH_TOKEN:-}" || exit 4
  case "$*" in
    *migrar.sh*|*homologar.mjs*|*"$sentinela"*) exit 5;;
    *StrictHostKeyChecking=yes*ubuntu@1.1.1.1*instalar.sh*) :;;
    *) exit 6;;
  esac
  tar -xf - -C "$p/recebido" || exit 8
  test ! -e "$p/recebido/senha" && test "$(cat "$p/recebido/destinatario")" = "$sentinela" || exit 9
  cmp -s arturo-web/acesso.mjs "$p/recebido/acesso.mjs" || exit 10
  test -f "$p/recebido/entrega/conferida" || exit 10
  test "$CASO" = web_ok || exit 11;;
esac
case "$CASO" in arturo_ok|arturo_falha)
  test -z "${ARTURO_HML:-}" && test -z "${GH_TOKEN:-}" || exit 4
  case "$*" in *migrar.sh*|*executar.sh*) exit 5;; *PrivateNetwork=yes*homologar.mjs*) :;; *) exit 6;; esac
  sha256sum >"$p/enviado" || exit 8
  test "$CASO" = arturo_ok || exit 9;;
esac
case "$CASO" in atualizar_ok|atualizar_falha)
  test -z "${ARTURO_WEB_DESTINATARIO:-}${ARTURO_HML:-}${GH_TOKEN:-}" || exit 4
  case "$*" in
    *StrictHostKeyChecking=yes*ubuntu@1.1.1.1*atualizar-bap.sh*"bash migrar.sh atualizar-bap"*) :;;
    *) exit 6;;
  esac
  tar -xf - -C "$p/recebido_atualizar" || exit 8
  test -s "$p/recebido_atualizar/atualizar-bap.sh" && test ! -s "$p/recebido_atualizar/envelope" || exit 9
  test "$CASO" = atualizar_ok || exit 10;;
esac
case "$*" in
  *StrictHostKeyChecking=yes*ubuntu@1.1.1.1*) test "$CASO" != falhassh;;
  *) exit 7;;
esac
FAKE
cat >"$p/gh" <<'FAKE'
#!/bin/sh
set -eu
test -z "${ARTURO_HML:-}"
test "$2" = "repos/aloirr/bapcentral/git/blobs/$(cut -d: -f1 "$p/recibo")"
cat "$p/blob"
FAKE
# O exercício do transporte não depende da release pública. A assinatura
# e a extração são testadas separadamente em arturo-web/teste-entrega.py.
export python_real
python_real=$(command -v python3)
cat >"$p/python3" <<'FAKE'
#!/bin/sh
case "${2:-}" in
  */arturo-web/provisionar.py)
    test "$1" = -I && test "$#" = 3 && test -z "${PACOTE_AGE:-}" || exit 2
    if [ "$3" = publica ]; then exec "$python_real" "$@"; fi
    test "$3" = origem && cmp -s "$p/cifra" - && test "$CASO" != emissor_origem;;
  */arturo-web/postgresql.py)
    test "$1" = -I && test "$3" = obter && test "$#" = 3 || exit 1
    test -z "${ARTURO_WEB_DESTINATARIO:-}${GH_TOKEN:-}${ARTURO_HML:-}" || exit 2
    echo postgresql >>"$p/pacotes"
    mkdir postgresql && touch postgresql/conferida || exit 3
    case "$CASO" in web_ok|web_falha|https_ok|https_falha|https_reler_ok|https_reler_falha|https_prazo) :;; *) exit 4;; esac;;
  */arturo-web/entrega.py)
    if test "$3" = preparar-atualizacao; then
      test "$1" = -I && test "$#" = 3 || exit 1
      test -z "${ARTURO_WEB_DESTINATARIO:-}${ARTURO_HML:-}${GH_TOKEN:-}" || exit 2
      mkdir entrega && touch entrega/conferida || exit 3
      case "$CASO" in nova_ok|nova_falha|nova_prazo|prova_ok|prova_falha) exit 0;; *) exit 4;; esac
    fi
    test "$1" = -I && test "$3" = preparar || exit 1
    test -z "${ARTURO_WEB_DESTINATARIO:-}" || exit 2
    case "$CASO" in web_ok|web_falha|web_pg|web_prazo) mkdir entrega && touch entrega/conferida;; *) exit 3;; esac;;
  *) exec "$python_real" "$@";;
esac
FAKE
chmod 700 "$p"/{aws,curl,sleep,ssh,gh,python3}
node teste-arturo.mjs
arturo=(arturo_sem_ssh arturo_envelope arturo_sem_segredo arturo_livre)
if [[ -s $p/recibo ]]; then arturo+=(arturo_ok arturo_falha); fi
export PATH="$p:$PATH"
web=(web_sem_ssh web_envelope web_livre web_sem_codigo web_invalido web_privado web_fora web_assinatura web_pg web_prazo web_ok web_falha)
atualizar=(atualizar_sem_ssh atualizar_envelope atualizar_destinatario atualizar_livre atualizar_ok atualizar_falha)
cubo=(cubo_sem_ssh cubo_pacote cubo_destinatario cubo_https cubo_invalido cubo_node_ruim cubo_importar_sem_ssh cubo_preparo_pacote)
if [[ -n ${CUBO_PACOTE:-} ]]; then cubo+=(cubo_ok cubo_falha cubo_importacao); fi
if [[ -n ${CUBO_NODE:-} ]]; then cubo+=(cubo_preparo); fi
export sentinela
web+=(https_sem_ssh https_envelope https_destinatario https_livre https_direto https_diagnostico
      https_hml https_visitas https_valor https_vazio https_pg https_prazo https_ok https_falha
      https_reler_sem_ssh https_reler_envelope https_reler_destinatario https_reler_web https_reler_cubo
      https_reler_hml https_reler_diagnostico https_reler_valor https_reler_vazio https_reler_ok https_reler_falha)
web+=(nova_sem_aceite nova_aceite_livre prova_sem_ssh prova_destinatario prova_aceite prova_ok prova_falha)
web+=(nova_sem_ssh nova_envelope nova_destinatario nova_https nova_reler nova_livre nova_assinatura nova_prazo nova_ok nova_falha)
web+=(receptor_sem_ssh receptor_pacote receptor_privada receptor_ok emissor_sem_ssh emissor_aceite
      emissor_https emissor_claro emissor_destinatario emissor_origem emissor_saida emissor_falha emissor_ok)
openssl genpkey -algorithm RSA -pkeyopt rsa_keygen_bits:4096 2>/dev/null |
  openssl pkey -pubout -outform DER >"$p/publica"
printf 'AE1.12345678901.%0683d.%0683d' 0 0 >"$p/cifra"
export GITHUB_OUTPUT="$p/saida"
sentinela=$(node arturo-web/acesso.mjs gerar | node arturo-web/acesso.mjs publico)
confirmar_fechamento() {
  test "$(grep -c '^ssh$' "$p/chamadas")" = 1
  grep -q close-instance "$p/chamadas"; test "$(cat "$p/estado")" = '[]'
  bash conferir.sh fechar >>"$p/log"
  test "$(grep -c 'restrito ao console' "$p/log")" = 2
}
for CASO in instalar outra conta base semhost firewall sucesso falhassh interrupcao tardia incerta falhafechar "${arturo[@]}" "${web[@]}" "${atualizar[@]}" "${cubo[@]}"; do
  export CASO
  export GITHUB_RUN_ID=$((GITHUB_RUN_ID+1))
  export RECEBIMENTO_ARTURO=false TESTAR_SSH=true OPERACAO=diagnostico PACOTE_AGE='' ARTURO_HML='' GH_TOKEN=''
  export ARTURO_WEB_DESTINATARIO='' SOMENTE_HTTPS_ARTURO=false RELER_SYSTEMD_ARTURO=false
  if [[ $CASO == https_reler_* ]]; then RELER_SYSTEMD_ARTURO=true; fi
  if [[ $CASO == https_* ]]; then OPERACAO='arturo-implantar'; SOMENTE_HTTPS_ARTURO=true; fi
  if [[ $CASO == arturo_* ]]; then OPERACAO='arturo-hml'; fi
  if [[ $CASO == nova_* ]]; then OPERACAO='arturo-atualizar'; RECEBIMENTO_ARTURO=true; fi
  if [[ $CASO == receptor_* ]]; then OPERACAO='arturo-preparar-envio'; : >"$GITHUB_OUTPUT"; fi
  if [[ $CASO == emissor_* ]]; then OPERACAO='arturo-configurar-envio'; PACOTE_AGE=$(cat "$p/cifra"); fi
  if [[ $CASO == prova_* ]]; then OPERACAO='arturo-provar-envio'; fi
  if [[ $CASO == web_* ]]; then OPERACAO='arturo-implantar'; ARTURO_WEB_DESTINATARIO=$sentinela; fi
  if [[ $CASO == atualizar_* ]]; then OPERACAO='atualizar-bap'; fi
  case $CASO in
    cubo_preparo|cubo_node_ruim) OPERACAO=cuboprime-preparar;;
    cubo_preparo_pacote) OPERACAO=cuboprime-preparar; PACOTE_AGE=indevido;;
    cubo_importacao) OPERACAO=cuboprime-importar;;
    cubo_importar_sem_ssh) OPERACAO=cuboprime-importar; TESTAR_SSH=false;;
    cubo_sem_ssh) OPERACAO=cuboprime-implantar; TESTAR_SSH=false;;
    cubo_pacote) OPERACAO=cuboprime-implantar; PACOTE_AGE=indevido;;
    cubo_destinatario) OPERACAO=cuboprime-implantar; ARTURO_WEB_DESTINATARIO=$sentinela;;
    cubo_https) OPERACAO=cuboprime-implantar; SOMENTE_HTTPS_ARTURO=true;;
    cubo_*) OPERACAO=cuboprime-implantar;;
    nova_sem_aceite) RECEBIMENTO_ARTURO=false;;
    nova_aceite_livre) RECEBIMENTO_ARTURO='true;true';;
    receptor_sem_ssh|emissor_sem_ssh) TESTAR_SSH=false;;
    receptor_pacote|emissor_claro) PACOTE_AGE=indevido;;
    emissor_destinatario) ARTURO_WEB_DESTINATARIO=$sentinela;;
    emissor_https) SOMENTE_HTTPS_ARTURO=true;;
    prova_aceite|emissor_aceite) RECEBIMENTO_ARTURO=true;;
    nova_https) SOMENTE_HTTPS_ARTURO=true;;
    nova_reler) RELER_SYSTEMD_ARTURO=true;;
    nova_livre) OPERACAO='arturo-atualizar; true';;
    prova_sem_ssh|nova_sem_ssh|https_sem_ssh|https_reler_sem_ssh) TESTAR_SSH=false;;
    nova_envelope|https_envelope|https_reler_envelope) PACOTE_AGE=indevido;;
    prova_destinatario|nova_destinatario|https_destinatario|https_reler_destinatario) ARTURO_WEB_DESTINATARIO=$sentinela;;
    https_reler_web) SOMENTE_HTTPS_ARTURO=false; ARTURO_WEB_DESTINATARIO=$sentinela;;
    https_reler_cubo) SOMENTE_HTTPS_ARTURO=false; OPERACAO=cuboprime-implantar;;
    https_reler_hml) SOMENTE_HTTPS_ARTURO=false; OPERACAO='arturo-hml';;
    https_reler_diagnostico) SOMENTE_HTTPS_ARTURO=false; OPERACAO=diagnostico;;
    https_reler_valor) RELER_SYSTEMD_ARTURO='true; false';;
    https_reler_vazio) RELER_SYSTEMD_ARTURO='';;
    https_livre) OPERACAO='arturo-implantar; true';;
    https_direto) OPERACAO='arturo-https-manutencao';;
    https_diagnostico) OPERACAO=diagnostico;;
    https_hml) OPERACAO='arturo-hml';;
    https_visitas) OPERACAO=visitas;;
    https_valor) SOMENTE_HTTPS_ARTURO=sim;;
    https_vazio) SOMENTE_HTTPS_ARTURO='';;
    https_ok|https_falha|https_reler_ok|https_reler_falha) mkdir "$p/manutencao";;
    web_sem_ssh) TESTAR_SSH=false;;
    web_envelope) PACOTE_AGE=indevido;;
    web_livre) OPERACAO='arturo-implantar; true';;
    web_sem_codigo) ARTURO_WEB_DESTINATARIO='';;
    web_invalido) ARTURO_WEB_DESTINATARIO="$sentinela"$'\n''::error::indevido';;
    web_privado) ARTURO_WEB_DESTINATARIO=PK1.indevido;;
    web_fora) OPERACAO=diagnostico;;
    web_ok|web_falha) mkdir -p "$p/recebido";;
    atualizar_sem_ssh) TESTAR_SSH=false;;
    atualizar_envelope) PACOTE_AGE=indevido;;
    atualizar_destinatario) ARTURO_WEB_DESTINATARIO=$sentinela;;
    atualizar_livre) OPERACAO='atualizar-bap; true';;
    atualizar_ok|atualizar_falha) rm -rf "$p/recebido_atualizar" && mkdir -p "$p/recebido_atualizar";;
    arturo_sem_ssh) TESTAR_SSH=false;;
    arturo_envelope) PACOTE_AGE=indevido;;
    arturo_livre) OPERACAO='arturo-hml; true';;
    arturo_ok|arturo_falha) ARTURO_HML=$(cat "$p/recibo"); GH_TOKEN=ficticio; : >"$p/enviado";;
  esac
  [[ $CASO != base ]] || TESTAR_SSH=false
  echo '[]' >"$p/estado"
  [[ $CASO != firewall ]] || echo '["0.0.0.0/0"]' >"$p/estado"
  : >"$p/chamadas"
  : >"$p/pacotes"
  script=conferir.sh
  case $CASO in
    instalar|outra|conta) script=ativar.sh;;
    nova_prazo|web_prazo|https_prazo)
      # Avançar o relógio da cópia local, entre os downloads ou antes de abrir a porta.
      mkdir "$p/$CASO"
      ln -s "$PWD/arturo-web" "$p/$CASO/arturo-web"
      script="$p/$CASO/conferir.sh"
      if [[ $CASO == web_prazo ]]; then
        sed '/^  prazo_arturo entrega.py preparar$/a\  SECONDS=90' conferir.sh >"$script"
      else
        sed '/^um_ip .*origem"$/a SECONDS=105' conferir.sh >"$script"
      fi;;
  esac
  rc=0
  bash "$script" >"$p/log" 2>&1 || rc=$?
  if grep -q 'PRIVATE KEY' "$p/log"; then exit 1; fi
  test ! -e "$p/bap-$GITHUB_RUN_ID-1/node.tar.xz"
  test ! -e "$p/bap-$GITHUB_RUN_ID-1/cuboprime-vm.tar.gz"
  test ! -e "$p/bap-$GITHUB_RUN_ID-1/chave"
  test ! -e "$p/bap-$GITHUB_RUN_ID-1/acesso"
  test ! -e "$p/bap-$GITHUB_RUN_ID-1/arturo.tar.gz"
  test ! -e "$p/bap-$GITHUB_RUN_ID-1/senha"
  test ! -e "$p/bap-$GITHUB_RUN_ID-1/destinatario"
  test ! -e "$p/bap-$GITHUB_RUN_ID-1/entrega"
  test ! -e "$p/bap-$GITHUB_RUN_ID-1/postgresql"
  case $CASO in
    https_pg|web_pg|https_prazo|https_ok|https_falha|https_reler_ok|https_reler_falha|web_ok|web_falha)
      test "$(cat "$p/pacotes")" = postgresql;;
    *) test ! -s "$p/pacotes";;
  esac
  if grep -Fq "$sentinela" "$p/log"; then exit 1; fi
  case $CASO in
    https_ok|https_falha|https_reler_ok|https_reler_falha)
      if [[ $CASO == *_ok ]]; then test "$rc" = 0; else test "$rc" != 0; fi
      grep -Fxq 'Arturo HTTPS: manutenção exclusiva solicitada.' "$p/log"
      arquivos=(banco.sh proxy.sh virtualhost.caddy servico.sh instalar.sh preparar-https.sh postgresql.py)
      printf '%s\n' "${arquivos[@]}" postgresql postgresql/conferida | sort >"$p/lista"
      find "$p/manutencao" -mindepth 1 -printf '%P\n' | sort | cmp "$p/lista" -
      for arq in "${arquivos[@]}"; do cmp "arturo-web/$arq" "$p/manutencao/$arq"; done
      mv "$p/manutencao" "$p/$CASO"
      confirmar_fechamento;;
    receptor_ok|receptor_privada|emissor_ok|emissor_falha|emissor_saida)
      if [[ $CASO == *_ok ]]; then test "$rc" = 0; else test "$rc" != 0; fi
      arquivos_emissor=(provisionar.py envio.py)
      if [[ $CASO == emissor_* ]]; then
        arquivos_emissor+=(envelope)
        cmp "$p/cifra" "$p/$CASO/envelope"
      elif [[ $CASO == receptor_ok ]]; then
        cmp "$p/publica" "$p/receptor.der"
        grep -Fxq "receptor=arturo-receptor-$(sha256sum "$p/publica" | cut -d' ' -f1)" "$GITHUB_OUTPUT"
      else
        test ! -s "$GITHUB_OUTPUT"
      fi
      printf '%s\n' "${arquivos_emissor[@]}" | sort >"$p/lista"
      find "$p/$CASO" -mindepth 1 -printf '%P\n' | sort | cmp "$p/lista" -
      if grep -Fq -e inesperado -f "$p/cifra" "$p/log"; then exit 1; fi
      confirmar_fechamento;;
    receptor_*|emissor_*) test "$rc" != 0; test ! -s "$p/chamadas";;
    nova_ok|nova_falha|prova_ok|prova_falha)
      if [[ $CASO == *_ok ]]; then test "$rc" = 0; else test "$rc" != 0; fi
      arquivos=(banco.sh proxy.sh servico.sh instalar.sh iniciar.sh entrega.py conferir-login.py
        atualizar.sh atualizar-banco.sh atualizar-servico.sh iniciar-candidato.sh sonda.py envio.py arturo-mail.socket arturo-mail@.service)
      printf '%s\n' "${arquivos[@]}" entrega entrega/conferida | sort >"$p/lista"
      find "$p/$CASO" -mindepth 1 -printf '%P\n' | sort | cmp "$p/lista" -
      for arq in "${arquivos[@]}"; do cmp "arturo-web/$arq" "$p/$CASO/$arq"; done
      confirmar_fechamento;;
    nova_prazo|https_prazo)
      test "$rc" != 0
      grep -Fq 'janela insuficiente' "$p/log"
      if grep -Eq 'open-instance|close-instance|^ssh' "$p/chamadas"; then exit 1; fi;;
    prova_*|nova_*|https_*) test "$rc" != 0; test ! -s "$p/chamadas";;
    web_ok|web_falha)
      if [[ $CASO == web_ok ]]; then test "$rc" = 0; else test "$rc" != 0; fi
      cmp arturo-web/instalar.sh "$p/recebido/instalar.sh"
      cmp arturo-web/postgresql.py "$p/recebido/postgresql.py"
      test -f "$p/recebido/postgresql/conferida"
      test ! -e "$p/recebido/migrar.sh"; test ! -e "$p/recebido/arturo.sh"
      test "$(grep -c '^ssh$' "$p/chamadas")" = 1
      grep -q close-instance "$p/chamadas"; test "$(cat "$p/estado")" = '[]'
      bash conferir.sh fechar >/dev/null;;
    web_prazo)
      test "$rc" != 0; test ! -s "$p/chamadas"
      grep -Fq 'tempo de preparo esgotado' "$p/log";;
    web_*) test "$rc" != 0; test ! -s "$p/chamadas";;
    cubo_ok|cubo_falha|cubo_importacao|cubo_preparo)
      if [[ $CASO == cubo_falha ]]; then test "$rc" != 0; else test "$rc" = 0; fi
      if [[ $CASO == cubo_preparo ]]; then
        test "$(find "$p/$CASO" -mindepth 1 -maxdepth 1 -printf . | wc -c)" = 2
        cmp "$CUBO_NODE" "$p/$CASO/node.tar.xz"
        cmp cuboprime-preparar.sh "$p/$CASO/cuboprime-preparar.sh"
      else
        test "$(find "$p/$CASO" -mindepth 1 -maxdepth 1 -printf . | wc -c)" = 4
        arquivos=(cuboprime-instalar.sh cuboprime.service)
        if [[ $CASO == cubo_importacao ]]; then arquivos=(cuboprime-importar.sh cuboprime-salas.mjs); fi
        for arquivo in cuboprime.sh "${arquivos[@]}"; do cmp "$arquivo" "$p/$CASO/$arquivo"; done
        cmp "$CUBO_PACOTE" "$p/$CASO/cuboprime-vm.tar.gz"
      fi
      test "$(grep -c '^ssh$' "$p/chamadas")" = 1
      grep -q close-instance "$p/chamadas"; test "$(cat "$p/estado")" = '[]'
      bash conferir.sh fechar >/dev/null;;
    cubo_*) test "$rc" != 0; test ! -s "$p/chamadas";;
    atualizar_ok|atualizar_falha)
      if [[ $CASO == atualizar_ok ]]; then test "$rc" = 0; else test "$rc" != 0; fi
      cmp atualizar-bap.sh "$p/recebido_atualizar/atualizar-bap.sh"
      cmp migrar.sh "$p/recebido_atualizar/migrar.sh"
      test "$(grep -c '^ssh$' "$p/chamadas")" = 1
      grep -q close-instance "$p/chamadas"; test "$(cat "$p/estado")" = '[]'
      bash conferir.sh fechar >/dev/null;;
    atualizar_*) test "$rc" != 0; test ! -s "$p/chamadas";;
    arturo_ok|arturo_falha)
      if [[ $CASO == arturo_ok ]]; then test "$rc" = 0; else test "$rc" != 0; fi
      grep -q '^5af62699a4ed74af5487243a08acd5f3809f660f44b1d51cf33580fe56040413 ' "$p/enviado"
      if grep -Fqf "$p/recibo" "$p/log"; then exit 1; fi
      grep -q close-instance "$p/chamadas"; test "$(cat "$p/estado")" = '[]';;
    arturo_*) test "$rc" != 0; test ! -s "$p/chamadas";;
    instalar) test "$rc" = 0; grep -q deploy "$p/chamadas";;
    outra|conta) test "$rc" != 0; if grep -q deploy "$p/chamadas"; then exit 1; fi;;
    firewall|semhost|base)
      if grep -Eq 'open-instance|close-instance|^ssh' "$p/chamadas"; then exit 1; fi
      if [[ $CASO == base ]]; then test "$rc" = 0; else test "$rc" != 0; fi;;
    incerta)
      test "$rc" != 0; grep -q 'Revisar o firewall' "$p/log"
      if grep -q 'restrito ao console' "$p/log"; then exit 1; fi;;
    falhafechar)
      test "$rc" != 0; grep -q 'Revisar o firewall' "$p/log"
      CASO=recuperar bash conferir.sh fechar
      test "$(cat "$p/estado")" = '[]';;
    *)
      if [[ $CASO == sucesso ]]; then test "$rc" = 0; else test "$rc" != 0; fi
      if [[ $CASO != interrupcao && $CASO != tardia ]]; then grep -q '^ssh' "$p/chamadas"; fi
      grep -q close-instance "$p/chamadas"; test "$(cat "$p/estado")" = '[]';;
  esac
  echo "OK $CASO"
done
