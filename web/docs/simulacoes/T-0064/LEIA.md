# T-0064 · Diagnóstico das visitas, passo a passo (simulação, 3ª rodada; web 0.18.1)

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
| `f-limite-2-de-2` | 2 diagnósticos feitos hoje (ERRO_INTERNO no passo 3, que não pausa), nenhum sem problema, e um 3º pedido: não roda mais hoje, o robô tenta amanhã às 06h00; agenda e pedidos parados até amanhã | Parado até amanhã (alerta) |
| `g-agenda` | rodada de agenda em vez de pedido: "Atualizando a agenda de ontem (29/11) · vendedor 5 de 10" | Atualizando agenda |

Nota: a faixa amarela "Sem dados ainda…" e a lateral cortada em 768 px (o menu tem a altura da tela) são do ambiente de teste (sem pacote de dados) e da foto em página inteira; não fazem parte do desenho.

## O que mudou nesta 3ª rodada (parecer do revisor-ux)
- Período: a nota do porquê foi para dentro da barra de botões do rodapé, à direita de "Atualizar visitas · Baixar de novo" (mesmo `vz-porque` do Diagnóstico); sai o parágrafo solto. O bloco ficou em campos + barra.
- `f`: faixa "Parado até amanhã" em alerta; selo "Não roda hoje · tenta amanhã às 06h00"; o passo 3, onde as 2 falhas pararam, com ✗ e a mensagem da última falha ("Algo deu errado. Use o Atualizar visitas do programa do PC (BAP Tools) e avise o admin.", código ERRO_INTERNO · etapa filtros). Usei ERRO_INTERNO e não TELA_MUDOU porque 2 TELA_MUDOU seguidos na mesma etapa pausam o robô (RN-VIS-005). Agora: "Nada rodando. Agenda e pedidos parados até amanhã."; o "Limite de hoje: 2 de 2" fica só ao lado do botão.
- Um só botão apagado na tela toda: neutro com contorno e texto legível (`--suave` sobre `--fundo`, mais de 4,5:1), no Período e no "Rodar diagnóstico".
- Mobile: campos De/Até com altura de 44 px (`--alvo`); selo cinza do histórico com texto em `--texto`.
- Agora só diz o que falta: "Rodando o diagnóstico." (sem repetir o passo) e "Nada rodando. Começa em até 10 min.".
- Um só formato de "ok": selo "ok" ao lado do número com o limite em texto pequeno, também nas linhas "Último". Sai "3 colunas retiradas · 41 células limpas": fica "Dados pessoais: nenhum".
- O passo que falhou não mostra "Último: …"; os que não chegaram mostram só "Não chegou".

## O que muda (visão geral)
Página (admin), nesta ordem: faixa verde · **Agora** · **Período** · **Diagnóstico** · Últimas rodadas. Um layout só, para todos os estados.
- **Faixa verde "Situação" = o mesmo estado do bloco Agora, com o mesmo vocabulário**: pedido rodando "Atualizando pedido" · agenda "Atualizando agenda" · diagnóstico rodando "Diagnóstico rodando" · diagnóstico na fila e nada rodando "Diagnóstico na fila" · tudo em dia "Em dia" · diagnóstico falhou "Parado: diagnóstico com problema" · pausa "Pausado". Sai o "Baixando" solto. Cores: verde para rodando, em dia e na fila; âmbar só no que pede atenção (f); rosa no parado.
- **Agora** (largura toda) substitui a faixa "Baixando o dia…": a rodada em 1 linha com a posição (pedido: "dia 26/11 (4º de 5 a baixar) · vendedor 5 de 10"), barra fina, "Começou às 11h42 · há 16 min" e, no mesmo rodapé, a prova de vida "Atualizada às 11h58 · atualiza sozinha a cada 20 s". Só o que falta: diagnóstico rodando = "Rodando o diagnóstico." (o passo está no bloco Diagnóstico); na fila, "começa depois desta rodada" (com rodada) ou "Nada rodando. Começa em até 10 min." (sem rodada). Sem rodada nem fila que possa rodar, só "Atualizada às 11h58" (a tela não se atualiza sozinha). A regra "Agenda e pedidos parados até um diagnóstico sem problema" aparece **uma vez**, aqui (estado com problema).
- **Período**: campos e a barra de botões no rodapé do bloco (Atualizar visitas + Baixar de novo, com o porquê em uma frase à direita), como no Diagnóstico. O pedido "de 21/11 a 27/11" aparece só no Agora; some o "Pedido na fila: …". Notas (à direita dos botões): "Aguarde a rodada em andamento terminar." · "O diagnóstico roda primeiro." (e) · "O diagnóstico precisa passar primeiro." (d) · "Disponível amanhã." (f).
- **Diagnóstico** (era "Admin"; some o "Detalhes do diagnóstico"): título, **selo de estado logo depois do título**, introdução ("Teste de saúde do robô, sem guardar nada. Usa 1 dos 8 acessos de hoje (no máximo 2 testes por dia).") e a data do último concluído, uma vez, no cabeçalho ("Último concluído: 27/11 06h06 · sem problema"; no `d` e `f`, "Último sem problema: 27/11 06h06"; no `c` e `g` não aparece, o selo já tem a hora). Em seguida, **os 6 passos em 2 colunas de 3, em todos os estados** (sem coluna "Último concluído" à direita): cada passo com ícone (✓ feito · círculo cheio verde em andamento · círculo vazio ainda não · ✗ falhou), o que faz em uma linha curta e, dentro do passo, o número do último concluído em letra pequena ("Último: 8 s"). No `c` e no `g` o resultado deste diagnóstico ("Levou 7 s para entrar"…) ocupa o lugar do "Último". Só tem "ok" (selo ao lado do número, limite em texto pequeno; o mesmo formato nos resultados e nas linhas "Último") o que tem limite com fonte: Duração (15 min, `DIAGNOSTICO_MAX_MIN`), Memória (1.600 MB; acima disso sobe o plano; abaixo de 350 MB pode descer, ADR 0004 §3.3) e Dados pessoais ("nenhum" = ok; achado pausa a rodada, RN-VIS-007). Selo: "Na fila" cinza · "Rodando · passo 4 de 6" verde · "Concluído às 11h58 · sem problema" verde · "Concluído às 11h58 · com problema" rosa · "Não roda hoje · tenta amanhã às 06h00" âmbar.
- **Com problema**: o passo que falhou com ✗ e fundo rosa, o texto do código ("A tela da Máxima mudou. Use o Atualizar visitas do programa do PC (BAP Tools) por enquanto.") e "Código para o suporte: TELA_MUDOU · etapa filtros"; os passos seguintes só com "Não chegou"; o passo que falhou não mostra "Último". Jargão trocado: "Espelho" vira "a planilha baixada"; "achados" vira "dados pessoais: nenhum".
- **Botão**: "Rodar diagnóstico" no rodapé do bloco, apagado quando não pode (neutro com contorno, igual aos do Período; sem explicar o que o selo já diz). O "porquê" ao lado só aparece para o que a tela não mostra em outro lugar: "Limite de hoje: 2 de 2" (f), pausa, login recusado. "Retomar" fica à esquerda, só com pausa (como na T-0063).
- **Últimas rodadas**: a linha de diagnóstico usa o selo neutro "Diagnóstico" e o texto "Sem problema" ou "Falhou no passo 3". As linhas de agenda ficam como estão ("Atualizado às 06h01." é texto de produção, fora desta tarefa).

