"""T-0025 v2: Farol DDR (3 áreas), Campanhas BAP e Farol de Expositores na web;
TOTAL A PAGAR restrito a admin/gerente/diretor; parâmetros das campanhas pela web (só admin).

Regras citadas: RN-GER-001, RN-GER-002, RN-GER-011, RN-GER-012, RN-GER-014,
RN-GER-015 e RN-GER-016 (docs/desenho/T-0025.md, critérios 1 a 9).
"""
from __future__ import annotations

import json
import re
import shutil
from datetime import date
from pathlib import Path
from unittest.mock import patch

import openpyxl
import pytest

import bap_automation as ba
import bap_champions as bc
import bap_dados as bd
import bap_relatorios as br
import expositores as ex
import relatorios_nucleo as rn
from web.app import pacotes as wp
from web.app import render as wr
from web.app import tabelas as wt

RAIZ = Path(__file__).resolve().parent.parent
HOJE_CAMP = date(2026, 11, 24)
HOJE_DDR = date(2026, 10, 20)

_RE_EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
_RE_DOC_FMT = re.compile(r"\d{3}\.\d{3}\.\d{3}-\d{2}|\d{2}\.\d{3}\.\d{3}/\d{4}-\d{2}")


def _montar_pacote_farol(rid: str, hoje: date, ano: int, mes: int) -> tuple[dict, dict]:
    rel = rn.montar(rid, RAIZ, hoje=hoje, params={"ANO": str(ano), "MÊS": str(mes)})
    pac = ba.montar_pacote_web({rid: rel}, ano, mes, raiz=RAIZ)
    return rel, pac["relatorios"][rid]


def _todas_strings(obj):
    if isinstance(obj, str):
        yield obj
    elif isinstance(obj, dict):
        for k, v in obj.items():
            yield str(k)
            yield from _todas_strings(v)
    elif isinstance(obj, (list, tuple)):
        for item in obj:
            yield from _todas_strings(item)


def test_T0025_pacote_os_5_farois():
    """Critério 1: os 5 faróis vão no formato 2, com contagens de linhas exatas
    e aceitos pela validação da web (sem erros)."""
    esperados = [
        ("farol_pv", HOJE_DDR, 2026, 10, [14, 131, 184]),
        ("farol_vc", HOJE_DDR, 2026, 10, None),
        ("farol_pl", HOJE_DDR, 2026, 10, [13, 0, 175]),
        ("vc_champions", HOJE_CAMP, 2026, 11, [10, 3, 3, 0, 13, 0, 11]),
        ("tm_expositores", HOJE_CAMP, 2026, 11, [21, 6, 5, 5]),
    ]
    for rid, hoje, ano, mes, contagens in esperados:
        _rel, farol = _montar_pacote_farol(rid, hoje, ano, mes)
        assert wp.validar_farol(rid, farol) == [], f"Web recusou {rid}"
        tabs = farol.get("tabelas") or []
        if contagens is not None:
            assert [len(t["linhas"]) for t in tabs] == contagens, rid
        else:
            assert len(tabs) == 3, rid


def test_RN_GER_001_trava_pelo_desafio():
    """Critério 2: nas Campanhas BAP a coluna de meta é DESAFIO (desafio comercial),
    nunca meta RH, e os cartões do pacote batem texto a texto com o montar."""
    rel, farol = _montar_pacote_farol("vc_champions", HOJE_CAMP, 2026, 11)
    assert farol["kpis"] == ba._para_json(rel["kpis"], fora=ba._CHAVES_FORA_FAROL_WEB)
    vendedores = next(t for t in farol["tabelas"] if t["titulo"] == "Vendedores")
    nomes_cols = [c["nome"] for c in vendedores["colunas"]]
    assert "DESAFIO" in nomes_cols
    assert "% DESAFIO" in nomes_cols
    assert "META RH" not in nomes_cols


def test_RN_GER_002_fat_liquido_campanhas():
    """Critério 2: em Campanhas BAP, FAT. LÍQUIDO = FAT. BRUTO + DEVOLUÇÕES linha a linha."""
    _rel, farol = _montar_pacote_farol("vc_champions", HOJE_CAMP, 2026, 11)
    for tab_nome in ("Vendedores", "Supervisores"):
        tab = next(t for t in farol["tabelas"] if t["titulo"] == tab_nome)
        nomes = [c["nome"] for c in tab["colunas"]]
        ib, id_, il = nomes.index("FAT. BRUTO"), nomes.index("DEVOLUÇÕES"), nomes.index("FAT. LÍQUIDO")
        for ln in tab["linhas"]:
            assert round(float(ln[ib]) + float(ln[id_]), 2) == round(float(ln[il]), 2)


