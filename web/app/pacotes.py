"""Pacote do robô (parte dado do contrato, §10): validar, guardar, ler."""
from __future__ import annotations

import base64
import gzip
import os
import shutil
import time
from collections import OrderedDict
import hashlib
import calendar
import json
import logging
import math
import re
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from . import cobranca, intervalo, render, tabelas
from .arquivos import GzipGrande, GzipInvalido, descomprimir_com_teto, gravar_bytes, gravar_json

FAROIS = tuple(render.FAROIS)                   # T-0017: forma "farol"
ACEITOS = ("vc_painel",) + FAROIS
RID_SERIE = "vc_painel_serie"                  # T-0069 (contrato §10.14.10/11): faróis auxiliares do Painel, fora do menu
RID_CADASTROS = "cadastros_analista"           # T-0041 (§10.17): Cadastros do Analista (somente leitura)
RE_MES_RID = re.compile(r"^vc_painel_mes_(\d{4})_(0[1-9]|1[0-2])$")


def aceito(rid) -> bool:
    """`ACEITOS` mais os faróis auxiliares (série/meses do Painel e Cadastros do Analista)."""
    return (rid in ACEITOS or rid in (RID_SERIE, RID_CADASTROS)
            or (isinstance(rid, str) and RE_MES_RID.fullmatch(rid) is not None))
PROIBIDAS = ("tabelas", "juntas", "edicao", "editar", "abrir",
             "garantia", "campanha_export", "detalhe_pedido")   # a web é só leitura; as 3 últimas: contrato §10.10.3
ABAS = render.CHAVES_ABAS                      # fonte única
MANAUS = ZoneInfo("America/Manaus")
GUARDAR = 7                                    # RN-POS-003: o Render guarda os 7 últimos


def nome_arquivo(gerado_em: str) -> str:
    """Nome pela hora de Manaus (sem fuso no texto = já Manaus); ValueError se não for ISO."""
    d = datetime.fromisoformat(gerado_em)
    d = d.replace(tzinfo=MANAUS) if d.tzinfo is None else d.astimezone(MANAUS)
    return re.sub(r"[^0-9A-Za-z]", "", d.strftime("%Y%m%dT%H%M%S"))


def _int(v, lo, hi):
    return isinstance(v, int) and not isinstance(v, bool) and lo <= v <= hi


def _cartao_ok(c) -> bool:
    if not (isinstance(c, dict) and isinstance(c.get("titulo"), str) and isinstance(c.get("valor"), str)):
        return False
    aneis, faixa = c.get("aneis"), c.get("faixa")
    if aneis is not None and not (isinstance(aneis, list) and all(
            isinstance(a, list) and len(a) == 3 for a in aneis)):
        return False
    if faixa is not None and not (isinstance(faixa, list) and all(
            isinstance(f, list) and len(f) == 4 for f in faixa)):
        return False
    e = c.get("estados")
    if e is None:
        return True
    barras = e.get("barras") if isinstance(e, dict) else False
    return barras is None or (isinstance(barras, list) and all(
        isinstance(b, list) and len(b) == 5 for b in barras))


RE_UF = re.compile(r"^[A-Z]{2}$")
MAX_RECORTES = 30


def _recortes_erros(rec) -> str | None:
    """T-0014: visões prontas por estado (opcional). Só formato: o número vem pronto do PC."""
    if rec is None:
        return None
    if not isinstance(rec, dict):
        return "recortes precisa ser objeto"
    ufs = rec.get("uf") or {}
    if not isinstance(ufs, dict) or set(rec) - {"uf"}:
        return "recortes precisa ser {\"uf\": {...}}"
    if len(ufs) > MAX_RECORTES:
        return "recortes demais"
    for uf, v in ufs.items():
        cs = v.get("cartoes") if isinstance(v, dict) else None
        if not RE_UF.match(str(uf)) or not isinstance(cs, list) or not all(_cartao_ok(c) for c in cs):
            return f"recorte {str(uf)[:4]} inválido"
    return None


def _chave_proibida(o, nivel=0) -> str | None:
    """Chave de edição/tabela ou interna (_): o farol da web não carrega nada disso."""
    if nivel > 12:
        return "aninhado demais"
    if isinstance(o, dict):
        for k, v in o.items():
            if isinstance(k, str) and (k in PROIBIDAS or k.startswith("_")):
                return k[:20]
            achou = _chave_proibida(v, nivel + 1)
            if achou:
                return achou
    elif isinstance(o, list):
        for v in o:
            achou = _chave_proibida(v, nivel + 1)
            if achou:
                return achou
    return None


def _kpi_ok(k) -> bool:
    if not (isinstance(k, dict) and isinstance(k.get("rotulo"), str) and isinstance(k.get("valor"), str)):
        return False
    col = k.get("coluna")
    if col is not None and not (isinstance(col, str) and 1 <= len(col) <= 60):
        return False
    ln = k.get("linhas")
    if not (ln is None or (isinstance(ln, list) and all(isinstance(x, list) and len(x) >= 2 for x in ln))):
        return False
    e = k.get("estados")                         # barrinhas por estado no cartão (como o PC)
    if e is None:
        return True
    bs = e.get("barras") if isinstance(e, dict) else False
    return isinstance(bs, list) and len(bs) <= 30 and all(isinstance(b, list) and len(b) == 5 for b in bs)


def _kpis_ok(ks) -> bool:
    return isinstance(ks, list) and len(ks) <= 40 and all(_kpi_ok(k) for k in ks)


def _tabela_ok(b) -> bool:
    """Bloco tabela do farol: só formato; recusa coluna de cliente, CNPJ ou telefone (regra 6)."""
    cols, linhas = b.get("colunas"), b.get("linhas")
    if not (isinstance(cols, list) and 0 < len(cols) <= 20 and isinstance(linhas, list) and len(linhas) <= 500):
        return False
    for c in cols:
        nome = c.get("nome") if isinstance(c, dict) else c
        if not isinstance(nome, str) or render.coluna_proibida(nome):
            return False
    tot = b.get("total")
    return all(isinstance(x, list) for x in linhas) and (tot is None or isinstance(tot, list))


PARCIAIS_RIDS = ("pv_pedidos", "pl_entregas", "vc_visitas")
QUANDOS_PARCIAL = ("acum", "d1", "hoje")
# T-0021: CSVs de importação no Protheus (reversa de loja / separação de CD), mandados pelo robô
RE_CSV = re.compile(r"^\d{6}_\d{1,4}_[A-Z0-9]{1,30}_(BAPReversaLoja|BAPSeparacaoCD)\.csv$")
MAX_CSVS, MAX_CSV_BYTES, MAX_CSVS_TOTAL = 60, 200_000, 1_500_000
MAX_XLSX_B64 = 3_000_000                         # T-0038: o Exportar para o RH (xlsx em base64)
MAX_PNG_B64 = 3_000_000                          # por imagem (a do PC tem uns 100 a 400 KB)


def _b64(v, assinatura: bytes, teto: int):
    """O decodificador único dos anexos: os bytes do base64 (padrão, validate=True) se `v` tiver até `teto` caracteres
    e os bytes começarem com `assinatura`; senão None."""
    if not isinstance(v, str) or len(v) > teto:
        return None
    try:
        b = base64.b64decode(v, validate=True)
    except ValueError:
        return None
    return b if b[:len(assinatura)] == assinatura else None


def _parciais_erro(rid: str, p) -> str | None:
    """T-0026: imagens da parcial (PNG em base64, prontas no PC). Só formato: precisa ser PNG de verdade."""
    if p is None:
        return None
    if rid not in PARCIAIS_RIDS:
        return f"{rid}: parciais só em Pedidos, Entregas e Visita"
    if not isinstance(p, dict) or not p or set(p) - set(QUANDOS_PARCIAL):
        return f"{rid}: parciais precisa ser {{acum, d1, hoje}}"
    for q, v in p.items():
        if not (isinstance(v, dict) and set(v) == {"rotulo", "png"} and isinstance(v["rotulo"], str)
                and len(v["rotulo"]) <= 80 and isinstance(v["png"], str) and len(v["png"]) <= MAX_PNG_B64):
            return f"{rid}: parcial {q} inválida"
        if _b64(v["png"], b"\x89PNG\r\n\x1a\n", MAX_PNG_B64) is None:
            return f"{rid}: parcial {q} não é PNG"
    return None



# T-0038 (contrato §10.15): anexos do Farol de Metas. Inválido = DESCARTA SÓ O ANEXO (o farol é aceito).
MAX_PDF_B64, MAX_PDFS_TOTAL_B64, MAX_PDFS_ITENS = 2_000_000, 12_000_000, 80     # em caracteres base64 (§10.15.1)
RE_ID_PDF = re.compile(r"^p\d{2}$")
STATUS_ENVIO = ("enviado", "parcial", "falha", "sem_outlook", "em_andamento")


def _rotulo_ok(v) -> bool:
    """1 a 80 caracteres, sem "@" e sem 8 dígitos seguidos (depois de tirar . - espaço e parênteses): regra 6."""
    return (isinstance(v, str) and 1 <= len(v) <= 80 and "@" not in v
            and not re.search(r"\d{8}", re.sub(r"[.\-\s()]", "", v)))


RIDS_RH_EXPORT = ("vc_meta", "vc_painel")
RIDS_PDFS_PESSOAS = ("vc_meta", "pl_inadimplencia", "vc_planner")


def _rh_ok(rid: str, x):
    """Anexo `rh_export` {rotulo, xlsx}: vc_meta e vc_painel (§10.15.4/§10.15.6); devolve bytes do xlsx ou None."""
    if not (rid in RIDS_RH_EXPORT and isinstance(x, dict) and set(x) == {"rotulo", "xlsx"} and _rotulo_ok(x["rotulo"])):
        return None
    return _b64(x["xlsx"], b"PK\x03\x04", MAX_XLSX_B64)


