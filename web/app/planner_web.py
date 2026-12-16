"""T-0089 (Frentes 1 e 2): Calendário visual do Farol Roteirização e BAP Planner Web editável.

Regras puras (RN-ROT-005):
- Frente 1: agrupa as visitas filtradas da aba `Calendário` do `vc_planner` em grade mensal
  visual Segunda a Sábado, com contagem de visitas contra o teto diário/sexta, marcação de
  cidade base, feriados e último sábado, e lista completa de clientes por dia para popup.
- Frente 2: carrega parâmetros, feriados, agenda por cidade, zonas e rotas fixas do pacote
  publicado (`cadastros_analista` + `vc_planner`), permite edição validada pela web em
  `/planner` (`admin`, `gerente`, `analista`; `diretor` em leitura) e grava fila atômica
  `0600` para o robô do PC baixar via `/api/planner/pendentes` e confirmar via
  `/api/planner/confirmar` com backup automático antes de aplicar.
- Anti-PII (RN-GER-011): rejeita/mascara qualquer dado pessoal nas entradas.
"""
from __future__ import annotations

import calendar
import hashlib
import json
import re
from datetime import date, datetime
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from . import arquivos, cadastros_analista, edicoes

TZ_MANAUS = ZoneInfo("America/Manaus")

PERFIS_LEITURA: tuple[str, ...] = ("admin", "gerente", "diretor", "analista")
PERFIS_EDICAO: tuple[str, ...] = ("admin", "gerente", "analista")

ARQ_ESTADO = "planner_web_estado.json"
ARQ_PENDENTES = "planner_web_pendentes.json"

DIAS_SEMANA: tuple[str, ...] = ("Segunda", "Terça", "Quarta", "Quinta", "Sexta", "Sábado")
DIAS_CURTO: tuple[str, ...] = ("Seg", "Ter", "Qua", "Qui", "Sex", "Sáb")
MESES_PT: tuple[str, ...] = (
    "", "Janeiro", "Fevereiro", "Março", "Abril", "Maio", "Junho",
    "Julho", "Agosto", "Setembro", "Outubro", "Novembro", "Dezembro",
)

PARAMETROS_PADRAO: dict[str, Any] = {
    "curva_s": 10000.0,
    "curva_a": 5000.0,
    "curva_b": 2000.0,
    "curva_c": 1000.0,
    "meses_curva": 3,
    "dias_comprante": 90,
    "churn_30": 30,
    "churn_60": 60,
    "churn_90": 90,
    "inativo": 120,
    "visitas_por_dia": 12,
    "visitas_sexta": 10,
    "excedentes_no_sabado": True,
    "dias_cidade_base": 2,
    "raio_base_km": 30,
    "top_semanal": 10,
    "raio_capital_km": 50,
    "jornada_inicio": "08:00",
    "jornada_fim": "18:00",
    "jornada_fim_sexta": "17:00",
    "jornada_liquida": "08h00",
    "jornada_almoco_max": "01h30",
}

_RE_ISO_DATA = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_RE_BR_DATA = re.compile(r"^(\d{2})/(\d{2})/(\d{4})$")
_RE_MES = re.compile(r"^(?:19|20)\d{2}-(?:0[1-9]|1[0-2])$")
_RE_HORA = re.compile(r"^[0-2]\d:[0-5]\d$")
_RE_DURACAO = re.compile(r"^[0-2]\d[h:][0-5]\d$")


def json_seguro_html(obj: Any) -> str:
    """Serializa JSON seguro para <script type='application/json'> evitando fechamento </script> (XSS)."""
    return (
        json.dumps(obj, ensure_ascii=False)
        .replace("&", "\\u0026")
        .replace("<", "\\u003c")
        .replace(">", "\\u003e")
        .replace("\u2028", "\\u2028")
        .replace("\u2029", "\\u2029")
    )


def _agora_manaus() -> datetime:
    return datetime.now(TZ_MANAUS)


def _para_iso(valor: Any) -> str:
    s = str(valor or "").strip()
    if _RE_ISO_DATA.match(s):
        a, m, d = s.split("-")
    else:
        mt = _RE_BR_DATA.match(s)
        if not mt:
            return ""
        d, m, a = mt.group(1), mt.group(2), mt.group(3)
    try:
        dt = date(int(a), int(m), int(d))
    except ValueError:
        return ""
    if not (1900 <= dt.year <= 2100):
        return ""
    return dt.isoformat()


