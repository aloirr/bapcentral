"""T-0069 (contrato §10.14.10 a §10.14.12, ADR 0006): a soma do intervalo de datas do Painel Executivo.

Espelho da referência do núcleo (`relatorios_nucleo.agregar_serie`, `du_intervalo`): o Render só enxerga `web/`, então a
função mora aqui, sem import da raiz. A web NÃO decide regra: o `tipo`, o grupo, o formato e o que não tem intervalo vêm
da série que o PC montou. Mudança na soma = os dois arquivos no mesmo lote, com o teste de paridade (ADR 0006, §4.4).
"""
from __future__ import annotations

import calendar
from datetime import date, timedelta

from .render import br as _br

VERSAO_SERIE = 1
TIPOS = ("soma", "razao", "distintos_positivos", "distintos", "divisao", "por_du", "sem_intervalo")
FORMATOS = ("moeda_compacta", "moeda", "inteiro", "decimal1", "decimal2", "pct0", "pct1", "horas", "minutos")
MENOS = "−"

# Textos do §10.7.6 do contrato (uma constante só)
AVISO_INTERVALO_DATA = "Data inválida. Use dd/mm/aaaa."
AVISO_INTERVALO_INVERTIDO = "A data inicial é depois da final. Ajuste o intervalo."
AVISO_INTERVALO_FUTURO = "O intervalo vai no máximo até hoje ({dia})."
AVISO_INTERVALO_LONGO = "O intervalo vai até {n} meses. Encurte as datas."
AVISO_HISTORICO_INDISPONIVEL = "Histórico ainda não disponível."
AVISO_INTERVALO_SEM_INDICADORES = "{indicadores} não se somam em intervalo de datas. Veja por mês."   # aba com cartão `sem_intervalo` (§10.7.6)


AVISO_INTERVALO_SEM_INDICADOR_UM = "{indicador} não se soma em intervalo de datas. Veja por mês."       # um só cartão `sem_intervalo` na aba (contrato acf061d)


def aviso_sem_intervalo(titulos: list[str]) -> str:
    """O aviso único da aba: com 1 título, singular; com 2 ou mais, plural com os títulos separados por vírgula e "e" antes do último."""
    if len(titulos) == 1:
        return AVISO_INTERVALO_SEM_INDICADOR_UM.format(indicador=titulos[0])
    return AVISO_INTERVALO_SEM_INDICADORES.format(indicadores=lista_e(titulos))


def lista_e(titulos: list[str]) -> str:
    """"a", "a e b", "a, b e c": os títulos separados por vírgula e com "e" antes do último."""
    t = [str(x) for x in titulos]
    return t[0] if len(t) == 1 else ", ".join(t[:-1]) + " e " + t[-1] if t else ""

AVISO_INTERVALO_SEM_INDICADOR = "Faltam dados deste indicador no início do intervalo. Escolha uma data inicial mais recente."      # indicador que soma mas sem dado no início (`de`)
AVISO_INTERVALO_SO_RRM = "No intervalo de datas, só Resultado, Produtividade e Por DU. Escolha um mês para ver esta aba."


# ------------------------------------------------------------------ formatos (o mesmo texto do PC)
def formatar(valor, formato: str) -> str:
    """Igual a `painel_cartoes.reais`/`br`, `painel_rrm.pc`/`hm`/`mins` (teste de paridade de formato)."""
    if valor is None:
        return "—"
    v = float(valor)
    if formato == "moeda_compacta":
        a = abs(v)
        if a >= 1e6:
            return f"R$ {_br(v / 1e6, 2)} mi"
        if a >= 1e5:
            return f"R$ {_br(v / 1e3, 0)} mil"
        if a >= 1e3:
            return f"R$ {_br(v / 1e3, 1)} mil"
        return f"R$ {_br(v, 0)}"
    if formato == "moeda":
        return f"R$ {_br(v, 2)}"
    if formato == "decimal1":
        return _br(v, 1)
    if formato == "decimal2":
        return _br(v, 2)
    if formato == "pct0":
        return _br(v, 0) + "%"
    if formato == "pct1":
        return _br(v, 1) + "%"
    if formato == "horas":
        t = int(round(v * 60))
        return f"{t // 60}h{t % 60:02d}"
    if formato == "minutos":
        return f"{int(round(v * 60))} min"
    return _br(v, 0)                                   # inteiro


