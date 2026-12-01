"""T-0069 (RN-GER-021 e RN-GER-007): visitas por dia para a serie do
Painel. Adotado do modulo-rota (assinatura de 0800c74: `hoje` obrigatorio e
so por nome; estado do supervisor; ids = codigo so em memoria, o nucleo
pseudonimiza). Dados ficticios."""
import random
from datetime import date

import visitas_nucleo as vn


def _l(d, cp, vis, sup="SUP A", ativo=True):
    return dict(data=d, cod=cp, cod_protheus=cp, visitas=vis,
                supervisor=sup, ativo=ativo)


D1, D2, HOJE = date(2026, 11, 30), date(2026, 11, 27), date(2026, 12, 1)


def test_RN_GER_007_visitas_por_dia_hoje_fica_fora():
    regs = [_l(D1, "000012", 5), _l(HOJE, "000012", 9)]
    r = vn.visitas_por_dia(regs, hoje=HOJE)
    assert [x["dia"] for x in r] == [D1] and r[0]["visitas"] == 5


def test_RN_GER_021_visitas_por_dia_estado_do_supervisor_e_soma_do_farol():
    regs = [_l(D1, "000012", 5), _l(D1, "000013", 3),
            _l(D2, "000012", 4, sup="SUP B")]
    uf = {"SUP A": "AM", "SUP B": "PA"}
    r = vn.visitas_por_dia(regs, hoje=HOJE,
                           uf_do_supervisor=lambda s: uf[s])
    # a soma = a soma do campo `visitas` (o VISIT. do Farol de Visita)
    assert sum(x["visitas"] for x in r) == sum(l["visitas"] for l in regs) \
        == 12
    assert {(x["dia"], x["supervisor"], x["uf"]): x["visitas"] for x in r} \
        == {(D1, "SUP A", "AM"): 8, (D2, "SUP B", "PA"): 4}


def test_RN_GER_021_visitas_por_dia_de_ate_e_so_ativos():
    regs = [_l(D1, "000012", 5), _l(D2, "000012", 4),
            _l(D1, "000013", 7, ativo=False)]
    r = vn.visitas_por_dia(regs, de=D1, ate=D1, hoje=HOJE)
    assert [(x["dia"], x["visitas"]) for x in r] == [(D1, 5)]
    assert vn.visitas_por_dia(regs, de=D1, ate=D1, hoje=HOJE,
                              so_ativos=False)[0]["visitas"] == 12


def test_RN_GER_021_visitas_por_dia_ids_codigo_so_em_memoria():
    regs = [_l(D1, "000012", 5)]
    cli = {("000012", D1): {"000100", "000100", "000200"}}
    r = vn.visitas_por_dia(regs, cli, hoje=HOJE)[0]
    assert r["clientes"] == 2 and r["ids"] == ["000100", "000200"]
    assert vn.visitas_por_dia(regs, cli, hoje=HOJE,
                              com_ids=False)[0]["ids"] == []
    assert vn.visitas_por_dia(regs, None, hoje=HOJE)[0]["clientes"] == 0


def test_RN_GER_021_visitas_por_dia_hoje_obrigatorio():
    import pytest
    with pytest.raises(TypeError):
        vn.visitas_por_dia([_l(D1, "000012", 5)])
    with pytest.raises(TypeError):
        vn.visitas_por_dia([_l(D1, "000012", 5)], None, None, None, HOJE)


def test_RN_GER_011_sem_pseudonimo_na_rota():
    assert not hasattr(vn, "pseudonimo_cliente")


def test_RN_GER_011_ids_da_serie_nao_sao_o_codigo_do_cliente():
    import relatorios_nucleo as rn
    cods = ["000100", "000200", "000300"]
    serie = {"titulo": "x", "de": "2026-11-01", "ate": "2026-11-27",
             "ufs": ["AM", ""], "indicadores": {"prod.visitados": {
                 "titulo": "Clientes visitados", "tipo": "distintos",
                 "grupo": "B", "_ids": "vis",
                 "linhas": [[0, 0, c] for c in cods] + [[1, 0, "000100"]]}}}
    s = rn.pseudonimizar_serie(serie, random.Random(7))
    ind = s["indicadores"]["prod.visitados"]
    ids = [ln[2] for ln in ind["linhas"]]
    assert "_ids" not in ind
    assert all(isinstance(i, int) and 1 <= i <= 10_000_000 for i in ids)
    assert not {str(i).zfill(6) for i in ids} & set(cods)
    assert ids[0] == ids[3]                 # o mesmo cliente, o mesmo id
    assert rn.agregar_serie(s, "prod.visitados", date(2026, 11, 1),
                            date(2026, 11, 27)) == 3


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
