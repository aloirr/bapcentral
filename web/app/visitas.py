"""T-0045 (ADR 0004, contrato visitas-nuvem v1): as visitas da Máxima no Render, lado do site.

O cron `bap-visitas-maxima` pede uma concessão, baixa o Espelho dos vendedores e manda um lote por dia; o robô do PC
importa o lote na volta de 30 min. Aqui ficam só a guarda e o registro: concessão (RN-VIS-004), teto de entradas por
dia (RN-VIS-008), pausa por código (RN-VIS-005 e 007), índice dos dias baixados (RN-VIS-002), fila de lotes
(`edicoes.Fila`) e o que a tela mostra. Quem baixa, filtra e monta o dia é o cron e o PC; o site nunca serve o Excel.

ESPELHO: as regras de RN-VIS-002 (`_dt`, `juntar_baixado`, `dia_fechado_no_indice`, `dias_a_baixar`), as do pedido (`dias_do_pedido` e `_refeito_depois`,
espelho de `nuvem/visitas/agenda.dias_da_rodada("pedido", ...)`) e os regex de dado
pessoal (`RE_PESSOAL`, `TIPOS_ACHADO`, `COLUNAS_PROIBIDAS`) são espelho MÍNIMO de `visitas_nucleo` (`_quando_manaus`,
`juntar_baixado`, `dia_fechado_no_indice`, `dias_a_baixar`, `_RX_EMAIL`/`_RX_CNPJ`/`_RX_CPF`/`_RX_FONE`,
`_FORA_DO_ESPELHO` e `TIPOS_ACHADO`): o Render publica só `web/` e não
importa a raiz. A regra é a do núcleo (empate: a nuvem, contrato §3.1). O teste de paridade (`tests/test_T0045_paridade_visitas_web.py`)
prende as cópias ao núcleo.

Disco (`<dados>/visitas/`): `estado.json` (gravação atômica), `lotes/` (a `Fila` e os corpos `<seq>.json.gz`),
`pedidos.jsonl` e `rodadas.jsonl` (só acréscimo). Nenhum nome de vendedor ou de cliente em log, resposta ou arquivo
de estado; o perfil, nunca o usuário, vai no registro dos pedidos.
"""
from __future__ import annotations

import hashlib
import html
import io
import json
import re
import threading
import zipfile
from datetime import date, datetime, timedelta
from pathlib import Path

from .arquivos import GzipGrande, GzipInvalido, acrescentar_linha, descomprimir_com_teto, gravar_bytes, gravar_json
from .edicoes import MANAUS, RE_ISO, ErroEdicao, Fila, _int, agora, iso_de_br
from .recados import RE_RECADO, Leitor, Leitura      # T-0066: `RE_RECADO` é uma constante só (recados.py)

try:                                    # Linux (Render); no Windows de teste só a trava de thread
    import fcntl
except ImportError:                     # pragma: no cover
    fcntl = None

# ------------------------------------------------------------------ constantes (contrato §2; teste confere)
TENTATIVAS_DIA = {"agenda": 4, "pedido": 3, "retentativa": 1, "diagnostico": 2}      # RN-VIS-008
LOGINS_DIA_MAX = 8                                                                  # RN-VIS-008
CONCESSAO_MIN = 10                                                                  # RN-VIS-004
PODEM_PEDIR = ("admin", "gerente")       # 4 A (Alexandre): quem aperta o "Atualizar visitas" (tela, link e lateral)
SO_ADMIN = ("admin",)                    # baixar de novo, diagnóstico e Retomar
PEDIDO_MAX_DIAS = 7
PEDIDO_MAX_RODADAS = 3
FECHADOS_PC_DIAS = 40
LOTE_GZ_MAX = 8 * 1024 * 1024
LOTE_BRUTO_MAX = 24 * 1024 * 1024        # o JSON já descomprimido (trava de "bomba" de gzip)
DESCOMPRESSAO_MAX = 50 * 1024 * 1024     # teto TOTAL de leitura dos Excel (por lote e por arquivo), segunda guarda
ZIP_MEMBROS_MAX = 64
CODIGO_TETO = "DESCOMPRESSAO_TETO"
ARQUIVO_MAX = 2 * 1024 * 1024
ARQUIVOS_MAX = 60
LOTE_GUARDA_DIAS = 7                     # depois de confirmado
LOTE_GUARDA_SEM_CONFIRMAR_DIAS = 30
RODADAS_NA_TELA = 10
MOTIVOS = tuple(TENTATIVAS_DIA)
RETENTATIVAS_AGENDA = ("06h30", "07h00", "07h30")
FASES = ("login", "inicio", "maxgestao", "menu", "filtros", "grade", "espelho", "filtro", "salvar", "envio")
NOVA_TENTATIVA = ("MAXIMA_FORA", "TELA_MUDOU", "NAVEGADOR_FALHOU", "SITE_RECUSOU", "RODADA_INTERROMPIDA",
                  "PARCIAL_TEMPO", "ERRO_INTERNO")
# o pedido do botão continua nas voltas seguintes (até PEDIDO_MAX_RODADAS) com estes códigos; os outros o encerram
PEDIDO_CONTINUA = tuple(c for c in NOVA_TENTATIVA if c != "MAXIMA_FORA")
PAUSAM = ("MAXIMA_SENHA", "MAXIMA_CONFIRMACAO", "MAXIMA_CAPTCHA", "MAXIMA_BLOQUEIO", "DADO_PESSOAL")   # RN-VIS-005/007
# RN-VIS-005: login recusado pela Máxima = nenhum 2º login da nuvem no mesmo dia (derivado de PAUSAM, sem o dado pessoal)
BARRAM_LOGIN_DIA = tuple(c for c in PAUSAM if c.startswith("MAXIMA_"))
FASES_SEM_LOGIN = (None, "login")        # concessão vencida nestas fases = o login não foi confirmado
PEDE_FASE = ("TELA_MUDOU", "ERRO_INTERNO")
TELA_MUDOU_SEGUIDAS = 2

_RETOMA = "o admin retoma aqui depois"
TIPO_EM_PT = {"email": "e-mail", "cnpj": "CNPJ", "cpf": "CPF", "telefone": "telefone", "formato": "um valor fora do formato"}
_CONF = f"A Máxima pediu uma confirmação; {_RETOMA}."        # T-0066: o texto diz o que houve e quem age; nenhuma saída pelo PC
# T-0066 (RN-VIS-007): o fecho da pausa DADO_PESSOAL. Com o token de leitura o site acha o recado; sem ele o admin informa o número.
FECHO_LIDO = "O admin retoma aqui quando o Alexandre autorizar."
FECHO_MANUAL = "O admin retoma aqui com o número do recado do Alexandre."
_CONFIG = "A atualização pelo site está desligada por configuração. Avise o Alexandre."
# código -> (status, texto): o que aconteceu e o que fazer, sem jargão. `{h}` hora do fim, `{d}` dia, `{n}` vendedores sem
# visita, `{c}` coluna, `{t}` "Tentamos de novo às HHhMM." (ou "Tente mais tarde."). O código em si (e a etapa) vão
# pequenos, "para o suporte" (decisão 6 B: o código no lugar do print).
CODIGOS = {
    "OK": ("ok", "Atualizado às {h}."),
    "NADA_A_FAZER": ("ok", "Já estava em dia."),
    "PARCIAL_VENDEDOR": ("parcial", "Faltou a visita de {n} em {d}. Peça de novo esse dia."),
    "PARCIAL_TEMPO": ("parcial", "Parte dos dias veio; o resto vem na próxima atualização."),
    "MAXIMA_SENHA": ("erro", f"A Máxima recusou a senha do site. Avise o Alexandre; {_RETOMA}."),
    "MAXIMA_CONFIRMACAO": ("erro", _CONF),
    "MAXIMA_CAPTCHA": ("erro", _CONF),
    "MAXIMA_BLOQUEIO": ("erro", f"A Máxima bloqueou o acesso do site; {_RETOMA}."),
    "DADO_PESSOAL": ("erro", "O Espelho da Máxima trouxe{q}; o site não guarda esse dado. {f}"),
    "MAXIMA_FORA": ("erro", "A Máxima não respondeu. {t}"),
    "TELA_MUDOU": ("erro", "A tela da Máxima mudou. Avise o suporte."),
    "NAVEGADOR_FALHOU": ("erro", "O navegador do site parou. {t}"),
    "SITE_RECUSOU": ("parcial", "Um dia não foi aceito pelo site ({d})."),
    "DESCOMPRESSAO_TETO": ("parcial", "Um dia não foi aceito pelo site ({d}): Excel grande demais. Avise o suporte."),
    "SITE_FORA": ("erro", "O site não respondeu. {t}"),
    "RODADA_INTERROMPIDA": ("erro", "A rodada parou sem terminar. {t}"),
    "CONFIG_FALTANDO": ("erro", _CONFIG),
    "CONFIG_INSEGURA": ("erro", _CONFIG),
    "ERRO_INTERNO": ("erro", "Algo deu errado. Avise o suporte."),
}
STATUS_DO_CODIGO = {c: s for c, (s, _) in CODIGOS.items()}
LOGIN_BARRADO_TEXTO = "Sem acesso à Máxima hoje; amanhã o site volta sozinho."          # neutro: vale também para a rodada que parou no login
TETO_ACESSOS_TEXTO = "O site já acessou a Máxima o máximo de vezes hoje; amanhã volta sozinho."     # o teto de 8 acessos (RN-VIS-008)
# T-0066 (RN-VIS-007): o recado de retomada lido pelo site. A mesma frase vai na nota da barra do bloco Diagnóstico e no 409 do POST /visitas/retomar.
RECADO_ACHADO = "Autorizado pelo recado de {quando}."
RECADO_FALTA = "Falta recado do Alexandre com “retomar as visitas” no assunto, depois da pausa."
RECADO_NAO_LEU = "Não deu para ler os recados agora."
# T-0064 (RN-VIS-010): um motivo, uma redação. O mesmo texto vai na nota do Período (botão apagado) e no erro 409 do servidor.
# Ordem em `chave_travada` (contrato v1.4, §4.5): pedido na fila, pausa, login barrado, rodada ativa, diagnóstico pendente,
# diagnóstico com problema; o teto do dia (8 acessos) só apaga o botão (o POST segue aceito). `diagnostico_teto` = pendente com os 2 testes do dia gastos.
TRAVADO = {"pausado": "Pausado.", "pedido": "Já há um pedido na fila.",
           "login": "Sem acesso à Máxima hoje.", "teto": "Limite de hoje atingido.",
           "rodada": "Aguarde a rodada em andamento terminar.", "diagnostico": "O diagnóstico roda primeiro.",
           "diagnostico_falhou": "Falta um diagnóstico sem problema.",
           "diagnostico_teto": "Limite de testes de hoje atingido."}
DIAG_TESTES = f"{TENTATIVAS_DIA['diagnostico']} de {TENTATIVAS_DIA['diagnostico']} testes hoje"     # o porquê do botão "Rodar diagnóstico" no teto
DIAG_AVISO = "Trava agenda e pedidos até passar."                                                   # B7: o aviso com o botão ativo
DIAG_INTRO = (f"Teste de saúde do robô, sem guardar nada. Usa 1 dos {LOGINS_DIA_MAX} acessos de hoje "
              f"(no máximo {TENTATIVAS_DIA['diagnostico']} testes por dia).")
