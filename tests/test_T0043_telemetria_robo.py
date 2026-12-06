"""T-0043: Telemetria de fontes do robô (`coletar_telemetria_fontes_web`) e
integração com o fechamento de lote (formato 2) e com a página 'Dados e robô'.

Sem dados pessoais. Horário: Manaus (UTC-4).
"""
from __future__ import annotations

import json
import os
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import bap_automation as ba
from web.app import dados_robo, pacotes as wp

MANAUS = ZoneInfo("America/Manaus")


def test_T0043_coletar_telemetria_fontes_manaus_semaforo_e_erros(tmp_path):
    """Telemetria coleta carimbos em Manaus (UTC-4), marca fonte antiga como
    atrasada (> 24 h), ausente quando sem arquivo, e inclui erros de montagem
    sem dados pessoais."""
    rel = tmp_path / "RELATORIOS"
    rel.mkdir()
    arq_ok = rel / "ACOMPANHAMENTO_EXPOSITORES.xlsx"
    arq_ok.write_bytes(b"ficticio")
    arq_velho = rel / "FAROL_DDR_BAP_2026-10.xlsx"
    arq_velho.write_bytes(b"ficticio")

    agora = datetime(2026, 11, 24, 10, 30, tzinfo=MANAUS)
    ts_ok = (agora - timedelta(hours=2)).timestamp()
    ts_velho = (agora - timedelta(hours=30)).timestamp()
    os.utime(arq_ok, (ts_ok, ts_ok))
    os.utime(arq_velho, (ts_velho, ts_velho))

    bloco = ba.coletar_telemetria_fontes_web(
        tmp_path,
        resultados={"vc_painel": {}, "farol_pv": {"erro_montagem": "RuntimeError"}},
        agora=agora,
        duracao_s=18.4,
    )
    assert bloco["status"] == "parcial"
    assert bloco["rodada_em"] == agora.isoformat()
    assert bloco["duracao_s"] == 18.4
    assert bloco["erros"] == [{"origem": "farol_pv", "mensagem": "Falha ao montar farol (RuntimeError)"}]

    por_id = {f["id"]: f for f in bloco["fontes"]}
    assert por_id["expositores"]["status"] == "ok"
    assert por_id["expositores"]["atualizado_em"].endswith("-04:00")
    assert por_id["ddr"]["status"] == "atrasada"
    assert por_id["movimentos"]["status"] == "ausente"

    # Web sanitiza e aceita o bloco sem perda
    limpo = wp._limpar_robo(bloco)
    assert limpo is not None
    assert limpo["status"] == "parcial"
    assert len(limpo["fontes"]) == len(bloco["fontes"])
    assert limpo["erros"] == bloco["erros"]


def test_T0043_enviar_pacote_por_farol_inclui_robo_no_fechar(tmp_path):
    """Formato 2 envia o bloco aditivo `robo` no POST /api/pacote/<lote>/fechar
    e a web o persiste no índice para a página 'Dados e robô'."""
    agora = datetime(2026, 11, 24, 11, 0, tzinfo=MANAUS)
    robo = ba.coletar_telemetria_fontes_web(tmp_path, resultados={"vc_painel": {}}, agora=agora)
    pacote = {
        "versao_contrato": 1,
        "gerado_em": agora.isoformat(),
        "ano": 2026,
        "mes": 11,
        "relatorios": {
            "vc_painel": {
                "resultado": {"mes": "NOV/26", "kpis": []},
                "produtividade": {"kpis": []},
            }
        },
        "robo": robo,
    }
    fechar_recebido = []

    class _Resp:
        def __init__(self, status_code=200):
            self.status_code = status_code

        def json(self):
            return {"ok": True}

    class _FakeReq:
        def post(self, url, data=None, headers=None, timeout=None):
            if url.endswith("/fechar"):
                fechar_recebido.append(json.loads(data.decode("utf-8")))
            return _Resp(200)

    ok = ba.enviar_pacote_por_farol(
        pacote,
        url="https://bap.exemplo.invalid",
        token="tok-teste-1234567890",
        log=lambda _m: None,
        requests=_FakeReq(),
        estado_arq=tmp_path / "estado_envio.json",
    )
    assert ok is True
    assert len(fechar_recebido) == 1
    assert fechar_recebido[0]["robo"]["rodada_em"] == agora.isoformat()

    # Integração com Indice e dados_robo.montar_tela
    web_dados = tmp_path / "web_dados"
    wp.gravar(web_dados, pacote, agora.isoformat())
    ind = wp.Indice(web_dados)
    ctx = dados_robo.montar_tela(ind, None, None, "0.25.0", agora=agora)
    assert ctx["telemetria_completa"] is True
    assert ctx["kpis"][0]["valor"] == "24/11/2026 11:00"
    assert len(ctx["fontes"]) == len(robo["fontes"])