## Os 6 passos (fase do cron -> passo)
login/inicio -> 1 Entrar na Máxima · maxgestao/menu -> 2 Abrir o maxGestão · filtros -> 3 Aplicar filtros · grade/espelho/salvar -> 4 Baixar 1 dia de 2 vendedores (feitos 0 a 2) · filtro -> 5 Conferir dados pessoais · 6 Medir tempo e memória = o `fim`. Hoje o cron não manda `progresso` na fase "filtro"; na implementação passa a mandar (antes de `filtrar_sobras_do_diagnostico`). A falha vai para o passo da fase em `fase` (ex.: MAXIMA_FORA em maxgestao = "Falhou no passo 2").

## Estados que só têm texto (sem PNG)
- **Pausa por DADO_PESSOAL no passo 5**: faixa "Pausado"; Agora "Pausado: o admin retoma antes."; passo 5 com ✗ e a mensagem do código com a frase nova da correção ("no dia 26/11, uma célula que parecia CPF") [SUPOSIÇÃO: usei a redação que veio no recado; a frase exata está na correção, ainda fora do `main` que li]; campo do número do recado e botão "Retomar" na barra do bloco Diagnóstico, junto do "Rodar diagnóstico" (igual à T-0063). Período apagado.
- **Na fila mas não roda agora** (o Agora diz por quê): login recusado hoje ("o site não acessa mais a Máxima hoje; volta amanhã"), fora do horário ("o site trabalha das 06h00 às 21h59") e pausa. O teto de 2 diagnósticos está no `f`.

## "4º de 5 a baixar"
O pedido inclui sábado e domingo; a rodada baixa os dias do pedido ainda não fechados (até 7). O "4º de 5" é a posição de `rodada_ativa.dia` em `rodada_ativa.dias`; o 5 muda conforme o que já fechou (na simulação, 24/11 já estava fechado: 22, 23, 25, 26 e 27/11 a baixar; "26/11 é o 4º").

## Como foi gerado
`python docs/simulacoes/T-0064/montar.py` escreve `proposta.html` (um `<template>` por cenário, blocos repetidos por funções; o `<style>` traz só as classes novas). `python docs/simulacoes/T-0064/gerar.py [cenários]` (de `web/`) sobe o site em pasta temporária, escreve o `estado.json` e o `rodadas.jsonl` fictícios de cada cenário e chama `tirar.js` (Playwright, Chromium, `locale pt-BR`). O `antes` é a tela real. Nos demais, a página real é carregada (menu, barra de cima e o "Acessos à Máxima hoje" da faixa são reais), o `.vz` é trocado pelo template e a "Situação" da faixa recebe o texto novo. Os fragmentos são só o desenho; a implementação os monta no servidor (Jinja).

