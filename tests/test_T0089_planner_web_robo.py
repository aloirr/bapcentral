"""T-0089 (RN-ROT-005): Sincronização segura do BAP Planner Web -> PC (bap_automation.py)."""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace
from zoneinfo import ZoneInfo

import bap_automation as ba
import bap_dados
import pastas_bap as pb
import planner_nucleo as pn

TZ_MANAUS = ZoneInfo("America/Manaus")


def _cfg_pc_original(mes: str = "2026-12") -> dict:
    return {
        "versao": 1,
        "mes": mes,
        "feriados": ["2026-12-25"],
        "parametros": {
            "curva_s": 20000.0,
            "visitas_por_dia": 12,
            "visitas_sexta": 12,
            "vendedor_padrao": "000000",
            "atualizar_base_ao_abrir": True,
        },
        "zonas": [{"codigo": "Z1", "nome": "Zona Fictícia Local"}],
        "areas": {"PA|BELÉM": {"lat": -1.45}},
        "pessoas": [{"codigo": "000034", "nome": "VENDEDOR FICTICIO 01", "papel": "vendedor"}],
        "excecoes": {"CLI-001": {"dia": "Segunda-feira"}},
        "rota_fixa": {"CLI-001": {"frequencia": "Semanal"}},
        "rota_cidade": {
            "000099": {"2026-12-02": ["PA|MARABÁ"]},
        },
        "rota_cidade_fora": {"000034": ["PA|ABAETETUBA"]},
    }


def test_RN_ROT_005_aplicar_planner_web_backup_preserva_campos_e_valida_nucleo(tmp_path: Path):
    assert bap_dados.VERSAO == 27
    arq = tmp_path / ba.ARQ_CONFIG_PLANNER
    original = _cfg_pc_original()
    arq.write_text(json.dumps(original, ensure_ascii=False, indent=2), encoding="utf-8")

    reg = {
        "id": "pw-20261215201000-abcdef12",
        "usuario": "admin.ficticio",
        "alteracoes": {
            "mes": "2027-01",
            "feriados": [
                {"data": "2027-01-01", "desc": "Ano Novo"},
                {"data": "2027-01-20", "desc": "Feriado fictício"},
                {"data": "2027-02-31", "desc": "Data impossível"},
            ],
            "parametros": {
                "visitas_por_dia": 14,
                "visitas_sexta": 10,
                "excedentes_no_sabado": False,
                "jornada_inicio": "08:00",
                "jornada_fim": "18:00",
                "jornada_fim_sexta": "17:00",
                "jornada_liquida": "08:00",
                "jornada_almoco_max": "01h30",
                "chave_desconhecida": "ignorar",
            },
            "rota_cidade": {
                "000034": {
                    "2027-01-04": ["PA|BELÉM", "PA|ANANINDEUA"],
                    "2027-01-05": [],
                }
            },
        },
    }
    agora = datetime(2026, 12, 15, 20, 15, 0, tzinfo=TZ_MANAUS)
    status, motivo, extra = ba.aplicar_planner_web(tmp_path, reg, agora=agora)
    assert status == "aplicada", motivo
    assert motivo == ""
    assert extra["backup"].startswith("PLANNER_WEB_20261215_201500")

    # Backup automático byte a byte preservado
    bkp = tmp_path / ba.SUBPASTA_BACKUP / extra["backup"]
    assert bkp.is_file()
    assert json.loads(bkp.read_text(encoding="utf-8")) == original
    assert (tmp_path / "RELATORIOS" / "_EDICOES_WEB" / "ANTES" / "2026-12-15_planner_config.json").is_file()

    # Preservação exata no JSON gravado em disco
    bruto = json.loads(arq.read_text(encoding="utf-8"))
    assert bruto["zonas"] == original["zonas"]
    assert bruto["areas"] == original["areas"]
    assert bruto["pessoas"] == original["pessoas"]
    assert bruto["excecoes"] == original["excecoes"]
    assert bruto["rota_fixa"] == original["rota_fixa"]
    assert bruto["rota_cidade_fora"] == original["rota_cidade_fora"]

    # Arquivo lido diretamente pelo planner_nucleo (compatibilidade 100%)
    cfg = pn.carregar_config(arq)
    assert cfg["mes"] == "2027-01"
    assert cfg["feriados"] == ["2027-01-01", "2027-01-20"]
    assert cfg["parametros"]["visitas_por_dia"] == 14
    assert cfg["parametros"]["visitas_sexta"] == 10
    assert cfg["parametros"]["excedentes_no_sabado"] is False
    assert cfg["parametros"]["vendedor_padrao"] == "000000"
    assert cfg["parametros"]["atualizar_base_ao_abrir"] is True
    assert "chave_desconhecida" not in cfg["parametros"]
    assert cfg["zonas"][0]["codigo"] == "Z1"
    assert cfg["zonas"][0]["nome"] == "Zona Fictícia Local"
    assert bruto["rota_cidade"]["000099"] == {"2026-12-02": ["PA|MARABÁ"]}
    assert pn.rota_cidade_do_vendedor(cfg, "000034") == {"2027-01-04": ["PA|BELÉM", "PA|ANANINDEUA"]}
    jornada = pn.jornada_de_trabalho(cfg)
    assert jornada["inicio"] == 8 * 3600 and jornada["liquida"] == 8 * 3600 and jornada["almoco_max"] == 90 * 60
    assert cfg["parametros"]["jornada_inicio"] == "08:00" and cfg["parametros"]["jornada_liquida"] == "08h00"


