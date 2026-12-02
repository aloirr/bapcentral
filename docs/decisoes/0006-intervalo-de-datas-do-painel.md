# ADR 0006 — Intervalo de datas do Painel Executivo: série diária no pacote, somada na web

- **Status:** proposta (T-0069). Não muda o `render.yaml`, nem dependência, nem governança: não pede "autorizo".
- **Data:** 2026-12-01
- **Tarefa:** T-0069 · **Autor:** engenheiro-software
- **Depende de:**
  - ADR 0001 (web no Render, modelo M2: o PC monta, a web mostra);
  - ADR 0003 (pacote por farol: um arquivo por farol, lido do disco sob demanda, com o LRU de custo `bytes_json × 6`);
  - contrato do relatório §10.14 (T-0039: `mes_anterior`, supervisor, Excel) e a versão 2 da seção, desta tarefa (§10.14.8 a §10.14.16);
  - RN-GER-002 (faturado = líquido pela data da NF), RN-GER-003 (positivação), RN-GER-004 e 005 (internos e conta 000040 fora), RN-GER-006 (estado = filial da nota), RN-GER-007 (DU e "hoje conta"), regra 6 do `CLAUDE.md` (dado pessoal).
- **Simulação aprovada:** branch `modulo-web/T-0069-filtro-tempo-simulacao`, head `84315b2`, `web/docs/simulacoes/T-0069/` (decisões FT1 a FT5 do Alexandre, 01/12/2026, todas como recomendado).
- **Consumidores:**
  - modulo-farois: `relatorios_nucleo.py` e `painel_rrm.py` (a série, a soma de referência e os campos `tempo` dos cartões);
  - engenheiro-dados: `bap_dados.py` (só se a série pedir campo novo no bloco; marca nova, `VERSAO` fica 27);
  - modulo-robo: `bap_automation.py` (os faróis auxiliares, a pseudonimização, o cache por mês e os cortes);
  - modulo-web: `web/app/pacotes.py`, um módulo novo `web/app/intervalo.py`, `render.py`, `main.py`, `exportar.py`, os templates e o `estilo.css`;
  - testes.

## 1. Contexto

- O Alexandre pediu (01/12/2026) o **filtro de tempo** no Painel Executivo: Mês atual (padrão), Mês anterior, Mês escolhido (mês e ano) e **Intervalo de datas**, e o **realizado** como número principal do cartão.
- O pacote de hoje (T-0039) traz o mês atual e o `mes_anterior`, cada um montado pelo `montar("vc_painel")` do PC. A web **só lê pacote pronto** (ADR 0001): não há núcleo nem base no Render.
- Mês atual, mês anterior e mês escolhido são **meses inteiros**: o PC já sabe montá-los (o mesmo `montar` com `params = {ANO, MÊS}`). Basta guardar os corpos (§10.14.11 do contrato).
- O **intervalo de datas** é outra coisa: qualquer `[início, fim]`, de 1 dia a 12 meses (FT3). Não dá para montar no PC todos os intervalos possíveis, nem somar meses prontos:
  - **positivação** é contagem de clientes distintos com líquido > 0 **no intervalo inteiro** (FT2): o cliente que comprou em outubro e devolveu em novembro não conta no intervalo out–nov, mesmo tendo contado em outubro;
  - **pedidos faturados** também são distintos, só os de líquido > 0 (`relatorios_nucleo.pedidos_faturados_ate`, RN-GER-002);
  - **ticket**, **markup**, **desconto**, **% fora de rota** e as médias de produtividade são razões: a razão do intervalo não é a média das razões dos meses;
  - o intervalo pode começar e terminar no meio do mês.
- O Render starter tem 512 MB. O `/saude` da T-0035 mostrou **64 MB** de RSS com o lote vigente.

## 2. Opções

