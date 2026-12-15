// T-0030/T-0033: visual BC3 — menu do celular, PC numa tela só (rolagem por dentro da tabela), lista que abre no
// celular (M3) e "carregar mais" (500 em 500 linhas, ao rolar).
(function () {
  "use strict";
  var corpo = document.body;
  var PC = window.matchMedia("(min-width: 1000px) and (min-height: 600px)");
  var CEL = window.matchMedia("(max-width: 700px)");

  // menu lateral no celular: abre pelo ☰; fecha com um toque fora e com Esc
  var bt = document.querySelector(".bc3-menu"), lado = document.getElementById("bc3-lado");
  function menu(abrir) {
    corpo.classList.toggle("bc3-menu-aberto", abrir);
    if (bt) bt.setAttribute("aria-expanded", abrir ? "true" : "false");
  }
  if (bt && lado) {
    function abrirGrupo(hash) {
      if (!/^#menu-\d+$/.test(hash)) return;
      const grupo = document.getElementById(hash.slice(1));
      if (!grupo) return;
      if (getComputedStyle(bt).display !== "none") menu(true);
      grupo.focus();
      grupo.scrollIntoView({ block: "nearest" });
      return true;
    }
    window.addEventListener("hashchange", () => abrirGrupo(location.hash));
    abrirGrupo(location.hash);
    bt.addEventListener("click", function (e) { e.stopPropagation(); menu(!corpo.classList.contains("bc3-menu-aberto")); });
    document.addEventListener("click", function (e) {
      const link = e.target.closest("a[href*='#menu-']");
      if (link && !e.ctrlKey && !e.shiftKey && !e.altKey && !e.metaKey &&
          link.origin === location.origin && link.pathname === location.pathname && abrirGrupo(link.hash)) {
        e.preventDefault();
        return;
      }
      if (corpo.classList.contains("bc3-menu-aberto") && !lado.contains(e.target)) menu(false);
    });
    document.addEventListener("keydown", function (e) { if (e.key === "Escape") menu(false); });
  }

  // T-0068 (padrão ERP/FDV): componente acessível "Ações ▾" e menus suspensos fecham ao clicar fora ou com Escape
  var SEL_MENUS = "details[data-acoes-menu][open], details.bc3-exp[open], details.bc3-ind[open], details.bc3-mais-abas[open], details.per-sel[open]";
  document.addEventListener("toggle", function (e) {
    var alvo = e.target;
    if (!alvo || !alvo.matches || !alvo.matches("details[data-acoes-menu]") || !alvo.open) return;
    document.querySelectorAll("details[data-acoes-menu][open]").forEach(function (d) {
      if (d !== alvo) d.open = false;
    });
  }, true);
  document.addEventListener("click", function (e) {
    document.querySelectorAll(SEL_MENUS).forEach(function (d) {
      if (!d.contains(e.target)) d.open = false;
    });
  });
  document.addEventListener("keydown", function (e) {
    if (e.key !== "Escape") return;
    document.querySelectorAll(SEL_MENUS).forEach(function (d) {
      var sum = d.querySelector("summary");
      d.open = false;
      if (sum && d.contains(document.activeElement)) sum.focus();
    });
  });

  // celular: a aba ativa fica à vista na faixa de abas (T-0024, parecer de UX)
  var ativa = document.querySelector(".bc3-abas a.on");
  if (ativa && ativa.scrollIntoView && CEL.matches) ativa.scrollIntoView({ inline: "center", block: "nearest" });

  // Painel: campos de outro período ficam fora da validação e do envio do formulário.
  var seletorPeriodo = document.querySelector(".per-pop");
  if (seletorPeriodo) seletorPeriodo.addEventListener("change", function (e) {
    if (!e.target.matches("input[name=periodo]")) return;
    seletorPeriodo.querySelectorAll(".per-op").forEach(function (opcao) {
      var radio = opcao.querySelector("input[name=periodo]");
      var ativo = radio.checked && !radio.disabled;
      opcao.classList.toggle("on", ativo);
      opcao.querySelectorAll(".per-campos input, .per-campos select").forEach(function (campo) {
        campo.disabled = !ativo;
      });
    });
  });

  // Painel: a disponibilidade dos meses muda com o ano escolhido.
  var anoPeriodo = document.querySelector(".per-pop select[name=aa]");
  var mesPeriodo = document.querySelector(".per-pop select[name=mm]");
  if (anoPeriodo && mesPeriodo) anoPeriodo.addEventListener("change", function () {
    var escolhido = mesPeriodo.value, primeiro = "";
    Array.from(mesPeriodo.options).forEach(function (mes) {
      mes.disabled = !mes.dataset.anos.split(" ").includes(anoPeriodo.value);
      mes.title = mes.disabled ? mesPeriodo.dataset.indisp : "";
      if (!mes.disabled && !primeiro) primeiro = mes.value;
    });
    var anterior = Array.from(mesPeriodo.options).find(function (mes) { return mes.value === escolhido; });
    mesPeriodo.value = anterior && !anterior.disabled ? escolhido : primeiro;
  });

  // PC: a tabela de cima ocupa a altura que sobra e rola por dentro; as de baixo têm 5 linhas (3 em tela baixa)
  var juntas = document.querySelector(".bc3-juntas");
  var cima = document.querySelector(".rolagem-dados.sem-rolagem") ||
             document.querySelector(".bc3-corpo > .rolagem-dados");
  function umaTela() {
    if (!PC.matches) return;
    // Painel Executivo: a página não rola; o gráfico e as tabelas rolam por dentro (estilo.css, `.painel-corpo`)
    if (document.querySelector(".painel-corpo, .parcial-corpo")) { corpo.classList.add("uma-tela"); return; }
    if (!cima) return;
    cima.classList.add("bc3-cima");
    document.querySelectorAll(".bc3-junta").forEach(function (d) { d.open = true; });
    corpo.classList.add("uma-tela");
    // T-0085: painel de filtros abre no fluxo acima da tabela (nunca cobre a tabela)
    if (juntas) juntas.querySelectorAll(".bc3-junta").forEach(function (d) {
      var box = d.querySelector(".rolagem-dados"), tb = d.querySelector("tbody"), th = d.querySelector("thead");
      if (!box || !tb || !tb.rows.length) return;
      var n = window.innerHeight < 760 ? 3 : 5;
      var alt = tb.rows[0].getBoundingClientRect().height || 22;
      box.style.maxHeight = Math.ceil((th ? th.getBoundingClientRect().height : 0) + n * alt + 2) + "px";
      box.classList.add("bc3-rola");
    });
    cima.classList.add("bc3-rola");
  }
  umaTela();

  // T-0085: alterna o painel horizontal de filtros no fluxo da página (empurra a tabela, sem sobrepor)
  var btnFiltros = document.getElementById("bc3-btn-filtros");
  var painelFiltros = document.getElementById("bc3-painel-filtros");
  if (btnFiltros && painelFiltros) {
    btnFiltros.addEventListener("click", function () {
      var abrir = painelFiltros.hidden;
      painelFiltros.hidden = !abrir;
      btnFiltros.setAttribute("aria-expanded", abrir ? "true" : "false");
      var seta = btnFiltros.querySelector(".bc3-seta");
      if (seta) seta.textContent = abrir ? "▴" : "▾";
    });
  }

  // carregar mais: ao chegar perto do fim da rolagem da tabela, pede mais 500 linhas (a contagem da aba é a do servidor)
  var carregando = false;
  function maisLinhas(destino) {
    var url = destino.getAttribute("data-mais");
    if (!url || carregando) return Promise.resolve(false);
    carregando = true;
    return fetch(url, { credentials: "same-origin" }).then(function (r) { return r.ok ? r.text() : ""; }).then(function (txt) {
      carregando = false;
      if (!txt) return false;
      var doc = new DOMParser().parseFromString(txt, "text/html");
      var tbody = document.querySelector(".rolagem-dados[data-mais] tbody"), lista = document.querySelector(".bc3-lista");
      doc.querySelectorAll("tbody tr").forEach(function (tr) { if (tbody) tbody.appendChild(document.importNode(tr, true)); });
      doc.querySelectorAll(".m3 > details").forEach(function (d) { if (lista) lista.appendChild(document.importNode(d, true)); });
      var prox = doc.querySelector(".prox"), novo = prox ? prox.getAttribute("data-mais") : "";
      document.querySelectorAll("[data-mais]").forEach(function (e) {
        if (novo) e.setAttribute("data-mais", novo); else e.removeAttribute("data-mais");
      });
      return true;
    }).catch(function () { carregando = false; return false; });
  }
  var rolagem = document.querySelector(".rolagem-dados[data-mais]");
  if (rolagem) {
    rolagem.addEventListener("scroll", function () {
      if (rolagem.scrollTop + rolagem.clientHeight >= rolagem.scrollHeight - 200) maisLinhas(rolagem);
    }, { passive: true });
  }

  // celular: lista que abre, de 10 em 10 ("Ver mais 10 (faltam N)"); acabadas as já carregadas, pede mais 500 ao servidor
  if (CEL.matches) {
    document.querySelectorAll(".bc3-lista").forEach(function (l) {
      var lote = parseInt(l.getAttribute("data-lote"), 10) || 10, vis = lote;
      var mais = document.createElement("button");
      mais.type = "button"; mais.className = "bc3-mais";
      function mostrar() {
        var itens = l.querySelectorAll(".bc3-item:not(.bc3-total)");
        itens.forEach(function (it, i) { it.hidden = i >= vis; });
        var falta = itens.length - vis;
        mais.textContent = "Ver mais " + Math.min(lote, Math.max(falta, 0)) + " (faltam " + Math.max(falta, 0) + ")";
        mais.hidden = falta <= 0 && !l.getAttribute("data-mais");
        if (falta <= 0 && l.getAttribute("data-mais")) mais.textContent = "Ver mais";
      }
      mais.addEventListener("click", function () {
        var itens = l.querySelectorAll(".bc3-item:not(.bc3-total)");
        if (vis >= itens.length && l.getAttribute("data-mais")) { maisLinhas(l).then(function () { vis += lote; mostrar(); }); return; }
        vis += lote; mostrar();
      });
      l.after(mais);
      mostrar();
    });
  } else {
    document.querySelectorAll(".bc3-junta").forEach(function (d) { d.open = true; });
  }
  // T-0039: o seletor de supervisor aplica ao escolher (o botão "Aplicar" fica só para quem está sem JS)
  document.querySelectorAll("select[data-auto]").forEach(function (sel) { sel.addEventListener("change", function () { sel.form.submit(); }); });

  // T-0087: Sininho de notificações (paridade 1:1 ERP/FDV · DOM seguro via createElement, sem PII em localStorage)
  var hostsSino = Array.from(document.querySelectorAll(".bap-sino-caixa[data-sino-host]"));
  if (hostsSino.length) {
    var NS_SVG = "http://www.w3.org/2000/svg";
    var CHAVE_LIDAS = "bapcentral:notif_lidas:v1";
    var topoCel = document.querySelector(".bc3-topo-cel");
    var abertoSino = false;
    var antesAbertoSino = false;
    var devolverFocoSino = false;

    function hrefInterno(u) {
      return typeof u === "string" && u.startsWith("/") && !u.startsWith("//") ? u : "";
    }
    function lerLidas() {
      try {
        var bruto = localStorage.getItem(CHAVE_LIDAS);
        var arr = bruto ? JSON.parse(bruto) : [];
        return Array.isArray(arr) ? arr.filter(function (x) { return typeof x === "string"; }).slice(-60) : [];
      } catch (_e) { return []; }
    }
    function salvarLidas(listaIds) {
      try { localStorage.setItem(CHAVE_LIDAS, JSON.stringify(listaIds.slice(-60))); } catch (_e) {}
    }

    var lidasArr = lerLidas();
    var lidasSet = new Set(lidasArr);
    var hostPc = hostsSino.find(function (h) { return h.getAttribute("data-sino-host") === "pc"; }) || hostsSino[0];
    var itensNotif = Array.from(hostPc.querySelectorAll(".bap-notif-item")).map(function (el) {
      var id = el.getAttribute("data-notif-id") || "";
      var titEl = el.querySelector(".bap-notif-tit-txt");
      var txtEl = el.querySelector(".bap-notif-texto");
      var acEl = el.querySelector(".bap-notif-acao");
      var qdEl = el.querySelector(".bap-notif-quando");
      var hrefOk = el.tagName === "A" ? hrefInterno(el.getAttribute("href") || "") : "";
      return {
        id: id,
        titulo: titEl ? titEl.textContent : "",
        texto: txtEl ? txtEl.textContent : "",
        href: hrefOk,
        hrefRot: hrefOk ? (acEl ? acEl.textContent : (el.getAttribute("data-href-rot") || "")) : "",
        quando: qdEl ? qdEl.textContent : "",
        lida: Boolean(id && lidasSet.has(id)),
      };
    });

    function registrarLida(it) {
      if (it.lida) return false;
      it.lida = true;
      if (it.id && !lidasSet.has(it.id)) {
        lidasSet.add(it.id);
        lidasArr.push(it.id);
        return true;
      }
      return false;
    }

    function criarIconeInfo() {
      var svg = document.createElementNS(NS_SVG, "svg");
      svg.setAttribute("aria-hidden", "true");
      svg.setAttribute("focusable", "false");
      svg.setAttribute("width", "16");
      svg.setAttribute("height", "16");
      svg.setAttribute("viewBox", "0 0 24 24");
      svg.setAttribute("fill", "none");
      svg.setAttribute("stroke", "currentColor");
      svg.setAttribute("stroke-width", "2");
      svg.setAttribute("stroke-linecap", "round");
      svg.setAttribute("stroke-linejoin", "round");
      ["M3 12a9 9 0 1 0 18 0a9 9 0 0 0 -18 0", "M12 9h.01", "M11 12h1v4h1"].forEach(function (d) {
        var p = document.createElementNS(NS_SVG, "path");
        p.setAttribute("d", d);
        svg.appendChild(p);
      });
      return svg;
    }

    function rotuloSino(n) {
      if (n <= 0) return "Notificações, nenhuma não lida";
      return n === 1 ? "Notificações, 1 não lida" : "Notificações, " + n + " não lidas";
    }

    function hostAtivoSino() {
      return hostsSino.find(function (h) { return h.offsetParent !== null; }) || hostsSino[0];
    }

    function ajustarPosicaoSino(caixa) {
      var w = window.innerWidth;
      if (w <= 700) {
        var r = caixa.getBoundingClientRect();
        var desloc = Math.round(-(w - r.right - w * 0.04));
        caixa.style.setProperty("--bap-notif-direita", desloc + "px");
        if (topoCel) {
          var cb = topoCel.getBoundingClientRect();
          caixa.style.setProperty("--bap-notif-topo", Math.round(cb.bottom - r.top + 6) + "px");
        }
      } else {
        caixa.style.removeProperty("--bap-notif-direita");
        caixa.style.removeProperty("--bap-notif-topo");
      }
    }

    function montarItemNotif(it) {
      var li = document.createElement("li");
      var hrefSeg = hrefInterno(it.href);
      var el = document.createElement(hrefSeg ? "a" : "button");
      if (hrefSeg) {
        el.href = hrefSeg;
      } else {
        el.type = "button";
      }
      el.className = "bap-notif-item";
      if (it.id) el.setAttribute("data-notif-id", it.id);

      var icSpan = document.createElement("span");
      icSpan.className = "bap-notif-icone";
      icSpan.appendChild(criarIconeInfo());

      var corpoSpan = document.createElement("span");
      corpoSpan.className = "bap-notif-corpo";

      var titSpan = document.createElement("span");
      titSpan.className = "bap-notif-titulo";
      titSpan.dataset.lida = it.lida ? "sim" : "nao";
      if (!it.lida) {
        var ponto = document.createElement("span");
        ponto.className = "bap-notif-ponto";
        ponto.setAttribute("aria-hidden", "true");
        titSpan.appendChild(ponto);
      }
      var titTxt = document.createElement("span");
      titTxt.className = "bap-notif-tit-txt";
      titTxt.textContent = it.titulo;
      titSpan.appendChild(titTxt);
      if (!it.lida) {
        var sr = document.createElement("span");
        sr.className = "sr";
        sr.textContent = " (não lida)";
        titSpan.appendChild(sr);
      }
      corpoSpan.appendChild(titSpan);

      if (it.texto) {
        var txtSpan = document.createElement("span");
        txtSpan.className = "bap-notif-texto";
        txtSpan.textContent = it.texto;
        corpoSpan.appendChild(txtSpan);
      }
      if (hrefSeg && it.hrefRot) {
        var acSpan = document.createElement("span");
        acSpan.className = "bap-notif-acao";
        acSpan.textContent = it.hrefRot;
        corpoSpan.appendChild(acSpan);
      }
      if (it.quando) {
        var qdSpan = document.createElement("span");
        qdSpan.className = "bap-notif-quando";
        qdSpan.textContent = it.quando;
        corpoSpan.appendChild(qdSpan);
      }

      el.appendChild(icSpan);
      el.appendChild(corpoSpan);
      el.addEventListener("click", function () {
        if (registrarLida(it)) salvarLidas(lidasArr);
        if (hrefSeg) return;
        renderSino(it.id);
      });
      li.appendChild(el);
      return li;
    }

    function renderSino(focarItemId) {
      var naoLidas = itensNotif.filter(function (i) { return !i.lida; }).length;
      var ativo = hostAtivoSino();

      hostsSino.forEach(function (host) {
        var b = host.querySelector(".bap-sino");
        var ponto = host.querySelector(".bap-sino-ponto");
        var painel = host.querySelector(".bap-notif-painel");
        var lista = host.querySelector(".bap-notif-lista");
        var limpar = host.querySelector(".bap-notif-limpar");
        var mostrarAqui = abertoSino && host === ativo;

        if (b) {
          b.setAttribute("aria-label", rotuloSino(naoLidas));
          b.setAttribute("aria-expanded", mostrarAqui ? "true" : "false");
        }
        if (ponto) ponto.hidden = naoLidas === 0;
        if (painel) painel.hidden = !mostrarAqui;

        if (lista) {
          lista.textContent = "";
          if (!itensNotif.length) {
            var p = document.createElement("p");
            p.className = "bap-notif-estado";
            p.textContent = "Nenhuma notificação";
            lista.appendChild(p);
          } else {
            var ul = document.createElement("ul");
            ul.className = "bap-notif-ul";
            itensNotif.forEach(function (it) { ul.appendChild(montarItemNotif(it)); });
            lista.appendChild(ul);
          }
        }
        if (limpar) limpar.disabled = naoLidas === 0;
        if (mostrarAqui) ajustarPosicaoSino(host);
      });

      if (abertoSino && !antesAbertoSino && ativo) {
        var pAtivo = ativo.querySelector(".bap-notif-painel");
        if (pAtivo) pAtivo.focus();
      } else if (!abertoSino && antesAbertoSino && devolverFocoSino && ativo) {
        var bAtivo = ativo.querySelector(".bap-sino");
        if (bAtivo) bAtivo.focus();
      } else if (abertoSino && focarItemId && ativo) {
        var alvoItem = Array.from(ativo.querySelectorAll(".bap-notif-item")).find(function (el) {
          return el.getAttribute("data-notif-id") === focarItemId;
        });
        if (alvoItem) alvoItem.focus();
      }
      devolverFocoSino = false;
      antesAbertoSino = abertoSino;
    }

    hostsSino.forEach(function (host) {
      var b = host.querySelector(".bap-sino");
      var limpar = host.querySelector(".bap-notif-limpar");
      if (b) b.addEventListener("click", function (e) {
        e.stopPropagation();
        menu(false);
        document.querySelectorAll(SEL_MENUS).forEach(function (d) { d.open = false; });
        abertoSino = !abertoSino;
        devolverFocoSino = !abertoSino;
        renderSino();
      });
      if (limpar) limpar.addEventListener("click", function () {
        var mudou = false;
        itensNotif.forEach(function (it) { if (registrarLida(it)) mudou = true; });
        if (mudou) salvarLidas(lidasArr);
        renderSino();
      });
    });

    document.addEventListener("mousedown", function (e) {
      if (!abertoSino) return;
      if (!hostsSino.some(function (h) { return h.contains(e.target); })) {
        abertoSino = false;
        devolverFocoSino = false;
        renderSino();
      }
    });
    document.addEventListener("keydown", function (e) {
      if (e.key === "Escape" && abertoSino) {
        abertoSino = false;
        devolverFocoSino = true;
        renderSino();
      }
    });
    window.addEventListener("resize", function () {
      if (abertoSino) renderSino();
    });

    renderSino();
  }
})();
/* T-0038: confirmacao dos formularios com data-confirma (a CSP nao deixa onsubmit inline) */
document.addEventListener('submit',function(e){var m=e.target.getAttribute&&e.target.getAttribute('data-confirma');if(m&&!window.confirm(m)){e.preventDefault();}});
