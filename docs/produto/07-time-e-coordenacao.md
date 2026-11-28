# 07 — Time e coordenação

## Fluxo
1. O **Alexandre** fala com o **po** (sessão fixa "BapCentral - Agente PO"), ou escreve pelo formulário de issue "Recado" do `aloirr/bapcentral-recados`.
2. O **po**:
   - grava cada decisão do Alexandre como recado `de: alexandre`, com o texto literal, por `git` no `main` dos recados (autor `alexandre@bapcentral.invalid`, R-20261120-092924-alexandre), e avisa o gerente por `send_message` com o id e o resumo;
   - repassa ao Alexandre tudo o que o gerente manda e cobra do gerente o que faltar;
   - quando uma sessão filha termina (ela não tem `send_message`), lê o resultado (`list_events`, kind `result`) e repassa ao gerente o que ela não conseguiu avisar;
   - grava o status "Status HHhMM" em `recados/alexandre` e `recados/gerente-projetos`, com a previsão de término de cada tarefa, PR e versão; previsão que mudou leva a hora nova e o motivo; o que espera decisão leva "aguarda você";
   - não edita nenhum arquivo do repositório de código: especificação vai como texto dentro do recado (T-0008);
   - faz ronda a cada 10 min e cobra do gerente os ids de decisão sem marca em `lidos/gerente-projetos.txt`.
3. O **gerente-projetos** (sessão fixa "BapCentral - Gerente Projeto", ronda a cada 20 min, com reserva de hora em hora):
   - cria a tarefa (backlog só com autorização escrita do Alexandre) e delega a subagentes ou a sessões filhas, uma por dono;
   - repassa o texto **completo** de cada recado às sessões filhas, no prompt inicial, e marca o recado como lido;
   - cobra e valida com o `testes` e o `revisor-codigo`; passa toda tarefa pelo `corretor-redundancias` antes do fechamento e, quando couber, pelo `designer-ux` (tela, PDF, e-mail ou texto de interface) e pelo `design-de-marca` (identidade visual); merge só sem achado em aberto deles (R-20261120-113248-alexandre); faz o PR e o merge;
   - manda **tudo** ao po por `send_message` (relatório, ronda, pergunta, pendência, previsão) e deixa recado ao po a cada movimento: tarefa criada ou repriorizada, delegação, bloqueio e desbloqueio, PR, revisão, merge, entrega e pedido de decisão (T-0008);
   - arquiva as sessões filhas finalizadas do BapCentral (as que têm `parent_session_id` = a sessão do gerente); nunca as duas fixas nem sessões de outros projetos.
4. Todo resumo ao Alexandre sai em 4 blocos, nesta ordem: **Entregue** · **Em andamento** · **O que o time pede a você** · **Próximo passo** (bloco vazio = "nada"). O relatório de ronda termina com "Decisões que você precisa tomar", que é a mesma lista do bloco "O que o time pede a você". Ao Alexandre só vai decisão que muda algo agora; item com recomendação clara e sem efeito no prazo segue a recomendação e é informado no relatório.
5. A entrega volta ao **po**, que explica ao Alexandre. A produção no PC recebe o código do main pela rotina diária (regra 11 e ADR 0002, T-0018); os `.bat` de instalação, o `atualizar_do_github.py`, o `tarefa_bap.xml` e as configs continuam com o "instale" do Alexandre. O site (Render) publica sozinho a cada commit no main (R-20261124-210855-alexandre): o merge, com CI verde e pareceres, é a liberação do site; o robô só é instalado no PC depois de o site novo estar no ar (/saude). Merge de governança só com a frase inteira "autorizo o merge do PR #N no commit <sha>", com o SHA completo: só "autorizo" não vale, e se o head mudar a autorização cai.

Fontes: R-20261120-091115-po, R-20261120-092851-gerente-projetos (texto literal do Alexandre), R-20261120-092924-alexandre e R-20261120-093725-alexandre.

## Coordenação entre Codex e Claude

