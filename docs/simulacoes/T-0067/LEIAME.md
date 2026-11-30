# T-0067 — Simulação V3 (abas 2 e 3 do Planner)

A V2 foi reprovada pelo Alexandre em 30/11/2026 ("quero algo limpo e visual"). A V3 foi refeita do zero em Tkinter/ttk (`prototipo/v3.py`), em 1366×768, com a fonte Selawik (mesmas medidas da Segoe UI) e dados fictícios.

| PNG | Tela |
|---|---|
| v3_1 | Aba 2 com vendedor selecionado |
| v3_2 | Aba 3 com zona dividida entre 2 vendedores |
| v3_3 | Aba 3 com zona sem vendedor |
| v4_1 / v4_2 / v4_3 | V4 da aba 3 (lista + adicionar/remover): zona dividida, zona sem vendedor, janela "+ Bairro" |
| 00_antes_* | Como é hoje |

- **Os dados não mudam.** A ligação continua em `zona.atendimento = [{vendedor, segmentos}]` e em `pessoa.zonas_supervisor`, e o `planner_nucleo.py` não é tocado. Por isso a rota, a meta e o `bap_dados` continuam iguais.
- **A causa do TST-0002** era a altura do painel da aba 2: no vendedor, a lista de zonas e o botão SALVAR ficavam fora da tela em 1366×768.
