# T-0064 · Diagnóstico das visitas, passo a passo (simulação, 5ª rodada; web 0.18.1)

Tela `/visitas/atualizar` como admin, 30/11/2026 11h58 (Manaus), dados fictícios (sem nome, CNPJ, telefone ou e-mail). Só simulação (regra 10): nada em `web/app/**`, `nuvem/**` ou testes. A implementação vem depois do "aprovado".

PNGs (`-1366` = 1366 px de largura; `-390` = 390 px; os dois em página inteira, escala 1, datas dd/mm/aaaa):

| Cenário | O que mostra | Faixa verde "Situação" |
|---|---|---|
| `antes` | a tela de hoje (código desta branch), com o estado reportado: pedido 21/11 a 27/11 rodando (fase grade, dia 26/11, 5 de 10), diagnóstico pendente, "Detalhes do diagnóstico" aberto com o diagnóstico antigo (52 s, 984 MB) | Baixando |
| `a-na-fila` | o caso reportado, desenhado: pedido rodando e diagnóstico na fila | Atualizando pedido |
| `b-rodando` | diagnóstico rodando, passo 4 de 6 (vendedor 1 de 2) | Diagnóstico rodando |
| `c-concluido` | concluído sem problema; nada rodando | Em dia |
| `d-com-problema` | falhou no passo 3 (TELA_MUDOU); agenda e pedidos parados | Parado: diagnóstico com problema |
| `e-fila-sem-rodada` | diagnóstico pedido, nada rodando: "começa em até 10 min" (o estado em que o admin pode estar) | Diagnóstico na fila |
| `f-limite-2-de-2` | 2 diagnósticos feitos hoje (ERRO_INTERNO no passo 3, que não pausa), nenhum sem problema, e um 3º pedido: não roda hoje, o robô tenta amanhã às 06h00; selo em `selo-erro` (a faixa é vermelha) | Parado até amanhã (alerta) |
| `g-agenda` | rodada de agenda em vez de pedido: "Agenda de ontem (29/11) · vendedor 5 de 10" | Atualizando agenda |

Nota: a faixa amarela "Sem dados ainda…" e a lateral cortada em 768 px (o menu tem a altura da tela) são do ambiente de teste (sem pacote de dados) e da foto em página inteira; não fazem parte do desenho.

## O que mudou nesta 5ª rodada (reteste do revisor-ux e do corretor)
- **`b`**: o Agora volta a ter a 1ª linha "Diagnóstico do robô" (mesmo formato do `a` e do `g`), sem repetir o passo (o passo está no selo) e sem barra. O selo volta a dizer "Rodando · passo 4 de 6" ("Rodando" tira a dúvida). Cor: contorno verde (`--verde-escuro`) com fundo branco e texto `--c-1b5e20` (cerca de 8:1), que se distingue do "Concluído" (verde cheio) sem ficar cinza de "na fila"; é o `selo-roda`, **só dentro desta tela** (fica em `.vz`; não vira cor global).
- **`d`**: a nota do Período vira "Falta um diagnóstico sem problema." ("Aguarde…" mandava esperar algo que não vai acontecer: nada roda nem está na fila).
- **`f`**: o Período volta a ter porquê, com o texto de produção de `TRAVADO["teto"]` ("Limite de hoje atingido."); o porquê ao lado de "Rodar diagnóstico" vira "2 de 2 testes hoje" (não repete a frase); selo "Não roda hoje · tenta amanhã às 06h00" em `selo-erro`; Agora "Nada rodando. Agenda e pedidos parados."; faixa "Parado até amanhã". Some a divergência da cor do selo.
- **Passos**: os 6 com descrição (uma lista com um formato só), cada uma dizendo algo que o título não diz: 4 "Baixa ontem e descarta as planilhas."; 5 "Confere que não sobrou nome, CNPJ, telefone nem e-mail de cliente."; 6 "Mede quanto levou e quanta memória usou." (substitui o RD-0291 da 4ª rodada: o pedido literal é "explicado passo a passo").
- **RD-0293**: o porquê dos botões usa `vz-nota` (sai `vz-porque`); `.vz-barra` ganha `align-items:center` na regra que já existe, sem classe nova; sai `.vz-fila` do CSS (sem uso).