def _fmt_br(iso: str) -> str:
    if not _RE_ISO_DATA.match(iso):
        return iso
    a, m, d = iso.split("-")
    return f"{d}/{m}/{a}"


def _rotulo_mes(ym: str) -> str:
    if not _RE_MES.match(ym):
        return ym
    a, m = ym.split("-")
    mi = int(m)
    if 1 <= mi <= 12:
        return f"{MESES_PT[mi]}/{a}"
    return ym


def _num_br_float(v: Any, padrao: float) -> float:
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        return float(v)
    s = str(v or "").strip().replace("R$", "").replace(" ", "")
    if not s:
        return padrao
    if "," in s and "." in s:
        s = s.replace(".", "").replace(",", ".")
    elif "," in s:
        s = s.replace(",", ".")
    try:
        return float(s)
    except ValueError:
        return padrao


def _num_int(v: Any, padrao: int, minimo: int = 0, maximo: int = 9999) -> int:
    try:
        n = int(round(float(str(v).replace(",", ".").strip())))
    except (TypeError, ValueError):
        return padrao
    return max(minimo, min(maximo, n))


def _bool_val(v: Any, padrao: bool) -> bool:
    if isinstance(v, bool):
        return v
    s = str(v or "").strip().lower()
    if s in ("1", "true", "sim", "s", "yes", "on"):
        return True
    if s in ("0", "false", "nao", "não", "n", "no", "off"):
        return False
    return padrao


def _normalizar_duracao(v: Any, padrao: str) -> str:
    s = str(v or "").strip().lower()
    if _RE_DURACAO.match(s):
        return s.replace(":", "h")
    return padrao


def _normalizar_hora(v: Any, padrao: str) -> str:
    s = str(v or "").strip()
    if _RE_HORA.match(s):
        h = int(s[:2])
        if 0 <= h <= 23:
            return s
    return padrao


def _limpar_texto(v: Any, limite: int = 120) -> str:
    s = str(v or "").strip()[:limite]
    if edicoes.tem_pessoal(s):
        return ""
    return s


def _normalizar_parametros(bruto: dict | None) -> dict[str, Any]:
    src = bruto if isinstance(bruto, dict) else {}
    out = dict(PARAMETROS_PADRAO)
    for k in ("curva_s", "curva_a", "curva_b", "curva_c"):
        out[k] = round(max(0.0, _num_br_float(src.get(k), out[k])), 2)
    for k, lo, hi in (
        ("meses_curva", 1, 36),
        ("dias_comprante", 1, 730),
        ("churn_30", 1, 365),
        ("churn_60", 1, 365),
        ("churn_90", 1, 730),
        ("inativo", 1, 1095),
        ("visitas_por_dia", 1, 100),
        ("visitas_sexta", 1, 100),
        ("dias_cidade_base", 0, 22),
        ("raio_base_km", 0, 500),
        ("top_semanal", 0, 200),
        ("raio_capital_km", 0, 500),
    ):
        out[k] = _num_int(src.get(k), out[k], lo, hi)
    out["excedentes_no_sabado"] = _bool_val(src.get("excedentes_no_sabado"), out["excedentes_no_sabado"])
    for k in ("jornada_inicio", "jornada_fim", "jornada_fim_sexta"):
        out[k] = _normalizar_hora(src.get(k), out[k])
    for k in ("jornada_liquida", "jornada_almoco_max"):
        out[k] = _normalizar_duracao(src.get(k), out[k])
    return out


def _normalizar_feriados(bruto: Any) -> list[dict[str, str]]:
    saida: list[dict[str, str]] = []
    vistos: set[str] = set()
    if isinstance(bruto, dict):
        itens = [{"data": k, "desc": v} for k, v in bruto.items()]
    elif isinstance(bruto, list):
        itens = bruto
    else:
        itens = []
    for item in itens:
        if isinstance(item, str):
            iso = _para_iso(item)
            desc = ""
        elif isinstance(item, dict):
            iso = _para_iso(item.get("data") or item.get("iso"))
            desc = _limpar_texto(item.get("desc") or item.get("descricao") or "", 80)
        else:
            continue
        if not iso or iso in vistos:
            continue
        vistos.add(iso)
        saida.append({"data": iso, "desc": desc})
    saida.sort(key=lambda x: x["data"])
    return saida


