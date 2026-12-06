# ADR 0007 — Envio opcional de e-mail pela web via provedor HTTP externo (T-0038 Etapa 2)

- **Status:** aceita (T-0038 Etapa 2, decisões E1 a e E2 sim de 30/11/2026).
- **Data:** 06/12/2026 (Manaus)
- **Tarefa:** T-0038 (Etapa 2) · **Autor:** engenheiro-software
- **Depende de:**
  - ADR 0001 (web no Render, modelo M2);
  - ADR 0003 (pacote por farol);
  - contrato do relatório `.coord/contratos/relatorio.md` §10.15 e §10.15.6;
  - regra 5 (segredos só em variável de ambiente), regra 6 (sem dado pessoal em log/tela/fixture) e regra 9 (nada de registro de aplicativo no Microsoft 365/Graph).
- **Consumidores:**
  - `modulo-web`: adaptador HTTP opcional em `web/app/` acionado em `POST /farol/vc_meta/envio` quando as variáveis de ambiente estão configuradas;
  - `modulo-robo`: `bap_automation.py` (continua consumindo a fila `/api/envios` como fallback automático quando o provedor não estiver configurado ou falhar);
  - `testes`: conferência do fallback automático, ausência de SMTP/Graph e zero PII em logs.

## 1. Contexto

- Na Etapa 1 da T-0038, o botão **Enviar parcial** grava um pedido na fila `/api/envios`, e o robô do PC envia os PDFs pelo Outlook clássico (`email_parcial.enviar(..., so_outlook=True)`).
- Quando o robô está parado ou sem Outlook aberto, o pedido aguarda a próxima rodada do PC.
- A regra 9 proíbe registro de aplicativo no Microsoft 365/Graph, e a arquitetura da web proíbe abrir conexões SMTP diretas do servidor.
- As decisões E1 (a) e E2 (sim) definiram o caminho: permitir envio direto pelo servidor via API HTTP de provedor externo (ex.: Resend, SendGrid, Postmark ou gateway HTTP interno) **apenas** quando configurado por variável de ambiente, sem exigir alteração imediata de governança (`render.yaml`) nem dependência pesada.

## 2. Opções

| | Opção | A favor | Contra |
|---|---|---|---|
| A | Manter apenas a fila do Outlook no PC | zero configuração externa | depende do PC e do Outlook estarem ligados no momento do clique |
| B | Conectar via SMTP ou Microsoft Graph a partir do Render | envio direto | viola a regra 9 (TI da empresa proíbe registro M365/Graph; SMTP bloqueado/sensível no Render) |
| **C** | **Adaptador HTTP opcional por variável de ambiente (`BAP_EMAIL_API_URL`, `BAP_EMAIL_API_KEY`, `BAP_EMAIL_REMETENTE`) com fallback automático para a fila `/api/envios` do robô** | respeita integralmente a regra 9 e a regra 5; zero dependência nova (usa `urllib.request`/biblioteca padrão ou `httpx`); sem `render.yaml` obrigatório; falha de rede ou ausência de env var cai automaticamente na fila do robô | exige posterior configuração de DNS (SPF/DKIM/DMARC) e das env vars pelo Alexandre para ativar o envio direto |

## 3. Decisão: C

1. **Variáveis de ambiente (todas opcionais, nunca no código, log ou `render.yaml` com valor):**
   - `BAP_EMAIL_API_URL`: endpoint HTTPS do provedor externo de e-mail (ex.: `https://api.provedor.invalid/v1/emails`);
   - `BAP_EMAIL_API_KEY`: chave Bearer da API (lida somente em memória, nunca impressa ou logada);
   - `BAP_EMAIL_REMETENTE`: endereço remetente autenticado no domínio da empresa (ex.: `nao-responder@bapautoparts.com.br`).
2. **Ativação e fallback automático:**
   - Se **qualquer** uma das variáveis estiver vazia/ausente, o adaptador permanece inativo e `POST /farol/vc_meta/envio` grava o pedido normalmente na fila `/api/envios` do robô (comportamento 100% compatível com a Etapa 1).
   - Se as variáveis estiverem definidas, o adaptador envia via HTTP `POST` JSON (HTTPS obrigatório; timeout curto de 15 s) usando apenas a biblioteca padrão (`urllib.request`), sem abrir SMTP nem chamar `graph.microsoft.com`.
   - Em caso de erro HTTP/rede no provedor, o adaptador registra apenas contagem/código de erro sem PII e faz **fallback automático** para a fila `/api/envios` do robô, garantindo que nenhum envio seja perdido.
3. **Privacidade e retenção (E2 sim, regra 6):**
   - Endereços de e-mail nunca entram no HTML, no índice, na porta de leitura, em fixtures ou em logs.
   - O registro de acesso e o log gravam somente contagens (`enviados`, `falhas`, `modo`).
4. **Contrato e tela:**
   - O `envio_parcial` do `vc_meta` e a experiência na barra de rodapé não mudam; o usuário recebe confirmação clara do modo utilizado (enviado via provedor ou enfileirado para o PC).

## 4. Consequências

- **Zero risco de regressão na Etapa 1:** sem as variáveis no Render, o comportamento é idêntico ao atual.
- **Zero mudança obrigatória de governança:** não requer alteração prévia em `render.yaml` nem novas dependências em `requirements.txt`.
- **Segurança auditável:** testes automatizados validam ausência de SMTP/Microsoft Graph, exigência de HTTPS, recusa de log com e-mail e fallback automático para a fila do robô.
