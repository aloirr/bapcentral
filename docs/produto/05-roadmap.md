# 05 — Roadmap

## Plano até o fim (revisto em 30/11/2026)
> Revisão RM1 (Alexandre, 30/11/2026, ~15h10: "RM1 sim"). Desde 30/11 a prioridade do time é o ERP e o FDV; a BAP Central só avança quando o Alexandre pedir. Por isso as previsões do quadro foram revistas e os marcos abaixo estão **em risco**. Todas as datas são **[estimativa do gerente, 30/11]**.

**Em produção:** web 0.19.x no Render (T-0064, diagnóstico de visitas).

**Decisão do Alexandre, 30/11/2026 (literal):** "esqueça atualizar do pc. nao vai mais ter essa opção."

| Marco | Conteúdo | Previsão | Dependência |
|---|---|---|---|
| T-0066 | Retomar a pausa pelo recado do Alexandre | 30/11 a 01/12 **[estimativa do gerente, 30/11]** | T-0064 em produção |
| T-0037 | Farol de Fretes com edição (faltam #205 web 0.17.0 e #169) | em risco, sem data nova **[estimativa do gerente, 30/11]** | robô novo rodando no PC |
| T-0038 | Parcial BAP, Exportar para o RH e PDF por pessoa | em risco: simulação do quadro (30/11 12h) vencida; sem data nova **[estimativa do gerente, 30/11]** | PRs parados |
| T-0039 | Painel Executivo completo, com filtro por supervisor | em risco: simulação do quadro (01/12 12h) vencida; sem data nova **[estimativa do gerente, 30/11]** | T-0038 |
| T-0060 e T-0048 | Revalidação dos números ("hoje conta") e desconto comercial com 1 casa (PRs #240 a #254 parados) | em risco, sem data nova **[estimativa do gerente, 30/11]** | decisão de retomar |
| T-0040 | Trocar a loja de coleta pela web (só admin) | em risco: previsão do quadro 01/12 18h vencida; sem data nova **[estimativa do gerente, 30/11]** | T-0025 |
| T-0041 e T-0042 | Cadastros do Analista: leitura, depois edição pela web | em risco: previsões do quadro 02/12 e 04/12 vencidas; sem data nova **[estimativa do gerente, 30/11]** | T-0038; "autorizo" do Alexandre por config |
| T-0043 | Página "Dados e robô" | em risco: previsão do quadro 04/12 vencida; sem data nova **[estimativa do gerente, 30/11]** | T-0039 |
| T-0049 | Uma fonte só para a regra do dado pessoal (RN-GER-011) | em risco: previsão do quadro 05/12 vencida; sem data nova **[estimativa do gerente, 30/11]** | T-0043 |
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