def test_RN_ROT_005_aplicar_planner_web_respeita_planner_meses_vigente_e_futuro(tmp_path: Path):
    agora = datetime(2026, 12, 15, 20, 20, 0, tzinfo=TZ_MANAUS)
    arq_raiz = tmp_path / ba.ARQ_CONFIG_PLANNER
    arq_dez = pb.config_do_mes(tmp_path, "2026-12")
    arq_jan = pb.config_do_mes(tmp_path, "2027-01")
    arq_dez.parent.mkdir(parents=True, exist_ok=True)
    arq_raiz.write_text(json.dumps(_cfg_pc_original("2026-12")), encoding="utf-8")
    arq_dez.write_text(json.dumps(_cfg_pc_original("2026-12")), encoding="utf-8")

    # 1. Edição do mês futuro (2027-01) grava em PLANNER_MESES sem sobrescrever o vigente na raiz
    st_fut, mot_fut, _ = ba.aplicar_planner_web(
        tmp_path,
        {"id": "pw-20261215202000-aaaa1111", "alteracoes": {"mes": "2027-01", "parametros": {"visitas_por_dia": 15}}},
        agora=agora,
    )
    assert st_fut == "aplicada", mot_fut
    assert arq_jan.is_file()
    assert json.loads(arq_jan.read_text(encoding="utf-8"))["parametros"]["visitas_por_dia"] == 15
    assert json.loads(arq_raiz.read_text(encoding="utf-8"))["mes"] == "2026-12"
    assert json.loads(arq_raiz.read_text(encoding="utf-8"))["parametros"]["visitas_por_dia"] == 12

    # 2. Edição do mês vigente (2026-12) atualiza PLANNER_MESES/2026-12 e espelha na raiz
    st_vig, mot_vig, _ = ba.aplicar_planner_web(
        tmp_path,
        {"id": "pw-20261215202000-bbbb2222", "alteracoes": {"mes": "2026-12", "parametros": {"visitas_por_dia": 13}}},
        agora=agora,
    )
    assert st_vig == "aplicada", mot_vig
    assert json.loads(arq_dez.read_text(encoding="utf-8"))["parametros"]["visitas_por_dia"] == 13
    assert json.loads(arq_raiz.read_text(encoding="utf-8"))["parametros"]["visitas_por_dia"] == 13


