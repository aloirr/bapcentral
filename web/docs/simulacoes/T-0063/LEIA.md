# T-0063 · Agenda diária sempre ligada (web 0.18.1)

Tela `/visitas/atualizar` como admin, dados fictícios. PNGs: `antes-*` (código de origin/main 61fd939) e `depois-*`; sufixo `-pausa` = com a rodada pausada (Máxima pediu confirmação). `-1366` = viewport 1366x768; `-390` = página inteira em 390 px.

## O que mudou (RN-VIS-009)
- Saem o indicador "Agenda diária Ligada/Desligada" da faixa verde e o botão "Ligar/Desligar a agenda". A rota `POST /visitas/agenda` e o campo `agenda` (estado, `trabalho`, `/saude`) deixam de existir; estado antigo com `"agenda"` é lido e a chave some no próximo gravar.
- Bloco Admin: uma barra de botões só, no rodapé do bloco: "Rodar diagnóstico" e, com pausa, "Retomar" à esquerda (ação principal). O aviso de pausa do topo ficou só informativo (todos os perfis o veem).
- Faixa verde com 2 números (Situação, Acessos à Máxima hoje): as 2 colunas dividem a largura (antes, no celular, sobrava a 3ª coluna vazia).
- Blocos da página usam a largura útil toda (antes: máx. 980 px, com vazio à direita no PC).

## Como foi gerado
`web/docs/simulacoes/T-0063/gerar.py <prefixo>` sobe o site em pasta temporária, cria rodadas fictícias pela API do cron e chama `tirar.js` (Playwright, Chromium, escala 1). Sem nome, CNPJ, telefone ou e-mail.

## Conferência contra a regra 12
- Largura preenchida: faixa, cartões e lista ocupam a largura útil em 1366 e 390 px; sem rolagem lateral (scrollWidth = largura da tela).
- Tamanhos padrão: mesma grade, cartões, fontes e espaçamentos dos demais blocos da tela (nada novo, só a barra do rodapé do Admin).
- Sem redundância: o "Retomar" aparece uma vez só (antes ficava no aviso); a agenda deixou de ser mostrada.
- Botões embaixo e juntos: o bloco Admin tem a barra de botões só, no rodapé, com os botões juntos; o Período (sem mudança nesta tarefa) já tem os seus botões juntos na linha do período; no celular os botões ocupam a largura toda.

## Parecer de UX (2ª rodada)
- `depois-dadopessoal-1366.png` e `depois-dadopessoal-390.png`: pausa por DADO_PESSOAL. O campo do número do recado ocupa a largura toda no celular, com alvo de toque de 44 px; "Rodar diagnóstico" tem a mesma altura do "Retomar". A coluna aparece como "?" porque a simulação não traz o achado da rodada.
- Textos de pausa: MAXIMA_BLOQUEIO e DADO_PESSOAL passam a dizer que o admin retoma aqui (a ação de pausa fica numa constante só, `_PC_RETOMA`).
- Gerar: `python docs/simulacoes/T-0063/gerar.py depois dadopessoal`. Os 4 `depois-*` principais foram regerados; os `antes-*` ficam como estão.
