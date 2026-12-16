"""Renderizador do Painel Executivo (cartões RRM e abas de painel).

A web só mostra os números que o PC mandou prontos (painel_rrm.calcular):
nada é recalculado. O que sobra aqui é apresentação: formato do percentual,
geometria do anel (SVG) e altura relativa da barra, como o desenho do PC
(`painel_rrm._cartao_pil`, `bap_visual`, paleta CLARO).
"""
from __future__ import annotations

import math
import re
import unicodedata

from . import marca, visitas

R_ANEL = 34
CIRC = 2 * math.pi * R_ANEL


def br(v, d=0) -> str:
    s = f"{v:,.{d}f}"
    return s.replace(",", "\0").replace(".", ",").replace("\0", ".")


def pc(v) -> str:
    return "—" if v is None else br(v) + "%"


def tom_de(p) -> str:
    """Cor do anel: mesma faixa do PC (verde >= 100, amarelo 90-99, vermelho < 90)."""
    if p is None:
        return ""
    return "ok" if p >= 100 else ("atencao" if p >= 90 else "alerta")


def _num(v):
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def _anel(a) -> dict:
    rot, p, sub = (list(a) + [None, None, None])[:3]
    p = _num(p)
    frac = 0.0 if p is None else max(1.0, min(p, 99.9)) / 100
    return {"rot": rot, "pct": pc(p) if p is not None else "", "sub": sub or "",
            "tom": tom_de(p), "arco": round(CIRC * frac, 1), "circ": round(CIRC, 1),
            "tem": p is not None}


def _faixa(f) -> dict:
    rot, var, tom, real = (list(f) + ["", "", "", ""])[:4]
    return {"rot": rot, "var": var or "", "tom": tom if tom in ("ok", "atencao", "alerta") else "",
            "real": real or "—"}


def _barras(est) -> dict | None:
    bs = (est or {}).get("barras") or []
    if not bs:
        return None
    vals = [abs(b[1]) for b in bs if len(b) > 1 and _num(b[1])]
    mx = max(vals) if vals else 1
    out = []
    for b in bs:
        uf, v, txt, rot, tom = (list(b) + [None, "", "", ""])[:5]
        v = _num(v)
        out.append({"uf": uf, "vazio": v is None, "sem_barra": v is not None and v <= 0,
                    "alt": 0 if not v or v <= 0 else round(12 + 80 * abs(v) / mx, 1),
                    "txt": txt or "", "rot": rot or "",
                    "tom": tom if tom in ("ok", "atencao", "alerta") else ""})
    return {"barras": out, "legenda": est.get("legenda") or ""}


def legenda_do_cartao(legenda) -> str:
    """T-0052 (RD-0238): a legenda do cartão só aparece com número próprio; sem número, o rótulo já diz (RD-0063)."""
    leg = str(legenda or "")
    return leg if any(ch.isdigit() for ch in leg) else ""


# T-0069 (contrato §10.14.8): textos da tela do cartão com `tempo`. Uma constante só para cada rótulo.
ROTULO_REALIZADO = "Realizado"
ROTULO_PROJECAO = "Projeção do mês"
ROTULO_PROJECAO_CURTO = "Proj. do mês"
ROTULO_PER_ANT = "per. ant."
# FT5: a regra do comparativo do mês atual aparece UMA vez, no ⓘ do título da página (RN-GER-007)
REGRA_COMPARATIVO = "Mês atual: comparativo até o mesmo DU (com hoje; visitas e clientes sem hoje)."
# FT6 (RN-GER-021, item 7a): os cabeçalhos das tabelas de Faturamento e Volume. Mês atual: "REALIZADO" e "PROJEÇÃO DO MÊS";
# nos outros períodos (mês anterior, mês escolhido): só "REALIZADO", nunca "REAL". Voltar ao que o PC manda = esvaziar as constantes.
ROTULO_TAB_REALIZADO = "REALIZADO"
ROTULO_TAB_PROJECAO = "PROJEÇÃO DO MÊS"
ROTULOS_TABELA_MES_ATUAL = {"REAL": ROTULO_TAB_REALIZADO, "PROJEÇÃO": ROTULO_TAB_PROJECAO}
ROTULOS_TABELA_OUTROS = {"REAL": ROTULO_TAB_REALIZADO}
# A tabela do Volume do PC tem as colunas VOLUME e PROJEÇÃO (em unidades; `relatorios_nucleo.py` cols_vol): mesma troca de rótulos
ROTULOS_TABELA_VOLUME_MES_ATUAL = {"VOLUME": ROTULO_TAB_REALIZADO, "PROJEÇÃO": ROTULO_TAB_PROJECAO}
ROTULOS_TABELA_VOLUME_OUTROS = {"VOLUME": ROTULO_TAB_REALIZADO}
PAINEIS_ROTULOS_TABELA = ("faturamento", "volume")


def rotular_tabelas(tela_f: dict | None, mes_atual: bool = True, aba: str = "faturamento") -> None:
    """FT6: troca o cabeçalho "REAL"/"PROJEÇÃO" das tabelas do painel. Só a palavra inteira, só o rótulo."""
    if aba == "volume":
        troca = ROTULOS_TABELA_VOLUME_MES_ATUAL if mes_atual else ROTULOS_TABELA_VOLUME_OUTROS
    else:
        troca = ROTULOS_TABELA_MES_ATUAL if mes_atual else ROTULOS_TABELA_OUTROS
    for b in (tela_f or {}).get("blocos") or []:
        if b.get("tipo") != "tabela":
            continue
        for c in b.get("cols") or []:
            c["nome"] = troca.get(c["nome"], c["nome"])


# FT6 (RN-GER-021, 7a): o cabeçalho das abas Faturamento e Volume. A web só troca os RÓTULOS dos cartões que o PC manda; nenhum
# número é inventado nem recalculado (o "Real" e a "Projeção" do Faturamento e o "Volume" e a "Projeção" do Volume vêm do PC).
# aba -> {rótulo do PC (começo): rótulo da tela}. No mês atual: REALIZADO e PROJEÇÃO DO MÊS; nos outros períodos só REALIZADO.
ROTULOS_CABECALHO = {"faturamento": {"Real": ROTULO_TAB_REALIZADO, "Projeção": ROTULO_TAB_PROJECAO},
                     "volume": {"Volume": ROTULO_TAB_REALIZADO, "Projeção": ROTULO_TAB_PROJECAO}}
ROTULO_PROJECAO_PC = "Projeção"


def cabecalho_ft6(tela_f: dict | None, aba: str, mes_atual: bool) -> None:
    """FT6: troca o rótulo do cabeçalho (o começo do rótulo do PC; "Real · até 27/11" vira "REALIZADO · até 27/11") e, fora do mês
    atual, tira o cartão "Projeção" (o mês fechado só tem o realizado)."""
    troca = ROTULOS_CABECALHO.get(aba)
    if not troca or not tela_f:
        return
    novo = []
    for k in tela_f["kpis"]:
        rot = k["rot"].strip()
        if rot == ROTULO_PROJECAO_PC and not mes_atual:
            continue
        for de, para in troca.items():
            if rot == de or rot.startswith(de + " "):
                k = {**k, "rot": para + rot[len(de):]}
                break
        novo.append(k)
    tela_f["kpis"] = novo


def _faixa_tempo(comp) -> list[dict]:
    """O comparativo do `tempo` na forma da faixa. Variação que arredonda para 0 fica em cinza (tom vazio, classe neutro)."""
    out = []
    for k in (comp or [])[:3]:
        var = "0%" if k.get("var") == "igual" else str(k.get("var", ""))
        out.append(_faixa([k.get("rotulo", ""), var, k.get("tom", ""), k.get("texto", "—")]))
    return out


_RX_PROJ_FECHADO = re.compile(
    r"(?:proje[çc][ãa]o|projetad[oa]s?|proj\.\s*do\s*m[êe]s|no\s+ritmo\s+de\s+hoje|ritmo\s+de\s+hoje|at[ée]\s+agora)",
    re.I,
)
_RX_PROJ_DIV_META = re.compile(r"proje[çc][ãa]o\s*÷\s*meta", re.I)
COMO_LER_MES_FECHADO = (
    "Anel: atingimento da meta do mês (real ÷ meta). "
    "Faixa: variação contra os meses anteriores fechados. "
    "Barras: por estado (filial da nota)."
)


