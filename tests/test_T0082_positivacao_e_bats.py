"""T-0082 e T-0083: ajustes de 02/12 no meta_nucleo, relatorios_nucleo,
bap_visual, .venv nos .bat, envio web sem regerar (--so-enviar-web) e
desativacao do BAP Ajuda no robo.

Sem dados pessoais nem planilhas reais (regra 6): usa apenas codigos e nomes
ficticios em memoria e tmp_path.
"""
import sys
from datetime import date
from pathlib import Path
from types import SimpleNamespace

import pytest
from openpyxl import load_workbook

import bap_visual as bv
import meta_nucleo as mn
import relatorios_nucleo as rn

RAIZ = Path(__file__).resolve().parent.parent


def _cliente(cod_cli: str, cod_vend: str, vend: str, cod_sup: str, sup: str,
             cod_ger: str, ger: str, zona: str, meta: float = 100.0):
    return {
        "chave": f"{cod_cli}-01",
        "cod_cliente": cod_cli,
        "loja": "01",
        "cliente": f"{cod_cli} - CLIENTE FICTICIO {cod_cli}",
        "fantasia": f"FANTASIA {cod_cli}",
        "gerente": ger,
        "cod_gerente": cod_ger,
        "supervisor": sup,
        "cod_supervisor": cod_sup,
        "vendedor": vend,
        "cod_vendedor": cod_vend,
        "vendedor_ativo": True,
        "zona": f"ZONA {zona}",
        "cod_zona": zona,
        "segmento": "AUTOCENTER",
        "uf": "AM",
        "cidade": "MANAUS",
        "bairro": "CENTRO",
        "curva": "A",
        "fat_m3m": meta,
        "fat_m6m": meta,
        "visitas": 0,
        "visitas_deposito": 0,
        "visitas_total": 0,
        "so_no_deposito": False,
        "peso": 1.0,
        "meta": meta,
        "meta_rh": meta,
        "meta_calculada": meta,
        "meta_visita": 2.0,
        "conta_positivacao": 1,
        "meta_positivacao": 1.0,
        "real_pecas": 0.0,
        "ajustado": False,
        "faixa": "piso",
        "conta_na_meta": True,
        **{f"meta_{k}": (meta if k == "pecas" else 0.0)
           for k, _, _ in mn.CATEGORIAS},
    }


