"""Regressão 1B-01 e 1B-02 (auditoria 12/12/2026):
- 1B-01 (T-0071): pausa legada `DADO_PESSOAL` no `estado.json` é destravada automaticamente
  na leitura (`Visitas._ler`), preservando integralmente o histórico sem travar a coleta.
- 1B-02: `/saude` mantém o contrato existente de `pacote` e expõe indicadores aditivos
  de completude (`farois_esperados`, `farois_faltando`, `completo`) e defasagem (`idade_horas`, `defasado`).
"""
from __future__ import annotations

import json
from datetime import datetime

import pytest

from app import acesso, main, visitas
from app.visitas import MANAUS
from conftest import pacote_ficticio, postar

AGORA = datetime(2026, 12, 12, 18, 0, 0, tzinfo=MANAUS)


def _gravar_estado_legado(dados, pausado):
    pasta = dados / "visitas"
    pasta.mkdir(parents=True, exist_ok=True)
    estado = json.loads(json.dumps(visitas._ESTADO_VAZIO))
    estado["pausado"] = pausado
    estado["diagnostico"] = {"estado": "ok", "em": "2026-11-30T10:00:00-04:00", "codigo": "OK"}
    estado["indice"] = {
        "20261128": {"baixado_em": "2026-11-28T18:00:00-04:00", "origem": "nuvem", "erros_vendedor": 0, "refeito": False},
    }
    estado["pc"] = {"20261127": "2026-11-27T19:00:00-04:00"}
    estado["fechados_pc_em"] = "2026-11-29T07:00:00-04:00"
    estado["conhecidas"] = {"R20261130T114200": "DADO_PESSOAL"}
    estado["avisos"] = {"lotes_sem_confirmar_vencidos": 2}
    (pasta / "estado.json").write_text(json.dumps(estado), encoding="utf-8")

    rodada_legada = {
        "id": "R20261130T114200",
        "motivo": "agenda",
        "codigo": "DADO_PESSOAL",
        "status": "erro",
        "fase": "filtro",
        "dias": ["20261129"],
        "dias_ok": [],
        "dias_faltando": ["20261129"],
        "erros_vendedor": 0,
        "duracao_s": 42,
        "pico_mb": 310,
        "achados": [{"coluna": "CELULA", "tipo": "cpf", "n": 1}],
        "medidas": None,
        "proxima": "",
        "em": "2026-11-30T11:43:15-04:00",
    }
    pedido_legado = {
        "id": "P20261129T080000",
        "de": "20261128",
        "ate": "20261128",
        "refazer": False,
        "perfil": "gerente",
        "em": "2026-11-29T08:00:00-04:00",
    }
    (pasta / "rodadas.jsonl").write_text(json.dumps(rodada_legada) + "\n", encoding="utf-8")
    (pasta / "pedidos.jsonl").write_text(json.dumps(pedido_legado) + "\n", encoding="utf-8")
    return pasta, rodada_legada, pedido_legado


@pytest.mark.parametrize(
    "pausado_legado",
    [
        {"codigo": "DADO_PESSOAL", "desde": "2026-11-30T11:43:15-04:00"},
        "DADO_PESSOAL",
    ],
)
def test_RN_VIS_007_1B01_ler_destrava_pausa_legada_dado_pessoal_sem_perder_historico(tmp_path, pausado_legado):
    pasta, rodada_legada, pedido_legado = _gravar_estado_legado(tmp_path, pausado_legado)
    v = visitas.Visitas(tmp_path)

    # Leitura direta em _ler() já migra/limpa a pausa legada e persiste em disco
    e = v._ler(AGORA)
    assert e["pausado"] is None

    disco = json.loads((pasta / "estado.json").read_text(encoding="utf-8"))
    assert disco["pausado"] is None

    # Todo o histórico e metadados são integralmente preservados
    assert disco["diagnostico"] == {"estado": "ok", "em": "2026-11-30T10:00:00-04:00", "codigo": "OK"}
    assert "20261128" in disco["indice"] and "20261127" in disco["pc"]
    assert disco["fechados_pc_em"] == "2026-11-29T07:00:00-04:00"
    assert disco["conhecidas"] == {"R20261130T114200": "DADO_PESSOAL"}
    assert disco["avisos"] == {"lotes_sem_confirmar_vencidos": 2}
    rodadas = [json.loads(x) for x in (pasta / "rodadas.jsonl").read_text(encoding="utf-8").splitlines()]
    pedidos = [json.loads(x) for x in (pasta / "pedidos.jsonl").read_text(encoding="utf-8").splitlines()]
    assert rodadas == [rodada_legada]
    assert pedidos == [pedido_legado]

    # /saude e concessão de nova rodada funcionam imediatamente sem bloqueio 423
    saude = v.saude(AGORA)
    assert saude["pausado"] is None
    assert saude["ultima_rodada"] == "2026-11-30T11:43:15-04:00"
    assert saude["codigo"] == "DADO_PESSOAL"
    assert v.trabalho(AGORA)["pausado"] is None
    concessao = v.conceder({"motivo": "agenda", "dias": ["20261211"]}, AGORA)
    assert concessao["id"].startswith("R20261212T")