def sanear_texto_mes_fechado(txt: str) -> str:
    """1B-06 (RN-GER-007): em mês fechado, remove menções a projeção ou 'No ritmo de hoje'."""
    s = str(txt or "").strip()
    if not s or not _RX_PROJ_FECHADO.search(s):
        return s
    s = _RX_PROJ_DIV_META.sub("real ÷ meta", s)
    if not _RX_PROJ_FECHADO.search(s):
        return s
    partes = [p.strip() for p in re.split(r"(?<=[.!?])\s+|(?:\s*[·•|;]\s*)", s) if p.strip()]
    limpas = [p for p in partes if not _RX_PROJ_FECHADO.search(p)]
    return " ".join(limpas).strip()


def cartao(c: dict, fechado: bool = False) -> dict:
    """Um cartão RRM. Com `tempo` (T-0069): o número é o realizado; a projeção só no mês atual; um anel só (`ating`); o
    comparativo do `tempo`. Sem `tempo` (pacote antigo), como na T-0039. Em mês fechado (1B-06, RN-GER-007), remove projeção e 'No ritmo de hoje'."""
    t = c.get("tempo") if isinstance(c.get("tempo"), dict) else None
    out = {"titulo": str(c.get("titulo", "")).upper(), "valor": c.get("valor", ""),
           "legenda": legenda_do_cartao(c.get("legenda")), "chave": str(c.get("chave") or ""),
           "aneis": [_anel(a) for a in c.get("aneis") or []],
           "faixa": [_faixa(f) for f in (c.get("faixa") or [])[:3]],
           "estados": _barras(c.get("estados")), "ajuda": c.get("ajuda") or "", "proj": "", "proj_rot": "", "per_ant": None,
           "aviso_valor": "", "real_rot": ROTULO_REALIZADO}
    if t:
        out["titulo"] = str(t.get("titulo") or c.get("titulo", "")).upper()
        out["valor"] = t["realizado"]["texto"]
        periodo = str(t.get("periodo") or "").strip(" ·")
        pr = None if fechado else t.get("projecao")
        if pr:
            out["proj"] = pr["texto"]
            out["proj_rot"] = f"{ROTULO_PROJECAO_CURTO} ({periodo})" if periodo else ROTULO_PROJECAO
            out["legenda"] = f"{ROTULO_REALIZADO} · {out['proj_rot']} {out['proj']}"
        else:
            out["legenda"] = periodo
        meta = t.get("meta") or {}
        out["aneis"] = [_anel(["MÊS", t["ating"], str(meta.get("texto", "")).removeprefix("R$ ")])] if t.get("ating") is not None else []
        out["faixa"] = _faixa_tempo(t.get("comparativo"))
        if out["estados"]:
            out["estados"]["legenda"] = ""                  # a legenda das barras vai uma vez para o ⓘ do título (simulação 01)
    if fechado:
        out["legenda"] = sanear_texto_mes_fechado(out["legenda"])
        if out["estados"] and out["estados"].get("legenda"):
            out["estados"]["legenda"] = sanear_texto_mes_fechado(out["estados"]["legenda"])
    return out


def cartoes_intervalo(cartoes: list, visao: str, serie: dict, tempo: dict, ini, fim, uf: str | None) -> tuple[list[dict], list[str]]:
    """Os cartões do intervalo de datas (§10.14.12): o número é a soma da série (`intervalo.agregar`), sem anel, sem % e sem
    projeção (FT4); o comparativo é um só, "per. ant." (os N DU imediatamente antes). A web não decide regra: tipo, grupo
    e formato vêm da série."""
    from datetime import date

    from . import intervalo                       # aqui dentro: o `intervalo` importa o `br` deste módulo
    cal = tempo["calendario"]
    ate_b = date.fromisoformat(serie["ate_b"]) if serie.get("ate_b") else None
    de_serie = date.fromisoformat(serie["de"])
    out, fora = [], []
    for c in cartoes:
        base = cartao({**c, "tempo": None, "aneis": [], "faixa": [], "legenda": ""})
        chave = f"{visao}.{c.get('chave', '')}"
        ind = (serie.get("indicadores") or {}).get(chave)
        titulo = str((ind or {}).get("titulo") or (c.get("tempo") or {}).get("titulo") or c.get("titulo", ""))
        if not isinstance(ind, dict) or ind.get("tipo") == "sem_intervalo":
            fora.append(titulo)
            continue
        base["titulo"] = titulo.upper()
        fmt, grupo = ind.get("formato", "inteiro"), ind.get("grupo", "A")
        v = intervalo.agregar(serie, chave, ini, fim, uf, cal)
        base["valor"] = intervalo.formatar(v, fmt)
        if v is None and intervalo.inicio_sem_dados(serie, chave, ini):
            base["aviso_valor"] = intervalo.AVISO_INTERVALO_SEM_INDICADOR
        if v is not None:
            n = intervalo.du_intervalo(ini, fim, cal, grupo, ate_b)
            ant = intervalo.periodo_anterior(ini, n, cal)
            if ant and ant[0] >= de_serie:
                va = intervalo.agregar(serie, chave, ant[0], ant[1], uf, cal)
                var, tom = intervalo.variacao(v, va, fmt, ind.get("bom", "maior") == "maior")      # contrato §10.14.10: "maior" (padrão) ou "menor"; com "menor" a queda é verde
                if var:
                    base["per_ant"] = {"rot": ROTULO_PER_ANT, "var": var, "tom": tom, "real": intervalo.formatar(va, fmt)}
        if grupo == "B" and ate_b and fim > ate_b:
            base["legenda"] = f"até {ate_b.strftime('%d/%m')}"
        bs = []
        for b in ((c.get("estados") or {}).get("barras") or []):
            bv = intervalo.agregar(serie, chave, ini, fim, b[0], cal)
            bs.append([b[0], bv, intervalo.formatar(bv, fmt), "", ""])
        base["estados"] = _barras({"barras": bs}) if bs and v is not None else None
        out.append(base)
    return out, fora


CHAVES_ABAS = (("resultado", "res"), ("produtividade", "prod"), ("por_dia_util", "du"))   # = painel_rrm.VISOES; fonte única (pacotes.ABAS usa esta)
ABAS_OPCIONAIS = ("por_dia_util",)         # T-0022: robô antigo manda só as duas primeiras
# T-0022: as outras 9 abas do Painel Executivo (forma farol, em `paineis` do pacote), na ordem do PC
# nomes curtos (cabem numa linha a 1366, contrato tela-bc3 §13); o nome "Painel Executivo" é o da tela (RD-0038)
PAINEIS = (("resumo", "Resumo"), ("faturamento", "Faturamento"), ("volume", "Volume"),
           ("visitas", "Visitas"), ("positivacao", "Positivação"), ("itens", "Itens"),
           ("markup", "Markup"), ("preco", "Preço"), ("inadimplencia", "Inadimplência"))
PAINEL_CURTO = {"resultado": "Resultado", "produtividade": "Produtividade", "por_dia_util": "Por DU"}   # as 3 abas RRM


_DU = re.compile(r"\((\d+) de (\d+) dias úteis\)")
_DU_FECHADO = re.compile(r"fechado \((\d+) dias úteis\)")


def du_do_painel(abas: list[dict]) -> str:
    """U8/U11: os dias úteis da faixa, lidos do `sub` que o PC mandou nas abas RRM (nada é recalculado). Mês aberto:
    "13 de 19 DU"; mês fechado ("outubro fechado (22 dias úteis)"): "22 DU · mês fechado". Vazio se o PC não mandou."""
    for a in abas or []:
        sub = str((a.get("dados") or {}).get("sub", {}).get(a["visao"], ""))
        m = _DU.search(sub)
        if m:
            return f"{m.group(1)} de {m.group(2)} DU"
        m = _DU_FECHADO.search(sub)
        if m:
            return f"{m.group(1)} DU · mês fechado"
    return ""


def kpis_da_faixa(kpis: list[dict]) -> list[dict]:
    """RD-0065: os cartões comuns vão para a faixa; o que tem barras por estado ou linhas de detalhe fica no corpo (`_resumo.html`)."""
    return [k for k in (kpis or []) if not k.get("estados") and not k.get("linhas")]