def test_RN_GER_015_total_a_pagar_e_validos_mais_relampago():
    """Critério 3: em cada linha de Vendedores e Supervisores,
    TOTAL A PAGAR = PTS VÁLIDOS + PTS RELÂMPAGO, e o cartão do Resumo soma ambos."""
    _rel, farol = _montar_pacote_farol("vc_champions", HOJE_CAMP, 2026, 11)
    soma_total = 0
    for tab_nome in ("Vendedores", "Supervisores"):
        tab = next(t for t in farol["tabelas"] if t["titulo"] == tab_nome)
        nomes = [c["nome"] for c in tab["colunas"]]
        iv, ir, it = nomes.index("PTS VÁLIDOS"), nomes.index("PTS RELÂMPAGO"), nomes.index("TOTAL A PAGAR")
        for ln in tab["linhas"]:
            assert int(ln[it]) == int(ln[iv]) + int(ln[ir])
            soma_total += int(ln[it])
        # Corte por perfil na web: vendas não vê TOTAL A PAGAR nem cartão com coluna restrita
        t_vendas = wt.filtrar_tabela_restrita("vc_champions", tab, "vendas")
        assert "TOTAL A PAGAR" not in [c["nome"] for c in t_vendas["colunas"]]
        assert not any(k.get("coluna") == "TOTAL A PAGAR" for k in (t_vendas.get("kpis_padrao") or []))
        t_admin = wt.filtrar_tabela_restrita("vc_champions", tab, "admin")
        assert "TOTAL A PAGAR" in [c["nome"] for c in t_admin["colunas"]]

    # Cartão "Total a pagar (pontos)" no Resumo (P1 A)
    kpis_dir = wr.kpis_para_tela(farol["kpis"], wt.colunas_restritas_do_farol("vc_champions", "diretor"))
    kpis_ven = wr.kpis_para_tela(farol["kpis"], wt.colunas_restritas_do_farol("vc_champions", "vendas"))
    assert any(k.get("coluna") == "TOTAL A PAGAR" for k in kpis_dir)
    assert not any(k.get("coluna") == "TOTAL A PAGAR" for k in kpis_ven)
    kpi_tp = next(k for k in kpis_dir if k.get("coluna") == "TOTAL A PAGAR")
    assert str(soma_total) in str(kpi_tp.get("valor") or "").replace(".", "")


def test_RN_GER_014_diretor_so_resumo_nos_5_farois():
    """Critério 4: diretor vê os 5 faróis no Resumo, mas fica fora de VE_TABELAS."""
    for rid in ("farol_pv", "farol_vc", "farol_pl", "vc_champions", "tm_expositores"):
        assert "diretor" in wr.FAROIS[rid][1]
        assert "diretor" not in wt.VE_TABELAS[rid]
    assert "pre_venda" in wr.FAROIS["farol_pv"][1] and "pre_venda" not in wr.FAROIS["farol_vc"][1]
    assert "vendas" in wr.FAROIS["farol_vc"][1] and "vendas" in wr.FAROIS["vc_champions"][1]
    assert "pos_venda" in wr.FAROIS["farol_pl"][1]
    assert set(wt.VE_TABELAS["tm_expositores"]) == {"admin", "gerente", "analista"}
    assert "vendas" not in wt.VE_TABELAS["tm_expositores"]


def test_RN_GER_011_sem_dado_pessoal_nem_chaves_proibidas_nos_5_farois():
    """Critério 6: nenhum dos 5 faróis leva campanha_export, _champions, editar,
    detalhe_pedido, CPF/CNPJ formatado nem e-mail."""
    pares = [
        ("farol_pv", HOJE_DDR, 2026, 10),
        ("farol_vc", HOJE_DDR, 2026, 10),
        ("farol_pl", HOJE_DDR, 2026, 10),
        ("vc_champions", HOJE_CAMP, 2026, 11),
        ("tm_expositores", HOJE_CAMP, 2026, 11),
    ]
    for rid, hoje, ano, mes in pares:
        _rel, farol = _montar_pacote_farol(rid, hoje, ano, mes)
        for proib in ("campanha_export", "_champions", "editar", "detalhe_pedido", "garantia"):
            assert proib not in farol, f"{proib} vazou em {rid}"
        for s in _todas_strings(farol):
            assert not _RE_EMAIL.search(s), f"E-mail vazou em {rid}"
            assert not _RE_DOC_FMT.search(s), f"Documento formatado vazou em {rid}"


