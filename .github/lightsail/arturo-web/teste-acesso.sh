#!/usr/bin/env bash
# Só pares descartáveis. Nunca mostrar os dados privados nem usá-los em argumentos.
set -euo pipefail
[[ $- != *x* ]]
ulimit -c 0
umask 077
dir=$(cd "$(dirname "$0")" && pwd)
app=$dir/acesso.mjs
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
cd "$tmp"

# A saída privada deve ser capturada por um pipe, nunca por arquivo.
if node "$app" gerar >resultado 2>erro; then exit 1; fi
[[ ! -s resultado ]]
privada=$(node "$app" gerar)
outra=$(node "$app" gerar)
publica=$(printf '%s' "$privada" | node "$app" publico)
[[ $privada == PK1.* && $publica == AT1.* && ${#publica} == 91 ]]
printf '%s' "$publica" | node "$app" validar
echo 'OK geração local, chave pública e canal da chave privada'

falhar() {
    local saida
    if saida=$(node "$app" "$@" 2>erro); then return 1; fi
    [[ -z $saida ]] && grep -Fxq 'Arturo Web: código de acesso ou canal privado inválido.' erro
}
# Ponto inválido mesmo com envelope e tamanho corretos.
invalido=$(node -e 'console.log("AT1."+Buffer.concat([Buffer.from([4]),Buffer.alloc(64)]).toString("base64url"))')
for texto in "" "$invalido" "$privada" "${publica}=" "${publica:0:-1}" "$publica"$'\n' "$publica;true"; do
    printf '%s' "$texto" | falhar validar
    printf '%s' "$texto" | falhar origem
done
printf '%s' "$publica" | falhar publico
if printf '%s' "$publica" | node "$app" origem >resultado 2>erro; then exit 1; fi
[[ ! -s resultado && ! -e retorno && ! -e senha ]]
echo 'OK formatos indevidos, ponto fora da curva e gravação em arquivo recusados'

senha=$(printf '%s' "$publica" | node "$app" origem)
resposta=$(cat retorno)
# Trocar um bit só no escalar do PKCS#8 preserva a sintaxe e o ponto declarado.
corrompida=$(printf '%s' "$privada" | node -e '
    const der = Buffer.from(require("node:fs").readFileSync(0, "utf8").slice(4), "base64url");
    der[40] ^= 1;
    process.stdout.write("PK1." + der.toString("base64url"));
')
printf '%s' "$corrompida" | falhar publico
printf '%s' "$corrompida" | falhar receber "$resposta"
echo 'OK divergência entre escalar privado e ponto público recusada'
[[ ${#senha} == 46 && $resposta == VM1.* && $(wc -c <retorno) == 125 ]]
[[ $(stat -c %a retorno) == 600 && ! -e senha ]]
printf '%s' "$senha" | python3 -IB "$dir/conferir-login.py" validar
titular=$(printf '%s' "$privada" | node "$app" receber "$resposta")
[[ $titular == "$senha" ]]
printf '%s' "$publica" | falhar origem
[[ $(cat retorno) == "$resposta" ]]
printf '%s' "$outra" | falhar receber "$resposta"
printf '%s' "$privada" | falhar receber "${resposta}x"
printf '%s' "$privada" | falhar receber "${resposta:0:4}00000000000000000000000000000000${resposta:36}"
if printf '%s' "$privada" | node "$app" receber "$resposta" >resultado 2>erro; then exit 1; fi
[[ ! -s resultado ]]
echo 'OK acordo do titular e da VM, recusa de outro aparelho e de retorno inválido'

mkdir nova
cd nova
segunda=$(printf '%s' "$publica" | node "$app" origem)
[[ $segunda != "$senha" && $(cat retorno) != "$resposta" ]]
for arquivo in retorno ../retorno ../erro; do
    conteudo=$(cat "$arquivo")
    [[ $conteudo != *"$privada"* && $conteudo != *"$senha"* && $conteudo != *"$segunda"* ]]
done
echo 'OK chave efêmera nova e saídas sem credenciais'