## O que mudou na 4ª rodada (parecer do corretor-redundancias, RD-0284 a RD-0298)
- **Na fila, o "quando" vai para o selo** (RD-0287): "Na fila · começa depois desta rodada" (`a`) e "Na fila · começa em até 10 min" (`e`). Sai a linha "Diagnóstico na fila…" do Agora no `a`; no `e` o Agora fica só "Nada rodando.".
- **`b`** (RD-0286): o Agora fica sem barra (os 6 passos são o progresso) e sem o passo (o selo o diz); ver a 5ª rodada para a 1ª linha e o selo finais.
- **O Agora não repete o verbo da faixa** (RD-0288): `a` "Pedido de 21/11 a 27/11 · dia 26/11 (4º de 5 a baixar) · vendedor 5 de 10"; `g` "Agenda de ontem (29/11) · vendedor 5 de 10".
- **`f`** (RD-0285): "amanhã" uma vez além da faixa: Agora "Nada rodando. Agenda e pedidos parados."; selo "Não roda hoje · tenta amanhã às 06h00"; sai o "Disponível amanhã." do Período (o porquê final está na 5ª rodada).
- **Histórico sem o diagnóstico que o bloco já mostra** (RD-0289): fica fora o diagnóstico em andamento, o concluído e o do cabeçalho "Último…"; no `f` a linha das 11h30 fica (é outra rodada). O selo do `d` é "Falhou às 11h58" (a faixa já diz "com problema").
- **Resultados** (RD-0291): "Levou 7 s", "Levou 6 s", "Levou 10 s" e "Nenhum", sem repetir o verbo do título nem "dados pessoais". (A ideia de tirar a descrição dos passos 4 a 6 foi substituída na 5ª rodada.)
- **Período no `d`** (RD-0284, ajuste): o Agora diz a regra ("Agenda e pedidos parados até um diagnóstico sem problema.") e a nota do Período vira "Aguarde o diagnóstico."; no `e`, "O diagnóstico roda primeiro." (sem repetir os 10 min). A nota do `d` mudou de novo na 5ª rodada.

### Achados recusados ou fora do escopo
- **RD-0291 (tirar a descrição dos passos 4 a 6)**: aplicado na 4ª rodada e desfeito na 5ª (pedido literal de passo a passo explicado; as descrições passaram a informar algo que o título não diz).
- **RD-0284 (cortar a nota do porquê do Período)**: recusado. O pedido literal é "o porquê dos botões apagados, em texto curto"; o `title` não aparece no celular; o revisor-ux confirmou que não é redundância.
- **RD-0290 ("atualiza sozinha a cada 20 s" e "há N min")**: recusado. É a atualização automática visível pedida; o "há N min" mostra se travou.
- **RD-0292 ("sem guardar nada")**: recusado. Tranquiliza o leigo sobre as planilhas.
- **RD-0294 (botão apagado no global)**: recusado. O botão apagado único tem escopo `.vz` (só esta tela). O estilo global `button:disabled` (`opacity:.5`) afeta todas as telas e pede outra simulação. **Risco aceito**: o botão apagado desta tela fica diferente do das demais telas até alguém padronizar o global.
- **Fora do escopo (tarefa própria sugerida)**: a hora repetida em "Atualizado às 06h01." (texto de produção do histórico de agenda) e o "avise o admin" do ERRO_INTERNO.

