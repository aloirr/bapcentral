"""T-0039 (contrato relatorio.md §10.14): o robô leva ao Painel Executivo do
site o filtro por supervisor e o mês anterior fechado.

Duas partes:

- **fictícia** (rápida): `relatorios_nucleo.montar` trocado por um montar de
  mentira, com nomes de supervisor 100% fictícios (regra 6). Cada número dos
  cartões carrega o recorte e o mês que o pediu ("<recorte>|<mês>|<aba>"),
  então "valor × regra" é conferir que o número veio do `montar` com os
  parâmetros certos (SUPERVISOR, UF, MÊS anterior);
- **real** (lenta, ~2 min): o `montar("vc_painel")` de verdade sobre as bases
  congeladas (20/11/2026), comparado com o `montar` do PC com SUPERVISOR e com
  o MÊS anterior. O histórico do Diretor é lido e gravado numa cópia
  temporária (RELATORIOS/ é congelado). Nenhum nome real vai a assert, log ou
  mensagem de erro: os supervisores reais são citados só pelo índice.

O repositório não tem marcação de teste lento; a parte real roda numa fixture
de módulo (uma montagem só para todos os testes dela).

Regras citadas: RN-GER-007 (mês fechado: sem "hoje" nem projeção), regra 6
(sem nome de supervisor no log). O filtro por supervisor não tem RN própria
no 03-regras.md (§10.14.6).
"""
import json
import logging
import types
from datetime import date, datetime, timedelta
from pathlib import Path

import pytest

import bap_automation as ba
import painel_diretor as pdr
import relatorios_nucleo as rn

RAIZ = Path(__file__).resolve().parent.parent
HOJE = date(2026, 11, 20)
SUPS = ["SUPERVISOR FICTÍCIO A", "SUPERVISOR FICTÍCIO B", "(SEM SUPERVISOR)"]
NOMES_FICTICIOS = ("FICTÍCIO", "FICTICIO", "SUPERVISOR X")
TITULOS_RRM = (("res", "Painel · resultado"), ("prod", "Painel · produtividade"),
               ("du", "Painel · por dia útil"))
MANAUS = timedelta(hours=-4)


# ------------------------------------------------------------ o montar fictício
def _tag(params: dict) -> str:
    recorte = params.get("SUPERVISOR") or params.get("UF") or "BAP"
    return f"{recorte}|{params.get('ANO')}-{params.get('MÊS')}"


def _rrm(vis, titulo, tag):
    return {"titulo": titulo, "kpis": [],
            "kpis_export": [{"rotulo": f"kpi {vis}", "valor": tag,
                             "detalhe": "", "cor": "ok"}],
            "painel": {"blocos": [{"tipo": "rrm", "visao": vis, "row": 0,
                                   "col": 0, "colspan": 3,
                                   "dados": {"comp": tag, "como_ler": "fictício",
                                             vis: [{"titulo": "Faturamento",
                                                    "valor": tag}],
                                             "sub": {vis: "sub"}}}]}}


def _vc_painel(params, sups=None):
    tag = _tag(params)
    paineis = [_rrm(v, t, tag) for v, t in TITULOS_RRM]
    for titulo, chave in ba.PAINEIS_WEB:
        paineis.append({
            "titulo": titulo,
            "kpis": [{"rotulo": "Faturamento líquido", "valor": f"{tag}|{chave}",
                      "cor": "ok", "detalhe": ""}],
            "painel": {"blocos": [{"tipo": "insights",
                                   "linhas": [["info", f"frase {chave}"]]}]}})
    return {"titulo": "Visão comercial (fictício)", "paineis": paineis,
            "parametros": [
                {"nome": "UF", "valores": ["(todos)", "AM", "PA"],
                 "valor": "(todos)"},
                {"nome": "SUPERVISOR",
                 "valores": ["(todos)", *(SUPS if sups is None else sups)],
                 "valor": "(todos)"}]}


@pytest.fixture
def ficticio(monkeypatch, tmp_path):
    """montar de mentira + cache na pasta do teste; `chamadas` = params."""
    estado = types.SimpleNamespace(chamadas=[], quebra=set(), sups=None,
                                   relogio=None, cache=tmp_path / "cache")

    def _montar(rid, pasta, hoje=None, params=None, **_kw):
        params = dict(params or {})
        estado.chamadas.append((rid, params))
        if estado.relogio is not None:
            estado.relogio[0] += 100.0           # cada montar "leva" 100 s
        if params.get("SUPERVISOR") in estado.quebra:
            raise RuntimeError("quebrou (fictício)")
        return _vc_painel(params, estado.sups)
    monkeypatch.setattr(rn, "montar", _montar)
    monkeypatch.setattr(ba, "_pasta_cache_web", lambda: estado.cache)
    monkeypatch.setattr(ba, "_ufs_do_parametro_web", lambda r: ["AM"])
    return estado


def _extras(estado, ano=2026, mes=11, hoje=HOJE, **kw):
    rel = _vc_painel({"ANO": str(ano), "MÊS": str(mes)}, estado.sups)
    return ba.montar_extras_painel_web(rel, RAIZ, ano, mes, hoje=hoje,
                                       pasta_cache=estado.cache, **kw)


def _pacote(estado, extras, ano=2026, mes=11):
    pm = {"ANO": str(ano), "MÊS": str(mes)}
    res = {"vc_painel": _vc_painel(pm, estado.sups),
           "vc_painel_uf": {"AM": {"paineis": _vc_painel(
               dict(pm, UF="AM"))["paineis"]}}, **extras}
    return ba.montar_pacote_web(res, ano, mes,
                                datetime(2026, 11, 20, 8, 0))["relatorios"][
                                    "vc_painel"]


def _manaus_iso(txt) -> bool:
    d = datetime.fromisoformat(txt)
    return d.utcoffset() == MANAUS


def _todos_avisos(vp):
    return list(vp.get("avisos") or []) + list(
        (vp.get("mes_anterior") or {}).get("avisos") or [])


