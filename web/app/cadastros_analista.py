"""T-0041: Cadastros do Analista na web em modo SOMENTE LEITURA (§10.17).

6 seções oficiais: Planner, Metas e RV, Kits, Meta de saldo, Transportadoras e Rotina DDR.
Leitura para: admin, gerente, diretor e analista (403 para vendas, pos_venda, pre_venda, trade).
Sanitização anti-PII obrigatória (RN-GER-011) na entrada e na exibição.
Nota de governança (Diretriz 06/12/2026): escrita pela web (T-0042) permanece desativada
até autorização explícita do Alexandre por arquivo (Regra 7 / RN-GER-016).
"""
from __future__ import annotations

import json
import re
from typing import Any

from . import edicoes

RID = "cadastros_analista"
PERFIS = ("admin", "gerente", "diretor", "analista")
MAX_BYTES = 524_288  # 512 KB

SECOES: tuple[tuple[str, str, str], ...] = (
    ("planner", "Planner", "Calendário, feriados e parâmetros de roteirização."),
    ("metas_rv", "Metas e RV", "Parâmetros gerais de metas e faixas de remuneração variável (sem dados individuais)."),
    ("kits", "Kits", "Regras e composição de kits promocionais e campanhas de itens."),
    ("meta_saldo", "Meta de saldo", "Parâmetros e faixas de meta de saldo e estoque."),
    ("transportadoras", "Transportadoras", "Transportadoras, UFs/cidades atendidas, percentuais e frete mínimo."),
    ("rotina_ddr", "Rotina DDR", "Cadência e parâmetros operacionais das rotinas DDR."),
)
IDS_SECAO = tuple(s[0] for s in SECOES)
MAPA_SECAO = {s[0]: {"secao": s[0], "rotulo": s[1], "descricao": s[2]} for s in SECOES}

_RE_SHA = re.compile(r"^[0-9a-f]{16}$")
_CHAVES_PII = ("TELEFONE", "FONE", "CELULAR", "WHATSAPP", "EMAIL", "E-MAIL", "CPF", "CNPJ")


def _chave_proibida_pii(k: str) -> bool:
    u = str(k or "").upper()
    return any(p in u for p in _CHAVES_PII)


def sanitizar_valor(v: Any) -> Any:
    """Remove chaves de contato/documento e mascara qualquer PII detectado pela RN-GER-011."""
    if isinstance(v, dict):
        return {
            str(k): sanitizar_valor(val)
            for k, val in v.items()
            if not _chave_proibida_pii(str(k))
        }
    if isinstance(v, list):
        return [sanitizar_valor(x) for x in v]
    if isinstance(v, str):
        if edicoes.tem_pessoal(v):
            return "[removido]"
        return v
    return v


def validar_pacote(r: Any) -> str | None:
    """Valida o farol auxiliar `cadastros_analista` (§10.17)."""
    if not isinstance(r, dict):
        return "cadastros_analista precisa ser objeto"
    if not isinstance(r.get("titulo"), str) or not r["titulo"].strip():
        return "cadastros_analista: titulo ausente"
    secoes = r.get("secoes")
    if not isinstance(secoes, list) or len(secoes) > len(SECOES):
        return "cadastros_analista: secoes inválido"
    vistos = set()
    for s in secoes:
        if not isinstance(s, dict):
            return "cadastros_analista: item de seção inválido"
        sid = s.get("secao")
        if sid not in MAPA_SECAO or sid in vistos:
            return "cadastros_analista: seção desconhecida ou repetida"
        vistos.add(sid)
        if not isinstance(s.get("rotulo"), str) or not (1 <= len(s["rotulo"]) <= 80):
            return f"cadastros_analista.{sid}: rotulo inválido"
        sha = s.get("sha")
        if sha is not None and not (isinstance(sha, str) and _RE_SHA.match(sha)):
            return f"cadastros_analista.{sid}: sha inválido"
        if "valor" not in s:
            return f"cadastros_analista.{sid}: valor ausente"
    try:
        bruto = json.dumps(r, ensure_ascii=False).encode("utf-8")
    except (TypeError, ValueError):
        return "cadastros_analista: conteúdo não serializável"
    if len(bruto) > MAX_BYTES:
        return "cadastros_analista: pacote grande demais"
    return None


def _linhas_leitura(valor: Any) -> tuple[list[str], list[list[str]]]:
    """Transforma um valor sanitizado (lista de dicts ou dict) em tabela limpa de leitura."""
    if isinstance(valor, list) and valor and all(isinstance(x, dict) for x in valor):
        cols: list[str] = []
        for item in valor:
            for k in item:
                if k not in cols:
                    cols.append(str(k))
        linhas = [[_fmt_cel(item.get(c)) for c in cols] for item in valor]
        return cols, linhas
    if isinstance(valor, dict) and valor:
        cols = ["Parâmetro", "Valor"]
        linhas = [[str(k), _fmt_cel(val)] for k, val in valor.items()]
        return cols, linhas
    return [], []


def _fmt_cel(v: Any) -> str:
    if v is None:
        return "—"
    if isinstance(v, bool):
        return "Sim" if v else "Não"
    if isinstance(v, (dict, list)):
        return json.dumps(v, ensure_ascii=False)
    return str(v)


def montar_tela(pacote: dict | None, secao_pedida: str = "") -> dict:
    """Monta o contexto completo para `cadastros_analista.html` (sempre sanitizado e somente leitura)."""
    recebidas: dict[str, dict] = {}
    if isinstance(pacote, dict):
        for s in pacote.get("secoes") or []:
            if isinstance(s, dict) and s.get("secao") in MAPA_SECAO:
                recebidas[s["secao"]] = s

    aba_id = secao_pedida if secao_pedida in MAPA_SECAO else IDS_SECAO[0]
    abas = []
    for sid, rot, desc in SECOES:
        bruta = recebidas.get(sid)
        abas.append({
            "secao": sid,
            "rotulo": rot,
            "descricao": desc,
            "ativa": sid == aba_id,
            "disponivel": bruta is not None,
        })

    atual_bruta = recebidas.get(aba_id)
    meta = MAPA_SECAO[aba_id]
    if atual_bruta is not None:
        valor_limpo = sanitizar_valor(atual_bruta.get("valor"))
        colunas, linhas = _linhas_leitura(valor_limpo)
        json_bonito = json.dumps(valor_limpo, ensure_ascii=False, indent=2)
        atual = {
            "secao": aba_id,
            "rotulo": meta["rotulo"],
            "descricao": meta["descricao"],
            "disponivel": True,
            "arquivo": str(atual_bruta.get("arquivo") or ""),
            "sha": str(atual_bruta.get("sha") or ""),
            "resumo": str(sanitizar_valor(atual_bruta.get("resumo") or "")),
            "colunas": colunas,
            "linhas": linhas,
            "json_bonito": json_bonito,
        }
    else:
        atual = {
            "secao": aba_id,
            "rotulo": meta["rotulo"],
            "descricao": meta["descricao"],
            "disponivel": False,
            "arquivo": "",
            "sha": "",
            "resumo": "",
            "colunas": [],
            "linhas": [],
            "json_bonito": "",
        }

    alterado_em = str((pacote or {}).get("alterado_em") or "")
    return {
        "abas": abas,
        "atual": atual,
        "disponiveis": len(recebidas),
        "total_secoes": len(SECOES),
        "alterado_em": alterado_em,
        "somente_leitura": True,
    }