## Conferência contra a regra 12
- Largura preenchida: todos os blocos ocupam a largura útil; no Diagnóstico, 6 passos em 2 colunas de 3 (PC); no celular, 1 coluna com os passos primeiro. `scrollWidth` = 1366 e 390 nos 8 cenários, sem texto cortado nem elemento fora da tela (conferido por script e abrindo os PNGs de todos os estados em 1366 e 390). Sobra um pouco de ar na linha de passos quando o passo da esquerda é mais alto (ex.: passo 3 com a mensagem de falha no `d`).
- Tamanhos padrão: mesmos cartões (`vz-cx`), fontes, espaçamentos, `selo-*` e `bt-*`; um layout para todos os estados; alvos de toque de 44 px no celular (botões e campos de data).
- Sem redundância: o estado aparece uma vez (selo), o pedido uma vez (Agora), a regra "parados até um diagnóstico sem problema" uma vez, a data do último concluído uma vez, a intro não repete os passos.
- Botões embaixo e juntos: Período e Diagnóstico têm cada um a sua barra no rodapé do bloco, com os botões juntos e o porquê à direita (no celular, botões na largura toda e o porquê embaixo); um só estilo de botão apagado. Não há barra de rodapé de página (a ação fica no bloco), igual hoje.
- 1366 px: página de ~1060 a 1150 px de altura (a tela rola, como hoje com o "Detalhes" aberto).

## O que a implementação vai precisar (não feito)
- CSS novo (em `estilo.css`, prefixo `vz-`): `vz-agora`, `vz-agora-txt`, `vz-prog`, `vz-agora-pe`, `vz-fila`, `vz-datas`, `vz-cab`, `vz-passos`, `vz-ic` (+ `vz-feito`, `vz-andando`, `vz-falhou`), `vz-nr`, `vz-ult`, `vz-erro-txt`, `vz-porque`, `selo-roda`; `selo-cinza` com texto em `--texto` dentro da tela; e `button:disabled` sem `opacity` (fundo `--fundo`, texto `--suave`, contorno `--borda`), que vale para a tela toda (o global de `estilo.css` hoje usa `opacity:.5`). Saem `vz-diag`, `vz-det` e o `max-height` da lista com o "Detalhes" aberto.
- Rota de estado em JSON (ex.: `GET /visitas/estado`, mesma sessão e perfil da tela) com a faixa, o Agora e o Diagnóstico já calculados; a página consulta a cada 20 s **só enquanto há rodada ou diagnóstico que pode rodar e com a aba visível** (`visibilitychange`) e troca os blocos. Sem isso, não consulta.
- Função pura (com teste citando a RN) que traduz `rodada_ativa` + `diagnostico` + `rodadas.jsonl` + `tentativas_hoje` em: vocabulário da faixa e do Agora, passo atual (1 a 6) e estado de cada passo, posição do pedido/agenda (`dias`, `dia`, `feitos`/`total`), % da barra, "porquê não roda agora" e nota do Período.
- `rodar.py`: `progresso` com fase "filtro" antes de `filtrar_sobras_do_diagnostico`.
- `motivo_travado`/`TRAVADO`: hoje só pausa, pedido na fila, login e teto apagam o Período. A simulação o apaga também com rodada em andamento, diagnóstico por rodar e diagnóstico com problema (hoje o pedido novo entra na fila e espera). É mudança de comportamento: ver a pergunta 4.
- `CODIGOS`/`_PC`: "Use o Atualizar visitas do PC" vira "Use o Atualizar visitas do programa do PC (BAP Tools)". O texto de histórico dos diagnósticos ("Sem problema", "Falhou no passo N") sai de função própria; `texto_do_codigo` das outras rodadas não muda.

## Pontos que dependem do Alexandre
1. Limites "ok/ruim" de login, maxGestão, filtros e tempo por vendedor: hoje sem limite documentado. Sem decisão, aparecem só como "Levou N s" / "Último: N s", sem rótulo.
2. Barra do pedido ou da agenda: % = (dias feitos + vendedores do dia ÷ total) ÷ dias a baixar, uma estimativa (o total de vendedores é o do dia atual). Aceita como estimativa, ou só o texto "dia 4 de 5"?
3. O diagnóstico que falha não volta sozinho para a fila: fica "com problema" até alguém clicar de novo; e com o teto de 2 por dia atingido sem "sem problema", agenda e pedidos ficam parados até amanhã (cenário `f`). É isso mesmo?
4. Apagar o Período também enquanto há rodada em andamento, diagnóstico por rodar ou com problema (hoje o pedido entraria na fila e esperaria). Concorda?
5. Clicar em "Rodar diagnóstico" apaga o "sem problema" anterior: agenda e pedido param até o novo passar. A tela só diz isso no estado "na fila"/"com problema"; vale avisar no botão?
6. (Ponto do parecer, N9) No `g` e no `a`, "Rodar diagnóstico" fica ativo/apagado de formas diferentes durante uma rodada: no `g` está ativo (o diagnóstico entra na fila e só roda depois da agenda). Vale um aviso no botão de que rodar de novo apaga o "sem problema" anterior e trava agenda e pedidos até o novo passar? (junto da pergunta 5)
