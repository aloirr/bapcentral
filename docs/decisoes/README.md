# ADRs (dono: engenheiro-software)

`NNNN-<assunto>.md`: contexto, opções, decisão, consequências.

- 0001 — BAP Central na web (Render) — T-0006
- 0002 — rotina diária de atualização da produção — T-0018
- 0003 — pacote por farol (um arquivo por farol com gzip e um índice; leitura do disco sob demanda) — T-0035
- 0004 — "Atualizar visitas" da Máxima no Render (cron job à parte) — T-0045 — aceita em 27/11/2026
- 0005 — config editada pela web (por seção, com versão por hash, cópia antes e gravação pelo robô) — T-0025
- 0006 — intervalo de datas do Painel Executivo (série diária no pacote, somada na web; histórico de meses em faróis auxiliares) — T-0069
- 0007 — envio opcional de e-mail pela web via provedor HTTP externo (sem SMTP/Graph, fallback automático para a fila do robô) — T-0038 Etapa 2

A próxima é a 0008.