def _semanas_do_mes(ano: int, mes: int) -> list[dict[str, Any]]:
    """Constrói semanas Segunda a Sábado de um mês (domingos ficam fora, como no BAP Planner)."""
    cal = calendar.Calendar(firstweekday=0)  # 0 = segunda
    semanas: list[dict[str, Any]] = []
    idx_sem = 0
    for sem in cal.monthdatescalendar(ano, mes):
        dias_uteis_sab = [d if d.month == mes else None for d in sem[:6]]  # seg..sáb
        validos = [d for d in dias_uteis_sab if d is not None]
        if not validos:
            continue
        idx_sem += 1
        d0, d1 = validos[0], validos[-1]
        faixa = f"{d0.day:02d} a {d1.day:02d}/{mes:02d}" if d0 != d1 else f"{d0.day:02d}/{mes:02d}"
        semanas.append({
            "rotulo": f"SEMANA {idx_sem}",
            "faixa": faixa,
            "datas": [d.isoformat() if d else None for d in dias_uteis_sab],
        })
    return semanas


def _dias_base_do_mes(ano: int, mes: int, feriados_set: set[str], qtd_dias_base: int) -> set[str]:
    out: set[str] = set()
    if qtd_dias_base <= 0:
        return out
    ultimo = calendar.monthrange(ano, mes)[1]
    for dia in range(1, ultimo + 1):
        dt = date(ano, mes, dia)
        if dt.weekday() < 5:
            iso = dt.isoformat()
            if iso not in feriados_set:
                out.add(iso)
                if len(out) >= qtd_dias_base:
                    break
    return out


def _ultimo_sabado_do_mes(ano: int, mes: int) -> str:
    ultimo = calendar.monthrange(ano, mes)[1]
    for dia in range(ultimo, 0, -1):
        dt = date(ano, mes, dia)
        if dt.weekday() == 5:
            return dt.isoformat()
    return ""


def _extrair_secao_planner(cadastros_pacote: dict | None) -> dict[str, Any]:
    if not isinstance(cadastros_pacote, dict):
        return {}
    for sec in cadastros_pacote.get("secoes") or ():
        if isinstance(sec, dict) and sec.get("secao") == "planner":
            val = sec.get("valor")
            return cadastros_analista.sanitizar_valor(val) if isinstance(val, dict) else {}
    return {}


