"""T-0067 V3 — abas 2 e 3 do Planner redesenhadas (Tkinter/ttk puro).
uso: v3.py <pasta_sim> <LxA> <cena> <saida.png>
cenas: aba2 | aba3_dividida | aba3_sem_vendedor
"""
import sys, os, subprocess, faulthandler
faulthandler.dump_traceback_later(60, exit=True)
pasta, tam, cena, saida = sys.argv[1:5]
sys.path.insert(0, pasta); os.chdir(pasta); sys.argv = [sys.argv[0]]
import tkinter as tk
from tkinter import ttk, font as tkfont
_fam = tkfont.families
tkfont.families = lambda *a, **k: tuple(_fam(*a, **k)) + ("Segoe UI",)
import tkinter.messagebox as _mb
for _n in ("showinfo", "showwarning", "showerror"): setattr(_mb, _n, lambda *a, **k: None)
for _n in ("askyesno", "askokcancel"): setattr(_mb, _n, lambda *a, **k: False)
import bap_planner as bp
bp.PERGUNTAR_MES = False
nu = bp.nu
L, A = map(int, tam.split("x"))

# ---- a paleta da marca (docs/marca/manual.md) ------------------------------
VERDE, VERDE_ESC, TEXTO, SUAVE = "#59BA61", "#2F7D32", "#1E2722", "#5E6B63"
BORDA, FUNDO, PAPEL, CLARO = "#E3E8E4", "#F3F4F2", "#FFFFFF", "#E5F3DF"
AMBAR, ERRO, CINZA = "#B7791F", "#B42318", "#A7B0AA"
F = "Segoe UI"
SEG_CURTO = {"AUTOPEÇAS": "Autopeças", "MOTOPEÇAS": "Motopeças",
             "DISTRIBUIDOR DE BATERIAS": "Baterias", "AUTOCENTER": "Autocenter",
             "OFICINA MECÂNICA": "Oficina", "POSTO E TROCA DE ÓLEO": "Posto e óleo",
             "FROTISTA/REVENDEDOR": "Frotista", "INDÚSTRIA": "Indústria"}


def bolinha(cor, d=10, tam=16):
    img = tk.PhotoImage(width=tam, height=tam)
    c, r = tam / 2 - .5, d / 2
    for y in range(tam):
        for x in range(tam):
            if (x - c) ** 2 + (y - c) ** 2 <= r * r:
                img.put(cor, (x, y))
    return img


def caixa_marcar(marcada, tam=16):
    img = tk.PhotoImage(width=tam, height=tam)
    for y in range(1, 15):
        for x in range(1, 15):
            borda = x in (1, 14) or y in (1, 14)
            if marcada:
                img.put(VERDE_ESC, (x, y))
            elif borda:
                img.put("#9AA59E", (x, y))
    if marcada:
        for x, y in [(4, 8), (5, 9), (6, 10), (7, 9), (8, 8), (9, 7), (10, 6), (11, 5),
                     (4, 7), (5, 8), (6, 9), (7, 8), (8, 7), (9, 6), (10, 5), (11, 4)]:
            img.put("white", (x, y))
    return img


def caixa_parcial(tam=16):
    img = tk.PhotoImage(width=tam, height=tam)
    for y in range(1, 15):
        for x in range(1, 15):
            img.put(VERDE_ESC if (x in (1, 14) or y in (1, 14) or (4 <= x <= 11 and 7 <= y <= 8)) else PAPEL, (x, y))
    return img


def rotulo(pai, txt):
    return tk.Label(pai, text=txt, bg=PAPEL, fg=SUAVE, font=(F, 8))


def chip(pai, txt, estado="off", cmd=None):
    """botao de alternar: on = verde da marca; off = contorno; ocupado = cinza"""
    cores = {"on": (VERDE_ESC, "white", VERDE_ESC),
             "off": (PAPEL, TEXTO, "#C9CFC8"),
             "ocupado": (FUNDO, SUAVE, FUNDO)}[estado]
    w = tk.Label(pai, text=txt, bg=cores[0], fg=cores[1], font=(F, 9),
                 padx=12, pady=5, highlightthickness=1,
                 highlightbackground=cores[2], cursor="hand2")
    if cmd:
        w.bind("<Button-1>", lambda _: cmd())
    return w


