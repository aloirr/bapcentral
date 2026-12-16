# Cubo Prime na macuxi-bap (T-0092 e T-0093)

O gerente do BAP opera a VM. O gerente do Cubo Prime responde pelo jogo, seus dados e clientes. A entrega 1.0.4 usa apenas 127.0.0.1 na porta 3286. Estas operações não alteram o proxy, o TLS ou o DNS de `cuboprime.macuxifdv.com.br`.

## Condições e acesso

Conferir CI, aprovação nominal do merge de governança, main resultante, histórico, autorização da operação e do SSH temporário /32. Usar `bap-vm.yml` na main de aloirr/bapcentral com a operação indicada, SSH marcado e demais campos vazios ou desmarcados. O fluxo usa OIDC em sa-east-1, confere titular, função e chave de host. Conferir a restauração do acesso restrito ao console ao final de **cada** execução. Interromper se não houver essa prova.

Conferir o [PR do jogo](https://github.com/aloirr/cuboprime/pull/3), a assinatura Android e a soma independente do pacote. O manifesto em `cuboprime.sh` fixa origem, revisão, versão, arquivo e SHA-256. A chave pública Ed25519 desta entrega é de uso único e independente da chave Android. A assinatura sozinha não identifica o titular. Para importar e implantar, o arquivo exato `cuboprime-vm.tar.gz` deve estar disponível na release pública v1.0.4 de aloirr/cuboprime. A entrega inclui aplicação e APK, sem usuários, salas ou chaves privadas. O executor confere o pacote antes do SSH e a VM repete a verificação.

## Sequência manual

1. **Preparar** com `cuboprime-preparar`. O executor baixa Node 24.24.0 Linux x64 de nodejs.org. A VM confere o arquivo e o binário pelos SHA-256 fixados. A operação verifica memória, espaço e porta, instala em `/opt/cuboprime-runtime`, cria a conta de sistema bloqueada `cuboprime` sem login e a pasta privada `/var/lib/cuboprime`. O serviço permanece parado. A chave P-256 de migração fica na VM, com permissão 0600 de root. Apenas a parte pública em SPKI Base64 aparece no resultado. O diagnóstico de `NeedDaemonReload` do proxy é somente leitura.
2. **Antes de pausar partidas**, ter cópia recuperável da origem, versão anterior do servidor, janela de manutenção, rota HTTPS exclusiva validada em homologação e plano de atualização dos clientes antigos. Confirmar que o jogo ativo usa somente `/api/room` para escritas. Recontar as salas e confirmar que há ao menos uma. A exportação deve caber em 4 MiB de JSON e a release deve estar acessível. Se algo faltar, manter a origem ativa.
3. **Pausar e transferir**. No projeto original do jogo, usar temporariamente `cuboprime-origem.mjs` ao lado de `worker/main.js`. Nomear o objeto de serviço anterior como `jogo`, importar `manutencao` e exportar `manutencao(jogo, spki)`, com a chave pública da etapa 1 fixada no código. Conferir resposta 503 de `/api/room` e aguardar o fim das escritas em curso. Executar `cuboprime-importar`. A VM assina a solicitação com nonce, horário e chave RSA efêmera. A origem verifica a assinatura e a janela de 90 segundos, lê contagem e registros no mesmo lote e cifra a resposta com AES-GCM e RSA-OAEP. Nunca levar o conteúdo das salas ao executor, ao GitHub, aos parâmetros ou aos logs.
4. **Conferir** a contagem retornada com a da origem pausada. O [importador do jogo](https://github.com/aloirr/cuboprime/blob/main/servidor/importar.mjs) confere SHA-256, formato, duplicatas, contagem, integridade SQLite e releitura de cada sala. A VM publica o arquivo de dados por link atômico sem substituir banco existente e remove a chave após sucesso. Parar em divergência, truncamento ou dúvida sobre a conclusão.
5. **Instalar** com `cuboprime-implantar`. O serviço só é habilitado após validar processo, porta, saúde, página, cliente online e SHA-256 do APK. A instalação recusa banco ausente ou serviço anterior. Em falha na primeira ativação, tenta retirar apenas a unidade e o diretório de aplicação criados nessa execução. Preserva o banco.
6. **Corte separado**. Validar o host exclusivo, HTTPS, retomada, áudio em três aparelhos e atualização do APK antes da troca de DNS. Manter uma única origem de escrita. Retirar o exportador temporário, a associação e as publicações antigas somente após validar a propagação e a migração dos clientes.

## Recuo

Antes de qualquer escrita na VM, retirar o exportador restaurando a versão anterior da origem e manter o DNS anterior. Uma cópia local da VM fica desatualizada assim que a origem volta a receber escritas. Não ativá-la. Se já houver escritas na VM, suspendê-las e reconciliar as alterações antes de restaurar o tráfego. Uma parada deve ser exclusiva de `cuboprime.service`. O fluxo não oferece limpeza de dados nem reinstalação automática. Conferir o estado e obter operação apropriada para qualquer recuperação.

## Ensaio local sem root

Usar os dois arquivos conferidos e caminhos absolutos, a partir da raiz do BAP.

```bash
export CUBO_PACOTE=/caminho/cuboprime-vm.tar.gz
export CUBO_NODE=/caminho/node-v24.24.0-linux-x64.tar.xz
bash .github/lightsail/teste-cuboprime-preparar.sh
bash .github/lightsail/teste-cuboprime.sh
bash .github/lightsail/teste.sh
destino=$(mktemp -d)
tar -xzf "$CUBO_PACOTE" --no-same-owner --no-same-permissions -C "$destino" \
  ./servidor/importar.mjs ./Cubo-Prime/drizzle/0000_overrated_shaman.sql
node .github/lightsail/teste-cuboprime-salas.mjs "$destino"
```

Usar Node 24 no último teste. Os ensaios simulam os serviços do sistema e o SSH. As oito salas sintéticas incluem três extensas. Os testes cobrem adulteração, contagem divergente, registro truncado, resposta reaproveitada e recusa de sobrescrita.