## O que muda (visão geral)
Página (admin), nesta ordem: faixa verde · **Agora** · **Período** · **Diagnóstico** · Últimas rodadas. Um layout só, para todos os estados.
- **Faixa verde "Situação" = o mesmo estado do bloco Agora, com o mesmo vocabulário**: pedido rodando "Atualizando pedido" · agenda "Atualizando agenda" · diagnóstico rodando "Diagnóstico rodando" · diagnóstico na fila e nada rodando "Diagnóstico na fila" · tudo em dia "Em dia" · diagnóstico falhou "Parado: diagnóstico com problema" · limite de 2 diagnósticos "Parado até amanhã" · pausa "Pausado". Sai o "Baixando" solto. Verde para rodando, em dia e na fila; rosa no parado.
- **Agora** (largura toda) substitui a faixa "Baixando o dia…": só o que a faixa e o selo não dizem. Rodada de pedido ou agenda: a posição em 1 linha (pedido: "dia 26/11 (4º de 5 a baixar) · vendedor 5 de 10"), barra fina, "Começou às 11h42 · há 16 min" e a prova de vida "Atualizada às 11h58 · atualiza sozinha a cada 20 s". Diagnóstico rodando: "Diagnóstico do robô" e a linha de tempo (sem barra e sem o passo, que está no selo). Nada rodando: "Nada rodando." + o que falta saber ("Próxima rodada: agenda de amanhã…" no `c`; "Agenda e pedidos parados até um diagnóstico sem problema." no `d`; "Agenda e pedidos parados." no `f`) e só "Atualizada às 11h58", porque sem rodada nem fila que possa rodar a tela não se atualiza sozinha.
- **Período**: campos e a barra de botões no rodapé do bloco (Atualizar visitas + Baixar de novo, com o porquê em uma frase à direita), como no Diagnóstico. O pedido "de 21/11 a 27/11" aparece só no Agora; some o "Pedido na fila: …". Notas: "Aguarde a rodada em andamento terminar." · "O diagnóstico roda primeiro." (e) · "Falta um diagnóstico sem problema." (d) · "Limite de hoje atingido." (f, texto de `TRAVADO["teto"]`).
- **Diagnóstico** (era "Admin"; some o "Detalhes do diagnóstico"): título, **selo de estado logo depois do título**, introdução ("Teste de saúde do robô, sem guardar nada. Usa 1 dos 8 acessos de hoje (no máximo 2 testes por dia).") e a data do último concluído, uma vez, no cabeçalho ("Último concluído: 27/11 06h06 · sem problema"; no `d` e `f`, "Último sem problema: 27/11 06h06"; no `c` e `g` não aparece, o selo já tem a hora). Em seguida, **os 6 passos em 2 colunas de 3, em todos os estados**: ícone (✓ feito · círculo cheio verde em andamento · círculo vazio ainda não · ✗ falhou), o que faz em uma linha curta (nos 6 passos, dizendo algo que o título não diz) e, dentro do passo, o número do último concluído em letra pequena ("Último: 8 s"). No `c` e no `g` o resultado deste diagnóstico ("Levou 7 s", "Nenhum", "Duração 47 s…") ocupa o lugar do "Último". Só tem "ok" (selo ao lado do número, limite em texto pequeno; o mesmo formato nos resultados e nas linhas "Último") o que tem limite com fonte: Duração (15 min, `DIAGNOSTICO_MAX_MIN`), Memória (1.600 MB; acima disso sobe o plano; abaixo de 350 MB pode descer, ADR 0004 §2.3) e Dados pessoais ("Nenhum" = ok; achado pausa a rodada, RN-VIS-007). Entrar na Máxima, abrir o maxGestão, filtros e tempo por vendedor aparecem só como "Levou N s"/"Último: N s".
  - Selo: "Na fila · começa depois desta rodada" / "Na fila · começa em até 10 min" cinza · "Rodando · passo 4 de 6" verde com contorno (`selo-roda`) · "Concluído às 11h58 · sem problema" verde cheio · "Falhou às 11h58" rosa · "Não roda hoje · tenta amanhã às 06h00" rosa (`selo-erro`).
  - **Com problema**: o passo que falhou com ✗ e fundo rosa, o texto do código ("A tela da Máxima mudou. Use o Atualizar visitas do programa do PC (BAP Tools) por enquanto.") e "Código para o suporte: TELA_MUDOU · etapa filtros"; os passos seguintes só com "Não chegou"; o passo que falhou não mostra "Último". Jargão trocado: "Espelho" vira "a planilha baixada"; "achados" vira "Nenhum".
  - **Botão**: "Rodar diagnóstico" no rodapé do bloco, apagado quando não pode (neutro com contorno, igual aos do Período). O "porquê" ao lado só aparece para o que a tela não mostra em outro lugar: "2 de 2 testes hoje" (f), pausa, login recusado. "Retomar" fica à esquerda, só com pausa (como na T-0063).
