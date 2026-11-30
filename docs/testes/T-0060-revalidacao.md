# T-0060 lote 2: revalidação de todos os números do Painel do Diretor e do Executivo

Pedido do Alexandre (R-20261127-180253): "revalide todos os numeros". Cada número do Painel do Diretor (`painel_diretor`, `painel_cartoes`, `painel_rrm`) e do Painel Executivo (`vc_painel`, visão executiva) foi conferido contra o farol de origem e contra a regra, com o valor calculado à mão a partir da tabela.

Conferido em 30/11/2026:
- branch `testes/T-0060-revalidacao`, a partir do `origin/main` 9970f15;
- bases congeladas do repositório, NOV/2026, **hoje = 19/11/2026**:
  - 19 DU no mês;
  - 13 DU passados com hoje (lista A);
  - 12 DU fechados até ontem (lista B);
  - restam 6 DU na lista A e 7 na lista B;
- o dia de Manaus da máquina (`rn.hoje_manaus`) fica preso em 19/11 no módulo, como na produção (o D15 mostra o que acontece quando os dois diferem);
- testes em `tests/test_T0060_revalidacao_numeros.py`: **27 passam e 21 são xfail estritos** (`raises=AssertionError`), um por defeito, cada um falhando na asserção do número. A regra de teste e os ajudantes ficam em `tests/regra_T0060.py`; a base de 19/11 é montada uma vez na sessão (`base_19_11`, `tests/conftest.py`), para o lote 1 e o lote 2 (RD-0292).

Aqui só há números agregados da BAP. Os itens injetados usam códigos fictícios (999901...), sem nome, CNPJ ou telefone (regra 6). Nada é gravado em `RELATORIOS/`: o histórico do Diretor vai para a cópia do `tests/conftest.py`, e o `tests/test_suite_nao_grava_base_congelada.py` continua verde.

O que o lote 1 já prova não se repete aqui (`tests/test_T0060_painel_x_pedidos.py`, `tests/test_T0060_cache_meta.py`):
- projeção do faturamento 164.717;
- positivação projetada 66;
- peças do RRM até ontem;
- visitas do Diretor 989 e projeção 1.566;
- parcial de RV no grupo B e no último DU;
- `fechar_atingimentos`.

O desconto 15,0% × 15,1% é a T-0048, com xfail em `tests/test_T0036_analista_robo.py`.

## Legenda
- **A**: hoje conta. Projeção = real ÷ DU passados (com hoje) × DU do mês.
- **B**: até ontem, com o período no rótulo. Projeção = real ÷ DU fechados × DU do mês.
- **—**: sem projeção:
  - razão do mês: markup, desconto e saldo;
  - foto do dia: inadimplência e estoque.
- Teste: nome em `tests/test_T0060_revalidacao_numeros.py`; "lote 1" = `tests/test_T0060_painel_x_pedidos.py`.

## Matriz

### Painel do Diretor: bloco 1 · Resultado do mês

| Cartão | Número | Farol de origem | Lista | Regra / fórmula | Esperado na fixture | Mostrado | Bate? | Teste |
|---|---|---|---|---|---|---|---|---|
| Cabeçalho | dados até · DU | TABELA_BAP | A | última NF ≤ hoje; DU passados com hoje | 19/11 · 13 de 19 | 19/11 · 13 de 19 | ✅ | lote 1 `..._diretor_grupo_A_hoje_e_grupo_B_ontem` |
| Título do bloco 1 | DU | — | A | DU com hoje, como o cabeçalho | · 13 de 19 DU | · 12 de 19 DU | ❌ D11 | `test_RN_GER_007_diretor_titulo_do_bloco_1_com_os_du_do_grupo_A` |
| Faturamento líquido | Realizado | Farol de Pedidos / Metas / Executivo | A | Σ VND − Σ DEV de 01/11 a 19/11, sem 000040 | R$ 112.701 (R$ 113 mil) | R$ 113 mil | ✅ | lote 1 (112.701); o formato e a média/DU: `test_RN_GER_002_diretor_faturamento_valor_e_media_du` |
| Faturamento líquido | Média/DU | — | A | real ÷ 13 | R$ 8.669 (R$ 8,7 mil) | R$ 8,7 mil | ✅ | idem |
| Faturamento líquido | Projeção | — | A | real ÷ 13 × 19 | R$ 164.717 | R$ 165 mil | ✅ | lote 1 |
| Faturamento líquido | GAP meta | Farol de Metas (FAT. META) | A | desafio − real | R$ 1.387.299 (R$ 1,39 mi) | R$ 1,39 mi | ✅ | `test_RN_GER_007_diretor_faturamento_gap_e_ating_projetado` |
| Faturamento líquido | % ating. proj. | Farol de Metas | A | projeção ÷ desafio | 11% | 11% | ✅ | idem |
| Positivação | Realizado | Farol de Metas (POSIT.) | A | clientes com líquido > 0 até 19/11 | 45 | 45 | ✅ | lote 1 |
| Positivação | Média/DU | — | A | 45 ÷ 13 | 3,5 | 3,5 | ✅ | idem |
| Positivação | Projeção | — | A | 45 ÷ 13 × 19 | 66 | 66 | ✅ | lote 1 |
| Positivação | GAP meta | Farol de Metas | A | 163 − 45 | 118 | 118 | ✅ | idem |
| Positivação | % ating. proj. | Farol de Metas | A | 65,8 ÷ 163 | 40% | 40% | ✅ | idem |
| Ticket por cliente | Realizado | — | A | 112.701 ÷ 45 | R$ 2.504 (R$ 2,5 mil) | R$ 2,5 mil | ✅ | `test_RN_GER_002_diretor_ticket_valor_media_mom_e_m3m` |
| Ticket por cliente | Média/DU | — | A | fat/DU ÷ posit./DU | R$ 8,7 mil ÷ 3,5 | igual | ✅ | idem |
| Ticket por cliente | MoM | — | A | ticket ÷ ticket de out (148.970 ÷ 71) − 1 | +19% vs out | +19% vs out | ✅ | idem |
| Ticket por cliente | M3M | — | A | ticket ÷ média dos tickets de ago, set e out − 1 | −23% vs ago–out | −23% vs ago–out | ✅ | idem |
| Markup | Realizado e projeção | Farol de Markup | — | o do farol | 26,9% | 26,9% | ✅ | `test_RN_GER_007_diretor_markup_igual_ao_farol_e_media_du_ate_ontem` |
| Markup | Média/DU | Farol de Markup (Margem) | — | margem × (fat. até ontem ÷ fat. do mês) ÷ 12 | R$ 2,0 mil | R$ 2,0 mil | ✅ | idem |
| Desconto comercial | Realizado | Farol de Saldo | — | % com 1 casa do número cheio | 15,1% | 15,0% | ❌ T-0048 | `tests/test_T0036_analista_robo.py` (xfail) |
| Desconto comercial | Média/DU | Farol de Saldo (R$) | — | R$ 21.036 × fração até ontem ÷ 12 | R$ 1,7 mil | R$ 1,7 mil | ✅ | `test_RN_GER_007_diretor_desconto_media_du_ate_ontem` |

