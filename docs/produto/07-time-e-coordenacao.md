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

## Particularidades do CI, do merge e do deploy (vale para Claude e Codex)
Lições de 30/11/2026, a pedido do Alexandre: "Anote todas essas particularidades nos projeto para o codex pegar tambem".

**Branch, trailer e donos**
- Branch `<agente>/T-nnnn-<assunto>`, com o agente dono no começo (ex.: `modulo-web/T-0064-falso-cpf-horas`). Commit `T-nnnn: <resumo>` com o trailer `Agente: <dono>`, sempre com **um nome só**. Uma lista no trailer vira agente desconhecido.
- O job `conferir` do CI roda o `verificar` **antes** dos testes. Se o `verificar` falha, os testes nem rodam: o PR fica vermelho sem dizer se o código passa.
- **PR com commits de donos diferentes** reprova no `verificar` ("N de M arquivos fora das regras para <dono do branch>"). Ou separe um PR por dono, ou, quando a correção precisa sair junta (ex.: guarda do núcleo + guarda da web + teste de paridade), use o mesmo branch com um commit por dono e confira com `node scripts/coord.mjs verificar --por-commit origin/main..HEAD`.
- Nesse caso o merge só sai com a frase do Alexandre: "autorizo o merge do PR #N no commit <sha> com o verificar vermelho", com o SHA completo e exato. Confira o SHA, caractere por caractere, antes de pedir e antes de fazer o merge (em 30/11 uma frase veio com o SHA errado e foi pedida de novo). Como o CI não rodou os testes, rode na sessão, no head, antes do merge: `python -m compileall -q .`, `pytest tests` e `python -m pytest web/tests`. No squash, o trailer leva só o dono principal; os outros donos e a frase vão no corpo.
- **Melhor ainda: exceção de vários donos entra por merge SEM squash** (`merge_method=merge`), mantendo um commit por dono. O `verificar --por-commit` do push ao `main` ignora o commit de merge e confere cada commit contra o próprio trailer. O squash junta os donos num commit só, que reprova em todo push seguinte, porque a base do CI é o último push verde. Foi o que travou o `main` do ERP em 30/11 (#1123), resolvido pela lista `donos_por_commit` do `.github/governanca-retroativa.json` (#1127, governança, só com a frase do Alexandre).
- **O trailer `Agente:` vai no ÚLTIMO bloco da mensagem do squash** (junto com Co-Authored-By/Claude-Session, sem linha em branco no meio). Na governança, "Agente: alexandre" fora do último bloco deixa o CI de push vermelho.

**Armadilhas conhecidas**
- `pytest web/tests` **sem** `python -m` dá cerca de 22 falhas de `ModuleNotFoundError: relatorios_nucleo` (fixture de fretes), também no `main`. É a forma de chamar, não o código: use `python -m pytest web/tests`.
- Guarda de dado pessoal (RN-VIS-007): data e hora do Excel gravadas como número com fração (ex.: `46352.46072916667`) têm 11 dígitos depois do ponto e casavam com o CPF cru. O padrão cru é `(?<!\d)(?<!\d[.,])\d{11}(?!\d)(?![.,]\d)` (e o mesmo com 14 para CNPJ), igual no `visitas_nucleo.py` e no `web/app/visitas.py`, com teste de paridade. Mudou uma guarda, mude a outra no mesmo PR.

**Produção (Render e PC)**
- A versão no `/saude` só prova o deploy quando o PR sobe a `VERSAO` de `web/app/__init__.py`. Sem isso, confira o commit do deploy no painel do Render (`bap-central` e o cron `bap-visitas-maxima`, que refaz a imagem quando muda `visitas_nucleo.py`).
- Pausa da nuvem de visitas por DADO_PESSOAL: o "Retomar" do admin (/visitas/atualizar) exige o id de um recado do Alexandre (`R-AAAAMMDD-HHMMSS-alexandre`) que autorize a retomada. Retome só depois do deploy da correção, ou o mesmo dia pausa de novo. O diagnóstico volta a "pendente" e roda na próxima volta do cron (até 10 min, 06h–22h).
- A agenda diária da nuvem fica sempre ligada (decisão do Alexandre, 30/11/2026, T-0063).

**Sessões da nuvem**
- Sessão filha sem `send_message`: leia o branch, a tarefa e os eventos (`list_events`, kind `result`), e abra o PR pela gerência.
- Push de exclusão de branch remota é negado ao agente: peça à gerência ou ao Alexandre, e não contorne.

## Sessões e variáveis (nuvem — Claude Code e Codex)

| Ambiente | Variáveis | Uso |
|---|---|---|
| BapCentral-GP (comando único) | `BAP_AGENTE=gerente-projetos`, `BAP_GERENTE_UNICO=1`, `BAP_RECADOS_TOKEN=<token>` | gerente, preparo de PRs por dono/governança e merges na nuvem |

*(O papel separado `BapCentral-PO` foi extinto em 06/12/2026: o `gerente-projetos` conversa direto com o Alexandre e executa todo o ciclo de entregas e merges.)*

O token é fine-grained, só com "Contents: read and write" no `aloirr/bapcentral-recados`. Quem cria e cola é o Alexandre: ele nunca vai para arquivo, recado ou log.

**Operação de PRs e merges pelo Codex na nuvem (11/12/2026):**
- `BAP_GERENTE_UNICO=1` vale exclusivamente na sessão principal com `BAP_AGENTE=gerente-projetos` (nunca em subagentes), permitindo preparar PRs de qualquer dono ou de governança (sempre 1 PR por dono, nunca misturando caminhos) mantendo bloqueados `congelado`, `sem-dono` e recado falso `de: alexandre`.
- **PR comum:** o `gerente-projetos` faz squash direto após CI verde, `coord.mjs verificar` limpo e pareceres liberados, sempre com `--match-head-commit <sha de 40>` e `--body "Agente: <dono>"`.
- **PR de governança:** permitido também na nuvem pela sessão principal `BAP_AGENTE=gerente-projetos`, após autorização nominal do Alexandre (`"autorizo o merge do PR #N no commit <sha de 40>"`) publicada em `aloirr/bapcentral-recados` (`recados/gerente-projetos`, por `de: alexandre` ou registro oficial `de: gerente-projetos` sem `via:` com SHA completo de 40 caracteres), com CI verde e `--body "Agente: alexandre"`.
- Se uma sessão da nuvem perder o terminal/sandbox antes de executar comandos básicos (`pwd`), abra uma sessão nova com as variáveis acima em vez de manter ciclos automáticos na sessão travada.

**Modelo das sessões** (Alexandre, R-20261124-173114-gerente-projetos e R-20261124-173350-gerente-projetos):
- sessão fixa (`gerente-projetos`), quando criada ou recriada: Opus 5.5, esforço médio/alto conforme regra vigente;
- sessões de tarefa que o gerente abre e os subagentes: Opus 5.5, esforço médio.

**Pareceres de subagente:** o `coord.mjs` só aceita `--de` igual à `BAP_AGENTE` da sessão. O revisor-codigo, o corretor-redundancias e o designer-ux, rodando como subagentes do gerente, escrevem o parecer num arquivo e o gerente grava o recado `revisao` com a nota de origem, sem alterar o texto (decisão 3 A do R-20261124-181912-alexandre).

## Recados
- Repositório `aloirr/bapcentral-recados`:
  - `recados/<destino>/R-AAAAMMDD-HHMMSS-<remetente>.md`;
  - `lidos/<agente>.txt`;
  - `recados/anexos/`.
- Destinos: os 15 agentes, `alexandre` e `todos`. Tipos: pedido, pergunta, resposta, aviso, bloqueio, entrega, revisao.
- Aberto = pedido, pergunta, bloqueio ou revisao sem resposta `encerra: true`.
- Na nuvem, recado e lido são gravados com `git` no clone do `aloirr/bapcentral-recados` anexado à sessão, com push direto no `main` (o proxy barra a gravação pela API). A CLI lê (`caixa`, `pendencias`, `ler`, `fio`); o modo git dela é a T-0007. Recado é imutável. O guardião barra recado forjado (`de: alexandre` só pelo formulário de issue da conta do Alexandre ou por sessão com `BAP_AGENTE=alexandre`). Decisões e autorizações dadas pelo Alexandre no chat são registradas pelo `gerente-projetos` como `de: gerente-projetos` (sem `via:`), citando literalmente a frase e, no caso de governança, o número do PR e o SHA completo de 40 caracteres.

## Donos e guardiões
- `.coord/donos.json`: a primeira regra vence. `congelado` e `sem-dono` bloqueiam.
- `guarda-donos.mjs` (Edit/Write) e `guarda-bash.mjs` (Bash) identificam o agente:
  - subagente: pelo `agent_type` (nunca herda `BAP_GERENTE_UNICO=1`);
  - sessão principal: pela `BAP_AGENTE`, depois pelo branch `<agente>/T-nnnn`, depois pelo trailer.
