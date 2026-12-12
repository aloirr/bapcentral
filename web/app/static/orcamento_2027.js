/* T-0073 — Filtros interativos da matriz contábil e cópia da pauta para a APR. */
(function () {
  // A lista usa os próprios rótulos e valores do formulário. Sem suporte a
  // dialog o formulário original continua disponível com o mesmo POST e CSRF.
  function montarTravas(form, janela) {
    if (!form || !janela || !janela.showModal) return;
    const lista = document.createElement("dl");
    lista.className = "orc-lista";
    form.querySelectorAll("label").forEach(label => {
      const campo = label.querySelector("input");
      const nome = document.createElement("dt");
      const valor = document.createElement("dd");
      nome.textContent = label.querySelector("span").textContent;
      if (campo.type === "checkbox") valor.textContent = campo.checked ? "Sim" : "Não";
      else if (campo.type === "number" && campo.value) valor.textContent = campo.valueAsNumber.toLocaleString("pt-BR");
      else valor.textContent = campo.value || (campo.required ? "—" : campo.type === "number" ? "Automático" : "—");
      lista.append(nome, valor);
    });
    const barra = form.querySelector(".orc-bloco-rodape");
    const abrir = barra.querySelector("button");
    abrir.type = "button";
    abrir.textContent = "Editar travas";
    abrir.setAttribute("aria-haspopup", "dialog");
    form.before(lista, barra);
    janela.querySelector(".editor-corpo").append(form);
    abrir.addEventListener("click", () => {
      document.body.classList.add("bc3-modal-aberto");
      janela.showModal();
      form.elements.headcount_equipe.focus();
    });
    function descartar() {
      return Array.from(form.querySelectorAll('input:not([type=hidden])')).every(campo => campo.type === "checkbox"
        ? campo.checked === campo.defaultChecked : campo.value === campo.defaultValue) ||
        confirm("Descartar as alterações?");
    }
    janela.querySelectorAll("[data-fechar]").forEach(botao => {
      botao.addEventListener("click", () => { if (descartar()) janela.close(); });
    });
    janela.addEventListener("cancel", e => { if (!descartar()) e.preventDefault(); });
    janela.addEventListener("close", () => {
      document.body.classList.remove("bc3-modal-aberto");
      form.reset();
      abrir.focus();
    });
  }
  montarTravas(document.getElementById("f-orc-travas"), document.getElementById("orc-editor"));

  var tabela = document.getElementById("orc-tabela");
  if (!tabela) return;

  var linhas = Array.prototype.slice.call(tabela.querySelectorAll("tbody tr[data-orc-linha]"));
  var chips = Array.prototype.slice.call(document.querySelectorAll("[data-orc-sit]"));
  var selMacro = document.getElementById("orc-filtro-macro");
  var busca = document.getElementById("orc-busca");
  var contagem = document.getElementById("orc-contagem");
  var totO26 = document.getElementById("orc-tot-o26");
  var totR26 = document.getElementById("orc-tot-r26");
  var totA27 = document.getElementById("orc-tot-a27");
  var totP27 = document.getElementById("orc-tot-p27");
  var totD = document.getElementById("orc-tot-d");
  var totV26 = document.getElementById("orc-tot-v26");
  var sitAtiva = "todas";

  function norm(s) {
    return String(s || "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().trim();
  }

  function reais(n) {
    var v = Math.round(Number(n) || 0);
    var sinal = v < 0 ? "−" : "";
    return sinal + "R$ " + Math.abs(v).toLocaleString("pt-BR");
  }

  function deltaReais(n) {
    var v = Math.round(Number(n) || 0);
    if (v === 0) return "R$ 0";
    return (v > 0 ? "+" : "−") + "R$ " + Math.abs(v).toLocaleString("pt-BR");
  }

  function filtrar() {
    var q = norm(busca ? busca.value : "");
    var macro = selMacro ? selMacro.value : "";
    var vis = 0, sO26 = 0, sR26 = 0, sA27 = 0, sP27 = 0;

    linhas.forEach(function (tr) {
      var okSit = sitAtiva === "todas"
        || (sitAtiva === "trade_mkt" ? tr.dataset.tipo === "trade_mkt" : tr.dataset.sit === sitAtiva);
      var okMacro = !macro || tr.dataset.macro === macro;
      var okTexto = !q || norm(tr.dataset.texto).indexOf(q) !== -1;
      var mostra = okSit && okMacro && okTexto;
      tr.hidden = !mostra;
      if (mostra) {
        vis += 1;
        sO26 += Number(tr.dataset.o26 || 0);
        sR26 += Number(tr.dataset.r26 || 0);
        sA27 += Number(tr.dataset.a27 || 0);
        sP27 += Number(tr.dataset.p27 || 0);
      }
    });

    if (contagem) contagem.textContent = String(vis);
    var vazio = document.getElementById("orc-vazio");
    if (vazio) vazio.hidden = vis > 0;
    if (totO26) totO26.textContent = reais(sO26);
    if (totR26) totR26.textContent = reais(sR26);
    if (totA27) totA27.textContent = reais(sA27);
    if (totP27) {
      var st = totP27.querySelector("strong");
      if (st) st.textContent = reais(sP27);
      else totP27.textContent = reais(sP27);
    }
    if (totD) totD.textContent = deltaReais(sP27 - sA27);
    if (totV26) {
      if (sR26 > 0) {
        var v26 = (sP27 / sR26 - 1) * 100;
        var s = Math.abs(v26) >= 0.05 ? (v26 > 0 ? "+" : "−") : "";
        totV26.textContent = s + Math.abs(v26).toFixed(1).replace(".", ",") + "%";
      } else {
        totV26.textContent = "—";
      }
    }
  }

  chips.forEach(function (btn) {
    btn.addEventListener("click", function () {
      sitAtiva = btn.dataset.orcSit || "todas";
      chips.forEach(function (b) {
        var ativo = b === btn;
        b.classList.toggle("on", ativo);
        b.setAttribute("aria-pressed", String(ativo));
      });
      filtrar();
    });
  });

  if (selMacro) selMacro.addEventListener("change", filtrar);
  if (busca) busca.addEventListener("input", filtrar);

  var btCopiar = document.getElementById("orc-copiar-pauta");
  var src = document.getElementById("orc-pauta-src");
  var aviso = document.getElementById("orc-copia-aviso");
  if (btCopiar && src) {
    btCopiar.addEventListener("click", function () {
      var texto = src.value || "";
      var confirmar = function () {
        var original = btCopiar.dataset.rotulo || btCopiar.textContent;
        btCopiar.dataset.rotulo = original;
        btCopiar.textContent = "Pauta copiada";
        if (aviso) aviso.textContent = "Pauta para APR copiada para a área de transferência.";
        window.setTimeout(function () { btCopiar.textContent = original; }, 2200);
      };
      var copiarFallback = function () {
        src.classList.remove("sr");
        src.select();
        document.execCommand("copy");
        src.classList.add("sr");
        confirmar();
      };
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(texto).then(confirmar, copiarFallback);
      } else {
        copiarFallback();
      }
    });
  }
})();
