"""T-0073 — Orçamento 2027 · BAP DISTRIBUIÇÃO (menu Diretoria › Orçamento 2027, rota /orcamento-2027).

Regras de negócio puras (RN-DIR-001):
- Base oficial APR da BU fiscal "BAP DISTRIBUIÇÃO": 19 contas contábeis oficiais
  (Realizado 2026 + projeção R$ 2.887.650 | Orçado APR 2027 R$ 2.250.751)
  + 4 rubricas operacionais complementares de Trade e Marketing.
- Percentual sobre a Receita Líquida: usa o faturamento líquido faturado de devolução
  pela data da NF, sem CNPJs internos (BAP AUTOPARTS / FRW / PMZ DISTRIBUIDORA) e sem
  conta 000040 (RN-GER-002), lido do pacote publicado (`vc_painel_serie` / `vc_painel`)
  sem alterar `bap_dados.VERSAO` (mantida em 27).
- Travas interativas de execução salvas em JSON próprio da diretoria
  (`<BAP_WEB_DADOS>/orcamento_2027_diretoria.json`), com escrita atômica e sem PII.
"""
from __future__ import annotations

import csv
import io
import json
import re
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from . import arquivos, edicoes, intervalo
from .render import br as _br

TZ_MANAUS = ZoneInfo("America/Manaus")
ARQUIVO_TRAVAS = "orcamento_2027_diretoria.json"
BU_OFICIAL = "BAP DISTRIBUIÇÃO"
RECEITA_FALLBACK_ANUAL = 18_000_000.0  # R$ 1,5 mi/mês x 12 (RN-MET) quando sem pacote publicado
ORCADO_2026_REF_APR = 4_697_861

MACROBLOCOS: tuple[tuple[str, str], ...] = (
    ("pessoal", "Pessoal fixo e encargos"),
    ("variavel", "Remuneração variável e premiação"),
    ("frota", "Frota, deslocamento e viagens"),
    ("beneficios", "Benefícios, TI e participações"),
    ("trade_mkt", "Trade e Marketing (complementares)"),
)
MACROBLOCO_NOME: dict[str, str] = dict(MACROBLOCOS)
MACROBLOCO_CURTO: dict[str, str] = {
    "pessoal": "Pessoal",
    "variavel": "Variável",
    "frota": "Frota e viagens",
    "beneficios": "Benefícios e TI",
    "trade_mkt": "Trade & Mkt",
}


@dataclass(frozen=True)
class ContaBase:
    codigo: str
    conta: str
    macrobloco: str
    tipo: str  # "apr" | "trade_mkt"
    orcado_2026: int
    realizado_2026: int
    apr_2027: int


# 19 contas oficiais enviadas pela APR (BU fiscal BAP DISTRIBUIÇÃO)
CONTAS_APR: tuple[ContaBase, ...] = (
    ContaBase("salario", "SALARIO", "pessoal", "apr", 941_019, 684_744, 721_109),
    ContaBase("encargos", "ENCARGOS", "pessoal", "apr", 743_746, 376_447, 354_205),
    ContaBase("alugueis_veiculos", "ALUGUEIS DE VEICULOS", "frota", "apr", 758_908, 587_142, 307_060),
    ContaBase("combustivel", "COMBUSTÍVEL - BENEFÍCIO", "frota", "apr", 223_125, 210_888, 190_839),
    ContaBase("comissoes_vendas", "COMISSOES S/ VENDAS", "variavel", "apr", 279_250, 94_143, 139_837),
    ContaBase("comissao", "COMISSAO", "variavel", "apr", 765_131, 192_527, 115_363),
    ContaBase("cartao_premiacao", "CARTAO PREMIACAO", "variavel", "apr", 170_600, 115_368, 99_247),
    ContaBase("ticket", "TICKET ALIMENTAÇÃO / REFEIÇÃO", "beneficios", "apr", 0, 128_702, 96_700),
    ContaBase("decimo_terceiro", "13o. SALARIO", "pessoal", "apr", 160_435, 78_731, 72_228),
    ContaBase("viagens", "GASTOS C/ VIAGENS", "frota", "apr", 310_263, 164_591, 48_000),
    ContaBase("rescisao", "RESCISAO", "pessoal", "apr", 0, 163_739, 28_844),
    ContaBase("dsr", "DSR", "variavel", "apr", 307_579, 47_208, 25_287),
    ContaBase("ferias", "FÉRIAS", "pessoal", "apr", 0, 1_140, 24_076),
    ContaBase("plano_saude", "PLANO DE SAUDE", "beneficios", "apr", 7_640, 29_656, 22_163),
    ContaBase("mat_informatica", "GASTOS C/ MAT. DE INFORMATICA", "beneficios", "apr", 5_416, 0, 5_633),
    ContaBase("vale_transporte", "VALE TRANSPORTE", "beneficios", "apr", 0, 5_180, 5_320),
    ContaBase("hora_extra", "HORA EXTRA", "pessoal", "apr", 24_750, 19_158, 4_975),
    ContaBase("uber", "UBER", "frota", "apr", 0, 447, 0),
    ContaBase("partic_trabalhadores", "(-) PARTIC.DOS TRABALHADORES", "beneficios", "apr", 0, -12_161, -10_135),
)