### Painel do Diretor: bloco 2 · Execução no PDV

| Cartão | Número | Farol de origem | Lista | Regra / fórmula | Esperado na fixture | Mostrado | Bate? | Teste |
|---|---|---|---|---|---|---|---|---|
| Visitas · até 18/11 | Realizado e projeção | Farol de Visita | B | Espelho até 18/11; 989 ÷ 12 × 19 | 989 · 1.566 | 989 · 1.566 | ✅ | lote 1 |
| Visitas · até 18/11 | Média/DU | — | B | 989 ÷ 12 | 82,4 | 82,4 | ✅ | `test_RN_GER_007_diretor_visitas_media_gap_e_ating` |
| Visitas · até 18/11 | GAP meta | Farol de Visita (meta 1.620) | B | 1.620 − 989 | 631 | 631 | ✅ | idem |
| Visitas · até 18/11 | % ating. proj. | Farol de Visita | B | 1.566 ÷ 1.620 | 97% | 97% | ✅ | idem |
| % Conversão nos visitados | Realizado | Farol de Visita (Espelho cliente a cliente) | B | convertidos ÷ visitados | 7,8% (8%) | 8% · RRM 7,8% · cartões 8% | ✅ | `test_RN_GER_007_diretor_conversao_e_1a_visita_media_du_ate_ontem` |
| % Conversão nos visitados | Média/DU | — | B | convertidos ÷ 12 | 3,2 | 3,2 | ✅ | idem |
| % 1ª visita | Realizado e média/DU | Farol de Visita | B | 1ª visita ÷ visitados; 1ª visita ÷ 12 | 27% · 11,0 | 27% · 11,0 | ✅ | idem |
| Aderência à rota · até 18/11 | Realizado | Farol de Visita até 18/11 | B | 565 de 1.007 | 56% | 56% | ✅ | `test_RN_GER_007_diretor_aderencia_igual_ao_farol_de_visita_ate_ontem` |
| Aderência à rota · até 18/11 | Média/DU | — | B | 565 ÷ 12 de 1.007 ÷ 12 | 47,1 de 83,9 | 47,1 de 83,9 | ✅ | idem |
| Aderência à rota · até 18/11 | GAP meta | — | B | 90 − 56 | 34,0 p.p. | 34,0 p.p. | ✅ | idem |
| Jornada líquida · até 18/11 | Realizado e % | Farol de Visita | B | média dos dias fechados; ÷ 8h | 7h04 · 88% | 7h04 · 88% | ✅ | `test_RN_GER_007_diretor_jornada_igual_ao_farol_de_visita` |

### Painel do Diretor: blocos 3 e 4 · Carteira, crédito, preço e estoque