def _dados_cenario():
    hoje = date(2026, 11, 19)
    d_ontem = date(2026, 11, 18)
    clientes = [
        _cliente("C1", "000101", "VENDEDOR FICTICIO 1",
                 "000010", "SUPERVISOR A", "000001", "GERENTE ALFA", "Z-A"),
        _cliente("C2", "000102", "VENDEDOR FICTICIO 2",
                 "000010", "SUPERVISOR A", "000001", "GERENTE ALFA", "Z-A"),
        _cliente("C3", "000201", "VENDEDOR FICTICIO 3",
                 "000020", "SUPERVISOR B", "000001", "GERENTE ALFA", "Z-B"),
    ]
    resultado = {
        "clientes": clientes,
        "recortes": {
            r: mn._montar_recortes(clientes, {}, {})[r]
            for r in mn.RECORTES
        },
        "total": {"meta_rh": 300.0},
        "mes": "NOV/2026",
        "competencia": "2026-11",
    }

    def venda(pecas=0.0, bat=0.0, lub=0.0, pneu=0.0, dia=d_ontem):
        tot = pecas + bat + lub + pneu
        return {
            "faturado": tot, "devolvido": 0.0, "liquido": tot,
            "real_pecas": pecas, "real_bateria": bat,
            "real_lubrificante": lub, "real_pneu": pneu,
            "pecas_por_dia": {dia: pecas} if pecas else {},
            "qtd_notas": 1,
        }

    v1_c1 = venda(pecas=100.0)
    v2_c1 = venda(bat=50.0)
    v3_c3 = venda(pecas=80.0)
    v9_c2 = venda(pecas=200.0)
    v9_c9 = venda(lub=300.0)
    v9_c1 = venda(lub=25.0)
    realizado = {
        "competencia": "2026-11",
        "arquivo": "",
        "clientes": {
            "C1": {
                **venda(pecas=100.0, bat=50.0, lub=25.0),
                "liquido_por_dia": {d_ontem: 175.0},
                "vendedor_da_nota": "000101, 000102, 000999",
                "positivou": 1,
                "por_vend": {
                    "000101": v1_c1, "000102": v2_c1, "000999": v9_c1},
            },
            "C2": {
                **venda(pecas=200.0),
                "liquido_por_dia": {d_ontem: 200.0},
                "vendedor_da_nota": "000999", "positivou": 1,
                "por_vend": {"000999": v9_c2},
            },
            "C3": {
                **venda(pecas=80.0),
                "liquido_por_dia": {d_ontem: 80.0},
                "vendedor_da_nota": "000201", "positivou": 1,
                "por_vend": {"000201": v3_c3},
            },
            "C9": {
                **venda(lub=300.0),
                "liquido_por_dia": {d_ontem: 300.0},
                "vendedor_da_nota": "000999", "positivou": 1,
                "por_vend": {"000999": v9_c9},
            },
        },
        "por_vendedor": {
            "000101": dict(v1_c1, qtd_notas=1),
            "000102": dict(v2_c1, qtd_notas=1),
            "000201": dict(v3_c3, qtd_notas=1),
            "000999": {
                "faturado": 525.0, "devolvido": 0.0, "liquido": 525.0,
                "real_pecas": 200.0, "real_bateria": 0.0,
                "real_lubrificante": 325.0, "real_pneu": 0.0,
                "pecas_por_dia": {d_ontem: 200.0}, "qtd_notas": 3,
            },
        },
    }
    zonas_sup = {
        "SUPERVISOR A": {"cod": "000010", "zonas": {"Z-A"}},
        "SUPERVISOR B": {"cod": "000020", "zonas": {"Z-B"}},
    }
    return hoje, resultado, realizado, zonas_sup


def _cenario_acompanhar(com_zonas=True):
    hoje, resultado, realizado, zonas_sup = _dados_cenario()
    return mn.acompanhar(
        resultado, realizado, hoje=hoje,
        zonas_supervisor=(zonas_sup if com_zonas else {}))


def test_T0082_clientes_positivados_distintos():
    assert mn.clientes_positivados_distintos([{"nome": "SEM CHAVE"}]) is None
    assert mn.clientes_positivados_distintos([
        {"clientes_positivados": ["C1", "C2"]},
        {"clientes_positivados": None},
        {"clientes_positivados": ["C2", "C3"]},
    ]) == {"C1", "C2", "C3"}


def test_T0082_gerente_unico_sobe_fora_do_planner():
    equipe_um = {
        "000101": {"gerente": "GERENTE ALFA", "supervisor": "SUP A",
                   "cod_vendedor": "000101"},
        "000102": {"gerente": "(sem gerente)", "supervisor": "SUP B",
                   "cod_vendedor": "000102"},
    }
    assert mn._gerente_unico(equipe_um) == "GERENTE ALFA"
    ch = mn._chaves_do_vendedor("000999", equipe_um)
    assert ch["gerente"] == "GERENTE ALFA"
    assert ch["supervisor"] == mn.FORA_DO_PLANNER
    assert ch["vendedor"] == "000999"

    equipe_dois = {
        "000101": {"gerente": "GERENTE ALFA"},
        "000201": {"gerente": "GERENTE BETA"},
    }
    assert mn._gerente_unico(equipe_dois) is None
    assert mn._chaves_do_vendedor("000999", equipe_dois)["gerente"] == \
        mn.FORA_DO_PLANNER