ATUALIZA_S = 20                                   # a tela pede o próprio estado a cada 20 s enquanto há o que esperar
JANELA_MIN = (6 * 60, 22 * 60)                    # espelho de nuvem/visitas/agenda.JANELA: o cron fala com a Máxima das 06h00 às 21h59
DIAGNOSTICO_MAX_MIN = 15                          # espelho de nuvem/visitas/rodar.DIAGNOSTICO_MAX_MIN (duração do diagnóstico)
PICO_MAX_MB = 1600                                # ADR 0004 §2.3: acima disso o plano sobe
DIAGNOSTICO_VENDEDORES = 2                        # espelho de nuvem/visitas/rodar.DIAGNOSTICO_VENDEDORES
# os 6 passos do diagnóstico (título, o que faz) e a fase do cron -> passo (o 6 só fecha no `fim`)
PASSOS = (("Entrar na Máxima", "Faz o login de verdade, como uma pessoa."),
          ("Abrir o maxGestão", "Abre o módulo onde ficam as visitas."),
          ("Aplicar filtros", "Escolhe o dia e as opções do relatório."),
          ("Baixar 1 dia de 2 vendedores", "Baixa ontem e descarta as planilhas."),
          ("Conferir dados pessoais", "Confere que não sobrou nome, CNPJ, telefone nem e-mail de cliente."),
          ("Medir tempo e memória", "Mede quanto levou e quanta memória usou."))
PASSO_DA_FASE = {"login": 1, "inicio": 1, "maxgestao": 2, "menu": 2, "filtros": 3, "grade": 4, "espelho": 4, "salvar": 4,
                 "envio": 4, "filtro": 5}
PASSO_DO_CODIGO = {"PARCIAL_TEMPO": 4, "PARCIAL_VENDEDOR": 4, "SITE_RECUSOU": 4}     # sem `fase`, estes só acontecem na baixa


def periodo_br(de: str, ate: str) -> str:
    """AAAAMMDD, AAAAMMDD -> "24/11 a 25/11" (um dia só: "24/11")."""
    return dia_br(de) if de == ate else f"{dia_br(de)} a {dia_br(ate)}"


def pedido_em_dia(de: str, ate: str) -> str:
    return f"{periodo_br(de, ate)} já {'está' if de == ate else 'estão'} em dia."
SITUACAO = {"ok": "Em dia", "parcial": "Parcial", "erro": "Erro"}          # a palavra que a tela mostra no lugar do código
SITUACAO_COR = {"ok": "ok", "parcial": "atencao", "erro": "alerta"}
TIPOS_ACHADO = ("email", "cnpj", "cpf", "telefone", "formato")      # espelho de visitas_nucleo.TIPOS_ACHADO (mesma ordem)

RE_ID_RODADA = re.compile(r"^R\d{8}T\d{6}$")
RE_DIA = re.compile(r"^\d{8}$")
RE_ROTULO = re.compile(r"^[A-Z0-9% ]{1,40}$")
RE_SHA = re.compile(r"^[0-9a-f]{64}$")
RE_PASTA_MAL = re.compile(r"[\\/\x00-\x1f\x7f]|\.\.")
RE_NOME_ARQ = re.compile(r"^VISITA-(?P<pasta>.+)-(?P<d>\d{2})-(?P<m>\d{2})-(?P<a>\d{4})-\d{2}-\d{2}(?:-\d+)?\.xlsx$")
# varredura (RN-VIS-007): a mesma rede do cron (contrato §3.6), repetida aqui antes de gravar. Padrão IDÊNTICO ao de
# `visitas_nucleo._RX_CPF/_RX_CNPJ` (o teste de paridade confere). O ramo cru (11 ou 14 dígitos) não vale colado a
# outro dígito nem a uma fração decimal: data e hora do Excel são número com ponto (`46352.46072916667`) e os dígitos
# depois do ponto não são CPF.
RE_PESSOAL = {
    "email": re.compile(r"[\w.+-]+@[\w-]+(\.[\w-]+)+"),
    "cnpj": re.compile(r"\d{2}\.\d{3}\.\d{3}/\d{4}-\d{2}|(?<!\d)(?<!\d[.,])\d{14}(?!\d)(?![.,]\d)"),
    "cpf": re.compile(r"\d{3}\.\d{3}\.\d{3}-\d{2}|(?<!\d)(?<!\d[.,])\d{11}(?!\d)(?![.,]\d)"),
    "telefone": re.compile(r"\(?\d{2}\)?\s?9?\d{4}-\d{4}|\(\d{2}\)\s?\d{8,9}"),
}
# colunas do Espelho que nunca saem do contêiner (contrato §3.6): o rótulo no Excel é motivo de recusa
COLUNAS_PROIBIDAS = ("KM DIST", "BONIF", "OBSERVACAO")        # espelho de visitas_nucleo._FORA_DO_ESPELHO
_RX_TEXTO_XML = re.compile(r"<(?:t(?:\s[^>]*)?|v)>([^<]*)</(?:t|v)>")      # texto e número das células
_DIAG_PENDENTE = {"estado": "pendente", "em": None, "codigo": None}
_ESTADO_VAZIO = {"diagnostico": dict(_DIAG_PENDENTE),
                 "pausado": None, "pedido": None, "rodada_ativa": None, "login_barrado": None,
                 "falhas_seguidas": {"fase": None, "n": 0}, "indice": {}, "pc": {},
                 "tentativas_hoje": {"dia": "", "total": 0, "por_motivo": {}},
                 "fechados_pc_em": None, "conhecidas": {}, "avisos": {"lotes_sem_confirmar_vencidos": 0}}


def iso(d: datetime) -> str:
    return d.astimezone(MANAUS).isoformat(timespec="seconds")


def _dt(v) -> datetime | None:
    """Espelho de `visitas_nucleo._quando_manaus`: iso, datetime ou {"baixado_em": iso} -> Manaus (sem fuso = Manaus)."""
    if isinstance(v, dict):
        v = v.get("baixado_em")
    if isinstance(v, datetime):
        d = v
    else:
        try:
            d = datetime.fromisoformat(str(v))
        except (TypeError, ValueError):
            return None
    return d.replace(tzinfo=MANAUS) if d.tzinfo is None else d.astimezone(MANAUS)


def dia_ymd(d: date | datetime) -> str:
    return d.strftime("%Y%m%d")


def dia_br(ymd: str) -> str:
    """AAAAMMDD -> dd/mm."""
    return f"{ymd[6:]}/{ymd[4:6]}"


def dia_iso(ymd: str) -> str:
    """AAAAMMDD -> AAAA-MM-DD (o valor do `<input type="date">`; o navegador mostra no idioma dele)."""
    return f"{ymd[:4]}-{ymd[4:6]}-{ymd[6:]}"


def ymd_do_form(v) -> str:
    """O que veio do formulário (aaaa-mm-dd do `<input type="date">`, ou dd/mm/aaaa) -> AAAAMMDD; "" se não for data."""
    v = (v or "").strip()
    return (iso_de_br(v) or (v if RE_ISO.match(v) else "")).replace("-", "")


def dia_hora(v) -> str:
    """O único formato de data e hora da tela: "27/11 06h06" (Manaus)."""
    d = _dt(v)
    return d.strftime("%d/%m %Hh%M") if d else ""


def _corte(agora_: datetime) -> str:
    return dia_ymd(agora_ - timedelta(days=FECHADOS_PC_DIAS))


def dia_valido(s) -> date | None:
    if not (isinstance(s, str) and RE_DIA.match(s)):
        return None
    try:
        return datetime.strptime(s, "%Y%m%d").date()
    except ValueError:
        return None


def hhmm_h(d: datetime | None) -> str:
    return d.strftime("%Hh%M") if d else ""


class ErroVisitas(Exception):
    """Erro com resposta pronta: `corpo` é o JSON devolvido ao cron, ao robô ou à tela."""

    def __init__(self, status: int, corpo: dict):
        super().__init__(corpo.get("erro", ""))
        self.status, self.corpo = status, corpo


# ------------------------------------------------------------------ regras puras (testadas)
def juntar_baixado(nuvem: dict | None, pc: dict | None) -> dict:
    """Espelho de `visitas_nucleo.juntar_baixado` (RN-VIS-002). Entradas {AAAAMMDD: iso | {"baixado_em", "erros_vendedor",
    "refeito"}}. Vale a MAIOR hora entre a nuvem e o PC (empate: a nuvem, porque o PC anota o `baixado_em` da nuvem).
    Saída {AAAAMMDD: {"baixado_em", "origem"}}; `erros_vendedor` e `refeito` só acompanham a origem "nuvem"."""
    saida: dict = {}
    nuvem, pc = nuvem or {}, pc or {}
    for dia in sorted(set(nuvem) | set(pc)):
        n, p = _dt(nuvem.get(dia)), _dt(pc.get(dia))
        if n is None and p is None:
            continue
        if p is None or (n is not None and n >= p):
            ent = {"baixado_em": iso(n), "origem": "nuvem"}
            bruto = nuvem.get(dia)
            if isinstance(bruto, dict):
                ent.update({k: bruto[k] for k in ("erros_vendedor", "refeito") if k in bruto})
        else:
            ent = {"baixado_em": iso(p), "origem": "pc"}
        saida[dia] = ent
    return saida


def dia_fechado_no_indice(indice: dict | None, d: date) -> bool:
    """Espelho de `visitas_nucleo.dia_fechado_no_indice` (RN-VIS-002): fechado = baixado num dia depois dele (Manaus)."""
    q = _dt((indice or {}).get(dia_ymd(d)))
    return bool(q and q.date() > d)


def dias_a_baixar(indice: dict | None, de: date, ate: date, hoje: date, refazer: bool = False) -> list[date]:
    """Espelho de `visitas_nucleo.dias_a_baixar`: nunca passa de hoje; sem `refazer`, pula o dia fechado."""
    ate = min(ate, hoje)
    n = (ate - de).days
    return [de + timedelta(days=k) for k in range(n + 1)
            if refazer or not dia_fechado_no_indice(indice, de + timedelta(days=k))]


def _refeito_depois(item, em: datetime) -> bool:
    """Espelho de `nuvem.visitas.agenda._refeito_depois`: a nuvem já refez o dia depois do pedido."""
    b = _dt(item.get("baixado_em")) if isinstance(item, dict) else None
    return bool(b and b >= em and item.get("origem") == "nuvem")


def dias_do_pedido(indice: dict | None, ped: dict | None, hoje: date) -> list[date]:
    """Espelho de `nuvem.visitas.agenda.dias_da_rodada("pedido", ...)` (RN-VIS-004): os dias que o pedido ainda tem a
    baixar. `indice` é o índice JÁ juntado (nuvem + PC), como o `trabalho` entrega ao cron. Vazio = o pedido sai da fila."""
    ped = ped or {}
    try:
        de = datetime.strptime(str(ped.get("de")), "%Y%m%d").date()
        ate = datetime.strptime(str(ped.get("ate")), "%Y%m%d").date()
    except ValueError:
        return []
    if ate < de:
        return []
    refazer = bool(ped.get("refazer"))
    dias = dias_a_baixar(indice, de, ate, hoje, refazer)
    if refazer:
        em = _dt(ped.get("pedido_em"))
        if em is not None:
            dias = [d for d in dias if not _refeito_depois((indice or {}).get(dia_ymd(d)), em)]
    return dias[:PEDIDO_MAX_DIAS]


