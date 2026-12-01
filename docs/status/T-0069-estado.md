# T-0069 — estado na pausa (01/12/2026, 09h40 Manaus)

Filtro de tempo do Painel Executivo e realizado nos cartões. Simulação aprovada (84315b2), FT1 a FT6 na RN-GER-021. Nenhum PR aberto. Tudo empilhado sobre a T-0039 (#252 contrato, #254 web, #249 robô), que precisa entrar antes.

## Heads no remoto (ordem de PR depois da T-0039)
| # | Dono | Branch | Head | Situação |
|---|---|---|---|---|
| 1 | gerente-projetos | gerente-projetos/T-0069-rn-filtro-tempo | este commit | RN-GER-021 (FT1–FT6), quadro, este estado e os patches |
| 2 | engenheiro-software | engenheiro-software/T-0069-contrato (sobre #252) | acf061d | ADR 0006, contrato §10.14 v2, desenho; avisos do intervalo com nome dos indicadores |
| 3 | modulo-rota | modulo-rota/T-0069-visitas-por-dia | 0800c74 | aprovado pelo revisor-codigo |
| 4 | modulo-farois | modulo-farois/T-0069-nucleo (com merge da rota) | a358fb5 | aprovado no da6012e; a358fb5 = título "projetado" só no mês corrente (falta reteste do revisor-codigo) |
| 5 | engenheiro-dados | engenheiro-dados/T-0069-cache | 9389d73 | só dicionário; VERSAO 27 |
| 6 | modulo-web | modulo-web/T-0069-painel (sobre #254) | 4d25f86 | 845 verdes; FALTA aplicar `T-0069-modulo-web-wip.patch` |
| 7 | modulo-robo | modulo-robo/T-0069-pacote (sobre #249 + núcleo) | 89f5906 | aprovado no eb4a475; medir no PC |
| 8 | testes | testes/T-0069-testes | f6013f1 | 357 verdes; FALTA aplicar `T-0069-testes-wip.patch` |

## Trabalho não commitado (patches nesta pasta)
- `T-0069-modulo-web-wip.patch` (sobre 4d25f86, incompleto, não testado): título do Volume sem "projetado" no mês fechado na fixture (foto 11); aviso `{indicadores} não se somam` / `{indicador} não se soma` (contrato acf061d) com teste; estado com "% Fora de rota" = 0% na fixture do intervalo. Depois: regerar fotos 07 e 11, suíte web da raiz, verificar.
- `T-0069-testes-wip.patch` (sobre f6013f1, incompleto): teste do título "projetado" só no mês corrente (texto no corpo do a358fb5 do núcleo).

## Pareceres
- revisor-codigo: aprovado (sem 🔴/🟡) em rota 0800c74, núcleo da6012e, web d30d1ea, robô eb4a475, testes 3cd0459. Falta reteste em web 4d25f86+patch, núcleo a358fb5, robô 89f5906, contrato acf061d.
- revisor-ux: não aprovado no 4d25f86 só por 2 🟡 (foto 11 "projetado"; aviso sem os nomes) — os dois estão no patch da web.
- design-de-marca: liberado no 988d098 (selo); depois só layout.
- corretor-redundancias: sem achados no b746982. RD-0334 (textos do PC "unidades líquidas…", "no ritmo de hoje") fica aberto no item de backlog do padrão ERP/FDV. Catálogo docs/redundancias e pareceres em docs/marca e docs/revisao não gravados (só leitura nesta sessão).

## Pendências
1. Aplicar os 2 patches, regerar fotos, rodar suítes, reteste revisor-ux e revisor-codigo.
2. Junção com a T-0039: conflito esperado em tests/test_T0013 (testes/T-0039-transicao também mexe); web VERSAO fica 0.18.0 e sobe acima da 0.20.0 do main no merge.
3. Paridade núcleo × web (`tests/test_T0069_paridade.py`) fica pulada até a web entrar no main antes do PR dos testes.
4. Robô: medir no PC o tempo por mês (~120 s na base congelada) e o tamanho real da série; pacote vc_painel 1.017 KB, mês do histórico 499 KB.
5. Produtividade horária (fora de rota, jornada, TMA...) sem série: só a faixa no intervalo.
6. Recados de entrega não enviados: o coord.mjs dá 403 no repositório de recados nesta sessão.
7. `graphify-out/` não está no .gitignore (governança).
