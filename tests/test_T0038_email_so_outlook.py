"""T-0038 — email_parcial.enviar(..., so_outlook=True): o modo do robô, sem
ninguém no PC (contrato relatorio.md §10.15.2 "Sem janela no robô" e
§10.15.5 `test_envio_parcial_sem_outlook_nao_abre_janela`; regra 9).

Sem Outlook de verdade: `_outlook_pronto` e os planos B (MAPI, navegador e
.eml) são trocados por monkeypatch e contados. Dados 100% fictícios
(regra 6): e-mails no domínio reservado `exemplo.invalid`.

Enquanto o commit do modulo-farois (branch modulo-farois/T-0038-so-outlook)
não estiver no branch, os casos novos ficam pulados com o motivo.
"""
import inspect
from pathlib import Path

import pytest

import email_parcial as ep

TEM_SO_OUTLOOK = "so_outlook" in inspect.signature(ep.enviar).parameters
aguarda = pytest.mark.skipif(
    not TEM_SO_OUTLOOK,
    reason="aguarda so_outlook (modulo-farois/T-0038-so-outlook)")


def _itens(tmp_path, n=2):
    itens = []
    for i in range(1, n + 1):
        pdf = tmp_path / f"parcial_{i}.pdf"
        pdf.write_bytes(b"%PDF-1.4\n%%EOF\n")
        itens.append({"pessoa": {"nome": f"PESSOA FICTICIA {i}",
                                 "email": f"p{i}@exemplo.invalid", "cc": ""},
                      "assunto": "Parcial NOV/26", "html": "<p>x</p>",
                      "texto": "x", "anexo": str(pdf)})
    return itens


@pytest.fixture
def planos_b(monkeypatch):
    """Conta qualquer chamada a um plano B (todos abrem janela)."""
    chamadas = []

    def conta(nome, volta):
        def f(*a, **k):
            chamadas.append(nome)
            return volta
        return f
    monkeypatch.setattr(ep, "_mapi_disponivel", conta("_mapi_disponivel", True))
    monkeypatch.setattr(ep, "_mapi_enviar", conta("_mapi_enviar", 0))
    monkeypatch.setattr(ep, "_abrir_na_web", conta("_abrir_na_web", True))
    monkeypatch.setattr(ep, "gravar_eml",
                        conta("gravar_eml", Path("x.eml")))
    return chamadas


class OutlookQueFalha:
    """Outlook clássico pronto cujo Send levanta (ex.: sem conta)."""

    def __init__(self):
        self.criados = 0

    def CreateItem(self, _tipo):
        self.criados += 1
        dono = self

        class Mail:
            Attachments = type("A", (), {"Add": lambda s, a: None})()

            def Send(self):
                raise RuntimeError("falha fictícia do Outlook")

            def Display(self, *_a):
                raise AssertionError("abriu janela")
        Mail.dono = dono
        return Mail()

    def GetNamespace(self, _n):
        raise AssertionError("não deveria forçar envio sem enviados")


@aguarda
def test_RN_GER_001_so_outlook_sem_outlook_nao_usa_plano_b(
        tmp_path, monkeypatch, planos_b):
    monkeypatch.setattr(ep, "_outlook_pronto",
                        lambda: (None, "o Outlook clássico não respondeu"))
    r = ep.enviar(_itens(tmp_path), revisar=True, so_outlook=True)
    assert planos_b == []
    assert r["metodo"] == "sem_outlook"
    assert r["enviados"] == [] and r["abertos"] == [] and r["eml"] == []
    assert len(r["erros"]) == 2                      # um erro por item
    assert all(e.endswith("sem_outlook") for e in r["erros"])


@aguarda
def test_RN_GER_001_so_outlook_send_falha_so_erros_sem_plano_b(
        tmp_path, monkeypatch, planos_b):
    ol = OutlookQueFalha()
    monkeypatch.setattr(ep, "_outlook_pronto", lambda: (ol, None))
    r = ep.enviar(_itens(tmp_path), revisar=True, so_outlook=True)
    assert planos_b == []
    assert ol.criados == 2                           # tentou cada um, sem janela
    assert r["metodo"] == "Outlook"
    assert r["enviados"] == [] and r["abertos"] == [] and r["eml"] == []
    assert len(r["erros"]) == 2


def test_RN_GER_001_sem_so_outlook_sem_outlook_ainda_cai_no_mapi(
        tmp_path, monkeypatch, planos_b):
    """O botão do PC (com alguém na frente) continua com os planos B."""
    monkeypatch.setattr(ep, "_outlook_pronto",
                        lambda: (None, "o Outlook clássico não respondeu"))
    r = ep.enviar(_itens(tmp_path))
    assert r["metodo"] == "MAPI"
    assert planos_b[:2] == ["_mapi_disponivel", "_mapi_enviar"]
    assert len(r["abertos"]) == 2