# =============================================== supervisores (§10.14.1)
def test_T0039_supervisores_na_ordem_do_pc_sem_todos_nem_repeticao():
    r = {"parametros": [
        {"nome": "UF", "valores": ["AM"]},
        {"nome": "SUPERVISOR", "valores": [
            "(todos)", "SUPERVISOR FICTÍCIO B", ("SUPERVISOR FICTÍCIO A",),
            "SUPERVISOR FICTÍCIO B", "_INTERNO", "", "   ", "X" * 61, "Y" * 60,
            7, "(SEM SUPERVISOR)"]}]}
    assert ba._supervisores_do_parametro_web(r) == [
        "SUPERVISOR FICTÍCIO B", "SUPERVISOR FICTÍCIO A", "Y" * 60,
        "(SEM SUPERVISOR)"]
    assert ba._supervisores_do_parametro_web({}) == []
    assert ba._supervisores_do_parametro_web(None) == []


def test_T0039_supervisores_acima_de_30_corta_e_avisa(ficticio, caplog):
    ficticio.sups = [f"SUPERVISOR FICTÍCIO {i:02d}" for i in range(35)]
    cortados = []
    r = _vc_painel({"ANO": "2026", "MÊS": "11"}, ficticio.sups)
    assert ba.MAX_RECORTES_WEB == 30
    assert ba._supervisores_do_parametro_web(r, cortados) == ficticio.sups[:30]
    assert cortados == [35]
    with caplog.at_level(logging.DEBUG, logger=ba.log.name):
        ext = _extras(ficticio)
    # os 30 primeiros na ordem do PC, montados com o filtro do PC
    assert list(ext["vc_painel_sup"]) == ficticio.sups[:30]
    sup_chamados = [p["SUPERVISOR"] for _r, p in ficticio.chamadas
                    if "SUPERVISOR" in p and p["MÊS"] == "11"]
    assert sup_chamados == ficticio.sups[:30]
    assert ba.AVISO_SUPERVISORES_CORTADOS in ext["vc_painel_avisos"]
    vp = _pacote(ficticio, ext)
    assert vp["supervisores"] == ficticio.sups[:30]
    assert set(vp["por_supervisor"]) == set(ficticio.sups[:30])
    assert vp["avisos"].count(ba.AVISO_SUPERVISORES_CORTADOS) == 1
    assert ba.AVISO_SUPERVISORES_CORTADOS == (
        "Filtro por supervisor só com os 30 primeiros. Veja os outros no PC.")
    assert "35 supervisores" in caplog.text            # só a contagem
    assert not any(n in caplog.text for n in NOMES_FICTICIOS)


def test_T0039_supervisores_acima_de_30_no_mes_anterior_avisa(ficticio):
    ficticio.sups = [f"SUPERVISOR FICTÍCIO {i:02d}" for i in range(35)]
    vp = _pacote(ficticio, _extras(ficticio))
    assert len(vp["mes_anterior"]["supervisores"]) == 30
    assert ba.AVISO_SUPERVISORES_CORTADOS in (vp["mes_anterior"].get("avisos")
                                              or [])


def test_T0039_por_supervisor_so_nas_abas_do_filtro(ficticio):
    """§10.14.1: só as 6 abas de _PAINEIS_UF_WEB; as 3 RRM e as 3 so_bap
    (visitas, preco, inadimplencia) são da BAP inteira no PC."""
    assert ba._PAINEIS_UF_WEB == {"resumo", "faturamento", "volume",
                                  "positivacao", "itens", "markup"}
    vp = _pacote(ficticio, _extras(ficticio))
    assert vp["supervisores"] == SUPS
    for s in SUPS:
        corpo = vp["por_supervisor"][s]
        assert set(corpo) == {"paineis"}                  # sem `abas` (RRM)
        assert set(corpo["paineis"]) == ba._PAINEIS_UF_WEB
        for chave, aba in corpo["paineis"].items():
            assert set(aba) == {"kpis", "painel"}          # = recortes[UF]
            # valor × regra: o número é o do montar com SUPERVISOR=s no mês
            assert aba["kpis"][0]["valor"] == f"{s}|2026-11|{chave}"
    for chave in ("visitas", "preco", "inadimplencia"):
        assert vp["paineis"][chave].get("so_bap") is True
    # a forma é a mesma dos recortes por estado (T-0022)
    assert set(vp["paineis"]["faturamento"]["recortes"]["AM"]) == {"kpis",
                                                                   "painel"}


def test_T0039_supervisor_sem_painel_sai_tambem_da_lista():
    r_sup = {"SUPERVISOR FICTÍCIO A": _vc_painel({"SUPERVISOR": "SUPERVISOR FICTÍCIO A",
                                                   "ANO": "2026", "MÊS": "11"}),
             "SUPERVISOR FICTÍCIO B": {"paineis": [{"titulo": "Preço",
                                                    "kpis": []}]},
             "SUPERVISOR X": "nao_e_dict"}
    b = ba.bloco_por_supervisor_web(r_sup)
    assert b["supervisores"] == ["SUPERVISOR FICTÍCIO A"]
    assert set(b["por_supervisor"]) == {"SUPERVISOR FICTÍCIO A"}
    assert ba.bloco_por_supervisor_web({}) == {}
    assert ba.bloco_por_supervisor_web(None) == {}


def test_T0039_falha_de_um_supervisor_deixa_o_resto_seguir(ficticio, caplog):
    ficticio.quebra = {"SUPERVISOR FICTÍCIO B"}
    with caplog.at_level(logging.DEBUG, logger=ba.log.name):
        ext = _extras(ficticio)
    vp = _pacote(ficticio, ext)
    assert vp["supervisores"] == ["SUPERVISOR FICTÍCIO A", "(SEM SUPERVISOR)"]
    assert vp["mes_anterior"]["supervisores"] == vp["supervisores"]
    assert vp["mes_anterior"]["ano"] == 2026 and vp["mes_anterior"]["mes"] == 10
    assert "Painel por supervisor: 2 de 3 montados." in caplog.text
    assert not any(n in caplog.text for n in NOMES_FICTICIOS)


def test_T0039_falha_de_todo_o_por_supervisor_avisa_e_segue(ficticio,
                                                            monkeypatch):
    def _quebra(*_a, **_k):
        raise RuntimeError("x")
    monkeypatch.setattr(ba, "montar_por_supervisor_web", _quebra)
    vp = _pacote(ficticio, _extras(ficticio))
    assert "supervisores" not in vp and "por_supervisor" not in vp
    assert ba._aviso_painel_web(ba.AVISO_SUPERVISOR_FORA, "falha") in vp["avisos"]
    assert vp["mes_anterior"]["mes"] == 10                 # o resto segue