| Cartão | Número | Farol de origem | Lista | Regra / fórmula | Esperado na fixture | Mostrado | Bate? | Teste |
|---|---|---|---|---|---|---|---|---|
| Inadimplência | Realizado | Farol de Inadimplência | — | títulos vencidos em aberto (foto) | R$ 375.007 = Σ estados do RRM | R$ 375 mil | ✅ | `test_RN_GER_007_diretor_inadimplencia_foto_do_dia_bate_com_farol_e_ufs` |
| Compram, têm limite e estão em dia | Realizado | Farol de Clientes (BASE_CLIENTE) | A | receita 6m > 0, limite > 0, sem atraso, sem compra líquida no mês | 177 | 177 | ✅ | `test_RN_GER_007_diretor_compraveis_projecao_com_hoje` |
| Compram, têm limite e estão em dia | Projeção e média/DU | — | A | 177 − (já compraram ÷ 13) × 6 | 165 · 2,1 | 165 · 2,1 | ✅ | idem |
| Contas-chave | Realizado e meta | TABELA_BAP | A | ≥ R$ 10 mil de jul a out (29); compraram até 19/11 | 5 de 29 | 5 · meta 29 | ✅ | `test_RN_GER_007_diretor_contas_chave_jul_a_out_e_projecao` |
| Contas-chave | Projeção, GAP e % | — | A | min(29, 5 ÷ 13 × 19); 29 − 5; 7,3 ÷ 29 | 7 · 24 · 25% | 7 · 24 · 25% | ✅ | idem |
| Contas-chave | Meta com 000040 | — | — | sem a conta 000040 | 29 | 30 | ❌ D16a | `test_RN_GER_005_diretor_contas_chave_sem_a_000040` |
| Estoque sem preço de venda | Realizado | ESTOQUE_BAP | — | Σ estoque × P. PEDIDO com preço capital ou interior ≤ 0 | R$ 546.509 | R$ 547 mil | ✅ | `test_RN_GER_007_diretor_estoque_sem_preco_foto_do_dia` |
| Estoque parado | Realizado | Farol de Giro (Curva A parada) | — | foto do dia | R$ 8,86 mi | R$ 8,86 mi | não recalculado (foto do Farol de Giro, fora do "hoje conta") | — |
| Ação de preço | texto | painel_diretor_config.json | — | digitado | — | — | n/a | — |

### Painel em cartões (`painel_cartoes`): visão absoluta e por DU

| Cartão | Número | Farol de origem | Lista | Regra / fórmula | Esperado na fixture | Mostrado | Bate? | Teste |
|---|---|---|---|---|---|---|---|---|
| Subtítulo | data | — | A/B | "até 19/11"; o B com " · até 18/11" no cartão, como o RRM | novembro até 19/11 | novembro até 18/11 | ❌ D12a | `test_RN_GER_007_cartoes_subtitulo_com_a_data_do_grupo_A` |
| Faturamento líquido | valor, ating. e gap | Diretor / Metas | A | real; real ÷ 1,5 mi; proj. ÷ 1,5 mi; 1,5 mi − real | R$ 113 mil · ating. 8% (proj. 11%) · gap R$ 1,39 mi | igual | ✅ | `test_RN_GER_007_cartoes_faturamento_positivacao_pedidos_e_ticket` |
| Faturamento líquido | vs out | — | A | projeção ÷ 148.970 − 1 | +11% | +11% | ✅ | idem |
| Faturamento líquido | regra | — | A | sem "até ontem" | — | "até ontem" | ❌ D12b | `test_RN_GER_007_regra_do_faturamento_nao_diz_ate_ontem` |
| Positivação · Ticket | valor | Diretor | A | 45 · 112.701 ÷ 45 | 45 · R$ 2,5 mil | igual | ✅ | idem |
| Pedidos faturados | valor e projeção | Farol de Pedidos (58 notas) / Executivo | A | (filial, pedido) com líquido > 0; 58 ÷ 13 × 19 | 58 · 85 | 58 · 85 | ✅ | idem |
| Pedidos faturados | + em aberto | Farol de Pedidos / Executivo | A | VEA do mês | 10 pedidos · R$ 12.696 | igual | ✅ | `test_RN_GER_002_pedidos_em_aberto_cartoes_executivo_e_farol_de_pedidos` |
| Faturamento de peças | valor e projeção | TABELA_BAP | B | peças até 18/11; ÷ 12 × 19 | R$ 10.674 · R$ 16.900 | igual | ✅ | `test_RN_GER_007_cartoes_pecas_e_cadastros_ate_ontem` |
| Cadastros com compra | valor e projeção | TABELA_BAP (dtcad) | B | cadastrados em nov que positivaram até 18/11; ÷ 12 × 19 | 5 · 8 | 5 · 8 | ✅ (×4 no Metas: D4) | idem |
| TOP 30 | valor | TABELA_BAP | A | 30 maiores de jul a out (AM, RR, PA, MA) que compraram até 19/11 | 5 de 30 | 5 de 30 | ✅ | `test_RN_GER_007_cartoes_top30_comprou_ate_hoje` |
| Por DU · faturamento | valor e gap | Metas / Executivo (nec./dia) | A | real ÷ 13; (1,5 mi − real) ÷ 6 | R$ 8,7 mil · R$ 231 mil/DU nos 6 DU | igual | ✅ | `test_RN_GER_007_cartoes_por_du_grupo_A_com_hoje_grupo_B_ate_ontem` |
| Por DU · positivação | gap | Metas | A | (163 − 45) ÷ 6 | 19,7/DU | 19,7/DU | ✅ | idem |
| Por DU · pedidos | valor | — | A | 58 ÷ 13 | 4,5 | 4,5 | ✅ | idem |
| Por DU · pedidos | em aberto por DU | — | A | 10 ÷ 13 | 0,8 (÷ 13) | ÷ 12 (com ndp = 6: 1,7) | ❌ D13 | `test_RN_GER_007_pedidos_em_aberto_por_du_usa_os_du_com_hoje` |
| Por DU · visitas | valor e gap | Farol de Visita | B | 989 ÷ 12; (1.620 − 989) ÷ 7 | 82,4 · 90,1/DU nos 7 DU | igual | ✅ | idem |
| Por DU · peças · cadastros | valor | — | B | ÷ 12 | R$ 889 · 0,42 | igual | ✅ | idem (e lote 1) |
| Visitas, conversão, 1ª visita, aderência, jornada, inadimplência | valor | Diretor | B / — | o número do Diretor | = bloco 2 e 3 | igual | ✅ | testes do Diretor |

