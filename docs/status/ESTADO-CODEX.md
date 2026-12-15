# Estado para continuar no Codex (gerente de projetos)

**15/12/2026 (18h23 Manaus) · [T-0087](../../.coord/tarefas/T-0087.md) concluída no `main` (`30bdaa8`, PR `#374` Sininho de notificações); PR de governança [T-0088](../../.coord/tarefas/T-0088.md) (`#375`, `b84303d12207c549927cc1697bc9d04a0fc1e28a`) aberto para aprovação nominal do Alexandre:** PR `#374` (`modulo-web`, `45/45` arquivos `web/tests` verdes, Playwright `1366/1920/390 px`, `4/4` revisões `LIBERADO`, CI `conferir: SUCCESS`) mesclado por squash no `main` (`30bdaa888ee81aa275c814c30dc00a53ea10142f`; recado `R-20261215-182113-gerente-projetos`). PR de governança `#375` (`alexandre/T-0088-atualizar-vm-bap`, operação `atualizar-bap` segura com rollback automático na VM `macuxi-bap`, fixando `central`/`visitas` em `30bdaa888ee81aa275c814c30dc00a53ea10142f` e `catalogo` em `f906ff618847eecf23a593e117dc592487327cb4`, `2/2` revisões locais `LIBERADO` e todas as 4 suítes Lightsail verdes) aguarda autorização nominal de merge do Alexandre e autorização separada para execução na VM.

**15/12/2026 (09h41 Manaus) · [T-0084](../../.coord/tarefas/T-0084.md) e [T-0085](../../.coord/tarefas/T-0085.md) concluídas no `main`; `T-0086` em aprovação:** mesclados por squash com CI `conferir: SUCCESS` e revisões `LIBERADO`: `#369` (`8cdbe54`, [RN-GER-022](../produto/03-regras.md)), `#368` (`e8bb0d6`, Arturo Web na VM BAP) e `#370` (`e36966f`, `modulo-web`). Pendente apenas aprovação do Alexandre para a simulação `3/3 LIBERADO` da `T-0086` (sininho de notificações, `R-20261215-090236-gerente-projetos`). Zero PRs de código abertos; auto-deploy do Render acionado pelo `main`.

**14/12/2026 (20h51 Manaus) · T-0083 concluída no `main` (`bf9ee53` · `ENVIAR_SITE_SEM_VPN.bat` somente envio + BAP Ajuda desativado):** mesclados por squash com `conferir: SUCCESS` e `2/2 LIBERADO` (`revisor-codigo` + `corretor-redundancias`, `0` achados após `RD-0335`..`RD-0338`): PR `#365` (`1e3bf08`, `testes`) e PR `#366` (`bf9ee53`, `modulo-robo` — `bap_automation.py` com `SINCRONIZAR_BAP_AJUDA = False` e `--so-enviar-web`/`modo_so_enviar_web()` executando apenas `passo_pacote_web` sem regerar planilhas/caches, e `ENVIAR_SITE_SEM_VPN.bat` atualizado em CRLF). `T-0082` já concluída (`#360` + `#364` `d28dbf9`). Recado de entrega `R-20261214-205041-gerente-projetos`. Zero PRs abertos; pronto para o Alexandre rodar `ATUALIZAR_DO_GITHUB.bat` no PC.

**14/12/2026 (18h13 Manaus) · T-0082 no `main` (`76bbf85` · ajustes 02/12 + `ATUALIZAR_DO_GITHUB.bat`) com governança `#360` aberta:** mesclados por squash com `conferir: SUCCESS` e `2/2 LIBERADO` os PRs `#358` (`modulo-metas`), `#359` (`engenheiro-software`) e `#361` (`modulo-farois`); `#362` (`testes`) em conclusão na Onda 3 (`bap_dados.VERSAO = 27`). PR de governança `#360` (`.coord/donos.json`, head `090b8422737f2e33abb8ee9d6d5bcea519f0272b`, CI verde) aguarda autorização nominal do Alexandre para liberar o envio do branch local `modulo-robo/T-0082-enviar-site-sem-vpn` (`ENVIAR_SITE_SEM_VPN.bat`).