# ============================================= mês anterior (§10.14.1)
@pytest.mark.parametrize("ano,mes,esperado,rotulo", [
    (2027, 1, (2026, 12), "DEZ/2026"),
    (2026, 12, (2026, 11), "NOV/2026"),
    (2026, 11, (2026, 10), "OUT/2026"),
])
def test_T0039_mes_anterior_de_janeiro_e_dezembro(ficticio, ano, mes, esperado,
                                                  rotulo):
    assert pdr._mes_ant(ano, mes) == esperado
    vp = _pacote(ficticio, _extras(ficticio, ano, mes), ano, mes)
    ma = vp["mes_anterior"]
    assert (ma["ano"], ma["mes"]) == esperado and ma["rotulo"] == rotulo
    assert vp["rotulo"] == f"{rn.MESES_CURTOS[mes]}/{ano}"
    a, m = map(str, esperado)
    # valor × regra: os números do mês anterior vêm do montar com MÊS anterior
    assert ma["paineis"]["faturamento"]["kpis"][0]["valor"] == (
        f"BAP|{a}-{m}|faturamento")
    assert ma["paineis"]["faturamento"]["recortes"]["AM"]["kpis"][0][
        "valor"] == f"AM|{a}-{m}|faturamento"
    assert ma["por_supervisor"][SUPS[0]]["paineis"]["volume"]["kpis"][0][
        "valor"] == f"{SUPS[0]}|{a}-{m}|volume"
    assert ma["abas"]["resultado"]["kpis_export"][0]["valor"] == f"BAP|{a}-{m}"
    # e o mês atual segue o do pacote
    assert vp["paineis"]["faturamento"]["kpis"][0]["valor"] == (
        f"BAP|{ano}-{mes}|faturamento")
    assert ("vc_painel", {"ANO": a, "MÊS": m}) in ficticio.chamadas


def test_T0039_mes_anterior_forma_fechado_rotulo_montado_em(ficticio):
    vp = _pacote(ficticio, _extras(ficticio))
    ma = vp["mes_anterior"]
    assert ma["fechado"] is True
    assert ma["rotulo"] == "OUT/2026" and vp["rotulo"] == "NOV/2026"
    assert _manaus_iso(ma["montado_em"])                # ISO com -04:00
    assert "mes_anterior" not in ma                      # sem aninhado
    assert set(ma) <= {"ano", "mes", "fechado", "rotulo", "montado_em", "abas",
                       "paineis", "avisos", "supervisores", "por_supervisor"}
    assert set(ma["abas"]) == {"resultado", "produtividade", "por_dia_util"}
    assert set(ma["paineis"]) == {c for _t, c in ba.PAINEIS_WEB}
    json.dumps(vp, allow_nan=False)


def test_T0039_bloco_mes_anterior_puro():
    r = _vc_painel({"ANO": "2026", "MÊS": "10"})
    b = ba.bloco_mes_anterior_web(2026, 10, r, {}, {},
                                  montado_em="2026-11-20T06:41:00-04:00")
    assert b["montado_em"] == "2026-11-20T06:41:00-04:00"
    assert (b["ano"], b["mes"], b["fechado"], b["rotulo"]) == (2026, 10, True,
                                                               "OUT/2026")
    assert "supervisores" not in b and "por_supervisor" not in b
    sem = ba.bloco_mes_anterior_web(2026, 10, r)
    assert _manaus_iso(sem["montado_em"])                # o robô põe a hora
    assert ba.bloco_mes_anterior_web(2026, 10, None) == {}
    assert ba.bloco_mes_anterior_web(2026, 10, {"erro_montagem": "X"}) == {}


def test_T0039_aviso_mes_anterior_hora_nunca_em_avisos(ficticio):
    """§10.14.5: o AVISO_MES_ANTERIOR_HORA é da web (no `title` do carimbo);
    o robô nunca o põe em `avisos`."""
    cenarios = [_extras(ficticio), _extras(ficticio)]       # montado e do cache
    ficticio.sups = [f"SUPERVISOR FICTÍCIO {i:02d}" for i in range(35)]
    cenarios.append(_extras(ficticio, hoje=HOJE + timedelta(days=1)))
    for ext in cenarios:
        vp = _pacote(ficticio, ext)
        for a in _todos_avisos(vp):
            assert "montado em" not in a.lower(), a
    fora = ba._cortar_pacote_web({"relatorios": {"vc_painel": vp}}, teto_mb=0)
    for a in _todos_avisos(fora["relatorios"]["vc_painel"]):
        assert "montado em" not in a.lower(), a


def test_T0039_pacote_sem_extras_continua_como_antes(ficticio):
    """Sem as chaves do robô novo (resultados antigos), o vc_painel não ganha
    supervisores nem mes_anterior; só o `rotulo`."""
    vp = _pacote(ficticio, {})
    assert "supervisores" not in vp and "por_supervisor" not in vp
    assert "mes_anterior" not in vp and vp["rotulo"] == "NOV/2026"


# ===================================================== cache (§10.14.5)
def _contar_ant(estado, mes="10"):
    return sum(1 for _r, p in estado.chamadas
               if p == {"ANO": "2026", "MÊS": mes})


def test_T0039_cache_mes_anterior_refaz_com_marca_nova(ficticio, monkeypatch):
    e1 = _extras(ficticio)
    arq = ba._arquivo_cache_web(ficticio.cache, RAIZ)
    gravado = json.loads(arq.read_text(encoding="utf-8"))
    assert gravado["dia"] == HOJE.isoformat()
    assert gravado["marca"] == ba._marca_cache_web() == (
        f"{ba.WEB_PAINEL_MES_ANTERIOR_MARCA}/c1")
    assert gravado["bloco"] == e1["vc_painel_ant"]["bloco"]
    assert _contar_ant(ficticio) == 1
    # mesma rodada do dia: reaproveita (nenhum montar do mês anterior)
    e2 = _extras(ficticio)
    assert _contar_ant(ficticio) == 1
    assert e2["vc_painel_ant"]["bloco"] == e1["vc_painel_ant"]["bloco"]
    assert (e2["vc_painel_ant"]["bloco"]["montado_em"]
            == e1["vc_painel_ant"]["bloco"]["montado_em"])   # a hora do JSON
    # marca nova: refaz
    monkeypatch.setattr(ba, "WEB_PAINEL_MES_ANTERIOR_MARCA", "T0039-teste")
    _extras(ficticio)
    assert _contar_ant(ficticio) == 2
    _extras(ficticio)
    assert _contar_ant(ficticio) == 2                         # e guarda a nova
    # outra versao_contrato: refaz
    monkeypatch.setattr(rn, "VERSAO_CONTRATO", 2, raising=False)
    _extras(ficticio)
    assert _contar_ant(ficticio) == 3