### RRM (`painel_rrm`): resultado, produtividade e por DU

| Cartão | Número | Farol de origem | Lista | Regra / fórmula | Esperado na fixture | Mostrado | Bate? | Teste |
|---|---|---|---|---|---|---|---|---|
| Subtítulo | data e DU | — | A | até 19/11 (13 de 19 dias úteis) | igual | igual | ✅ | `test_RN_GER_007_rrm_aneis_mtd_grupo_A_e_grupo_B` |
| Faturamento · proj. | estados | TABELA_BAP pela filial da nota | A | real da UF ÷ 13 × 19; Σ UFs = projeção; RR sem nota = R$ 0 | Σ = R$ 164.717 · RR R$ 0 | igual | ✅ | `test_RN_GER_006_rrm_faturamento_por_estado_soma_a_projecao` |
| Faturamento · proj. | MTD | Farol de Metas | A | real ÷ (1,5 mi × 13 ÷ 19) | 10,98% | 10,98% | ✅ | `test_RN_GER_007_rrm_aneis_mtd_grupo_A_e_grupo_B` |
| Faturamento · proj. | ajuda | — | A | sem "até ontem" | — | "até ontem" | ❌ D12b | `test_RN_GER_007_regra_do_faturamento_nao_diz_ate_ontem` |
| Positivação | MTD | Farol de Metas | A | 163 × 13 ÷ 19 | 112 | 112 | ✅ | idem MTD |
| Pedidos · proj. | valor e estados | TABELA_BAP | A | Σ UFs = 58 ÷ 13 × 19 | 85 | 85 | ✅ | `test_RN_GER_006_rrm_pedidos_por_estado_somam_a_projecao` |
| Peças · até 18/11 | MTD | Farol de Metas (PEÇAS META) | B | 600.000 × 12 ÷ 19 | 379 mil | 379 mil | ✅ | idem MTD |
| Cadastros · até 18/11 | valor e MTD | Farol de Metas (CAD. META) | B | 180 × 12 ÷ 19 | 5 · 114 | 5 · 114 | ✅ (×4 no Metas: D4) | idem MTD |
| TOP 30 | valor | painel_cartoes | A | igual aos cartões | 5 de 30 | 5 de 30 | ✅ | `test_RN_GER_007_cartoes_top30_comprou_ate_hoje` |
| Inadimplência | estados | Farol de Inadimplência Por UF | — | Σ UFs = total | R$ 375.007 | igual | ✅ | `test_RN_GER_007_diretor_inadimplencia_foto_do_dia_bate_com_farol_e_ufs` |
| Visitas, conv., 1ª visita, fora de rota, jornada, 1º e último cliente, almoço, TMA, TMD | título | Farol de Visita (Por supervisor) | B | " · até 18/11" no título | sim | sim | ✅ | lote 1 (`du_corridos`) |

### Painel Executivo (`vc_painel`) e visão executiva

