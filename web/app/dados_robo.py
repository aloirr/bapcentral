"""T-0043: Página 'Dados e robô' — hora de cada fonte, última rodada, erros e pedido de rodada (só admin).

Nenhuma regra de negócio do ERP aqui: lê o índice do lote vigente (`pacotes.Indice`), o bloco opcional
`robo` enviado pelo robô no fechamento do pacote e o estado de visitas (`visitas.Visitas`).
Sem dados pessoais (CPF/CNPJ/telefone/e-mail sanitizados antes de ir à tela). Horário: Manaus (UTC−4).
"""
from __future__ import annotations

import json
import secrets
import threading
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from . import edicoes, pacotes, render
from .arquivos import gravar_json

MANAUS = ZoneInfo("America/Manaus")
PERFIS = render.PERFIS_DADOS_ROBO       # ("admin", "gerente", "diretor")
ATRASO_HORAS = 24                       # fonte sem atualizar há > 24 h marca semáforo "Atrasada"


def _dt_manaus(iso: str | None) -> datetime | None:
    if not iso:
        return None
    try:
        d = datetime.fromisoformat(str(iso))
    except ValueError:
        return None
    return d.replace(tzinfo=MANAUS) if d.tzinfo is None else d.astimezone(MANAUS)


def fmt_manaus_br(iso: str | None) -> str:
    """Data e hora em Manaus no padrão dd/mm/aaaa HH:MM (nunca ISO cru na tela)."""
    d = _dt_manaus(iso)
    return d.strftime("%d/%m/%Y %H:%M") if d else "—"


def fmt_idade(iso: str | None, agora: datetime | None = None) -> tuple[str, float | None]:
    """Idade amigável e em horas de um carimbo ISO em relação a `agora` (Manaus)."""
    d = _dt_manaus(iso)
    if not d:
        return "—", None
    ref = (agora or datetime.now(MANAUS)).astimezone(MANAUS)
    segs = max(0.0, (ref - d).total_seconds())
    horas = segs / 3600.0
    if segs < 90:
        return "agora", horas
    if segs < 3600:
        return f"há {int(round(segs / 60))} min", horas
    if horas < 48:
        h = int(horas)
        return f"há {h} h", horas
    return f"há {int(horas // 24)} dia(s)", horas


def _sanitizar(txt: str | None, limite: int = 180) -> str:
    s = " ".join(str(txt or "").split())[:limite]
    if not s:
        return ""
    if edicoes.tem_pessoal(s):
        return "mensagem omitida por conter dado sensível"
    return s


def _selo_fonte(status: str, idade_h: float | None) -> tuple[str, str, str]:
    """(codigo_efetivo, rotulo, classe_css) do semáforo da fonte."""
    st = (status or "ok").lower()
    if st == "erro":
        return "erro", "Erro", "selo-alerta"
    if st == "ausente":
        return "ausente", "Sem dado", "selo-cinza"
    if st == "atrasada" or (idade_h is not None and idade_h > ATRASO_HORAS):
        return "atrasada", "Atrasada", "selo-atencao"
    return "ok", "OK", "selo-ok"


def _fontes_fallback(ind: pacotes.Indice, indice: dict) -> list[dict]:
    """Quando o pacote veio de um robô antigo (sem bloco `robo`), monta a visão por fonte
    a partir dos faróis presentes no lote vigente e do `baixado_em` de cada um."""
    farois = indice.get("farois") or {}
    grupos = (
        ("movimentos", "Movimentos Protheus (faturamento e pedidos)", ("pv_pedidos", "vc_meta", "pl_entregas", "vc_saldo")),
        ("titulos", "Títulos em aberto (Inadimplência)", ("pl_inadimplencia",)),
        ("ncc", "NCC pendentes", ("pl_ncc",)),
        ("clientes", "Relatório de Clientes Protheus", ("an_divergencias", "vc_base")),
        ("visitas", "Visitas Máxima", ("vc_visitas",)),
        ("ddr", "Farol DDR (planilha do mês)", ("farol_pv", "farol_vc", "farol_pl")),
        ("expositores", "Acompanhamento de Expositores", ("tm_expositores",)),
    )
    out = []
    for fid, nome, rids in grupos:
        encontrado = next((r for r in rids if r in farois), None)
        if not encontrado:
            continue
        ent = farois[encontrado]
        farol_obj = ind.farol(encontrado) or {}
        atual = farol_obj.get("baixado_em") or ent.get("gerado_em") or indice.get("gerado_em") or ""
        out.append({
            "id": fid,
            "nome": nome,
            "atualizado_em": atual,
            "registros": None,
            "status": "ok" if atual else "ausente",
            "erro": "",
        })
    return out