def variacao(atual, anterior, formato: str, bom: bool = True) -> tuple[str, str]:
    """(texto, tom) da variação, como `painel_rrm.v_pct`/`v_pp`/`v_min`. Variação que arredonda para 0: ("0%", "") (cinza)."""
    if atual is None or anterior is None:
        return ("", "")
    if formato in ("pct0", "pct1"):
        x, un, dec = atual - anterior, " p.p.", 1
        zero = abs(x) < 0.05
    elif formato in ("horas", "minutos"):
        x = round((atual - anterior) * 60)
        un, dec, zero = " min", 0, not x
    else:
        if not anterior:
            return ("", "")
        x, un, dec = (atual / anterior - 1) * 100, "%", 0
        zero = abs(x) < 0.5
    if zero:
        return ("0" + ("%" if un == "%" else un), "")
    sinal = "+" if x > 0 else MENOS
    return (sinal + _br(abs(x), dec) + un, "ok" if (x > 0) == bom else "alerta")


# ------------------------------------------------------------------ calendário e DU (RN-GER-007)
def _chave_mes(d: date) -> str:
    return f"{d.year:04d}-{d.month:02d}"


def eh_du(d: date, calendario: dict) -> bool:
    """Seg a sex que não é feriado do Planner do mês. Mês fora do calendário: ValueError (o intervalo é recusado)."""
    item = calendario.get(_chave_mes(d))
    if not isinstance(item, dict):
        raise ValueError("mês sem calendário")
    return d.weekday() < 5 and d.isoformat() not in (item.get("feriados") or [])


def du_intervalo(ini: date, fim: date, calendario: dict, grupo: str = "A", ate_b: date | None = None) -> int:
    """DU do intervalo: `fim' = fim` no grupo A; `min(fim, ate_b)` no B (hoje fora)."""
    if grupo == "B" and ate_b is not None:
        fim = min(fim, ate_b)
    n, d = 0, ini
    while d <= fim:
        n += eh_du(d, calendario)
        d += timedelta(days=1)
    return n


def periodo_anterior(ini: date, n: int, calendario: dict) -> tuple[date, date] | None:
    """Os N DU imediatamente antes de `ini`: (ini_ant, ini − 1 dia); o maior `ini_ant` com exatamente N DU. Sem N ou sem
    calendário para voltar até lá: None."""
    if n <= 0:
        return None
    fim, d, achados = ini - timedelta(days=1), ini - timedelta(days=1), 0
    try:
        while True:
            achados += eh_du(d, calendario)
            if achados == n:
                return d, fim
            d -= timedelta(days=1)
    except ValueError:
        return None


def mais_meses(d: date, n: int) -> date:
    i = d.year * 12 + (d.month - 1) + n
    ano, mes = i // 12, i % 12 + 1
    return date(ano, mes, min(d.day, calendar.monthrange(ano, mes)[1]))


def ler_data(txt) -> date | None:
    """`dd/mm/aaaa` (formulário) ou `aaaa-mm-dd` (URL); nunca hora. Fora disso: None."""
    s = str(txt or "").strip()
    try:
        if len(s) == 10 and s[2] == "/" and s[5] == "/":
            return date(int(s[6:]), int(s[3:5]), int(s[:2]))
        if len(s) == 10 and s[4] == "-" and s[7] == "-":
            return date.fromisoformat(s)
    except ValueError:
        return None
    return None


def conferir_intervalo(ini: date | None, fim: date | None, tempo: dict, serie: dict | None = None) -> str | None:
    """§10.14.12: o aviso da PRIMEIRA conferência que falha, na ordem do contrato; None se está tudo certo."""
    if ini is None or fim is None:
        return AVISO_INTERVALO_DATA
    if ini > fim:
        return AVISO_INTERVALO_INVERTIDO
    hoje = date.fromisoformat(tempo["hoje"])
    if fim > hoje:
        return AVISO_INTERVALO_FUTURO.format(dia=hoje.strftime("%d/%m"))
    iv = tempo.get("intervalo") or {}
    n = int(iv.get("meses_max") or 12)
    if fim > mais_meses(ini, n) - timedelta(days=1):
        return AVISO_INTERVALO_LONGO.format(n=n)
    if iv.get("de") and ini < date.fromisoformat(iv["de"]):
        return AVISO_HISTORICO_INDISPONIVEL
    if serie and (ini < date.fromisoformat(serie["de"]) or fim > date.fromisoformat(serie["ate"])):
        return AVISO_HISTORICO_INDISPONIVEL
    return None


