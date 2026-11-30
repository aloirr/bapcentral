# T-0066 · "Retomar" com o recado lido pelo site (simulação, 1ª rodada; web da main após a T-0064)

Tela `/visitas/atualizar` como admin, pausa `DADO_PESSOAL`, 30/11/2026 13h20 (Manaus), dados fictícios (sem nome, CNPJ, telefone ou e-mail; o "CPF" da frase é só o TIPO que a tela de produção já mostra, nunca um valor). Só simulação (regra 10): nada em `web/app/**`, `nuvem/**`, testes ou `render.yaml`. A implementação vem depois do "aprovado" do Alexandre.

Pedido literal do Alexandre (30/11/2026): "Nao quero ter q colar nada la. Nao consegue fazer por aq". Decisão: "B11 sim".

PNGs (`-1366` = 1366 px de largura; `-390` = 390 px; os dois em página inteira, escala 1):

| Cenário | O que mostra | Botões do rodapé do bloco Diagnóstico |
|---|---|---|
| `a-recado-achado` | achou o recado de retomada: caixa só leitura "Recado que autoriza · R-20261130-131803-alexandre · 30/11 13h18" acima da barra | **Retomar** (ativo) · Rodar diagnóstico (apagado: "Na fila · começa depois do Retomar" já diz o porquê) |
| `b-sem-recado` | nenhum recado de retomada depois do início da pausa (12h31) | Retomar (apagado) · **Ler de novo** · Rodar diagnóstico (apagado) · "Falta o recado do Alexandre com a palavra “retomar”." |
| `c-sem-token` | `BAP_RECADOS_LEITURA_TOKEN` não configurada: **é a tela real de hoje**, sem mudança (campo "Número do recado do Alexandre") | Retomar · Rodar diagnóstico |
| `d-leitura-falhou` | o GitHub não respondeu | Retomar (apagado) · **Ler de novo** · Rodar diagnóstico (apagado) · "Não deu para ler os recados agora." |

## O que muda na tela (e só isso)
- **Só com o token e só na pausa `DADO_PESSOAL`.** As outras pausas (`MAXIMA_SENHA`, `MAXIMA_CONFIRMACAO`, `MAXIMA_CAPTCHA`, `MAXIMA_BLOQUEIO`, `TELA_MUDOU` repetida) **não mudam**: "Retomar" ativo direto, sem recado e sem chamada ao GitHub.
- **Frase da pausa** (a/b/d): o final "o admin retoma aqui com o número do recado do Alexandre." vira "o admin retoma aqui depois." (o mesmo fecho de `_PC_RETOMA`, já usado nas outras pausas), porque não há mais número a digitar e o porquê do botão fica só na barra (sem redundância). No `c` o texto de hoje fica.
- **Campo "Número do recado do Alexandre"** some nos estados a, b e d. No `a` entra a caixa de leitura (verde claro, `.vz-lido`, escopada em `.vz`, borda `--verde-escuro`): rótulo à esquerda, id e hora à direita, a largura toda do bloco.
- **Barra do rodapé**: no `a` é a de hoje; no `b` e no `d` entra o botão neutro **Ler de novo** entre o Retomar e o Rodar diagnóstico, com o porquê em texto curto (`vz-nota`) na própria barra.
- Reaproveitado sem mudança: `vz-*`, `selo-*`, `bt-principal`/`bt-neutro`, `vz-nota`, `vz-barra`, o botão apagado de `.vz button:disabled`. Só 4 regras de CSS novas (`.vz-lido`, o rótulo, o `output` e o `b`).

## Pergunta que deixo ao Alexandre (estado d, e o b junto)
**Como tentar de novo?** Decidi por um botão **"Ler de novo" na barra do rodapé**, nos estados b e d (um toque, sem recarregar a tela toda e sem cair no campo manual). Motivos: (1) no `b` ele é necessário de qualquer jeito: o Alexandre escreve o recado depois de abrir a tela e a tela de 20 s não consulta o GitHub (ver abaixo), então sem o botão ele teria de recarregar a página; (2) o mesmo botão serve ao `d`, sem estado novo; (3) no celular não há F5. Alternativas, se preferir: **só recarregar** (a barra fica com 2 botões; a falha não é guardada em memória, então F5 tenta de novo) ou **cair no campo manual** no `d` (devolve o "colar" que ele não quer e cria um caminho que ignora a conferência). Recomendo o botão. Se o GitHub ficar fora por horas, o "Atualizar visitas" do PC cobre (a frase da pausa já manda usar).

