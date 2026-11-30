# T-0066 · "Retomar" com o recado lido pelo site (simulação, 3ª rodada; web da main após a T-0064)

Tela `/visitas/atualizar` como admin, pausa `DADO_PESSOAL`, 30/11/2026 13h20 (Manaus), dados fictícios (sem nome, CNPJ, telefone ou e-mail; o "CPF" da frase é só o TIPO que a tela de produção já mostra, nunca um valor). Só simulação (regra 10): nada em `web/app/**`, `nuvem/**`, testes ou `render.yaml`. A implementação vem depois do "aprovado" do Alexandre.

Pedido literal do Alexandre (30/11/2026): "Nao quero ter q colar nada la. Nao consegue fazer por aq". Decisão: "B11 sim".

PNGs (`-1366` = 1366 px de largura; `-390` = 390 px; os dois em página inteira, escala 1). A barra do rodapé do bloco Diagnóstico é sempre **Retomar · Rodar diagnóstico · um porquê só**:

| Cenário | O que mostra | Nota da barra |
|---|---|---|
| `a-recado-achado` | achou o recado de retomada; **Retomar** ativo | "Autorizado pelo recado de 30/11 13h18." |
| `b-sem-recado` | nenhum recado de retomada depois da pausa (inclui "muitos recados depois da pausa"); Retomar apagado | "Falta recado do Alexandre com “retomar as visitas” no assunto, depois da pausa." |
| `c-sem-token` | `BAP_RECADOS_LEITURA_TOKEN` não configurada: **é a tela real de hoje**, sem mudança (campo "Número do recado do Alexandre") | — |
| `d-leitura-falhou` | o GitHub não respondeu (ou um recado não pôde ser lido); Retomar apagado | "Não deu para ler os recados agora." |

Os PNGs de `a` e `c` não mudaram nesta rodada; `b` e `d` foram refeitos. O cenário `e-recado-mudou` **saiu** (ver E1).

## O que mudou nesta 3ª rodada (decisões do gerente, E1 a E5)
- **E1** Sai o cenário `e-recado-mudou` (PNGs, fragmento e a frase "O recado mudou…"). Recado é imutável: o id mostrado continua passando depois que chega outro recado, e o Retomar o aceita e grava esse id, **sem 409 e sem segundo clique**. O 409 só existe para o id que **deixou de passar** (ver "Para a implementação").
- **E2** Nota do `b`: "Falta recado do Alexandre com “retomar as visitas” no assunto, depois da pausa." (sem repetir a data da pausa, que está na faixa de cima, nem "conferido às").
- **E3** Nota do `d`: "Não deu para ler os recados agora." (sem hora e sem "tenta de novo em 1 min": o bloco Agora já diz que a tela atualiza sozinha a cada 20 s).
- **E4** O estado "muitos recados" **se juntou ao `b`**: mesma nota, mesma constante. Se o recado certo puder ser o 9º, vale o `b`; o recado novo com o assunto certo vira o mais novo e é achado. Um estado e um teste a menos.
- **E5** Pergunta nova ao Alexandre e seção técnica renomeada (abaixo).
- Da rodada anterior (mantido): sem botão "Ler de novo"; releitura automática; CSS novo zero; nota única na barra; frase da pausa "o admin retoma aqui quando o Alexandre autorizar." nos estados a, b e d (no `c` o texto de hoje fica).

## O que muda na tela (e só isso)
- **Só com o token e só na pausa `DADO_PESSOAL`.** As outras pausas (`MAXIMA_SENHA`, `MAXIMA_CONFIRMACAO`, `MAXIMA_CAPTCHA`, `MAXIMA_BLOQUEIO`, `TELA_MUDOU` repetida) **não mudam**: "Retomar" ativo direto, sem recado e sem chamada ao GitHub.
- O campo "Número do recado do Alexandre" some nos estados a, b e d. Nada novo na tela além da nota da barra.
- **Barra** = a de hoje (Retomar · Rodar diagnóstico · nota). No `a`, um `<input type="hidden" name="recado" form="f-retomar">` com o id mostrado.
- Reaproveitado sem mudança: `vz-*`, `selo-*`, `bt-principal`/`bt-neutro`, `vz-nota`, `vz-barra`, o botão apagado de `.vz button:disabled`. **Nenhuma regra de CSS nova.**

