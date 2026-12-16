# Acesso à VM do BAP

O fluxo manual `bap-vm.yml` atende à VM compartilhada pelo BAP Central, Catálogo e Placas. Ele usa o provedor GitHub OIDC já cadastrado na conta. A função é exclusiva do BAP e o executor não recebe chave AWS permanente.

Consulte o [procedimento do Cubo Prime](cuboprime.md) para a primeira instalação interna do jogo.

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

## Atualização segura do BAP (`atualizar-bap`)

No fluxo manual da VM (`bap-vm.yml`), selecione `atualizar-bap`, SSH ligado e campos `pacote` e `destinatario` vazios. A operação atualiza BAP Central, Catálogo BAP, Placas e Visitas para as revisões fixadas no repositório sem alterar `/var/lib/bap/*`, `/etc/bap/*` nem a configuração do proxy HTTPS.

- A nova versão é montada em uma pasta isolada e validada com as contas de serviço antes de trocar `/opt/bap/atual` de forma atômica; o agendamento de Visitas é pausado apenas durante a janela da troca e exige nenhuma coleta em andamento.
- Após a troca atômica, reinicia Central, Catálogo e Placas e exige todas as sondas locais e HTTPS via `servicos-bap.sh saude` (sem consultar veículos reais).
- Em falha antes da troca, a pasta nova é descartada com a produção intacta. Em falha após a troca, o script executa rollback automático para a versão anterior e revalida a saúde; a versão anterior permanece preservada na VM (releases mais antigas que a anterior podem ser removidas manualmente caso o disco se aproxime do limite).

Teste local sem acesso à VM usando `bash .github/lightsail/teste-atualizar-bap.sh`.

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

## Primeira implantação do Arturo Web (T-0084)

