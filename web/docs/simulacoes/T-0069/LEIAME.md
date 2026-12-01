# T-0069 — Simulação do filtro de tempo e do realizado nos cartões do Painel Executivo

Simulação (regra 10) dos pedidos do Alexandre de 01/12/2026: "adicione o filtro de tempo no painel executivo" e "coloque o realizado do mês atual do filtro nos cartões, pois só tem o projetado". Código de produção só depois do "aprovado".
Dados 100% fictícios. Refazer: `python gerar.py <pasta>` e `node fotografar.mjs <pasta> <pasta>` (deviceScaleFactor 1). O seletor e a linha "Projeção do mês" são aplicados sobre o HTML do protótipo da T-0039 (só para a imagem).

| Arquivo (pc 1366 px / cel 390 px) | Mostra |
|---|---|
| `01-mes-atual-dia-comum` | Mês atual (padrão), 27/11: número principal **Realizado** R$ 1,34 mi e, abaixo, **Projeção do mês** R$ 1,41 mi |
| `02-mes-atual-dia-1` | 01/12, antes da 1ª nota: só R$ 0, aviso de uma linha com saída para novembro fechado |
| `03-mes-anterior-fechado` | Out/26: só Realizado, selo "Fechado · 22 DU", anel real ÷ meta, sem projeção |
| `04-mes-escolhido-jul26` | Jul/26 (mês escolhido): só Realizado, "Fechado · 23 DU", comparativos jun/mai/abr |
| `05-intervalo-seletor-aberto` | Intervalo 15/10 a 27/11 com o seletor aberto: Mês atual, Mês anterior, Mês escolhido (mês e ano), Intervalo de datas; "Aplicar" na barra do próprio bloco |
| `06-produtividade-mes-atual`, `07-produtividade-intervalo` | Aba Produtividade com o seletor fechado: Visitas com "Proj. do mês (até 26/11)"; médias sem projeção; última linha esticada (no celular, a página inteira) |

## Como ficou (após a revisão de UX, marca e redundâncias)

- **Seletor único** no cabeçalho verde, ao lado do supervisor e das filiais, no lugar do "Nov/26 | Out/26". O rótulo mostra só o período ("Nov/26", "Out/26", "Jul/26", "15/10/26 a 27/11/26"), com a mesma família visual do seletor de supervisores (peso 600, chevron). No painel: linhas e campos de 44 px, linha inteira clicável, datas inteiras no celular, "Aplicar" na barra do rodapé do próprio painel.
- **Cartão:** valor = Realizado do período. "Realizado" e "Projeção do mês" aparecem juntos, só no mês atual (nos cartões com projeção); nos demais casos fica só o número (RD-0238). A legenda das barras ("valor = realizado · % = projeção ÷ meta") sai dos cartões e vai uma vez para o ⓘ do título.
- **Anel:** um só (projeção ÷ meta no mês atual; real ÷ meta no fechado e no mês escolhido; sem anel no intervalo e no dia 1º). O MTD sai.
- **Comparativos do mês atual:** os rótulos são os mesmos do mês fechado ("out", "set", "jul (bench.)") e a faixa tem um layout só. O cálculo é o realizado do mês de comparação até o mesmo DU (MTD × MTD): faturamento, positivação e pedidos no 20º DU (hoje conta); Visitas e Clientes visitados no 19º DU (hoje fora, RN-GER-007). A regra aparece uma vez, no title do ⓘ do título: "Mês atual: comparativo até o mesmo DU (com hoje; visitas e clientes sem hoje)". Médias (por DU, km por cliente) e Markup comparam com o mês fechado. Variação que arredonda para 0% fica em cinza (`--suave`), sem verde nem vermelho. Clientes visitados mostra "até 26/11" uma vez, ao lado do número. Valores distintos na casa mostrada (out 1,35, set 1,32, jul 1,37 mi). Mês fechado, mês escolhido e intervalo ("per. ant." na linha do número, verde/vermelho como os demais) ficam como estavam.
- **Dia 1º (02):** até a 1ª nota, só "R$ 0" (e 0): sem anel, sem comparativos, sem barras, cartões na altura do conteúdo; o aviso aparece uma vez, na área de alertas, com link para novembro fechado.
- **Selos e carimbo:** "Fechado · N DU" (mês fechado e mês escolhido), "32 DU" (intervalo). Mês atual: carimbo 27/11/2026 06:40 e "20 de 21 DU" (hoje conta; o Planner fictício de nov/26 não tem feriado; visitas usam 19 DU fechados, "até 26/11").
- **RN-GER-007:** faturamento, positivação e pedidos: real ÷ DU passados com hoje × DU do mês. Visitas e demais: hoje fora, período no rótulo. Médias e markup: sem projeção.