**13/12/2026 (14h49 Manaus) · Auditoria 12/12/2026 P2/P3 (Onda 1 + Governança + CI Paralelo + Onda 2 `V5`) 100% concluída no `main` (`963d215`):** todos os PRs aprovados (`2/2 LIBERADO`: `revisor-codigo` + `corretor-redundancias`) e mesclados por squash com CI paralelo `conferir: SUCCESS` (`bap_dados.VERSAO` mantido em `27`): `#346` (`T-0078` CI paralelo `~8m22s`–`10m44s`), `#347` (`T-0079` regra fixa de CI `13/12/2026`), `#348` (`modulo-web`, `1B-04`), `#349` (`alexandre`, `render.yaml` `buildFilter` `1B-07/1B-08`), `#350` (`modulo-robo`, `1B-05`), `#351` (`718a521`, `modulo-web`, Onda 2 `V5`: `1B-06` mês fechado sem projeção `RN-GER-007`, `1B-09` `/dados-robo` sem `T-0040` + `390 px`, `UX-3C-05` Parâmetros `6/3/2` col e contraste V5) e `#352` (`963d215`, `testes`: `1B-05`, `1B-08` `smoke_relatorios.py`, `1B-10`). Zero PRs abertos; rotina diária do PC preservada sem intervenção manual.

**13/12/2026 (06h49 Manaus) · Auditoria 12/12/2026 P1 no `main` (`ec5931c`):** concluídos por squash com CI `conferir: SUCCESS` os PRs `#343` (`d59953d`, `testes`) e `#342` (`ec5931c`, `modulo-web`, achados `1B-01`, `1B-02` e `1B-03`).

**12/12/2026 · Rodada T-0075.** [Registro da entrega](2026-12-12.md) e [critérios de aceite](../../.coord/tarefas/T-0075.md). Alexandre confirmou a aprovação da Web 0.28.0 e do ciclo diário do PC. Nas próximas aprovações, apresentar as capturas visíveis na conversa, sem depender de links.

## Histórico até 09/12/2026