def montar_tela(ind: pacotes.Indice, vis, pedido_atual: dict | None, versao_web: str,
                agora: datetime | None = None) -> dict:
    """Função pura sobre o estado atual do índice + visitas + fila de pedido de rodada.
    Devolve o contexto completo para `dados_robo.html` (sem dados pessoais, tudo em Manaus)."""
    ref = (agora or datetime.now(MANAUS)).astimezone(MANAUS)
    indice = ind.indice()
    robo = (indice or {}).get("robo") if isinstance((indice or {}).get("robo"), dict) else None

    ultima_iso = (robo or {}).get("rodada_em") or (indice or {}).get("gerado_em") or ""
    recebido_iso = (indice or {}).get("recebido_em") or ""
    ultima_txt = fmt_manaus_br(ultima_iso)
    ultima_idade, ultima_h = fmt_idade(ultima_iso, ref)
    dur = (robo or {}).get("duracao_s")
    dur_txt = f"{dur:.0f} s" if isinstance(dur, (int, float)) else ""

    brutas = list((robo or {}).get("fontes") or [])
    if not brutas and indice:
        brutas = _fontes_fallback(ind, indice)

    fontes = []
    cont = {"ok": 0, "atrasada": 0, "erro": 0, "ausente": 0}
    for f in brutas:
        iso_f = str(f.get("atualizado_em") or "")
        idade_txt, idade_h = fmt_idade(iso_f, ref)
        st_ef, rot_st, cls_st = _selo_fonte(str(f.get("status") or "ok"), idade_h)
        cont[st_ef] += 1
        reg = f.get("registros")
        reg_txt = f"{reg:,}".replace(",", ".") if isinstance(reg, int) else "—"
        fontes.append({
            "id": str(f.get("id") or ""),
            "nome": _sanitizar(f.get("nome"), 80),
            "atualizado_txt": fmt_manaus_br(iso_f),
            "idade": idade_txt,
            "status": st_ef,
            "status_rotulo": rot_st,
            "status_cls": cls_st,
            "registros": reg_txt,
            "erro": _sanitizar(f.get("erro"), 180),
        })

    erros = [
        {"origem": _sanitizar(e.get("origem") or "robo", 60),
         "mensagem": _sanitizar(e.get("mensagem"), 180)}
        for e in ((robo or {}).get("erros") or [])
        if isinstance(e, dict) and _sanitizar(e.get("mensagem"), 180)
    ]

    farois_ind = (indice or {}).get("farois") or {}
    n_farois = len([r for r in farois_ind if r in render.FAROIS or r == render.PAINEL_RID])
    herdados = sum(1 for e in farois_ind.values() if isinstance(e, dict) and e.get("herdado_de"))

    # Semáforo geral
    if not indice:
        geral_st, geral_cor = "Sem pacote", "alerta"
    elif cont["erro"] > 0 or erros or (robo and robo.get("status") == "erro"):
        geral_st, geral_cor = "Com erros", "alerta"
    elif cont["atrasada"] > 0 or (ultima_h is not None and ultima_h > ATRASO_HORAS) or (robo and robo.get("status") == "parcial"):
        geral_st, geral_cor = "Atenção", "atencao"
    else:
        geral_st, geral_cor = "Operando normalmente", "ok"

    det_rodada = " · ".join(p for p in (ultima_idade if ultima_iso else "nenhum lote recebido",
                                        f"recebido {fmt_manaus_br(recebido_iso)}" if recebido_iso else "",
                                        dur_txt) if p)
    det_fontes = (f"{cont['atrasada']} atrasada(s) · {cont['erro']} erro(s)"
                  if (cont["atrasada"] or cont["erro"])
                  else (f"{cont['ausente']} sem dado" if cont["ausente"] else "todas dentro do prazo"))
    det_farois = (f"{herdados} herdado(s) do lote anterior" if herdados
                  else (f"{len(erros)} erro(s) na última rodada" if erros else "todos atualizados neste lote"))
    contrato_v = (indice or {}).get("versao_contrato", 1)
    lote_id = (indice or {}).get("lote") or "—"

    kpis = [
        {"rot": "Última rodada (Manaus)", "valor": ultima_txt, "cor": "ok" if geral_cor == "ok" else geral_cor,
         "detalhe": det_rodada},
        {"rot": "Fontes de dados", "valor": f"{cont['ok']} de {len(fontes)} OK" if fontes else "—",
         "cor": "alerta" if cont["erro"] else ("atencao" if cont["atrasada"] else "ok"),
         "detalhe": det_fontes},
        {"rot": "Faróis publicados", "valor": str(n_farois),
         "cor": "alerta" if erros else ("ok" if n_farois else "atencao"),
         "detalhe": det_farois},
        {"rot": "Versão do pacote", "valor": f"Web {versao_web}",
         "cor": "info",
         "detalhe": f"Contrato v{contrato_v} · Lote {lote_id}"},
    ]

    # Histórico dos últimos lotes guardados no disco (RN-POS-003: até 7)
    historico = []
    for lote in reversed(pacotes.lotes(ind.dados)):
        ix = pacotes._ler_indice(ind.dados, lote)
        if not isinstance(ix, dict):
            continue
        rb = ix.get("robo") if isinstance(ix.get("robo"), dict) else {}
        n_er = len(rb.get("erros") or [])
        n_fr = len([r for r in (ix.get("farois") or {}) if r in render.FAROIS or r == render.PAINEL_RID])
        historico.append({
            "lote": lote,
            "gerado_txt": fmt_manaus_br(ix.get("gerado_em")),
            "recebido_txt": fmt_manaus_br(ix.get("recebido_em")),
            "origem": "Por farol" if ix.get("origem") == "por_farol" else "Pacote inteiro",
            "farois": n_fr,
            "erros": n_er,
            "status_rotulo": "Com erros" if n_er else "OK",
            "status_cls": "selo-alerta" if n_er else "selo-ok",
        })

    vis_saude = vis.saude() if vis else {}
    return {
        "situacao": geral_st,
        "situacao_cor": geral_cor,
        "hora_manaus": ref.strftime("%d/%m/%Y %H:%M"),
        "kpis": kpis,
        "fontes": fontes,
        "erros": erros,
        "historico": historico,
        "visitas": vis_saude,
        "pedido": pedido_atual,
        "telemetria_completa": bool(robo),
    }


