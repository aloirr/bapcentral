# T-0066 · "Retomar" com o recado lido pelo site (simulação, 2ª rodada; web da main após a T-0064)

Tela `/visitas/atualizar` como admin, pausa `DADO_PESSOAL`, 30/11/2026 13h20 (Manaus; 13h26 no `e`), dados fictícios (sem nome, CNPJ, telefone ou e-mail; o "CPF" da frase é só o TIPO que a tela de produção já mostra, nunca um valor). Só simulação (regra 10): nada em `web/app/**`, `nuvem/**`, testes ou `render.yaml`. A implementação vem depois do "aprovado" do Alexandre.

Pedido literal do Alexandre (30/11/2026): "Nao quero ter q colar nada la. Nao consegue fazer por aq". Decisão: "B11 sim".

PNGs (`-1366` = 1366 px de largura; `-390` = 390 px; os dois em página inteira, escala 1). A barra do rodapé do bloco Diagnóstico é sempre **Retomar · Rodar diagnóstico · um porquê só**:

| Cenário | O que mostra | Nota da barra |
|---|---|---|
| `a-recado-achado` | achou o recado de retomada; **Retomar** ativo | "Autorizado pelo recado de 30/11 13h18." |
| `b-sem-recado` | nenhum recado de retomada depois do início da pausa (12h31); Retomar apagado | "Falta recado do Alexandre com “retomar as visitas” no assunto, depois de 30/11 12h31 (conferido às 13h20)." |
| `c-sem-token` | `BAP_RECADOS_LEITURA_TOKEN` não configurada: **é a tela real de hoje**, sem mudança (campo "Número do recado do Alexandre"); PNGs da 1ª rodada, não mudaram | — |
| `d-leitura-falhou` | o GitHub não respondeu (ou um recado não pôde ser lido); Retomar apagado | "Não deu para ler os recados às 13h20; tenta de novo em 1 min." |
| `e-recado-mudou` (novo) | o Alexandre escreveu outro recado enquanto a tela mostrava o 1º; o Retomar foi recusado (409) e a tela voltou no estado `a` já com o recado novo (13h24), com a recusa em destaque no topo (`erro`, como as outras recusas) | "Autorizado pelo recado de 30/11 13h24." e, no topo, "O recado mudou; confira o novo e aperte Retomar de novo." |

Um estado a mais, **só em texto** (sem PNG; mesma barra do `b`): `f-muitos-recados`, "Há muitos recados depois da pausa; escreva um novo com “retomar as visitas” no assunto." (ver o desenho técnico).

## O que mudou nesta 2ª rodada (decisões do gerente, D1 a D9)
- **D1** Sai o botão "Ler de novo", a rota `POST /visitas/reler`, o form `f-reler` e a trava de 10 s. A atualização automática de 20 s da T-0064 relê o GitHub quando a leitura guardada tem mais de 60 s (só com pausa `DADO_PESSOAL` e token). Os estados `b` e `d` se resolvem sozinhos em até 1 min depois que o Alexandre escreve o recado.
- **D2** Estado `a` sem a caixa verde: o recado vai na nota da barra ("Autorizado pelo recado de 30/11 13h18."), sem repetir remetente e data do id. O id completo só vai ao `pedidos.jsonl`. **CSS novo: zero** (o `<style>` da proposta saiu).
- **D3** Um porquê só na barra, e o do recado vem na frente de "2 de 2 testes hoje" / "Trava agenda e pedidos até passar.".
- **D4** Notas novas do `b` e do `d` (hora da conferência e quando tenta de novo).
- **D5** Só vale o recado com assunto explícito de retomada; até 8 candidatos; id com sufixo `-N-`.
- **D6** O formulário manda o id mostrado; o servidor só aceita se ele ainda passar na conferência; senão 409 (novo PNG `e`).
- **D7** Falha parcial vai para `d`, nunca para `b`.
- **D8** Frase da pausa (a, b, d): "o admin retoma aqui quando o Alexandre autorizar." (sem número a digitar). No `c` o texto de hoje fica.
- **D9** Uma só `RE_RECADO`, leitura mínima com teste de paridade e a mudança de regra nos três lugares certos (ver abaixo).

