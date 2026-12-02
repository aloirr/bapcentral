// T-0064: entra como admin (troca a senha na 1ª vez) e tira os 2 PNGs (1366 e 390 px, páginas inteiras, escala 1).
// `antes` e `REAL=1` (a tela implementada, T-0064) = a tela real, sem trocar nada. Os outros cenários trocam o conteúdo do `.vz` pelo fragmento <template id="NOME"> de proposta.html
// e acrescentam o <style> da proposta (as classes novas). Imprime a largura da rolagem e o que passou da tela (texto cortado).
const { chromium } = require('playwright');
const fs = require('fs');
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
  const real = nome === 'antes' || process.env.REAL === '1';
  const html = real ? '' : fs.readFileSync(process.env.PROPOSTA, 'utf8');
  const estilo = (html.match(/<style>([\s\S]*?)<\/style>/) || [])[1] || '';
  const frag = (html.match(new RegExp('<template id="' + nome + '">([\\s\\S]*?)</template>')) || [])[1];
  if (!real && !frag) throw new Error('sem fragmento para ' + nome);
  const faixa = frag ? (frag.match(/<!--faixa:(.*?)\|(.*?)-->/) || []) : [];
  for (const [w, h, sufixo] of [[1366, 768, '1366'], [390, 844, '390']]) {
    await p.setViewportSize({ width: w, height: h });
    await p.goto(process.env.BASE + '/visitas/atualizar');
    if (frag) await p.evaluate(([f, css, sit, cor]) => {
      const k = [...document.querySelectorAll('.bc3-k')].find(x => /situa/i.test(x.querySelector('small').textContent));   // a faixa verde: mesmo estado do bloco Agora
      if (k && sit) { k.querySelector('b').textContent = sit; k.className = 'bc3-k' + (cor ? ' t-' + cor : ''); }
      const s = document.createElement('style'); s.textContent = css; document.head.appendChild(s);
      document.querySelector('.vz').innerHTML = f;
    }, [frag, estilo, faixa[1], faixa[2]]);
    if (nome === 'antes') await p.evaluate(() => { const x = document.querySelector('.vz-det'); if (x) x.open = true; });   // como o admin deixou aberto
    const r = await p.evaluate(() => ({
      larg: document.documentElement.scrollWidth, alt: document.documentElement.scrollHeight,
      cortados: [...document.querySelectorAll('.vz *')].filter(e => e.scrollWidth > e.clientWidth + 1 && getComputedStyle(e).overflowX !== 'visible').map(e => e.className || e.tagName).slice(0, 5),
      fora: [...document.querySelectorAll('.vz *')].filter(e => e.getBoundingClientRect().right > innerWidth + 1).map(e => e.className || e.tagName).slice(0, 5) }));
    console.log(nome, sufixo, JSON.stringify(r));
    await p.screenshot({ path: `${d}/${nome}-${sufixo}.png`, fullPage: true });
  }
  await b.close();
})();
