"""T-0039 (implementação): gera o HTML do Painel real com a fixture de teste (100% fictícia) para os PNG de conferência.
Uso: python conferencia.py <pasta>; depois node fotografar.mjs <pasta> <pasta>."""
import sys
from pathlib import Path

WEB = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(WEB))
sys.path.insert(0, str(WEB / "tests"))

import simular_farol  # noqa: E402
from painel39_fixture import pacote39  # noqa: E402

PEDIDOS = [("admin", "/painel?aba=faturamento&sup=1"), ("admin", "/painel?aba=resultado&mes=ant")]

if __name__ == "__main__":
    saida = Path(sys.argv[1])
    saida.mkdir(parents=True, exist_ok=True)
    for i, (st, h) in enumerate(simular_farol.paginas(pacote39(), PEDIDOS), 1):
        assert st == 200
        (saida / f"p{i}.html").write_text(h, encoding="utf-8")