def barra_rodape(pai):
    b = tk.Frame(pai, bg=PAPEL, highlightthickness=0)
    tk.Frame(b, bg=BORDA, height=1).pack(fill="x", side="top")
    dentro = tk.Frame(b, bg=PAPEL)
    dentro.pack(fill="x", pady=(10, 0))
    b.pack(side="bottom", fill="x")
    return dentro


def mais(pai, itens):
    mb = ttk.Menubutton(pai, text="Mais  ▾", style="TButton")
    m = tk.Menu(mb, tearoff=0, font=(F, 9))
    for t in itens:
        m.add_command(label=t)
    mb["menu"] = m
    return mb


def limpar(aba):
    for w in aba.winfo_children():
        w.destroy()


# ============================================================================ 2
def lista_com_rolagem(pai, colunas, arvore=False):
    """Treeview com barra de rolagem fina e altura em linhas inteiras."""
    q = tk.Frame(pai, bg=PAPEL, highlightthickness=1, highlightbackground=BORDA)
    t = ttk.Treeview(q, columns=[c[0] for c in colunas], show="tree headings")
    sb = ttk.Scrollbar(q, orient="vertical", command=t.yview)
    t.configure(yscrollcommand=sb.set)
    sb.pack(side="right", fill="y")
    t.pack(side="top", fill="x", anchor="n")
    for k, h, w, al, st in colunas:
        t.heading(k, text=h, anchor=al)
        t.column(k, width=w, minwidth=w, stretch=st, anchor=al)
    t.tag_configure("zebra", background="#F7F8F6")

    def linhas_inteiras(ev):
        # a ultima linha nunca aparece pela metade
        rh = 26
        h = max(3, (ev.height - 2 - 28) // rh)
        t.configure(height=h)
        if len(t.get_children()) > h:
            sb.pack(side="right", fill="y", before=t)
        else:
            sb.pack_forget()
    q.bind("<Configure>", linhas_inteiras)
    return q, t


def escolha(pai, opcoes, ligada):
    """par de botoes de alternar que ocupa a coluna inteira"""
    fr = tk.Frame(pai, bg=PAPEL)
    for i, o in enumerate(opcoes):
        chip(fr, o, "on" if o == ligada else "off").pack(
            side="left", fill="x", expand=True, padx=(0 if i == 0 else 6, 0))
    return fr


def aba2(app, cod):
    f = app.aba_pessoas
    limpar(f)
    pe = barra_rodape(f)
    ttk.Button(pe, text="Salvar", style="Big.TButton").pack(side="left")
    ttk.Button(pe, text="Novo").pack(side="left", padx=(8, 0))
    mais(pe, ["Recalcular Planner", "Duplicar para JAN/2027", "Exportar equipe do mês",
              "Importar vendedores da base"]).pack(side="left", padx=(8, 0))
    ttk.Button(pe, text="Excluir").pack(side="right")

    corpo = tk.Frame(f, bg=PAPEL)
    corpo.pack(fill="both", expand=True, pady=(0, 12))
    dir_ = tk.Frame(corpo, bg=PAPEL, width=470)
    dir_.pack(side="right", fill="y", padx=(24, 0))
    dir_.pack_propagate(False)
    esq = tk.Frame(corpo, bg=PAPEL)
    esq.pack(side="left", fill="both", expand=True)

    topo = tk.Frame(esq, bg=PAPEL)
    topo.pack(fill="x", pady=(0, 10))
    busca = ttk.Entry(topo, width=28)
    busca.insert(0, "🔍  Buscar")
    busca.configure(foreground=CINZA)
    busca.pack(side="left", fill="y")
    for i, (t_, e) in enumerate((("Todos", "on"), ("Supervisores", "off"), ("Vendedores", "off"))):
        chip(topo, t_, e).pack(side="left", fill="y", padx=(12 if i == 0 else 6, 0))

    img = {"ATIVO": bolinha(VERDE), "INATIVO": bolinha(CINZA)}
    app._img_v3 = img
    q, t = lista_com_rolagem(esq, (("nome", "NOME", 250, "w", True), ("cargo", "CARGO", 110, "w", False),
                                   ("sup", "SUPERVISOR", 200, "w", True), ("uf", "UF", 44, "center", False)))
    t.heading("#0", text="")
    t.column("#0", width=34, minwidth=34, stretch=False)
    q.pack(fill="both", expand=True)
    ordem = {"GERENTE": 0, "SUPERVISOR": 1, "VENDEDOR": 2}
    for i, p in enumerate(sorted(app.cfg["pessoas"], key=lambda p: (ordem[p["cargo"]], p["nome"]))):
        chefe = nu.chefe_de(app.cfg, p["cod_protheus"]).get("nome", "")
        est = "INATIVO" if p.get("ativo") is False else "ATIVO"
        t.insert("", "end", iid=p["cod_protheus"], image=img[est], tags=("zebra",) if i % 2 else (),
                 values=(p["nome"].title(), p["cargo"].capitalize(), chefe.title() or "—", p["uf_base"]))
    t.selection_set(cod)

    # ficha: rotulo pequeno em cima, campo embaixo, grade de 2 colunas,
    # da altura da lista
    p = nu.pessoa_por_codigo(app.cfg, cod)
    ficha = tk.Frame(dir_, bg=PAPEL, highlightthickness=1, highlightbackground=BORDA)
    ficha.pack(fill="both", expand=True)
    g = tk.Frame(ficha, bg=PAPEL)
    g.pack(fill="x", padx=20, pady=16)
    g.columnconfigure(0, weight=1, uniform="c")
    g.columnconfigure(1, weight=1, uniform="c")

    def bloco(lin, col, rot, span=1):
        c = tk.Frame(g, bg=PAPEL)
        c.grid(row=lin, column=col, columnspan=span, sticky="we",
               padx=(0 if col == 0 else 12, 0), pady=(0, 14))
        rotulo(c, rot).pack(anchor="w")
        return c

    def campo(lin, col, rot, valor, combo=False, span=1):
        c = bloco(lin, col, rot, span)
        if combo:
            w = ttk.Combobox(c, values=[valor], state="readonly")
            w.set(valor)
        else:
            w = ttk.Entry(c)
            w.insert(0, valor)
        w.pack(fill="x", pady=(2, 0))

    campo(0, 0, "Nome", p["nome"].title(), span=2)
    campo(1, 0, "Cargo", p["cargo"].capitalize(), True)
    escolha(bloco(1, 1, "Situação"), ("Ativo", "Inativo"), "Ativo").pack(fill="x", pady=(2, 0))
    campo(2, 0, "Cód. Protheus", p["cod_protheus"])
    campo(2, 1, "Cód. Máxima", p["cod_maxima"])
    campo(3, 0, "UF base", p["uf_base"], True)
    campo(3, 1, "Cidade base", p["cidade_base"].title(), True)
    campo(4, 0, "Supervisor", nu.chefe_de(app.cfg, cod).get("nome", "").title(), True, span=2)
    campo(5, 0, "E-mail", "ana.lima@exemplo.com.br", span=2)
    campo(6, 0, "Admissão", "01/03/2025")
    escolha(bloco(6, 1, "Rota"), ("Capital", "Interior"), "Capital").pack(fill="x", pady=(2, 0))


# ============================================================================ 3
BAI = ["CENTRO", "ALVORADA", "ALEIXO", "CIDADE NOVA", "COMPENSA", "FLORES",
       "PARQUE 10", "PETRÓPOLIS", "SÃO JOSÉ", "TARUMÃ", "REDENÇÃO", "JAPIIM"]


def barra_lista(pai, txt_add, combo=None):
    """a barra de baixo de cada lista: [combo] + Adicionar (padrao lista + adicionar)"""
    b = tk.Frame(pai, bg=PAPEL)
    if combo is not None:
        cb = ttk.Combobox(b, state="readonly", values=combo, width=22)
        cb.set(combo[0] if combo else "")
        cb.pack(side="left", fill="x", expand=True, padx=(0, 6))
    ttk.Button(b, text=txt_add).pack(side="left" if combo is None else "right")
    return b


def aba3(app, zid, dialogo=False):
    f = app.aba_zonas
    limpar(f)
    pe = barra_rodape(f)
    ttk.Button(pe, text="Salvar", style="Big.TButton").pack(side="left")
    ttk.Button(pe, text="Nova").pack(side="left", padx=(8, 0))
    ttk.Button(pe, text="↻  Recalcular Planner").pack(side="left", padx=(8, 0))
    mais(pe, ["Sugerir zona para os bairros sem zona", "Duplicar para JAN/2027"]).pack(side="left", padx=(8, 0))
    ttk.Button(pe, text="Excluir").pack(side="right")

    corpo = tk.Frame(f, bg=PAPEL)
    corpo.pack(fill="both", expand=True, pady=(0, 12))
    esq = tk.Frame(corpo, bg=PAPEL, width=400)
    esq.pack(side="left", fill="y", padx=(0, 24))
    esq.pack_propagate(False)
    dir_ = tk.Frame(corpo, bg=PAPEL)
    dir_.pack(side="left", fill="both", expand=True)

    # ---- lista de zonas (igual a V3) ---------------------------------------
    topo = tk.Frame(esq, bg=PAPEL)
    topo.pack(fill="x", pady=(0, 10))
    b = ttk.Entry(topo, width=16)
    b.insert(0, "🔍  Buscar")
    b.configure(foreground=CINZA)
    b.pack(side="left")
    cb = ttk.Combobox(topo, state="readonly", width=20, values=["Todos os vendedores", "Sem vendedor"])
    cb.set("Todos os vendedores")
    cb.pack(side="right")
    img = {"ok": bolinha(VERDE), "sem": bolinha(AMBAR), "fora": bolinha(ERRO)}
    app._img_v3z = img
    q, t = lista_com_rolagem(esq, (("cod", "ZONA", 66, "w", False), ("nome", "NOME", 104, "w", True),
                                   ("vend", "VENDEDOR", 120, "w", True), ("cli", "CLI.", 44, "e", False)))
    t.heading("#0", text="")
    t.column("#0", width=30, minwidth=30, stretch=False)
    t.tag_configure("fora", foreground=ERRO)
    q.pack(fill="both", expand=True)
    nomes = {p["cod_protheus"]: p["nome"] for p in app.cfg["pessoas"]}
    for i, z in enumerate(sorted(app.cfg["zonas"], key=lambda x: x["codigo"])):
        vs = nu.vendedores_da_zona(z)
        quem = (nomes[vs[0]].title() + (f"  +{len(vs) - 1}" if len(vs) > 1 else "")) if vs else ""
        t.insert("", "end", iid=z["id"], image=img["ok" if vs else "sem"],
                 tags=("zebra",) if i % 2 else (),
                 values=(z["codigo"], z["nome"].title(), quem, app.contagem_zona.get(z["id"], 0)))
    t.insert("", "end", iid="fora", image=img["fora"], tags=("fora",), values=("AM-100", "Sem zona", "", 92))
    t.selection_set(zid)
    z = next(x for x in app.cfg["zonas"] if x["id"] == zid)
    at = nu.atendimento_da_zona(z)

    # ---- codigo, nome, supervisor, sabado (igual a V3) ----------------------
    cab = tk.Frame(dir_, bg=PAPEL)
    cab.pack(fill="x")
    cab.columnconfigure(1, weight=1)
    cab.columnconfigure(2, weight=1)

    def bloco(col, rot, px=(0, 12)):
        c = tk.Frame(cab, bg=PAPEL)
        c.grid(row=0, column=col, sticky="we", padx=px)
        r = tk.Frame(c, bg=PAPEL, height=20)
        r.pack(anchor="w", fill="x")
        r.pack_propagate(False)
        rotulo(r, rot).pack(side="left", anchor="s")
        return c, r

    def campo(col, rot, w, valor, combo=False, travado=False):
        c, r = bloco(col, rot)
        if travado:
            tk.Label(r, text="🔒", bg=PAPEL, fg=SUAVE, font=(F, 12), pady=0, bd=0).pack(side="left", anchor="s", padx=(4, 0))
        if combo:
            e = ttk.Combobox(c, values=[valor], width=w, state="disabled" if travado else "readonly")
            e.set(valor)
        else:
            e = ttk.Entry(c, width=w)
            e.insert(0, valor)
        e.pack(fill="x", pady=(2, 0))

    campo(0, "Código", 9, z["codigo"])
    campo(1, "Nome", 20, z["nome"].title())
    sups = sorted({nu.chefe_de(app.cfg, a["vendedor"]).get("nome", "").title() for a in at})
    if sups:
        campo(2, "Supervisor", 20, " + ".join(sups), True, travado=True)
    else:
        campo(2, "Supervisor", 20, "Helena Reis", True)
    c, _ = bloco(3, "Sábado", px=(0, 0))
    chip(c, "Só excedente", "off").pack(fill="x", pady=(2, 0), ipady=2)

    # ---- vendedores da zona | segmentos do vendedor selecionado -------------
    meio = tk.Frame(dir_, bg=PAPEL)
    meio.pack(fill="x", pady=(16, 0))
    meio.columnconfigure(0, weight=1, uniform="m")
    meio.columnconfigure(1, weight=1, uniform="m")
    ladoA = tk.Frame(meio, bg=PAPEL)
    ladoA.grid(row=0, column=0, sticky="nsew", padx=(0, 12))
    ladoB = tk.Frame(meio, bg=PAPEL)
    ladoB.grid(row=0, column=1, sticky="nsew")

    qa = tk.Frame(ladoA, bg=PAPEL, highlightthickness=1, highlightbackground=BORDA)
    qa.pack(fill="x")
    tv = ttk.Treeview(qa, columns=("vend", "x"), show="headings", height=4)
    for k, h, w, st in (("vend", "VENDEDORES", 200, True), ("x", "", 30, False)):
        tv.heading(k, text=h, anchor="w")
        tv.column(k, width=w, minwidth=w, stretch=st, anchor="center" if k == "x" else "w")
    tv.tag_configure("zebra", background="#F7F8F6")
    tv.pack(fill="x")
    sel = None
    for i, a in enumerate(at):
        tv.insert("", "end", iid=a["vendedor"], tags=("zebra",) if i % 2 else (),
                  values=(nomes[a["vendedor"]].title(), "✕"))
        sel = sel or a["vendedor"]
    if sel:
        tv.selection_set(sel)
    livres_v = [n.title() for c_, n in nomes.items()
                if c_.startswith("0003") and c_ not in {a["vendedor"] for a in at}]
    barra_lista(ladoA, "＋  Vendedor", livres_v).pack(fill="x", pady=(6, 0))

    qb = tk.Frame(ladoB, bg=PAPEL, highlightthickness=1, highlightbackground=BORDA)
    qb.pack(fill="x")
    ts = ttk.Treeview(qb, columns=("seg", "x"), show="headings", height=4)
    ts.heading("seg", text="SEGMENTOS", anchor="w")
    ts.heading("x", text="")
    ts.column("seg", width=200, stretch=True)
    ts.column("x", width=30, stretch=False, anchor="center")
    ts.tag_configure("zebra", background="#F7F8F6")
    ts.pack(fill="x")
    a_sel = next((a for a in at if a["vendedor"] == sel), None)
    usados = {s for a in at for s in a["segmentos"]}
    livres = [SEG_CURTO.get(s, s) for s in nu.SEGMENTOS if s not in usados]
    if a_sel:
        for i, s in enumerate([SEG_CURTO.get(s, s) for s in a_sel["segmentos"]] or ["Todos"]):
            ts.insert("", "end", tags=("zebra",) if i % 2 else (), values=(s, "✕"))
    bs = barra_lista(ladoB, "＋  Segmento", livres if a_sel else [])
    bs.pack(fill="x", pady=(6, 0))
    if not a_sel:
        for w in bs.winfo_children():
            w.configure(state="disabled")

    # ---- bairros DA zona ---------------------------------------------------
    baixo = tk.Frame(dir_, bg=PAPEL)
    baixo.pack(fill="both", expand=True, pady=(16, 0))
    qb2, tb = lista_com_rolagem(baixo, (("cid", "CIDADE", 170, "w", True),
                                        ("bai", "BAIRRO", 220, "w", True), ("cli", "CLI.", 60, "e", False),
                                        ("x", "", 30, "center", False)))
    tb["show"] = "headings"
    meus = [a for a in app.areas if app.cfg["areas"].get(a["chave"]) == zid]
    for i, a in enumerate(sorted(meus, key=lambda a: (a["cidade"], a["bairro"]))):
        tb.insert("", "end", tags=("zebra",) if i % 2 else (),
                  values=(a["cidade"].title(), a["bairro"].title(), a["clientes"], "✕"))
    barra = tk.Frame(baixo, bg=PAPEL)
    barra.pack(side="bottom", fill="x", pady=(6, 0))
    ttk.Button(barra, text="＋  Bairro").pack(side="left")
    qb2.pack(fill="both", expand=True)

    if dialogo:
        app.after(300, lambda: janela_bairro(app, zid))


def janela_bairro(app, zid):
    """+ Bairro: escolhe com busca; mostra a zona atual e destaca os sem zona"""
    j = tk.Toplevel(app, bg="#9AA59E")
    j.title("Adicionar bairro")
    W, H = 660, 500
    x = app.winfo_rootx() + (app.winfo_width() - W) // 2
    y = app.winfo_rooty() + (app.winfo_height() - H) // 2
    j.geometry(f"{W}x{H}+{x}+{y}")
    j.transient(app)
    moldura = tk.Frame(j, bg=PAPEL)
    moldura.pack(fill="both", expand=True, padx=1, pady=1)
    tit = tk.Frame(moldura, bg=PAPEL)
    tit.pack(fill="x")
    tk.Label(tit, text="Adicionar bairro", bg=PAPEL, fg=TEXTO, font=(F, 10)).pack(side="left", padx=14, pady=8)
    tk.Label(tit, text="✕", bg=PAPEL, fg=SUAVE, font=(F, 11)).pack(side="right", padx=14)
    tk.Frame(moldura, bg=BORDA, height=1).pack(fill="x")
    f = tk.Frame(moldura, bg=PAPEL)
    f.pack(fill="both", expand=True, padx=18, pady=16)
    pe = tk.Frame(f, bg=PAPEL)
    pe.pack(side="bottom", fill="x", pady=(12, 0))
    ttk.Button(pe, text="Adicionar", style="Big.TButton").pack(side="left")
    ttk.Button(pe, text="Cancelar").pack(side="right")
    tp = tk.Frame(f, bg=PAPEL)
    tp.pack(fill="x", pady=(0, 10))
    for uf, e in (("AM", "on"), ("PA", "off"), ("RR", "off")):
        chip(tp, uf, e).pack(side="left", fill="y", padx=(0, 6))
    chip(tp, "Sem zona", "off").pack(side="left", fill="y", padx=(6, 0))
    bb = ttk.Entry(tp, width=24)
    bb.insert(0, "🔍  Buscar cidade ou bairro")
    bb.configure(foreground=CINZA)
    bb.pack(side="right", fill="y")
    q, t = lista_com_rolagem(f, (("cid", "CIDADE", 140, "w", True), ("bai", "BAIRRO", 160, "w", True),
                                 ("zona", "ZONA ATUAL", 100, "w", False), ("cli", "CLI.", 60, "e", False)))
    t["show"] = "tree headings"
    t.heading("#0", text="")
    t.column("#0", width=28, minwidth=28, stretch=False)
    t["selectmode"] = "extended"
    app._img_v4d = bolinha(ERRO)
    t.tag_configure("fora", foreground=ERRO)
    q.pack(fill="both", expand=True)
    codz = {x["id"]: x["codigo"] for x in app.cfg["zonas"]}
    lin = [a for a in app.areas if a["uf"] == "AM" and app.cfg["areas"].get(a["chave"]) != zid]
    lin.sort(key=lambda a: (bool(app.cfg["areas"].get(a["chave"])), a["cidade"], a["bairro"]))
    marcar = []
    for i, a in enumerate(lin):
        dono = app.cfg["areas"].get(a["chave"])
        iid = t.insert("", "end", image=app._img_v4d if not dono else "",
                       tags=("fora",) if not dono else (("zebra",) if i % 2 else ()),
                       values=(a["cidade"].title(), a["bairro"].title(), codz.get(dono, "—"), a["clientes"]))
        if not dono and len(marcar) < 1:
            marcar.append(iid)
    t.selection_set(marcar)


# ---- dados ficticios de bairro (a base vem do robo) -------------------------
def areas(app):
    out, dono, rr = [], {}, {}
    zs = {}
    for z in app.cfg["zonas"]:
        zs.setdefault(z["uf"], []).append(z["id"])
    k = 0
    for uf, cs in {"AM": ["MANAUS", "ITACOATIARA", "MANACAPURU"], "PA": ["BELEM"], "RR": ["BOA VISTA"]}.items():
        for c in cs:
            for j, b in enumerate(BAI[: (12 if c in ("MANAUS", "BELEM") else 4)]):
                ch = nu.chave_de_area(uf, c, b)
                k += 1
                out.append({"uf": uf, "cidade": c, "bairro": b, "chave": ch, "clientes": 5 + (k * 7) % 23})
                if k % 9:
                    rr[uf] = rr.get(uf, -1) + 1
                    dono[ch] = zs[uf][rr[uf] % len(zs[uf])]
    app.areas, app.cfg["areas"] = out, dono
    from collections import Counter
    cnt = Counter()
    for a in out:
        if a["chave"] in dono:
            cnt[dono[a["chave"]]] += a["clientes"]
    app.contagem_zona = cnt


bp.App.ABA_INICIAL = 1 if cena == "aba2" else 2
app = bp.App()
_s = ttk.Style(app)
_s.map("TCombobox", fieldbackground=[("readonly", PAPEL), ("disabled", FUNDO)],
       foreground=[("disabled", SUAVE)], selectbackground=[("readonly", PAPEL)],
       selectforeground=[("readonly", TEXTO)])
_s.configure("Big.TButton", background=VERDE_ESC)
_s.map("Big.TButton", background=[("pressed", "#1B4D1F"), ("active", "#276A2A")])
app.bt_duplicar.pack_forget()
app.bt_mes.configure(text="DEZ/2026  ▾")
app.minsize(100, 100)
app.geometry(f"{L}x{A}+0+0")


def passo1():
    for w in app.winfo_children():
        if isinstance(w, tk.Toplevel):
            w.destroy()
    if cena == "aba2":
        app.abas.select(app.aba_pessoas)
        aba2(app, "000301")
    else:
        areas(app)
        app.abas.select(app.aba_zonas)
        aba3(app, "z1" if cena in ("aba3_dividida", "aba3_bairro") else "z7", dialogo=cena == "aba3_bairro")
    app.after(1800, passo2)


def passo2():
    app.update_idletasks()
    subprocess.run(["import", "-window", "root", "-crop", f"{L}x{A}+0+0", saida])
    app.destroy()


app.after(2500, passo1)
app.mainloop()