## Conferência da regra 12 (item a item)
- **Largura preenchida, 1366 e 390**: `scrollWidth` = 1366 e 390 nos 8 PNGs; nada cortado nem fora da tela (o script confere `cortados` e `fora`); a caixa do `a` ocupa a largura do bloco (1366: rótulo à esquerda, id à direita; 390: empilhada). Sem coluna vazia nova: a barra e o resto são os de hoje.
- **Tamanhos padrão**: mesma largura útil, mesma grade (`.vz` de 12 px), mesmos cartões, mesma fonte (`--t-corpo` e 13 px das notas) e espaçamentos da tela de hoje.
- **Sem redundância**: a frase da pausa diz o que houve (uma vez); no `a` a caixa diz qual recado vale (a barra não repete); no `b` e no `d` só o porquê do botão apagado, na barra (a caixa não aparece); o "Pausou" do histórico segue sem repetir a frase.
- **Botões só no rodapé do bloco e juntos**: ação principal (Retomar) à esquerda, "Ler de novo" e "Rodar diagnóstico" ao lado, uma barra só; o porquê no fim da mesma barra; nenhum botão no meio do bloco. Nenhum destrutivo.
- **O porquê curto e visível**: `b` "Falta o recado do Alexandre com a palavra “retomar”." (já diz o que escrever: porquê e como em uma linha); `d` "Não deu para ler os recados agora."
- **Alvo de toque no celular**: botões com 44 px de altura (medido: 44 em todos), de largura total no 390.
- **Contraste ≥ 4,5:1**: caixa do `a` texto `--texto` sobre `--verde-claro` 13,3:1; porquê `--suave` sobre branco 5,6:1; botão apagado `--suave` sobre `--fundo` 5,1:1 (já era assim na T-0064); "Ler de novo" 15,3:1.
- **Português do Brasil, horas "13h18"**, datas "30/11", sem nome, CNPJ, telefone ou e-mail.

