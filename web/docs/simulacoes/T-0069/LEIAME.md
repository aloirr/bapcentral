# T-0069 — Simulação do filtro de tempo e do realizado nos cartões do Painel Executivo

Simulação (regra 10) dos pedidos do Alexandre de 01/12/2026: "adicione o filtro de tempo no painel executivo" e "coloque o realizado do mês atual do filtro nos cartões, pois só tem o projetado". Código de produção só depois do "aprovado".
Dados 100% fictícios. Refazer: `python gerar.py <pasta>` e `node fotografar.mjs <pasta> <pasta>` (deviceScaleFactor 1). O seletor e a linha "Projeção do mês" são aplicados sobre o HTML do protótipo da T-0039 (só para a imagem).

| Arquivo (pc 1366 px / cel 390 px) | Mostra |
|---|---|
| `01-mes-atual-dia-comum` | Mês atual (padrão), 27/11: número principal **Realizado** R$ 1,34 mi e, abaixo, **Projeção do mês** R$ 1,48 mi |
| `02-mes-atual-dia-1` | 01/12, antes da 1ª nota: Realizado R$ 0, aviso de uma linha com saída para novembro fechado |
| `03-mes-anterior-fechado` | Out/26: só Realizado, selo "Fechado · 22 DU", anel real ÷ meta, sem projeção |
| `04-mes-escolhido-jul26` | Jul/26 (mês escolhido): só Realizado, "Fechado · 23 DU", comparativos jun/mai/abr |
| `05-intervalo-seletor-aberto` | Intervalo 15/10 a 27/11 com o seletor aberto: Mês atual, Mês anterior, Mês escolhido (mês e ano), Intervalo de datas; "Aplicar" na barra do próprio bloco |
| `06-produtividade-mes-atual`, `07-produtividade-intervalo` | Aba Produtividade: Visitas com "Proj. do mês (até 26/11)"; médias (por DU, km) sem projeção; última linha esticada |

## Como ficou

- **Seletor único** no cabeçalho verde, ao lado do supervisor e das filiais, no lugar do "Nov/26 | Out/26". No celular, um bloco por linha, largura toda, datas inteiras ("15/10/2026"); o painel do seletor ocupa a largura e traz o botão Aplicar no rodapé dele.
- **Cartão:** valor = Realizado do período; legenda "Realizado"; **"Projeção do mês" só no mês atual** (2ª linha da legenda, mesma altura em todos os cartões). Mês fechado, mês escolhido e intervalo: só o realizado. O mês mora só no seletor e o selo diz "Fechado · N DU" (sem repetir).
- **Anel:** um só. Mês atual = projeção ÷ meta; mês fechado/escolhido = real ÷ meta; intervalo = sem anel (a meta é mensal). O MTD sai: com realizado como número principal, repetiria a mesma informação.
- **Barras por estado:** valor = realizado; % = projeção ÷ meta (mês atual) ou real ÷ meta; no intervalo, só o valor.
- **RN-GER-007:** Faturamento, Positivação, Pedidos: projeção = real ÷ DU passados (com hoje) × DU do mês (19 de 21 DU). Visitas e demais: hoje fora, real ÷ DU fechados × DU do mês, com o período no rótulo ("até 26/11"). Médias (Visitas por DU, Km por cliente, Faturamento por DU) e Markup: sem projeção.
- Comparativos (mês anterior, out, jul benchmark) como estão; no mês escolhido viram os 3 meses antes dele; no intervalo, um só: "per. ant." (mesma duração).

## Decisões para o Alexandre

1. **Dia 1º:** o padrão continua "Mês atual" (mostra R$ 0, com o aviso e o link para novembro) ou vira "Mês anterior" até a 1ª nota do mês? Recomendo: abrir em Mês atual, mas até a 1ª nota abrir em Mês anterior fechado.
2. **Positivação no intervalo:** cliente com líquido > 0 no intervalo inteiro (a simulação usa isto; o cliente conta uma vez). Confirma?
3. **Limite do intervalo:** proponho no máximo 12 meses e nunca depois de hoje (mês escolhido: do primeiro mês do histórico até o atual).
4. **Meta no intervalo:** sem anel e sem % (a meta é mensal). Alternativa: meta proporcional aos DU do intervalo. Qual?
5. **Dia 1º, comparativos:** com realizado R$ 0 os comparativos mostram -100% em tudo; aceitar ou esconder enquanto não houver nota?
6. **Cabeçalho das abas Faturamento/Volume** ("REAL ... projeção do mês"): passa a "REALIZADO" + "PROJEÇÃO DO MÊS" (só mês atual), no mesmo critério.

## Dependências de dado (para o gerente abrir com modulo-robo e engenheiro-software)

- Hoje o pacote traz o **mês atual e o anterior** (§10.14, PRs #249 e #252). **Mês escolhido** pede, por mês de histórico, o mesmo corpo do painel (abas, cartões, painéis, por supervisor), com `fechado` e `montado_em`: quantos meses guardar (proposta: 13) e onde (pasta/cache do contrato).
- **Intervalo de datas** não dá para somar meses prontos: positivação (clientes únicos), ticket, markup e médias não são aditivos. Precisa de uma de duas coisas: (a) série **diária** por indicador no pacote, com a lista de clientes positivados por dia (pesada), ou (b) o servidor chamar o núcleo (`relatorios_nucleo`) sobre a base do dia; hoje a web só lê pacote pronto. O robô/engenheiro decidem; sem isso o intervalo só serve para indicadores aditivos (faturamento, pedidos, volume).
- **Realizado nos cartões:** o contrato precisa mandar, por cartão, `realizado` (valor e texto) separado de `projecao` (valor e rótulo, só no mês atual) e a meta do período; hoje `valor` é a projeção e o realizado só vem no anel MTD. A legenda do cartão (`legenda_do_cartao`, RD-0238) passa a mostrar "Realizado" mesmo sem número.
- **DU:** calendário de feriados do Planner por mês (já usado pelo robô) para cada mês do histórico e para o intervalo.
- Sem dado real nesta simulação: quando faltar histórico, o seletor desliga a opção com o aviso "Histórico ainda não disponível".
