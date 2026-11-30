// T-0039: tira os PNG da simulação. Uso: node fotografar.mjs <pasta-dos-html> <pasta-de-saída>
import { createRequire } from 'node:module';
import { pathToFileURL } from 'node:url';
import { resolve } from 'node:path';
const require = createRequire('/opt/node-tools/node_modules/');
const { chromium } = require('playwright');
const [de, para] = process.argv.slice(2);
// [html, nome, [[sufixo, largura, altura]], rolar]
const fotos = [
  ['p1', '01-mes-corrente-supervisor', [['pc', 1366, 900], ['cel', 390, 844]], false],
  ['p2', '02-mes-anterior-fechado', [['pc', 1366, 900], ['cel', 390, 844]], false],
  ['p3', '03-rodape-fixo-exportar-excel', [['pc', 1366, 900], ['cel', 390, 844]], false],
  ['p4', '04-ultima-linha-esticada', [['pc', 1366, 1250]], false],
  ['p5', '05-estado-escolhido', [['pc', 1366, 900]], false],
];
const b = await chromium.launch({ channel: 'chromium', args: ['--lang=pt-BR'], env: { ...process.env, LANG: 'pt_BR.UTF-8' } });
for (const [html, nome, tams, rolar] of fotos) {
  for (const [suf, w, h] of tams) {
    const ctx = await b.newContext({ viewport: { width: w, height: h }, deviceScaleFactor: 2, locale: 'pt-BR', timezoneId: 'America/Manaus' });
    const p = await ctx.newPage();
    await p.goto(pathToFileURL(resolve(de, html + '.html')).href);
    const larg = await p.evaluate(() => document.documentElement.scrollWidth);
    console.log(`${nome}-${suf}: largura ${larg} (tela ${w})`);
    if (larg > w) { console.error('FALHA: passa da largura'); process.exitCode = 1; }
    if (rolar) await p.evaluate(() => { const a = document.querySelector('.painel-corpo'); [a, document.scrollingElement, document.querySelector('.rrm'), document.querySelector('.graficos')].forEach(e => { if (e) e.scrollTop = 220; }); });
    await p.screenshot({ path: resolve(para, `${nome}-${suf}.png`) });
    await ctx.close();
  }
}
await b.close();
