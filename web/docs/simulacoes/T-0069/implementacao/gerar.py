"""T-0069 (conferência da implementação, regra 12): as telas REAIS do Painel Executivo com o pacote fictício `painel69_fixture`.
Uso (da raiz): python web/docs/simulacoes/T-0069/implementacao/gerar.py <pasta> ; depois node fotografar.mjs <pasta> <pasta>.
Dado 100% fictício. O HTML sai do próprio app (nada é desenhado à mão); só o seletor da cena 05 é aberto (`open`)."""
from __future__ import annotations

import sys
from pathlib import Path

WEB = Path(__file__).resolve().parents[4]
sys.path[:0] = [str(WEB), str(WEB / "tests")]

import simular_farol  # noqa: E402
from datetime import datetime  # noqa: E402
from zoneinfo import ZoneInfo  # noqa: E402

from app import cobranca  # noqa: E402
from painel69_fixture import pacote69_completo, pacote69_dia1  # noqa: E402

CENAS = (  # (arquivo, pacote sem 1ª nota?, caminho, seletor aberto?)
    ("a1", False, "/painel?aba=resultado", False),
    ("b1", True, "/painel?aba=resultado", False),          # dia 1º: abre em Mês anterior (FT1)
    ("b2", True, "/painel?aba=resultado&periodo=atual", False),  # dia 1º com o Mês atual escolhido à mão
    ("c1", False, "/painel?aba=resultado&mes=ant", False),
    ("d1", False, "/painel?aba=resultado&periodo=mes&m=2026-09", False),
    ("e1", False, "/painel?aba=resultado&periodo=intervalo&de=2026-10-15&ate=2026-11-27", True),
    ("a2", False, "/painel?aba=produtividade", False),
    ("f1", False, "/painel?aba=faturamento", False),             # FT6: cabeçalhos REALIZADO e PROJEÇÃO DO MÊS, só no mês atual
    ("f2", False, "/painel?aba=faturamento&mes=ant", False),
    ("f3", False, "/painel?aba=volume", False),
    ("f4", False, "/painel?aba=volume&mes=ant", False),
    ("e2", False, "/painel?aba=produtividade&periodo=intervalo&de=2026-10-15&ate=2026-11-27", False),
)


def main(saida: Path) -> None:
    saida.mkdir(parents=True, exist_ok=True)
    for sem_nota in (False, True):
        cenas = [c for c in CENAS if c[1] == sem_nota]
        # o relógio da simulação: logo depois do carimbo do pacote (sem o selo "Desatualizado")
        cobranca.agora = lambda: datetime(2026, 12 if sem_nota else 11, 1 if sem_nota else 27, 7, 0, tzinfo=ZoneInfo("America/Manaus"))
        pgs = simular_farol.paginas((pacote69_dia1() if sem_nota else pacote69_completo()), [("admin", c[2]) for c in cenas])
        for (arq, _, _, aberto), (status, html) in zip(cenas, pgs):
            assert status == 200, arq
            if aberto:
                html = html.replace('<details class="per-sel">', '<details class="per-sel" open>', 1)
            (saida / f"{arq}.html").write_text(html, encoding="utf-8")
    print("ok", saida)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