| Cartão | Número | Farol de origem | Lista | Regra / fórmula | Esperado na fixture | Mostrado | Bate? | Teste |
|---|---|---|---|---|---|---|---|---|
| Desafio comercial | valor e falta | Farol de Metas | A | 1,5 mi; 1,5 mi − real | R$ 1.500.000 · falta R$ 1.387.299 | igual | ✅ | `test_RN_GER_007_diretor_faturamento_gap_e_ating_projetado` |
| Real · até 19/11 | valor | Farol de Pedidos (Faturado) / Diretor | A | líquido até 19/11 | R$ 112.701 | R$ 112.701 | ✅ | lote 1 (`..._numero_do_diretor_faturamento_bate_com_o_executivo`) |
| Real · até 19/11 | com 000040 | — | A | sem a conta 000040 | R$ 112.701 | R$ 162.701 | ❌ D16b | `test_RN_GER_005_executivo_real_sem_a_000040` |
| Projeção | valor e texto | — | A | real ÷ 13 × 19 | R$ 164.717 | R$ 164.717 | ✅ | lote 1 |
| Projeção | último DU (30/11) | — | A | o mês corre: "no ritmo de hoje" | não "mês fechado" | mês fechado | ❌ D14 | `test_RN_GER_007_executivo_no_ultimo_du_nao_diz_mes_fechado` |
| Ating. projetado | valor e nec./dia | Farol de Metas | A | 164.717 ÷ 1,5 mi; (1,5 mi − real) ÷ 6 | 11% · R$ 231.216/dia | igual | ✅ | `test_RN_GER_007_cartoes_por_du_grupo_A_com_hoje_grupo_B_ate_ontem` |
| Pedidos em aberto | valor, pedidos e atrasados | Farol de Pedidos (Em aberto) | A | VEA | R$ 12.696 · 10 · 3 | igual | ✅ | `test_RN_GER_002_pedidos_em_aberto_cartoes_executivo_e_farol_de_pedidos` |
| Markup · Desconto | valor | Farol de Markup / Saldo | — | o do farol | 26,9% · 15% | 26,9% · 15% | ✅ (15,0 × 15,1: T-0048) | `test_RN_GER_007_diretor_markup_igual_ao_farol_e_media_du_ate_ontem` |
| Faturamento · M3M | valor | TABELA_BAP | A | média do líquido de ago, set e out; projeção ÷ M3M − 1 | R$ 236.982 · −30,5% | igual | ✅ | `test_RN_GER_002_executivo_devolucoes_m3m_e_volume` |
| Faturamento · Devoluções | valor e % | TABELA_BAP | A | Σ DEV; ÷ faturado líquido | R$ 5.552 · 4,9% | igual | ✅ | idem |
| Volume | valor e projeção | TABELA_BAP | A | unidades VND − DEV; ÷ 13 × 19 | 2.497 · 3.649 | igual | ✅ | idem |
| Volume · Projeção | último DU | — | A | "no ritmo de hoje" | não "mês fechado" | mês fechado | ❌ D14 | `test_RN_GER_007_executivo_no_ultimo_du_nao_diz_mes_fechado` |
| Positivação · Positivados | valor | Farol de Metas | A | líquido > 0 | 45 | 45 | ✅ | lote 1 (`..._numero_do_diretor_positivacao_bate_com_o_executivo`) |
| Positivação · M3M | valor | TABELA_BAP | A | média de ago, set e out | 73 | 73 | ✅ | `test_RN_GER_003_executivo_positivacao_m3m_e_placar` |
| Positivação · Meta | falta | Farol de Metas | A | 163 − 45 | falta 118 | falta 117 | ❌ D7 | `test_RN_GER_003_executivo_meta_de_positivacao_falta_igual_ao_metas` |
| Itens por pedido · Pedidos faturados | valor | Farol de Pedidos | A | (filial, pedido) com líquido > 0 | 58 | 58 | ✅ | `test_RN_GER_007_cartoes_faturamento_positivacao_pedidos_e_ticket` |
| Itens por pedido · Ticket por pedido | valor | — | A | líquido ÷ pedidos faturados | R$ 1.943 | R$ 1.943 | ✅ | lote 1 (`test_RN_GER_002_ticket_e_liquido_por_pedido_faturado`) |
| Produtividade · Visitas | valor e projeção | Farol de Visita | B | 989 · até 18/11; 1.566 | 989 · 1.566 | 1.074 · 1.445 | ❌ D1 | `test_RN_GER_007_executivo_visitas_ate_ontem_igual_ao_diretor` |
| Produtividade · Conversão | valor | Diretor (% conv. nos visitados) | B | um número só | 8% (7,8%) | 9% (9,1%) | ❌ D6 | `test_RN_GER_007_executivo_conversao_igual_ao_diretor` |
| Produtividade · Aderência | valor | Farol de Visita até ontem | B | 565 de 1.007 | 56% · até 18/11 | 55% · até 19/11 | ❌ D5 | `test_RN_GER_007_executivo_aderencia_ate_ontem_igual_ao_diretor` |
| Preço · "Faturamento NOV/26" | valor | TABELA_BAP | A | faturado = líquido | R$ 112.701 com "Faturamento", ou o bruto com o rótulo "Venda" (decisão do Alexandre) | R$ 118.254 (bruto) | ❌ D10 | `test_RN_GER_002_executivo_preco_faturamento_e_o_liquido_ou_rotulo_venda` |
| Inadimplência · Em atraso | valor | Farol de Inadimplência | — | foto | R$ 375.007 | igual | ✅ | `test_RN_GER_007_diretor_inadimplencia_foto_do_dia_bate_com_farol_e_ufs` |
| Placar · Meta x Real | valor e impacto | Farol de Metas | A | proj. ÷ desafio; proj. − desafio | 11% · −1.335.283 | igual | ✅ | `test_RN_GER_003_executivo_positivacao_m3m_e_placar` |
| Placar · M3M | valor | — | A | proj. ÷ M3M − 1 | −30,5% | −30,5% | ✅ | `test_RN_GER_002_executivo_devolucoes_m3m_e_volume` |
| Placar · Clientes | valor | — | A | 45; M3M 73 | 45 · M3M 73 | igual | ✅ | `test_RN_GER_003_executivo_positivacao_m3m_e_placar` |
| Placar · Novos e reativados | cad. com compra | Farol de Metas | B | um número só com os cartões | aguarda decisão do Alexandre (5 ou 4 até 18/11) | 4 de 180 | ❌ D4 | `test_RN_GER_007_cadastros_com_compra_um_numero_so` |
| Placar · Visitas | valor | Farol de Metas (acomp) | B | 989 · até 18/11 | 989 | 1.074 | ❌ D1 | `test_RN_GER_007_executivo_visitas_ate_ontem_igual_ao_diretor` |
| Placar · Pedidos em aberto | valor e impacto | Farol de Pedidos | A | VEA | 10 pedidos · R$ 12.696 | igual | ✅ | `test_RN_GER_002_pedidos_em_aberto_cartoes_executivo_e_farol_de_pedidos` |
| Placar · Ticket e IPP | valor | aba Itens por pedido | A | líquido ÷ pedidos faturados | R$ 1.943 | R$ 2.039 (bruto) | ❌ D9 | `test_RN_GER_002_placar_ticket_por_pedido_pelo_liquido` |
| Placar · Devoluções | % | aba Faturamento | A | ÷ faturado líquido | 4,9% | 4,7% | ❌ D8 | `test_RN_GER_002_placar_devolucoes_pct_do_faturado_liquido` |
| Placar · Expositores, Excluídos, Giro, Entregas, Garantias | valor | os faróis de cada um | — | fora do "hoje conta" (não são da lista A nem da B com projeção) | — | — | não revalidado neste lote | — |

