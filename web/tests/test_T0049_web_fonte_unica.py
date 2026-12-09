"""T-0049: fonte única RN-GER-011 / RN-VIS-007 na web (edicoes e visitas) com fallback seguro."""
from __future__ import annotations

from app import VERSAO, edicoes, visitas


def test_T0049_versao_web_0270_e_deteccao_pessoal():
    assert VERSAO == "0.27.0"
    assert edicoes.tem_pessoal("email fulano@exemplo.com")
    assert edicoes.tem_pessoal("CPF 123.456.789-00")
    assert edicoes.tem_pessoal("telefone 92 99123-4567")
    assert not edicoes.tem_pessoal("valor R$ 1.234,56 sem contato")
    # RN-VIS-007: fração decimal de data/hora do Excel não é CPF
    assert not visitas.RE_PESSOAL["cpf"].search("46352.46072916667")
    assert visitas.RE_PESSOAL["cpf"].search("123.456.789-00")
    assert visitas.RE_PESSOAL["cnpj"].search("12.345.678/0001-90")