def periodo_padrao(indice: dict, hoje: date) -> tuple[str, str]:
    """O período do botão: do dia aberto mais antigo (até PEDIDO_MAX_DIAS) até hoje."""
    abertos = dias_a_baixar(indice, hoje - timedelta(days=PEDIDO_MAX_DIAS - 1), hoje, hoje)
    return dia_ymd(abertos[0] if abertos else hoje), dia_ymd(hoje)


def validar_periodo(de, ate, hoje: date) -> tuple[date | None, date | None, str]:
    a, b = dia_valido(de), dia_valido(ate)
    if a is None or b is None:
        return None, None, "Período inválido."
    if a > b:
        return None, None, "A data inicial vem depois da final."
    if b > hoje:
        return None, None, "Não há visitas depois de hoje."
    if (b - a).days + 1 > PEDIDO_MAX_DIAS:
        return None, None, f"No máximo {PEDIDO_MAX_DIAS} dias por pedido; faça mais de um pedido."
    return a, b, ""


def _teto_descompressao() -> ErroVisitas:
    return ErroVisitas(413, {"erro": "lote grande demais", "codigo": CODIGO_TETO})


def achar_no_excel(dados: bytes, orcamento: list[int] | None = None) -> list[tuple[str, str]]:
    """RN-VIS-007, segunda guarda (rede extra: a garantia é o filtro do cron, contrato §3.6). Lê só o TEXTO e os
    NÚMEROS das células (zip + regex; nunca serve nem interpreta o Excel) e devolve [(tipo, coluna_ou_"")] do que não
    pode ficar: dado pessoal e coluna fora da lista. Nenhum valor sai.
    Teto TOTAL de descompressão: `orcamento` = [bytes que ainda podem ser lidos neste lote] (DESCOMPRESSAO_MAX por
    lote e por arquivo) e no máximo ZIP_MEMBROS_MAX membros; passou = 413 com `codigo` DESCOMPRESSAO_TETO."""
    orcamento = orcamento if orcamento is not None else [DESCOMPRESSAO_MAX]
    achados: list[tuple[str, str]] = []
    try:
        z = zipfile.ZipFile(io.BytesIO(dados))
        infos = [i for i in z.infolist() if i.filename == "xl/sharedStrings.xml" or i.filename.startswith("xl/worksheets/")]
        if len(z.infolist()) > ZIP_MEMBROS_MAX:
            raise _teto_descompressao()
        previsto = sum(i.file_size for i in infos)           # o tamanho declarado; o zipfile corta no declarado
        if previsto > DESCOMPRESSAO_MAX or previsto > orcamento[0]:
            raise _teto_descompressao()
        orcamento[0] -= previsto
        textos: list[str] = []
        for i in infos:
            textos += _RX_TEXTO_XML.findall(z.read(i).decode("utf-8", "replace"))
    except (zipfile.BadZipFile, KeyError, ValueError, OSError):
        return [("formato", "")]
    for t in textos:
        t = html.unescape(t)                                  # `&#64;` e afins não escondem nada
        if t.strip().upper() in COLUNAS_PROIBIDAS:
            achados.append(("coluna", t.strip().upper()))
        achados += [(tipo, "") for tipo, rx in RE_PESSOAL.items() if rx.search(t)]
    return achados


def validar_lote(dia_url: str, corpo, hoje: date | None = None) -> list[str]:
    """Contrato §3.4: erros do esquema do lote, só com chave e índice (nunca nome nem valor). [] = confere."""
    er: list[str] = []
    hoje = hoje or agora().date()
    if not isinstance(corpo, dict):
        return ["corpo"]
    d = dia_valido(dia_url)
    if d is None:
        er.append("dia")
    elif d > hoje:
        er.append("dia: no futuro")
    if corpo.get("versao") != 1:
        er.append("versao")
    if not (isinstance(corpo.get("rodada"), str) and RE_ID_RODADA.match(corpo["rodada"])):
        er.append("rodada")
    if corpo.get("dia") != dia_url:
        er.append("dia: diferente da URL")
    if _dt(corpo.get("baixado_em")) is None:
        er.append("baixado_em")
    for k in ("vendedores", "erros_vendedor"):
        if not (_int(corpo.get(k)) and corpo[k] >= 0):
            er.append(k)
    eq = corpo.get("equipe")
    if not (isinstance(eq, dict) and set(eq) == {"filiais", "supervisores", "representantes"}
            and all(isinstance(v, dict) for v in eq.values())):
        er.append("equipe")
    if not isinstance(corpo.get("extras"), dict):
        er.append("extras")
    arqs = corpo.get("arquivos")
    if not (isinstance(arqs, list) and 0 < len(arqs) <= ARQUIVOS_MAX):
        er.append("arquivos")
        return er[:10]
    for i, a in enumerate(arqs):
        if not (isinstance(a, dict) and set(a) == {"pasta", "nome", "sha256", "bytes", "b64"}):
            er.append(f"arquivos[{i}]")
            continue
        p, nm = a["pasta"], a["nome"]
        if not (isinstance(p, str) and 0 < len(p) <= 120 and not RE_PASTA_MAL.search(p)):
            er.append(f"arquivos[{i}].pasta")
        m = RE_NOME_ARQ.match(nm) if isinstance(nm, str) and len(nm) <= 200 and not RE_PASTA_MAL.search(nm) else None
        if not (m and isinstance(p, str) and nm.startswith(f"VISITA-{p}-")
                and f"{m['a']}{m['m']}{m['d']}" == dia_url):
            er.append(f"arquivos[{i}].nome")
        if not (isinstance(a["sha256"], str) and RE_SHA.match(a["sha256"])):
            er.append(f"arquivos[{i}].sha256")
        if not (_int(a["bytes"]) and 0 < a["bytes"] <= ARQUIVO_MAX):
            er.append(f"arquivos[{i}].bytes")
        if not isinstance(a["b64"], str) or len(a["b64"]) > ARQUIVO_MAX * 4 // 3 + 8:
            er.append(f"arquivos[{i}].b64")
    return er[:10]


def decodificar_arquivos(corpo: dict) -> tuple[list[tuple[int, bytes]], list[str]]:
    """[(índice, bytes)] dos Excel (base64 válido, `bytes` e `sha256` certos) e os erros (chave e índice)."""
    import base64
    import binascii
    out, er = [], []
    for i, a in enumerate(corpo["arquivos"]):
        try:
            b = base64.b64decode(a["b64"], validate=True)
        except (binascii.Error, ValueError):
            er.append(f"arquivos[{i}].b64")
            continue
        if len(b) != a["bytes"] or len(b) > ARQUIVO_MAX:
            er.append(f"arquivos[{i}].bytes")
        elif hashlib.sha256(b).hexdigest() != a["sha256"]:
            er.append(f"arquivos[{i}].sha256")
        else:
            out.append((i, b))
    return out, er[:10]


def _trecho_dado_pessoal(d: date | None, achados: list) -> str:
    """O trecho da pausa por DADO_PESSOAL: o dia e o TIPO do que apareceu (nunca o valor). "CELULA" é o rótulo fixo do
    lote recusado, não uma coluna: sem coluna real o texto diz só "uma célula"."""
    a = achados[0] if achados and isinstance(achados[0], dict) else {}
    tipo = TIPO_EM_PT.get(a.get("tipo"), "dado pessoal")
    col = a.get("coluna") or ""
    quando = f", no dia {dia_br(dia_ymd(d))}," if d else ""
    o_que = f"uma célula que parecia {tipo}" if col in ("", "CELULA") else f"dado que parecia {tipo} na coluna {col}"
    return f"{quando} {o_que}" if quando else f" {o_que}"


def texto_do_codigo(codigo: str, r: dict) -> str:
    """O texto da tela para uma rodada do `rodadas.jsonl` (sem nome de vendedor nem de cliente)."""
    _, modelo = CODIGOS.get(codigo, ("erro", "Código desconhecido."))
    dias = r.get("dias_faltando") or r.get("dias") or ([r["dia"]] if r.get("dia") else [])
    d = dia_valido(dias[0]) if dias else None
    achados = r.get("achados") or []
    n = int(r.get("erros_vendedor") or 0)
    prox = r.get("proxima") or ""
    return modelo.format(
        h=hhmm_h(_dt(r.get("em"))), d=dia_br(dia_ymd(d)) if d else "?",
        n=f"{n} vendedor" + ("es" if n != 1 else ""), q=_trecho_dado_pessoal(d, achados) if codigo == "DADO_PESSOAL" else "",
        t=f"Tentamos de novo às {prox}." if prox else "Tente mais tarde.", f=r.get("fecho") or FECHO_MANUAL).strip()


# ------------------------------------------------------------------ o estado em disco
def _pedido_sem_dia(r: dict) -> bool:
    """A linha do pedido que saiu da fila sem nada a baixar (não é uma rodada de verdade)."""
    return r.get("motivo") == "pedido" and r.get("codigo") == "NADA_A_FAZER"


# ------------------------------------------------------------------ T-0064 (RN-VIS-010): o estado da tela, funções puras
def barrado_hoje(e: dict, agora_: datetime) -> dict | None:
    """RN-VIS-005: o login recusado de hoje, só `{"dia","codigo"}` (vale se `dia` é hoje, Manaus); senão None."""
    lb = e.get("login_barrado")
    if isinstance(lb, dict) and lb.get("dia") == dia_ymd(agora_):
        return {"dia": lb["dia"], "codigo": lb.get("codigo")}
    return None


def _tentativa_de(e: dict, motivo: str) -> dict:
    return (((e.get("tentativas_hoje") or {}).get("por_motivo") or {}).get(motivo)) or {}


def _n_hoje(e: dict, motivo: str) -> int:
    return int(_tentativa_de(e, motivo).get("n") or 0)


def no_teto_do_motivo(e: dict, motivo: str) -> bool:
    """RN-VIS-008: as tentativas de hoje deste motivo já chegaram ao teto (`TENTATIVAS_DIA`)."""
    return _n_hoje(e, motivo) >= TENTATIVAS_DIA[motivo]


def _total_hoje(e: dict) -> int:
    return int((e.get("tentativas_hoje") or {}).get("total") or 0)


def _minuto(agora_: datetime) -> int:
    return agora_.hour * 60 + agora_.minute


def proxima_retentativa(n: int, codigo: str | None) -> str:
    """"06h30" etc.: a próxima tentativa da agenda depois da `n`-ésima (contrato §3.1, item 7); "" se o código não pede nova ou o teto acabou."""
    return RETENTATIVAS_AGENDA[n - 1] if codigo in NOVA_TENTATIVA and 1 <= n <= len(RETENTATIVAS_AGENDA) else ""


def codigo_para_suporte(codigo: str, fase: str | None) -> str:
    """O código pequeno da tela (D5: no lugar do print); a etapa só nos códigos que pedem fase (`PEDE_FASE`)."""
    return f"Código para o suporte: {codigo}" + (f" · etapa {fase}" if fase and codigo in PEDE_FASE else "")