# 4 rubricas operacionais complementares de Trade e Marketing (fora da planilha APR base)
CONTAS_TRADE_MKT: tuple[ContaBase, ...] = (
    ContaBase("trade_pdv", "TRADE PDV E EXPOSITORES BAP AUTOPARTS", "trade_mkt", "trade_mkt", 0, 0, 0),
    ContaBase("verba_cooperada", "VERBA COOPERADA / BONIFICAÇÃO", "trade_mkt", "trade_mkt", 0, 0, 0),
    ContaBase("mkt_catalogo", "MARKETING, CATÁLOGO E OFICINAS", "trade_mkt", "trade_mkt", 0, 0, 0),
    ContaBase("brindes", "BRINDES PROMOCIONAIS", "trade_mkt", "trade_mkt", 0, 0, 0),
)

TODAS_CONTAS: tuple[ContaBase, ...] = CONTAS_APR + CONTAS_TRADE_MKT

# Rateio padrão das 4 rubricas complementares de Trade e Marketing (soma = 1,00)
RATEIO_TRADE_MKT: dict[str, float] = {
    "trade_pdv": 0.40,
    "verba_cooperada": 0.30,
    "mkt_catalogo": 0.20,
    "brindes": 0.10,
}

# Realocação recomendada dentro do teto APR (soma líquida = 0 -> mantém teto R$ 2.250.751)
# Reduz folgas identificadas vs ritmo 2026 para financiar viagens (+R$ 48.000) e Trade & Marketing (+R$ 80.000)
AJUSTES_REALOCACAO_RECOMENDADA: dict[str, int] = {
    "comissoes_vendas": -40_000,   # APR 139.837 vs Real 2026 94.143 (folga de +48,5%)
    "salario": -36_000,            # APR 721.109 vs Real 2026 684.744 (folga de +5,3%)
    "ferias": -18_000,             # APR 24.076 vs Real 2026 1.140
    "rescisao": -14_000,           # APR 28.844 — controle de turnover
    "encargos": -20_000,           # proporcional ao ajuste de folha/férias
    "viagens": 48_000,             # recompõe corte crítico de -70,8% (48.000 -> 96.000)
    "trade_pdv": 32_000,           # 40% de R$ 80.000
    "verba_cooperada": 24_000,     # 30% de R$ 80.000
    "mkt_catalogo": 16_000,        # 20% de R$ 80.000
    "brindes": 8_000,              # 10% de R$ 80.000
}

CENARIOS_VALIDOS = ("original_apr", "realocacao_recomendada", "simular_20p_16c", "personalizado")
CENARIO_ROTULO: dict[str, str] = {
    "original_apr": "Original APR (sem ajuste)",
    "realocacao_recomendada": "Realocação recomendada (dentro do teto APR)",
    "simular_20p_16c": "Simulação 20 pessoas + 16 carros",
    "personalizado": "Travas personalizadas da Diretoria",
}


