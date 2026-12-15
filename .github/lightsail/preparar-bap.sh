#!/usr/bin/env bash
# Primeira instalação, somente código e dependências. Nenhuma unidade é iniciada aqui.
# Também funciona recebido por "bash -s". O limite inclui downloads e encerramento.
set -euo pipefail
timeout --kill-after=10s 530s bash -s <<'PREPARAR_BAP'
set -Eeuo pipefail
umask 077
etapa=destino
trap 'echo "Falha no preparo BAP ($etapa, linha $LINENO)" >&2' ERR
[[ $(id -un) == ubuntu && $(uname -m) == x86_64 ]]
hostname -I | tr ' ' '\n' | grep -qx 172.26.8.210
. /etc/os-release
[[ $ID == ubuntu && $VERSION_ID == 24.04 ]]
sudo -n true
base=/opt/bap
[[ ! -L "$base" && ! -L "$base/releases" ]]
sudo -n install -d -o root -g root -m 0755 "$base" "$base/releases"
# Não substituir a versão de um serviço instalado, nem seguir um link quebrado.
if [[ -e "$base/atual" || -L "$base/atual" ]]; then
  echo 'Já existe /opt/bap/atual. O preparo inicial não troca a versão.' >&2
  exit 1
fi

etapa=dependencias
sudo -n env DEBIAN_FRONTEND=noninteractive NEEDRESTART_MODE=l apt-get -qq update
sudo -n env DEBIAN_FRONTEND=noninteractive NEEDRESTART_MODE=l apt-get -y -qq --no-install-recommends install \
  age ca-certificates curl git python3-venv tini xz-utils \
  fonts-liberation fonts-noto-color-emoji libasound2t64 libatk-bridge2.0-0t64 libatk1.0-0t64 \
  libcairo2 libcups2t64 libdbus-1-3 libdrm2 libgbm1 libglib2.0-0t64 libnspr4 libnss3 \
  libpango-1.0-0 libx11-6 libxcb1 libxcomposite1 libxdamage1 libxext6 libxfixes3 \
  libxkbcommon0 libxrandr2 libxshmfence1
etapa=contas
for servico in central catalogo placas visitas; do
  conta=bap-$servico
  casa=/var/lib/bap/$servico
  if ! getent passwd "$conta" >/dev/null; then
    sudo -n useradd --system --user-group --home-dir "$casa" --no-create-home --shell /usr/sbin/nologin "$conta"
  fi
  [[ $(id -gn "$conta") == "$conta" && $(id -u "$conta") -gt 0 ]]
  [[ $(getent passwd "$conta" | cut -d: -f6,7) == "$casa:/usr/sbin/nologin" ]]
done