def kpis_do_corpo(kpis: list[dict]) -> list[dict]:
    """RD-0065: o complemento de `kpis_da_faixa`: primeiro os com barras por estado, depois os com linhas."""
    ks = kpis or []
    return [k for k in ks if k.get("estados")] + [k for k in ks if not k.get("estados") and k.get("linhas")]


def abas_no_celular(chaves: list, atual) -> list[int]:
    """RD-0065 (b): no celular a barra mostra 3 abas (as duas primeiras e a aberta) e "Mais" leva as outras (contrato §5.3).
    Aba desconhecida = a página caiu na 1ª aba: aparecem as 3 primeiras."""
    pos = list(chaves).index(atual) if atual in chaves else 0
    return [0, 1, pos] if pos > 1 else [0, 1, 2]


def faixa_painel(tela_f: dict | None) -> list[dict]:
    """T-0034 / T-0052: os números da faixa do Painel Executivo, prontos do pacote (nada é recalculado). Aba RRM: a faixa
    fica SEM números (só quando, DU e filtro): todo cartão mostra o seu valor grande, e repeti-lo no topo seria o mesmo
    número duas vezes na tela (RD-0063). Aba de painel: os cartões comuns (os ricos ficam no corpo)."""
    return kpis_da_faixa(tela_f["kpis"]) if tela_f else []


def localizar_paineis(rel: dict) -> list[dict]:
    """T-0022: as abas de painel (forma farol) que o PC mandou, na ordem do PC."""
    ps = (rel or {}).get("paineis")
    ps = ps if isinstance(ps, dict) else {}
    return [{"chave": c, "titulo": t, "so_bap": bool(ps[c].get("so_bap")),
             "ufs": sorted((ps[c].get("recortes") or {}))} for c, t in PAINEIS
            if isinstance(ps.get(c), dict)]


def localizar_abas(rel: dict) -> list[dict]:
    """`rel["abas"]` = {"resultado": aba, "produtividade": aba}; cada aba tem
    `titulo`, `kpis_export`, `painel.blocos[0]` (tipo rrm, visao, dados) e `altura_min`."""
    abas = []
    for chave, visao in CHAVES_ABAS:
        a = (rel.get("abas") or {}).get(chave)
        if not a:
            continue
        b = ((a.get("painel") or {}).get("blocos") or [{}])[0]
        abas.append({"chave": chave, "titulo": a.get("titulo", ""), "visao": visao,
                     "dados": b.get("dados") or {}, "recortes": a.get("recortes") or {}})
    return abas


COMO_LER_ESTADO = ("Número do estado como na barra dele no Painel Executivo do PC; "
                   "% = atingimento da meta do estado, ou variação × mês anterior sem meta. "
                   "Cartão com — não tem número por estado.")


def filtros(aba: dict) -> dict:
    """T-0014: as visões prontas que o PC mandou para esta aba (nada é calculado aqui)."""
    rec = aba.get("recortes") or {}
    return {"ufs": list((rec.get("uf") or {}).keys())}


def escolher_uf(aba: dict, uf: str | None = None) -> str | None:
    """O estado escolhido; fora da lista = BAP inteira."""
    f = filtros(aba)
    uf = (uf or "").upper() or None
    return uf if uf in f["ufs"] else None


def aba_para_tela(aba: dict, uf: str | None = None, fechado: bool = False) -> dict:
    d, v = aba["dados"], aba["visao"]
    sub = (d.get("sub") or {}).get(v, "")
    cartoes = d.get(v) or []
    como_ler = d.get("como_ler") or ""
    if uf:
        # o "como ler" da BAP inteira fala de anel, faixa e barras, que a visão do estado não tem
        como_ler = COMO_LER_ESTADO
        cartoes = ((aba.get("recortes") or {}).get("uf") or {}).get(uf, {}).get("cartoes") or []
        sub = f"{uf} · estado = filial da nota · {sub}" if sub else f"{uf} · estado = filial da nota"
    avisos = list(d.get("avisos") or [])
    if fechado:
        if como_ler and _RX_PROJ_FECHADO.search(como_ler):
            como_ler = COMO_LER_MES_FECHADO if not uf else (sanear_texto_mes_fechado(como_ler) or COMO_LER_ESTADO)
        avisos = [limpo for a in avisos if (limpo := sanear_texto_mes_fechado(a))]
    return {"sub": sub, "uf": uf,
            "cartoes": [cartao(c, fechado=fechado) for c in cartoes], "brutos": cartoes, "visao": v,
            "como_ler": como_ler, "avisos": avisos}


# ---------------------------------------------------------------- faróis (T-0017)
# Forma "farol" do pacote (contrato §10): o PC manda kpis, insights e blocos do painel
# prontos. Aqui só se desenha (barras em HTML/CSS); nada é recalculado.
# T-0036 (desenho §2, P1 = A): o analista vê como o gerente tudo o que não é meta RH nem edição.
# Uma fonte só: com a P1 = B, troca esta linha (e o analista sai das tuplas dos outros faróis).
LEITURA_GERAL = ("admin", "gerente", "analista")
# T-0036 (RD-0004): os faróis do Analista Comercial, lista única (menu, busca e rótulos do `tabelas`)
RIDS_ANALISTA = ("vc_saldo", "vc_markup", "vc_preco", "an_divergencias")
FAROIS = {  # rid -> (nome no PC, perfis que veem)
    "pv_pedidos": ("Farol de Pedidos", LEITURA_GERAL + ("diretor", "pre_venda")),
    "vc_visitas": ("Farol de Visita", LEITURA_GERAL + ("diretor", "vendas")),
    "pl_entregas": ("Farol de Entregas", LEITURA_GERAL + ("diretor", "pos_venda")),
    "pl_inadimplencia": ("Farol de Inadimplência", LEITURA_GERAL + ("diretor", "pos_venda")),
    # T-0037: Farol de Fretes (contrato §10.13); o analista lê como o gerente (RN-GER-017), sem editar
    "pl_fretes": ("Farol de Fretes", LEITURA_GERAL + ("diretor", "pos_venda")),
    # T-0024 (lote 2): o perfil de cada quadrado do PC (bap_central.py)
    "pv_indicadores": ("Painel de indicadores", LEITURA_GERAL + ("diretor", "pre_venda")),
    "vc_base": ("Farol de Clientes", LEITURA_GERAL + ("diretor", "vendas")),
    "vc_planner": ("Farol Roteirização", LEITURA_GERAL + ("diretor", "vendas")),
    "pl_giro": ("Farol de Giro de Produtos", LEITURA_GERAL + ("diretor", "vendas")),
    "pl_frw": ("Farol de Estoque FRW", LEITURA_GERAL + ("diretor", "pre_venda", "pos_venda")),
    # T-0023 v2 (contrato §10.10.1): Pós-venda. O diretor vê só o Resumo (RN-GER-014: ver `tabelas.VE_TABELAS`)
    "pl_garantias": ("Farol de Garantias", LEITURA_GERAL + ("diretor", "pos_venda")),
    "pl_devolucoes": ("Farol de Devolução e Reembolsos", LEITURA_GERAL + ("diretor", "pos_venda")),
    "pl_ncc": ("Farol de NCC", LEITURA_GERAL + ("diretor", "pos_venda")),
    # T-0022: o Farol de Metas Equipe é da área CRM e Pós-venda (vendas), como o de Visita
    "vc_meta": ("Farol de Metas Equipe", LEITURA_GERAL + ("diretor", "vendas")),
    # T-0036 (contrato §10.11.6): Analista Comercial; o diretor vê só o Resumo
    "vc_saldo": ("Farol de Saldo", LEITURA_GERAL + ("diretor",)),
    "vc_markup": ("Farol de Markup", LEITURA_GERAL + ("diretor",)),
    "vc_preco": ("Farol de Preço", LEITURA_GERAL + ("diretor",)),
    "an_divergencias": ("Divergências de clientes Planner × Protheus", LEITURA_GERAL + ("diretor",)),
    # T-0025 v2 (contrato §10.10.1): Farol DDR (3 áreas), Campanhas BAP e Expositores; o diretor vê só o Resumo (RN-GER-014)
    "farol_pv": ("Farol DDR · Pré-venda", LEITURA_GERAL + ("diretor", "pre_venda")),
    "farol_vc": ("Farol DDR · Vendas", LEITURA_GERAL + ("diretor", "vendas")),
    "farol_pl": ("Farol DDR · Pós-venda", LEITURA_GERAL + ("diretor", "pos_venda")),
    "vc_champions": ("Campanhas BAP", LEITURA_GERAL + ("diretor", "vendas")),
    "tm_expositores": ("Farol de Expositores", LEITURA_GERAL + ("diretor",)),
}
PERFIS_DADOS_ROBO = ("admin", "gerente", "diretor")     # T-0043: quem vê a página Dados e robô
PERFIS_CADASTROS = ("admin", "gerente", "diretor", "analista")   # T-0041: Cadastros do Analista (somente leitura)
VEEM_PAINEL = LEITURA_GERAL + ("diretor",)      # T-0036 (P1 = A, RD-0003): o analista vê como o gerente. Quem vê o Painel Executivo: a `/`, a lateral e a rota usam esta tupla só
TONS = ("ok", "atencao", "alerta", "info")
LOTE2 = ("pv_indicadores", "vc_base", "vc_planner", "pl_giro", "pl_frw")    # T-0024: faróis de abas livres
# T-0024 (R4 do parecer de UX): nome curto na barra lateral; o nome completo do PC fica no título da faixa
NOME_MENU = {"pv_indicadores": "Indicadores", "vc_base": "Clientes", "vc_planner": "Roteirização",
             "pl_giro": "Giro de produtos", "pl_frw": "Estoque FRW",
             # T-0036 (revisão de UX, 7): na lateral o nome é curto; o completo fica na faixa
             "vc_saldo": "Saldo", "vc_markup": "Markup", "vc_preco": "Preço", "an_divergencias": "Divergências",
             "pl_garantias": "Garantias", "pl_devolucoes": "Devoluções", "pl_ncc": "NCC",
             # T-0025 v2 (contrato §10.10.1): nomes curtos na lateral
             "farol_pv": "Farol DDR", "farol_vc": "Farol DDR", "farol_pl": "Farol DDR",
             "vc_champions": "Campanhas BAP", "tm_expositores": "Expositores"}