### Farol de Metas × Diretor (os números que o Diretor e o RRM leem)

| Cartão | Número | Farol de origem | Lista | Regra / fórmula | Esperado na fixture | Mostrado | Bate? | Teste |
|---|---|---|---|---|---|---|---|---|
| Faturamento · desafio | real, projeção e nec./dia | — | A | 112.701; 164.717; R$ 231.216 | igual | igual | ✅ | `test_RN_GER_007_diretor_faturamento_gap_e_ating_projetado` |
| Positivação | projeção, meta até a data e nec./dia | — | A | 66 (40%); 163,25 × 13 ÷ 19 = 112; (163,25 − 45) ÷ 6 = 19,7 | igual | igual | ✅ | `test_RN_GER_007_metas_positivacao_bate_com_o_diretor` |
| Visitas | real, projeção e nec./dia | Farol de Visita | B | 989 · até 18/11; 1.566; (1.620 − 989) ÷ 7 = 90,1 | 989 · 1.566 · 90,1 | 1.074 · 1.570 · 78,0 | ❌ D2 | `test_RN_GER_007_metas_visitas_ate_ontem` |
| Peças | real, projeção e nec./dia | RRM / cartões | B | 10.674 · até 18/11; 16.900; (600.000 − 10.674) ÷ 7 = 84.189 | igual ao RRM | R$ 11.015 · R$ 16.099 · R$ 98.164 | ❌ D3 | `test_RN_GER_007_metas_pecas_ate_ontem_igual_ao_rrm` |
| Cad. com compra | real | cartões / RRM | B | um número só, até ontem; candidatos até 18/11: 5 (regra dos cartões) ou 4 (regra do Metas) | aguarda decisão do Alexandre | 4 (Metas) × 5 (cartões) | ❌ D4 | `test_RN_GER_007_cadastros_com_compra_um_numero_so` |
| Acomp do Metas | DU restantes | — | A/B | o hoje do contexto (19/11) | 6 e 7 | 0 e 1 (dia da máquina, 30/11) | ❌ D15 | `test_RN_GER_007_acomp_do_metas_usa_o_hoje_do_contexto` |

### RN-GER-005 · conta 000040 (itens fictícios injetados: R$ 50 mil em 10/11, R$ 200 mil em 15/10)

| Onde | Número | Esperado | Mostrado | Bate? | Teste |
|---|---|---|---|---|---|
| Diretor · faturamento e positivação | real · positivados | R$ 112.701 · 45 | igual | ✅ | `test_RN_GER_005_diretor_faturamento_sem_a_000040` |
| Diretor · contas-chave | meta | 29 | 30 | ❌ D16a | `test_RN_GER_005_diretor_contas_chave_sem_a_000040` |
| Executivo · Real | valor | R$ 112.701 | R$ 162.701 | ❌ D16b | `test_RN_GER_005_executivo_real_sem_a_000040` |
| Cartões · peças e itens | valor | R$ 11.015 · 172 | R$ 61.015 · 173 | ❌ D16c | `test_RN_GER_005_cartoes_pecas_e_itens_sem_a_000040` |
| Cartões · pedidos | valor | igual | igual | ✅ | `test_RN_GER_005_cartoes_pedidos_sem_a_000040` |
| TOP 30 (função pura) | lista | sem o cliente da 000040 | com ele | ❌ D16d | `test_RN_GER_005_top30_sem_a_000040` |
| `positivou` (função pura) | cliente só da 000040 | False | True | ❌ D16e | `test_RN_GER_005_positivou_sem_a_000040` |

## Pedidos (Farol de Pedidos × Executivo × Diretor)

Na fixture, **nenhuma divergência em Pedidos**:
- faturado R$ 112.701;
- 58 pedidos faturados (58 notas), projeção 85;
- em aberto: 10 pedidos, R$ 12.696, 3 atrasados;
- ticket por pedido R$ 1.943.

Os números são iguais no Farol de Pedidos, no Executivo, nos cartões e no RRM. Só o placar "Ticket e IPP" da visão executiva usa a venda bruta (D9). O "em aberto por DU" divide pelos DU até ontem (D13), mas na fixture o arredondamento dá o mesmo 0,8.

## Defeitos achados

Cada defeito tem um xfail estrito no teste citado. Quando o dono corrigir, o teste passa a XPASS e falha: tire o `xfail` no mesmo PR da correção.