LOJAS_COLETA: tuple[str, ...] = ("MANAUS", "BOA VISTA", "BELÉM", "SANTARÉM", "SÃO LUÍS", "CUIABÁ")
MAX_MOTIVO_LOJA = 120


class FilaLojaColeta:
    """T-0040 (§10.16): fila só de acréscimo de pedidos de troca de loja de coleta (só admin)."""

    def __init__(self, dados: Path):
        self.pasta = Path(dados) / "edicoes"
        self.arq = self.pasta / "LOJA_COLETA_WEB.jsonl"
        self.arq_estado = self.pasta / "LOJA_COLETA_ESTADO.json"
        self._trava = threading.Lock()

    def _epoca(self) -> str:
        try:
            d = json.loads(self.arq_estado.read_text(encoding="utf-8"))
            if isinstance(d, dict) and d.get("epoca"):
                return str(d["epoca"])
        except (OSError, ValueError):
            pass
        ep = secrets.token_hex(8)
        gravar_json(self.arq_estado, {"epoca": ep})
        return ep

    def _estado_itens(self) -> list[dict]:
        """Reconstrói estado atual de cada seq a partir do JSONL só de acréscimo."""
        if not self.arq.exists():
            return []
        por_seq: dict[int, dict] = {}
        try:
            linhas = self.arq.read_text(encoding="utf-8").splitlines()
        except OSError:
            return []
        for ln in linhas:
            ln = ln.strip()
            if not ln:
                continue
            try:
                obj = json.loads(ln)
            except ValueError:
                continue
            if not isinstance(obj, dict):
                continue
            ev = obj.get("evento", "pedido")
            seq = obj.get("seq")
            if not isinstance(seq, int):
                continue
            if ev == "pedido":
                por_seq[seq] = {
                    "id": str(obj.get("id") or ""),
                    "seq": seq,
                    "login": str(obj.get("login") or ""),
                    "quando": str(obj.get("quando") or ""),
                    "quando_txt": fmt_manaus_br(obj.get("quando")),
                    "loja": str(obj.get("loja") or ""),
                    "motivo": str(obj.get("motivo") or ""),
                    "status": "pendente",
                    "erro": "",
                    "confirmado_em": "",
                    "confirmado_txt": "",
                    "loja_anterior": "",
                }
            elif ev == "confirmacao" and seq in por_seq:
                it = por_seq[seq]
                it["status"] = str(obj.get("status") or it["status"])
                it["erro"] = str(obj.get("motivo") or "")
                it["confirmado_em"] = str(obj.get("quando") or "")
                it["confirmado_txt"] = fmt_manaus_br(obj.get("quando"))
                it["loja_anterior"] = str(obj.get("loja_anterior") or "")
        return [por_seq[s] for s in sorted(por_seq)]

    def _acrescentar(self, reg: dict) -> None:
        self.pasta.mkdir(parents=True, exist_ok=True)
        with self.arq.open("a", encoding="utf-8") as f:
            f.write(json.dumps(reg, ensure_ascii=False) + "\n")

    def pedir(self, login: str, loja: str, motivo: str = "",
              agora: datetime | None = None) -> tuple[dict | None, str]:
        """Valida loja (lista branca) e motivo (sem PII), grava na fila só de acréscimo."""
        loja_n = str(loja or "").strip().upper()
        if loja_n not in LOJAS_COLETA:
            return None, "Loja de coleta inválida."
        mot_n = " ".join(str(motivo or "").split())[:MAX_MOTIVO_LOJA]
        if mot_n and edicoes.tem_pessoal(mot_n):
            return None, "Motivo não pode conter CPF, CNPJ, telefone ou e-mail."
        with self._trava:
            self._epoca()
            itens = self._estado_itens()
            if any(i["status"] == "pendente" for i in itens):
                return None, "Já existe uma troca de loja pendente aguardando o robô."
            seq = (itens[-1]["seq"] + 1) if itens else 1
            quando = (agora or datetime.now(MANAUS)).astimezone(MANAUS).isoformat(timespec="seconds")
            reg = {
                "evento": "pedido",
                "id": secrets.token_hex(8),
                "seq": seq,
                "login": str(login)[:40],
                "quando": quando,
                "loja": loja_n,
                "motivo": mot_n,
            }
            self._acrescentar(reg)
            return reg, ""

    def ler(self, desde: int = 0, limite: int = 100) -> dict:
        with self._trava:
            ep = self._epoca()
            todos = self._estado_itens()
            fatia = [i for i in todos if i["seq"] > desde]
            corte = fatia[:limite]
            ate = corte[-1]["seq"] if corte else desde
            return {"epoca": ep, "linhas": corte, "ate_seq": ate, "mais": len(fatia) > limite}

    def confirmar(self, epoca: str | None, resultados: list | None,
                  agora: datetime | None = None) -> dict:
        if not isinstance(resultados, list):
            raise edicoes.ErroEdicao(400, "resultados precisa ser lista")
        with self._trava:
            ep = self._epoca()
            if str(epoca or "") != ep:
                raise edicoes.ErroEdicao(409, "epoca diferente")
            existentes = {i["seq"]: i for i in self._estado_itens()}
            quando = (agora or datetime.now(MANAUS)).astimezone(MANAUS).isoformat(timespec="seconds")
            n = 0
            for r in resultados:
                if not isinstance(r, dict):
                    continue
                seq = r.get("seq")
                st = str(r.get("status") or "")
                if seq not in existentes or st not in ("aplicada", "erro"):
                    continue
                mot = _sanitizar(r.get("motivo"), 160)
                ant = _sanitizar(r.get("loja_anterior"), 40)
                self._acrescentar({
                    "evento": "confirmacao",
                    "seq": seq,
                    "status": st,
                    "motivo": mot,
                    "loja_anterior": ant,
                    "quando": quando,
                })
                n += 1
            return {"ok": True, "confirmados": n}

    def historico(self, limite: int = 10) -> list[dict]:
        with self._trava:
            return list(reversed(self._estado_itens()))[:limite]

    def pendente(self) -> dict | None:
        with self._trava:
            return next((i for i in reversed(self._estado_itens()) if i["status"] == "pendente"), None)