def test_RN_ROT_005_validacoes_seguranca_bordas_e_colisao_backup(tmp_path: Path):
    arq = tmp_path / ba.ARQ_CONFIG_PLANNER
    arq.write_text(json.dumps(_cfg_pc_original()), encoding="utf-8")

    # Mês inválido, inf, 29h59, parametros vazios/desconhecidos
    assert ba.aplicar_planner_web(tmp_path, {"id": "pw-1", "alteracoes": {"mes": "2026-99"}})[0] == "erro"
    assert ba.aplicar_planner_web(tmp_path, {"id": "pw-2", "alteracoes": {"parametros": {"curva_s": "inf"}}})[0] == "erro"
    assert ba.aplicar_planner_web(tmp_path, {"id": "pw-3", "alteracoes": {"parametros": {"visitas_por_dia": "inf"}}})[0] == "erro"
    assert ba.aplicar_planner_web(tmp_path, {"id": "pw-4", "alteracoes": {"parametros": {"jornada_liquida": "29h59"}}})[0] == "erro"
    assert ba.aplicar_planner_web(tmp_path, {"id": "pw-5", "alteracoes": {"parametros": {"chave_invalida": 1}}})[0] == "erro"

    # Caracteres de controle e PII em vendedor e cidade
    assert ba.aplicar_planner_web(tmp_path, {"id": "pw-6", "alteracoes": {"rota_cidade": {"000034\n": {"2026-12-10": ["PA|BELÉM"]}}}})[0] == "erro"
    assert ba.aplicar_planner_web(tmp_path, {"id": "pw-7", "alteracoes": {"rota_cidade": {"000034": {"2026-12-10": ["PA|BELÉM\x00"]}}}})[0] == "erro"
    assert ba.aplicar_planner_web(tmp_path, {"id": "pw-8", "alteracoes": {"rota_cidade": {"000034": {"2026-12-10": ["PA|BELÉM\r\n"]}}}})[0] == "erro"
    st_pii, mot_pii, _ = ba.aplicar_planner_web(
        tmp_path,
        {"id": "pw-9", "alteracoes": {"rota_cidade": {"000034": {"2026-12-10": ["92 99999-8888"]}}}},
    )
    assert st_pii == "erro" and "pessoal" in mot_pii

    # Colisão de backup no mesmo segundo com IDs pw-AAAAMMDDHHMMSS-<hash8> e caracteres inválidos
    agora = datetime(2026, 12, 15, 20, 30, 0, tzinfo=TZ_MANAUS)
    st_a, _, ex_a = ba.aplicar_planner_web(
        tmp_path,
        {"id": "pw-20261215203000-1111aaaa", "alteracoes": {"parametros": {"visitas_por_dia": 11}}},
        agora=agora,
    )
    st_b, _, ex_b = ba.aplicar_planner_web(
        tmp_path,
        {"id": "pw-20261215203000-../22:bb", "alteracoes": {"parametros": {"visitas_por_dia": 10}}},
        agora=agora,
    )
    assert st_a == "aplicada" and st_b == "aplicada"
    assert ex_a["backup"] != ex_b["backup"]
    assert ".." not in ex_b["backup"] and "/" not in ex_b["backup"]
    assert (tmp_path / ba.SUBPASTA_BACKUP / ex_a["backup"]).is_file()
    assert (tmp_path / ba.SUBPASTA_BACKUP / ex_b["backup"]).is_file()

    # JSON corrompido -> erro sem sobrescrever
    arq.write_text("{json quebrado", encoding="utf-8")
    st_cor, mot_cor, _ = ba.aplicar_planner_web(tmp_path, {"id": "pw-cor", "alteracoes": {"mes": "2026-12"}})
    assert st_cor == "erro" and "ilegível" in mot_cor
    assert arq.read_text(encoding="utf-8") == "{json quebrado"


def test_RN_ROT_005_oserror_retorna_pendente_sem_sobrescrever(tmp_path: Path, monkeypatch):
    arq = tmp_path / ba.ARQ_CONFIG_PLANNER
    arq.write_text(json.dumps(_cfg_pc_original()), encoding="utf-8")
    reg = {"id": "pw-20261215203500-9999ffff", "alteracoes": {"mes": "2027-02"}}

    # 1. OSError na leitura -> pendente
    orig_read_text = Path.read_text
    def fail_read(self, *a, **kw):
        if self == arq:
            raise OSError("arquivo bloqueado")
        return orig_read_text(self, *a, **kw)
    monkeypatch.setattr(Path, "read_text", fail_read)
    assert ba.aplicar_planner_web(tmp_path, reg)[0] == "pendente"
    monkeypatch.undo()

    # 2. OSError no backup -> pendente e arquivo intacto
    monkeypatch.setattr(ba, "_backup_planner_web", lambda *a, **kw: (_ for _ in ()).throw(OSError("disco cheio")))
    assert ba.aplicar_planner_web(tmp_path, reg)[0] == "pendente"
    assert json.loads(arq.read_text(encoding="utf-8"))["mes"] == "2026-12"
    monkeypatch.undo()

    # 3. OSError na escrita -> pendente e arquivo intacto
    orig_write = Path.write_text
    def fail_write(self, *a, **kw):
        if self.name.startswith(".tmp_planner_config"):
            raise OSError("sem permissão")
        return orig_write(self, *a, **kw)
    monkeypatch.setattr(Path, "write_text", fail_write)
    assert ba.aplicar_planner_web(tmp_path, reg)[0] == "pendente"
    assert json.loads(arq.read_text(encoding="utf-8"))["mes"] == "2026-12"