| # | Defeito | Dono | Arquivo · função | Correção esperada |
|---|---|---|---|---|
| D1 | Visitas no Executivo vão até hoje: aba Produtividade 1.074 (projeção 1.445) e placar 1.074. O Diretor mostra 989. | modulo-farois | `relatorios_nucleo.py` · `farol_visitas` (cartão Visitas); `visao_executiva.py` · `montar` (cartão 5) | Grupo B: 989 com " · até 18/11" e projeção 989 ÷ 12 × 19 = 1.566, a mesma conta do Diretor (`rn.visitas_de_hoje`). |
| D2 | Cartão Visitas do Farol de Metas: real 1.074 (com hoje), projeção 1.570 pela regra A, nec./dia 78,0. | modulo-farois (com modulo-metas) | `relatorios_nucleo.py` · `_cartoes_farol` | Real até ontem (989 · até 18/11), projeção 1.566 e nec./dia (1.620 − 989) ÷ 7 = 90,1. |
| D3 | Cartão Peças do Farol de Metas: R$ 11.015 até hoje, projeção R$ 16.099 (÷ 13), nec./dia R$ 98.164 (÷ 6). | modulo-farois (com modulo-metas) | `relatorios_nucleo.py` · `_cartoes_farol` e `GRUPO_B_FAROL` (sem "PEÇAS") | R$ 10.674 · até 18/11, projeção R$ 16.900 e nec./dia R$ 84.189, iguais ao RRM. |
| D4 | Cadastros com compra com 2 números: 5 nos cartões e no RRM × 4 no Farol de Metas e no placar "Novos e reativados". O RRM compara o 5 com a meta 180 do Metas. **Aguarda decisão do Alexandre** sobre a regra. Os dois candidatos até 18/11 (grupo B): (a) regra dos cartões/RRM: clientes com `dtcad` da TABELA_BAP em 01/11–18/11 e positivados (líquido > 0) até 18/11 = **5**; (b) regra do Metas: clientes com `DATA_CADASTRO` da BASE_CLIENTE em 01/11–18/11 e positivados até 18/11 = **4** (até 19/11 também 4). A diferença é 1 cliente com `dtcad` 04/11 na TABELA_BAP e sem data na BASE_CLIENTE (fora da base). O teste confere só que é um número só. | modulo-metas com modulo-farois | `meta_nucleo.py` (`cadastro_com_compra` por linha da carteira) × `painel_cartoes._da_tabela` e `painel_rrm._da_tabela_uf` | Uma regra só, escolhida pelo Alexandre, até ontem (grupo B, com o período no rótulo). |
| D5 | Aderência no Executivo vai até hoje: 55% (562 de 1.019, "até 19/11"). | modulo-farois | `relatorios_nucleo.py` · `farol_visitas` (cartão Aderência) | Até ontem: 56% (565 de 1.007) · até 18/11, como o Diretor. |
| D6 | Conversão com 2 números: Executivo 9% (% CONV. do Farol de Visita, por vendedor e com hoje: 9,1%) × Diretor e RRM 7,8% (o cliente conta uma vez, até ontem). É o "8,2 × 9%" do R-20261128-002739. | modulo-farois | `relatorios_nucleo.py` · `painel_executivo` (kpi "Conversão") e `farol_visitas` (% CONV.); `painel_diretor.calcular` | Um número só, com a regra do recado 20261109-1100 (a do Diretor) e até ontem [SUPOSIÇÃO: a regra do Diretor é a vigente]. |
| D7 | Executivo, aba Positivação: "falta 117" soma a falta vendedor a vendedor (46 positivados somados × 45 clientes). | modulo-farois | `relatorios_nucleo.py` · `painel_executivo` (`tot_pos` / `kpis_pos`) | Falta = meta − positivados da BAP = 163 − 45 = 118, como o Metas e o Diretor. |
| D8 | Placar "Devoluções" diz 4,7% do faturado (÷ venda bruta). A aba Faturamento diz 4,9%. | modulo-farois | `visao_executiva.py` · `montar` (cartão 12) | Dividir pelo faturado líquido (RN-GER-002): 4,9%. |
| D9 | Placar "Ticket e IPP": R$ 2.039 (venda bruta ÷ pedidos com VND; M3M R$ 3.151). O Executivo mostra R$ 1.943 (M3M R$ 2.821). | modulo-farois | `visao_executiva.py` · `montar` (cartão 10) | Líquido ÷ pedidos faturados (`rn.pedidos_faturados_ate`), igual à aba Itens por pedido. |
| D10 | Aba Preço: "Faturamento NOV/26" é a venda bruta (R$ 118.254). | modulo-farois | `relatorios_nucleo.py` · `farol_preco` | Mostrar o líquido (R$ 112.701) ou trocar o rótulo para "Venda". |
| D11 | Título do bloco 1 do Diretor: "· 12 de 19 DU" (grupo B) ao lado do faturamento, que conta hoje. O cabeçalho diz 13 de 19. | modulo-farois | `painel_diretor.py` · `_du_titulo` | Usar `ndp_a`: "· 13 de 19 DU". Os cartões de markup e desconto do bloco 1 não têm projeção (RN-GER-007) e mantêm o período deles no rótulo. |
| D12a | Subtítulo dos cartões: "novembro até 18/11" para todos. | modulo-farois | `painel_cartoes.py` · `subtitulo` (e `calcular`, que só devolve `dados_ate`) | "novembro até 19/11" (grupo A), e " · até 18/11" nos cartões do grupo B, como o RRM. |
| D12b | A regra do faturamento diz "até ontem" nos cartões e no RRM. | modulo-farois | `painel_cartoes.py` · `calcular` (card "fat"); `painel_rrm.py` · `calcular` (ajuda "fat") | Tirar "até ontem": o real conta hoje. |
| D13 | "+ N pedidos em aberto (x por DU)" divide pelos DU até ontem. | modulo-farois | `painel_cartoes.py` · `calcular` (`du_card("ped")`) | Dividir por `ndp_a` (pedidos são grupo A). |
| D14 | No último DU (30/11), o Executivo diz "mês fechado" na Projeção e no Volume. | modulo-farois | `relatorios_nucleo.py` · `painel_executivo` (kpi Projeção) e aba Volume (`kpis_vol`) | "no ritmo de hoje" enquanto o mês corre; "mês fechado" só depois do último dia, como o Metas (lote 1). |
| D15 | O bloco `meta@` usa o dia da máquina (`hoje_manaus`), não o hoje do contexto. Com o contexto em 19/11 e a máquina em 30/11, o Metas, o Executivo e o Diretor mostram "Desafio até a data R$ 1.500.000" e projeção = real. | engenheiro-dados (com modulo-farois) | `bap_dados.py` · `_bloco_meta` / `carregar`; `relatorios_nucleo.py` · `meta_do_periodo` | Passar o hoje do contexto ao bloco (com marca na assinatura do cache; VERSAO fica em 27). |
| D16a | Contas-chave do Diretor somam jul–out com a conta 000040. | modulo-farois | `painel_diretor.py` · `calcular` (`soma4`) | Filtrar com `rn._conta_valida`. |
| D16b | O Real do Painel Executivo soma a conta 000040. | modulo-farois | `relatorios_nucleo.py` · `painel_executivo` (`no_periodo`); `visao_executiva.py` · `montar` | Filtrar com `rn._conta_valida` (também vendedores, clientes, produtos e ano mês a mês). |
| D16c | Peças e itens dos cartões somam a conta 000040. | modulo-farois | `painel_cartoes.py` · `_da_tabela` | Filtrar com `rn._conta_valida`. |
| D16d | TOP 30 soma a conta 000040. | modulo-farois | `painel_cartoes.py` · `_liquido_por_cliente` | Filtrar com `rn._conta_valida`. |
| D16e | `positivou` conta a venda da 000040. | modulo-farois | `relatorios_nucleo.py` · `positivou` | Filtrar com `rn._conta_valida` no `_liq_cli_mes`. |