AVISO_UF = "Os outros cartões, o resumo e os gráficos: só na BAP inteira."   # T-0033 (RD-0034): um aviso só
SEM_DADO_UF = "Sem números de {uf} neste pacote."
INDISPONIVEL = "ainda não disponível na web"
_COR = re.compile(r"^#[0-9A-Fa-f]{6}$")


PAINEL_RID, NOME_PAINEL, GRUPO_PAINEL = "vc_painel", "Painel Executivo", "Diretoria"     # T-0050: o Painel é um item do menu e da lista de acesso


def nome_curto(rid: str) -> str:
    """Nome do farol na lateral e na tela de acesso (o completo fica na faixa)."""
    return NOME_MENU.get(rid) or FAROIS[rid][0].removeprefix("Farol de ")


GRUPOS_MENU = (("Pré-venda", ("pv_pedidos", "pv_indicadores", "farol_pv")),
               ("Pós-venda", ("pl_entregas", "pl_inadimplencia", "pl_garantias", "pl_devolucoes", "pl_ncc", "pl_frw", "pl_fretes", "farol_pl")),
               ("Vendas", ("vc_visitas", "vc_meta", "vc_base", "vc_planner", "pl_giro", "vc_champions", "farol_vc")),
               ("Analista Comercial", RIDS_ANALISTA),
               # T-0025 v2 (contrato §10.10.1): Farol de Expositores no grupo Trade
               ("Trade", ("tm_expositores",)))
# T-0036 (revisão UX): o grupo do próprio perfil abre a barra; os outros perfis seguem a ordem de GRUPOS_MENU
GRUPO_DO_PERFIL = {"analista": "Analista Comercial", "trade": "Trade"}


def chave_ptbr(texto: str) -> tuple[str, str]:
    """T-0068: chave alfabética pt-BR normalizando acentos e caixa (ex.: Pós-venda < Pré-venda)."""
    sem = "".join(c for c in unicodedata.normalize("NFD", str(texto or "")) if unicodedata.category(c) != "Mn").casefold()
    return (sem, str(texto or "").casefold())


def grupos_na_ordem(perfil: str) -> tuple:
    """T-0068 (padrão ERP/FDV): grupos sempre na mesma ordem alfabética pt-BR para todos os perfis."""
    return tuple(sorted(GRUPOS_MENU, key=lambda g: chave_ptbr(g[0])))


def menu_lateral(perfil: str, no_pacote: dict, ativo: str | None, painel: bool = False,
                 admin: bool = False, vistos: list | None = None, atualizar_visitas: bool | None = None) -> list[dict]:
    """T-0030 / T-0068: menu lateral único — Início (Painel Executivo) fixo no topo quando o perfil vê;
    demais grupos (inclusive Conta) e itens em ordem alfabética pt-BR, preservando acesso por perfil."""
    meus = dict(farois_do_perfil(perfil) if vistos is None else vistos)     # T-0050: `vistos` = `acesso.farois_do_usuario`
    fixo = []
    if painel:
        fixo.append({"nome": "Início", "fixo": True, "itens": [{"href": "/painel", "nome": NOME_PAINEL,
                                                                "ativo": ativo == "painel"}]})
    grupos = []
    for nome, rids in grupos_na_ordem(perfil):
        itens = [{"href": f"/farol/{r}" if r in no_pacote else "", "nome": nome_curto(r),
                  "ativo": r == ativo}
                 for r in rids if r in meus]
        if "vc_visitas" in rids and (atualizar_visitas if atualizar_visitas is not None else perfil in visitas.PODEM_PEDIR):     # T-0045: ☰ → Atualizar visitas → botão (3 toques)
            itens.append({"href": "/visitas/atualizar", "nome": "Atualizar visitas", "ativo": ativo == "visitas_atualizar"})
        if "vc_planner" in rids and perfil in PERFIS_CADASTROS:             # T-0089: BAP Planner Web (admin, gerente, diretor, analista)
            itens.append({"href": "/planner", "nome": "BAP Planner", "ativo": ativo == "planner"})
        if nome == "Analista Comercial" and perfil in PERFIS_CADASTROS:     # T-0041: Cadastros do Analista (somente leitura)
            itens.append({"href": "/cadastros-analista", "nome": "Cadastros do Analista", "ativo": ativo == "cadastros_analista"})
        if itens:
            itens.sort(key=lambda i: chave_ptbr(i["nome"]))
            grupos.append({"nome": nome, "itens": itens})
    conta = [{"href": "/senha", "nome": "Trocar senha", "ativo": ativo == "senha"}]
    if perfil in PERFIS_DADOS_ROBO:
        conta.append({"href": "/dados-robo", "nome": "Dados e robô", "ativo": ativo == "dados_robo"})
    if admin:
        conta.append({"href": "/usuarios", "nome": "Usuários", "ativo": ativo == "usuarios"})
        grupos.append({"nome": GRUPO_PAINEL, "itens": [
            {"href": "/orcamento-2027", "nome": "Orçamento 2027", "ativo": ativo == "orcamento_2027"},
        ]})
    conta.sort(key=lambda i: chave_ptbr(i["nome"]))
    grupos.append({"nome": "Conta", "itens": conta})
    grupos.sort(key=lambda g: chave_ptbr(g["nome"]))
    return fixo + grupos