def travas_padrao(cenario: str = "original_apr") -> dict[str, Any]:
    """Devolve o dicionário de travas padrão para o cenário pedido."""
    if cenario == "realocacao_recomendada":
        return {
            "cenario": "realocacao_recomendada",
            "headcount_equipe": 18,
            "frota_carros": 12,
            "custo_carro_mes": 2_132,
            "verba_viagens_ano": 96_000,
            "verba_trade_mkt": 80_000,
            "trava_teto_apr": True,
            "receita_liquida_alvo": 0,
            "observacao_pauta": "Realocação neutra no teto APR para recompor viagens e ativar Trade/Marketing.",
        }
    if cenario == "simular_20p_16c":
        return {
            "cenario": "simular_20p_16c",
            "headcount_equipe": 20,
            "frota_carros": 16,
            "custo_carro_mes": 2_132,
            "verba_viagens_ano": 120_000,
            "verba_trade_mkt": 120_000,
            "trava_teto_apr": False,
            "receita_liquida_alvo": 0,
            "observacao_pauta": "Expansão operacional para 20 pessoas + 16 veículos + verba dedicada de Trade/MKT.",
        }
    return {
        "cenario": "original_apr",
        "headcount_equipe": 18,
        "frota_carros": 12,
        "custo_carro_mes": 2_132,
        "verba_viagens_ano": 48_000,
        "verba_trade_mkt": 0,
        "trava_teto_apr": True,
        "receita_liquida_alvo": 0,
        "observacao_pauta": "",
    }


_RE_MILHAR_BR = re.compile(r"^[+-]?\d{1,3}(\.\d{3})+(,\d+)?$")


def _int_lim(val: Any, padrao: int, minimo: int, maximo: int) -> int:
    if isinstance(val, bool) or val is None:
        return padrao
    if isinstance(val, (int, float)):
        n = int(round(val))
    else:
        s = str(val).strip()
        if not s:
            return padrao
        if _RE_MILHAR_BR.match(s):
            s = s.replace(".", "").replace(",", ".")
        elif "," in s and "." not in s:
            s = s.replace(",", ".")
        try:
            n = int(round(float(s)))
        except ValueError:
            return padrao
    return max(minimo, min(maximo, n))


def sanitizar_travas(bruto: dict[str, Any] | None) -> dict[str, Any]:
    """Normaliza e valida as travas antes de gravar ou calcular (defesa em profundidade sem PII)."""
    d = bruto if isinstance(bruto, dict) else {}
    cen = str(d.get("cenario") or "original_apr").strip()
    if cen not in CENARIOS_VALIDOS:
        cen = "original_apr"
    base = travas_padrao(cen if cen != "personalizado" else "original_apr")
    obs = str(d.get("observacao_pauta") or "").strip()[:240]
    if obs and edicoes.tem_pessoal(obs):
        obs = ""
    trava_raw = d.get("trava_teto_apr", base["trava_teto_apr"])
    trava = trava_raw if isinstance(trava_raw, bool) else str(trava_raw).strip().lower() in ("1", "true", "sim", "on")
    return {
        "cenario": cen,
        "headcount_equipe": _int_lim(d.get("headcount_equipe"), base["headcount_equipe"], 8, 50),
        "frota_carros": _int_lim(d.get("frota_carros"), base["frota_carros"], 0, 40),
        "custo_carro_mes": _int_lim(d.get("custo_carro_mes"), base["custo_carro_mes"], 800, 10_000),
        "verba_viagens_ano": _int_lim(d.get("verba_viagens_ano"), base["verba_viagens_ano"], 0, 500_000),
        "verba_trade_mkt": _int_lim(d.get("verba_trade_mkt"), base["verba_trade_mkt"], 0, 1_000_000),
        "trava_teto_apr": trava,
        "receita_liquida_alvo": _int_lim(d.get("receita_liquida_alvo"), base["receita_liquida_alvo"], 0, 500_000_000),
        "observacao_pauta": obs,
        "atualizado_em": str(d.get("atualizado_em") or ""),
        "atualizado_por": str(d.get("atualizado_por") or "")[:40],
    }


def validar_travas(bruto: dict[str, Any]) -> str | None:
    """Valida PII (RN-GER-011 / Regra 6) e exigência de justificativa quando trava_teto_apr está ativa."""
    obs_raw = str((bruto or {}).get("observacao_pauta") or "").strip()
    if obs_raw and edicoes.tem_pessoal(obs_raw):
        return "Observação não pode conter dado pessoal (CPF, CNPJ, telefone ou e-mail)."
    tr = sanitizar_travas(bruto)
    if tr["trava_teto_apr"]:
        planos = _plano_por_conta(tr)
        teto = sum(c.apr_2027 for c in TODAS_CONTAS)
        if sum(planos.values()) > teto and not tr["observacao_pauta"]:
            return "Informe uma justificativa em 'Observação p/ pauta APR' quando o plano ultrapassar o teto APR."
    return None


