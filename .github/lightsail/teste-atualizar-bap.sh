#!/usr/bin/env bash
# Exercita atualizar-bap.sh, servicos-bap.sh saude e o ramo atualizar-bap de
# migrar.sh sem sudo real, sem rede e sem tocar na VM ou nos dados de produção.
set -euo pipefail
cd "$(dirname "$0")"
umask 077

# 1. Paridade estrita entre atualizar-bap.sh e preparar-bap.sh (SHAs, Node,
#    caminhos do sparse-checkout, substituições Python e checagens JS/MJS).
python3 - <<'PY'
import re
from pathlib import Path

att = Path("atualizar-bap.sh").read_text(encoding="utf-8")
prep = Path("preparar-bap.sh").read_text(encoding="utf-8")

for nome in ("CENTRAL", "CATALOGO", "PLACAS", "VISITAS"):
    ma = re.search(rf'^REV_{nome}="([0-9a-f]{{40}})"$', att, re.M)
    mp = re.search(rf'^REV_{nome}="([0-9a-f]{{40}})"$', prep, re.M)
    assert ma and mp and ma.group(1) == mp.group(1), f"Divergência REV_{nome}: {ma and ma.group(1)} vs {mp and mp.group(1)}"

for trecho in (
    "v22.24.0",
    '/web/app/ /web/requirements.txt',
    "/servicos/login/ /site/ '/catalogo_grafico/entregas/*.pdf' '/catalogo_grafico/entregas/*.pptx'",
    '/servicos/placas/',
    '/nuvem/visitas/ /requirements-visitas.txt /visitas_maxima.py /visitas_nucleo.py',
    '/relatorios_nucleo.py /bap_dados.py /painel_farol.py',
    'python3 -I - <<\'PY\'',
    '("catalogo/site/app.js", "catalogo/site/estoque/estoque.js")',
    '"/api/placas/veiculo"',
    'mode: "same-origin", referrerPolicy: "strict-origin"',
    'srv.listen(porta, "127.0.0.1", () =>',
    'catalogo/servicos/login/estoque.mjs',
):
    assert trecho in att and trecho in prep, f"Trecho ausente em um dos scripts: {trecho}"
print("OK paridade_preparar_atualizar")
PY

p=$(mktemp -d)
trap 'rm -rf -- "$p"' EXIT

# Prepara estrutura fictícia da VM isolada em $p.
mkdir -p "$p/bin" "$p/scripts" "$p/opt/bap/releases/bap.anterior/node/bin" \
  "$p/opt/bap/releases/bap.anterior/browsers/chromium-1200" \
  "$p/opt/bap/releases/bap.anterior/visitas" \
  "$p/var/lib/bap-migracao" "$p/etc/bap" "$p/var/lib/bap"/{central,catalogo,placas,visitas}
chmod 700 "$p/etc/bap"
touch "$p/var/lib/bap-migracao/ativo"
printf 'playwright==1.49.1\n' >"$p/opt/bap/releases/bap.anterior/visitas/requirements-visitas.txt"
cat >"$p/os-release" <<'EOF'
ID=ubuntu
VERSION_ID="24.04"
EOF

node_real=$(command -v node)
cat >"$p/opt/bap/releases/bap.anterior/node/bin/node" <<EOF
#!/usr/bin/env bash
if [[ \${1:-} == --version ]]; then echo v22.24.0; exit 0; fi
exec "$node_real" "\$@"
EOF
chmod 755 "$p/opt/bap/releases/bap.anterior/node/bin/node"

for s in central catalogo placas visitas; do
  printf 'SEGREDO_%s=nao_vazar\n' "$s" >"$p/etc/bap/$s.env"
  chmod 600 "$p/etc/bap/$s.env"
  printf '{"intocavel":"%s"}\n' "$s" >"$p/var/lib/bap/$s/dados-sentinela.json"
done

export TESTE_DIR="$p"
export python_real
python_real=$(command -v python3)