def trilha_da_pagina(nav: list[dict], caminho: str, rid: str | None = None, titulo_atual: str = "") -> list[dict]:
    """T-0068 (padrão ERP/FDV): trilha clicável no topo (todo nível anterior com link; só o atual sem link)."""
    if not nav:
        return []
    if caminho in ("/", "/painel"):
        return [{"rotulo": "Início", "href": ""}]

    def _grupo_por_href(alvo: str) -> dict | None:
        return next((g for g in nav if not g.get("fixo") and any(i.get("href") == alvo for i in g.get("itens") or ())), None)

    def _grupo_por_nome(alvo: str) -> dict | None:
        return next((g for g in nav if not g.get("fixo") and any(i.get("nome") == alvo for i in g.get("itens") or ())), None)

    def _href_grupo(g: dict | None, evitar: str = "") -> str:
        if not g:
            return ""
        itens = [i["href"] for i in g.get("itens") or () if i.get("href")]
        outros = [h for h in itens if h != evitar]
        return outros[0] if outros else (itens[0] if itens else "")

    trilha = [{"rotulo": "Início", "href": "/"}]
    if caminho == "/orcamento-2027":
        trilha.append({"rotulo": GRUPO_PAINEL, "href": "/painel"})
        trilha.append({"rotulo": "Orçamento 2027", "href": ""})
        return trilha
    if caminho == "/cadastros-analista":
        trilha.append({"rotulo": "Cadastros do Analista", "href": ""})
        return trilha
    if caminho == "/planner":
        g = _grupo_por_href("/planner")
        href_g = _href_grupo(g, evitar="/planner")
        if g and href_g:
            trilha.append({"rotulo": g["nome"], "href": href_g})
        trilha.append({"rotulo": "BAP Planner", "href": ""})
        return trilha
    if caminho == "/usuarios":
        g = _grupo_por_href("/usuarios")
        href_g = _href_grupo(g, evitar="/usuarios")
        if g and href_g:
            trilha.append({"rotulo": g["nome"], "href": href_g})
        trilha.append({"rotulo": "Usuários", "href": ""})
        return trilha
    if caminho == "/dados-robo":
        g = _grupo_por_href("/dados-robo")
        href_g = _href_grupo(g, evitar="/dados-robo")
        if g and href_g:
            trilha.append({"rotulo": g["nome"], "href": href_g})
        trilha.append({"rotulo": "Dados e robô", "href": ""})
        return trilha
    if caminho == "/senha":
        g = _grupo_por_href("/senha")
        href_g = _href_grupo(g, evitar="/senha")
        if g and href_g and href_g != "/senha":
            trilha.append({"rotulo": g["nome"], "href": href_g})
        trilha.append({"rotulo": "Trocar senha", "href": ""})
        return trilha
    if caminho == "/visitas/atualizar":
        g = _grupo_por_href("/visitas/atualizar")
        href_g = _href_grupo(g, evitar="/visitas/atualizar")
        if g and href_g:
            trilha.append({"rotulo": g["nome"], "href": href_g})
        trilha.append({"rotulo": "Atualizar visitas", "href": ""})
        return trilha
    if rid and rid in FAROIS:
        nome_f = nome_curto(rid)
        url_f = f"/farol/{rid}"
        g = _grupo_por_href(url_f) or _grupo_por_nome(nome_f)
        # Volte ao grupo aberto no menu, sem trocar de relatório.
        href_g = url_f + "#menu-" + str(nav.index(g)) if g else ""
        if g and href_g:
            trilha.append({"rotulo": g["nome"], "href": href_g})
        if caminho == url_f:
            trilha.append({"rotulo": nome_f, "href": ""})
        else:
            trilha.append({"rotulo": nome_f, "href": url_f})
            if caminho.endswith("/parcial"):
                sub = "Parcial"
            elif caminho.endswith("/pdfs"):
                sub = "PDF de cada pessoa"
            elif caminho.endswith("/parametros"):
                sub = "Parâmetros"
            elif caminho.endswith("/editar"):
                sub = titulo_atual or "Editar"
            else:
                sub = titulo_atual or "Detalhes"
            trilha.append({"rotulo": sub, "href": ""})
        return trilha
    if titulo_atual:
        trilha.append({"rotulo": titulo_atual, "href": ""})
        return trilha
    return [{"rotulo": "Início", "href": ""}]


def pagina_inicial(perfil: str, vistos: list | None = None, painel: bool | None = None,
                   padrao: set | None = None) -> str:
    """T-0034 (Alexandre, 26/11, decisão 2 A): admin, diretor e gerente abrem no Painel Executivo; os outros, no primeiro
    farol da área, pela ordem do menu lateral (GRUPOS_MENU). T-0036 (UX 8): o perfil com grupo próprio (analista) abre
    no 1º farol do grupo, antes do Painel. T-0050: `vistos` (faróis do usuário), `painel` (vê o Painel) e `padrao` (os rids
    do perfil, com o Painel: `acesso.padrao_do_perfil`) vêm de `acesso`; o farol liberado a mais só abre a página se nada
    do perfil sobrou. Sem eles, vale o perfil puro."""
    meus = dict(farois_do_perfil(perfil) if vistos is None else vistos)
    if padrao is None:
        padrao = set(dict(farois_do_perfil(perfil))) | ({PAINEL_RID} if perfil in VEEM_PAINEL else set())
    if painel is None:
        painel = PAINEL_RID in padrao
    for nome, rids in GRUPOS_MENU:
        if nome == GRUPO_DO_PERFIL.get(perfil):
            for r in rids:
                if r in meus:
                    return f"/farol/{r}"
    if painel and PAINEL_RID in padrao:
        return "/painel"
    for so_perfil in (True, False):
        for _, rids in GRUPOS_MENU:
            for r in rids:
                if r in meus and (not so_perfil or r in padrao):
                    return f"/farol/{r}"
    return "/painel" if painel else "/senha"


def farois_do_perfil(perfil: str) -> list[tuple[str, str]]:
    return [(rid, nome) for rid, (nome, perfis) in FAROIS.items() if perfil in perfis]


def _tom(t) -> str:
    return t if t in TONS else ""


def _lista(v) -> list:
    return v if isinstance(v, list) else []


def moeda(v) -> str:
    a, sinal = abs(v), "−" if v < 0 else ""
    if a >= 1e6:
        return f"{sinal}R$ {br(a / 1e6, 2)} mi"
    if a >= 1e4:
        return f"{sinal}R$ {br(a / 1e3, 0 if round(a / 1e3, 1) % 1 == 0 else 1)} mil"
    return f"{sinal}R$ {br(a)}"


def fmt_valor(v, formato) -> str:
    v = _num(v)
    if v is None:
        return "—"
    if formato == "moeda":
        return moeda(v)
    if formato in ("pct", "pct1"):
        return br(v, 1) + "%"
    if formato == "dias":
        return br(v, 1) + " dia(s)"
    if formato == "hora":                      # segundos do dia -> 09:48 (como o bap_visual)
        s_ = int(round(v))
        return f"{s_ // 3600:02d}:{s_ % 3600 // 60:02d}"
    if formato == "min":                       # segundos -> 25 min (TMA/TMD)
        return f"{br(v / 60.0, 0)} min"
    if formato == "num1" or (isinstance(v, float) and abs(v) < 100 and v % 1):
        return br(v, 1)
    return br(v)


NBSP = "\u00a0"


def junta(txt) -> str:
    """Não quebra o rótulo no meio do número: só entre o número e 'mil'/'mi'."""
    t = str(txt or "")
    corpo, _, fim = t.rpartition(" ")
    if fim in ("mil", "mi") and corpo:
        return corpo.replace(" ", NBSP) + " " + fim
    return t.replace(" ", NBSP)


def _mini(est) -> dict | None:
    """Barrinhas por estado dentro do cartão (as mesmas do PC): `estados.barras` pronto."""
    b = _barras(est)
    if not b:
        return None
    for x in b["barras"]:
        x["txt"] = junta(x["txt"])
    return b


def _kpi(k) -> dict | None:
    if not isinstance(k, dict):
        return None
    linhas = []
    for ln in _lista(k.get("linhas")):
        if isinstance(ln, (list, tuple)) and len(ln) >= 2:
            linhas.append({"rot": str(ln[0]), "valor": str(ln[1]),
                           "tom": _tom(ln[2] if len(ln) > 2 else "")})
    out = {"rot": str(k.get("rotulo", "")), "valor": str(k.get("valor", "—")),
           "cor": _tom(k.get("cor")), "detalhe": str(k.get("detalhe") or ""), "linhas": linhas,
           "estados": _mini(k.get("estados"))}
    if isinstance(k.get("coluna"), str) and k["coluna"]:
        out["coluna"] = k["coluna"]
    return out


def kpis_para_tela(kpis, restritas: frozenset[str] = frozenset()) -> list[dict]:
    """Os cartões prontos do PC (`kpis` ou `kpis_padrao` da aba) já na forma da tela.
    T-0025 (§10.9.4): cartões com `coluna` em `restritas` saem antes do HTML."""
    return [k for k in map(_kpi, _lista(kpis))
            if k and not cartao_vazio(k) and not (restritas and k.get("coluna") in restritas)]