def _pdfs_ok(rid: str, x):
    """Anexo `pdfs_pessoas` {rotulo, itens:[{id, rotulo, pdf}]}: vc_meta, pl_inadimplencia e vc_planner (§10.15.6)."""
    if not (rid in RIDS_PDFS_PESSOAS and isinstance(x, dict) and set(x) == {"rotulo", "itens"} and _rotulo_ok(x["rotulo"])
            and isinstance(x["itens"], list) and 0 < len(x["itens"]) <= MAX_PDFS_ITENS):
        return None
    out, total = {}, 0
    for it in x["itens"]:
        if not (isinstance(it, dict) and set(it) == {"id", "rotulo", "pdf"} and isinstance(it["id"], str)
                and RE_ID_PDF.match(it["id"]) and it["id"] not in out and _rotulo_ok(it["rotulo"])):
            return None
        b = _b64(it["pdf"], b"%PDF", MAX_PDF_B64)
        if b is None:
            return None
        out[it["id"]] = b
        total += len(it["pdf"])
    return out if total <= MAX_PDFS_TOTAL_B64 else None


def _envio_ok(rid: str, x) -> bool:
    """Chave `envio_parcial` {ultimo: {id, pedido_em, login_pediu, feito_em, status, enviados, sem_email, falhas}}."""
    if rid != "vc_meta" or not isinstance(x, dict) or set(x) != {"ultimo"}:
        return False
    u = x["ultimo"]
    if u is None:
        return True                                        # nunca houve envio: a chave presente já libera o botão
    if not isinstance(u, dict):
        return False
    if set(u) != {"id", "pedido_em", "login_pediu", "feito_em", "status", "enviados", "sem_email", "falhas"}:
        return False
    feito_ok = u["feito_em"] is None and u["status"] == "em_andamento"        # em andamento: ainda sem hora de término
    return (all(isinstance(u[k], str) and len(u[k]) <= 80 and "@" not in u[k] for k in ("id", "pedido_em", "login_pediu"))
            and (feito_ok or (isinstance(u["feito_em"], str) and len(u["feito_em"]) <= 80)) and u["status"] in STATUS_ENVIO and all(_int(u[k], 0, 100000) for k in ("enviados", "sem_email", "falhas")))


def _csvs_erro(rid: str, c) -> str | None:
    """T-0021: lista de {nome, conteudo}; nome no padrão do robô, texto UTF-8, tetos de tamanho. Só em Pedidos."""
    if c is None:
        return None
    if rid != "pv_pedidos":
        return f"{rid}: csvs_protheus só no Farol de Pedidos"
    if not isinstance(c, list) or len(c) > MAX_CSVS:
        return f"{rid}: csvs_protheus inválido"
    total, nomes = 0, set()
    for x in c:
        if not (isinstance(x, dict) and set(x) == {"nome", "conteudo"} and isinstance(x["nome"], str)
                and isinstance(x["conteudo"], str) and RE_CSV.match(x["nome"]) and x["nome"] not in nomes):
            return f"{rid}: csvs_protheus com item inválido"
        n = len(x["conteudo"].encode("utf-8"))
        total += n
        if n > MAX_CSV_BYTES or total > MAX_CSVS_TOTAL or "\x00" in x["conteudo"]:
            return f"{rid}: csvs_protheus grande demais"
        nomes.add(x["nome"])
    return None


# T-0036 (contrato §10.11.4): Excel de correção das Divergências (só admin), sem a coluna CLIENTE
MAX_CORRECAO_BYTES = 2_000_000
CORRECAO_COLUNAS = {
    "corrigir": ("CORRIGIR NO PROTHEUS", ("A1_FILIAL", "A1_COD", "A1_LOJA", "CIDADE", "UF", "A1_VEND ATUAL",
                                          "A1_VEND CORRETO", "VENDEDOR CORRETO", "SUPERVISOR", "STATUS PROTHEUS")),
    "analisar": ("ANALISAR", ("A1_FILIAL", "A1_COD", "A1_LOJA", "CIDADE", "UF", "VENDEDOR NO PLANNER",
                              "A1_VEND ATUAL", "SITUAÇÃO", "O QUE FAZER")),
}


def _correcao_erro(rid: str, c) -> str | None:
    """Formato do anexo `correcao`: {corrigir, analisar}, cada um só com titulo, colunas e linhas, tudo texto."""
    if c is None:
        return None
    if rid != "an_divergencias":
        return f"{rid}: correcao só nas Divergências"
    if not isinstance(c, dict) or set(c) != set(CORRECAO_COLUNAS):
        return f"{rid}: correcao precisa ser {{corrigir, analisar}}"
    for k, (titulo, nomes) in CORRECAO_COLUNAS.items():
        t = c[k]
        if not (isinstance(t, dict) and set(t) == {"titulo", "colunas", "linhas"} and t["titulo"] == titulo
                and isinstance(t["colunas"], list) and isinstance(t["linhas"], list)):
            return f"{rid}: correcao.{k} inválida"
        if len(t["colunas"]) != len(nomes) or not all(
                isinstance(x, dict) and set(x) <= {"nome", "tipo", "oculta"} and x.get("nome") == n
                and x.get("tipo") == "texto" and not x.get("oculta") for x, n in zip(t["colunas"], nomes)):
            return f"{rid}: correcao.{k} com colunas fora da lista"       # sem CLIENTE (RN-GER-011)
        if not all(isinstance(ln, list) and len(ln) == len(nomes)
                   and all(v is None or (isinstance(v, str) and len(v) <= 500) for v in ln) for ln in t["linhas"]):
            return f"{rid}: correcao.{k} com linha inválida"
    if len(json_compacto(c)) > MAX_CORRECAO_BYTES:
        return f"{rid}: correcao grande demais"
    return None


def _painel_erro(rid: str, painel) -> str | None:
    """Blocos do painel (farol, aba do Painel Executivo, recorte por estado): só formato."""
    bl = painel.get("blocos") if isinstance(painel, dict) else None
    if not (isinstance(bl, list) and len(bl) <= 30 and all(isinstance(b, dict) and isinstance(b.get("tipo"), str) for b in bl)):
        return f"{rid}: painel.blocos inválido"
    for b in bl:
        if b["tipo"] == "tabela" and not _tabela_ok(b):
            return f"{rid}: bloco tabela inválido ou com coluna de cliente/CNPJ/telefone"
        if b["tipo"] == "placar" and not (isinstance(b.get("cartoes"), list) and len(b["cartoes"]) <= 30 and all(
                isinstance(c, dict) and isinstance(c.get("farol"), str) for c in b["cartoes"])):
            return f"{rid}: bloco placar inválido"
    return None


def _corpo_erro(rid: str, c, com_tabelas: bool = False) -> str | None:
    """T-0022: `kpis` + `painel` (+ `insights_painel`, + `tabelas` no Farol de Metas) de uma aba do Painel Executivo
    ou de um recorte por estado. Chave de edição ou interna nunca entra."""
    if not isinstance(c, dict):
        return f"{rid}: recorte inválido"
    extras = {"kpis", "painel", "insights_painel", "titulo", "so_bap", "avisos", "recortes"} | ({"tabelas"} if com_tabelas else set())
    if set(c) - extras:
        return f"{rid}: chave não aceita: {sorted(set(c) - extras)[0][:20]}"
    achou = _chave_proibida({k: v for k, v in c.items() if k not in ("recortes", "tabelas")})
    if achou:
        return f"{rid}: chave não aceita na web: {achou}"
    if not _kpis_ok(c.get("kpis")):
        return f"{rid}: kpis inválidos"
    erro = _painel_erro(rid, c.get("painel"))
    if erro:
        return erro
    ins = c.get("insights_painel")
    if ins is not None and not (isinstance(ins, list) and len(ins) <= 40 and all(
            isinstance(x, list) and len(x) >= 2 and isinstance(x[1], str) for x in ins)):
        return f"{rid}: insights_painel inválido"
    return None


def _recortes_meta_erro(rid: str, rec) -> str | None:
    """Recortes por estado do Farol de Metas: cada estado leva cartões, painel e as abas de tabela dele."""
    if not isinstance(rec, dict) or len(rec) > MAX_RECORTES:
        return f"{rid}: recortes inválidos"
    for uf, v in rec.items():
        if not RE_UF.match(str(uf)):
            return f"{rid}: recorte {str(uf)[:4]} inválido"
        erro = _corpo_erro(f"{rid}.{uf}", v, com_tabelas=True)
        if erro:
            return erro
        if "tabelas" in v:
            er = tabelas.validar(rid, {"tabelas": v["tabelas"]})
            if er:
                return f"{rid}.{uf}: {er[0]}"
    return None


def _paineis_erros(k: str, ps) -> list[str]:
    """T-0022: `paineis` do vc_painel = as 9 abas de painel, na forma do farol."""
    if not isinstance(ps, dict):
        return [f"{k}: paineis precisa ser objeto"]
    validos = dict(render.PAINEIS)
    for chave, a in ps.items():
        if chave not in validos:
            return [f"{k}.paineis: aba não aceita: {str(chave)[:20]}"]
        if not (isinstance(a, dict) and isinstance(a.get("titulo"), str)):
            return [f"{k}.paineis.{chave}: titulo ausente"]
        erro = _corpo_erro(f"{k}.paineis.{chave}", a)
        if erro:
            return [erro]
        if a.get("so_bap") is not None and not isinstance(a["so_bap"], bool):
            return [f"{k}.paineis.{chave}: so_bap inválido"]
        av = a.get("avisos")
        if av is not None and not (isinstance(av, list) and all(isinstance(x, str) for x in av)):
            return [f"{k}.paineis.{chave}: avisos inválidos"]
        rec = a.get("recortes")
        if rec is not None:
            if not isinstance(rec, dict) or len(rec) > MAX_RECORTES:
                return [f"{k}.paineis.{chave}: recortes inválidos"]
            for uf, v in rec.items():
                erro = _corpo_erro(f"{k}.paineis.{chave}.{str(uf)[:4]}", v)
                if not RE_UF.match(str(uf)) or erro:
                    return [erro or f"{k}.paineis.{chave}: recorte {str(uf)[:4]} inválido"]
    return []


