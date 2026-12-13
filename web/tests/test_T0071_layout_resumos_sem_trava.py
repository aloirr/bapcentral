"""T-0071 (pedidos do Alexandre em 04/12/2026, simulação visual aprovada):
1. Faixa verde sem encavalamento de KPIs (grade CSS, detalhe em linha própria com ellipsis e title) e tabela sem cortar nomes.
2. Teto rígido de no máximo 5 gráficos decentes em TODOS os Resumos (não só LOTE2), com Dia · Semana · Mês no mesmo cartão,
   visão inicial automática com dados e grade MENOS É MAIS de 6 colunas (3 em cima + 2 largos 50%/50% embaixo).
3. Fim da trava de recado do Alexandre na Sincronização de Visitas: dado pessoal é mascarado sem gravar nem pausar,
   e qualquer pausa (inclusive DADO_PESSOAL herdada do disco) é retomada pelo admin em 1 clique.
"""
from __future__ import annotations

import base64
import gzip
import hashlib
import io
import json
import re
import zipfile
from pathlib import Path

from conftest import postar, token_form

from app import VERSAO, render, visitas

CSS = Path(__file__).resolve().parents[1] / "app" / "static" / "estilo.css"


def _barras(titulo: str, vals: list[int], rotulos: list[str] | None = None) -> dict:
    rots = rotulos or [f"M{i + 1}" for i in range(len(vals))]
    return {
        "tipo": "barras",
        "grafico": {
            "titulo": titulo,
            "rotulos": rots,
            "formato": "num",
            "series": [{"nome": "Real", "valores": vals, "cor": "#7DB46A"}],
        },
    }


def _hbarras(titulo: str, itens: list[tuple[str, int]]) -> dict:
    return {
        "tipo": "hbarras",
        "titulo": titulo,
        "rotulos": [r for r, _ in itens],
        "valores": [v for _, v in itens],
        "formato": "moeda",
    }