def caminho_travas(pasta_dados: Path) -> Path:
    return Path(pasta_dados) / ARQUIVO_TRAVAS


def carregar_travas(pasta_dados: Path) -> dict[str, Any]:
    """Lê o JSON próprio da diretoria; ausente ou corrompido volta ao padrão Original APR."""
    arq = caminho_travas(pasta_dados)
    if not arq.is_file():
        return sanitizar_travas(travas_padrao("original_apr"))
    try:
        dados = json.loads(arq.read_text(encoding="utf-8"))
        return sanitizar_travas(dados)
    except (OSError, json.JSONDecodeError, TypeError):
        return sanitizar_travas(travas_padrao("original_apr"))


def salvar_travas(pasta_dados: Path, travas: dict[str, Any], login: str = "") -> dict[str, Any]:
    """Grava atomicamente (fsync + 0600) as travas em `<pasta_dados>/orcamento_2027_diretoria.json`."""
    limpo = sanitizar_travas(travas)
    limpo["atualizado_em"] = datetime.now(TZ_MANAUS).strftime("%d/%m/%Y %H:%M")
    limpo["atualizado_por"] = (login or "").strip().lower()[:40]
    arquivos.gravar_json(caminho_travas(Path(pasta_dados)), limpo, indent=2)
    return limpo


def extrair_receita_liquida_anual(serie: dict | None, painel: dict | None = None,
                                  alvo_manual: int = 0) -> tuple[float, str]:
    """RN-GER-002 / RN-DIR-001: determina a Receita Líquida anual (líquida de devolução pela data da NF,
    sem CNPJs internos BAP AUTOPARTS/FRW/PMZ DISTRIBUIDORA e sem conta 000040), lendo o pacote publicado
    sem alterar `bap_dados.VERSAO = 27`. Devolve `(valor_anual, origem_curta)`."""
    if alvo_manual and alvo_manual > 0:
        return float(alvo_manual), "meta das travas"

    # 1. Fonte primária: série diária `vc_painel_serie` -> indicador `res.fat` (RN-GER-002 já aplicada pelo robô)
    if isinstance(serie, dict) and isinstance((serie.get("indicadores") or {}).get("res.fat"), dict):
        try:
            de = date.fromisoformat(str(serie["de"]))
            ate = date.fromisoformat(str(serie["ate"]))
            dias_cobertos = (ate - de).days + 1
            if dias_cobertos >= 360:
                ini = date(ate.year - 1, ate.month, min(ate.day, 28))
                soma = intervalo.agregar(serie, "res.fat", max(de, ini), ate)
                if soma and soma > 0:
                    dias_real = (ate - max(de, ini)).days + 1
                    anual = round(float(soma) * (365.0 / max(dias_real, 1)), 2) if dias_real < 360 else float(soma)
                    return anual, f"Faturado líquido 12m até {ate.strftime('%d/%m/%Y')}"
            elif dias_cobertos >= 1:
                soma = intervalo.agregar(serie, "res.fat", de, ate)
                if soma and soma > 0:
                    anual = round(float(soma) * (365.0 / dias_cobertos), 2)
                    return anual, f"Faturado líquido ({de.strftime('%d/%m')}–{ate.strftime('%d/%m')})"
        except (KeyError, TypeError, ValueError):
            pass

    # 2. Fallback secundário: cartão Faturamento líquido do `vc_painel` (projeção do mês x 12)
    if isinstance(painel, dict):
        abas_raw = painel.get("abas")
        grupos_cartoes: list[list[dict]] = []
        if isinstance(abas_raw, dict):
            for chave, aba in abas_raw.items():
                if not isinstance(aba, dict):
                    continue
                blocos = (aba.get("painel") or {}).get("blocos") or []
                for bl in blocos:
                    dados_bl = bl.get("dados") if isinstance(bl, dict) else None
                    if isinstance(dados_bl, dict):
                        for lista in dados_bl.values():
                            if isinstance(lista, list):
                                grupos_cartoes.append(lista)
                if isinstance(aba.get("cartoes"), list):
                    grupos_cartoes.append(aba["cartoes"])
        elif isinstance(abas_raw, list):
            for aba in abas_raw:
                if isinstance(aba, dict) and isinstance(aba.get("cartoes"), list):
                    grupos_cartoes.append(aba["cartoes"])
        for cartoes in grupos_cartoes:
            for cartao in cartoes:
                if not isinstance(cartao, dict):
                    continue
                chave_c = str(cartao.get("chave") or "").lower()
                tit_c = str(cartao.get("titulo") or "").lower()
                if chave_c == "fat" or "faturamento" in tit_c:
                    proj = cartao.get("proj") or cartao.get("real")
                    if isinstance(proj, (int, float)) and proj > 0:
                        return round(float(proj) * 12.0, 2), "Painel Executivo × 12"

    return RECEITA_FALLBACK_ANUAL, "ref. comercial"


