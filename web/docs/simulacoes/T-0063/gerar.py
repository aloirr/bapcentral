"""T-0063: gera os PNGs da tela /visitas/atualizar como admin (1366x768 e 390 px), dados fictícios, banco em pasta temporária.
Uso (de web/): python docs/simulacoes/T-0063/gerar.py <prefixo> [dadopessoal]   ex.: antes | depois | depois dadopessoal
Precisa de uvicorn e do playwright do Node (NODE_PATH=/opt/node-tools/node_modules)."""
import os
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

import requests
import uvicorn

AQUI = Path(__file__).resolve().parent
RAIZ_WEB = AQUI.parents[2]
sys.path.insert(0, str(RAIZ_WEB))
prefixo = sys.argv[1]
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
H = {"Authorization": f"Bearer {VT}"}
U = "http://127.0.0.1:8765"


def rodada(motivo, codigo, dias):
    r = requests.post(U + "/api/visitas/rodada", json={"motivo": motivo, "pedido": None, "dias": dias, "versao_robo": "t"}, headers=H).json()
    requests.post(U + f"/api/visitas/rodada/{r['id']}/fim", json={
        "codigo": codigo, "fase": None, "dias_ok": dias if codigo == "OK" else [], "dias_faltando": [], "erros_vendedor": 0,
        "duracao_s": 5, "pico_mb": None, "achados": None, "medidas": None}, headers=H)
    time.sleep(2)


def tirar(cenario):
    env = {**os.environ, "NODE_PATH": "/opt/node-tools/node_modules", "BASE": U, "SAIDA": str(AQUI), "NOME": f"{prefixo}{cenario}"}
    subprocess.run(["node", str(AQUI / "tirar.js")], env=env, check=True)


from datetime import datetime, timedelta  # noqa: E402
ontem = (datetime.now() - timedelta(days=1)).strftime("%Y%m%d")
rodada("diagnostico", "OK", [ontem])
rodada("agenda", "OK", [ontem])
if len(sys.argv) > 2 and sys.argv[2] == "dadopessoal":
    rodada("pedido", "DADO_PESSOAL", [ontem])   # pausa por dado pessoal no Espelho (campo do número do recado)
    tirar("-dadopessoal")
else:
    tirar("")                                   # situação normal (admin)
    rodada("pedido", "MAXIMA_CAPTCHA", [ontem])  # pausa por confirmação pedida pela Máxima
    tirar("-pausa")
