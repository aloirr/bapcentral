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
             "ocupado": (FUNDO, CINZA, BORDA)}[estado]
    w = tk.Label(pai, text=txt, bg=cores[0], fg=cores[1], font=(F, 9),
                 padx=12, pady=4, highlightthickness=1,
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
def aba2(app, cod):
    f = app.aba_pessoas
    limpar(f)
    pe = barra_rodape(f)
    ttk.Button(pe, text="Salvar", style="Big.TButton").pack(side="left")
    ttk.Button(pe, text="Novo").pack(side="left", padx=(8, 0))
    mais(pe, ["Replicar equipe do mês anterior", "Exportar equipe do mês",
              "Importar vendedores da base", "Recalcular Planner"]).pack(side="left", padx=(8, 0))
    ttk.Button(pe, text="Excluir").pack(side="right")

    corpo = tk.Frame(f, bg=PAPEL)
    corpo.pack(fill="both", expand=True, pady=(0, 12))
    dir_ = tk.Frame(corpo, bg=PAPEL, width=470)
    dir_.pack(side="right", fill="y", padx=(24, 0))
    dir_.pack_propagate(False)
    esq = tk.Frame(corpo, bg=PAPEL)
    esq.pack(side="left", fill="both", expand=True)

    # busca + filtro por cargo (chips)
    topo = tk.Frame(esq, bg=PAPEL)
    topo.pack(fill="x", pady=(0, 10))
    busca = ttk.Entry(topo, width=28)
    busca.insert(0, "🔍  Buscar")
    busca.configure(foreground=CINZA)
    busca.pack(side="left")
    for i, (t, e) in enumerate((("Todos", "on"), ("Supervisores", "off"), ("Vendedores", "off"))):
        chip(topo, t, e).pack(side="left", padx=(12 if i == 0 else 6, 0))

    img = {"ATIVO": bolinha(VERDE), "INATIVO": bolinha(CINZA), "PROV": bolinha(AMBAR)}
    app._img_v3 = img
    q = tk.Frame(esq, bg=PAPEL, highlightthickness=1, highlightbackground=BORDA)
    q.pack(fill="both", expand=True)
    t = ttk.Treeview(q, columns=("nome", "cargo", "sup", "uf"), show="tree headings")
    t.heading("#0", text="")
    t.column("#0", width=34, minwidth=34, stretch=False, anchor="center")
    for k, h, w, al, st in (("nome", "NOME", 250, "w", True), ("cargo", "CARGO", 110, "w", False),
                            ("sup", "SUPERVISOR", 200, "w", True), ("uf", "UF", 44, "center", False)):
        t.heading(k, text=h, anchor=al)
        t.column(k, width=w, minwidth=w, stretch=st, anchor=al)
    t.tag_configure("zebra", background="#F7F8F6")
    t.pack(fill="both", expand=True)
    ordem = {"GERENTE": 0, "SUPERVISOR": 1, "VENDEDOR": 2}
    pessoas = sorted(app.cfg["pessoas"], key=lambda p: (ordem[p["cargo"]], p["nome"]))
    for i, p in enumerate(pessoas):
        chefe = nu.chefe_de(app.cfg, p["cod_protheus"]).get("nome", "") or "—"
        est = "INATIVO" if p.get("ativo") is False else "ATIVO"
        t.insert("", "end", iid=p["cod_protheus"], image=img[est], tags=("zebra",) if i % 2 else (),
                 values=(p["nome"], p["cargo"].capitalize(), chefe, p["uf_base"]))
    t.selection_set(cod)

    # ficha: rotulo pequeno em cima, campo embaixo, grade de 2 colunas
    p = nu.pessoa_por_codigo(app.cfg, cod)
    ficha = tk.Frame(dir_, bg=PAPEL, highlightthickness=1, highlightbackground=BORDA)
    ficha.pack(fill="x")
    g = tk.Frame(ficha, bg=PAPEL)
    g.pack(fill="x", padx=20, pady=18)
    g.columnconfigure(0, weight=1, uniform="c")
    g.columnconfigure(1, weight=1, uniform="c")
    tk.Label(g, text=p["nome"], bg=PAPEL, fg=VERDE_ESC, font=(F, 13, "bold"),
             anchor="w").grid(row=0, column=0, columnspan=2, sticky="we", pady=(0, 14))

    def campo(lin, col, rot, valor, combo=False, span=1):
        c = tk.Frame(g, bg=PAPEL)
        c.grid(row=lin, column=col, columnspan=span, sticky="we",
               padx=(0 if col == 0 else 10, 0), pady=(0, 10))
        rotulo(c, rot).pack(anchor="w")
        if combo:
            w = ttk.Combobox(c, values=[valor], state="readonly")
            w.set(valor)
        else:
            w = ttk.Entry(c)
            w.insert(0, valor)
        w.pack(fill="x", pady=(2, 0))
        return c

    campo(1, 0, "Cargo", p["cargo"].capitalize(), True)
    sit = tk.Frame(g, bg=PAPEL)
    sit.grid(row=1, column=1, sticky="we", padx=(10, 0), pady=(0, 10))
    rotulo(sit, "Situação").pack(anchor="w")
    s2 = tk.Frame(sit, bg=PAPEL)
    s2.pack(anchor="w", pady=(2, 0))
    chip(s2, "Ativo", "on").pack(side="left")
    chip(s2, "Inativo", "off").pack(side="left", padx=(6, 0))
    campo(2, 0, "Cód. Protheus", p["cod_protheus"])
    campo(2, 1, "Cód. Máxima", p["cod_maxima"])
    campo(3, 0, "UF base", p["uf_base"], True)
    campo(3, 1, "Cidade base", p["cidade_base"], True)
    chefe = nu.chefe_de(app.cfg, cod)
    campo(4, 0, "Supervisor" if p["cargo"] == "VENDEDOR" else "Gerente",
          chefe.get("nome", ""), True, span=2)
    campo(5, 0, "E-mail", "ana.lima@exemplo.com.br", span=2)
    campo(6, 0, "Admissão", "01/03/2025")
    it = tk.Frame(g, bg=PAPEL)
    it.grid(row=6, column=1, sticky="we", padx=(10, 0), pady=(0, 10))
    rotulo(it, "Rota").pack(anchor="w")
    s3 = tk.Frame(it, bg=PAPEL)
    s3.pack(anchor="w", pady=(2, 0))
    chip(s3, "Capital", "on").pack(side="left")
    chip(s3, "Interior", "off").pack(side="left", padx=(6, 0))


# ============================================================================ 3
BAI = ["CENTRO", "ALVORADA", "ALEIXO", "CIDADE NOVA", "COMPENSA", "FLORES",
       "PARQUE 10", "PETRÓPOLIS", "SÃO JOSÉ", "TARUMÃ", "REDENÇÃO", "JAPIIM"]


def aba3(app, zid):
    f = app.aba_zonas
    limpar(f)
    pe = barra_rodape(f)
    ttk.Button(pe, text="Salvar zona", style="Big.TButton").pack(side="left")
    ttk.Button(pe, text="Nova zona").pack(side="left", padx=(8, 0))
    mais(pe, ["Sugerir zona para os bairros sem zona"]).pack(side="left", padx=(8, 0))
    ttk.Button(pe, text="Excluir zona").pack(side="right")
    ttk.Button(pe, text="↻  Recalcular Planner").pack(side="right", padx=(0, 8))

    corpo = tk.Frame(f, bg=PAPEL)
    corpo.pack(fill="both", expand=True, pady=(0, 12))
    esq = tk.Frame(corpo, bg=PAPEL, width=400)
    esq.pack(side="left", fill="y", padx=(0, 24))
    esq.pack_propagate(False)
    dir_ = tk.Frame(corpo, bg=PAPEL)
    dir_.pack(side="left", fill="both", expand=True)

    # ---- lista de zonas: busca + filtro de vendedor ---------------------
    topo = tk.Frame(esq, bg=PAPEL)
    topo.pack(fill="x", pady=(0, 10))
    b = ttk.Entry(topo, width=16)
    b.insert(0, "🔍  Buscar")
    b.configure(foreground=CINZA)
    b.pack(side="left")
    cb = ttk.Combobox(topo, state="readonly", width=20,
                      values=["Todos os vendedores", "Sem vendedor"])
    cb.set("Todos os vendedores")
    cb.pack(side="right")
    img = {"ok": bolinha(VERDE), "sem": bolinha(AMBAR), "fora": bolinha(ERRO)}
    app._img_v3z = img
    q = tk.Frame(esq, bg=PAPEL, highlightthickness=1, highlightbackground=BORDA)
    q.pack(fill="both", expand=True)
    t = ttk.Treeview(q, columns=("cod", "nome", "vend", "cli"), show="tree headings")
    t.heading("#0", text="")
    t.column("#0", width=30, minwidth=30, stretch=False)
    for k, h, w, al, st in (("cod", "ZONA", 66, "w", False), ("nome", "NOME", 112, "w", True),
                            ("vend", "VENDEDOR", 128, "w", True), ("cli", "CLI.", 44, "e", False)):
        t.heading(k, text=h, anchor=al)
        t.column(k, width=w, minwidth=w, stretch=st, anchor=al)
    t.tag_configure("zebra", background="#F7F8F6")
    t.tag_configure("fora", foreground=ERRO)
    t.pack(fill="both", expand=True)
    nomes = {p["cod_protheus"]: p["nome"] for p in app.cfg["pessoas"]}

    def curto(cod):
        return nomes.get(cod, cod).title()

    for i, z in enumerate(sorted(app.cfg["zonas"], key=lambda x: x["codigo"])):
        vs = nu.vendedores_da_zona(z)
        quem = (curto(vs[0]) + (f"  +{len(vs) - 1}" if len(vs) > 1 else "")) if vs else ""
        t.insert("", "end", iid=z["id"], image=img["ok" if vs else "sem"],
                 tags=("zebra",) if i % 2 else (),
                 values=(z["codigo"], z["nome"].title(), quem, app.contagem_zona.get(z["id"], 0)))
    t.insert("", "end", iid="fora", image=img["fora"], tags=("fora",),
             values=("AM-100", "Sem zona", "", 92))
    t.selection_set(zid)
    t.see(zid)
    z = next(x for x in app.cfg["zonas"] if x["id"] == zid)
    at = nu.atendimento_da_zona(z)

    # ---- cabecalho da zona: codigo, nome, supervisor, sabado -------------
    cab = tk.Frame(dir_, bg=PAPEL)
    cab.pack(fill="x")
    cab.columnconfigure(1, weight=1)
    cab.columnconfigure(2, weight=1)

    def campo(col, rot, w, valor, combo=False, estado="normal", px=(0, 12)):
        c = tk.Frame(cab, bg=PAPEL)
        c.grid(row=0, column=col, sticky="we", padx=px)
        rotulo(c, rot).pack(anchor="w")
        if combo:
            e = ttk.Combobox(c, values=[valor], state="readonly" if estado == "normal" else "disabled", width=w)
            e.set(valor)
        else:
            e = ttk.Entry(c, width=w)
            e.insert(0, valor)
        e.pack(fill="x", pady=(2, 0))

    campo(0, "Código", 9, z["codigo"])
    campo(1, "Nome", 20, z["nome"].title())
    sups = {nu.chefe_de(app.cfg, a["vendedor"]).get("nome", "") for a in at}
    if sups:
        campo(2, "Supervisor  🔒", 20, " + ".join(s.title() for s in sorted(sups)), True, "disabled")
    else:
        campo(2, "Supervisor", 20, "Igor Paes", True)
    sab = tk.Frame(cab, bg=PAPEL)
    sab.grid(row=0, column=3, sticky="w")
    rotulo(sab, "Sábado").pack(anchor="w")
    chip(sab, "Só excedente", "off").pack(anchor="w", pady=(2, 0))

    # ---- quem atende: uma linha por vendedor, segmentos em chips ---------
    atend = tk.Frame(dir_, bg=PAPEL)
    atend.pack(fill="x", pady=(18, 0))
    rotulo(atend, "Vendedores e segmentos").pack(anchor="w", pady=(0, 4))
    linhas = at or [{"vendedor": "", "segmentos": []}]
    for a in linhas:
        lin = tk.Frame(atend, bg=PAPEL, highlightthickness=1, highlightbackground=BORDA)
        lin.pack(fill="x", pady=(0, 6))
        dentro = tk.Frame(lin, bg=PAPEL)
        dentro.pack(fill="x", padx=10, pady=8)
        v = ttk.Combobox(dentro, state="readonly", width=24,
                         values=[nomes[c].title() for c in nomes])
        v.set(nomes.get(a["vendedor"], "").title() if a["vendedor"] else "Escolha o vendedor")
        v.grid(row=0, column=0, rowspan=2, sticky="nw", padx=(0, 12))
        outros = {s for o in at if o is not a for s in o["segmentos"]}
        segs = set(a["segmentos"])
        todos_on = not segs
        grade = tk.Frame(dentro, bg=PAPEL)
        grade.grid(row=0, column=1, sticky="w")
        itens = [("Todos", "on" if todos_on else ("ocupado" if outros else "off"))]
        for s in nu.SEGMENTOS:
            est = "on" if s in segs else ("ocupado" if s in outros else "off")
            itens.append((SEG_CURTO.get(s, s.title()), est))
        for i, (txt, est) in enumerate(itens):
            chip(grade, txt, est).grid(row=i // 5, column=i % 5, sticky="we", padx=(0, 6), pady=(0, 6))
        for c in range(5):
            grade.columnconfigure(c, uniform="seg")
        x = tk.Label(dentro, text="✕", bg=PAPEL, fg=SUAVE, font=(F, 11), cursor="hand2")
        x.grid(row=0, column=2, sticky="ne", padx=(8, 0))
        dentro.columnconfigure(1, weight=1)
    add = tk.Label(atend, text="＋  Vendedor", bg=PAPEL, fg=VERDE_ESC, font=(F, 9, "bold"), cursor="hand2")
    add.pack(anchor="w", pady=(2, 0))

    # ---- onde fica: UF em abas pequenas + cidade/bairro numa arvore ------
    onde = tk.Frame(dir_, bg=PAPEL)
    onde.pack(fill="both", expand=True, pady=(14, 0))
    tp = tk.Frame(onde, bg=PAPEL)
    tp.pack(fill="x", pady=(0, 8))
    for i, (uf, e) in enumerate((("AM", "on"), ("PA", "off"), ("RR", "off"))):
        chip(tp, uf, e).pack(side="left", padx=(0, 6))
    bb = ttk.Entry(tp, width=22)
    bb.insert(0, "🔍  Buscar bairro")
    bb.configure(foreground=CINZA)
    bb.pack(side="right")
    q2 = tk.Frame(onde, bg=PAPEL, highlightthickness=1, highlightbackground=BORDA)
    q2.pack(fill="both", expand=True)
    tr = ttk.Treeview(q2, columns=("zona", "cli"), show="tree headings")
    tr.heading("#0", text="CIDADE / BAIRRO", anchor="w")
    tr.heading("zona", text="ZONA", anchor="w")
    tr.heading("cli", text="CLI.", anchor="e")
    tr.column("#0", width=300, stretch=True)
    tr.column("zona", width=90, stretch=False)
    tr.column("cli", width=60, stretch=False, anchor="e")
    tr.tag_configure("fora", foreground=ERRO)
    tr.tag_configure("outra", foreground=SUAVE)
    tr.tag_configure("cidade", font=(F, 9, "bold"))
    ck = {True: caixa_marcar(True), False: caixa_marcar(False), "meio": caixa_parcial()}
    app._img_v3c = ck
    codz = {x["id"]: x["codigo"] for x in app.cfg["zonas"]}
    for cid in ("MANAUS", "ITACOATIARA", "MANACAPURU"):
        filhos = [a for a in app.areas if a["uf"] == "AM" and a["cidade"] == cid]
        meus = [a for a in filhos if app.cfg["areas"].get(a["chave"]) == zid]
        tr.insert("", "end", iid=cid, text=f"  {cid.title()}", open=bool(meus),
                  image=ck[True if meus and len(meus) == len(filhos) else ("meio" if meus else False)],
                  tags=("cidade",), values=("", sum(a["clientes"] for a in filhos)))
        for a in filhos:
            dono = app.cfg["areas"].get(a["chave"])
            tag = ("fora",) if not dono else (() if dono == zid else ("outra",))
            tr.insert(cid, "end", text=f"  {a['bairro'].title()}", image=ck[dono == zid],
                      tags=tag, values=(codz.get(dono, "") if dono and dono != zid else "", a["clientes"]))
    tr.pack(fill="both", expand=True)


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
        aba3(app, "z1" if cena == "aba3_dividida" else "z7")
    app.after(1200, passo2)


def passo2():
    app.update_idletasks()
    subprocess.run(["import", "-window", "root", "-crop", f"{L}x{A}+0+0", saida])
    app.destroy()


app.after(2500, passo1)
app.mainloop()
