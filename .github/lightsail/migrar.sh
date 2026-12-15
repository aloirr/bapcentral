#!/usr/bin/env bash
# Operações fechadas do primeiro corte. Nenhum caminho recebido do GitHub.
set -euo pipefail
umask 077
test "$(id -un)" = ubuntu
hostname -I | tr ' ' '\n' | grep -Fxq 172.26.8.210
base=/var/lib/bap-migracao
if [[ $1 != validar-copias && $1 != atualizar-bap ]]; then
  sudo install -d -o root -g root -m 700 "$base"
fi
# Sessões interrompidas não podem se sobrepor ao operador que retomou o trabalho.
exec 8>"$HOME/.bap-migracao.lock"
flock -n 8
operacao=$1
log=$(mktemp "$HOME/.bap-$operacao.XXXXXXXX")
exec 3>&1
exec >"$log" 2>&1
etapa=precondicoes
trap 'echo "Falha na etapa $etapa. Registro restrito na VM." >&3' ERR
receber() {
  base64 -d <envelope | sudo age -d -i "$base/age" | sudo python3 -I receber.py "$1"
}
inativo() {
  sudo test ! -e "$base/ativacao"
  for nome in bap-central bap-catalogo bap-placas; do
    if sudo systemctl is-active --quiet "$nome"; then return 1; fi
  done
}
case "$operacao" in
  preparar)
    inativo
    etapa=unidades
    sudo bash servicos-bap.sh preparar
    etapa=identidade
    sudo env DEBIAN_FRONTEND=noninteractive apt-get -qq -y install age
    if ! sudo test -s "$base/render"; then
      sudo ssh-keygen -q -t ed25519 -f "$base/render" -N '' -C bap-transferencia
    fi
    if ! sudo test -s "$base/age"; then
      sudo age-keygen -o "$base/age"
    fi
    sudo ssh-keygen -y -f "$base/render" | awk '$1=="ssh-ed25519" {print $1,$2,"bap-transferencia"}' >&3
    sudo age-keygen -y "$base/age" >&3
    if ! sudo test -f "$base/preparado"; then
      etapa=aplicativos
      bash preparar-bap.sh
      sudo touch "$base/preparado"
    fi
    ;;
  configurar)
    inativo
    sudo test -f "$base/preparado"
    etapa=parametros
    receber configurar
    etapa=acesso-render
    sudo python3 -I receber.py acesso
    ;;
  copiar)
    inativo
    sudo test -f "$base/preparado"
    etapa=copia
    receber copiar
    ;;
  ativar)
    inativo
    etapa=integridade
    receber conferir
    etapa=ativacao
    # A partir daqui manter os dados intactos mesmo após falha. Não sobrepor escritas.
    sudo touch "$base/ativacao"
    sudo bash servicos-bap.sh ativar
    sudo touch "$base/ativo"
    ;;
  visitas)
    sudo test -f "$base/ativo"
    etapa=agenda
    receber visitas
    sudo bash servicos-bap.sh visitas
    ;;
  recuar)
    etapa=interrupcao
    sudo bash servicos-bap.sh recuar
    ;;
  validar-copias)
    etapa=restauracao-temporaria
    sudo python3 -I receber.py validar-copias
    echo "Três cópias restauradas em pastas temporárias e conferidas por SHA-256." >&3
    etapa=servicos
    for nome in bap-central.service bap-catalogo.service bap-placas.service bap-visitas.timer; do
      systemctl is-active --quiet "$nome"
    done
    for porta in 8101 8102 8103; do
      [[ $(curl --noproxy '*' --max-time 8 -sS -o /dev/null -w '%{http_code}' "http://127.0.0.1:$porta/saude") == 200 ]] || {
        echo "Falha na saúde de um serviço local." >&3
        exit 1
      }
    done
    echo "Central, Catálogo e Placas saudáveis. Agendamento de Visitas ativo." >&3
    ;;
  atualizar-bap)
    sudo test -f "$base/ativo"
    etapa=atualizacao-bap
    rc_atualizar=0
    bash atualizar-bap.sh || rc_atualizar=$?
    if (( rc_atualizar != 0 )); then
      if (( rc_atualizar == 10 )); then
        msg="Falha na verificação da nova versão. Rollback automático para a versão anterior concluído e saudável."
      elif (( rc_atualizar == 11 )); then
        msg="Falha na verificação da nova versão e no rollback automático. Inspecionar /opt/bap/atual na VM."
      elif (( rc_atualizar == 124 || rc_atualizar >= 128 )); then
        msg="Atualização interrompida ou tempo esgotado. Inspecionar /opt/bap/atual e os serviços na VM."
      else
        msg="Falha antes da troca de versão. Produção anterior intacta."
      fi
      echo "$msg Registro restrito na VM." >&3
      exit "$rc_atualizar"
    fi
    echo "Nova versão BAP publicada em /opt/bap/atual com saúde local e HTTPS confirmadas." >&3
    ;;
  encerrar)
    sudo test -f "$base/ativo"
    etapa=encerrar
    sudo rm -f -- "$base/render" "$base/render.pub" "$base/age"
    ;;
  *) exit 2 ;;
esac
echo "BAP $operacao concluído." >&3