## Recomendação ao Alexandre
**Releitura automática a cada 1 min** (a mesma atualização de 20 s da tela, que só relê o GitHub quando a leitura guardada passa de 60 s): ele escreve o recado e, em até 1 min, o Retomar acende sozinho. Sem botão novo, sem recarregar. Custo: no máximo 60 leituras por hora com a aba aberta (limite autenticado da API: 5.000 por hora). **Se ele recusar**, a alternativa é um botão na barra com nome que não se confunda com "Baixar de novo" (por exemplo "Conferir recado").

## Perguntas ao Alexandre
1. **Releitura automática a cada 1 min** em vez de botão (recomendação acima). Aceita?
2. **Regra do assunto**: "retomar" e "visitas" e sem "não"/"nunca" (frase sugerida: "Retomar as visitas"). Aceita?
3. **Um "Não retomar as visitas" escrito DEPOIS de um recado que autoriza deve apagar o Retomar?** Pela regra de hoje ele é **ignorado**: o recado que passa continua valendo (o "não retomar" nunca autoriza, mas também não cancela). Recomendo manter assim, porque cancelar exigiria uma 2ª regra de precedência por data; para segurar a retomada ele pode escrever outro recado de pausa pelo canal de sempre. **A confirmar.**
4. **Se o GitHub ficar fora por horas**, a tela fica em `d` (sem cair no campo manual, que é o "colar" que ele não quer); o "Atualizar visitas" do PC cobre e a frase da pausa já manda usar. Aceita?

## Conferência da regra 12 (item a item)
- **Largura preenchida, 1366 e 390**: `scrollWidth` = 1366 e 390 nos PNGs; nada cortado nem fora da tela (o script confere `cortados` e `fora`). Sem bloco novo, logo sem coluna vazia nova; a barra é a de hoje e a nota ocupa o resto da linha (no 390 desce para a linha de baixo, a largura toda).
- **Tamanhos padrão**: mesma largura útil, mesma grade (`.vz` de 12 px), mesmos cartões, mesma fonte (`--t-corpo` e 13 px das notas) e espaçamentos da tela de hoje.
- **Sem redundância**: a frase da pausa diz o que houve e quem retoma (uma vez); a nota da barra é o único porquê do botão; nenhuma data repetida (a da pausa fica só na faixa de cima); o "Pausou" do histórico segue sem repetir a frase.
- **Botões só no rodapé do bloco e juntos**: Retomar (principal, à esquerda) e Rodar diagnóstico numa barra só; o porquê no fim da mesma barra; nenhum botão a mais, nenhum destrutivo.
- **O porquê curto e visível**: uma linha no 1366 e até 2 no 390, sempre dentro da barra.
- **Alvo de toque no celular**: botões com 44 px de altura (medido), largura total no 390.
- **Contraste ≥ 4,5:1**: nota `--suave` sobre branco 5,6:1; botão apagado `--suave` sobre `--fundo` 5,1:1 (já era assim na T-0064).
- **Português do Brasil, horas "13h18"**, datas "30/11", sem nome, CNPJ, telefone ou e-mail.

## Para a implementação (tudo a confirmar)
**Onde o recado fica gravado** (`docs/produto/07-time-e-coordenacao.md`, `scripts/coord.mjs`): `recados/<destino>/R-AAAAMMDD-HHMMSS[-N]-<remetente>.md` (o mesmo recado vai a uma pasta por destino e cc, com o mesmo id e o mesmo conteúdo); cabeçalho em YAML com `id`, `de`, `para`, `tipo`, `criado_em` (Manaus) e a 1ª linha do corpo `# <assunto>`. O formulário de issue gera `...-alexandre.md`. Não li nem colei nenhum recado real; só usei o id que o gerente passou.

**`RE_RECADO`, uma constante só**: `^R-(\d{8})-(\d{6})(?:-\d+)?-alexandre$`, com grupos de data e hora. Usada no filtro de caminhos (nome do arquivo sem `.md`), na validação manual do estado `c` (que hoje usa `^R-\d{8}-\d{6}-alexandre$` e recusa o sufixo) e no registro. A data e a hora vêm dos grupos do próprio id (Manaus) e a hora "30/11 13h18" sai de `dia_hora`/`hhmm_h`; nada de 2ª expressão.