Na `macuxi-bap`, a operação `arturo-implantar` tem dois modos exclusivos.
Por padrão, instala o servidor 0.7.0. Marcar `somente_https_arturo` seleciona
a manutenção prévia do proxy e impede a instalação do servidor nessa execução.
Ambos exigem o titular, primeira tentativa na main, OIDC, certificado temporário,
host conferido, trava e regra SSH /32 do diagnóstico. O merge não dispara o fluxo.
O acesso do diagnóstico foi conferido no
[run 49508079234](https://github.com/aloirr/bapcentral/actions/runs/49508079234).

### Antes de autorizar a execução

1. Conferir a [aprovação da issue 57](https://github.com/aloirr/Arturo/issues/57#issuecomment-7741080460)
   e o [contrato de assinatura](https://github.com/aloirr/Arturo/blob/d3f26c9ac1631053ee651ff6e5155dbbc6650c3b842ba2690732e2e7056fd860/docs/decisoes/0007-servico.md).
   A [versão 0.7.0](https://github.com/aloirr/Arturo/releases/tag/v0.7.0) aponta para os
   [quatro arquivos no commit de distribuição](https://github.com/aloirr/Arturo/tree/36c63ad9a5d951591b0446bc054096dacc653a918005e9f1b59826eacc2d67a1/docs/servidor/v0.7.0).
   O executor baixa somente esses caminhos de `raw.githubusercontent.com` por HTTPS,
   sem credenciais ou redirecionamentos. O SHA do produto continua sendo o da tag.
   A chave privada fica fora do GitHub e da VM. Nunca publicar a retomada privada,
   o arquivo de homologação ou o banco pessoal.

   | Arquivo | Conferência |
   | --- | --- |
   | `arturo-v0.7.0-<sha>.tar.zst` | SHA do Git `d3f26c9ac1631053ee651ff6e5155dbbc6650c3b842ba2690732e2e7056fd860` |
   | `SHA256SUMS` | SHA-256 do pacote `6413fd474159e2f162f02abda3c2a30550bde016df99c7d0bae4450efe9c6afc` |
   | `manifesto.json` | Produto, revisão, inventário, migração `003-studio.sql`, issue, aprovação de `aloirr` e instante UTC |
   | `manifesto.json.sig` | Assinatura Ed25519 em Base64 dos bytes exatos do manifesto |

2. Na revisão do BAP, conferir a chave Ed25519 de uso único com o titular por
   canal independente da entrega. A impressão SHA-256 do SPKI em DER é
   `a4bcb5ac44e1c5e6cf3b870d3061b3ef2cb9e5e62fde77b1fbaeeaad8231888a`.
   O [verificador](arturo-web/entrega.py) fixa a chave pública, a issue 57 e a
   aprovação de `aloirr` em `2026-12-15T15:58:45Z` no executor e na origem.
   A confiança está na revisão aprovada do verificador. A conta do painel
   usa o código público do titular, conforme o procedimento abaixo.
3. Garantir cópias recuperáveis e janela coordenada. A VM Ubuntu 24.04 x86-64
   precisa de Python 3.12, dpkg-deb, zstd, OpenSSL 3,
   systemd, 1,5 GiB de memória livre e 2 GiB disponíveis em /opt e /var/lib.
   A cópia do executável Node 24.22.3 é conferida por SHA-256. A instalação
   recusa contas, diretórios, unidades ou portas já ocupados pelo novo produto.
4. Preparar o DNS de origem e emissão TLS de `arturo.macuxifdv.com.br` mantendo
   o encaminhamento geral e `/baixar`. Garantir que o desafio ACME alcance a
   origem ou usar certificado já provisionado. Conferir o Caddyfile com o
   modelo ativo do BAP. Caddy 2.11 ou superior na série 2, em modo compatível,
   aceita recarga do arquivo por sinal com o mesmo PID. Em versão anterior,
   o bloco [virtualhost.caddy](arturo-web/virtualhost.caddy) precisa estar ativo
   por manutenção previamente autorizada, concatenado literalmente ao modelo.
   Com `somente_https_arturo=false`, a instalação mantém o processo do proxy
   e os modelos do BAP.

### PostgreSQL exclusivo do Arturo (T-0090)

A [execução 49678950853](https://github.com/aloirr/bapcentral/actions/runs/49678950853)
parou na conferência do PostgreSQL, antes da troca do Caddyfile. Faltavam
binários locais completos. O fluxo confirmou o fechamento do SSH duas vezes.

- Na manutenção e na instalação, o executor obtém sete pacotes oficiais do
  Ubuntu por HTTPS. O prazo de 90 segundos inclui a entrega assinada do
  servidor na instalação.
  O executor rejeita divergência de tamanho ou SHA-256 antes de abrir o SSH.
  Os caminhos e os hashes em [postgresql.py](arturo-web/postgresql.py) vêm
  dos índices assinados de `noble` e `noble-updates` de 15/12/2026 (main, amd64).
  Para atualizar, reconferir a assinatura do InRelease, o índice e os sete
  arquivos em nova revisão de governança.
- A VM prefere os executáveis completos do PostgreSQL 17 ou 16 do sistema.
  Na ausência deles, confere novamente os sete arquivos antes de extrair o
  PostgreSQL 16.16. Testa `postgres`, `initdb` e `psql` sem privilégios em
  diretório temporário. A manutenção encerra essa prova sem criar banco,
  conta, unidade ou instalação permanente.
- Somente a instalação autorizada pode criar `/opt/arturo-web-pg16`. A extração
  usa `dpkg-deb --extract`, sem executar scripts de pacote, alterar o registro
  do sistema ou iniciar o cluster padrão. As bibliotecas ficam restritas
  aos processos PostgreSQL do Arturo. O banco usa a porta local 55411.
  Uma instalação parcial exige inspeção. O fluxo preserva diretórios existentes.

### Manutenção do HTTPS antes da instalação (T-0089)

A [execução 49659302397](https://github.com/aloirr/bapcentral/actions/runs/49659302397)
confirmou OIDC, certificado, SSH e a entrega assinada na VM. Parou em `caddy`
antes de provisionar o banco ou a conta. O processo em uso não confirmou
recarga por sinal. Houve duas confirmações de fechamento do SSH.

A manutenção fixa de `bap-vm.yml` se aplica a esse estado inicial.
**Exige janela e autorização explícita para reiniciar o proxy compartilhado.**
O HTTPS dos sites BAP pode sofrer interrupção breve.

1. Conferir autorização, CI, titular, SHA da main e histórico sem operação
   concorrente ou incerta. Preparar a origem na Cloudflare mantendo o proxy,
   o redirecionamento geral e `/baixar`. Deixar passar o desafio HTTP do ACME.
   Selecionar `operacao=arturo-implantar` com `somente_https_arturo=true` e
   `ssh=true`. Deixar `pacote` e `destinatario` vazios. Sem a opção marcada,
   o fluxo nunca deduz manutenção pela ausência do destinatário.
2. Antes da troca, a operação exige os serviços saudáveis, os recursos e as
   portas da primeira instalação livres, a prova do PostgreSQL acima e
   Caddy do Ubuntu com versão exata `2.6.2`. Uma consulta sem resultado ou
   outra versão interrompe a manutenção. O fluxo confere a unidade original
   sem complementos, o processo e os hashes do modelo e do arquivo ativo. Valida com o Caddy
   existente as duas configurações, inclusive a de recuo. Nenhum pacote da
   aplicação ou credencial de login participa desta operação.
3. A troca atômica acrescenta unicamente `virtualhost.caddy` ao Caddyfile. O
   único reinício permitido é o de `bap-proxy.service`. Conferir as quatro
   rotas HTTPS do BAP, a identidade dos demais serviços e o certificado da
   origem do Arturo. Antes de instalar o servidor, a prova local espera
   redirecionamento HTTP 308 e HTTPS 502 na porta de destino ainda livre.
   Esse 502 não autoriza publicar o painel.
4. Exigir o sucesso da execução e os dois fechamentos do SSH. Em falha após
   a troca, a operação tenta repor somente o arquivo desta execução e pode
   reiniciar o mesmo proxy para restabelecer a configuração anterior. Restaurar
   na Cloudflare a configuração de entrada e conferir os sites e `/baixar`.
   Em interrupção, recuo incerto ou falha de limpeza, preservar o estado e
   solicitar inspeção. A limpeza pode falhar com a configuração já aplicada.
   Nunca repetir a operação automaticamente.
5. Após o aceite e a autorização de instalação, seguir [Execução e aceite](#execução-e-aceite)
   em nova execução de `arturo-implantar`, com `somente_https_arturo=false`,
   `reler_systemd_arturo=false`, novo destinatário e `pacote` vazio. O executor busca o servidor assinado.
   O instalador reconhece o bloco já ativo e exige a permanência do processo
   do proxy durante toda a instalação. Manter o redirecionamento geral até o
   aceite de saúde e login na origem.

### Verificação do Caddy antes do reinício (T-0091)

A [execução 49696307005](https://github.com/aloirr/bapcentral/actions/runs/49696307005)
passou pela prova do PostgreSQL e parou em `caddy`, antes da consulta de
versão, da troca do arquivo ou do reinício. O resultado antigo não informa
qual verificação falhou. O SSH teve dois fechamentos confirmados e a
configuração de entrada foi restaurada na Cloudflare.

Na próxima janela autorizada, a mesma operação de manutenção distingue
as falhas com nomes fixos. Uma consulta que falha interrompe o fluxo
mesmo se tiver impresso o valor esperado. A consulta de complementos
exige a propriedade `DropInPaths=` presente e vazia.

| Motivo após `caddy-` | O que verificar antes de qualquer nova tentativa |
| --- | --- |
| `unidade-`, `modelo-` ou `arquivo-` | Unidade do proxy, modelo ativo ou Caddyfile. O sufixo aponta tipo, consulta de metadados, dono e grupo, modo, vínculos ou SHA-256. |
| `consulta-` | Falha ao consultar a propriedade indicada, o processo ou a resposta HTTP. |
| `caminho`, `recarga`, `complementos`, `servico` | Origem da unidade, indicação de recarga pendente, complementos ou estado do serviço. |
| `relacoes` | Propriedade ausente, nome alternativo ou dependência que pode afetar outra unidade. |
| `diretorio`, `binario`, `pid`, `pid-alterado`, `usuario`, `executavel`, `comando` | Identidade do diretório, do executável ou do processo em execução. |
| `abertura`, `resposta-http` | Abertura do Caddyfile conferido ou resposta local anterior ao novo site. |

A saída pública informa só o motivo previsto. Uma falha desconhecida
também invalida o aceite e seu texto não é publicado. Durante reinício,
aceite e recuo, a verificação conserva a etapa externa. Nesta manutenção
continuam proibidas a repetição automática e a mudança de unidades ou
permissões do BAP.

### Releitura condicional do systemd na manutenção HTTPS (T-0094)

A [execução 49705076653](https://github.com/aloirr/bapcentral/actions/runs/49705076653)
parou em `caddy-recarga` antes da troca do Caddyfile ou de qualquer reinício.
A consulta terminou sem erro, mas não devolveu `no`. Esse resultado antigo
não permite distinguir uma pendência de uma propriedade ausente. O acesso
SSH foi fechado e reconferido. A configuração de entrada foi restaurada.

A opção `reler_systemd_arturo` vem desmarcada. Mantê-la assim salvo autorização
específica para **uma releitura global do systemd** na janela de manutenção
descrita acima. Só é aceita junto de `somente_https_arturo=true`, com
`arturo-implantar`, SSH e os dois campos de texto vazios. A opção não concede
permissão para reiniciar outros serviços. O comando `systemctl daemon-reload`
relê as unidades de toda a VM, executa os geradores e reconstrói as dependências.
**O recuo do Caddy não desfaz essa releitura.**

- Exigir `NeedDaemonReload=no` ou `yes` literal. Valor ausente ou inesperado
  interrompe a pré-verificação em `caddy-estado-recarga`. Com `yes` sem a
  opção, a verificação para em `caddy-recarga`. Com `no`, a releitura é dispensada.
- Em ambos os modos, conferir as relações do proxy antes da troca e de
  cada reinício, inclusive no recuo. Bloquear vínculos que possam propagar
  a parada ou o reinício a outra unidade, mesmo se já existiam no início.
  O conflito padrão com `shutdown.target` é aceito.
- Com a opção e `yes`, conferir antes da releitura o processo, a unidade,
  as duas configurações validadas, as sondas e as identidades dos serviços.
  Recusar outra definição, nomes adicionais, diretórios de complementos ou
  dependências do proxy nos caminhos de busca do gerente. Confirmar a
  pendência imediatamente antes do comando.
- Após o comando, exigir `no`, as mesmas relações do proxy, arquivos íntegros,
  identidades preservadas e sondas saudáveis antes de trocar o Caddyfile.
  Em `antes-releitura`, `releitura` ou `apos-releitura`, parar e inspecionar
  a etapa indicada. Uma falha do comando pode deixar seu efeito incerto.
- Com a opção marcada, exigir exatamente um marco adicional antes dos quatro
  marcos de manutenção, `Arturo HTTPS: systemd relido e conferido.` ou
  `Arturo HTTPS: releitura dispensada.`. Sem todos os marcos na ordem, êxito
  do job e duplo fechamento do SSH, não prosseguir para a instalação.

### Primeira conta sem cofre de Actions (T-0087)

A [execução 49629623010](https://github.com/aloirr/bapcentral/actions/runs/49629623010)
parou antes de pedir o certificado SSH porque faltou a credencial da primeira
conta. Agora a operação Web independe de Secrets e de variáveis do GitHub. O
workflow continua responsável pelo acesso OIDC à VM. O ensaio antigo, isolado
em `arturo-hml`, não participa da implantação.

**Antes de disparar**, o titular usa Bash com Node 22 ou 24 no próprio
dispositivo de confiança. Desativar rastreamento, histórico de área de
transferência e gravação da sessão. Executar na raiz da revisão aprovada.

```bash
set +x
set +a
unset chave senha
ulimit -c 0
set -o pipefail
acesso=.github/lightsail/arturo-web/acesso.mjs
chave=$(node "$acesso" gerar)
destinatario=$(printf '%s' "$chave" | node "$acesso" publico)
printf '%s\n' "$destinatario"
```

Somente o código público que começa por `AT1.` pode ser enviado ao operador.
O titular guarda a chave privada `PK1.` em seu cofre pessoal ou mantém a mesma
sessão privada aberta até obter a senha. Se a chave for perdida, a resposta da
VM sozinha não recupera a conta. Nunca colar chave privada ou senha no chat,
em inputs, arquivos de texto, argumentos, logs ou recados. O prefixo não
valida a identidade. Confirmar o código completo com o titular por canal
confiável antes do disparo. Usar uma chave nova para cada instalação.

**Na VM**, o instalador usa o Node verificado e gera um segundo par efêmero.
Os pares usam ECDH P-256. O sal do HKDF é SHA-256 dos pontos públicos não
comprimidos na ordem titular e VM. HKDF-SHA256 deriva 32 bytes com contexto
`arturo.macuxifdv.com.br/aloirr/primeiro-acesso/v1`. A senha é o prefixo
`A7!` e os bytes em Base64URL sem preenchimento. A VM usa a senha em memória
para cadastrar e testar a conta. O banco guarda somente sal próprio e scrypt.
O único arquivo do protocolo que permanece na VM é o retorno público
`/etc/arturo-web/retorno-publico`. Nenhuma chave privada transita pelo executor.

**Após o aceite**, o titular confere o resultado da execução correta na main,
o SHA, a autoria e o fechamento do SSH. Copia somente a anotação pública
`VM1.` do job aprovado. A marca de 32 dígitos hexadecimais é a primeira
metade do sal em hexadecimal. Ela evita trocas acidentais de aparelho.
A autenticidade do retorno depende da verificação da execução.

```bash
read -r -p 'Retorno público da VM (VM1.) ' retorno
senha=$(printf '%s' "$chave" | node "$acesso" receber "$retorno")
```

Guardar a senha no cofre do titular por um canal local protegido. Os modos
`gerar`, `origem` e `receber` só escrevem em pipe. Não usar `echo` ou `tee`
para inspecionar dados privados. Entrar como `aloirr` em
`https://arturo.macuxifdv.com.br` após a liberação. Limpar as variáveis locais
com `unset chave senha` depois de confirmar o acesso. Em perda da anotação,
preservar o estado e pedir inspeção autorizada. Nunca repetir o provisionamento.

### Execução e aceite

Após aprovação nominal do PR de governança, CI verde, merge e autorização
específica da instalação, confirmar o titular, o SHA da main e a inexistência
de execução concorrente ou incerta. Usar o formulário de `bap-vm.yml` com
`arturo-implantar`, SSH marcado, `somente_https_arturo` e `reler_systemd_arturo`
desmarcados, `pacote` vazio e `destinatario` igual ao código público AT1 do titular. As outras operações exigem este último campo vazio.
A lista de arquivos, o destino e os comandos são fixos. O ensaio antigo e a migração BAP não participam.

- O executor valida o ponto público, a assinatura e o pacote antes de abrir SSH.
  A origem repete a verificação antes da extração. Só a revisão aprovada do BAP
  fornece o instalador. Não se executa script de instalação proveniente do tar.
- O cluster exclusivo `arturo-web-pg.service` usa `127.0.0.1:55411`, diretório
  `/var/lib/arturo-web-pg`, banco `arturo_web` e papéis distintos de aplicação
  e migração. Somente o esquema novo recebe as migrações do Arturo. A primeira
  conta é criada uma vez, com o banco vazio e sem habilitar cadastro público.
- `arturo-web.service` escuta em `127.0.0.1:3411`. Conferir `/v1/saude` com
  banco, modo, SHA e versão exatos, cadastro fechado, login, cookie protegido,
  projeto autenticado, logout e recusa do cookie revogado. As provas ocorrem
  em loopback e no HTTPS do Caddy com validação do certificado e do nome.
- Conferir a saúde e a identidade do Arturo pessoal em 3401, Central, Catálogo,
  Placas, proxy e timer de Visitas. O aceite repete também as quatro sondas
  HTTPS do BAP diretamente pelo Caddy, inclusive os códigos 405 e 404 de
  Placas sem consultar nenhum veículo. Exigir os dois registros de fechamento
  SSH e o resultado final do run. Em falha, o recuo só desfaz a troca de Caddy
  desta execução e desabilita e para as unidades novas que ela iniciou.
  Preservar arquivos, contas e dados. Em interrupção ou recuo incerto, inspecionar
  a origem e o firewall antes de qualquer ação. Não repetir a instalação.
- A publicação na Cloudflare é uma decisão separada. Após o aceite da origem,
  usar a API para retirar exclusivamente o encaminhamento geral do Arturo.
  Preservar `/baixar`. Repetir saúde e login em HTTPS pelo domínio e restaurar
  o encaminhamento anterior se a verificação pública falhar.

### Testes sem acesso à VM

Executar na raiz com um usuário local sem privilégios. Definir `ARTURO_CANDIDATO`
com o caminho absoluto do tar.zst 0.7.0 para incluir a prova dos bytes reais.
As chaves geradas pelos testes são efêmeras. Para conferir também a entrega
assinada, definir `ARTURO_ENTREGA` com o diretório local dos quatro arquivos da
issue 57. O teste não usa rede. `ARTURO_PGBIN` e `ARTURO_PSQL` permitem
selecionar os binários locais do PostgreSQL 16 ou 17. Com `ARTURO_PG_PACOTES`
apontando para o diretório dos sete pacotes já obtidos, `teste-postgresql.py`
também testa a extração, a versão e um banco real em diretório descartável.

```bash
bash .github/lightsail/teste.sh
cd .github/lightsail/arturo-web
python3 -I teste-entrega.py
python3 -I teste-login.py
python3 -I teste-postgresql.py
bash teste-acesso.sh
bash teste-banco.sh
bash teste-servico.sh
bash teste-proxy.sh
bash teste-https.sh
bash teste-fluxo.sh
```

## T-0096 · Atualização direta do Arturo Web para a 0.10.0

A operação fixa `arturo-atualizar` admite apenas a origem assinada na
[issue 57](https://github.com/aloirr/Arturo/issues/57) e o destino da
[issue 75](https://github.com/aloirr/Arturo/issues/75). A versão 0.10.0
inclui o acesso por e-mail, a busca no Histórico e o reaproveitamento de
pedidos. Aplica `004-access.sql` uma vez na cópia da 0.7.0. As versões
intermediárias permanecem no histórico. Nenhuma delas precisa ser instalada.

A [distribuição aprovada](https://github.com/aloirr/Arturo/tree/cd788f541c4295d8be8716f5ccb80fbdcb18d40f1665bbd8fb2d9a73d94e6143/docs/servidor/v0.10.0)
contém os quatro arquivos do [produto](https://github.com/aloirr/Arturo/commit/688f896d2e83382adcd574a3e5ac164904e784b012a46e270a4c8c8c3544f675).
O SHA-256 do pacote é
`7399f84ae87f238d70f24bcd3c9cf7c35329321189ac21f15cf9e37af6465fcc`.
A impressão SHA-256 da chave pública Ed25519 em SPKI DER é
`0461d5c29dda77e2ed2349b376b0337682358cfab36698e3815830fa9c76cc81`.
O executor e a VM verificam o manifesto Ed25519, o produto, as somas e o
inventário completo.
O instalador inicial e a homologação mantêm seus próprios contratos.

### Primeira configuração pelo Macuxi Mail · T-0097

O provisionamento tem três operações manuais, uma de cada vez. Confirmar os
dois PRs de governança, as autorizações operacionais, a conta proprietária,
as revisões vigentes da main e a ausência de execução pendente ou incerta.
Os dois repositórios são públicos. Só a chave **pública** do receptor e
blocos já cifrados na origem podem transitar pelo Actions. Os campos em
claro ficam fora do GitHub. Nenhum Secret novo é necessário.

1. No `bap-vm.yml`, executar `arturo-preparar-envio` com SSH e sem pacote.
   A VM confere o serviço ativo e o diretório de destino vago. Gera o par
   RSA de 4096 bits em `/run/arturo-mail-inicial` com acesso exclusivo de
   root. O artefato `receptor.der` contém apenas a parte pública em SPKI.
   Acompanhar o ID até o sucesso e os dois fechamentos do acesso SSH.
2. Em até uma hora, usar `emitir-arturo` no `capacidade-vm.yml` do Macuxi
   ERP. O campo `destinatario` recebe `AE1.<ID do preparo>.<SPKI em Base64url sem padding>`.
   Conferir o SHA-256 contra o nome do artefato. O operador faz a mesma
   verificação antes do acesso. O transporte da VM do Mail usa as
   credenciais SSH já existentes do ambiente de produção do ERP e exige
   autorização específica. O Mail confere domínio, permissão de envio e
   ausência de chave do Arturo. Só ele faz o POST no Resend, limitado a
   `sending_access` e ao domínio institucional verificado. Ele cifra a nova
   chave com RSA-OAEP, SHA-256 e MGF1-SHA256 antes de devolver `remessa.rsa`.
   A credencial administrativa não sai do Mail.
3. Localmente, conferir o sucesso do ERP e o SHA-256 dos 512 bytes de
   `remessa.rsa` contra o nome do artefato. Executar
   `python3 -I provisionar.py montar ID_ERP receptor.der remessa.rsa` com
   as duas linhas privadas na entrada padrão, primeiro o destinatário e
   depois o remetente. Capturar a saída diretamente, sem gravar em logs.
   O programa verifica as duas impressões esperadas e cifra as linhas com
   a mesma chave pública, vinculando-as à remessa. Enviar somente esse
   envelope AE1 no campo `pacote` de `arturo-configurar-envio` com SSH.
   O executor confere o fluxo do ERP e a impressão da remessa antes do SSH.
   A VM confere novamente a identidade e a permissão dos arquivos, instala
   o conjunto completo sem substituir dados e remove a chave de abertura.
   Exigir sucesso e os dois fechamentos antes de pedir a prova de envio.

O prazo de instalação é de 24 horas desde a criação do par e termina
também com uma reinicialização da VM. Os artefatos têm retenção de um dia.
Os dois passos do BAP usam OIDC, deixam `destinatario` vazio e mantêm
desmarcadas as opções de recebimento, HTTPS e releitura do systemd.
Não há alteração de DNS, Caddy, banco ou serviço, nem disparo de mensagem.

Uma interrupção após o POST pode deixar uma chave no provedor. Suspender
a sequência, reconciliar o inventário e conferir o estado antes de nova
autorização. Não emitir outra chave, revogar ou trocar uma credencial
automaticamente. Um preparo sem emissão pode reapresentar a mesma pública
na primeira hora. Após 24 horas, um novo preparo autorizado descarta
apenas o receptor expirado. Uma configuração já instalada bloqueia o
preparo e uma segunda importação.

### Antes da janela

O merge de governança exige a aprovação do titular no SHA do BAP.
A execução na VM precisa de autorização específica para a breve parada
do Arturo Web, a migração da cópia de seu banco e o emissor dedicado.
A janela deve autorizar uma releitura global do systemd para incluir as
unidades de envio e outra somente se for preciso desfazer a inclusão
durante o recuo. A prova de e-mail não faz releitura. O fluxo mantém
o Caddy, o DNS, o redirecionamento de `/baixar`, o processo do PostgreSQL
e as unidades pessoais e do BAP em funcionamento, sem reinício.

O responsável pelo envio deve confirmar o remetente e a permissão de envio
exclusiva do Arturo. A prova de entrega precisa de autorização própria
antes da janela. Os arquivos locais `recipient`, `sender` e `resend`
devem estar em `/etc/arturo-mail`, com proprietário e grupo root, modos
0700 no diretório e 0600 nos arquivos. O primeiro recebe o endereço inicial
definido pelo titular, o segundo recebe o remetente verificado e o terceiro
recebe a chave de envio restrita. Nunca os fornecer pelo GitHub, chat, logs
ou parâmetros da execução. A origem da conta é a mesma da instalação
anterior. O migrador recebe apenas o destinatário e a própria conexão.
A aplicação mantém a saída de rede limitada à máquina local. O pré-voo
como root verifica formato e titular. O systemd entrega as três credenciais
à unidade de prova e à unidade por conexão, que testa a legibilidade de
cada arquivo antes de executar o programa assinado.

Se a conferência local falhar, a operação encerra antes de chamar o
provedor ou parar o painel. O log identifica apenas a etapa.

| Etapa | O que conferir na configuração privada |
|---|---|
| `pasta-envio` | Presença, proprietário e permissões do diretório do emissor. |
| `destino-envio` | Arquivo do destinatário e correspondência com o titular. |
| `remetente-envio` | Arquivo do remetente, formato e diferença em relação ao destino. |
| `chave-envio` | Arquivo da chave exclusiva do Arturo, permissões e formato. |
| `credenciais` | A sonda falhou sem identificar um dos quatro itens. |

Durante `arturo-provar-envio`, uma falha em `envio` pode ocorrer após o
aceite pelo provedor. Reconciliar o resultado antes de qualquer nova
tentativa. Na atualização, essa etapa apenas prepara e verifica o serviço
local. Nunca publicar o conteúdo dos arquivos ou a resposta do provedor.

### Conferência em cinco passos

1. Conferir a identidade, a main aprovada, os Guardiões e os resultados de
   `bap-vm.yml`. Concorrência, execução incerta ou fechamento do SSH sem
   prova impedem novo disparo. Em cada execução manter os dois campos de
   texto vazios e desligadas as opções da manutenção HTTPS. A abertura
   temporária aceita só o IP do executor. Conferir o fechamento no mesmo
   ID inclusive em caso de falha.
2. Com a autorização de envio, selecionar `arturo-provar-envio` e somente
   SSH. Esta operação envia uma mensagem fixa de teste sem senha, código,
   link ou ativação. Mantém a 0.7.0 em funcionamento. O aceite do provedor
   gera um recibo local autenticado em `/etc/arturo-mail/prova-0100`, válido
   por 24 horas para o mesmo titular, remetente e chave. Não comprova leitura.
   Aguardar a confirmação do titular. Somente com ela e com a autorização
   de implantação, selecionar `arturo-atualizar` com SSH e
   `recebimento_arturo`. A atualização confere o recibo antes da parada
   e da abertura, o espaço para a cópia e o WAL, DNS e TLS sem autenticação
   e a recusa de uma mensagem inválida no socket. Nenhum e-mail é enviado
   pela atualização.
3. Acompanhar no fluxo a parada e a desabilitação temporária apenas do
   Arturo Web. O fluxo congela conexões, clona o banco pelo PostgreSQL,
   mantém o original fechado em `arturo_web_anterior_070` e migra somente
   a cópia. Confere a identidade, o conteúdo das sete tabelas, a revogação
   das sessões e o primeiro acesso em 127.0.0.1 na porta 3412. A sonda exige
   HTTP 202, `firstAccess=true`, ausência de cookie e área privada protegida.
4. Acompanhar a troca para a porta 3411 e a verificação de HTTPS, cadastro
   fechado e identidade dos serviços vizinhos. O fluxo preserva o diretório
   `anterior-070`, o recibo original e o novo `recibo-0100`. Seguir o ID até o resultado
   final e a comprovação do fechamento. Conferir externamente a página,
   `/v1/saude`, a versão, o SHA e a preservação de `/baixar`.
5. O titular conclui o primeiro acesso no navegador e confirma o código
   recebido pelo próprio e-mail. Não gerar um código em nome dele durante
   o aceite. Registrar a confirmação sem senha, código ou cookie.

Se houver falha antes da reabertura, parar as unidades transitórias,
retirar apenas os arquivos criados na operação e restabelecer o banco
original pelo OID. Revogar sessões recuperadas e conferir a 0.7.0.
Conservar uma cópia interrompida, fechada, para revisão. Após o início da
reabertura, suspender novas gravações e preservar ambas as versões e bancos.
Um resultado incerto, dados residuais ou uma falha de recuo exigem inspeção
e autorização antes de outra operação. Nunca descartar dados automaticamente
nem iniciar a 0.7.0 com o esquema da 0.10.0.

### Ensaios locais da atualização

Além dos testes do instalador anterior, executar os comandos abaixo em
`.github/lightsail/arturo-web`. Para o ensaio completo, apontar
`ARTURO_ENTREGA` e `ARTURO_ENTREGA_DESTINO` para os respectivos conjuntos de
quatro arquivos assinados da 0.7.0 e 0.10.0 e usar PostgreSQL 16.16 local.
A suíte cria um cluster descartável e não usa AWS ou provedor de e-mail.

```bash
python3 -I teste-atualizacao.py
bash teste-atualizar.sh
bash teste-atualizar-banco.sh
bash ../teste.sh
```
