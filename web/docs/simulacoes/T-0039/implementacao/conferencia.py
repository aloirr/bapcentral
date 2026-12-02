"""T-0039 (implementação): gera o HTML do Painel real com a fixture de teste (100% fictícia) para os PNG de conferência.
Uso: python conferencia.py <pasta>; depois node fotografar.mjs <pasta> <pasta> (1366 e 390 px; a sonda falha se algo passar da tela)."""
import sys
from pathlib import Path

WEB = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(WEB))
sys.path.insert(0, str(WEB / "tests"))

import simular_farol  # noqa: E402
from painel39_fixture import pacote39  # noqa: E402

# (arquivo, endereço): os índices de supervisor são os da lista (1 = o segundo)
TELAS = [("p1", "/painel?aba=faturamento&sup=1"),                 # 1 supervisor / faturamento
         ("p2", "/painel?aba=resultado&sup=1"),                   # 2 supervisor / resultado (aba da BAP inteira, com aviso)
         ("p3", "/painel?aba=resultado&mes=ant"),                 # 3 mês fechado / resultado
         ("p4", "/painel?aba=faturamento&mes=ant&sup=1"),         # 4 mês fechado + supervisor / faturamento
         ("p5", "/painel?aba=faturamento&uf=AM"),                 # 5 estado AM / faturamento
         ("p6", "/painel?aba=resultado&uf=AM"),                   # 6 estado AM / resultado
         ("p7", "/painel?aba=produtividade&mes=ant")]             # 7 mês fechado / produtividade

if __name__ == "__main__":
    saida = Path(sys.argv[1])
    saida.mkdir(parents=True, exist_ok=True)
    for (nome, _), (st, h) in zip(TELAS, simular_farol.paginas(pacote39(), [("admin", u) for _, u in TELAS])):
        assert st == 200, nome
        (saida / f"{nome}.html").write_text(h, encoding="utf-8")
