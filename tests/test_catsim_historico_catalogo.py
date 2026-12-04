# -*- coding: utf-8 -*-
"""Testes da exportação de histórico por CNPJ para o BAP Catálogo (CAT-SIM)."""
from __future__ import annotations

import datetime as dt
import http.server
import json
import threading

import pytest

import base_cliente as bc


def test_RN_CAT_SIM_lista_branca_sem_preco_sem_estoque_e_sem_internos():
    """CAT-SIM / RN-GER: zero preço, zero estoque, sem CNPJs internos, 000040 ou CPF."""
    linhas = [
        {"COD_CLIENTE": "000100", "CNPJ": "12.345.678/0001-99", "NOME_CLIENTE": "OFICINA MODELO LTDA", "NOME_FANTASIA": "OFICINA MODELO"},
        {"COD_CLIENTE": "000040", "CNPJ": "99.999.999/0001-99", "NOME_CLIENTE": "CONTA TESTE", "NOME_FANTASIA": "TESTE"},
        {"COD_CLIENTE": "000200", "CNPJ": "11.111.111/0001-11", "NOME_CLIENTE": "BAP AUTOPARTS LTDA", "NOME_FANTASIA": "BAP AUTOPARTS"},
        {"COD_CLIENTE": "000201", "CNPJ": "22.222.222/0001-22", "NOME_CLIENTE": "PMZ DISTRIBUIDORA SA", "NOME_FANTASIA": "PMZ"},
        {"COD_CLIENTE": "000300", "CNPJ": "12345678901", "NOME_CLIENTE": "PESSOA FISICA", "NOME_FANTASIA": "PF"},
    ]
    hist_det = [
        ["000100", "12345678000199", "001", "P1", dt.date(2026, 10, 10), "30D", "ROL6203", "ROLAMENTO", 4, 400.0, 10.0, 360.0],
        ["000100", "12345678000199", "002", "P2", dt.datetime(2026, 11, 20, 15, 30), "30D", "rol6203", "ROLAMENTO", 6, 600.0, 10.0, 540.0],
        ["000100", "12345678000199", "003", "P3", dt.date(2026, 11, 21), "30D", "DEV001", "DEVOLUCAO", -2, -200.0, 0.0, -200.0],
        ["000040", "99999999000199", "004", "P4", dt.date(2026, 11, 1), "30D", "ROL6203", "ROLAMENTO", 5, 500.0, 0.0, 500.0],
        ["000200", "11111111000111", "005", "P5", dt.date(2026, 11, 1), "30D", "ROL6203", "ROLAMENTO", 5, 500.0, 0.0, 500.0],
        ["000201", "22222222000122", "006", "P6", dt.date(2026, 11, 1), "30D", "ROL6203", "ROLAMENTO", 5, 500.0, 0.0, 500.0],
        ["000300", "12345678901", "007", "P7", dt.date(2026, 11, 1), "30D", "ROL6203", "ROLAMENTO", 1, 100.0, 0.0, 100.0],
    ]
    payload = bc.montar_payload_historico_catalogo(linhas, hist_det, dt.datetime(2026, 12, 3, 18, 0))
    assert payload["referencia"] == "2026-12-03"
    assert len(payload["clientes"]) == 1
    cli = payload["clientes"][0]
    assert cli == {
        "cnpj": "12345678000199",
        "nome": "OFICINA MODELO",
        "itens": [{"codigo": "ROL6203", "ultima_compra": "2026-11-20", "qtd_total": 10, "compras": 2}],
    }
    raw = json.dumps(payload).lower()
    for proibido in ("preco", "preço", "valor", "tabela", "desconto", "estoque", "custo", "360", "540", "12345678901", "000040"):
        assert proibido not in raw


def test_RN_CAT_SIM_envio_https_e_sem_config(monkeypatch):
    """CAT-SIM: sem variáveis não falha; HTTP remoto recusado; envio local com X-Chave-Interna."""
    monkeypatch.delenv("BAP_CATALOGO_HISTORICO_URL", raising=False)
    monkeypatch.delenv("BAP_CATALOGO_CHAVE_INTERNA", raising=False)
    payload = {"versao": 1, "clientes": [{"cnpj": "12345678000199", "nome": "OFICINA", "itens": []}]}

    assert bc.enviar_historico_catalogo(payload) == {"enviado": False, "motivo": "nao_configurado"}

    with pytest.raises(ValueError, match="HTTPS"):
        bc.enviar_historico_catalogo(payload, url="http://exemplo.invalido/interno", chave="segredo")

    recebido = {}

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_POST(self):
            tam = int(self.headers.get("Content-Length", "0"))
            recebido["chave"] = self.headers.get("X-Chave-Interna")
            recebido["body"] = json.loads(self.rfile.read(tam).decode("utf-8"))
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b'{"ok":true}')

        def log_message(self, *args):
            pass

    srv = http.server.HTTPServer(("127.0.0.1", 0), Handler)
    th = threading.Thread(target=srv.serve_forever, daemon=True)
    th.start()
    try:
        res = bc.enviar_historico_catalogo(
            payload,
            url=f"http://127.0.0.1:{srv.server_address[1]}/interno/historico-clientes",
            chave="chave-teste-local",
        )
        assert res == {"enviado": True, "status": 200, "clientes": 1}
        assert recebido["chave"] == "chave-teste-local"
        assert recebido["body"]["clientes"][0]["cnpj"] == "12345678000199"
    finally:
        srv.shutdown()