def validar_farol(rid: str, r) -> list[str]:
    """Forma "farol" (T-0017): só formato; kpis e blocos vêm prontos do PC (contrato §8)."""
    if not isinstance(r, dict) or r.get("forma") != "farol":
        return [f"{rid}: forma precisa ser farol"]
    # §10.6 (tabelas e cobranca do pl_inadimplencia) e §10.7 (tabelas dos outros três faróis)
    erros_t = tabelas.validar(rid, r) if rid in tabelas.RIDS else cobranca.validar(rid, r)
    if erros_t:
        return erros_t
    achou = _chave_proibida({k: v for k, v in r.items()
                             if k not in ("tabelas", "cobranca") and not (rid == "vc_meta" and k == "recortes")})
    if achou:
        return [f"{rid}: chave não aceita na web: {achou}"]
    if not isinstance(r.get("titulo"), str):
        return [f"{rid}: titulo ausente"]
    if not _kpis_ok(r.get("kpis")):
        return [f"{rid}: kpis inválidos"]
    erro = _painel_erro(rid, r.get("painel"))
    if erro:
        return [erro]
    if r.get("kpis_faixa") is not None and not isinstance(r["kpis_faixa"], bool):
        return [f"{rid}: kpis_faixa inválido"]
    ins = r.get("insights_painel")
    if ins is not None and not (isinstance(ins, list) and len(ins) <= 40 and all(
            isinstance(x, list) and len(x) >= 2 and isinstance(x[1], str) for x in ins)):
        return [f"{rid}: insights_painel inválido"]
    av = r.get("avisos")
    if av is not None and not (isinstance(av, list) and all(isinstance(a, str) for a in av)):
        return [f"{rid}: avisos inválidos"]
    if r.get("baixado_em") is not None and not isinstance(r["baixado_em"], str):
        return [f"{rid}: baixado_em inválido"]
    e_par = (_parciais_erro(rid, r.get("parciais")) or _csvs_erro(rid, r.get("csvs_protheus"))
             or _correcao_erro(rid, r.get("correcao")))
    if e_par:
        return [e_par]
    if "parametros_edicao" in r and r["parametros_edicao"] is not None:
        if rid != "vc_champions":
            return [f"{rid}: parametros_edicao só nas Campanhas BAP"]
        from . import edicoes
        e_cfg = edicoes.erro_parametros_pacote(r["parametros_edicao"])
        if e_cfg:
            return [f"{rid}: {e_cfg}"]
    rec = r.get("recortes")
    if rec is not None and rid == "vc_meta":
        erro = _recortes_meta_erro(rid, rec)
        return [erro] if erro else []
    if rec is not None:
        if not isinstance(rec, dict) or len(rec) > MAX_RECORTES:
            return [f"{rid}: recortes inválidos"]
        for uf, v in rec.items():
            if not RE_UF.match(str(uf)) or not isinstance(v, dict) or not _kpis_ok(v.get("kpis")):
                return [f"{rid}: recorte {str(uf)[:4]} inválido"]
    return []


def validar_topo(c) -> list[str]:
    """T-0035: o topo do pacote (versao_contrato, gerado_em, ano, mes); vale nos formatos 1 e 2."""
    erros: list[str] = []
    if not isinstance(c, dict):
        return ["o corpo precisa ser um objeto JSON"]
    if isinstance(c.get("versao_contrato"), bool) or not isinstance(c.get("versao_contrato"), (int, str)):
        erros.append("versao_contrato ausente")
    ge = c.get("gerado_em")
    try:
        if not isinstance(ge, str) or len(ge) > 40:
            raise ValueError
        datetime.fromisoformat(ge)
        if not nome_arquivo(ge):
            raise ValueError
    except ValueError:
        erros.append("gerado_em precisa ser data ISO 8601")
    if not _int(c.get("ano"), 2000, 2100):
        erros.append("ano inválido")
    if not _int(c.get("mes"), 1, 12):
        erros.append("mes inválido")
    return erros


def _abas_erros(k: str, abas) -> list[str]:
    """As abas RRM (resultado, produtividade, por dia útil) do `vc_painel` e do `mes_anterior`."""
    erros: list[str] = []
    if not isinstance(abas, dict):
        return [f"{k}: abas ausente"]
    for chave, visao in ABAS:
        a = abas.get(chave)
        if a is None and chave in render.ABAS_OPCIONAIS:
            continue                       # T-0022: robô antigo, sem a aba por dia útil
        if not isinstance(a, dict) or not isinstance(a.get("titulo"), str):
            erros.append(f"{k}.abas.{chave}: ausente")
            continue
        bl = (a.get("painel") or {}).get("blocos") if isinstance(a.get("painel"), dict) else None
        b = bl[0] if isinstance(bl, list) and bl and isinstance(bl[0], dict) else {}
        d = b.get("dados")
        if b.get("tipo") != "rrm" or b.get("visao") != visao or not isinstance(d, dict):
            erros.append(f"{k}.abas.{chave}: painel.blocos[0] precisa ser rrm/{visao} com dados")
            continue
        if d.get("sub") is not None and not isinstance(d.get("sub"), dict):
            erros.append(f"{k}.abas.{chave}: sub precisa ser objeto")
            continue
        cs = d.get(visao)
        if not isinstance(cs, list) or not cs or not all(_cartao_ok(c) for c in cs):
            erros.append(f"{k}.abas.{chave}: cartões inválidos")
            continue
        er = _recortes_erros(a.get("recortes"))
        if er:
            erros.append(f"{k}.abas.{chave}: {er}")
    return erros


def validar_relatorio(k, r) -> list[str]:
    """T-0035: a regra de um relatório do pacote (o corpo do laço do formato 1), farol a farol."""
    if not aceito(k):
        return [f"relatório não aceito: {str(k)[:40]}"]
    if k == RID_SERIE:
        erro = validar_serie(r)
        return [f"{k}: {erro}"] if erro else []
    if k == RID_CADASTROS:
        from . import cadastros_analista
        erro = cadastros_analista.validar_pacote(r)
        return [f"{k}: {erro}"] if erro else []
    m_mes = RE_MES_RID.fullmatch(k) if isinstance(k, str) else None
    if m_mes:
        erro = validar_mes_historico(r, int(m_mes.group(1)), int(m_mes.group(2)))
        return [f"{k}: {erro}"] if erro else []
    if k in FAROIS:
        return validar_farol(k, r)
    erros: list[str] = []
    if not isinstance(r, dict) or not isinstance(r.get("titulo"), str):
        return [f"{k}: titulo ausente"]
    abas = r.get("abas")
    if not isinstance(abas, dict):
        return [f"{k}: abas ausente"]
    erros += _abas_erros(k, abas)
    if r.get("paineis") is not None:
        erros += _paineis_erros(k, r["paineis"])
    return erros


def validar(c) -> list[str]:
    """Formato 1: o pacote inteiro = o topo mais cada relatório (mesmo corte de 10 erros)."""
    if not isinstance(c, dict):
        return ["o corpo precisa ser um objeto JSON"]
    erros = validar_topo(c)
    rels = c.get("relatorios")
    if not isinstance(rels, dict) or not rels:
        return erros + ["relatorios ausente"]
    for k, r in rels.items():
        erros += validar_relatorio(k, r)
    return erros[:10]


# ---------------------------------------------------------------------------------------------
# T-0039 (contrato §10.14): supervisor, mês anterior fechado e rótulo do mês no `vc_painel`
# ---------------------------------------------------------------------------------------------
MESES_CURTOS = ("JAN", "FEV", "MAR", "ABR", "MAI", "JUN", "JUL", "AGO", "SET", "OUT", "NOV", "DEZ")
RE_ROTULO = re.compile(r"^(JAN|FEV|MAR|ABR|MAI|JUN|JUL|AGO|SET|OUT|NOV|DEZ)/\d{4}$")
PAINEIS_SUPERVISOR = ("resumo", "faturamento", "volume", "positivacao", "itens", "markup")   # = _PAINEIS_UF_WEB do robô
SUPERVISOR_MAX = 60                                  # caracteres do nome (contrato §10.14.1)
# Avisos da web quando ela mesma tira uma chave nova por erro (sem dado pessoal e sem nome de supervisor)
AVISO_SUPERVISOR_RECUSADO = "Filtro por supervisor fora desta atualização (dados inválidos). Veja no PC."
AVISO_MES_ANTERIOR_RECUSADO = "Mês anterior fora desta atualização (dados inválidos). Veja no PC."
_MA_CHAVES = ("ano", "mes", "fechado", "rotulo", "montado_em", "abas", "paineis", "avisos", "supervisores", "por_supervisor")


def mes_do_pacote(rel: dict) -> tuple[int, int] | None:
    """(ano, mês) que as abas RRM do `vc_painel` trazem em `dados`; None se nenhuma trouxer."""
    for a in (rel.get("abas") or {}).values():
        try:
            d = a["painel"]["blocos"][0]["dados"]
        except (KeyError, IndexError, TypeError):
            continue
        if isinstance(d, dict) and type(d.get("ano")) is int and type(d.get("mes")) is int and 1 <= d["mes"] <= 12:
            return d["ano"], d["mes"]
    return None


def mes_anterior_de(ano: int, mes: int) -> tuple[int, int]:
    return (ano - 1, 12) if mes == 1 else (ano, mes - 1)


