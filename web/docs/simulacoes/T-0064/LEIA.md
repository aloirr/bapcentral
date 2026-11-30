# T-0064 · Diagnóstico das visitas, passo a passo (simulação, web 0.18.1)

Tela `/visitas/atualizar` como admin, 30/11/2026 11h58 (Manaus), dados fictícios (sem nome, CNPJ, telefone ou e-mail). Só simulação (regra 10): nada em `web/app/**`, `nuvem/**` ou testes. A implementação vem depois do "aprovado".

PNGs (`-1366` = 1366 px de largura, página inteira; `-390` = 390 px, página inteira; escala 1):

| Cenário | O que mostra |
|---|---|
| `antes` | a tela de hoje (código desta branch) com o estado reportado: pedido 21/11 a 27/11 rodando (fase grade, dia 26/11, 5 de 10), diagnóstico pendente, "Detalhes do diagnóstico" aberto com o diagnóstico antigo de 27/11 (52 s, 984 MB, login 8 s) |
| `a-na-fila` | o mesmo caso, desenhado: pedido rodando, diagnóstico na fila, último concluído ao lado |
| `b-rodando` | diagnóstico rodando, passo 4 de 6 (vendedor 1 de 2) |
| `c-concluido` | concluído sem problema: o resultado ocupa a largura toda |
| `d-com-problema` | falhou no passo 3 (TELA_MUDOU) |

Nota: a faixa amarela "Sem dados ainda…" e a lateral cortada em 768 px (o menu tem a altura da tela) são do ambiente de teste (sem pacote de dados) e da foto em página inteira; não fazem parte do desenho.

## O que muda
Página (admin), nesta ordem: faixa verde atual (Situação, Acessos) · **Agora** · Período · **Diagnóstico** · Últimas rodadas.
- **Agora** (largura toda) substitui a faixa "Baixando o dia…". Rodada em andamento em 1 linha com a posição (pedido: "dia 26/11 (4º de 5 dias) · vendedor 5 de 10"), barra fina, "Começou às 11h42 · há 16 min" e, no mesmo rodapé, a prova de vida "Atualizada às 11h58 · atualiza sozinha a cada 20 s". Com diagnóstico na fila: "Diagnóstico na fila: começa depois desta rodada." Sem rodada: "Nada rodando agora." (+ "Próxima rodada: …" quando se sabe) e só "Atualizada às 11h58", porque sem rodada nem diagnóstico a tela não se atualiza sozinha.
- **Período**: continua com os botões (apagados quando há pedido) e **uma** frase do porquê. Some o "Pedido na fila: 21/11 a 27/11" duplicado. Quando os botões estão ativos mas o pedido novo vai esperar (diagnóstico rodando ou com problema), uma frase diz isso (b e d).
- **Diagnóstico** (era "Admin", com "Último diagnóstico: pendente" e "Detalhes"): título + selo de estado na mesma linha, 1 frase do que é + custo, os 6 passos (✓ feito · ● em andamento · ○ ainda não · ✗ falhou) cada um com uma linha do que faz, e a barra de botões no rodapé.
  - Selo: "Na fila" · "Rodando · passo N de 6" · "Concluído às 11h58 · sem problema" · "Concluído às 11h58 · com problema".
  - PC: 2 colunas (passos | "Último concluído: 27/11 06h06" com os números). Concluído: os 6 passos viram o resultado, em 2 colunas de 3, sem a coluna do "último". Celular: 1 coluna, passos primeiro.
  - Com problema: o passo que falhou com ✗ e fundo de alerta, o texto de `CODIGOS`/`texto_do_codigo` (TELA_MUDOU), "Agenda e pedidos ficam parados até um diagnóstico dar 'sem problema'." e "Código para o suporte: TELA_MUDOU · etapa filtros"; os passos seguintes em ○ cinza "não chegou". Nesse estado a coluna da direita é "Último sem problema" (o último concluído é o que falhou).
  - Botão: "Rodar diagnóstico" apagado com o porquê ao lado ("Já está na fila", "Rodando agora", "Limite de hoje: 2 de 2"); "Retomar" à esquerda só com pausa (não aparece nos 4 cenários; a pausa é a da T-0063).
- **Últimas rodadas**: a linha de diagnóstico passa a dizer "Diagnóstico sem problema." / "Diagnóstico: falhou no passo 3." (hoje diz "Atualizado às 06h06.", o que engana: o diagnóstico não atualiza nada). Sem repetir o código nem o texto que o bloco Diagnóstico já mostra (mesmo padrão do "Pausou").

## Os 6 passos (fase do cron -> passo)
login/inicio -> 1 Entrar na Máxima · maxgestao/menu -> 2 Abrir o maxGestão · filtros -> 3 Aplicar filtros · grade/espelho/salvar -> 4 Baixar 1 dia de 2 vendedores (feitos 0 a 2) · filtro -> 5 Conferir dados pessoais · 6 Medir tempo e memória = o `fim`. Hoje o cron não manda `progresso` na fase "filtro"; na implementação passa a mandar (antes de `filtrar_sobras_do_diagnostico`).

## Números do resultado e "bom/ruim"
Só tem rótulo o que tem limite com fonte: **Duração** (teto 15 min, `DIAGNOSTICO_MAX_MIN`), **Memória** (ok até 1.600 MB; acima disso sobe o plano; abaixo de 350 MB o plano pode descer; ADR 0004 §3.3) e **Dados pessoais** (0 achados = ok; achado pausa a rodada, RN-VIS-007). Entrar na Máxima, abrir o maxGestão, filtros e tempo por vendedor aparecem só como "Levou N s" com o que são; não há limite documentado e não inventei "ok/ruim". Ficam para o Alexandre decidir (ver abaixo).

