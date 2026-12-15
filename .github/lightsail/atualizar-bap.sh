#!/usr/bin/env bash
# Atualização atômica da VM macuxi-bap (BAP Central, Catálogo BAP, Placas e Visitas).
# Cria uma nova pasta em /opt/bap/releases/, preserva integralmente /var/lib/bap/*,
# /etc/bap/* e a versão anterior, troca /opt/bap/atual atomicamente via rename(2),
# valida saúde via servicos-bap.sh saude e executa rollback automático em falha pós-troca.
set -euo pipefail
timeout --kill-after=10s 530s bash -s <<'ATUALIZAR_BAP'
set -Eeuo pipefail
umask 077

# Revisões fixas (SHA completo de 40 caracteres, sincronizadas com preparar-bap.sh).
REV_CENTRAL="30bdaa888ee81aa275c814c30dc00a53ea10142f"
REV_CATALOGO="f906ff618847eecf23a593e117dc592487327cb4"
REV_PLACAS="d49fc9523c2b70ec7728fb19e3306081d2b8de6d"
REV_VISITAS="30bdaa888ee81aa275c814c30dc00a53ea10142f"

base=/opt/bap
scripts_dir=$PWD
apps=(bap-central.service bap-catalogo.service bap-placas.service)
etapa=precondicoes
tmp=""
destino=""
anterior=""
trocado=0
concluido=0
timer_pausado=0

trocar_atual() {
  sudo -n rm -f -- "$base/.atual.novo" \
    && sudo -n ln -sT "$1" "$base/.atual.novo" \
    && sudo -n mv -Tf "$base/.atual.novo" "$base/atual"
}

limpar() {
  local rc=$?
  [[ -n "${tmp:-}" ]] && rm -rf -- "$tmp"
  sudo -n rm -f -- "$base/.atual.novo" || true
  if (( timer_pausado == 1 )); then
    sudo -n systemctl start bap-visitas.timer || true
  fi
  if (( concluido == 0 && trocado == 0 )); then
    if [[ -n "${destino:-}" && "$destino" == "$base/releases/bap."* ]]; then
      sudo -n rm -rf -- "$destino" || true
    fi
    # Evita colidir com os códigos de rollback (10/11) em falhas pré-troca.
    if (( rc == 10 || rc == 11 )); then
      rc=1
    fi
  fi
  exit "$rc"
}
trap 'echo "Falha na atualização BAP ($etapa, linha $LINENO)" >&2' ERR
trap limpar EXIT

# 1. Pré-condições da VM e preservação dos dados ativos.
[[ $(id -un) == ubuntu && $(uname -m) == x86_64 ]]
hostname -I | tr ' ' '\n' | grep -Fxq 172.26.8.210
. /etc/os-release
[[ $ID == ubuntu && $VERSION_ID == 24.04 ]]
sudo -n true
sudo -n test -f /var/lib/bap-migracao/ativo
[[ -f "$scripts_dir/servicos-bap.sh" ]]

for sha in "$REV_CENTRAL" "$REV_CATALOGO" "$REV_PLACAS" "$REV_VISITAS"; do
  [[ $sha =~ ^[0-9a-f]{40}$ ]]
done

[[ ! -L "$base" && -d "$base" && ! -L "$base/releases" && -d "$base/releases" ]]
[[ -L "$base/atual" ]]
anterior=$(readlink -f "$base/atual")
[[ -d "$anterior" && $(dirname "$anterior") == "$base/releases" ]]
[[ ! -L "$anterior/node" && -x "$anterior/node/bin/node" ]]
[[ ! -L "$anterior/browsers" && -d "$anterior/browsers" ]]

sudo -n test -d /etc/bap
sudo -n test ! -L /etc/bap
[[ $(sudo -n stat -c %u:%g:%a /etc/bap) == 0:0:700 ]]
sudo -n test -d /var/lib/bap
sudo -n test ! -L /var/lib/bap
for servico in central catalogo placas visitas; do
  arq="/etc/bap/$servico.env"
  sudo -n test -s "$arq"
  sudo -n test -f "$arq"
  sudo -n test ! -L "$arq"
  [[ $(sudo -n stat -c %u:%g:%a "$arq") == 0:0:600 ]]
  sudo -n test -d "/var/lib/bap/$servico"
  sudo -n test ! -L "/var/lib/bap/$servico"