## O que muda na tela (e só isso)
- **Só com o token e só na pausa `DADO_PESSOAL`.** As outras pausas (`MAXIMA_SENHA`, `MAXIMA_CONFIRMACAO`, `MAXIMA_CAPTCHA`, `MAXIMA_BLOQUEIO`, `TELA_MUDOU` repetida) **não mudam**: "Retomar" ativo direto, sem recado e sem chamada ao GitHub.
- O campo "Número do recado do Alexandre" some nos estados a, b, d, e e f. Nada novo na tela além da nota da barra e do `erro` do 409 (que já existe).
- **Barra** = a de hoje (Retomar · Rodar diagnóstico · nota). No `a` e no `e`, um `<input type="hidden" name="recado" form="f-retomar">` com o id mostrado.
- Reaproveitado sem mudança: `vz-*`, `selo-*`, `bt-principal`/`bt-neutro`, `vz-nota`, `vz-barra`, o botão apagado de `.vz button:disabled`, o `erro` de `visitas.html`. **Nenhuma regra de CSS nova.**

## Recomendação ao Alexandre
**Releitura automática a cada 1 min** (a mesma atualização de 20 s da tela, que só relê o GitHub quando a leitura guardada passa de 60 s): ele escreve o recado e, em até 1 min, o Retomar acende sozinho. Sem botão novo, sem recarregar. Custo: no máximo 60 leituras por hora com a aba aberta (limite autenticado da API: 5.000 por hora). **Se ele recusar**, a alternativa é um botão na barra com nome que não se confunda com "Baixar de novo" (por exemplo "Conferir recado"); fica como 2ª rodada, e entram de volta o `POST /visitas/reler` e a trava de 10 s.

## Conferência da regra 12 (item a item)
- **Largura preenchida, 1366 e 390**: `scrollWidth` = 1366 e 390 nos PNGs novos; nada cortado nem fora da tela (o script confere `cortados` e `fora`). Sem bloco novo, logo sem coluna vazia nova; a barra é a de hoje e a nota ocupa o resto da linha (no 390 desce para a linha de baixo, a largura toda).
- **Tamanhos padrão**: mesma largura útil, mesma grade (`.vz` de 12 px), mesmos cartões, mesma fonte (`--t-corpo` e 13 px das notas) e espaçamentos da tela de hoje.
- **Sem redundância**: a frase da pausa diz o que houve e quem retoma (uma vez); a nota da barra é o único porquê do botão (sem caixa de recado, sem repetir remetente e data do id); o "Pausou" do histórico segue sem repetir a frase; o `erro` do `e` só aparece no 409 e a nota abaixo traz o recado novo.
- **Botões só no rodapé do bloco e juntos**: Retomar (principal, à esquerda) e Rodar diagnóstico numa barra só; o porquê no fim da mesma barra; nenhum botão a mais, nenhum destrutivo.
- **O porquê curto e visível**: uma linha no 1366 e até 3 no 390 (`b`), sempre dentro da barra.
- **Alvo de toque no celular**: botões com 44 px de altura (medido), largura total no 390.
- **Contraste ≥ 4,5:1**: nota `--suave` sobre branco 5,6:1; botão apagado `--suave` sobre `--fundo` 5,1:1 (já era assim na T-0064); `erro` é o da tela de hoje.
- **Português do Brasil, horas "13h18"**, datas "30/11", sem nome, CNPJ, telefone ou e-mail.

## Desenho técnico para a implementação (tudo a confirmar)
**Onde o recado fica gravado** (`docs/produto/07-time-e-coordenacao.md`, `scripts/coord.mjs`): `recados/<destino>/R-AAAAMMDD-HHMMSS[-N]-<remetente>.md` (o mesmo recado vai a uma pasta por destino e cc, com o mesmo id e o mesmo conteúdo); cabeçalho em YAML com `id`, `de`, `para`, `tipo`, `criado_em` (Manaus) e a 1ª linha do corpo `# <assunto>`. O formulário de issue gera `...-alexandre.md`. Não li nem colei nenhum recado real; só usei o id que o gerente passou.

**`RE_RECADO` (D5.3 e D9), uma constante só**: `^R-(\d{8})-(\d{6})(?:-\d+)?-alexandre$`, com grupos de data e hora. Usada no filtro de caminhos (nome do arquivo sem `.md`), na validação manual do estado `c` (que hoje usa `^R-\d{8}-\d{6}-alexandre$` e recusa o sufixo) e no registro. A data e a hora vêm dos grupos do próprio id (Manaus) e a hora "30/11 13h18" sai de `dia_hora`/`hhmm_h`; nada de 2ª expressão.

**Conferência do recado (D5.1), função pura `recado_de_retomada(de, assunto)`**: o remetente é `alexandre` (cabeçalho `de:`) e o **assunto** (a 1ª linha `# ...`), sem maiúsculas nem acentos, tem as palavras `retomar` e `visitas` e **não** tem `nao` nem `nunca` (recusa "Não retomar as visitas"). A palavra solta no texto do recado **não vale mais**. É a direção segura: um assunto estranho só deixa o botão apagado, nunca libera por engano.

