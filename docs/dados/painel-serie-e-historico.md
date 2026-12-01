# Dicionário de dados: série diária e histórico do Painel Executivo (T-0069)

- **Dono:** engenheiro-dados · **Data:** 01/12/2026 (Manaus)
- **Origem:** desenho `docs/desenho/T-0069.md` §2.2; contrato `.coord/contratos/relatorio.md` §10.14.10, §10.14.11 e §10.14.13; ADR 0006; RN-GER-021.
- **Resultado da conferência:** nenhum campo novo no cache. `bap_dados.VERSAO` fica **27** e a marca do bloco `tabela` fica **`"t8"`** (sem `"t9"`).

## 1. De onde vem cada campo da série (`relatorios_nucleo.serie_painel`)

| Campo que a série usa | Bloco do cache / fonte | Chave | RN |
|---|---|---|---|
| Data da NF | `tabela` (`ctx.tabela["itens"]`) | `dt_nf` (VND: `DATA_NF` ou `D2_EMISSAO`; DEV: `D2_EMISSAO`) | RN-GER-002 (faturado pela data da NF) |
| Tipo (VND/DEV) | `tabela` | `tipo` | RN-GER-002 (líquido de devolução) |
| Líquido | `tabela` | `valor` (DEV entra negativo pela regra do núcleo) | RN-GER-002, RN-GER-003 |
| Cliente | `tabela` | `cliente` (código de 6; o bloco já tira os CNPJs internos, chave `internos`) | RN-GER-003, RN-GER-004 |
| Conta 000040 | `tabela` | `vend`: o núcleo tira na `serie_painel` (o bloco não filtra) | RN-GER-005 |
| Filial (estado) | `tabela` | `filial` + `ctx.tabela["filiais"]` (filial → UF) | RN-GER-006 |
| Pedido | `tabela` | `pedido` (VND: `D2_PEDIDO` ou `NUM_PEDIDO`) | RN-GER-002 (`pedidos_faturados_ate`) |
| Quantidade e produto | `tabela` | `qtd`, `cod` | — |
| Preço de tabela (desconto) | `tabela` | `p_tab` (× `qtd`; sem ele, `valor`) | — |
| Custo (markup) | `comercial` (`ctx.comercial["custos"]`, P. PEDIDO por filial+produto) + sucata do `kit` | pela função do núcleo `_custo_do_item(ctx, it)`, a mesma do `vc_markup` | — |
| Visitas (cliente, data, supervisor) | fora do cache do `bap_dados`: Espelho da Maxima lido por `visitas_nucleo` (`aderencia_planner`) e os registros do Farol de Visita | — | RN-GER-007 (grupo B) |

O custo **não** precisa ir para o item: ele já está no bloco `comercial`, com assinatura própria (os relatórios de estoque). Levar o custo para o `tabela` duplicaria a regra do `vc_markup`.

## 2. Cache do histórico (M−2 a M−13)

- Não é um bloco do `bap_dados`: é o JSON por mês do robô em `SISTEMA BAP/CACHE_WEB/painel_mes_<AAAA>_<MM>_<hash>.json`, com a chave `(ano, mes, WEB_PAINEL_HIST_MARCA, versao_contrato, hash)` (§10.14.13). Dono: modulo-robo (`bap_automation.py`), marca `WEB_PAINEL_HIST_MARCA = "t0069-1"`.
- Os blocos que o `montar("vc_painel", params={ANO, MÊS})` lê (`tabela`, `comercial`, `executivo`, `meta@AAAA-MM`) seguem com as marcas de hoje; o `meta@AAAA-MM` já separa o mês na assinatura.

## 3. Dado pessoal (regra 6)

- A série sai do núcleo com os códigos do ERP de cliente e pedido (nunca `razao`, CNPJ, nome, telefone ou e-mail) e o robô troca por pseudônimo antes do envio (`pseudonimizar_serie`).
- Nenhum cache do `bap_dados` grava a série; a fixture da série (`tests/fixtures/serie_painel_ficticia.json`, dono testes) é fictícia.