def _supervisores_limpos(bloco: dict) -> bool:
    """Confere `supervisores` + `por_supervisor` de um bloco (o `vc_painel` ou o `mes_anterior`) e tira SÓ o que está
    errado: o supervisor com erro sai das duas chaves; sem nenhum, as duas chaves saem. Devolve True se tirou algo.
    Nunca escreve o nome do supervisor em log ou mensagem."""
    if "supervisores" not in bloco and "por_supervisor" not in bloco:
        return False
    sups, por = bloco.get("supervisores"), bloco.get("por_supervisor")
    paineis = bloco.get("paineis") if isinstance(bloco.get("paineis"), dict) else {}
    if not (isinstance(sups, list) and 0 < len(sups) <= MAX_RECORTES and isinstance(por, dict)
            and all(isinstance(s, str) and 1 <= len(s) <= SUPERVISOR_MAX and not s.startswith("_") for s in sups)
            and len(set(sups)) == len(sups)):
        bloco.pop("supervisores", None)
        bloco.pop("por_supervisor", None)
        return True
    bons, tirou = {}, False
    for s in sups:
        corpo = por.get(s)
        ok = isinstance(corpo, dict) and set(corpo) == {"paineis"} and isinstance(corpo["paineis"], dict) and bool(corpo["paineis"])
        for chave, c in (corpo["paineis"].items() if ok else []):
            base = paineis.get(chave)
            if chave not in PAINEIS_SUPERVISOR or not isinstance(base, dict) or base.get("so_bap") is True \
                    or _corpo_erro(f"por_supervisor.{chave}", c):
                ok = False
                break
        if ok:
            bons[s] = corpo
        else:
            tirou = True
    tirou = tirou or set(por) - set(sups) != set()
    if not bons:
        bloco.pop("supervisores", None)
        bloco.pop("por_supervisor", None)
        return True
    bloco["supervisores"] = list(bons)
    bloco["por_supervisor"] = bons
    return tirou


def _mes_anterior_erro(ma, esperado: tuple[int, int] | None) -> str | None:
    """Só o `mes_anterior` (o resto do `vc_painel` fica). Validado por `abas` e `paineis`, como o `vc_painel`, sem exigir `titulo`."""
    if not isinstance(ma, dict) or not isinstance(esperado, tuple) or len(esperado) != 2 \
            or not _int(esperado[0], 2000, 2100) or not _int(esperado[1], 1, 12):
        return "inválido"
    if ma.get("fechado") is not True or "mes_anterior" in ma:
        return "inválido"
    if (ma.get("ano"), ma.get("mes")) != esperado or type(ma.get("ano")) is not int or type(ma.get("mes")) is not int:
        return "fora do mês anterior"
    if ma.get("rotulo") != f"{MESES_CURTOS[esperado[1] - 1]}/{esperado[0]}":
        return "rótulo inválido"
    if not _montado_ok(ma.get("montado_em")):
        return "montado_em inválido"
    if _chave_proibida({k: v for k, v in ma.items() if k not in ("abas", "paineis", "por_supervisor")}):
        return "chave não aceita"
    erros = _abas_erros("mes_anterior", ma.get("abas"))
    if ma.get("paineis") is not None:
        erros += _paineis_erros("mes_anterior", ma["paineis"])
    if erros:
        return "abas ou painéis inválidos"
    if ma.get("avisos") is not None and not (isinstance(ma["avisos"], list) and all(isinstance(x, str) for x in ma["avisos"])):
        return "avisos inválidos"
    return None


# ---------------------------------------------------------------------------------------------
# T-0069 (contrato §10.14.8 a §10.14.14, ADR 0006): filtro de tempo, realizado nos cartões, histórico e série
# Erro numa chave nova tira SÓ ela (ou só o `tempo` daquele corpo), com o aviso dela. Pacote antigo segue válido.
# ---------------------------------------------------------------------------------------------
VERSAO_TEMPO = 1
AVISO_TEMPO_RECUSADO = "Filtro de tempo incompleto nesta atualização (dados inválidos). Veja no PC."
AVISO_SERIE_RECUSADA = "Intervalo de datas fora desta atualização (dados inválidos). Veja no PC."
AVISO_HISTORICO_RECUSADO = "Histórico de {lista} fora desta atualização (dados inválidos). Veja no PC."
AVISO_SEM_NOTA_NO_MES = "Ainda sem faturamento em {mes_atual}."          # uma constante só: abertura em Mês anterior e Mês atual à mão
RE_ISO = re.compile(r"^\d{4}-\d{2}-\d{2}$")
RE_MES_CAL = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")
RE_IND = re.compile(r"^(res|prod|du)\.[a-z0-9_]{1,30}$")
SERIE_INDICADORES_MAX, SERIE_LINHAS_MAX, SERIE_DIAS_MAX, ID_MAX = 60, 400_000, 450, 10_000_000
_LARG_LINHA = {"soma": 3, "razao": 4, "distintos_positivos": 4, "distintos": 3}


