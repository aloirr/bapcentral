# Acesso à VM do BAP

O fluxo manual `bap-vm.yml` atende à VM compartilhada pelo BAP Central, Catálogo e Placas. Ele usa o provedor GitHub OIDC já cadastrado na conta. A função é exclusiva do BAP e o executor não recebe chave AWS permanente.

## Ativação

Na conta AWS de destino, o administrador executa `bash .github/lightsail/ativar.sh` na revisão conferida. O script valida a conta, o provedor, a VM e seu IP fixo, e aplica só a pilha `macuxi-bap-oidc`. Recriar a VM exige nova validação do ARN. O fluxo do GitHub não tem permissão para alterar a própria função.

A relação de confiança exige o ID do repositório, o assunto da main, a audiência STS e o arquivo reutilizável na main. Os dois fluxos exigem o titular, a primeira tentativa e disparo manual. Somente a consulta das regras de rede tem alcance regional, pois GetInstancePortStates não aceita ARN de instância. A emissão de credencial e a abertura e o fechamento de portas exigem o ARN da VM. A função pode administrar portas dessa VM e obter acesso como ubuntu. É importante proteger os dois fluxos e o script de verificação em toda revisão.

## Validação

- Localmente, `bash .github/lightsail/teste.sh` simula a AWS e usa certificados descartáveis. Não acessa serviços externos.
- Após o merge e a ativação, o disparo padrão na main confirma STS, estado inicial do firewall, certificado SSH e chaves do host. Nenhuma conexão SSH é aberta.
- Com a opção SSH selecionada, o fluxo libera apenas o IPv4 do executor em 22/TCP, verifica o usuário e os diretórios de preparo, e retira essa regra. Não há entrada para executar comandos livres. A sessão STS dura 15 minutos. O certificado SSH tem validade própria e é apagado ao sair.
- O fluxo rejeita regras iniciais diferentes do acesso exclusivo pelo console Lightsail. O encerramento normal e a etapa final verificam a restauração. Em caso de perda total do executor, conferir a porta 22 no Lightsail e remover apenas a regra temporária residual após confirmar a origem. O vencimento do STS não remove regras de rede.
- Para revogar novas sessões, retirar a confiança ou excluir somente a pilha de identidade. Conferir sessões em curso e firewall separadamente.

Os testes não publicam os serviços, não modificam registros de DNS e não interrompem o Render.