Os itens do R-20261128-002739-gerente-projetos ficaram assim:
- "Peças e cadastros do Metas até ontem": D3 e D4.
- "Corte do Espelho (TMA, jornada, 1.074 × 990)": D1, D2 e D5. A jornada (7h04) e o TMA (15:34) do Diretor batem com o Farol de Visita até 18/11.
- "Conversão 8,2 × 9%": D6.
- "DU parcial das visitas": a meta até a data do Farol de Visita (1.037 até 18/11; 1.118 com hoje) e o MTD do RRM (95,4%) usam a meta somada dia a dia desde a admissão. Isso não é 1.620 × 12 ÷ 19. Não é defeito: é a regra de 21/10 (`_cartao_indicador`, `meta_ate`).
- "Cadastros AM": a barra AM do RRM (1 cadastro até 18/11, projeção 1,6) segue a regra "estado da 1ª nota" [SUPOSIÇÃO do RRM]. Cai no D4 (5 × 4, aguarda decisão do Alexandre).
- "RR '—'": sem nota em RR, o RRM mostra R$ 0 (regra de 10/11: "estado sem nota no mês = 0, não em branco"). Sem positivado, o ticket fica em branco. ✅ [SUPOSIÇÃO: o R$ 0 é o esperado].
- "TOP 30": 5 de 30 ✅. A 000040 entra na lista: D16d.
- "Mês fechado do Executivo e da parcial": D14. A parcial no último DU está certa (lote 1).
- "bap_dados com o hoje do contexto": D15.
- "Quem grava `RELATORIOS/painel_diretor_hist.json` na suíte": o `pdr.calcular` com `gravar_hist=True` (padrão) e o `rn.montar("vc_painel")`. Na suíte, o `tests/conftest.py` (sessão) desvia o arquivo para uma cópia temporária, e o `tests/test_suite_nao_grava_base_congelada.py` prova isso ✅. Os testes deste lote também chamam `calcular(..., gravar_hist=False)`.
  - O `smoke_relatorios.py` gravava o arquivo: o `rn.montar("vc_painel")` das seções antes do desvio da linha 1867 (o arquivo mudou numa rodada nesta branch). **Corrigido neste PR:** o smoke desvia `painel_diretor._hist_path` logo depois dos imports para uma cópia temporária, como o `tests/conftest.py`. Na segunda rodada, o sha256 do arquivo não mudou.

## Smokes (um por vez, Python 3.13, sem tkinter neste ambiente)
- `smoke_relatorios.py`: 164 ok. Para no `import tkinter` do `bap_central.py`, antes dos contatos. Falhas, iguais antes e depois da correção do histórico (este PR não toca código de produção):
  - Farol DDR nas 3 áreas (0 cartões);
  - "Farol de Metas: os cartões são os do gerente".
- `smoke_processos.py`: só a falha conhecida [3] ftPedidos (66 diferenças). Também para no `import tkinter`.
- Sem tkinter (nem no `/usr/bin/python3.12`), as telas não rodam aqui, nem com `xvfb-run`.