def test_T0039_cache_mes_anterior_refaz_com_dia_ou_mes_novo(ficticio):
    _extras(ficticio)
    assert _contar_ant(ficticio) == 1
    _extras(ficticio, hoje=HOJE + timedelta(days=1))          # dia novo
    assert _contar_ant(ficticio) == 2
    # datetime também serve (a rodada passa datetime ou date)
    _extras(ficticio, hoje=datetime(2026, 11, 21, 9, 30))
    assert _contar_ant(ficticio) == 2
    # outro mês: o cache de OUT não serve para NOV (pacote de DEZ)
    assert ba._ler_cache_mes_anterior_web(ficticio.cache, RAIZ, date(2026, 11, 21),
                                          2026, 11) is None
    _extras(ficticio, 2026, 12, hoje=date(2026, 11, 21))
    assert _contar_ant(ficticio, "11") == 1      # NOV, o anterior de DEZ


@pytest.mark.parametrize("conteudo", ["{", "[]", '{"dia": 1}', "nulo",
                                      '{"dia": "2026-11-20", "bloco": 3}'])
def test_T0039_cache_ilegivel_refaz(ficticio, conteudo):
    ficticio.cache.mkdir(parents=True)
    (ba._arquivo_cache_web(ficticio.cache, RAIZ)).write_text(
        conteudo, encoding="utf-8")
    ext = _extras(ficticio)
    assert _contar_ant(ficticio) == 1 and ext["vc_painel_ant"]["mes"] == 10


def test_T0039_cache_nao_grava_mes_anterior_incompleto(ficticio, monkeypatch):
    def _uf_quebra(*_a, **_k):
        raise RuntimeError("x")
    monkeypatch.setattr(ba, "montar_por_uf_web", _uf_quebra)
    ext = _extras(ficticio)
    assert ext["vc_painel_ant"]["bloco"]["mes"] == 10        # vai no pacote
    assert not (ba._arquivo_cache_web(ficticio.cache, RAIZ)).exists()


def test_T0039_cache_fica_na_instalacao_do_robo(monkeypatch, tmp_path):
    instalacao = tmp_path / "robo-instalado"
    monkeypatch.setattr(ba, "PASTA_LOCAL", instalacao)
    assert ba._pasta_cache_web() == instalacao / ba.SUBPASTA_SISTEMA / "CACHE_WEB"


@pytest.mark.parametrize("worktree", [False, True])
def test_T0039_cache_no_repositorio_nao_le_nem_grava(ficticio, tmp_path, worktree):
    marcador = tmp_path / ".git"
    if worktree:
        marcador.write_text("gitdir: /outro/checkout", encoding="utf-8")
    else:
        marcador.mkdir()
        (marcador / "HEAD").write_text("ref: refs/heads/main\n", encoding="utf-8")
    primeira = _extras(ficticio)
    assert primeira["vc_painel_ant"]["bloco"]["fechado"]
    assert not ficticio.cache.exists()
    segunda = _extras(ficticio)
    assert segunda["vc_painel_ant"]["bloco"]["fechado"]
    assert _contar_ant(ficticio) == 2
    assert not ficticio.cache.exists()


def test_T0039_falha_do_mes_anterior_avisa_e_o_mes_atual_segue(ficticio,
                                                                 monkeypatch):
    original = rn.montar

    def _montar(rid, pasta, hoje=None, params=None, **kw):
        if (params or {}) == {"ANO": "2026", "MÊS": "10"}:
            raise RuntimeError("quebrou (fictício)")
        return original(rid, pasta, hoje=hoje, params=params, **kw)
    monkeypatch.setattr(rn, "montar", _montar)
    vp = _pacote(ficticio, _extras(ficticio))
    assert "mes_anterior" not in vp
    assert ba._aviso_painel_web(ba.AVISO_MES_ANTERIOR_FORA, "falha") in vp["avisos"]
    assert vp["supervisores"] == SUPS


# =================================================== trava de tempo (§10.14.5)
def test_T0039_trava_de_tempo_para_o_extra_e_avisa(ficticio, monkeypatch):
    ficticio.relogio = [0.0]
    monkeypatch.setattr(ba, "time", types.SimpleNamespace(
        monotonic=lambda: ficticio.relogio[0]))
    # cada montar "leva" 100 s; com 150 s, 2 supervisores montam e o 3º não
    ext = _extras(ficticio, limite_s=150)
    assert "vc_painel_sup" not in ext
    assert ext["vc_painel_avisos"] == [
        ba._aviso_painel_web(ba.AVISO_SUPERVISOR_FORA, "tempo"),
        ba._aviso_painel_web(ba.AVISO_MES_ANTERIOR_FORA, "tempo"),
        ba._aviso_painel_web(ba.AVISO_HISTORICO_FORA, "tempo", "set/26")]
    assert "vc_painel_ant" not in ext
    assert not any(p.get("MÊS") == "10" for _r, p in ficticio.chamadas)
    vp = _pacote(ficticio, ext)
    assert "supervisores" not in vp and "por_supervisor" not in vp
    assert ("Filtro por supervisor fora desta atualização (tempo). Veja no PC."
            in vp["avisos"])
    assert ("Mês anterior fora desta atualização (tempo). Veja no PC."
            in vp["avisos"])
    assert ("Histórico de set/26 fora desta atualização (tempo). Veja no PC."
            in vp["avisos"])
    # o mês atual (abas e paineis) nunca espera o extra
    assert set(vp["abas"]) == {"resultado", "produtividade", "por_dia_util"}
    assert vp["paineis"]["faturamento"]["kpis"][0]["valor"] == (
        "BAP|2026-11|faturamento")