- **Últimas rodadas**: a linha de diagnóstico usa o selo neutro "Diagnóstico" e o texto "Sem problema" ou "Falhou no passo 3", e só aparece quando não é o diagnóstico que o bloco Diagnóstico já mostra. As linhas de agenda ficam como estão.

## Os 6 passos (fase do cron -> passo)
login/inicio -> 1 Entrar na Máxima · maxgestao/menu -> 2 Abrir o maxGestão · filtros -> 3 Aplicar filtros · grade/espelho/salvar -> 4 Baixar 1 dia de 2 vendedores (feitos 0 a 2) · filtro -> 5 Conferir dados pessoais · 6 Medir tempo e memória = o `fim`. Hoje o cron não manda `progresso` na fase "filtro"; na implementação passa a mandar (antes de `filtrar_sobras_do_diagnostico`). A falha vai para o passo da fase em `fase`.

## Estados que só têm texto (sem PNG)
- **Pausa por DADO_PESSOAL no passo 5**: faixa "Pausado"; Agora "Pausado: o admin retoma antes."; passo 5 com ✗ e a mensagem do código com a frase nova da correção ("no dia 26/11, uma célula que parecia CPF") [SUPOSIÇÃO: usei a redação que veio no recado; a frase exata está na correção, ainda fora do `main` que li]; campo do número do recado e botão "Retomar" na barra do bloco Diagnóstico, junto do "Rodar diagnóstico" (igual à T-0063). Período apagado.
- **Na fila mas não roda agora** (o Agora diz por quê): login recusado hoje ("o site não acessa mais a Máxima hoje; volta amanhã"), fora do horário ("o site trabalha das 06h00 às 21h59") e pausa. O teto de 2 diagnósticos está no `f`.

## "4º de 5 a baixar"
O pedido inclui sábado e domingo; a rodada baixa os dias do pedido ainda não fechados (até 7). O "4º de 5" é a posição de `rodada_ativa.dia` em `rodada_ativa.dias`; o 5 muda conforme o que já fechou (na simulação, 24/11 já estava fechado: 22, 23, 25, 26 e 27/11 a baixar; "26/11 é o 4º").

## Como foi gerado
`python docs/simulacoes/T-0064/montar.py` escreve `proposta.html` (um `<template>` por cenário, blocos repetidos por funções; o `<style>` traz só as classes novas). `python docs/simulacoes/T-0064/gerar.py [cenários]` (de `web/`) sobe o site em pasta temporária, escreve o `estado.json` e o `rodadas.jsonl` fictícios de cada cenário e chama `tirar.js` (Playwright, Chromium, `locale pt-BR`). O `antes` é a tela real. Nos demais, a página real é carregada (menu, barra de cima e o "Acessos à Máxima hoje" da faixa são reais), o `.vz` é trocado pelo template e a "Situação" da faixa recebe o texto novo. Os fragmentos são só o desenho; a implementação os monta no servidor (Jinja).