def test_T0082_acompanhar_fecha_totais_supervisor_gerente_e_positivacao_distinta():
    ac = _cenario_acompanhar(com_zonas=True)

    # Todos os recortes fecham o faturamento total (755) e real_pecas_b (380)
    for nivel in ("gerente", "supervisor", "vendedor"):
        tot = ac["totais"][nivel]
        assert tot["realizado"] == 755.0, nivel
        assert tot["real_pecas_b"] == 380.0, nivel
        # Positivacao distinta = C1, C2, C3, C9 (4 clientes), nunca 5 ou 6
        assert tot["positivados"] == 4, nivel
        assert tot["clientes_positivados"] == ["C1", "C2", "C3", "C9"], nivel

    # No vendedor a soma das linhas e 6 (C1 comprou de 3 codigos), distinta = 4
    assert ac["totais"]["vendedor"]["positivados_soma"] == 6

    # Em supervisor, as vendas de C1 (lub=25) e C2 (pecas=200) na zona Z-A
    # sobem para SUPERVISOR A e saem de (FORA DO PLANNER), que fica so com C9 (300)
    sups = {l["chave"]: l for l in ac["recortes"]["supervisor"]}
    assert sups["SUPERVISOR A"]["realizado"] == 375.0
    assert sups["SUPERVISOR A"]["clientes_positivados"] == ["C1", "C2"]
    assert sups["SUPERVISOR B"]["realizado"] == 80.0
    assert sups["SUPERVISOR B"]["clientes_positivados"] == ["C3"]
    assert sups[mn.FORA_DO_PLANNER]["realizado"] == 300.0
    assert sups[mn.FORA_DO_PLANNER]["clientes_positivados"] == ["C9"]

    # Mesmo sem zonas_supervisor, cliente positivado por equipe nao duplica em (FORA DO PLANNER)
    ac_sem_zonas = _cenario_acompanhar(com_zonas=False)
    sups_sem = {l["chave"]: l for l in ac_sem_zonas["recortes"]["supervisor"]}
    assert "C1" not in sups_sem[mn.FORA_DO_PLANNER]["clientes_positivados"]
    assert sups_sem[mn.FORA_DO_PLANNER]["clientes_positivados"] == ["C2", "C9"]