def test_T0039_trava_de_tempo_no_meio_do_mes_anterior(ficticio, monkeypatch):
    ficticio.relogio = [0.0]
    monkeypatch.setattr(ba, "time", types.SimpleNamespace(
        monotonic=lambda: ficticio.relogio[0]))
    # 3 sup (300 s) + mês anterior (400 s) + AM (500 s): 1 sup do mês
    # anterior cabe antes de 550 s
    ext = _extras(ficticio, limite_s=550)
    assert "vc_painel_ant" not in ext
    assert ba._aviso_painel_web(ba.AVISO_MES_ANTERIOR_FORA, "tempo") in ext["vc_painel_avisos"]
    assert list(ext["vc_painel_sup"]) == SUPS
    # incompleto: não vai ao cache do dia
    assert not (ba._arquivo_cache_web(ficticio.cache, RAIZ)).exists()


def test_T0039_limite_padrao_10_min():
    assert ba.WEB_PAINEL_EXTRA_LIMITE_S == 600
    assert ba.WEB_PAINEL_POR_SUPERVISOR is True
    assert ba.WEB_PAINEL_MES_ANTERIOR is True


# ============================================= cortes por tamanho (§10.14.5)
def _vp_grande(ficticio, onde):
    vp = _pacote(ficticio, _extras(ficticio))
    lastro = "x" * 200_000
    if onde == "sup_ant":
        vp["mes_anterior"]["por_supervisor"][SUPS[0]]["lastro"] = lastro
    elif onde == "ant":
        vp["mes_anterior"]["lastro"] = lastro
    else:
        vp["por_supervisor"][SUPS[0]]["lastro"] = lastro
    return vp


def _mb(obj, folga=20_000):
    return (len(json.dumps(obj, ensure_ascii=False).encode("utf-8")) + folga
            ) / (1024 * 1024)


PG_SUP = "Filtro por supervisor fora desta atualização (pacote grande). Veja no PC."
PG_ANT = "Mês anterior fora desta atualização (pacote grande). Veja no PC."


@pytest.mark.parametrize("formato", [1, 2])
def test_T0039_corte_vc_painel_ordem(ficticio, formato, caplog):
    def cortar(vp, teto, incluir_anexo_no_orcamento=True):
        if formato == 1:
            pac = {"versao_contrato": 1, "relatorios": {
                "vc_painel": vp, "pl_inadimplencia": {
                    "titulo": "Inadimplência (fictício)",
                    "parciais": {"img": "y" * 300_000},
                    "tabelas": [{"titulo": "t", "linhas": [[1]]}]}}}
            if incluir_anexo_no_orcamento:
                teto += len(pac["relatorios"]["pl_inadimplencia"]["parciais"]["img"]) / (1024 * 1024)
            return ba._cortar_pacote_web(pac, teto_mb=teto)["relatorios"]
        return {"vc_painel": ba._cortar_farol_web("vc_painel", vp,
                                                  teto_mb=teto)}

    def mes_atual(vp):
        return {k: vp[k] for k in ("abas", "paineis", "rotulo")}

    # 1º corte: só os supervisores do mês anterior
    vp = _vp_grande(ficticio, "sup_ant")
    teto = _mb({k: v for k, v in vp.items() if k != "mes_anterior"}
               | {"mes_anterior": {k: v for k, v in vp["mes_anterior"].items()
                                   if k not in ("por_supervisor",
                                                "supervisores")}})
    out = cortar(vp, teto)["vc_painel"]
    assert "por_supervisor" not in out["mes_anterior"]
    assert "supervisores" not in out["mes_anterior"]
    assert out["mes_anterior"]["avisos"] == [PG_SUP]
    assert out["supervisores"] == SUPS and PG_ANT not in (out.get("avisos") or [])
    assert mes_atual(out) == mes_atual(vp)
    # 2º corte: o mês anterior inteiro
    vp = _vp_grande(ficticio, "ant")
    teto = _mb({k: v for k, v in vp.items() if k != "mes_anterior"})
    out = cortar(vp, teto)["vc_painel"]
    assert "mes_anterior" not in out
    assert out["avisos"][-1:] == [PG_ANT]
    assert out["supervisores"] == SUPS and PG_SUP not in out["avisos"]
    # 3º corte: os supervisores do mês atual (o mês atual fica)
    vp = _vp_grande(ficticio, "sup")
    teto = _mb({k: v for k, v in vp.items()
                if k not in ("mes_anterior", "por_supervisor", "supervisores")})
    with caplog.at_level(logging.WARNING, logger=ba.log.name):
        rels = cortar(vp, teto)
    out = rels["vc_painel"]
    assert "mes_anterior" not in out and "por_supervisor" not in out
    assert "supervisores" not in out
    assert out["avisos"][-2:] == [PG_ANT, PG_SUP]
    assert mes_atual(out) == mes_atual(vp)
    if formato == 1:
        assert "parciais" in rels["pl_inadimplencia"]
        # Se faltar espaço mesmo depois dos cortes do Painel, saem as imagens.
        caplog.clear()
        with caplog.at_level(logging.WARNING, logger=ba.log.name):
            rels = cortar(vp, teto, incluir_anexo_no_orcamento=False)
        assert "parciais" not in rels["pl_inadimplencia"]
        assert rels["pl_inadimplencia"]["tabelas"]
        msgs = [r.getMessage() for r in caplog.records]
        i_parc = next(i for i, m in enumerate(msgs) if "farol pl_inadimplencia" in m)
        i_pain = [i for i, m in enumerate(msgs) if "farol vc_painel" in m]
        assert i_pain and max(i_pain) < i_parc


@pytest.mark.parametrize("formato", [1, 2])
def test_T0039_corte_nunca_tira_o_mes_atual(ficticio, formato):
    vp = _vp_grande(ficticio, "sup")
    if formato == 1:
        out = ba._cortar_pacote_web({"relatorios": {"vc_painel": vp}},
                                    teto_mb=0)["relatorios"]["vc_painel"]
    else:
        out = ba._cortar_farol_web("vc_painel", vp, teto_mb=0)
    assert ba._CORTES_FAROL_WEB["vc_painel"] == (
        "supervisor_mes_anterior_fora", "mes_anterior_fora", "supervisor_fora")
    assert out["abas"] == vp["abas"] and out["paineis"] == vp["paineis"]
    assert set(out) == {"titulo", "abas", "paineis", "rotulo", "avisos"}
    assert out["avisos"][-2:] == [PG_ANT, PG_SUP]


def test_T0039_corte_nao_muda_a_entrada(ficticio):
    vp = _vp_grande(ficticio, "sup")
    antes = json.dumps(vp, sort_keys=True)
    ba._cortar_farol_web("vc_painel", vp, teto_mb=0)
    ba._cortar_pacote_web({"relatorios": {"vc_painel": vp}}, teto_mb=0)
    assert json.dumps(vp, sort_keys=True) == antes


