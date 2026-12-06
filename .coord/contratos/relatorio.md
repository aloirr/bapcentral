# Contrato do relatório — v1

- **Dono:** engenheiro-software · **Tarefa:** T-0002 · **Data:** 20/11/2026 (Manaus)
- **Base:** código do `main` em `c96a153` (`relatorios_nucleo.py`, 19.173 linhas). As linhas citadas são desse commit.
- **Escopo:** o dicionário que `relatorios_nucleo.montar(rid, raiz, hoje=None, log=None, params=None, tela=False)` devolve (`relatorios_nucleo.py:19130`). É a ponte entre os núcleos e qualquer tela: Tkinter (`bap_relatorios.py`) hoje, web amanhã.
- **Regra de versão:** acrescentar chave opcional = v1 continua. Renomear, mudar tipo ou tirar chave = **v2**, com ADR em `docs/decisoes/` e recado aos consumidores (seção 9).
- **Como a versão é lida:** hoje o dicionário **não tem** chave de versão. A versão sai da chave de topo opcional `versao_contrato` (`int`): **ausente = 1**. Acrescentar a chave não muda a v1. Ela passa a ser obrigatória na v2: o `montar` grava `rel["versao_contrato"]` a partir de uma constante do núcleo (proposta: `relatorios_nucleo.VERSAO_CONTRATO = 1`; pedido ao modulo-farois na T-0006). A web lê essa chave e recusa, com aviso, versão maior que a que conhece (ADR 0001, §4.6). Não confundir com `bap_dados.VERSAO` (27), que é a versão do cache.
- **Acréscimos compatíveis de 27/11/2026:** faróis do Analista Comercial (`vc_saldo`, `vc_markup`, `vc_preco`, `an_divergencias`; T-0036), §10.11; Farol de Fretes (`pl_fretes`, T-0037), §10.13.
- **Acréscimo compatível de 30/11/2026:** Painel Executivo com filtro por supervisor, mês anterior fechado e Exportar Excel (`vc_painel.rotulo`, `supervisores`, `por_supervisor`, `mes_anterior`; T-0039), §10.14.
- **Acréscimo compatível de 30/11/2026:** Parcial por e-mail (PDF de cada pessoa e fila de envio pelo PC) e Exportar para o RH no `vc_meta` (T-0038, etapa 1), §10.15.
- **Acréscimo compatível de 01/12/2026:** §10.14 v2, filtro de tempo e realizado nos cartões do Painel Executivo (`tempo` nos cartões RRM e no topo do `vc_painel`, `historico_meses`, faróis auxiliares `vc_painel_serie` e `vc_painel_mes_<AAAA>_<MM>`; T-0069, ADR 0006), §10.14.8 a §10.14.16.
- **Formato do pacote** (o transporte, ADR 0003): 1 = um JSON com todos os faróis; 2 = um arquivo por farol e um índice (§10.8, T-0035, 26/11/2026). O formato não muda o `versao_contrato`.
- Exemplos com **valores fictícios**. Nenhum dado de cliente ou vendedor.

## 1. Como o dicionário nasce

`montar` (`relatorios_nucleo.py:19130-19172`) faz, nesta ordem:

1. `POR_ID[rid]` → `(rid, area, titulo, funcao)`. `POR_ID = CATALOGO + LEGADO` (`:18447`, `:18479`, `:18490`). Id desconhecido = `KeyError`.
2. `ctx = Contexto(raiz, hoje, log, params)` (`:758`). Os blocos do cache (`bap_dados.BLOCOS`) carregam sob demanda em `ctx.<bloco>`.
3. `rel = funcao(ctx)`. Quase todas começam com `novo(rid, area, titulo, subtitulo, fonte)` (`:328`), que já traz as chaves-base.
4. `rel.setdefault("area", area)`.
5. `_status_nas_tabelas` (`:715`): põe a coluna de status do cliente nas tabelas listadas em `STATUS_NAS_TABELAS`.
6. **Resumo gerencial padrão.** Se `capa` e sem `painel`, e o id está em `PAINEIS_PADRAO` (`:19060`), chama `PAINEIS_PADRAO[rid](rel, ctx)`. Essas funções (`_painel_*`, `:18534-19024`) terminam em `painel_farol.montar` (`painel_farol.py:278`), que grava `painel`, `painel_titulo` e `insights_painel`. Se der erro, vira aviso.
7. Tira `_eventos`. Tira `_equipe` e, com `tela=True`, chama esse callable (aba Equipe do `vc_meta`).
8. `_so_status` (`:19033`): esconde STATUS PROTHEUS e SITUAÇÃO PLANNER e deixa só STATUS.
9. `_sinal_nas_colunas` (`:19104`). Fora de `LINHA_PINTADA = ("pv_pedidos", "vc_markup", "vc_saldo")` (`:19080`):
   - zera os `tons` das linhas;
   - põe `chip` nas colunas de `COLUNAS_SINAL` (`:19087`), com as cores de `CORES_SINAL` (`:19092`).
10. Grava `params_usados = dict(ctx.params)`.
11. Completa cada tabela com `tons`, `kpis_de`, `recortes`, `edicao` e `detalhe` (`_colunas_do_pedido`, `:1163`).
12. Põe `detalhe_pedido`: um callable `(tabela, linha) -> dict | None` (usa `detalhe_pedido`, `:1020`; ver §11).

> **Efeito colateral (atenção): `montar` não é só leitura.** Ele grava em duas frentes (risco R2 em `docs/desenho/T-0002.md`):
> - **Histórico do Painel do Diretor.** `montar("vc_painel")` → `_abas_do_painel` → `pdr.calcular(ctx, ano, mes)` (`relatorios_nucleo.py:9608`), com `gravar_hist=True` por padrão (`painel_diretor.py:196`). Grava `RELATORIOS/painel_diretor_hist.json` quando o corte dos dados é do mês corrente **e** os números mudaram (`painel_diretor.py:788-797`). O `painel_cartoes.py:136` já chama com `gravar_hist=False`.
> - **Caches em disco** (o `.gitignore` ignora `*.pkl`, `*.py[cod]` e `__pycache__/`, `.gitignore:17-19`, então nada aparece no `git status`):
>   - `RELATORIOS/_CACHE_RELATORIOS/*.pkl`: os blocos do `bap_dados.carregar` (`bap_dados.py:342`, `:363`) e o `custos_legado.pkl` (`bap_dados.py:1255`);
>   - `<pasta do PLANNER>/_CACHE_RELATORIOS/planner_*.pkl` (`meta_nucleo.ler_planner`, `meta_nucleo.py:644-645`), em geral `RELATORIOS/Roteirizacao/_CACHE_RELATORIOS/`;
>   - `<pasta da TABELA_BAP>/_CACHE_RELATORIOS/mix_familia_*.pkl` (`meta_nucleo._mix_m3m`: `caminho = Path(caminho_tabela)`, `meta_nucleo.py:1986`, e `caminho.parent`, `:2010-2011`), na prática `RELATORIOS/_CACHE_RELATORIOS/`;
>   - `<pasta do .xlsx>/_CACHE_RELATORIOS/xlsx/*.pkl` (`xlsx_rapido._arquivo_cache`, `xlsx_rapido.py:571`), só onde a `_CACHE_RELATORIOS/` já existe (`_usa_disco`, `:580`);
>   - `RELATORIOS/Visitas/ANALITICO/_leitura_analitico.pkl` (`visitas_nucleo._ler_espelhos`, `visitas_nucleo.py:890`, `:935`), **fora** de qualquer `_CACHE_RELATORIOS/`;
>   - `SISTEMA BAP/cache/` ao lado do código: o bytecode do Python. Sem `LOCALAPPDATA` (Linux, Render), o `sys.pycache_prefix` ligado no import de `farol_ddr.py:48` e `geocodificar.py:76` (e das telas) aponta para lá. Com `PYTHONPYCACHEPREFIX` no ambiente, o prefixo já vem pronto e é mantido. Os `.pyc` dessa pasta ficam fora do git pelo `*.py[cod]` (`.gitignore:18`), não pelo `__pycache__/`. A pasta recebe também o bytecode da biblioteca padrão compilado depois do import;
>   - `__pycache__/` na raiz: os módulos importados **antes** do `farol_ddr` (o prefixo ainda não existe) gravam o bytecode no lugar padrão, ignorado pelo `__pycache__/` (`.gitignore:17`).
>
> Por isso `gravar_hist=False` sozinho **não** deixa o `montar` em leitura pura (§10, item 5).

## 2. Chaves de topo (sempre presentes)

Inventário rodado em 20/11/2026 nos 29 ids (seção 8): estas 12 chaves saíram em 29 de 29.

| Chave | Tipo | De onde sai | Exemplo (fictício) |
|---|---|---|---|
| `id` | `str` | `novo` (`:328`) | `"pl_frw"` |
| `area` | `str`, o nome longo da área: `"Pré-venda e Faturamento"`, `"Vendas e CRM"`, `"Pós-venda e Logística"`, `"Analista Comercial"` ou `"Trade Marketing"`. `PRE`, `VEN`, `POS`, `ANA` e `TRADE` são só os nomes das constantes no código (`:36-40`), não o valor | `novo`; `montar` usa `setdefault` com a área do `CATALOGO` | `"Pós-venda e Logística"` |
| `titulo` | `str` | `novo` | `"Farol de Estoque FRW"` |
| `subtitulo` | `str` | `novo`; o farol acrescenta o filtro (ex.: `:3098`, `:5631`) | `"Posição de 19/11/2026 · 3 filiais"` |
| `fonte` | `str` | `novo` | `"TABELA_BAP · ESTOQUE_BAP"` |
| `kpis` | `list[Kpi]` (§4) | o farol, por `kpi()` (`:59`) | ver §4 |
| `graficos` | `list[Grafico]` (§5) | o farol; os 3 de tempo por `graficos_tempo` (`:440`) | ver §5 |
| `tabelas` | `list[Tabela]` (§3) | o farol, por `tabela()` (`:312`) ou dict literal; `montar` completa | ver §3 |
| `avisos` | `list[str]` | o farol e o próprio `montar` (falha de painel, status, aba Equipe) | `["Sem custo (P. PEDIDO) para o markup."]` |
| `editar` | `str \| None`: caminho relativo à raiz, o arquivo do botão EDITAR NO EXCEL | `novo` (`None`); farol (`:1409`, `:1892`, `:6803`, `:7487`, `:11695`, `:12355`) | `"RELATORIOS/ACOMPANHAMENTO_POS_VENDA.xlsx"` |
| `params_usados` | `dict[str, Any]` | `montar` (`:19156`) | `{"MÊS": 11, "ANO": 2026}` |
| `detalhe_pedido` | **callable** `(tabela: dict, linha: list) -> dict \| None` (ação, §11.1) | `montar` (`:19162-19172`) | — (não serializável) |

## 3. `Tabela` (item de `tabelas`)

### 3.1 Chaves garantidas depois do `montar`

| Chave | Tipo | De onde | Exemplo |
|---|---|---|---|
| `titulo` | `str` | `tabela()` (`:312`) | `"Por filial"` |
| `colunas` | `list[Coluna]` | `col()` (`:50`) | `[{"nome": "FILIAL", "tipo": "texto", "largura": 140, "oculta": False}]` |
| `linhas` | `list[list[Celula]]` | o farol | `[["MAO", 1250.5, 12, None]]` |
| `tons` | `list[str]`, um por linha | `tabela()`; `montar` completa; `_sinal_nas_colunas` zera fora de `LINHA_PINTADA` | `["", "alerta"]` |
| `filtros` | `list[str \| {"coluna", "padrao", "multi"}]` | `tabela()` | `["FILIAL", {"coluna": "MÊS", "padrao": "NOV/26"}]` |
| `total` | `list[Celula] \| None`: a linha de total | `tabela()` | `["TOTAL", 3800.0, 40, None]` |
| `kpis_de` | **callable** `(linhas_visiveis) -> list[Kpi]` ou `None`: os cartões seguem o filtro (ação, §11.2) | `tabela()`; `montar` (`:19159`) | — |
| `recortes` | `list[(rotulo, callable(linha) -> bool) \| (rotulo, {"top": N, "coluna": i, "so_positivo"?: bool})]` (§11.4) | `tabela()`; `montar` (`:19160`) | `[("Top 10", {"top": 10, "coluna": 2})]` |
| `edicao` | `dict \| None`: o que a assistente pode editar (§3.4) | `tabela()`; `montar` (`:19161`) | ver §3.4 |
| `detalhe` | `{"filial": int\|None, "pedido": int\|None, "nf": int\|None} \| None` | `montar` → `_colunas_do_pedido` (`:1163`) | `{"filial": 0, "pedido": 1, "nf": None}` |

### 3.2 `Coluna`

`{"nome": str, "tipo": str, "largura": int, "oculta": bool}` (`col`, `:50`). Depois do `montar`, pode ganhar:
- `chip: dict[str, (fundo, texto)]`: o selo colorido (`:19122`);
- `larg_fixa: int`.

Tipos (`:52-54`) e formato na tela (`bap_visual.formatar`, `bap_visual.py:133`):

| `tipo` | Valor na célula | Mostra |
|---|---|---|
| `texto` | `str` | como está |
| `moeda`, `moeda2` | `float` em R$ | `R$ 1.250` / `R$ 1.250,50` |
| `pct`, `pct1` | `float` **de 0 a 100** (`pct_de`, `:344`) | `85%` / `85,3%` |
| `int`, `num`, `num1`, `num2` | `int`/`float` | `1.250` / `1.250,5` |
| `data` | `date`/`datetime` | `19/11/2026` |
| `dia` | `date` | `19/11` |
| `hora` | `str` já formatado (`"08:15"`, `"0:12:30"` ou `"—"`) | como está (Farol de Visita; acrescentado em 25/11/2026, §10.7) |
| `valor` | número | número |

### 3.3 `Celula` e `tons`

- **Tipos vistos nas linhas:** `str`, `int`, `float`, `None`, `date`, `bool` (`vc_markup`) e `dict` (`pv_abertos`).
- **A linha pode ser maior que `colunas`.** Em `pv_abertos` ("Pedidos em aberto"), o índice 25 leva um `dict` interno `{"base", "dcom", "tabela"}`. A tela ignora o que passa do número de colunas. A web deve fazer o mesmo.
- **Tons de linha** (`bap_visual.FUNDOS`, `bap_visual.py:89`): `""`, `"ok"`, `"alerta"`, `"atencao"`, `"info"`, `"azul"`, `"cinza"` e `"grave"`.

### 3.4 `edicao` (exemplo: `_edicao_autorizacao`, `:1543`)

```python
{"arquivo": "RELATORIOS/_AUTORIZACOES", "aba": "", "modulo": "autorizacoes",
 "chave": 3, "so_colunas": [7, 8],
 "campos": [{"campo": "codigo", "rotulo": "CÓD. AUTORIZAÇÃO", "opcoes": [],
             "livre": True, "mantem_caixa": True, "col": 7},
            {"campo": "por", "rotulo": "AUTORIZADO POR",
             "opcoes": ["GERENTE X"], "col": 8}]}
```

- Também pode ter `ao_mudar` (callable). Os campos podem ter `opcoes_de` e `so_se` (callables). Isso aparece em `pl_entregas`, `pl_ncc`, `tm_expositores` e `pl_fretes`.
- Quem grava é a tela (`bap_relatorios.Edicao`, `bap_relatorios.py:4093`).
- Os arquivos digitados são intocáveis (regra 7 do `CLAUDE.md`). A web **não grava** na v1.

### 3.5 Chaves opcionais de tabela (apresentação e exportação)

Vistas no inventário. Todas são opcionais. A tela trata a falta como `False`/`None`.

| Chave | Tipo | Para quê | Onde nasce (exemplo) |
|---|---|---|---|
| `juntas` | `list[{"tabela": Tabela, "titulo": str, "liga": (col_pai, col_filha, sep) \| None, ...}]` | tabelas ligadas embaixo/em cima da principal. Extras: `mostrar`, `larguras`, `peso`, `com_total`, `altura`, `editavel`, `filtro_texto` | `:1874` (pv_pedidos), `:3235` (`_empilhar`), `:7012` (pl_entregas) |
| `juntas_em_cima`, `titulo_tabela`, `sem_rolar_lado` | `bool` / `str` / `bool` | o empilhado GERENTE / SUPERVISORES / VENDEDORES | `_empilhar` (`:3195`) |
| `grupos` | `list[(rotulo, n_colunas)]` | a faixa de cabeçalho agrupado | `vistas_escopo` (`:3534`) |
| `total_de` | **callable** `(linhas_visiveis) -> list[Celula] \| None` | total que segue o filtro (ação, §11.3) | vc_meta (`:3798`), pl_garantias (`:7258`), pl_giro (`:12199`), vc_visitas (`:13808`) |
| `totais_por` | `{"coluna": int, "valores": dict[str, list[Celula]]}` | o total pronto de cada valor de uma coluna, usado quando não há `total_de` (§11.3). As chaves são valores da coluna (ex.: nome de vendedor) | `:4743` (vc_planner) |
| `so_exportar` | `bool` | só no Excel/PDF (fora da tela) | `:9649` (vc_painel) |
| `compacta`, `enxuta`, `zebra`, `letra`, `divisao`, `filtros_fora` | apresentação | | `:1856-1860` |
| `pdf`, `nota_pdf`, `pdf_quebra_antes`, `pdf_pagina` | PDF | | vários |
| `linhas_filtro`, `tons_filtro`, `top_n`, `ordem_top` | o TOP N na tela, todas no filtro | | `:3789` |
| `ordem_exportar` | **callable** | ordem do Excel | vc_planner |
| `cores_celulas` | `list[dict[int, str]]`, um dict por linha: índice da coluna → cor `"#RRGGBB"` | pinta a célula (não a linha). No JSON, a chave `int` vira `str` (§10) | pl_entregas (`:7003`); no Exportar para o RH, `:4512` e `:10728`. Lido em `bap_visual.py:3325` |
| `solicitacao_bap`, `garantia`, `protheus`, `calendario`, `executivo`, `vazio` | marcas de tela específica | | pv_pedidos (`:1888`), pl_garantias, vc_planner, vc_visitas, vc_painel |
| `_por_quem`, `_rot_quem`, `_fotos`, `_testes` | **internas** (começam com `_`) | não fazem parte do contrato | |

## 4. `Kpi` (item de `kpis`)

`kpi(rotulo, valor, cor="neutro", detalhe="", linhas=None)` (`:59`).

| Chave | Tipo | Nota |
|---|---|---|
| `rotulo` | `str` | |
| `valor` | `str` **já formatado** (`moeda`, `br`, `p`); `"—"` sem dado | a web não reformata |
| `cor` | `"neutro" \| "ok" \| "atencao" \| "alerta" \| "info"` | |
| `detalhe` | `str` | a linha pequena |
| `linhas` | opcional: `list[(rotulo, valor, tom)]`, `tom` em `"ok"`, `"atencao"`, `"alerta"` ou `""` | |

```python
{"rotulo": "Pedidos em aberto", "valor": "42", "cor": "neutro",
 "detalhe": "R$ 128.400", "linhas": [("Atrasados", "3", "alerta")]}
```

A barra por estado no cartão sai de `estados_do_cartao(rel, k)` (`:172`). Ela usa `rel["_por_filial"]` quando existe (hoje só `vc_meta`, `:3127`).

## 5. `Grafico` (item de `graficos`)

`graficos_tempo` (`:440`) e os gráficos próprios de cada farol.

| Chave | Tipo | Nota |
|---|---|---|
| `titulo` | `str` | `"Faturamento (R$) · mês a mês 2026"` |
| `rotulos` | `list[str]` | `["JAN", "FEV"]` |
| `series` | `list[{"nome": str, "valores": list[float], "cor": "#RRGGBB", "cores"?: list}]` | |
| `formato` | `"num" \| "moeda" \| "pct" \| "num1"` | |
| opcionais | `largo: bool`, `meta: float \| list`, `rotulo_meta: str`, `rotular: bool \| "nao" \| "nao_zero"`, `linhas: bool`, `linha`, `subrotulos` | `bap_relatorios.py:416-427` |
| `variacao_tabela` | `bool`, opcional | marca o gráfico "Variação % do preço de tabela" (`:17025`). Quem lê é o `_painel_preco` (`:18975`), para pôr o bloco no alto do painel; a tela não lê |
| opcionais de série | `cor_negativo: "#RRGGBB"` (barra com valor < 0, `bap_visual.py:1877`), `rotulos: list[str]` (o texto de cada ponto, ex.: `:17019`) | |

## 6. Painel: `painel`, `painel_titulo`, `insights_painel`, `paineis`, `painel_pre`

### 6.1 `painel` (21 de 29 ids)

```python
{"colunas": (1, 1, 1), "altura_min": 1000,
 "blocos": [{"tipo": "insights", "titulo": "O que o farol diz", "row": 0, "col": 0,
             "rowspan": 2, "linhas": [("alerta", "3 pedidos atrasados.")]},
            {"tipo": "barras", "row": 0, "col": 1, "colspan": 2, "grafico": {...}}]}
```

- **Quem monta:**
  - o padrão: as funções `_painel_*` da tabela `PAINEIS_PADRAO`, que terminam em `painel_farol.montar` (`painel_farol.py:278`);
  - os próprios: `vc_executivo` (`:4149`), `vc_planner` (`_painel_roteirizacao`, `:5017`), `pl_entregas` (`_painel_entregas_exec`, `:7177`), `vc_painel` (`:8752`) e `vc_visitas` (`_painel_visitas`, `:13990`).
- **Bloco:** `{"tipo", "row", "col", "rowspan"?, "colspan"?, ...}`. O desenho de cada tipo está em `bap_relatorios.py:409-470`.

| `tipo` | Campos | Notas |
|---|---|---|
| `insights` | `titulo`, `linhas: list[(tom, texto)]` | tom em `ORDEM_TOM` (`painel_farol.py:35`) |
| `barras` | `grafico: Grafico` | |
| `hbarras` | `titulo`, `rotulos`, `valores`, `formato`, `cores?`, `referencia?` | `painel_farol.ranking` (`:250`) |
| `pizza` / `grupo` | `titulo`, `nome_col`, `linhas`, `total?` | vc_painel (`:8753`) |
| `tabela` | `titulo`, `colunas`, `linhas`, `tons?`, `compacta?`, `grupos?` | `_quadro` (`:8942`) |
| `placar` | `titulo`, `cartoes`, `por_linha` | Visão executiva (`:8776`) |
| `rrm` | `dados` (de `painel_rrm.calcular`), `visao`: `"res"`, `"prod"` ou `"du"` (`painel_rrm.VISOES`, `painel_rrm.py:48`) | vc_painel (`:9639`) |
| `diretor`, `cartoes` | `dados`, `visao?` | a tela ainda desenha, mas o `vc_painel` não emite desde 10/11 |

### 6.2 As outras chaves do painel

- **`painel_titulo`** (`str`, **opcional**): o nome da aba. `"Resumo gerencial"` (`painel_farol.py:378` e os painéis próprios) ou `"Painel executivo"` (`vc_executivo`, `:4180`). O `vc_painel` não põe. Sem a chave, a tela usa `"Painel executivo"` (`bap_relatorios.py:303-304`); a web faz o mesmo.
- **`insights_painel`** (`list[(tom, texto)]`): as frases do painel. O e-mail e os testes leem daqui.
- **`paineis`** (só `vc_painel`, `_abas_do_painel`, `:9002` → `:9647`): `list[{"titulo", "painel", "kpis", "kpis_export"?, "diretor"?}]`. São as abas Painel · resultado / produtividade / por dia útil (RRM), Resumo gerencial, Faturamento etc. Com `paineis`, as tabelas ficam `so_exportar`.
- **`painel_pre`** (só `vc_painel`, `:8786`): `{"titulo": "Visão executiva", "painel": Painel}`.

## 7. Chaves opcionais de topo, por id

| Chave | Tipo | Ids | Onde nasce | Consumidor |
|---|---|---|---|---|
| `capa` | `bool` | 21 faróis | `capa()` (`:408`) | tela: abre no Resumo gerencial |
| `parametros` | `list[{"nome", "valores": list[(valor, rótulo)], "valor", "tipo"?: "flag", "rotulo"?}]` | 24 | `capa()` (`:414`: MÊS e ANO), `:2059`, `:4079`, `:8402`, `:9912`, `:11937`, `:13281`, `:13302`, `:17048-17107`, `:17984` | tela: as caixas de cima; o valor volta em `params` |
| `kpis_faixa` | `bool` | pv_pedidos | `:1863` | tela: cartões em faixa fina |
| `tabelas_seguidas` | `bool` | vc_executivo | `:4181` (e `:10581` no RH) | PDF |
| `estilo`, `faixa`, `eyebrow`, `titulo_curto` | `str` | vc_meta, vc_executivo | `:3094`, `:4380` | PDF/Excel no estilo BAP |
| `_por_filial` | `dict` | vc_meta | `:3127` | `estados_do_cartao` (`:172`). **Interna**, mas sobrevive ao `montar` |
| `insights_rota` | `list[(tom, texto)]` | vc_planner | `:5021` | e-mail da rota, testes |
| `exportar_protheus`, `exportar_base_protheus` | **callable** | vc_planner | `:4761-4762` | botões de exportação |
| `exec_tri` | `dict` (parâmetro TRIMESTRE) | vc_painel | `:8900` | `bap_relatorios.py:3834` |
| `abrir` | `str` (caminho relativo) | vc_visitas | `:13254` | botão ABRIR |
| `campanha_export` | `{"comp", "linhas", "nome_bap"}` | vc_champions | `:17869` | `exportar_campanha` (`:17886`) |
| `_champions` | `{"vendedores": [(cod, nome)], "supervisores": [...], ...}` | vc_champions | `:18437` | `bap_relatorios.py:3104`. **Interna e com nome de pessoa** |
| `garantia` | `{"dados": callable, "produto": callable, "status", "resultados", "cliente_base": callable, "opcoes", "campos_cliente"}` | pl_garantias | `:7472` | tela do ticket |
| `exportar_sem_coordenada`, `importar_preenchidos`, `exportar_correcao`, `exportar_correcao_json` | **callable** | an_divergencias | `:16078-16084` | botões |
| `_eventos`, `_equipe`, `_preco` | interna | — | `:453`, `:3144`, `:17350` | **removidas** pelo `montar` (`_preco` no `_painel_preco`, `:18916`) |

**Fora do `montar`, o mesmo formato:** `exportar_rh` (`:10540`) e `exportar_rh_executivo` (`:4364`) devolvem um relatório com estas chaves a mais:
- `competencia`, `posicao`, `resultado_ate`, `excel_rv`, `periodo`, `uma_pagina`;
- `mecanica`, `resumo_pessoa`, `resumo_desafio`, `rv_pessoa`;
- `tri`, `assinaturas`.

Elas pertencem ao contrato do "Exportar para o RH" (fora desta v1). Quem lê: `bap_visual.py:2469-4059` e `email_parcial.py:157-303`.

## 8. Inventário de 20/11/2026 (bases do repositório; sem dado pessoal)

Rodado com `montar(rid, raiz)` padrão e `hoje` = 20/11/2026, num worktree descartável.

- A coluna "blocos do painel" soma os blocos de `painel`, `paineis[].painel` e `painel_pre.painel`.
- **O tempo é da máquina da rodada** (o contêiner Linux da sessão, não o PC das assistentes). Varia com a máquina, com o cache frio ou quente (§1, efeito colateral) e com o tamanho das bases. Serve para comparar os ids entre si, não como meta de tempo do PC nem do Render.

| id | tabelas | kpis | gráficos | blocos do painel | chaves extras | tempo |
|---|---|---|---|---|---|---|
| pv_pedidos | 2 | 8 | 5 | insights, barras, hbarras | capa, parametros, painel, kpis_faixa | 3,0 s |
| pv_indicadores | 4 | 8 | 2 | — | parametros | 0,2 s |
| farol_pv / farol_vc / farol_pl | 0 | 0 | 3 | insights, barras | capa, parametros, painel | 0,1 s |
| vc_meta | 11 | 6 | 4 | insights, barras, hbarras | capa, parametros, painel, estilo, faixa, eyebrow, titulo_curto, _por_filial | 6,3 s |
| vc_planner | 8 | 6 | 3 | insights, barras, hbarras | capa, parametros, painel, insights_rota, exportar_* | 0,3 s |
| vc_painel | 17 | 7 | 4 | insights, barras, hbarras, pizza, placar, rrm, tabela (soma de `painel`, `paineis` e `painel_pre`; o `painel` sozinho só tem barras e pizza, `:8752-8761`) | capa, parametros, painel, paineis, painel_pre, exec_tri | **26,1 s** |
| vc_base | 8 | 6 | 3 | insights, barras, hbarras | capa, parametros, painel | 2,2 s |
| vc_visitas | 7 | 10 | 3 | barras | capa, parametros, painel, abrir | 0,6 s |
| vc_champions | 7 | 4 | 3 | — | parametros, campanha_export, _champions | 0,2 s |
| pl_giro | 7 | 7 | 5 | insights, barras, hbarras | capa, parametros, painel | 0,5 s |
| pl_entregas | 1 (+1 junta) | 7 | 4 | insights, barras, hbarras, tabela | capa, parametros, painel | 0,2 s |
| pl_garantias | 4 | 6 | 3 | insights, barras, hbarras | capa, parametros, painel, garantia | 0,2 s |
| pl_devolucoes | 5 | 5 | 4 | insights, barras, hbarras | capa, parametros, painel | 0,2 s |
| pl_frw | 1 | 5 | 3 | insights, barras, hbarras | capa, parametros, painel | 0,1 s |
| pl_inadimplencia | 7 | 6 | 6 | insights, barras, hbarras | capa, parametros, painel | 0,1 s |
| pl_ncc | 5 | 7 | 5 | — (sem painel) | capa, parametros | 0,2 s |
| tm_expositores | 4 | 6 | 4 | insights, barras, hbarras | capa, parametros, painel | 0,1 s |
| vc_saldo | 4 | 4 | 4 | insights, barras, hbarras | capa, parametros, painel | 0,3 s |
| vc_markup | 11 | 7 | 5 | insights, barras, hbarras | capa, parametros, painel | 0,3 s |
| vc_preco | 5 | 6 | 6 | insights, barras, hbarras | capa, parametros, painel | 0,2 s |
| an_divergencias | 3 | 7 | 0 | — | exportar_correcao*, exportar_sem_coordenada, importar_preenchidos | 0,3 s |
| pv_abertos / pv_faturados / pv_excluidos / pl_fretes (legado) | 1 a 4 | 4 a 6 | 0 a 1 | — | — | 0,2 s |
| vc_executivo (legado) | 6 | 6 | 0 | barras, hbarras, tabela | painel, parametros, tabelas_seguidas | 0,2 s |
| an_resumo (legado) | 6 | 5 | 2 | insights, barras, hbarras | capa, parametros, painel | 0,5 s |

## 9. Consumidores (quem chama `montar`) e o que cada um lê

| Consumidor | Chamada | Lê |
|---|---|---|
| `bap_relatorios.py:176` (tela) | `montar(rid, AQUI, log=..., params=..., tela=True)` | tudo |
| `painel_diretor.py:268` | `vc_meta`, `vc_markup`, `vc_saldo`, `vc_visitas`, `pl_inadimplencia`, `pl_giro` | `tabelas` (pelo título), `kpis` |
| `email_inadimplencia.py:444` | `pl_inadimplencia` | `tabelas`, `kpis` |
| `bap_analista.py:1469`, `:1516` | `an_resumo`, `vc_saldo` | `tabelas`, `kpis` |
| `smoke_relatorios.py` | vários | o contrato inteiro |

**Acoplamento por título:** `painel_diretor`, `painel_rrm`, `painel_farol.tabela_de` (`painel_farol.py:388`) e os e-mails acham a tabela pelo `titulo` (ou pelo prefixo `titulo + " ("`) e a coluna pelo `nome`. **Trocar o título de uma tabela ou o nome de uma coluna é mudança de contrato.**

## 10. Regras do contrato para a web (v1)

O contrato tem duas partes (ADR 0001, §4.6):
- a **parte dado**: tudo o que é serializável. Vai ao navegador como JSON;
- a **parte ação**: os callables. Ficam no servidor. A §11 diz, para cada um, a assinatura, o retorno e o que a web v1 faz.

1. **Serializável:** só as chaves das §2 a §7 que não estão marcadas como callable ou interna. São callables (a parte ação, §11):
   - `detalhe_pedido`, `kpis_de`, `total_de`, `recortes[][1]` (quando função), `ordem_exportar`;
   - `edicao.ao_mudar`, `edicao.campos[].opcoes_de` e `so_se`;
   - `garantia.dados`, `garantia.produto`, `garantia.cliente_base`;
   - `exportar_*` e `importar_preenchidos`.

   A web chama o núcleo no servidor e manda ao navegador só a parte serializável. Na conversão:
   - `date`/`datetime` viram ISO (`AAAA-MM-DD`);
   - tupla vira lista;
   - **chave `int` de dict vira `str`** (o `json.dumps` faz isso sozinho): em `cores_celulas`, `{10: "#B3261E"}` chega como `{"10": "#B3261E"}`. O navegador converte de volta para o índice da coluna;
   - o recorte por função vira só o rótulo (§11.4).
2. **Chaves com `_`** são internas: nunca vão para a web.
3. **`kpis[].valor` já vem formatado.** As células vêm cruas e o `tipo` da coluna diz o formato (§3.2).
4. **Dado pessoal:** as linhas, o `_champions`, as chaves de `totais_por` e os `campos`/`subtitulo` do `detalhe_pedido` trazem nomes e códigos de clientes e vendedores. A web aplica a regra 6 do `CLAUDE.md` (sem dado pessoal em log ou print). Quem vê o quê é decisão da T-0006.
5. **Leitura pura:** a web deve chamar `montar` sem gravar nas bases (risco R2). Duas frentes, e as duas precisam estar resolvidas:
   - **o histórico do Diretor** (`painel_diretor_hist.json`): pedido ao modulo-farois para a T-0006, com `gravar_hist=False` levado do `montar` até a chamada de `relatorios_nucleo.py:9608` (ou só o robô grava). **Até a correção, a web não chama `vc_painel`;**
   - **os caches** (lista na §1): a T-0006 escolhe entre
     - **raiz gravável só nas pastas de cache**: a exceção `atual/**/_CACHE_RELATORIOS/**` da ADR 0001 (§4.1), até chegar a pasta configurável (`BAP_CACHE_DIR`). O `_leitura_analitico.pkl` fica **fora** dessa exceção (está em `RELATORIOS/Visitas/ANALITICO/`) e precisa entrar no mesmo pedido, ao modulo-rota (`visitas_nucleo.py`);
     - **cache pré-montado na própria web**: um aquecimento (`montar` dos ids da onda) logo depois de o pacote ser validado, antes de trocar o ponteiro `atual`. Cache montado no PC e enviado **não** vale: a web nunca abre pickle vindo de fora (ADR 0001, §4.1);
     - o bytecode (`SISTEMA BAP/cache/`): `PYTHONPYCACHEPREFIX` apontado para fora do código e do pacote, sem mudar código.

### 10.1 Forma "farol" no pacote web (modelo M2, T-0017)

Acrescentada em 24/11/2026 (T-0017; spec R-20261124-174526-po; desenho R-20261124-174958-gerente-projetos; autorização R-20261124-175008-alexandre). No M2 (ADR 0001, Adendo 1) o PC monta e manda o JSON pronto; a web não roda o `montar` nem callable nenhum. **Mudança compatível: o contrato continua na v1** (`versao_contrato = 1`).

**Onde fica:** no pacote do 4f (`bap_automation.montar_pacote_web`), em `relatorios[rid]`, ao lado do `vc_painel`. O topo do pacote não muda (`versao_contrato`, `gerado_em`, `ano`, `mes`, `relatorios`). Sem a chave `forma`, o relatório segue a forma "abas" do `vc_painel` (T-0014: `{"titulo", "abas", "avisos"?}`), que não muda.

```python
relatorios["pl_inadimplencia"] = {
    "forma": "farol",
    "titulo": "Farol de Inadimplência",
    "kpis": [{"rotulo": "Em atraso", "valor": "R$ 12.345", "cor": "alerta",
              "detalhe": "18 títulos"}],
    "painel": {"blocos": [
        {"tipo": "insights", "titulo": "O que o farol diz", "row": 0, "col": 0,
         "linhas": [["alerta", "3 títulos com mais de 90 dias."]]},
        {"tipo": "barras", "row": 0, "col": 1, "grafico": {...}},
        {"tipo": "hbarras", "titulo": "Em atraso por estado", "row": 1, "col": 0,
         "rotulos": ["AM", "PA"], "valores": [9000.0, 3345.0], "formato": "moeda"}]},
    "insights_painel": [["alerta", "3 títulos com mais de 90 dias."]],
    "avisos": [],
    "recortes": {"AM": {"kpis": [...]}, "PA": {"kpis": [...]}},
    "baixado_em": "2026-11-24T07:12:00-04:00",
}
```

| Chave | Tipo | Regra |
|---|---|---|
| `forma` | `"farol"` | obrigatória; marca esta forma |
| `titulo` | `str` | o `rel["titulo"]` do PC |
| `kpis` | `list[Kpi]` (§4) | os cartões de cima **sem filtro**, iguais ao `rel["kpis"]` do PC (BAP inteira), com o mini-gráfico por estado em `estados` quando o PC o desenha (abaixo) |
| `painel` | `{"blocos": list[Bloco]}` (§6.1) | os blocos do `rel["painel"]` do PC, no mesmo formato, só filtrados (abaixo). `colunas` e `altura_min` podem ir; a web pode ignorar |
| `insights_painel` | `list[[tom, texto]]` (§6.2) | igual ao PC |
| `avisos` | `list[str]` (§2) | os do PC; o robô pode acrescentar (ex.: bloco tirado) |
| `recortes` | `{"<UF>": {"kpis": list[Kpi]}}` | opcional. UF = 2 letras maiúsculas. **Só os kpis** por estado (abaixo). Atenção: é chaveado direto pela UF, sem o `{"uf": ...}` da forma "abas" |
| `baixado_em` | `str` ISO 8601 com fuso de Manaus (`-04:00`) ou `null` | a hora em que a base do farol foi baixada do ERP, **não** a hora em que o pacote foi montado (essa é o `gerado_em` do topo do pacote). A tela mostra os dois |
| `kpis_faixa` | `true` ou ausente | opcional. Igual ao `rel["kpis_faixa"]` do PC (`relatorios_nucleo.farol_pedidos`; hoje só o Farol de Pedidos, `pv_pedidos`): os cartões de cima numa faixa fina, em vez da grade de cartões (`bap_relatorios.py`, `_kpis_em_faixa`). Só muda o desenho; os `kpis` são os mesmos. Ausente = grade de cartões |

**Filtro (o que sai do `rel` do PC):**
- só as chaves da tabela acima (mais `tabelas` e `cobranca` no `pl_inadimplencia`, §10.6, e `tabelas` no `pv_pedidos`, `pl_entregas` e `vc_visitas`, §10.7). Fora: `tabelas` (nos outros faróis), `juntas` (fora de `tabelas`, §10.7), `graficos` (os gráficos que a web mostra vêm dentro dos blocos do painel), `paineis`, `painel_pre`, `parametros`, `capa`, `params_usados`, `fonte`, `subtitulo`;
- nenhum callable (§10, item 1; §11);
- nenhuma chave que comece com `_`, em qualquer nível;
- nunca `edicao`, `editar` nem `abrir`, em qualquer nível. **A web recusa o pacote** que trouxer uma delas (dado digitado intocável, regra 7 do `CLAUDE.md`);
- conversão de tipos do §10, item 1 (tupla vira lista; data vira ISO).

**Blocos do painel nesta entrega:** a web desenha `insights`, `barras` e `hbarras`; os cartões vêm da chave `kpis` (não há bloco `tipo: "kpis"` no §6.1). Bloco de outro tipo (`tabela`, `pizza`, `grupo`, `placar`...) é aceito no pacote e a web mostra no lugar dele "ainda não disponível na web". O `tabela` entra na entrega do Farol de Entregas (acréscimo compatível, v1).

**Nome de pessoa (D1 decidida, R-20261124-175838-alexandre, "2 A"):**
- nome de vendedor e de supervisor **vai** nos gráficos (ex.: hbarras "Em atraso por vendedor"), como o gerente vê no PC. A chave do robô fica `bap_automation.WEB_GRAFICOS_COM_NOME = True`;
- nome de cliente e CNPJ **nunca** vão ao Render nesta fase (regra 6 do `CLAUDE.md`), em nenhum nível: nem em bloco, nem em `kpis[].detalhe`/`linhas`, nem em frase de `insights`/`insights_painel`. A frase "Maiores devedores: ..." do `_painel_inadimplencia` (lista clientes) sai das duas listas no PC, antes do envio;
- as tabelas (`tabelas`, `juntas` e o bloco `tabela` com cliente) ficam fora ("3 A"). Tabela com cliente na web só numa onda futura, com ADR própria.
- **Exceção (ADR 0001, adendo 3):** no `pl_inadimplencia`, código, nome, cidade e WhatsApp de cliente vão **só** em `tabelas` e `cobranca` (§10.6). Cartões, blocos e `insights` continuam sem nome de cliente. CNPJ nunca vai.
- **Exceção (ADR 0001, adendo 5):** no `pv_pedidos`, `pl_entregas` e `vc_visitas`, código e nome de cliente vão **só** em `tabelas` (§10.7), limpos de CPF/CNPJ. Telefone, e-mail, contato e CNPJ nunca vão.

**Mini-gráficos por estado dos cartões:** vão no pacote, em `kpis[i]["estados"] = {"barras": [[UF, numero, "texto", "% na barra", "tom"], ...], "legenda": ""}`, **só** nos cartões que o PC desenha assim (`estados_do_cartao`, §4). `numero` é `float` (ou `null` sem dado), `texto` é o valor já formatado, `"% na barra"` é o texto da barra (pode ser `""`) e `tom` segue o §4 (`"ok"`, `"atencao"`, `"alerta"` ou `""`). Cartão sem mini-gráfico não leva a chave `estados` (ou leva `null`). É a mesma forma das barras que a T-0014 já lê (`bap_automation.recortes_por_uf`).

**Filtro por estado (RN-GER-006, estado = filial da nota):** muda **só os kpis**. O PC calcula `recortes[UF].kpis` com o `kpis_de` da tabela do farol sobre as linhas da filial daquele estado (o mesmo cálculo da tela, §11.2), e a web só troca os cartões. Os blocos do painel ficam da BAP inteira, e a tela avisa, com o estado escolhido, que só os cartões seguem o filtro (o texto é da web: `web/app/render.py`, `AVISO_UF`). Estado sem recorte: a web mostra "—" nos cartões, nunca o número da BAP inteira.

**Versão e ordem de publicação:** a web antiga recusa `rid` fora do `ACEITOS` (`web/app/pacotes.py`). Por isso a **web publica antes** (aceita o `rid` novo e a forma "farol") e o **robô depois** (passa a mandar o farol). A versão fica em 1. Chave nova nesta forma = acréscimo compatível; renomear ou tirar chave = v2 com ADR.

### 10.6 Títulos, Por cliente e "Cobrar no WhatsApp" (só `pl_inadimplencia`, T-0017)

Acrescentada em 24/11/2026 e revista em 25/11/2026 (revisão do PR #56). Fontes: ADR 0001, adendo 3; pedido R-20261124-181913-alexandre; decisões R-20261124-192008-alexandre ("1 A … 7 A"); RN-POS-001 a RN-POS-004. **Acréscimo compatível: o contrato continua na v1** (`versao_contrato = 1`). Vale sobre o §10.1, **só** em `relatorios["pl_inadimplencia"]`. Em qualquer outro `rid`, `cobranca` continua proibida, e `tabelas` também, fora os três faróis do §10.7; a web recusa o pacote.

**Como citar:** os itens numerados do §10 se citam "§10, item N" (ex.: `web/app/pacotes.py:202`, "chaves com `_`" = §10, item 2). As subseções são §10.1 (forma "farol"), §10.6 (esta), §10.7 (as abas de Pedidos, Entregas e Visita) e §10.8 (o formato 2 do pacote, por farol). Os números 10.2 a 10.5 não são usados como subseção.

Donos: o PC monta (modulo-posvenda: `cobranca_whatsapp.pacote_web`, `historico_origem` e `importar_web`; modulo-robo: o 4f). A web valida e desenha (modulo-web).

#### 10.6.1 Chaves novas no farol

```python
relatorios["pl_inadimplencia"] = {
    "forma": "farol", ...,                 # as chaves do §10.1, sem mudança
    "tabelas": [TabelaWeb("Títulos"), TabelaWeb("Por cliente")],
    "cobranca": {...},                     # §10.6.3
}
```

| Chave | Tipo | Regra |
|---|---|---|
| `tabelas` | `list[TabelaWeb]` (§10.6.2) | opcional. Exatamente as 2 tabelas, nesta ordem: `"Títulos"` e `"Por cliente"` |
| `cobranca` | `dict` (§10.6.3) | opcional. Vai junto com `tabelas`: as duas ou nenhuma |

Sem as duas chaves, o farol se comporta como no §10.1 (robô antigo).

**Pacotes guardados no Render ("3 A"):** a web passa a guardar os **7** últimos pacotes, de qualquer conteúdo (hoje guarda 15: `web/app/pacotes.py`, `GUARDAR = 15` → `GUARDAR = 7`). No formato 2 (§10.8.2), são os 7 últimos **lotes**.

#### 10.6.2 `TabelaWeb`: a parte dado da tabela do PC

Chaves (e só elas):

| Chave | Tipo | Regra |
|---|---|---|
| `titulo` | `str` | `"Títulos"` ou `"Por cliente"`, com acento, igual ao PC |
| `colunas` | `list[{"nome": str, "tipo": str, "largura"?: int, "larg_fixa"?: int, "oculta"?: bool, "chip"?: Chip}]` | **exatamente** a lista abaixo, na ordem e com o mesmo `tipo` e `oculta` (o bloco de status é opcional, abaixo) |
| `linhas` | `list[list[Celula]]` | uma célula por coluna (o mesmo tamanho de `colunas`). Célula: `str`, `int`, `float` ou `null`; data em ISO `"AAAA-MM-DD"` |
| `tons` | `list[str]` | um por linha, como o PC entrega. No `pl_inadimplencia` vêm **todos `""`**: o `montar` (`_sinal_nas_colunas`) tira a cor da linha nos faróis fora de `LINHA_PINTADA` e põe o selo na coluna (`chip`). A web aceita qualquer valor do §3.3 e pinta a linha só quando não é `""` |
| `total` | `list[Celula] \| null` | a linha de total do PC, sem a célula de TELEFONE |
| `filtros` | `list[str \| {"coluna", "padrao"?, "multi"?}]` | os do PC (§3.1); só citam colunas da lista abaixo |

**`Chip`** (o selo colorido da célula, §3.2), como o PC entrega:
- forma: `{"<VALOR>": [fundo, texto]}`, com `fundo` e `texto` em `"#RRGGBB"` (no PC é tupla; no JSON vira lista). É o `relatorios_nucleo.CORES_SINAL` inteiro;
- quem leva: só colunas de `COLUNAS_SINAL`; nesta tabela, `SITUAÇÃO`, `FAIXA` e `STATUS`, e só quando alguma das primeiras 2000 linhas tem valor que é chave do `CORES_SINAL`. Coluna sem selo não leva a chave. Em outra coluna, a web recusa;
- significado: a célula cujo texto, sem espaços nas pontas e em maiúsculas, é chave do `chip` aparece como selo com aquele fundo e aquela cor de letra. As outras células da coluna aparecem como texto comum. As cores são de alerta (vermelho: ex. `VENCIDO`, `INADIMPLENTE`, `+180 DIAS`), atenção (amarelo: ex. `VENCE HOJE`, `91-180 DIAS`) e ok (verde: ex. `EM DIA`, `NO PRAZO`);
- com o `chip` vem `larg_fixa` (a largura em que o selo não corta). A web pode usar ou ignorar.

**Fora, sempre:** `edicao`, `editar`, `abrir`, `detalhe`, `kpis_de`, `recortes`, `exportar_*`, chave com `_` e qualquer callable. Nesta entrega, a tabela da web não tem cartões que seguem o filtro nem recortes.

**Colunas permitidas.** A regra: as colunas da tabela do PC **depois do `montar`**, **menos TELEFONE**, na mesma ordem e com o mesmo `tipo` e `oculta`. O `montar` (`_status_nas_tabelas` e `_so_status`, com `STATUS_NAS_TABELAS["pl_inadimplencia"]`) põe três colunas de status logo depois de NOME:
- `STATUS PROTHEUS` (oculta);
- `STATUS` (o STATUS PLANNER renomeado: ATIVO/INATIVO);
- `SITUAÇÃO PLANNER` (oculta).

Não são dado pessoal e vão no pacote. A web não desenha coluna com `oculta: true`, mas a célula vem na linha.

**O bloco de status é opcional, as três juntas:** se o status falha no PC, o `_status_nas_tabelas` só põe um aviso, e a tabela sai sem as três colunas. Por isso a web aceita a tabela **com as três juntas, na posição e na ordem de baixo, ou sem nenhuma delas**. Qualquer outra combinação (uma ou duas das três, ou fora da posição) é recusada. As outras colunas são sempre obrigatórias, na ordem do PC. Sem o bloco: "Títulos" com 17 colunas e "Por cliente" com 16.

Lista conferida no `main` em `c8a9267` (nome e tipo):
- **"Títulos"** (20): `SITUAÇÃO` texto · `FAIXA` texto · `FILIAL` texto · `NF` texto · `PARC.` texto · `EMISSÃO` data · `VENCIMENTO` data · `DIAS ATRASO` int · `CLIENTE` texto · `NOME` texto · `STATUS PROTHEUS` texto (oculta) · `STATUS` texto · `SITUAÇÃO PLANNER` texto (oculta) · `CIDADE` texto · `UF` texto · `VENDEDOR` texto · `SUPERVISOR` texto · `CONDIÇÃO` texto · `VALOR` moeda · `SALDO` moeda.
- **"Por cliente"** (19): `SITUAÇÃO` texto · `FAIXA` texto · `CLIENTE` texto · `NOME` texto · `STATUS PROTHEUS` texto (oculta) · `STATUS` texto · `SITUAÇÃO PLANNER` texto (oculta) · `CIDADE` texto · `UF` texto · `VENDEDOR` texto · `SUPERVISOR` texto · `TÍTULOS VENCIDOS` int · `EM ATRASO` moeda · `MAIOR ATRASO` int · `A VENCER` moeda · `PRÓX. VENCIMENTO` data · `LIMITE` moeda · `PEDIDO EM ABERTO` moeda · `ÚLTIMA COMPRA` data.

**O PC confere antes de mandar:** o `pacote_web` (com o 4f) confere as duas tabelas por estas mesmas regras. Se não baterem, o farol vai **sem** `tabelas` e `cobranca` (cai no §10.1), com aviso no log sem dado pessoal, e os outros relatórios do pacote seguem.

**A web recusa o pacote inteiro** (com o motivo no log, sem dado pessoal; é a defesa, caso o PC não tenha conferido) quando:
- o `titulo` não é um dos dois;
- a lista de colunas não é igual à de cima (nome, ordem, `tipo` e `oculta`, com o bloco de status inteiro ou ausente);
- há `chip` fora de `SITUAÇÃO`, `FAIXA` e `STATUS`. Se a coluna mudar no PC, primeiro muda este contrato (acréscimo, PR do engenheiro-software), depois o código;
- aparece coluna `TELEFONE`, `CNPJ`, `CPF`, `E-MAIL` ou `EMAIL`;
- uma linha tem número de células diferente do número de colunas;
- há chave proibida.

`CLIENTE` é o código-loja do PC (ex.: `"001234-01"`). CNPJ não vai ("2 A").

**NOME sem documento (só no site; RN-POS-004, "CNPJ não vai ao site"):** a coluna `NOME` das duas tabelas vai com o texto de `cobranca_whatsapp.nome_sem_documento(nome)`, que tira o CPF/CNPJ do começo do nome quando o cadastro o traz ali. O PC continua igual: as abas do Tkinter mostram o nome como está. A "igualdade" com o PC vale com essa troca na coluna `NOME`.

**Igualdade:** célula a célula, a tabela da web é a do PC depois do `montar`, sem a coluna TELEFONE, com os mesmos `tons` e o mesmo `chip` de cada coluna. O `testes` compara.

#### 10.6.3 Bloco `cobranca`

```python
"cobranca": {
    "gerado_em": "2026-11-24T08:07:00-04:00",  # quando o PC montou a fila
    "web_epoca": "b7e1c0d2a4f94e0f8a51c3d2e6f70a19",  # época do diário do site
    "web_ate_seq": 41,          # §10.6.3, definição única abaixo
    "dias_recente": 7,          # cobranca_whatsapp.DIAS_RECENTE (RN-POS-002)
    "modelo": "Olá, {cliente}! ...",            # cobranca_whatsapp.MODELO
    "fila": [{
        "cod": "001234-01", "nome": "CLIENTE FICTICIO LTDA",
        "nome_msg": "FICTICIO", "cidade": "MANAUS", "uf": "AM",
        "vendedor": "VENDEDOR FICTICIO", "supervisor": "SUPERVISOR FICTICIO",
        "em_atraso": 1234.5, "maior": 35,
        "whatsapp": "5592900000000", "aviso": "",
        "titulos": [{"nf": "12345", "parc": "1", "venc": "2026-10-20",
                     "dias": 35, "saldo": 1234.5}],
        "mensagem": "Olá, FICTICIO! Tudo bem? ...",
        "ultimo": {"quando": "2026-11-21 10:15:00", "acao": "ENVIADO",
                   "origem": "PC"},
    }],
}
```

| Chave | Tipo | Regra |
|---|---|---|
| `gerado_em` | `str` ISO 8601 `-04:00` | a hora em que o robô montou a fila, **depois** de importar o diário do site. É o "hh:mm" do aviso "situação do PC até hh:mm" |
| `web_epoca` | `str` | a `epoca` do diário do site (§10.6.5) a que `web_ate_seq` se refere. `""` quando o robô nunca puxou o diário |
| `web_ate_seq` | `int` | **definição única:** o maior `seq` da época `web_epoca` cujo registro já estava gravado no `COBRANCA_WEB.csv` quando a fila foi montada, **tenha a confirmação dado certo ou não**. `0` quando nenhum |
| `dias_recente` | `int` | `7` |
| `modelo` | `str` | informativo: o modelo da mensagem do PC. A web **não** refaz a mensagem; usa a `mensagem` pronta |
| `fila` | `list[ItemFila]` | `cobranca_whatsapp.fila(...)` (RN-POS-001): só cliente INADIMPLENTE com título VENCIDO, do maior `em_atraso` para o menor |

`ItemFila` (as chaves de `cobranca_whatsapp.fila`, **sem `telefone_cad`**, mais `mensagem` e `ultimo`):

| Chave | Tipo | Regra |
|---|---|---|
| `cod` | `str` | código-loja, igual à coluna CLIENTE |
| `nome` | `str` | NOME da aba "Por cliente", sem o CPF/CNPJ do começo (`cobranca_whatsapp.nome_sem_documento`, RN-POS-004), igual à coluna `NOME` do site |
| `nome_msg` | `str` | o nome usado na mensagem (fantasia do cadastro, ou `nome`) |
| `cidade`, `uf`, `vendedor`, `supervisor` | `str` | da aba "Por cliente" |
| `em_atraso` | `float` | EM ATRASO |
| `maior` | `int` | MAIOR ATRASO (dias) |
| `whatsapp` | `str` | o número de `cobranca_whatsapp.celular()` (RN-POS-001): `"55"` + DDD + **9 dígitos (celular) ou 8 dígitos (fixo)**. O fixo vai preenchido, com o `aviso` "telefone fixo: pode não ter WhatsApp". O campo só fica `""` quando o número é inválido (curto), repetido (ex.: `99 99999999`) ou ausente, sempre com `aviso`. **O único lugar do pacote com telefone** |
| `aviso` | `str` | o aviso do `celular()` (`""` quando é celular válido) |
| `titulos` | `list[{"nf": str, "parc": str, "venc": "AAAA-MM-DD", "dias": int, "saldo": float}]` | os títulos VENCIDOS do cliente, do maior `dias` para o menor |
| `mensagem` | `str` | `cobranca_whatsapp.mensagem(item, modelo)`, pronta. A pessoa pode editar na tela; o texto editado **não** é guardado |
| `ultimo` | `{"quando": "AAAA-MM-DD HH:MM:SS", "acao": "ENVIADO" \| "PULADO", "origem": "PC" \| "WEB"} \| null` | vem de `cobranca_whatsapp.historico_origem(raiz) -> {cod: (quando, acao, maquina)}`: o último registro do cliente em qualquer `COBRANCA_*.csv`. `origem = "WEB"` quando `maquina == "WEB"`; senão `"PC"`. `null` = nunca cobrado. O `historico()` e a janela do PC não mudam |

**A situação na tela** (RN-POS-002) sai de `ultimo` e de `dias_recente`, calculada pela web com o dia de hoje em Manaus: `ENVIADO HOJE`, `ENVIADO dd/mm` (menos de 7 dias), `PULADO HOJE` ou nada. Antes, a web junta ao `ultimo` os registros do próprio diário daquele cliente que o PC ainda não viu, e vale o de `quando` maior:
- se `web_epoca` é a época atual do diário: os registros com `seq > web_ate_seq`;
- se não é (diário recomeçado, ou `web_epoca` vazia): **todos** os registros do diário.

A tela mostra "situação do PC até hh:mm" (o `gerado_em`).

**Quem recebe o quê** (RN-POS-004, "1 A"; o corte é no servidor, antes do HTML):

| Perfil | Cartões e gráficos | `tabelas` | `cobranca` e o botão |
|---|---|---|---|
| `admin`, `pos_venda` | sim | sim | sim |
| `gerente` | sim | sim | **não** (sem telefone e sem botão) |
| `diretor` e os outros que veem o farol | sim | não | não |

- Pedido de aba ou de ação fora do perfil = **403**, com teste por perfil.
- Sem exportar tabela, fila ou diário ("6 A").
- Página com tabela ou fila: `Cache-Control: no-store` e `<meta name="robots" content="noindex">`.
- Registro de acesso em `<BAP_WEB_DADOS>/acessos/`, guardado por 90 dias [SUPOSIÇÃO: 90 dias, a confirmar com o Alexandre]: login, rid, aba, ação e hora, sem cliente nem telefone.

#### 10.6.4 Rota do site: `POST /farol/pl_inadimplencia/cobranca`

- Sessão com login (cookie); **não aceita Bearer**. Perfil `admin` ou `pos_venda`, senão 403. CSRF obrigatório no campo `csrf` (o mesmo da sessão, como nas outras rotas POST); sem ele, 403.
- Corpo `application/x-www-form-urlencoded`:
  - `csrf`;
  - `pacote_sha`: o sha256 (hex) do pacote com que a página foi desenhada (a página manda sempre). É o sha256 dos **bytes do arquivo guardado** em `<BAP_WEB_DADOS>/pacotes/<nome>.json`, como a web gravou (depois do `_enxuto` e com o `recebido_em`), e não do corpo recebido do robô: assim a web recalcula o valor a qualquer momento;
  - `cliente`: o `cod` do item;
  - `acao`: `ENVIADO` ou `PULADO` (senão 400);
  - `telefone`: opcional, só com `ENVIADO`. É o número corrigido na tela ("5 A"), normalizado pelo `celular()`: celular ou fixo são aceitos. Se o `celular()` devolve `""`, a resposta é 400. Vale só para esse envio. O site é mais estrito que o PC, que aceita o número digitado sem normalizar.
- **De onde sai o item (o registro não se perde quando o pacote troca):**
  1. do pacote `pacote_sha`, se ele ainda está entre os 7 guardados e tem o `cliente` na fila;
  2. senão, do pacote vigente, se ele tem o `cliente` na fila;
  3. senão, **404** "abra o farol de novo". Isso só acontece se o pacote da página já saiu dos 7 guardados e o cliente saiu da fila.

  O `em_atraso` e o `titulos` (a quantidade) do registro saem desse item, nunca do navegador. O `pacote_sha` gravado é o do pacote de onde o item saiu.
- **ENVIADO precisa de número:** vale o `telefone` digitado (válido) ou, sem ele, o `whatsapp` do item. Se os dois estão vazios, a resposta é **400** e nada é gravado. `PULADO` não pede número.
- Clique duplo: o mesmo `usuario` + `cliente` + `acao` em menos de 60 s não grava de novo. A resposta traz o registro original com `"repetido": true`.
- Resposta 200 JSON: `{"ok": true, "seq": int, "id": str, "situacao": "ENVIADO HOJE" | "PULADO HOJE", "repetido": bool}`.
- O link `wa.me`/`whatsapp://` é montado no navegador com o número e o texto da tela. O servidor não chama nenhuma API do WhatsApp.

#### 10.6.5 Diário do site: `<BAP_WEB_DADOS>/cobranca/`

**Arquivos:**
- `COBRANCA_WEB_<AAAA-MM>.jsonl`: um por mês (o mês de `quando`). UTF-8, **um objeto JSON por linha**, só acréscimo, com `fsync` depois de cada linha. Nenhuma linha é alterada nem apagada; a limpeza é **por arquivo inteiro** (abaixo).
- `estado.json`: o estado do diário, gravado de forma atômica (arquivo temporário + `fsync` + `os.replace`):
  `{"epoca": str, "ultimo_seq": int, "confirmado_ate": int, "confirmado_em": "AAAA-MM-DD HH:MM:SS", "arquivos": {"COBRANCA_WEB_<AAAA-MM>.jsonl": {"maior_seq": int, "confirmado_em": "AAAA-MM-DD HH:MM:SS" | null}}}`.
  - O contador de `seq` mora aqui (`ultimo_seq`). Ele sobrevive à limpeza dos jsonl e nunca volta atrás dentro da mesma época.
  - **`epoca`**: `uuid4().hex`, criada quando o `estado.json` não existe (primeiro uso ou disco perdido). Sem `estado.json` e sem jsonl, o `seq` recomeça em 1, numa época nova.
  - Se há jsonl sem `estado.json`, a web não inventa estado: cria época nova e começa o `seq` acima do maior `seq` dos jsonl que ainda existem.

**Registro** (uma linha do jsonl):

```json
{"seq": 42, "id": "3f2b8c1e-6a0d-4c1b-9e7a-2d5f0b1c4a9e", "quando": "2026-11-24 15:02:11", "usuario": "login.web", "cliente": "001234-01", "telefone": "5592900000000", "em_atraso": 1234.5, "titulos": 2, "acao": "ENVIADO", "pacote_sha": "9a1c...e0"}
```

| Campo | Tipo | Regra |
|---|---|---|
| `seq` | `int` | de `estado.ultimo_seq + 1`; cresce de 1 em 1 dentro da época, nunca reaproveitado |
| `id` | `str` | `uuid4` do servidor, texto com hífens. É a chave de idempotência no PC |
| `quando` | `str` `"AAAA-MM-DD HH:MM:SS"` | hora de Manaus (`TZ=America/Manaus` obrigatório), no formato do PC (`historico` compara texto) |
| `usuario` | `str` | o login do site |
| `cliente` | `str` | o `cod` do item |
| `telefone` | `str` | `ENVIADO`: o número usado (`55` + DDD + 8 ou 9 dígitos, nunca vazio). `PULADO`: o `whatsapp` do item, como o `registrar` do PC (pode ser `""`) |
| `em_atraso` | `float` | do item (§10.6.4) |
| `titulos` | `int` | `len(item["titulos"])` |
| `acao` | `"ENVIADO" \| "PULADO"` | |
| `pacote_sha` | `str` | o sha256 (hex) de onde o item saiu: no formato 2, o `sha256` do farol `pl_inadimplencia` no índice (§10.8.6); no formato 1, o do pacote inteiro |

**Retenção ("3 A"), por arquivo:**
- Só arquivo de **mês já fechado** pode sair.
- `arquivos[<nome>].maior_seq` é o maior `seq` do arquivo; num mês fechado, ele não muda mais (é o `maior_seq` final).
- **A rotina de limpeza** roda em todo `POST /api/cobranca/confirmar` aceito (200, mesmo o repetido) e na partida do app. Ela faz, nesta ordem:
  1. para todo arquivo de **mês fechado** (em Manaus) com `maior_seq <= confirmado_ate` e `confirmado_em` nulo: grava `confirmado_em` = agora. Isso cobre os dois casos: a primeira confirmação que alcança o `maior_seq` final, e o mês que fecha já coberto por uma confirmação anterior;
  2. apaga os arquivos com `confirmado_em` de 30 dias ou mais e tira a entrada deles de `arquivos` (o `ultimo_seq` fica);
  3. grava o `estado.json` (atômico) só se algo mudou.
- Cada linha fica, portanto, **no mínimo** 30 dias depois de confirmada.
- Arquivo de mês aberto nunca é apagado.
- Arquivo com linha não confirmada nunca é apagado.

#### 10.6.6 API do robô (Bearer `BAP_WEB_TOKEN`, só HTTPS)

- Mesma autenticação do `POST /api/pacote`: `Authorization: Bearer <BAP_WEB_TOKEN>`. Sem ele ou errado = 401 com `WWW-Authenticate: Bearer`. **Não aceita cookie de sessão.**
- Respostas em `application/json`.

**`GET /api/cobranca?desde=<seq>`**
- `desde`: `int >= 0`; ausente = 0; inválido = 400.
- 200: `{"epoca": str, "linhas": [Registro, ...], "ate_seq": int, "mais": bool}`.
  - `epoca`: a época atual do diário (§10.6.5);
  - `linhas`: os registros guardados com `seq > desde`, em ordem de `seq`, no formato do §10.6.5, no máximo 1000;
  - `ate_seq`: o maior `seq` devolvido, ou `desde` se `linhas` vier vazia;
  - `mais`: `true` quando há mais registros depois de `ate_seq`. O robô chama de novo com `desde = ate_seq`.
- Não muda nada no servidor.

**`POST /api/cobranca/confirmar`**, corpo `application/json` `{"epoca": str, "ate_seq": int}`
- Marca como confirmados todos os registros com `seq <= ate_seq`.
- Idempotente: confirmar de novo o mesmo valor, ou um menor, responde 200 e não muda `confirmado_ate`. A rotina de limpeza do §10.6.5 roda do mesmo jeito; ela não conta como mudança para a idempotência.
- Erros:
  - `epoca` diferente da atual = 409 `{"erro": "epoca"}`;
  - `ate_seq` maior que `ultimo_seq` = 409;
  - campo ausente, não inteiro ou negativo = 400.
- 200: `{"ok": true, "epoca": str, "confirmado_ate": int}` (o maior `ate_seq` já confirmado).

#### 10.6.7 Volta ao PC: `RELATORIOS/_COBRANCA_WHATSAPP/COBRANCA_WEB.csv`

- Gravado só pelo robô (PC DT-AMADMBAP-03), por `cobranca_whatsapp.importar_web(raiz, linhas, nomes=None) -> int` (modulo-posvenda). É uma função sem tela, testável com `tmp_path`, com `test_RN_POS_003_...`.
  - `linhas`: os `Registro` do GET.
  - `nomes`: `{cod-loja: NOME}` da aba "Por cliente" do farol da rodada. Cliente fora dela = `""`. Atenção: é outro `nomes`, diferente do da `fila()`, que é `{cod6: fantasia}`.
  - Devolve quantas linhas acrescentou. Pula `id` que já está no arquivo (idempotente).
  - Erro de disco (arquivo aberto no Excel, OneDrive) levanta exceção, e o robô não confirma.
- Formato: `;`, UTF-8 com BOM só na criação (como o `registrar`), só acréscimo. Colunas: `CAMPOS_CSV + ("id",)` =
  `quando;maquina;usuario;cliente;nome;telefone;em_atraso;titulos;acao;id`.
  - `maquina` = `"WEB"`; `usuario` = o login do site; `em_atraso` com 2 casas e ponto (`f"{v:.2f}"`); o resto como veio do registro.
  - O nome de máquina `WEB` fica **reservado** para o robô. Um PC com esse nome gravaria no mesmo arquivo; não pode existir.
- O `historico()` e o `historico_origem()` já leem o arquivo pelo glob `COBRANCA_*.csv`: o PC passa a ver o que foi cobrado no site sem mudar a janela. Os `COBRANCA_<MAQUINA>.csv` das assistentes ficam intocados (regra 7 do `CLAUDE.md`).

**Estado do robô:** `{"epoca": str, "ate_seq": int}`, num arquivo de estado do modulo-robo [SUPOSIÇÃO: em `RELATORIOS/_COBRANCA_WHATSAPP/`, fora do glob `COBRANCA_*.csv`]. `ate_seq` = o maior `seq` daquela época já gravado no `COBRANCA_WEB.csv`.

**A rodada do robô** (4f, 08h e 14h, "4 A"), nesta ordem:
1. `GET /api/cobranca?desde=<estado.ate_seq>` (repete enquanto `mais`).
   - Se a `epoca` da resposta é diferente da `estado.epoca` (disco perdido, ou primeiro uso), o robô descarta a resposta e refaz o GET com `desde=0`. O `id` impede repetir o que já estava no CSV.
   - Estado perdido no PC: `desde=0` com a época da resposta. Também é seguro.
2. `importar_web(raiz, linhas, nomes)`. Se gravou sem erro, o estado passa a `{epoca, ate_seq: maior seq gravado}` (ou continua o mesmo, se não veio nada).
3. `POST /api/cobranca/confirmar {"epoca", "ate_seq": estado.ate_seq}`, em toda rodada com `ate_seq > 0`. Isso refaz uma confirmação que falhou antes, já que é idempotente.
4. Monta `tabelas` e `cobranca` (`cobranca_whatsapp.pacote_web(..., web_ate_seq=estado.ate_seq, gerado_em=...)`, com `web_epoca = estado.epoca`) e envia o pacote (`POST /api/pacote`).

**Falhas:**
- GET com 404 (web antiga), 401, 5xx ou falha de rede: o robô registra no log (sem dado pessoal), não importa nem confirma e segue com o pacote, com o estado de antes.
- Falha no `importar_web`: não confirma; o estado não muda.
- Falha só no confirmar: segue; a próxima rodada confirma de novo.
- 401 aparece no log como "token da web recusado", para o Alexandre trocar o `BAP_WEB_TOKEN`.

#### 10.6.8 Ordem de publicação

A web publicada hoje recusa `tabelas` no farol (§10.1). Por isso:
1. **web antes**: aceita e valida `tabelas` e `cobranca` no `pl_inadimplencia`, desenha as abas, abre a rota do §10.6.4 e a API do §10.6.6, e passa a guardar 7 pacotes. Sobe ao Render com o merge no `main` (deploy automático, ADR 0001, adendo 4), e o `/saude` mostra a versão nova;
2. **robô depois**: o "instale" do Alexandre no PC (regra 11 do `CLAUDE.md`).

Web nova com robô antigo: o farol segue como no §10.1 (sem abas novas), e o GET não é chamado. A versão fica em 1. Renomear ou tirar chave desta seção = v2 com ADR.

### 10.7 Todas as abas de Pedidos, Entregas e Visita (`pv_pedidos`, `pl_entregas`, `vc_visitas`; T-0017, entregas 3 a 5)

Acrescentada em 25/11/2026. Fontes: R-20261124-223741-alexandre (Pedidos: "Quero todas"), R-20261124-223958-alexandre (Entregas e Visita: "1 B"), as regras das tabelas da Inadimplência (R-20261124-192008-alexandre: "1 A", "2 A", "6 A") e a RN-GER-006. Substitui, nesses três faróis, o "3 A" do R-20261124-175838-alexandre. ADR 0001, adendo 5. **Acréscimo compatível: o contrato continua na v1.** Vale sobre o §10.1, **só** nesses três `rid`.

**Decisões em aberto:** D1 a D6 (§10.7.9). Onde o texto depende de uma delas, a marca é **[Dn]**, e o texto segue a recomendação. Se o Alexandre escolher outra opção, esta seção muda antes do código.

Donos: o núcleo do PC dá as funções puras (modulo-farois: `relatorios_nucleo`); o robô monta e confere (modulo-robo: o 4f, `bap_automation`); a web valida e desenha (modulo-web).

#### 10.7.1 Chave nova no farol e as abas da web

```python
relatorios["pv_pedidos"] = {
    "forma": "farol", ...,                  # as chaves do §10.1, sem mudança
    "tabelas": [TabelaWeb7("Pedidos"), TabelaWeb7("Solicitação BAP")],
}
```

| Chave | Tipo | Regra |
|---|---|---|
| `tabelas` | `list[TabelaWeb7]` (§10.7.2) | opcional. Cada aba é independente: vão as que passaram na conferência do PC (§10.7.6), na ordem da tabela abaixo, sem repetir. Sem a chave, o farol se comporta como no §10.1 (robô antigo) |

As abas da web, na ordem do PC. A chave vai na URL (`/farol/<rid>?aba=<chave>`). Aba sem tabela no pacote não aparece.

| `rid` | `resumo` (cartões, painel; §10.1) | abas de tabela: chave → `titulo` |
|---|---|---|
| `pv_pedidos` | "Resumo gerencial" | `pedidos` → "Pedidos" (com 3 juntas) · `solicitacao` → "Solicitação BAP" (7 sub-abas) |
| `pl_entregas` | "Resumo gerencial" | `entregas` → "Entregas" (com 1 junta) |
| `vc_visitas` | "Resumo gerencial" | `supervisor` → "Por supervisor" · `vendedor` → "Por vendedor" · `dia` → "Dia a dia" · `aderencia` → "Aderência dia a dia" · `cliente` → "Cliente a cliente" · `prospeccao` → "Prospecção" · `indicacao` → "Indicação" |

#### 10.7.2 `TabelaWeb7`: o `TabelaWeb` do §10.6.2 com 7 chaves opcionais

Chaves do §10.6.2, com o mesmo sentido: `titulo`, `colunas`, `linhas`, `tons`, `total`, `filtros`. **Diferenças em relação ao §10.6.2:**
- `tons`: no `pv_pedidos` (que está em `LINHA_PINTADA`) vêm com cor (`"grave"`, `"alerta"`, `"atencao"`, `"ok"`, `""`) e a web pinta a linha. No `pl_entregas` e no `vc_visitas` vêm todos `""`;
- `filtros`: o item `dict` pode ter `"oculto": true` = filtro aplicado com o `padrao` e sem caixa na tela (o MÊS do "Pedidos" e do "Entregas"). Filtro que cita coluna cortada sai. **`filtros` é opcional, e `[]` vale o mesmo que não ter a chave** (a web aceita os dois; ex.: as sub-abas da "Solicitação BAP");
- `total`: a linha de total do PC, com as regras do §10.7.2.1. Fica fora de `linhas`.

| Chave nova | Tipo | Regra |
|---|---|---|
| `juntas` | `list[Junta]` | só em "Pedidos" (3) e "Entregas" (1). Abaixo |
| `subabas` | `list[TabelaWeb7]` | só em "Solicitação BAP": uma por aba do arquivo. Aí `colunas` e `linhas` da tabela-mãe vêm `[]` |
| `kpis_padrao` | `list[Kpi]` (§4) | os cartões que o PC mostra ao abrir a aba: `relatorios_nucleo.chamar_kpis_de(kpis_de, linhas_padrao)`, com as linhas dos filtros padrão e sem recorte (§11.2). **Cartão inteiro, como os do Resumo:** `rotulo`, `valor`, `cor`, `detalhe` e, quando o PC põe, `linhas` (o `detalhe` do `Kpi` não é o `detalhe` de pedido da tabela, que sai). Ausente quando a tabela do PC não tem `kpis_de`: aí a aba mostra os `kpis` de cima. A web mostra `kpis_padrao` só enquanto os filtros estão no padrão, sem recorte e sem estado. Com outro filtro, recorte ou estado, os cartões da aba saem, e fica o aviso `AVISO_CARTOES` do §10.7.6 |
| `recortes_linhas` | `list[{"rotulo": str, "linhas": list[int]}]` | os recortes do PC (`recortes`, §11.4), prontos: para cada rótulo, na ordem do PC, os índices (base 0, em `linhas`) das linhas que o recorte deixa. Só recorte por função. Recorte `{"top": N}` não existe nessas tabelas hoje: se aparecer, fica fora, com aviso no log |
| `uf_linhas` | `list[str]` | uma UF por linha (`""` = sem UF), pela RN-GER-006: no "Pedidos", a UF da **filial da nota** (`relatorios_nucleo.uf_do_nome_da_filial` da coluna FILIAL); no "Entregas" e na junta de pendências, a UF do **cliente** (coluna UF). Ausente no Visita e nas juntas do Pedidos. Usada pelo filtro de estado [D5] |
| `zebra` | `bool` | só apresentação ("Pedidos") |
| `inteira` (em `Coluna`) | `bool` | o texto da coluna não encolhe (ETAPA do "Entregas") |

**`Junta`** (a tabela de baixo, na mesma aba; `bap_relatorios.VistaTabela._ligadas`):

| Chave | Tipo | Regra |
|---|---|---|
| `titulo` | `str` | o título do quadro no PC (pode diferir do `tabela.titulo`; lista no §10.7.3) |
| `liga` | `[col_junta, col_tabela, sep \| null] \| null` | com `liga`, a junta mostra só as linhas cujo valor em `col_junta` (partido por `sep`, cada pedaço sem espaços e sem zeros à esquerda) está entre os valores de `col_tabela` das linhas visíveis da tabela de cima, **todas as páginas**, depois de filtro, recorte e estado. `null` = todas as linhas da junta |
| `mostrar` | `list[str]`, opcional | as colunas que o PC mostra no quadro. A web mostra só essas (o pacote leva todas) |
| `tabela` | `TabelaWeb7` | sem `juntas` e sem `subabas` |

**`Coluna`: as formas de selo além do `chip` por texto do §10.6.2** (a cor sai do PC; a web não inventa cor):
- **`chip` por faixa** (`list`), só em coluna de número: `[[ate | null, fundo | null, texto | null], ...]`. Vale a primeira faixa com `valor <= ate` (`null` = sem teto); `fundo` `null` = número sem selo (`bap_visual.Tabela._faixa_de`). No PC: `relatorios_nucleo.CHIP_SLA()`, `FAIXA_PCT_META` e `faixa_aderencia()` (RN-VIS-001, §10.7.3);
- **`barra`**: `{"max": número, "faixas": [[ate | null, fundo, texto], ...]}`: barra de progresso com o número ao lado (`relatorios_nucleo.BARRA_ATENDIDO`);
- **`chip_tom`**: `str`, o **nome** da coluna oculta da mesma tabela cujo valor dá o selo. No PC é o índice; no pacote vai o nome, para não depender da posição depois do corte. Paleta fixa `[fundo, texto]` do manual da marca (`docs/marca/manual.md` §4; `bap_visual.py` e `web/app/tabelas.PALETA_TOM`, selo pela linha): `ok` `["#F0F7EC", "#2F7D32"]` (`--ok-claro` com `--ok`), `atencao` `["#FFF4D6", "#8A5A00"]` (`--atencao-claro` com `--atencao-texto`), `alerta` `["#FDECEA", "#B42318"]` (`--alerta-claro` com `--alerta`), `cinza` `["#E3E8E4", "#5E6B63"]` (`--borda` com `--suave`); outro valor = número sem selo. Hex fora do manual (`#E5F3DF` com texto verde, `#FFF1C7`, `#B3261E`, `#69736D`) não vale.

Selo só nas colunas marcadas no §10.7.3. Em outra coluna, a web recusa.

**Fora, sempre** (em qualquer nível de `tabelas`): `edicao`, `editar`, `abrir`, `detalhe`, `kpis_de`, `total_de`, `totais_por`, `recortes` (a forma do PC, com callable), `ordem_exportar`, `cores_celulas` (só Excel/PDF), `so_exportar`, `solicitacao_bap`, `pdf*`, `nota_pdf`, chave com `_` e qualquer callable. O "Ver pedido" (`detalhe_pedido`, §11.1) fica no PC [D4].

##### 10.7.2.1 A linha de total (`total`)

A linha TOTAL do PC vai **à parte**, na chave `total` (a mesma do §10.6.2), nunca em `linhas`. Forma: `list[Celula] | null`, uma célula por coluna (o mesmo tamanho de `colunas`). Hoje só o Visita tem total ("Por supervisor", "Por vendedor", "Dia a dia" e "Aderência dia a dia").

**O PC normaliza** (o robô, antes de conferir; função pura):
1. célula `""` ou `None` → `null`, em qualquer coluna;
2. o rótulo do PC (a 1ª célula da linha, quando é texto; hoje sempre `"TOTAL"`) vai para a **1ª coluna visível de tipo `texto`** e sai de onde estava (se já está nela, fica). Ex.: no "Dia a dia", o PC põe `"TOTAL"` em `DATA` (data): no pacote, `DATA` = `null` e `DIA` = `"TOTAL"`;
3. as outras células ficam como o PC calculou (número em coluna de número; texto pronto em coluna `hora`);
4. célula que ainda não casa com o `tipo` da coluna (texto em `int`, `moeda`, `pct`, `num`, `data`, `dia`...) → `null`. Nenhum número é inventado.

**A web valida:** tamanho igual ao de `colunas`; em cada célula, `null` ou o valor do `tipo` (§10.6.2: número em coluna de número, data ISO em `data`/`dia`, `str` em `texto` e `hora`). Senão, recusa o pacote ("total inválido").

**A web desenha** a linha fixa no fim da tabela, em negrito, como no PC, **só** quando as linhas visíveis são todas as da tabela (a regra do §11.3, item 2). Com filtro, recorte ou estado, sem total.

**Igualdade:** o `total` é o do PC, depois dos 4 passos acima.

#### 10.7.3 Colunas por tabela

Conferidas no `main` em `2d182bd`, com `montar(rid, raiz, hoje=20/11/2026, params={"ANO": "2026", "MÊS": "11"})` nas bases do repositório. Formato: `NOME` tipo; (o) = oculta; selo entre colchetes. A lista é a do PC **depois do `montar`**, menos as colunas que saem (§10.7.4), na mesma ordem, com o mesmo `tipo` e `oculta`. **Limpa** = a célula passa pela limpeza de documento do §10.7.4.

**`pv_pedidos`**
- **"Pedidos"** (33; não sai nenhuma): `DT. PED` dia · `FATURAR ATÉ` dia · `PEDIDO` texto · `PED. MÁX.` texto · `CÓD.` texto · `RAZÃO SOCIAL` texto (limpa) · `FANTASIA` texto (limpa) · `UF` texto · `CIDADE` texto · `LIMITE` moeda · `DISP.` moeda · `ATRASO` moeda · `VOL.` num · `R$ TABELA` moeda · `R$ VENDA` moeda · `% DESC.` pct1 · `SLA` int [chip por faixa] · `% ATENDIDO` pct [barra] · `ANÁLISE CRÉDITO` texto · `COND. PAGTO` texto · `SITUAÇÃO` texto · `FILIAL` texto · `PRAZO` texto · `VENDEDOR` texto · `NF` texto · `DT. NF` dia · `R$ TABELA CHEIA` moeda (o) · `CÓD. AUTORIZAÇÃO` texto (o) · `AUTORIZADO POR` texto (o) · `MÊS` texto (o) · `ENTREGUE EM` dia (o) · `PRODUTO` texto (o) · `CHAVE` texto (o). Sem o bloco de status (o `STATUS_NAS_TABELAS` não tem `pv_pedidos`). Filtros: `MÊS` (padrão = mês do pacote, oculto), `SITUAÇÃO` (padrão `EM ABERTO`), `CIDADE`, `VENDEDOR`, `PRODUTO` (multi). Recortes: os 4 do PC.
  - Junta "Gerar ID de separação CD" → tabela "Gerar separação CD" (10): `DATA` dia · `UF` texto · `CIDADE` texto · `PEDIDOS` texto · `FORN.` texto · `CÓD. PROD.` texto · `DESCRIÇÃO` texto · `QTD` num · `COLETAR EM` texto · `FILIAL DEST.` texto. `liga = ["PEDIDOS", "PEDIDO", "|"]`.
  - Junta "Gerar reversa de lojas" → tabela "Gerar reversa de lojas" (10): as mesmas colunas. `liga = ["PEDIDOS", "PEDIDO", "|"]`.
  - Junta "Analítico por pedido" → tabela "Analítico produto" (16): `PEDIDO` texto · `DATA` dia · `CIDADE` texto · `FILIAL` texto · `FORN.` texto · `CÓD. PROD.` texto · `DESCRIÇÃO` texto · `QTD` num · `EST. FRW` num · `PEDIDOS ANTES` num · `DISP. P/ ESTE` num · `ATENDIDO` num · `FALTA` num · `CLIENTE` texto (limpa, código e nome) · `FILIAL BAP` texto (o) · `VALOR FALTANTE` moeda. `liga = ["PEDIDO", "PEDIDO", null]`.
- **"Solicitação BAP"**: não é tabela do `montar`. O robô lê `solicitacao_bap.ler(raiz)` (o `RELATORIOS/SOLICITACAO_BAP.xlsx` que ele mesmo grava) e manda uma `subaba` por aba do arquivo, na ordem de `solicitacao_bap.ABAS_TELA`: "Solicitacao Lojas", "Solicitacao CD", "Solicitacao FRW", "Solicitacao Manual", "DETALHADO_PEDIDO", "ProdutosExcluir", "FiliaisExcluir" (aba ausente no arquivo não vai). Colunas = o cabeçalho da aba, como o PC mostra; o `tipo` segue a regra da tela (`bap_relatorios.AbaSolicitacaoBap.carregar`): `num` em QUANTIDADE, DEMANDA_PEDIDO, JA_SOLICITADO, SALDO_A_SOLICITAR e ESTOQUE_NA_ORIGEM; `data` em DATA quando todas as células são data; `texto` no resto. Como o cabeçalho é do arquivo, aqui não há lista fixa: valem as colunas que saem (§10.7.4) e a limpeza em `CLIENTE` (DETALHADO_PEDIDO). Sem filtros nem recortes (o PC só tem a busca). A troca de loja de coleta (duplo clique, grava) fica no PC. Linhas [D3].

**`pl_entregas`**
- **"Entregas"** (22; não sai nenhuma): `MÊS` texto (o) · `SITUAÇÃO` texto · `SLA` int [`chip_tom` = `"TOM SLA"`] · `DT. PED` dia · `DT. NF` dia · `DT. PREVISTA` dia · `DT. REAL` dia · `UF` texto · `CIDADE` texto · `CLIENTE` texto (limpa, código e nome) · `VLR NF` moeda · `VLR FRETE` moeda · `TRANSPORTADORA` texto · `RESPONSÁVEL` texto [D6] · `TBL FRETE` moeda · `VLR REAL FRETE` moeda · `ETAPA` texto (inteira) · `NF` texto · `FILIAL` texto · `LOCAL/FRETE` texto (o) · `TOM SLA` texto (o) · `PRAZO` texto (o) [chip por texto]. A linha do PC tem uma célula a mais (a chave da entrega): o robô corta no número de colunas. Filtros: `MÊS` (padrão = mês do pacote, **oculto**: com a D2 A só há esse mês), `SITUAÇÃO`, `ETAPA`, `PRAZO`, `FILIAL`. A edição (duplo clique, grava em `ACOMPANHAMENTO_POS_VENDA.xlsx`/`_EDICOES_POS_VENDA`) fica no PC.
  - Junta "Pendências dos meses anteriores" → tabela com o mesmo título (22): as mesmas colunas, com `MÊS` **visível**. `liga = null`. Sem filtros próprios.

**`vc_visitas`** (sem o bloco de status; `tons` todos `""`)
- **"Por supervisor"** (21): `SUPERVISOR` texto · `REPRES.` int · as **18 de métrica** · `CHAVE` texto (o).
- **"Por vendedor"** (24): `SUPERVISOR` texto · `VENDEDOR` texto · `CARGO` texto (o) · `FILIAL` texto (o) · `CÓD.` texto (o) · as 18 de métrica · `CHAVE` texto (o).
- **"Dia a dia"** (25): `DATA` data · `DIA` texto · `SUPERVISOR` texto · `VENDEDOR` texto · `CARGO` texto (o) · `SITUAÇÃO` texto · as 18 de métrica · `CHAVE` texto (o).
  - As **18 de métrica**, nesta ordem: `META` num · `VISIT.` int · `% META` pct [chip por faixa] · `% CONV.` pct · `% FORA DE ROTA` pct · `CAD.` int · `CAD. C/ COMPRA` int · `PROSP.` int · `INÍCIO` hora · `ÚLT. ATIV.` hora · `JORNADA LÍQ.` hora · `DIAS < JORN. LÍQ.` int · `INTERV. ALMOÇO` hora · `DIAS ALMOÇO > MÁX.` int · `TMA` hora · `TMD` hora · `KM` num · `KM/CLIENTE` num1.
- **"Aderência dia a dia"** (2 + N + 1; as colunas mudam com o mês): `SUPERVISOR` texto · `VENDEDOR` texto · N colunas `dd/mm DIA` pct [chip por faixa, RN-VIS-001] (cada dia com agenda de vendedor, até hoje; `DIA` em SEG, TER, QUA, QUI, SEX, SÁB, DOM; N de 1 a 31) · `% ADERÊNCIA ACUM. ATÉ dd/mm` pct [chip por faixa, RN-VIS-001].
  - **Selo da aderência (RN-VIS-001, T-0033):** vermelho abaixo de 50, amarelo de 50 a 79,99 e verde a partir de 80. É a mesma regra que pinta a linha no PC, e vale em cada coluna de dia e na % acumulada.
  - O PC manda o `chip` por faixa de `relatorios_nucleo.faixa_aderencia()`, tirado do mesmo corte da `tom_aderencia` (`ADERENCIA_AMARELO = 50`, `ADERENCIA_VERDE = 80`; o teto de cada faixa é o maior número abaixo do corte).
  - As cores são os tons alerta, atenção e ok do `docs/marca/manual.md` (§4.2), e saem prontas do PC: a web não inventa cor. Célula vazia (dia sem agenda) fica sem selo.
  - A web aceita esse `chip` só nas colunas desses dois padrões, nesta tabela. A web confere pelo padrão `^\d{2}/\d{2} (SEG|TER|QUA|QUI|SEX|SÁB|DOM)$` e `^% ADERÊNCIA ACUM\. ATÉ \d{2}/\d{2}$`.
- **"Cliente a cliente"** (24): `DATA` data · `DIA` texto · `SUPERVISOR` texto · `VENDEDOR` texto · `SITUAÇÃO` texto · `CÓD.` texto (código-loja) · `CLIENTE` texto (limpa) · `NOME FANTASIA` texto (limpa) · `SEGMENTO` texto · `BAIRRO` texto · `CIDADE` texto · `CURVA` texto · `STATUS` texto · `DIAS S/ COMPRA` int · `ATRASO` moeda · `SEQ. PREV.` texto · `SEQ. REAL` texto · `INÍCIO` hora · `FIM` hora · `ATEND.` hora · `PEDIDO NO DIA` texto · `VALOR PEDIDO` moeda · `JUSTIFICATIVA` texto [D6] · `ATEND. SEG.` int (o).
- **"Prospecção"** (14 de 18; saem `CNPJ`, `CONTATO`, `TELEFONE` e `FOTO`): `DATA` data · `HORA` hora · `DIA` texto · `SUPERVISOR` texto · `VENDEDOR` texto · `STATUS` texto · `FONTE` texto · `ESTABELECIMENTO` texto (limpa) · `SEGMENTO` texto · `CIDADE` texto · `UF` texto · `RESULTADO` texto [D6] · `LINHAS DE INTERESSE` texto [D6] · `OBSERVAÇÃO` texto [D6].
- **"Indicação"** (14 de 17; saem `CONTATO`, `TELEFONE` e `CNPJ`): `DATA` data · `DIA` texto · `SUPERVISOR` texto · `VENDEDOR` texto · `SITUAÇÃO` texto · `CÓD. QUEM INDICOU` texto · `CLIENTE QUE INDICOU` texto (limpa) · `INDICADO` texto (limpa) · `CIDADE` texto · `BAIRRO` texto · `SEGMENTO` texto · `VISITADA EM` data · `OBSERVAÇÃO` texto [D6] · `REGISTRADO EM` texto.

Visita não tem recorte por estado (RN-GER-006: a tabela não traz a UF do cliente) e mantém o aviso "Sem filtro por estado: os cartões mostram a BAP inteira." (§10.1).

**`pl_fretes`** (T-0037, §10.13; `tons` do PC: `alerta`, `ok` ou `""`)
- **"Notas com frete"** (16; não sai nenhuma): `MÊS` texto (o) · `DATA PED.` dia · `DATA NF` dia · `NF` texto · `FILIAL` texto · `CLIENTE` texto (limpa, código e nome) · `CIDADE` texto · `UF` texto · `VLR NF` moeda · `VLR FRETE` moeda · `ETAPA` texto · `TRANSPORTADORA` texto · `ENTREGAR ATÉ` dia · `ENTREGUE` dia · `SLA ENTREGA` int · `RESPONSÁVEL` texto [D6]. A linha do PC tem uma célula a mais (a chave da entrega): o robô corta no número de colunas. Filtros: `MÊS` (padrão = mês do pacote, oculto), `UF`, `FILIAL`, `ETAPA`, `TRANSPORTADORA`. A edição vai pela §10.13.4.
- **"Por UF"** (5): `MÊS` texto (o) · `UF` texto · `NOTAS` int · `VLR NF` moeda · `VLR FRETE` moeda.
- **"Por cidade"** (5): `MÊS` texto (o) · `CIDADE` texto · `NOTAS` int · `VLR NF` moeda · `VLR FRETE` moeda.
- **"Por transportadora"** (5): `MÊS` texto (o) · `TRANSPORTADORA` texto · `NOTAS` int · `VLR NF` moeda · `VLR FRETE` moeda.
  - As 3 abas de resumo terminam nas mesmas 3 colunas de número (`NOTAS`, `VLR NF` e `VLR FRETE`; no robô, `bap_automation._RESUMO_FRETES_WEB`). Filtro: `MÊS` (padrão = mês do pacote, oculto). O `MÊS` vai oculto, como no "Notas com frete" e no "Entregas": com só o mês do pacote [P1 A], a coluna repetiria o mesmo valor em todas as linhas, mas o filtro oculto precisa dela (RD-0198). No PC, nada muda (lá o "(todos)" mostra os 12 meses). Os rótulos vêm prontos do PC (`relatorios_nucleo.rotulo_agrupa_fretes`, §10.13.3).

**Mudou no PC?** Primeiro muda esta lista (acréscimo, PR do engenheiro-software), depois o código. Até lá, o PC deixa a aba fora (§10.7.6), e as outras seguem.

#### 10.7.4 Dado pessoal: o que sai e a limpeza (no PC, antes do envio)

- **Colunas que nunca vão ao site.** Esta lista é a **fonte única** (RD-0021). Vale em qualquer tabela, junta ou sub-aba destes três `rid` e no bloco `tabela` do painel de qualquer farol. O nome da coluna é comparado inteiro, sem acento e em maiúsculas. A web recusa o pacote que trouxer uma delas. (`FOTO` está na lista porque o nome do arquivo da foto traz o CNPJ.)

  ```text colunas-fora
  TELEFONE
  CELULAR
  WHATSAPP
  CNPJ
  CPF
  E-MAIL
  EMAIL
  CONTATO
  FOTO
  ENDERECO
  ```

  O robô (`bap_automation`) e a web (`web/app/render.py`, de onde o `tabelas` importa) têm cada um **uma** cópia desta lista. Um teste do `testes` lê o bloco `colunas-fora` deste arquivo e confere que as duas cópias são iguais a ele. A recusa do bloco `tabela` do painel por coluna de cliente (nome com CLIENTE, RAZÃO ou FANTASIA, §10.1) é regra a mais, própria do bloco, e não repete esta lista.
- **Nome de cliente ou estabelecimento (as colunas "limpa"):** a célula passa por uma função pura do núcleo (modulo-farois; RN-GER-011):
  - `relatorios_nucleo.sem_documento(texto) -> str`: tira o CPF/CNPJ do **começo** (como `cobranca_whatsapp.nome_sem_documento`), do **fim** (11 ou 14 dígitos, com ou sem pontuação: o MEI "NOME 12345678900") e qualquer CPF/CNPJ **formatado** no meio;
  - `relatorios_nucleo.cliente_sem_documento(texto) -> str`: para as colunas "código - nome" (`ctx.nome_cliente`, ex.: `"001234 - NOME"`). Mantém o código do começo (`^\d{6}(-\d{2})? - `) e aplica `sem_documento` só ao nome;
  - **por quê:** o `nome_sem_documento` de hoje (1) apaga o código do começo (`"001234 - NOME"` vira `"NOME"`), e (2) não vê o CPF no fim. Medido nas bases: "Pedidos" `RAZÃO SOCIAL` 222 com documento no começo e **84 com CPF no fim** (de 2.216 linhas); "Cliente a cliente" `CLIENTE` 198 e 30 (de 1.441); "Entregas" `CLIENTE` 19 e 4 (de 1.390).
- **Texto livre** (`JUSTIFICATIVA`, `OBSERVAÇÃO`, `RESULTADO`, `LINHAS DE INTERESSE`) [D6]: vai, depois de `relatorios_nucleo.texto_sem_contato(texto)`, que troca telefone, e-mail e CPF/CNPJ achados no texto por `"[removido]"`. Nas bases, nenhum caso hoje.
- **Nome de pessoa da equipe:** `VENDEDOR` e `SUPERVISOR` vão ("2 A"). `AUTORIZADO POR` (oculta) e `RESPONSÁVEL` (o motorista da entrega) vão como o nome do vendedor [D6].
- **Cartões, blocos e frases:** como no §10.1, sem nome de cliente.
- **Igualdade:** célula a célula, a tabela da web é a do PC depois do `montar`, sem as colunas que saem e com as células limpas. O `testes` compara.

#### 10.7.5 Quem vê (corte no servidor, antes do HTML)

| Perfil | Resumo (cartões e gráficos) | Abas de tabela |
|---|---|---|
| `admin` | sim | todas |
| `gerente` | sim | todas (não há telefone nem botão nesses faróis) |
| perfil do farol: `pre_venda` (Pedidos), `pos_venda` (Entregas), `vendas` (Visita) | sim | todas [D1] |
| `diretor` | sim | nenhuma |

- Quem não vê o farol continua sem ver (`web/app/render.FAROIS`).
- Aba fora do perfil = **403**, com teste por perfil e por aba. Sem exportar ("6 A").
- Página com tabela: `Cache-Control: no-store` e `<meta name="robots" content="noindex">`. Registro de acesso como no §10.6.3 (login, rid, aba e hora; sem cliente).

#### 10.7.6 Conferência no PC e defesa na web

**O PC confere cada aba antes de mandar** (`bap_automation`, modulo-robo): as colunas depois do corte batem com o §10.7.3 (nome, ordem, `tipo`, `oculta` e a forma do selo); cada linha tem o número de colunas (o robô corta a célula a mais); `recortes_linhas` e `uf_linhas` coerentes com `linhas`. Se uma aba não bate, **só ela** fica fora (com as juntas). As outras abas e os outros relatórios seguem. O motivo técnico vai só para o log (uma linha por aba, sem dado pessoal). No farol vai **um** aviso, com todas as abas que ficaram fora.

**Os textos de aviso desta seção** (fonte única, RD-0024 e RD-0027; robô e web usam constantes com estes textos, e os testes os citam daqui):

| Constante | Quem põe | Texto |
|---|---|---|
| `AVISO_ABAS_FORA` | o robô, em `avisos` do farol | `Abas fora desta atualização: {lista}. Veja no PC.` `{lista}` = os títulos das abas que ficaram fora, na ordem do §10.7.1, separados por `", "`. Ex.: "Abas fora desta atualização: Dia a dia, Prospecção. Veja no PC." Um aviso só, mesmo com uma aba |
| `AVISO_CARTOES` | a web, na aba de tabela | `Cartões sem filtro. Com filtro, veja as linhas na tabela.` Aparece no lugar dos cartões da aba quando há filtro fora do padrão, recorte ou estado (§10.7.2, `kpis_padrao`) |
| `AVISO_PARCIAIS_FORA` | o robô, em `avisos` do farol (§10.8.7) | `As parciais em imagem ficaram fora desta atualização (pacote grande). Veja no PC.` |
| `AVISO_CSVS_FORA` | o robô, em `avisos` do `pv_pedidos` (§10.8.7) | `Os CSVs do Protheus ficaram fora desta atualização (pacote grande). Veja no PC.` |
| `AVISO_SOLICITACAO_ABERTO` | o robô, em `avisos` do `pv_pedidos` (§10.7.8, §10.8.7) | `A Solicitação BAP foi reduzida aos pedidos em aberto para caber no pacote.` |
| `AVISO_JUNTA_ENTREGAS` | o robô, em `avisos` do `pl_entregas` (§10.8.7) | `A junta de pendências dos meses anteriores ficou fora desta atualização (pacote grande). Veja no PC.` |
| `AVISO_ENTREGAS_RECENTES` | o robô, em `avisos` do `pl_entregas` (§10.8.7) | `A aba Entregas ficou só com as entregas mais recentes para caber no pacote. Veja o resto no PC.` |
| `AVISO_PARAMETROS_FORA` | o robô, em `avisos` do `vc_champions` (§10.9.5, §10.10.4); a web mostra só ao admin | `Os parâmetros das campanhas ficaram fora desta atualização. Veja no PC.` |
| `AVISO_SUPERVISORES_CORTADOS` | o robô, em `avisos` do `vc_painel` ou do `mes_anterior` (§10.14.1) | `Filtro por supervisor só com os 30 primeiros. Veja os outros no PC.` |
| `AVISO_SUPERVISOR_FORA` | o robô, em `avisos` do `vc_painel` ou do `mes_anterior` (§10.14.5) | `Filtro por supervisor fora desta atualização ({motivo}). Veja no PC.` `{motivo}` = `pacote grande`, `tempo` ou `falha` |
| `AVISO_MES_ANTERIOR_FORA` | o robô, em `avisos` do `vc_painel` (§10.14.5) | `Mês anterior fora desta atualização ({motivo}). Veja no PC.` `{motivo}` como acima |
| `AVISO_MES_ANTERIOR_HORA` | a web, a partir de `mes_anterior.montado_em` (§10.14.1, §10.14.5): com o mês anterior na tela, o carimbo da faixa mostra a data e a hora (Manaus) do `montado_em` no lugar das do `gerado_em` (um carimbo só), e o texto completo vai no `title` do carimbo, nunca numa linha solta no corpo | `Mês anterior montado em {DD}/{MM} às {HH}h{MM}.` (hora de Manaus) |
| `AVISO_FILTRO_NAO_VALE` | a web, na aba que não segue o filtro e no cabeçalho do Excel dela (§10.14.1, §10.14.3) | `BAP inteira: o filtro não vale nesta aba.` |
| `AVISO_SUPERVISOR_RECUSADO` | a web, em `vc_painel.avisos` para o mês atual e em `mes_anterior.avisos` para o mês fechado, ao tirar `supervisores`/`por_supervisor` inválidos (§10.14.2) | `Filtro por supervisor fora desta atualização (dados inválidos). Veja no PC.` |
| `AVISO_MES_ANTERIOR_RECUSADO` | a web, em `avisos` do `vc_painel`, ao tirar o `mes_anterior` inválido (§10.14.2) | `Mês anterior fora desta atualização (dados inválidos). Veja no PC.` |
| `AVISO_SEM_NOTA_NO_MES` | a web, uma vez na área de avisos, quando abre o Painel em Mês anterior pela regra do dia 1º (§10.14.9, FT1), com o link para o Mês atual | `Ainda sem faturamento em {mes_atual}.` `{mes_atual}` = o rótulo do mês do pacote na forma do seletor ("Dez/26"). Texto do achado RD-0324 do corretor-redundancias |
| `AVISO_INTERVALO_DATA` | a web, ao recusar o intervalo (§10.14.12, conferência 1) | `Data inválida. Use dd/mm/aaaa.` |
| `AVISO_INTERVALO_INVERTIDO` | a web (§10.14.12, conferência 2) | `A data inicial é depois da final. Ajuste o intervalo.` |
| `AVISO_INTERVALO_FUTURO` | a web (§10.14.12, conferência 3; FT3) | `O intervalo vai no máximo até hoje ({DD}/{MM}).` (o `tempo.hoje`) |
| `AVISO_INTERVALO_LONGO` | a web (§10.14.12, conferência 4; FT3) | `O intervalo vai até {n} meses. Encurte as datas.` `{n}` = `tempo.intervalo.meses_max` (12) |
| `AVISO_HISTORICO_INDISPONIVEL` | a web: intervalo antes do histórico (§10.14.12, conferência 5), opção desligada no seletor (`title`) e mês do índice sem farol (§10.14.11) | `Histórico ainda não disponível.` |
| `AVISO_INTERVALO_SEM_INDICADOR` | a web, no `title` do "—" de um indicador que se soma em intervalo mas não tem dado no início dele (`de` do indicador depois do `ini`, §10.14.10). O `sem_intervalo` não usa mais este aviso (ver o plural) | `Faltam dados deste indicador no início do intervalo. Escolha uma data inicial mais recente.` |
| `AVISO_INTERVALO_SEM_INDICADORES` | a web, **só no intervalo de datas**, **uma vez por aba** RRM que tenha algum indicador `sem_intervalo` (§10.14.10, §10.14.12), na área de alertas. Os cartões `sem_intervalo` **saem da tela** no intervalo (% Conversão, % 1ª visita e os outros), e a grade se refaz com os que ficam (regra 12). Decisão do gerente, achado do revisor-ux | `{indicadores} não se somam em intervalo de datas. Veja por mês.` `{indicadores}` = os `titulo` dos cartões `sem_intervalo` da aba, na ordem do PC, separados por `", "` e com `" e "` antes do último (ex.: "% Conversão nos visitados e % 1ª visita"). Com um título só: `{indicador} não se soma em intervalo de datas. Veja por mês.` (concordância) |
| `AVISO_INTERVALO_SO_RRM` | a web, no lugar do corpo das 9 abas de painel no intervalo (§10.14.12), com o link para o mês do fim do intervalo | `No intervalo de datas, só Resultado, Produtividade e Por DU. Escolha um mês para ver esta aba.` |
| `AVISO_TEMPO_RECUSADO` | a web, em `avisos` do `vc_painel` (ou do mês), ao ignorar um `tempo` inválido (§10.14.14) | `Filtro de tempo incompleto nesta atualização (dados inválidos). Veja no PC.` |
| `AVISO_SERIE_RECUSADA` | a web, em `avisos` do `vc_painel`, ao recusar o `vc_painel_serie` (§10.14.10, §10.14.14) | `Intervalo de datas fora desta atualização (dados inválidos). Veja no PC.` |
| `AVISO_HISTORICO_RECUSADO` | a web, em `avisos` do `vc_painel`, ao recusar um `vc_painel_mes_*` (§10.14.11); um aviso só com todos os meses | `Histórico de {lista} fora desta atualização (dados inválidos). Veja no PC.` `{lista}` = os rótulos ("jul/26, jun/26") |
| `AVISO_SERIE_FORA` | o robô, em `avisos` do `vc_painel` (§10.14.13) | `Intervalo de datas fora desta atualização ({motivo}). Veja no PC.` `{motivo}` = `pacote grande`, `tempo` ou `falha` |
| `AVISO_HISTORICO_FORA` | o robô, em `avisos` do `vc_painel` (§10.14.13); um aviso só com todos os meses | `Histórico de {lista} fora desta atualização ({motivo}). Veja no PC.` `{lista}` e `{motivo}` como acima |

**Ordem dos avisos do farol** (decisão do gerente, achado 13; o robô grava `avisos` já nesta ordem, nos três `rid`):
1. `AVISO_ABAS_FORA` (falta de dado é o mais importante);
2. os que começam com "Sem o arquivo";
3. o que começa com "Sem filtro por estado";
4. os outros, na ordem do PC.

No Visita, o robô manda **no máximo 2** avisos (o teto do celular, `_avisos_curtos_visita_web`), cortando do fim desta ordem. Assim o aviso de aba fora nunca é cortado.

**A web recusa o pacote inteiro** (motivo no log, sem dado pessoal) quando, num destes três `rid`:
- uma tabela tem `titulo` fora da lista do §10.7.1, fora da ordem ou repetido; uma junta ou sub-aba está fora do lugar do §10.7.3;
- as colunas não são as do §10.7.3 (no "Solicitação BAP": coluna que sai, ou `tipo` fora de `texto`, `num` e `data`);
- aparece coluna que sai (§10.7.4), selo fora das colunas marcadas, ou `chip_tom` que não aponta para coluna oculta da mesma tabela;
- uma linha tem número de células diferente do de colunas; o `total` não segue o §10.7.2.1; um índice de `recortes_linhas` está fora de `linhas`; `uf_linhas` tem tamanho diferente de `linhas` ou valor que não é UF (`^[A-Z]{2}$`) nem `""`;
- uma tabela passa de 60.000 linhas (`MAX_LINHAS`, como no §10.6);
- há chave proibida (§10.7.2) em qualquer nível.

#### 10.7.7 Período das linhas e filtro por estado

- **Período [D2]:** as tabelas levam **só o mês do pacote**, como o PC abre (`ano`/`mes` do topo do pacote):
  - "Pedidos": as linhas com `MÊS` = mês do pacote (o PC já mostra só essas: o filtro MÊS é oculto e segue o Mês/Ano de cima). As juntas vão inteiras (já são só do que está em aberto);
  - "Entregas": as linhas com `MÊS` = mês do pacote; as pendências dos meses anteriores vão na junta;
  - Visita: as tabelas do `montar` já são do mês.
- **Filtro por estado [D5]:** com um estado escolhido, a web também filtra as linhas pelas `uf_linhas` (a mesma regra dos cartões, RN-GER-006): "Pedidos" pela filial da nota, "Entregas" e a junta de pendências pela UF do cliente. As juntas do "Pedidos" seguem a `liga`. Os `kpis_padrao` não seguem o estado: com estado, os cartões da aba saem, e fica o `AVISO_CARTOES` (§10.7.6). O "Solicitação BAP" e as abas do Visita não têm estado: a web mostra a tabela da BAP inteira, com o aviso do §10.1.

#### 10.7.8 Tamanho do pacote

Medido nas bases do repositório (NOV/26, dados até 20/11), JSON compacto, com as colunas que saem já fora:

| Parte | Linhas | Tamanho |
|---|---|---|
| `vc_painel` (T-0014) | — | 41 KB |
| `pl_inadimplencia` com `tabelas` e `cobranca` (§10.6) | 539 + 193 | 287 KB |
| "Pedidos", só o mês [D2 A] (12 meses: 2.216 linhas, 745 KB) | 119 | 42 KB |
| As 3 juntas do "Pedidos" | 19 + 9 + 34 | 12 KB |
| "Solicitação BAP", as 7 abas inteiras [D3 A] (só as linhas de pedido EM ABERTO, com as 2 listas de exclusão inteiras: 364 linhas, cerca de 25 KB) | 4.370 | 830 KB |
| "Entregas", só o mês, e a junta [D2 A] (12 meses: 1.390 linhas, 259 KB) | 59 + 0 | 16 KB |
| Visita: "Cliente a cliente" (até 19/11; mês cheio estimado em 2.200 linhas, cerca de 620 KB) | 1.441 | 406 KB |
| Visita: as outras 6 abas | 236 | 50 KB |
| `recortes_linhas`, `uf_linhas`, `kpis_padrao` e a forma "farol" dos três faróis [SUPOSIÇÃO: estimativa] | — | 150 KB |

- **Total estimado no fim do mês, com as recomendações: cerca de 2,2 MB** (2,5 MB com os espaços do `json.dumps` padrão do robô). Com D2 B e D3 A: cerca de 3,5 MB. O teto é `BAP_WEB_PACOTE_MAX_MB = 25` (`render.yaml`): folga de 7 a 10 vezes. Disco: 7 pacotes guardados (§10.6.1) = cerca de 25 MB.
- **Trava do robô:** `bap_automation.WEB_PACOTE_TETO_MB = 20`. Se o pacote serializado passar disso, o robô corta, nesta ordem, até caber, com um aviso no farol e uma linha no log: (1) "Solicitação BAP" só com as linhas de pedido EM ABERTO; (2) "Cliente a cliente" fora; (3) todas as `tabelas` dos três faróis fora (cai no §10.1). Nunca manda pacote que a web recusaria pelo tamanho.
- **Formato 2 (§10.8):** o teto passa a ser **por farol** (`WEB_FAROL_TETO_MB = 8` no robô e `FAROL_JSON_MAX` = 10 MB na web, no JSON sem anexos), e o corte é farol a farol (§10.8.7). O teto de 25 MB e a trava de 20 MB acima valem só para o formato 1.
- **Sem páginas** (contrato `tela-bc3.md`, §7.2, que substitui as 100 linhas por página): a página leva até 500 linhas da tabela, e o resto vem em blocos de 500 ao rolar, com o mesmo corte de perfil e de estado. A página lê só o farol dela do disco (§10.8), nunca o pacote inteiro.

#### 10.7.9 Decisões em aberto (do Alexandre) e a regra

| | Pergunta | Opções | Recomendação |
|---|---|---|---|
| **D1** | O perfil do farol vê as tabelas? (`pre_venda` em Pedidos, `pos_venda` em Entregas, `vendas` em Visita; o "1 A" só fala de admin, pós-venda, gerente e diretor) | (A) sim, todas as abas, como o pós-venda na Inadimplência; (B) só `admin` e `gerente` veem tabelas; o perfil do farol vê só o resumo; (C) como A, mas `vendas` não vê "Cliente a cliente", "Prospecção" e "Indicação" (carteira e prospecção de outros vendedores) | **A**: é quem opera o farol no PC; o filtro por vendedor de cada login fica para o perfil supervisor (R-20261123-191448-alexandre) |
| **D2** | Quantos meses de linhas? | (A) só o mês do pacote, como o PC abre; as pendências antigas de entrega vão na junta; (B) os 12 meses que o PC carrega (+1 MB), com o filtro MÊS no site | **A**: os cartões batem com as linhas, e o pacote fica menor |
| **D3** | "Solicitação BAP": quais linhas? | (A) as 7 abas inteiras, como o PC (830 KB hoje, cresce com o arquivo; a trava do §10.7.8 corta se precisar); (B) só as linhas de pedido EM ABERTO (cerca de 25 KB); (C) a aba fica só no PC | **A**: é o "todas as abas" do Alexandre, e cabe com folga. A troca de loja de coleta fica no PC em qualquer opção |
| **D4** | "Ver pedido" (duplo clique no PC: itens, saldo e autorização) | (A) fica no PC nesta entrega; (B) o robô manda pronto o detalhe dos pedidos do mês, só leitura, sem a caixa de autorização (cerca de 300 KB a mais) | **A**: não é aba; vira uma entrega própria se o Alexandre quiser |
| **D5** | O estado escolhido em cima filtra as linhas? | (A) sim, pela mesma regra dos cartões (RN-GER-006); Visita e "Solicitação BAP" com aviso; (B) não: tabelas sempre da BAP inteira, com aviso | **A**: o número do cartão e as linhas contam a mesma história |
| **D6** | Texto livre e nome de motorista | (A) vão: o texto livre passa pela limpeza (telefone, e-mail e CPF/CNPJ viram "[removido]"); `RESPONSÁVEL` vai como o nome do vendedor; (B) `OBSERVAÇÃO`, `JUSTIFICATIVA`, `RESULTADO`, `LINHAS DE INTERESSE` e `RESPONSÁVEL` ficam só no PC | **A**: é o que o gerente lê no PC; nas bases não há telefone nem documento nesses textos |

**Regra:** RN-GER-011 (`docs/produto/03-regras.md`). Os testes citam `test_RN_GER_011_...`.

#### 10.7.10 Ordem de publicação

1. **Contrato** (este §10.7) com as decisões D1 a D6 respondidas.
2. **Núcleo** (modulo-farois): as funções puras (`sem_documento`, `cliente_sem_documento`, `texto_sem_contato`, `linhas_padrao`, `recortes_em_linhas`). Não muda nenhuma tela do PC.
3. **Web antes:** aceita, valida e desenha `tabelas` nos três `rid`, com o corte por perfil; `VERSAO` nova no `/saude`. Sobe com o merge (ADR 0001, adendo 4). A web publicada hoje recusa `tabelas` fora do `pl_inadimplencia`: **o robô novo antes da web derruba o pacote inteiro** (o `vc_painel` também para de atualizar).
4. **Robô depois:** o "instale" no PC (regra 11 do `CLAUDE.md`), só com o `/saude` na versão nova.

A versão do contrato fica em 1. Renomear ou tirar chave desta seção = v2 com ADR.

### 10.8 Formato 2 do pacote: um arquivo por farol e um índice (T-0035, ADR 0003)

Acrescentada em 26/11/2026 (T-0035). Fontes: ADR 0003; o risco 1 do inventário (`recados/anexos/T-0033/inventario-pc-site.md`, §4); o plano R-20261126-175814-gerente-projetos.

**O que muda:** só o **transporte e a guarda**. O conteúdo de cada `relatorios[rid]` é exatamente o das §10.1 a §10.7, sem chave nova nem tirada.
- O "formato do pacote" passa a ter versão própria: 1 = um JSON com todos os faróis (`POST /api/pacote`, como até aqui); 2 = um corpo por farol mais o `fechar` (esta seção).
- O `versao_contrato` continua **1**, e a web nova aceita os dois formatos.
- Renomear ou tirar chave ou rota desta seção = formato 3, com ADR.

Donos: o robô manda (modulo-robo, `bap_automation.enviar_pacote_web`). A web recebe, guarda e lê (modulo-web, `web/app/pacotes.py` e `main.py`).

#### 10.8.1 Quem fala qual formato: `/saude`

```json
{"status": "ok", "versao": "0.4.0", ...,
 "pacote": {"formatos": [1, 2], "lote": "20261126T083000", "farois": 9, "origem": "por_farol"},
 "memoria": {"rss_mb": 182.4, "pico_mb": 251.0, "limite_mb": 512.0, "cache_mb": 41.2, "cache_farois": 3}}
```

| Chave | Tipo | Regra |
|---|---|---|
| `pacote.formatos` | `list[int]` | os formatos que a web recebe. A web antiga não tem a chave = só o 1 |
| `pacote.lote` | `str` ou `null` | o lote vigente (`AAAAMMDDTHHMMSS`, Manaus); `null` sem pacote |
| `pacote.farois` | `int` | quantos faróis o lote vigente tem |
| `pacote.origem` | `"por_farol"`, `"inteiro"` ou `"convertido"` | como o lote vigente chegou: formato 2, formato 1 dividido, ou convertido do disco antigo na partida |
| `memoria.*` | `float` ou `null` | ADR 0003, §4.6. `null` quando o sistema não informa. `memoria_alerta: true` aparece com `pico_mb` acima de 400 |
| `ultimo_pacote` | `str` ou `null` | continua: o `gerado_em` do lote vigente |

- O robô decide o formato pelo `pacote.formatos`. Sem a chave, ou se o GET falhar, ele manda o formato 1.

#### 10.8.2 Disco e índice

- **Disco:** `<BAP_WEB_DADOS>/pacotes/<lote>/`, com o `indice.json`, um `<rid>.json.gz` por farol e os anexos.
  - `<lote>` = `pacotes.nome_arquivo(gerado_em)`.
  - O lote vigente é a maior pasta com `indice.json`.
  - A pasta só aparece pronta: o recebimento acontece em `pacotes/_recebendo/<lote>/` e termina num `os.replace`.
- **Retenção:** os **7** lotes mais novos (`GUARDAR = 7`, RN-POS-003), contando junto os `pacotes/*.json` do formato 1.

```json
{"formato": 2, "lote": "20261126T083000", "origem": "por_farol",
 "versao_contrato": 1, "gerado_em": "2026-11-26T08:30:00-04:00", "ano": 2026, "mes": 11,
 "recebido_em": "2026-11-26T08:31:12-04:00",
 "farois": {
   "pv_pedidos": {"arquivo": "pv_pedidos.json.gz", "sha256": "9a1c…e0", "bytes_gz": 81234, "bytes_json": 912345,
                  "titulo": "Farol de Pedidos", "baixado_em": "2026-11-26T07:12:00-04:00",
                  "gerado_em": "2026-11-26T08:30:00-04:00", "recebido_em": "2026-11-26T08:31:12-04:00",
                  "herdado_de": null,
                  "anexos": {"parciais": {"acum": "pv_pedidos.parcial-acum.png"}, "csvs": "pv_pedidos.csvs.json.gz"}}}}
```

| Chave do farol | Regra |
|---|---|
| `sha256` | o sha256 (hex) dos bytes JSON **descomprimidos** que o robô mandou (`X-BAP-SHA256`). É o "sha do farol" da cobrança (§10.6.5) |
| `bytes_gz`, `bytes_json` | os tamanhos guardados (o JSON sem os anexos). O `bytes_json` é a base do custo estimado no cache (ADR 0003, §4.5) |
| `titulo`, `baixado_em` | copiados do farol (§10.1), para o menu e a faixa sem abrir o arquivo. O `vc_painel` leva `baixado_em: null` |
| `gerado_em`, `recebido_em` | os do lote, ou os do lote de origem quando `herdado_de` não é `null` |
| `herdado_de` | `null`, ou o lote de onde o farol foi copiado (§10.8.4, `manter`) |
| `anexos` | só quando o farol trouxe `parciais` ou `csvs_protheus`. Os arquivos ficam na mesma pasta |

- **O `<rid>.json.gz` é o farol como validado,** com duas diferenças:
  - sem `parciais` e sem `csvs_protheus`, que viram anexos;
  - depois do `tabelas.tirar_abas_com_documento`, que pode tirar uma aba.
- **Na leitura,** a web devolve os anexos às rotas da parcial e do CSV, a partir do disco. O dicionário do farol na memória não leva os anexos.

#### 10.8.3 `POST /api/pacote/<lote>/farol/<rid>`

- **Cabeçalhos:**
  - `Authorization: Bearer <BAP_WEB_TOKEN>`;
  - `Content-Type: application/json`;
  - `Content-Encoding: gzip` (ou ausente, para o corpo sem compressão);
  - `X-BAP-SHA256: <sha256 hex dos bytes JSON descomprimidos>`.
- **Corpo:** `relatorios[rid]` do pacote, serializado com `json.dumps(..., ensure_ascii=False, allow_nan=False, separators=(",", ":"))` em UTF-8.
- **Regras:**
  - `<lote>` = `^\d{8}T\d{6}$`, e `<rid>` está em `pacotes.ACEITOS`;
  - validação = `pacotes.validar_relatorio(rid, corpo)`, a mesma regra do formato 1, farol a farol;
  - o mesmo `rid` de novo no mesmo lote substitui o anterior;
  - no máximo 3 lotes em `_recebendo/` ao mesmo tempo (o mais velho sai).

| Resposta | Quando |
|---|---|
| 200 `{"ok": true, "rid": str, "sha256": str, "bytes_json": int}` | aceito em `_recebendo/<lote>/` |
| 400 | `<lote>` ou `X-BAP-SHA256` mal formado |
| 401 | token ausente ou errado (`WWW-Authenticate: Bearer`) |
| 404 | `<rid>` fora do `ACEITOS` |
| 413 `{"erro": "farol grande demais"}` | gzip acima de `FAROL_GZ_MAX` (24 MB), descomprimido acima de `FAROL_CORPO_MAX` (24 MB) ou JSON sem anexos acima de `FAROL_JSON_MAX` (10 MB) |
| 415 | `Content-Type` diferente de `application/json`, ou `Content-Encoding` diferente de `gzip`/ausente |
| 422 `{"erro": "sha256"}` | o sha256 não bate |
| 422 `{"erro": "esquema inválido", "detalhes": [...]}` | a validação recusou (até 10 erros, sem dado pessoal) |

#### 10.8.4 `POST /api/pacote/<lote>/fechar`

```json
{"versao_contrato": 1, "gerado_em": "2026-11-26T08:30:00-04:00", "ano": 2026, "mes": 11,
 "farois": {"vc_painel": "5d1f…", "pv_pedidos": "9a1c…e0"},
 "manter": ["vc_visitas"]}
```

- **O que a web confere:**
  - `pacotes.validar_topo` (as regras do topo do formato 1) e `nome_arquivo(gerado_em) == <lote>`;
  - cada `rid` de `farois` está em `_recebendo/<lote>/` com aquele `sha256`. Um `rid` recebido e fora de `farois` é descartado;
  - `farois` tem de 1 a `LOTE_FAROIS_MAX` (60) itens.
- **`manter`:** opcional. São os faróis que o robô montou, mas não conseguiu entregar (413, 422 ou rede depois das 3 tentativas).
  - A web copia o farol do lote vigente para o novo, com `herdado_de`. Isso só acontece se ele existe lá e se o `gerado_em` dele tem até 26 h. Sem isso, o farol fica fora.
  - O farol que **não montou** no PC (`erro_montagem`) nunca vai no `manter`.
  - Vale pela decisão da ADR 0003, §4.4 (A, R-20261126-182227-alexandre).
- **Depois do `fechar`:** grava o `indice.json` e move a pasta para `pacotes/<lote>/`. Em seguida, roda a retenção e a limpeza (`_recebendo` com mais de 2 h sai).

| Resposta | Quando |
|---|---|
| 200 `{"ok": true, "lote": str, "farois": int, "herdados": [rid], "vigente": bool}` | fechado. `vigente: false` quando já existe um lote mais novo. O `fechar` repetido de um lote fechado responde igual |
| 400 | corpo fora do formato |
| 409 `{"erro": "faltam", "farois": [rid]}` | um `rid` não foi recebido ou tem outro `sha256` (só os `rid`, sem conteúdo). O robô reenvia esses faróis e fecha de novo |
| 422 `{"erro": "esquema inválido", "detalhes": [...]}` | o topo não passou |

#### 10.8.5 Formato 1 na web nova

- O `POST /api/pacote` (§10, ADR 0001, §4.3) continua, com o mesmo teto (`BAP_WEB_PACOTE_MAX_MB`) e a mesma validação (`pacotes.validar`).
- A web divide o pacote aceito num lote (`origem: "inteiro"`), com as mesmas funções do §10.8.3, e ele vira o vigente.
- Ele sai numa ADR futura, depois de 2 semanas sem uso no log.

#### 10.8.6 Diários (cobrança e edições)

- Os formatos dos dois diários e das APIs do robô (§10.6.5, §10.6.6, `/api/edicoes`) **não mudam**.
- **Cobrança:** o `pacote_sha` de cada registro passa a ser o `sha256` do farol `pl_inadimplencia` no índice (§10.8.2).
  - O item da página sai do farol daquele sha (se o lote ainda está entre os 7); senão, do farol vigente; senão, 404 (§10.6.4).
  - Um sha do formato 1 (do pacote inteiro) não é achado e cai no vigente.
  - O PC não lê o campo.
- **Edições:** a marca "Aguardando o PC" compara a confirmação com o `recebido_em` **do farol** (§10.8.2), não com o do pacote.

#### 10.8.7 Tetos e cortes no robô

**Teto do farol.** `WEB_FAROL_TETO_MB = 8`, medido no JSON do farol sem anexos.
- Acima dele entra `_cortar_farol_web(rid, farol, teto_mb)`, uma função pura que devolve outro dicionário.
- O robô corta na ordem de `_CORTES_FAROL_WEB[rid]` e para assim que o farol cabe.
- Todo corte deixa o aviso dele em `avisos`, com o texto do §10.7.6.

| `rid` | Cortes, nesta ordem | Aviso |
|---|---|---|
| `pv_pedidos` | 1. a "Solicitação BAP" fica só com as linhas EM ABERTO (as listas de exclusão vão inteiras) | `AVISO_SOLICITACAO_ABERTO` |
| | 2. todas as `tabelas` saem | `AVISO_ABAS_FORA` |
| `pl_entregas` | 1. a junta "Pendências dos meses anteriores" sai | `AVISO_JUNTA_ENTREGAS` |
| | 2. a aba "Entregas" fica só com as linhas mais recentes. A ordem é pela `DT. PED` (ISO); sem ela, pela `DT. NF`. O robô tenta 75%, 50% e 25% das linhas, nesta ordem, e para na primeira que cabe. Os `tons` saem junto, linha a linha. As colunas não mudam | `AVISO_ENTREGAS_RECENTES` (um só, qualquer que seja a fatia) |
| | 3. todas as `tabelas` saem (o farol cai no §10.1) | `AVISO_ABAS_FORA` |
| `vc_visitas` | 1. "Cliente a cliente" sai | `AVISO_ABAS_FORA` |
| | 2. todas as `tabelas` saem | `AVISO_ABAS_FORA` |
| os outros | todas as `tabelas` saem | `AVISO_ABAS_FORA` |

**Anexos acima do teto** (nos dois formatos; antes do teto do farol). Os tetos são os mesmos da web (`web/app/pacotes.py`). A web recusaria o farol inteiro (422), então o robô tira **só o anexo** e o farol segue.

| Anexo | Teto | O que sai | Aviso |
|---|---|---|---|
| `parciais` | `MAX_PNG_B64` = 3.000.000 caracteres base64, por imagem | só a imagem acima do teto. As outras ficam; sem nenhuma, a chave sai | `AVISO_PARCIAIS_FORA` |
| `csvs_protheus` | até 60 CSVs; até 200.000 bytes UTF-8 por CSV; `MAX_CSVS_TOTAL` = 1.500.000 bytes somados | se **qualquer** teto estoura, **todos** os CSVs saem (a lista do Protheus não vai pela metade) | `AVISO_CSVS_FORA` |

**Formato 1 (web antiga).** Continuam o `_cortar_pacote_web` e o `WEB_PACOTE_TETO_MB = 20` do §10.7.8. O corte dos anexos acima do teto vale também aqui.

#### 10.8.8 Ordem de publicação

1. Este contrato e a ADR 0003.
2. **Web antes** (modulo-web): as rotas do §10.8.3 e do §10.8.4, o formato 1 dividido, o `/saude` com `pacote` e `memoria`, e `VERSAO = "0.4.0"`. Sobe com o merge (ADR 0001, adendo 4).
3. **Robô depois** (modulo-robo): o envio por farol, com a volta ao formato 1 pelo §10.8.1. Ele chega à produção pela rotina diária, só com o `/saude` na versão do `main` (ADR 0002, limite 3).

A matriz robô × web está na ADR 0003, §4.7: as quatro combinações funcionam.

### 10.9 Edição pela web: a `edicao` da tabela, a linha nova, o corte por coluna e a config (T-0021 v4, T-0023 v2, T-0025 v2)

Acrescentada em 27/11/2026. **Acréscimo compatível: o contrato continua na v1.**

Fontes:
- RN-GER-012, RN-GER-014, RN-GER-015 e RN-GER-016 (`docs/produto/03-regras.md`, a fonte das regras);
- R-20261126-171559-alexandre e a decisão 6 A do R-20261126-180314-alexandre. O que elas dizem está no §10.9.4, no §10.9.5 e no §10.10.1;
- as P1 a P3 (A), em R-20261127-013010-alexandre;
- ADR 0001, adendo 6, e ADR 0005.

O que esta seção faz:
- **registra a forma que já está no `main`** desde a T-0021 v4 (#109 a #112): `web/app/edicoes.py` (`LUGARES`, `erro_spec`, `valores_do_form`, `Fila`) e `bap_automation.py` (`EDICOES_WEB`, `edicao_web`, `validar_edicao_web`, `aplicar_edicao_web`, `gravar_edicoes_pc`). Até aqui, ela só existia no código;
- **acrescenta** o que a T-0023 v2 e a T-0025 v2 pedem: a linha nova, o texto longo, a data livre, os lugares novos, o corte por coluna e por perfil, e a config editada pela web.

**Exceção às listas "Fora, sempre" do §10.1 e do §10.7.2:** a chave `edicao` vai no pacote **só** na forma desta seção e **só** nos lugares da §10.9.3. Em qualquer outro lugar, ela continua proibida, e a web recusa o pacote. As outras chaves proibidas não mudam (§10.10.3).

Donos:
- o núcleo do PC dá a especificação da edição de cada tabela e os tetos do texto (modulo-farois: `relatorios_nucleo`; as listas fechadas vêm dos módulos do pós-venda, de modulo-posvenda);
- o robô traduz, confere e grava no PC pela mesma função da tela do PC (modulo-robo);
- a web valida, desenha o formulário e guarda a fila (modulo-web).

#### 10.9.1 `EdicaoWeb` (a chave `edicao` de uma `TabelaWeb7`)

| Chave | Tipo | Regra |
|---|---|---|
| `modulo` | `str` | o módulo de gravação do PC; tem de ser o do lugar (§10.9.3) |
| `acao` | `str \| null` | o rótulo da coluna de ação (1 a 30 caracteres; ex.: "Autorização", "Editar") |
| `chaves` | `list[str]` | uma chave por linha de `linhas`, na mesma ordem (`^[\w .\|/-]{0,80}$`). `""` = linha sem edição (ex.: nota anterior ao controle de 01/10/2026) |
| `campos` | `list[CampoWeb]` | de 1 a **16** campos (eram 10; a Garantia tem 14) |
| `novo` | `{"rotulo": str} \| null` | **nova (T-0023/T-0025).** Com ela, o admin cria uma linha nova pela web (§10.9.2). `rotulo`: 1 a 30 caracteres, ex.: "Nova garantia", "Novo expositor". Só nos lugares com "linha nova" na §10.9.3 |

**`CampoWeb`:**

| Chave | Tipo | Regra |
|---|---|---|
| `campo` | `str` | `^[a-z][a-z0-9_]{0,29}$`, sem repetir na tabela; é o nome que a função do PC recebe |
| `rotulo` | `str` | 1 a 60 caracteres |
| `coluna` | `str \| null` | a coluna da tabela que mostra o valor de hoje (pode ser oculta). `null` = o campo não aparece na tabela |
| `tipo` | `"lista" \| "data" \| "texto" \| "numero"` | |
| `opcoes` | `list[str]` | até 400, de até 80 caracteres. Em `data`: `dd/mm/aaaa`. **Data com `opcoes` vazia (nova) = data livre:** uma data que existe no calendário, de 01/01/2020 até hoje + 1 ano. Com `opcoes`, só elas (como hoje) |
| `caixa` | `bool` | o texto mantém maiúsculas e minúsculas (senão vira maiúsculas, como no PC) |
| `grupos`, `grupo_linhas` | listas | as opções por linha (o `opcoes_de` do PC), só em `lista`; andam juntas |
| `linhas` | `list[int]` | as linhas onde o campo vale (o `so_se` do PC). Campo com `linhas` não aparece na linha nova |
| `sugestoes_linhas` | `list[str]` | uma sugestão por linha, só em `texto` e `numero` |
| `max` | `int` | **nova.** O teto do texto, de 1 a **600**; sem ela, 60 (`edicoes.MAX_TEXTO`). Só em `texto` e `numero`. O número vem do núcleo (abaixo) |
| `multilinha` | `bool` | **nova.** Caixa de várias linhas (`textarea`). Só em `texto`, e implica `caixa: true` |
| `padrao` | `str` | **nova.** O valor inicial do campo na linha nova (até 80 caracteres). `"@hoje"` = a data de hoje em Manaus, no momento em que o formulário abre. Ignorada na edição de linha que já existe |

**Teto do texto, um lugar só:** `relatorios_nucleo.MAX_TEXTO_EDICAO`, `{(módulo, campo): int}` (modulo-farois).
- O núcleo põe esse número no `max` da `edicao`.
- O robô usa o mesmo número (ele importa o núcleo, como já faz com o `_edicao_autorizacao`), em dois momentos:
  1. **Na montagem do pacote** (`bap_automation.edicao_web`, chamada pela `_tabela_web7`): o `max` da `edicao` do PC (sem ele, `relatorios_nucleo.MAX_TEXTO_PADRAO`) diferente de `relatorios_nucleo.max_texto_edicao(módulo, campo)` levanta `ValueError`. A tabela vai ao pacote **sem a chave `edicao`** (fica só de leitura) e o log ganha um aviso com o farol e a tabela, sem dado pessoal. Nada chega ao site para recusar.
  2. **Na hora de aplicar a edição** (`bap_automation.validar_edicao_web`, chamada pela `aplicar_edicao_web`): o texto que passa de `max_texto_edicao(módulo, campo)` é recusado com o motivo de `bap_automation.motivo_texto_web(maximo)`, com o teto do campo.
- A frase é "texto inválido (até {maximo} caracteres, sem CPF, CNPJ, telefone ou e-mail)"; sem `maximo` (`None`), o teto é o padrão do núcleo (`relatorios_nucleo.MAX_TEXTO_PADRAO`).
- A web corta o valor bruto em `max` + 100 caracteres (hoje, 200 fixos).

**Regras do texto livre**, na web e no robô:
1. **Comparação:** depois do `strip`, com `\r\n` e `\r` trocados por `\n` nos dois lados (o valor de hoje e o digitado). Sem mudança, o campo não vai.
2. **Controle:** caractere de controle é recusado. Na `multilinha`, só a quebra de linha passa.
3. **Dado pessoal** (regra 6, RN-GER-011): o texto é recusado se tiver qualquer trecho que `relatorios_nucleo.texto_sem_contato` trocaria por `"[removido]"`, ou seja, `texto_sem_contato(v) != v`.
   - Frase: "<rótulo>: sem CPF, CNPJ, telefone ou e-mail.".
   - A regra vale também nas seções da config (§10.9.5).
   - **Fonte única dos padrões:** o bloco abaixo, que é o do núcleo (`_EMAIL`, `_DOC_MEIO`, `_DOC_SOLTO`, `_FONE`; o trecho em R$ de `_VALOR_RS` nunca é telefone).
   - O robô chama o próprio `texto_sem_contato`, sem cópia.
   - A web, que não importa código do PC, tem **uma** cópia (`edicoes.RE_PESSOAL`, que troca a de hoje, mais fraca: ela só pegava telefone com hífen).
   - Um teste do `testes` confere que o núcleo e a web são iguais a este bloco.

   ```text padroes-pessoais
   EMAIL [\w.+\-]+@[\w\-]+(?:\.[\w\-]+)+
   DOC_MEIO (?<![\w])(?:\d{2}\.?\d{3}\.?\d{3}/?\d{4}-?\d{2}|\d{3}\.?\d{3}\.?\d{3}-?\d{2})(?![\w])
   DOC_SOLTO (?<!\d)(?:\d{14}|\d{11})(?!\d)
   FONE (?<![\w])(?:\+?55[\s.\-]?)?(?:\(?\d{2}\)?[\s.\-]?)?9?\d{4}[\s.\-]?\d{4}(?![\w]|,\d)
   VALOR_RS (R\$\s*\d[\d.]*(?:,\d+)?)
   ```

4. **"[removido]" nunca volta ao PC** (regra 7). O valor de hoje que a web mostra já passou pela limpeza do §10.10.3. Se o texto enviado contém `"[removido]"`:
   - a web recusa com "<rótulo>: tire o "[removido]" e escreva o texto de novo.";
   - o robô também recusa, com `MOTIVO_REMOVIDO_WEB` = "texto com trecho removido pelo site".
   Assim, o original do PC nunca é trocado pelo texto limpo.

**Corpo do formulário:** até **32 KB** no Editar (`main.FORM_MAX`; eram 16 KB). A página dos parâmetros tem teto próprio (§10.9.5).

#### 10.9.2 A linha nova (`novo`)

- **Quem:** só o admin (`edicoes.EDITA`, RN-GER-012). O botão (o `rotulo` do `novo`) fica na barra das ações da aba (tela-bc3 §5 e §11). Ele é o botão principal da aba e só é desenhado para o admin: o corte é no servidor.
- **Formulário:** `GET /farol/<rid>/editar?tab=<título>&novo=1`. Mostra os campos sem `linhas`, cada um com o `padrao` dele. Sem linha de origem, não há resumo nem "Ver pedido".
  - **Ticket da garantia** (a regra fica só aqui): o `padrao` do `ticket` é o `garantias.novo_ticket` do pacote. **A web não calcula número.**
    - A linha nova da garantia leva na fila `antes` = `{"ticket": "<o padrão que o formulário mostrou>"}`.
    - No robô: se o `ticket` enviado é igual ao `antes.ticket` e esse número já existe no `_GARANTIAS` (gravado nesta rodada ou em qualquer outra, por exemplo com o pacote atrasado), o robô grava com o `garantias.novo_ticket` da hora, como o `EXPnnnn` dos Expositores.
    - O ticket digitado diferente do padrão segue a regra de hoje (`garantias.renomear`): se já existe, `erro` com "já existe uma garantia com esse número".
- **Envio:** `POST /farol/<rid>/editar` com `novo=1`. Vai só o que mudou em relação ao `padrao`, mais os campos obrigatórios do lugar (§10.9.3). Sem nenhum campo diferente do padrão, a resposta é 400 com "Preencha pelo menos um campo além dos padrões.".
- **Na fila** (`<dados>/edicoes/EDICOES_WEB_<AAAA-MM>.jsonl`, só acréscimo): uma linha `edicao` como as outras, com 2 diferenças:
  - `chave` = `"NOVO-"` + 8 dígitos hexadecimais maiúsculos, gerados pela web (`uuid4`). Ex.: `NOVO-3F9A01C2`;
  - `"novo": true`; `antes` = `{}`, menos na garantia (`antes.ticket`, acima).
- **API do robô:** `GET /api/edicoes` passa o `novo` sem mudança. O robô antigo não conhece os lugares novos e devolve `erro` com `MOTIVO_LUGAR_WEB`; nada é gravado.
- **No robô:** a chave tem de casar com `^NOVO-[0-9A-F]{8}$`, e o lugar tem de aceitar linha nova. A gravação é idempotente pelo `id` (`APLICADAS_WEB_<máquina>.jsonl`, que já existe): a linha nova nunca é criada duas vezes.
- **Na tela:** ao lado do botão, a contagem das novas pendentes com a marca `edicoes.MSG_AGUARDA` ("2 · Aguardando o PC"), até chegar um farol com `recebido_em` depois da confirmação (a mesma regra da `edicoes.marca`). Depois disso, a linha nova já está na tabela, com a chave que o PC deu.

#### 10.9.3 Os lugares

A web aceita `edicao` só nestes pares (`edicoes.LUGARES`), e o robô só grava nestes (`EDICOES_WEB`). Fora deles, a web recusa o pacote, e o robô recusa a edição. O teto de cada texto é o do `MAX_TEXTO_EDICAO` (§10.9.1).

| `(rid, tabela)` | `modulo` | Onde grava no PC | Campos (tipo no robô) | Linha nova | Função do PC | Como escreve |
|---|---|---|---|---|---|---|
| `("pv_pedidos", "Pedidos")` | `autorizacoes` | `RELATORIOS/_AUTORIZACOES` | `codigo` (livre), `por` (lista) | não | `autorizacoes.gravar` | diário, só acrescenta (T-0021 v4) |
| `("pl_entregas", "Entregas")` e `("pl_entregas", "Pendências dos meses anteriores")` | `pos_venda` | `ACOMPANHAMENTO_POS_VENDA.xlsx`, aba `ENTREGAS` | `etapa`, `transportadora` (lista), `prevista_manual`, `entregue_em` (data), `responsavel` (livre), `frete_real` (valor) | não | `pos_venda.gravar_edicoes` | primeiro o diário `_EDICOES_POS_VENDA`, depois as colunas da assistente da linha (T-0021 v4) |
| `("pl_ncc", "NCC pendentes")` | `ncc` | `RELATORIOS/_NCC` | `status` (lista do PC, a do `edicao` do núcleo), `dt_mov` (data livre) | não | `ncc_controle.gravar` | diário, só acrescenta |
| `("pl_devolucoes", "Devoluções")` | `pos_venda` | `ACOMPANHAMENTO_POS_VENDA.xlsx`, aba `DEVOLUCOES` | `etapa` (lista `pos_venda.ETAPAS_DEVOLUCAO`), `motivo` (lista do PC), `autorizado_por` (livre), `recebida_em` (data), `credito` (lista do PC), `credito_em` (data), `responsavel` (livre) | não | `pos_venda.gravar_edicoes` | como as Entregas: primeiro o diário, depois as colunas da assistente |
| `("pl_garantias", "Garantias")` | `garantias` | `RELATORIOS/_GARANTIAS` | `ticket` (ticket), `dt_solicitacao`, `dt_prazo`, `dt_retorno` (data livre), `status` (lista `garantias.STATUS`), `resultado` (lista `garantias.RESULTADOS`), `cod_cliente`, `cod_produto`, `descricao`, `qtd` (livre), `reclamacao`, `pendencias`, `retorno_cliente`, `observacao` (longo, `multilinha`) | **sim**: `ticket` obrigatório, com o `padrao` = `garantias.novo_ticket`; `dt_solicitacao` com `"@hoje"`; `status` `ABERTO`; `resultado` `PENDENTE` | `garantias.gravar`, `garantias.renomear` (troca e conferência do ticket) e `garantias.prazo_padrao` | diário, só acrescenta. O prazo igual ao padrão (RN-POS-005) fica em branco, como no PC |
| `("farol_pv" \| "farol_vc" \| "farol_pl", "Hoje" \| "Pendentes de marcação" \| "Até hoje")` (9 pares) | `farol` | `RELATORIOS/FAROL_DDR_BAP_<AAAA-MM>.xlsx`, a aba da pessoa | `status` (lista `farol_ddr.STATUS`), `motivo` (lista do PC) | não | `farol_ddr.gravar_marcacoes` | **no lugar**: as células STATUS e MOTIVO da linha da atividade (exceção abaixo) |
| `("tm_expositores", "Expositores")` | `expositores` | `ACOMPANHAMENTO_EXPOSITORES.xlsx`, aba `EXPOSITORES` | `status`, `categoria`, `uf`, `qtd` (lista do PC), `data`, `data_assinatura` (data), `cliente`, `descricao`, `cidade`, `observacoes` (livre) | **sim**: o PC dá a chave `EXPnnnn` e a data de hoje; `status` `Solicitado` e `qtd` 1 por padrão (`expositores.gravar_edicoes`) | `expositores.gravar_edicoes` | a linha nova entra no fim; a edição é **no lugar**, nas células da linha (exceção abaixo) |
| `("vc_champions", "Parâmetros das campanhas")` | `champions` | `champions_config.json` (raiz da pasta de produção) | as seções da §10.9.5 | — | `bap_champions.validar` e `bap_champions.gravar` | **no lugar**: o arquivo inteiro, pela troca atômica do PC (exceção abaixo). Esta é a config, não uma tabela (§10.9.5) |

**Chaves por lugar** (o robô confere o formato antes de gravar):
- NCC: a chave do `ncc_controle.chave` (filial, prefixo, número e parcela);
- Devoluções: a `CHAVE` da linha da aba `DEVOLUCOES`;
- Garantias: o ticket; na linha nova, `NOVO-xxxxxxxx`;
- Farol DDR: `"AAAA-MM|<aba>|<linha>"`. O robô tira o arquivo do mês (`FAROL_DDR_BAP_<AAAA-MM>.xlsx`) da chave, **nunca de texto vindo da web**, e confere que a aba é a que o núcleo dá àquele `rid` naquele mês;
- Expositores: `EXPnnnn`; na linha nova, `NOVO-xxxxxxxx`.

**Regra 7 e RN-GER-012:**
- `_NCC`, `_GARANTIAS`, `_AUTORIZACOES` e `_EDICOES_POS_VENDA` só recebem linha nova, sempre pela função do PC. O robô nunca reescreve nem apaga linha de diário.
- **Exceção da RN-GER-012, a edição no lugar:** DDR, Expositores e a config gravam com a mesma função da tela do PC. As 2 garantias:
  1. **o valor anterior fica gravado.** Na linha do `APLICADAS_WEB_<máquina>.jsonl` (só acrescenta), o robô grava também o `antes` da fila, que a web já manda (o valor de hoje de cada campo; na config, a seção anterior inteira). Cada troca no lugar pode ser desfeita, mesmo várias no mesmo dia;
  2. **cópia antes.** Antes da **primeira** gravação do dia em cada um desses arquivos, o robô copia o arquivo, byte a byte, para `RELATORIOS/_EDICOES_WEB/ANTES/<AAAA-MM-DD>_<nome do arquivo>`.
     - Se a cópia do dia já existe, ela não é refeita.
     - Se a cópia falha, nada é gravado: a edição fica `pendente`, com "falha de disco".
     - O robô nunca apaga a cópia. [SUPOSIÇÃO] Medido nas bases: 150 KB (DDR), 10 KB (Expositores) e menos de 10 KB (champions) por dia com edição. São menos de 60 MB por ano.
- A planilha de acompanhamento ganha linha só pela linha nova. A edição muda só as colunas da assistente, como a tela do PC fazia.
- A tela do PC fica só leitura em cada lugar desta tabela (menos o contato da garantia, RN-GER-012): `bap_relatorios.EDICAO_SO_WEB`, com a frase `bap_relatorios.MSG_EDICAO_SO_WEB`.

#### 10.9.4 Corte por coluna e por perfil (`tabelas.RESTRITAS`)

Novo mecanismo da web (T-0025), para o "TOTAL A PAGAR só para admin, gerente e diretor" (RN-GER-015). O `VE_TABELAS` decide por aba; este decide por coluna, dentro de uma aba que o perfil já vê.

```python
# web/app/tabelas.py
RESTRITAS = {
    # (rid, título da tabela): {nome da coluna: perfis que veem}
    ("vc_champions", "Vendedores"): {"TOTAL A PAGAR": ("admin", "gerente", "diretor")},
    ("vc_champions", "Supervisores"): {"TOTAL A PAGAR": ("admin", "gerente", "diretor")},
}
```

**Para o perfil fora da lista, a coluna some antes do HTML, em todo lugar:**
- na grade, no popup da linha e na linha fechada do M3 (tela-bc3 §6);
- na busca: o texto da coluna não é buscado;
- no Exportar (Excel e PDF);
- na linha de total: a célula sai junto com a coluna;
- nos filtros: o filtro sobre a coluna sai;
- nos cartões da aba (`kpis_padrao`): sai o cartão que tem a chave `coluna` (abaixo) com o nome dela;
- nos cartões do Resumo (`kpis` do topo e `recortes`): sai o cartão cuja `coluna` é restrita em alguma tabela do farol;
- na ordenação pela coluna: a ordem pedida é ignorada.

Esconder com CSS não basta. O teste pede a página, o Excel e o PDF como `vendas` e confere que o texto "TOTAL A PAGAR" não aparece.

**`Kpi.coluna`** (nova, opcional): `str`, o nome da coluna que o cartão soma. Só serve ao corte: o cartão com `coluna` restrita sai para quem não vê a coluna.
- Quem põe é o núcleo, no próprio cartão: `relatorios_nucleo.bap_champions`, `cartoes_de`, `"coluna": "TOTAL A PAGAR"` (modulo-farois).
- O robô passa a chave sem mudança.

**A conta, conferida no núcleo** (`relatorios_nucleo.bap_champions`, `main` em `a32b610`):
- TOTAL A PAGAR = PTS VÁLIDOS + PTS RELÂMPAGO, linha a linha. PTS VÁLIDOS = PTS se a SITUAÇÃO é LIBERADO; senão, 0;
- é **pontos** (coluna `int`), sem conversão para R$. O `campanha_export` leva o mesmo número como "Valor" da premiação;
- nenhuma coluna em R$ das Campanhas entra na conta. FAT. BRUTO, DEVOLUÇÕES, FAT. LÍQUIDO e DESAFIO são a base da trava (RN-GER-001 e RN-GER-002), e PEDIDOS NO DIA, BAP NO DIA e META BAP são a base da relâmpago;
- **por isso, `vendas` refaz o TOTAL A PAGAR somando as duas colunas que vê** (e a aba "Campanha relâmpago" mostra os PTS por pessoa). O corte tira a coluna e o cartão, não o número.

**O que `vendas` vê:** a RN-GER-015 (P4 A): os pontos ficam, e saem a coluna e o cartão. A alternativa, se o Alexandre pedir: `docs/desenho/T-0025.md`, §7, P4.

**O diretor:** vê o TOTAL A PAGAR no Resumo (P1 A): o cartão "Total a pagar (pontos)" nos `kpis` do topo das Campanhas, com `coluna` = "TOTAL A PAGAR". O número = a soma da coluna nas abas Vendedores e Supervisores, calculada pelo núcleo. Pelo `RESTRITAS`, `vendas` não o vê.

#### 10.9.5 Parâmetros das campanhas: a config editada pela web (`vc_champions`; ADR 0005)

**No pacote:** a chave nova `parametros_edicao` no farol `vc_champions`.
- Ela entra na **lista branca do §10.1**, só neste `rid`.
- O robô só a manda se `bap_champions.ler` funcionar.
- A web a lê só para o admin. Ela nunca vai para o HTML de outro perfil, nem para o Exportar.

```python
relatorios["vc_champions"]["parametros_edicao"] = {
    "modulo": "champions",
    "rotulo": "Parâmetros das campanhas",
    "competencia": "AAAA-MM",                   # o mês do pacote (a equipe do mês editável)
    "alterado_em": "AAAA-MM-DD HH:MM",          # do arquivo; "" se nunca gravado
    "alterado_por": "...",                      # idem (login do PC ou "web:<login>")
    "secoes": [Secao, ...],                     # na ordem das abas do bap_relatorios.DialogoChampions
}
```

O aviso do PC "Parâmetros alterados em ... por ..." sai dos `avisos` do farol (`_AVISO_SO_PC_WEB`) e fica só no `alterado_em` e no `alterado_por`, que o admin vê.

**As 6 seções e as chaves do arquivo** (`bap_champions.PADRAO`), na ordem do PC:

| `secao` | Aba do PC | Chaves do `champions_config.json` |
|---|---|---|
| `pontos` | Pontos e trava | `pontos_por_mil`, `bonus_confronto`, `acel_vendedor`, `acel_supervisor`, `acel_aux`, `trava_pct`, `sla_faturamento_dias`, `sla_faturamento_meta_pct`, `sla_entrega_meta_pct`, `categoria_pecas` |
| `aux` | Aux. Técnico | `aux` |
| `jogos` | Confrontos | `jogos` |
| `fora` | Fora do jogo | `fora_do_jogo` |
| `relampago` | Campanha relâmpago | `relampago` |
| `equipe_mes` | Equipe do mês | `equipes_mes["<competencia>"]`: **só o mês do pacote**. Os outros meses não vão e não mudam |

**`Secao`:**

| Chave | Tipo | Regra |
|---|---|---|
| `secao` | `str` | a da tabela acima |
| `rotulo` | `str` | o nome da aba no PC |
| `valor` | `dict \| list` | a seção tirada do **`bap_champions.ler(raiz)`** (o arquivo mesclado com o `PADRAO`), sem `alterado_em` e `alterado_por`. Em `pontos`, um `dict` com as 10 chaves; em `equipe_mes`, a lista do mês (`[]` se o mês não tem equipe) |
| `sha` | `str` | 16 dígitos hexadecimais: o SHA-256 de `json.dumps(valor, sort_keys=True, ensure_ascii=False)`. O robô calcula o mesmo sha sobre o `bap_champions.ler` no passo 2 (abaixo): os dois lados usam a mesma leitura |
| `opcoes` | `dict[str, list]` | as listas da tela do PC: `jogadores` (`[código, nome]` dos vendedores e supervisores do mês, do `_champions`), `supervisores` (`[código, nome]`) e `semanas` (as segundas-feiras do mês e as 4 seguintes, em ISO). Só as que a seção usa |

**Tetos:**
- uma seção enviada pela web vai até 32 KB;
- lista com até 300 itens (jogos, relâmpago, pessoas da equipe do mês);
- texto com até 80 caracteres, com as regras do texto livre (§10.9.1);
- o `parametros_edicao` inteiro vai até 256 KB. **Acima disso, o robô tira só o bloco**, antes do teto do farol, como os anexos do §10.8.7, e põe `AVISO_PARAMETROS_FORA` (§10.7.6) nos `avisos`. As Campanhas seguem atualizando para todos;
- **corpo do `POST /farol/vc_champions/parametros`:** até 128 KB (o JSON da seção cresce no formulário); é um teto próprio da rota, fora do `FORM_MAX`.

[SUPOSIÇÃO] A `meta` da `equipe_mes` é o desafio comercial, a mesma que a trava compara (RN-GER-001).

**Tela:** `GET /farol/vc_champions/parametros`, só para o admin (403 para os outros). As 6 seções viram as abas da página, com o mesmo layout do Editar (tela-bc3), e "Salvar" grava uma seção por vez.

**Na fila:** uma linha `edicao` com:
- `rid` `vc_champions`;
- `tabela` `"Parâmetros das campanhas"`;
- `modulo` `champions`;
- `chave` = a `secao`;
- `valores` = `{"valor": "<JSON da seção nova, em texto>"}`;
- `antes` = `{"sha": "<sha da seção no pacote>", "valor": "<JSON da seção no pacote>"}`. O `valor` vai para o `APLICADAS_WEB` (§10.9.3).

**No robô** (`aplicar_edicao_web`, ramo `champions`), em 7 passos. Os testes seguem estes passos, um teste por passo:
1. lê com `bap_champions.ler(raiz)`;
2. se o sha da seção nessa leitura for outro que o `antes.sha`, para: `erro`, "os parâmetros mudaram depois que a tela abriu; abra de novo". Assim, duas edições da mesma seção na mesma rodada não se apagam;
3. confere a forma da seção (as chaves e os tipos do `bap_champions.PADRAO`, e os tetos acima);
4. troca **só** aquela seção. Na `equipe_mes`, troca só `equipes_mes["<competencia>"]`;
5. roda o `bap_champions.validar`. Erro de validação vira `erro`, com a primeira mensagem do PC (frase sem dado pessoal);
6. faz a cópia antes (§10.9.3);
7. grava com `bap_champions.gravar(raiz, cfg, por="web:<login>")`.

**Na tela do PC:** o `DialogoChampions` fica só leitura (o "Salvar" mostra `MSG_EDICAO_SO_WEB`). O "Exportar campanha" fica só no PC (item 5 do R-20261126-175814-gerente-projetos).

#### 10.9.6 Ordem de publicação (a fonte única: vale para cada lote da T-0023 e da T-0025)

0. **Antes:**
   - o `tela-bc3.md` (T-0033) no `main`, com os PRs da T-0033 que trazem a `GRADE` e a casca BC3;
   - este contrato e as ADRs no `main`;
   - na T-0025, a T-0023 v2 no `main`. O lote B só começa com o lote A no `main`.
1. **Testes que destravam o CI** (testes): as travas de escopo (`tests/escopo_farois_web.py`) passam a aceitar os `rid` novos como **opcionais**, como o `FAROIS_LOTE2`.
2. **Web** (modulo-web): aceita e desenha tudo o que as §10.9 e §10.10 pedem, e põe a `VERSAO` nova no `/saude`. Sem o robô novo, nada muda na tela. **Ela vem antes do robô** porque a web velha recusaria o farol novo (como na T-0024).
3. **Núcleo** (modulo-farois, PR 1): a `edicao` da Garantia, as 3 colunas ocultas, o `MAX_TEXTO_EDICAO`, o `Kpi.coluna` e o cartão da P1 A. Não muda o que a tela do PC deixa fazer.
4. **Robô** (modulo-robo): manda os faróis novos e grava as edições. Na produção, ele só é instalado com a web nova no `/saude` (ADR 0002, limite 3).
5. **PC só leitura** (modulo-farois, PR 2): `EDICAO_SO_WEB`, o "Nova garantia", o "Novo" dos Expositores e o `DialogoChampions`. **Ele vem por último** porque a rotina diária instala o `main` inteiro de uma vez. Toda instalação que trouxer o PC só leitura traz junto o robô que já grava a edição da web. Enquanto o robô não chega à produção, o PC continua editável e nada se perde. A ordem não depende de horário.
6. **Testes finais** (testes): os critérios das tarefas, com valor × regra.

Cada merge no `main` reinicia as 2 h do limite 1 da ADR 0002. Um merge entre 04h30 e 06h30 só adia a instalação para o dia seguinte; ele não troca nada pela metade.

#### 10.9.7 Quem edita, por lugar (T-0054)

Acrescentada em 27/11/2026. **Acréscimo compatível: o contrato continua na v1.** Fontes: R-20261127-100158-alexandre, P1 A e P2 A do R-20261127-103925-alexandre, RN-POS-010 e RN-POS-011. Desenho: `docs/desenho/T-0054.md`.

- **Padrão:** o da RN-GER-012. Só o perfil `admin` edita (`edicoes.EDITA`).
- **Exceção por lugar:** a mesma tabela na web (`edicoes.EDITA_LUGAR`) e no robô (`bap_automation.EDITA_LUGAR_WEB`). Um teste do `testes` confere que as duas são iguais a esta.

| `(rid, tabela)` | Perfis que editam |
|---|---|
| `("pl_entregas", "Entregas")` | `admin`, `pos_venda` |
| `("pl_entregas", "Pendências dos meses anteriores")` | `admin`, `pos_venda` |
| `("pl_fretes", "Notas com frete")` | `admin`, `pos_venda` (RN-POS-010; vale quando o lugar entrar em `LUGARES` e `EDICOES_WEB`) |

- **Na web:** `edicoes.pode_editar(perfil, lugar)`, com `lugar = (rid, tabela)`, = `perfil in EDITA_LUGAR.get(lugar, EDITA)`. É a única pergunta, e vale para:
  - o botão da linha e a coluna de ação;
  - o `GET` e o `POST /farol/<rid>/editar`. É 403 para os outros perfis. O `POST` confere antes de ler o formulário se o perfil edita algum lugar do `rid`; depois, confere o lugar do `tab`;
  - o motivo do "O PC recusou" na dica, que quem edita vê.
- **O perfil é o do usuário**, não o do acesso por usuário (RN-GER-018). Num farol liberado a outro perfil, o usuário vê só o Resumo, sem editar. O `pos_venda` sem o `pl_entregas` na lista leva 403, como hoje.
- **Sem mudança:** a linha nova (§10.9.2) continua só do admin. O pacote, os campos, os tetos e a gravação também não mudam (§10.9.1 e §10.9.3).
- **Fila:** o registro `edicao` ganha a chave opcional `perfil` (`str`, um dos `usuarios.PERFIS`). A web a grava no envio, e o `GET /api/edicoes` a passa como veio.
- **Robô** (`validar_edicao_web`):
  - registro com `perfil` fora de `EDITA_LUGAR_WEB.get(lugar, ("admin",))`: vai a `erro`, com `MOTIVO_PERFIL_WEB` = "perfil sem edição neste farol", e nada é gravado;
  - registro sem `perfil` (de antes da T-0054): aceito, como hoje;
  - o `APLICADAS_WEB_<máquina>.jsonl` ganha a chave `perfil_web`.
- **Ordem:** a web e o robô entram em qualquer ordem. O robô velho ignora o `perfil`, e a web velha não o manda.

### 10.10 Os faróis novos no site: Garantias, Devoluções, NCC, DDR, Campanhas e Expositores (T-0023 v2, T-0025 v2)

Acrescentada em 27/11/2026. **Acréscimo compatível: o contrato continua na v1.**
- Cada farol desta seção segue o §10.1 (forma "farol") e o §10.7 (abas de tabela, `TabelaWeb7`, conferência, defesa da web, período e "Mudou no PC?"), com as diferenças abaixo.
- O transporte é o formato 2 (§10.8): um arquivo por farol.
- Cliente nas tabelas e edição no site: ADR 0001, adendo 6.

#### 10.10.1 Os faróis, as abas e quem vê

| `rid` | Nome (faixa) | Grupo da lateral | Veem o farol | Veem as abas de tabela | Editam (admin) | Estado (RN-GER-006) |
|---|---|---|---|---|---|---|
| `pl_garantias` | Farol de Garantias | Pós-venda | admin, diretor, gerente, pos_venda | admin, gerente, pos_venda | Garantias (+ linha nova) | sem estado: a tabela não tem a filial nem a UF da nota. Leva o aviso "Sem filtro por estado" |
| `pl_devolucoes` | Farol de Devolução e Reembolsos | Pós-venda | idem | idem | Devoluções | `FILIAL` (filial da nota, como o faturamento; P3 A) |
| `pl_ncc` | Farol de NCC | Pós-venda | idem | idem | NCC pendentes | `FILIAL` (filial da nota; P3 A), só na "NCC pendentes". A "Por cliente" não tem `FILIAL` e vai sem estado, com o aviso do §10.1 |
| `farol_pv` | Farol DDR (o título do PC, com a assistente) | Pré-venda | admin, diretor, gerente, pre_venda | admin, gerente, pre_venda | as 3 abas | sem estado |
| `farol_vc` | idem | Vendas | admin, diretor, gerente, vendas | admin, gerente, vendas | as 3 abas | sem estado |
| `farol_pl` | idem | Pós-venda | admin, diretor, gerente, pos_venda | admin, gerente, pos_venda | as 3 abas | sem estado |
| `vc_champions` | Campanhas BAP | Vendas | admin, diretor, gerente, vendas | admin, gerente, vendas (sem o TOTAL A PAGAR para `vendas`, §10.9.4) | Parâmetros (§10.9.5) | sem estado |
| `tm_expositores` | Farol de Expositores | Trade (grupo novo) | admin, diretor, gerente [SUPOSIÇÃO: o perfil `trade` entra na T-0036, decisão 3 A] | admin, gerente | Expositores (+ linha nova) | `UF` (UF do cliente, RN-GER-006) |

- O diretor fica fora das abas de tabela nos 8 faróis (RN-GER-014). A regra é a do §10.7.5.
- Os nomes curtos da lateral e as abas curtas entram na tela-bc3 §13 no PR da web, com a simulação (regra 10).

**Abas, na ordem do PC** (chave → título do pacote):
- `pl_garantias`: `garantias` → "Garantias" · `historico` → "Histórico de compra" · `produto` → "Por produto" · `status` → "Status x resultado";
- `pl_devolucoes`: `devolucoes` → "Devoluções" · `motivo` → "Por motivo" · `vendedor` → "Por vendedor (12 meses)" · `cliente` → "Por cliente (12 meses)" · `produto` → "Por produto (12 meses)";
- `pl_ncc`: `pendentes` → "NCC pendentes" · `cliente` → "Por cliente" · `filial` → "Por filial" · `vendedor` → "Por vendedor" · `supervisor` → "Por supervisor";
- `farol_pv`, `farol_vc`, `farol_pl`: `hoje` → "Hoje" · `pendentes` → "Pendentes de marcação" · `ate_hoje` → "Até hoje";
- `vc_champions`: `vendedores` → "Vendedores" · `supervisores` → "Supervisores" · `aux` → "Aux. Técnico" · `confrontos` → "Confrontos" · `semanas` → "Pts por semana" · `relampago` → "Campanha relâmpago" · `regras` → "Regras";
- `tm_expositores`: `expositores` → "Expositores" · `estado` → "Por estado" · `status` → "Por status" · `cadastro` → "Cadastro de expositores".

**Resumo sem painel no PC:** o `pl_ncc` e o `vc_champions` não têm o "Resumo gerencial". Os `graficos` deles viram blocos `barras` do painel, na ordem do PC (`bap_automation._GRAFICOS_NO_PAINEL_WEB`). O robô monta; a web não calcula.

**Colunas por `(rid, título)`, nunca só pelo título:**
- "Por vendedor" e "Por supervisor" existem no Visita e na NCC; "Por cliente" existe na Inadimplência e na NCC; "Hoje" e "Até hoje" são genéricos;
- na web, as colunas dos faróis desta seção ficam em `tabelas.COLUNAS_RID[(rid, título)]`, que vale antes do `COLUNAS[título]` de hoje;
- no robô, ficam em `_COLUNAS_TABELAS_WEB[rid][título]` (já é assim).

#### 10.10.2 Colunas por tabela

**Como foi medido:**
- bases do repositório, `main` em `a32b610`, `montar(rid, raiz, hoje=24/11/2026, params={"ANO": "2026", "MÊS": "11"})`;
- o DDR com `hoje=20/10/2026`, porque a única planilha do DDR nas bases é a de out/2026;
- (o) = oculta. Os selos seguem o §10.7.2, e a cor vem do PC.

**Garantias:**
- **"Garantias"** (23):
  - `STATUS` texto [chip] · `RESULTADO ANÁLISE` texto · `TICKET` texto · `DT. SOLICITAÇÃO` data · `DT. FECHAMENTO` data · `SLA ATUAL` int [`chip_tom` = `"TOM SLA"`] · `PRAZO` texto [chip] · `CÓD. CLIENTE` texto · `CLIENTE` texto (limpa) · `CIDADE` texto · `CÓD. PRODUTO` texto · `DESCRIÇÃO PRODUTO` texto (o) · `QTD` num · `PENDÊNCIAS` texto (o) [livre] · `RETORNO DO CLIENTE` texto (o) [livre] · `VENDEDOR` texto (o) · `SUPERVISOR` texto (o) · `SITUAÇÃO DO PRAZO` texto (o) · `TOM SLA` texto (o) · `DT. FECHOU` data (o) · `RECLAMAÇÃO` texto (o) [livre] · `OBSERVAÇÃO` texto (o) [livre] · `DT. RETORNO` data (o);
  - o `CONTATO CLIENTE` nunca vai (§10.10.3);
  - as 3 últimas (`RECLAMAÇÃO`, `OBSERVAÇÃO`, `DT. RETORNO`) são **novas no núcleo** (modulo-farois), ocultas, para a web mostrar o valor de hoje no formulário. A tela do PC não muda.
- **"Histórico de compra"** (19; 4.949 linhas, 1,25 MB): `CÓD. CLIENTE` texto · `RAZÃO SOCIAL` texto (limpa) · `FANTASIA` texto (limpa) · `CIDADE` texto · `PEDIDO` texto · `PED. MÁXIMA` texto · `NF` texto · `PRAZO` texto · `DT. PEDIDO` dia · `DT. NF` dia · `DT. ENTREGA` dia · `TRANSPORTADORA` texto · `RESPONSÁVEL` texto · `CÓD. PRODUTO` texto · `DESCRIÇÃO` texto · `QTD` num · `VALOR` moeda · `VENDEDOR` texto · `FILIAL` texto. Com `total`.
- **"Por produto"** (6): `CÓD. PRODUTO` texto · `DESCRIÇÃO` texto · `GARANTIAS` int · `EM ABERTO` int · `PROCEDENTES` int · `IMPROCEDENTES` int.
- **"Status x resultado"** (5): `STATUS` texto [chip] · `PENDENTE` int · `PROCEDENTE` int · `IMPROCEDENTE` int · `TOTAL` int.

**Devoluções:**
- **"Devoluções"** (18; com `edicao`): `MÊS` texto · `DATA` data · `NF DEV.` texto · `FILIAL` texto · `CLIENTE` texto (limpa, código e nome) · `CIDADE` texto · `UF` texto · `VENDEDOR` texto · `VALOR` moeda · `ITENS` int · `PRODUTOS` texto · `ETAPA` texto · `MOTIVO` texto [livre] · `AUTORIZADO POR` texto · `RECEBIDA EM` data · `CRÉDITO` texto · `CRÉDITO EM` data · `RESPONSÁVEL` texto. Filtros: `MÊS`, `FILIAL`, `VENDEDOR`, `MOTIVO`, `ETAPA`.
- **"Por motivo"** (4): `MÊS` texto · `MOTIVO` texto · `DEVOLUÇÕES` int · `VALOR` moeda.
- **"Por vendedor (12 meses)"** (5): `VENDEDOR` texto · `DEVOLUÇÕES` int · `VALOR` moeda · `FATURADO 12M` moeda · `% DEVOLVIDO` pct.
- **"Por cliente (12 meses)"** (3): `CLIENTE` texto (limpa, código e nome) · `DEVOLUÇÕES` int · `VALOR` moeda.
- **"Por produto (12 meses)"** (4): `PRODUTO` texto · `DESCRIÇÃO` texto · `QTD` num · `VALOR` moeda.

**NCC:**
- **"NCC pendentes"** (22 de 23; com `edicao`; sai `TELEFONE`): `A COMPENSAR` texto · `SLA NCC` texto [chip] · `DT. ÚLT. MOV.` data · `D.U. S/ MOV.` int · `IDADE` texto · `FILIAL` texto · `NCC` texto · `PARC.` texto · `EMISSÃO` data · `DIAS` int · `CLIENTE` texto · `NOME` texto (limpa) · `CIDADE` texto · `UF` texto · `VENDEDOR` texto · `SUPERVISOR` texto (o) · `VALOR NCC` moeda · `JÁ ABATIDO` moeda · `SALDO` moeda · `TÍTULOS EM ABERTO` moeda · `PEDIDO EM ABERTO` moeda · `ÚLTIMA COMPRA` data.
- **"Por cliente"** (14 de 15; sai `TELEFONE`; com `total`): `A COMPENSAR` texto · `IDADE` texto · `CLIENTE` texto · `NOME` texto (limpa) · `CIDADE` texto · `UF` texto · `VENDEDOR` texto · `SUPERVISOR` texto (o) · `NCC` int · `SALDO` moeda · `NCC MAIS ANTIGA (DIAS)` int · `TÍTULOS EM ABERTO` moeda · `PEDIDO EM ABERTO` moeda · `ÚLTIMA COMPRA` data. Sem `FILIAL`: vai sem estado (§10.10.1).
- **"Por filial"**, **"Por vendedor"**, **"Por supervisor"** (9 cada; com `total`): a coluna do agrupamento (`FILIAL`, `VENDEDOR` ou `SUPERVISOR`, texto) · `NCC` int · `CLIENTES` int · `0-30 DIAS` moeda · `31-90 DIAS` moeda · `91-180 DIAS` moeda · `+180 DIAS` moeda · `SALDO` moeda · `COMPENSAR JÁ` moeda.

**Farol DDR** (as 3 áreas, com as mesmas colunas; todas as abas com `edicao`):
- **"Hoje"** (7): `HORÁRIO` texto · `ATIVIDADE` texto · `PRIORIDADE` texto · `PONTOS` int · `STATUS` texto · `MOTIVO` texto · `FERRAMENTA BAP` texto.
- **"Pendentes de marcação"** (9): `DATA` data · `DIA` texto · as 7 do "Hoje".
- **"Até hoje"** (10): `DATA` data · `DIA` texto · `HORÁRIO` texto · `ATIVIDADE` texto · `PRIORIDADE` texto · `PONTOS` int · `STATUS` texto · `MOTIVO` texto · `PONTOS GANHOS` num · `FERRAMENTA BAP` texto. Filtros: `STATUS`, `PRIORIDADE`.
- Sem a planilha do mês, o farol vai só com o Resumo e o aviso do PC.

**Campanhas BAP:**
- **"Vendedores"** (20; com `total`): `POS.` int · `VENDEDOR` texto · `SUPERVISOR` texto · `FAT. BRUTO` moeda · `DEVOLUÇÕES` moeda · `FAT. LÍQUIDO` moeda · `DESAFIO` moeda · `% DESAFIO` pct · `SITUAÇÃO` texto [chip] · `PTS FATUR.` int · `PEÇAS (UN.)` int · `PTS PEÇAS` int · `CLI. NOVOS` int · `PTS CLI. NOVO` int · `VITÓRIAS` int · `PTS BÔNUS` int · `PTS` int · `PTS VÁLIDOS` int · `PTS RELÂMPAGO` int · `TOTAL A PAGAR` int [restrita, §10.9.4].
- **"Supervisores"** (20; com `total`): `POS.` int · `SUPERVISOR` texto · `VENDEDORES` int · `FAT. BRUTO` moeda · `DEVOLUÇÕES` moeda · `FAT. LÍQUIDO` moeda · `DESAFIO` moeda · `% DESAFIO` pct · `SITUAÇÃO` texto [chip] · `PTS FATUR.` int · `SKU NOVOS` int · `PTS SKU NOVO` int · `POSITIVADOS` int · `PTS POSIT.` int · `VITÓRIAS` int · `PTS BÔNUS` int · `PTS` int · `PTS VÁLIDOS` int · `PTS RELÂMPAGO` int · `TOTAL A PAGAR` int [restrita].
- **"Aux. Técnico"** (16): `POS.` int · `AUX. TÉCNICO` texto · `APOIA (SUPERVISOR)` texto · `FAT. BRUTO` moeda · `DEVOLUÇÕES` moeda · `FAT. LÍQUIDO` moeda · `DESAFIO` moeda · `% DESAFIO` pct · `SITUAÇÃO` texto [chip] · `PTS FATUR.` int · `SLA FATUR. %` pct · `PTS SLA FATUR.` int · `SLA ENTREGA %` pct · `PTS SLA ENTREGA` int · `PTS` int · `PTS VÁLIDOS` int.
- **"Confrontos"** (7): `SEMANA` texto · `TIPO` texto · `JOGADOR A` texto · `PTS A` int · `JOGADOR B` texto · `PTS B` int · `RESULTADO` texto.
- **"Pts por semana"** (2 + N + 1; as colunas mudam com o mês): `TIPO` texto · `JOGADOR` texto · N colunas `SEM. dd/mm` int (de 1 a 6) · `SOMA DAS SEMANAS` int. A web confere pelo padrão `^SEM\. \d{2}/\d{2}$`, como na "Aderência dia a dia".
- **"Campanha relâmpago"** (14): `DIA` data · `CAMPANHA` texto · `TIPO` texto · `NOME` texto · `SUPERVISOR` texto · `PEDIDOS NO DIA` moeda · `BLOCOS` int · `PTS PEDIDOS` int · `VENDEU NO DIA` texto · `BAP NO DIA` moeda · `META BAP` moeda · `DESAFIO` texto [chip] · `PTS DESAFIO` int · `PTS` int.
- **"Regras"** (3): `GRUPO` texto · `REGRA` texto · `PTS` int.

**Expositores:**
- **"Expositores"** (14; com `edicao` e `novo`): `STATUS` texto · `MÊS` texto (o) · `SOLICITAÇÃO` dia · `ASSINATURA` dia · `DIAS` int · `CÓD. CLIENTE` texto · `CLIENTE` texto (limpa) · `DESCRIÇÃO DO EXPOSITOR` texto · `CATEGORIA` texto · `QTD` int · `CIDADE` texto · `UF` texto · `OBSERVAÇÕES` texto [livre] · `ATUALIZADO` dia. Filtros: `MÊS`, `STATUS`, `CATEGORIA`, `UF`.
- **"Por estado"** (9; com `total`): `UF` texto · `EXPOSITORES` int · `ENTREGUES` int · `CONTRATO ASSINADO` int · `SOLICITADOS` int · `CANCELADOS` int · `DEVOLVIDOS` int · `CLIENTES` int · `CIDADES` int.
- **"Por status"** (3; com `total`): `STATUS` texto · `REGISTROS` int · `EXPOSITORES` int.
- **"Cadastro de expositores"** (6): `EXPOSITOR` texto · `CATEGORIA FOCO` texto · `FILIAIS` texto · `CADASTRADOS` int · `EM USO` int · `SALDO` int.

**Grade:** tabela com mais de 10 colunas visíveis ganha a entrada dela na `GRADE` (tela-bc3 §6.2), no PR da web, com a simulação. São elas: Garantias · Histórico de compra · Devoluções · NCC pendentes · Por cliente (NCC) · Vendedores · Supervisores · Aux. Técnico · Campanha relâmpago · Expositores. A chave sugerida é `TICKET`, `NF`, `NF DEV.`, `NCC`, `NOME`, `VENDEDOR`, `SUPERVISOR`, `AUX. TÉCNICO`, `NOME` e `CLIENTE`, nesta ordem. Quem decide a chave é o designer-ux.

#### 10.10.3 Dado pessoal (regra 6, RN-GER-011)

- **Colunas que saem sempre:**
  - as da lista `colunas-fora` (§10.7.4), como o `TELEFONE` da NCC;
  - as da lista por tabela abaixo, que é a **fonte única**. Hoje ela tem só o `CONTATO CLIENTE` das Garantias (nome e telefone do contato).
  - O robô (`_COLUNAS_FORA_TABELA_WEB`) corta, e a web (`tabelas.FORA_POR_TABELA`) recusa. Cada um tem uma cópia, e o teste da `colunas-fora` (§10.7.4) confere as duas contra este bloco.

  ```text colunas-fora-por-tabela
  pl_garantias|Garantias: CONTATO CLIENTE
  ```

- **Nome de cliente** (as colunas "limpa"):
  - `sem_documento`: `NOME` da NCC; `RAZÃO SOCIAL` e `FANTASIA` do Histórico de compra; `CLIENTE` dos Expositores;
  - `cliente_sem_documento`: `CLIENTE` das Devoluções e do "Por cliente (12 meses)";
  - `nome_sem_contato`: `CLIENTE` das Garantias, que é digitado.
- **Texto livre** (`texto_sem_contato`, D6 A do §10.7.9): `MOTIVO`, `PENDÊNCIAS`, `RETORNO DO CLIENTE`, `RECLAMAÇÃO`, `OBSERVAÇÃO` e `OBSERVAÇÕES`. O texto que voltou com "[removido]" não pode ser gravado por cima do original (§10.9.1, regra 4).
- **Nunca vão** (fora da lista branca do §10.1): `garantia`, `campanha_export` e `detalhe_pedido`. O `_champions` e o `editar` já saem pelo §10.1.
- **Onde o `testes` procura** (no JSON de cada farol):
  - **as chaves acima:** em qualquer nível;
  - **`EMAIL`, `DOC_MEIO` e `DOC_SOLTO`** (bloco `padroes-pessoais`, §10.9.1): em **toda string** do farol (célula, total, cartão, aviso, rótulo e chave). A exceção é o código de produto só com dígitos nas colunas de código, `CÓD. PRODUTO` e `PRODUTO`: ali é código do ERP, não documento;
  - **número:** só reprova o inteiro de 11 ou 14 dígitos fora das colunas de código. Um número com casas decimais não passa pelos padrões de texto (o `97.35000000000001` de uma moeda não é documento);
  - **`FONE`:** só nas colunas de texto livre e nas colunas "limpa" desta seção. Em data ISO e em valor, ele casaria por engano.
- **Nome da equipe:** `VENDEDOR`, `SUPERVISOR`, `AUX. TÉCNICO`, `JOGADOR`, o nome da assistente no título do DDR e os nomes da config das Campanhas vão ("2 A").

#### 10.10.4 Tamanho e cortes

Teto e corte: §10.8.7. Os 6 faróis abaixo de 60 KB (`pl_devolucoes`, `pl_ncc`, os 3 DDR e `tm_expositores`) seguem a linha "os outros". Dois têm corte próprio:

| `rid` | Maior parte, medida | Cortes, nesta ordem | Aviso |
|---|---|---|---|
| `pl_garantias` | "Histórico de compra", 1,25 MB (4.949 linhas) | 1. "Histórico de compra" sai · 2. todas as `tabelas` saem | `AVISO_ABAS_FORA` (com "Histórico de compra"; depois, com todas) |
| `vc_champions` | menos de 5 KB, mais o `parametros_edicao` | o `parametros_edicao` acima de 256 KB sai sozinho, antes do teto (§10.9.5); acima do teto, todas as `tabelas` saem | `AVISO_PARAMETROS_FORA` · `AVISO_ABAS_FORA` |

- Os 8 faróis somam cerca de 1,5 MB no disco do Render.
- O aviso do PC "Exportar campanha: ... sem e-mail" não vai ao site, porque o Exportar fica no PC. Ele entra no filtro `_AVISO_SO_PC_WEB` do robô.

### 10.11 Faróis do Analista Comercial: Saldo, Markup, Preço e Divergências (T-0036)

Acrescentada em 27/11/2026 (T-0036). Fontes: inventário itens 47 a 50 (`anexos/T-0033/inventario-pc-site.md`); decisão 3 A (perfis "analista" e "trade", R-20261126-180314; RN-GER-017); "diretor só Resumo nos faróis novos" (R-20261126-171559; RN-GER-014). Desenho e divisão por dono: `docs/desenho/T-0036.md`.

**Mudança compatível:** o `versao_contrato` fica em **1**; o transporte é o formato 2 (§10.8). Os quatro `rid` usam a forma "farol" (§10.1) com `tabelas` no `TabelaWeb7` (§10.7.2), como `pv_pedidos`, `pl_entregas` e `vc_visitas`. Valem, sem repetir aqui: a conferência por aba e a recusa da web (§10.7.6), a lista `colunas-fora` (§10.7.4), o `total` (§10.7.2.1), os tetos e cortes (§10.8.7) e a leitura do disco (ADR 0003).

#### 10.11.1 Os quatro faróis

| `rid` | Título (PC) | Abas (ordem do PC) | Linhas · JSON das linhas (bases do repositório, NOV/26) |
|---|---|---|---|
| `vc_saldo` | Farol de Saldo | Pedido a pedido · Por vendedor · Por supervisor · Por UF | 1.587 · 406 KB |
| `vc_markup` | Farol de Markup | Por pedido · Por UF · Por cidade · Por supervisor · Por vendedor · Por categoria · Por sistema · Por família · Por linha · Por produto · Todos os produtos | 9.541 · 2,43 MB |
| `vc_preco` | Farol de Preço | Por categoria · Por família · Total BAP · Reajustes por produto · Pesquisa de mercado | 1.119 · 324 KB |
| `an_divergencias` | Divergências clientes Planner x Protheus | Por vendedor · Clientes divergentes · Sem coordenada / endereço | 1.589 · 437 KB (antes do corte de colunas) |

A área dos quatro, no PC, é "Analista Comercial" (`relatorios_nucleo.ANA`).

- **Cartões** (`kpis`, sem filtro, iguais ao `rel["kpis"]` do PC):
  - `vc_saldo`: Faturado · Desconto comercial · Saldo · Saldo do frete;
  - `vc_markup`: Venda · Custo · Margem · Markup · Abaixo do mínimo · Sem custo · Em aberto;
  - `vc_preco`: Faturamento `<MÊS>` · Efeito preço · Efeito volume · Efeito mix · Reajustes · Queda após reajuste;
  - `an_divergencias`: Clientes na base (Planner) · Batem · Vendedor diferente · Sem vendedor no Planner · Fora da base do Planner · Código duplicado · Sem coordenada / endereço (só contagens).
- **Número do Diretor:** o cartão "Desconto comercial" do `vc_saldo` e a coluna `% DESC. COM.` da aba "Por UF" são os números que o Painel do Diretor lê (RRM, `painel_rrm`; ADR 0001, §4.3). No mesmo pacote, o valor do farol é igual ao da aba RRM (mesmo `MÊS` e `ANO`). O `testes` compara.
- **Painel:** os blocos `insights`, `barras` e `hbarras` do PC (§10.1). O `an_divergencias` não tem painel (só cartões e abas). Frase ou bloco com nome de cliente sai (§10.1, `_TERMOS_CLIENTE_WEB`).
- **Recortes por estado (`recortes[UF].kpis`, §10.1):** só onde o `kpis_de` da tabela de origem reproduz os cartões da BAP inteira. Tabela de origem: `vc_saldo` → "Pedido a pedido"; `vc_markup` → "Por pedido" (estado = filial da nota, RN-GER-006). O robô confere: se o `kpis_de` de todas as linhas não dá os `kpis`, o farol vai sem `recortes` (cartões "—" com estado). `vc_preco` e `an_divergencias` vão sem `recortes`.
- **Fica no PC:** "Ver pedido" (`detalhe_pedido`, D4 A), `parametros`, `exportar_sem_coordenada`, `importar_preenchidos` e `exportar_correcao_json` (o .json da base de clientes do Protheus leva nome e cadastro). Nenhum dos quatro tem `edicao` (RN-GER-012).

#### 10.11.2 Dado pessoal: cliente só pelo código

Nestes quatro `rid`, **cliente vai só pelo código** (RN-GER-011: "o código do cliente fica"). Nome, razão social, fantasia, endereço, bairro, número, telefone e CNPJ não vão. Por isso não há adendo novo à ADR 0001 (§10.1, "tabela com cliente"). Nome de vendedor e de supervisor vai ("2 A", §10.1).

- **Coluna "código - nome"** (`CLIENTE` no "Pedido a pedido" e no "Por pedido"; nas bases, 100% das células no formato `^\d{6}(-\d{2})? - `): o robô troca a coluna por `CÓD.` texto, na mesma posição, com o valor de `relatorios_nucleo.codigo_do_cliente(texto) -> str` (função pura, modulo-farois). Ela devolve `"001234"` ou `"001234-01"`, e `""` quando o texto não começa pelo código. Nunca devolve o nome.
- **Coluna só de nome** (`CLIENTE` no "Clientes divergentes" e na "Pesquisa de mercado"; `RAZÃO SOCIAL` e `NOME FANTASIA` no "Sem coordenada / endereço"): sai.
- **Endereço** ("Sem coordenada / endereço"): saem `BAIRRO`, `ENDEREÇO`, `Nº` e `CONTATO (TELEFONE)`. Do cliente ficam só o código (`CÓD.`, `LOJA`), a `CIDADE` e a `UF` (para o filtro por estado). A coluna `PONTO` fica porque é a categoria da precisão (5 valores, sem coordenada). Se uma célula dela casar com `-?\d+\.\d{3,}`, a aba fica fora (§10.7.6).
- **Texto livre da Pesquisa de mercado** (respostas do BAP Ajuda): `OBSERVAÇÃO`, `PRODUTO`, `CONCORRENTE` e `CÓD. CONCORRENTE` passam por `relatorios_nucleo.texto_sem_contato` (RN-GER-011). A conta 000040 já sai no PC (RN-GER-005).
- **Lista positiva:** a web aceita só as colunas do §10.11.3, na ordem, com o mesmo `tipo` e `oculta`. Coluna a mais = aba recusada (§10.7.6).

#### 10.11.3 Colunas por tabela

Conferidas no `main` em `a32b610`, com `montar(rid, raiz)` nas bases do repositório. Formato do §10.7.3: `NOME` tipo; (o) = oculta; sem tipo = `texto`. Sem marca = igual ao PC.

**`vc_saldo`** (filtros do PC e os 4 recortes: "Acima de 15% (desconta do saldo)", "Até 15%", "Saldo negativo", "Com saldo de frete")
- **"Pedido a pedido"** (18): `MÊS` (o) · `DATA NF` dia · `FILIAL` · `PEDIDO` · **`CÓD.` (no lugar de `CLIENTE`)** · `VENDEDOR` · `COND. PAGTO` · `VLR TABELA` moeda · `VLR VENDA` moeda · `% DESC. COM.` pct1 · `SALDO DO PEDIDO` moeda · `SALDO FRETE` moeda · `NO SALDO` moeda · `NF` · `SUPERVISOR` · `DESC. COMERCIAL` moeda · `UF` · `CHAVE` (o). `uf_linhas` = `uf_da_filial(FILIAL)`.
- **"Por vendedor"** (12): `MÊS` (o) · `VENDEDOR` · `SUPERVISOR` · `PEDIDOS` int · `VLR TABELA` moeda · `VLR VENDA` moeda · `DESC. COMERCIAL` moeda · `% DESC. COM.` pct1 · `SALDO FRETE` moeda · `SALDO` moeda · `META SALDO` moeda · `% ATING.` pct.
- **"Por supervisor"** (11): as do "Por vendedor", sem `VENDEDOR`.
- **"Por UF"** (11): as do "Por supervisor", com `UF` no lugar de `SUPERVISOR`. `uf_linhas` = `UF`.
- **Período:** os meses que o PC carrega (1.587 linhas, cerca de 410 KB), com o filtro `MÊS` e o padrão do PC (`linhas_padrao`). O saldo se lê mês a mês, e cabe.

**`vc_markup`**
- **"Por pedido"** (27): `SITUAÇÃO` · `DATA PED.` dia · `DATA NF` dia · `FILIAL` · `PEDIDO` · `NF` · **`CÓD.` (no lugar de `CLIENTE`)** · `STATUS PROTHEUS` (o) · `STATUS` · `SITUAÇÃO PLANNER` (o) · `UF` · `CIDADE` · `SUPERVISOR` · `VENDEDOR` · `QTD` num · `R$ VENDA` moeda · `CUSTO` moeda · `SUCATA` moeda · `MARGEM` moeda · `MARKUP %` pct1 · `MKP TABELA %` pct1 · `% DESC.` pct1 · `SEM CUSTO` int · `VENDA SEM CUSTO` moeda (o) · `SO BATERIA` (o) · `CÓD. AUTORIZAÇÃO` · `AUTORIZADO POR`. `uf_linhas` = `uf_da_filial(FILIAL)`.
- **"Por UF", "Por cidade", "Por supervisor", "Por vendedor"** (11 cada, com `total`): a 1ª coluna (`UF`, `CIDADE`, `SUPERVISOR`, `VENDEDOR`) · `PEDIDOS` int · `QTD` num · `R$ VENDA` moeda · `CUSTO` moeda · `MARGEM` moeda · `MARKUP %` pct1 · `MKP TABELA %` pct1 · `% DESC.` pct1 · `PART. MARGEM` pct1 · `SEM CUSTO` int.
- **"Por categoria", "Por sistema", "Por família", "Por linha"** (13 cada, com `total`): a 1ª coluna · `PRODUTOS` int · `ESTOQUE` num · `VOL. VENDIDO` num · `R$ VENDA` moeda · `CUSTO` moeda · `MARGEM` moeda · `MKP REAL %` pct1 · `% DESC.` pct1 · `MKP TABELA %` pct1 · `MKP VENDA %` pct1 · `PART. MARGEM` pct1 · `SEM CUSTO` int.
- **"Por produto"** (20, com `total`; 4.686 linhas, 1,10 MB): `PRODUTO` · `DESCRIÇÃO` · `CATEGORIA` (o) · `SISTEMA` (o) · `FAMÍLIA` (o) · `LINHA` (o) · `SITUAÇÃO` · `ESTOQUE` num · `CUSTO UNIT.` moeda2 · `PRC. TABELA MÉD.` moeda2 · `MKP TABELA %` pct1 · `PRC. VENDA MÉD.` moeda2 · `MKP VENDA %` pct1 · `VOL. VENDIDO` num · `R$ VENDA` moeda · `CUSTO` moeda · `MARGEM` moeda · `MKP REAL %` pct1 · `% DESC.` pct1 · `PART. MARGEM` pct1.
- **"Todos os produtos"** (22; 4.694 linhas, 1,29 MB): `PRODUTO` · `DESCRIÇÃO` · `CATEGORIA` · `SISTEMA` · `FAMÍLIA` · `LINHA` · `FORNECEDOR` · `CUSTO` moeda2 · `ORIGEM CUSTO` (o) · `PRC. TABELA MÉD.` moeda2 · `% DESC.` pct1 · `PRC. VENDA MÉD.` moeda2 · `MKP VENDA %` pct1 · `PREÇO INTERIOR MÉDIO` moeda2 (o) · `MKP TABELA %` pct1 (o) · `MKP INTERIOR %` pct1 (o) · `EST.` num · `SITUAÇÃO` · `QTD VEND.` num · `R$ VENDA` moeda · `MKP REAL %` pct1 · `ÚLT. VENDA` data.
- As abas de produto não têm estado: aviso `AVISO_SEM_ESTADO` da web (§10.7.7).

**`vc_preco`** (sem `recortes` por estado; aviso do §10.1)
- **"Por categoria", "Por família", "Total BAP"** (17 cada): `MÊS` · `AAAA-MM` (o) · a 3ª coluna (`CATEGORIA`, `FAMÍLIA`, `TOTAL`) · `LEITURA` · `FATURAMENTO` moeda · `VAR. FAT. %` pct1 · `VOLUME` num · `VAR. VOL. %` pct1 · `PREÇO MÉDIO` moeda2 · `PREÇO TABELA` moeda2 · `VAR. PREÇO %` pct1 · `VAR. TABELA %` pct1 · `VAR. FAT. R$` moeda · `EFEITO PREÇO` moeda · `EFEITO VOLUME` moeda · `EFEITO MIX` moeda · `ELASTICIDADE` num2.
- **"Reajustes por produto"** (22): `MÊS` · `AAAA-MM` (o) · `FILIAL` · `CÓD. PRODUTO` · `PRODUTO` · `CATEGORIA` (o) · `FAMÍLIA` · `LEITURA` · `TABELA ANTES` moeda2 (o) · `TABELA AGORA` moeda2 (o) · `VAR. TABELA %` pct1 · `PRATICADO ANTES` moeda2 (o) · `PREÇO PRATICADO` moeda2 · `VAR. PREÇO %` pct1 · `QTD ANTES` num (o) · `QTD` num · `VAR. QTD %` pct1 · `FAT. ANTES` moeda (o) · `FATURAMENTO` moeda · `VAR. FAT. %` pct1 · `SISTEMA` (o) · `LINHA` (o). `uf_linhas` = `uf_da_filial(FILIAL)`.
- **"Pesquisa de mercado"** (33 de 34; **sai `CLIENTE`**): `MÊS` (o) · `DATA` data · `VENDEDOR` · `SUPERVISOR` (o) · `CIDADE` · `UF` · `SEGMENTO` (o) · `LINHA DIA FOCO` · `PAPEL` · `CÓD. BAP` · `PRODUTO` (limpa) · `CONCORRENTE` (limpa) · `CÓD. CONCORRENTE` (o, limpa) · `LEITURA` · `COMPRA BAP` moeda2 · `COMPRA CONC.` moeda2 · `DIF. COMPRA %` pct1 · `VENDA BAP` moeda2 · `VENDA CONC.` moeda2 · `DIF. VENDA %` pct1 · `MKP CLIENTE BAP %` pct1 · `MKP CLIENTE CONC. %` pct1 · `PRC. TABELA BAP` moeda2 · `COMPRA x TABELA %` pct1 · `ESTOQUE BAP` num · `ESTOQUE CONC.` num · `SHARE ESTOQUE %` pct1 · `VOL. BAP` num · `VOL. CONC.` num · `SHARE VOLUME %` pct1 · `OBSERVAÇÃO` (limpa) · `CATEGORIA` (o) · `FAMÍLIA` (o). "Limpa" = `texto_sem_contato`. `uf_linhas` = `UF` (UF do cliente, RN-GER-006). Os 5 recortes do PC vão.
- **Período:** os meses que o PC carrega (o farol compara com o mês anterior).

**`an_divergencias`** (sem painel e sem `recortes` por estado)
- **"Por vendedor"** (10, com `total`): `VENDEDOR` · `SUPERVISOR` · `CARTEIRA PLANNER` int · `BASE PROTHEUS` int · `IGUAIS` int · `SÓ NO PLANNER` int · `SÓ NO PROTHEUS` int · `· FORA DA BASE` int · `· PLANNER SEM VENDEDOR` int · `BATE?`.
- **"Clientes divergentes"** (11 de 12; **sai `CLIENTE`**): `COD` · `LOJA` · `CIDADE` · `UF` · `SEGMENTO` · `ZONA` · `VENDEDOR PLANNER` · `VENDEDOR PROTHEUS (A1_VEND)` · `STATUS PROTHEUS` (o) · `SITUAÇÃO` · `O QUE FAZER`. `uf_linhas` = `UF`. O recorte "Corrigir no Protheus" vai.
- **"Sem coordenada / endereço"** (12 de 18; **saem `RAZÃO SOCIAL`, `NOME FANTASIA`, `BAIRRO`, `ENDEREÇO`, `Nº` e `CONTATO (TELEFONE)`**): `CÓD.` · `LOJA` · `O QUE FALTA` · `NA ROTA DO MÊS` · `UF` · `CIDADE` · `VENDEDOR PLANNER` · `SUPERVISOR PLANNER` · `SEGMENTO` · `CURVA` · `SITUAÇÃO` · `PONTO`. `uf_linhas` = `UF`. Os 5 recortes do PC vão.

**Mudou no PC?** Como no §10.7.3: primeiro esta lista (PR do engenheiro-software), depois o código; até lá, a aba fica fora.

#### 10.11.4 Anexo "Excel de correção" (`an_divergencias`, só admin)

- **O que é:** o `gravar_correcao` do PC (abas "CORRIGIR NO PROTHEUS" e "ANALISAR"), **sem a coluna `CLIENTE`**. Para corrigir o `A1_VEND` no Protheus bastam o código e a loja.
- **No PC:** `relatorios_nucleo.correcao_linhas(ctx, chaves=None) -> {"corrigir": list[list], "analisar": list[list]}`, função pura extraída do `gravar_correcao` (que passa a usá-la; a tela do PC não muda). O `divergencias_clientes` expõe o callable `r["correcao_linhas"]`.
- **No farol (corpo do POST):** chave `correcao` = `{"corrigir": TabelaWeb, "analisar": TabelaWeb}`, só com `titulo`, `colunas` e `linhas`, todas as colunas `texto`:
  - "CORRIGIR NO PROTHEUS" (10): `A1_FILIAL` · `A1_COD` · `A1_LOJA` · `CIDADE` · `UF` · `A1_VEND ATUAL` · `A1_VEND CORRETO` · `VENDEDOR CORRETO` · `SUPERVISOR` · `STATUS PROTHEUS`;
  - "ANALISAR" (9): `A1_FILIAL` · `A1_COD` · `A1_LOJA` · `CIDADE` · `UF` · `VENDEDOR NO PLANNER` · `A1_VEND ATUAL` · `SITUAÇÃO` · `O QUE FAZER`.
- **Anexo:** como `parciais` e `csvs_protheus` (§10.8.2). A web tira a chave do farol e guarda `an_divergencias.correcao.json.gz`, com `anexos.correcao` no índice. O dicionário do farol na memória não leva o anexo.
- **Teto:** `MAX_CORRECAO_BYTES` = 2.000.000 bytes do JSON do anexo (robô e web). Acima dele, o robô tira só o anexo, com o aviso `AVISO_CORRECAO_FORA` = `O Excel de correção ficou fora desta atualização (arquivo grande). Gere no PC.`
- **Rota:** `GET /farol/an_divergencias/correcao.xlsx`, só `admin` (outro perfil = 403; sem anexo = 404). O arquivo é escrito por `web/app/exportar.py` (xlsx sem biblioteca de fora), com `Cache-Control: no-store` e o registro de acesso sem cliente (§10.7.5).
- **Web antiga:** recusa a chave `correcao`. Por isso, como sempre, web antes e robô depois (§10.11.7).

#### 10.11.5 Tamanho e cortes (ADR 0003)

- **Medido:** o maior é o `vc_markup`, com cerca de 2,4 MB de linhas. Com `tons`, `recortes_linhas`, `uf_linhas` e o painel, fica em cerca de **3 MB** [SUPOSIÇÃO: estimativa; o robô mede e põe no log]. Cabe no teto do farol (`WEB_FAROL_TETO_MB = 8`; `FAROL_JSON_MAX` = 10 MB). No cache LRU (`CACHE_FAROIS_MB` = 96, custo estimado de 6× o `bytes_json`), ocupa cerca de 18 MB; os outros três somam menos de 8 MB.
- **Na tela:** a página leva até 500 linhas, e o resto vem em blocos de 500 ao rolar (§10.7.8; contrato `tela-bc3.md`, §7.2). Filtro e busca rodam no servidor, sobre o farol do cache (§11). Nenhuma paginação nova no pacote.
- **Cortes do robô** (acréscimo ao `_CORTES_FAROL_WEB`, §10.8.7), só se o farol passar do teto:

| `rid` | Cortes, nesta ordem | Aviso |
|---|---|---|
| `vc_markup` | 1. "Todos os produtos" fica só com as linhas com `EST.` > 0 ou `QTD VEND.` > 0 (os `tons` saem junto, linha a linha) | `AVISO_MARKUP_ATIVOS` = `A aba Todos os produtos ficou só com os produtos com estoque ou venda, para caber no pacote. Veja o resto no PC.` |
| | 2. "Todos os produtos" sai | `AVISO_ABAS_FORA` |
| | 3. "Por produto" sai | `AVISO_ABAS_FORA` |
| | 4. todas as `tabelas` saem | `AVISO_ABAS_FORA` |
| `vc_saldo`, `vc_preco`, `an_divergencias` | todas as `tabelas` saem (a regra "os outros") | `AVISO_ABAS_FORA` |

#### 10.11.6 Quem vê (corte no servidor, antes do HTML)

| Perfil | Resumo (cartões e painel) | Abas de tabela | Excel de correção |
|---|---|---|---|
| `admin` | sim | todas | sim |
| `gerente` | sim | todas | não |
| `analista` | sim | todas | não |
| `diretor` | sim | nenhuma | não |
| `trade`, `pre_venda`, `vendas`, `pos_venda` | o farol não aparece | — | — |

- Regras: RN-GER-017 (perfis analista e trade) e RN-GER-014 (diretor só o Resumo).
- Aba fora do perfil = 403 (§10.7.5). Sem edição em nenhum dos quatro (RN-GER-012). A matriz de todos os faróis está em `docs/desenho/T-0036.md`, §2.

#### 10.11.7 Ordem de publicação

1. Este contrato.
2. **Núcleo** (modulo-farois): `codigo_do_cliente` e `correcao_linhas`. A tela do PC não muda.
3. **Web antes** (modulo-web): os perfis, o menu, os quatro `rid` no `ACEITOS`, a validação do §10.11.3, o anexo e a rota do §10.11.4 e a `VERSAO` nova no `/saude`.
4. **Robô depois** (modulo-robo): os quatro `rid` no `FAROIS_WEB`, depois da T-0024, da T-0023-v2 e da T-0025-v2 (um merge por vez no `FAROIS_WEB`). Chega ao PC pela rotina diária, só com o `/saude` na versão do `main` (ADR 0002, limite 3).

### 10.12 Porta de leitura da web (leitura v1, T-0055, RN-GER-020)

Saída da web, não entrada: o pacote não muda e o robô não muda. A regra é a RN-GER-020 (`docs/produto/03-regras.md`). Este parágrafo é a fonte da interface; a implementação, a lista fechada de chaves (§4) e os limites (§5) estão em `docs/desenho/T-0055.md`.

- **Rotas:** `GET /api/leitura/painel` (carimbo + visões do Painel Executivo + índice dos faróis do diretor) e `GET /api/leitura/resumo/{rid}` (carimbo + cartões do Resumo do farol `rid`). Autenticação: `Authorization: Bearer` igual a `BAP_WEB_LEITURA_TOKEN`, separado do `BAP_WEB_TOKEN`, do `BAP_VISITAS_TOKEN` e do `SESSION_SECRET`.
- **Respostas, nesta ordem** (a primeira que vale responde, em qualquer método):
  1. **404** `{"erro":"não encontrado"}`: porta desligada (sem a variável, token curto ou repetido);
  2. **429** `{"erro":"muitas chamadas"}` + `Retry-After: 60`: limite estourado (desenho §5);
  3. **405** `{"erro":"só leitura"}` + `Allow: GET`: método que não seja GET;
  4. **401** `{"erro":"não autorizado"}` + `WWW-Authenticate: Bearer`: token ausente ou errado;
  5. **404** `{"erro":"não encontrado"}`: `rid` que o diretor não vê ou que não é farol;
  6. **503** `{"erro":"sem pacote"}`: o lote ou o farol ainda não chegou (também com o fuso errado, como as telas);
  7. **200** `application/json; charset=utf-8`.
- **Corpo:** `versao_leitura` (1), `versao_web`, `pacote` (`lote`, `gerado_em`, `dados_ate`, `du`) e, conforme a rota, `visoes` + `farois` ou `rid` + `nome` + `cartoes`. `gerado_em` é o da tela; `dados_ate` é o "Baixado do ERP em" do farol lido, no formato da tela, ou `null`; `du` é o da tela do Painel no `/painel` e `null` no `/resumo`. Os números são os textos que a tela mostra, sem recálculo.
- Só o que o diretor vê (RN-GER-014). O que nunca sai é o da RN-GER-020, pela lista fechada do desenho §4.
- Mudança incompatível = `versao_leitura` 2 + ADR + recado aos consumidores.

### 10.13 Farol de Fretes (`pl_fretes`, T-0037): as 4 abas e a edição de "Notas com frete"

Acrescentada em 27/11/2026 (T-0037; item 39 do inventário `recados/anexos/T-0033/inventario-pc-site.md`). Desenho completo, divisão por dono e perguntas: `docs/desenho/T-0037.md`.

Revista em 27/11/2026 sobre o `main` em `8f0600e` (com a §10.9, a §10.10 e a `tela-bc3.md` v1). O que é genérico da edição vem da §10.9; o que é de tela, da `tela-bc3.md`. Decisões P1 A, P2 A, P3 B e P4 A (`docs/desenho/T-0037.md`, §9).

**Mudança compatível: v1 e formato 2 do pacote (§10.8) continuam.**
- Nenhuma chave nova no farol nem na `edicao`.
- O `pl_fretes` entra nas listas que já existem: forma "farol" (§10.1), `TabelaWeb7` (§10.7.2) e a edição da T-0021.

Fontes:
- `relatorios_nucleo.fretes(ctx)` (`relatorios_nucleo.py:7881`, código do `main` em `a32b610`);
- a fonte do PC, "TABELA_BAP › ftPedidos (VND) + cidade do cliente";
- a aba ENTREGAS do `ACOMPANHAMENTO_POS_VENDA.xlsx` (`_entregas_por_nf`, chave filial + NF).

#### 10.13.1 O que é nota com frete e de onde vem cada número

- **Nota com frete** [RN-POS-007]:
  - nota VND dos 12 meses (`ultimos_meses(hoje, 12)`, pela data da NF);
  - cujo cliente **não** está numa cidade de `bap_dados.CIDADES_SEM_FRETE` (Manaus, Boa Vista, Belém, Santarém, São Luís, Cuiabá e Várzea Grande; `bap_dados.e_frete`);
  - a UF é a **do cliente** (exceção de fretes na RN-GER-006).
- **VLR FRETE** [RN-POS-008] (`_frete`, `:6367`):
  - o FRETE REAL R$ da entrega, quando a assistente informou (`frete_real_de`);
  - senão, o estimado `transportadoras.frete_estimado` = VLR NF × % da transportadora (o % da cidade, se cadastrado), com piso no FRETE MÍNIMO;
  - sem transportadora, o % padrão;
  - o cadastro é só lido: `transportadoras_config.json` não é escrito.
- **ETAPA**: a da entrega. Sem linha no acompanhamento, "CONCLUÍDA" (NF antes de 01/10/2026, `_inicio_controle`) ou "(sem acompanhamento)".
- **ENTREGAR ATÉ**: a DT. PREVISTA ajustada (`prevista_manual`) ou a DT. PED + o prazo do cliente em dias úteis (`ctx.mais_uteis`, RN-GER-007).
- **SLA ENTREGA**: dias corridos da DT. PED até a entrega (ou até hoje), só com linha no acompanhamento.
- **Tom da linha**:
  - `alerta`: sem entrega, com prazo vencido e com linha no acompanhamento;
  - `ok`: entregue;
  - `""`: o resto.

#### 10.13.2 Cartões (`kpis`, os mesmos do PC; `kpis_de` = `cartoes`) [RN-POS-009]

Sobre as linhas do mês do pacote (`rotulo_no_periodo`):

| Cartão | `valor` | `detalhe` | Cor |
|---|---|---|---|
| Notas com frete | nº de notas | soma do VLR NF | neutro |
| % do faturado | soma do VLR NF das notas com frete ÷ faturado **líquido de devolução** (RN-GER-002, pela data da NF) de todas as notas dos meses visíveis, de todas as cidades [P3 B: o PC muda junto, no mesmo lote] | | info |
| Frete estimado | soma do VLR FRETE | % do VLR NF | neutro |
| Cidades atendidas | nº de nomes de CIDADE distintos | | neutro |
| Entregues | notas com ENTREGUE ou com ETAPA ENTREGUE/CONCLUÍDA | "x% no prazo" = ENTREGUE ≤ ENTREGAR ATÉ, entre as que têm data de entrega | ok |
| Sem transportadora | notas com linha no acompanhamento e sem TRANSPORTADORA | | atencao |

- `recortes[UF].kpis` (§10.1) pela UF **do cliente** (`_UF_LINHAS_WEB[("pl_fretes", "Notas com frete")] = ("UF", "uf")`).
- **Correção pedida ao PC** (não é regra nova; `docs/desenho/T-0037.md`, §3):
  - hoje, no recorte, o denominador do "% do faturado" é o VND da BAP inteira;
  - ele passa a ser o faturado líquido de devolução (RN-GER-002) dos clientes daquela UF;
  - na BAP inteira, o número muda só pela troca do bruto pelo líquido (P3 B).
- **Resumo (`painel.blocos` e `insights_painel`):** o PC do Fretes não tem `painel`. O robô monta o Resumo com a função pura `bap_automation.blocos_resumo_fretes_web(r)`, a partir dos `graficos`, das 3 tabelas de resumo e dos números do PC, sem recalcular regra. Ela devolve `(blocos, frases)`: os blocos nesta ordem (`row` 0 a 3, `col` 0), e as frases à parte:
  1. **1 bloco `barras`** (`colspan` 3): o primeiro gráfico do PC com `rotulos`, o "Mês a mês: notas com frete" (12 meses).
     - Cor da série no site: só vale um hex que esteja em `web/app/marca.TOKENS`; qualquer outra cor vira o `--grafico-3` (`web/app/render._cor`).
  2. **3 blocos `tabela`**, um por aba de resumo (`_TABELAS_RESUMO_FRETES_WEB`): "Por UF (MÊS)", "Por cidade (MÊS)" e "Por transportadora (MÊS)".
     - `MÊS` = o `padrao` do filtro `MÊS` da aba. As linhas são só desse mês. Com `(todos)` ou sem padrão, vão todas, e o título fica sem o mês.
     - Colunas: `UF`, `CIDADE` ou `TRANSPORTADORA` (texto) · `NOTAS` int · `VLR NF` moeda · `VLR FRETE` moeda. A coluna `MÊS` sai.
     - Ordem: maior `VLR NF` primeiro. Cada valor vai arredondado a 2 casas.
     - `total`: `TOTAL` · soma das NOTAS · soma dos VLR NF · soma dos VLR FRETE. As somas são feitas sobre os valores sem arredondar, e só o total é arredondado: as 3 tabelas dão o mesmo total.
     - Os rótulos vêm prontos do PC (`rotulo_agrupa_fretes`, §10.13.3); o robô não os reescreve.
     - `tabela` entra no Fretes por `_TIPOS_BLOCO_EXTRA_WEB["pl_fretes"]`; vale a trava de coluna de pessoa do §10.1 (UF, cidade e transportadora passam).
  3. **As frases** (`frases`), sem bloco `insights`: vão só em `insights_painel`, de onde a web lê (RD-0192). São até 2 frases `info`, só as que os cartões não dizem:
     - a UF de maior VLR NF, só com 2 ou mais linhas no "Por UF": "<UF> concentra P% do valor das notas com frete.";
     - a transportadora de maior VLR NF: "<TRANSPORTADORA> leva P% do valor.".
     - A escolha da maior não considera "Sem UF", "Sem transportadora" nem "Sem acompanhamento". O total do P% inclui essas linhas (é o TOTAL da tabela).
  - O `selecionar_farol_web` põe as frases em `insights_painel` quando o PC não mandou nenhuma. O título "Resumo gerencial" é da tela, não do pacote.
  - Os blocos são da BAP inteira: o `recortes[UF]` leva só os `kpis` (§10.1).

#### 10.13.3 Abas e colunas (`TabelaWeb7`, §10.7.2; a lista entra no §10.7.3 via `_COLUNAS_TABELAS_WEB`)

Colunas, tipos, colunas ocultas e filtros das 4 abas: **§10.7.3 (`pl_fretes`)**, a fonte única. O teste `test_T0017_colunas_robo_igual_contrato_1073` lê de lá. Aqui ficam só a chave da URL e a edição:

| Chave da aba (URL) | `titulo` (PC) | Edição |
|---|---|---|
| `notas` | "Notas com frete" | **sim** (§10.13.4) |
| `uf` | "Por UF" | não |
| `cidade` | "Por cidade" | não |
| `transportadora` | "Por transportadora" | não |

- **Rótulos das 3 abas de resumo** (função pura `relatorios_nucleo.rotulo_agrupa_fretes`, no PC, com as constantes `SEM_UF`, `SEM_CIDADE`, `SEM_TRANSP` e `SEM_ACOMP`; o robô usa as mesmas constantes e não reescreve o rótulo):
  - "Por UF": a UF, ou "Sem UF";
  - "Por cidade": "CIDADE / UF", com "Sem cidade / <UF>", "<CIDADE> / Sem UF" ou "Sem cidade / Sem UF" (nunca a barra solta);
  - "Por transportadora": o nome; vazia, "Sem transportadora" (a nota tem linha no acompanhamento, o mesmo critério do cartão "Sem transportadora") ou **"Sem acompanhamento"** (a nota não tem chave nem transportadora). As duas linhas ficam separadas para a "Sem transportadora" bater com o cartão.

- **A linha do PC de "Notas com frete" tem 17 células.**
  - A 17ª é a CHAVE da entrega (`filial|nf|serie`, a `chave` da aba ENTREGAS); fica `""` sem acompanhamento.
  - O robô corta a célula a mais e manda só a chave, dentro de `edicao.chaves`, como no "Entregas" (§10.7.3).
- **As 3 tabelas de resumo** têm cartões próprios (`kpis_de`): Notas · Valor · Frete estimado.
  - "Por UF" tem recorte por UF (coluna `UF`, UF do cliente).
  - "Por cidade" e "Por transportadora" vão sem recorte; a tela avisa "só na BAP inteira".
- **Período das linhas [P1 A]:** só o mês do pacote, nas 4 abas (D2 A do §10.7.9). Como "Por UF" e "Por cidade" são títulos genéricos, o `_TABELAS_SO_MES_WEB` aceita também o par `(rid, título)`.
- **Tela (`tela-bc3.md` §6.2):** a grade do "Notas com frete" é a `web/app/tabelas.GRADE[("pl_fretes", "Notas com frete")]`, a fonte única (colunas, `blocos` do popup e `cel`). A regra: até 10 colunas, chave **NF**, as 4 editáveis (ETAPA, TRANSPORTADORA, ENTREGAR ATÉ e ENTREGUE) na grade e o RESPONSÁVEL no popup. As 3 de resumo ficam fora da `GRADE`. Abas curtas (§13.3): Resumo · Notas · UF · Cidade · Transportadora; busca "Buscar NF ou cliente".
- **Corte acima do teto** (§10.8.7): o `pl_fretes` entra em "os outros" (todas as `tabelas` saem, com o `AVISO_ABAS_FORA`).

#### 10.13.4 Edição de "Notas com frete" (a mesma linha da aba ENTREGAS)

- O lugar é `("pl_fretes", "Notas com frete")`, com módulo `pos_venda`, arquivo `RELATORIOS/ACOMPANHAMENTO_POS_VENDA.xlsx`, aba `ENTREGAS` e ação "Editar".
  - Entra em `bap_automation.EDICOES_WEB` e em `web/app/edicoes.LUGARES` (§10.9.3: mais um lugar do módulo `pos_venda`, aba `ENTREGAS`).
  - Os campos são os 5 da tabela abaixo: os da ENTREGAS (§10.9.3) **sem** o `frete_real` [P2 A]. No robô, a lista é por lugar, em `CAMPOS_LUGAR_WEB[("pl_fretes", "Notas com frete")]` (a mesma forma da Devolução na T-0023); lugar sem entrada usa o `CAMPOS_EDICAO_WEB[modulo]`.
- A `edicao` vem pronta do PC: a `_entrega_editavel` que o `fretes` já usa (`chave = 16`), passada pela `bap_automation.edicao_web`.

| `campo` | `rotulo` | Coluna da tela | Tipo | Opções (do PC) | Conferência no robô (`validar_edicao_web`) |
|---|---|---|---|---|---|
| `etapa` | ETAPA | `ETAPA` | lista | `pos_venda.ETAPAS_ENTREGA` | dentro da lista |
| `transportadora` | TRANSPORTADORA | `TRANSPORTADORA` | lista por linha (`grupos`/`grupo_linhas`: as que atuam na UF/cidade do cliente) | `transportadoras.opcoes_para` (só leitura do cadastro) | dentro de `tr.nomes(cadastro)` |
| `prevista_manual` | DT. PREVISTA (ENTREGA) | `ENTREGAR ATÉ` | data | `datas_de_previsao(hoje)`; `""` = volta à calculada | `dd/mm/aaaa` |
| `entregue_em` | DT. REAL (ENTREGA) | `ENTREGUE` | data | `datas_para_escolher(hoje)` | `dd/mm/aaaa` |
| `responsavel` | RESPONSÁVEL (MOTORISTA) | `RESPONSÁVEL` | texto (sugere os já usados) | | até 60 caracteres, sem caractere de controle e sem CPF/CNPJ, e-mail ou telefone (`_RE_PESSOAL_EDICAO_WEB`) |

- **`frete_real` não é campo do Fretes:** o PC não o oferece aqui; ele fica no Farol de Entregas [P2 A]. O robô recusa o `frete_real` vindo do Fretes (`MOTIVO_LUGAR_WEB`).
- **Linha sem chave** (CONCLUÍDA antes do controle ou "(sem acompanhamento)"): `chaves[k] = ""`. A web não abre o formulário e mostra o motivo.
- **Quem edita:** o `admin` e o `pos_venda` (RN-POS-010 e RN-POS-011; `web/app/edicoes.EDITA_LUGAR`, §10.9.7, da T-0054). Os outros perfis veem a tabela sem o botão (403 no POST).
- **Caminho** (o da T-0021, sem mudança de formato):
  1. A web grava a edição na fila só de acréscimo `<BAP_WEB_DADOS>/edicoes/EDICOES_WEB_<AAAA-MM>.jsonl`.
  2. O robô puxa em `GET /api/edicoes?desde=<seq>` e confere de novo (`validar_edicao_web`).
  3. O robô grava por `gravar_edicoes_pc` → `pos_venda.gravar_edicoes(caminho, "ENTREGAS", {chave: {campo: valor}})`. A função escreve **primeiro** uma linha no diário `_EDICOES_POS_VENDA` (só acrescenta, regra 7) e depois a célula da assistente.
  4. O robô registra a linha em `RELATORIOS/_EDICOES_WEB/APLICADAS_WEB_<PC>.jsonl` (só acrescenta) e confirma em `POST /api/edicoes/confirmar`.
  - **Não é troca no lugar da RN-GER-012** (a exceção do §10.9.3 é só DDR, Expositores e config): a ENTREGAS grava como hoje, primeiro o diário e depois as colunas da assistente. O diário `_EDICOES_POS_VENDA` já guarda cada valor; não há cópia `ANTES/` do dia nem `antes` obrigatório no `APLICADAS_WEB` neste lugar (igual ao `pl_entregas`).
  - Excel aberto = "pendente": a fila espera a próxima rodada.
  - Linha não achada = "erro" (`MOTIVO_LINHA_WEB`).
- **A mesma linha em dois faróis:**
  - a chave é a mesma do "Entregas" do `pl_entregas`;
  - a marca "Aguardando o PC" e o "O PC recusou" valem nos dois faróis;
  - para isso, a situação soma os lugares irmãos: os que gravam na **mesma aba** do PC (`web/app/edicoes.IRMAOS`, lista explícita: Fretes, Entregas e Pendências). O mesmo `modulo` não basta: as Devoluções também são `pos_venda`, mas na aba DEVOLUCOES (§10.9.3).
- **PC só leitura:**
  - `("pl_fretes", "Notas com frete")` entra em `bap_relatorios.EDICAO_SO_WEB`, e o duplo clique mostra o `MSG_EDICAO_SO_WEB`;
  - isso entra no **mesmo** lote do robô que passa a mandar a `edicao` do Fretes, nunca antes.
- Nada aqui escreve o `transportadoras_config.json` nem outro `.json` digitado. Pela RN-GER-016, o cadastro só vira editável na web com um "autorizo" para esse arquivo (pergunta futura, fora da T-0037).

#### 10.13.5 Quem vê

| Perfil | Resumo | Abas | Edita |
|---|---|---|---|
| `admin` | sim | as 4 | sim |
| `gerente` | sim | as 4 | não |
| `analista` | sim | as 4 (lê como o gerente, RN-GER-017) | não |
| `pos_venda` | sim | as 4 [P4 A] | sim (RN-POS-010) |
| `diretor` | sim | nenhuma | não |

- `render.FAROIS["pl_fretes"] = ("Farol de Fretes", LEITURA_GERAL + ("diretor", "pos_venda"))`, no grupo "Pós-venda" do menu. `LEITURA_GERAL` = admin, gerente e analista (T-0036, RN-GER-017), a mesma forma do `pl_entregas`.
- Edição do `admin` e do `pos_venda` (RN-POS-010/011, `EDITA_LUGAR` do §10.9.7): o analista, o gerente e o diretor leem e não editam.
- O diretor vê só o Resumo (RN-GER-014).
- Aba fora do perfil = 403.
- Página com tabela: `no-store` e `noindex` (§10.7.5).

#### 10.13.6 Ordem de publicação

1. Este contrato.
2. **Web antes** (modulo-web): o `pl_fretes` em `FAROIS`/`ACEITOS`, as 4 abas, o lugar da edição e a `GRADE` e a situação pelos lugares irmãos (`IRMAOS`). A web nova aceita pacote sem o `pl_fretes`.
3. **Robô e PC depois, no mesmo lote** (modulo-robo e modulo-farois): o farol no pacote, com a `edicao`, e o `EDICAO_SO_WEB` do PC. Chegam à produção pela rotina diária (ADR 0002).
4. **Testes:** citam de `test_RN_POS_007_...` a `test_RN_POS_010_...` e o `test_RN_GER_012_...`.
   - RN-POS-007 a 010 estão livres no `03-regras.md` do `main` (ele vai até a RN-POS-006); o gerente-projetos as grava antes do PR dos testes.

### 10.14 Painel Executivo: supervisor, mês anterior fechado e Exportar Excel (T-0039)

Acrescentada em 30/11/2026 (T-0039; item 11 do plano R-20261126-175814-gerente-projetos, aprovado em 26/11). Base: `main` em `9970f15`. **Mudança compatível: `versao_contrato` continua 1, o formato do pacote (§10.8) não muda e `bap_dados.VERSAO` fica em 27.** Nenhuma regra de cálculo do Painel muda aqui (as do Painel são da T-0060): o pacote só leva o que o `montar("vc_painel")` do PC já calcula, com outros parâmetros.

**Versão da seção:** v1 (T-0039), §10.14.1 a §10.14.7; **v2 (T-0069, 01/12/2026)**, §10.14.8 a §10.14.16: filtro de tempo, realizado nos cartões, histórico de meses e intervalo de datas. A v2 só acrescenta.

**Onde fica:** quatro chaves opcionais novas no topo de `relatorios["vc_painel"]` (a forma "abas" da T-0014, com os `paineis` da T-0022). O resto do `vc_painel` não muda.

```python
relatorios["vc_painel"] = {
    "titulo": "Painel Executivo", "abas": {...}, "paineis": {...}, "avisos": [...],  # como hoje
    "rotulo": "NOV/2026",
    "supervisores": ["SUPERVISOR FICTÍCIO A", "SUPERVISOR FICTÍCIO B", "(SEM SUPERVISOR)"],
    "por_supervisor": {
        "SUPERVISOR FICTÍCIO A": {"paineis": {
            "faturamento": {"kpis": [...], "painel": {"blocos": [...]}},
            "volume": {"kpis": [...], "painel": {"blocos": [...]}}}}},
    "mes_anterior": {
        "ano": 2026, "mes": 10, "fechado": True, "rotulo": "OUT/2026",
        "montado_em": "2026-11-30T06:41:00-04:00",
        "abas": {...}, "paineis": {...}, "avisos": [...],
        "supervisores": [...], "por_supervisor": {...}},
}
```

#### 10.14.1 As chaves

| Chave | Tipo | Regra |
|---|---|---|
| `supervisores` | `list[str]` | opcional. As opções da caixa SUPERVISOR do PC (`rel["parametros"]`, nome `"SUPERVISOR"`, montada por `relatorios_nucleo._filtro_painel` sobre `FILTROS_PAINEL`), na ordem do PC, **sem** `TODOS_RECORTE` ("(todos)"). `"(SEM SUPERVISOR)"` vai se o PC o lista. Até `web/app/pacotes.MAX_RECORTES` (30) itens; cada um com 1 a 60 caracteres, sem `_` no começo. Com mais de 30 no PC, o robô manda os 30 primeiros da ordem do PC (com o `por_supervisor` só deles) e põe `AVISO_SUPERVISORES_CORTADOS` (§10.7.6) nos `avisos` do `vc_painel` (ou do `mes_anterior`); a web recusa lista com mais de 30. Sem a chave (ou com lista vazia), a web não mostra o filtro |
| `por_supervisor` | `{str: {"paineis": {chave: CorpoPainel}}}` | opcional. Chave = um item de `supervisores`. Valor = o `vc_painel` montado no PC com `params = {ANO, MÊS, SUPERVISOR: <nome>}`, passado pelo mesmo `_corpo_painel_web` dos recortes por estado: `CorpoPainel` = `{"kpis", "painel": {"blocos"}}`, **a mesma forma de `paineis[chave].recortes[UF]`** (T-0022). Só as chaves de `_PAINEIS_UF_WEB` (resumo, faturamento, volume, positivacao, itens, markup): as outras três (visitas, preco, inadimplencia) são da BAP inteira no PC e seguem com `so_bap`. Supervisor que não montou fica fora (e sai também de `supervisores`) |
| `rotulo` | `str` | opcional. O mês do pacote, `"<MMM>/<AAAA>"` (ex.: `"NOV/2026"`), posto pelo robô a partir de `relatorios_nucleo.MESES_CURTOS`; a mesma forma de `mes_anterior.rotulo`. O seletor da tela segue "Mês atual"; o `rotulo` vai no cabeçalho do Excel (§10.14.3). Sem a chave (pacote antigo), o cabeçalho diz "Mês atual" |
| `mes_anterior` | objeto (abaixo) | opcional. O `vc_painel` do mês anterior ao do pacote, já fechado |

**Ajuste em relação à forma pedida (`por_supervisor[S].abas` não vai):** as três abas RRM (`abas`: resultado, produtividade, por dia útil) são da **BAP inteira mesmo com filtro no PC**. O `relatorios_nucleo.py` monta o Painel do Diretor e o RRM com `pdr.calcular(ctx, ano, mes)` e `prm.calcular(...)`, sem os filtros de cima (comentário "os filtros de cima não valem", junto do bloco `"tipo": "rrm"`). Mandar `abas` por supervisor repetiria a BAP inteira N vezes. **As abas que não seguem o filtro** são, então, as 3 abas RRM (com supervisor) e os 3 painéis `so_bap` da linha `por_supervisor` (com estado ou supervisor). Nelas a web mostra a BAP inteira com `AVISO_FILTRO_NAO_VALE` (§10.7.6). Se um dia o RRM passar a seguir o filtro (tarefa própria), `por_supervisor[S].abas` entra como novo acréscimo compatível.

**`mes_anterior`:**

| Chave | Tipo | Regra |
|---|---|---|
| `ano`, `mes` | `int` | o mês anterior ao `ano`/`mes` do topo do pacote, por `painel_diretor._mes_ant(ano, mes)` (a função que já existe; o robô não cria outra) |
| `fechado` | `true` | sempre `true`: o mês acabou (a web não mostra "hoje", "até agora" nem projeção). A web recusa só o `mes_anterior` (o resto do `vc_painel` fica) se vier `false`, ou se `(ano, mes)` não for **exatamente** o mês anterior ao do topo do pacote (`(ano, mes - 1)`, ou `(ano - 1, 12)` quando o topo é JAN) |
| `rotulo` | `str` | `"<MMM>/<AAAA>"` (ex.: `"OUT/2026"`; MMM de `relatorios_nucleo.MESES_CURTOS`). A web compõe com ele o título, o seletor de mês e o cabeçalho do Excel |
| `montado_em` | `str` ISO 8601 com fuso de Manaus (`-04:00`) | **obrigatória** no `mes_anterior`: a hora em que o robô montou o mês anterior (a do JSON do cache diário, §10.14.5), não o `gerado_em` do pacote. Com o mês anterior na tela, a web mostra o `montado_em` **no lugar** do carimbo do `gerado_em` (um carimbo só na faixa), com `AVISO_MES_ANTERIOR_HORA` (§10.7.6) no `title`. Sem ela, ou fora do formato, a web recusa só o `mes_anterior` |
| `abas` | igual a `vc_painel.abas` | `selecionar_abas_web` do `vc_painel` montado com `params = {ANO, MÊS: mês anterior}`, com os `recortes` por estado de `recortes_por_uf` |
| `paineis` | igual a `vc_painel.paineis` | `selecionar_paineis_web` desse `vc_painel`, com `recortes[UF]` de `montar_por_uf_web` no mesmo mês |
| `avisos` | `list[str]` | opcional, como no `vc_painel` |
| `supervisores`, `por_supervisor` | como acima | opcionais, no mês anterior |

- **Sem `mes_anterior` aninhado:** a web recusa o `mes_anterior` que trouxer um.
- **Pedido futuro (depois da T-0060, que mexe no Painel agora):** ao modulo-farois, tornar pública a `painel_diretor._mes_ant` e tirar a cópia `painel_cartoes._mes_ant`. Até lá o robô chama a `painel_diretor._mes_ant`.
- **Mês fechado** é o que o núcleo já faz com um `MÊS` passado: a projeção é o próprio real (RN-GER-007).
- **Legenda dos cartões RRM no mês fechado:** o `como_ler` e as legendas dos cartões de `mes_anterior.abas` vêm do `montar` do PC no mês passado, sem "projeção". A web não reescreve legenda. Se uma legenda do mês fechado trouxer "projeção", o ajuste é no núcleo (T-0060), e o `test_RN_GER_007_mes_anterior_fechado_sem_hoje` do robô confere.
- **Histórico do Diretor:** montar o mês anterior **não** grava o `painel_diretor_hist.json`. O `painel_diretor.calcular` só grava quando o mês do corte é o mês de hoje (bloco "historico", condição `corte.month == hoje.month`). O robô não precisa de parâmetro novo; o teste do robô confirma que o arquivo não muda (conteúdo) depois de montar o mês anterior.
- **Número do Diretor:** o mês anterior na web bate com o `vc_painel` do PC no mesmo mês (definição de pronto), porque é o mesmo `montar`.

#### 10.14.2 Na web: filtros e regras de tela

- **Mês:** com `mes_anterior`, a tela oferece "Mês atual" e "<`rotulo`> (fechado)", e troca `abas`, `paineis`, `supervisores` e `por_supervisor` pelos do `mes_anterior`. Sem a chave, só o mês atual (pacote velho continua válido).
- **Supervisor e estado são exclusivos:** com supervisor escolhido, o seletor de estado fica desligado (o supervisor já define a carteira), e vice-versa. Supervisor sem corpo numa aba de `_PAINEIS_UF_WEB`: "—" nos cartões, nunca o número da BAP inteira (a regra do estado, §10.1).
- **Validação** (`web/app/pacotes.py`, `validar_relatorio`):
  - `supervisores`: lista de `str`, com os limites acima;
  - `por_supervisor`: chaves contidas em `supervisores`; cada `paineis[chave]` com `chave` numa das 6 abas de `_PAINEIS_UF_WEB` (§10.14.1) e corpo pelo `_corpo_erro`. A web recusa (só aquele supervisor) `chave` fora dessas 6 ou de aba que no `paineis` do mesmo mês leva `so_bap`;
  - `mes_anterior`: as regras da tabela, e `abas`/`paineis` pelas mesmas regras do `vc_painel` (as de `abas` e de `paineis`, sem chamar o `validar_relatorio` inteiro, porque o `mes_anterior` não tem `titulo`).
  - Erro numa chave nova tira **só aquela chave** (com `AVISO_SUPERVISOR_RECUSADO` ou `AVISO_MES_ANTERIOR_RECUSADO`, §10.7.6), não o `vc_painel`. A web de hoje já ignora chave de topo que não conhece no `vc_painel`.
- As proibições do §10.1 valem em qualquer nível das chaves novas.

#### 10.14.3 Exportar Excel do Painel (na web, a partir do pacote)

- **Quem gera:** a web, em `web/app/exportar.py` (`xlsx`), só com o que está no pacote. **Nada é recalculado:** o Excel leva os valores do recorte em tela, então bate com a tela e com o PC.
- **O que leva:** a **aba atual** do Painel, no recorte em tela (mês, e estado **ou** supervisor), com base no "Exportar" da aba de painel do PC (`bap_relatorios._rel_do_painel`):
  1. **Cartões:** uma folha com RÓTULO, VALOR e DETALHE, sempre os **mesmos cartões da tela**:

     | Aba e filtro | De onde saem os cartões |
     |---|---|
     | aba RRM, sem filtro | `abas[chave].kpis_export` (`rotulo`, `valor`, `detalhe`) |
     | aba RRM, com estado | `abas[chave].recortes.uf[UF].cartoes` (`titulo` → RÓTULO, `valor` → VALOR, `legenda` → DETALHE). O `kpis_export` é sempre da BAP inteira e **não** vale aqui |
     | painel de `_PAINEIS_UF_WEB`, sem filtro | `paineis[chave].kpis` |
     | painel de `_PAINEIS_UF_WEB`, com estado | `paineis[chave].recortes[UF].kpis` |
     | painel de `_PAINEIS_UF_WEB`, com supervisor | `por_supervisor[S].paineis[chave].kpis` |
     | aba que não segue o filtro (§10.14.1) | os da linha "sem filtro", com o cabeçalho de BAP inteira (abaixo) |

     O `valor` vai como texto, como veio (já formatado, §10, item 3). Recorte sem corpo: "—", como na tela;
  2. **cada bloco `tabela`** do painel em tela: uma folha com as `colunas` e `linhas` do bloco, no `tipo` de cada coluna, e o `total` quando há (espelho do PC);
  3. **cada bloco `placar`:** uma folha com as colunas do PC (FAROL, SITUAÇÃO, VALOR, INDICADOR, DETALHE, IMPACTO R$; SITUAÇÃO = BOM, ATENÇÃO ou RUIM, pelo `tom`) (espelho do PC);
  4. **cada bloco `barras`:** uma folha com o rótulo e uma coluna por série (`grafico.rotulos` × `series[].valores`), no `formato` do gráfico. No PC o `barras` vai ao Excel como gráfico; na web vai como tabela;
  5. **cada bloco `hbarras`:** uma folha com `rotulos` × `valores`. **Acréscimo da web:** o Exportar do PC não leva o `hbarras`;
  6. **Leitura:** as frases dos blocos `insights`, numa folha só (no PC elas vão como avisos).
  - **Cabeçalho de cada folha:** o título da aba, o mês (o `rotulo` do `vc_painel` ou do `mes_anterior`, este com "(fechado)"; sem `rotulo` no `vc_painel`, "Mês atual"), o filtro e a hora: o `gerado_em` do pacote, ou o `mes_anterior.montado_em` nas folhas do mês anterior. O filtro é "Estado: AM" ou "Supervisor: <nome>" **só quando a aba segue o filtro**. Na aba que não segue (§10.14.1), o cabeçalho leva `AVISO_FILTRO_NAO_VALE` (§10.7.6), a mesma constante da tela, nunca o nome do filtro.
- **O que não leva:** as `tabelas` `so_exportar` do "Excel de todas as abas" do PC (Equipe, Top 30 clientes, Por UF...). Elas não estão no pacote (§10.1, "Filtro"), e a "Top 30 clientes" tem nome de cliente (regra 6, D1). Ficam no PC; levá-las à web pede ADR própria.
- **Nome do arquivo:** `PAINEL_EXECUTIVO_<ABA>_<AAAA-MM>[_<UF>|_SUPERVISOR].xlsx`. **Sem nome de supervisor no nome do arquivo**; o nome fica só dentro da folha, para quem baixou.
- O botão "Exportar Excel" fica na barra do rodapé da página (regra 12 do `CLAUDE.md`).

#### 10.14.4 Dado pessoal (regra 6)

- Nome de supervisor é dado pessoal. Ele vai ao Render (como já vai nos gráficos, com `WEB_GRAFICOS_COM_NOME = True`, D1 do §10.1), mas **nunca**:
  - em log do robô ou da web;
  - em mensagem de erro da validação (só o índice, ex.: `por_supervisor[2]`);
  - em URL (a tela escolhe pelo índice em `supervisores`, não pelo nome na query string, para o nome não cair no log de acesso);
  - em fixture (só nomes fictícios) nem em print de recado ou de simulação (tarjado).
- O log do robô diz só a contagem ("Painel por supervisor: 4 de 5 montados"), nunca qual faltou pelo nome.

#### 10.14.5 Custo: tempo da rodada e tamanho do pacote

**Tempo.** Cada `montar("vc_painel")` leva cerca de **26 s** na máquina da rodada (§9; `docs/desenho/T-0002.md`). [SUPOSIÇÃO] O `montar` com filtro (UF ou SUPERVISOR) custa o mesmo, porque o Diretor e o RRM rodam de novo a cada chamada.

| Parte | `montar` por rodada | Tempo (≈ 26 s cada) |
|---|---|---|
| Hoje: mês atual + 6 estados | 7 | ≈ 3 min |
| + supervisores do mês atual (≈ 5 [SUPOSIÇÃO]) | + 5 | + ≈ 2 min |
| + mês anterior completo (1 + 6 estados + 5 supervisores) | + 12 | + ≈ 5 min |

**Limite proposto** (o robô aplica; constantes em `bap_automation.py`):
1. `WEB_PAINEL_POR_SUPERVISOR = True`: o `por_supervisor` do mês atual em toda rodada (+ ≈ 2 min).
2. `WEB_PAINEL_MES_ANTERIOR = True`: o `mes_anterior` inteiro (com estados e supervisores) é **montado 1 vez por dia**, na primeira rodada do dia, e guardado pelo robô num JSON local, já na forma do pacote (sem callable). As outras rodadas do dia reaproveitam o JSON. Assim o custo extra fica em ≈ 2 min na rodada comum e ≈ 7 min na primeira.
   - **Chave do cache:** `(dia de Manaus, ano, mes, WEB_PAINEL_MES_ANTERIOR_MARCA, versao_contrato)`, gravada dentro do JSON. `WEB_PAINEL_MES_ANTERIOR_MARCA` é uma constante de texto do robô (ex.: `"t0039-1"`), trocada sempre que muda a forma do `mes_anterior` ou a regra que o monta (como a marca na assinatura do bloco do cache do núcleo). Qualquer parte diferente, JSON ilegível ou sem a chave: o robô refaz. O JSON é dado do próprio robô, nunca pickle.
   - **Pasta de dados na chave:** a chave leva também um hash do caminho resolvido da pasta de dados (`raiz`): os 12 primeiros hex do sha256 de `str(Path(raiz).resolve())`. O hash vai no nome do arquivo, `painel_mes_anterior_<hash>.json`, e dentro do JSON. Duas pastas de dados (a da EMPRESA e a cópia pessoal, por exemplo) nunca dividem o cache.
   - **Onde fica:** em `SISTEMA BAP/CACHE_WEB/` da pasta de produção do robô (caminho com `pathlib`), fora do `%TEMP%` e **nunca no repositório**. A pasta é criada se faltar.
   - **Simulação:** a `simular_pacote_farol` não lê nem grava o cache; monta o mês anterior sempre do zero.
   - **Gravação inteira ou nada:** o JSON só é gravado com o `mes_anterior` completo (abas, paineis, recortes por estado e supervisores que montaram), num arquivo temporário na mesma pasta, trocado com `os.replace`. Cache incompleto nunca é gravado.
   - **Defasagem aceita:** se a base do mês anterior mudar no dia (NF ou devolução lançada tarde no ERP), o `mes_anterior` da web fica atrás do PC até a primeira rodada do dia seguinte. Para a tela mostrar isso, o robô grava `mes_anterior.montado_em` (§10.14.1), e a web mostra o carimbo com `AVISO_MES_ANTERIOR_HORA` (§10.7.6). O robô não põe esse texto em `avisos`.
3. **Trava de tempo:** se a montagem extra do Painel (supervisores + mês anterior) passar de 10 min na rodada, o robô para o que falta e manda o pacote sem essa parte, com o aviso do corte (abaixo, `{motivo}` = "tempo"). O robô confere o prazo também ao terminar cada montagem, antes de incluir o resultado no pacote ou gravar o cache. A parte interrompida sai **inteira**: o `mes_anterior` inteiro, ou o `por_supervisor` e os `supervisores` do mês inteiros; nunca vai pela metade, e o cache do mês anterior não é gravado (o JSON anterior, se houver, fica como estava). O mês atual nunca espera o mês anterior.
4. Falha em qualquer `montar` extra: a chave (ou o supervisor) fica fora e o pacote segue (log como na §10.14.4).

**Tamanho.** O `vc_painel` medido na T-0014 tinha 41 KB (§10.7.8); com os `paineis` e os `recortes` por estado da T-0022 ele cresceu. Cada supervisor soma o tamanho de um recorte por estado das 6 abas de `_PAINEIS_UF_WEB` (§10.14.1); o `mes_anterior` soma um `vc_painel` inteiro, mais os supervisores dele. [SUPOSIÇÃO: estimativa] O `vc_painel` fica entre 2 e 3 vezes o tamanho de hoje, bem abaixo do teto de 8 MB do farol (`WEB_FAROL_TETO_MB`, formato 2). A simulação do robô mede e registra o número no PR.

**Corte.** Os extras do Painel saem na ordem abaixo, até o pacote caber. No formato 2 a ordem vale para `_CORTES_FAROL_WEB["vc_painel"]`. No formato 1 o robô executa esses cortes antes dos existentes em `_cortar_pacote_web`, inclusive os da T-0038 (PDFs por pessoa, Excel do RH e parciais em imagem, nessa ordem). O `envio_parcial` do `vc_meta` é sempre preservado, conforme a decisão da gerência sênior para a T-0038 a pedido de Alexandre.
1. `mes_anterior.por_supervisor` e `mes_anterior.supervisores` saem, com `AVISO_SUPERVISOR_FORA` nos `avisos` do `mes_anterior`;
2. o `mes_anterior` sai, com `AVISO_MES_ANTERIOR_FORA` nos `avisos` do `vc_painel`;
3. `por_supervisor` e `supervisores` saem, com `AVISO_SUPERVISOR_FORA` nos `avisos` do `vc_painel`.
- Os textos estão na §10.7.6, com `{motivo}` = "pacote grande" aqui, "tempo" na trava e "falha" na falha de montagem.
- O mês atual do `vc_painel` (abas, paineis e recortes por estado) nunca sai por este corte.

#### 10.14.6 Testes (nomes de exemplo)

- **Robô:**
  - `test_RN_GER_007_mes_anterior_fechado_sem_hoje`;
  - `test_mes_anterior_nao_grava_hist_do_diretor`;
  - `test_mes_anterior_de_janeiro_e_dezembro` (cobre `painel_diretor._mes_ant`);
  - `test_por_supervisor_so_nas_abas_do_filtro`;
  - `test_corte_vc_painel_ordem` (nos dois formatos; conferir a ordem e as garantias de preservação da §10.14.5);
  - `test_cache_mes_anterior_refaz_com_marca_nova` (e com outro dia, outro mês ou outra `versao_contrato`);
  - `test_cache_mes_anterior_separado_por_pasta_de_dados`;
  - `test_simulacao_nao_usa_cache_mes_anterior` (não lê nem grava);
  - `test_trava_no_meio_tira_a_parte_inteira_e_nao_grava_cache` (inclui a última chamada que termina depois do limite);
  - `test_supervisores_acima_de_30_corta_e_avisa`;
  - `test_log_sem_nome_de_supervisor`.
- **Web:**
  - pacote sem as chaves continua válido; chave nova inválida sai sozinha; `mes_anterior` fora do mês exatamente anterior ou sem `montado_em` sai; a faixa do mês anterior tem um carimbo só (o `montado_em`, com o texto no `title`); `por_supervisor` com aba fora das 6 ou `so_bap` sai;
  - supervisor e estado exclusivos;
  - o Excel tem os cartões da tela: aba RRM com estado = `recortes.uf[UF].cartoes` (nunca o `kpis_export`); aba que não segue o filtro (§10.14.1) = cabeçalho com `AVISO_FILTRO_NAO_VALE`, sem o nome do filtro; painel com `tabela`, `placar`, `barras` e `hbarras`;
  - o Excel não leva `tabelas` `so_exportar` nem nome de supervisor no nome do arquivo.
- O filtro por supervisor não tem RN própria no `03-regras.md`. Se o po a registrar antes do PR dos testes, o teste passa a citá-la.

#### 10.14.7 Ordem de publicação

1. Este contrato.
2. **Web e robô em qualquer ordem:** a web de hoje ignora as chaves novas do `vc_painel`, e a web nova aceita pacote sem elas. Recomendado: **web antes** (modulo-web: validação, filtros, seletor de mês e Exportar Excel), para a simulação já mostrar tudo; **robô depois** (modulo-robo: `coletar_relatorios_web`, `montar_pacote_web`, o JSON do mês anterior e os cortes), pela rotina diária (ADR 0002).
3. **Testes** (testes): os da §10.14.6, mais "número do Diretor bate com o farol de origem" no mês anterior.

#### A v2 da seção: filtro de tempo e realizado nos cartões (T-0069)

Acrescentada em 01/12/2026 (T-0069), sobre a v1 desta seção (T-0039, §10.14.1 a §10.14.7, que continuam valendo). Simulação aprovada pelo Alexandre: branch `modulo-web/T-0069-filtro-tempo-simulacao`, head `84315b2` (decisões FT1 a FT5, 01/12/2026). Como o intervalo é calculado: **ADR 0006** (série diária no pacote, somada na web).

**Mudança compatível:** `versao_contrato` continua 1; o formato do pacote continua 2 (§10.8), com faróis auxiliares novos; `bap_dados.VERSAO` fica em 27. Toda chave nova é opcional. **O pacote antigo continua válido** (§10.14.15) e **a web entra antes do robô**.

**Resumo do que entra:**

| Onde | Chave | Para quê |
|---|---|---|
| cada cartão RRM (`abas[...].dados[visao][i]`, `recortes.uf[UF].cartoes[i]`, os do `mes_anterior` e os dos meses do histórico) | `tempo` | realizado, projeção (só mês atual), meta, o anel único e o comparativo até o mesmo DU (§10.14.8) |
| topo do `vc_painel` | `tempo` | hoje, DU, calendário do Planner por mês, a 1ª nota do mês e os limites (§10.14.9) |
| topo do `vc_painel` | `historico_meses` | o índice dos 13 meses fechados (§10.14.11) |
| farol auxiliar novo | `vc_painel_serie` | a série diária do intervalo (§10.14.10) |
| faróis auxiliares novos | `vc_painel_mes_<AAAA>_<MM>` | o corpo de cada mês fechado de M−2 a M−13 (§10.14.11) |

#### 10.14.8 O cartão RRM: `tempo` (realizado, projeção, meta e comparativo)

Hoje o `valor` do cartão de volume é a **projeção** no mês atual, e o realizado só aparece no anel MTD. A chave nova `tempo` separa os números. O `valor`, a `legenda`, os `aneis` e a `faixa` **continuam iguais** (a web antiga segue lendo-os); a web nova lê o `tempo` quando ele vem.

```python
cartao = {"chave": "fat", "titulo": "Faturamento líquido · proj.", "valor": "R$ 1,41 mi",  # como hoje
          "legenda": "projeção do mês", "aneis": [...], "faixa": [...], "estados": {...}, "ajuda": "...",
          "tempo": {
              "titulo": "Faturamento líquido",
              "realizado": {"valor": 1340000.0, "texto": "R$ 1,34 mi"},
              "projecao": {"valor": 1410000.0, "texto": "R$ 1,41 mi"},
              "meta": {"valor": 1500000.0, "texto": "R$ 1,50 mi"},
              "ating": 94.0,
              "grupo": "A", "du": 20, "periodo": "",
              "comparativo": [
                  {"rotulo": "out", "ano": 2026, "mes": 10, "ate_du": 20, "ate_data": "2026-10-28",
                   "valor": 1350000.0, "texto": "R$ 1,35 mi", "var": "0%", "tom": ""},
                  {"rotulo": "set", "ano": 2026, "mes": 9, "ate_du": 20, "ate_data": "2026-09-28",
                   "valor": 1320000.0, "texto": "R$ 1,32 mi", "var": "+1%", "tom": "ok"},
                  {"rotulo": "jul (bench.)", "ano": 2026, "mes": 7, "ate_du": 20, "ate_data": "2026-07-28",
                   "valor": 1370000.0, "texto": "R$ 1,37 mi", "var": "−2%", "tom": "alerta"}]}}
```

| Chave de `tempo` | Tipo | Regra |
|---|---|---|
| `titulo` | `str` | o título do cartão **sem** o sufixo " · proj." (o número principal agora é o realizado). Com o sufixo de período do grupo B (`sufixo_periodo`, " · até 26/11") quando o cartão o tem |
| `realizado` | `{"valor": float \| None, "texto": str}` | **obrigatório** em `tempo`. O realizado do período do corpo: no mês atual, até agora (grupo A, com hoje) ou até ontem (grupo B, RN-GER-007); no mês fechado, o mês inteiro. Nas razões e médias (ticket, markup, desconto, TMA...), a razão do período. `texto` no formato do cartão (o mesmo formatador do `valor`). Sem número: `valor` `None` e `texto` `"—"` |
| `projecao` | igual a `realizado`, ou `null` | **só no mês atual** e só nos cartões que têm projeção pela RN-GER-007 (faturamento, positivação, pedidos, peças, visitas e os "por DU" que hoje mostram projeção). Grupo A: real ÷ DU passados (com hoje) × DU do mês; grupo B: real ÷ DU fechados × DU do mês (`relatorios_nucleo.projecao_ritmo` e `du_corridos`, a mesma conta de hoje). Mês fechado, mês escolhido, razões, médias e fotos do dia: `null`. A web recusa o `tempo` (só dele, §10.14.14) com `projecao` não nula num corpo `fechado` |
| `meta` | igual a `realizado`, ou `null` | a meta do mês do cartão (a mesma do anel "MÊS" de hoje; markup e desconto: "mín. 15%"/"teto 15%" no `texto`). `null` sem meta |
| `ating` | `float` ou `null` | o **anel único** da simulação: mês atual = projeção ÷ meta × 100; mês fechado = realizado ÷ meta × 100; markup = realizado ÷ 15 × 100; desconto = 15 ÷ realizado × 100 (as contas de hoje, `painel_rrm.calcular`). `null` sem meta. O anel MTD sai da tela nova (fica nos `aneis`, para a web antiga) |
| `grupo` | `"A"` ou `"B"` | o grupo da RN-GER-007: `"B"` se a `chave` está em `relatorios_nucleo.GRUPO_B_CARTOES`; senão `"A"` |
| `du` | `int` | o DU usado no realizado e no comparativo: no mês atual, grupo A = DU passados com hoje (`ndp_a`), grupo B = DU fechados (`ndp`); no mês fechado, os DU do mês |
| `periodo` | `str` | o sufixo de período (`relatorios_nucleo.sufixo_periodo`) quando o grupo B difere do cabeçalho (" · até 26/11"); senão `""`. A web mostra uma vez, ao lado do número (simulação 06) |
| `comparativo` | `list`, até 3 itens | os mesmos meses da `faixa` de hoje (mês anterior, o anterior a ele e julho, benchmarking: `painel_cartoes.dist_rrm`), na mesma ordem e com os mesmos rótulos (`rotulo` = o da `faixa`) |

**Item de `comparativo`:**

| Chave | Tipo | Regra |
|---|---|---|
| `rotulo`, `ano`, `mes` | `str`, `int`, `int` | o mês de comparação |
| `ate_du` | `int` ou `null` | **FT5.** No mês atual, nos cartões de volume (tipo `soma`, `distintos_positivos` ou `distintos` na série, §10.14.10): o mesmo `du` do cartão, isto é, o realizado do mês de comparação **até o mesmo DU** (MTD × MTD). Grupo A conta hoje (faturamento, positivação, pedidos, volume e ticket pelo líquido); grupo B não conta hoje (o `GRUPO_B_CARTOES` do núcleo: visitas, clientes visitados, peças, cadastros e os de produtividade). `null` = o mês de comparação inteiro: no mês fechado, e no mês atual nas razões, médias e markup (simulação, "comparam com o mês fechado") |
| `ate_data` | `str` ISO ou `null` | a data do `ate_du`-ésimo DU do mês de comparação, pelo calendário do Planner daquele mês (§10.14.9). Se o mês de comparação tem menos DU que `ate_du`, o mês inteiro, com `ate_data` = o último dia do mês. `null` quando `ate_du` é `null` |
| `valor`, `texto` | `float \| None`, `str` | o realizado do mês de comparação no período (`"—"` sem número). Com `ate_du`, é a `relatorios_nucleo.agregar_serie` (§10.14.10) do 1º dia do mês até `ate_data`; sem `ate_du`, o fechamento do mês (o "fechamento real" da `faixa` de hoje) |
| `var` | `str` | a variação do realizado do cartão sobre o `valor`, no formato da `faixa` de hoje (`painel_rrm.v_pct`, `v_pp`, `v_n`, `v_min`, com o sinal "−") |
| `tom` | `"ok"`, `"alerta"` ou `""` | o tom de hoje (`bom`/`ruim` conforme o indicador). **Variação que arredonda para 0% (ou 0,0 p.p.) leva `""`** (cinza na tela, simulação) |

- `tempo` vai **em todo cartão RRM** das 3 visões (`res`, `prod`, `du`), nos `recortes.uf[UF].cartoes` (com os números do estado), no `mes_anterior` e nos corpos dos meses do histórico. O PC monta com a mesma função (modulo-farois, `painel_rrm.calcular`).
- **Cartões de painel** (`paineis[chave].kpis`, forma farol) não ganham `tempo` nesta versão. A FT6 aprovada na RN-GER-021 (7a) define os cabeçalhos das tabelas de Faturamento e Volume. No Mês atual, use “REALIZADO” e “PROJEÇÃO DO MÊS”. Nos demais períodos, use apenas “REALIZADO”. A apresentação usa os valores já previstos no contrato.

#### 10.14.9 O topo do `vc_painel`: `tempo`

```python
relatorios["vc_painel"]["tempo"] = {
    "versao_tempo": 1,
    "hoje": "2026-11-27", "dados_ate_a": "2026-11-27", "dados_ate_b": "2026-11-26",
    "du": {"mes": 21, "passados_a": 20, "fechados_b": 19},
    "primeira_nota_do_mes": "2026-11-03",
    "calendario": {"2026-11": {"du": 19, "feriados": ["2026-11-02", "2026-11-20"]},
                   "2026-10": {"du": 22, "feriados": []}},
    "intervalo": {"meses_max": 12, "de": "2025-10-01", "ate": "2026-11-27"},
}
```

| Chave | Tipo | Regra |
|---|---|---|
| `versao_tempo` | `int` | 1. A web nova lê até a versão que conhece; maior = ignora o `tempo` inteiro (topo e cartões) e mostra o seletor só com Mês atual e Mês anterior (como a T-0039) |
| `hoje` | `str` ISO | o dia do pacote em Manaus (`ctx.hoje`). É o "hoje" dos limites do intervalo (FT3), não a data do servidor |
| `dados_ate_a`, `dados_ate_b` | `str` ISO | até quando vai o dado do grupo A (com hoje) e do grupo B (até ontem), os `dados_ate_a`/`dados_ate` do `painel_diretor.calcular` |
| `du.mes`, `du.passados_a`, `du.fechados_b` | `int` | DU do mês, DU passados com hoje, DU fechados (RN-GER-007). O selo "20 de 21 DU" da tela usa `passados_a` e `mes` |
| `primeira_nota_do_mes` | `str` ISO ou `null` | **FT1.** A data da 1ª nota de venda (VND, conta válida, sem internos) do mês do pacote; `null` enquanto o mês não tem nota. Função pura `relatorios_nucleo.primeira_nota_do_mes(itens, ano, mes)` |
| `calendario` | `{"AAAA-MM": {"du": int, "feriados": [str ISO]}}` | **um item por mês**, do mês atual e dos 13 meses fechados (14 itens; a série e o "per. ant." não vão antes do 13º mês, §10.14.10), do Planner de cada mês (`pastas_bap.config_do_planner(raiz, "AAAA-MM")`). `du` = seg a sex menos os `feriados` (RN-GER-007); a web confere a conta e recusa o mês que não bate. Mês sem Planner: o item vem com `"planner": false` e os feriados nacionais fixos que o núcleo já usa [SUPOSIÇÃO: o núcleo tem essa regra; se não tiver, o mês fica fora e os meses dele também saem do `historico_meses` e da série] |
| `intervalo.meses_max` | `int` | 12 (FT3). A web recusa intervalo mais longo (§10.14.12) |
| `intervalo.de`, `intervalo.ate` | `str` ISO | o primeiro e o último dia que a série cobre. `ate` = `dados_ate_a`. Sem `vc_painel_serie` no lote, a web desliga "Intervalo de datas" |

- **Regra do dia 1º (FT1):** a web abre o Painel em **Mês anterior** quando `primeira_nota_do_mes` é `null` e o `mes_anterior` é válido, com o `AVISO_SEM_NOTA_NO_MES` (§10.7.6) uma vez, na área de avisos, e com o link para o Mês atual. Vale **só na abertura sem período escolhido**: escolher "Mês atual" mostra o mês com R$ 0 (simulação 02). A partir da 1ª nota, abre em Mês atual. Sem `mes_anterior` válido, abre em Mês atual (como hoje).

#### 10.14.10 A série diária: farol auxiliar `vc_painel_serie` (ADR 0006)

Um farol auxiliar (fora do menu, §10.14.15), enviado pelo `POST /api/pacote/<lote>/farol/vc_painel_serie` (§10.8.3). O PC monta com `relatorios_nucleo.serie_painel(ctx, de, ate)` (modulo-farois), dentro do `montar("vc_painel")` do mês atual (chave interna `_serie_painel`), e o robô pseudonimiza (modulo-robo) antes do envio (§10.14.13).

```json
{"titulo": "Painel Executivo · série diária", "versao_serie": 1,
 "ano": 2026, "mes": 11, "de": "2025-10-01", "ate": "2026-11-27", "ate_b": "2026-11-26",
 "ufs": ["AM", "MA", "PA", "RR", ""],
 "indicadores": {
   "res.fat":    {"titulo": "Faturamento líquido", "tipo": "soma", "grupo": "A", "formato": "moeda_compacta",
                  "linhas": [[0, 0, 15234.5], [0, 1, 8211.0]]},
   "res.pos":    {"titulo": "Positivação", "tipo": "distintos_positivos", "grupo": "A", "formato": "inteiro",
                  "linhas": [[0, 0, 17, 1520.0], [3, 0, 17, -1520.0]]},
   "res.ped":    {"titulo": "Pedidos faturados", "tipo": "distintos_positivos", "grupo": "A", "formato": "inteiro",
                  "linhas": [[0, 0, 4, 980.0]]},
   "res.ticket": {"titulo": "Ticket por cliente", "tipo": "divisao", "num": "res.fat", "den": "res.pos",
                  "grupo": "A", "formato": "moeda_compacta"},
   "res.markup": {"titulo": "Markup", "tipo": "razao", "escala": 100, "grupo": "A", "formato": "pct1",
                  "linhas": [[0, 0, 210.0, 1400.0]]},
   "res.inad":   {"titulo": "Inadimplência", "tipo": "sem_intervalo", "motivo": "foto"},
   "du.fat":     {"titulo": "Faturamento por DU", "tipo": "por_du", "base": "res.fat", "grupo": "A",
                  "formato": "moeda_compacta"}
 }}
```

**Topo da série:**

| Chave | Regra |
|---|---|
| `versao_serie` | 1. A web recusa a série (só ela, `AVISO_SERIE_RECUSADA`) com versão maior que a que conhece |
| `ano`, `mes` | os do `vc_painel` do mesmo lote; diferente = recusada |
| `de`, `ate`, `ate_b` | `de` = dia 1º do 13º mês fechado; `ate` = `tempo.dados_ate_a`; `ate_b` = `tempo.dados_ate_b`. No máximo 450 dias de `de` a `ate` |
| `ufs` | até 10 itens: UF (`^[A-Z]{2}$`) ou `""` (sem estado: entra na BAP inteira, nunca numa barra) |
| `indicadores` | chave = `"<visao>.<chave do cartão>"` (`res`, `prod`, `du`, as visões do `painel_rrm.VISOES`), na ordem dos cartões do PC. A web desenha só os cartões que existem no mês atual do pacote, na ordem do PC |

**Indicador:**

| Chave | Regra |
|---|---|
| `titulo` | o `tempo.titulo` do cartão (sem " · proj.") |
| `tipo` | um dos 7 abaixo |
| `grupo` | `"A"` ou `"B"` (RN-GER-007). O grupo B usa só linhas com dia ≤ `ate_b` e os DU sem hoje |
| `formato` | `moeda_compacta` (`painel_cartoes.reais`), `moeda`, `inteiro` (`br`), `decimal1`, `decimal2`, `pct0`, `pct1` (`painel_rrm.pc`), `horas` (`painel_rrm.hm`) ou `minutos` (`painel_rrm.mins`). A web formata igual ao PC (teste de paridade de formato, §10.14.16) |
| `linhas` | lista de listas de **números** (nunca texto); a 1ª coluna é o dia (`int`, 0 = `de`), a 2ª o índice em `ufs` |
| `de` | opcional: 1º dia com dado do indicador, quando é depois do `de` da série (ex.: visitas sem arquivo nos meses mais antigos). Intervalo que começa antes: o cartão mostra "—" com `AVISO_INTERVALO_SEM_INDICADOR` |
| `bom` | opcional: `"maior"` (padrão) ou `"menor"`. O sentido da variação do "per. ant." (§10.14.12): com `"menor"` (TMA, TMD, desconto e os outros em que menor é melhor, o mesmo `bom=False` do `painel_rrm` de hoje), a queda leva `tom` `"ok"` e a alta `"alerta"`. Sem a chave, `"maior"`. Outro valor = a série é recusada (`AVISO_SERIE_RECUSADA`) |
| `motivo` | só no `sem_intervalo`: `"foto"` (inadimplência), `"ranking"` (TOP 30), `"mensal"` (cadastros com compra, % conversão nos visitados) |

**Os tipos** (a soma de referência é `relatorios_nucleo.agregar_serie(serie, chave, ini, fim, uf=None)`; a da web, `web/app/intervalo.agregar`, com os mesmos argumentos; `uf=None` = BAP inteira, todas as linhas):

| `tipo` | Linha | Valor no intervalo `[ini, fim]` |
|---|---|---|
| `soma` | `[dia, uf, v]` | Σ `v` |
| `razao` | `[dia, uf, num, den]` | Σ `num` ÷ Σ `den` × `escala` (padrão 1); Σ `den` = 0 → `None`. Markup: `num` = venda − custo, `den` = custo, `escala` 100; desconto: `num` = desconto, `den` = valor de tabela; médias (jornada, TMA...): `num` = soma, `den` = quantidade |
| `distintos_positivos` | `[dia, uf, id, liquido]` | quantos `id` têm Σ `liquido` > 0 no intervalo (e no estado, com `uf`). **FT2:** cliente com líquido > 0 no intervalo, contado uma vez. Pedidos: o mesmo, por pedido (RN-GER-002, `pedidos_faturados_ate`: pedido devolvido por inteiro sai) |
| `distintos` | `[dia, uf, id]` | quantos `id` distintos (clientes visitados) |
| `divisao` | — | valor de `num` ÷ valor de `den`, os dois no mesmo intervalo e estado; `den` 0 ou `None` → `None` (ticket = faturamento ÷ positivação) |
| `por_du` | — | valor de `base` ÷ DU do intervalo (do grupo do indicador; §10.14.12); 0 DU → `None` |
| `sem_intervalo` | — | sempre `None` (no intervalo, o cartão sai da tela, §10.14.12) |

- **`id` é pseudônimo:** inteiro de 1 a 10.000.000, sorteado pelo robô **a cada pacote** (`secrets.SystemRandom`), um espaço para clientes e outro para pedidos. A tabela de volta fica só na memória do robô durante a rodada; nunca vai a disco, log, pacote ou recado. Nunca código do ERP, nome ou CNPJ (regra 6).
- **Estado:** a filial da nota (RN-GER-006), como no RRM; visitas e produtividade: o estado do supervisor (Farol de Visita), como no RRM. O total da BAP inteira usa todas as linhas, inclusive as de `""`.
- **Positivação no estado:** o `id` com Σ `liquido` > 0 nas linhas daquele estado (o mesmo critério da `uf_at["pos"]` do RRM).
- **Arredondamento:** valores com no máximo 2 casas decimais.
- **Limites (a web recusa a série inteira, `AVISO_SERIE_RECUSADA`):** até 60 indicadores; até 400.000 linhas somadas; dia fora de `[0, ate − de]`; índice de `ufs` fora; `id` fora de 1 a 10.000.000; texto em qualquer posição de `linhas`; `num`/`den`/`base` que não aponta para indicador da série; `NaN`/infinito (o `json.dumps` do robô já usa `allow_nan=False`).

#### 10.14.11 Os meses fechados: `historico_meses` e os faróis `vc_painel_mes_<AAAA>_<MM>`

Os **13 meses fechados** são o `mes_anterior` (M−1, §10.14.1, sem mudança de lugar) e M−2 a M−13, cada um num farol auxiliar. O `vc_painel` leva o índice:

```python
relatorios["vc_painel"]["historico_meses"] = [
    {"ano": 2026, "mes": 10, "rotulo": "OUT/2026", "du": 22, "fechado": True,
     "montado_em": "2026-11-27T06:41:00-04:00", "rid": None},             # M−1: está no mes_anterior
    {"ano": 2026, "mes": 9, "rotulo": "SET/2026", "du": 22, "fechado": True,
     "montado_em": "2026-11-02T06:45:00-04:00", "rid": "vc_painel_mes_2026_09"},
    # ... até M−13
]
```

| Chave do item | Regra |
|---|---|
| `ano`, `mes` | do mais novo (M−1) ao mais velho, sem repetição, todos antes do mês do pacote e no máximo 13. Mês que o robô não tem (cache ainda não feito, falha, corte) **não entra** |
| `rotulo` | `"<MMM>/<AAAA>"` (`relatorios_nucleo.MESES_CURTOS`) |
| `du` | os DU do mês pelo Planner, igual a `tempo.calendario["AAAA-MM"].du` (o selo "Fechado · 22 DU") |
| `fechado` | sempre `true` |
| `montado_em` | ISO com fuso de Manaus: a hora em que o robô montou aquele mês (a do cache), como o `mes_anterior.montado_em` |
| `rid` | `null` só no M−1 (o corpo é o `mes_anterior`); nos outros, `"vc_painel_mes_<AAAA>_<MM>"` |

**Corpo do farol `vc_painel_mes_<AAAA>_<MM>`:** o **mesmo corpo do `mes_anterior`** (§10.14.1: `ano`, `mes`, `fechado: true`, `rotulo`, `montado_em`, `abas`, `paineis`, `avisos`, `supervisores`, `por_supervisor`), com o `tempo` nos cartões (§10.14.8, `projecao: null`) e mais `"titulo": "Painel Executivo · <rotulo>"` (o `titulo` que todo farol tem no índice, §10.8.2). Montado pelo mesmo `montar("vc_painel", params={ANO, MÊS})` do PC, com os estados e os supervisores (os mesmos `selecionar_abas_web`, `selecionar_paineis_web`, `recortes_por_uf` e `_corpo_painel_web`).

- **A web confere:** o `rid` casa `^vc_painel_mes_(\d{4})_(\d{2})$`; `ano`/`mes` do corpo = os do `rid` = os do item do índice; `fechado: true`; `montado_em` no formato; sem `mes_anterior` nem `historico_meses` aninhados; `abas`/`paineis` pelas regras do `vc_painel`. Erro = o mês sai do seletor, com `AVISO_HISTORICO_RECUSADO`; os outros meses ficam.
- **Item do índice sem o farol no lote** (o robô o pôs no índice e o farol falhou, sem `manter`): a opção aparece desligada no seletor, com `AVISO_HISTORICO_INDISPONIVEL` no `title`.
- **Mês escolhido na tela** (simulação 04): só o realizado, "Fechado · N DU" (`du`), o anel real ÷ meta (`tempo.ating`), o comparativo do próprio corpo (meses fechados, `ate_du: null`) e o carimbo do `montado_em` com `AVISO_MES_ANTERIOR_HORA` no `title` (a mesma regra do `mes_anterior`, com o rótulo do mês). Supervisor e estado funcionam como no mês anterior (§10.14.2).
- **Número do Diretor:** o mês escolhido bate com o `vc_painel` do PC naquele mês (é o mesmo `montar`).

#### 10.14.12 O intervalo de datas na web: limites, DU e "per. ant."

**Limites (FT3).** `ini` e `fim` são datas (`dd/mm/aaaa` no formulário; nunca hora). A web recusa, mantém o período anterior na tela e mostra o aviso (§10.7.6), nesta ordem de conferência:
1. data inválida ou faltando: `AVISO_INTERVALO_DATA`;
2. `ini` > `fim`: `AVISO_INTERVALO_INVERTIDO`;
3. `fim` > `tempo.hoje` (**nunca depois de hoje**): `AVISO_INTERVALO_FUTURO`;
4. `fim` > `ini` + `intervalo.meses_max` meses − 1 dia (ex.: de 15/10/2025, no máximo até 14/10/2026): `AVISO_INTERVALO_LONGO`;
5. `ini` < `intervalo.de` (antes do histórico): `AVISO_HISTORICO_INDISPONIVEL`.
- Sem `vc_painel_serie` válido no lote, a opção "Intervalo de datas" aparece desligada, com `AVISO_HISTORICO_INDISPONIVEL` no `title`.
- **URL:** o período vai na query string só como datas e índices (`?periodo=intervalo&de=2026-10-15&ate=2026-11-27`; `?periodo=mes&m=2026-07`), nunca com nome (§10.14.4).

**DU do intervalo (RN-GER-007).** `du_intervalo(ini, fim, grupo)` = dias de seg a sex em `[ini, fim']` que não estão nos `feriados` do `tempo.calendario` do mês de cada dia; `fim'` = `fim` no grupo A e `min(fim, ate_b)` no grupo B (hoje fora). Dia de mês sem item no calendário: o intervalo é recusado com `AVISO_HISTORICO_INDISPONIVEL`. O selo "32 DU" da tela é o do grupo A. O grupo B mostra o `sufixo_periodo` do `ate_b` quando o intervalo inclui hoje (" · até 26/11").

**Cartões no intervalo** (simulação 05 e 07): o número principal é `agregar(serie, chave, ini, fim, uf)`; **sem anel, sem % e sem meta** (FT4) e sem projeção; as barras por estado mostram o realizado do estado, sem %. O comparativo é **um** item:

| Campo | Regra |
|---|---|
| rótulo | `"per. ant."` |
| período | os **N DU imediatamente antes** de `ini`, com N = `du_intervalo(ini, fim, grupo)` do indicador: `[ini_ant, ini − 1 dia]`, com `ini_ant` o maior dia tal que `du_intervalo(ini_ant, ini − 1, grupo)` = N |
| valor | `agregar(serie, chave, ini_ant, ini − 1, uf)` |
| var, tom | como no §10.14.8 (0% → cinza) |
| sem dado | `ini_ant` < `de` do indicador ou da série: "—", sem var |

- `sem_intervalo`: o cartão **sai da tela** no intervalo, e a aba mostra `AVISO_INTERVALO_SEM_INDICADORES` uma vez, na área de alertas (§10.7.6). Indicador que se soma mas não tem dado no início do intervalo (`de` do indicador): o cartão fica, com "—" e `AVISO_INTERVALO_SEM_INDICADOR` no `title` do número.
- **As 9 abas de painel** (Resumo, Faturamento, Volume, Visitas, Positivação, Itens, Markup, Preço, Inadimplência) são montadas por mês: no intervalo, cada uma mostra só `AVISO_INTERVALO_SO_RRM` (com o link para o mês do `fim`). As 3 abas RRM funcionam.
- **Supervisor no intervalo:** como no mês (§10.14.1), o RRM é da BAP inteira, com `AVISO_FILTRO_NAO_VALE`. **Estado no intervalo:** `uf` na soma.
- **Excel do intervalo** (§10.14.3, mesmo botão): a folha de cartões leva RÓTULO = `titulo`, VALOR = o texto do realizado, DETALHE = `"per. ant. <var> (<texto>)"`; uma folha "Por estado" com ESTADO e uma coluna por cartão (realizado). O cabeçalho diz o período `"15/10/2026 a 27/11/2026 (32 DU)"`, o filtro e o `gerado_em`. O nome do arquivo: `PAINEL_EXECUTIVO_<ABA>_<AAAA-MM-DD>_A_<AAAA-MM-DD>[_<UF>].xlsx`.
- **Excel do mês escolhido:** o do §10.14.3, com o corpo do mês e o `montado_em` dele no cabeçalho, e `<AAAA-MM>` do mês no nome do arquivo.

#### 10.14.13 Robô: montagem, cache, envio e cortes

- **`tempo` dos cartões e do topo:** vêm do `montar` (modulo-farois); o robô só passa adiante.
- **Série:** em **toda rodada** (o grupo A conta hoje), o `montar("vc_painel")` do mês atual devolve a série na chave interna `_serie_painel` (montada por `relatorios_nucleo.serie_painel(ctx, de, ate)`, uma vez, e reaproveitada no comparativo). O robô a **tira** do `vc_painel`, troca os códigos por pseudônimos (`pseudonimizar_serie`, função pura com a semente injetada no teste) e a manda como `vc_painel_serie`. O `_serie_painel` nunca vai dentro do `vc_painel` (§10.1, regra 2: chave com `_` é interna e nunca vai para a web).
- **Histórico (M−2 a M−13):**
  - cada mês é montado **uma vez** e guardado em `SISTEMA BAP/CACHE_WEB/painel_mes_<AAAA>_<MM>_<hash>.json` (o `<hash>` da pasta de dados e as regras de gravação inteira-ou-nada do §10.14.5), com a chave `(ano, mes, WEB_PAINEL_HIST_MARCA, versao_contrato, hash)`; **sem o dia** (mês fechado não muda; a NF lançada tarde no M−2 é a defasagem aceita, como no §10.14.5);
  - o M−1 continua refeito 1 vez por dia (`mes_anterior`, §10.14.5); na virada do mês, o cache do M−1 de ontem vira o do M−2, sem novo `montar`;
  - marca nova (`WEB_PAINEL_HIST_MARCA`, ex.: `"t0069-1"`) refaz todos os meses; **no máximo 1 mês do histórico novo por rodada** (≈ 5 min: 1 + 6 estados + ≈ 5 supervisores × 26 s), do mais novo ao mais velho, dentro da trava de 10 min do §10.14.5 (a trava passa a contar supervisores + mês anterior + histórico + série). O preenchimento inicial leva 12 rodadas;
  - mês sem cache ainda: fora do `historico_meses` (a web desliga a opção, §10.14.11).
- **Envio (formato 2):** cada mês e a série como farol à parte (§10.8.3). Mês cujo JSON não mudou desde o último lote aceito pode ir na lista `manter` (§10.8.4), desde que o `gerado_em` do lote de origem tenha até 26 h; por isso **a primeira rodada do dia manda todos**. O 404 (web que ainda não conhece o `rid`) tira só aquele farol (ADR 0003, §4.2), e o robô tira o mês do `historico_meses` do mesmo lote.
- **Formato 1:** a série e o histórico **não vão** (a web que só fala o formato 1 não os conhece); o `tempo` dos cartões e do topo vai. Sem a série, `tempo.intervalo` não vai; sem o histórico, `historico_meses` leva só o M−1 (se houver `mes_anterior`).
- **Tetos e cortes** (`_CORTES_FAROL_WEB`, cada farol auxiliar com o teto de 8 MB):
  - `vc_painel_serie` acima do teto: 1. os clientes visitados (`prod.<chave>` do tipo `distintos`) viram `sem_intervalo` com `"motivo": "tamanho"`; 2. a série sai, com `AVISO_SERIE_FORA` (`{motivo}` = `pacote grande`) nos `avisos` do `vc_painel`;
  - `vc_painel_mes_*` acima do teto: sai o `por_supervisor`/`supervisores` daquele mês (`AVISO_SUPERVISOR_FORA` nos `avisos` do mês); depois o mês sai (fora do índice, `AVISO_HISTORICO_FORA`);
  - nada disso entra no corte do `vc_painel` (§10.14.5), que continua igual.
- **Falha** num mês ou na série: só ele sai, com `AVISO_HISTORICO_FORA` / `AVISO_SERIE_FORA` (`{motivo}` = `falha` ou `tempo`), e o log diz só a contagem ("Histórico do Painel: 11 de 12 meses"), sem nome (§10.14.4).
- **Simulação** (`simular_pacote_farol`): monta a série e **um** mês do histórico, sem ler nem gravar cache, e registra os tamanhos.

#### 10.14.14 Validação na web (`web/app/pacotes.py`)

- `tempo` do topo e de cada cartão, `historico_meses`, `vc_painel_serie` e cada `vc_painel_mes_*`: **erro numa chave nova tira só aquela chave** (ou aquele mês, ou a série), com o aviso dela (§10.7.6), nunca o `vc_painel` (a regra do §10.14.2).
- `tempo` de cartão inválido (sem `realizado`; `projecao` em corpo fechado; `ating` fora de 0 a 1000; `comparativo` com mais de 3 itens ou `ate_data` fora do mês) = a web ignora o `tempo` **daquele corpo** (mês atual, mês anterior ou o mês do histórico) e o mostra como a T-0039, com `AVISO_TEMPO_RECUSADO` uma vez.
- `tempo` do topo inválido (falta `hoje`, `du` ou `calendario`; `calendario` com conta de DU que não bate): o seletor fica só com Mês atual e Mês anterior, com `AVISO_TEMPO_RECUSADO`.
- As proibições do §10.1 valem em qualquer nível. Nada de texto nas `linhas` da série.
- **`ACEITOS`:** a web passa a aceitar `vc_painel_serie` e os `rid` que casam `^vc_painel_mes_\d{4}_\d{2}$` (no `POST /api/pacote/<lote>/farol/<rid>` e no `manter` do `fechar`). Eles **não aparecem no menu** nem na página inicial; só o Painel Executivo os lê, e o perfil que vê o `vc_painel` (§10.14) é o único que os vê.

#### 10.14.15 Compatibilidade e ordem de publicação

| Web | Robô | O que acontece |
|---|---|---|
| antiga | antigo | como hoje |
| **nova** | antigo | o pacote antigo é válido: sem `tempo`, o cartão mostra o `valor` como hoje e o seletor só tem Mês atual e Mês anterior (T-0039); sem série, "Intervalo de datas" desligado; sem `historico_meses`, "Mês escolhido" só com o mês anterior |
| antiga | novo | a web antiga ignora chave de topo e chave de cartão que não conhece (§10.14.2); os faróis auxiliares levam 404 e o robô só os tira do lote (ADR 0003, §4.2). **Evitar**: o robô passa a ter 13 faróis recusados por rodada no log |
| **nova** | **novo** | tudo |

1. Este contrato e a ADR 0006.
2. **modulo-farois** (núcleo: `tempo` nos cartões e no topo, `serie_painel`, `agregar_serie`, `primeira_nota_do_mes`, calendário) e **engenheiro-dados** (marca nova, se a série pedir campo novo no bloco), juntos.
3. **Web antes do robô** (modulo-web): validação, seletor, cartões, intervalo, Excel. A simulação usa a fixture fictícia da série.
4. **Robô** (modulo-robo), pela rotina diária (ADR 0002).
5. **Testes** (testes), §10.14.16.

#### 10.14.16 Testes (nomes de exemplo)

- **Núcleo:** `test_RN_GER_007_tempo_realizado_e_projecao_grupo_a_conta_hoje`; `test_RN_GER_007_tempo_grupo_b_sem_hoje_com_periodo`; `test_RN_GER_007_comparativo_ate_o_mesmo_du`; `test_RN_GER_007_comparativo_mes_curto_usa_mes_inteiro`; `test_RN_GER_003_positivacao_no_intervalo_liquido_positivo_uma_vez` (FT2: comprou em out e devolveu em nov não conta no intervalo out–nov); `test_RN_GER_002_pedido_devolvido_por_inteiro_sai_do_intervalo`; `test_serie_mes_inteiro_bate_com_o_cartao_do_mes` (todos os meses fechados da série); `test_primeira_nota_do_mes_none_sem_nota`; `test_calendario_du_bate_com_o_planner`; `test_tempo_no_mes_fechado_sem_projecao`.
- **Robô:** `test_serie_sem_codigo_do_erp_nem_texto`; `test_pseudonimo_muda_a_cada_pacote`; `test_historico_um_mes_novo_por_rodada`; `test_historico_virada_do_mes_reaproveita_o_m1`; `test_historico_marca_nova_refaz`; `test_corte_serie_e_mes_do_historico`; `test_formato_1_sem_farois_auxiliares`; `test_log_historico_so_contagem`.
- **Web:** pacote antigo válido (sem `tempo`, sem série, sem histórico); `tempo` inválido sai só dele; os 5 avisos de recusa do intervalo, na ordem do §10.14.12; `du_intervalo` com feriado, fim de semana, virada de ano e grupo B com hoje; "per. ant." fora da série = "—"; dia 1º abre em Mês anterior só sem período escolhido; mês do histórico com `rid` diferente do `ano`/`mes` recusado; faróis auxiliares fora do menu; Excel do intervalo e do mês escolhido.
- **Paridade (testes):** `test_paridade_agregar_nucleo_e_web` (mesma fixture fictícia, 20 intervalos, os 7 tipos, com e sem `uf`); `test_paridade_formatos_nucleo_e_web` (cada `formato` em 10 valores).
- **Número do Diretor:** o mês escolhido bate com o `vc_painel` do PC no mesmo mês; o comparativo do mês atual bate com a `agregar_serie` do mês de comparação até o `ate_data`.

### 10.15 Farol de Metas: Parcial por e-mail (PDF de cada pessoa e envio pelo PC) e Exportar para o RH (T-0038, etapa 1)

Acrescentada em 30/11/2026 (T-0038). É um acréscimo compatível: três chaves opcionais no corpo do `vc_meta` (duas viram anexos, como no §10.8.2) e uma fila nova do robô. O `versao_contrato` continua 1. Desenho: `docs/desenho/T-0038.md`.
- **Regras:**
  - RN-GER-001: a meta RH só aparece no Exportar para o RH, no e-mail e na parcial de RV;
  - também valem a RN-GER-007, a RN-GER-011, a RN-GER-017 e a RN-GER-018;
  - regra 9 do `CLAUDE.md`: **nenhum e-mail sai do servidor**. O envio é do PC, pelo Outlook.
- **Decisões:**
  - 4 A (R-20261126-180314): no site, a meta RH aparece só no Exportar para o RH e na parcial, para admin e gerente;
  - correção de 30/11, 08h35: a parcial da meta é **um e-mail com o PDF de cada colaborador com e-mail cadastrado**, não uma imagem. Na v1 desta seção, de 30/11, a Parcial BAP ia em imagem no `vc_meta`. Isso **saiu**: o `vc_meta` não leva `parciais` e não entra no `PARCIAIS_WEB` nem no `PARCIAIS_RIDS`.
- **Os nomes das chaves abaixo são fixos** (robô e web implementam por eles).

#### 10.15.1 Anexo `pdfs_pessoas` no `vc_meta` (o PDF de cada pessoa, só admin e gerente)

```json
"pdfs_pessoas": {"rotulo": "Parcial NOV/26 · resultado até 29/11/2026",
                 "itens": [{"id": "p01", "rotulo": "Vendedor · FULANO S. · cód. 000123", "pdf": "JVBERi0xLjQK…"}]}
```

| Chave | Tipo | Regra |
|---|---|---|
| `rotulo` | `str`, de 1 a 80 caracteres | a competência e o `resultado_ate` |
| `itens` | lista, de 1 a **80** itens | na ordem do `rn.destinatarios_parcial` (gerente, supervisores, vendedores) |
| `itens[].id` | `str`, `^p\d{2}$`, único | `p01`, `p02`… pela ordem. **Nunca nome, código, e-mail ou documento** |
| `itens[].rotulo` | `str`, de 1 a 80 caracteres | cargo, nome curto (`rn._curto_pessoa`) e, para o vendedor, o código de 6 dígitos |
| `itens[].pdf` | `str` base64 (padrão, `validate=True`) | decodificado, começa com `%PDF`; até **2.000.000 caracteres base64** por item (`len(pdf)`; cerca de 1,5 MB de PDF) |

- **Tetos** (em caracteres base64, como o robô e o site medem):
  - até **12.000.000 caracteres base64** somados (`sum(len(i["pdf"]))`; cerca de 9 MB de PDF);
  - até 80 itens;
  - só essas chaves (`{"rotulo", "itens"}` e `{"id", "rotulo", "pdf"}`) e só no `vc_meta`.
- **Cabe no corpo do farol?** O `FAROL_CORPO_MAX` do site é 24 MiB = 25.165.824 bytes (o corpo descomprimido, farol + anexos).
  - Os anexos no pior caso: `pdfs_pessoas` 12.000.000 + `rh_export` 3.000.000 = 15.000.000 caracteres, mais menos de 20 KB de chaves e rótulos.
  - Sobram cerca de 10.145.000 bytes para o farol sem anexos. O `FAROL_JSON_MAX` do site (10 MiB = 10.485.760) **sozinho não garante**.
  - **O teto que garante é o do robô:** `WEB_FAROL_TETO_MB = 8` (8 MiB = 8.388.608 bytes, §10.8.7), medido no JSON do `vc_meta` sem anexos. Total no pior caso: cerca de 23,4 MB, com cerca de 1,7 MB de folga.
  - **Anexo acima do próprio teto:** sai só ele, com uma linha no log (o corte de anexos do §10.8.7).
  - No formato 2, cada anexo dentro do próprio teto e o farol sem anexos dentro dos 8 MiB do §10.8.7 garantem o `FAROL_CORPO_MAX` pela conta acima.
- **Ordem de corte do pacote acima do teto** (`bap_automation._cortar_pacote_web`, `WEB_PACOTE_TETO_MB`; decisão do gerente sênior de 30/11, com o formato 1 em cerca de 19,1 MB de 20):
  - **Como corta:** um passo de cada vez, medindo o pacote de novo depois de cada um; para no primeiro passo em que o pacote cabe.
  - **A ordem:**
    1. os extras do Painel da T-0039 (§10.14.5, "Corte", itens 1 a 3, com os avisos de lá);
    2. **(a)** sai o `pdfs_pessoas` (só log);
    3. **(b)** sai o `rh_export` (só log);
    4. **(c)** só então saem as parciais em imagem dos faróis, como hoje (`AVISO_PARCIAIS_FORA`);
    5. depois, os demais passos atuais (§10.7.8 e §10.8.7).
  - **Prioridade:** as parciais de Pedidos, Visita e Entregas e o envio por e-mail da Meta (`envio_parcial`, §10.15.3) ficam até o fim.
  - **Os logs** dos passos (a) e (b) não levam aviso no farol, nome nem número.
  - **Ajuste à §10.14.5 (só no formato 1):** a §10.14.5 põe o corte do Painel "depois do passo 0 (imagens das parciais)". Com esta ordem, ele passa a vir **antes** do (a), e as imagens das parciais saem só no (c).
    - Os itens e os avisos do corte do Painel não mudam.
    - No formato 2 (`_CORTES_FAROL_WEB["vc_painel"]`, farol a farol) nada muda.
  - Este item **substitui** o "passo 0 com os dois anexos juntos" do `e06c495`.
- **Rótulos:** valem para o `rotulo` e para cada `itens[].rotulo` as mesmas proibições do `rh_export`: nenhum `@` e nenhuma sequência de 8 dígitos ou mais depois de tirar `.`, `-`, espaço e parênteses. Sem CPF/CNPJ, e-mail ou telefone (regra 6).
- **No PC (robô):**
  - `ctx` com `params_farol_web("vc_meta", ano, mes)`;
  - `pessoas = rn.destinatarios_parcial(ctx)`, só quem tem e-mail cadastrado;
  - `itens = email_parcial.preparar(raiz, params, pessoas, pasta=<pasta temporária>)`: o PDF de cada um é o `item["anexo"]`, o mesmo arquivo que vai no e-mail;
  - o e-mail da pessoa **nunca entra no pacote** (só a memória do PC o usa);
  - a pasta temporária fica fora do repositório (`tempfile` + `pathlib`) e é apagada depois.
- **RN-GER-007:** na RV, hoje fica fora. O `exportar_rh(ctx, parcial=p)` já grava `resultado_ate` = ontem.
- **Na web:**
  - tira a chave do farol e grava `vc_meta.pdfs/<id>.pdf` (os bytes decodificados);
  - põe no índice `anexos.pdfs = {"rotulo": str, "itens": [{"id", "rotulo", "arquivo"}]}`;
  - o `_herdar` copia os arquivos junto. O dicionário do farol na memória não leva o anexo.
- **Inválido** (teto, `%PDF`, chave a mais, `id` ou rótulo fora da regra): a web **descarta só o anexo** (log sem conteúdo) e aceita o farol. O robô confere antes; acima do teto, a chave fica fora, com uma linha no log só com contagens.
- **Rotas,** só `admin` e `gerente`. Os outros perfis (analista, diretor, vendas e o farol liberado pela RN-GER-018) = 403. Sem anexo, ou `id` fora da lista, = 404.

| Rota | O que devolve |
|---|---|
| `GET /farol/vc_meta/pdfs` | a página "PDF de cada pessoa": a linha de informação do §10.15.3 e a lista com o rótulo e o link de linha "Baixar PDF". O tamanho de cada PDF vai só no `title` do link, não numa coluna. Tem também a barra do rodapé com "Baixar todos (.zip)" e "Enviar parcial" (§10.15.2) |
| `GET /farol/vc_meta/pdfs/{id}.pdf` | o PDF, `attachment; filename="parcial_<AAAAMM>_<id>.pdf"` |
| `GET /farol/vc_meta/pdfs.zip` | todos os PDFs num zip (`zipfile`, `ZIP_STORED`), `filename="parciais_<AAAAMM>_<AAAAMMDD_HHMM>.zip"`; dentro, `parcial_<AAAAMM>_<id>.pdf` |

- **Cabeçalhos:** `Cache-Control: no-store` e `X-Robots-Tag: noindex`.
- **Registro de acesso:** `(login, "vc_meta", "pdfs", "ver" | "baixar" | "zip")`, com o `id` e sem nome.

#### 10.15.2 Fila de envio da parcial (o site pede, o PC envia)

**O site não envia e-mail** (regra 9). Ele grava um pedido numa fila; o robô do PC puxa a fila e envia pelo Outlook, com o mesmo `email_parcial` do botão "Enviar Parcial via e-mail" do PC.

- **Botão "Enviar parcial":**
  - fica na barra fixa do rodapé do Farol de Metas e na página `/farol/vc_meta/pdfs` (regra 12), só para `admin` e `gerente`;
  - **depende da chave `envio_parcial`, não do anexo:** o botão aparece e o POST é aceito quando o `vc_meta` do lote vigente tem a chave `envio_parcial` (§10.15.3). Sem a chave (robô antigo ou chave inválida), o botão fica escondido e o POST responde 409. O anexo `pdfs_pessoas` não conta para isso;
  - `POST /farol/vc_meta/envio` (sessão + CSRF, como as edições), com confirmação na tela:
    - com o anexo `pdfs_pessoas`: "Enviar a parcial de <mês> para N pessoas com e-mail cadastrado?";
    - sem o anexo (cortado ou ausente): "Enviar a parcial de <mês> para cada colaborador com e-mail cadastrado?". O "PDF de cada pessoa" (botão e página) só aparece com o anexo;
  - **não duplica:** com um pedido do mesmo `mes` ainda sem confirmação do robô, a web responde 409 e a tela mostra o aviso único "Envio pedido; aguardando o PC." (o mesmo depois de um pedido aceito);
  - depois de confirmado, um pedido novo do mesmo mês é aceito (reenvio consciente).
- **Registro na fila** (arquivo só de acréscimo, no padrão da `edicoes.Fila`):

```json
{"id": "8f2c4b1e9a0d4c7f", "seq": 12, "tipo": "envio_parcial_meta", "login": "admin1",
 "quando": "2026-11-30T09:10:00-04:00", "mes": "2026-11"}
```

| Chave | Regra |
|---|---|
| `id` | `str`, `^[0-9a-f]{16,32}$`, gerado pela web (`secrets.token_hex`). É a chave de idempotência |
| `seq` | `int` crescente, como nas edições |
| `tipo` | `"envio_parcial_meta"` (o único na v1; outro tipo = o robô confirma `erro` com motivo "tipo desconhecido") |
| `login` | o login de quem pediu (não é dado de cliente nem de vendedor) |
| `quando` | ISO 8601 com o fuso de Manaus |
| `mes` | `"AAAA-MM"`, o mês do pacote vigente quando o pedido foi feito |

- **API do robô** (mesma autenticação do `/api/edicoes`: `Authorization: Bearer <BAP_WEB_TOKEN>`, `sem_token`; isenta do fuso, em `ISENTAS_FUSO`):
  - `GET /api/envios?desde=<seq>` → `{"epoca", "linhas": [registro + "status"], "ate_seq", "mais"}`, a mesma forma do `GET /api/edicoes`;
  - `POST /api/envios/confirmar` com `{"epoca", "resultados": [{"seq", "status": "aplicada" | "erro", "motivo"?, "resultado"?}]}`, as mesmas respostas do `/api/edicoes/confirmar` (400, 409 `epoca`);
  - `resultado` (opcional) = `{"status", "enviados", "sem_email", "falhas", "feito_em"}`, com o mesmo significado da §10.15.3.
- **Robô:**
  - `sincronizar_envios_web(raiz, base, token, sessao=None, log=None)`, montado sobre o `puxar_fila_web` (rota `/api/envios`, estado próprio em `SISTEMA BAP`);
  - roda **antes** de montar o pacote, para o `envio_parcial` do mesmo lote já trazer o resultado;
  - nunca levanta.
- **Idempotência pelo `id`:**
  - o robô grava o `id` no estado local **antes** de enviar (`em_andamento`) e, depois, o resultado;
  - `id` já feito = só reconfirma, sem reenviar;
  - `id` achado `em_andamento` (rodada interrompida) **não é reenviado**: confirma `erro`, motivo "interrompido; confira no Outlook" e status `falha`.
- **O envio:**
  - `pessoas = rn.destinatarios_parcial(ctx)` do `mes` do pedido;
  - `itens = email_parcial.preparar(...)`;
  - `email_parcial.enviar(itens, revisar=False, so_outlook=True)` (PR #247), **chamado uma vez**.
- **Sem janela no robô:**
  - com `so_outlook=True`, o teste do Outlook clássico é feito **só dentro do `enviar`**; o robô não chama o `_outlook_pronto` antes;
  - os planos B (MAPI, navegador e `.eml`) não rodam, porque abrem janelas para alguém clicar;
  - sem Outlook: status `sem_outlook`, confirmado como `erro`.
- **Log:** só contagens (`Envios web: 1 pedido, 27 enviados, 2 sem e-mail, 0 falhas`). Sem nome, e-mail ou valor.

#### 10.15.3 Chave `envio_parcial` no `vc_meta` (o último envio, para a tela)

```json
"envio_parcial": {"ultimo": {"id": "8f2c4b1e9a0d4c7f", "pedido_em": "2026-11-30T09:10:00-04:00", "login_pediu": "admin1",
                             "feito_em": "2026-11-30T09:31:05-04:00", "status": "enviado",
                             "enviados": 27, "sem_email": 2, "falhas": 0}}
```

| Chave | Regra |
|---|---|
| `ultimo` | o último pedido que o robô começou (qualquer mês), ou `null` quando nunca houve envio |
| `id`, `pedido_em`, `login_pediu` | copiados do registro da fila (`id`, `quando`, `login`) |
| `feito_em` | ISO 8601 de Manaus, quando o robô terminou; `null` com `em_andamento` |
| `status` | `"em_andamento"` (o robô gravou o `id` e ainda não terminou; as contagens vão em 0), `"enviado"` (todos), `"parcial"` (algum na lista de erros do `enviar`), `"falha"` (nenhum enviado, ou interrompido) ou `"sem_outlook"`. A web aceita os cinco; outro valor = ignora a chave |
| `enviados`, `sem_email`, `falhas` | `int` ≥ 0: os enviados pelo Outlook, os destinatários sem e-mail cadastrado e os erros |

- **Sempre presente:** o robô novo manda a chave **em todo** `vc_meta`, com `{"ultimo": null}` quando nunca houve envio, e ela **nunca é cortada** (nem no teto do farol nem no do pacote). A presença dela no lote vigente é o que liga o "Enviar parcial" (§10.15.2).
- Sem nome, e-mail ou lista de pessoas.
- **Linha de informação (uma só):** `Parcial de <mês> · último envio <dd/mm hhhmm> · N enviados · N sem e-mail[ · N falhas]`.
  - As falhas são omitidas quando são zero. Exemplo: "Parcial de NOV/26 · último envio 30/11 09h31 · 27 enviados · 2 sem e-mail".
  - Com `ultimo: null`, a linha é só "Parcial de <mês>".
  - Com um pedido em espera, vale o aviso único "Envio pedido; aguardando o PC." (§10.15.2).
- **Quem vê:** só admin e gerente. A linha aparece na confirmação do "Enviar parcial" e, com o anexo, na página `/farol/vc_meta/pdfs`.
- **Inválida:** a web ignora a chave e aceita o farol. Sem a chave válida, o botão fica escondido e o POST responde 409.

#### 10.15.4 Anexo `rh_export` no `vc_meta` (o Exportar para o RH, só admin e gerente)

```json
"rh_export": {"rotulo": "Competência NOV/26 · resultado até 29/11/2026", "xlsx": "UEsDBBQABgAIAAAAIQ…"}
```

| Chave | Tipo | Regra |
|---|---|---|
| `rotulo` | `str`, de 1 a 80 caracteres | a competência e o período (`rotulo_mes(competencia)` e o `resultado_ate` do `exportar_rh`). Sem CPF/CNPJ, e-mail ou telefone: nenhum `@` e nenhuma sequência de 8 dígitos ou mais, depois de tirar `.`, `-`, espaço e parênteses |
| `xlsx` | `str` base64 (padrão, `validate=True`) | os bytes do `.xlsx` do PC; decodificado, começa com `PK\x03\x04`. Até `MAX_XLSX_B64` = **3.000.000** caracteres |

- **Forma:** só essas duas chaves (`set(rh_export) == {"rotulo", "xlsx"}`) e só no `vc_meta`.
- **No PC (robô):**
  - `ctx = rn.Contexto(raiz, hoje, None, params_farol_web("vc_meta", ano, mes))`, a competência do mês do pacote;
  - `rel = rn.exportar_rh(ctx)` e `rel["area"] = rn.VEN`;
  - `bap_visual._exportar_excel_rv(rel, <arquivo temporário>)`: o mesmo `.xlsx` do botão do PC (`_BaseRelatorio.exportar_rh("xlsx")`), com a aba "REMUNERAÇÃO VARIÁVEL", o COMPLEMENTO para o RH preencher e o TOTAL A PAGAR por fórmula;
  - o arquivo temporário fica fora do repositório (`tempfile` + `pathlib`) e é apagado depois.
- **RN-GER-007:** na RV, hoje fica fora. O `exportar_rh` já grava `resultado_ate` = ontem, e o `rotulo` mostra esse dia.
- **Na web:**
  - tira a chave do farol (como o `correcao` do §10.11.4) e grava `vc_meta.rh.xlsx` (os bytes decodificados);
  - põe `anexos.rh = "vc_meta.rh.xlsx"` e `anexos.rh_rotulo = <rotulo>` no índice;
  - o `_herdar` copia o anexo junto. O dicionário do farol na memória não leva o anexo.
- **Rota:** `GET /farol/vc_meta/rh.xlsx`, só `admin` e `gerente`.
  - Os outros perfis (analista, diretor, vendas e o farol liberado pela RN-GER-018) = 403. Sem anexo = 404.
  - Cabeçalhos: `Content-Type` do xlsx; `Content-Disposition: attachment; filename="resultado_rh_<AAAAMM>_<AAAAMMDD_HHMM>.xlsx"`; `Cache-Control: no-store`; `X-Robots-Tag: noindex`.
  - Registro de acesso `(login, "vc_meta", "rh", "baixar")`, sem nome de vendedor.
- **Botão:** "Exportar para o RH" na barra fixa do rodapé do Farol de Metas (regra 12), só para admin e gerente. Para os outros perfis, e sem anexo no lote, o botão não aparece.
- **Nunca derruba o pacote:**
  - o robô confere o teto e a forma antes de mandar. Acima do teto, ou com erro na montagem ou no Excel, a chave fica fora e o robô grava uma linha no log (`Pacote web: Exportar para o RH fora (<motivo curto>).`, sem nome nem número);
  - se mesmo assim chegar um `rh_export` inválido, a web **descarta só o anexo** (log sem conteúdo) e aceita o farol.
- **Fora do site, sempre:** a meta RH e a RV não entram no farol `vc_meta` em si (a aba "Acomp. RH" fica fora), nem na porta de leitura (§10.12, RN-GER-020), nem no Excel/PDF por aba (`/farol/{rid}/exportar`).

#### 10.15.5 Ordem de publicação

1. Este contrato.
2. **Web antes** (modulo-web):
   - os anexos `pdfs_pessoas` e `rh_export`, com a validação "inválido = descarta só o anexo";
   - a chave `envio_parcial`;
   - as rotas do §10.15.1 e do §10.15.4;
   - a fila `/api/envios` e o `POST /farol/vc_meta/envio`;
   - os botões.

   A web antiga recusa as chaves novas no `vc_meta`.
3. **Robô depois** (modulo-robo): o `pdfs_pessoas`, o `rh_export`, o `envio_parcial` e o `sincronizar_envios_web` antes do pacote. Chega ao PC pela rotina diária (ADR 0002, limite 3). Sem a fila na web (404), o robô segue calado (`mudo_404=True`).
4. **Testes:**
   - `test_RN_GER_001_pdfs_pessoas_so_admin_gerente`;
   - `test_RN_GER_001_rh_export_so_admin_gerente`;
   - `test_RN_GER_007_parcial_e_rh_resultado_ate_ontem`;
   - `test_envio_parcial_idempotente_pelo_id` (inclui o `em_andamento` não reenviado);
   - `test_envio_parcial_409_pendente_mesmo_mes`;
   - `test_envio_parcial_sem_outlook_nao_abre_janela`;
   - `test_corte_pacote_ordem_pdfs_rh_parciais` (um passo por vez, para quando cabe; o `envio_parcial` nunca sai);
   - `test_enviar_parcial_depende_da_chave_envio_parcial` (sem a chave: botão escondido e 409; sem `pdfs_pessoas`: botão presente e o texto "para cada colaborador com e-mail cadastrado");
   - a validação: `%PDF`, `PK`, tetos, `id` `pNN` e rótulo sem documento.

#### 10.15.6 Etapa 2: PDFs sanitizados de Inadimplência e Rota, Exportar RH no Painel Executivo e adaptador HTTP opcional (T-0038 Etapa 2, ADR 0007)

Acrescentada em 06/12/2026 (T-0038 Etapa 2). **Acréscimo compatível: `versao_contrato` continua 1 e `bap_dados.VERSAO` fica em 27.**

1. **Exportar para o RH (`rh_export`) a partir do Painel Executivo:**
   - Reaproveita o mesmo anexo `rh_export` do `vc_meta` (ou anexo próprio `rh_export` no `vc_painel`, com o mesmo formato `{"rotulo", "xlsx"}` do §10.15.4 e assinatura `PK\x03\x04`).
   - Rota dedicada `GET /painel/rh.xlsx` (ou atalho na barra fixa do rodapé do Painel Executivo apontando para `/painel/rh.xlsx`, com fallback para o anexo de `vc_meta` quando o `vc_painel` não trouxer o próprio): **mesma trava RN-GER-001 — somente `admin` e `gerente` (`403` para `analista`, `diretor`, `vendas`, `pos_venda`, `pre_venda`, `trade` e farol liberado)**.
   - Cabeçalhos obrigatórios: `Cache-Control: no-store`, `X-Robots-Tag: noindex`.
2. **Anexo `pdfs_pessoas` sanitizado em `pl_inadimplencia` (Inadimplência) e `vc_planner` (Rota da semana):**
   - Usa exatamente a mesma forma e tetos do §10.15.1 (`{"rotulo": str, "itens": [{"id": "pNN", "rotulo": str, "pdf": base64}]}`), validando `%PDF`, `id` `^p\d{2}$` e rótulo livre de documento/e-mail/telefone (`RN-GER-011`). Inválido = descarta somente o anexo e aceita o farol.
   - **Inadimplência (`pl_inadimplencia`):** gerado no PC por `email_inadimplencia.preparar(..., para_web=True)` (ou `preparar_para_web`), removendo completamente a coluna **`TELEFONE`** das tabelas e do resumo (RN-GER-011, RN-GER-017). Perfis autorizados ao download (`/farol/pl_inadimplencia/pdfs`, `/farol/pl_inadimplencia/pdfs/{id}.pdf`, `/farol/pl_inadimplencia/pdfs.zip`): os mesmos de `cobranca.VE_TABELAS` (`admin`, `gerente`, `analista`, `pos_venda`); demais perfis recebem `403`.
   - **Rota da semana (`vc_planner`):** gerado no PC por `email_rota.preparar(..., para_web=True)` (ou `preparar_para_web`), removendo completamente **`TELEFONE` (`CONTATO (TELEFONE)`), `ENDEREÇO`, `Nº` (`NÚMERO`) e links do Google Maps** (`docs/desenho/T-0038.md` §6, P1 A). Perfis autorizados ao download (`/farol/vc_planner/pdfs`, `/farol/vc_planner/pdfs/{id}.pdf`, `/farol/vc_planner/pdfs.zip`): os mesmos de `tabelas.VE_TABELAS["vc_planner"]` (`admin`, `gerente`, `analista`, `vendas`); demais perfis recebem `403`.
3. **Entrega opcional via provedor HTTP externo (ADR 0007):**
   - Ativada **somente** quando as variáveis `BAP_EMAIL_API_URL` (HTTPS), `BAP_EMAIL_API_KEY` e `BAP_EMAIL_REMETENTE` estiverem preenchidas no ambiente.
   - Sem elas (ou diante de erro HTTP/rede no provedor), o pedido cai automaticamente na fila `/api/envios` do robô (Outlook no PC).
   - Nunca abre conexão SMTP nem chama Microsoft Graph (regra 9); nunca grava e-mail em log, HTML, índice ou fixture (regra 6).

### 10.16 Troca de loja de coleta pela web (T-0040)

Acrescentada em 06/12/2026 (T-0040). **Acréscimo compatível: `versao_contrato` continua 1.**

1. **Quem usa:** exclusivamente `admin` na tela `/dados-robo` (seção "Loja de coleta" e barra fixa de rodapé). Qualquer outro perfil recebe `403` no `POST /dados-robo/loja-coleta` e não vê o formulário.
2. **Pedido da web (`POST /dados-robo/loja-coleta`):**
   - Valida a loja escolhida contra lista branca (ex.: `MANAUS`, `BOA VISTA`, `BELÉM`, `SANTARÉM`, `SÃO LUÍS`, `CUIABÁ`, ou código/loja configurada, sanitizado sem caracteres de controle nem PII) e opcionalmente `motivo` curto (até 120 caracteres, sem PII pela RN-GER-011).
   - Grava registro em fila só de acréscimo (`<BAP_WEB_DADOS>/edicoes/LOJA_COLETA_WEB.jsonl`) com `id`, `seq`, `login`, `quando` (Manaus UTC−4), `loja`, `motivo`, `status: "pendente"`.
3. **API do robô (`Authorization: Bearer <BAP_WEB_TOKEN>`, isenta de fuso em `ISENTAS_FUSO`):**
   - `GET /api/robo/loja-coleta?desde=<seq>` → `{"epoca", "linhas": [...], "ate_seq", "mais"}`
   - `POST /api/robo/loja-coleta/confirmar` → `{"epoca", "resultados": [{"seq", "status": "aplicada" | "erro", "motivo"?, "loja_anterior"?}]}`
4. **Gravação no PC (`modulo-robo`):**
   - Antes de alterar o arquivo de configuração local de coleta no PC, cria cópia diária byte a byte em `RELATORIOS/_EDICOES_WEB/ANTES/<AAAA-MM-DD>_<arquivo>` (se falhar em disco, não grava e mantém pendente).
   - Aplica de forma idempotente pelo `id`, registra em `APLICADAS_WEB_<maquina>.jsonl` (incluindo `antes`) e confirma na API sem PII no log.

### 10.17 Cadastros do Analista na web — leitura e edição (T-0041 e T-0042, ADR 0005)

Acrescentada em 06/12/2026 (T-0041 e T-0042). **Acréscimo compatível: `versao_contrato` continua 1 e `bap_dados.VERSAO` fica em 27.**

1. **Escopo (6 seções):**
   - `planner`: calendário, feriados e parâmetros do Planner;
   - `metas_rv`: parâmetros de Metas e Remuneração Variável (sem PII nem valores individuais de folha);
   - `kits`: regras e composição de Kits/Campanhas de itens;
   - `meta_saldo`: parâmetros de Meta de saldo/estoque;
   - `transportadoras`: tabela de transportadoras, UFs/cidades atendidas, percentuais e frete mínimo (`transportadoras_config.json`, sem telefone/CPF/CNPJ/e-mail);
   - `rotina_ddr`: parâmetros de cadência e regras operacionais da rotina DDR.
2. **Pacote (`cadastros_analista`):**
   - Enviado pelo robô como farol auxiliar `cadastros_analista` (fora dos faróis de vendas; aceito em `pacotes.ACEITOS`) ou bloco opcional estruturado com `alterado_em`, `alterado_por` e `secoes: [{"secao", "rotulo", "arquivo", "sha", "itens" | "valor", "resumo"}]`.
   - Passa por sanitização anti-PII (`RN-GER-011`) tanto no robô quanto na web: nenhum CPF/CNPJ, telefone ou e-mail entra no pacote ou na tela.
   - `sha` = 16 dígitos hexadecimais do SHA-256 de `json.dumps(valor, sort_keys=True, ensure_ascii=False)` (mesma garantia de concorrência da ADR 0005).
3. **Perfis e rotas na web (`/cadastros-analista`):**
   - **Leitura (`T-0041`, `GET /cadastros-analista`):** `admin`, `gerente`, `diretor` e `analista`. Perfis `vendas`, `pos_venda`, `pre_venda` e `trade` recebem `403`.
   - **Edição (`T-0042`, `POST /cadastros-analista/{secao}`):** exclusivamente `admin` (`403` para `gerente`, `diretor`, `analista` e demais perfis).
   - Interface segue a Regra 12 (MENOS É MAIS, 6 abas na largura útil, barra única de botões juntos no rodapé fixo `.bc3-rodape`).
4. **Fila segura ADR 0005 e gravação em 7 passos pelo robô:**
   - Cada edição valida tamanho (até 64 KB), JSON estruturado e ausência de PII (`RN-GER-011`), e entra na fila só de acréscimo `<BAP_WEB_DADOS>/edicoes/CADASTROS_ANALISTA_WEB.jsonl` contendo `id`, `seq`, `secao`, `sha_base`, `antes`, `depois`, `login`, `quando`.
   - API do robô (`Authorization: Bearer <BAP_WEB_TOKEN>`, isenta de fuso em `ISENTAS_FUSO`):
     - `GET /api/robo/cadastros-analista?desde=<seq>`
     - `POST /api/robo/cadastros-analista/confirmar`
   - **7 passos no robô (`bap_automation.py`):**
     1. confere idempotência pelo `id` e seção na lista branca;
     2. lê o arquivo atual no PC e confere que o `sha` atual ainda bate com `sha_base` (conflito = recusa sem sobrescrever);
     3. valida schema/regras da seção e ausência de PII;
     4. cria cópia de segurança diária byte a byte em `RELATORIOS/_EDICOES_WEB/ANTES/<AAAA-MM-DD>_<arquivo>` (falha de disco = aborta sem gravar);
     5. grava o arquivo atualizado de forma atômica (arquivo temporário na mesma pasta + `os.replace`);
     6. registra o `antes` e o resultado no diário só de acréscimo `RELATORIOS/_EDICOES_WEB/APLICADAS_WEB_<maquina>.jsonl`;
     7. confirma o resultado em `POST /api/robo/cadastros-analista/confirmar` (logs somente com contagens e nome da seção, zero PII).

## 11. Parte ação: os callables e a web v1

Regras gerais:
- **Nenhum callable vai ao navegador.** O servidor guarda o `rel` montado (com os callables) num cache em memória por `(rid, params_usados, pacote)`, e as rotas de ação usam esse `rel` (ou montam de novo, com o mesmo `raiz`, `hoje` e `params`).
- **O filtro roda no servidor.** O navegador manda o estado do filtro (`filtros`, recorte, busca) e recebe as linhas visíveis, o total e os cartões já calculados. Assim, um código só decide o que é "linha visível", e o número da web é o mesmo do Tkinter.
- Para isso, a regra de filtro da tela (`bap_relatorios.Vista._filtradas`, `bap_relatorios.py:2651`: filtros, recorte, busca, TOP N) precisa virar **função pura no núcleo**, usada pela tela e pela web, com teste que compare as duas. Pedido ao modulo-farois na T-0006.
- [SUPOSIÇÃO] As rotas citadas abaixo (`/r/<rid>/...`) são nomes de exemplo. Quem fixa os nomes é o desenho da onda 1 (modulo-web).

| Callable | Assinatura e retorno | Web v1 |
|---|---|---|
| `detalhe_pedido` | §11.1 | **rota no servidor** |
| `kpis_de` | `(linhas_visiveis: list[list[Celula]]) -> list[Kpi]` | **recálculo no servidor** (§11.2) |
| `total_de` | `(linhas_visiveis) -> list[Celula] \| None` | **recálculo no servidor** (§11.3) |
| `recortes[][1]` (função) | `(linha: list[Celula]) -> bool` | **recálculo no servidor** (§11.4) |
| `ordem_exportar` | `(linha) -> chave de ordenação` (`sort(key=...)`, `bap_relatorios.py:1067-1070`) | fora da v1 (a v1 não exporta Excel) |
| `edicao.ao_mudar`, `campos[].opcoes_de`, `campos[].so_se` | callables da tela de edição (ex.: `so_se(linha) -> bool`, `:12542`) | fora da v1: a web não grava (§3.4). O serializador tira a chave `edicao` inteira |
| `garantia.dados`, `.produto`, `.cliente_base` | `dados_da_garantia(ticket)` (`:7444`), `produto(cod)` (`:7464`), `cliente_base(cod)` (`:7302`) | fora da v1 (a tela do ticket grava) |
| `exportar_protheus`, `exportar_base_protheus` | `montar(t=None, linhas=None)` (`:5233`, `:5046`) | fora da v1 (gera arquivo) |
| `exportar_sem_coordenada`, `exportar_correcao` | `(destino, chaves=None)` (`:16078`, `:16082`) | fora da v1 (grava Excel) |
| `exportar_correcao_json` | `(chaves=None)` (`:16084`) | fora da v1 |
| `importar_preenchidos` | `(arquivo)` (`:16080`) | fora da v1 (lê arquivo enviado e grava) |

### 11.1 `detalhe_pedido` (o "Ver pedido")

- **No dicionário:** `rel["detalhe_pedido"](tabela, linha)`. Ele lê os índices de `tabela["detalhe"]` (`{"filial", "pedido", "nf"}`, §3.1) e chama `relatorios_nucleo.detalhe_pedido(ctx, filial, pedido, nf)` (`:1020`), com o `ctx` do `montar` (`:19164-19172`). Índice `None` ou fora da linha = `""`.
- **Na web:** rota no servidor (ex.: `/r/<rid>/detalhe?filial=&pedido=&nf=`). O navegador manda os **valores** das três células, tirados da linha pelos índices de `tabela.detalhe`. O servidor chama `detalhe_pedido(ctx, filial, pedido, nf)` direto, com o `ctx` do mesmo pacote e do mesmo `hoje`. Só a tabela com `detalhe` diferente de `None` mostra o botão.
- **Retorno:** `None` quando não acha (a tela mostra "Pedido não encontrado na TABELA_BAP.", `bap_relatorios.py:2838-2842`; a web faz o mesmo). Senão, um dict (`:1157-1160`):

| Chave | Tipo |
|---|---|
| `titulo` | `str`: `"Pedido <nº>"` ou `"Devolução NF <nº>"` |
| `subtitulo` | `str`: `"<filial> · <cliente>"` (**dado pessoal**) |
| `campos` | `list[(rotulo, valor)]`, os dois `str`: Cliente, Cidade, Vendedor, Supervisor, Filial, datas, nota, prazo, situação e os opcionais (Pedido Máxima, Dias úteis até faturar, Observação). **Dado pessoal** |
| `kpis` | `list[Kpi]` (§4): Itens, Total tabela, Total venda, Desconto comercial, Saldo 15% e, às vezes, Saldo do frete |
| `colunas` | `list[Coluna]` (§3.2), 12 colunas; SITUAÇÃO e NF ficam `oculta` quando não mudam entre os itens |
| `linhas` | `list[list[Celula]]`, um item por linha |
| `tons` | `list[str]`, um por linha (§3.3) |
| `total` | `list[Celula]` |
| `autorizacao` | `{"chave", "codigo", "por", "precisa": bool, "grave": bool, "aviso": str} \| None` |

- **Web v1:** só mostra. A gravação da autorização (`autorizacao`) fica fora da v1 (§3.4).

```python
{"titulo": "Pedido 123456", "subtitulo": "MANAUS · CLIENTE FICTÍCIO",
 "campos": [("Filial", "MANAUS"), ("Prazo de pagamento", "28 DIAS")],
 "kpis": [{"rotulo": "Itens", "valor": "3", "cor": "neutro",
           "detalhe": "12 unidades"}],
 "colunas": [...], "linhas": [...], "tons": ["", "", "alerta"],
 "total": ["TOTAL", "", "3 itens", "", 12, None, None, 14.2, ...],
 "autorizacao": None}
```

### 11.2 `kpis_de`: os cartões seguem o filtro

- **Na tela** (`bap_relatorios.kpis_atuais`, `bap_relatorios.py:705-718`), os cartões de cima saem, nesta ordem:
  1. aba de painel com `kpis` próprios (`paineis[i].kpis`, `:289-290`): esses;
  2. aba de tabela com `kpis_de`: `kpis_de(linhas visíveis)`, **mesmo sem filtro nenhum**;
  3. se não, ou se `kpis_de` der erro: `rel["kpis"]`.
- **Na web:** a mesma ordem, no servidor. Ao abrir a aba e a cada mudança de filtro, o servidor chama `kpis_de` com as linhas visíveis e devolve os `Kpi` prontos. **A web não mostra `rel["kpis"]` numa aba que tem `kpis_de`**: o número divergiria do Tkinter.
- No Excel/PDF a tela grava `kpis_visiveis` com o mesmo cálculo (`bap_relatorios.py:1074-1076`). Exportação fica fora da v1.

### 11.3 `total_de` e `totais_por`: o total segue o filtro

- **Na tela** (`Vista.total_de`, `bap_relatorios.py:2700-2721`):
  1. com `total_de`: `total_de(linhas visíveis)`; erro = sem total;
  2. sem `total_de` e com o número de linhas visíveis **igual** ao da tabela (`len(linhas) == len(tabela["linhas"])`, `bap_relatorios.py:2709`): `tabela["total"]`. A conta é só de tamanho, não de "sem filtro": um filtro que não tira nenhuma linha também mostra o `total`;
  3. sem `total_de` e com menos linhas visíveis: o `totais_por` só quando todas as linhas visíveis têm o mesmo valor na coluna e são **todas** as linhas desse valor; senão, sem total.
- **Na web:** a mesma regra, no servidor (o `totais_por` é serializável, mas a regra fica junto da do filtro, num lugar só). Com filtro e sem `total_de`, a web **não** mostra o `total` da tabela inteira.

### 11.4 `recortes`

- **Na tela** (`Vista._filtradas`, `bap_relatorios.py:2651-2698`): o recorte é uma caixa com os rótulos (some na tabela `enxuta`, `bap_relatorios.py:2442-2444`). O recorte por função tira a linha que dá `False`, junto com os filtros e a busca. O recorte `{"top", "coluna", "so_positivo"?}` vem depois, nesta ordem (`bap_relatorios.py:2686-2691`): com `so_positivo`, fica só com valor > 0 na coluna; depois ordena pela coluna (maior primeiro) e corta em `top`.
- **Na web:** o navegador recebe só a lista de rótulos (`[rotulo, ...]`) e manda o rótulo escolhido. O servidor aplica os dois tipos. O de `top` é serializável, mas segue o mesmo caminho, para a ordem e o corte serem os da tela.
- O recorte entra no `kpis_de` e no `total_de` (§11.2 e §11.3), porque eles recebem as linhas visíveis já recortadas.