**Conferência do recado, função pura `recado_de_retomada(de, assunto)`**: o remetente é `alexandre` (cabeçalho `de:`) e o **assunto** (a 1ª linha `# ...`), sem maiúsculas nem acentos, tem as palavras `retomar` e `visitas` e **não** tem `nao` nem `nunca` (recusa "Não retomar as visitas"). A palavra solta no texto **não vale**. É a direção segura: um assunto estranho só deixa o botão apagado, nunca libera por engano. Um "não retomar" posterior é ignorado (pergunta 3).

**Leitura** (módulo novo: decisão pura + cliente HTTP fino; sem regra na tela):
1. `GET https://api.github.com/repos/aloirr/bapcentral-recados/git/trees/main?recursive=1`, 1 chamada. Header `Authorization: Bearer <BAP_RECADOS_LEITURA_TOKEN>` (só no header; nunca em código, log, recado ou tela), `Accept: application/vnd.github+json`, `X-GitHub-Api-Version`. `truncated: true` = estado d. [a confirmar: `trees/main:recados` com o subcaminho não é garantido pela API; o jeito seguro é o recursivo e filtrar.]
2. Filtra `recados/*/R-*-alexandre.md` pela `RE_RECADO`, converte a data do id e guarda só os de **data e hora ≥ `pausado.desde`**; agrupa por id (as cópias por destino têm o mesmo blob). Ordena do mais novo para o mais antigo.
3. Busca o conteúdo dos **até 8 mais novos** por blob (`GET /git/blobs/{sha}`, que a árvore já informa), **leitura mínima**: nome do arquivo, `de:` e o assunto; o resto do texto nunca é guardado nem logado. Blob é imutável: o resultado por SHA fica em memória (cada blob é buscado uma vez só). O 1º que passar em `recado_de_retomada` vale. O módulo leva um comentário apontando `docs/produto/07-time-e-coordenacao.md` como fonte do formato.
4. **Estados** (saída da função): `a` achado (id e hora); `b` nenhum dos até 8 passa (inclui "mais de 8 depois da pausa": o certo pode ser o 9º, mas o recado novo com o assunto certo vira o mais novo e é achado; mesma nota e mesma constante); **`d` qualquer falha** (lista: rede, HTTP != 200, JSON, `truncated`, tempo de 4 s por chamada; ou a leitura de **qualquer** candidato antes de um achado) vai para `d`, **nunca** para `b` (a lista certa com um recado ilegível não pode dizer "Falta recado"); sem a variável → `c`.
5. **Consumo da API**: a leitura (inclusive a falha e a hora em que foi feita) fica em memória do processo; a abertura da tela e a atualização automática de 20 s (`x-requested-with: fetch`, só com a aba visível, como na T-0064) **releem só se a guardada tem mais de 60 s**. No máximo 60 leituras por hora por processo, cada uma com 1 chamada da árvore mais os blobs ainda não vistos (limite 5.000 por hora). Só com pausa `DADO_PESSOAL` e token; sem pausa ou sem aba aberta, zero chamadas.
6. **`POST /visitas/retomar` (DADO_PESSOAL, com token) (E1)**: o formulário manda o `recado` que a tela mostrou. O servidor **não depende da janela dos 8**: confere o id **direto pelo arquivo dele**, achando o caminho `recados/*/<id>.md` na árvore (da memória se tiver até 60 s), lendo o blob e aplicando a mesma conferência (`RE_RECADO`, `de: alexandre`, assunto de retomada, data e hora do id ≥ `pausado.desde`). Como recado é imutável, **chegar outro recado depois não invalida o mostrado**: o Retomar o aceita e grava no `pedidos.jsonl` o id mostrado (`{retomar, codigo, recado, perfil, em}` como hoje, mais `origem: "lido"`), sem 409 e sem 2º clique. O **409 só existe para o id que deixou de passar**: há uma pausa nova mais recente que o recado, ou o recado saiu do repositório. Nesse caso a resposta é a frase do `b` (a mesma constante, sem texto de erro novo) e a tela volta ao estado `b` (sem PNG). Falha de leitura no POST → 409 com a frase do `d`. Sem token = RN-VIS-007 de hoje (número digitado). A RN-VIS-007 continua valendo: o "Retomar" fica registrado com o id da decisão do Alexandre e volta ao diagnóstico.
7. **Constantes**, ao lado de `TRAVADO` e de `_RETOMA` em `web/app/visitas.py`: as frases do recado (`Autorizado pelo recado de {quando}.`, a do `b` e a do `d`) e o fecho "o admin retoma aqui quando o Alexandre autorizar" (no padrão de `_PC_RETOMA`; o `DADO_PESSOAL` escolhe por haver ou não o token). A mesma constante vai na nota da barra e no 409 do `retomar`. Na barra **só um** porquê: o do recado vem na frente do `DIAG_TESTES`/`DIAG_AVISO`.
8. **Atualização de 20 s**: o slot `diag-recado` tem `data-vz-digitavel`, e a atualização só liga/desliga o que o usuário pode estar digitando. Com token, o slot fica vazio e o id vai no input escondido **dentro de `diag-barra`** (que a atualização troca por inteiro), para que o id enviado seja sempre o da nota; se o input ficar no slot, tirar o `data-vz-digitavel` quando houver token.
9. A tela mostra só a data e a hora do recado; o assunto e o texto nunca saem do servidor; o log só diz o nome da classe do erro, como hoje.