# T-0020 (decisão do Alexandre, 25/11/2026): cartão sem dado não aparece e o resumo gerencial não repete
# o número que já está nos cartões (R$, % e contagem; a frase só sai quando TODOS os números dela já estão lá).
_NUM_TELA = re.compile(r"R\$ ?-?\d[\d.,]*(?: ?(?:mi|mil)\b)?|-?\d[\d.,]*%|\d[\d.,]*\d|\d")


def _numeros(txt) -> set[str]:
    return {re.sub(r"\s+", " ", m) for m in _NUM_TELA.findall(str(txt or ""))}


def cartao_vazio(k: dict) -> bool:
    """Cartão só com "—" (sem detalhe, linhas nem barras): não aparece na tela."""
    return (str(k.get("valor", "")).strip() in ("", "—", "–", "-") and not k.get("detalhe")
            and not k.get("linhas") and not k.get("estados"))


def sem_repeticao(insights: list[dict], kpis: list[dict]) -> list[dict]:
    """Tira do resumo a frase cujos números (R$, % e contagens) já aparecem todos nos cartões."""
    vistos: set[str] = set()
    for k in kpis:
        for txt in [k.get("rot"), k.get("valor"), k.get("detalhe")] + [
                x for ln in k.get("linhas", []) for x in (ln.get("rot"), ln.get("valor"))]:
            vistos |= _numeros(txt)
    return [i for i in insights if not (_numeros(i.get("texto")) and _numeros(i.get("texto")) <= vistos)]


def datas_proximas(a, b, minutos: int = 60) -> bool:
    """T-0020: o "Baixado do ERP" só aparece quando fica a mais de `minutos` da hora do pacote."""
    from datetime import datetime
    try:
        return abs((datetime.fromisoformat(str(a)) - datetime.fromisoformat(str(b))).total_seconds()) <= minutos * 60
    except (TypeError, ValueError):
        return False


def _insights(linhas) -> list[dict]:
    out = []
    for ln in _lista(linhas):
        if isinstance(ln, (list, tuple)) and len(ln) >= 2:
            out.append({"tom": _tom(ln[0]), "texto": str(ln[1])})
    return out


def _cor(c, padrao) -> str:
    """R1 (UX T-0037): só entra cor da paleta da marca (`marca.TOKENS`); qualquer outra (o AZUL do PC, por exemplo)
    vira o padrão (`--grafico-3`)."""
    if isinstance(c, str) and _COR.match(c):
        c = marca.COR_PC.get(c.lower(), c)                        # A8: a cor antiga do PC vira o token do mesmo papel
        if c.lower() in {v.lower() for v in marca.TOKENS.values() if isinstance(v, str)}:
            return c
    return padrao


def _disposicao(cols, n_series, denso, larga) -> tuple[bool, bool]:
    """(vert, rotv) do gráfico de colunas: valor em pé e rótulo em pé. Num lugar só (RD-0196)."""
    n, maxrot = len(cols), max([len(c["rot"]) for c in cols] or [0])
    vert = 8 < n * max(n_series, 1) and not denso and not larga          # valor em pé: não se sobrepõe
    rotv = not larga and ((n > 5 and maxrot > 5) or (n > 8 and maxrot > (3 if denso else 4)))   # nome comprido em pé
    return vert, rotv


def _bloco_barras(b) -> dict:
    g = b.get("grafico")
    if not isinstance(g, dict):
        raise ValueError("sem gráfico")
    rotulos = [str(x) for x in _lista(g.get("rotulos"))]
    formato = g.get("formato", "num")
    series = []
    for s in _lista(g.get("series")):
        series.append({"nome": str(s.get("nome", "")), "cor": _cor(s.get("cor"), marca.TOKENS["--grafico-3"]),
                       "cor_neg": _cor(s.get("cor_negativo"), marca.TOKENS["--alerta"]),
                       "vals": [_num(v) for v in _lista(s.get("valores"))],
                       "txt": [str(t) for t in _lista(s.get("rotulos"))]})
    meta = _num(g.get("meta"))
    mx = max([abs(v) for s in series for v in s["vals"] if v] + ([abs(meta)] if meta else []) or [1])
    cols = []
    for i, rot in enumerate(rotulos):
        bs = []
        for s in series:
            v = s["vals"][i] if i < len(s["vals"]) else None
            txt = s["txt"][i] if i < len(s["txt"]) else fmt_valor(v, formato)
            bs.append({"txt": "" if not v else junta(txt), "titulo": f"{rot}: {txt}" if v else "",
                       "alt": 0 if not v else round(max(3.0, 100 * abs(v) / mx), 1),
                       "cor": s["cor_neg"] if (v or 0) < 0 else s["cor"]})
        cols.append({"rot": rot, "barras": bs})
    denso = len(cols) > 14
    larga = (_num(b.get("colspan")) or 1) >= 2 and not denso          # A1: o gráfico que pede a largura toda
    for c in cols:                                                       # celular: "DEZ/25" vira "DEZ"
        m = re.match(r"^([A-ZÇ]{3})/\d{2}$", c["rot"])
        c["rot_c"] = m.group(1) if m else c["rot"]
    vert, rotv = _disposicao(cols, len(series), denso, larga)
    return {"tipo": "barras", "larga": larga, "titulo": str(g.get("titulo", "")), "cols": cols,
            "denso": denso, "vert": vert, "rotv": rotv,
            "legenda": [{"nome": s["nome"], "cor": s["cor"]} for s in series if s["nome"]] if len(series) > 1 else [],
            "meta": {"pos": round(100 * abs(meta) / mx, 1), "txt": fmt_valor(meta, formato)} if meta else None,
            "largo": len(cols) > 8}


def _bloco_hbarras(b) -> dict:
    rot = [str(x) for x in _lista(b.get("rotulos"))]
    vals = [_num(v) for v in _lista(b.get("valores"))]
    cores = _lista(b.get("cores"))
    formato = b.get("formato", "num")
    ref = _num(b.get("referencia"))
    mx = max([abs(v) for v in vals if v] + ([abs(ref)] if ref else []) or [1])
    linhas = []
    for i, r_ in enumerate(rot):
        v = vals[i] if i < len(vals) else None
        linhas.append({"rot": r_, "txt": fmt_valor(v, formato),
                       "larg": 0 if not v else round(max(2.0, 100 * abs(v) / mx), 1),
                       "cor": _cor(cores[i] if i < len(cores) else None, marca.TOKENS["--grafico-3"])})
    return {"tipo": "hbarras", "titulo": str(b.get("titulo", "")), "linhas": linhas,
            "ref": {"pos": round(100 * abs(ref) / mx, 1), "txt": fmt_valor(ref, formato)} if ref else None}


MAX_LINHAS_TAB = 200
# Colunas que nunca vão ao site (contrato §10.7.4, bloco `colunas-fora`): a lista é daqui, e o
# `tabelas` importa. Nome inteiro, sem acento e em maiúsculas.
COLUNAS_FORA = frozenset({"TELEFONE", "CELULAR", "WHATSAPP", "CNPJ", "CPF", "E-MAIL", "EMAIL", "CONTATO",
                         "FOTO", "ENDERECO"})
# regra a mais, só do bloco tabela (§10.1): a palavra inteira, "KM/CLIENTE" e "CLIENTES" são números (T-0022)
_CLIENTE_NO_BLOCO = re.compile(r"(?<![\w/])(cliente|raz[aã]o|fantasia)(?!\w)", re.I)
RE_DATA = re.compile(r"^\d{4}-\d{2}-\d{2}")


def _sem_acento(s) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", str(s)) if unicodedata.category(c) != "Mn").upper()


def coluna_fora(nome) -> bool:
    return _sem_acento(nome).strip() in COLUNAS_FORA


def texto_proibido(t) -> bool:
    """RD-0251: alguma palavra do texto é de COLUNAS_FORA (`coluna_fora`, sem acento, com o hífen: "E-MAIL"), ou há
    cliente/razão/fantasia (`_CLIENTE_NO_BLOCO`). Uma lista só: a porta de leitura usa esta."""
    return any(coluna_fora(w) for w in re.findall(r"[\w-]+", _sem_acento(t))) or bool(_CLIENTE_NO_BLOCO.search(str(t or "")))


def coluna_proibida(nome) -> bool:
    """Bloco tabela do painel: a lista do contrato mais coluna de cliente (regra 6 do CLAUDE.md)."""
    return coluna_fora(nome) or bool(_CLIENTE_NO_BLOCO.search(str(nome or "")))


