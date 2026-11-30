# T-0039 — Simulação do Painel Executivo (supervisor, mês anterior fechado, Exportar Excel)

Simulação (regra 10), **aprovada pelo Alexandre** com os ajustes de UX abaixo. O código de `web/app/**` neste branch é protótipo só para gerar as imagens; a implementação vem em outro branch.
Dados 100% fictícios (supervisores "Supervisor Alfa/Beta/Gama", números inventados; regra 6). Refazer: `python gerar.py <pasta>` e `node fotografar.mjs <pasta> <pasta>`.
Contrato: §10.7.6 e §10.14 de `.coord/contratos/relatorio.md` (branch `engenheiro-software/T-0039-contrato`).

## O que cada arquivo mostra

| Arquivo | Mostra |
|---|---|
| `01-mes-corrente-supervisor-pc/cel` | Nov/26, aba Faturamento, **Supervisor Beta**: o seletor de estado **some**; 3 gráficos/tabelas na 1ª linha e a última tabela com a largura toda |
| `02-mes-anterior-fechado-pc/cel` | **Out/26**: carimbo da montagem na faixa ("30/11/2026 06:12", celular "30/11 06:12"; o texto "Mês anterior montado às 06h12." vai no `title`), selo "Fechado · 22 DU", sem MTD, sem "proj.", legenda "real ÷ meta", comparações set/ago/jul; seletor de estado no mesmo lugar |
| `03-rodape-fixo-exportar-excel-pc/cel` | Aba Resultado (BAP inteira) com supervisor: aviso de uma linha "BAP inteira: o filtro não vale nesta aba."; barra do rodapé fixa com **Exportar Excel** |
| `04-ultima-linha-esticada-pc` | Out/26, Produtividade: 4 cartões, 3 na 1ª linha e o 4º com a largura toda |
| `05-estado-escolhido-pc` | Estado AM: lista de supervisor neutra e **desligada**; cartões com a altura do conteúdo (sem miolo vazio) |
| `painel_executivo_exemplo.xlsx` | Aba Faturamento, Nov/26, Supervisor Beta |
| `painel_executivo_exemplo_mes_fechado.xlsx` | Aba Resultado, Out/26 (fechado), estado AM; carimbo = `montado_em` do mês anterior |

Excel: A1 em negrito "BAP AUTOPARTS · Painel Executivo · <Aba>"; "Mês: NOV/2026" ou "OUT/2026 (fechado)" (do `rotulo`); filtro; `Dados do PC de`; pct1 em `0.0"%"`; linha TOTAL em negrito com fundo verde-claro do manual.

## Conferência contra a regra 12 (minha; designer-ux, marca e redundâncias rodam sobre estes arquivos)

- **Largura preenchida antes de descer:** 1366 e 390 px sem rolagem lateral (o script falha se passar). Grades de cartões e de gráficos/tabelas esticam a última linha.
- **Botões embaixo e juntos:** um único botão, "Exportar Excel", ação principal à esquerda, na barra fixa do rodapé (celular: largura toda). Em cima só seletores (filtros).
- **Seletores juntos, na faixa:** mês (Nov/26 | Out/26), supervisor (lista) e estado (BAP/AM/MA/PA); exclusivos nos dois sentidos (supervisor esconde o estado; estado desliga o supervisor). Celular ≤700 px: um grupo por linha, 100% da largura, pílulas `flex:1`, faixa com a altura do conteúdo.
- **Sem redundância:** o mês só aparece no seletor; o selo diz "Fechado · 22 DU"; o aviso das abas da BAP inteira é a constante `AVISO_FILTRO_NAO_VALE`.
- **Marca:** só tokens do `estilo.css`; "BAP AUTOPARTS" no logo e no Excel.

## Notas

- Supervisor vai pelo índice na URL (`sup=1`), nunca pelo nome (§10.14.4).
- Fixture com PNG de estado: Visitas, Positivação e Pedidos sem "R$", barras só AM/MA/PA, números coerentes entre cartão, barras e anéis.