def test_T0082_exportar_rh_excel_e_pdf_usam_positivacao_distinta(
        monkeypatch, tmp_path):
    ac = _cenario_acompanhar(com_zonas=True)
    ctx = SimpleNamespace(raiz=tmp_path, hoje=date(2026, 11, 19),
                          log=None, params={"ANO": "2026", "MÊS": "11"},
                          tabela={"itens": []}, base={"pessoas": {}})
    monkeypatch.setattr(rn, "meta_do_periodo", lambda c: {
        "competencia": "2026-11", "acomp": ac, "tem_rv": True})
    monkeypatch.setattr(rn, "_par_meta", lambda c: {})
    monkeypatch.setattr(rn, "_admissoes_do_planner", lambda c, comp: {})

    rel = rn.exportar_rh(ctx)
    vend = next(t for t in rel["tabelas"] if t["titulo"] == "Vendedores")
    idx = {c["nome"]: j for j, c in enumerate(vend["colunas"])}

    # Vendedor 000999 (fora do Planner) entra no bloco Vendedores com regra propria
    nomes_v = [l[idx["NOME"]] for l in vend["linhas"]]
    pos_999 = next(i for i, n in enumerate(nomes_v) if "000999" in str(n))
    assert vend["regras_excel"][pos_999] == \
        "código fora do Planner: sem meta e sem RV"

    # Total da tabela usa 4 clientes distintos e obs_total em fonte unica (sem duplicar em avisos)
    assert vend["total"][idx["POSIT. REAL"]] == 4
    assert vend["obs_total"] == (
        "positivação = 4 clientes distintos (soma das linhas 6: "
        "cliente que comprou de mais de uma pessoa conta uma vez no total)")
    assert not any("clientes distintos" in a for a in rel["avisos"])

    # Parcial de supervisor nao vaza aviso nem obs_total da tabela geral de Vendedores
    monkeypatch.setattr(rn, "vistas_escopo", lambda *a, **kw: [])
    parcial_sup = rn.exportar_rh(ctx, parcial={
        "cargo": "SUPERVISOR", "cod": "000010", "nome": "SUPERVISOR A"})
    assert not any("clientes distintos" in a for a in parcial_sup["avisos"])
    assert all("obs_total" not in t for t in parcial_sup["tabelas"])

    # Exportacao Excel preserva o inteiro 4, escreve OBS.: e ajusta altura da linha
    arq_xlsx = bv._exportar_excel_rv(rel, tmp_path / "rv_rh.xlsx")
    wb = load_workbook(arq_xlsx, data_only=False)
    ws = wb["REMUNERAÇÃO VARIÁVEL"]
    lin_v = next(r for r in range(1, ws.max_row + 1)
                 if ws.cell(r, 1).value == "VENDEDORES")
    lin_cab = lin_v + 2
    col_posit = next(c for c in range(1, ws.max_column + 1)
                     if ws.cell(lin_cab, c).value == "REAL"
                     and ws.cell(lin_cab - 1, c - 1).value == "POSITIVAÇÃO")
    col_obs = next(c for c in range(1, ws.max_column + 1)
                   if ws.cell(lin_cab, c).value == "OBS.:")
    lin_tot = next(r for r in range(lin_cab + 1, ws.max_row + 1)
                   if ws.cell(r, 1).value == "TOTAL")

    assert ws.cell(lin_tot, col_posit).value == 4
    assert ws.cell(lin_tot, col_obs).value == vend["obs_total"]
    assert (ws.row_dimensions[lin_tot].height or 0) >= 36
    wb.close()

    # Lista `total` curta em tabela avulsa nao dispara IndexError no Excel RV
    rel_curto = {
        "titulo": "Resultado da Equipe · RH",
        "competencia": "2026-11",
        "tabelas": [{
            "titulo": "Vendedores",
            "colunas": [
                {"nome": "NOME", "tipo": "texto"},
                {"nome": "POSIT. REAL", "tipo": "int"},
                {"nome": "TOTAL A PAGAR", "tipo": "moeda"},
            ],
            "linhas": [
                ["VENDEDOR 1", 2, 0.0],
                ["VENDEDOR 2", 2, 0.0],
            ],
            "total": ["TOTAL"],
        }],
    }
    assert bv._exportar_excel_rv(rel_curto, tmp_path / "curto.xlsx").exists()

    # Exportacao PDF com obs_total gera arquivo valido sem falha
    arq_pdf = bv.exportar_pdf(rel, tmp_path / "rv_rh.pdf")
    assert arq_pdf.exists() and arq_pdf.stat().st_size > 1000


def _assert_cadeia_python_enxuta(txt: str):
    p_local = txt.index(r"%LOCALAPPDATA%\BAP_TOOLS\.venv\Scripts\python.exe")
    p_pasta = txt.index(r"%PASTA%\.venv\Scripts\python.exe")
    p_py312 = txt.index("py -3.12")
    p_py3 = txt.index("py -3 -V")
    p_py_fallback = txt.index('set "PYTHON=python"')
    assert p_local < p_pasta < p_py312 < p_py3 < p_py_fallback
    comandos = [
        ln for ln in txt.splitlines()
        if ln.strip() and not ln.lstrip().lower().startswith("rem ")
    ]
    assert all("(" not in ln and ")" not in ln for ln in comandos)


def test_T0082_atualizar_do_github_bat_prioriza_venv_e_invoca_uma_vez():
    txt = (RAIZ / "ATUALIZAR_DO_GITHUB.bat").read_text(encoding="utf-8")
    _assert_cadeia_python_enxuta(txt)
    assert txt.count("atualizar_do_github.py") == 2  # 1 comentario + 1 execucao
    assert "%*" in txt
    assert "BAP_CODIGO" in txt