def nao_roda_hoje(e: dict, agora_: datetime, motivo: str) -> str:
    """Por que o cron NÃO fala com a Máxima mais hoje para este motivo (espelho de `agenda.deve_rodar`, itens 1 a 4):
    "login" (recusado hoje) | "depois" (passou das 21h59) | "teto" (8 logins) | "teto_motivo" (o teto do motivo) | "" (roda)."""
    if barrado_hoje(e, agora_):
        return "login"
    if _minuto(agora_) >= JANELA_MIN[1]:
        return "depois"
    if _total_hoje(e) >= LOGINS_DIA_MAX:
        return "teto"
    return "teto_motivo" if no_teto_do_motivo(e, motivo) else ""


def _estado_diag(e: dict) -> str:
    est = (e.get("diagnostico") or {}).get("estado")
    return est if est in ("ok", "falhou") else "pendente"


def chave_travada(e: dict, agora_: datetime, post: bool = False) -> str:
    """A chave de `TRAVADO` que apaga os botões do Período (`post=False`) ou recusa o POST com 409 (`post=True`); "" = livre.
    Ordem do contrato v1.4 (§4.5): pedido na fila, pausa, login barrado, rodada ativa, diagnóstico pendente, diagnóstico com
    problema. A rodada do próprio pedido não é "pedido na fila": ela cai em "rodada". Com o diagnóstico pendente e os 2 testes do dia
    gastos, a frase é `diagnostico_teto` (botão e 409). Só o botão (nunca o POST) também apaga no teto do dia (8 acessos: o pedido
    entra na fila e roda quando o teto zera)."""
    ra = e.get("rodada_ativa")
    if e.get("pedido") and not (ra and ra.get("motivo") == "pedido"):
        return "pedido"
    if e.get("pausado"):
        return "pausado"
    if barrado_hoje(e, agora_):
        return "login"
    if ra:
        return "rodada"
    est = _estado_diag(e)
    if est == "pendente":
        return "diagnostico_teto" if no_teto_do_motivo(e, "diagnostico") else "diagnostico"
    if est == "falhou":
        return "diagnostico_falhou"
    return "teto" if (not post and _total_hoje(e) >= LOGINS_DIA_MAX) else ""


def _hora(v) -> str:
    return hhmm_h(_dt(v))


def _quando(v, agora_: datetime) -> str:
    """"às 11h58" (hoje) ou "27/11 06h06" (outro dia: o formato único da tela, `dia_hora`)."""
    d = _dt(v)
    if d is None:
        return ""
    return f"às {hhmm_h(d)}" if d.date() == agora_.date() else dia_hora(d)


