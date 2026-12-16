"""T-0041 / T-0089: Cadastros do Analista na web em modo SOMENTE LEITURA (§10.17).

6 seções oficiais: Planner, Metas e RV, Kits, Meta de saldo, Transportadoras e Rotina DDR.
Leitura para: admin, gerente, diretor e analista (403 para vendas, pos_venda, pre_venda, trade).
Sanitização anti-PII obrigatória (RN-GER-011) na entrada e na exibição.
T-0089 (Frente 1): exibe tudo em cartões e tabelas legíveis — zero JSON cru na tela.
A edição do BAP Planner ocorre exclusivamente na rota dedicada `/planner`.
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
_RE_ISO = re.compile(r"^(\d{4})-(\d{2})-(\d{2})$")

_ROTULOS_CHAVE: dict[str, str] = {
    "versao": "Versão do cadastro",
    "mes": "Mês vigente",
    "du_mes": "Dias úteis no mês",
    "feriados": "Feriados cadastrados",
    "total_zonas": "Zonas cadastradas",
    "total_areas": "Áreas cadastradas",
    "total_rotas_fixas": "Rotas fixas ativas",
    "modo": "Modo de apuração",
    "competencia": "Competência",
    "pct_positivacao": "Positivação mínima",
    "pct_visita": "Meta de visitas (%)",
    "meta_visita_por_du": "Visitas por dia útil",
    "meta_visita_interior": "Visitas no interior",
    "meta_cadastro": "Meta de cadastros",
    "meta_geral": "Meta geral",
    "meta_mes_de_casa": "Meta mês de casa",
    "piso_cliente": "Piso por cliente",
    "piso_vendedor": "Piso por vendedor",
    "piso_zona": "Piso por zona",
    "piso_so_com_faturamento": "Piso apenas com faturamento",
    "total_equipe": "Integrantes na equipe",
    "rotina": "Atividades da rotina",
    "transportadoras": "Transportadoras",
    "faixas": "Faixas de apuração",
    "categorias": "Categorias",
    "rv": "Remuneração variável",
    "por_uf": "Parâmetros por UF",
    "por_zona": "Parâmetros por zona",
    "metas_gerais": "Metas gerais",
    "kit": "Grupos de kits",
    "nome": "Nome",
    "uf": "UF",
    "pct": "Percentual",
    "obs": "Observação",
}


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


def _rotulo_chave(k: str) -> str:
    kl = str(k or "").strip()
    if kl in _ROTULOS_CHAVE:
        return _ROTULOS_CHAVE[kl]
    if kl.lower() in _ROTULOS_CHAVE:
        return _ROTULOS_CHAVE[kl.lower()]
    return kl.replace("_", " ").strip().capitalize() or "Item"


def _fmt_data_iso(v: Any) -> str:
    s = str(v or "").strip()
    m = _RE_ISO.match(s)
    if m:
        return f"{m.group(3)}/{m.group(2)}/{m.group(1)}"
    return s


def _fmt_moeda_br(v: Any) -> str:
    try:
        n = float(v)
    except (TypeError, ValueError):
        return str(v or "—")
    s = f"{n:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"R$ {s}"


def _fmt_cel(v: Any) -> str:
    """Formata qualquer valor para leitura humana — nunca despeja JSON cru."""
    if v is None:
        return "—"
    if isinstance(v, bool):
        return "Sim" if v else "Não"
    if isinstance(v, (int, float)):
        if isinstance(v, float) and v.is_integer():
            return str(int(v))
        return str(v).replace(".", ",") if isinstance(v, float) else str(v)
    if isinstance(v, list):
        if not v:
            return "Nenhum"
        if all(not isinstance(x, (dict, list)) for x in v):
            return ", ".join(_fmt_data_iso(x) for x in v[:12]) + (f" (+{len(v) - 12})" if len(v) > 12 else "")
        resumo_itens = []
        for x in v[:6]:
            if isinstance(x, dict):
                partes = [f"{_rotulo_chave(k)}: {_fmt_cel(val)}" for k, val in list(x.items())[:3] if val not in (None, "", [], {})]
                if partes:
                    resumo_itens.append(" · ".join(partes))
            else:
                resumo_itens.append(_fmt_cel(x))
        extra = f" (+{len(v) - 6})" if len(v) > 6 else ""
        return "; ".join(resumo_itens) + extra if resumo_itens else f"{len(v)} registro(s)"
    if isinstance(v, dict):
        if not v:
            return "—"
        partes = [f"{_rotulo_chave(k)}: {_fmt_cel(val)}" for k, val in list(v.items())[:6] if val not in (None, "", [], {})]
        extra = f" (+{len(v) - 6})" if len(v) > 6 else ""
        return " · ".join(partes) + extra if partes else f"{len(v)} item(ns)"
    return _fmt_data_iso(v)


def _linhas_leitura(valor: Any) -> tuple[list[str], list[list[str]]]:
    """Transforma um valor sanitizado (lista de dicts ou dict) em tabela limpa sem JSON cru."""
    if isinstance(valor, list) and valor and all(isinstance(x, dict) for x in valor):
        cols: list[str] = []
        for item in valor:
            for k in item:
                if k not in cols:
                    cols.append(str(k))
        rotulos = [_rotulo_chave(c) for c in cols]
        linhas = [[_fmt_cel(item.get(c)) for c in cols] for item in valor]
        return rotulos, linhas
    if isinstance(valor, dict) and valor:
        cols = ["Parâmetro", "Valor"]
        linhas = [[_rotulo_chave(str(k)), _fmt_cel(val)] for k, val in valor.items()]
        return cols, linhas
    return [], []


def _blocos_planner(valor: dict[str, Any]) -> list[dict[str, Any]]:
    """Frente 1 (T-0089): transforma `planner_config.json` em cartões e tabela de agenda legíveis."""
    blocos: list[dict[str, Any]] = []
    p = valor.get("parametros") if isinstance(valor.get("parametros"), dict) else {}

    if p:
        curvas: list[tuple[str, str]] = []
        for chave, rot in (("curva_s", "Curva S"), ("curva_a", "Curva A"), ("curva_b", "Curva B"), ("curva_c", "Curva C")):
            if chave in p:
                curvas.append((rot, _fmt_moeda_br(p[chave])))
        if "meses_curva" in p:
            curvas.append(("Janela de cálculo", f"Últimos {p['meses_curva']} meses"))
        if "dias_comprante" in p:
            curvas.append(("Comprante", f"{p['dias_comprante']} dias"))
        if any(k in p for k in ("churn_30", "churn_60", "churn_90", "inativo")):
            curvas.append((
                "Faixas Ativo / Churn 30 / 60 / 90+",
                f"{p.get('churn_30', 30)} / {p.get('churn_60', 60)} / {p.get('churn_90', 90)} / {p.get('inativo', 120)} dias",
            ))
        if curvas:
            blocos.append({
                "tipo": "kv",
                "col": 6,
                "titulo": "Curvas de receita (média mensal)",
                "itens": curvas,
            })

        rota: list[tuple[str, str]] = []
        if "visitas_por_dia" in p or "visitas_sexta" in p:
            rota.append(("Teto diário (seg. a qui. / sexta)", f"{p.get('visitas_por_dia', 12)} / {p.get('visitas_sexta', 10)} visitas"))
        if "excedentes_no_sabado" in p:
            rota.append(("Excedentes no sábado", "Ativado" if p["excedentes_no_sabado"] else "Desativado"))
        if "dias_cidade_base" in p or "raio_base_km" in p:
            rota.append(("Dias úteis só cidade base", f"{p.get('dias_cidade_base', 2)} (raio {p.get('raio_base_km', 30)} km)"))
        if "top_semanal" in p or "raio_capital_km" in p:
            rota.append(("Top clientes semanais", f"{p.get('top_semanal', 10)} (raio {p.get('raio_capital_km', 50)} km)"))
        if any(k in p for k in ("jornada_inicio", "jornada_fim", "jornada_fim_sexta")):
            rota.append((
                "Expediente (seg. a qui. / sexta)",
                f"{p.get('jornada_inicio', '08:00')}–{p.get('jornada_fim', '18:00')} / {p.get('jornada_inicio', '08:00')}–{p.get('jornada_fim_sexta', '17:00')}",
            ))
        if "jornada_liquida" in p:
            rota.append(("Jornada líquida meta", str(p["jornada_liquida"])))
        if "jornada_almoco_max" in p:
            rota.append(("Almoço máximo", str(p["jornada_almoco_max"])))
        if rota:
            blocos.append({
                "tipo": "kv",
                "col": 6,
                "titulo": "Rota, cidade base e jornada",
                "itens": rota,
            })

    # Feriados cadastrados
    fer_raw = valor.get("feriados")
    if isinstance(fer_raw, list) and fer_raw:
        fer_linhas = []
        for f in fer_raw:
            if isinstance(f, dict):
                fer_linhas.append([_fmt_data_iso(f.get("data") or f.get("iso")), str(f.get("desc") or f.get("descricao") or "—")])
            else:
                fer_linhas.append([_fmt_data_iso(f), "—"])
        blocos.append({
            "tipo": "tabela",
            "col": 12,
            "titulo": "Feriados cadastrados",
            "colunas": ["Data", "Descrição"],
            "linhas": fer_linhas,
        })

    # Agenda de cidades (rota_cidade): tabela limpa por vendedor e data, sem JSON cru
    rc = valor.get("rota_cidade")
    if isinstance(rc, dict) and rc:
        linhas_rc: list[list[str]] = []
        for vend, mapa in sorted(rc.items()):
            if not isinstance(mapa, dict):
                continue
            datas_ord = sorted(mapa.keys())
            if not datas_ord:
                continue
            cids_unicas: list[str] = []
            for d_iso in datas_ord:
                vals = mapa.get(d_iso)
                if isinstance(vals, list):
                    for item in vals:
                        nome_c = str(item or "").split("|")[-1].strip()
                        if nome_c and nome_c not in cids_unicas:
                            cids_unicas.append(nome_c)
            periodo = f"{_fmt_data_iso(datas_ord[0])} a {_fmt_data_iso(datas_ord[-1])}" if len(datas_ord) > 1 else _fmt_data_iso(datas_ord[0])
            linhas_rc.append([
                f"Vendedor {vend}" if str(vend).isdigit() else str(vend),
                periodo,
                str(len(datas_ord)),
                ", ".join(cids_unicas[:10]) + (f" (+{len(cids_unicas) - 10})" if len(cids_unicas) > 10 else "") or "—",
            ])
        if linhas_rc:
            blocos.append({
                "tipo": "tabela",
                "col": 12,
                "titulo": "Agenda de cidades cadastrada",
                "colunas": ["Vendedor", "Período", "Dias agendados", "Cidades"],
                "linhas": linhas_rc,
            })

    # Demais chaves simples se ainda não houve blocos (ex.: fixture reduzida {"du_mes": 22, "feriados": 1})
    if not blocos:
        itens_simples = [(_rotulo_chave(k), _fmt_cel(v)) for k, v in valor.items()]
        if itens_simples:
            blocos.append({
                "tipo": "kv",
                "col": 12,
                "titulo": "Parâmetros do Planner",
                "itens": itens_simples,
            })

    return _equilibrar_colunas(blocos)


def _equilibrar_colunas(blocos: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """MENOS É MAIS: se uma sequência de cartões de 6 colunas terminar ímpar, estica o último para 12."""
    i = 0
    n = len(blocos)
    while i < n:
        if blocos[i].get("col") == 6:
            j = i
            while j < n and blocos[j].get("col") == 6:
                j += 1
            if (j - i) % 2 == 1:
                blocos[j - 1]["col"] = 12
            i = j
        else:
            i += 1
    return blocos


def _blocos_secao_generica(rotulo: str, valor: Any) -> list[dict[str, Any]]:
    """Organiza qualquer outra seção em cartões chave-valor + tabelas limpas, sem JSON cru."""
    if isinstance(valor, list) and valor and all(isinstance(x, dict) for x in valor):
        cols, linhas = _linhas_leitura(valor)
        return [{"tipo": "tabela", "col": 12, "titulo": rotulo, "colunas": cols, "linhas": linhas}]

    if isinstance(valor, dict) and valor:
        blocos: list[dict[str, Any]] = []
        simples: list[tuple[str, str]] = []
        for k, v in valor.items():
            if isinstance(v, list) and v and all(isinstance(x, dict) for x in v):
                cols, linhas = _linhas_leitura(v)
                blocos.append({"tipo": "tabela", "col": 12, "titulo": _rotulo_chave(k), "colunas": cols, "linhas": linhas})
            elif isinstance(v, dict) and v and all(not isinstance(sv, (dict, list)) for sv in v.values()):
                blocos.append({
                    "tipo": "kv",
                    "col": 6,
                    "titulo": _rotulo_chave(k),
                    "itens": [(_rotulo_chave(sk), _fmt_cel(sv)) for sk, sv in v.items()],
                })
            elif isinstance(v, dict) and v:
                linhas_sub = [[_rotulo_chave(sk), _fmt_cel(sv)] for sk, sv in v.items()]
                blocos.append({"tipo": "tabela", "col": 12, "titulo": _rotulo_chave(k), "colunas": ["Item", "Configuração"], "linhas": linhas_sub})
            else:
                simples.append((_rotulo_chave(k), _fmt_cel(v)))
        if simples:
            blocos.insert(0, {"tipo": "kv", "col": 12 if not blocos else 6, "titulo": f"Parâmetros de {rotulo}", "itens": simples})
        return _equilibrar_colunas(blocos)

    return []


def montar_tela(pacote: dict | None, secao_pedida: str = "") -> dict:
    """Monta o contexto completo para `cadastros_analista.html` (sempre sanitizado e sem JSON cru)."""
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
        blocos = (
            _blocos_planner(valor_limpo)
            if aba_id == "planner" and isinstance(valor_limpo, dict)
            else _blocos_secao_generica(meta["rotulo"], valor_limpo)
        )
        atual = {
            "secao": aba_id,
            "rotulo": meta["rotulo"],
            "descricao": meta["descricao"],
            "disponivel": True,
            "arquivo": str(atual_bruta.get("arquivo") or ""),
            "sha": str(atual_bruta.get("sha") or ""),
            "resumo": str(sanitizar_valor(atual_bruta.get("resumo") or "")),
            "blocos": blocos,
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
            "blocos": [],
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