def montar_calendario_farol(
    tabela_bruta: dict | None,
    idxs_filtrados: list[int] | None,
    cadastros_pacote: dict | None = None,
    estado_web: dict | None = None,
    mes_pedido: str = "",
) -> dict[str, Any]:
    """Frente 1 (RN-ROT-005): transforma a aba `Calendário` do `vc_planner` em grade mensal visual."""
    planner_cfg = _extrair_secao_planner(cadastros_pacote)
    params_base = _normalizar_parametros(
        (estado_web or {}).get("parametros") or planner_cfg.get("parametros")
    )
    feriados_src = (
        estado_web["feriados"]
        if isinstance(estado_web, dict) and "feriados" in estado_web
        else planner_cfg.get("feriados")
    )
    feriados_list = _normalizar_feriados(feriados_src)
    feriados_map = {f["data"]: f["desc"] for f in feriados_list}

    teto_padrao = int(params_base["visitas_por_dia"])
    teto_sexta = int(params_base["visitas_sexta"])
    dias_base_qtd = int(params_base["dias_cidade_base"])

    colunas = [str(c.get("nome") or "").upper() for c in ((tabela_bruta or {}).get("colunas") or ())]
    linhas = (tabela_bruta or {}).get("linhas") or []
    idxs = list(idxs_filtrados) if idxs_filtrados is not None else list(range(len(linhas)))

    def _col(*nomes: str) -> int | None:
        for n in nomes:
            if n in colunas:
                return colunas.index(n)
        return None

    i_data = _col("DATA")
    i_seq = _col("SEQ.", "SEQ")
    i_nome = _col("NOME", "CLIENTE")
    i_bairro = _col("BAIRRO")
    i_cid = _col("CIDADE")
    i_status = _col("STATUS")
    i_curva = _col("CURVA")
    i_vend = _col("VENDEDOR")

    por_dia: dict[str, list[dict[str, Any]]] = {}
    meses_encontrados: dict[str, int] = {}

    for idx in idxs:
        if idx < 0 or idx >= len(linhas):
            continue
        lin = linhas[idx]
        iso = _para_iso(lin[i_data]) if i_data is not None and i_data < len(lin) else ""
        if not iso:
            continue
        ym = iso[:7]
        meses_encontrados[ym] = meses_encontrados.get(ym, 0) + 1
        seq_raw = lin[i_seq] if i_seq is not None and i_seq < len(lin) else ""
        try:
            seq_ord = int(float(str(seq_raw).strip()))
        except (TypeError, ValueError):
            seq_ord = 9999
        item = {
            "seq": str(seq_raw if seq_raw is not None and str(seq_raw).strip() else "—"),
            "seq_ord": seq_ord,
            "cliente": str(lin[i_nome] or "—") if i_nome is not None and i_nome < len(lin) else "—",
            "bairro": str(lin[i_bairro] or "—") if i_bairro is not None and i_bairro < len(lin) else "—",
            "cidade": str(lin[i_cid] or "").strip() if i_cid is not None and i_cid < len(lin) else "",
            "status": str(lin[i_status] or "—") if i_status is not None and i_status < len(lin) else "—",
            "curva": str(lin[i_curva] or "—") if i_curva is not None and i_curva < len(lin) else "—",
            "vendedor": str(lin[i_vend] or "").strip() if i_vend is not None and i_vend < len(lin) else "",
        }
        por_dia.setdefault(iso, []).append(item)

    if mes_pedido and _RE_MES.match(mes_pedido):
        ym_ativo = mes_pedido
    elif meses_encontrados:
        ym_ativo = max(meses_encontrados.items(), key=lambda kv: (kv[1], kv[0]))[0]
    else:
        mes_cfg = str((estado_web or {}).get("mes") or planner_cfg.get("mes") or "")
        ym_ativo = mes_cfg if _RE_MES.match(mes_cfg) else _agora_manaus().strftime("%Y-%m")

    ano, mes = int(ym_ativo[:4]), int(ym_ativo[5:7])
    fer_set = set(feriados_map.keys())
    base_set = _dias_base_do_mes(ano, mes, fer_set, dias_base_qtd)
    ult_sab = _ultimo_sabado_do_mes(ano, mes)

    semanas_out: list[dict[str, Any]] = []
    detalhes_dias: dict[str, dict[str, Any]] = {}
    total_visitas_mes = 0
    dias_com_estouro = 0

    for sem in _semanas_do_mes(ano, mes):
        validos = [d for d in sem["datas"] if d]
        ultimo_impar = validos[-1] if len(validos) % 2 == 1 else ""
        celulas: list[dict[str, Any]] = []
        for pos, iso in enumerate(sem["datas"]):
            if not iso:
                celulas.append({"fora": True})
                continue
            itens = sorted(por_dia.get(iso) or [], key=lambda x: (x["seq_ord"], x["cliente"]))
            vis = len(itens)
            eh_fer = iso in feriados_map
            teto = teto_sexta if pos == 4 else teto_padrao
            estouro = (not eh_fer) and teto > 0 and vis > teto
            pct = min(100, round((vis / teto) * 100)) if teto else 0
            pct_real = round((vis / teto) * 100) if teto else 0
            cids: list[str] = []
            for it in itens:
                if it["cidade"] and it["cidade"] not in cids:
                    cids.append(it["cidade"])
            if not eh_fer:
                total_visitas_mes += vis
                if estouro:
                    dias_com_estouro += 1
            cel = {
                "fora": False,
                "iso": iso,
                "data_br": _fmt_br(iso),
                "dia_num": iso[8:10],
                "dsem": DIAS_CURTO[pos],
                "dsem_nome": DIAS_SEMANA[pos],
                "feriado": eh_fer,
                "feriado_desc": feriados_map.get(iso, ""),
                "base": (not eh_fer) and (iso in base_set),
                "ult_sab": (not eh_fer) and (iso == ult_sab),
                "cidades": cids[:3],
                "cidades_extra": max(0, len(cids) - 3),
                "vis": vis,
                "teto": teto,
                "pct": pct,
                "pct_real": pct_real,
                "estouro": estouro,
                "impar_fim": iso == ultimo_impar,
            }
            celulas.append(cel)
            detalhes_dias[iso] = {
                "iso": iso,
                "data_br": cel["data_br"],
                "dsem_nome": cel["dsem_nome"],
                "feriado": eh_fer,
                "feriado_desc": cel["feriado_desc"],
                "cidades": cids,
                "vis": vis,
                "teto": teto,
                "clientes": [
                    {
                        "seq": it["seq"],
                        "cliente": it["cliente"],
                        "bairro": it["bairro"],
                        "cidade": it["cidade"] or "—",
                        "status": it["status"],
                        "curva": it["curva"],
                    }
                    for it in itens[:200]
                ],
                "truncado": len(itens) > 200,
            }
        semanas_out.append({
            "rotulo": sem["rotulo"],
            "faixa": sem["faixa"],
            "celulas": celulas,
        })

    meses_disponiveis = sorted(set(meses_encontrados.keys()) | {ym_ativo})
    return {
        "mes": ym_ativo,
        "mes_rotulo": _rotulo_mes(ym_ativo),
        "meses": [{"valor": m, "rotulo": _rotulo_mes(m), "ativo": m == ym_ativo} for m in meses_disponiveis],
        "dias_semana": DIAS_SEMANA,
        "semanas": semanas_out,
        "detalhes_json": json_seguro_html(detalhes_dias),
        "total_visitas_mes": total_visitas_mes,
        "dias_com_estouro": dias_com_estouro,
        "teto_padrao": teto_padrao,
        "teto_sexta": teto_sexta,
    }


