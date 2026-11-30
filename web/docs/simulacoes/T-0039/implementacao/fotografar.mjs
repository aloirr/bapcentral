// node fotografar.mjs <pasta-dos-html> <pasta-de-saída>: 1366 e 390 px do Painel real com a fixture de teste
import { createRequire } from 'node:module';
import { pathToFileURL } from 'node:url';
import { resolve } from 'node:path';
const require = createRequire('/opt/node-tools/node_modules/');
const { chromium } = require('playwright');
const [de, para] = process.argv.slice(2);
const fotos = [['p1', 'impl-01-supervisor'], ['p2', 'impl-02-mes-fechado']];
const b = await chromium.launch({ channel: 'chromium', args: ['--lang=pt-BR'] });
for (const [html, nome] of fotos) {
  for (const [suf, w, h] of [['pc', 1366, 900], ['cel', 390, 844]]) {
    const ctx = await b.newContext({ viewport: { width: w, height: h }, deviceScaleFactor: 1, locale: 'pt-BR', timezoneId: 'America/Manaus' });
    const p = await ctx.newPage();
    await p.goto(pathToFileURL(resolve(de, html + '.html')).href);
    const larg = await p.evaluate(() => document.documentElement.scrollWidth);
    if (larg > w) { console.error('FALHA: passa da largura', nome, suf, larg); process.exitCode = 1; }
    await p.screenshot({ path: resolve(para, `${nome}-${suf}.png`) });
    await ctx.close();
  }
}
await b.close();
