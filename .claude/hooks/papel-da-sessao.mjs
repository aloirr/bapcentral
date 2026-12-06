// SessionStart: diz à sessão principal QUEM ela é, pela variável BAP_AGENTE do ambiente do claude.ai/code.
//   Ambiente "BapCentral-GP" → BAP_AGENTE=gerente-projetos · sessão manual do dono do produto → BAP_AGENTE=alexandre.
// O texto impresso entra no contexto da sessão (hook SessionStart). Sem a variável, a sessão fica sem papel e os
// guardiões a tratam como restrita (não altera nada no repositório). Subagentes não passam por aqui.
import { readFileSync, existsSync } from 'node:fs';
import { join } from 'node:path';
import { RAIZ, AGENTES } from '../../scripts/coord-lib.mjs';

const agente = String(process.env.BAP_AGENTE || '').trim().toLowerCase();
const linhas = [];
if (!agente) {
  linhas.push(
    'PAPEL DA SESSÃO: nenhum (a variável BAP_AGENTE não está definida neste ambiente).',
    'Os guardiões tratam esta sessão como restrita: ela não altera arquivos do repositório nem envia recado.',
    'Se você é o Alexandre: abra a sessão no ambiente "BapCentral-GP" (gerente-projetos) ou defina BAP_AGENTE=alexandre.',
  );
} else if (agente === 'po') {
  linhas.push(
    'PAPEL DA SESSÃO: o papel "po" foi descontinuado (diretriz de 06/12/2026).',
    'Os guardiões tratam esta sessão como restrita: use "BapCentral-GP" (gerente-projetos) ou BAP_AGENTE=alexandre.',
  );
} else if (agente === 'alexandre') {
  linhas.push('PAPEL DA SESSÃO: alexandre (dono do produto, sessão manual). Sem papel de agente; o guardião libera governança.');
} else if (!AGENTES.includes(agente)) {
  linhas.push(`PAPEL DA SESSÃO: "${agente}" não é agente do time (${AGENTES.filter((a) => a !== 'po').join(', ')}). Corrija BAP_AGENTE no ambiente.`);
} else {
  const arq = join(RAIZ, '.claude', 'agents', `${agente}.md`);
  const txt = existsSync(arq) ? readFileSync(arq, 'utf8') : '';
  const corpo = txt.replace(/^---[\s\S]*?\n---\n/, '').trim();
  const inicial = (txt.match(/^initialPrompt:\s*"(.*)"\s*$/m) || [])[1] || '';
  linhas.push(
    `PAPEL DA SESSÃO: você é o agente **${agente}** do time BAP Tools (variável BAP_AGENTE).`,
    `Siga integralmente as instruções abaixo (cópia de .claude/agents/${agente}.md). Os guardiões te identificam como ${agente}.`,
    inicial ? `Primeira coisa a fazer: ${inicial}` : '',
    '',
    corpo,
  );
}
process.stdout.write(linhas.filter((l) => l !== null).join('\n') + '\n');
