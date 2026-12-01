// T-0069: tira os PNG da simulação (deviceScaleFactor 1). Uso: node fotografar.mjs <pasta-dos-html> <pasta-de-saída>
import { createRequire } from 'node:module';
import { pathToFileURL } from 'node:url';
import { resolve } from 'node:path';
const require = createRequire('/opt/node-tools/node_modules/');
const { chromium } = require('playwright');
const [de, para] = process.argv.slice(2);
const fotos = [['a1', '01-mes-atual-dia-comum'], ['b1', '02-dia-1-abre-no-mes-anterior'], ['b2', '02b-dia-1-mes-atual-escolhido'], ['c1', '03-mes-anterior-fechado'],
               ['d1', '04-mes-escolhido-set26'], ['e1', '05-intervalo-seletor-aberto'], ['a2', '06-produtividade-mes-atual'], ['e2', '07-produtividade-intervalo'],
               ['f1', '08-faturamento-mes-atual'], ['f2', '09-faturamento-mes-fechado'], ['f3', '10-volume-mes-atual'], ['f4', '11-volume-mes-fechado']];
const tams = [['pc', 1366, 900], ['cel', 390, 844]];
const b = await chromium.launch({ channel: 'chromium', args: ['--lang=pt-BR'], env: { ...process.env, LANG: 'pt_BR.UTF-8' } });
for (const [html, nome] of fotos) {
  for (const [suf, w, h] of tams) {
    const alto = /^07/.test(nome) ? (w > 700 ? 1750 : 3200) : /^06/.test(nome) ? (w > 700 ? 1250 : 2200) : /^(0[89]|1[01])/.test(nome) ? (w > 700 ? 1250 : 1300) : h;
    const ctx = await b.newContext({ viewport: { width: w, height: alto }, deviceScaleFactor: 1, locale: 'pt-BR', timezoneId: 'America/Manaus' });
    const p = await ctx.newPage();
    await p.goto(pathToFileURL(resolve(de, html + '.html')).href);
    const larg = await p.evaluate(() => document.documentElement.scrollWidth);
    console.log(`${nome}-${suf}: largura ${larg} (tela ${w})`);
    if (larg > w) { console.error('FALHA: passa da largura'); process.exitCode = 1; }
    await p.screenshot({ path: resolve(para, `${nome}-${suf}.png`) });
    await ctx.close();
  }
}
await b.close();
