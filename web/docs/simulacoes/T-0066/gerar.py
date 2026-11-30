"""T-0066: gera os PNGs da simulação do "Retomar" com o recado lido pelo site (/visitas/atualizar como admin; 1366x768 e 390 px; escala 1).
Estado fictício (sem nome, CNPJ, telefone ou e-mail), pausa por DADO_PESSOAL, relógio do site fixo em 30/11/2026 13h20 (Manaus; 13h26 no cenário e).
O cenário `c-sem-token` é a tela REAL do código desta branch (nada muda sem o token). Os outros carregam a página real e trocam só os
pedaços marcados com `data-troca` em `proposta.html` (tirar.js): o desenho; a implementação os monta no servidor.
Uso (de web/): python docs/simulacoes/T-0066/gerar.py [a-recado-achado b-sem-recado c-sem-token d-leitura-falhou e-recado-mudou]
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
os.environ.update({"SESSION_SECRET": "segredo-de-teste-0123456789abcdef", "BAP_WEB_DADOS": tmp, "BAP_WEB_TOKEN": "t" * 40,
                   "BAP_ADMIN_USUARIO": "admin.teste", "BAP_ADMIN_SENHA_INICIAL": "senha-inicial-123",
                   "BAP_VISITAS_TOKEN": "token-visitas-fictício-0123456789abcdef", "BAP_WEB_COOKIE_SEGURO": "0", "TZ": "America/Manaus"})
time.tzset()
from app import visitas  # noqa: E402
from app.main import criar_app  # noqa: E402

srv = uvicorn.Server(uvicorn.Config(criar_app(), host="127.0.0.1", port=8766, log_level="warning"))
threading.Thread(target=srv.run, daemon=True).start()
while not srv.started:
    time.sleep(0.1)
U = "http://127.0.0.1:8766"
PASTA = Path(tmp) / "visitas"
PASTA.mkdir(parents=True, exist_ok=True)

HOJE = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)        # o dia de hoje no relógio do ambiente (30/11/2026, segunda)
AGORA = HOJE.replace(hour=13, minute=20, tzinfo=visitas.MANAUS)
visitas.agora = lambda: AGORA                                                    # o relógio do site: 13h20


def em(dias: int, h: int, m: int) -> str:
    return (HOJE + timedelta(days=dias, hours=h, minutes=m)).strftime("%Y-%m-%dT%H:%M:%S-04:00")


def ymd(dias: int) -> str:
    return (HOJE + timedelta(days=dias)).strftime("%Y%m%d")


def rodada(rid, motivo, codigo, quando, dias, status="ok", fase=None, duracao=None, pico=None, achados=None):
    return {"id": rid, "motivo": motivo, "codigo": codigo, "status": status, "fase": fase, "dias": dias,
            "dias_ok": dias if codigo == "OK" else [], "dias_faltando": [], "erros_vendedor": 0,
            "duracao_s": duracao, "pico_mb": pico, "achados": achados, "medidas": None, "proxima": "", "em": quando}


# o caso real: o pedido de 21/11 a 27/11 baixava o dia 26/11 (fase grade) e o Espelho trouxe uma célula que parecia CPF (só o TIPO, nunca o valor);
# a nuvem pausou às 12h31, o pedido saiu da fila e o diagnóstico pedido às 11h50 espera o Retomar.
ACHADOS = [{"coluna": "CELULA", "tipo": "cpf", "n": 1}]
DIAS_PEDIDO = [ymd(d) for d in (-9, -8, -7, -6, -5, -4, -3)]
PAUSOU = rodada("R20261130T114200", "pedido", "DADO_PESSOAL", em(0, 12, 31), DIAS_PEDIDO, status="erro", fase="grade", duracao=2940, pico=900, achados=ACHADOS)
PAUSOU["dias_faltando"] = [ymd(-4)]                       # o dia que o robô não conseguiu fechar: 26/11 (o texto da pausa usa este dia)
EVENTO = {"id": "R20261130T114200", "evento": "LOTE_RECUSADO", "codigo": "DADO_PESSOAL", "dia": ymd(-4), "achados": ACHADOS, "em": em(0, 12, 31)}
AGENDAS = [rodada("R20261128T060100", "agenda", "OK", em(-2, 6, 1), [ymd(-3)]),
           rodada("R20261129T060200", "agenda", "OK", em(-1, 6, 2), [ymd(-2)]),
           rodada("R20261130T060100", "agenda", "OK", em(0, 6, 1), [ymd(-1)])]
DIAG_ANTIGO = rodada("R20261127T060600", "diagnostico", "OK", em(-3, 6, 6), [ymd(-4)], duracao=52, pico=984)
ESTADO = {"diagnostico": {"estado": "pendente", "em": None, "codigo": None}, "pausado": {"codigo": "DADO_PESSOAL", "desde": em(0, 12, 31)},
          "pedido": None, "rodada_ativa": None, "login_barrado": None, "falhas_seguidas": {"fase": None, "n": 0}, "indice": {}, "pc": {},
          "tentativas_hoje": {"dia": ymd(0), "total": 2, "por_motivo": {"agenda": {"n": 1, "ultima_em": em(0, 6, 1), "codigo": "OK"},
                                                                        "pedido": {"n": 1, "ultima_em": em(0, 11, 42), "codigo": "DADO_PESSOAL"}}},
          "fechados_pc_em": None, "conhecidas": {}, "avisos": {"lotes_sem_confirmar_vencidos": 0}}


def tirar(nome):
    global AGORA
    AGORA = HOJE.replace(hour=13, minute=26 if nome == "e-recado-mudou" else 20, tzinfo=visitas.MANAUS)
    (PASTA / "estado.json").write_text(json.dumps(ESTADO), encoding="utf-8")
    linhas = [DIAG_ANTIGO, *AGENDAS, EVENTO, PAUSOU]
    (PASTA / "rodadas.jsonl").write_text("".join(json.dumps(r) + "\n" for r in linhas), encoding="utf-8")
    env = {**os.environ, "NODE_PATH": "/opt/node-tools/node_modules", "BASE": U, "SAIDA": str(AQUI), "NOME": nome,
           "PROPOSTA": str(AQUI / "proposta.html")}
    if nome == "c-sem-token":
        env["REAL"] = "1"
    subprocess.run(["node", str(AQUI / "tirar.js")], env=env, check=True)


for n in (sys.argv[1:] or ["a-recado-achado", "b-sem-recado", "c-sem-token", "d-leitura-falhou", "e-recado-mudou"]):
    tirar(n)