## Estados sem PNG (só texto)
- **Na fila, sem rodada**: Agora = "Diagnóstico na fila: começa em até 10 min" (o cron acorda de 10 em 10 min); selo "Na fila"; botão apagado "Já está na fila".
- **Na fila, mas não roda hoje** (o texto de Agora diz por quê): "Diagnóstico na fila, mas não roda agora: o limite de hoje é de 2 diagnósticos." · "…o site não acessa mais a Máxima hoje (login recusado)." · "…fora do horário (o site trabalha das 06h00 às 21h59)." · "…o robô está pausado; o admin retoma antes." (com o "Retomar" na barra). Botão apagado com "Limite de hoje: 2 de 2" no primeiro caso. Com o limite de 2 atingido e sem "sem problema", agenda e pedidos ficam parados até o dia seguinte; a tela deve dizer isso.

## Como foi gerado
`python docs/simulacoes/T-0064/gerar.py [antes a-na-fila b-rodando c-concluido d-com-problema]` (de `web/`): sobe o site em pasta temporária, escreve o `estado.json` e o `rodadas.jsonl` fictícios de cada cenário e chama `tirar.js` (Playwright, Chromium). O `antes` é a tela real; nos demais, a página real é carregada (faixa verde, menu e rodapé reais) e o `.vz` é trocado pelo `<template>` do cenário em `proposta.html`, com o `<style>` das classes novas. Os fragmentos são só o desenho; a implementação os monta no servidor (Jinja).

## Conferência contra a regra 12
- Largura preenchida: Agora, Período, Diagnóstico e Últimas rodadas ocupam a largura útil; no Diagnóstico, 3/5 passos + 2/5 último (PC) e, no concluído, 2 colunas de 3 passos; sem coluna vazia (sobra um pouco de ar sob a coluna "Último" quando os passos têm mensagem, no `d`). `scrollWidth` = 1366 e 390 nos 5 cenários, sem texto cortado nem elemento fora da tela (conferido por script e abrindo cada PNG).
- Tamanhos padrão: mesmos cartões (`vz-cx`), fontes, espaçamentos e `selo-*`/`bt-*` das telas atuais; só o que é novo está em classes novas.
- Sem redundância: a lista de passos serve a todos os estados; a frase de intro foi encurtada para não repetir os passos (diferente do briefing); "Pedido na fila" e "Detalhes do diagnóstico" saem; Agora não repete o passo do diagnóstico (ele está no bloco Diagnóstico); a mensagem de falha e o código aparecem uma vez (no passo), e a linha do histórico só resume.
- Botões embaixo e juntos: Diagnóstico tem uma barra só, no rodapé do bloco ("Rodar diagnóstico" + porquê; "Retomar" à esquerda com pausa). O Período mantém a linha atual (campos + botões, inalterada). Celular: botões na largura toda, porquê embaixo.
- Rodapé fixo da página: esta tela não tem barra de rodapé de página (a ação fica no bloco), igual hoje.
- 1366 px: página inteira ~1000 a 1235 px de altura; a tela rola (hoje também rola com o "Detalhes" aberto).

## O que a implementação vai precisar (não feito)
- CSS novo (em `estilo.css`, prefixo `vz-`): `vz-agora`, `vz-agora-txt`, `vz-prog` (+ `<i>` da barra), `vz-agora-pe`, `vz-fila`, `vz-cab`, `vz-corpo` (+ `vz-so`), `vz-passos` (+ `vz-largo`), `vz-ic` (+ `vz-feito`, `vz-andando`, `vz-falhou`), `vz-nr`, `vz-tag`, `vz-erro-txt`, `vz-res`, `vz-med`, `vz-porque`. Sai `vz-diag`/`vz-det` e o `max-height` da lista quando o "Detalhes" está aberto.
- Rota de estado em JSON (ex.: `GET /visitas/estado`, mesma sessão e perfil da tela) com rodada/diagnóstico/passos já calculados; a página a consulta a cada 20 s **só enquanto há rodada ou diagnóstico na fila e com a aba visível** (`visibilitychange`), troca os blocos Agora e Diagnóstico e atualiza o "Atualizada às". Sem rodada nem fila, não consulta.
- Função pura (com teste citando a RN) que traduz `rodada_ativa` + `diagnostico` + `rodadas.jsonl` em: passo atual (1 a 6), estado de cada passo, posição do pedido (`dias`, `dia`, `feitos`/`total`), % da barra e "por que não roda agora" (teto de 2, login barrado, janela, pausa).
- `rodar.py`: `progresso` com fase "filtro" antes de `filtrar_sobras_do_diagnostico`.
- Textos de `TRAVADO`/`motivo_travado` com a variante "pedido em andamento" × "pedido na fila".

## Pontos que dependem do Alexandre
1. Limites "ok/ruim" para login, maxGestão, filtros e tempo por vendedor (hoje sem limite documentado; mostrados só como "Levou N s").
2. Barra do pedido: % = (dias feitos + vendedores do dia ÷ total) ÷ dias da rodada, uma estimativa (o total de vendedores é o do dia atual). Aceita como "estimativa", ou prefere só "dia 4 de 5"?
3. Linha do histórico de diagnóstico com texto próprio ("Diagnóstico sem problema.") em vez de "Atualizado às…".
4. Frases de espera no Período (b, d) e de "não roda hoje".
5. Clicar em "Rodar diagnóstico" apaga o "sem problema" anterior: agenda e pedido param até o novo passar. Vale avisar isso no próprio botão? (hoje o código já faz; a tela não diz).
6. O diagnóstico que falha não volta sozinho para a fila: fica "com problema" até alguém clicar de novo. É isso mesmo?
