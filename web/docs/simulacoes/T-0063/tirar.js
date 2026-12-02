// T-0063: entra como admin, troca a senha na primeira vez e tira os 2 PNGs (1366x768 e 390 px, escala 1).
const { chromium } = require('playwright');
(async () => {
  const b = await chromium.launch({ channel: 'chromium', args: ['--lang=pt-BR'] });
  const ctx = await b.newContext({ viewport: { width: 1366, height: 768 }, deviceScaleFactor: 1, locale: 'pt-BR', timezoneId: 'America/Manaus' });
  const p = await ctx.newPage();
  const NOVA = 'nova-senha-forte-1', INICIAL = 'senha-inicial-123';
  async function entrar(senha) {
    await p.goto(process.env.BASE + '/login');
    await p.fill('input[name=usuario]', 'admin.teste'); await p.fill('input[name=senha]', senha);
    await Promise.all([p.waitForLoadState('load'), p.click('button[type=submit]')]);
  }
  await entrar(NOVA);                                              // a 2ª rodada do script já tem a senha trocada
  if (p.url().includes('/login')) {
    await entrar(INICIAL);                                         // 1ª vez: o site pede a troca da senha
    await p.fill('input[name=atual]', INICIAL); await p.fill('input[name=nova]', NOVA); await p.fill('input[name=confirma]', NOVA);
    await Promise.all([p.waitForLoadState('load'), p.click('form.caixa button[type=submit]')]);
    if (p.url().includes('/login')) await entrar(NOVA);
  }
  const nome = process.env.NOME, d = process.env.SAIDA;
  for (const [w, h, sufixo] of [[1366, 768, '1366'], [390, 844, '390']]) {
    await p.setViewportSize({ width: w, height: h });
    await p.goto(process.env.BASE + '/visitas/atualizar');
    const larg = await p.evaluate(() => document.documentElement.scrollWidth); console.log(nome, sufixo, 'largura', larg);
    await p.screenshot({ path: `${d}/${nome}-${sufixo}.png`, fullPage: sufixo === '390' });
  }
  await b.close();
})();
