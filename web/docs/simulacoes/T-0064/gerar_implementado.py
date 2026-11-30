"""T-0064: gera os PNGs da tela IMPLEMENTADA (/visitas/atualizar como admin; 1366 e 390 px; escala 1), com os mesmos estados fictícios da
simulação (`gerar.py`): reaproveita o `cenario()` dela (sem copiar) e fixa o relógio do site em 30/11/2026 11h58 (Manaus).
Uso (de web/): python docs/simulacoes/T-0064/gerar_implementado.py [a-na-fila b-rodando c-concluido d-com-problema e-fila-sem-rodada f-limite-2-de-2 g-agenda]
Saída: implementado-<cenário>-1366.png e -390.png. Precisa de uvicorn e do playwright do Node (NODE_PATH=/opt/node-tools/node_modules)."""
import json
import os
import subprocess
import sys
from datetime import timedelta
from pathlib import Path

AQUI = Path(__file__).resolve().parent
fonte = (AQUI / "gerar.py").read_text(encoding="utf-8")
ns = {"__file__": str(AQUI / "gerar.py"), "__name__": "gerar_sim"}
exec(compile(fonte.split("def tirar(")[0], str(AQUI / "gerar.py"), "exec"), ns)       # sobe o site e define cenario(); sem tirar as fotos antigas

from app import visitas  # noqa: E402

agora_fixo = ns["HOJE"].replace(hour=11, minute=58, tzinfo=visitas.MANAUS)
visitas.agora = lambda: agora_fixo
ns["FUTURO"] = (agora_fixo + timedelta(hours=1)).strftime("%Y-%m-%dT%H:%M:%S-04:00")     # a concessão não vence durante a foto


def tirar(nome):
    e, linhas = ns["cenario"](nome)
    (ns["PASTA"] / "estado.json").write_text(json.dumps(e), encoding="utf-8")
    (ns["PASTA"] / "rodadas.jsonl").write_text("".join(json.dumps(r) + "\n" for r in linhas), encoding="utf-8")
    env = {**os.environ, "NODE_PATH": "/opt/node-tools/node_modules", "BASE": ns["U"], "SAIDA": str(AQUI), "NOME": "implementado-" + nome, "REAL": "1"}
    subprocess.run(["node", str(AQUI / "tirar.js")], env=env, check=True)


for n in (sys.argv[1:] or ["a-na-fila", "b-rodando", "c-concluido", "d-com-problema", "e-fila-sem-rodada", "f-limite-2-de-2", "g-agenda"]):
    tirar(n)