def test_RN_GER_012_gravacao_ddr_expositores_copia_antes_e_antes_jsonl(tmp_path):
    """Critério 5: gravação real em cópias no tmp_path de DDR e Expositores,
    com cópia ANTES byte a byte, bloqueio se cópia falhar e registro de `antes`."""
    (tmp_path / "RELATORIOS").mkdir()
    opcoes = ba.opcoes_edicao_web(RAIZ)
    opcoes["_hoje"] = HOJE_CAMP

    # --- DDR ---
    src_ddr = RAIZ / "RELATORIOS" / "FAROL_DDR_BAP_2026-10.xlsx"
    dst_ddr = tmp_path / "RELATORIOS" / "FAROL_DDR_BAP_2026-10.xlsx"
    shutil.copyfile(src_ddr, dst_ddr)
    orig_ddr = dst_ddr.read_bytes()

    wb0 = openpyxl.load_workbook(dst_ddr)
    ws0 = wb0["Juliana Almeida"]
    linha_ativ = next(n for n in range(5, ws0.max_row + 1) if ws0.cell(n, 4).value)
    ativ_orig = ws0.cell(linha_ativ, 4).value
    wb0.close()

    # Aba de outro rid ou mês ausente -> erro
    st, _ = ba.aplicar_edicao_web(tmp_path, {
        "rid": "farol_pv", "tabela": "Hoje", "modulo": "farol",
        "chave": f"2026-10|Mayara Santos|{linha_ativ}",
        "valores": {"status": "ENTREGUE"},
    }, opcoes)
    assert st == "erro"

    st, _ = ba.aplicar_edicao_web(tmp_path, {
        "rid": "farol_pv", "tabela": "Hoje", "modulo": "farol",
        "chave": f"2026-09|Juliana Almeida|{linha_ativ}",
        "valores": {"status": "ENTREGUE"},
    }, opcoes)
    assert st == "erro"

    # Cópia antes falhando -> pendente e nada gravado
    with patch.object(ba, "_copia_antes_web", side_effect=OSError("disco cheio")):
        st, mot = ba.aplicar_edicao_web(tmp_path, {
            "rid": "farol_pv", "tabela": "Hoje", "modulo": "farol",
            "chave": f"2026-10|Juliana Almeida|{linha_ativ}",
            "valores": {"status": "ENTREGUE"},
        }, opcoes)
    assert st == "pendente" and "disco" in mot
    assert dst_ddr.read_bytes() == orig_ddr

    # Gravação real DDR
    reg_ddr = {
        "id": "ed-ddr-1", "seq": 1, "usuario": "admin.teste", "perfil": "admin",
        "rid": "farol_pv", "tabela": "Hoje", "modulo": "farol",
        "chave": f"2026-10|Juliana Almeida|{linha_ativ}",
        "valores": {"status": "ENTREGUE", "motivo": "Falta de Dados/Insumos"},
        "antes": {"status": "", "motivo": ""},
    }
    st, mot = ba.aplicar_edicao_web(tmp_path, reg_ddr, opcoes)
    assert st == "aplicada", mot
    ba._registrar_aplicada_web(tmp_path, reg_ddr, st, mot, "ep1")

    copia_ddr = tmp_path / "RELATORIOS" / "_EDICOES_WEB" / "ANTES" / "2026-11-24_FAROL_DDR_BAP_2026-10.xlsx"
    assert copia_ddr.is_file() and copia_ddr.read_bytes() == orig_ddr
    wb1 = openpyxl.load_workbook(dst_ddr)
    ws1 = wb1["Juliana Almeida"]
    assert ws1.cell(linha_ativ, 7).value == "ENTREGUE"
    assert ws1.cell(linha_ativ, 9).value == "Falta de Dados/Insumos"
    assert ws1.cell(linha_ativ, 4).value == ativ_orig
    wb1.close()

    # Registro de `antes` no APLICADAS_WEB
    arq_ap = next((tmp_path / "RELATORIOS" / "_EDICOES_WEB").glob("APLICADAS_WEB_*.jsonl"))
    linha_log = json.loads(arq_ap.read_text(encoding="utf-8").splitlines()[-1])
    assert linha_log["antes"] == {"status": "", "motivo": ""}

    # --- Expositores ---
    src_exp = RAIZ / "RELATORIOS" / "ACOMPANHAMENTO_EXPOSITORES.xlsx"
    dst_exp = tmp_path / "RELATORIOS" / "ACOMPANHAMENTO_EXPOSITORES.xlsx"
    shutil.copyfile(src_exp, dst_exp)
    orig_exp = dst_exp.read_bytes()
    qtd_antes = len(ex.ler(tmp_path))

    st, mot = ba.aplicar_edicao_web(tmp_path, {
        "rid": "tm_expositores", "tabela": "Expositores", "modulo": "expositores",
        "chave": "NOVO-AABBCCDD", "novo": True,
        "valores": {
            "cliente": "000001 - CLIENTE FICTICIO LTDA",
            "descricao": "BATERIA", "categoria": "BATERIAS",
            "uf": "AM", "cidade": "MANAUS", "qtd": "1",
        },
    }, opcoes)
    assert st == "aplicada", mot
    copia_exp = tmp_path / "RELATORIOS" / "_EDICOES_WEB" / "ANTES" / "2026-11-24_ACOMPANHAMENTO_EXPOSITORES.xlsx"
    assert copia_exp.is_file() and copia_exp.read_bytes() == orig_exp
    depois = ex.ler(tmp_path)
    assert len(depois) == qtd_antes + 1
    assert depois[-1]["chave"].startswith("EXP")
    assert depois[-1]["status"] == "Solicitado"


