"""T-0064: gera os PNGs da simulação do diagnóstico das visitas (/visitas/atualizar como admin; 1366x768 e 390 px; escala 1).
Estado fictício (sem nome, CNPJ, telefone ou e-mail) escrito direto na pasta temporária do site, hora de Manaus de 30/11/2026.
`antes` = a tela real do código desta branch; os outros cenários carregam a página real e trocam o conteúdo do `.vz` pelo
fragmento de `proposta.html` (tirar.js). Os fragmentos são só o desenho: a implementação os monta no servidor.
Uso (de web/): python docs/simulacoes/T-0064/gerar.py [antes a-na-fila b-rodando c-concluido d-com-problema e-fila-sem-rodada f-limite-2-de-2 g-agenda]
Precisa de uvicorn e do playwright do Node (NODE_PATH=/opt/node-tools/node_modules)."""
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
from datetime import datetime, timedelta
from pathlib import Path

import uvicorn

AQUI = Path(__file__).resolve().parent
RAIZ_WEB = AQUI.parents[2]
sys.path.insert(0, str(RAIZ_WEB))
tmp = tempfile.mkdtemp()
VT = "token-visitas-fictício-0123456789abcdef"
os.environ.update({"SESSION_SECRET": "segredo-de-teste-0123456789abcdef", "BAP_WEB_DADOS": tmp, "BAP_WEB_TOKEN": "t" * 40,
                   "BAP_ADMIN_USUARIO": "admin.teste", "BAP_ADMIN_SENHA_INICIAL": "senha-inicial-123",
                   "BAP_VISITAS_TOKEN": VT, "BAP_WEB_COOKIE_SEGURO": "0", "TZ": "America/Manaus"})
time.tzset()
from app.main import criar_app  # noqa: E402

srv = uvicorn.Server(uvicorn.Config(criar_app(), host="127.0.0.1", port=8765, log_level="warning"))
threading.Thread(target=srv.run, daemon=True).start()
while not srv.started:
    time.sleep(0.1)
U = "http://127.0.0.1:8765"
PASTA = Path(tmp) / "visitas"
PASTA.mkdir(parents=True, exist_ok=True)

HOJE = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)        # o dia de hoje no relógio do ambiente (30/11/2026, segunda)
FUTURO = (datetime.now() + timedelta(hours=2)).strftime("%Y-%m-%dT%H:%M:%S-04:00")   # a concessão não vence durante a foto


def em(dias: int, h: int, m: int) -> str:
    return (HOJE + timedelta(days=dias, hours=h, minutes=m)).strftime("%Y-%m-%dT%H:%M:%S-04:00")


def ymd(dias: int) -> str:
    return (HOJE + timedelta(days=dias)).strftime("%Y%m%d")


def rodada(rid, motivo, codigo, quando, dias, status="ok", fase=None, duracao=None, pico=None, medidas=None, faltando=None):
    return {"id": rid, "motivo": motivo, "codigo": codigo, "status": status, "fase": fase, "dias": dias,
            "dias_ok": dias if codigo == "OK" else [], "dias_faltando": faltando or [], "erros_vendedor": 0,
            "duracao_s": duracao, "pico_mb": pico, "achados": None, "medidas": medidas, "proxima": "", "em": quando}


def medidas(login, maxg, filtros, vend):
    return {"tempos_s": {"login": login, "maxgestao": maxg, "filtros": filtros, "vendedor": vend}, "fonte_pico": "cgroup",
            "chromium": "fictício", "espelho": {"colunas_fora": ["KM DIST", "BONIF", "OBSERVACAO"], "limpos": {"A": 30, "B": 11}}}


# o diagnóstico antigo (27/11 06h06), que a tela de hoje mostra mesmo com outro diagnóstico pedido
DIAG_ANTIGO = rodada("R20261127T060600", "diagnostico", "OK", em(-3, 6, 6), [ymd(-4)], duracao=52, pico=984,
                     medidas=medidas(8.1, 6.4, 11.2, [14.3, 12.7]))
AGENDAS = [rodada("R20261128T060100", "agenda", "OK", em(-2, 6, 1), [ymd(-3)]),
           rodada("R20261129T060200", "agenda", "OK", em(-1, 6, 2), [ymd(-2)]),
           rodada("R20261130T060100", "agenda", "OK", em(0, 6, 1), [ymd(-1)])]
DIA_ATUAL = [ymd(d) for d in (-8, -7, -5, -4, -3)]   # dias a baixar do pedido de 21/11 a 27/11 (24/11 já fechado): 26/11 é o 4º de 5


def estado(diag, pedido=None, ativa=None, total=2, por_motivo=None, falhas=None):
    return {"diagnostico": diag, "pausado": None, "pedido": pedido, "rodada_ativa": ativa, "login_barrado": None,
            "falhas_seguidas": falhas or {"fase": None, "n": 0}, "indice": {}, "pc": {},
            "tentativas_hoje": {"dia": ymd(0), "total": total, "por_motivo": por_motivo or {}},
            "fechados_pc_em": None, "conhecidas": {}, "avisos": {"lotes_sem_confirmar_vencidos": 0}}


PENDENTE = {"estado": "pendente", "em": None, "codigo": None}
PEDIDO = {"id": "P20261130T114000", "de": ymd(-9), "ate": ymd(-3), "refazer": False, "perfil": "gerente",
          "pedido_em": em(0, 11, 40), "rodadas": 1}
AGENDA_N = {"agenda": {"n": 1, "ultima_em": em(0, 6, 1), "codigo": "OK"}}


