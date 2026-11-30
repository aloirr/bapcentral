# T-0067 — Zonas e segmentos do vendedor na aba "3. Zonas" (simulação)

**Pedido (TST-0002, 30/11/2026):** "Porque o supervisor ve as zonas e o vendedor não? preciso poder cadastrar as zonas aqui."
**Escopo novo (Alexandre, 30/11, ~15h50, literal):** "vamos fazer assim, no cadastro de vendedor e equipe tem so os dados deles. zona e segmento vai para aba zonas, e aqui entra o vendedor também. entao nela eu posso cadastrar a zona e o segmento que o vendedor vai atender. organize e simule para mim como vai ficar. use o corretor de reduncancia e o ux design aqui"

PNGs no tamanho real da tela do PC (1366×768 e 1920×1080), tirados do próprio Planner com o protótipo aplicado. Os dados são fictícios. A fonte é uma substituta do Linux, um pouco mais larga que a Segoe UI do Windows, então no PC sobra um pouco mais de espaço.

## Por que o vendedor "não via" as zonas
O vendedor **já tinha** a lista de zonas no código. Na aba 2, o painel da direita empilhava, nesta ordem: ficha → segmentos → lista de zonas. A lista ficava só com a altura que sobrava. Em 1366×768, no vendedor, não sobrava nada: a lista de zonas, os segmentos e até o botão SALVAR ficavam fora da tela (`00_antes_aba2_vendedor_1366.png`). No supervisor, o quadro de segmentos some, e aí a lista aparecia. Era defeito de layout, não de regra.

## Onde a ligação fica gravada (e por que a rota não muda)
- Vendedor × zona × segmentos: na **própria zona**, `zona.atendimento = [{vendedor, segmentos}]` (`planner_nucleo.definir_atendimento`). Nenhum segmento quer dizer TODOS os que ninguém mais atende ali.
- Zona extra do supervisor: `pessoa.zonas_supervisor`. As zonas "da equipe" saem do `responde_a` dos vendedores.
- Quem lê esses campos: a roteirização (`vendedor_da_zona_para`, `vendedor_do_cliente`), o `meta_nucleo` (resultado do supervisor) e o `bap_dados`.

A T-0067 só muda **a tela onde se edita**. Os campos, as regras de conflito (`conflitos_de_atendimento`: um segmento por vendedor na zona; `conflitos_de_zona_supervisor`: um supervisor por zona) e o `planner_nucleo.py` continuam os mesmos. **O cálculo da rota não muda.**

## Como fica
| PNG | O quê |
|---|---|
| 00_antes_* | Como é hoje (aba 2 com vendedor; aba 3) |
| 01 / 02 / 03 | Aba 2 enxuta: vendedor e supervisor em 1366, vendedor em 1920 |
| 04 / 07 | Aba 3, zona dividida entre 2 vendedores (1366 / 1920) |
| 05 / 08 | Aba 3, zona sem vendedor: supervisor escolhido à mão (1366 / 1920) |
| 06 | Aba 3, filtro "zonas do VENDEDOR UM" |

**Aba 2 — só os dados da pessoa:**
- saem o bloco de zonas e o de segmentos, e as colunas ZONAS e SEGMENTOS da tabela;
- a tabela fica mais estreita e o painel mais alto, com a Admissão à vista;
- a ajuda do Interior sai do meio da ficha e vai para baixo dela;
- uma barra só, fixa no rodapé: **SALVAR** · Novo cadastro · Replicar · Exportar · Importar … **Excluir** (à direita).

**Aba 3 — zona + quem atende:**
- a lista de zonas ganha a coluna **VENDEDOR** (zona dividida: "VENDEDOR UM +1") e o **filtro por vendedor** (inclui "(sem vendedor)");
- o bloco **Atendimento da zona** fica logo abaixo do código e do nome:
  - a tabela VENDEDOR · SUPERVISOR · SEGMENTOS;
  - o editor: vendedor e os 8 segmentos;
  - barra do bloco: "Pôr o vendedor na zona" / "Tirar o vendedor da zona";
- **Supervisor**:
  - o da equipe vem sozinho e travado ("pela equipe"), como é hoje;
  - só a zona sem vendedor de nenhuma equipe recebe um supervisor escolhido à mão (as antigas "zonas do supervisor"; continua valendo "um supervisor por zona");
- "Limpar (nova zona)" e "Nova zona" faziam a mesma coisa: ficou só **Nova zona**;
- uma barra fixa no rodapé: **SALVAR ZONA** (grava bairros + atendimento + supervisor de uma vez) · Nova zona · Sugerir zona para os bairros em vermelho · contagem de bairros e clientes … **Excluir zona** (à direita).

## Pergunta ao Alexandre
"Cadastrar a zona e o segmento" na aba 3: a recomendação do gerente é **a aba 3 ser o único lugar** para criar e editar a zona e para dizer quem a atende e com quais segmentos. A aba 2 fica só com a pessoa. Na tabela da equipe, as colunas ZONAS e SEGMENTOS saem, porque o filtro por vendedor da aba 3 mostra isso. Se quiser manter uma coluna ZONAS só de leitura na aba 2, é só dizer.

## Pareceres
(abaixo)
