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

## Migração do BAP para a VM dedicada

O modo padrão continua sendo o diagnóstico. Os demais modos exigem SSH, a main oficial, o titular e uma execução manual nova. Abrir uma janela de manutenção e conferir as revisões do Render antes de mudar o tráfego. Os arquivos de dados viajam diretamente da origem para a VM.

1. Em `preparar`, a VM instala o código fixado, prepara HTTPS em manutenção, gera as chaves e informa só as públicas. Cadastrar a chave de transferência no Render apenas durante o corte.
2. Em `configurar`, entregar somente o envelope age cifrado para a VM e codificado em Base64. Jamais colocar credenciais em claro nos inputs ou no repositório. Gerar fora do Actions com as configurações mínimas, os três identificadores de origem e o horário em segundos. O pacote expira para importação em 30 minutos. O fluxo confere acesso de leitura aos discos.
3. Antes de `copiar`, interromper alterações nos três serviços antigos e aguardar o término da tarefa de visitas. Confirmar a pausa do agendamento antigo. Em copiar, ativar e visitas enviar recibo cifrado com o mesmo identificador de corte, operação e confirmação explícita do responsável sobre as três manutenções, a pausa e o fim da execução anterior. Validade de dez minutos. A VM confere os arquivos com a origem e guarda cópia separada, privativa de root. Não substituir destinos ocupados. Em caso de falha antes da ativação, manter a VM fechada e reabrir a origem.
4. O modo `ativar` exige cópia recente e conferida. Conferir os dois sites públicos e atualizar os clientes que usam os endereços antigos. Usar `visitas` apenas se não houver outro agendamento ativo. Em `encerrar`, remover também a chave pública temporária do Render. Manter os discos originais preservados.
5. Em `recuar`, a VM interrompe os serviços e volta a sinalizar manutenção. Se já recebeu escritas, reconciliá-las antes de retornar o tráfego ao Render. Nenhuma operação apaga os discos de origem. Em perda do executor, conferir imediatamente a regra SSH no Lightsail.

## Conferência após a migração

No fluxo manual da VM, selecione `validar-copias`, SSH ligado e envelope vazio.
A operação restaura cada arquivo compactado do corte em diretório temporário privado,
confere o SHA-256 do pacote e o inventário completo contra o manifesto do corte.
O diretório temporário é removido ao final de cada tentativa. A operação também exige
os três serviços ativos com saúde HTTP 200 e o timer de Visitas ativo. A última coleta
real deve ser conferida à parte. Nenhum serviço é reiniciado. A conferência não acessa
o Render nem os diretórios de dados em uso e não atesta mudanças posteriores ao corte.

Teste local com dados fictícios usando `python3 .github/lightsail/teste-recuperacao.py`.