def test_RN_GER_012_pc_so_leitura_ddr_expositores_e_champions():
    """Critério 7 e 8: os 9 pares do DDR e Expositores estão em EDICAO_SO_WEB e
    DialogoChampions.salvar mostra MSG_EDICAO_SO_WEB sem gravar."""
    for rid in ("farol_pv", "farol_vc", "farol_pl"):
        for aba in ("Hoje", "Pendentes de marcação", "Até hoje"):
            assert (rid, aba) in br.EDICAO_SO_WEB
    assert ("tm_expositores", "Expositores") in br.EDICAO_SO_WEB

    chamadas = []

    class _FakeDialog:
        pass

    with patch.object(br.messagebox, "showinfo", side_effect=lambda t, m, **kw: chamadas.append((t, m))):
        br.DialogoChampions.salvar(_FakeDialog())
    assert chamadas == [("Parâmetros das campanhas", br.MSG_EDICAO_SO_WEB)]


def test_RN_GER_016_champions_7_passos_e_corte_256kb(tmp_path):
    """Critério 8: gravação dos parâmetros das campanhas em 7 passos (§10.9.5),
    arquivo sem chave do PADRAO, sha velho, validar falhando, equipe_mes isolada
    e corte acima de 256 KB com AVISO_PARAMETROS_FORA."""
    (tmp_path / "RELATORIOS").mkdir()
    opcoes = ba.opcoes_edicao_web(RAIZ)
    opcoes["_hoje"] = HOJE_CAMP

    cfg_parcial = {
        "trava_pct": 80.0,
        "equipes_mes": {"2026-07": [{"vendedor": "VENDEDOR FICTICIO", "meta": 1000.0}]},
    }
    arq_cfg = tmp_path / "champions_config.json"
    arq_cfg.write_text(json.dumps(cfg_parcial, ensure_ascii=False), encoding="utf-8")
    orig_bytes = arq_cfg.read_bytes()

    par = ba.parametros_edicao_web(
        tmp_path,
        {"_champions": {"competencia": "2026-11", "vendedores": [], "supervisores": [], "semanas": []}},
        2026, 11,
    )
    assert par is not None
    sec_pontos = next(s for s in par["secoes"] if s["secao"] == "pontos")
    sec_eq = next(s for s in par["secoes"] if s["secao"] == "equipe_mes")

    # 1. sha velho -> frase fixa
    st, mot = ba.aplicar_edicao_web(tmp_path, {
        "rid": "vc_champions", "tabela": "Parâmetros das campanhas", "modulo": "champions",
        "chave": "pontos", "usuario": "admin.teste",
        "valores": {"valor": json.dumps(sec_pontos["valor"]), "competencia": "2026-11"},
        "antes": {"sha": "deadbeef00000000", "valor": json.dumps(sec_pontos["valor"])},
    }, opcoes)
    assert st == "erro" and mot == ba.MOTIVO_PARAMETROS_MUDOU_WEB

    # 2. validar falhando (trava_pct 250) -> mensagem do PC
    invalido = dict(sec_pontos["valor"], trava_pct=250.0)
    st, mot = ba.aplicar_edicao_web(tmp_path, {
        "rid": "vc_champions", "tabela": "Parâmetros das campanhas", "modulo": "champions",
        "chave": "pontos", "usuario": "admin.teste",
        "valores": {"valor": json.dumps(invalido), "competencia": "2026-11"},
        "antes": {"sha": sec_pontos["sha"], "valor": json.dumps(sec_pontos["valor"])},
    }, opcoes)
    assert st == "erro" and "trava_pct: entre 0 e 200%" in mot

    # 3. gravação válida da seção pontos (80 -> 85) + cópia antes + alterado_por
    antes_outras = {
        s["secao"]: json.dumps(s["valor"], sort_keys=True, ensure_ascii=False)
        for s in par["secoes"] if s["secao"] != "pontos"
    }
    valido = dict(sec_pontos["valor"], trava_pct=85.0)
    st, mot = ba.aplicar_edicao_web(tmp_path, {
        "rid": "vc_champions", "tabela": "Parâmetros das campanhas", "modulo": "champions",
        "chave": "pontos", "usuario": "admin.teste",
        "valores": {"valor": json.dumps(valido), "competencia": "2026-11"},
        "antes": {"sha": sec_pontos["sha"], "valor": json.dumps(sec_pontos["valor"])},
    }, opcoes)
    assert st == "aplicada", mot
    copia = tmp_path / "RELATORIOS" / "_EDICOES_WEB" / "ANTES" / "2026-11-24_champions_config.json"
    assert copia.is_file() and copia.read_bytes() == orig_bytes

    cfg_pos = bc.ler(tmp_path)
    assert cfg_pos["trava_pct"] == 85.0
    assert cfg_pos["alterado_por"] == "web:admin.teste"
    par_pos = ba.parametros_edicao_web(
        tmp_path,
        {"_champions": {"competencia": "2026-11", "vendedores": [], "supervisores": [], "semanas": []}},
        2026, 11,
    )
    for s in par_pos["secoes"]:
        if s["secao"] != "pontos":
            assert json.dumps(s["valor"], sort_keys=True, ensure_ascii=False) == antes_outras[s["secao"]]

    # 4. equipe_mes altera só 2026-11; 2026-07 permanece intocado
    nova_eq = [{"regiao": "AM", "supervisor": "SUP FICTICIO", "cod": "000091",
                "vendedor": "VEND FICTICIO", "meta": 50000.0}]
    st, mot = ba.aplicar_edicao_web(tmp_path, {
        "rid": "vc_champions", "tabela": "Parâmetros das campanhas", "modulo": "champions",
        "chave": "equipe_mes", "usuario": "admin.teste",
        "valores": {"valor": json.dumps(nova_eq), "competencia": "2026-11"},
        "antes": {"sha": sec_eq["sha"], "valor": json.dumps(sec_eq["valor"])},
    }, opcoes)
    assert st == "aplicada", mot
    cfg_pos2 = bc.ler(tmp_path)
    assert cfg_pos2["equipes_mes"]["2026-11"] == nova_eq
    assert cfg_pos2["equipes_mes"]["2026-07"] == [{"vendedor": "VENDEDOR FICTICIO", "meta": 1000.0}]

    # 5. corte acima de 256 KB
    farol_grande = {
        "avisos": [], "tabelas": [{"titulo": "Vendedores"}],
        "parametros_edicao": {"grande": "x" * 270_000},
    }
    limpo, _avs = ba._limitar_anexos_web("vc_champions", farol_grande)
    assert "parametros_edicao" not in limpo
    assert ba.AVISO_PARAMETROS_FORA in limpo["avisos"]
    assert limpo["tabelas"] == [{"titulo": "Vendedores"}]
    assert bd.VERSAO == 27