@pytest.mark.skipif(
    not (RAIZ / "ENVIAR_SITE_SEM_VPN.bat").exists(),
    reason="aguarda merge do PR modulo-robo apos governanca",
)
def test_T0082_enviar_site_sem_vpn_bat_prioriza_venv_e_sem_blocos_parentizados():
    import bap_automation as ba

    txt = (RAIZ / "ENVIAR_SITE_SEM_VPN.bat").read_text(encoding="utf-8")
    _assert_cadeia_python_enxuta(txt)
    if hasattr(ba, "modo_so_enviar_web"):
        assert txt.count("--so-enviar-web --espelho") == 1
        assert "--sem-baixar" not in txt
    else:
        assert txt.count("--sem-baixar --espelho") == 1
    assert "Pacote web" not in txt
    assert "CODIGO" in txt


def _bap_t0083():
    import bap_automation as ba

    if not hasattr(ba, "modo_so_enviar_web"):
        pytest.skip("aguarda merge do PR modulo-robo T-0083")
    return ba


def test_T0083_bap_ajuda_desativado_por_padrao_nao_executa_subprocesso(monkeypatch):
    ba = _bap_t0083()
    assert ba.SINCRONIZAR_BAP_AJUDA is False
    chamou = []
    monkeypatch.setattr(ba, "_rodar_bap_ajuda", lambda *a, **k: chamou.append(a))
    res = ba.sincronizar_bap_ajuda()
    assert res["rodou"] is False
    assert res["motivo"] == "desativado"
    assert chamou == []


def test_T0083_modo_so_enviar_web_chama_so_passo_pacote_web_sem_regerar(monkeypatch):
    ba = _bap_t0083()
    chamadas = []

    def falso_passo(simular_pacote=False):
        chamadas.append(simular_pacote)
        return {"enviado": True, "kb": 42}

    monkeypatch.setattr(ba, "passo_pacote_web", falso_passo)
    monkeypatch.setattr(ba, "executar", lambda *a, **k: (_ for _ in ()).throw(
        AssertionError("nao deveria chamar executar")))
    monkeypatch.setattr(ba, "gerar_dados_relatorios", lambda *a, **k: (_ for _ in ()).throw(
        AssertionError("nao deveria regerar dados dos relatorios")))

    assert ba.modo_so_enviar_web() == 0
    assert chamadas == [False]

    monkeypatch.setattr(ba, "passo_pacote_web", lambda simular_pacote=False: {"enviado": False, "pulado": True})
    assert ba.modo_so_enviar_web() == 1

    monkeypatch.setattr(ba, "passo_pacote_web", lambda simular_pacote=False: {"enviado": False, "kb": 42})
    assert ba.modo_so_enviar_web() == 1

    monkeypatch.setattr(ba, "passo_pacote_web", lambda simular_pacote=False: {"erro": "sem rede"})
    assert ba.modo_so_enviar_web() == 1

    monkeypatch.setattr(ba, "passo_pacote_web", lambda simular_pacote=False: {"simulado": "/tmp/x.json", "kb": 12})
    assert ba.modo_so_enviar_web(simular_pacote=True) == 0


def test_T0083_main_despacha_so_enviar_web_sem_chamar_executar(monkeypatch):
    ba = _bap_t0083()
    chamadas = []
    monkeypatch.setattr(ba, "garantir_pastas_locais", lambda: None)
    monkeypatch.setattr(ba, "configurar_log", lambda *a, **k: None)
    monkeypatch.setattr(ba, "modo_so_enviar_web", lambda sim=False: chamadas.append(sim) or 0)
    monkeypatch.setattr(ba, "executar", lambda *a, **k: (_ for _ in ()).throw(
        AssertionError("main com --so-enviar-web nao deve chamar executar")))
    monkeypatch.setattr(sys, "argv", ["bap_automation.py", "--so-enviar-web"])
    assert ba.main() == 0
    assert chamadas == [False]

