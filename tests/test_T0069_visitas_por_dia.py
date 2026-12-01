"""T-0069 (RN-GER-021 e RN-GER-007): visitas por dia para a serie do
Painel. Adotado do modulo-rota. Dados ficticios."""
from datetime import date
import visitas_nucleo as vn

def _l(d, cp, vis, sup="SUP A", filial="F1", ativo=True):
    return dict(data=d, cod=cp, cod_protheus=cp, visitas=vis,
                supervisor=sup, filial_nome=filial, ativo=ativo)

D1, D2, HOJE = date(2026, 11, 30), date(2026, 11, 27), date(2026, 12, 1)

def test_RN_GER_007_visitas_por_dia_hoje_fica_fora():
    # RN-GER-007: nas visitas, hoje fica fora
    regs = [_l(D1, "000012", 5), _l(HOJE, "000012", 9)]
    r = vn.visitas_por_dia(regs, hoje=HOJE)
    assert [x["dia"] for x in r] == [D1] and r[0]["visitas"] == 5

def test_RN_GER_021_visitas_por_dia_soma_igual_ao_farol_e_agrupa():
    # RN-GER-021: a soma do intervalo = soma do campo `visitas` (VISIT. do farol)
    regs = [_l(D1, "000012", 5), _l(D1, "000013", 3), _l(D2, "000012", 4, sup="SUP B")]
    r = vn.visitas_por_dia(regs, hoje=HOJE, uf_da_filial=lambda n: "AM")
    assert sum(x["visitas"] for x in r) == sum(l["visitas"] for l in regs) == 12
    assert {(x["dia"], x["supervisor"], x["uf"]): x["visitas"] for x in r} == {
        (D1, "SUP A", "AM"): 8, (D2, "SUP B", "AM"): 4}

def test_RN_GER_021_visitas_por_dia_de_ate_e_so_ativos():
    regs = [_l(D1, "000012", 5), _l(D2, "000012", 4), _l(D1, "000013", 7, ativo=False)]
    r = vn.visitas_por_dia(regs, de=D1, ate=D1, hoje=HOJE)
    assert [(x["dia"], x["visitas"]) for x in r] == [(D1, 5)]
    assert vn.visitas_por_dia(regs, de=D1, ate=D1, hoje=HOJE, so_ativos=False)[0]["visitas"] == 12

def test_RN_GER_021_visitas_por_dia_clientes_pseudonimos_sem_dado_pessoal():
    regs = [_l(D1, "000012", 5)]
    cli = {("000012", D1): {"000100", "000100", "000200"}}
    r = vn.visitas_por_dia(regs, cli, hoje=HOJE)[0]
    assert r["clientes"] == 2 and len(r["ids"]) == 2
    assert all(i.startswith("c") and len(i) == 11 and "000100" not in i for i in r["ids"])
    assert vn.visitas_por_dia(regs, cli, hoje=HOJE, com_ids=False)[0]["ids"] == []
    assert vn.visitas_por_dia(regs, None, hoje=HOJE)[0]["clientes"] == 0

def test_RN_GER_021_pseudonimo_cliente_estavel():
    assert vn.pseudonimo_cliente("000100") == vn.pseudonimo_cliente("100".zfill(6))
    assert vn.pseudonimo_cliente("000100") != vn.pseudonimo_cliente("000101")


# ---- conferencia real: base congelada (RN-GER-021, item 9) -----------------
# O montar regrava RELATORIOS/painel_diretor_hist.json (congelado): a fixture
# guarda os bytes e restaura no fim, passe ou falhe.
from datetime import timedelta
from pathlib import Path

import pytest

import relatorios_nucleo as rn

RAIZ = Path(__file__).resolve().parent.parent
_HIST = RAIZ / "RELATORIOS" / "painel_diretor_hist.json"


@pytest.fixture
def hist_intocado():
    antes = _HIST.read_bytes() if _HIST.exists() else None
    try:
        yield
    finally:
        if antes is None:
            if _HIST.exists():
                _HIST.unlink()
        elif not _HIST.exists() or _HIST.read_bytes() != antes:
            _HIST.write_bytes(antes)


def _cartao_prod(r, chave):
    for p in r["paineis"][:3]:
        b = p["painel"]["blocos"][0]
        if b["visao"] == "prod":
            return {c["chave"]: c for c in b["dados"]["prod"]}[chave]
    raise KeyError("prod")


@pytest.mark.parametrize("mes", (10, 9))
def test_RN_GER_021_9_serie_de_visitas_bate_com_o_farol_de_visita(
        hist_intocado, mes):
    r = rn.montar("vc_painel", RAIZ, hoje=date(2026, 11, 27),
                  params={"ANO": "2026", "MÊS": str(mes)})
    s = r["_serie_painel"]
    assert "prod.vis" in s["indicadores"], "serie sem visitas"
    ini = date(2026, mes, 1)
    fim = date(2026, mes + 1, 1) - timedelta(1)
    t = _cartao_prod(r, "vis")["tempo"]
    assert t["projecao"] is None                       # mes fechado
    assert t["realizado"]["valor"] == rn.agregar_serie(s, "prod.vis",
                                                       ini, fim)