# ============================================================ log (regra 6)
def test_T0039_log_sem_nome_de_supervisor(ficticio, caplog, monkeypatch):
    with caplog.at_level(logging.DEBUG, logger=ba.log.name):
        ficticio.quebra = {SUPS[1]}
        ext = _extras(ficticio)
        ficticio.sups = [f"SUPERVISOR FICTÍCIO {i:02d}" for i in range(35)]
        ext2 = _extras(ficticio, hoje=HOJE + timedelta(days=1))
        ficticio.relogio = [0.0]
        monkeypatch.setattr(ba, "time", types.SimpleNamespace(
            monotonic=lambda: ficticio.relogio[0]))
        _extras(ficticio, hoje=HOJE + timedelta(days=2), limite_s=150)
        vp = _pacote(ficticio, ext2)
        ba._cortar_pacote_web({"relatorios": {"vc_painel": vp}}, teto_mb=0)
        ba._cortar_farol_web("vc_painel", _pacote(ficticio, ext), teto_mb=0)
    texto = caplog.text
    assert "Painel por supervisor: 2 de 3 montados." in texto
    assert "Painel por supervisor: 30 de 30 montados." in texto
    assert "(parou por tempo)" in texto
    assert not any(n in texto.upper() for n in NOMES_FICTICIOS)
    assert "SEM SUPERVISOR" not in texto


# ============================================ coletar e simular (integração)
def test_T0039_coletar_leva_os_extras_ao_pacote(ficticio, monkeypatch):
    monkeypatch.setattr(ba, "PASTA_LOCAL", RAIZ)
    saida = ba.coletar_relatorios_web(2026, 11)
    assert set(saida["vc_painel_sup"]) == set(SUPS)
    assert saida["vc_painel_ant"]["mes"] == 10
    vp = ba.montar_pacote_web(saida, 2026, 11)["relatorios"]["vc_painel"]
    assert vp["supervisores"] == SUPS and vp["mes_anterior"]["rotulo"] == "OUT/2026"


# ================================================ real: as bases congeladas
@pytest.fixture(scope="module")
def real(tmp_path_factory):
    """Uma montagem real só (≈ 11 montar do vc_painel, ~2 min). 2 supervisores
    e 1 estado bastam para conferir o recorte. Histórico do Diretor numa
    cópia temporária, sem o mês de NOV (para provar que o montar do mês
    corrente grava e o do mês anterior não)."""
    mp = pytest.MonkeyPatch()
    tmp = tmp_path_factory.mktemp("t0039_real")
    hist = tmp / pdr.ARQ_HIST
    dado = json.loads((RAIZ / "RELATORIOS" / pdr.ARQ_HIST).read_text("utf-8"))
    dado.pop("2026-11", None)
    hist.write_text(json.dumps(dado, ensure_ascii=False), "utf-8")
    mp.setattr(pdr, "_hist_path", lambda raiz: hist)
    mp.setattr(ba, "_ufs_do_parametro_web", lambda r: ["AM"])
    original = ba._supervisores_do_parametro_web
    mp.setattr(ba, "_supervisores_do_parametro_web",
               lambda r, cortados=None: original(r, cortados)[:2])
    logs = []

    class _H(logging.Handler):
        def emit(self, rec):
            logs.append(rec.getMessage())
    h = _H(level=logging.DEBUG)
    ba.log.addHandler(h)
    nivel = ba.log.level
    ba.log.setLevel(logging.DEBUG)
    try:
        P_NOV = {"ANO": "2026", "MÊS": "11"}
        P_OUT = {"ANO": "2026", "MÊS": "10"}
        h0 = hist.read_bytes()
        pc_out = rn.montar("vc_painel", RAIZ, hoje=HOJE, params=dict(P_OUT))
        h1 = hist.read_bytes()
        pc_nov = rn.montar("vc_painel", RAIZ, hoje=HOJE, params=dict(P_NOV))
        h2 = hist.read_bytes()
        sups = original(pc_nov)
        ext = ba.montar_extras_painel_web(pc_nov, RAIZ, 2026, 11, hoje=HOJE,
                                          pasta_cache=tmp / "cache",
                                          limite_s=3600)
        h3 = hist.read_bytes()
        s0 = sups[0]
        pc = {"nov_s0": rn.montar("vc_painel", RAIZ, hoje=HOJE,
                                  params=dict(P_NOV, SUPERVISOR=s0)),
              "out_s0": rn.montar("vc_painel", RAIZ, hoje=HOJE,
                                  params=dict(P_OUT, SUPERVISOR=s0)),
              "out_am": rn.montar("vc_painel", RAIZ, hoje=HOJE,
                                  params=dict(P_OUT, UF="AM"))}
        pac = ba.montar_pacote_web({"vc_painel": pc_nov, **ext}, 2026, 11,
                                   raiz=RAIZ)
        # O recorte de dois supervisores vale só para esta montagem.
        # Restaure os dublês antes dos demais testes deste módulo.
        return types.SimpleNamespace(
            pc_out=pc_out, pc_nov=pc_nov, pc=pc, sups=sups, ext=ext,
            vp=pac["relatorios"]["vc_painel"], hist=(h0, h1, h2, h3),
            logs=logs)
    finally:
        ba.log.removeHandler(h)
        ba.log.setLevel(nivel)
        mp.undo()


def _valores(kpis):
    return [(k["rotulo"], k["valor"], k.get("detalhe") or "") for k in kpis]


def _por_titulo(r):
    return {p["titulo"]: p for p in r["paineis"] if isinstance(p, dict)}


def test_T0039_real_supervisor_bate_com_o_montar_do_pc_com_supervisor(real):
    vp = real.vp
    assert len(real.sups) >= 2                     # a base tem supervisores
    assert vp["supervisores"] == real.sups[:2]     # ordem do PC
    s0 = real.sups[0]
    pc = _por_titulo(real.pc["nov_s0"])
    bap = _por_titulo(real.pc_nov)
    difere = False
    for titulo, chave in ba.PAINEIS_WEB:
        if chave not in ba._PAINEIS_UF_WEB:
            continue
        web = vp["por_supervisor"][s0]["paineis"][chave]
        # valor × regra: o cartão do supervisor = o do PC com SUPERVISOR
        assert _valores(web["kpis"]) == _valores(pc[titulo]["kpis"]), chave
        difere |= _valores(web["kpis"]) != _valores(bap[titulo]["kpis"])
    assert difere, "o filtro por supervisor não mudou nenhum cartão"


