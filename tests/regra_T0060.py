"""Regra de teste e leitura da T-0060 (lote 1 e lote 2): o líquido pela data
da NF sem a conta 000040 (RN-GER-002, 003, 005 e 006) e os ajudantes que
leem os cartões. A montagem da base congelada em 19/11 é a fixture de
sessão `base_19_11` do tests/conftest.py.

Usado por tests/test_T0060_painel_x_pedidos.py e
tests/test_T0060_revalidacao_numeros.py. Só regra e leitura: nada lê nem
grava a pasta RELATORIOS/ aqui.
"""
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path

import relatorios_nucleo as rn

RAIZ = Path(__file__).resolve().parent.parent
HOJE = date(2026, 11, 19)
ONTEM = date(2026, 11, 18)
PARAMS = {"ANO": "2026", "MÊS": "11"}
# NOV/26: seg a sex menos 02/11 (Finados) e 20/11 (Consciência Negra).
DU_MES = 19
DU_A = 13                   # DU passados com hoje (lista A)
DU_B = 12                   # DU fechados até ontem (lista B)
RESTA_A, RESTA_B = DU_MES - DU_A, DU_MES - DU_B
AM, PA, MA = "0101002", "0101005", "0101006"


# ------------------------------------------------------------ regra (teste)
def liq(it):
    """VND soma, DEV subtrai; o resto (VEA, EXC...) não é faturado."""
    if it["tipo"] == "VND":
        return it["valor"]
    if it["tipo"] == "DEV":
        return -abs(it["valor"])
    return None


def sem_000040(it):
    return str(it.get("vend") or "").strip().zfill(6) != "000040"


def notas(itens, de, ate):
    """VND/DEV com data da NF entre `de` e `ate` (inclusive), sem a
    000040."""
    for it in itens:
        d = it.get("dt_nf")
        if d and de <= d <= ate and sem_000040(it) and liq(it) is not None:
            yield it


def fim(a, m):
    return date(a + (m == 12), m % 12 + 1, 1) - timedelta(days=1)


def do_mes(itens, ate):
    """Notas do mês de `ate`, até `ate` (inclusive), sem a 000040."""
    return notas(itens, ate.replace(day=1), ate)


def real_entre(itens, de, ate):
    return sum(liq(it) for it in notas(itens, de, ate))


def por_cliente_entre(itens, de, ate):
    s = defaultdict(float)
    for it in notas(itens, de, ate):
        s[it["cliente"]] += liq(it)
    return s


def positivados_entre(itens, de, ate):
    return {c for c, v in por_cliente_entre(itens, de, ate).items()
            if v > 0.005}


def pedidos_entre(itens, de, ate):
    s = defaultdict(float)
    for it in notas(itens, de, ate):
        if it.get("pedido"):
            s[(it["filial"], it["pedido"])] += liq(it)
    return {k for k, v in s.items() if v > 0.005}


def mes_fechado(itens, a, m):
    """(real, positivados) do mês fechado a/m."""
    de, ate = date(a, m, 1), fim(a, m)
    return real_entre(itens, de, ate), positivados_entre(itens, de, ate)


def regra_real(itens, ate):
    return real_entre(itens, ate.replace(day=1), ate)


def regra_por_cliente(itens, ate):
    return positivados_entre(itens, ate.replace(day=1), ate)


def regra_por_pedido(itens, ate):
    return pedidos_entre(itens, ate.replace(day=1), ate)


def regra_por_uf(itens, ate):
    s = defaultdict(float)
    for it in do_mes(itens, ate):
        s[rn.uf_da_filial(it["filial"]) or "?"] += liq(it)
    return dict(s)


def regra_pecas(ctx, itens, ate):
    """Peças (rn._eh_pecas) líquidas do mês até `ate`, sem a 000040."""
    return sum(liq(it) for it in do_mes(itens, ate)
               if rn._eh_pecas(ctx, it["cod"]))


def item(d, tipo, valor, cliente="C1", filial=AM, pedido="P1",
         vend="000101"):
    """Item fictício (sem dado pessoal)."""
    return {"dt_nf": d, "tipo": tipo, "valor": valor, "cliente": cliente,
            "filial": filial, "pedido": pedido, "vend": vend, "qtd": 1}


# ------------------------------------------------------------ leitura
def kpis(rel, painel=None):
    """{rótulo: kpi} do relatório ou de um painel dele."""
    ks = rel["kpis"] if painel is None else next(
        x for x in rel["paineis"] if x.get("titulo") == painel)["kpis"]
    return {k["rotulo"]: k for k in ks}


def kpi(rel, rotulo, painel=None):
    """O 1º kpi cujo rótulo começa com `rotulo`."""
    return next(k for r_, k in kpis(rel, painel).items()
                if str(r_).startswith(rotulo))


def linhas(k):
    """{rótulo: valor} das linhas de um kpi."""
    return {a: b for a, b, *_ in (k.get("linhas") or [])}


def linha(k, rot):
    """O valor da linha de rótulo exato `rot` de um kpi."""
    return linhas(k)[rot]


def card(dire, chave):
    """O cartão `chave` do Painel do Diretor."""
    return next(c for c in dire["cards"] if c["chave"] == chave)


def linha_card(c, rot):
    return dict(c["linhas"])[rot]