## Conferência contra a regra 12
- **Largura preenchida**: todos os blocos ocupam a largura útil; no Diagnóstico, 6 passos em 2 colunas de 3 (PC) e 1 coluna no celular, passos primeiro. `scrollWidth` = 1366 e 390 nos 8 cenários, sem texto cortado nem elemento fora da tela (script) e os 16 PNGs abertos um a um. Sobra um pouco de ar na linha de passos quando um passo é mais alto que o do lado (ex.: o passo 3 com a mensagem de falha no `d` e `f`).
- **Tamanhos padrão**: mesmos cartões (`vz-cx`), fontes, espaçamentos, `selo-*` e `bt-*`; um layout para todos os estados; alvos de toque de 44 px no celular (botões e campos de data).
- **Sem redundância** (cada informação aparece uma vez):
  - o **estado** diz-se na faixa (vocabulário), no selo do Diagnóstico (o quando/qual passo) e no Agora só o que falta (posição da rodada, regra, próxima rodada); nunca o verbo da faixa nem o passo no Agora;
  - o **pedido/agenda** (período, dia, vendedor) só no Agora; o "Pedido na fila" saiu;
  - a regra "agenda e pedidos parados" só no Agora (`d`, `f`); "amanhã" no `f` só na faixa e no selo;
  - a **data do último concluído** só no cabeçalho do Diagnóstico; os números do último dentro de cada passo, sem coluna separada;
  - o **código para o suporte** só no passo com ✗ (não no histórico);
  - o **histórico** não repete o diagnóstico que o bloco Diagnóstico mostra;
  - os **passos**: cada descrição diz algo que o título não diz (4 "descarta as planilhas", 5 o que é dado pessoal, 6 o que mede) e os resultados não repetem o verbo do título; a introdução não repete os passos;
  - o **porquê do botão** do Diagnóstico e o do Período dizem coisas diferentes ("Limite de hoje atingido." no Período; "2 de 2 testes hoje" no botão).
  - Mantidos de propósito (RD-0284, 0290, 0292): o porquê dos botões apagados no Período, o "atualiza sozinha/há N min" e o "sem guardar nada".
- **Botões embaixo e juntos**: Período e Diagnóstico têm cada um a sua barra no rodapé do bloco, com os botões juntos e o porquê à direita (no celular, botões na largura toda e o porquê embaixo); um só estilo de botão apagado. Não há barra de rodapé de página (a ação fica no bloco), igual hoje.
- **1366 px**: página de ~1000 a 1100 px de altura (a tela rola, como hoje com o "Detalhes" aberto).

## Para a implementação (não feito; não muda PNG)
- **Reaproveitar**: `vz-nota` (inclusive para o porquê dos botões, sem `vz-porque`) e `vz-cod` (código para o suporte), `.vz-linha input`, `selo-ok` para "concluído"; juntar `.vz-nr small`/`.vz-ult` com `vz-cod` (mesmo texto pequeno cinza). CSS realmente novo (prefixo `vz-`, em `estilo.css`): `vz-agora`, `vz-agora-txt`, `vz-prog`, `vz-agora-pe`, `vz-datas`, `vz-cab`, `vz-passos`, `vz-ic` (+ `vz-feito`, `vz-andando`, `vz-falhou`), `vz-nr`, `vz-erro-txt`, `selo-roda` (só em `.vz`: contorno verde, texto `--c-1b5e20`); a regra `.vz-barra` que já existe (linha ~852 do `estilo.css`) ganha `align-items:center`, sem classe nova; não há `.vz-fila`; `selo-cinza` com texto em `--texto` e `button:disabled` sem `opacity` (fundo `--fundo`, texto `--suave`, contorno `--borda`) **com escopo `.vz`**. Saem `vz-diag`, `vz-det` e o `max-height` da lista com o "Detalhes" aberto.
- **Atualização a cada 20 s** (RD-0296): o próprio `/visitas/atualizar` (ou o mesmo template parcial) e troca só os blocos Agora e Diagnóstico; uma montagem só, sem rota JSON que remonte a tela. Só enquanto há rodada ou diagnóstico que pode rodar e com a aba visível (`visibilitychange`). Sem isso, não consulta. A troca tem de levar **juntos** a faixa "Situação", o Agora, o Período (nota e botões apagados) e o Diagnóstico; senão um fica desatualizado em relação ao outro.
- **Função pura de estado** (RD-0297), com teste citando a RN: substitui `_andamento` e o `sit` de `tela()`; devolve o vocabulário da faixa e do Agora, o passo atual (1 a 6) e o estado de cada passo, a posição do pedido/agenda (`dias`, `dia`, `feitos`/`total`), o % da barra, o "porquê não roda agora" e a nota do Período. Os motivos de botão apagado entram em `TRAVADO`/`motivo_travado` (hoje só pausa, pedido na fila, login e teto; a simulação apaga também com rodada em andamento, diagnóstico por rodar e diagnóstico com problema: mudança de comportamento, ver a pergunta 4). Os "Último" de cada passo saem do `diagnostico_linhas` remodelado, sem 2º leitor do `rodadas.jsonl`.
- **Código para o suporte** (RD-0295): só no passo com ✗, não na linha do histórico.
- **Textos**: `_PC` vira "Use o Atualizar visitas do programa do PC (BAP Tools)"; o texto do histórico dos diagnósticos ("Sem problema", "Falhou no passo N") sai de função própria; "O diagnóstico começa em até 10 min." sem sujeito perdido; o passo 5 mostra só "Nenhum".
- **`rodar.py`**: `progresso` com fase "filtro" antes de `filtrar_sobras_do_diagnostico`.
- **Textos de `TRAVADO`**: "Limite de hoje atingido." (teto) já existe; os demais motivos do Período (rodada em andamento, "O diagnóstico roda primeiro.", "Falta um diagnóstico sem problema.") são novos.