class PedidosRodada:
    """T-0043 (decisão 5 A): pedido de rodada do robô pelo site (só admin, atendido na volta do robô)."""

    def __init__(self, dados: Path):
        self.arq = Path(dados) / "robo" / "PEDIDO_RODADA.json"
        self._trava = threading.Lock()

    def atual(self) -> dict | None:
        with self._trava:
            return self._ler()

    def _ler(self) -> dict | None:
        try:
            d = json.loads(self.arq.read_text(encoding="utf-8"))
            return d if isinstance(d, dict) else None
        except (OSError, ValueError):
            return None

    def pedir(self, login: str, agora: datetime | None = None) -> tuple[dict, bool]:
        """Registra um pedido pendente. Devolve `(registro, criado)` (False se já havia um pendente)."""
        with self._trava:
            ant = self._ler()
            if ant and ant.get("status") == "pendente":
                return ant, False
            quando = (agora or datetime.now(MANAUS)).astimezone(MANAUS).isoformat(timespec="seconds")
            reg = {
                "id": secrets.token_hex(8),
                "login": str(login)[:40],
                "pedido_em": quando,
                "pedido_txt": fmt_manaus_br(quando),
                "status": "pendente",
                "atendido_em": "",
                "atendido_txt": "",
            }
            gravar_json(self.arq, reg)
            return reg, True

    def confirmar(self, pedido_id: str, agora: datetime | None = None) -> dict:
        """O robô marca o pedido como concluído ao iniciar/terminar a rodada."""
        with self._trava:
            ant = self._ler()
            if not ant or ant.get("id") != str(pedido_id):
                return {"ok": True, "pendente": False}
            quando = (agora or datetime.now(MANAUS)).astimezone(MANAUS).isoformat(timespec="seconds")
            ant["status"] = "concluido"
            ant["atendido_em"] = quando
            ant["atendido_txt"] = fmt_manaus_br(quando)
            gravar_json(self.arq, ant)
            return {"ok": True, "pendente": False, "id": ant["id"]}
