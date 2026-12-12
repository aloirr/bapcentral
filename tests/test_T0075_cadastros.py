"""T-0075 · regra 7. Colisão em cadastro não pode apagar o registro de destino."""
from types import SimpleNamespace
import sys

import pytest


@pytest.fixture
def editor(tmp_path, monkeypatch):
    # O módulo do Analista escolhe a casca dos programas ao importar.
    pytest.importorskip("tkinter")
    import pastas_bap
    monkeypatch.setattr(pastas_bap, "MODO_EMBUTIDO", False)
    monkeypatch.setattr(sys, "path", sys.path.copy())
    monkeypatch.setattr(sys, "pycache_prefix", str(tmp_path))
    import bap_analista as app

    monkeypatch.setattr(app, "AQUI", tmp_path)
    erros = []
    monkeypatch.setattr(app.messagebox, "showerror", lambda titulo, texto, **kw: erros.append(texto))
    return app, erros


def _campo(valor):
    return SimpleNamespace(get=lambda: valor)


@pytest.mark.parametrize("original", [None, ("MOSTRUÁRIO A", "MANAUS")])
def test_T0075_expositor_repetido_mantem_origem_e_destino(editor, tmp_path, original):
    import expositores
    app, erros = editor
    dados = [{"nome": "MOSTRUÁRIO A", "filial": "MANAUS", "qtd": 9},
             {"nome": "MOSTRUÁRIO B", "filial": "MANAUS", "qtd": 21}]
    arquivo = expositores.salvar_cadastro(dados, tmp_path)
    antes = arquivo.read_bytes()
    tela = SimpleNamespace(ex_atual=original, ex_itens=dados, ex_vars={
        "nome": _campo("  mostruário b  "), "filial": _campo("MANAUS"),
        "qtd": _campo("9"), "categoria": _campo("")})

    assert not app.Analista._ex_salvar(tela)
    assert len(erros) == 1 and "já está cadastrado" in erros[0]
    assert arquivo.read_bytes() == antes
    assert tela.ex_atual == original
    assert expositores.carregar_cadastro(tmp_path) == dados


def test_T0075_mesmo_nome_outra_filial_pode_ser_cadastrado(editor, tmp_path):
    import expositores
    app, erros = editor
    dados = [{"nome": "MOSTRUÁRIO A", "filial": "MANAUS", "qtd": 9}]
    expositores.salvar_cadastro(dados, tmp_path)
    tela = SimpleNamespace(ex_atual=None, ex_itens=dados, ex_vars={
        "nome": _campo("MOSTRUÁRIO A"), "filial": _campo("BELÉM"),
        "qtd": _campo("7"), "categoria": _campo("")},
        _ex_pintar=lambda: None, status=SimpleNamespace(configure=lambda **kw: None))

    assert app.Analista._ex_salvar(tela)
    assert not erros
    assert {i["filial"]: i["qtd"] for i in expositores.carregar_cadastro(tmp_path)} == {
        "MANAUS": 9, "BELÉM": 7}


@pytest.mark.parametrize("original", [None, "FRETE A"])
def test_T0075_transportadora_repetida_mantem_as_duas(editor, tmp_path, original):
    import transportadoras
    app, erros = editor
    dados = {"transportadoras": [transportadoras.novo("FRETE A"), transportadoras.novo("FRETE B")]}
    arquivo = transportadoras.salvar(dados, tmp_path)
    antes = arquivo.read_bytes()
    tela = SimpleNamespace(tr_atual=original, tr_dados=dados, tr_vars={
        "nome": _campo("frete b"), "contato": _campo(""), "cnpj": _campo(""),
        "fmin": _campo(""), "pct": _campo("")}, tr_pct_padrao=_campo("3"),
        _tr_numero=lambda x: float(x) if x else None, _tr_reais=lambda x: None,
        tr_ufs={}, tr_cidades=set(), tr_pct_cid={})

    assert not app.Analista._tr_salvar(tela)
    assert len(erros) == 1 and "mesmo nome" in erros[0]
    assert arquivo.read_bytes() == antes
    assert tela.tr_atual == original


def test_T0075_transportadora_nao_arredonda_frete_padrao(editor, tmp_path):
    import transportadoras
    app, erros = editor
    tk = app.tk.Tcl()
    tela = SimpleNamespace(
        tr_atual=None, tr_dados={"transportadoras": [], "pct_padrao": 2},
        tr_novo_padrao=_campo("2,55"), tr_pct_padrao=app.tk.StringVar(master=tk),
        tr_vars={"nome": app.tk.StringVar(master=tk, value="FRETE A"),
                 "contato": _campo(""), "cnpj": _campo(""), "fmin": _campo(""), "pct": _campo("")},
        _tr_numero=lambda s: app.Analista._tr_numero(None, s), _tr_reais=app.Analista._tr_reais,
        _tr_repintar_pct=lambda: None, _tr_pintar_lista=lambda: None,
        status=SimpleNamespace(configure=lambda **kw: None), tr_ufs={}, tr_cidades=set(), tr_pct_cid={})
    assert app.Analista._tr_salvar_padrao(tela)
    assert transportadoras.carregar(tmp_path)["pct_padrao"] == 2.55
    assert app.Analista._tr_salvar(tela)
    assert not erros
    assert transportadoras.carregar(tmp_path)["pct_padrao"] == 2.55
    assert tela.tr_pct_padrao.get() == "2,55"
