"""T-0066: gera os PNGs da tela IMPLEMENTADA (/visitas/atualizar como admin; 1366 e 390 px; escala 1) com os mesmos dados fictícios da
simulação (`gerar.py`): reaproveita o estado dela (sem copiar) e fixa o relógio do site em 30/11/2026 13h20 (Manaus). O GitHub é um
dublê (nunca a rede): a, b e d trocam `recados._http`; c roda sem `BAP_RECADOS_LEITURA_TOKEN`; e-outra-pausa usa a pausa MAXIMA_CONFIRMACAO
(sem recado e sem chamada ao GitHub). Um processo por cenário (o token é lido ao subir o site).
Uso (de web/): python docs/simulacoes/T-0066/gerar_implementado.py [a-recado-achado b-sem-recado c-sem-token d-leitura-falhou e-outra-pausa]
Saída: implementado-<cenário>-1366.png e -390.png. Precisa de uvicorn e do playwright do Node (NODE_PATH=/opt/node-tools/node_modules)."""
import base64
import json
import os
import subprocess
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
TODOS = ["a-recado-achado", "b-sem-recado", "c-sem-token", "d-leitura-falhou", "e-outra-pausa"]

if len(sys.argv) < 3 or sys.argv[1] != "--um":
    for n in (sys.argv[1:] or TODOS):
        subprocess.run([sys.executable, str(Path(__file__).resolve()), "--um", n], check=True)
    sys.exit(0)

nome = sys.argv[2]
if nome != "c-sem-token":
    os.environ["BAP_RECADOS_LEITURA_TOKEN"] = "github_pat_FICTICIO_para_foto_0123456789abcdef"
else:
    os.environ.pop("BAP_RECADOS_LEITURA_TOKEN", None)
fonte = (AQUI / "gerar.py").read_text(encoding="utf-8")
ns = {"__file__": str(AQUI / "gerar.py"), "__name__": "gerar_sim"}
exec(compile(fonte.split("def tirar(")[0], str(AQUI / "gerar.py"), "exec"), ns)       # sobe o site e define o estado; sem tirar as fotos antigas

from app import recados  # noqa: E402


def recado(id_, assunto):
    texto = f"---\nid: {id_}\nde: alexandre\npara: [gerente-projetos]\ntipo: aviso\ncriado_em: 2026-11-30T13:18:03-04:00\n---\n# {assunto}\n\ncorpo\n"
    return texto, "a" * 40


def dublê(url, token, timeout):
    if nome == "d-leitura-falhou":
        return 503, b""
    if "/git/trees/" in url:
        arv = [{"path": "recados/gerente-projetos/R-20261130-131803-alexandre.md", "type": "blob", "sha": "a" * 40}] if nome == "a-recado-achado" else \
              [{"path": "recados/gerente-projetos/R-20261130-122000-alexandre.md", "type": "blob", "sha": "b" * 40}]       # antes da pausa (12h31): não vale
        return 200, json.dumps({"truncated": False, "tree": arv}).encode()
    texto, _ = recado("R-20261130-131803-alexandre", "Retomar as visitas")
    return 200, json.dumps({"encoding": "base64", "content": base64.b64encode(texto.encode()).decode()}).encode()


recados._http = dublê
if nome == "e-outra-pausa":
    ns["ESTADO"]["pausado"] = {"codigo": "MAXIMA_CONFIRMACAO", "desde": ns["em"](0, 12, 31)}
    ns["PAUSOU"].update(codigo="MAXIMA_CONFIRMACAO", fase="login", achados=None)
    ns["EVENTO"] = {"id": "x", "evento": "x", "codigo": "x"}
(ns["PASTA"] / "estado.json").write_text(json.dumps(ns["ESTADO"]), encoding="utf-8")
linhas = [ns["DIAG_ANTIGO"], *ns["AGENDAS"], ns["EVENTO"], ns["PAUSOU"]]
(ns["PASTA"] / "rodadas.jsonl").write_text("".join(json.dumps(r) + "\n" for r in linhas), encoding="utf-8")
env = {**os.environ, "NODE_PATH": "/opt/node-tools/node_modules", "BASE": ns["U"], "SAIDA": str(AQUI), "NOME": "implementado-" + nome, "REAL": "1"}
subprocess.run(["node", str(AQUI / "tirar.js")], env=env, check=True)