def _xlsx_minimo(textos: tuple[str, ...]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        celulas = "".join(f'<c r="A{i + 1}" t="inlineStr"><is><t>{t}</t></is></c>' for i, t in enumerate(textos))
        z.writestr("xl/worksheets/sheet1.xml", f'<?xml version="1.0"?><worksheet><sheetData><row r="1">{celulas}</row></sheetData></worksheet>')
    return buf.getvalue()


# ------------------------------------------------------------------ 1. Faixa verde e CSS MENOS É MAIS
def test_T0071_css_faixa_grid_e_grade_5_graficos_sem_hex_fora_do_root():
    css = CSS.read_text(encoding="utf-8")
    fora = css[css.index("\n}") + 2:]
    assert not re.findall(r"#[0-9A-Fa-f]{3,8}\b", fora)
    assert "minmax(165px,1fr)" not in css
    assert ".bc3-ks{display:grid;grid-template-columns:repeat(auto-fit,minmax(148px,1fr))" in css
    assert ".bc3 .graficos{display:grid;grid-template-columns:repeat(6,minmax(0,1fr))" in css
    assert ".bc3 .graficos>.graf:nth-last-child(2):nth-child(3n+1),.bc3 .graficos>.graf:last-child:nth-child(3n+2){grid-column:span 3}" in css
    assert VERSAO == "0.28.0"


# ------------------------------------------------------------------ 2. Teto rígido de 5 gráficos em TODOS os Resumos
def test_T0071_todos_os_resumos_agrupam_periodos_e_limitam_a_5_graficos():
    blocos_pedidos = [
        _barras("Pedidos · dia a dia · DEZ/26", [1, 0, 0]),
        _barras("Pedidos · semana a semana · DEZ/26", [10, 20, 30]),
        _barras("Pedidos · mês a mês (12 meses)", [100, 120, 140, 160]),
        _barras("Faturamento · dia a dia · DEZ/26", [0, 0]),
        _barras("Faturamento · semana a semana · DEZ/26", [50, 80, 90]),
        _barras("Faturamento · mês a mês (12 meses)", [200, 300, 400]),
        _barras("SLA médio · dia a dia · DEZ/26", [2, 3, 1]),
        _barras("SLA médio · semana a semana · DEZ/26", [2, 2, 1]),
        _barras("SLA médio · mês a mês (12 meses)", [6, 5, 4, 2]),
        _barras("Por filial: SLA médio", [3, 2, 1, 1], ["AM", "PA", "RR", "RO"]),
        _hbarras("Pedidos em aberto por vendedor", [("Vendedor 01", 12000), ("Vendedor 02", 4000)]),
        _hbarras("Gráfico excedente 6", [("Item A", 500), ("Item B", 200)]),
        _hbarras("Gráfico excedente 7", [("Item C", 300), ("Item D", 100)]),
    ]
    rel = {"titulo": "Farol de Pedidos", "kpis": [{"rotulo": "Pedidos", "valor": "96"}], "painel": {"blocos": blocos_pedidos}}
    tela = render.farol_para_tela(rel, rid="pv_pedidos")
    graficos = [b for b in tela["blocos"] if b["tipo"] in ("periodos", "barras", "hbarras")]
    assert len(graficos) == render.MAX_GRAFICOS_RESUMO == 5
    periodos = [b for b in graficos if b["tipo"] == "periodos"]
    assert len(periodos) == 3
    # Pedidos e Faturamento tinham <= 1 ponto no Dia: abrem direto em Mês (índice 2)
    assert periodos[0]["padrao_idx"] == 2
    assert periodos[1]["padrao_idx"] == 2
    # SLA tinha 3 pontos no Dia: mantém índice 0
    assert periodos[2]["padrao_idx"] == 0


def test_T0071_farol_markup_fora_de_lote2_respeita_teto_de_5_graficos_no_html(admin):
    blocos = [_barras(f"Indicador {i + 1}", [10 + i, 20 + i, 30 + i]) for i in range(9)]
    pacote = {
        "versao_contrato": 1,
        "gerado_em": "2026-12-04T21:30:00-04:00",
        "ano": 2026,
        "mes": 12,
        "relatorios": {
            "vc_markup": {
                "forma": "farol",
                "titulo": "Farol de Markup",
                "kpis": [
                    {"rotulo": "Markup", "valor": "42%", "detalhe": "Meta 40%"},
                    {"rotulo": "Margem", "valor": "29%", "detalhe": "Mês atual"},
                ],
                "painel": {"blocos": blocos},
                "tabelas": [],
            }
        },
    }
    assert postar(admin, pacote).status_code == 200
    html = admin.get("/farol/vc_markup").text
    assert 'title="Meta 40%"' in html
    assert html.count('<article class="graf') == 5


# ------------------------------------------------------------------ 3. Fim da trava de recado em Visitas (sem vazar dado pessoal)
def test_T0071_visitas_dado_pessoal_saneia_sem_pausar_e_sem_gravar_cpf(tmp_path):
    assert "DADO_PESSOAL" not in visitas.PAUSAM
    v = visitas.Visitas(tmp_path)
    r = v.conceder({"motivo": "agenda", "dias": ["20261204"]})
    xlsx = _xlsx_minimo(("RCA", "ENDERECO", "RUA EXEMPLO CPF 123.456.789-09", "OBSERVACAO"))
    corpo = {
        "versao": 1,
        "rodada": r["id"],
        "dia": "20261204",
        "baixado_em": "2026-12-04T18:00:00-04:00",
        "vendedores": 1,
        "erros_vendedor": 0,
        "equipe": {"filiais": {}, "supervisores": {}, "representantes": {}},
        "extras": {},
        "arquivos": [{
            "pasta": "001",
            "nome": "VISITA-001-04-12-2026-18-00.xlsx",
            "sha256": hashlib.sha256(xlsx).hexdigest(),
            "bytes": len(xlsx),
            "b64": base64.b64encode(xlsx).decode("ascii"),
        }],
    }
    bruto = json.dumps(corpo).encode("utf-8")
    resp = v.receber_lote(r["id"], "20261204", "application/json", "gzip", hashlib.sha256(bruto).hexdigest(), gzip.compress(bruto))
    assert resp["ok"] is True
    # Nunca pausa com DADO_PESSOAL
    assert v.trabalho()["pausado"] is None
    # E o arquivo salvo no disco NÃO contém o CPF nem a coluna proibida
    salvo_gz = v._arq_lote(resp["seq"]).read_bytes()
    salvo_json = json.loads(gzip.decompress(salvo_gz))
    xlsx_salvo = base64.b64decode(salvo_json["arquivos"][0]["b64"])
    assert visitas.achar_no_excel(xlsx_salvo) == []
    with zipfile.ZipFile(io.BytesIO(xlsx_salvo)) as z:
        xml = z.read("xl/worksheets/sheet1.xml").decode("utf-8")
    assert "123.456.789-09" not in xml and "OBSERVACAO" not in xml and "[removido]" in xml


def test_T0071_pausa_dado_pessoal_herdada_do_disco_retoma_em_1_clique_sem_recado(admin, amb):
    # 1B-01: estado.json legado de produção travado em DADO_PESSOAL destrava automaticamente na leitura
    vis_dir = amb / "visitas"
    vis_dir.mkdir(parents=True, exist_ok=True)
    estado = dict(visitas._ESTADO_VAZIO)
    estado["pausado"] = {"codigo": "DADO_PESSOAL", "desde": "2026-11-30T11:43:00-04:00"}
    (vis_dir / "estado.json").write_text(json.dumps(estado), encoding="utf-8")

    html_livre = admin.get("/visitas/atualizar").text
    assert 'id="bt-retomar"' not in html_livre
    assert json.loads((vis_dir / "estado.json").read_text(encoding="utf-8"))["pausado"] is None

    # E qualquer pausa ativa legítima (ex.: MAXIMA_SENHA) segue retomando em 1 clique sem recado
    estado_pausa = dict(visitas._ESTADO_VAZIO)
    estado_pausa["pausado"] = {"codigo": "MAXIMA_SENHA", "desde": "2026-11-30T11:43:00-04:00"}
    (vis_dir / "estado.json").write_text(json.dumps(estado_pausa), encoding="utf-8")

    html = admin.get("/visitas/atualizar").text
    assert 'id="bt-retomar"' in html
    assert 'name="recado"' not in html
    assert "Número do recado do Alexandre" not in html
    assert 'id="bt-retomar" type="submit" form="f-retomar" class="bt-principal">Retomar</button>' in html

    csrf = token_form(admin, "/visitas/atualizar")
    r = admin.post("/visitas/retomar", data={"csrf": csrf}, follow_redirects=True)
    assert r.status_code == 200 and "Retomado." in r.text
    novo_estado = json.loads((vis_dir / "estado.json").read_text(encoding="utf-8"))
    assert novo_estado["pausado"] is None