def _nome_col(c) -> str:
    return str(c.get("nome", "")) if isinstance(c, dict) else str(c)


def _tipo_col(c) -> str:
    return str(c.get("tipo", "texto")) if isinstance(c, dict) else "texto"


def fmt_celula(v, tipo, centavos=False, painel=False) -> str:
    """Texto da célula de tabela (a única função: abas, juntas, bloco tabela do painel).
    Moeda sem centavos como o PC; `centavos=True` (Inadimplência) mantém as 2 casas.
    `painel=True` (bloco tabela do Painel e dos faróis): o jeito que o Painel já mostra no ar:
    vazio fora de coluna de texto vira "—" e pct/pct1 levam 1 casa decimal."""
    if painel:
        if v is None or v == "":
            return "—" if tipo != "texto" else ""
        if isinstance(v, str):
            return v
        n = _num(v)
        if n is None:
            return str(v)
        if tipo in ("moeda", "moeda2"):
            return ("−" if n < 0 else "") + "R$ " + br(abs(n), 2 if tipo == "moeda2" else 0)
        if tipo in ("pct", "pct1"):
            return br(n, 1) + "%"
        if tipo in ("num1", "dia"):
            return br(n, 1)
        if tipo == "num2":
            return br(n, 2)
        return br(n, 0 if float(n).is_integer() else 1)
    if v is None or v == "":
        return ""
    n = _num(v)
    if tipo in ("moeda", "moeda2") and n is not None:
        return ("−" if n < 0 else "") + "R$ " + br(abs(n), 2 if (centavos or tipo == "moeda2") else 0)
    if tipo == "int" and n is not None:
        return f"{int(n):,}".replace(",", ".")
    if tipo in ("num", "valor") and n is not None:
        return br(n, 0 if float(n).is_integer() else 1)
    if tipo == "num1" and n is not None:
        return br(n, 1)
    if tipo == "num2" and n is not None:
        return br(n, 2)
    if tipo == "pct" and n is not None:
        return br(n, 0) + "%"
    if tipo == "pct1" and n is not None:
        return br(n, 1) + "%"
    if tipo in ("data", "dia") and isinstance(v, str) and RE_DATA.match(v):
        return f"{v[8:10]}/{v[5:7]}/{v[:4]}"             # sempre com ano
    return str(v)


def _bloco_tabela(b) -> dict:
    """Bloco `tabela` do painel, na forma que o macro `grade` desenha (a mesma das abas)."""
    cols = _lista(b.get("colunas"))
    if not cols or len(cols) > 20:
        raise ValueError("colunas")
    vis = [i for i, c in enumerate(cols) if not (isinstance(c, dict) and c.get("oculta"))]
    vis = vis[:1] + [i for i in vis[1:] if _tipo_col(cols[i]) != "texto"] + [i for i in vis[1:] if _tipo_col(cols[i]) == "texto"]

    def cel(ln, i):
        return {"t": fmt_celula(ln[i] if i < len(ln) else None, _tipo_col(cols[i]), painel=True), "f": None, "c": None, "b": None}

    linhas = [{"tom": "", "cel": [cel(_lista(ln), i) for i in vis]}
              for ln in _lista(b.get("linhas"))[:MAX_LINHAS_TAB]]
    tot = _lista(b.get("total"))
    return {"tipo": "tabela", "titulo": str(b.get("titulo", "")),
            "cols": [{"i": i, "nome": _nome_col(cols[i]), "tipo": _tipo_col(cols[i]),
                      "num": _tipo_col(cols[i]) != "texto", "inteira": False, "livre": False} for i in vis],
            "linhas": linhas, "total": [cel(tot, i) for i in vis] if tot else None, "zebra": False,
            "ord": None, "desc": False}


def _bloco_placar(b) -> dict:
    """T-0022: "Os faróis no mês" do Resumo gerencial (cartões prontos do PC: farol, valor, tom, frase)."""
    cs = []
    for c in _lista(b.get("cartoes")):
        if isinstance(c, dict) and c.get("farol"):
            cs.append({"farol": str(c["farol"]), "valor": str(c.get("valor", "—")), "rot": str(c.get("rotulo") or ""),
                       "tom": _tom(c.get("tom")), "detalhe": str(c.get("detalhe") or ""),
                       "sentido": str(c.get("sentido") or ""), "frase": str(c.get("frase") or ""),
                       "dica": str(c.get("dica") or "")})
    if not cs:
        raise ValueError("sem cartões")
    return {"tipo": "placar", "titulo": str(b.get("titulo", "")), "cartoes": cs}


def _blocos(painel) -> tuple[list[dict], list[dict]]:
    """(insights do painel, blocos desenháveis). Tipo que não sabemos desenhar, ou bloco
    malformado, vira cartão 'ainda não disponível na web' sem quebrar a página."""
    ins, out = [], []
    blocos = [b for b in _lista((painel or {}).get("blocos")) if isinstance(b, dict)]
    blocos.sort(key=lambda b: (_num(b.get("row")) or 0, _num(b.get("col")) or 0))
    for b in blocos:
        try:
            if b.get("tipo") == "insights":
                ins += _insights(b.get("linhas"))
            elif b.get("tipo") == "barras":
                out.append(_bloco_barras(b))
            elif b.get("tipo") == "hbarras":
                out.append(_bloco_hbarras(b))
            elif b.get("tipo") == "tabela":
                out.append(_bloco_tabela(b))
            elif b.get("tipo") == "placar":
                out.append(_bloco_placar(b))
            else:
                raise ValueError("tipo desconhecido")
        except (ValueError, TypeError, AttributeError):
            g = b.get("grafico")
            titulo = b.get("titulo") or (g.get("titulo") if isinstance(g, dict) else "")
            out.append({"tipo": "indisponivel", "titulo": str(titulo or "")})
    # A1: a largura toda só quando é o único gráfico da tela (os outros faróis seguem como estavam)
    if sum(1 for x in out if x.get("tipo") in ("barras", "hbarras")) != 1:
        for x in out:
            if x.get("larga"):
                x["larga"] = False
                x["vert"], x["rotv"] = _disposicao(x["cols"], len(x["cols"][0]["barras"]) if x["cols"] else 1,
                                                   x["denso"], False)
    return ins, out


MAX_GRAFICOS_RESUMO = 5

_RE_PERIODO = re.compile(r"^(.*?)(?: · |\s+)(dia a dia|semana a semana|mês a mês)\b", re.I)
_ROTULO_PERIODO = {"dia a dia": "Dia", "semana a semana": "Semana", "mês a mês": "Mês"}
_ORDEM_PERIODO = {"Dia": 0, "Semana": 1, "Mês": 2}


def _pontos_ativos(b: dict) -> int:
    """Conta quantas colunas/linhas têm valor não vazio no bloco gráfico."""
    if b.get("tipo") == "barras":
        return sum(1 for c in (b.get("cols") or []) if any(x.get("txt") for x in (c.get("barras") or [])))
    if b.get("tipo") == "hbarras":
        return sum(1 for ln in (b.get("linhas") or []) if ln.get("larg"))
    if b.get("tipo") == "periodos":
        return max((_pontos_ativos(v["b"]) for v in (b.get("vistas") or [])), default=0)
    return 0


def agrupar_periodos(blocos: list[dict]) -> list[dict]:
    """T-0024 / T-0071: gráficos "métrica · dia a dia / semana a semana / mês a mês" viram UM cartão por métrica,
    com seletor Dia · Semana · Mês dentro. Abre automaticamente numa visão com dados quando a 1ª está quase vazia."""
    grupos: dict[str, dict] = {}
    out: list[dict] = []
    for b in blocos:
        m = _RE_PERIODO.match(b.get("titulo", "")) if b.get("tipo") == "barras" else None
        if not m:
            out.append(b)
            continue
        chave = m.group(1).strip()
        rot = _ROTULO_PERIODO[m.group(2).lower()]
        g = grupos.get(chave)
        if g is None:
            g = grupos[chave] = {"tipo": "periodos", "titulo": chave, "vistas": [], "padrao_idx": 0}
            out.append(g)
        if not any(v["nome"] == rot for v in g["vistas"]):
            g["vistas"].append({"nome": rot, "b": b})
    res: list[dict] = []
    for g in out:
        if g.get("tipo") != "periodos":
            res.append(g)
            continue
        if len(g["vistas"]) <= 1:
            res.append(g["vistas"][0]["b"])
            continue
        g["vistas"].sort(key=lambda v: _ORDEM_PERIODO.get(v["nome"], 9))
        # Se a 1ª vista (Dia) tiver <= 1 ponto ativo e outra vista (ex.: Mês) tiver dados, abre nela
        if _pontos_ativos(g["vistas"][0]["b"]) <= 1:
            melhor = max(range(len(g["vistas"])), key=lambda i: (_pontos_ativos(g["vistas"][i]["b"]) > 1, i))
            g["padrao_idx"] = melhor if _pontos_ativos(g["vistas"][melhor]["b"]) > 1 else 0
        res.append(g)
    return res


