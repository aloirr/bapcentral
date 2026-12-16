"""Rotas da BAP Central web. Uso: uvicorn app.main:criar_app --factory"""
from __future__ import annotations

import hashlib
import hmac
import io
import json
import logging
import os
import re
import secrets
import time
import zipfile
from datetime import date, datetime
from pathlib import Path
from urllib.parse import parse_qs, quote, urlencode, urlparse
from zoneinfo import ZoneInfo

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse, Response
from fastapi.concurrency import run_in_threadpool
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.middleware.sessions import SessionMiddleware

from . import VERSAO, acesso, cadastros_analista, cobranca, config, dados_robo, edicoes, email_http, exportar, intervalo, leitura, marca, orcamento_2027, pacotes, planner_web, recados, render, tabelas, visitas
from .usuarios import PERFIS, Erro, ErroGravacao, Usuarios, MAX_ERROS, MSG_LISTA_MUDOU, esta_bloqueado

log = logging.getLogger("bap_web")
AQUI = Path(__file__).parent
MANAUS = ZoneInfo("America/Manaus")
PAINEL_RID = render.PAINEL_RID        # T-0050: quem vê o Painel Executivo e cada farol é `acesso.pode_ver` (perfil + exceções do admin)
FORM_MAX = 32 * 1024                               # §10.9.1: o Editar da Garantia leva 4 textos de até 600 caracteres
FECHAR_MAX = 256 * 1024
PODEM_PEDIR, SO_ADMIN = visitas.PODEM_PEDIR, visitas.SO_ADMIN      # uma constante só (visitas.py), a mesma da lateral
ISENTAS_FUSO = ("/saude", "/static", "/api/pacote", "/api/cobranca", "/api/edicoes", "/api/envios", "/api/visitas", "/api/robo", "/api/planner")   # saúde e robô seguem; as telas param


def hoje_local() -> date:
    return date.today()


def fuso_motivo() -> str | None:
    """ADR 0001 §4.1: com o fuso errado o dia útil e a projeção saem errados; telas 503."""
    tz = os.environ.get("TZ")
    if tz != config.TZ_ALVO:
        return f"TZ={tz or 'não definido'}; esperado {config.TZ_ALVO}"
    if hoje_local() != datetime.now(MANAUS).date():
        return "a data do servidor difere da data de Manaus"
    return None


class Redireciona(Exception):
    def __init__(self, para):
        self.para = para


def carimbo(ind, rid, ent=None, info=None):
    """Carimbo "gerado em" do farol: o da entrada no índice, com reserva no do lote. A página e a porta de leitura usam esta."""
    info = info or ind.indice()
    ent = ent or (ind.entrada(rid) if rid else None)
    return (ent or {}).get("gerado_em") or (info["gerado_em"] if info else None)


def resumo_pacote_saude(info: dict | None, agora_: datetime | None = None, limite_h: float = 24.0) -> dict:
    """1B-02: mantém o contrato de `pacote` em `/saude` e expõe indicadores aditivos de completude e defasagem."""
    esperados = acesso.rids_da_lista()
    presentes = set((info or {}).get("farois") or ())
    faltando = [r for r in esperados if r not in presentes]
    idade_h: float | None = None
    gerado_em = (info or {}).get("gerado_em")
    if gerado_em:
        try:
            dt = datetime.fromisoformat(gerado_em)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=MANAUS)
            ref = agora_ or datetime.now(MANAUS)
            if ref.tzinfo is None:
                ref = ref.replace(tzinfo=MANAUS)
            idade_h = round(max(0.0, (ref.astimezone(MANAUS) - dt.astimezone(MANAUS)).total_seconds() / 3600.0), 1)
        except (TypeError, ValueError):
            idade_h = None
    return {
        "formatos": pacotes.FORMATOS,
        "lote": info["lote"] if info else None,
        "farois": len(presentes),
        "origem": info["origem"] if info else None,
        "farois_esperados": len(esperados),
        "farois_faltando": faltando,
        "completo": bool(info) and not faltando,
        "idade_horas": idade_h,
        "defasado": idade_h is not None and idade_h > limite_h,
    }


def fmt_manaus(iso: str | None) -> str:
    try:
        d = datetime.fromisoformat(iso)
    except (TypeError, ValueError):
        return iso or ""
    if d.tzinfo is None:
        d = d.replace(tzinfo=MANAUS)
    return d.astimezone(MANAUS).strftime("%d/%m/%Y %H:%M")


def fmt_manaus_curto(iso: str | None) -> str:
    """"dd/mm hh:mm", a data da faixa no celular (contrato tela-bc3 §8)."""
    f = fmt_manaus(iso)
    return f[:5] + " " + f[-5:] if len(f) >= 16 else f


def hhmm(iso: str | None) -> str:
    """"hh:mm" se for de hoje (Manaus); senão "dd/mm hh:mm"."""
    f = fmt_manaus(iso)
    return f[-5:] if f[:10] == cobranca.agora().strftime("%d/%m/%Y") else fmt_manaus_curto(iso)


def montar_notificacoes(entradas: list | None, gerado_em: str | None = None) -> list[dict]:
    """T-0087: normaliza avisos informativos em notificações do sininho (sem PII, deduplicadas)."""
    quando = fmt_manaus(gerado_em) if gerado_em else ""
    itens: list[dict] = []
    vistos: set[tuple[str, str, str]] = set()
    for ent in entradas or []:
        if not ent:
            continue
        if isinstance(ent, dict):
            bruto = str(ent.get("titulo") or "").strip()
            texto = str(ent.get("texto") or "").strip()
            href_cru = str(ent.get("href") or "").strip()
            href = href_cru if (href_cru.startswith("/") and not href_cru.startswith("//")) else ""
            href_rot = str(ent.get("href_rot") or "").strip() if href else ""
            q = str(ent.get("quando") or quando).strip()
        else:
            bruto = str(ent).strip()
            texto = ""
            href = ""
            href_rot = ""
            q = quando
        if not bruto:
            continue
        titulo = bruto
        if not texto and bruto.endswith(". Veja no PC."):
            titulo = bruto[: -len(". Veja no PC.")].strip()
            texto = "Veja no PC."
        chave = (titulo, texto, href)
        if chave in vistos:
            continue
        vistos.add(chave)
        nid = hashlib.sha256(f"{titulo}|{texto}|{href}|{q}".encode("utf-8")).hexdigest()[:12]
        itens.append({
            "id": nid,
            "titulo": titulo,
            "texto": texto,
            "quando": q,
            "href": href,
            "href_rot": href_rot,
        })
    return itens