def _extrair_contexto_vc_planner(vc_planner: dict | None) -> tuple[list[dict], dict[str, list[dict]], list[dict], list[dict]]:
    """Extrai vendedores, cidades por vendedor, zonas e rotas fixas do último pacote `vc_planner`."""
    vendedores: list[dict] = []
    cidades_por_vend: dict[str, list[dict]] = {}
    zonas: list[dict] = []
    rotas_fixas: list[dict] = []

    if not isinstance(vc_planner, dict):
        return vendedores, cidades_por_vend, zonas, rotas_fixas

    tabelas = vc_planner.get("tabelas") or []
    t_zona = next((t for t in tabelas if isinstance(t, dict) and t.get("titulo") == "Por zona"), None)
    if t_zona:
        cols = [str(c.get("nome") or "").upper() for c in t_zona.get("colunas") or ()]
        def _c(n: str) -> int | None:
            return cols.index(n) if n in cols else None
        iz, inome, ivend, iuf, icap = _c("ZONA"), _c("NOME"), _c("VENDEDOR"), _c("UF"), _c("CAPACIDADE/DIA")
        for lin in (t_zona.get("linhas") or [])[:60]:
            zcod = str(lin[iz] or "").strip() if iz is not None and iz < len(lin) else ""
            znome = str(lin[inome] or "").strip() if inome is not None and inome < len(lin) else ""
            vend = str(lin[ivend] or "").strip() if ivend is not None and ivend < len(lin) else ""
            uf = str(lin[iuf] or "").strip().upper()[:2] if iuf is not None and iuf < len(lin) else ""
            cap = _num_int(lin[icap] if icap is not None and icap < len(lin) else 12, 12, 1, 100)
            nome_limpo = _limpar_texto(znome or zcod, 90)
            cod_limpo = _limpar_texto(zcod, 24) or "—"
            if nome_limpo:
                zonas.append({
                    "codigo": cod_limpo,
                    "nome": nome_limpo,
                    "vendedor": _limpar_texto(vend or "Sem vendedor", 60),
                    "supervisor": "—",
                    "uf": uf or "—",
                    "teto": cap,
                    "cidades": "",
                })

    t_cal = next((t for t in tabelas if isinstance(t, dict) and t.get("titulo") == "Calendário"), None)
    if t_cal:
        cols = [str(c.get("nome") or "").upper() for c in t_cal.get("colunas") or ()]
        ivend = cols.index("VENDEDOR") if "VENDEDOR" in cols else None
        icid = cols.index("CIDADE") if "CIDADE" in cols else None
        iuf = cols.index("UF") if "UF" in cols else None
        cont: dict[str, dict[str, dict]] = {}
        for lin in t_cal.get("linhas") or []:
            v = str(lin[ivend] or "").strip() if ivend is not None and ivend < len(lin) else "Geral"
            c = str(lin[icid] or "").strip() if icid is not None and icid < len(lin) else ""
            u = str(lin[iuf] or "").strip().upper()[:2] if iuf is not None and iuf < len(lin) else ""
            if not c:
                continue
            key = f"{u}|{c}" if u else c
            vc = cont.setdefault(v, {})
            if key not in vc:
                vc[key] = {"chave": key, "nome": c, "uf": u, "vis": 0}
            vc[key]["vis"] += 1
        for v_nome in sorted(cont.keys()):
            vendedores.append({"id": v_nome, "rotulo": v_nome})
            cidades_por_vend[v_nome] = sorted(cont[v_nome].values(), key=lambda x: (-x["vis"], x["nome"]))[:25]

    return vendedores, cidades_por_vend, zonas, rotas_fixas