def _reais(valor: float | int) -> str:
    v = int(round(valor))
    sinal = "−" if v < 0 else ""
    return f"{sinal}R$ {_br(abs(v), 0)}"


def _delta_reais(valor: float | int) -> str:
    v = int(round(valor))
    if v == 0:
        return "R$ 0"
    sinal = "+" if v > 0 else "−"
    return f"{sinal}R$ {_br(abs(v), 0)}"


def _pct(valor: float | None, casas: int = 1, com_sinal: bool = False) -> str:
    if valor is None:
        return "—"
    sinal = ""
    if com_sinal and abs(valor) >= 0.05:
        sinal = "+" if valor > 0 else "−"
    elif valor < 0:
        sinal = "−"
    return f"{sinal}{_br(abs(valor), casas)}%"


def _plano_por_conta(travas: dict[str, Any]) -> dict[str, int]:
    """Calcula o Plano Operacional 2027 (em reais inteiros) para cada uma das 23 contas."""
    cen = travas["cenario"]
    base = {c.codigo: c.apr_2027 for c in TODAS_CONTAS}

    if cen == "original_apr":
        return base

    if cen == "realocacao_recomendada":
        for cod, delta in AJUSTES_REALOCACAO_RECOMENDADA.items():
            base[cod] = base[cod] + delta
        return base

    # Cenário "simular_20p_16c" ou "personalizado": deriva diretamente das travas interativas
    hc_base = 18.0
    hc = float(travas["headcount_equipe"])
    fator_hc = hc / hc_base

    # Folha proporcional à equipe (18 -> headcount)
    for cod in ("salario", "encargos", "decimo_terceiro", "ferias", "ticket", "plano_saude", "vale_transporte"):
        base[cod] = int(round(base[cod] * fator_hc))

    # Frota: carros x custo mensal x 12; combustível proporcional à frota (base 12 carros)
    carros = int(travas["frota_carros"])
    custo_mes = int(travas["custo_carro_mes"])
    base["alugueis_veiculos"] = carros * custo_mes * 12
    base["combustivel"] = int(round(base["combustivel"] * (carros / 12.0)))

    # Viagens e Trade & Marketing conforme travas
    base["viagens"] = int(travas["verba_viagens_ano"])
    verba_tm = int(travas["verba_trade_mkt"])
    alocado_tm = 0
    chaves_tm = list(RATEIO_TRADE_MKT.keys())
    for i, cod in enumerate(chaves_tm):
        if i == len(chaves_tm) - 1:
            base[cod] = max(0, verba_tm - alocado_tm)
        else:
            parte = int(round(verba_tm * RATEIO_TRADE_MKT[cod]))
            base[cod] = parte
            alocado_tm += parte
    return base


def _classificar_conta(c: ContaBase, plano: int) -> tuple[str, str, str]:
    """Retorna `(filtro_chave, rotulo, classe_selo)` da situação da conta na matriz."""
    if c.tipo == "trade_mkt":
        if plano > 0:
            return "trade_mkt", "Trade & Mkt ativo", "selo-ok"
        return "risco", "Sem dotação APR", "selo-erro"

    if c.codigo == "partic_trabalhadores":
        return "equilibrio", "Redutor", "selo-neutro"

    delta_apr = plano - c.apr_2027
    if c.realizado_2026 > 0:
        var_26 = (plano / c.realizado_2026 - 1.0) * 100.0
        if var_26 <= -25.0:
            return "risco", "Risco de corte", "selo-erro"
        if delta_apr > 0:
            return "risco", "Acima APR", "selo-atencao"
        if var_26 >= 10.0 and c.apr_2027 >= 20_000:
            return "folga", "Folga vs 2026", "selo-ok"
    elif delta_apr > 0:
        return "risco", "Acima APR", "selo-atencao"

    if delta_apr < 0:
        return "folga", "Realocado", "selo-ok"
    return "equilibrio", "Alinhado", "selo-neutro"