cat >"$p/bin/id" <<'FAKE'
#!/usr/bin/env bash
if [[ ${1:-} == -un ]]; then echo ubuntu; else exec /usr/bin/id "$@"; fi
FAKE
cat >"$p/bin/uname" <<'FAKE'
#!/usr/bin/env bash
if [[ ${1:-} == -m ]]; then echo x86_64; else exec /usr/bin/uname "$@"; fi
FAKE
cat >"$p/bin/hostname" <<'FAKE'
#!/usr/bin/env bash
echo 172.26.8.210
FAKE
cat >"$p/bin/sleep" <<'FAKE'
#!/usr/bin/env bash
exit 0
FAKE
cat >"$p/bin/df" <<'FAKE'
#!/usr/bin/env bash
if [[ ${CASO:-} == precond_disco_baixo ]]; then
  printf 'Filesystem 1024-blocks Used Available Capacity Mounted on\n/dev/root 20971520 19922944 1048576 95%% /\n'
else
  printf 'Filesystem 1024-blocks Used Available Capacity Mounted on\n/dev/root 20971520 5242880 15728640 25%% /\n'
fi
FAKE
cat >"$p/bin/ss" <<'FAKE'
#!/usr/bin/env bash
porta=${*: -1}
porta=${porta##*:}
alvo=$(readlink -f "$TESTE_DIR/opt/bap/atual")
if [[ ${CASO:-} == rollback_bind_inseguro && $porta == 8102 && $alvo != "$TESTE_DIR/opt/bap/releases/bap.anterior" ]]; then
  printf 'LISTEN 0 128 0.0.0.0:%s 0.0.0.0:*\n' "$porta"
else
  printf 'LISTEN 0 128 127.0.0.1:%s 0.0.0.0:*\n' "$porta"
fi
FAKE
cat >"$p/bin/systemctl" <<'FAKE'
#!/usr/bin/env bash
echo "systemctl $*" >>"$TESTE_DIR/chamadas"
case "$1" in
  is-active)
    if [[ ${*: -1} == bap-visitas.service ]]; then
      [[ ${CASO:-} == precond_visitas_ativo ]] && exit 0 || exit 3
    fi
    exit 0;;
  stop|start)
    [[ ${2:-} == bap-visitas.timer ]] || exit 2
    exit 0;;
  restart)
    [[ "$*" == "restart bap-central.service bap-catalogo.service bap-placas.service" ]] || exit 2
    if [[ ${CASO:-} == rollback_restart && "$(readlink -f "$TESTE_DIR/opt/bap/atual")" != "$TESTE_DIR/opt/bap/releases/bap.anterior" ]]; then
      exit 1
    fi
    exit 0;;
  *) exit 2;;
esac
FAKE
cat >"$p/bin/sudo" <<'FAKE'
#!/usr/bin/env bash
set -euo pipefail
while [[ ${1:-} == -* ]]; do
  case "$1" in
    -n) shift;;
    -u) shift 2;;
    *) shift;;
  esac
done
case "${1:-}" in
  true) exit 0;;
  chown) exit 0;;
  stat)
    if [[ ${2:-} == -c && ${3:-} == %u:%g:%a ]]; then
      echo "0:0:$(stat -c %a "$4")"
      exit 0
    fi
    exec stat "${@:2}";;
  *) exec "$@";;
esac
FAKE
cat >"$p/bin/git" <<'FAKE'
#!/usr/bin/env bash
set -euo pipefail
if [[ $1 == init ]]; then
  mkdir -p "$3"
  exit 0
fi
if [[ $1 == -C ]]; then
  dir=$2
  shift 2
  case "$1" in
    remote|sparse-checkout) exit 0;;
    fetch)
      rev=${*: -1}
      printf '%s\n' "$rev" >"$dir/.rev"
      exit 0;;
    checkout)
      nome=$(basename "$dir")
      case "$nome" in
        central)
          mkdir -p "$dir/web/app"
          printf 'fastapi\n' >"$dir/web/requirements.txt"
          printf 'def criar_app():\n    return None\n' >"$dir/web/app/main.py"
          touch "$dir/web/app/__init__.py";;
        catalogo)
          mkdir -p "$dir/site/estoque" "$dir/site/data" "$dir/servicos/login" "$dir/catalogo_grafico/entregas"
          cat >"$dir/site/app.js" <<'JS'