## Pontos que dependem do Alexandre
1. Limites "ok/ruim" de login, maxGestão, filtros e tempo por vendedor: hoje sem limite documentado. Sem decisão, aparecem só como "Levou N s" / "Último: N s", sem rótulo.
2. Barra do pedido ou da agenda: % = (dias feitos + vendedores do dia ÷ total) ÷ dias a baixar, uma estimativa (o total de vendedores é o do dia atual). Aceita como estimativa, ou só o texto "dia 4 de 5"?
3. O diagnóstico que falha não volta sozinho para a fila: fica "com problema" até alguém clicar de novo; e com o teto de 2 por dia atingido sem "sem problema", agenda e pedidos ficam parados até amanhã (cenário `f`). É isso mesmo?
4. Apagar o Período também enquanto há rodada em andamento, diagnóstico por rodar ou com problema (hoje o pedido entraria na fila e esperaria). Concorda?
5. Clicar em "Rodar diagnóstico" apaga o "sem problema" anterior: agenda e pedido param até o novo passar. A tela só diz isso no estado "na fila"/"com problema". No `g`, o botão fica ativo durante a rodada de agenda (o diagnóstico entra na fila e só roda depois). Vale um aviso no botão?
6. Botão apagado diferente do das outras telas (escopo `.vz`) até alguém padronizar o global: aceita?

## Implementado (web 0.19.0)
PNGs da tela real em `implementado-<cenário>-1366.png` e `-390.png` (`python docs/simulacoes/T-0064/gerar_implementado.py`, de `web/`; reaproveita o `cenario()` do `gerar.py` e o `tirar.js` com `REAL=1`, relógio fixo em 30/11/2026 11h58). `scrollWidth` = 1366 e 390 nos 7 cenários, sem texto cortado nem elemento fora da tela. Regra: `visitas.estado_da_tela` (função pura, RN-VIS-010) substitui o `sit` e o `_andamento`; o template só mostra.

**Igual à simulação:** faixa, Agora, Período, Diagnóstico (selo ao lado do título, 6 passos em 2 colunas de 3 no PC e 1 no celular), barra de botões no rodapé de cada bloco, histórico, textos, selos e cores, nos 7 estados (a diferença de 1 ou 2 px na largura dos campos De/Até vem da grade do formulário).