## Desenho técnico para a implementação (tudo a confirmar)
**Onde o recado fica gravado** (docs/produto/07, `scripts/coord.mjs`): `recados/<destino>/R-AAAAMMDD-HHMMSS-<remetente>.md` (o mesmo recado vai a uma pasta por destino e cc, com o mesmo id e o mesmo conteúdo); cabeçalho em YAML com `id`, `de`, `para`, `tipo`, `criado_em` (Manaus) e a 1ª linha do corpo `# <assunto>`. O formulário de issue gera `...-alexandre.md` (ex.: R-20261130-131803-alexandre, issue #25). Não li nem colei nenhum recado real; só usei o id que o gerente passou.

**Leitura** (módulo novo, função pura de decisão + um cliente HTTP fino; sem regra na tela):
1. `GET https://api.github.com/repos/aloirr/bapcentral-recados/git/trees/main?recursive=1`, 1 chamada. Header `Authorization: Bearer <BAP_RECADOS_LEITURA_TOKEN>` (só no header; nunca em código, log, recado ou tela), `Accept: application/vnd.github+json`, `X-GitHub-Api-Version`. Resposta `truncated: true` = estado d. [a confirmar: `trees/main:recados` com o subcaminho não é garantido pela API; o jeito seguro é o recursivo e filtrar.]
2. Filtra os caminhos `recados/*/R-*-alexandre.md`, tira o id do nome, converte a data do id (Manaus) e guarda só os de data **≥ `pausado.desde`**; agrupa por id (as cópias por destino têm o mesmo blob).
3. Dos mais novos para os mais antigos, busca o conteúdo por **blob** (`GET /git/blobs/{sha}`, que a árvore já informa) e confere `de: alexandre` e "retomar" (sem diferenciar maiúsculas) no assunto ou no texto. O 1º que passar vale. Blob é imutável: guarda o resultado por SHA para não buscar duas vezes. Limite de blobs por leitura: ver o ponto 2 de "Dúvidas".
4. Saída da função: `achado(id, hora)` → estado a; `nenhum` → estado b; erro de rede, HTTP != 200, JSON inesperado, `truncated` ou tempo (4 s por chamada) → estado d (a falha não é guardada em memória). Sem a variável → estado c (campo manual de hoje).
5. **Consumo da API**: no máximo 1 leitura por abertura da tela do admin com pausa `DADO_PESSOAL`, com memória de 60 s (por processo). A atualização de 20 s (`x-requested-with: fetch`) **não chama o GitHub**: renderiza com a última leitura em memória (se nunca leu, lê uma vez). Sem polling. Sem pausa `DADO_PESSOAL` = zero chamadas. "Ler de novo" = `POST /visitas/reler` (admin, csrf), ignora a memória (no máximo 1 a cada 10 s) e volta por 303 para a tela.
6. **`POST /visitas/retomar` (DADO_PESSOAL, com token)**: o servidor **ignora o número que vier no formulário**, lê de novo (da memória se tiver até 60 s) e registra no `pedidos.jsonl` o id que achou (`{retomar, codigo, recado, perfil, em}` como hoje, mais `origem: "lido"`). Sem recado válido → 409 com o mesmo porquê da barra; falha de leitura → 409 "Não deu para ler os recados agora." Sem token = RN-VIS-007 de hoje (`RE_RECADO`, número digitado). A RN-VIS-007 continua valendo: o "Retomar" fica registrado com o id da decisão do Alexandre e volta ao diagnóstico.
7. A tela mostra só o id e a hora do recado; o texto nunca sai do servidor; o log só diz o nome da classe do erro, como hoje.

**Governança e quem faz** (não faço nesta rodada): variável `BAP_RECADOS_LEITURA_TOKEN` no `render.yaml` com `sync: false`, só no serviço web, em PR de governança separado, no fim (o Alexandre cria o token no painel: fine-grained, "Contents: read" só no `aloirr/bapcentral-recados`); contrato `visitas-nuvem` v1.5 (§4.5, linha do `POST /visitas/retomar`: hoje "O site não confere o recado"); texto da RN-VIS-007 e ADR 0004 §6 (engenheiro-software/gerente); testes `test_RN_VIS_007_...` do `testes` com o GitHub simulado (a/b/c/d, recado antes da pausa, recado de outro remetente, id com sufixo, `truncated`).

## Dúvidas e pontos em que o código ou o briefing divergem
1. **"retomar" solto é largo.** O po grava cada decisão do Alexandre como recado `de: alexandre`; um recado depois da pausa que só comente "retomar" (por exemplo esta própria decisão B11) já libera a pausa, e a tela não mostra o texto. Sugiro, **se o Alexandre aceitar**, exigir a frase "retomar as visitas" (ou assunto começando por ela); aí o porquê do `b` vira "Falta o recado do Alexandre: “retomar as visitas”." Desenhei como no briefing ("retomar" no assunto ou no texto).
2. **Limite de 3 candidatos pode errar.** Com vários recados do Alexandre no mesmo dia, o de retomada pode ser o 4º mais novo. Como o blob é imutável e fica em memória, sugiro até 8 candidatos mais novos (1 + 8 chamadas no pior caso; 5.000 por hora de limite autenticado).
3. **O id pode ter sufixo.** `coord.mjs` gera `R-AAAAMMDD-HHMMSS-2-alexandre` quando há dois recados no mesmo segundo; o `RE_RECADO` atual (`^R-\d{8}-\d{6}-alexandre$`) recusa. A leitura e o `RE_RECADO` devem aceitar `(-\d+)?`.
4. **Sem token a mensagem 400 de hoje continua** ("Informe o recado do Alexandre que autoriza..."), e o `c` é a tela real.
5. **Ambiente do teste**: a faixa amarela "Sem dados ainda…" e a lateral que termina antes do fim da página (o menu tem a altura da tela) são do ambiente de simulação e da foto em página inteira, não do desenho. O "26/11" da frase vem do `dias_faltando` da rodada que pausou; o `rodadas.jsonl` real traz o mesmo.
6. Sessão sem acesso ao GitHub dos recados: `node scripts/coord.mjs caixa modulo-web` voltou 403 ("GitHub access to this repository is not enabled for this session"); tratei só o briefing deste pedido. O gerente deve conferir se havia recado aberto para o modulo-web.

## Como foi gerado
`gerar.py` sobe o site do código desta branch (uvicorn em 127.0.0.1:8766, pasta temporária, relógio do site fixado em 30/11/2026 13h20), grava o `estado.json` e o `rodadas.jsonl` fictícios (pedido de 21/11 a 27/11 que pausou no dia 26/11 às 12h31, diagnóstico pedido às 11h50 na fila) e chama `tirar.js` (playwright; admin de teste) com 1366 e 390 px. `c-sem-token` é a tela real; os outros trocam só os pedaços marcados com `data-troca` de `proposta.html` (final da frase da pausa e os slots `diag-recado` e `diag-barra`) e acrescentam o `<style>` da proposta. Uso (de `web/`): `NODE_PATH=/opt/node-tools/node_modules python docs/simulacoes/T-0066/gerar.py [a-recado-achado b-sem-recado c-sem-token d-leitura-falhou]`.
Arquivos: `gerar.py`, `tirar.js`, `proposta.html`, `LEIA.md` e os 8 PNGs. Sem `montar.py`: com 3 fragmentos curtos o `proposta.html` é escrito à mão.