const PLACAS_URL = "https://bapajudacatalogo-placas.onrender.com/veiculo";
const SEM_RASTRO = { cache: "no-store", credentials: "omit", referrerPolicy: "no-referrer" };
JS
          cat >"$dir/site/estoque/estoque.js" <<'JS'
const PLACAS_URL = "https://bapajudacatalogo-placas.onrender.com/veiculo";
const SEM_RASTRO = { cache: "no-store", credentials: "omit", referrerPolicy: "no-referrer" };
JS
          cat >"$dir/servicos/login/server.mjs" <<'JS'
const srv = { listen() {} };
const porta = 8102;
srv.listen(porta, () => console.log("ok"));
JS
          cat >"$dir/servicos/login/estoque.mjs" <<'JS'
export const ok = true;
JS
          printf '{"produtos":[]}\n' >"$dir/site/data/produtos.json"
          printf '{"veiculos":[]}\n' >"$dir/site/data/oleos_veiculos.json"
          printf 'pdf\n' >"$dir/catalogo_grafico/entregas/catalogo.pdf"
          printf 'pptx\n' >"$dir/catalogo_grafico/entregas/catalogo.pptx";;
        placas)
          mkdir -p "$dir/servicos/placas"
          cat >"$dir/servicos/placas/server.mjs" <<'JS'
const srv = { listen() {} };
const porta = 8103;
srv.listen(porta, () => console.log("ok"));
JS
          ;;
        visitas)
          mkdir -p "$dir/nuvem/visitas"
          printf 'playwright==1.49.1\n' >"$dir/requirements-visitas.txt"
          touch "$dir/nuvem/__init__.py" "$dir/nuvem/visitas/__init__.py" \
            "$dir/nuvem/visitas/rodar.py" "$dir/nuvem/visitas/agenda.py";;
      esac
      exit 0;;
    rev-parse)
      cat "$dir/.rev"
      exit 0;;
  esac
fi
exit 2
FAKE
cat >"$p/bin/python3" <<'FAKE'
#!/usr/bin/env bash
set -euo pipefail
if [[ ${1:-} == -m && ${2:-} == venv ]]; then
  venv=$3
  mkdir -p "$venv/bin"
  cat >"$venv/bin/python" <<'VPY'
#!/usr/bin/env bash
set -euo pipefail
if [[ ${1:-} == -m && ${2:-} == pip ]]; then exit 0; fi
if [[ ${1:-} == -B && ${2:-} == -c ]]; then
  if [[ ${CASO:-} == falha_pre_troca ]]; then exit 10; fi
  exit 0
fi
exec "$python_real" "$@"
VPY
  chmod 755 "$venv/bin/python"
  exit 0
fi
exec "$python_real" "$@"
FAKE
cat >"$p/bin/curl" <<'FAKE'
#!/usr/bin/env bash
set -euo pipefail
url=""
for arg in "$@"; do
  case "$arg" in http://*|https://*) url=$arg ;; esac
done
alvo=$(readlink -f "$TESTE_DIR/opt/bap/atual")
eh_anterior=0
[[ $alvo == "$TESTE_DIR/opt/bap/releases/bap.anterior" ]] && eh_anterior=1
case "$url" in
  http://127.0.0.1:8101/saude)
    if [[ $CASO == rollback_saude_local && $eh_anterior == 0 ]] || [[ $CASO == rollback_critico ]]; then
      echo '{"tz_ok":true,"pacote":{"farois":0},"aviso_pacote":"quebrado"}'
      exit 0
    fi
    echo '{"tz_ok":true,"pacote":{"farois":12},"aviso_pacote":null}';;
  http://127.0.0.1:8102/saude|http://127.0.0.1:8103/saude|http://127.0.0.1:8102/entrar)
    echo '{"ok":true}';;
  https://bapcentral.macuxifdv.com.br/login|https://bapcatalogo.macuxifdv.com.br/entrar)
    echo 200;;
  https://bapcatalogo.macuxifdv.com.br/api/placas/veiculo)
    if [[ $CASO == rollback_https && $eh_anterior == 0 ]]; then echo 502; else echo 405; fi;;
  https://bapcatalogo.macuxifdv.com.br/api/placas/saude)
    echo 404;;
  *) exit 2;;