done

livre_kb=$(df -Pk "$base/releases" | awk 'NR==2 {print $4}')
[[ $livre_kb =~ ^[0-9]+$ && $livre_kb -ge 2097152 ]]

# 2. Preparação isolada da nova release sem alterar $anterior nem /opt/bap/atual.
etapa=destino
tmp=$(mktemp -d)
destino=$(sudo -n mktemp -d "$base/releases/bap.XXXXXXXXXXXX")
sudo -n chown ubuntu:ubuntu "$destino"
export GIT_TERMINAL_PROMPT=0 GIT_CONFIG_NOSYSTEM=1 GIT_CONFIG_GLOBAL=/dev/null

baixar() {
  local nome=$1 repositorio=$2 revisao=$3
  shift 3
  local pasta=$tmp/$nome
  etapa=$nome
  echo "Baixando $nome em $revisao"
  git init -q "$pasta"
  git -C "$pasta" remote add origin "https://github.com/aloirr/$repositorio.git"
  git -C "$pasta" sparse-checkout set --no-cone "$@"
  git -C "$pasta" fetch -q --no-tags --depth=1 --filter=blob:none origin "$revisao"
  git -C "$pasta" checkout -q --detach "$revisao"
  [[ $(git -C "$pasta" rev-parse HEAD) == "$revisao" ]]
  mkdir "$destino/$nome"
  mv "$pasta"/* "$destino/$nome/"
  [[ -z $(find "$destino/$nome" -type l -print -quit) ]]
  printf '%s %s\n' "$nome" "$revisao" >>"$destino/REVISOES"
}

baixar central bapcentral "$REV_CENTRAL" /web/app/ /web/requirements.txt
baixar catalogo bapajudacatalogo "$REV_CATALOGO" \
  /servicos/login/ /site/ '/catalogo_grafico/entregas/*.pdf' '/catalogo_grafico/entregas/*.pptx'
baixar placas bapajudacatalogo "$REV_PLACAS" /servicos/placas/
baixar visitas bapcentral "$REV_VISITAS" \
  /nuvem/visitas/ /requirements-visitas.txt /visitas_maxima.py /visitas_nucleo.py \
  /relatorios_nucleo.py /bap_dados.py /painel_farol.py

cd "$destino"

# 3. Reaproveita Node v22.24.0 e navegadores compatíveis da versão anterior.
etapa=node
cp -RP --preserve=mode "$anterior/node" "$destino/node"
[[ $("$destino/node/bin/node" --version) == v22.24.0 ]]

etapa=browsers
if [[ -f "$anterior/visitas/requirements-visitas.txt" ]]; then
  pw_ant=$(grep -E '^playwright==' "$anterior/visitas/requirements-visitas.txt")
  pw_nov=$(grep -E '^playwright==' "$destino/visitas/requirements-visitas.txt")
  [[ -n $pw_ant && $pw_ant == "$pw_nov" ]]
fi
cp -RP --preserve=mode "$anterior/browsers" "$destino/browsers"
test -n "$(find "$destino/browsers" -maxdepth 2 -name 'chromium-*' -print -quit)"

# 4. Ajustes locais exclusivos da VM (proxy /api/placas e bind em 127.0.0.1).
etapa=catalogo
python3 -I - <<'PY'
from pathlib import Path

def substituir(arquivo, antes, depois):
    caminho = Path(arquivo)
    texto = caminho.read_text(encoding="utf-8")
    if texto.count(antes) != 1:
        raise SystemExit(f"Rever empacotamento de {arquivo}")
    caminho.write_text(texto.replace(antes, depois), encoding="utf-8")

for pagina in ("catalogo/site/app.js", "catalogo/site/estoque/estoque.js"):
    substituir(pagina, '"https://bapajudacatalogo-placas.onrender.com/veiculo"', '"/api/placas/veiculo"')
    substituir(pagina, 'credentials: "omit", referrerPolicy: "no-referrer"',
               'credentials: "omit", mode: "same-origin", referrerPolicy: "strict-origin"')

for servidor in ("catalogo/servicos/login/server.mjs", "placas/servicos/placas/server.mjs"):
    substituir(servidor, 'srv.listen(porta, () =>', 'srv.listen(porta, "127.0.0.1", () =>')
PY

for js in \
  catalogo/site/app.js \
  catalogo/site/estoque/estoque.js \
  catalogo/servicos/login/server.mjs \
  catalogo/servicos/login/estoque.mjs \
  placas/servicos/placas/server.mjs; do
  "$destino/node/bin/node" --check "$js"
done
test -s catalogo/site/data/produtos.json
test -s catalogo/site/data/oleos_veiculos.json
test -n "$(find catalogo/catalogo_grafico/entregas -name '*.pdf' -print -quit)"
test -n "$(find catalogo/catalogo_grafico/entregas -name '*.pptx' -print -quit)"

# 5. Ambientes Python isolados no caminho físico definitivo da nova release.
etapa=python
export TZ=America/Manaus PYTHONDONTWRITEBYTECODE=1 PIP_DISABLE_PIP_VERSION_CHECK=1
ambiente() {
  python3 -m venv "$1"
  "$1/bin/python" -m pip --isolated install --no-input --only-binary=:all: -q -r "$2"
  "$1/bin/python" -m pip check
}
ambiente "$destino/venv" "$destino/central/web/requirements.txt"
ambiente "$destino/venv-visitas" "$destino/visitas/requirements-visitas.txt"

# 6. Permissões e validação pré-troca com as contas reais de serviço.
etapa=permissoes
sudo -n chown -R root:root "$destino"
sudo -n chmod -R u=rwX,go=rX "$destino"
(cd "$destino/central/web" && sudo -n -u bap-central env TZ=America/Manaus "$destino/venv/bin/python" -B -c 'from app.main import criar_app')
(cd "$destino/visitas" && sudo -n -u bap-visitas env PLAYWRIGHT_BROWSERS_PATH="$destino/browsers" \
  "$destino/venv-visitas/bin/python" -B -c 'import nuvem.visitas.rodar, nuvem.visitas.agenda, playwright')
sudo -n -u bap-catalogo "$destino/node/bin/node" --check "$destino/catalogo/servicos/login/server.mjs"
sudo -n -u bap-catalogo "$destino/node/bin/node" --check "$destino/catalogo/servicos/login/estoque.mjs"
sudo -n -u bap-placas "$destino/node/bin/node" --check "$destino/placas/servicos/placas/server.mjs"

# 7. Margem de tempo e proteção contra corrida com bap-visitas antes da troca.
etapa=janela_troca
(( SECONDS <= 390 ))
if sudo -n systemctl is-active --quiet bap-visitas.timer; then
  sudo -n systemctl stop bap-visitas.timer
  timer_pausado=1
fi
if sudo -n systemctl is-active --quiet bap-visitas.service; then
  echo "Coleta bap-visitas.service em andamento; abortando antes da troca." >&2
  exit 1
fi

# 8. Troca atômica (rename), reinício dos aplicativos e rollback automático em falha.
etapa=troca
trocado=1
falhou_troca=0
trocar_atual "$destino" || falhou_troca=1
if (( falhou_troca == 0 )); then
  sudo -n systemctl restart "${apps[@]}" || falhou_troca=1
fi
if (( falhou_troca == 0 )); then
  etapa=saude
  sudo -n bash "$scripts_dir/servicos-bap.sh" saude || falhou_troca=1
fi
if (( falhou_troca != 0 )); then
  etapa=rollback
  echo "Falha após troca de versão; iniciando rollback automático para $anterior" >&2
  if trocar_atual "$anterior" \
    && sudo -n systemctl restart "${apps[@]}" \
    && sudo -n bash "$scripts_dir/servicos-bap.sh" saude; then
    sudo -n rm -rf -- "$destino" || true
    echo "Rollback automático concluído e validado em $anterior" >&2
    exit 10
  fi
  echo "CRÍTICO: rollback automático falhou; preservando $destino e $anterior" >&2
  exit 11
fi

concluido=1
echo "Atualização BAP concluída: $anterior -> $destino"
ATUALIZAR_BAP
