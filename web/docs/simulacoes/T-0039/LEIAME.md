# T-0039 — Simulação do Painel Executivo (supervisor, mês anterior fechado, Exportar Excel)

Simulação (regra 10), **não é para mergear como está**: o código em `web/app/**` deste branch é um protótipo só para gerar as imagens.
Dados 100% fictícios (supervisores "Supervisor Alfa/Beta/Gama", números inventados; regra 6). Como refazer: `python gerar.py <pasta>` e `node fotografar.mjs <pasta> <pasta>`.
Contrato seguido: §10.14 de `.coord/contratos/relatorio.md` (branch `engenheiro-software/T-0039-contrato`).

## O que cada PNG mostra

| Arquivo | Mostra |
|---|---|
| `01-mes-corrente-supervisor-pc/cel` | Mês corrente, aba Faturamento, **Supervisor Beta** escolhido; estado desligado (cinza) |
| `02-mes-anterior-fechado-pc/cel` | **Out/26 fechado**: selo "Mês fechado · Out/26 · 22 DU", sem MTD, sem "proj.", sem "hoje"; aviso "Mês anterior montado às 06h12." |
| `03-rodape-fixo-exportar-excel-pc/cel` | Aba Resultado (BAP inteira) com supervisor: aviso "BAP inteira (o filtro não vale nesta aba)…"; barra do rodapé fixa com **Exportar Excel** |
| `04-ultima-linha-esticada-pc` | 4 cartões: 3 na primeira linha e o 4º ocupando a largura toda (viewport 1366x1250) |
| `05-estado-escolhido-pc` | Estado AM escolhido: o seletor de supervisor continua visível; ver "Problemas conhecidos" |
| `painel_executivo_exemplo.xlsx` | Excel da aba Faturamento, mês corrente, supervisor: folhas Cartões, gráfico, Por filial, Por categoria, Por segmento; 4 linhas de cabeçalho (aba, mês, filtro, data) em cada folha |

## Conferência contra a regra 12 (feita por mim; designer-ux, marca e redundâncias ainda não rodaram)

- **Largura preenchida antes de descer:** 1366 e 390 px sem rolagem lateral (o script falha se passar). Grade de cartões RRM e grade de gráficos/tabelas esticam a última linha (1 sobra = largura toda; 2 sobram = metade cada).
- **Botões embaixo e juntos:** um único botão, "Exportar Excel", ação principal à esquerda, na barra do rodapé fixa da página (no celular, largura toda). Nada de botão solto no topo. Em cima ficam só seletores (mês, supervisor, estado), que são filtros, não ações.
- **Seletores juntos, no lugar dos filtros atuais:** mês (segmentado), supervisor (lista) e estado (segmentado) na mesma faixa verde, à direita; no celular um por linha.
- **Sem redundância:** o rótulo "fechado" aparece só no selo da faixa (o seletor de mês diz só "Out/26"); "BAP" no estado e "Todos os supervisores" são o estado neutro; o aviso das abas da BAP inteira é uma frase só.
- **Marca/tokens:** só variáveis do `estilo.css` (verde da faixa, `--cartao`, `--alvo` 44 px no celular), "BAP AUTOPARTS" no logo.

## Problemas conhecidos

- No estado escolhido (05) os cartões esticam na altura e ficam com o miolo vazio: é o comportamento atual da `.rrm-recorte` no `main` (não mexi nessa regra). Vale a decisão do Alexandre se isso muda junto.
- O supervisor vem pelo índice na URL (`sup=1`), nunca pelo nome (§10.14.4).
- Fixture: gráficos do supervisor em "R$ 4/7/10" são do dado inventado, não do desenho.
- A última linha esticada dos gráficos pressupõe 3 por linha; cartão `graf-larga` ocupa a linha toda.