def montar_orcamento(travas: dict[str, Any], serie: dict | None = None,
                     painel: dict | None = None) -> dict[str, Any]:
    """Função pura principal: consolida os 4 KPIs da faixa, o alerta único, os 5 macroblocos,
    a matriz de 23 contas e o texto pronto da pauta para a APR."""
    tr = sanitizar_travas(travas)
    planos = _plano_por_conta(tr)
    receita_anual, receita_origem = extrair_receita_liquida_anual(
        serie, painel, alvo_manual=tr["receita_liquida_alvo"]
    )

    linhas: list[dict[str, Any]] = []
    por_macro: dict[str, dict[str, int]] = {
        mid: {"orcado_2026": 0, "realizado_2026": 0, "apr_2027": 0, "plano_2027": 0, "contas": 0}
        for mid, _ in MACROBLOCOS
    }
    cont_risco = cont_folga = cont_trade = 0

    for c in TODAS_CONTAS:
        plano = planos[c.codigo]
        delta_apr = plano - c.apr_2027
        var_26 = ((plano / c.realizado_2026 - 1.0) * 100.0) if c.realizado_2026 > 0 else None
        sit_chave, sit_rotulo, sit_cls = _classificar_conta(c, plano)
        if sit_chave == "risco":
            cont_risco += 1
        elif sit_chave == "folga":
            cont_folga += 1
        if c.tipo == "trade_mkt":
            cont_trade += 1

        linhas.append({
            "codigo": c.codigo,
            "conta": c.conta,
            "macrobloco_id": c.macrobloco,
            "macrobloco": MACROBLOCO_NOME[c.macrobloco],
            "macrobloco_curto": MACROBLOCO_CURTO[c.macrobloco],
            "tipo": c.tipo,
            "orcado_2026": c.orcado_2026,
            "realizado_2026": c.realizado_2026,
            "apr_2027": c.apr_2027,
            "plano_2027": plano,
            "delta_apr": delta_apr,
            "var_26": var_26,
            "orcado_2026_txt": _reais(c.orcado_2026),
            "realizado_2026_txt": _reais(c.realizado_2026),
            "apr_2027_txt": _reais(c.apr_2027),
            "plano_2027_txt": _reais(plano),
            "delta_apr_txt": _delta_reais(delta_apr),
            "var_26_txt": _pct(var_26, 1, com_sinal=True),
            "sit_chave": sit_chave,
            "sit_rotulo": sit_rotulo,
            "sit_cls": sit_cls,
        })
        m = por_macro[c.macrobloco]
        m["orcado_2026"] += c.orcado_2026
        m["realizado_2026"] += c.realizado_2026
        m["apr_2027"] += c.apr_2027
        m["plano_2027"] += plano
        m["contas"] += 1

    tot_orc26 = sum(l["orcado_2026"] for l in linhas)
    tot_real26 = sum(l["realizado_2026"] for l in linhas)
    tot_apr27 = sum(l["apr_2027"] for l in linhas)
    tot_plano27 = sum(l["plano_2027"] for l in linhas)
    delta_teto = tot_plano27 - tot_apr27
    var_plano_vs_26 = ((tot_plano27 / tot_real26 - 1.0) * 100.0) if tot_real26 else 0.0
    var_apr_vs_26 = ((tot_apr27 / tot_real26 - 1.0) * 100.0) if tot_real26 else 0.0
    pct_receita = (tot_plano27 / receita_anual * 100.0) if receita_anual > 0 else 0.0
    pct_receita_apr = (tot_apr27 / receita_anual * 100.0) if receita_anual > 0 else 0.0

    # Macroblocos com barra proporcional relativa ao maior valor
    pico_macro = max((max(abs(v["realizado_2026"]), abs(v["apr_2027"]), abs(v["plano_2027"])) for v in por_macro.values()), default=1) or 1
    macroblocos = []
    for mid, mnome in MACROBLOCOS:
        v = por_macro[mid]
        d_m = v["plano_2027"] - v["apr_2027"]
        estourado_m = delta_teto > 0 and d_m > 0
        macroblocos.append({
            "id": mid,
            "nome": mnome,
            "contas": v["contas"],
            "realizado_2026": v["realizado_2026"],
            "apr_2027": v["apr_2027"],
            "plano_2027": v["plano_2027"],
            "delta_apr": d_m,
            "estourado": estourado_m,
            "realizado_2026_txt": _reais(v["realizado_2026"]),
            "apr_2027_txt": _reais(v["apr_2027"]),
            "plano_2027_txt": _reais(v["plano_2027"]),
            "delta_apr_txt": _delta_reais(d_m),
            "pct_real": round(max(0, v["realizado_2026"]) / pico_macro * 100.0, 1),
            "pct_apr": round(max(0, v["apr_2027"]) / pico_macro * 100.0, 1),
            "pct_plano": round(max(0, v["plano_2027"]) / pico_macro * 100.0, 1),
            "cor_delta": "alerta" if estourado_m else ("ok" if d_m != 0 else ""),
        })

    # 4 indicadores consolidados na faixa verde (.bc3-faixa)
    cor_plano = "alerta" if delta_teto > 0 else "ok"
    detalhe_plano = (
        f"{_delta_reais(delta_teto)} acima do teto APR" if delta_teto > 0
        else ("Dentro do teto APR (R$ 0)" if delta_teto == 0 else f"{_delta_reais(delta_teto)} abaixo do teto APR")
    )
    ks_faixa = [
        {
            "rot": "Orçado APR 2027",
            "valor": _reais(tot_apr27),
            "detalhe": f"{_pct(var_apr_vs_26, 1, com_sinal=True)} vs Realizado 2026 · 19 contas",
            "cor": "",
        },
        {
            "rot": "Realizado 2026 + proj.",
            "valor": _reais(tot_real26),
            "detalhe": f"Orçado 2026 rev.: {_reais(ORCADO_2026_REF_APR)}",
            "cor": "",
        },
        {
            "rot": "Plano Operacional 2027",
            "valor": _reais(tot_plano27),
            "detalhe": detalhe_plano,
            "cor": cor_plano,
        },
        {
            "rot": "% s/ Receita Líquida",
            "valor": _pct(pct_receita, 2),
            "detalhe": f"Base {_reais(receita_anual)} · {receita_origem}",
            "cor": "alerta" if pct_receita > 15.0 else ("atencao" if pct_receita > 13.0 else "ok"),
        },
    ]

    # Área única de alerta acionável (RD-1: problema + ação, sem repetir números já exibidos na faixa)
    if delta_teto > 0:
        alerta = {
            "tom": "alerta",
            "titulo": f"Plano acima do teto APR em {_delta_reais(delta_teto)}",
            "texto": "Aplique a realocação recomendada para voltar ao teto ou copie a pauta para defender o aditivo.",
        }
    elif cont_risco > 0 and tr["cenario"] == "original_apr":
        alerta = {
            "tom": "atencao",
            "titulo": f"{cont_risco} contas em risco operacional no teto original APR",
            "texto": (
                "Cortes severos em Frota e Viagens e 4 rubricas de Trade e Marketing zeradas. "
                "Aplique a realocação recomendada para recompor sem estourar o teto."
            ),
        }
    else:
        alerta = {
            "tom": "ok",
            "titulo": "Plano equilibrado dentro do teto APR",
            "texto": "Viagens e Trade & Marketing cobertos. Copie a pauta para envio à APR.",
        }

    # Pauta executiva estruturada para cópia (sem PII)
    criticos = [l for l in linhas if l["sit_chave"] == "risco"][:6]
    linhas_pauta = [
        f"PAUTA ORÇAMENTO 2027 — {BU_OFICIAL} (BAP AUTOPARTS)",
        f"Cenário: {CENARIO_ROTULO[tr['cenario']]}",
        f"- Orçado 2026 revisado (APR): {_reais(ORCADO_2026_REF_APR)}",
        f"- Realizado 2026 + projeção: {_reais(tot_real26)}",
        f"- Teto Orçado APR 2027 (19 contas): {_reais(tot_apr27)} ({_pct(pct_receita_apr, 2)} da Receita Líquida)",
        f"- Plano Operacional 2027: {_reais(tot_plano27)} ({detalhe_plano} | {_pct(pct_receita, 2)} da Receita Líquida)",
        f"- Premissas: {tr['headcount_equipe']} pessoas | {tr['frota_carros']} carros ({_reais(tr['custo_carro_mes'])}/mês) | Viagens {_reais(planos['viagens'])} | Trade & MKT {_reais(sum(planos[c.codigo] for c in CONTAS_TRADE_MKT))}",
        "",
        "Macroblocos 2027 (APR -> Plano):",
    ]
    for mb in macroblocos:
        linhas_pauta.append(f"- {mb['nome']}: {mb['apr_2027_txt']} -> {mb['plano_2027_txt']} ({mb['delta_apr_txt']})")
    if criticos:
        linhas_pauta.append("")
        linhas_pauta.append("Pontos de atenção:")
        for cr in criticos:
            linhas_pauta.append(f"- {cr['conta']}: 2026 {cr['realizado_2026_txt']} | APR {cr['apr_2027_txt']} | Plano {cr['plano_2027_txt']} ({cr['sit_rotulo']})")
    if tr["observacao_pauta"]:
        linhas_pauta.append("")
        linhas_pauta.append(f"Nota da Diretoria: {tr['observacao_pauta']}")

    return {
        "bu": BU_OFICIAL,
        "travas": tr,
        "cenario_rotulo": CENARIO_ROTULO[tr["cenario"]],
        "ks_faixa": ks_faixa,
        "alerta": alerta,
        "macroblocos": macroblocos,
        "linhas": linhas,
        "totais": {
            "orcado_2026": tot_orc26,
            "orcado_2026_ref_apr": ORCADO_2026_REF_APR,
            "realizado_2026": tot_real26,
            "apr_2027": tot_apr27,
            "plano_2027": tot_plano27,
            "delta_apr": delta_teto,
            "var_26": var_plano_vs_26,
            "orcado_2026_txt": _reais(tot_orc26),
            "realizado_2026_txt": _reais(tot_real26),
            "apr_2027_txt": _reais(tot_apr27),
            "plano_2027_txt": _reais(tot_plano27),
            "delta_apr_txt": _delta_reais(delta_teto),
            "var_26_txt": _pct(var_plano_vs_26, 1, com_sinal=True),
        },
        "receita_liquida": {
            "valor": receita_anual,
            "valor_txt": _reais(receita_anual),
            "origem": receita_origem,
            "pct_plano": pct_receita,
            "pct_apr": pct_receita_apr,
        },
        "contadores": {
            "todas": len(linhas),
            "risco": cont_risco,
            "folga": cont_folga,
            "trade_mkt": cont_trade,
        },
        "pauta_texto": "\n".join(linhas_pauta),
    }


