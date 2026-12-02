/* T-0026/T-0062: enviar a parcial (Web Share com arquivo), copiar a imagem e, sem isso, baixar.
   O PNG é buscado ao abrir a página (a troca de período recarrega): no iOS o navigator.share precisa ser chamado
   direto no toque, sem esperar rede antes. */
(function () {
  var env = document.getElementById('enviar'), cop = document.getElementById('copiar'),
      bai = document.getElementById('baixar-img'), msg = document.getElementById('msg-copia');
  if (!cop) return;
  var TEXTOS = {
    copiada: 'Imagem copiada: abra o WhatsApp e cole.',
    enviada: 'Parcial enviada.',
    baixada: 'Imagem baixada: anexe no WhatsApp.',
    falha: 'Não consegui enviar: use Baixar imagem.',
    copiaFalha: 'Não consegui copiar: use Baixar imagem.'
  };
  function avisa(estado) { msg.textContent = TEXTOS[estado] || ''; }
  var pronto = fetch(cop.dataset.url, { credentials: 'same-origin' })
    .then(function (r) { if (!r.ok) throw new Error('http'); return r.blob(); });
  var img = document.querySelector('figure.parcial img[data-src]');
  function direto() { if (img) { img.onerror = null; img.src = img.dataset.src; } }      // uma vez só, sem laço
  if (img) img.onerror = direto;                                                        // o blob não carregou: o PNG direto
  pronto.then(function (b) { if (img) img.src = URL.createObjectURL(b); })              // a mesma resposta serve à imagem
    .catch(direto);                                                                     // sem blob, o <img> carrega o PNG sozinho
  function copiaBlob() {                                // plano B: o blob já baixado no lugar da promise
    return pronto.then(function (b) { return navigator.clipboard.write([new ClipboardItem({ 'image/png': b })]); })
      .then(function () { return true; });
  }
  function copiar() {                                   // síncrono no clique (Safari); sem Promise no ClipboardItem, usa o blob
    if (!(navigator.clipboard && window.ClipboardItem)) return Promise.resolve(false);
    try {
      return navigator.clipboard.write([new ClipboardItem({ 'image/png': pronto })])
        .then(function () { return true; }).catch(copiaBlob);
    } catch (e) {
      return copiaBlob();
    }
  }
  function recurso() {                              // copiar e, se não der, baixar
    return copiar().catch(function () { return false; }).then(function (ok) {
      if (ok) { avisa('copiada'); return; }
      if (bai) { bai.click(); avisa('baixada'); } else avisa('falha');
    });
  }
  cop.addEventListener('click', function () {
    avisa('');
    copiar().then(function (ok) { avisa(ok ? 'copiada' : 'copiaFalha'); })
      .catch(function () { avisa('copiaFalha'); });
  });
  if (!env) return;
  var blobPng = null;
  pronto.then(function (b) { blobPng = b; }).catch(function () {});
  env.addEventListener('click', function () {
    avisa('');
    if (!blobPng) { pronto.then(recurso).catch(function () { avisa('falha'); }); return; }
    var f = new File([blobPng], env.dataset.nome || 'parcial.png', { type: 'image/png' });
    if (navigator.share && navigator.canShare && navigator.canShare({ files: [f] })) {
      navigator.share({ files: [f], title: env.dataset.titulo || 'Parcial' })     // direto no toque (iOS)
        .then(function () { avisa('enviada'); })
        .catch(function (e) {
          if (e && e.name === 'AbortError') return;     // a pessoa cancelou: não é erro
          recurso();                             // NotAllowedError etc.: copiar e, por fim, baixar
        });
      return;
    }
    recurso();
  });
})();
