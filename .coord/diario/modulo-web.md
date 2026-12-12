# Diário — modulo-web

- 2026-11-20 — montagem do time (pacote do Maestro Sistemas)
2026-11-20 — T-0013 — web onda 0 e 1: login com perfis, /saude, POST /api/pacote, telas do Diretor e da Inadimplência, 23 testes, pico de 81 MB; sem deploy
2026-11-20 — T-0013 — escopo reduzido (R-20261120-120939): só Painel · resultado e Painel · produtividade (vc_painel.abas); cartões RRM com anéis SVG e barras por UF; pico 62,8 MB
2026-11-20 — T-0013 — trava do fuso (503), sessão invalidada no servidor e acertos do parecer (CSRF, tipos do pacote, login, CSS, limites)
2026-11-26 — T-0024 / T-0032 — #89: merge do main, 5 faróis do lote 2 no BC3 (menu lateral incluído), simulação PNG; correção mobile do botão Parcial (390 px) levada ao #89 porque o #124 entrou antes
2026-11-26 — T-0035 — pacote por farol na web (0.4.0): rotas por farol e fechar, Indice com LRU 96 MB, /saude com memória, selo Desatualizado
2026-11-27 — T-0045 — web 0.6.0: rotas do cron (concessão, progresso, lote, fim), fila de lotes (edicoes.Fila parametrizada), tetos RN-VIS-008, pausa RN-VIS-005/007, tela Atualizar visitas, /saude.visitas
2026-11-27 — T-0045 — pareceres: empate=nuvem (espelho do núcleo), teto de descompressão 50 MB (413 DESCOMPRESSAO_TETO), diagnóstico na tela, 9 achados de UX, RD-0114 a 0122, simulação v2
2026-11-27 — T-0054 — Farol de Entregas: pós-venda edita (EDITA_LUGAR/pode_editar, perfil na fila), web 0.14.0
2026-11-30 — T-0063 — agenda sempre ligada (RN-VIS-009): sai o campo/rota/botão/indicador da agenda; barra do rodapé do Admin (diagnóstico + Retomar); faixa de 2 números preenchida; web 0.18.1
2026-11-30 — T-0064 — simulação do diagnóstico das visitas passo a passo (PNGs 1366/390 de 5 cenários, proposta.html e LEIA.md em web/docs/simulacoes/T-0064); sem mudança em web/app
2026-11-30 — T-0064 — 2ª rodada da simulação (parecer do revisor-ux): faixa e Agora com o mesmo estado, 6 passos em 2 colunas, 3 cenários novos (e, f, g)
2026-11-30 — T-0064 — 3ª rodada da simulação (parecer do revisor-ux): nota do Período na barra, f com passo falho, botão apagado único, formato único de ok
2026-11-30 — T-0064 — 4ª rodada da simulação (corretor-redundancias): quando no selo, Agora só com o que falta, histórico sem o diagnóstico do bloco, passos sem descrição repetida
2026-11-30 — T-0064 — 5ª rodada da simulação (reteste de UX e redundâncias): selo Rodando, notas do Período, descrição nos 6 passos, f em selo-erro
2026-11-30 — T-0064 — diagnóstico das visitas passo a passo implementado (web 0.19.0): estado_da_tela pura, Agora/Período/Diagnóstico em 6 passos, atualização automática de 20 s, botões do Período apagados com rodada/diagnóstico, testes RN-VIS-010 e PNGs da tela real
2026-11-30 — T-0066 — simulação do Retomar com o recado lido pelo site (a achado, b sem recado, c sem token = tela de hoje, d leitura falhou; botão Ler de novo; desenho técnico no LEIA)
2026-11-30 — T-0066 — 2ª rodada da simulação do Retomar: sem botão Ler de novo (releitura automática de 1 min), nota única na barra, regra do assunto, novo estado e-recado-mudou
2026-11-30 — T-0066 — 3ª rodada da simulação do Retomar: sai o cenário e (recado imutável, sem 409 por recado novo), notas curtas do b e do d, estado f junto ao b, pergunta sobre o 'não retomar' posterior
2026-11-30 — T-0066 — o Retomar da pausa DADO_PESSOAL lê o recado do Alexandre no GitHub (recados.py, token de leitura, estados a/b/c/d, cache de 60 s); sem saída pelo PC nas frases; web 0.20.0; testes novos em test_T0066_retomar_recado.py

- 2026-12-12 — T-0075 — Web 0.28.0. Ações restritas à aba ativa, Faróis em lista conforme o perfil, edição em janela sobre a lista, travas de Orçamento e parâmetros de Campanhas. Simulação local a 1366 e 390 px.
