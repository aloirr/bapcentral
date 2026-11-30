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
- a ajuda do Interior vira uma linha só embaixo da ficha; a Admissão mostra só "DD/MM/AAAA";
- uma barra só, fixa no rodapé: **SALVAR** · Novo cadastro · Replicar · Exportar · Importar … **Excluir** (à direita).

**Aba 3 — zona + quem atende:**
- a lista de zonas ganha a coluna **VENDEDOR** (zona dividida: "VENDEDOR UM +1") e o **filtro por vendedor** (inclui "(sem vendedor)");
- o bloco **Atendimento da zona** fica logo abaixo do código e do nome:
  - a tabela VENDEDOR · SEGMENTOS;
  - o editor: vendedor e os 8 segmentos;
  - barra do bloco: "Aplicar vendedor e segmentos" / "Tirar o vendedor da zona" (só mudam a tela; quem grava é o SALVAR ZONA);
- **Supervisor**:
  - o da equipe vem sozinho e travado ("pela equipe"), como é hoje;
  - só a zona sem vendedor de nenhuma equipe recebe um supervisor escolhido à mão (as antigas "zonas do supervisor"; continua valendo "um supervisor por zona");
- "Limpar (nova zona)" e "Nova zona" faziam a mesma coisa: ficou só **Nova zona**;
- uma barra fixa no rodapé: **SALVAR ZONA** (grava bairros + atendimento + supervisor de uma vez) · Nova zona · Sugerir zona para os bairros em vermelho · clientes nos bairros marcados … **Excluir zona** (à direita).

## Pergunta ao Alexandre
"Cadastrar a zona e o segmento" na aba 3: a recomendação do gerente é **a aba 3 ser o único lugar** para criar e editar a zona e para dizer quem a atende e com quais segmentos. A aba 2 fica só com a pessoa. Na tabela da equipe, as colunas ZONAS e SEGMENTOS saem, porque o filtro por vendedor da aba 3 mostra isso. Se quiser manter uma coluna ZONAS só de leitura na aba 2, é só dizer.

## Pareceres (V1 → V2)
**revisor-ux — aprovado com ressalvas, sem 🔴.** Os 🟡 corrigidos na V2:
- supervisor duplicado (sai a coluna SUPERVISOR);
- listas UF/CIDADE/BAIRRO (UF estreita, BAIRRO mais larga, nota do bloco curta);
- "Pôr o vendedor na zona" vira "Aplicar vendedor e segmentos";
- textos longos da aba 2.

Dois 🟡 ficam para a implementação:
- o aviso de "alterações não salvas" ao trocar de zona;
- nomes cortados em 1366: a tela usa a Segoe UI no PC, e RESPONDE A passa a mostrar dois nomes.

🟢 para outra tarefa: acentos nos rótulos de todas as abas e "Recalcular Planner" no topo das 8 abas.

**corretor-redundancias — com achados; os de tela foram corrigidos na V2:**
- RD-0299 supervisor duplicado;
- RD-0300 ajuda do Atendimento;
- RD-0301 ajuda do Interior;
- RD-0302 ajuda da Admissão;
- RD-0303 instrução da tabela;
- RD-0304 título "Dados da pessoa";
- RD-0305 contagem repetida no rodapé.

Os de código entram na implementação:
- RD-0306 função única do nome curto;
- RD-0307 função única dos combos por cargo;
- RD-0308 "sem vendedor" decidido por `vendedores_da_zona` (já corrigido no protótipo);
- RD-0309 código morto: o trecho de zonas do `salvar_pessoa`; o `exportar_equipe` (colunas ZONAS e SEGMENTOS passam a vir do cfg).

Cuidados que vão ao `testes`:
- o `salvar_pessoa` não pode descartar `zonas_supervisor` nem tirar o vendedor das zonas;
- o `salvar_zona` grava o atendimento e o supervisor, reusando `conflitos_de_atendimento` e `conflitos_de_zona_supervisor`;
- o `nova_zona` limpa o atendimento.

O protótipo (só tela) está em `prototipo/` (patches sobre o `bap_planner.py` do origin/main 88348e9).