**Testes previstos** (`testes`, `test_RN_VIS_007_...`, GitHub simulado): assunto "Retomar as visitas" e variantes (maiúsculas, acento, "Visitas: retomar") valem; "Não retomar as visitas", "Nunca retomar as visitas", "Retomar a T-0064" (sem "visitas"), "Visitas: decisão B11" (sem "retomar") e "retomar" só no texto **não** valem; `de` diferente de `alexandre` não vale; recado antes de `pausado.desde` não vale, e no mesmo instante vale; id com sufixo `-2-` vale (e no `c` a validação manual também); **falha de um recado ou da lista = `d`, nunca `b`**; `truncated` = `d`; cache de 60 s (2 leituras na mesma janela = 1 chamada) e a falha também guardada; **8 recados novos depois do id mostrado e o Retomar continua aceito**; `POST /visitas/retomar` com id válido grava o id mostrado; com id que deixou de passar (pausa mais nova ou arquivo removido) = 409 com a frase do `b` e `pedidos.jsonl` sem linha nova; **paridade**: um recado montado no formato do `coord.mjs` (cabeçalho YAML + `# assunto`) é lido pelo parser; as outras pausas não chamam o GitHub; nenhum token em log ou resposta.

**Governança e quem faz** (não faço nesta rodada): a regra muda em três lugares, cada um com o seu dono: **RN-VIS-007** (gerente: "com o token de leitura o site acha e confere o recado; sem ele o admin informa o número"), **contrato visitas-nuvem v1.5 §4.5** (engenheiro-software: só o como, citando a RN; hoje a linha do `POST /visitas/retomar` diz "O site não confere o recado") e **uma nota datada na ADR 0004 §6**. O Alexandre cria o token no painel do Render (fine-grained, "Contents: read" só no `aloirr/bapcentral-recados`); ver "Implementado" abaixo sobre o `render.yaml`.

## Pontos do ambiente
- A faixa amarela "Sem dados ainda…" e a lateral que termina antes do fim da página (o menu tem a altura da tela) são do ambiente de simulação e da foto em página inteira, não do desenho. O "26/11" da frase vem do `dias_faltando` da rodada que pausou; o `rodadas.jsonl` real traz o mesmo.
- Sessão sem acesso ao GitHub dos recados: `node scripts/coord.mjs caixa modulo-web` volta 403 também nesta rodada; o gerente deve conferir se há recado aberto para o modulo-web.

## Como foi gerado
`gerar.py` sobe o site do código desta branch (uvicorn em 127.0.0.1:8766, pasta temporária, relógio do site fixado em 30/11/2026 13h20), grava o `estado.json` e o `rodadas.jsonl` fictícios (pedido de 21/11 a 27/11 que pausou no dia 26/11 às 12h31, diagnóstico pedido às 11h50 na fila) e chama `tirar.js` (playwright; admin de teste) com 1366 e 390 px. `c-sem-token` é a tela real; os outros trocam só os pedaços marcados com `data-troca` de `proposta.html` (final da frase da pausa e os slots `diag-recado` e `diag-barra`). Uso (de `web/`): `NODE_PATH=/opt/node-tools/node_modules python docs/simulacoes/T-0066/gerar.py [a-recado-achado b-sem-recado c-sem-token d-leitura-falhou]`.
Arquivos: `gerar.py`, `tirar.js`, `proposta.html`, `LEIA.md` e os 8 PNGs. Sem `montar.py`: com 3 fragmentos curtos o `proposta.html` é escrito à mão.

