// T-0064 (tela implementada): entra como admin (troca a senha na 1ª vez) e tira os 2 PNGs (1366 e 390 px, páginas inteiras, escala 1)
// da tela REAL, sem trocar nada. Imprime a largura da rolagem e o que passou da tela (texto cortado).
const { chromium } = require('playwright');
(async () => {
  const b = await chromium.launch({ channel: 'chromium', args: ['--lang=pt-BR'], env: { ...process.env, LANG: 'pt_BR.UTF-8', LANGUAGE: 'pt-BR', LC_ALL: 'pt_BR.UTF-8' } });
  const ctx = await b.newContext({ viewport: { width: 1366, height: 768 }, deviceScaleFactor: 1, locale: 'pt-BR', timezoneId: 'America/Manaus' });
  const p = await ctx.newPage();
  const NOVA = 'nova-senha-forte-1', INICIAL = 'senha-inicial-123';
  async function entrar(senha) {
    await p.goto(process.env.BASE + '/login');
    await p.fill('input[name=usuario]', 'admin.teste'); await p.fill('input[name=senha]', senha);
    await Promise.all([p.waitForLoadState('load'), p.click('button[type=submit]')]);
  }
  await entrar(NOVA);
  if (p.url().includes('/login')) {
    await entrar(INICIAL);
    await p.fill('input[name=atual]', INICIAL); await p.fill('input[name=nova]', NOVA); await p.fill('input[name=confirma]', NOVA);
    await Promise.all([p.waitForLoadState('load'), p.click('form.caixa button[type=submit]')]);
    if (p.url().includes('/login')) await entrar(NOVA);
  }
  const nome = process.env.NOME, d = process.env.SAIDA;
  for (const [w, h, sufixo] of [[1366, 768, '1366'], [390, 844, '390']]) {
    await p.setViewportSize({ width: w, height: h });
    await p.goto(process.env.BASE + '/visitas/atualizar');
    const r = await p.evaluate(() => ({
      larg: document.documentElement.scrollWidth, alt: document.documentElement.scrollHeight,
      cortados: [...document.querySelectorAll('.vz *')].filter(e => e.scrollWidth > e.clientWidth + 1 && getComputedStyle(e).overflowX !== 'visible').map(e => e.className || e.tagName).slice(0, 5),
      fora: [...document.querySelectorAll('.vz *')].filter(e => e.getBoundingClientRect().right > innerWidth + 1).map(e => e.className || e.tagName).slice(0, 5) }));
    console.log(nome, sufixo, JSON.stringify(r));
    await p.screenshot({ path: `${d}/${nome}-${sufixo}.png`, fullPage: true });
  }
  await b.close();
})();