| | Opção | A favor | Contra |
|---|---|---|---|
| **A** | **Série diária por indicador no pacote** (um farol auxiliar `vc_painel_serie`). Cada indicador vem como **componentes somáveis por dia e por estado**: soma; numerador e denominador; ou, para os distintos, uma linha por cliente (ou pedido) e dia com o líquido, com o cliente num **código pseudônimo** inteiro, válido só dentro daquele pacote. A web soma o intervalo com uma função genérica, guiada pelo `tipo` que o PC declara | o PC continua a ser a fonte da regra (modelo M2); a web não vê nome, CNPJ nem código do ERP; o custo é pequeno (abaixo); a resposta é imediata | uma função de soma na web espelha a de referência do núcleo (o Render não enxerga a raiz do repositório: `rootDir: web`). Cuidado: teste de paridade obrigatório (§4.4). Indicadores que não se decompõem por dia ficam "—" no intervalo |
| B | O servidor chama o núcleo (`relatorios_nucleo.montar` com `params` de intervalo) sobre a base do dia, no Render | qualquer indicador, inclusive os não somáveis | a base inteira teria de ir ao Render (`RELATORIOS/` tem ≈ 160 MB: `TABELA_BAP.xlsx` 15 MB, `BASEERP.zip` 22 MB, `Visitas/` 45 MB), **com CNPJ, nome e telefone de cliente** (`dClientesBap`), o que a limpeza no PC (§10.7.4) existe para evitar; o `montar("vc_painel")` leva ≈ 26 s no PC (§10.14.5) e levaria mais no CPU compartilhado do starter, a cada clique; só a leitura da `TABELA_BAP.xlsx` pelo `openpyxl` passa de 200 MB de pico [SUPOSIÇÃO: medida típica do `openpyxl` para planilhas dessa ordem], somada aos 64 MB do processo e ao contexto do núcleo, perto dos 512 MB; o Render publica só a pasta `web/` (`rootDir: web`), então o núcleo e as dependências dele teriam de ir junto, e a versão do núcleo no Render teria de andar com a do PC; o núcleo foi escrito para o Windows (Planner, caminhos, cofre); inverte o modelo M2 da ADR 0001 |
| C | Intervalo só para os indicadores aditivos (faturamento, volume, peças), somando os meses prontos e meses parciais | pacote quase igual | não atende ao FT2 (positivação), não começa no meio do mês sem dado diário e deixa metade dos cartões em "—" |
| D | O PC monta alguns intervalos fixos (últimos 30, 60, 90 dias, trimestre, ano) | regra 100% do PC | não é "intervalo de datas"; cada intervalo custa um `montar` inteiro (26 s × estados × supervisores) |

## 3. Decisão: A

1. **O PC calcula a série** (modulo-farois, função pura no `relatorios_nucleo`): por dia e por estado (filial da nota, RN-GER-006; nas visitas, o estado do supervisor, como no RRM), os componentes de cada cartão das 3 abas RRM (Resultado, Produtividade, Por DU), com o `tipo` de soma e o grupo A/B da RN-GER-007.
2. **O núcleo tem a soma de referência** (`agregar_serie`). Ela serve ao próprio PC, que monta com ela o **comparativo do mês atual até o mesmo DU** (FT5), e aos testes.
3. **O robô pseudonimiza e manda** a série como farol auxiliar `vc_painel_serie` (formato 2, ADR 0003). O código pseudônimo é um inteiro sorteado a cada pacote (`secrets`), sem a tabela de volta, que nunca sai do PC nem fica em disco.
4. **A web soma** o intervalo em `web/app/intervalo.py`, um espelho da `agregar_serie` com os mesmos 7 tipos (§10.14.10 do contrato). Ela não decide regra: o `tipo`, o grupo, o formato e o que não tem intervalo vêm do PC.
5. **Os meses inteiros não usam a série:** mês atual, mês anterior e mês escolhido continuam sendo o `montar` do PC (o "número do Diretor bate com o farol de origem"). A série serve só ao **Intervalo de datas** e ao comparativo do mês atual.

## 4. Desenho

### 4.1 Tamanho estimado da série (12 meses + o mês atual + o mês do "per. ant.")

