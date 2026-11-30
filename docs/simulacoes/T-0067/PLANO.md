# T-0067 — Plano de implementação (aprovado: PL1, PL2 e PL3, 30/11/2026 ~16h30)

O que vale:
- **Aba 2** = V3 (`v3_1_aba2_vendedor_1366.png`, protótipo `prototipo/v3.py`, função `aba2`).
- **Aba 3** = V4 (`v4_1`, `v4_2`, `v4_3`, protótipo `prototipo/v4.py`, funções `aba3` e `janela_bairro`).
- **PL2:** a aba 2 fica sem as colunas ZONAS e SEGMENTOS.
- **PL3:** o "Replicar equipe do mês anterior" fica no "Mais ▾" da aba 2.

**Regra nova: RN-ROT-004** (em `docs/produto/03-regras.md`).
- A zona, os vendedores dela e os segmentos de cada um se cadastram na aba 3.
- Numa zona, cada segmento tem um vendedor só. Vendedor sem segmento atende todos os segmentos que ninguém mais pegou ali, e só um vendedor da zona pode ficar assim.
- O supervisor da zona vem da equipe (o "responde a" dos vendedores dela). Só a zona sem vendedor de nenhuma equipe recebe supervisor escolhido à mão, e cada zona tem um supervisor só.
- O formato não muda: `zona.atendimento = [{vendedor, segmentos}]` e `pessoa.zonas_supervisor`. A rota, a meta e o `bap_dados` continuam iguais.

## 1. `planner_nucleo.py` (modulo-rota): funções puras novas, sem mudar formato
Todas recebem e devolvem dados simples. Nenhuma faz I/O.

```python
def segmentos_livres_na_zona(z: dict, cod: str) -> list:
    """Os segmentos (na ordem de SEGMENTOS) que nenhum OUTRO vendedor da zona
    tem. Se outro vendedor da zona esta com TODOS (lista vazia), devolve []."""

def conflitos_do_atendimento(atendimento: list) -> list:
    """Lista de mensagens (vazia = pode gravar) para um atendimento
    [{vendedor, segmentos}] de UMA zona: o mesmo segmento com dois
    vendedores; dois vendedores com TODOS; o mesmo vendedor duas vezes;
    vendedor vazio."""

def supervisores_pela_equipe(cfg: dict, atendimento: list) -> list:
    """Os supervisores (dicts de pessoa, ordem por nome, sem repetir) dos
    vendedores ATIVOS do atendimento: o responde_a de cada um, quando o
    chefe e SUPERVISOR (o mesmo criterio do zonas_da_equipe)."""

def aplicar_zona(cfg: dict, zona_id: str, atendimento: list, supervisor: str = "") -> list:
    """Grava na zona o atendimento (com _sincronizar_titular) e acerta o
    pessoa.zonas_supervisor:
    - tira a zona de todos os supervisores;
    - se a zona NAO tem supervisor pela equipe e `supervisor` veio, poe a
      zona so nele (substitui o anterior; nao e conflito);
    - com equipe, o `supervisor` a mao e ignorado.
    Antes de gravar, confere conflitos_do_atendimento (o unico conflito).
    Se houver conflito, NAO muda nada e devolve as mensagens. Sem conflito,
    devolve []."""

def bairros_da_zona(cfg: dict, areas: list, zona_id: str) -> list:
    """As areas da zona (cfg['areas'][chave] == zona_id), por cidade e bairro."""

def rotulo_cidade(area: dict, varias_ufs: bool) -> str:
    """'Manaus' ou, quando a zona tem bairros de mais de uma UF, 'Manaus/AM'."""
```

