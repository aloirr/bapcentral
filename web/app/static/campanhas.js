// Os campos usam a estrutura validada de cada seção. O contrato de envio e o SHA permanecem iguais.
(function () {
  "use strict";
  const modelo = {
    aux: {nome:"", supervisor:""}, jogos: {semana:"", tipo:"VENDEDOR", a:"", b:""},
    fora: "", equipe_mes: {regiao:"", supervisor:"", cod:"", vendedor:"", meta:0},
    relampago: {nome:"", dias:[], bloco:1, pts_vendedor:0, pts_supervisor:0, meta_bap_dia:0,
                bonus_vendedor:0, bonus_supervisor:0}
  };
  const rotulos = {
    pontos_por_mil:"Pontos por mil", acel_aux:"Acelerador do auxiliar",
    acel_vendedor:"Acelerador do vendedor", acel_supervisor:"Acelerador do supervisor",
    trava_pct:"Trava (%)", bonus_confronto:"Bônus de confronto", categoria_pecas:"Categoria de peças",
    sla_faturamento_dias:"Prazo de faturamento (dias)", sla_faturamento_meta_pct:"Meta de faturamento (%)",
    sla_entrega_meta_pct:"Meta de entrega (%)", sla_faturamento:"SLA faturamento", sla_entrega:"SLA entrega",
    sku_pecas:"SKU de peças", sku_novo:"SKU novo", regiao:"Região", cod:"Código",
    a:"Jogador A", b:"Jogador B", dias:"Dias (AAAA-MM-DD, separados por vírgula)",
    pts_vendedor:"Pontos do vendedor", pts_supervisor:"Pontos do supervisor", meta_bap_dia:"Meta BAP diária",
    bonus_vendedor:"Bônus do vendedor", bonus_supervisor:"Bônus do supervisor"
  };
  function rotulo(k) {
    return rotulos[k] || k[0].toUpperCase() + k.slice(1).replaceAll("_", " ");
  }
  function elemento(tag, texto) {
    const el = document.createElement(tag);
    if (texto) el.textContent = texto;
    return el;
  }
  function campo(grupo, chave, valor) {
    const label = elemento("label", rotulo(chave));
    const input = elemento("input");
    label.append(input);
    grupo.append(label);
    if (typeof valor === "number") {
      input.type = "number";
      input.step = chave === "sla_faturamento_dias" ? "1" : "any";
      input.min = chave === "bloco" ? "0.01" : "0";
      input.required = true;
    } else if (chave === "semana") {
      input.type = "date";
      input.required = true;
    } else if (chave !== "dias") {
      input.maxLength = 80;
      if (chave === "categoria_pecas") {
        input.title = "Até 80 caracteres, sem CPF, CNPJ, telefone ou e-mail.";
        label.append(elemento("small", "Até 80 caracteres"));
      }
    }
    input.value = Array.isArray(valor) ? valor.join(", ") : valor;
    return () => {
      if (input.type === "number") return input.valueAsNumber;
      if (chave === "dias") return input.value.split(",").map(s => s.trim()).filter(Boolean);
      return input.value;
    };
  }
  function grupo(pai, titulo) {
    const g = elemento("fieldset");
    g.className = "campos-param";
    if (titulo) g.append(elemento("legend", titulo));
    pai.append(g);
    return g;
  }
  function campos(pai, item, titulo) {
    const simples = grupo(pai, titulo);
    const destino = titulo === "Critérios" ? elemento("div") : simples;
    if (destino !== simples) {
      destino.className = "campos-criterios-grid";
      simples.append(destino);
    }
    const leituras = {};
    for (const [k, v] of Object.entries(item)) {
      leituras[k] = v && typeof v === "object" && !Array.isArray(v)
        ? campos(pai, v, rotulo(k)) : campo(destino, k, v);
    }
    return () => Object.fromEntries(Object.entries(leituras).map(([k, ler]) => [k, ler()]));
  }
  function montar(form) {
    const texto = form.elements.valor_json;
    const secao = form.elements.secao.value;
    const valor = JSON.parse(texto.value);
    const lista = elemento("div");
    let ler;
    if (Array.isArray(valor)) {
      const itens = new Map();
      const adicionar = elemento("button", "Incluir item");
      adicionar.type = "button";
      function inserir(item) {
        const itemDiv = elemento("div");
        lista.append(itemDiv);
        itens.set(itemDiv, typeof item === "string"
          ? campo(grupo(itemDiv), "nome", item) : campos(itemDiv, item));
        const remover = elemento("button", "Remover");
        remover.type = "button";
        remover.onclick = () => {
          itens.delete(itemDiv);
          itemDiv.remove();
          adicionar.disabled = false;
          form.dispatchEvent(new Event("input", {bubbles:true}));
        };
        itemDiv.lastChild.append(remover);
        adicionar.disabled = itens.size >= 300;
        return itemDiv;
      }
      valor.forEach(inserir);
      adicionar.onclick = () => {
        inserir(modelo[secao]).querySelector("input").focus();
        form.dispatchEvent(new Event("input", {bubbles:true}));
      };
      form.append(adicionar);
      ler = () => Array.from(itens.values(), fn => fn());
    } else {
      ler = campos(lista, valor, "Critérios");
    }
    texto.before(lista);
    texto.hidden = true;
    texto.required = false;
    texto.labels[0].hidden = true;
    form.addEventListener("submit", () => { texto.value = JSON.stringify(ler()); });
  }
  window.montarCampanha = montar;
  const form = document.getElementById("f-parametros");
  if (form) montar(form);
})();
