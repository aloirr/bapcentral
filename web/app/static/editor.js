// O servidor continua validando perfil, CSRF, chave da linha e valores.
(function () {
  "use strict";
  const janela = document.querySelector("dialog.editor");
  if (!janela || !janela.showModal) return;
  const corpo = janela.querySelector(".editor-corpo");
  const titulo = janela.querySelector("h2");
  const rodape = janela.querySelector("footer");
  let origem, alterado = false, ocupado = false;

  function descartar() {
    return !ocupado && (!alterado || confirm("Descartar as alterações?"));
  }
  function fechar() {
    if (descartar()) janela.close();
  }
  janela.addEventListener("cancel", e => {
    if (!descartar()) e.preventDefault();
  });
  janela.addEventListener("close", () => {
    document.body.classList.remove("bc3-modal-aberto");
    corpo.replaceChildren();
    rodape.replaceChildren();
    alterado = false;
    origem.focus({preventScroll:true});
  });
  janela.addEventListener("input", () => { alterado = true; });

  function exibir(editor) {
    titulo.textContent = editor.dataset.editor;
    corpo.replaceChildren(editor);
    const acoes = editor.querySelector(".ed-botoes, .bc3-rodape");
    if (editor.id === "f-editar") acoes.querySelector("button[type=submit]").setAttribute("form", editor.id);
    rodape.replaceChildren(...acoes.childNodes);
    acoes.remove();
    const voltar = rodape.querySelector(".ed-cancelar, a[href='/farol/vc_champions']");
    voltar.dataset.fechar = "";
    voltar.textContent = "Cancelar";
    if (editor.id === "f-editar") editor.classList.remove("caixa");
    else window.montarCampanha(editor.querySelector("form"));
    corpo.scrollTop = 0;
    const primeiro = corpo.querySelector("[aria-invalid=true], [role=alert]") ||
      corpo.querySelector("input:not([type=hidden]), select, textarea:not([hidden])");
    if (primeiro) {
      if (primeiro.matches("[role=alert]")) primeiro.tabIndex = -1;
      primeiro.focus();
    }
  }

  function aviso(texto) {
    const p = document.createElement("p");
    p.setAttribute("role","alert");
    p.className = "erro";
    p.textContent = texto;
    corpo.prepend(p);
    corpo.scrollTop = 0;
  }
  async function carregar(url, form) {
    if (ocupado) return;
    ocupado = true;
    janela.setAttribute("aria-busy", "true");
    try {
      const opcoes = form ? {method:"POST", body:new URLSearchParams(new FormData(form))} : {};
      const resposta = await fetch(url, {...opcoes, mode:"same-origin"});
      const doc = new DOMParser().parseFromString(await resposta.text(), "text/html");
      const editor = doc.querySelector("[data-editor]");
      if (editor) {
        alterado = !!form && !resposta.redirected;
        exibir(editor);
      } else if (form && resposta.ok && resposta.redirected &&
                 new URL(resposta.url).pathname === location.pathname) {
        // A fila só marca a edição, sem mudar o valor até o retorno do PC.
        const grupo = origem.closest(".bc3-col-acoes, .bc3-ed, .bc3-rodape");
        if (grupo) {
          const marca = grupo.querySelector(".ed-marca") || document.createElement("span");
          marca.className = "ed-marca ed-pend";
          marca.textContent = "Aguardando o PC";
          marca.removeAttribute("title");
          marca.setAttribute("role", "status");
          grupo.append(marca);
        }
        janela.close();
      } else {
        aviso(doc.querySelector("[role=alert], .erro")?.textContent ||
              "Não foi possível acessar o cadastro. Confira sua sessão.");
      }
    } catch {
      aviso(form ? "Não foi possível confirmar o envio. Confira o farol antes de tentar novamente."
                 : "Não foi possível abrir o cadastro. Tente novamente.");
    } finally {
      ocupado = false;
      janela.removeAttribute("aria-busy");
    }
  }

  document.addEventListener("click", e => {
    if (e.target.closest("dialog.editor [data-fechar]")) {
      e.preventDefault();
      fechar();
      return;
    }
    const link = e.target.closest("a[href]");
    if (!link || e.ctrlKey || e.shiftKey || e.metaKey || e.altKey || e.button ||
        link.origin !== location.origin || !/^\/farol\/\w+\/(editar|parametros)$/.test(link.pathname)) return;
    e.preventDefault();
    if (janela.open) {
      if (!descartar()) return;
    } else {
      const menu = link.closest("details[data-acoes-menu]");
      origem = menu ? menu.querySelector("summary") : link;
      if (menu) menu.open = false;
      titulo.textContent = "Carregando…";
      document.body.classList.add("bc3-modal-aberto");
      janela.showModal();
    }
    carregar(link.href);
  });

  janela.addEventListener("submit", e => {
    e.preventDefault();
    carregar(e.target.action, e.target);
  });
})();