## Implementado (30/11/2026, `web` 0.20.0)
Simulação aprovada pelo Alexandre (30/11/2026): "SIM-T0066 aprovado / T1 sim / T2 sim / T3 sim / T4 sim". **As perguntas 1 a 4 acima estão respondidas "sim"**, com um ajuste na 4: o "Atualizar visitas" do PC deixou de ser saída (ver a frase literal abaixo); o `d` não cita o PC.

**Frase literal do Alexandre sobre o PC (30/11/2026):** "esqueça atualizar do pc. nao vai mais ter essa opção." O "Atualizar visitas" do PC deixa de existir como opção para o usuário: o site não manda mais usá-lo, em nenhuma frase. O código do PC (`atualizar_do_github`, robô local, `visitas_maxima`, `bap_automation`) não foi tocado: é outra decisão. Ficam as menções ao PC como arquitetura (o robô do PC que importa os lotes, `fechados_pc`, as rotas `/api/visitas/lotes`, o bloco "Esperando o PC importar").

A variável `BAP_RECADOS_LEITURA_TOKEN` não entra no `render.yaml`; o Alexandre a cria direto no painel do Render.

**O que foi feito**
- `web/app/recados.py` (novo): decisão pura (`assunto_de_retomada`, `recado_de_retomada(de, assunto)`, `cabecalho`, `entradas`, `candidatos`, `quando_do_id`; `RE_RECADO` única, com o sufixo `-N-`) e o cliente fino (`Leitor`: `ler` para a tela, `conferir` para o POST; `urllib`, 4 s por chamada e 15 s no total, sem seguir redirecionamento; cache de 60 s da árvore e do resultado, a falha também; blob por sha em memória; até 8 candidatos). O acesso é injetável (`recados._http`, `recados._mono`): os testes nunca usam a rede.
- `visitas.py`: constantes `RECADO_ACHADO`, `RECADO_FALTA`, `RECADO_NAO_LEU` (ao lado de `TRAVADO`; as mesmas na nota da barra e no 409), `FECHO_LIDO` e `FECHO_MANUAL`; `Visitas.tela(agora_, admin)` só vai ao GitHub com pausa `DADO_PESSOAL`, token e admin; `retomar` confere o id pelo arquivo dele (fora da trava) e grava o id mostrado com `origem: "lido"` (manual: `origem: "manual"`; só no `DADO_PESSOAL`). Sem token: o campo manual de hoje, com o `RE_RECADO` novo. A releitura vem da atualização de 20 s da T-0064 (nenhuma rota, botão ou polling novo). A tela e o POST rodam em `run_in_threadpool` (a rede não segura o laço de eventos).
- `visitas.html`: o campo manual só no `c`; o `Retomar` apagado no `b` e no `d`; o id lido num input escondido dentro de `diag-barra`; uma nota só na barra. CSS novo: zero.
- Sem PC nas frases: `_PC`, `_PC_RETOMA` e `USE_O_PC` saíram; `LOGIN_BARRADO_TEXTO` é uma só, "Amanhã o site volta sozinho.", para o login barrado e o teto de 8 acessos (o motivo fica na nota do Período, no contador da faixa e nas Últimas rodadas: parecer do corretor, RD-0335); "Nada rodando. Amanhã o site volta sozinho." no Agora; o "Agora" de "não roda hoje" fica "Nada rodando. Agenda e pedidos parados."; "No máximo 7 dias por pedido; faça mais de um pedido."

**PNGs reais** (`implementado-*.png`, 1366 e 390; `gerar_implementado.py`): `a-recado-achado`, `b-sem-recado`, `c-sem-token`, `d-leitura-falhou` e `e-outra-pausa` (MAXIMA_CONFIRMACAO: Retomar ativo, sem recado, sem GitHub). **Diferença para os aprovados: só o texto da pausa, que deixou de citar o PC** (no 1366 a frase passou de 3 para 2 linhas; no 390 a página ficou 22 a 44 px mais baixa). Barra, botões, notas, grade e larguras idênticos (1366 e 390 sem corte nem estouro; alvos de toque de 44 px).