def _dados_do_bloco(b: dict):
    """Os números que o bloco desenha (para achar gráfico repetido); None se não souber."""
    if b.get("tipo") == "periodos":
        return tuple(_dados_do_bloco(v["b"]) for v in b["vistas"])
    if b.get("tipo") == "barras":
        return tuple(tuple(x.get("txt") for x in c.get("barras") or []) for c in b.get("cols") or [])
    if b.get("tipo") == "hbarras":
        return tuple(l.get("txt") for l in b.get("linhas") or [])
    return None


def sem_graficos_repetidos(blocos: list[dict]) -> list[dict]:
    """T-0024 (reteste de UX, N2): o mesmo número não aparece em dois gráficos do Resumo. Sai o bloco que desenha
    os mesmos números de outro, e o gráfico de colunas de uma só série que repete as barras de mesmo assunto
    (ex.: "Venda perdida prevista por filial" × "Venda perdida prevista (R$) por filial")."""
    vistos, saida = set(), []
    for b in blocos:
        d = _dados_do_bloco(b)
        if d is not None and d in vistos:
            continue
        if d is not None:
            vistos.add(d)
        saida.append(b)
    barras_h = [" ".join(b.get("titulo", "").split()[:3]) for b in saida if b.get("tipo") == "hbarras"]
    return [b for b in saida
            if not (b.get("tipo") == "barras" and len(b.get("legenda") or []) <= 1
                    and " ".join(b.get("titulo", "").split()[:3]) in barras_h and len(b.get("cols") or []) <= 12)]


def limitar_graficos_resumo(blocos: list[dict], maximo: int = MAX_GRAFICOS_RESUMO) -> list[dict]:
    """T-0071 (decisão do Alexandre, 04/12/2026): limita todo Resumo a no máximo 5 gráficos decentes.
    Mantém tabelas/placares intactos e prioriza cartões agrupados por período (Dia · Semana · Mês) e gráficos com dados."""
    tipos_graf = ("periodos", "barras", "hbarras")
    idxs = [i for i, b in enumerate(blocos) if b.get("tipo") in tipos_graf]
    if len(idxs) <= maximo:
        return blocos
    # Prioridade: 1) blocos agrupados por período (condensam 3 séries), 2) gráficos com dados, 3) ordem original
    ordenados = sorted(
        idxs,
        key=lambda i: (0 if blocos[i].get("tipo") == "periodos" else 1, 0 if _pontos_ativos(blocos[i]) > 0 else 1, i),
    )
    manter = set(ordenados[:maximo])
    return [b for i, b in enumerate(blocos) if b.get("tipo") not in tipos_graf or i in manter]


def recortes_farol(rel: dict) -> list[str]:
    rec = rel.get("recortes")
    return sorted(rec) if isinstance(rec, dict) else []


def farol_para_tela(rel: dict, uf: str | None = None, rid: str | None = None, perfil: str | None = None,
                    fechado: bool = False) -> dict:
    ufs = recortes_farol(rel)
    uf = (uf or "").upper()
    sem_dado = False
    r_uf = {}
    if uf in ufs:
        r_uf = rel["recortes"][uf]
        rec = [r for r in _lista(r_uf.get("kpis")) if isinstance(r, dict)]
        todos = [k for k in _lista(rel.get("kpis")) if isinstance(k, dict)]
        # cartão da BAP inteira que o estado não tem (ex.: fotos sem filial): "—" sem dica (o `cartao_vazio` o tira e o
        # AVISO_UF diz uma vez só que os outros são da BAP inteira)
        kpis = [next((r for r in rec if r.get("rotulo") == k.get("rotulo")), None)
                or {"rotulo": k.get("rotulo", ""), "valor": "—", "cor": "neutro",
                    **({"coluna": k["coluna"]} if isinstance(k.get("coluna"), str) else {})}
                for k in todos]
        kpis += [r for r in rec if r.get("rotulo") not in {k.get("rotulo") for k in todos}]
    elif re.match(r"^[A-Z]{2}$", uf):
        sem_dado = True
        # estado sem recorte: "—" nos cartões, nunca o número da BAP inteira
        kpis = [{"rotulo": k.get("rotulo", ""), "valor": "—", "cor": "neutro",
                 **({"coluna": k["coluna"]} if isinstance(k.get("coluna"), str) else {})}
                for k in _lista(rel.get("kpis")) if isinstance(k, dict)]
    else:
        uf, kpis = None, rel.get("kpis")
    restritas: frozenset[str] = frozenset()
    if rid and perfil:
        from . import tabelas
        restritas = tabelas.colunas_restritas_do_farol(rid, perfil)
    # T-0022: o estado traz o painel dele (Painel Executivo e Farol de Metas); sem painel, o da BAP inteira
    fonte = r_uf if isinstance(r_uf.get("painel"), dict) else rel
    ins_blocos, blocos = _blocos(fonte.get("painel"))
    # T-0071: vale para TODOS os faróis e painéis — agrupa Dia·Semana·Mês, remove repetidos e limita a no máximo 5 gráficos
    blocos = limitar_graficos_resumo(sem_graficos_repetidos(agrupar_periodos(blocos)))
    cartoes = kpis_para_tela(kpis, restritas=restritas)
    insights = sem_repeticao(_insights(fonte.get("insights_painel")) or ins_blocos, cartoes)
    avisos = [str(a) for a in _lista(rel.get("avisos")) if not str(a).startswith("Sem filtro por estado")]
    if fechado:
        cartoes = [
            {**k,
             "detalhe": sanear_texto_mes_fechado(k.get("detalhe", "")),
             "linhas": [ln for ln in k.get("linhas", [])
                        if not _RX_PROJ_FECHADO.search(f"{ln.get('rot', '')} {ln.get('valor', '')}")]}
            for k in cartoes
            if not _RX_PROJ_FECHADO.search(k.get("rot", ""))
        ]
        insights = [
            {**i, "texto": txt}
            for i in insights
            if (txt := sanear_texto_mes_fechado(i.get("texto", "")))
        ]
        avisos = [txt for a in avisos if (txt := sanear_texto_mes_fechado(a))]
        for b in blocos:
            if b.get("titulo") and _RX_PROJ_FECHADO.search(b["titulo"]):
                b["titulo"] = sanear_texto_mes_fechado(b["titulo"])
            if b.get("tipo") == "placar":
                for c in b.get("cartoes") or []:
                    for k_txt in ("frase", "detalhe", "dica"):
                        if c.get(k_txt) and _RX_PROJ_FECHADO.search(c[k_txt]):
                            c[k_txt] = sanear_texto_mes_fechado(c[k_txt])
    ditas = {i["texto"] for i in insights}                 # RD-0035: a frase fica só em "O que o painel diz"
    for b in blocos:
        for c in (b.get("cartoes") or []) if b.get("tipo") == "placar" else []:
            if c.get("frase") in ditas:
                c["frase"] = ""
    return {"titulo": str(rel.get("titulo", "")), "ufs": ufs, "uf": uf,
            "faixa": bool(rel.get("kpis_faixa")),   # cartões em faixa fina, como o PC
            "kpis": cartoes,
            "insights": insights, "blocos": blocos,
            "avisos": avisos,
            "avisos_info": [str(a) for a in _lista(rel.get("avisos")) if str(a).startswith("Sem filtro por estado")],
            "aviso_uf": (((SEM_DADO_UF.format(uf=uf) + " ") if sem_dado else "") + AVISO_UF
                         if uf and fonte is rel else ""),
            "baixado_em": rel.get("baixado_em"), "so_bap": bool(rel.get("so_bap"))}