esac
FAKE
chmod 755 "$p/bin"/*

# Adapta apenas caminhos fixos de diretório/lock/PATH/EUID para o ambiente fictício em $p.
sed \
  -e "s|base=/opt/bap|base=$p/opt/bap|g" \
  -e "s|/etc/os-release|$p/os-release|g" \
  -e "s|/etc/bap|$p/etc/bap|g" \
  -e "s|/var/lib/bap|$p/var/lib/bap|g" \
  atualizar-bap.sh >"$p/scripts/atualizar-bap.sh"

sed \
  -e "s|^export PATH=.*|export PATH=\"$p/bin:\$PATH\"|" \
  -e 's|\$EUID == 0|1 == 1|' \
  -e "s|/run/lock/servicos-bap.lock|$p/servicos-bap.lock|g" \
  -e "s|verificar_https \"\$catalogo\" /api/placas/veiculo 405 10|verificar_https \"\$catalogo\" /api/placas/veiculo 405 1|" \
  servicos-bap.sh >"$p/scripts/servicos-bap.sh"

export PATH="$p/bin:$PATH"

for CASO in ok precond_env_644 precond_disco_baixo precond_visitas_ativo falha_pre_troca rollback_restart rollback_bind_inseguro rollback_saude_local rollback_https rollback_critico; do
  export CASO
  find "$p/opt/bap/releases" -mindepth 1 -maxdepth 1 ! -name bap.anterior -exec rm -rf -- {} +
  ln -sfnT "$p/opt/bap/releases/bap.anterior" "$p/opt/bap/atual"
  chmod 600 "$p/etc/bap/central.env"
  if [[ $CASO == precond_env_644 ]]; then chmod 644 "$p/etc/bap/central.env"; fi
  : >"$p/chamadas"
  rc=0
  (cd "$p/scripts" && bash "$p/scripts/atualizar-bap.sh") >"$p/log" 2>&1 || rc=$?

  # Dados de produção, segredos e symlink temporário nunca vazam nem se corrompem.
  test ! -e "$p/opt/bap/.atual.novo"
  for s in central catalogo placas visitas; do
    test "$(cat "$p/var/lib/bap/$s/dados-sentinela.json")" = "{\"intocavel\":\"$s\"}"
    if grep -Fq "nao_vazar" "$p/log"; then exit 1; fi
  done

  case "$CASO" in
    ok)
      test "$rc" = 0
      novo=$(readlink -f "$p/opt/bap/atual")
      test "$novo" != "$p/opt/bap/releases/bap.anterior"
      test -d "$p/opt/bap/releases/bap.anterior"
      grep -Fq '"/api/placas/veiculo"' "$novo/catalogo/site/app.js"
      grep -Fq 'mode: "same-origin", referrerPolicy: "strict-origin"' "$novo/catalogo/site/app.js"
      grep -Fq '"/api/placas/veiculo"' "$novo/catalogo/site/estoque/estoque.js"
      grep -Fq 'mode: "same-origin", referrerPolicy: "strict-origin"' "$novo/catalogo/site/estoque/estoque.js"
      grep -Fq 'srv.listen(porta, "127.0.0.1", () =>' "$novo/catalogo/servicos/login/server.mjs"
      grep -Fq 'srv.listen(porta, "127.0.0.1", () =>' "$novo/placas/servicos/placas/server.mjs"
      test "$(wc -l <"$novo/REVISOES")" = 4
      test "$(grep -c '^systemctl restart ' "$p/chamadas")" = 1
      grep -Fxq 'systemctl stop bap-visitas.timer' "$p/chamadas"
      grep -Fxq 'systemctl start bap-visitas.timer' "$p/chamadas"
      ;;
    precond_env_644|precond_disco_baixo|precond_visitas_ativo|falha_pre_troca)
      # Inclusive quando comando pré-troca sai com 10 (falha_pre_troca), normaliza para 1.
      test "$rc" = 1
      test "$(readlink -f "$p/opt/bap/atual")" = "$p/opt/bap/releases/bap.anterior"
      test "$(find "$p/opt/bap/releases" -mindepth 1 -maxdepth 1 | wc -l)" = 1
      if grep -q '^systemctl restart ' "$p/chamadas"; then exit 1; fi
      if [[ $CASO == precond_visitas_ativo ]]; then
        grep -Fxq 'systemctl stop bap-visitas.timer' "$p/chamadas"
        grep -Fxq 'systemctl start bap-visitas.timer' "$p/chamadas"
      fi
      ;;
    rollback_restart|rollback_bind_inseguro|rollback_saude_local|rollback_https)
      test "$rc" = 10
      test "$(readlink -f "$p/opt/bap/atual")" = "$p/opt/bap/releases/bap.anterior"
      test "$(find "$p/opt/bap/releases" -mindepth 1 -maxdepth 1 | wc -l)" = 1
      test "$(grep -c '^systemctl restart ' "$p/chamadas")" = 2
      grep -Fxq 'systemctl start bap-visitas.timer' "$p/chamadas"
      ;;
    rollback_critico)
      test "$rc" = 11
      test "$(readlink -f "$p/opt/bap/atual")" = "$p/opt/bap/releases/bap.anterior"
      test "$(find "$p/opt/bap/releases" -mindepth 1 -maxdepth 1 | wc -l)" = 2
      test "$(grep -c '^systemctl restart ' "$p/chamadas")" = 2
      grep -Fxq 'systemctl start bap-visitas.timer' "$p/chamadas"
      ;;
  esac
  echo "OK atualizar-bap $CASO"
done

# 2. Testa o mapeamento seguro no ramo atualizar-bap de migrar.sh (incluindo 124/143)
#    e o confinamento de stdout/stderr no log 0600 da VM sem vazar para o stdout do CI (&3).
mkdir -p "$p/migrar" "$p/migrar_home"
sed "s|base=/var/lib/bap-migracao|base=$p/var/lib/bap-migracao|" migrar.sh >"$p/migrar/migrar.sh"
for codigo in 0 1 10 11 124 143; do
  rm -f "$p/migrar_home"/.bap-atualizar-bap.*
  cat >"$p/migrar/atualizar-bap.sh" <<EOF
#!/usr/bin/env bash
echo "DETALHE_INTERNO_STDOUT_$codigo"
echo "DETALHE_INTERNO_STDERR_$codigo" >&2
exit $codigo
EOF
  rc=0
  (cd "$p/migrar" && HOME="$p/migrar_home" bash migrar.sh atualizar-bap) >"$p/migrar.out" 2>&1 || rc=$?
  test "$rc" = "$codigo"
  if grep -Fq "DETALHE_INTERNO_" "$p/migrar.out"; then exit 1; fi
  log_vm=$(ls "$p/migrar_home"/.bap-atualizar-bap.*)
  test "$(stat -c %a "$log_vm")" = 600
  grep -Fq "DETALHE_INTERNO_STDOUT_$codigo" "$log_vm"
  grep -Fq "DETALHE_INTERNO_STDERR_$codigo" "$log_vm"
  case "$codigo" in
    0) grep -Fq 'Nova versão BAP publicada em /opt/bap/atual' "$p/migrar.out";;
    1) grep -Fq 'Falha antes da troca de versão. Produção anterior intacta.' "$p/migrar.out";;
    10) grep -Fq 'Rollback automático para a versão anterior concluído e saudável.' "$p/migrar.out";;
    11) grep -Fq 'Falha na verificação da nova versão e no rollback automático.' "$p/migrar.out";;
    124|143)
      grep -Fq 'Atualização interrompida ou tempo esgotado.' "$p/migrar.out"
      if grep -Fq 'Produção anterior intacta' "$p/migrar.out"; then exit 1; fi;;
  esac
  echo "OK migrar atualizar-bap rc=$codigo"
done
