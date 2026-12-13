#!/usr/bin/env bash
# Um módulo inteiro por executor preserva fixtures compartilhadas. Os intervalos
# separam os trechos mais caros da execução 49100369405. Demais recebe inclusive
# arquivos futuros e subpastas, com a descoberta normal do pytest.
set -euo pipefail
grupos=(lotes farois painel tempo demais)
if [[ ${1:-} == --matriz ]]; then
  printf '%s\n' "${grupos[@]}" | jq -Rc -s 'split("\n") | map(select(length>0))'
  exit
fi
grupo=${1:?Informe o grupo de testes}
shift
selecionados=()
ignorados=()
shopt -s nullglob
for arquivo in tests/test_T*.py; do
  case "$arquivo" in
    tests/test_T002[1-4]_*) dono=lotes ;;
    tests/test_T002[5-9]_*|tests/test_T003[0-7]_*) dono=farois ;;
    tests/test_T003[89]_*) dono=painel ;;
    tests/test_T006[7-9]_*) dono=tempo ;;
    *) continue ;;
  esac
  ignorados+=("--ignore=$arquivo")
  if [[ $dono == "$grupo" ]]; then selecionados+=("$arquivo"); fi
done
if [[ $grupo == demais ]]; then
  selecionados=(tests "${ignorados[@]}")
fi
if (( ${#selecionados[@]} == 0 )); then
  echo "Grupo desconhecido ou sem testes: $grupo" >&2
  exit 2
fi
python -m pytest -q --durations=10 "${selecionados[@]}" "$@"