**Leitura** (módulo novo: decisão pura + cliente HTTP fino; sem regra na tela):
1. `GET https://api.github.com/repos/aloirr/bapcentral-recados/git/trees/main?recursive=1`, 1 chamada. Header `Authorization: Bearer <BAP_RECADOS_LEITURA_TOKEN>` (só no header; nunca em código, log, recado ou tela), `Accept: application/vnd.github+json`, `X-GitHub-Api-Version`. `truncated: true` = estado d. [a confirmar: `trees/main:recados` com o subcaminho não é garantido pela API; o jeito seguro é o recursivo e filtrar.]
2. Filtra `recados/*/R-*-alexandre.md` pela `RE_RECADO`, converte a data do id e guarda só os de **data e hora ≥ `pausado.desde`**; agrupa por id (as cópias por destino têm o mesmo blob). Ordena do mais novo para o mais antigo.
3. Busca o conteúdo dos **até 8 mais novos** por blob (`GET /git/blobs/{sha}`, que a árvore já informa), **leitura mínima**: nome do arquivo, `de:` e o assunto; o resto do texto nunca é guardado nem logado. Blob é imutável: o resultado por SHA fica em memória, então cada blob é buscado uma vez só. O 1º que passar em `recado_de_retomada` vale. O módulo leva um comentário apontando `docs/produto/07-time-e-coordenacao.md` como fonte do formato.
4. **Estados** (saída da função): `a` achado (id e hora); `b` nenhum candidato passa e **não há mais** candidatos além dos lidos; `f` os 8 mais novos foram lidos, nenhum passa e **havia mais de 8** depois da pausa (o certo pode ser o 9º): "Há muitos recados depois da pausa; escreva um novo com “retomar as visitas” no assunto." (Retomar apagado, mesma barra); **`d` qualquer falha** (lista: rede, HTTP != 200, JSON, `truncated`, tempo de 4 s por chamada; ou a leitura de **qualquer** candidato antes de um achado) vai para `d`, **nunca** para `b` (a lista certa com um recado ilegível não pode dizer "Falta recado") (D7); sem a variável → `c`.
5. **Consumo da API (D1)**: a leitura (inclusive a falha e a hora em que foi feita) fica em memória do processo; a abertura da tela e a atualização automática de 20 s (`x-requested-with: fetch`, só com a aba visível, como na T-0064) **releem só se a guardada tem mais de 60 s**. Resultado: no máximo 60 leituras por hora por processo, cada uma com 1 chamada da árvore mais os blobs ainda não vistos (limite 5.000 por hora). Só com pausa `DADO_PESSOAL` e token; sem pausa ou sem aba aberta, zero chamadas. "conferido às 13h20" e "tenta de novo em 1 min" da nota vêm da hora da leitura guardada.
6. **`POST /visitas/retomar` (DADO_PESSOAL, com token) (D6)**: o formulário manda o `recado` que a tela mostrou. O servidor confere (da memória se tiver até 60 s) que **esse id** ainda passa na mesma conferência (do Alexandre, depois da pausa, assunto de retomada). Se passar, retoma e grava no `pedidos.jsonl` o id mostrado (`{retomar, codigo, recado, perfil, em}` como hoje, mais `origem: "lido"`); se não passar, 409 "O recado mudou; confira o novo e aperte Retomar de novo." (a tela do `e`); falha de leitura → 409 com a frase do `d`. Sem token = RN-VIS-007 de hoje (número digitado). A RN-VIS-007 continua valendo: o "Retomar" fica registrado com o id da decisão do Alexandre e volta ao diagnóstico.
7. **Constantes (D3 e D8)**, ao lado de `TRAVADO` e de `_RETOMA` em `web/app/visitas.py`: as frases do recado (`Autorizado pelo recado de {quando}.`, a do `b`, a do `d`, a do `f`, a do 409 "O recado mudou…") e o fecho "o admin retoma aqui quando o Alexandre autorizar" (no padrão de `_PC_RETOMA`; o `DADO_PESSOAL` escolhe por haver ou não o token). A mesma constante vai na nota da barra e no 409 do `retomar`. Na barra **só um** porquê: o do recado vem na frente do `DIAG_TESTES`/`DIAG_AVISO`.
8. **Ponto de implementação (D1)**: o slot `diag-recado` tem `data-vz-digitavel`, e a atualização de 20 s só liga/desliga o que o usuário pode estar digitando. Com token, o slot fica vazio e o id vai no input escondido **dentro de `diag-barra`** (que a atualização troca por inteiro, sem o `digitavel`), para que o id enviado seja sempre o da nota; se o input ficar no slot, tirar o `data-vz-digitavel` quando houver token.
9. A tela mostra só a data e a hora do recado; o assunto e o texto nunca saem do servidor; o log só diz o nome da classe do erro, como hoje.