## 2. `bap_planner.py` (modulo-rota): telas
- **`_montar_pessoas` (aba 2):** refazer como a função `aba2` da V3.
  - Busca e chips Todos, Supervisores e Vendedores.
  - Tabela com a bolinha da situação (no `#0`) + NOME, CARGO, SUPERVISOR e UF, sem ZONAS e SEGMENTOS.
  - Ficha em grade de 2 colunas com o rótulo pequeno em cima: Nome; Cargo e Situação (Ativo/Inativo); Cód. Protheus e Cód. Máxima; UF base e Cidade base; Supervisor (Gerente, no supervisor); E-mail; Admissão e Rota (Capital/Interior).
  - Rodapé: Salvar · Novo · Mais ▾ (Recalcular Planner, Replicar equipe do mês anterior, Duplicar para o mês seguinte, Exportar equipe do mês, Importar vendedores da base) … Excluir.
  - Sai a faixa de "Recalcular" do alto.
  - O `salvar_pessoa` não mexe mais em zona: sai o `definir_atendimento`, e o registro mantém o `zonas_supervisor` que a pessoa já tinha.
  - O `exportar_equipe` tira ZONAS e SEGMENTOS do cfg (uma função só, sem copiar lógica), não da tabela.
  - Sai o código morto: `_carregar_zonas_da_pessoa`, `_manter_zonas_da_equipe`, `lb_zonas_p`, `var_segs_p` e cia.
- **`_montar_zonas` (aba 3):** refazer como a função `aba3` da V4.
  - A lista de zonas tem bolinha (âmbar = sem vendedor, verde = com vendedor, vermelha = a zona virtual "sem zona"), ZONA, NOME, VENDEDOR ("Ana Lima +1") e CLI., com busca e o filtro de vendedor (incluindo "Sem vendedor").
  - Topo: Código, Nome, Supervisor (🔒 travado quando vem pela equipe), Sábado (chip "Só excedente").
  - VENDEDORES (✕) ao lado de SEGMENTOS do selecionado (✕; "Todos" quando a lista está vazia). Embaixo de cada um, um combo só com o que está livre e o botão "+ Vendedor" / "+ Segmento".
  - Bairros da zona: CIDADE, BAIRRO, CLI. e ✕, com "+ Bairro".
  - A janela "Adicionar bairro" tem chips de UF, o chip "Sem zona", busca, CIDADE · BAIRRO · ZONA ATUAL ("—" e vermelho quando não tem zona) · CLI., seleção múltipla e os botões Adicionar … Cancelar.
  - Rodapé: Salvar · Nova · ↻ Recalcular Planner · Mais ▾ (Sugerir zona para os bairros sem zona, Duplicar para o mês seguinte) … Excluir.
  - O `salvar_zona` grava código, nome, só excedente, bairros (`aplicar_area`, como hoje) e `aplicar_zona`, num SALVAR só. Conflito = aviso e nada gravado.
  - O `nova_zona` limpa tudo.
  - Saem as 3 listas UF/CIDADE/BAIRRO e o que só servia a elas.
  - O `sugerir_zonas` continua funcionando.
- **Cabeçalho e estilo (vale para o programa todo):**
  - o "Duplicar para …" sai do cabeçalho e vai para o "Mais";
  - o botão do mês mostra só "DEZ/2026 ▾";
  - `Big.TButton` passa a `#2F7D32` (manual da marca);
  - combobox readonly com fundo branco.
- **Sem texto explicativo, sem legenda e sem corte em 1366×768.** O estado é mostrado por cor e ícone.

## 3. Testes (`testes`)
- `tests/test_T0067_zona_atendimento.py` com `test_RN_ROT_004_*`, cobrindo cada função pura acima, inclusive:
  - conflito de segmento;
  - dois com TODOS;
  - zona sem equipe com supervisor à mão;
  - supervisor à mão ignorado quando há equipe;
  - nada gravado quando há conflito;
  - formato do cfg igual antes e depois.

## Ordem dos commits e PRs (um por dono)
1. `gerente-projetos/T-0067-docs`: RN-ROT-004, quadro, PLANO e simulação.
2. `modulo-rota/T-0067-zonas-aba3`: `planner_nucleo.py` + `bap_planner.py`.
3. `testes/T-0067-testes`: o teste.

Antes do PR: `python -m compileall -q .`, `pytest tests/`, `python smoke_relatorios.py` e `python smoke_processos.py` (um por vez), prints reais 1366×768 das telas implementadas, uma rodada do revisor-ux e do corretor-redundancias, e `node scripts/coord.mjs verificar --base origin/main`.