def _carregar_json_seguro(arq: Path, padrao: Any) -> Any:
    if not arq.is_file():
        return padrao
    try:
        return json.loads(arq.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return padrao


def carregar_estado(
    dados_dir: Path,
    cadastros_pacote: dict | None = None,
    vc_planner: dict | None = None,
) -> dict[str, Any]:
    """Monta o estado completo do BAP Planner Web (base do PC + sobreposição salva na web)."""
    planner_pc = _extrair_secao_planner(cadastros_pacote)
    salvo = _carregar_json_seguro(dados_dir / ARQ_ESTADO, {})
    if not isinstance(salvo, dict):
        salvo = {}

    mes_pc = str(planner_pc.get("mes") or "")
    mes_salvo = str(salvo.get("mes") or "")
    mes = mes_salvo if _RE_MES.match(mes_salvo) else (mes_pc if _RE_MES.match(mes_pc) else _agora_manaus().strftime("%Y-%m"))

    parametros = _normalizar_parametros(salvo.get("parametros") or planner_pc.get("parametros"))
    feriados = _normalizar_feriados(
        salvo["feriados"] if "feriados" in salvo else planner_pc.get("feriados")
    )
    rota_cidade_base = planner_pc.get("rota_cidade") if isinstance(planner_pc.get("rota_cidade"), dict) else {}
    rota_cidade = salvo.get("rota_cidade") if isinstance(salvo.get("rota_cidade"), dict) else rota_cidade_base

    vendedores_pac, cidades_por_vend, zonas_pac, rotas_pac = _extrair_contexto_vc_planner(vc_planner)

    # Inclui vendedores presentes em rota_cidade mesmo quando vc_planner não veio
    vids = {v["id"] for v in vendedores_pac}
    for vk in sorted(rota_cidade.keys()):
        if vk not in vids:
            vendedores_pac.append({"id": vk, "rotulo": f"Vendedor {vk}" if vk.isdigit() else vk})
            vids.add(vk)
    if not vendedores_pac:
        vendedores_pac = [{"id": "padrao", "rotulo": "Equipe padrão"}]

    # Garante lista de cidades conhecidas para cada vendedor
    for vk, mapa_dias in rota_cidade.items():
        if not isinstance(mapa_dias, dict):
            continue
        conhecidas = {c["chave"]: c for c in cidades_por_vend.get(vk, [])}
        for _iso, cids in mapa_dias.items():
            if not isinstance(cids, list):
                continue
            for item in cids:
                s = str(item or "").strip()
                if not s:
                    continue
                if "|" in s:
                    u, n = s.split("|", 1)
                else:
                    u, n = "", s
                if s not in conhecidas:
                    conhecidas[s] = {"chave": s, "nome": n.strip(), "uf": u.strip().upper()[:2], "vis": 6}
        cidades_por_vend[vk] = sorted(conhecidas.values(), key=lambda x: x["nome"])

    zonas_raw = salvo.get("zonas") if isinstance(salvo.get("zonas"), list) else zonas_pac
    zonas = [
        {"codigo": str(z.get("codigo") or "—"), **z}
        for z in zonas_raw
        if isinstance(z, dict)
    ]
    rotas_fixas = salvo.get("rotas_fixas") if isinstance(salvo.get("rotas_fixas"), list) else rotas_pac

    pendentes = listar_pendentes(dados_dir)
    atualizado_em = str(salvo.get("atualizado_em") or (cadastros_pacote or {}).get("alterado_em") or "")

    ano, mes_num = int(mes[:4]), int(mes[5:7])
    fer_set = {f["data"] for f in feriados}
    du_mes = sum(
        1
        for dia in range(1, calendar.monthrange(ano, mes_num)[1] + 1)
        if date(ano, mes_num, dia).weekday() < 5 and date(ano, mes_num, dia).isoformat() not in fer_set
    )

    meses_opcoes = []
    for delta in (-1, 0, 1, 2):
        tot = ano * 12 + (mes_num - 1) + delta
        a_op, m_op = divmod(tot, 12)
        ym_op = f"{a_op:04d}-{m_op + 1:02d}"
        meses_opcoes.append({"valor": ym_op, "rotulo": _rotulo_mes(ym_op)})

    return {
        "mes": mes,
        "mes_rotulo": _rotulo_mes(mes),
        "meses_opcoes": meses_opcoes,
        "du_mes": du_mes,
        "parametros": parametros,
        "feriados": feriados,
        "rota_cidade": rota_cidade,
        "vendedores": vendedores_pac,
        "cidades_por_vend": cidades_por_vend,
        "zonas": zonas,
        "rotas_fixas": rotas_fixas,
        "semanas": _semanas_do_mes(ano, mes_num),
        "dias_base": sorted(_dias_base_do_mes(ano, mes_num, fer_set, int(parametros["dias_cidade_base"]))),
        "ultimo_sabado": _ultimo_sabado_do_mes(ano, mes_num),
        "pendentes_pc": len(pendentes),
        "atualizado_em": atualizado_em,
        "total_zonas_pc": _num_int(planner_pc.get("total_zonas"), len(zonas), 0, 999999),
        "total_areas_pc": _num_int(planner_pc.get("total_areas"), 0, 0, 999999),
        "total_rotas_fixas_pc": _num_int(planner_pc.get("total_rotas_fixas"), len(rotas_fixas), 0, 999999),
    }


def validar_payload_planner(payload: Any) -> tuple[dict[str, Any] | None, str | None]:
    """Valida e sanitiza o payload enviado por `POST /planner/salvar` (RN-ROT-005 + RN-GER-011)."""
    if not isinstance(payload, dict):
        return None, "Dados inválidos para salvar o BAP Planner."

    mes = str(payload.get("mes") or "").strip()
    if not _RE_MES.match(mes):
        mes = _agora_manaus().strftime("%Y-%m")

    parametros = _normalizar_parametros(payload.get("parametros"))
    feriados = _normalizar_feriados(payload.get("feriados"))

    rota_raw = payload.get("rota_cidade")
    rota_cidade: dict[str, dict[str, list[str]]] = {}
    if isinstance(rota_raw, dict):
        for vend, dias in list(rota_raw.items())[:200]:
            vk = _limpar_texto(vend, 80)
            if not vk or not isinstance(dias, dict):
                continue
            limpo_dias: dict[str, list[str]] = {}
            for iso, cids in list(dias.items())[:62]:
                iso_ok = _para_iso(iso)
                if not iso_ok or not isinstance(cids, list):
                    continue
                lista_cids = []
                for c in cids[:20]:
                    ct = _limpar_texto(c, 80)
                    if ct and ct not in lista_cids:
                        lista_cids.append(ct)
                limpo_dias[iso_ok] = lista_cids
            rota_cidade[vk] = limpo_dias

    zonas_out: list[dict[str, Any]] = []
    if isinstance(payload.get("zonas"), list):
        for z in payload["zonas"][:200]:
            if not isinstance(z, dict):
                continue
            nome = _limpar_texto(z.get("nome"), 90)
            if not nome:
                continue
            zonas_out.append({
                "codigo": _limpar_texto(z.get("codigo"), 24) or "—",
                "nome": nome,
                "vendedor": _limpar_texto(z.get("vendedor") or "Sem vendedor", 60) or "Sem vendedor",
                "supervisor": _limpar_texto(z.get("supervisor") or "—", 60) or "—",
                "uf": _limpar_texto(z.get("uf") or "", 2).upper(),
                "teto": _num_int(z.get("teto"), int(parametros["visitas_por_dia"]), 1, 100),
                "cidades": _limpar_texto(z.get("cidades"), 200),
            })

    rotas_out: list[dict[str, str]] = []
    if isinstance(payload.get("rotas_fixas"), list):
        for r in payload["rotas_fixas"][:300]:
            if not isinstance(r, dict):
                continue
            cli = _limpar_texto(r.get("cliente"), 100)
            if not cli:
                continue
            rotas_out.append({
                "cliente": cli,
                "cidade": _limpar_texto(r.get("cidade"), 80),
                "vendedor": _limpar_texto(r.get("vendedor"), 60),
                "dia_fixo": _limpar_texto(r.get("dia_fixo") or "Segunda-feira", 30),
                "frequencia": _limpar_texto(r.get("frequencia") or "Semanal", 30),
            })

    return {
        "mes": mes,
        "parametros": parametros,
        "feriados": feriados,
        "rota_cidade": rota_cidade,
        "zonas": zonas_out,
        "rotas_fixas": rotas_out,
    }, None


def salvar_alteracao(dados_dir: Path, usuario_login: str, payload: dict[str, Any]) -> tuple[dict[str, Any] | None, str | None]:
    """Grava o estado do Planner Web e enfileira revisão pendente para o robô no PC (`0600`)."""
    limpo, erro = validar_payload_planner(payload)
    if erro or limpo is None:
        return None, erro or "Dados inválidos."

    agora_iso = _agora_manaus().isoformat(timespec="seconds")
    estado = dict(limpo)
    estado["atualizado_em"] = agora_iso
    estado["atualizado_por"] = str(usuario_login or "")[:60]
    arquivos.gravar_json(dados_dir / ARQ_ESTADO, estado, indent=2)

    bruto_hash = json.dumps(limpo, sort_keys=True, ensure_ascii=False).encode("utf-8")
    rev_id = f"pw-{_agora_manaus().strftime('%Y%m%d%H%M%S')}-{hashlib.sha256(bruto_hash).hexdigest()[:8]}"

    fila = _carregar_json_seguro(dados_dir / ARQ_PENDENTES, [])
    if not isinstance(fila, list):
        fila = []
    # Mantém histórico recente (até 50 registros) e substitui pendente anterior por revisão consolidada
    fila = [r for r in fila if isinstance(r, dict) and r.get("status") != "pendente"][-49:]
    registro = {
        "id": rev_id,
        "status": "pendente",
        "criado_em": agora_iso,
        "usuario": str(usuario_login or "")[:60],
        "alteracoes": limpo,
    }
    fila.append(registro)
    arquivos.gravar_json(dados_dir / ARQ_PENDENTES, fila, indent=2)
    return registro, None


def listar_pendentes(dados_dir: Path) -> list[dict[str, Any]]:
    fila = _carregar_json_seguro(dados_dir / ARQ_PENDENTES, [])
    if not isinstance(fila, list):
        return []
    return [r for r in fila if isinstance(r, dict) and r.get("status") == "pendente"]


def confirmar_pendente(dados_dir: Path, rev_id: str, ok: bool = True, detalhe: str = "") -> dict[str, Any]:
    """Confirma aplicação (ou erro) de uma revisão pelo robô no PC (idempotente)."""
    rid = str(rev_id or "").strip()
    if not rid:
        return {"ok": False, "erro": "id ausente"}
    fila = _carregar_json_seguro(dados_dir / ARQ_PENDENTES, [])
    if not isinstance(fila, list):
        return {"ok": False, "erro": "fila vazia"}
    achou = False
    for r in fila:
        if isinstance(r, dict) and r.get("id") == rid:
            r["status"] = "aplicado" if ok else "erro"
            r["confirmado_em"] = _agora_manaus().isoformat(timespec="seconds")
            r["detalhe"] = _limpar_texto(detalhe, 160)
            achou = True
    if achou:
        arquivos.gravar_json(dados_dir / ARQ_PENDENTES, fila, indent=2)
    return {"ok": achou, "id": rid, "status": ("aplicado" if ok else "erro") if achou else "nao_encontrado"}
