# 05 — Roadmap

## Plano até o fim (atualizado em 06/12/2026, 15h45 Manaus)
> Consolidação pela Diretriz Executiva do Alexandre (06/12/2026): papel `po` encerrado (`#325`), backlog web 100% entregue até a **web `0.26.0`** (`094eb9c`), modernização Tkinter do PC (`T-0068` PC / `T-0047` PC) e escrita automática dos cadastros do Analista (`T-0042`) descartadas.

**No `main` / produção (Render autoDeploy):** web **0.26.0** (`094eb9c`, PRs `#306`–`#325`), reunindo toda a linha de faróis, Painel Executivo, Dados e robô, Cadastros do Analista (leitura), Troca de loja de coleta, Exportar RH / PDFs da Etapa 2 e fonte única RN-GER-011 / RN-VIS-007.

**Decisão do Alexandre, 30/11/2026 (literal):** "esqueça atualizar do pc. nao vai mais ter essa opção."

### Entregues no `main` (30/11 a 06/12/2026)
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
- **T-0068 (web)** (web `0.23.0`, `#306`, 04/12): padronização completa de todas as telas e menus da BAP Central web no padrão ERP/FDV preservando cores e fonte Inter da BAP AUTOPARTS.
- **T-0071** (web `0.24.0`, `#308`, `#309`, 04/12): faixa verde limpa em grade CSS, teto rígido de 5 gráficos nos Resumos (`Dia · Semana · Mês`) e remoção da trava de pausa `DADO_PESSOAL` em Visitas.
- **T-0025 + T-0043** (web `0.25.0`, `#311`–`#317`, 06/12): Farol DDR, Campanhas BAP (com `TOTAL A PAGAR` restrito), Expositores, Parâmetros das campanhas pela web e página `Dados e robô` (`/dados-robo`).
- **T-0038 Etapa 2 + T-0040 + T-0041 + T-0049 + ADR 0007** (web `0.26.0`, `#318`, `#320`–`#325`, 06/12): Exportar RH do Painel Executivo e PDFs sanitizados de Inadimplência/Rota (sem TELEFONE/PII/Maps), troca de loja de coleta pela web (só admin, gravada pelo robô), Cadastros do Analista em leitura pela web, fonte única RN-GER-011 / RN-VIS-007, envio de e-mail por provedor externo (`ADR 0007`) e governança sem `po` (`#325`).

### Marcos em aberto
| Marco | Conteúdo | Previsão | Dependência |
|---|---|---|---|
| T-0044 | Desligar o PC (Tkinter) farol a farol | a partir de 19/12 | cada farol 2 semanas igual no site; "ok" do Alexandre |
| T-0060 (lote 2) | Revalidação opcional de números D1 a D16 (sob demanda) | sob demanda | decisão explícita do Alexandre + simulação antes/depois (regra 10) |

**Fim do projeto:** cada farol igual no site por 2 semanas e o PC desligado (T-0044).

**Pré-requisitos da produção real:** o robô publicando o pacote diário no Render, a conferência número a número de cada farol contra o PC, e o "ok" do Alexandre antes de desligar cada farol no PC.

**Backlog:** [docs/backlog.md](../backlog.md) (zerado em 06/12/2026).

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
