// node fotografar.mjs <pasta-dos-html> <pasta-de-saída>: 7 telas do Painel real (fixture de teste) em 1366 e 390 px.
// Sonda: falha se a página rolar para o lado ou se algum elemento visível passar da borda direita da tela.
import { createRequire } from 'node:module';
import { pathToFileURL } from 'node:url';
import { resolve } from 'node:path';
const require = createRequire('/opt/node-tools/node_modules/');
const { chromium } = require('playwright');
const [de, para] = process.argv.slice(2);
const fotos = [['p1', 'impl-01-supervisor-faturamento'], ['p2', 'impl-02-supervisor-resultado-aviso'],
               ['p3', 'impl-03-mes-fechado-resultado'], ['p4', 'impl-04-mes-fechado-supervisor-faturamento'],
               ['p5', 'impl-05-estado-am-faturamento'], ['p6', 'impl-06-estado-am-resultado'],
               ['p7', 'impl-07-mes-fechado-produtividade']];
const b = await chromium.launch({ channel: 'chromium', args: ['--lang=pt-BR'] });
for (const [html, nome] of fotos) {
  for (const [suf, w, h] of [['pc', 1366, 900], ['cel', 390, 844]]) {
    const ctx = await b.newContext({ viewport: { width: w, height: h }, deviceScaleFactor: 1, locale: 'pt-BR', timezoneId: 'America/Manaus' });
    const p = await ctx.newPage();
    await p.goto(pathToFileURL(resolve(de, html + '.html')).href);
    const larg = await p.evaluate(() => document.documentElement.scrollWidth);
    const fora = await p.evaluate((w) => [...document.querySelectorAll('.bc3-corpo *')].filter((e) => {
      const r = e.getBoundingClientRect();
      return r.width > 0 && r.right > w + 1 && !e.closest('.rrm, .graficos, .rolagem-dados, .tab-wrap, details, [hidden]');   // as caixas que rolam por dentro ficam de fora
    }).slice(0, 3).map((e) => e.className || e.tagName), w);
    if (larg > w || fora.length) { console.error('FALHA', nome, suf, larg, fora); process.exitCode = 1; }
    await p.screenshot({ path: resolve(para, `${nome}-${suf}.png`) });
    await ctx.close();
  }
}
await b.close();
