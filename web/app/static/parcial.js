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
    falha: 'Não consegui enviar: use Baixar imagem.'
  };
  function avisa(estado) { msg.textContent = TEXTOS[estado] || ''; }
  var pronto = fetch(cop.dataset.url, { credentials: 'same-origin' })
    .then(function (r) { if (!r.ok) throw new Error('http'); return r.blob(); });
  pronto.catch(function () {});                         // a falha aparece só no clique
  function copiar(blob) {
    if (!(navigator.clipboard && window.ClipboardItem)) return Promise.resolve(false);
    return navigator.clipboard.write([new ClipboardItem({ 'image/png': blob })]).then(function () { return true; });
  }
  function recurso(blob) {                              // copiar e, se não der, baixar
    return copiar(blob).catch(function () { return false; }).then(function (ok) {
      if (ok) { avisa('copiada'); return; }
      if (bai) { bai.click(); avisa('baixada'); } else avisa('falha');
    });
  }
  cop.addEventListener('click', function () {
    avisa('');
    pronto.then(copiar).then(function (ok) { if (ok) avisa('copiada'); else avisa('falha'); })
      .catch(function () { avisa('falha'); });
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
          recurso(blobPng);                             // NotAllowedError etc.: copiar e, por fim, baixar
        });
      return;
    }
    recurso(blobPng);
  });
})();