def _numero(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _duracao(v) -> str:
    v = float(v)
    if v < 120:
        return f"{v:.0f} s"
    m, s = divmod(int(round(v)), 60)
    return f"{m} min" + (f" {s} s" if s else "")


def _megas(v) -> str:
    return f"{float(v):,.0f}".replace(",", ".") + " MB"


def passo_da_falha(r: dict | None, codigo: str = "") -> int:
    """O passo (1 a 6) em que o diagnóstico parou: a fase do cron (6 só no fim); sem fase, o passo típico do código; senão o 1."""
    return PASSO_DA_FASE.get((r or {}).get("fase")) or PASSO_DO_CODIGO.get(codigo or (r or {}).get("codigo")) or 1


def numeros_do_passo(r: dict | None, n: int, levou: bool) -> list[dict] | None:
    """O que o passo `n` (1 a 6) mediu na rodada de diagnóstico `r` (linha do `rodadas.jsonl`): lista de partes
    {"txt", "selo": "ok"|"alto"|None, "limite"}; "Levou ..." para o diagnóstico da tela, "Último: ..." para o anterior.
    Só números e contagens: nenhum nome de coluna nem valor (RN-VIS-007). None = sem dado."""
    if not isinstance(r, dict):
        return None
    m = r.get("medidas") if isinstance(r.get("medidas"), dict) else {}
    t = m.get("tempos_s") if isinstance(m.get("tempos_s"), dict) else {}
    pre = "Levou " if levou else "Último: "
    if n in (1, 2, 3):
        v = t.get(("login", "maxgestao", "filtros")[n - 1])
        return [{"txt": pre + _duracao(v)}] if _numero(v) else None
    if n == 4:
        vend = [x for x in (t.get("vendedor") if isinstance(t.get("vendedor"), list) else [])[:DIAGNOSTICO_VENDEDORES] if _numero(x)]
        if not vend:
            return None
        lista = " e ".join(_duracao(x) for x in vend)
        return [{"txt": pre + lista + (" (um por vendedor)" if levou and len(vend) > 1 else "")}]
    if n == 5:
        if r.get("codigo") != "OK":
            return None
        achados = sum(a["n"] for a in (r.get("achados") or []) if isinstance(a, dict) and _int(a.get("n")))
        if achados:
            return [{"txt": pre + f"{achados} achado" + ("s" if achados != 1 else "")}]
        return [{"txt": "Nenhum" if levou else "Último: nenhum", "selo": "ok"}]
    partes = []
    if _numero(r.get("duracao_s")):
        partes.append({"txt": ("Duração " if levou else "Último: duração ") + _duracao(r["duracao_s"]),
                       "selo": "ok" if r["duracao_s"] <= DIAGNOSTICO_MAX_MIN * 60 else "alto",
                       "limite": f"limite {DIAGNOSTICO_MAX_MIN} min"})
    if _numero(r.get("pico_mb")):
        partes.append({"txt": ("Memória " if levou else ("memória " if partes else "Último: memória ")) + _megas(r["pico_mb"]),
                       "selo": "ok" if r["pico_mb"] <= PICO_MAX_MB else "alto", "limite": f"limite {_megas(PICO_MAX_MB)}"})
    return partes or None


def _ordinal(n: int) -> str:
    return f"{n}º"


def _minutos_desde(inicio, agora_: datetime) -> str:
    d = _dt(inicio)
    if d is None:
        return ""
    m = max(0, int((agora_ - d).total_seconds() // 60))
    return "há menos de 1 min" if m < 1 else (f"há {m} min" if m < 60 else f"há {m // 60} h {m % 60} min")


def _rodada_em_texto(e: dict, ra: dict, agora_: datetime) -> str:
    """O Agora de uma rodada de pedido, agenda ou nova tentativa, sem repetir o verbo da faixa: o que e onde."""
    motivo = ra.get("motivo") or "agenda"
    dias = [d for d in (ra.get("dias") or []) if dia_valido(d)]
    dia = ra.get("dia") if dia_valido(ra.get("dia")) else None
    if motivo == "pedido":
        ped = e.get("pedido") or {}
        de, ate = (ped.get("de"), ped.get("ate")) if dia_valido(ped.get("de")) and dia_valido(ped.get("ate")) else (
            (min(dias), max(dias)) if dias else (None, None))
        base = f"Pedido de {periodo_br(de, ate)}" if de else "Pedido"
    elif motivo == "retentativa":
        base = "Nova tentativa dos dias " + ", ".join(dia_br(d) for d in dias) if dias else "Nova tentativa"
    else:
        d0 = dia_valido(dias[0]) if dias else None
        ontem = agora_.date() - timedelta(days=1)
        base = ("Agenda de ontem (" + dia_br(dias[0]) + ")" if d0 == ontem else f"Agenda de {dia_br(dias[0])}") if d0 else "Agenda"
    partes = [base]
    fase = ra.get("fase")
    if fase == "envio":
        partes.append("enviando")
    elif dia and fase not in (None, "login", "inicio", "maxgestao", "menu"):
        if motivo != "agenda" or len(dias) > 1:
            pos = f"dia {dia_br(dia)}"
            if len(dias) > 1 and dia in dias:
                pos += f" ({_ordinal(dias.index(dia) + 1)} de {len(dias)} a baixar)"
            partes.append(pos)
        if ra.get("total") and ra.get("feitos"):
            partes.append(f"vendedor {ra['feitos']} de {ra['total']}")
    else:
        partes.append("entrando na Máxima")
    return " · ".join(partes)


def _proxima_rodada(e: dict, agora_: datetime) -> str:
    """Nada rodando e tudo em dia: quando volta (a agenda baixa ONTEM; espelho de `agenda.deve_rodar`, item 7)."""
    ontem = agora_.date() - timedelta(days=1)
    ag = _tentativa_de(e, "agenda")
    n, h = int(ag.get("n") or 0), _minuto(agora_)
    aberto = (not dia_fechado_no_indice(juntar_baixado(e.get("indice"), e.get("pc")), ontem)
              and not no_teto_do_motivo(e, "agenda") and h < JANELA_MIN[1])
    if aberto and h < JANELA_MIN[0]:
        return "agenda de ontem, a partir das 06h00"
    if aberto and n == 0:
        return "agenda de ontem, em até 10 min"
    prox = proxima_retentativa(n, ag.get("codigo"))
    if aberto and prox:
        hh, mm = prox.split("h")
        return f"agenda de ontem, às {prox}" if h < int(hh) * 60 + int(mm) else "agenda de ontem, em até 10 min"
    return "agenda de amanhã, a partir das 06h00"


def estado_da_tela(e: dict, rodadas: list[dict], agora_: datetime, fecho: str = FECHO_MANUAL) -> dict:
    """RN-VIS-010. O estado do diagnóstico e da rodada, em função PURA (sem I/O): entra `e` (estado.json já lido) e as rodadas
    fechadas do `rodadas.jsonl` (a mais recente primeiro); sai o que a tela mostra, sem regra no template:
    `situacao` (faixa), `agora`, `periodo`, `diag` (selo, passos, botão), `espera` (liga a atualização automática) e
    `no_bloco` (as rodadas de diagnóstico que o bloco já mostra e o histórico não repete). Substitui o `sit` e o
    `_andamento` antigos. Fase -> passo: `PASSO_DA_FASE` (contrato v1.4 §3.3)."""
    agora_ = agora_.astimezone(MANAUS)
    ra = e.get("rodada_ativa") or None
    pausa = e.get("pausado") or None
    dg = e.get("diagnostico") or {}
    est = _estado_diag(e)
    diags = [r for r in rodadas if r.get("motivo") == "diagnostico"]
    novo = diags[0] if diags else None
    ult_ok = next((r for r in diags if r.get("codigo") == "OK"), None)
    novo_falhou = novo is not None and novo.get("codigo") != "OK"
    parado = nao_roda_hoje(e, agora_, "diagnostico")          # o diagnóstico pendente não roda mais hoje
    antes = _minuto(agora_) < JANELA_MIN[0]
    rodando = bool(ra) and ra.get("motivo") == "diagnostico"
    hora_dg = _quando(dg.get("em"), agora_)

    # ---- o bloco Diagnóstico: modo, selo, cabeçalho e os 6 passos
    if rodando:
        modo = "rodando"
    elif est == "falhou" or (est == "pendente" and novo_falhou):
        modo = "falhou"
    elif est == "ok":
        modo = "concluido"
    else:
        modo = "fila"
    atual = PASSO_DA_FASE.get(ra.get("fase"), 1) if rodando else 0
    rec_f = novo if novo_falhou else None
    codigo_f = (rec_f or {}).get("codigo") or dg.get("codigo") or "ERRO_INTERNO"
    falha_em = passo_da_falha(rec_f, codigo_f)
    rec_ok = novo if (novo is not None and not novo_falhou) else ult_ok
    if rodando:
        selo = (f"Rodando · passo {atual} de 6", "selo-roda")
    elif est == "pendente":
        if ra:
            selo = ("Na fila · começa depois desta rodada", "selo-cinza")
        elif pausa:
            selo = ("Na fila · começa depois do Retomar", "selo-cinza")
        elif parado:
            selo = ("Não roda hoje · tenta amanhã às 06h00", "selo-erro")
        elif antes:
            selo = ("Na fila · começa às 06h00", "selo-cinza")
        else:
            selo = ("Na fila · começa em até 10 min", "selo-cinza")
    elif est == "falhou":
        selo = ("Falhou" + (f" {hora_dg}" if hora_dg else ""), "selo-erro")
    else:
        selo = ("Concluído" + (f" {hora_dg}" if hora_dg else "") + " · sem problema", "selo-ok")
    if novo is None:
        ultimo = ""
    elif not novo_falhou:
        ultimo = "" if modo == "concluido" else f"Último concluído: {dia_hora(novo.get('em'))} · sem problema"
    else:
        ultimo = f"Último sem problema: {dia_hora(ult_ok.get('em'))}" if ult_ok else ""
    passos = []
    for i, (nome, desc) in enumerate(PASSOS, 1):
        p = {"n": i, "nome": nome, "desc": desc, "erro": None, "linhas": []}
        if modo == "rodando":
            p["estado"] = "feito" if i < atual else ("andando" if i == atual else "espera")
            if i == atual == 4 and ra.get("feitos") and ra.get("total"):
                p["linhas"].append({"cls": "vz-nr", "partes": [{"txt": f"Vendedor {ra['feitos']} de {ra['total']}"}]})
            ant = numeros_do_passo(ult_ok, i, False)
        elif modo == "concluido":
            p["estado"], ant = "feito", None
            nums = numeros_do_passo(rec_ok, i, True)
            if nums:
                p["linhas"].append({"cls": "vz-nr", "partes": nums})
        elif modo == "falhou":
            if i < falha_em:
                p["estado"] = "feito"
                nums = numeros_do_passo(rec_f, i, True)
                if nums:
                    p["linhas"].append({"cls": "vz-nr", "partes": nums})
            elif i == falha_em:
                p["estado"] = "falhou"
                texto = texto_do_codigo(codigo_f, {**(rec_f or {}), "fecho": fecho})
                p["erro"] = {"texto": "" if (pausa and pausa.get("codigo") == codigo_f) else texto,     # a pausa já diz a frase, uma vez
                             "codigo": codigo_para_suporte(codigo_f, (rec_f or {}).get("fase"))}
            else:
                p["estado"] = "espera"
                p["linhas"].append({"cls": "vz-ult", "partes": [{"txt": "Não chegou"}]})
            ant = None
        else:
            p["estado"], ant = "espera", numeros_do_passo(ult_ok, i, False)
        if ant:
            p["linhas"].append({"cls": "vz-ult", "partes": ant})
        passos.append(p)
    botao_ativo = not (est == "pendente" or rodando)
    # o porquê ao lado do botão: o teto dos testes (apagado) ou, só com o diagnóstico em dia, o aviso de que o novo trava agenda e pedidos
    porque = (DIAG_TESTES if (est == "pendente" and not rodando and no_teto_do_motivo(e, "diagnostico"))
              else (DIAG_AVISO if est == "ok" else ""))

    # ---- a faixa Situação
    real = next((r for r in rodadas if not _pedido_sem_dia(r)), None)
    if pausa:
        sit = ("Pausado", "alerta")
    elif ra:
        sit = ({"pedido": "Atualizando pedido", "diagnostico": "Diagnóstico rodando"}.get(ra.get("motivo"), "Atualizando agenda"), "ok")
    elif est == "pendente":
        sit = ("Parado até amanhã", "alerta") if parado else ("Diagnóstico na fila", "ok")
    elif est == "falhou":
        sit = ("Parado: diagnóstico com problema", "alerta")
    elif real:
        st = real.get("status") or STATUS_DO_CODIGO.get(real.get("codigo"), "erro")
        sit = (SITUACAO.get(st, "Erro"), SITUACAO_COR.get(st, "alerta"))
    else:
        sit = ("—", "")

    # ---- o bloco Agora e o que a tela espera (liga a atualização automática)
    ped = e.get("pedido") or None
    # liga com rodada ativa, pausa ou diagnóstico pendente que ainda pode rodar hoje; quando o estado só muda amanhã, não
    espera = bool(ra) or bool(pausa) or (est == "pendente" and not parado)
    inicio = ""
    ped_ok = bool(ped) and dia_valido(ped.get("de")) and dia_valido(ped.get("ate"))
    if pausa:
        texto = "Nada rodando."                                     # a caixa da pausa já diz o motivo e quem retoma
    elif ra:
        texto = "Diagnóstico do robô" if rodando else _rodada_em_texto(e, ra, agora_)
        if _hora(ra.get("inicio")):
            inicio = f"Começou às {_hora(ra.get('inicio'))} · {_minutos_desde(ra.get('inicio'), agora_)}"
    elif est == "falhou":
        texto = "Nada rodando. Agenda e pedidos parados até um diagnóstico sem problema."
    elif est == "pendente":
        texto = "Nada rodando. Agenda e pedidos parados." if parado else "Nada rodando."
    elif barrado_hoje(e, agora_) or nao_roda_hoje(e, agora_, "pedido") == "teto":
        texto = f"Nada rodando. {LOGIN_BARRADO_TEXTO if barrado_hoje(e, agora_) else TETO_ACESSOS_TEXTO}"
    elif ped:
        texto = ("Nada rodando. " + (f"Pedido de {periodo_br(ped['de'], ped['ate'])}" if ped_ok else "Pedido na fila")
                 + ": começa em até 10 min.")
    else:
        texto = f"Nada rodando. Próxima rodada: {_proxima_rodada(e, agora_)}."
    atualizada = f"Atualizada às {hhmm_h(agora_)}"
    agora_bloco = {"texto": texto, "inicio": inicio, "pe": atualizada + (f" · atualiza sozinha a cada {ATUALIZA_S} s" if espera else "")}

    chave = chave_travada(e, agora_)
    return {"situacao": sit[0], "situacao_cor": sit[1], "agora": agora_bloco, "espera": espera,
            "periodo": {"nota": TRAVADO.get(chave, ""), "chave": chave, "travado": bool(chave)},
            "diag": {"selo": {"texto": selo[0], "cls": selo[1]}, "intro": DIAG_INTRO, "ultimo": ultimo, "modo": modo,
                     "passos": passos, "botao_ativo": botao_ativo, "porque": porque, "passo_atual": atual},
            "no_bloco": [r for r in (novo, ult_ok if novo_falhou else None) if r is not None]}


class _Trava:
    """Thread + flock: a concessão e os contadores não podem se atropelar entre processos."""

    def __init__(self, v: "Visitas"):
        self.v = v

    def __enter__(self):
        self.v._trinco.acquire()
        self.f = None
        try:
            if fcntl:
                self.v.pasta.mkdir(parents=True, exist_ok=True)
                self.f = open(self.v.pasta / ".trava", "a")
                fcntl.flock(self.f, fcntl.LOCK_EX)
        except BaseException:
            if self.f:
                self.f.close()
            self.v._trinco.release()
            raise

    def __exit__(self, *a):
        if self.f:
            fcntl.flock(self.f, fcntl.LOCK_UN)
            self.f.close()
        self.v._trinco.release()


class Visitas:
    def __init__(self, dados: Path, token: str = "", leitor: Leitor | None = None):
        self.leitor = leitor or Leitor("")                          # T-0066: sem o token de leitura, o campo manual de sempre
        self.pasta = Path(dados) / "visitas"
        self.token = token if len(token or "") >= 32 else ""        # sem o token (ou curto), as rotas do cron dão 401
        self._trinco = threading.RLock()
        self.fila = Fila(dados, "visitas/lotes", "LOTES_VISITAS")

    def _tranca(self):
        return _Trava(self)

    # -- estado
    def _ler(self, agora_: datetime) -> dict:
        try:
            e = json.loads((self.pasta / "estado.json").read_text(encoding="utf-8"))
            if not isinstance(e, dict):
                e = {}
        except (OSError, ValueError):
            e = {}
        e.pop("agenda", None)                                       # RN-VIS-009: a agenda é sempre ligada; o campo antigo sai (o próximo `_gravar` o tira do disco)
        for k, v in _ESTADO_VAZIO.items():
            e.setdefault(k, json.loads(json.dumps(v)))
        hoje = dia_ymd(agora_)
        if e["tentativas_hoje"].get("dia") != hoje:                 # RN-VIS-008: o dia de Manaus zera os contadores
            e["tentativas_hoje"] = {"dia": hoje, "total": 0, "por_motivo": {}}
        corte = _corte(agora_)                                        # o índice só guarda os últimos 40 dias
        for k in ("indice", "pc"):
            e[k] = {d: v for d, v in e[k].items() if d >= corte}
        self._vencer(e, agora_)
        self._tirar_pedido_parado(e, agora_)
        return e

    @staticmethod
    def _registro_rodada(rid: str, motivo: str, codigo: str, agora_: datetime, **campos) -> dict:
        """A linha do `rodadas.jsonl`, com os padrões de uma rodada sem nada a contar; `campos` troca ou acrescenta."""
        return {"id": rid, "motivo": motivo, "codigo": codigo, "status": STATUS_DO_CODIGO.get(codigo, "erro"),
                "fase": None, "dias": [], "dias_ok": [], "dias_faltando": [], "erros_vendedor": 0, "duracao_s": None,
                "pico_mb": None, "achados": None, "medidas": None, "proxima": "", **campos, "em": iso(agora_)}

    def _sair_da_fila(self, pid: str, de: str, ate: str, agora_: datetime) -> None:
        """O pedido sem dia a baixar sai com NADA_A_FAZER (sem login, não conta em `tentativas_hoje`)."""
        self._acrescentar("rodadas.jsonl", self._registro_rodada(pid, "pedido", "NADA_A_FAZER", agora_, de=de, ate=ate))

    def _tirar_pedido_parado(self, e: dict, agora_: datetime) -> None:
        """Sem rodada ativa, o pedido da fila cujos dias já fecharam (ex.: o PC fechou depois) sai da fila."""
        ped = e.get("pedido")
        if not ped or e.get("rodada_ativa"):
            return
        if not dias_do_pedido(juntar_baixado(e["indice"], e["pc"]), ped, agora_.date()):
            self._sair_da_fila(ped.get("id") or "P", ped.get("de") or "", ped.get("ate") or "", agora_)
            e["pedido"] = None
            self._gravar(e)

    def _gravar(self, e: dict) -> None:
        gravar_json(self.pasta / "estado.json", e)

    def _acrescentar(self, nome: str, reg: dict) -> None:
        acrescentar_linha(self.pasta / nome, reg)

    def _vencer(self, e: dict, agora_: datetime) -> None:
        """RN-VIS-004: a concessão sem `progresso` por CONCESSAO_MIN vira RODADA_INTERROMPIDA (gravada pelo site)."""
        ra = e.get("rodada_ativa")
        if ra and (_dt(ra.get("vence_em")) or agora_) <= agora_:
            self._encerrar(e, ra["id"], {"codigo": "RODADA_INTERROMPIDA", "fase": ra.get("fase"), "dias_ok": [],
                                          "dias_faltando": ra.get("dias") or [], "erros_vendedor": 0,
                                          "duracao_s": None, "pico_mb": None, "achados": None, "medidas": None},
                           agora_, interrompida=True)
            self._gravar(e)

    @staticmethod
    def _tentativa(e: dict, motivo: str) -> dict:
        return e["tentativas_hoje"]["por_motivo"].setdefault(motivo, {"n": 0, "ultima_em": None, "codigo": None})

    def _proxima(self, e: dict, motivo: str, codigo: str) -> str:
        """"06h30" etc.: a próxima tentativa da agenda (contrato §3.1, item 7); só a agenda e dentro do teto."""
        return proxima_retentativa(_n_hoje(e, "agenda"), codigo) if motivo == "agenda" else ""

    def _encerrar(self, e: dict, rid: str, f: dict, agora_: datetime, interrompida: bool = False) -> bool:
        """Fecha a concessão `rid` com o `fim` `f` (já validado). Devolve se há pausa. Chamar com a trava."""
        ra = e["rodada_ativa"]
        motivo = ra["motivo"]
        codigo = f["codigo"]
        m = self._tentativa(e, motivo)
        m["codigo"] = codigo
        proxima = self._proxima(e, motivo, codigo)
        self._acrescentar("rodadas.jsonl", self._registro_rodada(
            rid, motivo, codigo, agora_, fase=f.get("fase"), dias=ra.get("dias") or [], dias_ok=f.get("dias_ok") or [],
            dias_faltando=f.get("dias_faltando") or [], erros_vendedor=f.get("erros_vendedor") or 0,
            duracao_s=f.get("duracao_s"), pico_mb=f.get("pico_mb"), achados=f.get("achados"), medidas=f.get("medidas"),
            proxima=proxima))
        e["rodada_ativa"] = None
        e["conhecidas"][rid] = codigo
        for k in sorted(e["conhecidas"])[:-100]:
            del e["conhecidas"][k]
        pausa = False
        if codigo in BARRAM_LOGIN_DIA or (interrompida and ra.get("fase") in FASES_SEM_LOGIN):   # RN-VIS-005
            ini = _dt(ra.get("inicio")) or agora_
            e["login_barrado"] = {"dia": dia_ymd(ini), "codigo": codigo, "em": iso(agora_)}
        if codigo in PAUSAM:                                        # RN-VIS-005/007: sem segunda tentativa
            e["pausado"] = {"codigo": codigo, "desde": iso(agora_)}
            pausa = True
        fs = e["falhas_seguidas"]
        if codigo == "TELA_MUDOU":
            fs["n"] = fs["n"] + 1 if fs.get("fase") == f.get("fase") else 1
            fs["fase"] = f.get("fase")
            if fs["n"] >= TELA_MUDOU_SEGUIDAS and not e["pausado"]:
                e["pausado"] = {"codigo": codigo, "desde": iso(agora_)}
                pausa = True
        elif not interrompida:
            e["falhas_seguidas"] = {"fase": None, "n": 0}
        if motivo == "diagnostico":
            e["diagnostico"] = {"estado": "ok" if codigo == "OK" else "falhou", "em": iso(agora_), "codigo": codigo}
        if motivo == "pedido" and e.get("pedido"):
            if codigo in PEDIDO_CONTINUA and e["pedido"].get("rodadas", 0) < PEDIDO_MAX_RODADAS and not pausa:
                pass
            else:
                e["pedido"] = None                                  # terminou, ou o botão "sai da fila"
        return pausa

    # -- 3.1 trabalho
    def trabalho(self, agora_: datetime | None = None) -> dict:
        agora_ = agora_ or agora()
        with self._tranca():
            e = self._ler(agora_)
            self._gravar(e)
        ra = e["rodada_ativa"]
        lb = barrado_hoje(e, agora_)
        return {"versao": 1, "agora": iso(agora_), "diagnostico": e["diagnostico"],
                "login_barrado": lb,
                "pausado": e["pausado"], "pedido": e["pedido"], "indice": juntar_baixado(e["indice"], e["pc"]),
                "tentativas_hoje": e["tentativas_hoje"], "falhas_seguidas": e["falhas_seguidas"],
                "fechados_pc_em": e["fechados_pc_em"],
                "rodada_ativa": {"id": ra["id"], "vence_em": ra["vence_em"]} if ra else None}

    # -- 3.2 concessão
    def conceder(self, corpo, agora_: datetime | None = None) -> dict:
        agora_ = agora_ or agora()
        if not (isinstance(corpo, dict) and corpo.get("motivo") in MOTIVOS):
            raise ErroVisitas(400, {"erro": "motivo fora da lista"})
        dias = corpo.get("dias")
        if not (isinstance(dias, list) and dias and all(dia_valido(x) for x in dias) and len(set(dias)) == len(dias)):
            raise ErroVisitas(400, {"erro": "dias vazio ou fora do formato"})
        if len(dias) > PEDIDO_MAX_DIAS or (corpo["motivo"] == "diagnostico" and len(dias) > 1):
            raise ErroVisitas(400, {"erro": "dias demais"})
        if corpo.get("pedido") is not None and not isinstance(corpo["pedido"], str):
            raise ErroVisitas(400, {"erro": "pedido fora do formato"})
        motivo = corpo["motivo"]
        with self._tranca():
            e = self._ler(agora_)
            if e["rodada_ativa"]:
                self._gravar(e)
                raise ErroVisitas(409, {"erro": "rodada ativa", "id": e["rodada_ativa"]["id"]})
            if e["pausado"]:
                self._gravar(e)
                raise ErroVisitas(423, {"erro": "pausado", "codigo": e["pausado"]["codigo"]})
            lb = barrado_hoje(e, agora_)
            if lb:                                                  # RN-VIS-005: nenhum 2º login no dia, sem exceção
                self._gravar(e)
                raise ErroVisitas(429, {"erro": "login barrado hoje", "motivo": corpo["motivo"]})
            t = e["tentativas_hoje"]
            if _total_hoje(e) >= LOGINS_DIA_MAX or no_teto_do_motivo(e, motivo):
                self._gravar(e)
                raise ErroVisitas(429, {"erro": "teto do dia", "motivo": motivo})
            rid = "R" + agora_.strftime("%Y%m%dT%H%M%S")
            if rid in e["conhecidas"]:                              # duas concessões no mesmo segundo
                rid = "R" + (agora_ + timedelta(seconds=1)).strftime("%Y%m%dT%H%M%S")
            vence = agora_ + timedelta(minutes=CONCESSAO_MIN)
            e["rodada_ativa"] = {"id": rid, "vence_em": iso(vence), "motivo": motivo, "dias": list(dias),
                                 "fase": None, "inicio": iso(agora_)}
            t["total"] += 1                                         # RN-VIS-008: conta na concessão, cada uma é um login
            m = self._tentativa(e, motivo)
            m["n"] += 1
            m["ultima_em"] = iso(agora_)
            m["codigo"] = None
            if motivo == "pedido" and e["pedido"]:
                e["pedido"]["rodadas"] = int(e["pedido"].get("rodadas") or 0) + 1
            if motivo == "retentativa":                             # RN-VIS-006: uma só, com sucesso ou falha
                for d in dias:
                    if d in e["indice"]:
                        e["indice"][d]["refeito"] = True
            e["conhecidas"][rid] = None
            self._gravar(e)
        return {"id": rid, "vence_em": iso(vence)}

    # -- 3.3 progresso
    def progresso(self, rid: str, corpo, agora_: datetime | None = None) -> dict:
        agora_ = agora_ or agora()
        if not (isinstance(corpo, dict) and corpo.get("fase") in FASES
                and (corpo.get("dia") is None or dia_valido(corpo["dia"]))
                and all(corpo.get(k) is None or (_int(corpo[k]) and 0 <= corpo[k] <= 100000) for k in ("feitos", "total"))):
            raise ErroVisitas(400, {"erro": "corpo fora do formato"})
        with self._tranca():
            e = self._ler(agora_)
            ra = e["rodada_ativa"]
            if not ra or ra["id"] != rid:
                self._gravar(e)
                if rid in e["conhecidas"]:
                    raise ErroVisitas(409, {"erro": "concessão vencida"})
                raise ErroVisitas(404, {"erro": "rodada desconhecida"})
            ra["vence_em"] = iso(agora_ + timedelta(minutes=CONCESSAO_MIN))
            ra["fase"] = corpo["fase"]
            ra["dia"], ra["feitos"], ra["total"] = corpo.get("dia"), corpo.get("feitos"), corpo.get("total")
            self._gravar(e)
            return {"vence_em": ra["vence_em"]}

    # -- 3.4 lote do dia
    def receber_lote(self, rid: str, dia_url: str, tipo: str, codificacao: str, sha_cab: str, corpo_gz: bytes,
                     agora_: datetime | None = None) -> dict:
        agora_ = agora_ or agora()
        if not RE_ID_RODADA.match(rid) or dia_valido(dia_url) is None:
            raise ErroVisitas(400, {"erro": "id ou dia mal formado"})
        if (tipo or "").split(";")[0].strip().lower() != "application/json" or (codificacao or "").lower() != "gzip":
            raise ErroVisitas(415, {"erro": "Content-Type ou Content-Encoding errado"})
        with self._tranca():
            e = self._ler(agora_)
            ra = e["rodada_ativa"]
            self._gravar(e)
            if not ra or ra["id"] != rid:
                if rid in e["conhecidas"]:
                    rep = self._repetido(rid, dia_url, sha_cab)
                    if rep is not None:
                        return rep
                    raise ErroVisitas(409, {"erro": "concessão vencida"})
                raise ErroVisitas(404, {"erro": "rodada desconhecida"})
        if len(corpo_gz) > LOTE_GZ_MAX:
            raise ErroVisitas(413, {"erro": "lote grande demais"})
        try:
            bruto = descomprimir_com_teto(corpo_gz, LOTE_BRUTO_MAX)
        except GzipGrande:
            raise ErroVisitas(413, {"erro": "lote grande demais"})
        except GzipInvalido:
            raise ErroVisitas(400, {"erro": "gzip inválido"})
        if not (isinstance(sha_cab, str) and hashlib.sha256(bruto).hexdigest() == sha_cab.lower()):
            raise ErroVisitas(422, {"erro": "sha256"})
        try:
            corpo = json.loads(bruto.decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            raise ErroVisitas(400, {"erro": "corpo não é JSON"})
        det = validar_lote(dia_url, corpo, agora_.date())
        if not det and corpo["rodada"] != rid:
            det = ["rodada: diferente da URL"]
        if det:
            raise ErroVisitas(422, {"erro": "esquema inválido", "detalhes": det})
        arqs, det = decodificar_arquivos(corpo)
        if det:
            raise ErroVisitas(422, {"erro": "sha256" if all(x.endswith(".sha256") for x in det) else "esquema inválido",
                                    "detalhes": det})
        # RN-VIS-007, segunda guarda: coluna fora da lista ou dado pessoal = o lote não é gravado e a nuvem pausa
        achou: dict[tuple[str, str], int] = {}
        orcamento = [DESCOMPRESSAO_MAX]
        for i, b in arqs:
            for tipo_a, col in achar_no_excel(b, orcamento):
                chave = (col, "formato") if tipo_a == "coluna" else ("CELULA", tipo_a)     # rótulo e tipo, nunca o valor
                achou[chave] = achou.get(chave, 0) + 1
        if achou:
            lista = [{"coluna": c, "tipo": t, "n": n} for (c, t), n in list(achou.items())[:20]]
            with self._tranca():
                e = self._ler(agora_)
                if not e["pausado"]:
                    e["pausado"] = {"codigo": "DADO_PESSOAL", "desde": iso(agora_)}
                self._acrescentar("rodadas.jsonl", {"id": rid, "evento": "LOTE_RECUSADO", "codigo": "DADO_PESSOAL",
                                                   "dia": dia_url, "achados": lista, "em": iso(agora_)})
                self._gravar(e)
            raise ErroVisitas(422, {"erro": "dado pessoal", "achados": lista})
        with self._tranca():
            rep = self._repetido(rid, dia_url, sha_cab)
            if rep is not None:
                return rep
            reg = self.fila.registrar_item(
                {"dia": dia_url, "rodada": rid, "baixado_em": corpo["baixado_em"], "arquivos": len(arqs),
                 "bytes_gz": len(corpo_gz), "sha256": sha_cab.lower()},
                antes_de_gravar=lambda seq: gravar_bytes(self._arq_lote(seq), corpo_gz), agora_=agora_)
            e = self._ler(agora_)
            ant = e["indice"].get(dia_url) or {}
            e["indice"][dia_url] = {"baixado_em": iso(_dt(corpo["baixado_em"])), "origem": "nuvem",
                                    "erros_vendedor": corpo["erros_vendedor"], "refeito": bool(ant.get("refeito"))}
            self._gravar(e)
            self._retencao(agora_)
            return {"ok": True, "seq": reg["seq"], "arquivos": len(arqs)}

    def _pendentes(self) -> list[dict]:
        return [x for x in self.fila.itens() if x["status"] == "pendente"]

    def _arq_lote(self, seq: int) -> Path:
        return self.pasta / "lotes" / f"{seq}.json.gz"

    def _repetido(self, rid: str, dia: str, sha: str) -> dict | None:
        for r in self.fila.itens():
            if r.get("rodada") == rid and r.get("dia") == dia and r.get("sha256") == (sha or "").lower():
                return {"ok": True, "seq": r["seq"], "arquivos": r.get("arquivos", 0)}
        return None

    # -- 3.5 fim
    def fim(self, rid: str, corpo, agora_: datetime | None = None) -> dict:
        agora_ = agora_ or agora()
        f = self._validar_fim(corpo)
        with self._tranca():
            e = self._ler(agora_)
            ra = e["rodada_ativa"]
            if not ra or ra["id"] != rid:
                self._gravar(e)
                if rid in e["conhecidas"]:
                    if e["conhecidas"][rid] == f["codigo"]:         # o `fim` repetido responde igual
                        return {"ok": True, "pausado": bool(e["pausado"])}
                    raise ErroVisitas(409, {"erro": "concessão vencida"})
                raise ErroVisitas(404, {"erro": "rodada desconhecida"})
            self._encerrar(e, rid, f, agora_)
            self._gravar(e)
            return {"ok": True, "pausado": bool(e["pausado"])}

    def _validar_fim(self, c) -> dict:
        if not isinstance(c, dict) or set(c) - {"codigo", "fase", "dias_ok", "dias_faltando", "erros_vendedor",
                                                "duracao_s", "pico_mb", "achados", "medidas"}:
            raise ErroVisitas(400, {"erro": "corpo fora do formato"})
        cod = c.get("codigo")
        if cod not in CODIGOS:
            raise ErroVisitas(400, {"erro": "codigo fora da lista"})
        fase = c.get("fase")
        if fase is not None and fase not in FASES:
            raise ErroVisitas(400, {"erro": "fase fora da lista"})
        if cod in PEDE_FASE and fase is None:
            raise ErroVisitas(400, {"erro": "fase obrigatória neste código"})
        for k in ("dias_ok", "dias_faltando"):
            v = c.get(k) or []
            if not (isinstance(v, list) and len(v) <= PEDIDO_MAX_DIAS and all(dia_valido(x) for x in v)):
                raise ErroVisitas(400, {"erro": f"{k} fora do formato"})
        ev = c.get("erros_vendedor", 0)
        if not (_int(ev) and 0 <= ev <= 10000):
            raise ErroVisitas(400, {"erro": "erros_vendedor fora do formato"})
        for k in ("duracao_s", "pico_mb"):
            v = c.get(k)
            if v is not None and not (isinstance(v, (int, float)) and not isinstance(v, bool) and 0 <= v < 1e9):
                raise ErroVisitas(400, {"erro": f"{k} fora do formato"})
        ach = c.get("achados")
        if ach is not None:
            if not (isinstance(ach, list) and len(ach) <= 20 and all(
                    isinstance(a, dict) and set(a) == {"coluna", "tipo", "n"} and isinstance(a["coluna"], str)
                    and RE_ROTULO.match(a["coluna"]) and a["tipo"] in TIPOS_ACHADO and _int(a["n"]) and a["n"] >= 0
                    for a in ach)):
                raise ErroVisitas(400, {"erro": "achados fora do formato (rótulo, tipo e n; nunca o valor)"})
        med = c.get("medidas")
        if med is not None and not (isinstance(med, dict) and len(json.dumps(med)) <= 8192):
            raise ErroVisitas(400, {"erro": "medidas fora do formato"})
        return {"codigo": cod, "fase": fase, "dias_ok": c.get("dias_ok") or [], "dias_faltando": c.get("dias_faltando") or [],
                "erros_vendedor": ev, "duracao_s": c.get("duracao_s"), "pico_mb": c.get("pico_mb"),
                "achados": ach, "medidas": med}

    # -- 4.1 a 4.3 robô do PC
    def lotes(self, desde: int) -> dict:
        r = self.fila.desde(desde, limite=20)
        campos = ("seq", "dia", "rodada", "baixado_em", "arquivos", "bytes_gz", "sha256", "status")
        r["linhas"] = [{k: x.get(k) for k in campos} for x in r["linhas"]]
        return r

    def corpo_do_lote(self, seq: int) -> tuple[bytes, str] | None:
        item = next((x for x in self.fila.itens() if x["seq"] == seq), None)
        arq = self._arq_lote(seq)
        if not item or not arq.is_file():
            return None
        return arq.read_bytes(), item["sha256"]

    def confirmar(self, corpo, agora_: datetime | None = None) -> dict:
        agora_ = agora_ or agora()
        if not isinstance(corpo, dict):
            raise ErroVisitas(400, {"erro": "corpo precisa ser objeto JSON"})
        fpc = corpo.get("fechados_pc")
        if not (isinstance(fpc, dict) and len(fpc) <= 400 and all(dia_valido(k) and _dt(v) for k, v in fpc.items())):
            raise ErroVisitas(400, {"erro": "fechados_pc é obrigatório (AAAAMMDD: hora da baixa)"})
        res = corpo.get("resultados")
        if not isinstance(res, list):
            raise ErroVisitas(400, {"erro": "resultados (lista) é obrigatório"})
        for r in res:
            if isinstance(r, dict) and r.get("status") == "erro" and r.get("motivo") not in ("sha256", "nome", "pasta", "dia"):
                raise ErroVisitas(400, {"erro": "motivo do erro fora da lista"})
        dias_erro = {x["dia"] for x in self.fila.itens()
                     if any(isinstance(r, dict) and r.get("seq") == x["seq"] and r.get("status") == "erro" for r in res)}
        try:
            r = self.fila.confirmar(corpo.get("epoca"), res, agora_)
        except ErroEdicao as ex:
            raise ErroVisitas(ex.status, {"erro": ex.msg})
        with self._tranca():
            e = self._ler(agora_)
            corte = _corte(agora_)
            e["pc"] = {d: iso(_dt(v)) for d, v in fpc.items() if d >= corte}
            e["fechados_pc_em"] = iso(agora_)
            for d in dias_erro:                                     # a parte da nuvem sai; a nuvem baixa de novo
                e["indice"].pop(d, None)
            self._gravar(e)
            self._retencao(agora_)
        return {"ok": True, **{k: v for k, v in r.items() if k == "gravados"}}

    def retencao(self, agora_: datetime | None = None) -> None:
        """A retenção de fora (a rotina do `main.py`): pega a trava, porque o `_ler` pode gravar o estado e o rodadas.jsonl."""
        with self._tranca():
            self._retencao(agora_)

    def _retencao(self, agora_: datetime | None = None) -> None:
        """Sem trava: quem chama já a tem (a trava não é reentrante entre arquivos). LOTE_GUARDA_DIAS: o corpo sai 7 dias depois de confirmado e 30 sem confirmação (esse conta no /saude)."""
        agora_ = agora_ or agora()
        vencidos = 0
        for x in self.fila.itens():
            arq = self._arq_lote(x["seq"])
            if not arq.is_file():
                continue
            conf = (x.get("confirmado_em") or "")
            base = conf or x.get("quando", "")
            try:
                d = datetime.strptime(base, "%Y-%m-%d %H:%M:%S").replace(tzinfo=MANAUS)
            except ValueError:
                continue
            limite = LOTE_GUARDA_DIAS if conf else LOTE_GUARDA_SEM_CONFIRMAR_DIAS
            if agora_ - d > timedelta(days=limite):
                try:
                    arq.unlink()
                except OSError:
                    continue
                if not conf:
                    vencidos += 1
        if vencidos:
            e = self._ler(agora_)
            e["avisos"]["lotes_sem_confirmar_vencidos"] += vencidos
            self._gravar(e)

    # -- tela (4.5)
    def pedir(self, de: str, ate: str, refazer: bool, perfil: str, agora_: datetime | None = None) -> str:
        """Grava o pedido do botão. Devolve o texto de sucesso; ErroVisitas(400/409) com a mensagem da tela."""
        agora_ = agora_ or agora()
        a, b, erro = validar_periodo(ymd_do_form(de), ymd_do_form(ate), agora_.date())
        if erro:
            raise ErroVisitas(400, {"erro": erro})
        with self._tranca():
            e = self._ler(agora_)
            chave = chave_travada(e, agora_, post=True)    # RN-VIS-010: a mesma frase da nota do Período (botão apagado)
            if chave:
                self._gravar(e)
                raise ErroVisitas(409, {"erro": TRAVADO[chave]})
            pid = "P" + agora_.strftime("%Y%m%dT%H%M%S")
            ped = {"id": pid, "de": dia_ymd(a), "ate": dia_ymd(b), "refazer": bool(refazer), "perfil": perfil}
            self._acrescentar("pedidos.jsonl", {**ped, "em": iso(agora_)})
            if not dias_do_pedido(juntar_baixado(e["indice"], e["pc"]), {**ped, "pedido_em": iso(agora_)}, agora_.date()):
                self._sair_da_fila(pid, ped["de"], ped["ate"], agora_)          # não entra na fila: nada a baixar
                self._gravar(e)
                return pedido_em_dia(ped["de"], ped["ate"])
            e["pedido"] = {**ped, "pedido_em": iso(agora_), "rodadas": 0}
            self._gravar(e)
        return "Pedido enviado."

    def _retomada(self, p: dict | None, admin: bool) -> Leitura | None:
        """T-0066 (RN-VIS-007): o estado do recado de retomada da pausa `p`. Só a pausa DADO_PESSOAL tem recado; só o admin com o token de
        leitura faz o site ir ao GitHub (as outras pausas e os outros perfis nunca chamam). None = não se aplica."""
        if not p or p.get("codigo") != "DADO_PESSOAL":
            return None
        if not self.leitor.ativo:
            return Leitura("c")
        if not admin:
            return None
        desde = _dt(p.get("desde"))
        return self.leitor.ler(desde) if desde else Leitura("b")

    def _fecho(self) -> str:
        return FECHO_LIDO if self.leitor.ativo else FECHO_MANUAL

    def retomar(self, recado: str, perfil: str, agora_: datetime | None = None) -> str:
        agora_ = agora_ or agora()
        with self._tranca():
            e = self._ler(agora_)
            self._gravar(e)
            p = e["pausado"]
        if not p:
            raise ErroVisitas(409, {"erro": "A nuvem não está pausada."})
        recado = (recado or "").strip()
        origem = ""
        if p["codigo"] == "DADO_PESSOAL":                           # RN-VIS-007
            if self.leitor.ativo:                                   # com o token: o id da tela, conferido pelo arquivo dele (fora da trava: é rede)
                desde = _dt(p.get("desde"))
                est = self.leitor.conferir(recado, desde) if desde else Leitura("b")
                if est.estado != "a":
                    raise ErroVisitas(409, {"erro": RECADO_NAO_LEU if est.estado == "d" else RECADO_FALTA})
                origem = "lido"
            elif not RE_RECADO.match(recado):
                raise ErroVisitas(400, {"erro": "Informe o recado do Alexandre que autoriza (R-AAAAMMDD-HHMMSS-alexandre)."})
            else:
                origem = "manual"
        with self._tranca():
            e = self._ler(agora_)
            if not e["pausado"]:
                self._gravar(e)
                raise ErroVisitas(409, {"erro": "A nuvem não está pausada."})
            if e["pausado"].get("desde") != p.get("desde") or e["pausado"].get("codigo") != p["codigo"]:
                self._gravar(e)                                     # outra pausa chegou enquanto se lia: o recado pode ter deixado de passar
                raise ErroVisitas(409, {"erro": RECADO_FALTA if p["codigo"] == "DADO_PESSOAL" else "A nuvem não está pausada."})
            self._acrescentar("pedidos.jsonl", {"retomar": True, "codigo": p["codigo"],
                                                "recado": recado if p["codigo"] == "DADO_PESSOAL" else "",
                                                **({"origem": origem} if origem else {}),
                                                "perfil": perfil, "em": iso(agora_)})
            e["pausado"] = None
            e["falhas_seguidas"] = {"fase": None, "n": 0}
            if p["codigo"] == "DADO_PESSOAL":
                e["diagnostico"] = dict(_DIAG_PENDENTE)
            self._gravar(e)
        return "Retomado."

    def diagnostico(self, agora_: datetime | None = None) -> str:
        """Pede o diagnóstico (estado "pendente"). Sem texto de sucesso: o bloco Diagnóstico já diz "Na fila" (T-0064)."""
        agora_ = agora_ or agora()
        with self._tranca():
            e = self._ler(agora_)
            e["diagnostico"] = dict(_DIAG_PENDENTE)
            self._gravar(e)
        return ""

    def _linhas_rodadas(self):
        """As rodadas fechadas do `rodadas.jsonl`, da mais recente para a mais antiga."""
        try:
            linhas = (self.pasta / "rodadas.jsonl").read_text(encoding="utf-8").splitlines()
        except OSError:
            return
        for ln in reversed(linhas):
            try:
                r = json.loads(ln)
            except ValueError:
                continue
            if isinstance(r, dict) and r.get("codigo") in CODIGOS and r.get("motivo"):
                yield r

    @staticmethod
    def _com_texto(r: dict, fecho: str = FECHO_MANUAL) -> dict:
        return {**r, "texto": texto_do_codigo(r["codigo"], {**r, "fecho": fecho}), "situacao": SITUACAO.get(r.get("status"), "Erro"),
                "quando": dia_hora(r.get("em"))}

    def _ultima_real(self) -> dict | None:
        """A última rodada de verdade (com texto e situação): o pedido que saiu sem dia a baixar não conta."""
        return next((self._com_texto(r) for r in self._linhas_rodadas() if not _pedido_sem_dia(r)), None)

    @staticmethod
    def _linha_do_historico(r: dict, fecho: str = FECHO_MANUAL) -> dict:
        """Uma linha das Últimas rodadas. O diagnóstico usa o selo neutro e "Sem problema" ou "Falhou no passo N" (o código
        para o suporte fica só no passo do bloco Diagnóstico)."""
        linha = {**Visitas._com_texto(r, fecho), "sem_dia": _pedido_sem_dia(r), "msg_pedido": "", "diag": r.get("motivo") == "diagnostico",
                 "selo_cls": {"ok": "selo-ok", "parcial": "selo-atencao"}.get(r.get("status"), "selo-erro"),
                 "cod": "" if (r.get("status") == "ok" or r.get("motivo") == "diagnostico") else codigo_para_suporte(r["codigo"], r.get("fase"))}
        if linha["diag"]:
            linha["texto"] = "Sem problema" if r["codigo"] == "OK" else f"Falhou no passo {passo_da_falha(r)}"
        elif linha["sem_dia"] and dia_valido(r.get("de")) and dia_valido(r.get("ate")):
            linha["texto"] = f"Pedido de {periodo_br(r['de'], r['ate'])}: nada a baixar."
            linha["msg_pedido"] = pedido_em_dia(r["de"], r["ate"])      # a resposta que o POST deu a este pedido
        return linha

    def rodadas(self, n: int = RODADAS_NA_TELA, todas: list[dict] | None = None, fora: list[dict] | None = None) -> list[dict]:
        """As últimas `n` rodadas fechadas (a mais recente primeiro), com a situação e o texto da tela. `todas` = o que já foi
        lido do `rodadas.jsonl` (um leitor só); `fora` = as rodadas que o bloco Diagnóstico já mostra (não repetem aqui)."""
        out = []
        for r in (todas if todas is not None else self._linhas_rodadas()):
            if any(r is x for x in (fora or ())):
                continue
            out.append(self._linha_do_historico(r, self._fecho()))
            if len(out) >= n:
                break
        return out

    def tela(self, agora_: datetime | None = None, admin: bool = False) -> dict:
        """O que a tela "Atualizar visitas" mostra (nada de dado pessoal). Um leitor do `rodadas.jsonl`; o estado vem de
        `estado_da_tela` (função pura, RN-VIS-010). `admin`: só ele faz o site ler o recado de retomada no GitHub (T-0066)."""
        agora_ = agora_ or agora()
        with self._tranca():
            e = self._ler(agora_)
            self._gravar(e)
        todas = list(self._linhas_rodadas())
        est = estado_da_tela(e, todas, agora_, self._fecho())
        ret = self._retomar_na_tela(e, admin)
        if ret:                                                     # na barra só um porquê: o do recado vem na frente do teste/aviso do diagnóstico
            est["diag"] = {**est["diag"], "porque": ret["nota"] or est["diag"]["porque"]}
        rod = self.rodadas(todas=todas, fora=est["no_bloco"])
        primeira_real = next((i for i, r in enumerate(rod) if not r["sem_dia"] and not r["diag"]), None)   # a que a pausa/barra marca
        de, ate = periodo_padrao(juntar_baixado(e["indice"], e["pc"]), agora_.date())
        return {"e": e, "rodadas": rod, "login_barrado": barrado_hoje(e, agora_), "primeira_real": primeira_real,
                "logins": _total_hoje(e), "logins_max": LOGINS_DIA_MAX, **est,
                "a_importar": [{"hora": hhmm_h(_dt(x.get("baixado_em"))), "dia": x["dia"]} for x in self._pendentes()],
                "pausa_texto": self._texto_pausa(e, todas), "retomar": ret,
                "padrao": {"de": de, "ate": ate}, "de_iso": dia_iso(de), "ate_iso": dia_iso(ate), "hoje_iso": agora_.strftime("%Y-%m-%d"),
                "atualiza_s": ATUALIZA_S}

    def _evento_da_pausa(self, codigo: str) -> dict:
        """O último evento do `rodadas.jsonl` com o código da pausa (inclui o LOTE_RECUSADO, que não é rodada fechada)."""
        try:
            linhas = (self.pasta / "rodadas.jsonl").read_text(encoding="utf-8").splitlines()
        except OSError:
            return {}
        for ln in reversed(linhas):
            try:
                r = json.loads(ln)
            except ValueError:
                continue
            if isinstance(r, dict) and r.get("codigo") == codigo:
                return r
        return {}

    def _retomar_na_tela(self, e: dict, admin: bool) -> dict | None:
        """O que a barra do bloco Diagnóstico mostra do Retomar (sem regra no template): `ativo`, `campo` (o campo manual do estado c),
        `recado` (o id do estado a, para o input escondido) e a `nota` (a frase única). None = sem pausa."""
        p = e["pausado"]
        if not p:
            return None
        r = self._retomada(p, admin)
        if r is None:
            return {"ativo": True, "campo": False, "recado": "", "nota": ""}
        if r.estado == "c":
            return {"ativo": True, "campo": True, "recado": "", "nota": ""}
        if r.estado == "a":
            return {"ativo": True, "campo": False, "recado": r.recado, "nota": RECADO_ACHADO.format(quando=dia_hora(r.quando))}
        return {"ativo": False, "campo": False, "recado": "", "nota": RECADO_NAO_LEU if r.estado == "d" else RECADO_FALTA}

    def _texto_pausa(self, e: dict, rod: list[dict]) -> str:
        p = e["pausado"]
        if not p:
            return ""
        ref = self._evento_da_pausa(p["codigo"]) or next((r for r in rod if r["codigo"] == p["codigo"]), {})
        return texto_do_codigo(p["codigo"], {"em": p["desde"], "fase": e["falhas_seguidas"].get("fase"),
                                             "achados": ref.get("achados"),
                                             "dias_faltando": ref.get("dias_faltando"), "dias": ref.get("dias"),
                                             "dia": ref.get("dia"), "fecho": self._fecho()})

    def saude(self, agora_: datetime | None = None) -> dict:
        """Bloco `visitas` do /saude: estado sem dado sensível (contrato §4.5)."""
        agora_ = agora_ or agora()
        with self._tranca():
            e = self._ler(agora_)
        ult = self._ultima_real()
        ra = e["rodada_ativa"]
        return {"diagnostico": e["diagnostico"]["estado"],
                "ultima_rodada": ult["em"] if ult else None, "codigo": ult["codigo"] if ult else None,
                "pausado": e["pausado"]["codigo"] if e["pausado"] else None,
                "rodada_ativa": ra["id"] if ra else None, "fase": ra.get("fase") if ra else None,
                "lotes_a_importar": len(self._pendentes()),
                "tentativas_hoje": e["tentativas_hoje"]["total"],
                "lotes_sem_confirmar_vencidos": e["avisos"]["lotes_sem_confirmar_vencidos"]}