def test_T0039_real_mes_anterior_bate_com_o_montar_do_pc_com_mes_anterior(real):
    """Número do Diretor bate com o farol de origem no mês anterior."""
    ma = real.vp["mes_anterior"]
    assert (ma["ano"], ma["mes"], ma["rotulo"]) == (2026, 10, "OUT/2026")
    assert _manaus_iso(ma["montado_em"])
    pc = _por_titulo(real.pc_out)
    # cartões do Diretor (as 3 abas RRM) = os do PC no mês anterior
    for p in real.pc_out["paineis"][:3]:
        b = p["painel"]["blocos"][0]
        chave = ba._TITULOS_ABAS_WEB[p["titulo"]]
        web = ma["abas"][chave]["painel"]["blocos"][0]["dados"][b["visao"]]
        assert [(c["titulo"], c["valor"]) for c in web] == [
            (c["titulo"], c["valor"]) for c in b["dados"][b["visao"]]], chave
        assert ma["abas"][chave]["kpis_export"] == ba._para_json(
            p["kpis_export"]), chave
        assert b["dados"]["comp"] == "2026-10"
    # os 9 painéis
    for titulo, chave in ba.PAINEIS_WEB:
        assert _valores(ma["paineis"][chave]["kpis"]) == _valores(
            pc[titulo]["kpis"]), chave
    # estado AM do mês anterior = PC com UF=AM e MÊS anterior
    am = _por_titulo(real.pc["out_am"])
    for titulo, chave in ba.PAINEIS_WEB:
        if chave in ba._PAINEIS_UF_WEB:
            assert _valores(ma["paineis"][chave]["recortes"]["AM"]["kpis"]) == (
                _valores(am[titulo]["kpis"])), chave
    # supervisor do mês anterior = PC com SUPERVISOR e MÊS anterior
    s0 = real.sups[0]
    ps = _por_titulo(real.pc["out_s0"])
    for titulo, chave in ba.PAINEIS_WEB:
        if chave in ba._PAINEIS_UF_WEB:
            assert _valores(ma["por_supervisor"][s0]["paineis"][chave][
                "kpis"]) == _valores(ps[titulo]["kpis"]), chave
    # e o mês anterior não é o mês atual
    assert _valores(ma["paineis"]["faturamento"]["kpis"]) != _valores(
        real.vp["paineis"]["faturamento"]["kpis"])


def _kpi(kpis, rotulo):
    return next(k for k in kpis if k["rotulo"] == rotulo)


def test_RN_GER_007_mes_anterior_fechado_projecao_igual_ao_real(real):
    """RN-GER-007: no mês fechado a projeção é o próprio real (todos os DU já
    passaram); os cartões de faturamento e volume do mês anterior mostram a
    projeção igual ao real, e o RRM diz "fechamento do mês"."""
    ma = real.vp["mes_anterior"]
    assert ma["fechado"] is True
    for chave, rot_real in (("faturamento", "Real"), ("volume", "Volume"),
                            ("resumo", "Real")):
        kp = ma["paineis"][chave]["kpis"]
        proj = _kpi(kp, "Projeção")
        assert proj["valor"] == _kpi(kp, rot_real)["valor"], chave
        assert proj["detalhe"] == "mês fechado", chave
    # atingimento projetado = atingimento do real (projeção = real)
    fat = ma["paineis"]["faturamento"]["kpis"]
    assert _kpi(fat, "Real")["detalhe"].startswith(
        f"ating. {_kpi(fat, 'Ating. projetado')['valor']} ")
    # no mês corrente (NOV, hoje = 20/11) a projeção não é o real
    nov = real.vp["paineis"]["faturamento"]["kpis"]
    # (RN-GER-007: hoje conta no faturamento; o rótulo leva o período)
    assert _kpi(nov, "Projeção")["valor"] != _kpi(nov, "Real · até 20/11")[
        "valor"]
    # o mês fechado não leva "até DD/MM" no rótulo do real
    assert not any("até" in k["rotulo"] for k in fat)
    assert _kpi(nov, "Projeção")["detalhe"] != "mês fechado"
    res = ma["abas"]["resultado"]["kpis_export"]
    fat = _kpi(res, "Faturamento líquido")
    assert fat["detalhe"] == "fechamento do mês"
    assert all("ritmo" not in str(k.get("detalhe")).lower() for k in res)


@pytest.mark.xfail(strict=True, reason=(
    "defeito T-0039/T-0060 (núcleo, não do robô): no mês fechado o "
    "como_ler e as legendas dos cartões RRM ainda falam em 'projeção' e o "
    "resumo diz 'No ritmo de hoje' (§10.14.1: o ajuste é no núcleo, T-0060)"))
def test_RN_GER_007_mes_anterior_fechado_sem_hoje(real):
    ma = real.vp["mes_anterior"]
    achados = []

    def anda(x, cam):
        if isinstance(x, dict):
            for k, v in x.items():
                anda(v, cam + [str(k)])
        elif isinstance(x, list):
            for v in x:
                anda(v, cam + ["#"])
        elif isinstance(x, str):
            baixo = x.lower()
            if ("ritmo de hoje" in baixo or "até agora" in baixo
                    or ("proje" in baixo and cam[0] == "abas"
                        and ("como_ler" in cam or "cartoes" in cam))):
                achados.append(".".join(cam[:5]))
    anda({k: ma[k] for k in ("abas", "paineis")}, [])
    assert achados == []


def test_T0039_real_mes_anterior_nao_grava_hist_do_diretor(real):
    h0, h1, h2, h3 = real.hist
    assert h1 == h0                  # o montar do mês anterior (OUT) não grava
    assert h2 != h1                  # controle: o do mês corrente (NOV) grava
    assert "2026-11" in json.loads(h2) and "2026-11" not in json.loads(h0)
    assert h3 == h2                  # os extras do robô (supervisores + OUT)
    assert (json.loads(h3)["2026-10"] == json.loads(h0)["2026-10"])