**Mudou (decisões do Alexandre, B3 a B10, e o contrato v1.4):**
- sem barra de progresso em nenhum estado (`a` e `g`): só "dia 26/11 (4º de 5 a baixar) · vendedor 5 de 10";
- botões do Período apagados também com rodada em andamento, diagnóstico pendente e diagnóstico com problema; o 409 do servidor traz a mesma frase (`TRAVADO`, chaves `rodada`, `diagnostico`, `diagnostico_falhou`, na ordem do contrato: pedido na fila, pausa, login, rodada, diagnóstico pendente, diagnóstico com problema); o teto de 8 acessos só apaga o botão;
- com o botão "Rodar diagnóstico" ativo e o diagnóstico em dia, a barra diz "Trava agenda e pedidos até passar." (c e g; no `d` a trava já vale e o Agora já diz);
- `f`: o Período e o 409 dizem "Limite de testes de hoje atingido." (`TRAVADO["diagnostico_teto"]`); o porquê do botão continua "2 de 2 testes hoje";
- pausa: o Agora diz só "Nada rodando." e a nota do Período "Pausado." (a caixa da pausa diz o motivo e quem retoma);
- atualização automática: liga com rodada ativa, pausa ou diagnóstico pendente que ainda pode rodar hoje; não liga quando o estado só muda amanhã (login recusado, teto de 8, teto de 2 testes), por isso o `f` fica sem "atualiza sozinha", como no desenho;
- Agora de "não roda hoje": "Nada rodando. Agenda e pedidos parados." e, só no login recusado e no teto de 8, "Use o Atualizar visitas do programa do PC (BAP Tools).", sem um 3º "amanhã";
- `f`: o histórico mostra as linhas das agendas que o `gerar.py` cria (3), sem a 4ª que o desenho tinha; os passos 1 e 2 não trazem "Levou" porque o fixture do `gerar.py` não grava `medidas` na falha (com `medidas`, trazem, como no `d`);
- `c`: o diagnóstico antigo (27/11 06h06) aparece no histórico, como no `g` (a regra é uma só: o histórico não repete o diagnóstico mostrado no bloco, o último, nem o "Último sem problema" do cabeçalho); o desenho do `c` o escondia;
- selo "Na fila · começa depois do Retomar" (pausa) e "Na fila · começa às 06h00" (antes da janela), que a simulação não desenhava; "Não roda hoje" vale para login barrado, teto de 8, depois das 21h59 e teto de 2 testes;
- um só formato de data e hora: hoje "Concluído às 11h58" / "Falhou às 11h58"; outro dia o `dia_hora` ("Concluído 27/11 06h06 · sem problema");
- com a pausa causada pelo próprio diagnóstico (ex.: DADO_PESSOAL), o passo com ✗ traz só "Código para o suporte" (em `vz-cod`, o mesmo texto pequeno do histórico); a frase fica na caixa da pausa, uma vez (o gerente não vê o bloco Diagnóstico);
- sem os avisos amarelos "Sem acesso à Máxima hoje" e "Limite de hoje": o Agora diz a ação (`LOGIN_BARRADO_TEXTO`) e a nota do Período diz o porquê;
- o flash "Diagnóstico pedido." saiu; `_PC` agora é "Use o Atualizar visitas do programa do PC (BAP Tools)".

**Atualização automática:** `static/visitas.js` (sem dependência) pede o próprio `GET /visitas/atualizar` (cabeçalho `X-Requested-With: fetch`, que não consome a mensagem da ação) a cada 20 s, só com a aba visível, e troca juntos a faixa, o aviso de pausa, o Agora, o Período (nota e botões; nos campos De/Até só liga e desliga, sem apagar o que foi digitado), o Diagnóstico (o campo do recado, igual), "Esperando o PC importar" e as Últimas rodadas. Para quando a página nova já não traz `data-atualiza` (depois dessa última troca). Falha de rede = tenta na próxima, sem mensagem, um pedido por vez.

**Achado recusado:** RD-0316 (encurtar o Agora do `d` e do `f`). Os dois textos ("Nada rodando. Agenda e pedidos parados até um diagnóstico sem problema." e "Nada rodando. Agenda e pedidos parados.") são os da simulação aprovada (B2) e o revisor-ux pediu a regra dita uma vez, no Agora.