def test_RN_ROT_005_sincronizar_planner_web_idempotencia_parcial_e_rede(tmp_path: Path):
    arq = tmp_path / ba.ARQ_CONFIG_PLANNER
    arq.write_text(json.dumps(_cfg_pc_original()), encoding="utf-8")

    pendentes = [{
        "id": "pw-20261215202000-11223344",
        "status": "pendente",
        "usuario": "admin.ficticio",
        "alteracoes": {"mes": "2027-02", "feriados": [{"data": "2027-02-09", "desc": "Carnaval"}]},
    }]
    confirmados = []

    class FakeSessao:
        def get(self, url, headers=None, timeout=30):
            assert url.endswith(ba.ROTA_PLANNER_WEB_PENDENTES)
            assert headers["Authorization"] == "Bearer tok-ficticio"
            return SimpleNamespace(status_code=200, json=lambda: {"pendentes": pendentes, "qtd": len(pendentes)})

        def post(self, url, headers=None, json=None, timeout=30):
            assert url.endswith(ba.ROTA_PLANNER_WEB_CONFIRMAR)
            confirmados.append(json)
            return SimpleNamespace(status_code=200, json=lambda: {"ok": True})

    logs = []
    res1 = ba.sincronizar_planner_web(tmp_path, "https://web.exemplo.test", "tok-ficticio", sessao=FakeSessao(), log=logs.append)
    assert res1 == {"aplicadas": 1, "erros": 0, "pendentes": 0, "confirmado": True}
    assert confirmados == [{"id": "pw-20261215202000-11223344", "ok": True, "detalhe": ""}]

    # Idempotência na segunda rodada
    bkps_antes = list((tmp_path / ba.SUBPASTA_BACKUP).glob("PLANNER_WEB_*.json"))
    res2 = ba.sincronizar_planner_web(tmp_path, "https://web.exemplo.test", "tok-ficticio", sessao=FakeSessao(), log=logs.append)
    assert res2["aplicadas"] == 1 and res2["confirmado"] is True
    assert len(list((tmp_path / ba.SUBPASTA_BACKUP).glob("PLANNER_WEB_*.json"))) == len(bkps_antes)
    assert all("tok-ficticio" not in m for m in logs)

    # Confirmação parcial (1 ok + 1 falha HTTP 500) -> confirmado=False
    class SessaoParcial:
        def __init__(self):
            self.n = 0
        def get(self, url, headers=None, timeout=30):
            return SimpleNamespace(status_code=200, json=lambda: {"pendentes": [
                {"id": "pw-20261215202000-cccc1111", "alteracoes": {"parametros": {"visitas_por_dia": 12}}},
                {"id": "pw-20261215202000-dddd2222", "alteracoes": {"parametros": {"visitas_por_dia": 11}}},
            ]})
        def post(self, url, headers=None, json=None, timeout=30):
            self.n += 1
            return SimpleNamespace(status_code=200 if self.n == 1 else 500, json=lambda: {})

    res_parc = ba.sincronizar_planner_web(tmp_path, "https://web.exemplo.test", "tok-ficticio", sessao=SessaoParcial(), log=lambda _: None)
    assert res_parc["aplicadas"] == 2 and res_parc["confirmado"] is False

    # 404 silencioso e falha de rede sem levantar e sem vazar token
    class Sessao404:
        def get(self, url, headers=None, timeout=30):
            return SimpleNamespace(status_code=404, json=lambda: {})
    assert ba.sincronizar_planner_web(tmp_path, "https://web.exemplo.test", "tok-ficticio", sessao=Sessao404(), log=lambda _: None) == {
        "aplicadas": 0, "erros": 0, "pendentes": 0, "confirmado": False
    }

    class SessaoErroRede:
        def get(self, url, headers=None, timeout=30):
            raise ConnectionError("sem rede")
    logs_rede = []
    res_rede = ba.sincronizar_planner_web(tmp_path, "https://web.exemplo.test", "tok-secreto-99", sessao=SessaoErroRede(), log=logs_rede.append)
    assert res_rede["erros"] == 1 and res_rede["confirmado"] is False
    assert all("tok-secreto-99" not in m for m in logs_rede)