@pytest.mark.parametrize("codigo", visitas.PAUSAM + ("TELA_MUDOU",))
def test_RN_VIS_005_1B01_ler_mantem_pausas_ativas_legitimas(tmp_path, codigo):
    pasta, _, _ = _gravar_estado_legado(tmp_path, {"codigo": codigo, "desde": "2026-12-12T10:00:00-04:00"})
    v = visitas.Visitas(tmp_path)

    e = v._ler(AGORA)
    assert e["pausado"] == {"codigo": codigo, "desde": "2026-12-12T10:00:00-04:00"}
    assert v.saude(AGORA)["pausado"] == codigo
    with pytest.raises(visitas.ErroVisitas) as ex:
        v.conceder({"motivo": "agenda", "dias": ["20261211"]}, AGORA)
    assert ex.value.status == 423 and ex.value.corpo == {"erro": "pausado", "codigo": codigo}
    disco = json.loads((pasta / "estado.json").read_text(encoding="utf-8"))
    assert disco["pausado"]["codigo"] == codigo


def test_1B02_resumo_pacote_saude_completude_e_defasagem():
    esperados = acesso.rids_da_lista()
    # Sem pacote
    vazio = main.resumo_pacote_saude(None, AGORA)
    assert vazio["farois"] == 0 and vazio["farois_esperados"] == len(esperados)
    assert vazio["farois_faltando"] == list(esperados)
    assert vazio["completo"] is False and vazio["idade_horas"] is None and vazio["defasado"] is False

    # Pacote incompleto e defasado (>24h), como no cenário 1B-02 (19 faróis de 24, 2 dias atrás)
    parciais = {r: {"sha256": "a" * 64} for r in esperados[:19]}
    info_velho = {
        "lote": "20261210T112513",
        "origem": "por_farol",
        "gerado_em": "2026-12-10T11:25:13-04:00",
        "farois": parciais,
    }
    res_velho = main.resumo_pacote_saude(info_velho, AGORA)
    assert res_velho["farois"] == 19 and res_velho["farois_esperados"] == len(esperados)
    assert res_velho["farois_faltando"] == list(esperados[19:])
    assert res_velho["completo"] is False
    assert res_velho["idade_horas"] > 48.0 and res_velho["defasado"] is True

    # Pacote completo e recente (<24h)
    info_ok = {
        "lote": "20261212T080000",
        "origem": "por_farol",
        "gerado_em": "2026-12-12T08:00:00-04:00",
        "farois": {r: {"sha256": "b" * 64} for r in esperados},
    }
    res_ok = main.resumo_pacote_saude(info_ok, AGORA)
    assert res_ok["farois"] == len(esperados) and res_ok["farois_faltando"] == []
    assert res_ok["completo"] is True and res_ok["idade_horas"] == 10.0 and res_ok["defasado"] is False

    # Carimbo inválido não gera erro
    info_ruim = {"lote": "20261212T080000", "origem": "por_farol", "gerado_em": "invalido", "farois": {}}
    res_ruim = main.resumo_pacote_saude(info_ruim, AGORA)
    assert res_ruim["idade_horas"] is None and res_ruim["defasado"] is False


def test_1B01_e_1B02_endpoint_saude_integrado(cli, amb):
    _gravar_estado_legado(amb, {"codigo": "DADO_PESSOAL", "desde": "2026-11-30T11:43:15-04:00"})
    assert postar(cli, pacote_ficticio()).status_code == 200
    r = cli.get("/saude")
    assert r.status_code == 200
    s = r.json()
    assert s["visitas"]["pausado"] is None
    assert s["pacote"]["formatos"] == [1, 2]
    assert s["pacote"]["farois"] == 1
    assert s["pacote"]["farois_esperados"] == len(acesso.rids_da_lista())
    assert s["pacote"]["completo"] is False
    assert isinstance(s["pacote"]["farois_faltando"], list) and len(s["pacote"]["farois_faltando"]) == len(acesso.rids_da_lista()) - 1
    assert isinstance(s["pacote"]["defasado"], bool)


def test_1B03_css_mobile_faixa_simples_sem_nowrap():
    """Regressão 1B-03: no mobile (390 px), `.bc3-faixa.simples .bc3-k b` deve quebrar linha sem `white-space:nowrap`."""
    from pathlib import Path
    import re

    css = (Path(__file__).resolve().parents[1] / "app" / "static" / "estilo.css").read_text(encoding="utf-8")
    regras = re.findall(r"\.bc3-faixa\.simples\s+\.bc3-k\s+b\s*\{([^}]*)\}", css)
    assert len(regras) >= 2
    for corpo in regras:
        assert "white-space:nowrap" not in corpo.replace(" ", ""), corpo
        assert "white-space:normal" in corpo.replace(" ", ""), corpo
        assert "overflow-wrap:anywhere" in corpo.replace(" ", ""), corpo

