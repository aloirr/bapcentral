// T-0050 / T-0068: tela de Usuários — filtros da lista, modais (Novo usuário / Editar), abas (Dados / Faróis e acesso)
// e atualização dinâmica dos faróis do perfil na criação.
(function () {
  "use strict";

  // 1. Perfil na criação de usuário: troca o conjunto de faróis exibido
  var sel = document.getElementById("u-perfil"), lista = document.getElementById("u-lista");
  function aplicarPerfil() {
    if (!sel) return;
    var conj = document.querySelectorAll(".f-conj");
    for (var i = 0; i < conj.length; i++) {
      var ativo = conj[i].getAttribute("data-perfil") === sel.value;
      conj[i].hidden = !ativo;
      var caixas = conj[i].querySelectorAll("input");
      for (var k = 0; k < caixas.length; k++) caixas[k].disabled = !ativo;
    }
    if (lista) lista.disabled = false;
  }
  if (sel) {
    sel.addEventListener("change", aplicarPerfil);
    aplicarPerfil();
  }

  // 2. Filtros locais da tabela (Perfil, Situação, Buscar)
  var fPerfil = document.getElementById("u-filtro-perfil");
  var fSit = document.getElementById("u-filtro-sit");
  var fBusca = document.getElementById("u-filtro-busca");
  var semRes = document.getElementById("u-sem-resultado");
  function filtrar() {
    var p = fPerfil ? fPerfil.value : "";
    var s = fSit ? fSit.value : "";
    var q = fBusca ? fBusca.value.trim().toLowerCase() : "";
    var linhas = document.querySelectorAll("tr[data-u-linha]");
    var vis = 0;
    for (var i = 0; i < linhas.length; i++) {
      var tr = linhas[i];
      var ok = (!p || tr.getAttribute("data-u-perfil") === p) &&
               (!s || tr.getAttribute("data-u-sit") === s) &&
               (!q || tr.getAttribute("data-u-linha").toLowerCase().indexOf(q) !== -1);
      tr.hidden = !ok;
      if (ok) vis++;
    }
    if (semRes) semRes.hidden = vis > 0;
  }
  if (fPerfil) fPerfil.addEventListener("change", filtrar);
  if (fSit) fSit.addEventListener("change", filtrar);
  if (fBusca) fBusca.addEventListener("input", filtrar);

  // 3. Modais e abas (Dados / Faróis e acesso)
  var ultimoFoco = null;
  function selecionarAba(modal, aba) {
    var tabs = modal.querySelectorAll("[data-u-tab]");
    var paineis = modal.querySelectorAll("[data-u-painel]");
    var submits = modal.querySelectorAll("[data-u-submit]");
    for (var i = 0; i < tabs.length; i++) {
      var on = tabs[i].getAttribute("data-u-tab") === aba;
      tabs[i].classList.toggle("on", on);
      tabs[i].setAttribute("aria-selected", on ? "true" : "false");
    }
    for (var j = 0; j < paineis.length; j++) {
      paineis[j].hidden = paineis[j].getAttribute("data-u-painel") !== aba;
    }
    for (var k = 0; k < submits.length; k++) {
      submits[k].disabled = submits[k].hidden = submits[k].getAttribute("data-u-submit") !== aba;
    }
  }

  // Mesmo um envio implícito pelo teclado deve respeitar a aba ativa.
  document.addEventListener("submit", function (e) {
    if (e.target.closest("[data-u-painel][hidden], [data-u-modal][hidden]")) {
      e.preventDefault();
    }
  });

  function fecharMenus() {
    document.querySelectorAll("details[data-acoes-menu][open]").forEach(function (d) { d.open = false; });
  }

  function fecharModais() {
    document.querySelectorAll(".bc3-modal:not([hidden])").forEach(function (m) {
      m.hidden = true;
      m.querySelectorAll("form").forEach(function (f) { f.reset(); });
      if (m.id === "u-modal-novo") aplicarPerfil();
      var conf = m.querySelector("[data-u-conf-desativar]");
      if (conf) conf.open = false;
    });
    document.body.classList.remove("bc3-modal-aberto");
    if (ultimoFoco && ultimoFoco.focus) { ultimoFoco.focus(); ultimoFoco = null; }
  }

  function abrirModal(modal, aba, opts) {
    if (!modal) return;
    fecharMenus();
    fecharModais();
    ultimoFoco = document.activeElement;
    if (aba) selecionarAba(modal, aba);
    modal.hidden = false;
    document.body.classList.add("bc3-modal-aberto");
    opts = opts || {};
    if (opts.desativar) {
      var conf = modal.querySelector("[data-u-conf-desativar]");
      if (conf) { conf.open = true; var bt = conf.querySelector('button[value="desativar"]'); if (bt) bt.focus(); }
      return;
    }
    if (opts.foco === "senha") {
      var campoSenha = modal.querySelector('input[name="senha"]');
      if (campoSenha) { campoSenha.focus(); return; }
    }
    var primeiro = modal.querySelector("input:not([type=hidden]):not([readonly]), select, button[data-u-tab]");
    if (primeiro) primeiro.focus();
  }

  document.addEventListener("click", function (e) {
    var btnNovo = e.target.closest("[data-u-novo]");
    if (btnNovo) {
      e.preventDefault();
      abrirModal(document.getElementById("u-modal-novo"), "dados");
      return;
    }
    var btnAbrir = e.target.closest("[data-u-abrir]");
    if (btnAbrir) {
      e.preventDefault();
      var login = btnAbrir.getAttribute("data-u-abrir");
      var aba = btnAbrir.getAttribute("data-u-aba") || "dados";
      var modais = document.querySelectorAll(".bc3-modal[data-u-modal]");
      for (var i = 0; i < modais.length; i++) {
        if (modais[i].getAttribute("data-u-modal") === login) {
          abrirModal(modais[i], aba, {
            foco: btnAbrir.getAttribute("data-u-foco") || "",
            desativar: btnAbrir.getAttribute("data-u-desativar") === "1"
          });
          break;
        }
      }
      return;
    }
    var btnTab = e.target.closest("[data-u-tab]");
    if (btnTab) {
      var m = btnTab.closest(".bc3-modal");
      if (m) selecionarAba(m, btnTab.getAttribute("data-u-tab"));
      return;
    }
    if (e.target.closest("[data-u-fechar]") || e.target.classList.contains("bc3-modal")) {
      fecharModais();
    }
  });

  document.addEventListener("keydown", function (e) {
    if (e.key === "Escape") fecharModais();
  });

  // Se algum modal veio aberto do servidor (erro de validação), marca o body
  if (document.querySelector(".bc3-modal:not([hidden])")) {
    document.body.classList.add("bc3-modal-aberto");
  }
})();