def _num(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def _data(v):
    try:
        return date.fromisoformat(v) if isinstance(v, str) and RE_ISO.fullmatch(v) else None
    except ValueError:
        return None


def _montado_ok(v) -> bool:
    try:
        return datetime.fromisoformat(str(v)).utcoffset() == timedelta(hours=-4)
    except (TypeError, ValueError):
        return False


def _valor_ok(v, nulo_ok=False) -> bool:
    if v is None:
        return nulo_ok
    return isinstance(v, dict) and (v.get("valor") is None or _num(v["valor"])) and isinstance(v.get("texto"), str) \
        and len(v["texto"]) <= 40


def validar_tempo_cartao(t, fechado: bool) -> str | None:
    """§10.14.8 + §10.14.14. Devolve o motivo do erro (sem dado pessoal) ou None."""
    if not isinstance(t, dict):
        return "inválido"
    if _chave_proibida(t):
        return "chave proibida"
    if not isinstance(t.get("titulo"), str) or not _valor_ok(t.get("realizado")):
        return "sem realizado"
    if not _valor_ok(t.get("projecao"), True) or not _valor_ok(t.get("meta"), True):
        return "valor inválido"
    if fechado and t.get("projecao") is not None:
        return "projeção em mês fechado"
    a = t.get("ating")
    if a is not None and not (_num(a) and 0 <= a <= 1000):
        return "ating fora de 0 a 1000"
    if t.get("grupo") not in ("A", "B") or not _int(t.get("du"), 0, 31) or not isinstance(t.get("periodo", ""), str):
        return "grupo, du ou período"
    comp = t.get("comparativo", [])
    if not isinstance(comp, list) or len(comp) > 3:
        return "comparativo"
    for c in comp:
        if not (isinstance(c, dict) and isinstance(c.get("rotulo"), str) and _int(c.get("ano"), 2000, 2100)
                and _int(c.get("mes"), 1, 12) and isinstance(c.get("texto"), str) and isinstance(c.get("var"), str)
                and c.get("tom", "") in ("ok", "atencao", "alerta", "") and (c.get("valor") is None or _num(c["valor"]))):
            return "item do comparativo"
        ate_du, ate_data = c.get("ate_du"), c.get("ate_data")
        if ate_du is not None and not _int(ate_du, 0, 31):
            return "ate_du"
        if ate_data is not None:
            d = _data(ate_data)
            if d is None or (d.year, d.month) != (c["ano"], c["mes"]):
                return "ate_data fora do mês"
    return None


def _listas_de_cartoes(corpo: dict):
    """As listas de cartões RRM de um corpo (as 3 abas e os recortes por estado)."""
    for chave, visao in ABAS:
        a = (corpo.get("abas") or {}).get(chave)
        if not isinstance(a, dict):
            continue
        try:
            d = a["painel"]["blocos"][0]["dados"]
        except (KeyError, IndexError, TypeError):
            continue
        if isinstance(d, dict) and isinstance(d.get(visao), list):
            yield d[visao]
        for r in ((a.get("recortes") or {}).get("uf") or {}).values() if isinstance(a.get("recortes"), dict) else []:
            if isinstance(r, dict) and isinstance(r.get("cartoes"), list):
                yield r["cartoes"]


def _tempo_cartoes_limpos(corpo: dict, fechado: bool) -> bool:
    """Um `tempo` de cartão inválido: o corpo inteiro volta ao jeito da T-0039 (tira o `tempo` de TODOS os cartões dele).
    True se tirou."""
    listas = list(_listas_de_cartoes(corpo))
    if not any(isinstance(c, dict) and "tempo" in c for ls in listas for c in ls):
        return False
    if any(isinstance(c, dict) and "tempo" in c and validar_tempo_cartao(c["tempo"], fechado) for ls in listas for c in ls):
        for ls in listas:
            for c in ls:
                if isinstance(c, dict):
                    c.pop("tempo", None)
        return True
    return False


def _tirar_tempo_cartoes(corpo: dict) -> None:
    for ls in _listas_de_cartoes(corpo):
        for c in ls:
            if isinstance(c, dict):
                c.pop("tempo", None)


def validar_tempo_topo(t) -> str | None:
    """§10.14.9 + §10.14.14. A conta de DU do calendário tem de bater (seg a sex menos os feriados)."""
    if not isinstance(t, dict) or not _int(t.get("versao_tempo"), 1, 1000):
        return "inválido"
    if _chave_proibida(t):
        return "chave proibida"
    if t["versao_tempo"] > VERSAO_TEMPO:
        return "versão"
    if _data(t.get("hoje")) is None or _data(t.get("dados_ate_a")) is None or _data(t.get("dados_ate_b")) is None:
        return "datas"
    du = t.get("du")
    if not (isinstance(du, dict) and all(_int(du.get(k), 0, 31) for k in ("mes", "passados_a", "fechados_b"))):
        return "du"
    pn = t.get("primeira_nota_do_mes")
    if pn is not None and _data(pn) is None:
        return "primeira nota"
    cal = t.get("calendario")
    if not isinstance(cal, dict) or not cal or len(cal) > 16:
        return "calendário"
    for k, item in cal.items():
        if not (isinstance(k, str) and RE_MES_CAL.fullmatch(k) and isinstance(item, dict) and _int(item.get("du"), 0, 31)
                and isinstance(item.get("feriados"), list)):
            return "calendário"
        ano, mes = int(k[:4]), int(k[5:])
        fer = [_data(x) for x in item["feriados"]]
        if any(d is None or (d.year, d.month) != (ano, mes) for d in fer):
            return "feriado fora do mês"
        fim = date(ano, mes, calendar.monthrange(ano, mes)[1])
        if intervalo.du_intervalo(date(ano, mes, 1), fim, {k: {"feriados": [d.isoformat() for d in fer]}}) != item["du"]:
            return "DU não bate com o Planner"
    iv = t.get("intervalo")
    if iv is not None and not (isinstance(iv, dict) and _int(iv.get("meses_max"), 1, 12) and _data(iv.get("de")) is not None
                               and _data(iv.get("ate")) is not None and _data(iv["de"]) <= _data(iv["ate"])):
        return "intervalo"
    return None


def validar_historico_meses(h, ano: int, mes: int) -> str | None:
    """§10.14.11: do mais novo ao mais velho, sem repetir, todos antes do mês do pacote, no máximo 13; o `rid` só é nulo no M−1."""
    if not isinstance(h, list) or len(h) > 13:
        return "lista"
    ultimo, m1 = ano * 12 + mes - 1, mes_anterior_de(ano, mes)
    for it in h:
        if not (isinstance(it, dict) and _int(it.get("ano"), 2000, 2100) and _int(it.get("mes"), 1, 12) and it.get("fechado") is True
                and _int(it.get("du"), 0, 31) and _montado_ok(it.get("montado_em"))):
            return "item"
        pos = it["ano"] * 12 + it["mes"] - 1
        if pos >= ultimo or pos < 0:
            return "mês fora do intervalo"
        ultimo = pos
        if it.get("rotulo") != f"{MESES_CURTOS[it['mes'] - 1]}/{it['ano']}":
            return "rótulo"
        rid = it.get("rid")
        if (it["ano"], it["mes"]) == m1 and rid is not None:
            return "o M−1 não leva rid"
        if rid is None:
            if (it["ano"], it["mes"]) != m1:
                return "rid nulo fora do M−1"
        elif rid != f"vc_painel_mes_{it['ano']}_{it['mes']:02d}":
            return "rid"
    return None


def _limpar_tempo(rel: dict, log_: list[str]) -> list[str]:
    """As chaves novas do `vc_painel` (§10.14.14): cada erro tira só a chave dele. Devolve os avisos."""
    avisos: list[str] = []
    if "tempo" in rel:
        erro = validar_tempo_topo(rel["tempo"])
        if erro == "versão":                       # web mais velha que o PC: ignora o tempo inteiro, sem aviso
            del rel["tempo"]
            _tirar_tempo_cartoes(rel)
            rel.pop("historico_meses", None)
        elif erro:
            del rel["tempo"]
            avisos.append(AVISO_TEMPO_RECUSADO)
            log_.append(f"vc_painel: tempo do topo fora ({erro})")
    if _tempo_cartoes_limpos(rel, False):
        avisos.append(AVISO_TEMPO_RECUSADO)
        log_.append("vc_painel: tempo dos cartões tirado")
    if "historico_meses" in rel:
        pac = mes_do_pacote(rel)
        erro = validar_historico_meses(rel["historico_meses"], *pac) if pac else "sem mês"
        if erro or "tempo" not in rel:
            del rel["historico_meses"]
            if erro:
                avisos.append(AVISO_HISTORICO_RECUSADO.format(lista="meses anteriores"))
                log_.append(f"vc_painel: historico_meses fora ({erro})")
    return avisos


def limpar_mes(corpo: dict) -> list[str]:
    """Corpo de um `vc_painel_mes_*` (já validado): supervisor e `tempo` com erro saem sozinhos; só as chaves do mês ficam."""
    log_: list[str] = []
    for k in [k for k in corpo if k not in _MA_CHAVES and k != "titulo"]:
        del corpo[k]
    avisos: list[str] = []
    if _supervisores_limpos(corpo):
        avisos.append(AVISO_SUPERVISOR_RECUSADO)
        log_.append("mes do histórico: supervisor tirado")
    if _tempo_cartoes_limpos(corpo, True):
        avisos.append(AVISO_TEMPO_RECUSADO)
        log_.append("mes do histórico: tempo dos cartões tirado")
    if avisos:
        corpo["avisos"] = [*(corpo.get("avisos") or []), *dict.fromkeys(avisos)]
    return log_


def validar_mes_historico(corpo, ano: int, mes: int) -> str | None:
    """§10.14.11: o `rid` casa o `ano`/`mes` do corpo; o resto é o do `mes_anterior` (`_mes_anterior_erro`)."""
    if not isinstance(corpo, dict) or not isinstance(corpo.get("titulo"), str):
        return "titulo ausente"
    if "historico_meses" in corpo or "tempo" in corpo:
        return "chave aninhada"
    sem_titulo = {k: v for k, v in corpo.items() if k != "titulo"}
    return _mes_anterior_erro(sem_titulo, (ano, mes))


def validar_serie(s) -> str | None:
    """§10.14.10: a série diária. Qualquer erro recusa a série inteira. Só números nas `linhas`; nunca texto."""
    if not isinstance(s, dict) or not isinstance(s.get("titulo"), str):
        return "titulo ausente"
    if _chave_proibida(s):
        return "chave proibida"
    if not _int(s.get("versao_serie"), 1, 1000) or s["versao_serie"] > intervalo.VERSAO_SERIE:
        return "versão da série"
    de, ate, ate_b = _data(s.get("de")), _data(s.get("ate")), _data(s.get("ate_b"))
    if None in (de, ate, ate_b) or not _int(s.get("ano"), 2000, 2100) or not _int(s.get("mes"), 1, 12):
        return "datas"
    if not 0 <= (ate - de).days <= SERIE_DIAS_MAX:
        return "período"
    ufs = s.get("ufs")
    if not (isinstance(ufs, list) and len(ufs) <= 10 and all(isinstance(u, str) and (u == "" or RE_UF.match(u)) for u in ufs)):
        return "ufs"
    inds = s.get("indicadores")
    if not isinstance(inds, dict) or not inds or len(inds) > SERIE_INDICADORES_MAX:
        return "indicadores"
    dias, total = (ate - de).days, 0
    for k, ind in inds.items():
        if not (isinstance(k, str) and RE_IND.fullmatch(k) and isinstance(ind, dict) and isinstance(ind.get("titulo"), str)):
            return "indicador"
        tipo = ind.get("tipo")
        if tipo == "sem_intervalo":
            continue
        if tipo not in intervalo.TIPOS or ind.get("grupo") not in ("A", "B") or ind.get("formato") not in intervalo.FORMATOS:
            return "tipo, grupo ou formato"
        if ind.get("de") is not None and _data(ind["de"]) is None:
            return "de do indicador"
        if ind.get("bom", "maior") not in ("maior", "menor"):
            return "bom"
        if tipo in ("divisao", "por_du"):
            for ref in ((ind.get("num"), ind.get("den")) if tipo == "divisao" else (ind.get("base"),)):
                if not isinstance(ref, str) or ref not in inds:
                    return "referência"
            continue
        if tipo == "razao" and ind.get("escala") is not None and not _num(ind["escala"]):
            return "escala"
        linhas, larg = ind.get("linhas"), _LARG_LINHA[tipo]
        if not isinstance(linhas, list):
            return "linhas"
        total += len(linhas)
        if total > SERIE_LINHAS_MAX:
            return "linhas demais"
        for ln in linhas:
            if not (isinstance(ln, list) and len(ln) == larg and all(_num(x) for x in ln)):
                return "linha"
            if not (_int(ln[0], 0, dias) and _int(ln[1], 0, len(ufs) - 1)):
                return "dia ou uf"
            if tipo in ("distintos_positivos", "distintos") and not _int(ln[2], 1, ID_MAX):
                return "id"
    estado: dict[str, int] = {}

    def _tem_ciclo(nome: str) -> bool:
        st = estado.get(nome, 0)
        if st == 1:
            return True
        if st == 2:
            return False
        estado[nome] = 1
        ind_ = inds.get(nome) or {}
        t_ = ind_.get("tipo")
        refs = (ind_.get("num"), ind_.get("den")) if t_ == "divisao" else ((ind_.get("base"),) if t_ == "por_du" else ())
        if any(isinstance(r, str) and _tem_ciclo(r) for r in refs):
            return True
        estado[nome] = 2
        return False

    if any(_tem_ciclo(k) for k in inds):
        return "ciclo"
    return None





def limpar_painel(rel: dict) -> list[str]:
    """Contrato §10.14: confere as chaves novas do `vc_painel` (`rotulo`, `supervisores`, `por_supervisor`, `mes_anterior`) e
    tira SÓ a que estiver errada, com aviso em `avisos` da competência afetada. Pacote sem elas segue como antes. Devolve as
    linhas de log (sem nome de supervisor)."""
    log_: list[str] = []
    avisos: list[str] = []
    if "rotulo" in rel and not (isinstance(rel["rotulo"], str) and RE_ROTULO.match(rel["rotulo"])):
        del rel["rotulo"]
        log_.append("vc_painel: rotulo inválido")
    if _supervisores_limpos(rel):
        avisos.append(AVISO_SUPERVISOR_RECUSADO)
        log_.append("vc_painel: supervisor tirado")
    avisos += _limpar_tempo(rel, log_)                            # T-0069: tempo do topo e dos cartões, historico_meses
    if "mes_anterior" in rel:
        ma = rel["mes_anterior"]
        pac = mes_do_pacote(rel)
        erro = _mes_anterior_erro(ma, mes_anterior_de(*pac) if pac else None)
        if erro:
            del rel["mes_anterior"]
            avisos.append(AVISO_MES_ANTERIOR_RECUSADO)
            log_.append(f"vc_painel: mes_anterior fora ({erro})")
        else:
            rel["mes_anterior"] = ma = {k: v for k, v in ma.items() if k in _MA_CHAVES}
            if _supervisores_limpos(ma):
                anteriores = ma.get("avisos") or []
                if AVISO_SUPERVISOR_RECUSADO not in anteriores:
                    ma["avisos"] = [*anteriores, AVISO_SUPERVISOR_RECUSADO]
                log_.append("mes_anterior: supervisor tirado")
            if _tempo_cartoes_limpos(ma, True):
                anteriores = ma.get("avisos") or []
                if AVISO_TEMPO_RECUSADO not in anteriores:
                    ma["avisos"] = [*anteriores, AVISO_TEMPO_RECUSADO]
                log_.append("mes_anterior: tempo dos cartões tirado")
    if avisos:
        rel["avisos"] = [*(rel.get("avisos") or []), *dict.fromkeys(avisos)]
    return log_


def _sem_internas(o):
    """Chaves com _ são internas do contrato (§10, item 2): nunca guardadas."""
    if isinstance(o, dict):
        return {k: _sem_internas(v) for k, v in o.items()
                if not (isinstance(k, str) and k.startswith("_"))}
    if isinstance(o, list):
        return [_sem_internas(v) for v in o]
    return o


def _enxuto(corpo: dict) -> dict:
    """Guarda só o que a tela lê: por aba, os cartões da visão, `sub`, `como_ler`, avisos."""
    for rel in corpo["relatorios"].values():
        if rel.get("forma") == "farol":
            continue                                   # farol já vem enxuto do PC
        for chave, visao in ABAS:
            a = rel["abas"].get(chave)
            if a is None:
                continue
            d = a["painel"]["blocos"][0]["dados"]
            a["painel"]["blocos"][0]["dados"] = {
                visao: d[visao], "sub": {visao: (d.get("sub") or {}).get(visao, "")},
                "como_ler": d.get("como_ler", ""), "avisos": d.get("avisos", []),
                "ano": d.get("ano"), "mes": d.get("mes")}
            a.pop("diretor", None)
    return corpo


# ---------------------------------------------------------------------------------------------
# T-0035 (ADR 0003, contrato §10.8): um arquivo por farol e um índice; a web lê do disco sob demanda
# ---------------------------------------------------------------------------------------------
RE_LOTE = re.compile(r"^\d{8}T\d{6}$")
RE_SHA = re.compile(r"^[0-9a-f]{64}$")
MB = 1024 * 1024
FAROL_GZ_MAX = 24 * MB            # corpo comprimido
FAROL_CORPO_MAX = 24 * MB         # corpo descomprimido (farol + anexos)
FAROL_JSON_MAX = 10 * MB          # o JSON do farol sem os anexos (config: BAP_WEB_FAROL_MAX_MB)
LOTE_FAROIS_MAX = 60
CACHE_FAROIS_MB = 96              # orçamento estimado do LRU (config: BAP_WEB_CACHE_MB)
CUSTO_POR_BYTE = 6                # custo estimado do farol na memória = bytes do JSON × 6 (ADR 0003, §4.5)
RECEBENDO_MAX = 3                 # lotes ao mesmo tempo em _recebendo
RECEBENDO_HORAS = 2
HERDA_HORAS = 26                  # §4.4: o farol herdado só vale até 26 h
FORMATOS = [1, 2]
log = logging.getLogger("bap_web")


class ErroPacote(Exception):
    """Recusa com o status e o corpo da resposta (sem dado pessoal)."""

    def __init__(self, status: int, corpo: dict):
        super().__init__(corpo.get("erro", ""))
        self.status, self.corpo = status, corpo


def json_compacto(o) -> bytes:
    return json.dumps(o, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode("utf-8")


def _pasta(dados: Path) -> Path:
    return dados / "pacotes"


def _recebendo(dados: Path) -> Path:
    return _pasta(dados) / "_recebendo"


def lotes(dados: Path) -> list[str]:
    """Nomes dos lotes fechados (pasta com indice.json), do mais velho ao mais novo."""
    p = _pasta(dados)
    if not p.is_dir():
        return []
    return sorted(d.name for d in p.iterdir() if RE_LOTE.fullmatch(d.name) and (d / "indice.json").is_file())


def listar(dados: Path) -> list[Path]:
    """Pacotes do formato 1 ainda no disco (herança da web antiga); só saem pela retenção."""
    p = _pasta(dados)
    return sorted(p.glob("*.json")) if p.is_dir() else []


def _sem_internas(o):
    """Chaves com _ são internas do contrato (§10, item 2): nunca guardadas."""
    if isinstance(o, dict):
        return {k: _sem_internas(v) for k, v in o.items()
                if not (isinstance(k, str) and k.startswith("_"))}
    if isinstance(o, list):
        return [_sem_internas(v) for v in o]
    return o


def _enxugar_abas(abas: dict) -> None:
    for chave, visao in ABAS:
        a = abas.get(chave)
        if a is None:
            continue
        d = a["painel"]["blocos"][0]["dados"]
        a["painel"]["blocos"][0]["dados"] = {
            visao: d[visao], "sub": {visao: (d.get("sub") or {}).get(visao, "")},
            "como_ler": d.get("como_ler", ""), "avisos": d.get("avisos", []),
            "ano": d.get("ano"), "mes": d.get("mes")}
        a.pop("diretor", None)


def _enxuto(corpo: dict) -> dict:
    """Guarda só o que a tela lê: por aba, os cartões da visão, `sub`, `como_ler`, avisos (T-0039: também no `mes_anterior`)."""
    for rel in corpo["relatorios"].values():
        if rel.get("forma") == "farol" or not isinstance(rel.get("abas"), dict):
            continue                                   # farol já vem enxuto do PC (a série do Painel não tem abas)
        _enxugar_abas(rel["abas"])
        if isinstance(rel.get("mes_anterior"), dict):
            _enxugar_abas(rel["mes_anterior"]["abas"])
    return corpo


def descomprimir(bruto: bytes, maximo: int) -> bytes:
    """gzip com teto de saída (defesa contra bomba): passou do `maximo` = 413; gzip quebrado = 422."""
    try:
        return descomprimir_com_teto(bruto, maximo)
    except GzipGrande as e:
        raise ErroPacote(413, {"erro": "farol grande demais"}) from e
    except GzipInvalido as e:
        raise ErroPacote(422, {"erro": "gzip inválido"}) from e


def guardar_farol(dados: Path, lote: str, rid: str, farol: dict, sha: str,
                  json_max: int = FAROL_JSON_MAX) -> dict:
    """Guarda um farol já validado em `_recebendo/<lote>/`: o farol sem anexos em `<rid>.json.gz`,
    as parciais em PNG e os CSVs em arquivos próprios. Devolve a entrada do índice (§10.8.2).
    Sobrescreve o mesmo `rid` do mesmo lote (nova tentativa do robô)."""
    pasta = _recebendo(dados) / lote
    pars = farol.pop("parciais", None)
    csvs = farol.pop("csvs_protheus", None)
    correcao = farol.pop("correcao", None)                 # T-0036: o dicionário do farol não leva o anexo
    # T-0038 (§10.15): os anexos do Farol de Metas; inválido = só o anexo cai, o farol fica
    brutos = {k: farol.pop(k, None) for k in ("rh_export", "pdfs_pessoas", "envio_parcial")}
    rh_b = _rh_ok(rid, brutos["rh_export"]) if brutos["rh_export"] is not None else None
    pdfs_b = _pdfs_ok(rid, brutos["pdfs_pessoas"]) if brutos["pdfs_pessoas"] is not None else None
    envio = brutos["envio_parcial"] if brutos["envio_parcial"] is not None and _envio_ok(rid, brutos["envio_parcial"]) else None
    for k, bom in (("rh_export", rh_b), ("pdfs_pessoas", pdfs_b), ("envio_parcial", envio)):
        if brutos[k] is not None and not bom:
            log.warning("%s: anexo %s inválido descartado", rid, k)
    rh, pdfs = (brutos["rh_export"] if rh_b else None), (brutos["pdfs_pessoas"] if pdfs_b else None)
    corpo = json_compacto(farol)
    if len(corpo) > json_max:
        raise ErroPacote(413, {"erro": "farol grande demais"})
    gz = gzip.compress(corpo, 6, mtime=0)
    gravar_bytes(pasta / f"{rid}.json.gz", gz)
    anexos: dict = {}
    for q, v in (pars or {}).items():
        nome = f"{rid}.parcial-{q}.png"
        gravar_bytes(pasta / nome, base64.b64decode(v["png"], validate=True))
        anexos.setdefault("parciais", {})[q] = nome
        anexos.setdefault("rotulos", {})[q] = v["rotulo"]
    if csvs is not None:
        nome = f"{rid}.csvs.json.gz"
        gravar_bytes(pasta / nome, gzip.compress(json_compacto(csvs), 6, mtime=0))
        anexos["csvs"] = nome
    if correcao is not None:
        nome = f"{rid}.correcao.json.gz"
        gravar_bytes(pasta / nome, gzip.compress(json_compacto(correcao), 6, mtime=0))
        anexos["correcao"] = nome
    if rh is not None:
        nome = f"{rid}.rh.xlsx"
        gravar_bytes(pasta / nome, rh_b)
        anexos["rh"] = nome
        anexos["rh_rotulo"] = rh["rotulo"]
    if pdfs is not None:
        itens = []
        for it in pdfs["itens"]:
            arq = f"{rid}.pdfs.{it['id']}.pdf"
            gravar_bytes(pasta / arq, pdfs_b[it["id"]])
            itens.append({"id": it["id"], "rotulo": it["rotulo"], "arquivo": arq})
        anexos["pdfs"] = {"rotulo": pdfs["rotulo"], "itens": itens}
    if envio is not None:
        anexos["envio"] = envio                  # pequeno (só números e datas): fica no índice
    ent = {"arquivo": f"{rid}.json.gz", "sha256": sha, "bytes_gz": len(gz), "bytes_json": len(corpo),
           "titulo": farol.get("titulo"), "baixado_em": farol.get("baixado_em"), "herdado_de": None}
    if anexos:
        ent["anexos"] = anexos
    gravar_bytes(pasta / f"{rid}.meta.json", json_compacto(ent))
    _limpar_recebendo(dados)
    return ent


def preparar_farol(rid: str, farol) -> dict:
    """Passos comuns ao formato 1 e ao 2 depois da validação: tira a aba com documento e as chaves
    internas, e deixa o Painel enxuto. Devolve o farol pronto para `guardar_farol`."""
    corpo = {"relatorios": {rid: farol}}
    if rid == "vc_painel" and isinstance(farol, dict):   # T-0039 (§10.14): chave nova com erro sai sozinha, com aviso na tela
        for linha in limpar_painel(farol):
            log.warning("%s", linha)
    elif RE_MES_RID.fullmatch(rid) and isinstance(farol, dict):    # T-0069: mês do histórico = corpo do mes_anterior
        for linha in limpar_mes(farol):
            log.warning("%s", linha)
    if tabelas.limpar_textos_livres(corpo):              # T-0036: antes da regra da aba, a OBSERVAÇÃO limpa não derruba a Pesquisa
        log.warning("texto livre limpo na web (documento, telefone ou e-mail)")
    fora = tabelas.tirar_abas_com_documento(corpo)
    if fora:
        log.warning("abas fora do pacote por CPF/CNPJ em célula: %d", len(fora))
    return _enxuto(_sem_internas(corpo))["relatorios"][rid]


def receber_farol(dados: Path, lote: str, rid: str, bruto: bytes, sha: str,
                  json_max: int = FAROL_JSON_MAX) -> dict:
    """§10.8.3: corpo já descomprimido (`bruto`) e o sha informado. Levanta ErroPacote com o status certo."""
    if hashlib.sha256(bruto).hexdigest() != sha:
        raise ErroPacote(422, {"erro": "sha256"})
    try:
        farol = json.loads(bruto.decode("utf-8"))
    except (ValueError, RecursionError) as e:
        raise ErroPacote(422, {"erro": "JSON inválido"}) from e
    erros = validar_relatorio(rid, farol)
    if erros:
        raise ErroPacote(422, {"erro": "esquema inválido", "detalhes": erros[:10]})
    return guardar_farol(dados, lote, rid, preparar_farol(rid, farol), sha, json_max)


def _limpar_recebendo(dados: Path) -> None:
    """Lote em recebimento com mais de 2 h sai; no máximo 3 ao mesmo tempo (o mais velho sai)."""
    p = _recebendo(dados)
    if not p.is_dir():
        return
    pastas = sorted((d for d in p.iterdir() if d.is_dir()), key=lambda d: d.stat().st_mtime)
    agora = time.time()
    vivas = []
    for d in pastas:
        if agora - d.stat().st_mtime > RECEBENDO_HORAS * 3600:
            shutil.rmtree(d, ignore_errors=True)
        else:
            vivas.append(d)
    for d in vivas[:-RECEBENDO_MAX]:
        shutil.rmtree(d, ignore_errors=True)
    try:
        p.rmdir()                                  # vazia: some (nada além de lotes em pacotes/)
    except OSError:
        pass


def retencao(dados: Path) -> None:
    """Os `GUARDAR` lotes mais novos (RN-POS-003), contando junto os pacotes do formato 1, pelo nome."""
    p = _pasta(dados)
    nomes = set(lotes(dados)) | {a.stem for a in listar(dados)}
    for velho in sorted(nomes)[:-GUARDAR]:
        shutil.rmtree(p / velho, ignore_errors=True)
        (p / f"{velho}.json").unlink(missing_ok=True)


def _ler_indice(dados: Path, lote: str) -> dict | None:
    try:
        return json.loads((_pasta(dados) / lote / "indice.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _como_manaus(iso: str) -> datetime:
    d = datetime.fromisoformat(iso)
    return d.replace(tzinfo=MANAUS) if d.tzinfo is None else d.astimezone(MANAUS)


def _arquivos_anexos(an: dict) -> list[str]:
    """Os arquivos de anexo de uma entrada do índice (parciais, CSVs, correção, RH e PDFs de pessoas)."""
    return (list((an.get("parciais") or {}).values()) + [an[k] for k in ("csvs", "correcao", "rh") if an.get(k)]
            + [i["arquivo"] for i in (an.get("pdfs") or {}).get("itens", [])])


def _herdar(dados: Path, de: str, ent: dict, destino: Path) -> dict:
    """Copia o farol (e os anexos) do lote vigente para a pasta nova: hard link, com cópia de reserva."""
    origem = _pasta(dados) / de
    an = ent.get("anexos") or {}
    arqs = [ent["arquivo"]] + _arquivos_anexos(an)
    destino.mkdir(parents=True, exist_ok=True)
    for a in arqs:
        try:
            os.link(origem / a, destino / a)
        except OSError:
            shutil.copy2(origem / a, destino / a)
    novo = dict(ent)
    novo["herdado_de"] = ent.get("herdado_de") or de
    return novo


def _limpar_texto_robo(txt, limite: int = 180) -> str:
    """T-0043 (regra 6): sanitiza texto de telemetria removendo qualquer dado pessoal (CPF/CNPJ/telefone/e-mail)."""
    from . import edicoes
    s = " ".join(str(txt or "").split())[:limite]
    if not s:
        return ""
    if edicoes.tem_pessoal(s):
        return "mensagem omitida por conter dado sensível"
    return s


def _limpar_robo(robo) -> dict | None:
    """T-0043: valida e sanitiza o bloco aditivo `robo` (hora de cada fonte, última rodada, erros) sem dado pessoal."""
    if not isinstance(robo, dict):
        return None
    status = str(robo.get("status") or "ok").strip().lower()
    if status not in ("ok", "parcial", "erro"):
        status = "ok"
    rodada_em = str(robo.get("rodada_em") or "").strip()[:40]
    dur = robo.get("duracao_s")
    duracao_s = round(float(dur), 1) if isinstance(dur, (int, float)) and not isinstance(dur, bool) and math.isfinite(dur) and dur >= 0 else None
    fontes = []
    for f in (robo.get("fontes") or [])[:40]:
        if not isinstance(f, dict):
            continue
        fid = str(f.get("id") or "").strip()[:40]
        nome = _limpar_texto_robo(f.get("nome") or fid, 80)
        if not nome:
            continue
        st_f = str(f.get("status") or "ok").strip().lower()
        if st_f not in ("ok", "atrasada", "ausente", "erro"):
            st_f = "ok"
        reg_n = f.get("registros")
        registros = int(reg_n) if isinstance(reg_n, int) and not isinstance(reg_n, bool) and reg_n >= 0 else None
        fontes.append({
            "id": fid or nome.lower().replace(" ", "_")[:40],
            "nome": nome,
            "atualizado_em": str(f.get("atualizado_em") or "").strip()[:40],
            "registros": registros,
            "status": st_f,
            "erro": _limpar_texto_robo(f.get("erro"), 180),
        })
    erros = []
    for e in (robo.get("erros") or [])[:50]:
        if isinstance(e, dict):
            orig = _limpar_texto_robo(e.get("origem") or "robo", 60)
            msg = _limpar_texto_robo(e.get("mensagem") or e.get("erro"), 180)
            if msg:
                erros.append({"origem": orig or "robo", "mensagem": msg})
        elif isinstance(e, str) and e.strip():
            msg = _limpar_texto_robo(e, 180)
            if msg:
                erros.append({"origem": "robo", "mensagem": msg})
    farois_ok = robo.get("farois_ok")
    farois_erro = robo.get("farois_erro")
    return {
        "rodada_em": rodada_em,
        "duracao_s": duracao_s,
        "status": status,
        "farois_ok": int(farois_ok) if isinstance(farois_ok, int) and not isinstance(farois_ok, bool) and farois_ok >= 0 else None,
        "farois_erro": int(farois_erro) if isinstance(farois_erro, int) and not isinstance(farois_erro, bool) and farois_erro >= 0 else len(erros),
        "fontes": fontes,
        "erros": erros,
    }


def fechar(dados: Path, lote: str, topo, farois, manter, recebido_em: str,
           origem: str = "por_farol", agora: datetime | None = None) -> dict:
    """§10.8.4: confere o topo e os faróis, aplica o `manter`, grava o índice e move a pasta do lote.
    Levanta ErroPacote (400, 409, 422). `farois` = {rid: sha256}; `manter` = [rid] ou None."""
    if not RE_LOTE.fullmatch(lote or ""):
        raise ErroPacote(400, {"erro": "lote inválido"})
    erros = validar_topo(topo)
    if not erros and nome_arquivo(topo["gerado_em"]) != lote:
        erros = ["gerado_em não bate com o lote"]
    if erros:
        raise ErroPacote(422, {"erro": "esquema inválido", "detalhes": erros[:10]})
    if (_pasta(dados) / lote / "indice.json").is_file():          # fechar repetido = mesma resposta
        fs = (_ler_indice(dados, lote) or {}).get("farois") or {}
        return {"ok": True, "lote": lote, "farois": len(fs),
                "herdados": sorted(r for r, e in fs.items() if e.get("herdado_de")),
                "vigente": (lotes(dados) or [""])[-1] == lote}
    if (not isinstance(farois, dict) or not (1 <= len(farois) <= LOTE_FAROIS_MAX)
            or not (manter is None or (isinstance(manter, list) and all(isinstance(m, str) for m in manter)))
            or not all(isinstance(v, str) and RE_SHA.fullmatch(v) for v in farois.values())
            or any(not aceito(r) for r in list(farois) + list(manter or []))):
        raise ErroPacote(400, {"erro": "corpo fora do formato"})
    pasta = _recebendo(dados) / lote
    metas, faltam = {}, []
    for rid, sha in farois.items():
        try:
            m = json.loads((pasta / f"{rid}.meta.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            m = None
        if not m or m.get("sha256") != sha:
            faltam.append(rid)
        else:
            metas[rid] = m
    if faltam:
        raise ErroPacote(409, {"erro": "faltam", "farois": sorted(faltam)})
    agora = agora or datetime.now(MANAUS)
    herdados: list[str] = []
    vig = (lotes(dados) or [None])[-1]
    ind_vig = _ler_indice(dados, vig) if vig else None
    for rid in manter or []:
        e = ((ind_vig or {}).get("farois") or {}).get(rid)
        if rid in metas or not e:
            continue
        try:
            idade = agora - _como_manaus(e["gerado_em"])
        except (KeyError, ValueError):
            continue
        if idade.total_seconds() > HERDA_HORAS * 3600:
            continue                                              # velho demais: o farol fica fora
        metas[rid] = _herdar(dados, vig, e, pasta)
        herdados.append(rid)
    pasta.mkdir(parents=True, exist_ok=True)
    for f in list(pasta.iterdir()):                               # só o que o índice lista fica
        if f.name.endswith(".meta.json") or f.name.split(".")[0] not in metas:
            f.unlink(missing_ok=True)
    out = {}
    for rid, m in metas.items():
        out[rid] = m if m.get("herdado_de") else {**m, "gerado_em": topo["gerado_em"], "recebido_em": recebido_em}
    robo_limpo = _limpar_robo(topo.get("robo"))
    gravar_json(pasta / "indice.json", {
        "formato": 2, "lote": lote, "origem": origem, "versao_contrato": topo["versao_contrato"],
        "gerado_em": topo["gerado_em"], "ano": topo["ano"], "mes": topo["mes"],
        "recebido_em": recebido_em, "farois": out,
        **({"robo": robo_limpo} if robo_limpo else {})})
    try:
        os.replace(pasta, _pasta(dados) / lote)
    except OSError:                                                # destino já existe (corrida): vale o primeiro
        shutil.rmtree(pasta, ignore_errors=True)
    retencao(dados)
    _limpar_recebendo(dados)
    return {"ok": True, "lote": lote, "farois": len(out), "herdados": sorted(herdados),
            "vigente": (lotes(dados) or [""])[-1] == lote}


def gravar(dados: Path, corpo: dict, recebido_em: str, origem: str = "inteiro") -> Path:
    """Formato 1 (ou conversão do disco antigo): divide o pacote inteiro num lote, com as mesmas funções do
    envio por farol. O `corpo` já foi validado. Devolve a pasta do lote."""
    lote = nome_arquivo(corpo["gerado_em"])
    topo = {k: corpo[k] for k in ("versao_contrato", "gerado_em", "ano", "mes")}
    if "robo" in corpo:
        topo["robo"] = corpo["robo"]
    shutil.rmtree(_recebendo(dados) / lote, ignore_errors=True)
    shutil.rmtree(_pasta(dados) / lote, ignore_errors=True)       # o formato 1 repetido substitui o lote
    farois = {}
    for rid, farol in corpo["relatorios"].items():
        farol = preparar_farol(rid, farol)
        sha = hashlib.sha256(json_compacto(farol)).hexdigest()
        guardar_farol(dados, lote, rid, farol, sha, json_max=1 << 60)
        farois[rid] = sha
    fechar(dados, lote, topo, farois, None, recebido_em, origem=origem)
    return _pasta(dados) / lote


def converter_legado(dados: Path) -> bool:
    """Partida sobre um disco do formato 1: sem lote e com `pacotes/*.json`, converte só o mais novo."""
    arqs = listar(dados)
    if lotes(dados) or not arqs:
        return False
    corpo = json.loads(arqs[-1].read_text(encoding="utf-8"))
    gravar(dados, corpo, corpo.get("recebido_em") or datetime.now(MANAUS).isoformat(timespec="seconds"),
           origem="convertido")
    return True


class Indice:
    """O índice do lote vigente na memória (alguns KB) e o farol lido do disco sob demanda, com cache LRU
    de orçamento estimado (`bytes_json × 6`). A chave do cache é (lote, rid, sha256)."""

    def __init__(self, dados: Path, cache_mb: float = CACHE_FAROIS_MB):
        self.dados = dados
        self.orcamento = int(cache_mb * MB)
        self._chave = None
        self._ind: dict | None = None
        self._cache: OrderedDict = OrderedDict()      # (lote, rid, sha) -> (farol, custo)
        self._custo = 0

    # --- índice
    def indice(self) -> dict | None:
        ls = lotes(self.dados)
        if not ls:
            self._chave, self._ind = None, None
            return None
        arq = _pasta(self.dados) / ls[-1] / "indice.json"
        chave = (ls[-1], arq.stat().st_mtime_ns)
        if chave != self._chave:
            self._ind = _ler_indice(self.dados, ls[-1])
            self._chave = chave
        return self._ind

    def entrada(self, rid: str) -> dict | None:
        return ((self.indice() or {}).get("farois") or {}).get(rid)

    def sha(self, rid: str) -> str:
        return (self.entrada(rid) or {}).get("sha256", "")

    def recebido_em(self, rid: str) -> str | None:
        return (self.entrada(rid) or {}).get("recebido_em")

    def gerado_em(self, rid: str) -> str | None:
        return (self.entrada(rid) or {}).get("gerado_em")

    # --- farol sob demanda
    def farol(self, rid: str) -> dict | None:
        ind, e = self.indice(), self.entrada(rid)
        if not ind or not e:
            return None
        chave = (ind["lote"], rid, e["sha256"])
        if chave in self._cache:
            self._cache.move_to_end(chave)
            return self._cache[chave][0]
        try:
            with gzip.open(_pasta(self.dados) / ind["lote"] / e["arquivo"], "rb") as f:
                farol = json.loads(f.read().decode("utf-8"))
        except (OSError, ValueError):
            return None
        custo = int(e.get("bytes_json") or 0) * CUSTO_POR_BYTE
        if custo <= self.orcamento:                   # maior que o orçamento sozinho: lido e não guardado
            for k in [k for k in self._cache if k[1] == rid]:       # a versão velha do mesmo farol sai
                self._custo -= self._cache.pop(k)[1]
            self._cache[chave] = (farol, custo)
            self._custo += custo
            while self._custo > self.orcamento and len(self._cache) > 1:
                self._custo -= self._cache.popitem(last=False)[1][1]
        return farol

    def esvaziar(self) -> None:
        """Antes do formato 1 (corpo grande): baixa o pico de memória."""
        self._cache.clear()
        self._custo = 0

    def cache(self) -> tuple[float, int]:
        return self._custo / MB, len(self._cache)

    # --- anexos (servidos do disco)
    def anexo(self, rid: str, nome: str) -> Path | None:
        ind, e = self.indice(), self.entrada(rid)
        if not ind or not e or not nome:
            return None
        an = e.get("anexos") or {}
        p = _pasta(self.dados) / ind["lote"] / nome
        return p if nome in _arquivos_anexos(an) and p.is_file() else None

    def parciais(self, rid: str) -> dict:
        """{quando: {"rotulo", "arquivo"(Path)}} das parciais do farol."""
        an = (self.entrada(rid) or {}).get("anexos") or {}
        out = {}
        for q, nome in (an.get("parciais") or {}).items():
            p = self.anexo(rid, nome)
            if p:
                out[q] = {"rotulo": (an.get("rotulos") or {}).get(q, ""), "arquivo": p}
        return out

    def csvs(self, rid: str) -> list[dict]:
        """[{nome, conteudo}] dos CSVs do Protheus do farol (lidos do disco; até 1,5 MB)."""
        p = self.anexo(rid, ((self.entrada(rid) or {}).get("anexos") or {}).get("csvs") or "")
        if not p:
            return []
        try:
            with gzip.open(p, "rb") as f:
                return json.loads(f.read().decode("utf-8"))
        except (OSError, ValueError):
            return []

    def pdfs(self, rid: str) -> dict | None:
        """T-0038: {rotulo, itens:[{id, rotulo, arquivo(Path), bytes}]} do PDF de cada pessoa; None sem anexo."""
        a = ((self.entrada(rid) or {}).get("anexos") or {}).get("pdfs")
        if not a:
            return None
        itens = []
        for i in a.get("itens", []):
            p = self.anexo(rid, i["arquivo"])
            if p:
                itens.append({"id": i["id"], "rotulo": i["rotulo"], "arquivo": p, "bytes": p.stat().st_size})
        return {"rotulo": a.get("rotulo", ""), "itens": itens} if itens else None

    def correcao(self, rid: str) -> dict | None:
        """T-0036: {corrigir, analisar} do Excel de correção (lido do disco, até 2 MB); None sem anexo."""
        p = self.anexo(rid, ((self.entrada(rid) or {}).get("anexos") or {}).get("correcao") or "")
        if not p:
            return None
        try:
            with gzip.open(p, "rb") as f:
                c = json.loads(f.read().decode("utf-8"))
        except (OSError, ValueError):
            return None
        return c if isinstance(c, dict) else None


def por_sha(dados: Path, rid: str, sha: str) -> dict | None:
    """O farol `rid` com esse sha256 entre os lotes guardados (só ele é aberto); None se já saiu (§10.6.4)."""
    if not RE_SHA.fullmatch(sha or ""):
        return None
    for lote in reversed(lotes(dados)):
        e = ((_ler_indice(dados, lote) or {}).get("farois") or {}).get(rid)
        if e and e.get("sha256") == sha:
            try:
                with gzip.open(_pasta(dados) / lote / e["arquivo"], "rb") as f:
                    return json.loads(f.read().decode("utf-8"))
            except (OSError, ValueError):
                return None
    return None


def memoria(indice: Indice) -> dict:
    """§4.6: o que o processo usa, da biblioteca padrão; None onde o sistema não informa."""
    rss = pico = limite = None
    try:
        for linha in Path("/proc/self/status").read_text().splitlines():
            if linha.startswith("VmRSS:"):
                rss = round(int(linha.split()[1]) / 1024, 1)
            elif linha.startswith("VmHWM:"):           # pico do próprio processo (o ru_maxrss herda o do lançador)
                pico = round(int(linha.split()[1]) / 1024, 1)
    except (OSError, ValueError, IndexError):
        pass
    if pico is None:                                   # fora do Linux: reserva
        try:
            import resource
            pico = round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1)
        except (ImportError, OSError, ValueError):
            pass
    try:
        txt = Path("/sys/fs/cgroup/memory.max").read_text().strip()
        limite = round(int(txt) / MB, 1) if txt.isdigit() else None
    except (OSError, ValueError):
        pass
    cmb, cn = indice.cache()
    return {"rss_mb": rss, "pico_mb": pico, "limite_mb": limite, "cache_mb": round(cmb, 1), "cache_farois": cn}
