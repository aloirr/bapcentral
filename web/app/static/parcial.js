/* T-0026/T-0062: enviar a parcial (Web Share com arquivo), copiar a imagem e, sem isso, baixar */
(function () {
  var env = document.getElementById('enviar'), cop = document.getElementById('copiar'),
      bai = document.getElementById('baixar-img'), msg = document.getElementById('msg-copia');
  if (!cop) return;
  function busca(url) {
    return fetch(url, { credentials: 'same-origin' }).then(function (r) {
      if (!r.ok) throw new Error('http');
      return r.blob();
    });
  }
  function copiar() {
    if (!(navigator.clipboard && window.ClipboardItem)) return Promise.resolve(false);
    return busca(cop.dataset.url)
      .then(function (b) { return navigator.clipboard.write([new ClipboardItem({ 'image/png': b })]); })
      .then(function () { return true; });
  }
  function baixar() {
    msg.textContent = 'Este navegador não envia nem copia imagem: baixei o arquivo.';
    if (bai) bai.click();
  }
  cop.addEventListener('click', function () {
    msg.textContent = '';
    copiar().then(function (ok) {
      if (ok) msg.textContent = 'Imagem copiada: abra o WhatsApp e cole.';
      else msg.textContent = 'Este navegador não copia imagem: use Baixar imagem.';
    }).catch(function () { msg.textContent = 'Não consegui copiar: use Baixar imagem.'; });
  });
  if (!env) return;
  env.addEventListener('click', function () {
    msg.textContent = '';
    busca(env.dataset.url).then(function (blob) {
      var f = new File([blob], env.dataset.nome || 'parcial.png', { type: 'image/png' });
      var dados = { files: [f], title: env.dataset.titulo || 'Parcial' };
      if (navigator.share && navigator.canShare && navigator.canShare({ files: [f] })) {
        return navigator.share(dados).then(function () { msg.textContent = 'Parcial enviada.'; });
      }
      return copiar().then(function (ok) {
        if (ok) msg.textContent = 'Imagem copiada: abra o WhatsApp e cole.';
        else baixar();
      });
    }).catch(function (e) {
      if (e && e.name === 'AbortError') return;      // a pessoa cancelou o compartilhamento: não é erro
      msg.textContent = 'Não consegui enviar: use Baixar imagem.';
    });
  });
})();