## Decisões para o Alexandre

1. **Dia 1º:** o padrão continua "Mês atual" (mostra R$ 0, com o aviso e o link para novembro) ou vira "Mês anterior" até a 1ª nota do mês? Recomendo: abrir em Mês atual, mas até a 1ª nota abrir em Mês anterior fechado.
2. **Positivação no intervalo:** cliente com líquido > 0 no intervalo inteiro (a simulação usa isto; o cliente conta uma vez). Confirma?
3. **Limite do intervalo:** proponho no máximo 12 meses e nunca depois de hoje (mês escolhido: do primeiro mês do histórico até o atual).
4. **Meta no intervalo:** sem anel e sem % (a meta é mensal). Alternativa: meta proporcional aos DU do intervalo. Qual?
5. **Cabeçalho das abas Faturamento/Volume** ("REAL ... projeção do mês"): passa a "REALIZADO" + "PROJEÇÃO DO MÊS" (só mês atual), no mesmo critério.
6. **Comparativo do mês atual:** até o mesmo DU (simulado) ou a projeção contra o mês fechado (alternativa)?

## Dependências de dado (para o gerente abrir com modulo-robo e engenheiro-software)

- Hoje o pacote traz o **mês atual e o anterior** (§10.14, PRs #249 e #252). **Mês escolhido** pede, por mês de histórico, o mesmo corpo do painel (abas, cartões, painéis, por supervisor), com `fechado` e `montado_em`: quantos meses guardar (proposta: 13) e onde (pasta/cache do contrato).
- **Intervalo de datas** não dá para somar meses prontos: positivação (clientes únicos), ticket, markup e médias não são aditivos. Precisa de uma de duas coisas: (a) série **diária** por indicador no pacote, com a lista de clientes positivados por dia (pesada), ou (b) o servidor chamar o núcleo (`relatorios_nucleo`) sobre a base do dia; hoje a web só lê pacote pronto. O robô/engenheiro decidem; sem isso o intervalo só serve para indicadores aditivos (faturamento, pedidos, volume).
- **Realizado nos cartões:** o contrato precisa mandar, por cartão, `realizado` (valor e texto) separado de `projecao` (valor e rótulo, só no mês atual) e a meta do período; hoje `valor` é a projeção e o realizado só vem no anel MTD. A legenda do cartão (`legenda_do_cartao`, RD-0238) mostra 'Realizado' só junto da Projeção do mês.
- **DU:** calendário de feriados do Planner por mês (já usado pelo robô) para cada mês do histórico e para o intervalo.
- Sem dado real nesta simulação: quando faltar histórico, o seletor desliga a opção com o aviso "Histórico ainda não disponível".

Nota: o calendário de nov/26 desta simulação é fictício e não tem os feriados de 02/11 e 20/11; com eles o mês teria 19 DU. O Planner real manda.

## Marca (também vale na implementação)

- **MC-g:** o fundo de `.rc-topo` e `.rc-faixa` passa de `--c-e8f0e4` (fora da paleta; o verde do farol dava 4,39:1) para `--ok-claro` (#F0F7EC). Na implementação, a troca é no `estilo.css`.
- **MC-h:** o % da faixa de comparativos tem peso 600, não 700.