def test_T0039_real_por_supervisor_so_nas_6_abas(real):
    for s in real.vp["supervisores"]:
        assert set(real.vp["por_supervisor"][s]["paineis"]) <= ba._PAINEIS_UF_WEB
    for s in real.vp["mes_anterior"]["supervisores"]:
        assert set(real.vp["mes_anterior"]["por_supervisor"][s]["paineis"]) <= (
            ba._PAINEIS_UF_WEB)
    assert real.vp["rotulo"] == "NOV/2026"
    json.dumps(real.vp, allow_nan=False)


def test_T0039_real_log_sem_nome_de_supervisor(real):
    texto = "\n".join(real.logs)
    assert "Painel por supervisor: 2 de 2 montados." in texto
    # nenhum supervisor real no log (comparação sem imprimir o nome)
    vazou = [i for i, s in enumerate(real.sups) if s in texto]
    assert vazou == [], f"supervisores (índices) no log: {vazou}"


def test_T0039_real_pacote_aceito_pela_web_de_hoje(real, web_app):
    """A web de hoje ignora as chaves novas do vc_painel (§10.14.7)."""
    assert web_app.pacotes.validar_relatorio("vc_painel", real.vp) == []


@pytest.mark.parametrize("limite,etapa", [(250, "supervisores"), (450, "estado"), (750, "supervisores_anterior")])
def test_T0039_ultima_montagem_ultrapassa_prazo(ficticio, monkeypatch, limite, etapa):
    ficticio.relogio = [0.0]
    monkeypatch.setattr(ba, "time", types.SimpleNamespace(monotonic=lambda: ficticio.relogio[0]))
    # Cada montagem avança 100 s. O estouro ocorre dentro da última chamada da parte.
    arquivo = ba._arquivo_cache_web(ficticio.cache, RAIZ)
    arquivo.parent.mkdir()
    anterior = b'{"dia":"2026-01-01","bloco":{}}'
    arquivo.write_bytes(anterior)
    extras = _extras(ficticio, limite_s=limite)
    assert arquivo.read_bytes() == anterior
    if etapa == "supervisores":
        assert "vc_painel_sup" not in extras
        assert ba._aviso_painel_web(ba.AVISO_SUPERVISOR_FORA, "tempo") in extras["vc_painel_avisos"]
    else:
        assert "vc_painel_ant" not in extras
        assert ba._aviso_painel_web(ba.AVISO_MES_ANTERIOR_FORA, "tempo") in extras["vc_painel_avisos"]
        assert list(extras["vc_painel_sup"]) == SUPS


@pytest.mark.parametrize("motivo", ["tempo", "falha"])
def test_T0039_mais_de_30_sem_filtro_avisa_so_indisponibilidade(ficticio, monkeypatch, motivo):
    ficticio.sups = [f"SUPERVISOR FICTÍCIO {n:02d}" for n in range(35)]
    if motivo == "tempo":
        ficticio.relogio = [0.0]
        monkeypatch.setattr(ba, "time", types.SimpleNamespace(monotonic=lambda: ficticio.relogio[0]))
    else:
        ficticio.quebra = set(ficticio.sups)
    pacote = _pacote(ficticio, _extras(ficticio, limite_s=150))
    aviso = ba._aviso_painel_web(ba.AVISO_SUPERVISOR_FORA, motivo)
    assert aviso in pacote["avisos"]
    assert ba.AVISO_SUPERVISORES_CORTADOS not in pacote["avisos"]
    if motivo == "falha":
        assert aviso in pacote["mes_anterior"]["avisos"]
        assert ba.AVISO_SUPERVISORES_CORTADOS not in pacote["mes_anterior"]["avisos"]


@pytest.mark.parametrize("anterior", [True, False])
def test_T0039_corte_final_remove_aviso_de_30_quando_tira_o_filtro(anterior):
    bloco = {"por_supervisor": {"A": {}}, "supervisores": ["A"],
             "avisos": [ba.AVISO_SUPERVISORES_CORTADOS, "Aviso independente"]}
    if anterior:
        ba._corte_supervisor_mes_anterior_web("vc_painel", {"mes_anterior": bloco})
    else:
        ba._corte_supervisor_web("vc_painel", bloco)
    assert ba.AVISO_SUPERVISORES_CORTADOS not in bloco["avisos"]
    assert "Aviso independente" in bloco["avisos"]
    assert ba._aviso_painel_web(ba.AVISO_SUPERVISOR_FORA, "pacote grande") in bloco["avisos"]


def test_T0039_aviso_antigo_sem_filtro_nao_muda_entrada(ficticio):
    aviso = ba.AVISO_SUPERVISORES_CORTADOS
    antigo = {"avisos": [aviso, "Aviso independente"]}
    pacote = _pacote(ficticio, {"vc_painel_ant": {"bloco": antigo}, "vc_painel_avisos": [aviso]})
    assert aviso not in (pacote.get("avisos") or [])
    assert pacote["mes_anterior"]["avisos"] == ["Aviso independente"]
    assert antigo["avisos"] == [aviso, "Aviso independente"]


def test_T0039_1B05_mes_anterior_mantem_orcamento_quando_limite_s_none(ficticio, monkeypatch):
    """Regressão 1B-05: em produção (limite_s=None), supervisores lentos do mês
    atual estouram apenas o orçamento dos supervisores; o mês anterior recebe
    orçamento próprio e segue montado no pacote."""
    ficticio.relogio = [0.0]

    def _montar_lento(rid, pasta, hoje=None, params=None, **_kw):
        params = dict(params or {})
        ficticio.chamadas.append((rid, params))
        if params.get("MÊS") == "11" and "SUPERVISOR" in params:
            ficticio.relogio[0] += 350.0
        else:
            ficticio.relogio[0] += 10.0
        return _vc_painel(params, ficticio.sups)

    monkeypatch.setattr(rn, "montar", _montar_lento)
    monkeypatch.setattr(ba, "time", types.SimpleNamespace(
        monotonic=lambda: ficticio.relogio[0]))
    ext = _extras(ficticio)
    assert "vc_painel_sup" not in ext
    assert ba._aviso_painel_web(ba.AVISO_SUPERVISOR_FORA, "tempo") in ext["vc_painel_avisos"]
    assert "vc_painel_ant" in ext and ext["vc_painel_ant"]["mes"] == 10
    assert ba._aviso_painel_web(ba.AVISO_MES_ANTERIOR_FORA, "tempo") not in ext.get("vc_painel_avisos", [])