def criar_app() -> FastAPI:
    cfg = config.carregar()
    cfg.dados.mkdir(parents=True, exist_ok=True)
    usuarios = Usuarios(cfg)
    aviso_disco: list[str] = []
    try:
        pacotes.converter_legado(cfg.dados)    # T-0035: disco do formato 1 vira um lote, uma vez só
        pacotes.retencao(cfg.dados)
    except Exception as e:                     # arquivo antigo estragado não derruba a web
        log.error("pacote antigo não convertido: %s", type(e).__name__)
        aviso_disco.append("pacote antigo do disco não pôde ser convertido; aguardando a próxima rodada do PC")
    ind = pacotes.Indice(cfg.dados, cfg.cache_mb)
    modelos = Jinja2Templates(directory=str(AQUI / "templates"))
    modelos.env.autoescape = True
    modelos.env.filters["manaus"] = fmt_manaus
    modelos.env.filters["hhmm"] = hhmm
    modelos.env.globals["kpi_curto"] = tabelas.kpi_curto
    modelos.env.globals["selo_curto"] = tabelas.selo_curto
    modelos.env.globals["titulo_cel"] = tabelas.TITULO_CEL
    modelos.env.globals["analista"] = tabelas.RIDS_ANALISTA        # T-0036: faróis do Analista Comercial
    modelos.env.filters["dia_br"] = visitas.dia_br                 # T-0045: AAAAMMDD -> dd/mm
    modelos.env.filters["dia_hora"] = visitas.dia_hora             # T-0045: "27/11 06h06", o formato único da tela
    modelos.env.filters["fone"] = cobranca.fone_bonito
    modelos.env.filters["aba_curta"] = tabelas.aba_curta           # T-0033: nomes curtos nas abas (cabem a 1366)
    modelos.env.globals["dados_popup"] = tabelas.dados_do_popup
    modelos.env.filters["manaus_curto"] = fmt_manaus_curto
    modelos.env.globals["kpis_da_faixa"] = render.kpis_da_faixa    # RD-0065: a regra "comum na faixa, rico no corpo" é uma só
    modelos.env.globals["kpis_do_corpo"] = render.kpis_do_corpo
    modelos.env.globals["abas_no_celular"] = render.abas_no_celular   # RD-0065: a regra das 3 abas + "Mais" é uma só
    modelos.env.globals["livres"] = tabelas.FAROIS_LIVRES          # T-0024: faróis de abas livres (lote 2)
    modelos.env.globals["datas_proximas"] = render.datas_proximas  # T-0020: uma data só
    diario = cobranca.Diario(cfg.dados)
    diario.limpar()                                   # §10.6.5: também quando o app sobe
    fila_envios = edicoes.Fila(cfg.dados, "envios", "ENVIOS_WEB", "envio_parcial_meta")   # T-0038: pedidos de envio da parcial
    fila = edicoes.Fila(cfg.dados)                    # T-0021: edições da web, só acréscimo
    pedidos_rodada = dados_robo.PedidosRodada(cfg.dados)   # T-0043: pedido de rodada do robô pelo admin
    fila_loja_coleta = dados_robo.FilaLojaColeta(cfg.dados)   # T-0040: fila de troca de loja de coleta (só admin)
    vis = visitas.Visitas(cfg.dados, cfg.visitas_token, recados.Leitor(cfg.recados_token))   # T-0045: visitas da Máxima no Render (ADR 0004); T-0066: lê o recado de retomada
    try:
        vis.retencao()
    except Exception as e:                            # retenção atrasada não derruba a web
        log.error("retenção dos lotes de visitas: %s", type(e).__name__)

    app = FastAPI(title="BAP Central", docs_url=None, redoc_url=None, openapi_url=None)
    app.add_middleware(SessionMiddleware, secret_key=cfg.segredo, session_cookie="bap_sessao",
                       max_age=8 * 3600, same_site="lax", https_only=cfg.cookie_seguro)
    app.mount("/static", StaticFiles(directory=str(AQUI / "static")), name="static")

    @app.middleware("http")
    async def cabecalhos(request: Request, call_next):
        motivo = fuso_motivo()
        if motivo and not request.url.path.startswith(ISENTAS_FUSO):
            r = HTMLResponse(
                "<!doctype html><meta charset=utf-8><title>Indisponível</title>"
                "<h1>Indisponível</h1><p>Fuso do servidor fora do padrão "
                "(America/Manaus). Avise o administrador.</p>", status_code=503)
        else:
            r = await call_next(request)
        r.headers["X-Content-Type-Options"] = "nosniff"
        r.headers["X-Frame-Options"] = "DENY"
        r.headers["Referrer-Policy"] = "same-origin"
        r.headers["Cache-Control"] = "no-store"
        if request.url.path.startswith("/static/fontes/"):
            r.headers["Cache-Control"] = "public, max-age=31536000, immutable"      # a Inter hospedada (MC-0020) não muda
        r.headers["Content-Security-Policy"] = (
            "default-src 'self'; img-src 'self' blob:; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'")
        return r

    @app.exception_handler(Redireciona)
    async def _redir(request, exc):
        return RedirectResponse(exc.para, status_code=303)

    # ------------------------------------------------------------ helpers
    def csrf(request: Request) -> str:
        t = request.session.get("csrf")
        if not t:
            t = request.session["csrf"] = secrets.token_urlsafe(24)
        return t

    def usuario(request: Request, perfis=None, livre_troca=False) -> dict:
        u = usuarios.obter(request.session.get("u", ""))
        if not u or not u["ativo"] or request.session.get("s") != u["sessao"]:
            request.session.pop("u", None)
            raise Redireciona("/login")
        if u["trocar_senha"] and not livre_troca:
            raise Redireciona("/senha")
        if perfis and u["perfil"] not in perfis:
            raise PermissionError
        return u

    def exige(u: dict, rid: str) -> None:
        """RN-GER-018: a tela do farol é de quem `acesso.pode_ver` (perfil + exceções); fora = 403. Os cortes de dado seguem pelo perfil."""
        if not acesso.pode_ver(u, rid):
            raise PermissionError

    def exige_farol(u: dict, rid: str) -> None:
        """Rotas `/farol/{rid}`: além do `exige`, o rid precisa ser de um farol (o Painel tem a rota `/painel`): senão 403."""
        if rid not in render.FAROIS:
            raise PermissionError
        exige(u, rid)

    @app.exception_handler(PermissionError)
    async def _nega(request, exc):
        return pagina(request, "erro.html", status=403, u=None,
                      msg="Você não tem acesso a esta página.")

    def pagina(request, nome, status=200, u="auto", **ctx):
        if u == "auto":
            u = usuarios.obter(request.session.get("u", ""))
        info = ind.indice()
        # T-0035 (ADR 0003, §4.4): a faixa mostra a data do farol; passou de 26 h = selo "Desatualizado"
        no_painel = request.url.path == "/painel"
        rid_pg = ctx.get("rid") or (PAINEL_RID if no_painel else None)
        ent = ind.entrada(rid_pg) if rid_pg else None
        gerado_farol = carimbo(ind, rid_pg, ent, info)
        try:
            velho = bool(ent) and (cobranca.agora() - pacotes._como_manaus(gerado_farol)).total_seconds() > pacotes.HERDA_HORAS * 3600
        except (TypeError, ValueError):
            velho = False
        notifs_brutas = ctx.pop("notificacoes_brutas", None)
        if "notificacoes" not in ctx:
            ctx["notificacoes"] = montar_notificacoes(notifs_brutas, gerado_farol)
        ctx.update(usuario=u, csrf=csrf(request), versao=VERSAO, empresa=marca.EMPRESA, indisponivel=render.INDISPONIVEL,
                   gerado_em=gerado_farol, desatualizado=velho, sem_calculo=edicoes.SEM_CALCULO)
        # T-0034 (RD-0043): uma casca só (barra lateral + faixa) para toda tela com usuário; o item ativo é o farol
        # ou, no Painel Executivo, "painel". Sem usuário (login, acesso negado): a mesma casca, sem lateral.
        if u:
            no_pacote = (info or {}).get("farois") or {}
            # o item da lateral marcado: o farol, o painel ou, na conta, "usuarios", "dados_robo" e "senha" (contrato §3)
            ativo = ctx.get("rid") or {"/painel": "painel", "/usuarios": "usuarios", "/senha": "senha",
                                       "/dados-robo": "dados_robo",
                                       "/cadastros-analista": "cadastros_analista",
                                       "/planner": "planner",
                                       "/orcamento-2027": "orcamento_2027",
                                       "/visitas/atualizar": "visitas_atualizar"}.get(request.url.path)
            # o link "Atualizar" só para quem pode apertar (UX 8): calculado uma vez, para a lateral e para a tela
            pode_vis = u["perfil"] in PODEM_PEDIR and acesso.pode_ver(u, "vc_visitas")
            ctx["nav"] = render.menu_lateral(u["perfil"], no_pacote, ativo, painel=acesso.pode_ver(u, PAINEL_RID),
                                             admin=u["perfil"] == "admin", vistos=acesso.farois_do_usuario(u),
                                             atualizar_visitas=pode_vis)
            ctx["pode_visitas"] = pode_vis
            if u["trocar_senha"]:
                ctx["nav"] = []             # troca obrigatória: só a casca (marca e Sair), sem links que não levam a lugar nenhum
            ctx["trilha"] = render.trilha_da_pagina(ctx["nav"], request.url.path, rid=ctx.get("rid"),
                                                    titulo_atual=str(ctx.get("acao") or ""))
        else:
            ctx["trilha"] = []
        return modelos.TemplateResponse(request, nome, ctx, status_code=status)

    async def formulario(request: Request, max_bytes: int = FORM_MAX) -> dict:
        corpo = b""
        async for parte in request.stream():
            corpo += parte
            if len(corpo) > max_bytes:
                break
        multi = parse_qs(corpo[:max_bytes].decode("utf-8", "replace"), keep_blank_values=True)
        d = {k: v[0] for k, v in multi.items()}
        d["_multi"] = multi                          # T-0050: as caixas repetidas (`farol`)
        if not hmac.compare_digest(d.get("csrf", "").encode(), str(request.session.get("csrf", "x")).encode()):
            raise PermissionError
        return d

    # ------------------------------------------------------------ saúde
    @app.get("/saude")
    async def saude():
        info = ind.indice()
        tz = os.environ.get("TZ")
        motivo = fuso_motivo()
        mem = pacotes.memoria(ind)
        agora_m = datetime.now(MANAUS)
        extra = {"memoria_alerta": True} if (mem["pico_mb"] or 0) > 400 else {}
        return {"status": "ok", "versao": VERSAO, **extra,
                "pacote": resumo_pacote_saude(info, agora_m),
                "memoria": mem,
                **({"aviso_pacote": aviso_disco[0]} if aviso_disco else {}),
                "hora_manaus": agora_m.strftime("%Y-%m-%d %H:%M:%S"),
                "tz": tz, "tz_ok": motivo is None, "telas_bloqueadas": motivo is not None,
                "motivo": motivo, "visitas": vis.saude(),
                "ultimo_pacote": info["gerado_em"] if info else None}

    # ------------------------------------------------------------ login
    @app.get("/login", response_class=HTMLResponse)
    async def login_get(request: Request):
        return pagina(request, "login.html", erro=None)

    @app.post("/login")
    async def login_post(request: Request):
        try:
            f = await formulario(request)
        except PermissionError:
            return pagina(request, "login.html", status=400, erro="Sessão expirada. Tente de novo.")
        u, motivo = usuarios.autenticar(f.get("usuario", ""), f.get("senha", ""))
        if u:
            request.session.clear()
            request.session["u"] = u["login"]
            request.session["s"] = u["sessao"]
            csrf(request)
            cobranca.registrar_acesso(cfg.dados, u["login"], "-", "-", "login")
            return RedirectResponse("/", status_code=303)
        msg = ("Usuário ou senha inválidos, ou acesso bloqueado após %d tentativas erradas. "
               "Tente em 15 minutos ou peça ao administrador." % MAX_ERROS)
        return pagina(request, "login.html", status=401, erro=msg)

    @app.post("/sair")
    async def sair(request: Request):
        try:
            await formulario(request)
            login = request.session.get("u")
            if login:
                usuarios.encerrar_sessoes(login)      # cookie copiado deixa de valer
        except PermissionError:
            pass
        request.session.clear()
        return RedirectResponse("/login", status_code=303)

    @app.get("/senha", response_class=HTMLResponse)
    async def senha_get(request: Request):
        u = usuario(request, livre_troca=True)
        return pagina(request, "senha.html", erro=None, obrigatoria=u["trocar_senha"])

    @app.post("/senha")
    async def senha_post(request: Request):
        u = usuario(request, livre_troca=True)
        f = await formulario(request)
        erro = None
        ok, _ = usuarios.autenticar(u["login"], f.get("atual", ""))
        if not ok:
            erro = "Senha atual incorreta."
        elif f.get("nova") != f.get("confirma"):
            erro = "A confirmação não confere."
        elif f.get("nova") == f.get("atual"):
            erro = "A nova senha precisa ser diferente da atual."
        else:
            try:
                usuarios.trocar_senha(u["login"], f.get("nova", ""), exigir_troca=False)
            except Erro as e:
                erro = str(e)
        if erro:
            return pagina(request, "senha.html", status=400, erro=erro, obrigatoria=u["trocar_senha"])
        request.session["s"] = usuarios.obter(u["login"])["sessao"]   # esta sessão segue; as outras caem
        return RedirectResponse("/", status_code=303)

    # ------------------------------------------------------------ home e relatórios
    @app.get("/")
    async def home(request: Request):
        """T-0034: não há mais grade de quadrados. Cada perfil cai na tela dele (a lateral é o menu)."""
        u = usuario(request)
        vistos = acesso.farois_do_usuario(u)
        com_painel = acesso.pode_ver(u, PAINEL_RID)
        if u["perfil"] == "trade" and not vistos and not com_painel:
            # T-0036 (2 A, UX 9): até a T-0025-v2 o Trade Marketing não tem farol; casca BC3, uma frase neutra
            return pagina(request, "trade_inicio.html", bc3=True, sem_pacote_ok=True)
        destino = render.pagina_inicial(u["perfil"], vistos, com_painel, acesso.padrao_do_perfil(u["perfil"]))
        return RedirectResponse(destino, status_code=302)

    # T-0039 (contrato §10.14): supervisor e mês anterior fechado. A tela só ESCOLHE a visão pronta que o PC mandou
    # (`supervisores`, `por_supervisor`, `mes_anterior` em vc_painel); nada é recalculado aqui.
    SEM_DADO_SUPERVISOR = "Sem dados deste supervisor nesta aba."
    PAINEIS_SUP = pacotes.PAINEIS_SUPERVISOR                  # as 6 abas que seguem o supervisor: uma fonte só

    def uf_da_url(uf: str) -> str:
        """Estado da URL: só duas letras maiúsculas; o resto é ignorado (a tela e o Excel usam a mesma conferência)."""
        uf = (uf or "").upper()
        return uf if re.fullmatch(r"[A-Z]{2}", uf) else ""

    def rot_curto(r) -> str:
        """"NOV/2026" -> "Nov/26"; vazio se o rótulo não tem a forma do contrato."""
        r = str(r or "")
        return f"{r[:1]}{r[1:3].lower()}/{r[-2:]}" if len(r) == 8 and r[3] == "/" else ""

    def visao_painel(rel0, sup: str, mes: str, hist: dict | None = None):
        """O supervisor vem pelo ÍNDICE na lista `supervisores` (o nome não vai à URL: contrato §10.14.4). Só os 6 painéis de
        `PAINEIS_SUP` seguem o supervisor; as abas RRM e os painéis so_bap ficam da BAP inteira."""
        rel = rel0 if isinstance(rel0, dict) else {}
        ma = hist if isinstance(hist, dict) else (rel.get("mes_anterior") if isinstance(rel.get("mes_anterior"), dict) else None)
        fechado = bool(ma) and mes == "ant"                 # T-0069: `hist` = o corpo de um mês do histórico, no lugar do mes_anterior
        base = ma if fechado else rel
        sups = [str(x) for x in (base.get("supervisores") or [])]
        vis = base
        sup_nome, sup_i = "", ""
        if re.fullmatch(r"[0-9]{1,2}", sup) and int(sup) < len(sups) and isinstance((base.get("por_supervisor") or {}).get(sups[int(sup)]), dict):
            sup_i, sup_nome = str(int(sup)), sups[int(sup)]
            corpos = base["por_supervisor"][sup_nome].get("paineis") or {}
            ps = dict(base.get("paineis") or {})
            for k in PAINEIS_SUP:
                if k not in ps:
                    continue
                miolo = {x: y for x, y in ps[k].items() if x not in ("recortes", "kpis", "painel", "insights_painel")}
                if isinstance(corpos.get(k), dict):
                    ps[k] = {**miolo, **corpos[k]}
                else:                                    # sem corpo deste supervisor nesta aba
                    ps[k] = {**miolo, "kpis": [{"rotulo": q.get("rotulo", ""), "valor": "—", "cor": "neutro"}
                                               for q in ps[k].get("kpis") or []], "painel": {"blocos": []}, "avisos": [SEM_DADO_SUPERVISOR]}
            vis = {**base, "paineis": ps}
        quando_ma = fmt_manaus(ma.get("montado_em")) if ma and fechado and ma.get("montado_em") else ""      # "DD/MM/AAAA HH:MM"
        info = {"sups": sups, "sup": sup_nome, "sup_i": sup_i, "mes": "ant" if fechado else "", "fechado": fechado,
                "rotulo": str(rel.get("rotulo") or "Mês atual"), "rotulo_ant": str((ma or {}).get("rotulo") or ""),
                "montado_iso": (ma.get("montado_em") if ma and fechado else ""),
                "aviso_hora": (exportar.AVISO_MES_ANTERIOR_HORA.format(dia=quando_ma[:5], hora=quando_ma[-5:].replace(":", "h")) if quando_ma else ""),
                "avisos": [x for x in (base.get("avisos") or []) if isinstance(x, str)],
                "uf_pedido": "",
                "ano_mes": "-".join(f"{x:02d}" if i else str(x) for i, x in enumerate(
                    (base["ano"], base["mes"]) if fechado else (pacotes.mes_do_pacote(rel) or ("", ""))) if x != "")}
        return vis, info

    # T-0069 (contrato §10.14.8 a §10.14.12): o filtro de tempo. A URL leva só o período (nunca nome): `mes=ant` (mês anterior,
    # como na T-0039), `periodo=atual` (escolha explícita), `periodo=mes&m=AAAA-MM` e `periodo=intervalo&de=..&ate=..`.
    MESES_NOME = ("Janeiro", "Fevereiro", "Março", "Abril", "Maio", "Junho", "Julho", "Agosto", "Setembro", "Outubro",
                  "Novembro", "Dezembro")

    def pedido_de(request: Request) -> dict:
        qp = request.query_params
        return {k: (qp.get(k) or "")[:12] for k in ("mes", "periodo", "m", "mm", "aa", "de", "ate", "o", "orig_de", "orig_ate")}

    def periodo_painel(rel0, q: dict) -> dict:
        """Escolhe o corpo e o período da tela (a web não calcula: só escolhe a visão pronta ou soma a série do PC).
        Intervalo inválido conserva o período exibido e os campos preenchidos. Devolve também o seletor."""
        rel = rel0 if isinstance(rel0, dict) else {}
        tempo = rel.get("tempo") if isinstance(rel.get("tempo"), dict) else None
        ma = rel.get("mes_anterior") if isinstance(rel.get("mes_anterior"), dict) else None
        itens = [i for i in (rel.get("historico_meses") or []) if isinstance(i, dict)] if tempo else []
        meses_ok = [i for i in itens if (ind.entrada(i["rid"]) if i.get("rid") else ma)]
        pac = pacotes.mes_do_pacote(rel)
        p = {"modo": "atual", "pq": {}, "hist": None, "avisos": [], "sem_nota": "", "du": "", "ini": None, "fim": None, "serie": None,
             "tempo": tempo, "item": None}
        pedido = q["periodo"] or ("ant" if q["mes"] == "ant" else "")
        if pedido == "mes" and not q["m"] and q["aa"] and q["mm"].isascii() and q["mm"].isdigit():
            q["m"] = f"{q['aa']}-{int(q['mm']):02d}"
        if not pedido:
            if tempo and ma and tempo.get("primeira_nota_do_mes") is None:          # FT1: até a 1ª nota, abre no mês anterior
                pedido = "ant"
                p["sem_nota"] = True
            else:
                pedido = "atual"
        if pedido == "mes":
            achou = re.fullmatch(r"(\d{4})-(\d{2})", q["m"])
            it = next((i for i in meses_ok if achou and (str(i.get("ano")), f"{i.get('mes', 0):02d}") == achou.groups()), None)
            if it is None:
                p["avisos"].append(intervalo.AVISO_HISTORICO_INDISPONIVEL)
                pedido = "atual"
            elif it.get("rid") is None:
                pedido = "ant" if ma else "atual"
            else:
                corpo = ind.farol(it["rid"]) if ind.entrada(it["rid"]) else None
                if isinstance(corpo, dict):
                    p.update(modo="mes", hist=corpo, item=it, pq={"periodo": "mes", "m": q["m"]}, du=f"{it['du']} DU · mês fechado")
                else:
                    p["avisos"].append(intervalo.AVISO_HISTORICO_INDISPONIVEL)
                    pedido = "atual"
        if pedido == "intervalo":
            serie = ind.farol(pacotes.RID_SERIE) if tempo and ind.entrada(pacotes.RID_SERIE) else None
            ini, fim = intervalo.ler_data(q["de"]), intervalo.ler_data(q["ate"])
            if not isinstance(serie, dict):
                aviso = intervalo.AVISO_HISTORICO_INDISPONIVEL
            elif pac and (serie.get("ano"), serie.get("mes")) != pac:
                aviso = pacotes.AVISO_SERIE_RECUSADA
            else:
                aviso = intervalo.conferir_intervalo(ini, fim, tempo, serie)
                if not aviso:
                    try:
                        du = intervalo.du_intervalo(ini, fim, tempo["calendario"], "A")
                    except ValueError:                    # dia de mês sem calendário (§10.14.12)
                        aviso = intervalo.AVISO_HISTORICO_INDISPONIVEL
            if aviso:
                origem = q.get("o", "")
                anterior = {k: "" for k in q}
                anterior["periodo"] = "ant" if origem == "ant" else "atual"
                if origem.startswith("mes:"):
                    anterior.update(periodo="mes", m=origem[4:])
                elif origem == "intervalo":
                    anterior.update(periodo="intervalo", de=q.get("orig_de", ""), ate=q.get("orig_ate", ""))
                p = periodo_painel(rel, anterior)
                seletor = p["seletor"]
                if not (seletor["tem_tempo"] or seletor["tem_ant"]):
                    p["avisos"].insert(0, aviso)
                p["erro_intervalo"] = aviso
                seletor.update(de=q["de"], ate=q["ate"], reabrir=True, erro=aviso,
                               modo_form="intervalo" if seletor["tem_int"] else p["modo"],
                               de_texto=bool(q["de"] and (not ini or q["de"] != ini.isoformat())),
                               ate_texto=bool(q["ate"] and (not fim or q["ate"] != fim.isoformat())))
                return p
            p.update(modo="intervalo", serie=serie, ini=ini, fim=fim, du=f"{du} DU",
                     pq={"periodo": "intervalo", "de": ini.isoformat(), "ate": fim.isoformat()})
        if pedido == "ant" and ma and p["modo"] == "atual":
            m1 = next((i for i in itens if i.get("rid") is None), None)
            p.update(modo="ant", pq={"mes": "ant"}, du=(f"{m1['du']} DU · mês fechado" if m1 else ""))
        if p["modo"] == "atual":
            if q["periodo"] or q["mes"]:
                p["pq"] = {"periodo": "atual"}
            if tempo:
                p["du"] = f"{tempo['du']['passados_a']} de {tempo['du']['mes']} DU"
        # o seletor (a opção que falta dado fica desligada, com o aviso no title)
        corpo_f = p["hist"] if p["modo"] == "mes" else (ma if p["modo"] == "ant" else None)
        txt = {"atual": rot_curto(rel.get("rotulo")) or "Mês atual", "ant": rot_curto((ma or {}).get("rotulo")) or "Mês anterior",
               "mes": rot_curto((corpo_f or {}).get("rotulo")),
               "intervalo": (f"{p['ini'].strftime('%d/%m/%y')} a {p['fim'].strftime('%d/%m/%y')}" if p["ini"] else "")}[p["modo"]]
        hoje = date.fromisoformat(tempo["hoje"]) if tempo else None
        anos = sorted({i["ano"] for i in itens}, reverse=True)
        anos_por_mes = {m: [a for a in anos if any(i["ano"] == a and i["mes"] == m for i in meses_ok)]
                        for m in range(1, 13)}
        sel_m = (p["item"] or (meses_ok[0] if meses_ok else {}))
        p["seletor"] = {
            "modo_form": p["modo"], "txt": txt, "tem_tempo": bool(tempo), "atual_rot": rot_curto(rel.get("rotulo")) or "Mês atual",
            "ant_rot": rot_curto((ma or {}).get("rotulo")) or "Mês anterior", "tem_ant": bool(ma),
            "tem_mes": bool(meses_ok), "tem_int": bool(tempo and ind.entrada(pacotes.RID_SERIE)),
            "indisp": intervalo.AVISO_HISTORICO_INDISPONIVEL,
            "anos": [{"n": a, "disponivel": any(i["ano"] == a for i in meses_ok)} for a in anos],
            "meses": [{"n": i, "nome": nome, "anos": anos_por_mes[i]} for i, nome in enumerate(MESES_NOME, 1)],
            "mes_sel": sel_m.get("mes"), "ano_sel": sel_m.get("ano"),
            "de": (p["ini"] or (hoje.replace(day=1) if hoje else date.today())).isoformat(),
            "ate": (p["fim"] or hoje or date.today()).isoformat(),
            "max": hoje.isoformat() if hoje else "", "min": ((tempo or {}).get("intervalo") or {}).get("de", "")}
        return p

    def mapear_sup(rel0, p: dict, sup: str, origem: str) -> tuple[str, str]:
        """T-0069: o supervisor escolhido continua escolhido ao trocar de período. O índice `sup` é da lista do período de ORIGEM
        (`o` na URL: atual, ant ou mes:AAAA-MM); aqui ele vira o nome só na memória e volta como índice da lista do período novo.
        Nome nunca vai à URL. Sem o supervisor no período novo: "Todos" e o aviso de sempre."""
        if not origem or not re.fullmatch(r"[0-9]{1,2}", sup):
            return sup, ""
        rel = rel0 if isinstance(rel0, dict) else {}
        if origem.startswith("mes:"):
            it = next((i for i in (rel.get("historico_meses") or []) if isinstance(i, dict) and origem == f"mes:{i.get('ano')}-{i.get('mes', 0):02d}"), None)
            fonte = (ind.farol(it["rid"]) if it and it.get("rid") and ind.entrada(it["rid"]) else rel.get("mes_anterior")) if it else None
        else:
            fonte = rel.get("mes_anterior") if origem == "ant" else rel
        alvo = p["hist"] if p["modo"] == "mes" else (rel.get("mes_anterior") if p["modo"] == "ant" else rel)
        lista = [str(x) for x in ((fonte or {}).get("supervisores") or [])]
        if int(sup) >= len(lista):
            return "", ""
        nome = lista[int(sup)]
        destino = [str(x) for x in ((alvo or {}).get("supervisores") or [])]
        return (str(destino.index(nome)), "") if nome in destino else ("", SEM_DADO_SUPERVISOR)

    @app.get("/painel", response_class=HTMLResponse)
    async def painel(request: Request, aba: str = "resultado", uf: str = "", sup: str = ""):
        exige(usuario(request), PAINEL_RID)
        rel0 = ind.farol(PAINEL_RID)
        p = periodo_painel(rel0, pedido_de(request))
        sup, aviso_sup = mapear_sup(rel0, p, sup, (request.query_params.get("o") or "")[:12])
        if aviso_sup:
            p["avisos"].append(aviso_sup)
        rel, vi = visao_painel(rel0, sup, "ant" if p["modo"] in ("ant", "mes") else "", p["hist"])
        vi.update(sem_nota_txt=pacotes.AVISO_SEM_NOTA_NO_MES.format(mes_atual=p["seletor"]["atual_rot"]), origem=("ant" if p["modo"] == "ant" else f"mes:{p['pq']['m']}" if p["modo"] == "mes" else p["modo"]), pq=p["pq"], sel=p["seletor"], modo=p["modo"], sem_nota=bool(p["sem_nota"]), link_mes={}, so_rrm_txt=intervalo.AVISO_INTERVALO_SO_RRM)
        vi["avisos"] = [*p["avisos"], *vi["avisos"]]
        uf = "" if vi["sup"] else uf_da_url(uf)             # supervisor e estado são exclusivos: com supervisor, a tela e o Excel ignoram o estado

        def pg(so_bap=False, **kw):
            if vi["sup"]:                                    # supervisor e estado são exclusivos: com supervisor o estado SOME
                kw["filtros"] = None
                kw["uf"] = ""
                kw["ufs_off"] = []
            q0 = {"uf": kw.get("uf", ""), "sup": vi["sup_i"], **vi["pq"]}

            def purl(**o):
                q = {"aba": kw.get("aba", aba), **q0, **o}
                return "/painel?" + urlencode({k: v for k, v in q.items() if v})
            uf_ignorada = bool(uf and so_bap)
            opcoes_excel = {"aba": kw.get("aba", aba), **q0, "uf": uf if uf_ignorada else q0["uf"]}
            ex = urlencode({k: v for k, v in opcoes_excel.items() if v})
            kw["aviso_sup"] = exportar.AVISO_FILTRO_NAO_VALE if ((vi["sup"] and kw.get("aba", aba) not in PAINEIS_SUP) or uf_ignorada or (uf and kw.get("so_rrm") and kw.get("ufs_off"))) else ""
            if p["modo"] == "intervalo" and kw.get("so_rrm"):             # o link para o mês do fim do intervalo (§10.14.12)
                fim = p["fim"]
                pac = pacotes.mes_do_pacote(rel0 or {})
                vi["link_mes"] = ({"periodo": "atual", "de": "", "ate": ""} if pac == (fim.year, fim.month)
                                  else {"periodo": "mes", "m": f"{fim.year}-{fim.month:02d}", "de": "", "ate": ""})
            u_atual = usuario(request)
            tem_rh_painel = bool(
                u_atual["perfil"] in PERFIS_RH
                and (ind.anexo("vc_painel", (((ind.entrada("vc_painel") or {}).get("anexos") or {}).get("rh")) or "")
                     or ind.anexo("vc_meta", (((ind.entrada("vc_meta") or {}).get("anexos") or {}).get("rh")) or "")))
            avisos_painel: list = []
            if kw["aviso_sup"]:
                avisos_painel.append(kw["aviso_sup"])
            avisos_painel.extend(vi.get("avisos") or [])
            if vi.get("sem_nota"):
                avisos_painel.append({
                    "titulo": vi["sem_nota_txt"],
                    "href": purl(periodo="atual", mes=""),
                    "href_rot": f"Ver {vi['sel']['atual_rot']}",
                })
            tela_atual = kw.get("tela")
            tela_f_atual = kw.get("tela_f")
            if tela_atual and tela_atual.get("sem_nota") and vi.get("sel", {}).get("tem_ant"):
                avisos_painel.append({
                    "titulo": vi["sem_nota_txt"],
                    "href": purl(mes="ant", periodo=""),
                    "href_rot": f"Ver {vi['sel']['ant_rot']} (fechado)",
                })
            if tela_f_atual:
                avisos_painel.extend(tela_f_atual.get("avisos") or [])
            if tela_atual:
                avisos_painel.extend(tela_atual.get("avisos") or [])
            return pagina(request, "painel.html", vi=vi, purl=purl,
                          exportar_url="" if kw.get("so_rrm") else "/painel/exportar?" + ex,
                          exportar_rh_painel=tem_rh_painel,
                          notificacoes_brutas=avisos_painel, **kw)
        abas = render.localizar_abas(rel) if rel else []
        paineis = render.localizar_paineis(rel) if rel else []     # T-0022: as outras 9 abas do PC
        if not abas and not paineis:
            return pagina(request, "painel.html", abas=[], tela=None, tela_f=None, aba=aba, vi=vi,
                          notificacoes_brutas=vi.get("avisos") or [])
        du = p["du"] or render.du_do_painel(abas)           # U8: os dias úteis ficam na faixa de todas as abas
        nav = [{"chave": a["chave"], "curta": render.PAINEL_CURTO.get(a["chave"], a["titulo"]), "so_bap": False}
               for a in abas] + \
              [{"chave": q["chave"], "curta": render.PAINEL_CURTO.get(q["chave"], q["titulo"]), "so_bap": q["so_bap"]}
               for q in paineis]
        p_atual = next((q for q in paineis if q["chave"] == aba), None)
        if p_atual and p["modo"] == "intervalo":             # as 9 abas de painel são montadas por mês (§10.14.12)
            return pg(abas=nav, aba=p_atual["chave"], tela=None, tela_f=None, faixa_ks=[], uf="", du=du, filtros=None, so_rrm=True,
                      ufs_off=sorted({u for q in paineis for u in q["ufs"]}))
        if p_atual:
            dados = rel["paineis"][p_atual["chave"]]
            escolhido = uf if (not p_atual["so_bap"] and uf in p_atual["ufs"]) else ""
            tela_f = render.farol_para_tela(dados, escolhido or None, fechado=vi["fechado"])
            if p_atual["chave"] in render.PAINEIS_ROTULOS_TABELA:     # FT6 (RN-GER-021, 7a)
                render.rotular_tabelas(tela_f, p["modo"] == "atual", p_atual["chave"])
                render.cabecalho_ft6(tela_f, p_atual["chave"], p["modo"] == "atual")
            return pg(so_bap=p_atual["so_bap"], abas=nav, aba=p_atual["chave"], tela=None, tela_f=tela_f,
                      faixa_ks=render.faixa_painel(tela_f), uf=escolhido, du=du,
                      filtros=None if p_atual["so_bap"] else {"ufs": p_atual["ufs"]},
                      ufs_off=(p_atual["ufs"] or sorted({u for q in paineis for u in q["ufs"]})) if p_atual["so_bap"] else [])
        if not abas:
            tela_f = render.farol_para_tela(rel["paineis"][nav[0]["chave"]], None, fechado=vi["fechado"])
            return pg(abas=nav, aba=nav[0]["chave"], tela=None, tela_f=tela_f,
                      faixa_ks=render.faixa_painel(tela_f), filtros=None, uf="", du=du)
        atual = next((a for a in abas if a["chave"] == aba), abas[0])
        escolhido = render.escolher_uf(atual, uf or None)
        tela = render.aba_para_tela(atual, escolhido, fechado=vi["fechado"])
        if p["modo"] == "intervalo":                         # FT4: sem anel e sem %; o número é a soma da série do PC
            tela["cartoes"], fora = render.cartoes_intervalo(tela["brutos"], tela["visao"], p["serie"], p["tempo"],
                                                            p["ini"], p["fim"], escolhido)
            if fora:                                  # um aviso só, com os títulos dos cartões que saíram (contrato §10.7.6)
                vi["avisos"] = [*vi["avisos"], intervalo.aviso_sem_intervalo(fora)]
        elif any(isinstance(c.get("tempo"), dict) for c in tela["brutos"]):
            tela["como_ler"] = (tela["como_ler"] + " " + render.REGRA_COMPARATIVO).strip() if p["modo"] == "atual" else tela["como_ler"]
        tela["sem_nota"] = bool(p["modo"] == "atual" and p["tempo"] and p["tempo"].get("primeira_nota_do_mes") is None)
        todas = sorted({u for a in abas for u in render.filtros(a)["ufs"]})
        return pg(abas=nav, aba=atual["chave"], tela=tela, tela_f=None,
                  faixa_ks=[], sub_painel=tela["sub"], du=du,
                  filtros=render.filtros(atual), uf=escolhido or "",
                  ufs_off=[] if render.filtros(atual)["ufs"] else todas)      # as filiais ficam sempre à vista (desligadas na aba sem recorte)

    @app.get("/painel/exportar")
    async def painel_exportar(request: Request, aba: str = "resultado", uf: str = "", sup: str = ""):
        """T-0039 (§10.14.3) e T-0069 (§10.14.12): o Excel da ABA ATUAL no recorte em tela (mês, mês escolhido ou intervalo). O estado e
        o supervisor são conferidos como na tela; o nome do arquivo não leva nome de supervisor."""
        u = usuario(request)
        exige(u, PAINEL_RID)
        rel0 = ind.farol(PAINEL_RID)
        p = periodo_painel(rel0, pedido_de(request))
        if p.get("erro_intervalo"):
            return JSONResponse({"erro": p["erro_intervalo"]}, status_code=400)
        sup, _ = mapear_sup(rel0, p, sup, (request.query_params.get("o") or "")[:12])
        rel, vi = visao_painel(rel0, sup, "ant" if p["modo"] in ("ant", "mes") else "", p["hist"])
        if aba not in (rel.get("abas") or {}) and aba not in (rel.get("paineis") or {}):
            return JSONResponse({"erro": "aba inválida"}, status_code=400)
        uf = "" if vi["sup"] else uf_da_url(uf)
        vi["uf_pedido"] = uf                                  # o estado pedido (a aba só da BAP o ignora, com o aviso)
        a_rrm = next((a for a in render.localizar_abas(rel) if a["chave"] == aba), None)
        a_pn = next((q for q in render.localizar_paineis(rel) if q["chave"] == aba), None)
        if uf not in (render.filtros(a_rrm)["ufs"] if a_rrm else (a_pn["ufs"] if a_pn and not a_pn["so_bap"] else [])):
            uf = ""                                           # estado que a aba não tem: BAP inteira, como a tela
        if p["modo"] == "intervalo":
            if not a_rrm:                                     # as 9 abas de painel não têm intervalo
                return JSONResponse({"erro": "o intervalo só vale para as abas Resultado, Produtividade e Por DU"}, status_code=400)
            tabs = exportar.intervalo_para_xlsx(rel, a_rrm, p, uf, vi["sup"], gerado_em=fmt_manaus(ind.gerado_em(PAINEL_RID)))
            nome = (f"PAINEL_EXECUTIVO_{aba.upper()}_{p['ini'].isoformat()}_A_{p['fim'].isoformat()}"
                    + (f"_{uf}" if uf else "") + ".xlsx")
        else:
            tabs = exportar.painel_para_xlsx(rel, aba, vi, uf, gerado_em=fmt_manaus(vi["montado_iso"] or ind.gerado_em(PAINEL_RID)))
            so_bap = bool((rel.get("paineis") or {}).get(aba, {}).get("so_bap"))
            suf = "_SUPERVISOR" if (vi["sup"] and aba in PAINEIS_SUP) else (f"_{uf}" if (uf and not so_bap) else "")
            nome = f"PAINEL_EXECUTIVO_{aba.upper()}_{vi['ano_mes']}{suf}.xlsx"
        return baixar(exportar.xlsx(tabs), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", nome)

    @app.get("/painel/rh.xlsx")
    async def painel_rh_xlsx(request: Request):
        """T-0038 Etapa 2 (§10.15.6, RN-GER-001): Exportar para o RH pelo Painel Executivo, só admin e gerente."""
        u = usuario(request, PERFIS_RH)
        exige(u, PAINEL_RID)
        p = (ind.anexo("vc_painel", (((ind.entrada("vc_painel") or {}).get("anexos") or {}).get("rh")) or "")
             or ind.anexo("vc_meta", (((ind.entrada("vc_meta") or {}).get("anexos") or {}).get("rh")) or ""))
        if p is None:
            return JSONResponse({"erro": "arquivo indisponível"}, status_code=404)
        cobranca.registrar_acesso(cfg.dados, u["login"], "vc_painel", "rh", "baixar")
        return baixar(p.read_bytes(), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                      f"resultado_rh_executivo_{aaaamm()}_{datetime.now(MANAUS):%Y%m%d_%H%M}.xlsx")

    def rel_do(rid):
        rel = ind.farol(rid)
        return rel if isinstance(rel, dict) and rel.get("forma") == "farol" else None

    def consulta_de(request: Request) -> dict:
        c: dict = {}
        for k, v in request.query_params.multi_items():
            c.setdefault(k, []).append(v[:80])
        return c

    def urls_tabela(request: Request, rid: str, aba: str, tab: dict, sub, uf: str, fora: bool) -> dict:
        """T-0033: os endereços da tabela (ordenação, filtros, recorte) e o do "carregar mais" (500 em 500 linhas)."""
        base0 = f"/farol/{rid}?aba={aba}"
        base = base0 + (f"&sub={sub}" if sub is not None else "") + (f"&uf={uf}" if uf else "") + ("&fora=1" if fora else "")
        sem_rec = "".join(f"&{f['chave']}={quote(str(v))}" for f in tab["filtros"] for v in f["sel"])
        sem_rec += f"&busca={quote(tab['busca'])}" if tab["busca"] else ""
        fq = sem_rec + (f"&rec={tab['rec']}" if tab["rec"] is not None else "")
        mais = ""
        if tab["pag"] < tab["paginas"]:
            q = urlencode([(k, v) for k, v in request.query_params.multi_items() if k != "pag"])
            mais = f"/farol/{rid}/linhas?{q}&pag={tab['pag'] + 1}"
        return {"base0": base0, "base": base, "sem_rec": sem_rec, "fq": fq, "mais": mais}

    def farol_abas(request: Request, u: dict, rid: str, aba: str, uf: str, linhas: bool = False):
        """Pedidos, Entregas e Visita (§10.7): Resumo e abas de tabela. Perfil e aba conferidos aqui."""
        perfil = u["perfil"]
        rel = rel_do(rid)
        abas_rid = tabelas.abas_do_farol(rid, rel)
        if aba == "lista":
            # O menu privilegia a primeira tabela disponível para este perfil.
            disponiveis = {t["titulo"] for t in (rel or {}).get("tabelas") or []}
            aba = next((c for c, titulo in abas_rid if titulo in disponiveis
                        and tabelas.ve_aba(rid, c, perfil)), "resumo")
        if aba in [c for c, _ in abas_rid] and not tabelas.ve_aba(rid, aba, perfil):
            raise PermissionError                       # aba fora do perfil = 403 (diretor só vê o Resumo)
        if aba not in [c for c, _ in abas_rid]:
            if aba in [c for c, _ in cobranca.ABAS[1:]]:
                raise PermissionError                   # aba da Inadimplência pedida em outro farol
            aba = "resumo"
        cobranca.registrar_acesso(cfg.dados, u["login"], rid, aba, "ver")
        nome = render.FAROIS[rid][0]
        if not rel:
            return pagina(request, "farol.html", farol_nome=nome, rid=rid, tela=None, abas=[], aba="resumo")
        ufs = render.recortes_farol(rel)
        uf_ok = uf.upper()[:2] if uf.upper()[:2] in ufs else ""
        do_uf = ((rel["recortes"][uf_ok] or {}).get("tabelas") or []) if (rid == "vc_meta" and uf_ok) else []
        # T-0022: o PC monta as abas do Farol de Metas já com o filtro de estado; a que o estado não trouxe vai da BAP inteira, com aviso
        por_chave, sem_uf = {}, set()
        for c, tit in abas_rid:
            t_uf = next((t for t in do_uf if t.get("titulo") == tit), None)
            por_chave[c] = t_uf or next((t for t in rel.get("tabelas") or [] if t.get("titulo") == tit), None)
            if do_uf and t_uf is None:
                sem_uf.add(c)
        aviso_tabs_uf = f"Sem as tabelas de {uf_ok} neste pacote: abaixo, a BAP inteira." if aba in sem_uf else ""
        com_aba = [(c, tit) for c, tit in abas_rid if por_chave[c] and tabelas.ve_aba(rid, c, perfil)]
        # T-0024 (R1): rótulo curto na barra; o título do PC segue sendo a chave da tabela
        barra = [tabelas.RESUMO] + [(c, tabelas.rotulo_aba(rid, tit)) for c, tit in com_aba] if com_aba else []
        ctx = dict(farol_nome=nome, rid=rid, abas=barra, aba=aba, noindex=aba != "resumo", ufs_off=ufs,
                   # T-0032 (Alexandre, 26/11: "assim como tem no bap central do python"): o botão aparece sempre
                   # para quem pode; sem imagem no pacote, a página da parcial diz que ainda não chegou
                   parcial=tem_parcial(u, rid),
                   csvs=csvs_de(rel, rid, perfil) if aba in ("pedidos", "solicitacao") else [],
                   correcao=(rid == "an_divergencias" and perfil == "admin"
                             and bool(((ind.entrada(rid) or {}).get("anexos") or {}).get("correcao"))),
                   # T-0038 (decisão 4 A): a meta RH no site só no Exportar para o RH, admin e gerente
                   exportar_rh=(rid == "vc_meta" and perfil in PERFIS_RH
                                and bool(((ind.entrada(rid) or {}).get("anexos") or {}).get("rh"))),
                   # T-0025 Lote B (§10.9.5, ADR 0005): parâmetros das campanhas só para admin
                   parametros=(rid == "vc_champions" and perfil == "admin"
                               and isinstance(rel.get("parametros_edicao"), dict)),
                   **meta_ctx(request, rid, perfil))
        topo = render.farol_para_tela(rel, (uf[:4] if aba == "resumo" else uf_ok) or None, rid, perfil=perfil)   # uma vez só
        if aba == "resumo":
            return pagina(request, "farol.html", tela=topo, notificacoes_brutas=(topo.get("avisos") or []), **ctx)
        t = por_chave[aba]
        if not t:                                       # a aba ficou fora desta atualização do PC
            return pagina(request, "farol.html", tela=None, **ctx)
        # T-0025 (§10.9.4, RN-GER-015): corte único por perfil antes da grade, busca, ordenação, total e cartões
        t = tabelas.filtrar_tabela_restrita(rid, t, perfil)
        consulta = consulta_de(request)
        solicitacao = bool(t.get("subabas"))
        subnomes, sub, juntas, fora_ligado = [], None, [], False
        if solicitacao:                                 # Solicitação BAP: sem estado, sem cartões do Resumo (D5)
            ufs, uf_ok = [], ""
            topo = render.farol_para_tela(rel, None, rid, perfil=perfil)   # sem estado, os cartões de cima são os da BAP inteira (D5)
            try:
                sub = int(consulta.get("sub", ["0"])[0])
            except ValueError:
                sub = 0
            subnomes, tab = tabelas.subabas_para_tela(t, sub, consulta)
            sub = tab["sub"]
        else:
            fora_base = tabelas.linhas_fora_da_base(t) if rid == "pv_pedidos" else frozenset()
            mostrar_fora = consulta.get("fora") == ["1"]
            tab = tabelas.tabela_para_tela(t, consulta, uf=uf_ok or None,
                                           excluir=frozenset() if mostrar_fora else fora_base, rid=rid)
            tab["fora_base"] = {"qtd": len(fora_base), "mostrar": mostrar_fora} if fora_base else None
            fora_ligado = bool(fora_base and mostrar_fora)        # RN-GER-013: com os internos na tabela, os cartões não batem
            # T-0024 (R4): a dica da busca dos faróis do lote 2 (GRADE, contrato tela-bc3 §6.2)
            tabelas.aplicar_rotulos(tab, rid)                  # T-0036: sem unidade repetida no título da coluna
            tab["dica_busca"] = tabelas.dica_busca(rid, t["titulo"], len(t["linhas"]))
            sel = selecao(t, tab, consulta)              # um clique no pedido: as de baixo só com ele (PC)
            juntas = tabelas.juntas_para_tela(t, [sel] if sel is not None else tab["idxs"], uf_ok or None, rid=rid)
            volta = request.url.path + "?" + request.url.query
            sit = fila.situacao(rid)
            recebido = ind.recebido_em(rid)               # T-0035: o do farol, não o do lote
            tab["edicao"] = edicao_tela(rid, t["titulo"], t, tab["linhas"], u, volta, sit, recebido)
            tab["novo"] = novo_tela(rid, t["titulo"], t, u, volta, sit, recebido)
            if uf_ok and rid in SEM_ESTADO_AVISO and not t.get("uf_linhas"):
                aviso_tabs_uf = tabelas.AVISO_SEM_ESTADO       # P3 A: a tabela sem a filial da nota vai da BAP inteira, com aviso
            for j in juntas:
                jt = next((x["tabela"] for x in t.get("juntas") or [] if x["tabela"]["titulo"] == j["tabela"]), None)
                j["edicao"] = edicao_tela(rid, j["tabela"], jt, j["linhas"], u, volta, sit, recebido)
        # RD-0023 (decisão do gerente, 26/11): o aviso "Sem filtro por estado" do Visita é um só, na faixa (`_bc3_cab.html`)
        aviso_uf = aviso_tabs_uf
        # §10.7.2 (`kpis_padrao`), §10.7.6 e D5: os cartões da aba só valem no padrão; com filtro, recorte ou estado
        # eles saem e entra o AVISO_CARTOES. Os de cima (`topo["kpis"]`) seguem a RN-GER-006 e vêm prontos do núcleo.
        aviso_kpis = ""
        kpis_da_aba = False                             # A1 (revisão): só o `kpis_padrao` leva o cartão inteiro à faixa
        if rid in tabelas.FAROIS_LIVRES:                # T-0024: a mesma faixa (a do Resumo) em todas as abas do lote 2
            if tab["filtrado"] or uf_ok:                # filtro ou estado: os cartões da aba saem (§10.7.2)
                kpis, aviso_kpis = [], tabelas.AVISO_CARTOES
            else:
                kpis = topo["kpis"]
        elif t.get("kpis_padrao") is not None and not solicitacao:
            if tab["filtrado"] or fora_ligado or (uf_ok and rid != "vc_meta"):
                kpis, aviso_kpis = [], tabelas.AVISO_CARTOES
            else:
                kpis = render.kpis_para_tela(t["kpis_padrao"], restritas=tabelas.colunas_restritas(rid, t["titulo"], perfil))
                kpis_da_aba = True
        else:
            kpis = topo["kpis"]
        uf = uf_ok
        urls = urls_tabela(request, rid, aba, tab, sub, uf, fora_ligado)
        if linhas:                                      # "carregar mais": só as linhas da página pedida (mesmo corte de perfil)
            return pagina(request, "_linhas.html", tabela=tab, **urls, **ctx)
        cal_farol = None
        vis_cal = "cal"
        fq_sem_vis = urls.get("fq", "")
        if rid == "vc_planner" and t.get("titulo") == "Calendário":
            vis_cal = "lista" if consulta.get("vis") == ["lista"] else "cal"
            mes_q = (consulta.get("mes") or [""])[0]
            cad_pac = ind.farol(pacotes.RID_CADASTROS)
            est_web = planner_web.carregar_estado(cfg.dados, cad_pac if isinstance(cad_pac, dict) else None, rel)
            cal_farol = planner_web.montar_calendario_farol(
                t, tab.get("idxs"), cad_pac if isinstance(cad_pac, dict) else None, est_web, mes_pedido=mes_q,
            )
            fq_sem_vis = re.sub(r"&(?:vis|mes)=[^&]*", "", urls.get("fq", ""))
        return pagina(request, "farol.html", tela=None, tabela=tab, juntas=juntas, kpis=kpis, **urls,
                      faixa=True, ufs=ufs, uf=uf, subnomes=subnomes, sub=sub,
                      ed_enviada=edicoes.MSG_ENVIADA if consulta.get("ed") == ["1"] else "",
                      aviso_uf=aviso_uf, aviso_kpis=aviso_kpis, kpis_da_aba=kpis_da_aba, titulo_aba=t["titulo"],
                      cal_farol=cal_farol, vis_cal=vis_cal, fq_sem_vis=fq_sem_vis,
                      pode_planner_editar=(u["perfil"] in planner_web.PERFIS_EDICAO), **ctx)

    # ------------------------------------------------------------ T-0026: parcial em imagem e exportação
    QUANDOS = (("acum", "Acumulado"), ("d1", "D-1"), ("hoje", "Hoje"))
    QUANDOS_ENTREGAS = tuple(reversed(QUANDOS))     # T-0062: o PC abre a parcial de Entregas em "Hoje"
    PARCIAIS = ("pv_pedidos", "vc_visitas", "pl_entregas")

    def tem_parcial(u, rid):
        """RN-GER-018: a parcial é de quem vê a tela do farol; a de Entregas lista cliente: também só quem vê a tabela (perfil)."""
        return rid in PARCIAIS and acesso.pode_ver(u, rid) and (rid != "pl_entregas" or u["perfil"] in tabelas.VE_TABELAS[rid])

    def parciais_de(rid, u):
        """{quando: {"rotulo","png"}} do farol, só para quem pode ver (senão PermissionError)."""
        if not tem_parcial(u, rid):
            raise PermissionError
        return ind.parciais(rid)                        # T-0035: {quando: {"rotulo", "arquivo"}} do disco

    def csvs_de(rel, rid, perfil):
        """T-0021: CSVs para importar no Protheus, só em Pedidos e para quem vê as tabelas do farol (admin, gerente, pre_venda)."""
        if rid != "pv_pedidos" or perfil not in tabelas.VE_TABELAS[rid]:
            return []
        return sorted(ind.csvs(rid), key=lambda c: c["nome"], reverse=True)

    @app.get("/farol/pv_pedidos/csv/{nome}")
    async def csv_protheus(request: Request, nome: str):
        u = usuario(request)
        exige(u, "pv_pedidos")
        if u["perfil"] not in tabelas.VE_TABELAS["pv_pedidos"]:
            raise PermissionError
        c = next((x for x in csvs_de(rel_do("pv_pedidos") or {}, "pv_pedidos", u["perfil"]) if x["nome"] == nome), None)
        if c is None:
            return JSONResponse({"erro": "arquivo indisponível"}, status_code=404)
        cobranca.registrar_acesso(cfg.dados, u["login"], "pv_pedidos", "csv-protheus", "baixar")
        return baixar(c["conteudo"].encode("utf-8"), "text/csv; charset=utf-8", c["nome"])

    PERFIS_RH = ("admin", "gerente")

    def mes_do_farol() -> str:
        i = ind.indice() or {}
        return f"{i.get('ano')}-{int(i.get('mes') or 0):02d}"

    def pedido_pendente(mes: str):
        return next((r for r in fila_envios.itens() if r.get("mes") == mes and r.get("status") == "pendente"), None)

    def texto_envio(e: dict) -> str:
        """Estado do último envio vindo do pacote (anexo `envio_parcial`), só em números e datas."""
        u = (e or {}).get("ultimo")
        if not u:
            return ""
        def dh(s):
            try:
                d = datetime.fromisoformat(s)
                return d.strftime("%d/%m %Hh%M")
            except (TypeError, ValueError):
                return s
        rot = {"enviado": "", "parcial": " · envio parcial", "falha": " · falhou", "sem_outlook": " · Outlook indisponível",
               "em_andamento": " · em andamento"}
        if not u.get("feito_em"):
            return "envio em andamento"
        falhas = f" · {u['falhas']} falhas" if u["falhas"] else ""
        return (f"último envio {dh(u['feito_em'])} · {u['enviados']} enviados · {u['sem_email']} sem e-mail"
                f"{falhas}{rot.get(u['status'], '')}")

    def anexos_de(rid):
        return (ind.entrada(rid) or {}).get("anexos") or {}

    PERFIS_PDFS = {
        "vc_meta": PERFIS_RH,
        "pl_inadimplencia": cobranca.VE_TABELAS,
        "vc_planner": tabelas.VE_TABELAS["vc_planner"],
    }

    def pode_pdfs(rid: str, perfil: str) -> bool:
        return rid in PERFIS_PDFS and perfil in PERFIS_PDFS[rid]

    def meta_ctx(request, rid, perfil):
        """T-0038 (Etapas 1 e 2): rodapé de PDFs por pessoa (vc_meta, pl_inadimplencia, vc_planner)
        e envio parcial no Farol de Metas (o corte de perfil é no servidor)."""
        an = anexos_de(rid)
        pdfs = an.get("pdfs")
        if rid == "vc_meta":
            if perfil not in PERFIS_RH:
                return {}
            return dict(barra_meta=True, enviar_parcial="envio" in an, tem_pdfs=bool(pdfs),
                        envio_n=len((pdfs or {}).get("itens", [])), envio_rotulo=(pdfs or {}).get("rotulo", ""),
                        envio_pendente=bool(pedido_pendente(mes_do_farol())))
        if pode_pdfs(rid, perfil) and pdfs:
            return dict(tem_pdfs=True)
        return {}

    @app.post("/farol/vc_meta/envio")
    async def enviar_parcial(request: Request):
        """§10.15.2 e ADR 0007: tenta adaptador HTTP opcional se configurado por env var;
        sem configuração ou em falha HTTP/rede, grava na fila `/api/envios` do robô no PC.
        Pedido do mesmo mês ainda sem confirmação do robô = 409."""
        u = usuario(request, PERFIS_RH)
        exige(u, "vc_meta")
        await formulario(request)
        mes = mes_do_farol()
        an = anexos_de("vc_meta")
        if "envio" not in an:
            return JSONResponse({"erro": "sem envio_parcial no lote vigente"}, status_code=409)
        if pedido_pendente(mes):                      # já pedido: o navegador volta à página, que traz o aviso; o robô/JSON recebe 409
            if request.headers.get("accept", "").startswith("application/json"):
                return JSONResponse({"erro": "envio já pedido"}, status_code=409)
            ref = urlparse(request.headers.get("referer") or "")
            ok = ref.netloc in ("", request.url.netloc) and ref.path.startswith("/farol/vc_meta") and not ref.path.startswith("//")
            return RedirectResponse(ref.path if ok else "/farol/vc_meta", status_code=303)   # nunca para fora do site
        rotulo_env = ((an.get("pdfs") or {}).get("rotulo") or "")
        enviado_http = False
        if email_http.configurado():
            enviado_http, _det = await run_in_threadpool(
                email_http.enviar_pedido_http, mes, u["login"], rotulo_env)
        if enviado_http:
            cobranca.registrar_acesso(cfg.dados, u["login"], "vc_meta", "envio", "http")
            return RedirectResponse("/farol/vc_meta", status_code=303)
        fila_envios.registrar_item({"id": secrets.token_hex(8), "login": u["login"], "mes": mes,
                                    "quando": datetime.now(MANAUS).isoformat(timespec="seconds")})
        cobranca.registrar_acesso(cfg.dados, u["login"], "vc_meta", "envio", "pedir")
        return RedirectResponse("/farol/vc_meta", status_code=303)

    def pdfs_de(u, rid: str):
        if rid not in PERFIS_PDFS:
            return None
        if u["perfil"] not in PERFIS_PDFS[rid]:
            raise PermissionError
        exige(u, rid)
        return ind.pdfs(rid)

    def aaaamm() -> str:
        return mes_do_farol().replace("-", "")

    @app.get("/farol/{rid}/pdfs", response_class=HTMLResponse)
    async def pdfs_pagina(request: Request, rid: str):
        if rid not in PERFIS_PDFS:
            return JSONResponse({"erro": "arquivo indisponível"}, status_code=404)
        u = usuario(request, PERFIS_PDFS[rid])
        d = pdfs_de(u, rid)
        if not d:
            return JSONResponse({"erro": "arquivo indisponível"}, status_code=404)
        cobranca.registrar_acesso(cfg.dados, u["login"], rid, "pdfs", "ver")
        an = anexos_de(rid)
        pode_env = rid == "vc_meta" and u["perfil"] in PERFIS_RH and "envio" in an
        return pagina(request, "pdfs.html", farol_nome=render.FAROIS[rid][0], rid=rid,
                      itens=[{"id": i["id"], "rotulo": i["rotulo"], "kb": max(1, round(i["bytes"] / 1024))} for i in (d or {}).get("itens", [])],
                      rotulo=(d or {}).get("rotulo", ""),
                      envio_texto=texto_envio(an.get("envio")) if rid == "vc_meta" else "",
                      envio_pendente=bool(pedido_pendente(mes_do_farol())) if rid == "vc_meta" else False,
                      envio_n=len(d["itens"]), pode_enviar=pode_env)

    @app.get("/farol/{rid}/pdfs.zip")
    async def pdfs_zip(request: Request, rid: str):
        if rid not in PERFIS_PDFS:
            return JSONResponse({"erro": "arquivo indisponível"}, status_code=404)
        u = usuario(request, PERFIS_PDFS[rid])
        d = pdfs_de(u, rid)
        if not d:
            return JSONResponse({"erro": "arquivo indisponível"}, status_code=404)
        pref = {"vc_meta": "parcial", "pl_inadimplencia": "inadimplencia", "vc_planner": "rota"}[rid]
        b = io.BytesIO()
        with zipfile.ZipFile(b, "w", zipfile.ZIP_STORED) as z:
            for i in d["itens"]:
                z.writestr(f"{pref}_{aaaamm()}_{i['id']}.pdf", i["arquivo"].read_bytes())
        cobranca.registrar_acesso(cfg.dados, u["login"], rid, "pdfs", "zip")
        return baixar(b.getvalue(), "application/zip", f"{pref}s_{aaaamm()}_{datetime.now(MANAUS):%Y%m%d_%H%M}.zip")

    @app.get("/farol/{rid}/pdfs/{pid}.pdf")
    async def pdf_pessoa(request: Request, rid: str, pid: str):
        if rid not in PERFIS_PDFS:
            return JSONResponse({"erro": "arquivo indisponível"}, status_code=404)
        u = usuario(request, PERFIS_PDFS[rid])
        d = pdfs_de(u, rid)
        it = next((i for i in (d or {}).get("itens", []) if i["id"] == pid), None)
        if not it:
            return JSONResponse({"erro": "arquivo indisponível"}, status_code=404)
        pref = {"vc_meta": "parcial", "pl_inadimplencia": "inadimplencia", "vc_planner": "rota"}[rid]
        cobranca.registrar_acesso(cfg.dados, u["login"], rid, "pdfs", f"baixar {pid}")
        return baixar(it["arquivo"].read_bytes(), "application/pdf", f"{pref}_{aaaamm()}_{pid}.pdf")

    @app.get("/farol/vc_meta/rh.xlsx")
    async def rh_xlsx(request: Request):
        """T-0038 (RN-GER-001, decisão 4 A): o Exportar para o RH (leva a meta RH), só admin e gerente."""
        u = usuario(request, PERFIS_RH)
        exige(u, "vc_meta")
        p = ind.anexo("vc_meta", (((ind.entrada("vc_meta") or {}).get("anexos") or {}).get("rh")) or "")
        if p is None:
            return JSONResponse({"erro": "arquivo indisponível"}, status_code=404)
        cobranca.registrar_acesso(cfg.dados, u["login"], "vc_meta", "rh", "baixar")
        return baixar(p.read_bytes(), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                      f"resultado_rh_{aaaamm()}_{datetime.now(MANAUS):%Y%m%d_%H%M}.xlsx")

    @app.get("/farol/an_divergencias/correcao.xlsx")
    async def correcao_xlsx(request: Request):
        """T-0036 (contrato §10.11.4): o Excel de correção do A1_VEND, só para o admin; sem cliente (RN-GER-011)."""
        u = usuario(request, ("admin",))
        exige(u, "an_divergencias")
        c = ind.correcao("an_divergencias")
        if not c:
            return JSONResponse({"erro": "arquivo indisponível"}, status_code=404)
        cobranca.registrar_acesso(cfg.dados, u["login"], "an_divergencias", "correcao", "baixar")
        return baixar(exportar.xlsx_correcao(c),
                      "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                      f"correcao_divergencias_{datetime.now(MANAUS):%Y%m%d_%H%M}.xlsx")

    def baixar(dados: bytes, tipo: str, nome: str, anexo: bool = True):
        cab = {"Content-Disposition": f'{"attachment" if anexo else "inline"}; filename="{nome}"',
               "Cache-Control": "no-store", "X-Robots-Tag": "noindex"}
        return Response(dados, media_type=tipo, headers=cab)

    def nome_do(rid, q):
        return f"parcial_{rid.split('_', 1)[1]}_{q}_{datetime.now(MANAUS):%Y%m%d_%H%M}"

    @app.get("/farol/{rid}/parcial", response_class=HTMLResponse)
    async def parcial(request: Request, rid: str, q: str = ""):
        u = usuario(request)
        pars = parciais_de(rid, u)
        opcoes = [(k, nome) for k, nome in (QUANDOS_ENTREGAS if rid == "pl_entregas" else QUANDOS) if k in pars]
        if not opcoes:
            return pagina(request, "parcial.html", farol_nome=render.FAROIS[rid][0], rid=rid, opcoes=[], q="")
        q = q if q in pars else opcoes[0][0]
        cobranca.registrar_acesso(cfg.dados, u["login"], rid, "parcial-" + q, "ver")
        return pagina(request, "parcial.html", farol_nome=render.FAROIS[rid][0], rid=rid, opcoes=opcoes, q=q,
                      rotulo=pars[q].get("rotulo", ""), noindex=True, pdf_ok=True)

    @app.get("/farol/{rid}/parcial.png")
    async def parcial_png(request: Request, rid: str, q: str = "acum"):
        u = usuario(request)
        par = parciais_de(rid, u).get(q)
        raw = par["arquivo"].read_bytes() if isinstance(par, dict) else None
        if raw is None:
            return JSONResponse({"erro": "parcial indisponível"}, status_code=404)
        cobranca.registrar_acesso(cfg.dados, u["login"], rid, "parcial-" + q, "png")
        return baixar(raw, "image/png", nome_do(rid, q) + ".png", anexo=request.query_params.get("baixar") == "1")

    @app.get("/farol/{rid}/parcial.pdf")
    async def parcial_pdf(request: Request, rid: str, q: str = "acum"):
        u = usuario(request)
        par = parciais_de(rid, u).get(q)
        raw = par["arquivo"].read_bytes() if isinstance(par, dict) else None
        pdf = exportar.pdf_imagem(raw, f"{marca.EMPRESA} · {render.FAROIS[rid][0]} · {par.get('rotulo', '')}") if raw else None
        if pdf is None:
            return JSONResponse({"erro": "parcial indisponível"}, status_code=404)
        cobranca.registrar_acesso(cfg.dados, u["login"], rid, "parcial-" + q, "pdf")
        return baixar(pdf, "application/pdf", nome_do(rid, q) + ".pdf")

    def tabelas_para_exportar(request, u, rid, aba, todas, ocultas=False):
        """[(tabela plana)] do que a pessoa vê (o que a tela mostra, todas as páginas). PermissionError fora do perfil."""
        perfil, rel, consulta = u["perfil"], rel_do(rid), consulta_de(request)
        exige_farol(u, rid)
        if not rel:
            raise PermissionError
        abas = []                                          # (titulo no pacote, bruta, consulta)
        if rid in tabelas.RIDS:
            for c, tit in tabelas.abas_do_farol(rid, rel):
                if (todas or c == aba) and tabelas.ve_aba(rid, c, perfil):
                    t = next((x for x in rel.get("tabelas") or [] if x.get("titulo") == tit), None)
                    if t:
                        abas.append((c, t))
            ufs = render.recortes_farol(rel)
            uf = request.query_params.get("uf", "").upper()[:2]
            uf = uf if uf in ufs and not todas else ""
        elif rid == cobranca.RID and perfil in cobranca.VE_TABELAS:
            for c, tit in cobranca.ABA_TABELA.items():
                if todas or c == aba:
                    t = next((x for x in rel.get("tabelas") or [] if x.get("titulo") == tit), None)
                    if t:
                        abas.append((c, t))
            uf = ""
        if not abas:
            raise PermissionError
        saida = []
        for c, t in abas:
            t = tabelas.filtrar_tabela_restrita(rid, t, perfil)
            q = {} if todas else consulta
            if t.get("subabas"):                           # Solicitação BAP: a sub-aba escolhida (ou todas, no Excel completo)
                n = len(t["subabas"])
                try:
                    k0 = int(q.get("sub", ["0"])[0])
                except ValueError:
                    k0 = 0
                subs = range(n) if todas else [min(max(k0, 0), n - 1)]
                for k in subs:
                    _, tela = tabelas.subabas_para_tela(t, k, q, pagina_tam=10 ** 9)
                    saida.append(exportar.tabela_plana(tela, t["subabas"][k]))
                continue
            if rid == cobranca.RID:
                cols = cobranca.colunas_esperadas(t["titulo"], t["colunas"])
                tela = tabelas.tabela_para_tela(t, q, pagina_tam=10 ** 9, ordem_tela=cobranca.ordem_tela(t["titulo"], cols),
                                                centavos=True, total_sempre=True, vazios_no_fim=False, titulo=t["titulo"])
            else:
                tela = tabelas.tabela_para_tela(t, q, uf=uf or None, pagina_tam=10 ** 9)
            saida.append(exportar.tabela_plana(tela, t, centavos=rid == cobranca.RID, ocultas=ocultas and rid in PARCIAIS))
        return saida

    @app.get("/farol/{rid}/exportar")
    async def exportar_tabela(request: Request, rid: str, aba: str = "", formato: str = "xlsx", todas: str = ""):
        u = usuario(request)
        if formato not in ("xlsx", "pdf") or (formato == "pdf" and todas):
            return JSONResponse({"erro": "formato inválido"}, status_code=400)
        tabs = tabelas_para_exportar(request, u, rid, aba, bool(todas), ocultas=formato == "xlsx")
        cobranca.registrar_acesso(cfg.dados, u["login"], rid, aba or "todas", formato)
        nome = f"{rid}_{'todas' if todas else aba}_{datetime.now(MANAUS):%Y%m%d_%H%M}"
        if formato == "xlsx":
            return baixar(exportar.xlsx(tabs), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                          nome + ".xlsx")
        t = tabs[0]
        rod = f"{marca.EMPRESA} · {render.FAROIS[rid][0]} · {len(t['linhas'])} linhas · dados de {fmt_manaus(ind.gerado_em(rid))}"
        return baixar(exportar.pdf_tabela(t, rod), "application/pdf", nome + ".pdf")

    # ------------------------------------------------------------ T-0021: edição (admin e, nas Entregas, o pós-venda)
    def selecao(t, tab, consulta):
        """`sel` = linha (índice da tabela) escolhida com um clique; só nas tabelas com junta ligada."""
        liga = next((j["liga"][1] for j in t.get("juntas") or [] if j.get("liga")), None)
        if not liga:
            return None
        nomes = [c["nome"] for c in tab["cols"]]
        tab["sel_col"] = nomes.index(liga) if liga in nomes else None
        try:
            sel = int(consulta.get("sel", [""])[0])
        except ValueError:
            return None
        if sel not in set(tab["idxs"]):
            return None
        ci = [c["nome"] for c in t["colunas"]].index(liga)
        tab["sel"], tab["sel_rotulo"] = sel, str(t["linhas"][sel][ci] or "")
        return sel

    def edicao_tela(rid, titulo, t_pc, linhas, u, volta, sit, recebido):
        """Por linha da tela: botão de editar (quem edita o lugar, com chave) e a marca "Aguardando o PC"/"O PC recusou".
        Sem `edicao` no pacote, ou perfil sem edição e sem marca, a coluna não aparece."""
        ed = t_pc.get("edicao") if isinstance(t_pc, dict) else None
        if not isinstance(ed, dict):
            return None
        lugar = (rid, titulo)
        pode = edicoes.pode_editar(u["perfil"], lugar)
        algum = False
        for ln in linhas:
            ch = edicoes.chave_da_linha(ed, ln["k"])
            s = sit.get((titulo, ch)) if ch else None
            m = edicoes.marca(s, recebido)
            url = (f"/farol/{rid}/editar?" + urlencode({"tab": titulo, "chave": ch, "volta": volta})
                   if pode and ch else "")
            ln["ed"] = {"url": url, "marca": m, "dica": edicoes.dica(s, ed, m, pode, lugar), "sem_chave": pode and not ch,
                          "msg_sem_chave": edicoes.msg_sem_chave(rid, titulo)}
            algum = algum or bool(m)
        if not pode and not algum:
            return None
        return {"cab": ed.get("acao") or "Editar", "pode": pode}

    SEM_ESTADO_AVISO = ("pl_garantias", "pl_devolucoes", "pl_ncc")
    RESUMO_PELA_GRADE = SEM_ESTADO_AVISO + ("pl_entregas",)     # T-0054: "NF 900502 · CLIENTE ... · MA"

    def novo_tela(rid, titulo, t_pc, u, volta, sit, recebido):
        """O botão da linha nova (`novo`, §10.9.2): só o admin (RN-POS-011: o pós-venda edita a linha, não cria), só onde o pacote traz `edicao.novo`.
        O servidor decide; quem não é admin não recebe nem o botão nem a contagem."""
        ed = t_pc.get("edicao") if isinstance(t_pc, dict) else None
        nv = ed.get("novo") if isinstance(ed, dict) else None
        if not nv or not edicoes.pode_criar(u["perfil"], (rid, titulo)):
            return None
        n = edicoes.contagem_novas(sit, titulo, recebido)
        return {"rotulo": nv["rotulo"], "url": f"/farol/{rid}/editar?" + urlencode({"tab": titulo, "novo": "1", "volta": volta}),
                "pendentes": n["pendentes"], "recusadas": n["recusadas"],
                "marca": f"{n['pendentes']} · {edicoes.MSG_AGUARDA}" if n["pendentes"] else "",
                "erro": f"{n['recusadas']} · {edicoes.MSG_ERRO}" if n["recusadas"] else ""}

    def tabela_editavel(rid, titulo):
        """(tabela do pacote, chave da aba) do lugar editável; (None, "") se não houver."""
        rel = rel_do(rid)
        if not rel or (rid, titulo) not in edicoes.LUGARES:
            return None, ""
        chaves = dict((tit, c) for c, tit in tabelas.ABAS.get(rid, ()))
        for t in rel.get("tabelas") or []:
            if t.get("titulo") == titulo:
                return t, chaves.get(titulo, "")
            for j in t.get("juntas") or []:
                if (j.get("tabela") or {}).get("titulo") == titulo:
                    return j["tabela"], chaves.get(t.get("titulo"), "")
        return None, ""

    def volta_ok(rid, v) -> str:
        v = str(v or "").replace("&ed=1", "")
        if (v.startswith(f"/farol/{rid}?") and len(v) <= 800 and "//" not in v and "\\" not in v
                and not any(ch in v for ch in "\r\n<>\"'")):
            return v
        return f"/farol/{rid}"

    def resumo_da_linha(rid, titulo, cols, linha):
        """Qual linha se edita. Faróis do Pós-venda: a chave e o nome da GRADE, mais a UF ("NCC 901 · CLIENTE ... · PA");
        os outros: as 6 primeiras colunas, como na T-0021."""
        g = tabelas.GRADE.get((rid, titulo)) if rid in RESUMO_PELA_GRADE else None
        nomes = [str(c["nome"]).upper() for c in cols]
        if not g:
            valores = [render.fmt_celula(linha[i], c["tipo"]) for i, c in enumerate(cols)
                       if not c.get("oculta") and linha[i] not in (None, "")][:6]
            return list(dict.fromkeys(valores))
        saida = []
        for n, rot in ((g["chave"], True), (g["cel"][1], False), ("UF", False)):
            if n in nomes and not (n == "UF" and g["cel"][1] == "UF"):
                v = render.fmt_celula(linha[nomes.index(n)], cols[nomes.index(n)]["tipo"])
                v = tabelas.cod_e_nome(v)[1]
                if v:
                    saida.append(f"{n} {v}" if rot else v)
        return saida

    def form_ctx(rid, titulo, t, aba, k, sit_linha, volta, digitado=None, erro=""):
        """`digitado` (volta de um erro): o que a pessoa escreveu (`c_`) volta; só o campo recusado fica vazio e marcado."""
        ed = t["edicao"]
        digitado = digitado or {}
        cols, linha = t["colunas"], t["linhas"][k]
        nomes = [c["nome"] for c in cols]
        pend = (sit_linha or {}).get("valores") or {} if (sit_linha or {}).get("status") == "pendente" else {}
        campos = []
        for c in edicoes.campos_da_linha(ed, k):
            v = linha[nomes.index(c["coluna"])] if c.get("coluna") in nomes else None
            atual = edicoes.atual_txt(c, v)
            ops = list(c["opcoes_linha"])
            if atual and atual not in ops and c["tipo"] == "lista":
                ops = [atual] + ops                       # como o PC: o valor de hoje entra na lista
            ruim = bool(erro) and erro.startswith(c["rotulo"] + ":")
            if "c_" + c["campo"] in digitado:
                atual = "" if ruim else str(digitado["c_" + c["campo"]])[:edicoes.MAX_TEXTO_TETO]
                if atual and c["tipo"] == "lista" and atual not in ops:
                    ops = [atual] + ops
            campos.append(edicoes.campo_tela(c, atual, ops, sugestao=c.get("sugestao", ""), pendente=pend.get(c["campo"]),
                                             invalido=ruim))
        liga = next((j for j in t.get("juntas") or [] if j.get("liga")), None)
        ver = f"/farol/{rid}?aba={aba}&sel={k}" if liga and aba else ""      # "Ver pedido", como no PC
        return dict(farol_nome=render.FAROIS[rid][0], rid=rid, tab=titulo, chave=ed["chaves"][k],
                    acao=ed.get("acao") or "Editar", resumo=resumo_da_linha(rid, titulo, cols, linha), campos=campos,
                    volta=volta, ver_pedido=ver, sit=sit_linha, noindex=True)

    def novo_ctx(rid, titulo, t, aba, volta, valores=None):
        """O formulário da linha nova (§10.9.2): os campos sem `linhas`, cada um com o `padrao` dele. Sem linha de origem,
        não há resumo nem "Ver pedido". O ticket sugerido vem do pacote: a web não calcula número. Na volta de um erro,
        o que a pessoa digitou (`c_`) e o padrão que o formulário mostrou (`p_`) voltam como estavam."""
        ed = t["edicao"]
        valores = valores or {}
        obrig = edicoes.LUGARES_NOVO.get((rid, titulo), ())
        campos = [edicoes.campo_tela(c, str(valores.get("c_" + c["campo"], c["padrao_txt"])), list(c["opcoes_linha"]),
                                     padrao=c["padrao_txt"], mostrado=edicoes.mostrado(valores, c),
                                     obrigatorio=c["campo"] in obrig)
                  for c in edicoes.campos_novos(ed)]
        return dict(farol_nome=render.FAROIS[rid][0], rid=rid, tab=titulo, chave="", novo=True,
                    acao=ed["novo"]["rotulo"], resumo=[], campos=campos, volta=volta, ver_pedido="", sit=None,
                    noindex=True)

    def volta_ed(volta):
        return RedirectResponse(volta + ("&" if "?" in volta else "?") + "ed=1", status_code=303)

    @app.get("/farol/{rid}/editar", response_class=HTMLResponse)
    async def editar_get(request: Request, rid: str, tab: str = "", chave: str = "", volta: str = "", novo: str = ""):
        u = usuario(request)
        exige_farol(u, rid)
        if not edicoes.pode_editar(u["perfil"], (rid, tab[:80])):
            raise PermissionError                       # só quem a EDITA_LUGAR diz (RN-GER-012, RN-POS-011)
        volta = volta_ok(rid, volta)
        t, aba = tabela_editavel(rid, tab[:80])
        ed = (t or {}).get("edicao")
        if novo == "1":                                 # linha nova (§10.9.2): só o admin, só onde o pacote traz `edicao.novo`
            if not edicoes.pode_criar(u["perfil"], (rid, tab)):
                raise PermissionError
            if not (isinstance(ed, dict) and ed.get("novo")):
                return pagina(request, "erro.html", status=404, titulo_erro=edicoes.TITULO_SEM_NOVO, msg=edicoes.MSG_SEM_NOVO)
            return pagina(request, "editar.html", erro="", aviso="", **novo_ctx(rid, tab, t, aba, volta))
        k = edicoes.linha_da_chave(ed, chave[:80]) if isinstance(ed, dict) else None
        if k is None:
            return pagina(request, "erro.html", status=404,
                          titulo_erro="Linha não encontrada",
                          msg="Esta linha não está mais no pacote do PC. Volte ao farol e abra de novo.")
        sit = fila.situacao(rid).get((tab, chave))
        return pagina(request, "editar.html", erro="", aviso="",
                      **form_ctx(rid, tab, t, aba, k, sit, volta))

    @app.post("/farol/{rid}/editar")
    async def editar_post(request: Request, rid: str):
        u = usuario(request)
        exige_farol(u, rid)
        if u["perfil"] not in edicoes.perfis_do_rid(rid):
            raise PermissionError                       # 403 antes de ler o formulário
        f = await formulario(request)                   # CSRF errado = 403
        tab, chave = str(f.get("tab", ""))[:80], str(f.get("chave", ""))[:80]
        if not edicoes.pode_editar(u["perfil"], (rid, tab)):
            raise PermissionError                       # o lugar exato (RN-POS-011)
        volta = volta_ok(rid, f.get("volta"))
        t, aba = tabela_editavel(rid, tab)
        ed = (t or {}).get("edicao")
        if f.get("novo") == "1":
            return await editar_novo(request, u, rid, tab, t, aba, ed, f, volta)
        k = edicoes.linha_da_chave(ed, chave) if isinstance(ed, dict) else None
        if k is None:
            return pagina(request, "erro.html", status=409,
                          titulo_erro="Linha não encontrada",
                          msg="Esta linha não está mais no pacote do PC. Volte ao farol e abra de novo.")
        nomes = [c["nome"] for c in t["colunas"]]
        mudou, antes, erro = edicoes.valores_do_form(ed, k, t["linhas"][k], nomes, f)
        sit = fila.situacao(rid).get((tab, chave))
        if erro or not mudou:
            return pagina(request, "editar.html", status=400 if erro else 200, erro=erro,
                          aviso="" if erro else "Nada mudou.",
                          **form_ctx(rid, tab, t, aba, k, sit, volta, digitado=f if erro else None, erro=erro))
        try:
            fila.registrar(usuario=u["login"], rid=rid, tabela=tab, modulo=ed["modulo"], chave=chave,
                           valores=mudou, antes=antes, perfil=u["perfil"])
        except OSError:
            log.error("edição: falha ao gravar a fila")
            return pagina(request, "editar.html", status=503, erro=edicoes.MSG_FALHA_FILA,
                          aviso="", **form_ctx(rid, tab, t, aba, k, sit, volta, digitado=f))
        cobranca.registrar_acesso(cfg.dados, u["login"], rid, aba or "-", "editar")
        return volta_ed(volta)

    async def editar_novo(request, u, rid, tab, t, aba, ed, f, volta):
        """POST da linha nova (§10.9.2): só o admin; vai só o que difere do `padrao`, mais o ticket; chave NOVO-xxxxxxxx; `antes.ticket`."""
        if not edicoes.pode_criar(u["perfil"], (rid, tab)):
            raise PermissionError
        if not (isinstance(ed, dict) and ed.get("novo")):
            return pagina(request, "erro.html", status=409, titulo_erro=edicoes.TITULO_SEM_NOVO, msg=edicoes.MSG_SEM_NOVO)
        valores, antes, erro = edicoes.valores_do_novo(ed, f, edicoes.LUGARES_NOVO.get((rid, tab), ()))
        if erro:
            return pagina(request, "editar.html", status=400, erro=erro, aviso="",
                          **novo_ctx(rid, tab, t, aba, volta, f))
        try:
            fila.registrar(usuario=u["login"], rid=rid, tabela=tab, modulo=ed["modulo"], chave=edicoes.chave_nova(),
                           valores=valores, antes=antes, novo=True, perfil=u["perfil"])
        except OSError:
            log.error("edição: falha ao gravar a fila")
            return pagina(request, "editar.html", status=503, erro=edicoes.MSG_FALHA_FILA,
                          aviso="", **novo_ctx(rid, tab, t, aba, volta, f))
        cobranca.registrar_acesso(cfg.dados, u["login"], rid, aba or "-", "editar-novo")
        return volta_ed(volta)

    # ------------------------------------------------------------ T-0025 Lote B: parâmetros das campanhas (§10.9.5, ADR 0005)
    def _parametros_ctx(rel, secao_id: str, *, valor_json: str | None = None, msg: str = "", erro: str = ""):
        p = (rel or {}).get("parametros_edicao")
        if not isinstance(p, dict) or not p.get("secoes"):
            return None
        secoes = p["secoes"]
        sec = next((s for s in secoes if s.get("secao") == secao_id), secoes[0])
        sit = fila.situacao("vc_champions").get((edicoes.PARAMETROS_TABELA, sec["secao"]))
        if valor_json is None:
            valor_json = json.dumps(sec.get("valor"), ensure_ascii=False, indent=2)
        return dict(rid="vc_champions", farol_nome=render.FAROIS["vc_champions"][0],
                    p=p, secao=sec, valor_json=valor_json, sit_secao=sit, msg=msg, erro=erro, noindex=True)

    @app.get("/farol/vc_champions/parametros", response_class=HTMLResponse)
    async def parametros_get(request: Request, secao: str = "pontos"):
        u = usuario(request, ("admin",))
        exige_farol(u, "vc_champions")
        ctx = _parametros_ctx(rel_do("vc_champions"), secao)
        if not ctx:
            return pagina(request, "erro.html", status=404, titulo_erro="Parâmetros indisponíveis",
                          msg="O último pacote do PC não trouxe os parâmetros das campanhas.")
        cobranca.registrar_acesso(cfg.dados, u["login"], "vc_champions", "parametros", "ver")
        flash = request.session.pop("parametros_msg", None) or ""
        ctx["msg"] = flash
        return pagina(request, "parametros.html", **ctx)

    @app.post("/farol/vc_champions/parametros")
    async def parametros_post(request: Request):
        u = usuario(request, ("admin",))
        exige_farol(u, "vc_champions")
        f = await formulario(request, max_bytes=edicoes.PARAMETROS_MAX_CORPO)
        secao_id = str(f.get("secao") or "").strip()
        rel = rel_do("vc_champions")
        ctx = _parametros_ctx(rel, secao_id, valor_json=str(f.get("valor_json") or ""))
        if not ctx or ctx["secao"]["secao"] != secao_id:
            return pagina(request, "erro.html", status=400, titulo_erro="Seção inválida",
                          msg="Seção de parâmetros não encontrada no pacote vigente.")
        bruto = str(f.get("valor_json") or "")
        if len(bruto.encode("utf-8")) > edicoes.PARAMETROS_MAX_SECAO:
            ctx["erro"] = f"Seção excede o limite de {edicoes.PARAMETROS_MAX_SECAO // 1024} KB."
            return pagina(request, "parametros.html", status=400, **ctx)
        try:
            parsed = json.loads(bruto)
        except ValueError:
            ctx["erro"] = "JSON inválido: confira a sintaxe antes de salvar."
            return pagina(request, "parametros.html", status=400, **ctx)
        limpo, erro = edicoes.validar_secao_parametros(secao_id, parsed)
        if erro:
            ctx["erro"] = erro
            return pagina(request, "parametros.html", status=400, **ctx)
        valor_novo_txt = json.dumps(limpo, sort_keys=True, ensure_ascii=False)
        valor_ant_txt = json.dumps(ctx["secao"].get("valor"), sort_keys=True, ensure_ascii=False)
        if valor_novo_txt == valor_ant_txt:
            ctx["msg"] = "Nada mudou nesta seção."
            return pagina(request, "parametros.html", status=200, **ctx)
        try:
            fila.registrar(
                usuario=u["login"], rid="vc_champions", tabela=edicoes.PARAMETROS_TABELA,
                modulo="champions", chave=secao_id,
                valores={"valor": valor_novo_txt, "competencia": ctx["p"]["competencia"]},
                antes={"sha": ctx["secao"]["sha"], "valor": valor_ant_txt},
                perfil=u["perfil"],
            )
        except OSError:
            log.error("parametros: falha ao gravar a fila")
            ctx["erro"] = edicoes.MSG_FALHA_FILA
            return pagina(request, "parametros.html", status=503, **ctx)
        cobranca.registrar_acesso(cfg.dados, u["login"], "vc_champions", f"parametros-{secao_id}", "editar")
        request.session["parametros_msg"] = f"Seção '{ctx['secao']['rotulo']}' enviada: aguardando o robô gravar no PC."
        return RedirectResponse(f"/farol/vc_champions/parametros?secao={secao_id}", status_code=303)

    # ------------------------------------------------------------ T-0043 / T-0040: Página Dados e robô + Loja de coleta
    @app.get("/dados-robo", response_class=HTMLResponse)
    async def dados_robo_get(request: Request):
        u = usuario(request, dados_robo.PERFIS)
        cobranca.registrar_acesso(cfg.dados, u["login"], "dados_robo", "-", "ver")
        flash = request.session.pop("dados_robo_msg", None) or {}
        d = dados_robo.montar_tela(ind, vis, pedidos_rodada.atual(), VERSAO)
        eh_admin = u["perfil"] == "admin"
        return pagina(request, "dados_robo.html", d=d, admin=eh_admin,
                      lojas_coleta=dados_robo.LOJAS_COLETA if eh_admin else (),
                      loja_pendente=fila_loja_coleta.pendente() if eh_admin else None,
                      loja_hist=fila_loja_coleta.historico() if eh_admin else [],
                      msg=flash.get("msg", ""), erro=flash.get("erro", ""))

    @app.post("/dados-robo/pedir")
    async def dados_robo_pedir(request: Request):
        u = usuario(request, ("admin",))
        await formulario(request)
        _reg, criado = pedidos_rodada.pedir(u["login"])
        cobranca.registrar_acesso(cfg.dados, u["login"], "dados_robo", "pedir", "acao")
        request.session["dados_robo_msg"] = {
            "msg": "Rodada do robô solicitada: será atendida na próxima volta (até 30 min)." if criado
            else "Já existe um pedido de rodada pendente aguardando o robô."
        }
        return RedirectResponse("/dados-robo", status_code=303)

    @app.post("/dados-robo/loja-coleta")
    async def dados_robo_loja_coleta(request: Request):
        """T-0040 (§10.16): enfileira troca de loja de coleta (somente admin)."""
        u = usuario(request, ("admin",))
        form = await formulario(request)
        loja = str(form.get("loja") or "").strip()
        motivo = str(form.get("motivo") or "").strip()
        reg, erro_msg = fila_loja_coleta.pedir(u["login"], loja, motivo)
        if erro_msg:
            request.session["dados_robo_msg"] = {"erro": erro_msg}
            return RedirectResponse("/dados-robo", status_code=303)
        cobranca.registrar_acesso(cfg.dados, u["login"], "dados_robo", "loja_coleta", "pedir")
        request.session["dados_robo_msg"] = {
            "msg": f"Troca de loja de coleta para {reg['loja']} enviada: aguardando o robô no PC."
        }
        return RedirectResponse("/dados-robo", status_code=303)

    @app.get("/api/robo/pedido")
    async def api_robo_pedido(request: Request):
        negado = sem_token(request)
        if negado:
            return negado
        p = pedidos_rodada.atual()
        return {"pendente": bool(p and p.get("status") == "pendente"), "pedido": p if p and p.get("status") == "pendente" else None}

    @app.post("/api/robo/pedido/confirmar")
    async def api_robo_pedido_confirmar(request: Request):
        negado = sem_token(request)
        if negado:
            return negado
        try:
            corpo = json.loads((await request.body())[:4096])
            pid = corpo.get("id") if isinstance(corpo, dict) else ""
        except ValueError:
            return JSONResponse({"erro": "JSON inválido"}, status_code=400)
        return pedidos_rodada.confirmar(str(pid or ""))

    @app.get("/api/robo/loja-coleta")
    async def api_robo_loja_coleta(request: Request):
        negado = sem_token(request)
        if negado:
            return negado
        bruto = request.query_params.get("desde", "0")
        if not (bruto.isascii() and bruto.isdigit()) or len(bruto) > 15:
            return JSONResponse({"erro": "desde precisa ser inteiro >= 0"}, status_code=400)
        return fila_loja_coleta.ler(int(bruto))

    @app.post("/api/robo/loja-coleta/confirmar")
    async def api_robo_loja_coleta_confirmar(request: Request):
        negado = sem_token(request)
        if negado:
            return negado
        try:
            corpo = json.loads((await request.body())[:65536])
        except ValueError:
            return JSONResponse({"erro": "JSON inválido"}, status_code=400)
        if not isinstance(corpo, dict):
            return JSONResponse({"erro": "corpo precisa ser objeto JSON"}, status_code=400)
        try:
            return fila_loja_coleta.confirmar(corpo.get("epoca"), corpo.get("resultados"))
        except edicoes.ErroEdicao as e:
            return JSONResponse({"erro": e.msg}, status_code=e.status)

    # ------------------------------------------------------------ T-0041 / T-0089: Cadastros do Analista (somente leitura)
    @app.get("/cadastros-analista", response_class=HTMLResponse)
    async def cadastros_analista_get(request: Request, secao: str = ""):
        """T-0041 / T-0089 (§10.17): leitura das 6 seções de Cadastros do Analista (sem JSON cru)."""
        u = usuario(request, cadastros_analista.PERFIS)
        cobranca.registrar_acesso(cfg.dados, u["login"], "cadastros_analista", secao or "planner", "ver")
        pac = ind.farol(pacotes.RID_CADASTROS)
        d = cadastros_analista.montar_tela(pac if isinstance(pac, dict) else None, secao)
        resp = pagina(request, "cadastros_analista.html", d=d,
                      pode_planner=(u["perfil"] in planner_web.PERFIS_LEITURA), noindex=True)
        resp.headers["Cache-Control"] = "no-store"
        resp.headers["X-Robots-Tag"] = "noindex"
        return resp

    # ------------------------------------------------------------ T-0089 (Frente 2): BAP Planner Web editável + fila PC
    @app.get("/planner", response_class=HTMLResponse)
    async def planner_web_get(request: Request):
        """T-0089 (RN-ROT-005): versão web do BAP Planner (agenda por cidade, feriados, parâmetros, zonas e rotas fixas)."""
        u = usuario(request, planner_web.PERFIS_LEITURA)
        cobranca.registrar_acesso(cfg.dados, u["login"], "planner", "tela", "ver")
        cad_pac = ind.farol(pacotes.RID_CADASTROS)
        vc_pl = rel_do("vc_planner")
        est = planner_web.carregar_estado(
            cfg.dados,
            cad_pac if isinstance(cad_pac, dict) else None,
            vc_pl if isinstance(vc_pl, dict) else None,
        )
        pode_editar = u["perfil"] in planner_web.PERFIS_EDICAO
        meta = {"pode_editar": pode_editar, "csrf": csrf(request)}
        resp = pagina(
            request, "planner.html",
            pl=est,
            pode_editar=pode_editar,
            pl_json=planner_web.json_seguro_html(est),
            meta_json=planner_web.json_seguro_html(meta),
            noindex=True,
        )
        resp.headers["Cache-Control"] = "no-store"
        resp.headers["X-Robots-Tag"] = "noindex"
        return resp

    async def _ler_json_limitado(request: Request, limite: int) -> tuple[Any, JSONResponse | None]:
        cl = request.headers.get("content-length")
        if cl is not None and (not cl.isdigit() or int(cl) > limite):
            return None, JSONResponse({"ok": False, "erro": "Payload grande demais."}, status_code=413)
        partes, total = [], 0
        async for parte in request.stream():
            total += len(parte)
            if total > limite:
                return None, JSONResponse({"ok": False, "erro": "Payload grande demais."}, status_code=413)
            partes.append(parte)
        try:
            return json.loads(b"".join(partes)), None
        except (ValueError, RecursionError):
            return None, JSONResponse({"ok": False, "erro": "JSON inválido."}, status_code=400)

    @app.post("/planner/salvar")
    async def planner_web_salvar(request: Request):
        """T-0089: salva alterações do BAP Planner Web e enfileira envio seguro para o PC (0600)."""
        u = usuario(request, planner_web.PERFIS_EDICAO)
        tok = request.headers.get("X-CSRF-Token", "")
        if not tok or not secrets.compare_digest(csrf(request), tok):
            return JSONResponse({"ok": False, "erro": "Sessão expirada. Atualize a página."}, status_code=403)
        corpo, erro_resp = await _ler_json_limitado(request, 524_288)
        if erro_resp is not None:
            return erro_resp
        reg, erro_msg = planner_web.salvar_alteracao(cfg.dados, u["login"], corpo)
        if erro_msg or not reg:
            return JSONResponse({"ok": False, "erro": erro_msg or "Falha ao validar dados."}, status_code=400)
        cobranca.registrar_acesso(cfg.dados, u["login"], "planner", reg["id"], "salvar")
        return JSONResponse({"ok": True, "id": reg["id"], "criado_em": reg["criado_em"]})

    @app.get("/api/planner/pendentes")
    async def api_planner_pendentes(request: Request):
        """T-0089: fila de alterações do BAP Planner Web aguardando aplicação no PC (autenticação BAP_WEB_TOKEN)."""
        negado = sem_token(request)
        if negado:
            return negado
        itens = planner_web.listar_pendentes(cfg.dados)
        return {"pendentes": itens, "qtd": len(itens)}

    @app.post("/api/planner/confirmar")
    async def api_planner_confirmar(request: Request):
        """T-0089: confirma aplicação (ou erro) de revisão do BAP Planner Web no PC."""
        negado = sem_token(request)
        if negado:
            return negado
        corpo, erro_resp = await _ler_json_limitado(request, 16_384)
        if erro_resp is not None:
            return erro_resp
        if not isinstance(corpo, dict):
            return JSONResponse({"erro": "corpo precisa ser objeto JSON"}, status_code=400)
        res = planner_web.confirmar_pendente(
            cfg.dados,
            str(corpo.get("id") or ""),
            ok=bool(corpo.get("ok", True)),
            detalhe=str(corpo.get("detalhe") or ""),
        )
        return res

    # ------------------------------------------------------------ T-0073: Orçamento 2027 · BAP DISTRIBUIÇÃO (somente admin)
    def _dados_orcamento_2027() -> dict:
        travas = orcamento_2027.carregar_travas(cfg.dados)
        serie = ind.farol(pacotes.RID_SERIE)
        painel = ind.farol(PAINEL_RID)
        return orcamento_2027.montar_orcamento(
            travas,
            serie=serie if isinstance(serie, dict) else None,
            painel=painel if isinstance(painel, dict) else None,
        )

    @app.get("/orcamento-2027", response_class=HTMLResponse)
    async def orcamento_2027_get(request: Request):
        """T-0073 (RN-DIR-001): Orçamento 2027 · BAP DISTRIBUIÇÃO (menu Diretoria, restrita a admin)."""
        u = usuario(request, ("admin",))
        cobranca.registrar_acesso(cfg.dados, u["login"], "orcamento_2027", "-", "ver")
        flash = request.session.pop("orcamento_2027_msg", None) or {}
        d = _dados_orcamento_2027()
        resp = pagina(request, "orcamento_2027.html", d=d, noindex=True,
                      msg=flash.get("msg", ""), erro=flash.get("erro", ""))
        resp.headers["Cache-Control"] = "no-store"
        resp.headers["X-Robots-Tag"] = "noindex"
        return resp

    @app.post("/orcamento-2027/salvar")
    async def orcamento_2027_salvar(request: Request):
        """T-0073: salva travas da diretoria ou aplica cenário em `<BAP_WEB_DADOS>/orcamento_2027_diretoria.json`."""
        u = usuario(request, ("admin",))
        form = await formulario(request)
        acao = str(form.get("acao") or "salvar_travas").strip()
        atual = orcamento_2027.carregar_travas(cfg.dados)
        if acao in ("original_apr", "realocacao_recomendada", "simular_20p_16c"):
            novas = orcamento_2027.travas_padrao(acao)
            if atual.get("receita_liquida_alvo"):
                novas["receita_liquida_alvo"] = atual["receita_liquida_alvo"]
            msg_ok = f"Cenário aplicado: {orcamento_2027.CENARIO_ROTULO[acao]}."
        elif acao == "salvar_travas":
            novas = {
                "cenario": "personalizado",
                "headcount_equipe": form.get("headcount_equipe"),
                "frota_carros": form.get("frota_carros"),
                "custo_carro_mes": form.get("custo_carro_mes"),
                "verba_viagens_ano": form.get("verba_viagens_ano"),
                "verba_trade_mkt": form.get("verba_trade_mkt"),
                "receita_liquida_alvo": form.get("receita_liquida_alvo") or 0,
                "observacao_pauta": form.get("observacao_pauta") or "",
                "trava_teto_apr": form.get("trava_teto_apr") == "1",
            }
            msg_ok = "Travas de execução salvas."
        else:
            request.session["orcamento_2027_msg"] = {"erro": "Ação inválida."}
            return RedirectResponse("/orcamento-2027", status_code=303)
        erro_tr = orcamento_2027.validar_travas(novas)
        if erro_tr:
            request.session["orcamento_2027_msg"] = {"erro": erro_tr}
            return RedirectResponse("/orcamento-2027", status_code=303)
        try:
            orcamento_2027.salvar_travas(cfg.dados, novas, login=u["login"])
        except OSError:
            log.error("orcamento_2027: falha ao gravar travas")
            request.session["orcamento_2027_msg"] = {"erro": "Não foi possível gravar as travas agora."}
            return RedirectResponse("/orcamento-2027", status_code=303)
        cobranca.registrar_acesso(cfg.dados, u["login"], "orcamento_2027", acao, "salvar")
        request.session["orcamento_2027_msg"] = {"msg": msg_ok}
        return RedirectResponse("/orcamento-2027", status_code=303)

    @app.get("/orcamento-2027/csv")
    async def orcamento_2027_csv(request: Request):
        """T-0073: exporta a matriz contábil completa do Orçamento 2027 em CSV UTF-8 (`;`), restrito a admin."""
        u = usuario(request, ("admin",))
        cobranca.registrar_acesso(cfg.dados, u["login"], "orcamento_2027", "csv", "baixar")
        d = _dados_orcamento_2027()
        return baixar(orcamento_2027.gerar_csv(d), "text/csv; charset=utf-8",
                      "orcamento_2027_bap_distribuicao.csv")

    @app.get("/farol/{rid}/linhas", response_class=HTMLResponse)
    @app.get("/farol/{rid}", response_class=HTMLResponse)
    async def farol(request: Request, rid: str, uf: str = "", aba: str = "resumo"):
        linhas = request.url.path.endswith("/linhas")   # T-0033: a mesma regra de perfil, só as linhas
        u = usuario(request)
        exige_farol(u, rid)                             # perfil + exceções do admin conferidos no servidor (RN-GER-018)
        perfil = u["perfil"]
        if rid in tabelas.RIDS:
            return farol_abas(request, u, rid, aba, uf, linhas=linhas)
        if aba == "lista" and rid == cobranca.RID and perfil in cobranca.VE_TABELAS:
            rel_menu = rel_do(rid) or {}
            disponiveis = {t["titulo"] for t in rel_menu.get("tabelas") or []}
            aba = next((c for c, t in cobranca.ABA_TABELA.items()
                        if t in disponiveis and "cobranca" in rel_menu), "resumo")
        chaves = [c for c, _ in cobranca.ABAS]
        if aba in chaves[1:]:                           # aba de tabela ou de fila: 403 fora do perfil
            if (rid != cobranca.RID or (aba in cobranca.ABA_TABELA and perfil not in cobranca.VE_TABELAS)
                    or (aba == "cobrar" and perfil not in cobranca.COBRA)):
                raise PermissionError
        else:
            aba = "resumo"
        cobranca.registrar_acesso(cfg.dados, u["login"], rid, aba, "ver")
        nome = render.FAROIS[rid][0]
        rel = rel_do(rid)
        if not rel:
            return pagina(request, "farol.html", farol_nome=nome, rid=rid, tela=None, abas=[], aba="resumo")
        abas = []
        if rid == cobranca.RID and "tabelas" in rel and "cobranca" in rel:
            tem = {t["titulo"] for t in rel["tabelas"]}              # T-0026: robô antigo não manda as 5 de resumo
            abas = [(c, n) for c, n in cobranca.ABAS
                    if c == "resumo" or (c in cobranca.ABA_TABELA and perfil in cobranca.VE_TABELAS
                                         and cobranca.ABA_TABELA[c] in tem)
                    or (c == "cobrar" and perfil in cobranca.COBRA)]
        ctx = dict(farol_nome=nome, rid=rid, abas=abas if len(abas) > 1 else [], aba=aba, noindex=aba != "resumo",
               ufs_off=render.recortes_farol(rel), **meta_ctx(request, rid, perfil))
        if aba == "resumo":
            tela_resumo = render.farol_para_tela(rel, uf[:4] or None, rid)
            return pagina(request, "farol.html", tela=tela_resumo,
                          notificacoes_brutas=(tela_resumo.get("avisos") or []), **ctx)
        if "tabelas" not in rel:                        # robô antigo: sem as abas novas
            return pagina(request, "farol.html", tela=None, **ctx)
        if aba in cobranca.ABA_TABELA:
            titulo = cobranca.ABA_TABELA[aba]
            t = next((x for x in rel["tabelas"] if x["titulo"] == titulo), None)
            if t is None:                               # aba de resumo que o robô ainda não manda
                return pagina(request, "farol.html", tela=None, **ctx)
            tab = cobranca.tabela_para_tela(t, titulo, consulta_de(request))
            urls = urls_tabela(request, rid, aba, tab, None, "", False)
            if linhas:
                return pagina(request, "_linhas.html", tabela=tab, **urls, **ctx)
            return pagina(request, "farol.html", tela=None, kpis=render.farol_para_tela(rel, None, rid)["kpis"],
                          tabela=tab, **urls, **ctx)
        cob = rel["cobranca"]
        extras = diario.pendentes(cob["web_epoca"], cob["web_ate_seq"])
        hoje = cobranca.agora().date()
        pendentes, tratados = [], []
        for it in cob["fila"]:
            sit = cobranca.situacao(cobranca.ultimo_efetivo(it, extras), cob["dias_recente"], hoje)
            link = f"https://wa.me/{it['whatsapp']}?text={quote(it['mensagem'])}" if it["whatsapp"] else ""
            c = {**it, "situacao": sit, "link": link, "aviso": cobranca.aviso_curto(it["aviso"])}
            (tratados if sit.endswith("HOJE") else pendentes).append(c)   # já tratados hoje vão ao fim
        try:
            pag = max(1, int(request.query_params.get("pag", "1")))
        except ValueError:
            pag = 1
        paginas = max(1, -(-len(pendentes) // cobranca.FILA_POR_PAGINA))
        pag = min(pag, paginas)
        ini = (pag - 1) * cobranca.FILA_POR_PAGINA
        return pagina(request, "farol.html", tela=None, kpis=render.farol_para_tela(rel, None, rid)["kpis"],
                      fila=pendentes[ini:ini + cobranca.FILA_POR_PAGINA],
                      tratados=tratados if pag == paginas else [], n_fila=len(pendentes), n_tratados=len(tratados),
                      pag=pag, paginas=paginas, pc_ate=cob["gerado_em"], pacote_sha=ind.sha(cobranca.RID), **ctx)

    @app.post("/farol/pl_inadimplencia/cobranca")
    async def cobrar(request: Request):
        u = usuario(request, cobranca.COBRA)
        exige(u, cobranca.RID)
        f = await formulario(request)
        # §10.6.4: o item sai do pacote da página (se ainda entre os 7); senão do vigente; senão 404
        def acha(rel):
            cob = rel.get("cobranca") if isinstance(rel, dict) else None
            return next((i for i in (cob or {}).get("fila", []) if i["cod"] == f.get("cliente")), None)
        sha_pag = f.get("pacote_sha", "")
        item, sha_item = None, ""
        if sha_pag and sha_pag != ind.sha(cobranca.RID):
            item = acha(pacotes.por_sha(cfg.dados, cobranca.RID, sha_pag))
            sha_item = sha_pag
        if not item:
            item, sha_item = acha(ind.farol(cobranca.RID)), ind.sha(cobranca.RID)
        if not item:
            return JSONResponse({"ok": False, "erro": "abra o farol de novo"}, status_code=404)
        acao = f.get("acao")
        if acao not in cobranca.ACOES:
            return JSONResponse({"ok": False, "erro": "ação inválida"}, status_code=400)
        fone = item["whatsapp"]
        if acao == "ENVIADO":
            digitado = (f.get("telefone") or "").strip()
            fone = cobranca.celular(digitado) if digitado else item["whatsapp"]
            if not fone:
                return JSONResponse({"ok": False, "erro": "telefone inválido ou ausente"}, status_code=400)
        try:
            reg, repetido = diario.registrar(
                usuario=u["login"], cliente=item["cod"], acao=acao, telefone=fone,
                em_atraso=item["em_atraso"], titulos=len(item["titulos"]), pacote_sha=sha_item)
        except OSError:                                  # disco cheio ou indisponível: nada foi registrado
            log.error("cobrança: falha ao gravar o diário")
            return JSONResponse({"ok": False, "erro": "Não foi possível gravar agora."}, status_code=503)
        cobranca.registrar_acesso(cfg.dados, u["login"], cobranca.RID, "cobrar", acao)
        sit = "ENVIADO HOJE" if reg["acao"] == "ENVIADO" else "PULADO HOJE"
        return {"ok": True, "seq": reg["seq"], "id": reg["id"], "situacao": sit, "repetido": repetido}

    # ------------------------------------------------------------ usuários (admin)
    def linhas_usuarios(reabrir: str = "", marcados=None, reabrir_aba: str = "farois") -> list[dict]:
        """A lista da tela Usuários, com o acesso de cada um (marcados, partes, selos, última mudança, bloqueio)."""
        agora = time.time()
        saida = []
        for x in usuarios.listar():
            marc = set(marcados) if (marcados is not None and x["login"] == reabrir) else acesso.visiveis(x["perfil"], x["acesso"])
            tirados, liberados = acesso.contagem(x)
            alt = usuarios.ultima_mudanca(x["login"])
            alt_fmt = fmt_manaus(alt["quando"]) if alt and alt.get("quando") else ""
            aberto = x["login"] == reabrir
            saida.append({**x, "partes": acesso.partes(x["perfil"], marc), "tirados": tirados, "liberados": liberados,
                          "bloqueado": esta_bloqueado(x, agora),
                          "alterado": alt, "alterado_data": alt_fmt[:10] if len(alt_fmt) >= 10 else "—",
                          "aberto": aberto, "aba_aberta": reabrir_aba if aberto else "dados"})
        return saida

    def tela_usuarios(request, status=200, msg="", erro="", reabrir="", marcados=None, novo_aberto=False, reabrir_aba="farois"):
        return pagina(request, "usuarios.html", status=status, lista=linhas_usuarios(reabrir, marcados, reabrir_aba), perfis=PERFIS,
                      novo_partes={**{p: acesso.partes(p, acesso.padrao_do_perfil(p)) for p in PERFIS},
                                   "__generico__": acesso.partes("", set())},
                      novo_aberto=novo_aberto, msg=msg, erro=erro)

    def resumo_mudancas(alvo, mud) -> str:
        lib = [acesso.nome_do(r) for r, sinal, _ in mud if sinal == "+"]
        tir = [acesso.nome_do(r) for r, sinal, _ in mud if sinal == "-"]
        txt = f"Acesso de {alvo} salvo."
        if lib:
            txt += f" Liberado: {', '.join(lib)}."
        if tir:
            txt += f" Tirado: {', '.join(tir)}."
        return txt

    @app.get("/usuarios", response_class=HTMLResponse)
    async def usuarios_get(request: Request):
        usuario(request, ("admin",))
        return tela_usuarios(request)

    @app.post("/usuarios")
    async def usuarios_post(request: Request):
        eu = usuario(request, ("admin",))
        f = await formulario(request)
        acao, alvo = f.get("acao"), (f.get("login") or "").strip().lower()
        marcados = set(f["_multi"].get("farol", []))
        reabrir, reabrir_aba, msg = "", "farois", "Feito."
        try:
            if acao == "criar":
                perfil = f.get("perfil", "")
                if "confirma" in f and f.get("confirma", "") != f.get("senha", ""):
                    raise Erro("A confirmação não confere.")
                if f.get("lista") != "1":               # sem JS: as caixas são só as liberadas; o perfil entra sempre
                    marcados |= acesso.padrao_do_perfil(perfil)
                usuarios.criar(alvo, f.get("senha", ""), perfil,
                               marcados=marcados if (marcados or f.get("lista") == "1") else None,
                               quem=eu["login"], nome=f.get("nome", ""))
            elif acao == "editar":
                reabrir, reabrir_aba = alvo, "dados"
                perfil = f.get("perfil") if "perfil" in f else None
                nome = f.get("nome") if "nome" in f else None
                if perfil is not None and alvo == request.session.get("u") and perfil != "admin":
                    raise Erro("Você não pode tirar o seu próprio perfil de admin.")
                mudou = usuarios.editar(alvo, nome=nome, perfil=perfil, quem=eu["login"])
                if alvo == request.session.get("u"):
                    request.session["s"] = usuarios.obter(alvo)["sessao"]
                msg = f"Dados de {alvo} salvos." if mudou else "Nenhuma alteração nos dados."
                reabrir = ""
            elif acao == "acesso":
                reabrir, reabrir_aba = alvo, "farois"
                if f.get("lista") != "1":
                    raise Erro(MSG_LISTA_MUDOU)
                msg = resumo_mudancas(alvo, usuarios.definir_acesso(alvo, marcados, eu["login"]))
                reabrir = ""
            elif acao == "desbloquear":
                usuarios.desbloquear(alvo)
                msg = f"{alvo} desbloqueado."
            elif acao in ("desativar", "ativar"):
                if alvo == request.session.get("u") and acao == "desativar":
                    raise Erro("Você não pode desativar a si mesmo.")
                usuarios.definir_ativo(alvo, acao == "ativar")
            elif acao == "senha":
                reabrir, reabrir_aba = alvo, "senha"
                if "confirma" in f and f.get("confirma", "") != f.get("senha", ""):
                    raise Erro("A confirmação não confere.")
                usuarios.trocar_senha(alvo, f.get("senha", ""), exigir_troca=True)
                if alvo == request.session.get("u"):
                    request.session["s"] = usuarios.obter(alvo)["sessao"]
                reabrir = ""
            else:
                raise Erro("Ação desconhecida.")
        except ErroGravacao as e:
            log.error("acesso de usuário: falha ao gravar")
            return tela_usuarios(request, status=503, erro=str(e), reabrir=reabrir, marcados=marcados,
                                 novo_aberto=acao == "criar", reabrir_aba=reabrir_aba)
        except Erro as e:
            return tela_usuarios(request, status=400, erro=str(e), reabrir=reabrir, marcados=marcados,
                                 novo_aberto=acao == "criar", reabrir_aba=reabrir_aba)
        if acao in ("acesso", "criar", "editar"):
            log.info("acesso de usuário alterado")
        return tela_usuarios(request, msg=msg)

    # ------------------------------------------------------------ pacote do robô
    def bearer(request: Request, esperado: str):
        """Bearer em tempo constante: 401 se faltar, errar ou se o segredo não estiver configurado."""
        auth = request.headers.get("authorization", "")
        entrada = auth[7:] if auth.lower().startswith("bearer ") else ""
        if not esperado or not hmac.compare_digest(entrada.encode(), esperado.encode()):
            return JSONResponse({"erro": "não autorizado"}, status_code=401,
                                headers={"WWW-Authenticate": "Bearer"})
        return None

    def sem_token(request: Request):
        return bearer(request, cfg.token)

    # ------------------------------------------------------------ porta de leitura (T-0055, RN-GER-020, contrato §10.12)
    limite = leitura.Limite()
    METODOS = ["GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS"]

    def _ip(request: Request) -> str:
        """O último item do X-Forwarded-For é o que o proxy do Render acrescenta; sem ele, o par da conexão."""
        xff = request.headers.get("x-forwarded-for", "").split(",")[-1].strip()
        return xff or (request.client.host if request.client else "-")

    def _muitas():
        return JSONResponse({"erro": "muitas chamadas"}, status_code=429, headers={"Retry-After": "60"})

    def _porta(request: Request):
        """A ordem do desenho: 404 desligada, 429 (IP), 405, 401, 429 (total, só com token válido). Devolve a recusa ou None.
        O IP só vale em memória, para o limite. As falhas não gravam em `acessos/`: viram contadores e, a cada minuto,
        uma linha agregada no log (sem token, query nem IP)."""
        if not cfg.leitura_token:
            return JSONResponse({"erro": "não encontrado"}, status_code=404)
        linha = limite.agregada()
        if linha:
            log.warning("porta de leitura: %s", linha)
        if not limite.ip_ok(_ip(request)):
            limite.falha("limite")
            return _muitas()
        if request.method != "GET":
            return JSONResponse({"erro": "só leitura"}, status_code=405, headers={"Allow": "GET"})
        negado = bearer(request, cfg.leitura_token)
        if negado:
            limite.falha("negado")
            return negado
        if not limite.total_ok():
            limite.falha("limite")
            return _muitas()
        return None

    def dados_ate(rel):
        """O `baixado_em` do farol como a tela mostra (`fmt_manaus`); None se o pacote não traz."""
        return fmt_manaus(rel["baixado_em"]) if rel.get("baixado_em") else None

    def _entrega(rid: str, saida: dict):
        saida = leitura.limpar(saida)
        saida["versao_web"] = VERSAO
        rid_log = rid if rid in render.FAROIS or rid == PAINEL_RID else "-"
        cobranca.registrar_acesso(cfg.dados, "porta-leitura", rid_log, "ok", "api")
        return JSONResponse(saida)

    @app.api_route("/api/leitura/painel", methods=METODOS)
    async def api_leitura_painel(request: Request):
        recusa = _porta(request)
        if recusa:
            return recusa
        rel = ind.farol(PAINEL_RID)
        saida = leitura.montar_painel(rel, ind.indice(), carimbo(ind, PAINEL_RID), dados_ate(rel)) \
            if isinstance(rel, dict) and acesso.perfil_ve(leitura.PERFIL, PAINEL_RID) else None
        if not saida or not saida["visoes"]:
            return JSONResponse({"erro": "sem pacote"}, status_code=503)
        return _entrega(PAINEL_RID, saida)

    @app.api_route("/api/leitura/resumo/{rid}", methods=METODOS)
    async def api_leitura_resumo(request: Request, rid: str):
        recusa = _porta(request)
        if recusa:
            return recusa
        if rid == PAINEL_RID or not acesso.perfil_ve(leitura.PERFIL, rid):       # o que o diretor não vê: 404
            return JSONResponse({"erro": "não encontrado"}, status_code=404)
        rel = rel_do(rid)
        if rel is None:
            return JSONResponse({"erro": "sem pacote"}, status_code=503)
        return _entrega(rid, leitura.montar_resumo(rid, rel, ind.indice(), carimbo(ind, rid), dados_ate(rel)))

    @app.get("/api/cobranca")
    async def api_cobranca(request: Request):
        negado = sem_token(request)
        if negado:
            return negado
        bruto = request.query_params.get("desde", "0")
        if not (bruto.isascii() and bruto.isdigit()) or len(bruto) > 15:
            return JSONResponse({"erro": "desde precisa ser inteiro >= 0"}, status_code=400)
        return diario.desde(int(bruto))

    @app.post("/api/cobranca/confirmar")
    async def api_confirmar(request: Request):
        negado = sem_token(request)
        if negado:
            return negado
        try:
            corpo = json.loads((await request.body())[:1024])
            ate = corpo.get("ate_seq") if isinstance(corpo, dict) else None
            epoca = corpo.get("epoca") if isinstance(corpo, dict) else None
        except ValueError:
            ate = epoca = None
        try:
            return diario.confirmar(epoca, ate)
        except cobranca.ErroCobranca as e:
            return JSONResponse({"erro": e.msg}, status_code=e.status)

    def rotas_fila(prefixo: str, fila_):
        """O robô do PC lista (GET <prefixo>?desde=<seq>) e confirma (POST <prefixo>/confirmar) uma fila só de acréscimo:
        a mesma autenticação (BAP_WEB_TOKEN) e as mesmas respostas para as edições (T-0021) e os envios (T-0038)."""
        @app.get(prefixo, name=f"api_{fila_.prefixo}")
        async def listar(request: Request):
            negado = sem_token(request)
            if negado:
                return negado
            bruto = request.query_params.get("desde", "0")
            if not (bruto.isascii() and bruto.isdigit()) or len(bruto) > 15:
                return JSONResponse({"erro": "desde precisa ser inteiro >= 0"}, status_code=400)
            return fila_.desde(int(bruto))

        @app.post(prefixo + "/confirmar", name=f"api_{fila_.prefixo}_confirmar")
        async def confirmar(request: Request):
            negado = sem_token(request)
            if negado:
                return negado
            try:
                corpo = json.loads((await request.body())[:262144])
            except ValueError:
                corpo = None
            if not isinstance(corpo, dict):
                return JSONResponse({"erro": "corpo precisa ser objeto JSON"}, status_code=400)
            try:
                return fila_.confirmar(corpo.get("epoca"), corpo.get("resultados"))
            except edicoes.ErroEdicao as e:
                return JSONResponse({"erro": e.msg}, status_code=e.status)

    rotas_fila("/api/edicoes", fila)
    rotas_fila("/api/envios", fila_envios)

    # ------------------------------------------------------------ visitas da Máxima (T-0045, contrato visitas-nuvem)
    def sem_token_cron(request: Request):
        """O token do cron só abre as rotas do §3 (não o pacote, não as edições)."""
        return bearer(request, vis.token)

    @app.exception_handler(visitas.ErroVisitas)
    async def _erro_visitas(request, e):
        return JSONResponse(e.corpo, status_code=e.status)

    async def ler_corpo(request: Request, limite: int, msg: str = "corpo grande demais") -> bytes:
        """O corpo inteiro, em partes, com teto: passou = 413 (ErroVisitas)."""
        bruto = b""
        async for parte in request.stream():
            bruto += parte
            if len(bruto) > limite:
                raise visitas.ErroVisitas(413, {"erro": msg})
        return bruto

    async def corpo_json(request: Request, limite: int = 65536):
        try:
            return json.loads((await ler_corpo(request, limite)).decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            raise visitas.ErroVisitas(400, {"erro": "corpo não é JSON"})

    @app.get("/api/visitas/trabalho")
    async def api_visitas_trabalho(request: Request):
        return sem_token_cron(request) or vis.trabalho()

    @app.post("/api/visitas/rodada")
    async def api_visitas_rodada(request: Request):
        return sem_token_cron(request) or JSONResponse(vis.conceder(await corpo_json(request)), status_code=201)

    @app.post("/api/visitas/rodada/{rid}/progresso")
    async def api_visitas_progresso(request: Request, rid: str):
        return sem_token_cron(request) or vis.progresso(rid, await corpo_json(request))

    @app.post("/api/visitas/rodada/{rid}/dia/{dia}")
    async def api_visitas_lote(request: Request, rid: str, dia: str):
        negado = sem_token_cron(request)
        if negado:
            return negado
        bruto = await ler_corpo(request, visitas.LOTE_GZ_MAX, "lote grande demais")
        h = request.headers
        # a leitura dos Excel (zip, regex) é trabalho de CPU: fora do laço de eventos, para não travar o site
        return await run_in_threadpool(vis.receber_lote, rid, dia, h.get("content-type", ""),
                                       h.get("content-encoding", ""), h.get("x-bap-sha256", ""), bruto)

    @app.post("/api/visitas/rodada/{rid}/fim")
    async def api_visitas_fim(request: Request, rid: str):
        return sem_token_cron(request) or vis.fim(rid, await corpo_json(request))

    # robô do PC (BAP_WEB_TOKEN): a mesma forma da /api/edicoes
    @app.get("/api/visitas/lotes")
    async def api_visitas_lotes(request: Request):
        negado = sem_token(request)
        if negado:
            return negado
        bruto = request.query_params.get("desde", "0")
        if not (bruto.isascii() and bruto.isdigit()) or len(bruto) > 15:
            return JSONResponse({"erro": "desde precisa ser inteiro >= 0"}, status_code=400)
        return vis.lotes(int(bruto))

    @app.get("/api/visitas/lote/{seq}")
    async def api_visitas_lote_corpo(request: Request, seq: int):
        negado = sem_token(request)
        if negado:
            return negado
        achou = vis.corpo_do_lote(seq)
        if not achou:
            return JSONResponse({"erro": "lote não existe ou saiu pela retenção"}, status_code=404)
        return Response(achou[0], media_type="application/json",
                        headers={"Content-Encoding": "gzip", "X-BAP-SHA256": achou[1]})

    @app.post("/api/visitas/lotes/confirmar")
    async def api_visitas_confirmar(request: Request):
        return sem_token(request) or vis.confirmar(await corpo_json(request, 262144))

    # tela "Atualizar visitas" (Farol de Visita): sessão e perfil conferidos aqui, em toda rota
    @app.get("/visitas/atualizar", response_class=HTMLResponse)
    async def visitas_tela(request: Request):
        u = usuario(request)
        exige(u, "vc_visitas")
        if not acesso.perfil_ve(u["perfil"], "vc_visitas"):
            raise PermissionError                       # o liberado vê só o Resumo: a tela de atualizar é de quem tem o farol pelo perfil (P4 A)
        # a atualização automática (visitas.js) pede a própria página com este cabeçalho e não consome a mensagem da ação
        sozinha = request.headers.get("x-requested-with") == "fetch"
        flash = ({} if sozinha else request.session.pop("visitas_msg", None)) or {}
        admin = u["perfil"] in SO_ADMIN
        # T-0066: o admin com a pausa DADO_PESSOAL faz o site ler os recados (rede, no máximo 1 vez por minuto): fora do laço de eventos
        return pagina(request, "visitas.html", v=await run_in_threadpool(vis.tela, None, admin),
                      pode_pedir=u["perfil"] in PODEM_PEDIR, admin=admin,
                      msg=flash.get("msg", ""), erro=flash.get("erro", ""))

    async def acao_visitas(request: Request, perfis, fn):
        u = usuario(request, perfis)
        exige(u, "vc_visitas")
        f = await formulario(request)
        try:
            request.session["visitas_msg"] = {"msg": await run_in_threadpool(fn, f, u)}     # o Retomar confere o recado no GitHub (rede)
        except visitas.ErroVisitas as e:
            request.session["visitas_msg"] = {"erro": e.corpo.get("erro", "Não foi possível.")}
        return RedirectResponse("/visitas/atualizar", status_code=303)

    @app.post("/visitas/atualizar")
    async def visitas_atualizar(request: Request):
        return await acao_visitas(request, PODEM_PEDIR, lambda f, u: vis.pedir(
            f.get("de", ""), f.get("ate", ""), False, u["perfil"]))

    @app.post("/visitas/refazer")
    async def visitas_refazer(request: Request):
        return await acao_visitas(request, SO_ADMIN, lambda f, u: vis.pedir(
            f.get("de", ""), f.get("ate", ""), True, u["perfil"]))

    @app.post("/visitas/retomar")
    async def visitas_retomar(request: Request):
        return await acao_visitas(request, SO_ADMIN, lambda f, u: vis.retomar(f.get("recado", ""), u["perfil"]))

    @app.post("/visitas/diagnostico")
    async def visitas_diagnostico(request: Request):
        return await acao_visitas(request, SO_ADMIN, lambda f, u: vis.diagnostico())

    @app.post("/api/pacote")
    async def api_pacote(request: Request):
        negado = sem_token(request)
        if negado:
            return negado
        ct = request.headers.get("content-type", "").split(";")[0].strip().lower()
        if ct != "application/json":
            return JSONResponse({"erro": "só application/json (nada de arquivo ou .pkl)"},
                                status_code=415)
        cl = request.headers.get("content-length")
        if cl is not None and (not cl.isdigit() or int(cl) > cfg.pacote_max):
            return JSONResponse({"erro": "pacote grande demais"}, status_code=413)
        partes, total = [], 0
        async for parte in request.stream():
            total += len(parte)
            if total > cfg.pacote_max:
                return JSONResponse({"erro": "pacote grande demais"}, status_code=413)
            partes.append(parte)
        ind.esvaziar()                                   # T-0035: baixa o pico de memória antes do corpo grande
        try:
            corpo = json.loads(b"".join(partes))
        except (ValueError, RecursionError):
            return JSONResponse({"erro": "JSON inválido"}, status_code=422)
        del partes
        erros = pacotes.validar(corpo)
        if erros:
            return JSONResponse({"erro": "esquema inválido", "detalhes": erros}, status_code=422)
        # formato 1: a web divide o pacote num lote (origem "inteiro"); a aba com CPF/CNPJ cai por farol
        try:
            pacotes.gravar(cfg.dados, corpo, datetime.now(MANAUS).isoformat(timespec="seconds"))
        except pacotes.ErroPacote as e:
            return JSONResponse(e.corpo, status_code=e.status)
        log.info("pacote recebido: %s (%d bytes)", pacotes.nome_arquivo(corpo["gerado_em"]), total)
        return {"ok": True, "gerado_em": corpo["gerado_em"], "bytes": total}

    @app.post("/api/pacote/{lote}/farol/{rid}")
    async def api_pacote_farol(request: Request, lote: str, rid: str):
        """T-0035, contrato §10.8.3: um farol (gzip ou não), conferido pelo sha256, guardado no lote em recebimento."""
        negado = sem_token(request)
        if negado:
            return negado
        if not pacotes.RE_LOTE.fullmatch(lote):
            return JSONResponse({"erro": "lote inválido"}, status_code=400)
        if not pacotes.aceito(rid):
            return JSONResponse({"erro": "relatório não aceito"}, status_code=404)
        h = request.headers
        if h.get("content-type", "").split(";")[0].strip().lower() != "application/json":
            return JSONResponse({"erro": "só application/json"}, status_code=415)
        cod = h.get("content-encoding", "").strip().lower()
        if cod not in ("", "gzip"):
            return JSONResponse({"erro": "Content-Encoding só gzip"}, status_code=415)
        sha = h.get("x-bap-sha256", "").strip().lower()
        if not pacotes.RE_SHA.fullmatch(sha):
            return JSONResponse({"erro": "X-BAP-SHA256 mal formado"}, status_code=400)
        cl = h.get("content-length")
        if cl is not None and (not cl.isdigit() or int(cl) > pacotes.FAROL_GZ_MAX):
            return JSONResponse({"erro": "farol grande demais"}, status_code=413)
        t0, partes, total = time.monotonic(), [], 0
        async for parte in request.stream():
            total += len(parte)
            if total > pacotes.FAROL_GZ_MAX:
                return JSONResponse({"erro": "farol grande demais"}, status_code=413)
            partes.append(parte)
        try:
            bruto = b"".join(partes)
            del partes
            if cod == "gzip":
                bruto = pacotes.descomprimir(bruto, pacotes.FAROL_CORPO_MAX)
            elif len(bruto) > pacotes.FAROL_CORPO_MAX:
                return JSONResponse({"erro": "farol grande demais"}, status_code=413)
            ent = pacotes.receber_farol(cfg.dados, lote, rid, bruto, sha, cfg.farol_max)
        except pacotes.ErroPacote as e:
            return JSONResponse(e.corpo, status_code=e.status)
        log.info("farol recebido: %s gz=%d json=%d ms=%d rss_mb=%s", rid, total, ent["bytes_json"],
                 int((time.monotonic() - t0) * 1000), pacotes.memoria(ind)["rss_mb"])
        return {"ok": True, "rid": rid, "sha256": sha, "bytes_json": ent["bytes_json"]}

    @app.post("/api/pacote/{lote}/fechar")
    async def api_pacote_fechar(request: Request, lote: str):
        """T-0035, contrato §10.8.4: confere o topo e os faróis, aplica o `manter` (§4.4) e troca o vigente."""
        negado = sem_token(request)
        if negado:
            return negado
        if not pacotes.RE_LOTE.fullmatch(lote):
            return JSONResponse({"erro": "lote inválido"}, status_code=400)
        if request.headers.get("content-type", "").split(";")[0].strip().lower() != "application/json":
            return JSONResponse({"erro": "só application/json"}, status_code=415)
        partes, total = [], 0
        async for parte in request.stream():
            total += len(parte)
            if total > FECHAR_MAX:
                return JSONResponse({"erro": "corpo grande demais"}, status_code=413)
            partes.append(parte)
        try:
            corpo = json.loads(b"".join(partes))
        except (ValueError, RecursionError):
            return JSONResponse({"erro": "JSON inválido"}, status_code=400)
        if not isinstance(corpo, dict):
            return JSONResponse({"erro": "corpo precisa ser objeto JSON"}, status_code=400)
        try:
            r = pacotes.fechar(cfg.dados, lote, corpo, corpo.get("farois"), corpo.get("manter"),
                               datetime.now(MANAUS).isoformat(timespec="seconds"))
        except pacotes.ErroPacote as e:
            return JSONResponse(e.corpo, status_code=e.status)
        log.info("lote fechado: %s farois=%d herdados=%d vigente=%s", lote, r["farois"], len(r["herdados"]), r["vigente"])
        return r

    return app
