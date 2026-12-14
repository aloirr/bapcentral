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

## Ensaio privado e descartável do Arturo (T-0081)

A única operação nova é `arturo-hml`. Usa o mesmo fluxo manual, titular, main, OIDC,
certificado do Lightsail, verificação do host, janela SSH /32 e conferência de fechamento.
Exige SSH marcado e campo `pacote` vazio. Não chama a migração. Não serve para instalar
o Arturo, alterar o serviço pessoal ou publicar uma URL.

### Procedência e verificação local

| Objeto | Identificador fixado nesta revisão |
| --- | --- |
| Commit Git SHA-256 do Arturo | `bbad7259098b64db8dd796e1025da4752de64608fb6bdce91da121020d5f4dbb` |
| SHA-256 de Arturo-retomada-bbad725.zip | `ee50d21829d1f908bee16c05d56bc578441a0694dbfc4acc65cd30a18596b91b` |
| SHA-256 de Arturo-homologacao.tar.gz | `5af62699a4ed74af5487243a08acd5f3809f660f44b1d51cf33580fe56040413` |

Na origem, use o checkout SHA-256 preservado e o ZIP original. A ferramenta compara
o HEAD e o arquivo de fontes com `git archive` da revisão, confere o ZIP completo e
extrai em memória somente os membros esperados. A referência de confiança são os
hashes revisados no PR. Não há atestado de assinatura do autor. Na troca de versão,
reconstruir e comparar o módulo de homologação, a interface, as dependências e os SQLs
antes de revisar novos hashes.

Com Git, Python 3, Node 22+, jq e OpenSSH, a partir da raiz do repositório, execute
os cinco passos locais. O GitHub, a AWS e o SSH do ensaio são simulados.

1. `node scripts/coord.mjs verificar --base origin/main`
2. `node .github/lightsail/arturo.mjs conferir "$ARTURO_ZIP" "$ARTURO_GIT"`
3. `ARTURO_ZIP="$ARTURO_ZIP" ARTURO_GIT="$ARTURO_GIT" bash .github/lightsail/teste.sh`
4. `bash .github/lightsail/teste-unidade.sh`
5. `python3 .github/lightsail/teste-recuperacao.py`

Use caminhos absolutos nas variáveis. Sem o ZIP e o Git privados, o passo 3 também
roda com as variáveis ausentes, omitindo os dois casos de transporte positivo.

### Entrega e execução após aprovações separadas

1. Após autorização nominal do merge, conferir a revisão efetiva da main. Só depois
   de autorização para o ensaio, em cliente local confiável, usar
   `node .github/lightsail/arturo.mjs entregar "$ARTURO_ZIP" "$ARTURO_GIT"`.
   O cliente requer a CLI gh autenticada com acesso de gravação a Contents e Secrets
   apenas no bapcentral. O executor mantém as permissões originais. Sem acesso ao
   cofre, parar antes da entrega. Não fornecer a chave pelo campo de entrada do fluxo.
2. O cliente gera uma chave AES-256-GCM aleatória, autentica o contexto da revisão
   e envia ao GitHub apenas o tar cifrado como objeto Git sem referência. O objeto
   cifrado pode permanecer acessível pelo identificador. A chave e o identificador
   vão juntos para o segredo temporário `ARTURO_HML_BBAD725`. Não executar entregas
   simultâneas. Não guardar a chave em arquivos, commits, argumentos ou logs.
3. Mantenha o cliente aberto. Em até 15 minutos, o titular pode disparar uma vez
   `bap-vm.yml` na main com as opções acima. A janela limita a aceitação pelo código,
   sem expiração nativa do segredo. O cliente retira e confere a ausência do segredo
   ao fim da janela ou quando interrompido normalmente. Se o cliente for perdido ou
   a remoção falhar, conferir e remover o segredo no GitHub imediatamente. Qualquer
   falha de entrega exige conferir o cofre antes de repetir.
4. O executor autentica e confere o tar antes de abrir a porta. O tar fica em pasta
   privativa, segue por stdin via SSH e é removido ao sair. A unidade transitória
   `arturo-hml-bbad725.service` confere novamente o tar, o inventário e o binário
   Node preexistente. Só o usuário dinâmico extrai o pacote e roda o teste com
   `--liftoff-only`. A conta, a borda Cloudflare simulada, o banco PGlite e a porta
   127.0.0.1:3411 ficam no ensaio isolado. Não há tráfego externo, DNS ou e-mail.
5. Exigir sucesso do primeiro acesso, rejeição da senha anterior e novo login, além
   de HTTP 200 nos serviços locais e estabilidade das unidades antes e depois.
   Conferir o fechamento do SSH e a retirada do segredo separadamente.

### Reversão

A unidade termina em sucesso ou falha, com limite de 120 segundos e mais 10 para
parada. O systemd descarta processos, usuário, rede e arquivos temporários. Em
interrupção, aguardar esse limite e conferir somente a unidade transitória. Se ainda
ativa, parar exclusivamente `arturo-hml-bbad725.service`. Não usar a operação
`recuar` da BAP. Não parar ou restaurar `arturo.service` nem serviços da BAP.
Se o executor for perdido, aplicar também a conferência de firewall descrita acima.