# O caminho físico definitivo mantém os shebangs dos ambientes virtuais válidos.
# Só a pasta temporária do próprio instalador é removida ao terminar.
tmp=$(mktemp -d)
trap 'rm -rf -- "${tmp:?}"' EXIT
destino=$(sudo -n mktemp -d "$base/releases/bap.XXXXXXXXXXXX")
sudo -n chown ubuntu:ubuntu "$destino"
export GIT_TERMINAL_PROMPT=0 GIT_CONFIG_NOSYSTEM=1 GIT_CONFIG_GLOBAL=/dev/null
baixar() {
  local nome=$1 repositorio=$2 revisao=$3
  shift 3
  local pasta=$tmp/$nome
  etapa=$nome
  echo "Preparando $nome em $revisao"
  git init -q "$pasta"
  git -C "$pasta" remote add origin "https://github.com/aloirr/$repositorio.git"
  git -C "$pasta" sparse-checkout set --no-cone "$@"
  git -C "$pasta" fetch -q --no-tags --depth=1 --filter=blob:none origin "$revisao"
  git -C "$pasta" checkout -q --detach "$revisao"
  [[ $(git -C "$pasta" rev-parse HEAD) == "$revisao" ]]
  # Nenhum histórico, link ou arquivo fora da seleção entra na versão.
  mkdir "$destino/$nome"
  mv "$pasta"/* "$destino/$nome/"
  [[ -z $(find "$destino/$nome" -type l -print -quit) ]]
  printf '%s %s\n' "$nome" "$revisao" >>"$destino/REVISOES"
}
REV_CENTRAL="30bdaa888ee81aa275c814c30dc00a53ea10142f"
REV_CATALOGO="f906ff618847eecf23a593e117dc592487327cb4"
REV_PLACAS="d49fc9523c2b70ec7728fb19e3306081d2b8de6d"
REV_VISITAS="30bdaa888ee81aa275c814c30dc00a53ea10142f"
baixar central bapcentral "$REV_CENTRAL" /web/app/ /web/requirements.txt
baixar catalogo bapajudacatalogo "$REV_CATALOGO" \
  /servicos/login/ /site/ '/catalogo_grafico/entregas/*.pdf' '/catalogo_grafico/entregas/*.pptx'
baixar placas bapajudacatalogo "$REV_PLACAS" /servicos/placas/
baixar visitas bapcentral "$REV_VISITAS" \
  /nuvem/visitas/ /requirements-visitas.txt /visitas_maxima.py /visitas_nucleo.py \
  /relatorios_nucleo.py /bap_dados.py /painel_farol.py

cd "$destino"
etapa=node
arquivo=node-v22.24.0-linux-x64
if [[ -f "$HOME/bap-preparo/node.tar.xz" ]]; then
  cp "$HOME/bap-preparo/node.tar.xz" "$tmp/node.tar.xz"
else
  curl -fsSL --proto '=https' --proto-redir '=https' --retry 2 --max-time 60 \
    "https://nodejs.org/dist/v22.24.0/$arquivo.tar.xz" -o "$tmp/node.tar.xz"
fi
echo "d97f6cf3dcda8aac8401ffc168b0e6b6debb387a10816752e40e4bc88de33fa2  $tmp/node.tar.xz" | sha256sum -c -
mkdir -p node/bin
tar -xJf "$tmp/node.tar.xz" -C node --strip-components=1 "$arquivo/bin/node" "$arquivo/LICENSE"
[[ $(node/bin/node --version) == v22.24.0 ]]

etapa=catalogo
# Só na cópia da VM. /contar e /mais-vistos usam a mesma base de /veiculo.
# Os POSTs precisam de Origin exato. Não enviar URL da página, cookies ou credenciais.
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
  node/bin/node --check "$js"
done
test -s catalogo/site/data/produtos.json
test -s catalogo/site/data/oleos_veiculos.json
test -n "$(find catalogo/catalogo_grafico/entregas -name '*.pdf' -print -quit)"
test -n "$(find catalogo/catalogo_grafico/entregas -name '*.pptx' -print -quit)"

etapa=python
export TZ=America/Manaus PYTHONDONTWRITEBYTECODE=1 PIP_DISABLE_PIP_VERSION_CHECK=1
ambiente() {
  python3 -m venv "$1"
  "$1/bin/python" -m pip --isolated install --no-input --only-binary=:all: -q -r "$2"
  "$1/bin/python" -m pip check
}
ambiente venv central/web/requirements.txt
ambiente venv-visitas visitas/requirements-visitas.txt
etapa=chromium
export PLAYWRIGHT_BROWSERS_PATH="$destino/browsers"
venv-visitas/bin/python -m playwright install chromium

etapa=permissoes
sudo -n chown -R root:root "$destino"
sudo -n chmod -R u=rwX,go=rX "$destino"
# Não criar aplicações, iniciar processos de serviço ou carregar configuração privada.
(cd central/web && sudo -n -u bap-central env TZ=America/Manaus "$destino/venv/bin/python" -B -c 'from app.main import criar_app')
(cd visitas && sudo -n -u bap-visitas env PLAYWRIGHT_BROWSERS_PATH="$PLAYWRIGHT_BROWSERS_PATH" \
  "$destino/venv-visitas/bin/python" -B -c 'import nuvem.visitas.rodar, nuvem.visitas.agenda, playwright')
sudo -n -u bap-catalogo node/bin/node --check catalogo/servicos/login/server.mjs
sudo -n -u bap-catalogo node/bin/node --check catalogo/servicos/login/estoque.mjs
sudo -n -u bap-placas node/bin/node --check placas/servicos/placas/server.mjs

etapa=conclusao
sudo -n ln -sT "$destino" "$base/atual"
echo 'BAP preparado em /opt/bap/atual. Serviços não iniciados.'
PREPARAR_BAP