# ------------------------------------------------------------------ a soma
def _linhas(serie: dict, ind: dict, ini: date, fim: date, uf: str | None):
    de = date.fromisoformat(serie["de"])
    a, b = (ini - de).days, (fim - de).days
    ufs = serie.get("ufs") or []
    ui = None if uf is None else (ufs.index(uf) if uf in ufs else -2)
    for ln in ind.get("linhas") or []:
        if a <= ln[0] <= b and (ui is None or ln[1] == ui):
            yield ln


def inicio_sem_dados(serie: dict, chave: str, ini: date) -> bool:
    """O indicador ou alguma referência usada no cálculo começa depois do intervalo."""
    indicadores = serie.get("indicadores") or {}
    pendentes, vistos = [chave], set()
    while pendentes:
        atual = pendentes.pop()
        if not isinstance(atual, str) or atual in vistos:
            continue
        vistos.add(atual)
        ind = indicadores.get(atual) or {}
        if ind.get("de") and ini < date.fromisoformat(ind["de"]):
            return True
        if ind.get("tipo") == "divisao":
            pendentes.extend((ind.get("num"), ind.get("den")))
        elif ind.get("tipo") == "por_du":
            pendentes.append(ind.get("base"))
    return False


def agregar(serie: dict, chave: str, ini: date, fim: date, uf: str | None = None,
            calendario: dict | None = None, _vistos: frozenset[str] = frozenset()):
    """O valor do indicador `chave` em [ini, fim] (`uf=None` = BAP inteira, todas as linhas). None = "—"."""
    if not isinstance(chave, str) or chave in _vistos:
        return None
    ind = (serie.get("indicadores") or {}).get(chave)
    if not isinstance(ind, dict):
        return None
    vistos = _vistos | {chave}
    tipo = ind.get("tipo")
    serie_de = serie.get("de")
    if serie_de and ini < date.fromisoformat(serie_de):
        return None
    if ind.get("de") and ini < date.fromisoformat(ind["de"]):
        return None
    if ind.get("grupo") == "B" and serie.get("ate_b"):
        fim = min(fim, date.fromisoformat(serie["ate_b"]))
    if tipo == "soma":
        return round(sum(ln[2] for ln in _linhas(serie, ind, ini, fim, uf)), 2)
    if tipo == "razao":
        num = den = 0.0
        for ln in _linhas(serie, ind, ini, fim, uf):
            num += ln[2]
            den += ln[3]
        return None if not den else num / den * (ind.get("escala") or 1)
    if tipo == "distintos_positivos":
        por: dict = {}
        for ln in _linhas(serie, ind, ini, fim, uf):
            por[ln[2]] = por.get(ln[2], 0.0) + ln[3]
        return sum(1 for v in por.values() if round(v, 2) > 0)
    if tipo == "distintos":
        return len({ln[2] for ln in _linhas(serie, ind, ini, fim, uf)})
    if tipo == "divisao":
        num_ch, den_ch = ind.get("num"), ind.get("den")
        if not isinstance(num_ch, str) or not isinstance(den_ch, str):
            return None
        n = agregar(serie, num_ch, ini, fim, uf, calendario, vistos)
        d = agregar(serie, den_ch, ini, fim, uf, calendario, vistos)
        return None if n is None or not d else n / d
    if tipo == "por_du":
        base_ch = ind.get("base")
        if not isinstance(base_ch, str):
            return None
        base = agregar(serie, base_ch, ini, fim, uf, calendario, vistos)
        if base is None or calendario is None:
            return None
        try:
            du = du_intervalo(ini, fim, calendario, ind.get("grupo", "A"),
                              date.fromisoformat(serie["ate_b"]) if serie.get("ate_b") else None)
        except ValueError:
            return None
        return None if not du else base / du
    return None