A série cobre de 1º do 13º mês fechado até hoje (≈ 14 meses, ≈ 425 dias corridos). Medido na base congelada do repositório (`RELATORIOS/TABELA_BAP.xlsx`, aba `ftPedidos`, só contagens): **3.155 pares cliente-dia** em 282 dias com nota, **680 clientes**, **1.493 pedidos**. JSON compacto, valores com 2 casas:

| Parte | Linhas (14 meses) | Bytes por linha | Tamanho |
|---|---|---|---|
| 14 indicadores de soma ou razão (faturamento, peças, markup, desconto, visitas, % 1ª visita, % fora de rota, jornada, 1º e último cliente, almoço, TMA, TMD, km) por dia com movimento × 4 estados | ≈ 17.000 | ≈ 20 | ≈ 340 KB |
| Positivação: cliente-dia com o líquido | ≈ 3.700 | ≈ 24 | ≈ 90 KB |
| Pedidos: pedido-dia com o líquido | ≈ 1.750 | ≈ 24 | ≈ 42 KB |
| Clientes visitados: cliente-dia visitado [SUPOSIÇÃO: 60 visitas por dia útil na BAP] | ≈ 18.000 | ≈ 16 | ≈ 290 KB |
| Calendário, cabeçalhos, títulos | — | — | < 5 KB |
| **Total** | | | **≈ 0,8 MB de JSON (≈ 0,15 MB com gzip)** |

- **Com margem ×2** (a base de produção pode ter mais clientes que a congelada): **≈ 1,5 MB** de JSON e ≈ 0,3 MB com gzip. Bem abaixo do teto do farol (`WEB_FAROL_TETO_MB = 8` no robô, `FAROL_JSON_MAX = 10 MB` na web).
- A simulação do robô mede o número real e o registra no PR (critério de aceite do modulo-robo).

### 4.2 Pico de memória no Render

| Parte | Como conta | Estimativa |
|---|---|---|
| Processo com o lote vigente (medido, `/saude` da T-0035) | — | 64 MB |
| `vc_painel_serie` no LRU | `bytes_json × 6` (ADR 0003, §4.5): 0,8 a 1,5 MB × 6 | 5 a 9 MB |
| Soma de um intervalo (por pedido, transitório) | 1 dicionário de cliente → líquido por indicador distinto, ≤ 5.000 chaves | < 2 MB |
| Um mês do histórico aberto (`vc_painel_mes_<AAAA>_<MM>`, §4.3) | ≈ 1,2 MB de JSON × 6 [SUPOSIÇÃO: o `vc_painel` de hoje tem ≈ 0,9 MB, ADR 0003 §1, mais os supervisores] | ≈ 7 MB |
| **Pico** | | **≈ 85 MB de 512** (abaixo do alerta de 400 MB do `/saude`) |

- A web **nunca** carrega o histórico inteiro: cada mês é um farol auxiliar e só o mês escolhido é lido do disco (o LRU guarda os mais usados, dentro do orçamento de 96 MB).
- Comparando: a opção B passaria de 300 MB por chamada [SUPOSIÇÃO], com 512 de teto.

### 4.3 Onde fica o histórico de meses (decorre da decisão, não muda o transporte)

- Os 13 meses fechados são o `mes_anterior` (M−1, já no `vc_painel`, T-0039) e 12 faróis auxiliares `vc_painel_mes_<AAAA>_<MM>` (M−2 a M−13), um por mês. O `vc_painel` leva só o índice (`historico_meses`).
- **Por que um farol por mês, e não um farol com os 12:** 12 × ≈ 1,2 MB ≈ 15 MB passaria do teto do farol (8 MB) e obrigaria a web a abrir 15 MB para mostrar um mês. Um por mês fica ≈ 1,2 MB, falha sozinho (`manter`, ADR 0003 §4.4) e é lido sob demanda.
- **Disco no Render:** ≈ 0,15 MB com gzip por mês × 12 ≈ 1,8 MB por lote; 7 lotes ≈ 13 MB de 1 GB.
- **No PC:** cada mês fechado é montado **uma vez** e guardado no `SISTEMA BAP/CACHE_WEB/` (a mesma pasta da T-0039), com marca e hash da pasta de dados. Só o M−1 é refeito todo dia (como hoje). Na virada do mês, o M−1 de ontem vira o M−2 sem novo `montar`.
- O índice do lote (`LOTE_FAROIS_MAX = 60`) passa de 19 a 32 faróis.