- **Orquestração.** O orquestrador delega ao gerente do projeto. O gerente distribui tarefas por dono e toca em paralelo até três frentes independentes. Quando a plataforma estiver cheia, conserva a fila e retoma a partir dos recados e do quadro.
- **Pesquisa de código.** Gerente, agentes e subagentes começam a exploração de código consultando o Graphify da revisão em trabalho. O gerente repassa essa obrigação na delegação. Com o índice ausente ou desatualizado, prepare-o ou atualize-o pelo fluxo compartilhado. Se isso estiver bloqueado, registre o motivo e avance nas partes independentes que não exigem leitura do código.
- **Pareceres.** Abra as frentes de Engenharia, Testes, Redundância, UX e Marca nas etapas pertinentes. Registre a triagem de UX e Marca para alterações sem impacto visual. Cada parecer informa tarefa, escopo, revisão avaliada, achados e resultado. A aprovação final usa o head SHA do PR.
- **PR e merge comuns.** Conforme R-20261128-170058-gerente-projetos, o gerente abre o PR após testes, verificação de donos, aprovação da simulação quando aplicável e pareceres locais. Faz o squash automaticamente com o CI verde e os pareceres liberados no head SHA do PR. Commits e PRs seguem um dono por lote.
- **Governança e produção.** Todo merge de governança exige a autorização literal com o número do PR e o SHA completo do head, conforme o item 5 e os guardiões. O Render publica o site ao receber o merge no main. Para rotinas e instalações manuais, preserve a autorização e os limites de produção do projeto.
- **Boletim e decisões.** Enquanto houver subagentes em execução, informe a cada 15 minutos as tarefas, o que já foi confirmado e o que bloqueia a próxima etapa. Mostre a versão de produção, a versão em trabalho e a próxima planejada, com os estados de confirmação. Informe o próximo marco e a previsão em horário de Manaus. Se ainda não houver previsão, diga qual dependência precisa ser resolvida para estimar. Agrupe as decisões que dependem de Alexandre em um único bloco copiável de linhas curtas, com a recomendação e o efeito de cada escolha.
- **Continuidade.** Registre no quadro e nos recados a decisão literal, o dono, o próximo passo e os links e SHAs dos artefatos. Mantenha as instruções equivalentes em `AGENTS.md` e `CLAUDE.md`. O dono das skills mantém os pares em `.agents/skills/` e `.claude/skills/` espelhados em um lote próprio de governança.

## Sessões e variáveis (claude.ai/code)

| Ambiente | Variáveis | Uso |
|---|---|---|
| BapCentral-PO | `BAP_AGENTE=po`, `BAP_RECADOS_TOKEN=<token>` | conversa do Alexandre |
| BapCentral-GP | `BAP_AGENTE=gerente-projetos`, `BAP_RECADOS_TOKEN=<token>` | gerente e subagentes |

O token é fine-grained, só com "Contents: read and write" no `aloirr/bapcentral-recados`. Quem cria e cola é o Alexandre: ele nunca vai para arquivo, recado ou log.

**Modelo das sessões** (Alexandre, R-20261124-173114-gerente-projetos e R-20261124-173350-gerente-projetos):
- sessões fixas (gerente-projetos e po), quando criadas ou recriadas: Opus 5.5, esforço alto;
- sessões de tarefa que o gerente abre e os subagentes: Opus 5.5, esforço médio.

**Pareceres de subagente:** o `coord.mjs` só aceita `--de` igual à `BAP_AGENTE` da sessão. O revisor-codigo, o corretor-redundancias e o designer-ux, rodando como subagentes do gerente, escrevem o parecer num arquivo e o gerente grava o recado `revisao` com a nota de origem, sem alterar o texto (decisão 3 A do R-20261124-181912-alexandre).

## Recados
- Repositório `aloirr/bapcentral-recados`:
  - `recados/<destino>/R-AAAAMMDD-HHMMSS-<remetente>.md`;
  - `lidos/<agente>.txt`;
  - `recados/anexos/`.
- Destinos: os 15 agentes, `alexandre` e `todos`. Tipos: pedido, pergunta, resposta, aviso, bloqueio, entrega, revisao.
- Aberto = pedido, pergunta, bloqueio ou revisao sem resposta `encerra: true`.
- Na nuvem, recado e lido são gravados com `git` no clone do `aloirr/bapcentral-recados` anexado à sessão, com push direto no `main` (o proxy barra a gravação pela API). A CLI lê (`caixa`, `pendencias`, `ler`, `fio`); o modo git dela é a T-0007. Recado é imutável. Nos arquivos do repositório de código, o guardião barra recado em nome de outro (`de: alexandre` só pelo formulário de issue da conta do Alexandre ou por sessão com `BAP_AGENTE=alexandre`). Pela decisão do Alexandre (R-20261120-092924-alexandre), o po grava cada decisão dele como recado `de: alexandre`, com o texto literal. O guardião (`guarda-bash.mjs`, v5 e v6) barra gravar `de: alexandre` fora da sessão do Alexandre também no clone dos recados. Conciliar o guardião com essa regra é pendência de governança da T-0008 (critério 1a).

## Donos e guardiões
- `.coord/donos.json`: a primeira regra vence. `congelado` e `sem-dono` bloqueiam.
- `guarda-donos.mjs` (Edit/Write) e `guarda-bash.mjs` (Bash) identificam o agente:
  - subagente: pelo `agent_type`;
  - sessão principal: pela `BAP_AGENTE`, depois pelo branch `<agente>/T-nnnn`, depois pelo trailer.
