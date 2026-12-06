"""T-0038 Etapa 2 (ADR 0007): adaptador opcional de envio de e-mail via API HTTP externa.

Ativado SOMENTE quando as variáveis de ambiente BAP_EMAIL_API_URL (HTTPS),
BAP_EMAIL_API_KEY e BAP_EMAIL_REMETENTE estiverem preenchidas.
Regra 5: segredos apenas via variável de ambiente, nunca em log ou código.
Regra 6: nenhum endereço de e-mail ou PII em logs.
Regra 9: nunca abre conexão SMTP nem chama Microsoft Graph.
Sem configuração ou em falha HTTP/rede, o chamador faz fallback automático
para a fila `/api/envios` do robô (Outlook do PC).
"""
from __future__ import annotations

import json
import logging
import os
import urllib.error
import urllib.request
from typing import Mapping
from urllib.parse import urlparse

log = logging.getLogger("bap.email_http")

ENV_URL = "BAP_EMAIL_API_URL"
ENV_KEY = "BAP_EMAIL_API_KEY"
ENV_REMETENTE = "BAP_EMAIL_REMETENTE"
TIMEOUT_S = 15
HOSTS_PROIBIDOS = ("graph.microsoft.com", "outlook.office365.com", "smtp.")


def _ler_env(env: Mapping[str, str] | None = None) -> tuple[str, str, str]:
    fonte = os.environ if env is None else env
    url = str(fonte.get(ENV_URL) or "").strip()
    chave = str(fonte.get(ENV_KEY) or "").strip()
    remetente = str(fonte.get(ENV_REMETENTE) or "").strip()
    return url, chave, remetente


def url_valida(url: str) -> bool:
    """Exige HTTPS e proíbe Microsoft Graph/SMTP (regra 9)."""
    if not url:
        return False
    p = urlparse(url)
    if p.scheme.lower() != "https" or not p.netloc:
        return False
    host = p.netloc.lower()
    return not any(h in host for h in HOSTS_PROIBIDOS)


def configurado(env: Mapping[str, str] | None = None) -> bool:
    """True somente quando as 3 variáveis obrigatórias estão válidas."""
    url, chave, remetente = _ler_env(env)
    return bool(url_valida(url) and chave and remetente and "@" in remetente)


def enviar_pedido_http(mes: str, login: str, rotulo: str = "",
                       env: Mapping[str, str] | None = None,
                       urlopen_fn=None) -> tuple[bool, str]:
    """Dispara o pedido de envio da parcial ao provedor HTTP configurado.

    Devolve `(ok, detalhe)` sem jamais registrar chaves ou e-mails em log.
    Em caso de falha, o chamador deve cair no fallback da fila `/api/envios`.
    """
    if not configurado(env):
        return False, "provedor_nao_configurado"
    url, chave, remetente = _ler_env(env)
    corpo = json.dumps({
        "tipo": "envio_parcial_meta",
        "mes": str(mes)[:16],
        "rotulo": str(rotulo or "")[:80],
        "remetente": remetente,
        "solicitado_por": str(login)[:40],
        "empresa": "BAP AUTOPARTS",
    }, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=corpo,
        method="POST",
        headers={
            "Authorization": f"Bearer {chave}",
            "Content-Type": "application/json; charset=utf-8",
            "User-Agent": "BAP-Central-Web/0.26",
        },
    )
    abrir = urlopen_fn or urllib.request.urlopen
    try:
        with abrir(req, timeout=TIMEOUT_S) as resp:
            status = getattr(resp, "status", None) or resp.getcode()
            if 200 <= int(status) < 300:
                log.info("Envio parcial HTTP aceito pelo provedor (status=%s, mes=%s)", status, str(mes)[:16])
                return True, "enviado_http"
            log.warning("Provedor HTTP devolveu status=%s; usando fallback da fila do robô", status)
            return False, f"http_{status}"
    except urllib.error.HTTPError as e:
        log.warning("Erro HTTP do provedor de e-mail (status=%s); fallback para fila do robô", e.code)
        return False, f"http_{e.code}"
    except (urllib.error.URLError, TimeoutError, OSError):
        log.warning("Falha de rede no provedor HTTP de e-mail; fallback para fila do robô")
        return False, "erro_rede"