### 4.4 A soma em dois lugares (o risco da opção A) e como ele é contido

- A função de referência é a `relatorios_nucleo.agregar_serie` (modulo-farois). A da web é a `web/app/intervalo.agregar` (modulo-web).
- Os **7 tipos** são fechados e pequenos: `soma`, `razao`, `distintos_positivos`, `distintos`, `divisao`, `por_du` e `sem_intervalo`. Tipo novo = acréscimo ao contrato, com versão da série (`versao_serie`) nova. A web recusa a série com `versao_serie` maior que a que conhece (§10.14.10).
- **Teste de paridade** (testes): a mesma fixture fictícia e os mesmos 20 intervalos (inclusive 1 dia, mês inteiro, virada de ano, 12 meses, com hoje e sem hoje) dão o mesmo número nas duas funções.
- **Teste de origem:** para cada mês fechado da série, a soma do mês inteiro bate com o `tempo.realizado.valor` do cartão do `montar` daquele mês (o "número do Diretor bate com o farol de origem").

### 4.5 O que fica "—" no intervalo (FT4 e a natureza do dado)

- **Meta, anel e %** (FT4): a meta é mensal.
- **Projeção:** só no mês atual.
- **Indicadores que não se decompõem por dia:** inadimplência (foto do dia), TOP 30 que comprou (ranking do mês), cadastros com compra (o "novo" depende do mês do cadastro) e % conversão nos visitados (junta visita e compra no mês). O PC os declara `sem_intervalo`; a web segue a regra de apresentação da §10.14.12 do contrato do relatório. Se o Alexandre quiser algum deles no intervalo, o PC muda a decomposição e a série ganha versão.
- As 9 abas de painel (Resumo, Faturamento, Volume...) são montadas por mês; no intervalo, a web mostra o aviso do contrato e oferece o mês.

## 5. Consequências

- **Bom:** intervalo de datas sem base nem núcleo no Render; dado pessoal só como inteiro sem volta; memória dentro de 100 MB; o PC continua dono das regras; os meses escolhidos são exatamente os do PC.
- **Custo no PC:** a série é uma passada nos itens já carregados do bloco `tabela` e nas visitas (≈ 10 a 30 s por rodada [SUPOSIÇÃO]). O histórico custa ≈ 5 min por mês **uma vez** (12 `montar` × 26 s); o preenchimento inicial dos 12 meses é dividido em 1 mês por rodada (§10.14.13).
- **Risco de reidentificação:** um líquido diário de um código pseudônimo poderia, em tese, ser cruzado com o ERP por quem já tem o ERP. O site é só para perfis com o Painel (corte do §10.14), o código muda a cada pacote e não há nome, CNPJ nem código do ERP. Aceito.
- **Paridade:** toda mudança na soma de referência pede a mesma mudança na web, no mesmo lote, com o teste de paridade. O revisor confere.
- **Se a medição desmentir a estimativa** (série acima do teto do farol): o robô troca primeiro os clientes visitados por `sem_intervalo` (o indicador mais pesado) e, se ainda não couber, a série sai inteira com `AVISO_SERIE_FORA` (§10.14.13).

## 6. Fora desta ADR

- Banco de dados no Render (opção E da ADR 0003): continua fora; a série cabe num JSON.
- Supervisor no intervalo: o RRM é da BAP inteira mesmo com supervisor (§10.14.1); no intervalo também, com `AVISO_FILTRO_NAO_VALE`. A série não tem a dimensão supervisor.
