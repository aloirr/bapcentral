// T-0066: entra como admin (troca a senha na 1ª vez) e tira os 2 PNGs (1366 e 390 px, páginas inteiras, escala 1).
// `REAL=1` (c-sem-token) = a tela real, sem trocar nada. Nos outros cenários, a página real recebe só os pedaços de
// <template id="NOME"> de proposta.html marcados com data-troca ("aviso-fim" = o final da frase da pausa; "diag-recado" e
// "diag-barra" = o conteúdo dos slots de mesmo nome; "topo-erro" = a recusa no topo) e o <style> da proposta (2ª rodada: nenhum). Imprime a largura da rolagem e o que passou da tela.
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
  const real = process.env.REAL === '1';
  const html = real ? '' : fs.readFileSync(process.env.PROPOSTA, 'utf8');
  const estilo = (html.match(/<style>([\s\S]*?)<\/style>/) || [])[1] || '';
  const frag = (html.match(new RegExp('<template id="' + nome + '">([\\s\\S]*?)</template>')) || [])[1];
  if (!real && !frag) throw new Error('sem fragmento para ' + nome);
  for (const [w, h, sufixo] of [[1366, 768, '1366'], [390, 844, '390']]) {
    await p.setViewportSize({ width: w, height: h });
    await p.goto(process.env.BASE + '/visitas/atualizar');
    if (frag) await p.evaluate(([f, css]) => {
      const s = document.createElement('style'); s.textContent = css; document.head.appendChild(s);
      const t = document.createElement('div'); t.innerHTML = f;
      for (const x of t.querySelectorAll('[data-troca]')) {
        const k = x.getAttribute('data-troca');
        if (k === 'topo-erro') document.querySelector('.vz').insertAdjacentHTML('afterbegin', x.innerHTML);   // a recusa do servidor, como o `erro` de hoje
        else if (k === 'aviso-fim') { const sp = document.querySelector('.vz-pausa span'); sp.textContent = sp.textContent.replace(/;[^;]*$/, '; ' + x.textContent.trim()); }
        else document.querySelector('.vz [data-vz="' + k + '"]').innerHTML = x.innerHTML;
      }
    }, [frag, estilo]);
    const r = await p.evaluate(() => ({
      larg: document.documentElement.scrollWidth, alt: document.documentElement.scrollHeight,
      cortados: [...document.querySelectorAll('.vz *')].filter(e => e.scrollWidth > e.clientWidth + 1 && getComputedStyle(e).overflowX !== 'visible').map(e => e.className || e.tagName).slice(0, 5),
      fora: [...document.querySelectorAll('.vz *')].filter(e => e.getBoundingClientRect().right > innerWidth + 1).map(e => e.className || e.tagName).slice(0, 5),
      alvos: [...document.querySelectorAll('.vz-barra button')].map(e => Math.round(e.getBoundingClientRect().height)) }));
    console.log(nome, sufixo, JSON.stringify(r));
    await p.screenshot({ path: `${d}/${nome}-${sufixo}.png`, fullPage: true });
  }
  await b.close();
})();