Atualizado em **09/12/2026 17h16 (Manaus, UTC−4)** — **BAP Central Web `0.27.0` no `main` (`4174a57`, backlog zerado, 0 PRs abertos):** concluídas hoje no `main` **`T-0072`** (`RN-SAL-001`, fator financeiro determinístico no cálculo de `R$ TABELA` e `% DESC.` em `relatorios_nucleo.py`, PRs `#330` e `#332`) e **`T-0073`** (`RN-DIR-001`, tela `Diretoria › Orçamento 2027` `/orcamento-2027` restrita a `admin` com 19 contas APR + 4 rubricas Trade/Marketing, 4 KPIs sobre receita líquida mantendo `bap_dados.VERSAO = 27`, PR `#331`), após a regra global única de senha (`#327`, 8+ caracteres com letras e especial) e o Bloco 4 da Diretriz Executiva (`web 0.26.0`, `#318`, `#320`–`#325`, fim definitivo do papel `po` separado). Quem pega o projeto (Codex ou Claude) lê este arquivo, o `AGENTS.md` e as [particularidades do CI, do merge e do deploy](../produto/07-time-e-coordenacao.md#particularidades-do-ci-do-merge-e-do-deploy-vale-para-claude-e-codex) antes de abrir branch, PR ou merge.

## Marco anterior da BAP Central (`09/12/2026 17h16 Manaus`)
- **Web no `main` (`4174a57`):** versão **`0.27.0`** (`T-0072` `#330`/`#332`, `T-0073` `#331`, `SENHA-8` `#327`, `web 0.26.0` `#318`/`#320`–`#325`, `web 0.25.0` `T-0025`/`T-0043` `#311`–`#316`, `web 0.24.0` `T-0071` `#308`/`#309`, `web 0.23.0` `T-0068` `#306`).
- **Backlog (`docs/backlog.md`):** **zerado** (Tkinter PC e edição automática das configs do Analista `T-0042` retirados pela Diretriz Executiva de `06/12/2026`).
- **Pendências operacionais / sob demanda:**
  - `T-0044`: desligar no PC (Tkinter) o que ficar 2 semanas igual ao site (previsto a partir de `19/12`, farol a farol, com "ok" do Alexandre);
  - `T-0045` (Visitas Máxima na nuvem): aguarda `BAP_MAXIMA_USUARIO` e `BAP_MAXIMA_SENHA` no serviço `bap-visitas-maxima` no Render (enquanto isso segue pelo robô do PC);
  - `CAT-SIM` (histórico de compras por CNPJ → Catálogo BAP): aguarda `BAP_CATALOGO_HISTORICO_URL` e `BAP_CATALOGO_CHAVE_INTERNA` no PC do robô;
  - `T-0060` lote 2 (`D1–D16`, 21 `xfailed`): sob demanda, apenas com decisão explícita do Alexandre para simulação Antes × Depois.

## Por que existe
Arquivo de continuidade criado em `01/12/2026` (pausa de cota semanal) e mantido atualizado a cada entrega relevante (`R-20261208-212344`) para retomada imediata entre Codex e Claude.

## O que trava e como não travar
| Risco | Como seguir |
|---|---|
| Os hooks do Claude (guardião de donos e de merge) não rodam no Codex | O CI faz a mesma conferência: escopo/donos, trailer e governança. Rode antes `node scripts/coord.mjs verificar --base origin/main`. |
| Trailer errado reprova o CI | Todo commit e todo squash terminam com `Agente: <dono>`, **um nome só**. Branch `nuvem/T-nnnn-<dono>-<assunto>` (ERP/FDV) ou `<dono>/T-nnnn-<assunto>` (BAP Central). |
| PR com arquivos de vários donos reprova | Um PR por dono. Use `.coord/ferramentas/pr-limpo.sh`, que monta o PR por cherry-pick sobre o main e resolve os conflitos de diário, quadro e índices. |
| Check do CI com nome diferente | ERP e FDV: `ci-ok`. BAP Central: `conferir` (`CHECK=conferir`). |
| Governança (`.claude/**`, `.coord/donos.json`, `scripts/coord*.mjs`, `.github/**`, `render.yaml`) | Merge só com "autorizo o merge do PR #N no commit <sha>" do Alexandre, e o SHA tem de ser o head do PR. |
| Workflows de produção recusados | O ambiente PRODUCAO só aceita tag de versão (`ref=vX.Y.Z`), nunca `main`. Deploy só com "aprovo deploy vX.Y.Z" do Alexandre. |
| Push no main durante o CI de push do SHA do liberar | O push novo cancela o anterior. Dispare o liberar antes de novos merges. |
| Gravação de recado pela API do GitHub dá 403 | Grave com `node scripts/coord.mjs enviar` no clone do repositório de recados (modo git, push no `main` dele). |
| Rerun | Só para falha de infraestrutura ou teste instável conhecido. Falha de código volta ao dono. |

## Ferramentas (`.coord/ferramentas/`)
- `pr-limpo.sh <branch-novo> <dono> "<título>" "<corpo>" <commit>...`: PR limpo sobre o main e merge automático com o CI verde.
- `merge.sh <PR> <dono> [check]`: espera o check e faz o squash com o SHA esperado.
- `liberar.sh <vX.Y.Z> <sha>` (ERP e FDV): espera o CI de push e dispara o `producao — liberar`.
- Publicar: comentar `aprovado vX.Y.Z` na issue "Aprovar deploy vX.Y.Z" e acompanhar o `producao — publicar` até "publicado: vX.Y.Z" e a `/v1/saude` no ar. App do FDV: `android-build.yml` + `apk-publicar.yml` (100% AWS OIDC). Só há build do app quando muda `apps/mobile` ou módulo de app.

## Em produção no ecossistema (`09/12/2026`)
- **BAP Central Web:** `0.27.0` (`main@4174a57`, Render + sincronização diária PC `06h00–07h30`).
- **Macuxi ERP:** `v0.3.80` + Mail `v0.3.77-prod` (AWS Lightsail VM `macuxi`, Esteira Turbo Caminho 2 sem GitHub).
- **Macuxi FDV:** `v1.0.80` + Biblioteca + APKs Campo/Gestão `v1.0.80` (AWS Lightsail VM `macuxi` + S3 100% OIDC).
- **Simulador:** `v1.0.18` (Release GitHub publicada).

## Histórico anterior (01/12/2026 — preservado para referência)
### ERP (aloirr/macuxierp)
- **v0.3.44 — T-0165, perfis da Plataforma** (Master, Administrador, Analista; troca de e-mail com a senha de quem edita; senha temporária só por e-mail; auditoria com HMAC). Tarefa e plano: `.coord/tarefas/T-0165.md`; estado: `nuvem/T-0165-gerente-projetos-estado`. **Merge em bloco único, nesta ordem, só quando todos estiverem verdes juntos** (sozinho nenhum passa no typecheck), e um PR por dono:
  1. banco-dados `nuvem/T-0165-banco-dados-0110` @ a9e96089 (migração 0110)
  2. testes `nuvem/T-0165-testes-0110` @ 9fa05cab
  3. engenheiro-software `nuvem/T-0165-engenheiro-software-api` @ 311506f0
  4. modulo-integracao-fdv `nuvem/T-0165-modulo-integracao-fdv-perfis` @ 70912ed5
  5. modulo-core `nuvem/T-0165-modulo-core-usuarios` @ c602dd23
  6. engenheiro-software `nuvem/T-0165-engenheiro-software-portas` @ 55400ca0 (ContasBkoDaApi ligada; e-mails só depois do COMMIT; argon2id; `auditarForaDaTransacao` no SDK; sdk 594, api 490, core 544)
  6a. modulo-core `nuvem/T-0165-modulo-core-auditoria` @ 1e6bc375 (auditoria da recusa da confirmação de senha, RN-CORE-56; core 545)
  6b. banco-dados `nuvem/T-0165-banco-dados-0116` @ 8a06810e (migração **0116**: corrige a `exigir_superadmin()` da 0110, que pelo PG_CONTEXT não achava a função chamadora nas chamadas por `idem_plataforma_reservar/concluir` e recusava o Analista nas rotas de senha dos clientes; db 922/0). O branch `-0111` (d69bd2c) NÃO vai a PR. **Risco de ordem**: o `db/src/migrar.ts` aplica por nome; as 0111–0115 e a 0117 da T-0166 entram depois da 0116 e não podem recriar `exigir_superadmin`, `permissao_da_funcao` ou `idem_plataforma_*` sem partir da versão da 0116 (conferido por leitura em 01/12: as 0111–0115 só chamam a exigir_superadmin, não a recriam; a 0117 só insere em permissao_da_funcao).
  7. engenheiro-apps `nuvem/T-0165-engenheiro-apps-telas` @ c82ced9c (parte 1 pronta: Plataforma > Usuários e Perfis, web 1612/0, 16 prints reais em apps/web/prints/T-0165/). Parte 2 depois das portas: BKO > Usuários com e-mail e senha temporária, e a caixa Notificações × Criar na matriz. Decidido pelo gerente: trilha sem "Início" (shell comum); Perfis só com "Editar". Onda D: fumaça precisa de `CAMINHOS_PERFIS_PLATAFORMA.ler` em `NAO_EXTRAIVEIS` (testes)
  7b. engenheiro-apps `nuvem/T-0165-engenheiro-apps-bko` (em curso na pausa, ~120 min: BKO > Usuários com e-mail e senha temporária, usuários do cliente no /config, caixa Notificações × Criar, prints reais). Já inclui o apps-telas: um PR só do engenheiro-apps a partir do apps-bko.
  Onda D: testes roda o `equipe-acesso` sobre a cadeia inteira e tira da lista do defeito as duas rotas de senha; corretor; design-de-marca nos prints reais; revisão final; liberar v0.3.44. Riscos registrados: a lista fixa de funções do /config na 0110 (fora da lista = só Master/Administrador) e a publicação casada com a API nova. Regra confirmada: ninguém inativa nem muda o perfil da própria conta (403 HIERARQUIA, `propria_conta`).
- **v0.3.45 — T-0166 fase 1, tela de Integração** (simulação aprovada; decisões T66, T66b, IN1–IN3, EP1, CT1, EN1–EN4, EI1–EI4, TS2 "Ainda não integrado" para Tabela escalonada/Transportadoras/Rotas, TS3 "Aguardando 1ª nota" para Títulos/Notas). Tarefa e quadro: `nuvem/T-0166-gerente-projetos`. Entra **depois** da v0.3.44 (o IN3 usa a matriz de perfis; quem entrar por último põe as 6 funções novas em `permissao_da_funcao`). Bloco único, PR com exceção de vários donos (doc 07), nesta ordem:
  1. banco-dados `nuvem/T-0166-banco-dados-fase1` @ 0c35365d (0111–0115 e 0117 para o IN3; a 0112 do catalogo_no só vai junto com o lote do engenheiro)
  2. engenheiro-software `nuvem/T-0166-engenheiro-software-fase1-b` @ c96884ca (SDK com catalogo_no, frase "ZERAR", POST revogar)
  3. modulo-cadastros `nuvem/T-0166-modulo-cadastros-fase1-c` @ 0a58a6d3
  4. modulo-pedido `nuvem/T-0166-modulo-pedido-fase1` @ 33370eca
  5. modulo-integracao-fdv `nuvem/T-0166-modulo-integracao-fdv-fase1-c` @ 494af3fa
  6. testes `nuvem/T-0166-testes-fase1-b` @ c51c0fbb
  7. engenheiro-apps `nuvem/T-0166-engenheiro-apps-fase1-b` @ f7dfcc18
  Suíte integrada (montagem local do engenheiro, 7 lotes por cherry-pick) em 01/12 ~09h15: verdes lint, typecheck, typecheck:tests, db 940, cadastros 1045, integracao-fdv 716, SDK 581, api 478, pedido 561; vermelhos web 10 (frase antiga em 3 testes), tests/ 2 (fumaca-telas sem os 2 GETs da entrada; isolamento sem revogar/nome). Rodada de correção em branches novos: banco `-fase1-b` (sobre o main, conflito só em docs/banco/README.md), integracao-fdv `-fase1-d` (RD-2824/2825, situação da entrada no domain, TS2), testes `-fase1-c` (fumaça, isolamento, RD-2834, critério TS2), depois apps (RD-2826 a 2833, frase nos 3 testes, TS2) e nova montagem. 🔴 do engenheiro: a 0110 não põe as 6 funções novas da T-0166 em `permissao_da_funcao` e deixa `portal_testar` como editar; vai numa migração **0117** da T-0166 depois de a 0110 entrar no main (amarra a fase 1 à v0.3.44).
  **Heads após a rodada de correção (valem estes)**: banco `nuvem/T-0166-banco-dados-fase1-b` @ ad9df4ce (sobre o main; db 940) → engenheiro c96884ca → cadastros 0a58a6d3 (2 commits) → pedido 33370eca → integracao-fdv `-fase1-d` @ 0283a4f8 (RD-2824/2825 feitos; uma função de situação, selo e data para entrada e saída; TS2 `ainda_nao_integrado`; 719 verdes) → testes `-fase1-c` @ 97d662a7 (281 na montagem) → apps `nuvem/T-0166-engenheiro-apps-fase1-c` (em curso na pausa: RD-2826 a 2833, frase nos 3 testes, rótulos TS2, prints 390). Depois: nova montagem e suíte completa. Ponta solta para depois do PR: `envio_parado_motivo` no `CadastroIntegracaoFdv` do SDK (a tela lê do /cadastros).
  **Antes do PR**: corrigir os achados do corretor RD-2824 a RD-2834 (🔴 2824 contratos locais repetem o SDK; 2826 precedência da RN-INF-14 duplicada na web; 2829 Zerar pedidos fora do padrão; 2830 dois Revogar na entrada; 🟡 2825, 2827, 2828, 2832, 2833, 2834; 2831 pode ficar), aplicar TS2/TS3 (~45 min), rodar a suíte completa montada e a revisão final do engenheiro-software.
- **T-0166 fase 2** (menu Plataforma > Entidades com versões): simulação aprovada (`nuvem/T-0166-designer-ux-simulacao` @ 0261d1bf; o "Testar na v3" fica só no Ações ▾); ADR 0027 proposta em `nuvem/T-0166-engenheiro-software-adr` @ 8f44ac99 (premissas a confirmar com o Alexandre: validade do teste 24 h, título e nota fora até a F4, depósito jsonb de 64 KiB, numeração RN-PLT). ~55 h de agentes.
- T-0167 (v0.3.44): P4b, lista antiga do pedido (RD-2818) e sobras 🟡.
### FDV (aloirr/macuxifdv)
- **v1.0.48, prioridade**: login único em `fdv.macuxifdv.com.br` igual ao ERP (sem `/config/entrar`, `bko.`, `config.`; os antigos só redirecionam; a conta decide o destino; menus por perfil); casca, cabeçalho, rodapé e Integração iguais ao ERP; Plataforma com Auditoria, Empresas, Frases da carga, Integração, Notificações, Usuários (MN1 Comunicados → Notificações; MN2 Diagnósticos dentro de Integração; MN3 Frases da carga fica). Simulação antes do código. Agentes designer-ux, design-de-marca e corretor no padrão do ERP: governança, branch `alexandre/T-0221-agentes-padrao-erp` (pedir "autorizo o merge do PR #N no commit <sha>"). Estado da sessão de paridade nos branches `nuvem/T-0221-*` e `nuvem/T-0224-*`/`T-0225-*`.
- **TST-0019 (app Campo, defeito)**: o Alexandre disse "Apareceu a mensagem da versão desatualizada, mas depois sumiu sozinho e veio pra essa. Verifique". O aviso de versão some sozinho; o Início abre com as metas vazias e um carregando por cima, a Produtividade em "—" e o Sincronizar girando sem fim (última sincronização no dia anterior). Diagnóstico pedido à sessão do FDV: quem fecha o aviso, se a versão obrigatória bloqueia, sincronização antes da checagem de versão, falta de tempo limite e de erro, estado vazio. Perguntar ao Alexandre a versão instalada (Mais → Sobre).
- Paridade T-0221 (P4, P5, P9, P4b aprovados; trilha clicável); Play Store por último; teste instável em `pre-venda.db.test.ts`.
- Super-admin: `superadmin@macuxifdv.com.br`, senha redefinida em 01/12 (`producao — super-admin`, ref=v1.0.47).
### BAP Central (aloirr/bapcentral)
- **T-0069** (filtro de tempo e realizado no Painel Executivo; FT1–FT6 aprovados). Ordem dos PRs, **depois da T-0039** (#252, #254, #249, rascunho; o `testes/T-0039-transicao` conflita em tests/test_T0013): docs `gerente-projetos/T-0069-rn-filtro-tempo` @ de1b0bc → contrato `engenheiro-software/T-0069-contrato` @ 53d6729 → `modulo-rota/T-0069-visitas-por-dia` @ 6ca4347 → `modulo-farois/T-0069-nucleo` @ 2e55b07 → `engenheiro-dados/T-0069-cache` @ 9389d73 → `modulo-web/T-0069-painel` @ 8ee2491 (VERSAO acima da 0.20.0 do main) → `modulo-robo/T-0069-pacote` @ 52ce7cc (só depois da web) → `testes/T-0069-testes` @ 641c463. Rodada de correção em curso na pausa: revisor-ux 🔴 (tela 06 e comparativos nov/set), revisor-codigo 3 🟡 (du=0 no 1º DU; estado das visitas pelo supervisor; caminho no aviso), marca (`.bc3-selo.ok` → `--faixa-texto`), corretor RD-0324 a RD-0329; depois, reteste dos 4 pareceres. Os heads novos ficam nos mesmos branches ou em `-b`, com o estado no commit; trabalho não commitado vira `docs/status/T-0069-<dono>-wip.patch`.
### Simulador (aloirr/macuxifdv-simulador)
- v1.0.7 "Atualizar banco de dados": esperando a aprovação dos prints pelo Alexandre; depois Release com o .exe e pausa do Simulador.

## Trava conhecida (só no Claude)
- Diários `.coord/diario/<agente>.md`: o `coord dono` diz gerente-projetos, mas o guardião do Claude impede o gerente de escrever o diário dos outros e os donos não escrevem porque o `dono` diz gerente. No Codex não trava. Correção é de governança (donos.json ou guardião), com o "autorizo" do Alexandre.
- Recados do FDV: a gravação pela API dá 403; gravar por git no clone do `aloirr/macuxifdv-recados`.

## Regras do Alexandre que valem em tudo
Português do Brasil e horário de Manaus; toda resposta termina com a tabela "Código | Decisão | Minha recomendação" e um bloco para copiar; simulação limpa antes do código de tela; "MENOS É MAIS"; botões embaixo e juntos; "Ações ▾" por linha; Editar e "+ Novo" em janela; trilha clicável; nada de "Equipe Macuxi"; nada de endereço paralelo; app de iPhone fora do projeto; aviso no celular a cada versão no ar; segredos nunca em código, log, recado ou chat.

## Codex como agente único: regras para não travar
O Codex não roda os hooks do Claude (guardião de donos, de merge e do Graphify). Nada local bloqueia. Quem confere é o CI, e ele olha o **trailer**, não a ferramenta.
1. **Um commit por dono.** O Codex faz o papel de todos os donos. Cada commit leva só arquivos de um dono (`node scripts/coord.mjs dono <caminho>`) e termina com `Agente: <esse dono>`, um nome só, no último bloco da mensagem. Antes do push, rode `node scripts/coord.mjs verificar --por-commit origin/main..HEAD`, que deve dar 0 violações.
2. **Um PR por dono**, sempre que o PR ficar verde sozinho. Use `.coord/ferramentas/pr-limpo.sh` (cherry-pick sobre o main, squash com o trailer certo).
3. **Bloco de vários donos que só fica verde junto** (T-0165 e T-0166 do ERP): um branch só, um commit por dono, na ordem do bloco, com o main juntado por merge. Rode a suíte completa. O PR cai em "agente ambíguo" no passo "verificar donos do PR". O merge é **sem squash** (`gh api -X PUT repos/<repo>/pulls/<N>/merge -f merge_method=merge -f sha=<head>`), para o CI de push conferir cada commit pelo próprio trailer. Ele só sai com a frase do Alexandre: "autorizo o merge do PR #N no commit <sha> com o verificar vermelho".
4. **Governança** (`.claude/**`, `.coord/donos.json`, `scripts/coord*.mjs`, `.github/**`, `render.yaml`, `CLAUDE.md`/`AGENTS.md` quando forem do Alexandre): PR próprio com `Agente: alexandre` e merge só com "autorizo o merge do PR #N no commit <sha>".
5. **Diários** `.coord/diario/<agente>.md`: cada commit escreve só o diário do próprio dono. O diário de outro dono vai no commit daquele dono.
6. **Recados**: `node scripts/coord.mjs enviar --de <dono> ...` no clone do repositório de recados (modo git). Fora do Claude Code não há variável de papel, e o `--de` vale para qualquer agente. `--de alexandre` só quando for a palavra dele.
7. **Produção**: workflows do ambiente PRODUCAO só a partir de tag (`ref=vX.Y.Z`); deploy só com "aprovo deploy vX.Y.Z". O liberar só aceita SHA do main com o CI de push verde (`.coord/ferramentas/liberar.sh`).
8. **Graphify**: no Codex é recomendado, não é trava. Abra só os trechos necessários.