**Testes previstos** (`testes`, `test_RN_VIS_007_...`, GitHub simulado): assunto "Retomar as visitas" e variantes (maiúsculas, acento, "Visitas: retomar") valem; "Não retomar as visitas", "Nunca retomar as visitas", "Retomar a T-0064" (sem "visitas"), "Visitas: decisão B11" (sem "retomar") e "retomar" só no texto **não** valem; `de` diferente de `alexandre` não vale; recado antes de `pausado.desde` não vale, e no mesmo instante vale; id com sufixo `-2-` vale (e no `c` a validação manual também); mais de 8 candidatos sem achado = `f`; **falha de um recado ou da lista = `d`, nunca `b`**; `truncated` = `d`; cache de 60 s (2 leituras na mesma janela = 1 chamada) e a falha também guardada; `POST /visitas/retomar` com id que mudou = 409 e `pedidos.jsonl` sem linha nova, com id válido = grava o id mostrado; **paridade**: um recado montado no formato do `coord.mjs` (cabeçalho YAML + `# assunto`) é lido pelo parser; as outras pausas não chamam o GitHub; nenhum token em log ou resposta.

**Governança e quem faz** (não faço nesta rodada): a regra muda em três lugares, cada um com o seu dono: **RN-VIS-007** (gerente: "com o token de leitura o site acha e confere o recado; sem ele o admin informa o número"), **contrato visitas-nuvem v1.5 §4.5** (engenheiro-software: só o como, citando a RN; hoje a linha do `POST /visitas/retomar` diz "O site não confere o recado") e **uma nota datada na ADR 0004 §6**. A variável `BAP_RECADOS_LEITURA_TOKEN` no `render.yaml` com `sync: false`, só no serviço web, é **PR de governança separado, no fim**; o Alexandre cria o token no painel (fine-grained, "Contents: read" só no `aloirr/bapcentral-recados`).

## Dúvidas e pontos que dependem do Alexandre
1. **Releitura automática a cada 1 min** em vez de botão (recomendação acima).
2. **Regra do assunto**: "retomar" e "visitas" e sem "não"/"nunca". Aceita? Frase sugerida para ele escrever: "Retomar as visitas".
3. **Mais de 8 recados depois da pausa** é raro; o estado `f` (só texto) manda escrever um novo. Aceita sem PNG?
4. **Se o GitHub ficar fora por horas**, a tela fica em `d` (sem cair no campo manual, que é o "colar" que ele não quer); o "Atualizar visitas" do PC cobre e a frase da pausa já manda usar.
5. **Ambiente do teste**: a faixa amarela "Sem dados ainda…" e a lateral que termina antes do fim da página (o menu tem a altura da tela) são do ambiente de simulação e da foto em página inteira, não do desenho. O "26/11" da frase vem do `dias_faltando` da rodada que pausou; o `rodadas.jsonl` real traz o mesmo.
6. Sessão sem acesso ao GitHub dos recados: `node scripts/coord.mjs caixa modulo-web` volta 403 também nesta rodada; o gerente deve conferir se há recado aberto para o modulo-web.

## Como foi gerado
`gerar.py` sobe o site do código desta branch (uvicorn em 127.0.0.1:8766, pasta temporária, relógio do site fixado em 30/11/2026 13h20, e 13h26 no `e`), grava o `estado.json` e o `rodadas.jsonl` fictícios (pedido de 21/11 a 27/11 que pausou no dia 26/11 às 12h31, diagnóstico pedido às 11h50 na fila) e chama `tirar.js` (playwright; admin de teste) com 1366 e 390 px. `c-sem-token` é a tela real; os outros trocam só os pedaços marcados com `data-troca` de `proposta.html` (final da frase da pausa, os slots `diag-recado` e `diag-barra` e, no `e`, a recusa no topo). Uso (de `web/`): `NODE_PATH=/opt/node-tools/node_modules python docs/simulacoes/T-0066/gerar.py [a-recado-achado b-sem-recado c-sem-token d-leitura-falhou e-recado-mudou]`.
Arquivos: `gerar.py`, `tirar.js`, `proposta.html`, `LEIA.md` e os 10 PNGs. Sem `montar.py`: com 4 fragmentos curtos o `proposta.html` é escrito à mão.
