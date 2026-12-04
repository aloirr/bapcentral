# 05 — Roadmap

## Plano até o fim (revisto em 30/11/2026; atualizado em 04/12/2026)
> Revisão RM1 (Alexandre, 30/11/2026, ~15h10: "RM1 sim"). Desde 30/11 a prioridade do time é o ERP e o FDV; a BAP Central só avança quando o Alexandre pedir. Por isso as previsões do quadro foram revistas e os marcos em aberto abaixo seguem **em risco**, sem data nova até priorização.

**Em produção:** web **0.22.0** no Render (T-0069, filtro de tempo, série pseudonimizada e histórico de 13 meses no Painel Executivo; `#293`, `327ba84`). No `main` (`9b28673`): também **T-0048** (`#296`, `#298`) e **CAT-SIM** (`#299`, `#300`).

**Decisão do Alexandre, 30/11/2026 (literal):** "esqueça atualizar do pc. nao vai mais ter essa opção."

### Entregues no `main` após a revisão RM1 (30/11 a 04/12)
- **T-0037** (web `0.15.0`, `#205` e `#169`, 30/11): Farol de Fretes no site com edição "Notas com frete".
- **T-0038 Etapa 1** (web `0.17.1`, `#242`, `#246`, `#247`, `#248`, `#250`, 30/11): Farol de Metas no site com Enviar parcial (modo só Outlook no robô), PDF por pessoa e Exportar para o RH.
- **T-0062** (web `0.18.0`, `#255`, 30/11): Pedidos, Visita e Entregas no site com Enviar parcial e Gerar PDF.
- **T-0050 Parte 2** (`web/app/acesso.py` e `test_T0050_acesso.py`, decisões P1 B e 69 P2/P3/P4 A): liberar faróis além do perfil (só Resumo), Painel na lista e farol novo seguindo o perfil.
- **T-0063** (web `0.18.1`, `#257`, `#258`, `#260`, 30/11): agenda diária das visitas sempre ligada (RN-VIS-009).
- **T-0066** (web `0.20.0`, `#269`–`#276`, 30/11): Retomar da pausa DADO_PESSOAL lê o recado do Alexandre (`BAP_RECADOS_LEITURA_TOKEN` no Render) e remoção de "Atualizar visitas" pelo PC do site.
- **T-0067** (`#275`–`#279`, 30/11): zonas e segmentos do vendedor na aba 3 do Planner (RN-ROT-004).
- **T-0039** (web `0.21.0`, `#241`, `#252`, `#254`, `#249`, `#286`, `#287`, `#289`, 02/12): Painel Executivo no site com supervisor, mês anterior fechado e Exportar Excel.
- **T-0069** (web `0.22.0`, `#282`, `#288`, `#290`–`#294`, 02–03/12): filtro de tempo no Painel Executivo, série diária pseudonimizada e histórico de 13 meses (RN-GER-021, ADR 0006).
- **T-0048** (`#296`, `#298`, 03/12): desconto comercial total do Diretor com 1 casa a partir do número cheio (`15,0%` → `15,1%`, `"D1 sim"`).
- **CAT-SIM** (`#299`, `#300`, 03–04/12): exportação e envio do histórico de compras por CNPJ para o BAP Catálogo (sem preço e sem estoque; aguarda configurar `BAP_CATALOGO_HISTORICO_URL` e `BAP_CATALOGO_CHAVE_INTERNA` no PC do robô).

### Marcos em aberto
| Marco | Conteúdo | Previsão | Dependência |
|---|---|---|---|
| T-0038 Etapa 2 | Exportar para o RH do Painel Executivo e PDF por pessoa de Inadimplência e Rota (`docs/desenho/T-0038.md` §6) | em risco: sem data nova **[estimativa do gerente]** | decisão de retomar |
| T-0060 (lote 2) | Revalidação dos números D1 a D16 (`#253` rascunho; 26 passando + 21 xfail confirmados sobre `9b28673`) | em risco: sem data nova **[estimativa do gerente, 30/11]** | decisão de retomar + simulação antes/depois (regra 10) |
| T-0025 | Farol DDR, Campanhas e Expositores na web; parâmetros de campanhas pela web | em risco: sem data nova **[estimativa do gerente, 30/11]** | decisão de retomar |
| T-0040 | Trocar a loja de coleta pela web (só admin) | em risco: sem data nova **[estimativa do gerente, 30/11]** | T-0025 |
| T-0041 e T-0042 | Cadastros do Analista: leitura, depois edição pela web | em risco: sem data nova **[estimativa do gerente, 30/11]** | "autorizo" do Alexandre por config |
| T-0043 | Página "Dados e robô" | em risco: sem data nova **[estimativa do gerente, 30/11]** | decisão de retomar |
| T-0049 | Uma fonte só para a regra do dado pessoal (RN-GER-011) | em risco: sem data nova **[estimativa do gerente, 30/11]** | T-0043 |
| T-0044 | Desligar o PC farol a farol | a partir de 19/12 **[estimativa do gerente, 30/11]** | cada farol 2 semanas igual no site; "ok" do Alexandre |

**Fim do projeto:** cada farol igual no site por 2 semanas e o PC desligado (T-0044).

**Pré-requisitos da produção real:** o robô publicando o pacote diário no Render, a conferência número a número de cada farol contra o PC, e o "ok" do Alexandre antes de desligar cada farol no PC.

**Fora do plano (backlog):** [docs/backlog.md](../backlog.md), sem data até o Alexandre priorizar.

## Histórico: fases do plano original (20/11/2026)

| Fase | O quê | Tarefas |
|---|---|---|
| 0 | Time na nuvem funcionando (PO, GP, recados, guardiões) | T-0001 |
| 1 | Código nasce no GitHub; produção recebe só pelo `ATUALIZAR_DO_GITHUB.bat` com o "instale" | T-0003, T-0004 |
| 2 | Contrato do relatório e mapa dos módulos | T-0002 |
| 3 | ADR da web; primeira entrega: Painel do Diretor + Inadimplência na web (leitura) | T-0006 |
| 4 | Robô → Render (dados do dia na web) | (a planejar) |
| 5 | Faróis de leitura na web, em ondas; depois as edições (pós-venda, NCC, garantias, autorizações) | (a planejar) |
| 6 | Desligar o Tkinter farol a farol, depois de 2 semanas igual | (a planejar) |
