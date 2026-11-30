/* T-0064 (RN-VIS-010): a tela "Atualizar visitas" se atualiza sozinha enquanto há rodada ou diagnóstico a esperar.
   A cada `data-atualiza` segundos (20) pede a PRÓPRIA página (mesma sessão e perfil; nenhuma rota nova, nenhum dado novo) e
   troca JUNTOS a faixa Situação e todo bloco marcado com `data-vz` (Agora, aviso, Período, Diagnóstico, a importar e Últimas
   rodadas), sem recarregar. Não apaga o que o usuário digitou (`data-vz-digitavel`: só liga/desliga o campo) nem o foco.
   Só com a aba visível. Para sozinha quando a página nova já não traz `data-atualiza` (depois dessa última troca).
   Falha de rede: tenta na próxima, sem mensagem e sem acumular (um pedido por vez). Sem JS, a página funciona igual. */
(function () {
  'use strict';
  var raiz = document.querySelector('.vz[data-atualiza]');
  if (!raiz || !window.fetch || !window.DOMParser) return;
  var seg = parseInt(raiz.getAttribute('data-atualiza'), 10) || 20;
  var timer = null, ocupado = false, parou = false;

  function agenda() {
    clearTimeout(timer);
    if (!parou) timer = setTimeout(tick, seg * 1000);
  }

  function tick() {
    if (document.hidden) { agenda(); return; }       // aba escondida: não consulta (volta pelo visibilitychange)
    puxa();
  }

  function nomes(no) {
    return Array.prototype.map.call(no.querySelectorAll('input'), function (i) { return i.name; }).join(',');
  }

  function trocar(velho, novo) {
    if (velho.hasAttribute('data-vz-digitavel') && nomes(velho) === nomes(novo)) {
      // o usuário pode estar digitando: mantém o valor e o foco; só acompanha o ligado/desligado
      Array.prototype.forEach.call(novo.querySelectorAll('input'), function (n) {
        var v = velho.querySelector('input[name="' + n.name + '"]');
        if (v && v.disabled !== n.disabled) v.disabled = n.disabled;
      });
      return;
    }
    if (velho.outerHTML === novo.outerHTML) return;  // igual: não mexe (preserva o foco e a seleção)
    velho.replaceWith(document.importNode(novo, true));
  }

  function aplica(doc) {
    var ativo = document.activeElement, idFoco = ativo && ativo.id;
    var fx = document.querySelector('.bc3-faixa .bc3-ks'), fn = doc.querySelector('.bc3-faixa .bc3-ks');
    if (fx && fn) trocar(fx, fn);                    // a faixa Situação, junto com o resto
    Array.prototype.forEach.call(document.querySelectorAll('.vz [data-vz]'), function (velho) {
      var novo = doc.querySelector('.vz [data-vz="' + velho.getAttribute('data-vz') + '"]');
      if (novo) trocar(velho, novo);
    });
    var rn = doc.querySelector('.vz');
    if (rn && rn.hasAttribute('data-atualiza')) raiz.setAttribute('data-atualiza', rn.getAttribute('data-atualiza'));
    else { raiz.removeAttribute('data-atualiza'); parou = true; }     // nada mais a esperar: esta foi a última troca
    if (idFoco && (!ativo || !document.contains(ativo))) {            // o nó com foco foi trocado: devolve o foco ao igual
      var igual = document.getElementById(idFoco);
      if (igual && !igual.disabled) igual.focus();
    }
  }

  function puxa() {
    if (ocupado) return;
    ocupado = true;
    fetch('/visitas/atualizar', { credentials: 'same-origin', cache: 'no-store', headers: { 'X-Requested-With': 'fetch' } })
      .then(function (r) {
        if (r.redirected || !r.ok) throw new Error('fora');   // sessão vencida ou erro: não troca nada, tenta na próxima
        return r.text();
      })
      .then(function (txt) {
        var doc = new DOMParser().parseFromString(txt, 'text/html');
        if (doc.querySelector('.vz')) aplica(doc);
      })
      .catch(function () { /* sem mensagem: a próxima tentativa vem no prazo */ })
      .then(function () { ocupado = false; agenda(); });
  }

  document.addEventListener('visibilitychange', function () {
    if (!document.hidden && !parou && !ocupado) { clearTimeout(timer); puxa(); }   // voltou à aba: atualiza já
  });
  agenda();
})();