def cenario(nome):
    if nome in ("antes", "a-na-fila"):    # o caso real: pedido em rodada ativa + diagnóstico pedido às 11h50
        ativa = {"id": "R20261130T114200", "vence_em": FUTURO, "motivo": "pedido", "dias": DIA_ATUAL, "fase": "grade",
                 "inicio": em(0, 11, 42), "dia": ymd(-4), "feitos": 5, "total": 10}
        pm = {**AGENDA_N, "pedido": {"n": 1, "ultima_em": em(0, 11, 42), "codigo": None}}
        return estado(PENDENTE, PEDIDO, ativa, 2, pm), [DIAG_ANTIGO, *AGENDAS]
    if nome == "b-rodando":
        ativa = {"id": "R20261130T115500", "vence_em": FUTURO, "motivo": "diagnostico", "dias": [ymd(-1)], "fase": "grade",
                 "inicio": em(0, 11, 55), "dia": ymd(-1), "feitos": 1, "total": 2}
        pm = {**AGENDA_N, "diagnostico": {"n": 1, "ultima_em": em(0, 11, 55), "codigo": None}}
        return estado(PENDENTE, None, ativa, 2, pm), [DIAG_ANTIGO, *AGENDAS]
    if nome == "c-concluido":
        novo = rodada("R20261130T115500", "diagnostico", "OK", em(0, 11, 58), [ymd(-1)], duracao=47, pico=912,
                      medidas=medidas(7.4, 6.1, 10.3, [12.9, 10.8]))
        pm = {**AGENDA_N, "diagnostico": {"n": 1, "ultima_em": em(0, 11, 55), "codigo": "OK"}}
        return estado({"estado": "ok", "em": em(0, 11, 58), "codigo": "OK"}, None, None, 2, pm), [DIAG_ANTIGO, *AGENDAS, novo]
    if nome == "d-com-problema":
        novo = rodada("R20261130T115500", "diagnostico", "TELA_MUDOU", em(0, 11, 58), [ymd(-1)], status="erro", fase="filtros",
                      duracao=21, pico=640, medidas={"tempos_s": {"login": 7.6, "maxgestao": 5.9, "filtros": 6.2, "vendedor": []},
                                                     "fonte_pico": "cgroup", "chromium": "fictício",
                                                     "espelho": {"colunas_fora": [], "limpos": {}}})
        pm = {**AGENDA_N, "diagnostico": {"n": 1, "ultima_em": em(0, 11, 55), "codigo": "TELA_MUDOU"}}
        return (estado({"estado": "falhou", "em": em(0, 11, 58), "codigo": "TELA_MUDOU"}, None, None, 2, pm,
                       {"fase": "filtros", "n": 1}), [DIAG_ANTIGO, *AGENDAS, novo])
    if nome == "e-fila-sem-rodada":       # diagnóstico pedido, nada rodando: o cron pega em até 10 min
        return estado(PENDENTE, None, None, 1, AGENDA_N), [DIAG_ANTIGO, *AGENDAS]
    if nome == "f-limite-2-de-2":         # 2 diagnósticos de hoje (ERRO_INTERNO no passo 3: não pausa) sem "sem problema" e um 3º pedido: não roda mais hoje
        falhas = [rodada("R20261130T113000", "diagnostico", "ERRO_INTERNO", em(0, 11, 30), [ymd(-1)], status="erro", fase="filtros", duracao=21, pico=640),
                  rodada("R20261130T115500", "diagnostico", "ERRO_INTERNO", em(0, 11, 58), [ymd(-1)], status="erro", fase="filtros", duracao=21, pico=640)]
        pm = {**AGENDA_N, "diagnostico": {"n": 2, "ultima_em": em(0, 11, 55), "codigo": "ERRO_INTERNO"}}
        return estado(PENDENTE, None, None, 3, pm), [DIAG_ANTIGO, *AGENDAS, *falhas]
    if nome == "g-agenda":                # a agenda de ontem rodando (o diagnóstico de 11h30 deu "sem problema")
        ativa = {"id": "R20261130T114200", "vence_em": FUTURO, "motivo": "agenda", "dias": [ymd(-1)], "fase": "grade",
                 "inicio": em(0, 11, 42), "dia": ymd(-1), "feitos": 5, "total": 10}
        novo = rodada("R20261130T113000", "diagnostico", "OK", em(0, 11, 30), [ymd(-1)], duracao=47, pico=912, medidas=medidas(7.4, 6.1, 10.3, [12.9, 10.8]))
        pm = {"diagnostico": {"n": 1, "ultima_em": em(0, 11, 30), "codigo": "OK"}, "agenda": {"n": 1, "ultima_em": em(0, 11, 42), "codigo": None}}
        return estado({"estado": "ok", "em": em(0, 11, 30), "codigo": "OK"}, None, ativa, 2, pm), [DIAG_ANTIGO, *AGENDAS[:2], novo]
    raise SystemExit(f"cenário desconhecido: {nome}")


def tirar(nome):
    e, linhas = cenario(nome)
    (PASTA / "estado.json").write_text(json.dumps(e), encoding="utf-8")
    (PASTA / "rodadas.jsonl").write_text("".join(json.dumps(r) + "\n" for r in linhas), encoding="utf-8")
    env = {**os.environ, "NODE_PATH": "/opt/node-tools/node_modules", "BASE": U, "SAIDA": str(AQUI), "NOME": nome,
           "PROPOSTA": str(AQUI / "proposta.html")}
    subprocess.run(["node", str(AQUI / "tirar.js")], env=env, check=True)


for n in (sys.argv[1:] or ["antes", "a-na-fila", "b-rodando", "c-concluido", "d-com-problema", "e-fila-sem-rodada", "f-limite-2-de-2", "g-agenda"]):
    tirar(n)
