/* T-0089 (Frentes 1 e 2): Interação do Calendário visual do Farol Roteirização e do BAP Planner Web. */
(function () {
  "use strict";

  const DIAS_SEM = ["Segunda", "Terça", "Quarta", "Quinta", "Sexta", "Sábado"];
  const DIAS_CURTO = ["Seg", "Ter", "Qua", "Qui", "Sex", "Sáb"];

  function esc(s) {
    return String(s == null ? "" : s)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function fmtBr(iso) {
    if (!/^\d{4}-\d{2}-\d{2}$/.test(String(iso || ""))) return String(iso || "");
    const p = iso.split("-");
    return `${p[2]}/${p[1]}/${p[0]}`;
  }

  /* ==================== FRENTE 1: POPUP DO CALENDÁRIO DO FAROL ROTEIRIZAÇÃO ==================== */
  const calFarolBox = document.querySelector("[data-cal-farol]");
  const calFarolDadosEl = document.getElementById("farol-cal-dados");
  const calFarolModal = document.getElementById("farol-cal-modal");

  if (calFarolBox && calFarolDadosEl && calFarolModal) {
    let detalhes = {};
    try { detalhes = JSON.parse(calFarolDadosEl.textContent || "{}"); } catch (_) { detalhes = {}; }
    const titEl = document.getElementById("fcal-m-tit");
    const subEl = document.getElementById("fcal-m-sub");
    const corpoEl = document.getElementById("fcal-m-corpo");
    let origemFoco = null;

    function fecharFarolModal() {
      calFarolModal.hidden = true;
      document.body.classList.remove("bc3-modal-aberto");
      if (origemFoco && typeof origemFoco.focus === "function") origemFoco.focus();
    }

    calFarolModal.addEventListener("click", (e) => {
      if (e.target === calFarolModal || e.target.closest("[data-fcal-fechar]")) fecharFarolModal();
    });
    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape" && !calFarolModal.hidden) fecharFarolModal();
    });

    calFarolBox.addEventListener("click", (e) => {
      const btn = e.target.closest("[data-farol-dia]");
      if (!btn) return;
      const iso = btn.getAttribute("data-farol-dia");
      const d = detalhes[iso];
      if (!d) return;
      origemFoco = btn;
      titEl.textContent = `Visitas de ${d.data_br} · ${d.dsem_nome}`;
      if (d.feriado) {
        subEl.textContent = d.feriado_desc ? `${d.feriado_desc} — sem rota programada` : "Feriado — sem rota programada";
      } else {
        const cidsTxt = (d.cidades && d.cidades.length) ? d.cidades.join(", ") : "Sem cidade";
        subEl.textContent = `${cidsTxt} · ${d.vis} de ${d.teto} visitas previstas`;
      }
      if (d.feriado || !d.clientes || !d.clientes.length) {
        corpoEl.innerHTML = `<p class="pl-suave">Nenhuma visita programada para esta data.</p>`;
      } else {
        const rows = d.clientes.map((c) => {
          const st = String(c.status || "");
          const cls = st.toUpperCase() === "ATIVO" ? "ok" : "at";
          return `<tr><td class="num">${esc(c.seq)}</td><td><strong>${esc(c.cliente)}</strong></td><td>${esc(c.bairro)}</td><td>${esc(c.cidade)}</td><td><span class="pl-pill ${cls}">${esc(st)}</span></td><td>${esc(c.curva)}</td></tr>`;
        }).join("");
        const nota = d.truncado ? `<p class="pl-suave">Mostrando os primeiros 200 clientes do dia.</p>` : "";
        corpoEl.innerHTML = `<div class="tab-wrap"><table class="tab-dados"><thead><tr><th class="num">Seq.</th><th>Cliente</th><th>Bairro</th><th>Cidade</th><th>Status</th><th>Curva</th></tr></thead><tbody>${rows}</tbody></table></div>${nota}`;
      }
      calFarolModal.hidden = false;
      document.body.classList.add("bc3-modal-aberto");
      const primeiro = calFarolModal.querySelector("button:not([hidden])");
      if (primeiro) primeiro.focus();
    });
  }

  /* ==================== FRENTE 2: BAP PLANNER WEB EDITÁVEL ==================== */
  const estadoEl = document.getElementById("pl-estado-inicial");
  const metaEl = document.getElementById("pl-meta");
  if (!estadoEl || !metaEl) return;

  let estadoInicial = {};
  let meta = {};
  try {
    estadoInicial = JSON.parse(estadoEl.textContent || "{}");
    meta = JSON.parse(metaEl.textContent || "{}");
  } catch (_) {
    return;
  }

  let estado = JSON.parse(JSON.stringify(estadoInicial));
  const podeEditar = Boolean(meta.pode_editar);
  const csrf = String(meta.csrf || "");
  let sujo = false;
  let origemModal = null;

  const avisoEl = document.getElementById("pl-aviso");
  const modalEl = document.getElementById("pl-modal");
  const mTit = document.getElementById("pl-m-tit");
  const mSub = document.getElementById("pl-m-sub");
  const mCorpo = document.getElementById("pl-m-corpo");
  const mRod = document.getElementById("pl-m-rod");

  function avisar(msg, tipo) {
    if (!avisoEl) return;
    avisoEl.textContent = msg;
    avisoEl.className = `aviso ${tipo || "info"}`;
    avisoEl.hidden = false;
    clearTimeout(avisoEl._tm);
    avisoEl._tm = setTimeout(() => { avisoEl.hidden = true; }, 4200);
  }

  function marcarSujo() {
    sujo = true;
  }

  function abrirModalBase(tit, sub) {
    mTit.textContent = tit;
    const subLimpo = String(sub || "").trim();
    mSub.textContent = subLimpo;
    mSub.hidden = !subLimpo;
    modalEl.hidden = false;
    document.body.classList.add("bc3-modal-aberto");
    const primeiro = modalEl.querySelector("input:not([disabled]), select:not([disabled]), button:not([hidden])");
    if (primeiro && typeof primeiro.focus === "function") primeiro.focus();
  }

  function fecharModal() {
    if (!modalEl) return;
    modalEl.hidden = true;
    document.body.classList.remove("bc3-modal-aberto");
    if (origemModal && typeof origemModal.focus === "function") origemModal.focus();
  }

  if (modalEl) {
    modalEl.addEventListener("click", (e) => {
      if (e.target === modalEl || e.target.closest("[data-pl-fechar]")) fecharModal();
    });
    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape" && !modalEl.hidden) fecharModal();
    });
  }

  function semanasDoMes(ym) {
    if (!/^\d{4}-\d{2}$/.test(String(ym || ""))) return estado.semanas || [];
    const [ano, mes] = ym.split("-").map(Number);
    const ultimoDia = new Date(ano, mes, 0).getDate();
    const semanas = [];
    let atual = [null, null, null, null, null, null];
    for (let d = 1; d <= ultimoDia; d++) {
      const dt = new Date(ano, mes - 1, d);
      const wd = dt.getDay(); // 0=dom, 1=seg..6=sab
      if (wd === 0) {
        if (atual.some(Boolean)) { semanas.push(atual); atual = [null, null, null, null, null, null]; }
        continue;
      }
      atual[wd - 1] = `${ano}-${String(mes).padStart(2, "0")}-${String(d).padStart(2, "0")}`;
      if (wd === 6) {
        semanas.push(atual);
        atual = [null, null, null, null, null, null];
      }
    }
    if (atual.some(Boolean)) semanas.push(atual);
    return semanas.map((datas, idx) => {
      const validos = datas.filter(Boolean);
      const d0 = validos[0].slice(8, 10);
      const d1 = validos[validos.length - 1].slice(8, 10);
      const mm = String(mes).padStart(2, "0");
      return {
        rotulo: `SEMANA ${idx + 1}`,
        faixa: d0 === d1 ? `${d0}/${mm}` : `${d0} a ${d1}/${mm}`,
        datas,
      };
    });
  }

  function feriadoDe(iso) {
    return (estado.feriados || []).find((f) => f.data === iso) || null;
  }

  function cidadesDoVendedor(vid) {
    const mapa = estado.cidades_por_vend || {};
    return mapa[vid] || [];
  }

  function rotuloCidade(chave) {
    const s = String(chave || "");
    if (s.includes("|")) {
      const [uf, nome] = s.split("|", 2);
      return `${nome} (${uf})`;
    }
    return s;
  }

  function nomeCurtoCidade(chave) {
    const s = String(chave || "");
    return s.includes("|") ? s.split("|", 2)[1] : s;
  }

  function estimarVisitas(vid, cids) {
    const lista = cidadesDoVendedor(vid);
    const mapVis = new Map();
    lista.forEach((c) => {
      mapVis.set(c.chave, Number(c.vis || 0));
      mapVis.set(c.nome, Number(c.vis || 0));
    });
    let total = 0;
    (cids || []).forEach((ch) => {
      total += mapVis.has(ch) ? mapVis.get(ch) : (mapVis.get(nomeCurtoCidade(ch)) || 6);
    });
    return total;
  }

  function renderAgenda() {
    const vendSel = document.getElementById("pl-vend");
    const buscaEl = document.getElementById("pl-busca-cid");
    const barEl = document.getElementById("pl-cidades-bar");
    const calEl = document.getElementById("pl-cal-box");
    if (!vendSel || !calEl) return;

    const vid = vendSel.value;
    const filtro = String((buscaEl && buscaEl.value) || "").trim().toLowerCase();
    const listaCids = cidadesDoVendedor(vid);

    if (barEl) {
      barEl.hidden = !listaCids.length;
      barEl.innerHTML = listaCids.length
        ? `<strong>Cidades da carteira:</strong>` + listaCids.map((c) =>
          `<span class="pl-cid-chip">${esc(c.nome)}${c.uf ? " (" + esc(c.uf) + ")" : ""} <span>${esc(c.vis)} vis.</span></span>`
        ).join("")
        : "";
    }

    const semanas = semanasDoMes(estado.mes);
    const agVend = (estado.rota_cidade && estado.rota_cidade[vid]) || {};
    const tetoPadrao = Number((estado.parametros && estado.parametros.visitas_por_dia) || 12);
    const tetoSexta = Number((estado.parametros && estado.parametros.visitas_sexta) || 10);
    const diasBase = new Set(estado.dias_base || []);
    const ultSab = estado.ultimo_sabado || "";

    let html = `<div class="pl-cal-head"><div>Semana</div>${DIAS_SEM.map((d) => `<div>${d}</div>`).join("")}</div>`;
    semanas.forEach((sem) => {
      const validos = sem.datas.filter(Boolean);
      const ultimoImpar = validos.length % 2 === 1 ? validos[validos.length - 1] : "";
      html += `<div class="pl-cal-sem"><div class="pl-cal-sem-rot"><strong>${esc(sem.rotulo)}</strong><span>${esc(sem.faixa)}</span></div>`;
      sem.datas.forEach((iso, pos) => {
        if (!iso) {
          html += `<div class="pl-cal-dia fora" aria-hidden="true"></div>`;
          return;
        }
        const fer = feriadoDe(iso);
        const cidsOrig = Array.isArray(agVend[iso]) ? agVend[iso] : [];
        const cids = filtro ? cidsOrig.filter((c) => rotuloCidade(c).toLowerCase().includes(filtro)) : cidsOrig;
        const vis = fer ? 0 : estimarVisitas(vid, cids);
        const teto = pos === 4 ? tetoSexta : tetoPadrao;
        const estouro = !fer && teto > 0 && vis > teto;
        const pct = teto ? Math.min(100, Math.round((vis / teto) * 100)) : 0;
        const pctReal = teto ? Math.round((vis / teto) * 100) : 0;
        const cls = ["pl-cal-dia", fer ? "feriado" : "", estouro ? "estouro" : "", iso === ultimoImpar ? "impar-fim" : ""].filter(Boolean).join(" ");
        let selo = "";
        if (fer) selo = `<span class="pl-cal-selo fer">Feriado</span>`;
        else if (diasBase.has(iso)) selo = `<span class="pl-cal-selo base">Base</span>`;
        else if (iso === ultSab) selo = `<span class="pl-cal-selo sab">Últ. sáb.</span>`;
        const cidsHtml = fer
          ? (fer.desc ? `<span class="pl-cal-vazio">${esc(fer.desc)}</span>` : "")
          : (cids.length
            ? cids.map((c) => `<span class="pl-cal-cid">${esc(nomeCurtoCidade(c))}</span>`).join("")
            : "");
        const rodHtml = !fer ? `<div class="pl-cal-rod">
          ${vis > 0
            ? `<div class="pl-cal-cont ${estouro ? "al" : "ok"}"><span>${vis}/${teto} vis.</span><span>${pctReal}%</span></div><div class="pl-cal-barra"><i class="${estouro ? "al" : ""}" style="--pct:${pct}%"></i></div>`
            : `<div class="pl-cal-cont fim"><span>0/${teto}</span></div>`}
        </div>` : "";
        html += `<button type="button" class="${cls}" data-pl-dia="${esc(iso)}" data-pl-pos="${pos}">
          <div class="pl-cal-dia-topo"><span class="pl-cal-num-wrap"><span class="pl-cal-num">${esc(iso.slice(8, 10))}</span><span class="pl-cal-dsem">${DIAS_CURTO[pos]}</span></span>${selo}</div>
          <div class="pl-cal-cids">${cidsHtml}</div>
          ${rodHtml}
        </button>`;
      });
      html += `</div>`;
    });
    calEl.innerHTML = html;
  }

  function abrirModalAlocar(iso, pos, trigger) {
    if (!podeEditar) return;
    const vendSel = document.getElementById("pl-vend");
    const vid = vendSel.value;
    const vRot = vendSel.options[vendSel.selectedIndex] ? vendSel.options[vendSel.selectedIndex].text : vid;
    const teto = pos === 4
      ? Number((estado.parametros && estado.parametros.visitas_sexta) || 10)
      : Number((estado.parametros && estado.parametros.visitas_por_dia) || 12);
    const agVend = (estado.rota_cidade && estado.rota_cidade[vid]) || {};
    const sel = new Set(Array.isArray(agVend[iso]) ? agVend[iso] : []);
    let ferAtual = Boolean(feriadoDe(iso));
    const listaCids = cidadesDoVendedor(vid);

    origemModal = trigger;

    function desenhar() {
      const cidsAtuais = Array.from(sel);
      const totalPrev = ferAtual ? 0 : estimarVisitas(vid, cidsAtuais);
      const estouro = !ferAtual && totalPrev > teto;
      const checks = listaCids.map((c) => {
        const on = sel.has(c.chave) || sel.has(c.nome);
        return `<label class="pl-cid-opt${on ? " on" : ""}">
          <span class="pl-cid-opt-esq"><input type="checkbox" ${on ? "checked" : ""} ${ferAtual ? "disabled" : ""} data-cid-chk="${esc(c.chave)}"> ${esc(rotuloCidade(c.chave))}</span>
          <span>+${esc(c.vis)} vis.</span>
        </label>`;
      }).join("");
      mCorpo.innerHTML = `
        <div class="pl-previa${estouro ? " al" : ""}">
          <span>${ferAtual ? "Data bloqueada sem visitas" : `Previsão do dia: ${totalPrev} de ${teto} visitas`}</span>
          <span>${estouro ? "Acima do teto" : (ferAtual ? "0 visitas" : "Dentro do teto")}</span>
        </div>
        <label class="pl-chk-inline"><input type="checkbox" id="pl-chk-fer" ${ferAtual ? "checked" : ""}> Marcar esta data como feriado</label>
        ${checks ? `<div class="pl-cid-grid">${checks}</div>` : ""}
        <div class="pl-form-uf pl-mt8">
          <div class="pl-campo"><label for="pl-cid-livre">Outra cidade</label><input id="pl-cid-livre" type="text" placeholder="Ex.: Castanhal"${ferAtual ? " disabled" : ""}></div>
          <div class="pl-campo"><label for="pl-uf-livre">UF</label><input id="pl-uf-livre" type="text" maxlength="2" placeholder="PA"${ferAtual ? " disabled" : ""}></div>
        </div>`;

      const chkFer = document.getElementById("pl-chk-fer");
      if (chkFer) chkFer.onchange = () => { ferAtual = chkFer.checked; desenhar(); };
      mCorpo.querySelectorAll("[data-cid-chk]").forEach((inp) => {
        inp.onchange = () => {
          const k = inp.getAttribute("data-cid-chk");
          if (inp.checked) sel.add(k);
          else { sel.delete(k); sel.delete(nomeCurtoCidade(k)); }
          desenhar();
        };
      });
    }
    desenhar();

    mRod.innerHTML = `
      <div class="pl-rod-esq"><button type="button" class="bc3-bt bc3-bt-verde" id="pl-m-aplicar">Aplicar ao dia</button></div>
      <div class="pl-rod-dir">
        <button type="button" class="bc3-bt so-pc" data-pl-fechar>Cancelar</button>
        <button type="button" class="bc3-bt bt-perigo-cheio" id="pl-m-limpar">Limpar dia</button>
      </div>`;

    document.getElementById("pl-m-aplicar").onclick = () => {
      const livre = document.getElementById("pl-cid-livre");
      const ufEl = document.getElementById("pl-uf-livre");
      const cidTxt = livre ? livre.value.trim() : "";
      const ufTxt = ufEl ? ufEl.value.trim().toUpperCase().slice(0, 2) : "";
      if (cidTxt) sel.add(ufTxt ? `${ufTxt}|${cidTxt}` : cidTxt);
      const fers = estado.feriados || [];
      const idxF = fers.findIndex((f) => f.data === iso);
      if (ferAtual && idxF < 0) fers.push({ data: iso, desc: "" });
      if (!ferAtual && idxF >= 0) fers.splice(idxF, 1);
      estado.feriados = fers;
      estado.rota_cidade = estado.rota_cidade || {};
      estado.rota_cidade[vid] = estado.rota_cidade[vid] || {};
      estado.rota_cidade[vid][iso] = ferAtual ? [] : Array.from(sel);
      marcarSujo();
      renderAgenda();
      renderFeriados();
      fecharModal();
      avisar(`Dia ${fmtBr(iso)} atualizado na agenda.`, "info");
    };
    document.getElementById("pl-m-limpar").onclick = () => {
      estado.rota_cidade = estado.rota_cidade || {};
      estado.rota_cidade[vid] = estado.rota_cidade[vid] || {};
      estado.rota_cidade[vid][iso] = [];
      marcarSujo();
      renderAgenda();
      fecharModal();
      avisar(`Dia ${fmtBr(iso)} liberado.`, "info");
    };
    abrirModalBase(`Alocar cidades · ${fmtBr(iso)} (${DIAS_SEM[pos] || ""})`, vRot);
  }

  function renderFeriados() {
    const box = document.getElementById("pl-fer-lista");
    if (!box) return;
    const fers = estado.feriados || [];
    if (!fers.length) {
      box.innerHTML = `<span class="pl-suave">Nenhum feriado cadastrado.</span>`;
      return;
    }
    box.innerHTML = fers.map((f, i) =>
      `<span class="pl-fer-chip">${esc(fmtBr(f.data))}${f.desc ? " · " + esc(f.desc) : ""}${podeEditar ? ` <button type="button" aria-label="Remover feriado" data-rem-fer="${i}">×</button>` : ""}</span>`
    ).join("");
    box.querySelectorAll("[data-rem-fer]").forEach((bt) => {
      bt.onclick = () => {
        const idx = Number(bt.getAttribute("data-rem-fer"));
        estado.feriados.splice(idx, 1);
        marcarSujo();
        renderFeriados();
        renderAgenda();
      };
    });
  }

  function abrirModalFeriado(trigger) {
    if (!podeEditar) return;
    origemModal = trigger;
    mCorpo.innerHTML = `<div class="pl-form-grid">
      <div class="pl-campo"><label for="pl-m-fer-data">Data</label><input id="pl-m-fer-data" type="date" value="${esc(estado.mes)}-01"></div>
      <div class="pl-campo"><label for="pl-m-fer-desc">Descrição</label><input id="pl-m-fer-desc" type="text" placeholder="Ex.: Padroeira municipal"></div>
    </div>`;
    mRod.innerHTML = `
      <div class="pl-rod-esq"><button type="button" class="bc3-bt bc3-bt-verde" id="pl-m-add-fer">Adicionar feriado</button></div>
      <div class="pl-rod-dir"><button type="button" class="bc3-bt so-pc" data-pl-fechar>Cancelar</button></div>`;
    document.getElementById("pl-m-add-fer").onclick = () => {
      const d = (document.getElementById("pl-m-fer-data").value || "").trim();
      const desc = (document.getElementById("pl-m-fer-desc").value || "").trim();
      if (d && !feriadoDe(d)) {
        estado.feriados.push({ data: d, desc });
        estado.feriados.sort((a, b) => a.data.localeCompare(b.data));
        marcarSujo();
        renderFeriados();
        renderAgenda();
        avisar(`Feriado ${fmtBr(d)} adicionado.`, "info");
      }
      fecharModal();
    };
    abrirModalBase("Novo feriado do mês", `${estado.mes_rotulo || estado.mes} · Calendário comercial`);
  }

  function renderZonasERotas() {
    const tbZ = document.querySelector("#pl-tab-zonas tbody");
    const tbR = document.querySelector("#pl-tab-rotas tbody");
    if (tbZ) {
      const zs = estado.zonas || [];
      tbZ.innerHTML = zs.length ? zs.map((z, i) => `<tr>
        <td>${esc(z.codigo || "—")}</td>
        <td><strong>${esc(z.nome)}</strong></td>
        <td>${esc(z.vendedor || "Sem vendedor")}</td>
        <td>${esc(z.supervisor || "—")}</td>
        <td>${esc(z.uf || "—")}</td>
        <td>${esc(z.cidades || "—")}</td>
        <td class="num">${esc(z.teto || 12)}</td>
        ${podeEditar ? `<td><button type="button" class="pl-link-acao" data-ed-zona="${i}">Editar</button></td>` : ""}
      </tr>`).join("") : `<tr><td colspan="${podeEditar ? 8 : 7}" class="pl-suave">Nenhuma zona cadastrada ainda.</td></tr>`;
    }
    if (tbR) {
      const rs = estado.rotas_fixas || [];
      tbR.innerHTML = rs.length ? rs.map((r, i) => `<tr>
        <td><strong>${esc(r.cliente)}</strong></td>
        <td>${esc(r.cidade || "—")}</td>
        <td>${esc(r.vendedor || "—")}</td>
        <td>${esc(r.dia_fixo || "—")}</td>
        <td>${esc(r.frequencia || "Semanal")}</td>
        ${podeEditar ? `<td><button type="button" class="pl-link-acao" data-ed-rota="${i}">Editar</button></td>` : ""}
      </tr>`).join("") : `<tr><td colspan="${podeEditar ? 6 : 5}" class="pl-suave">Nenhuma rota fixa cadastrada ainda.</td></tr>`;
    }
  }

  function abrirModalZona(idx, trigger) {
    if (!podeEditar) return;
    const z = idx >= 0 ? (estado.zonas[idx] || {}) : { codigo: "", nome: "", vendedor: "", supervisor: "", uf: "PA", teto: 12, cidades: "" };
    origemModal = trigger;
    mCorpo.innerHTML = `<div class="pl-form-grid">
      <div class="pl-campo"><label for="mz-cod">Código</label><input id="mz-cod" type="text" maxlength="24" value="${esc(z.codigo && z.codigo !== "—" ? z.codigo : "")}"></div>
      <div class="pl-campo"><label for="mz-nome">Nome da zona</label><input id="mz-nome" type="text" value="${esc(z.nome || "")}"></div>
      <div class="pl-campo"><label for="mz-vend">Vendedor responsável</label><input id="mz-vend" type="text" value="${esc(z.vendedor || "")}"></div>
      <div class="pl-campo"><label for="mz-uf">UF</label><input id="mz-uf" type="text" maxlength="2" value="${esc(z.uf || "")}"></div>
      <div class="pl-campo"><label for="mz-teto">Teto de visitas/dia</label><input id="mz-teto" type="number" min="1" max="100" value="${esc(z.teto || 12)}"></div>
      <div class="pl-campo"><label for="mz-sup">Supervisor</label><input id="mz-sup" type="text" value="${esc(z.supervisor || "")}"></div>
      <div class="pl-campo full"><label for="mz-cids">Cidades da zona</label><input id="mz-cids" type="text" value="${esc(z.cidades || "")}"></div>
    </div>`;
    mRod.innerHTML = `
      <div class="pl-rod-esq"><button type="button" class="bc3-bt bc3-bt-verde" id="pl-m-salv-z">Salvar zona</button></div>
      <div class="pl-rod-dir"><button type="button" class="bc3-bt so-pc" data-pl-fechar>Cancelar</button></div>`;
    document.getElementById("pl-m-salv-z").onclick = () => {
      const reg = {
        codigo: (document.getElementById("mz-cod").value || "").trim() || "—",
        nome: (document.getElementById("mz-nome").value || "").trim(),
        vendedor: (document.getElementById("mz-vend").value || "").trim() || "Sem vendedor",
        uf: (document.getElementById("mz-uf").value || "").trim().toUpperCase().slice(0, 2),
        teto: Number(document.getElementById("mz-teto").value || 12),
        supervisor: (document.getElementById("mz-sup").value || "").trim() || "—",
        cidades: (document.getElementById("mz-cids").value || "").trim(),
      };
      if (!reg.nome) return;
      if (idx >= 0) estado.zonas[idx] = reg;
      else estado.zonas.push(reg);
      marcarSujo();
      renderZonasERotas();
      fecharModal();
      avisar("Zona atualizada.", "info");
    };
    abrirModalBase(idx >= 0 ? `Editar zona · ${z.nome}` : "Nova zona comercial", "");
  }

  function abrirModalRotaFixa(idx, trigger) {
    if (!podeEditar) return;
    const r = idx >= 0 ? (estado.rotas_fixas[idx] || {}) : { cliente: "", cidade: "", vendedor: "", dia_fixo: "Segunda-feira", frequencia: "Semanal" };
    origemModal = trigger;
    const dias = ["Segunda-feira", "Terça-feira", "Quarta-feira", "Quinta-feira", "Sexta-feira"];
    const freqs = ["Semanal", "Quinzenal", "Mensal"];
    mCorpo.innerHTML = `<div class="pl-form-grid">
      <div class="pl-campo full"><label for="mr-cli">Cliente</label><input id="mr-cli" type="text" value="${esc(r.cliente || "")}"></div>
      <div class="pl-campo"><label for="mr-cid">Cidade</label><input id="mr-cid" type="text" value="${esc(r.cidade || "")}"></div>
      <div class="pl-campo"><label for="mr-vend">Vendedor</label><input id="mr-vend" type="text" value="${esc(r.vendedor || "")}"></div>
      <div class="pl-campo"><label for="mr-dia">Dia fixo</label><select id="mr-dia">${dias.map((d) => `<option${r.dia_fixo === d ? " selected" : ""}>${d}</option>`).join("")}</select></div>
      <div class="pl-campo"><label for="mr-freq">Frequência</label><select id="mr-freq">${freqs.map((f) => `<option${r.frequencia === f ? " selected" : ""}>${f}</option>`).join("")}</select></div>
    </div>`;
    mRod.innerHTML = `
      <div class="pl-rod-esq"><button type="button" class="bc3-bt bc3-bt-verde" id="pl-m-salv-r">Salvar rota fixa</button></div>
      <div class="pl-rod-dir"><button type="button" class="bc3-bt so-pc" data-pl-fechar>Cancelar</button></div>`;
    document.getElementById("pl-m-salv-r").onclick = () => {
      const reg = {
        cliente: (document.getElementById("mr-cli").value || "").trim(),
        cidade: (document.getElementById("mr-cid").value || "").trim(),
        vendedor: (document.getElementById("mr-vend").value || "").trim(),
        dia_fixo: document.getElementById("mr-dia").value,
        frequencia: document.getElementById("mr-freq").value,
      };
      if (!reg.cliente) return;
      if (idx >= 0) estado.rotas_fixas[idx] = reg;
      else estado.rotas_fixas.push(reg);
      marcarSujo();
      renderZonasERotas();
      fecharModal();
      avisar("Rota fixa salva.", "info");
    };
    abrirModalBase(idx >= 0 ? `Editar rota fixa · ${r.cliente}` : "Nova rota fixa prioritária", "");
  }

  function ativarAba(aba) {
    document.querySelectorAll("[data-pl-aba]").forEach((b) => {
      const on = b.getAttribute("data-pl-aba") === aba;
      b.classList.toggle("on", on);
      b.setAttribute("aria-selected", on ? "true" : "false");
    });
    document.querySelectorAll("[data-pl-sec]").forEach((s) => {
      s.hidden = s.getAttribute("data-pl-sec") !== aba;
    });
    const bCop = document.getElementById("pl-btn-copiar");
    const bFer = document.getElementById("pl-btn-novo-fer");
    const bZon = document.getElementById("pl-btn-nova-zona");
    const bRot = document.getElementById("pl-btn-nova-rota");
    if (bCop) bCop.hidden = aba !== "agenda";
    if (bFer) bFer.hidden = aba !== "parametros";
    if (bZon) bZon.hidden = aba !== "zonas";
    if (bRot) bRot.hidden = aba !== "zonas";
  }

  document.querySelectorAll("[data-pl-aba]").forEach((b) => {
    b.onclick = () => ativarAba(b.getAttribute("data-pl-aba"));
  });

  const calEl = document.getElementById("pl-cal-box");
  if (calEl) {
    calEl.addEventListener("click", (e) => {
      const btn = e.target.closest("[data-pl-dia]");
      if (!btn) return;
      abrirModalAlocar(btn.getAttribute("data-pl-dia"), Number(btn.getAttribute("data-pl-pos") || 0), btn);
    });
  }

  const vendEl = document.getElementById("pl-vend");
  const buscaEl = document.getElementById("pl-busca-cid");
  const mesEl = document.getElementById("pl-mes");
  if (vendEl) vendEl.onchange = renderAgenda;
  if (buscaEl) buscaEl.oninput = renderAgenda;
  if (mesEl) mesEl.onchange = () => { estado.mes = mesEl.value; marcarSujo(); renderAgenda(); };

  function sincronizarParametrosDom() {
    const p = estado.parametros || {};
    document.querySelectorAll("[data-param]").forEach((inp) => {
      const k = inp.getAttribute("data-param");
      if (!(k in p)) return;
      if (k === "excedentes_no_sabado") {
        inp.value = p[k] ? "true" : "false";
      } else if (k.startsWith("curva_")) {
        const n = Number(p[k]);
        inp.value = Number.isFinite(n) ? n.toFixed(2).replace(".", ",") : String(p[k] ?? "");
      } else {
        inp.value = String(p[k] ?? "");
      }
    });
  }

  document.querySelectorAll("[data-param]").forEach((inp) => {
    inp.onchange = () => {
      const k = inp.getAttribute("data-param");
      estado.parametros = estado.parametros || {};
      estado.parametros[k] = k === "excedentes_no_sabado" ? (inp.value === "true") : inp.value;
      marcarSujo();
      if (k === "visitas_por_dia" || k === "visitas_sexta") renderAgenda();
    };
  });

  document.addEventListener("click", (e) => {
    const bz = e.target.closest("[data-ed-zona]");
    if (bz) abrirModalZona(Number(bz.getAttribute("data-ed-zona")), bz);
    const br = e.target.closest("[data-ed-rota]");
    if (br) abrirModalRotaFixa(Number(br.getAttribute("data-ed-rota")), br);
  });

  const btnFer = document.getElementById("pl-btn-novo-fer");
  const btnZon = document.getElementById("pl-btn-nova-zona");
  const btnRot = document.getElementById("pl-btn-nova-rota");
  const btnCop = document.getElementById("pl-btn-copiar");
  const btnDesc = document.getElementById("pl-btn-descartar");
  const btnSalv = document.getElementById("pl-btn-salvar");

  if (btnFer) btnFer.onclick = () => abrirModalFeriado(btnFer);
  if (btnZon) btnZon.onclick = () => abrirModalZona(-1, btnZon);
  if (btnRot) btnRot.onclick = () => abrirModalRotaFixa(-1, btnRot);
  if (btnCop) btnCop.onclick = () => { marcarSujo(); avisar("Agenda mantida como base para o mês selecionado.", "info"); };
  if (btnDesc) btnDesc.onclick = () => {
    estado = JSON.parse(JSON.stringify(estadoInicial));
    sujo = false;
    if (mesEl) mesEl.value = estado.mes;
    sincronizarParametrosDom();
    renderAgenda();
    renderFeriados();
    renderZonasERotas();
    avisar("Alterações descartadas.", "info");
  };

  if (btnSalv) {
    btnSalv.onclick = async () => {
      btnSalv.disabled = true;
      try {
        const resp = await fetch("/planner/salvar", {
          method: "POST",
          headers: { "Content-Type": "application/json", "X-CSRF-Token": csrf },
          body: JSON.stringify({
            mes: estado.mes,
            parametros: estado.parametros,
            feriados: estado.feriados,
            rota_cidade: estado.rota_cidade,
            zonas: estado.zonas,
            rotas_fixas: estado.rotas_fixas,
          }),
        });
        const dados = await resp.json().catch(() => ({}));
        if (!resp.ok || !dados.ok) {
          avisar(dados.erro || "Não foi possível salvar as alterações.", "erro");
        } else {
          sujo = false;
          estadoInicial = JSON.parse(JSON.stringify(estado));
          avisar("Alterações salvas e enviadas para o PC.", "info");
        }
      } catch (_) {
        avisar("Falha de comunicação ao salvar o BAP Planner.", "erro");
      } finally {
        btnSalv.disabled = false;
      }
    };
  }

  renderAgenda();
  renderFeriados();
  renderZonasERotas();
})();