def _csv_pct(valor: float | None) -> str:
    """Percentual seguro para CSV/Excel (sem '+' ou '-' ASCII inicial que dispare fórmula)."""
    return _pct(valor, 1, com_sinal=False)


def gerar_csv(dados: dict[str, Any]) -> bytes:
    """Exporta a matriz contábil completa (23 contas + TOTAL) em CSV UTF-8 com BOM (`;`)."""
    buf = io.StringIO()
    w = csv.writer(buf, delimiter=";", lineterminator="\r\n")
    w.writerow([
        "BU", "Macrobloco", "Conta", "Origem", "Orçado 2026 (R$)",
        "Realizado 2026 + proj. (R$)", "Orçado APR 2027 (R$)",
        "Plano Operacional 2027 (R$)", "Delta vs APR (R$)", "Delta vs 2026 (%)", "Situação",
    ])
    for l in dados["linhas"]:
        w.writerow([
            dados["bu"],
            l["macrobloco"],
            l["conta"],
            "APR" if l["tipo"] == "apr" else "Trade e Marketing",
            l["orcado_2026"],
            l["realizado_2026"],
            l["apr_2027"],
            l["plano_2027"],
            l["delta_apr"],
            _csv_pct(l["var_26"]),
            l["sit_rotulo"],
        ])
    t = dados["totais"]
    w.writerow([
        dados["bu"], "TOTAL", f"{len(dados['linhas'])} contas", "Consolidado",
        t["orcado_2026"], t["realizado_2026"], t["apr_2027"], t["plano_2027"],
        t["delta_apr"], _csv_pct(t["var_26"]), dados["cenario_rotulo"],
    ])
    return ("\ufeff" + buf.getvalue()).encode("utf-8")
