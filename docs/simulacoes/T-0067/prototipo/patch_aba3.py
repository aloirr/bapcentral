"""T-0067 (protótipo): aba 3 com o ATENDIMENTO da zona. uso: python patch_aba3.py bap_planner.py"""
import sys
arq = sys.argv[1]
s = open(arq, encoding="utf-8").read()


def troca(velho, novo, n=1):
    global s
    achou = s.count(velho)
    assert achou == n, (achou, velho[:90])
    s = s.replace(velho, novo)


# ---- B1: a lista de zonas ganha VENDEDOR e o filtro por vendedor ---------
troca('''        esq = ttk.Frame(corpo, width=330)
        esq.pack(side="left", fill="y", padx=(0, 14))
        esq.pack_propagate(False)
        ttk.Label(esq, text="Zonas cadastradas", style="Titulo.TLabel").pack(anchor="w")
        colunas = [("codigo", "CODIGO", 78, "w", False),
                   ("nome", "NOME", 150, "w", True),
                   ("cli", "QTD CLI.", 66, "center", False)]
        quadro, self.lista_zonas = tabela(esq, colunas, horizontal=False)
        quadro.pack(fill="both", expand=True, pady=(6, 6))
        self.lista_zonas.bind("<<TreeviewSelect>>", self._zona_clicada)
        bz = ttk.Frame(esq)
        bz.pack(fill="x")
        ttk.Button(bz, text="Nova zona", command=self.nova_zona).pack(side="left")
        ttk.Button(bz, text="Excluir zona",
                   command=self.excluir_zona).pack(side="left", padx=6)
        self.lbl_zonas_resumo''',
      '''        # (T-0067) A BARRA DE BOTOES DA PAGINA, fixa no rodape (regra 12):
        # reservada antes de tudo. "Limpar (nova zona)" e "Nova zona" eram
        # o mesmo botao - ficou um so.
        rodape = ttk.Frame(f)
        rodape.pack(side="bottom", fill="x", pady=(8, 0))
        ttk.Button(rodape, text="SALVAR ZONA", style="Big.TButton",
                   command=self.salvar_zona).pack(side="left")
        ttk.Button(rodape, text="Nova zona",
                   command=self.nova_zona).pack(side="left", padx=(6, 0))
        ttk.Button(rodape, text="Sugerir zona para os bairros em vermelho",
                   command=self.sugerir_zonas).pack(side="left", padx=(6, 0))
        ttk.Button(rodape, text="Excluir zona",
                   command=self.excluir_zona).pack(side="right")
        # a conta do que esta marcado fica na propria barra, a vista
        self.lbl_zona_msg = ttk.Label(rodape, text="", style="Sub.TLabel",
                                      wraplength=520)
        self.lbl_zona_msg.pack(side="left", padx=(14, 0))
        legenda_de_cores(f, [
            (COR_AVISO, "sem vendedor"),
            (COR_SELECAO, "editando"),
            ("#FBE3E3", "sem zona (clique para ver)"),
        ], "Zonas").pack(side="bottom", anchor="w", pady=(6, 0))

        corpo = ttk.Frame(f)
        corpo.pack(fill="both", expand=True)

        esq = ttk.Frame(corpo, width=400)
        esq.pack(side="left", fill="y", padx=(0, 14))
        esq.pack_propagate(False)
        cab_z = ttk.Frame(esq)
        cab_z.pack(fill="x")
        ttk.Label(cab_z, text="Zonas cadastradas",
                  style="Titulo.TLabel").pack(side="left")
        # (T-0067) o filtro por vendedor: "as zonas do Fulano" num clique
        self.var_filtro_vend = tk.StringVar(value="(todos os vendedores)")
        self.cb_filtro_vend = ttk.Combobox(cab_z, width=22, state="readonly",
                                           textvariable=self.var_filtro_vend)
        self.cb_filtro_vend.pack(side="right")
        self.cb_filtro_vend.bind("<<ComboboxSelected>>",
                                 lambda _: self.desenhar_zonas())
        colunas = [("codigo", "CODIGO", 70, "w", False),
                   ("nome", "NOME", 120, "w", True),
                   ("vendedor", "VENDEDOR", 120, "w", True),
                   ("cli", "CLI.", 44, "center", False)]
        quadro, self.lista_zonas = tabela(esq, colunas, horizontal=False)
        quadro.pack(fill="both", expand=True, pady=(6, 6))
        self.lista_zonas.bind("<<TreeviewSelect>>", self._zona_clicada)
        self.lbl_zonas_resumo''')
troca('''        self.lbl_zonas_resumo = ttk.Label(esq, text="", style="Sub.TLabel",
                                          wraplength=310)''',
      '''        self.lbl_zonas_resumo = ttk.Label(esq, text="", style="Sub.TLabel",
                                          wraplength=380)''')

# o corpo antigo (antes da barra) sai: a barra ja criou o dela
troca('''        corpo = ttk.Frame(f)
        corpo.pack(fill="both", expand=True)

        # (T-0067) A BARRA''', '''        # (T-0067) A BARRA''')

# ---- B2: o bloco ATENDIMENTO, junto do codigo e do nome -------------------
troca('''        cab.columnconfigure(3, weight=1)
        listas = ttk.Frame(dir_)
        listas.pack(fill="both", expand=True, pady=(10, 0))''',
      '''        cab.columnconfigure(3, weight=1)
        self._montar_atendimento(dir_)
        listas = ttk.Frame(dir_)
        listas.pack(fill="both", expand=True, pady=(8, 0))''')

# listas mais baixas (o atendimento ganhou a altura)
for nome, novo in (('"UF", 16, 12', '"UF", 7, 5'),
                   ('"CIDADE", 16, 26', '"CIDADE", 7, 26'),
                   ('"BAIRRO", 16, 28', '"BAIRRO", 7, 34')):
    troca(nome, novo)

# ---- B3: o rodape antigo do lado direito vira so a mensagem --------------
troca('''        rodape = ttk.Frame(dir_)
        rodape.pack(fill="x", pady=(10, 0))
        self.lbl_zona_msg = ttk.Label(rodape, text="", style="Sub.TLabel",
                                      wraplength=880)
        self.lbl_zona_msg.pack(anchor="w", pady=(0, 6))
        ttk.Button(rodape, text="SALVAR ZONA", style="Big.TButton",
                   command=self.salvar_zona).pack(side="left")
        ttk.Button(rodape, text="Limpar (nova zona)",
                   command=self.nova_zona).pack(side="left", padx=8)
        ttk.Button(rodape, text="SUGERIR ZONA PARA OS BAIRROS EM VERMELHO",
                   command=self.sugerir_zonas).pack(side="right")
        legenda_de_cores(f, [
            (COR_AVISO, "sem vendedor"),
            (COR_SELECAO, "editando"),
            ("#FBE3E3", "sem zona (clique para ver)"),
        ], "Zonas").pack(anchor="w", pady=(10, 0))
''',
      '''
    # ---- (T-0067) o ATENDIMENTO da zona: quem atende e quais segmentos ----
    def _montar_atendimento(self, pai):
        """Quem atende a zona (um ou mais vendedores, cada um com os seus
        segmentos) e o supervisor. Mesma regra de antes (aba 2): o mesmo
        segmento nao tem dois vendedores na mesma zona; nenhum segmento
        marcado = TODOS os que ninguem mais atende ali."""
        q = ttk.LabelFrame(pai, padding=(10, 4, 10, 8))
        self._titulo_de_quadro(
            q, "Atendimento da zona",
            "nenhum segmento marcado = todos os que ninguém mais atende")
        q.pack(fill="x", pady=(8, 0))
        q.columnconfigure(0, weight=1)
        cols = [("vendedor", "VENDEDOR", 150, "w", True),
                ("segmentos", "SEGMENTOS", 300, "w", True)]
        qt, self.tab_atend = tabela(q, cols, altura=3, horizontal=False)
        qt.grid(row=0, column=0, rowspan=2, sticky="nsew", padx=(0, 12))
        self.tab_atend.bind("<<TreeviewSelect>>", self._atend_clicado)
        ed = ttk.Frame(q)
        ed.grid(row=0, column=1, sticky="nw")
        ttk.Label(ed, text="Vendedor").grid(row=0, column=0, sticky="w")
        self.var_atend_vend = tk.StringVar()
        self.cb_atend_vend = ttk.Combobox(ed, textvariable=self.var_atend_vend,
                                          width=30, state="readonly")
        self.cb_atend_vend.grid(row=0, column=1, columnspan=3, sticky="we",
                                padx=(6, 0), pady=(0, 4))
        self.var_atend_seg = {}
        for i, seg in enumerate(nu.SEGMENTOS):
            var = tk.BooleanVar(value=False)
            ttk.Checkbutton(ed, text=seg, variable=var).grid(
                row=1 + i // 2, column=i % 2 * 2, columnspan=2, sticky="w",
                padx=(0, 10))
            self.var_atend_seg[seg] = var
        # o supervisor: o da equipe vem sozinho (o "responde a" do
        # vendedor); so a zona SEM vendedor de nenhuma equipe recebe um
        # supervisor escolhido aqui (as "zonas do supervisor" de antes)
        sup = ttk.Frame(q)
        sup.grid(row=1, column=1, sticky="we", pady=(6, 0))
        ttk.Label(sup, text="Supervisor").pack(side="left")
        self.var_atend_sup = tk.StringVar()
        self.cb_atend_sup = ttk.Combobox(sup, textvariable=self.var_atend_sup,
                                         width=30, state="disabled")
        self.cb_atend_sup.pack(side="left", padx=(6, 0))
        barra = ttk.Frame(q)
        barra.grid(row=2, column=0, columnspan=2, sticky="we", pady=(8, 0))
        ttk.Button(barra, text="Aplicar vendedor e segmentos",
                   command=self._atend_por).pack(side="left")
        ttk.Button(barra, text="Tirar o vendedor da zona",
                   command=self._atend_tirar).pack(side="right")
        self._atend = []          # [{vendedor, segmentos}] em edicao

    def _atend_clicado(self, _=None):
        sel = self.tab_atend.selection()
        a = next((x for x in self._atend if sel and x["vendedor"] == sel[0]),
                 None)
        if not a:
            return
        p = nu.pessoa_por_codigo(self.cfg, a["vendedor"]) or {}
        self.var_atend_vend.set(nu.rotulo_pessoa(p) if p else a["vendedor"])
        for seg, var in self.var_atend_seg.items():
            var.set(seg in a["segmentos"])

    def _atend_por(self):
        cod = self.var_atend_vend.get().split(" - ")[0].strip()
        if not cod:
            return
        segs = [sg for sg, v in self.var_atend_seg.items() if v.get()]
        self._atend = [a for a in self._atend if a["vendedor"] != cod]
        self._atend.append({"vendedor": cod, "segmentos": segs})
        self._desenhar_atend()

    def _atend_tirar(self):
        sel = self.tab_atend.selection()
        self._atend = [a for a in self._atend
                       if not sel or a["vendedor"] != sel[0]]
        self._desenhar_atend()

    def _desenhar_atend(self, zona_id=None):
        def _curto(nome):          # dois primeiros nomes: cabe na coluna
            return " ".join(nu.texto(nome).split(" ")[:2])

        t = self.tab_atend
        t.delete(*t.get_children())
        for i, a in enumerate(self._atend):
            p = nu.pessoa_por_codigo(self.cfg, a["vendedor"]) or {}
            chefe = nu.chefe_de(self.cfg, a["vendedor"]) or {}
            t.insert("", "end", iid=a["vendedor"],
                     tags=("zebra",) if i % 2 else (),
                     values=(_curto(p.get("nome") or a["vendedor"]),
                             nu.rotulo_segmentos(a["segmentos"])))
        vendedores = [nu.rotulo_pessoa(p) for p in sorted(
            nu.pessoas_do_cargo(self.cfg, "VENDEDOR"), key=lambda x: x["nome"])
            if p.get("ativo") is not False]
        self.cb_atend_vend.configure(values=vendedores)
        # supervisor pela equipe? entao vem sozinho e fica travado
        da_equipe = [nu.chefe_de(self.cfg, a["vendedor"]) for a in self._atend]
        da_equipe = [c for c in da_equipe if c and c.get("cargo") ==
                     "SUPERVISOR"]
        if da_equipe:
            self.var_atend_sup.set(", ".join(sorted({c["nome"] for c in
                                                     da_equipe}))
                                   + "  (pela equipe)")
            self.cb_atend_sup.configure(state="disabled")
        else:
            sups = ["(nenhum)"] + [nu.rotulo_pessoa(p) for p in sorted(
                nu.pessoas_do_cargo(self.cfg, "SUPERVISOR"),
                key=lambda x: x["nome"])]
            self.cb_atend_sup.configure(values=sups, state="readonly")
            zid = zona_id or self._zona_editando
            dono = next((p for p in nu.pessoas_do_cargo(self.cfg, "SUPERVISOR")
                         if zid and zid in (p.get("zonas_supervisor") or [])),
                        None)
            self.var_atend_sup.set(nu.rotulo_pessoa(dono) if dono
                                   else "(nenhum)")
''')

# ---- B4: a lista de zonas com o VENDEDOR e o filtro ----------------------
troca('''            for i, z in enumerate(sorted(self.cfg["zonas"],
                                         key=lambda x: x.get("codigo") or "ZZZ")):
                qtd = self.contagem_zona.get(z["id"], 0)
                tags = ("aviso",) if not z.get("vendedor") else (
                    ("zebra",) if i % 2 else ())
                self.lista_zonas.insert("", "end", iid=z["id"], tags=tags,
                                        values=(z.get("codigo", ""), z["nome"],
                                                qtd))''',
      '''            nomes = {p["cod_protheus"]: p.get("nome", "")
                     for p in self.cfg["pessoas"]}
            filtro = self.var_filtro_vend.get().split(" - ")[0].strip()
            opcoes = ["(todos os vendedores)", "(sem vendedor)"] + [
                nu.rotulo_pessoa(p) for p in sorted(
                    nu.pessoas_do_cargo(self.cfg, "VENDEDOR"),
                    key=lambda x: x["nome"])]
            self.cb_filtro_vend.configure(values=opcoes)
            i = 0
            for z in sorted(self.cfg["zonas"],
                            key=lambda x: x.get("codigo") or "ZZZ"):
                vends = nu.vendedores_da_zona(z)
                if filtro == "(sem vendedor)" and vends:
                    continue
                if filtro and not filtro.startswith("(") and \\
                        filtro not in vends:
                    continue
                qtd = self.contagem_zona.get(z["id"], 0)
                tags = ("aviso",) if not vends else (
                    ("zebra",) if i % 2 else ())
                # dois primeiros nomes; zona dividida: "+1", "+2"...
                quem = (" ".join(nu.texto(nomes.get(vends[0], vends[0]))
                                 .split(" ")[:2])
                        + (f" +{len(vends) - 1}" if len(vends) > 1 else "")
                        ) if vends else "-"
                self.lista_zonas.insert("", "end", iid=z["id"], tags=tags,
                                        values=(z.get("codigo", ""), z["nome"],
                                                quem, qtd))
                i += 1''')
troca('''                                        values=(z["codigo"], z["nome"],
                                                z["clientes"]))''',
      '''                                        values=(z["codigo"], z["nome"],
                                                "-", z["clientes"]))''')

# ---- B5: clicar na zona traz o atendimento dela --------------------------
troca('''        self.var_zona_so_exc.set(bool(z.get("so_excedente")))
        # marca as areas da zona''',
      '''        self.var_zona_so_exc.set(bool(z.get("so_excedente")))
        self._atend = [dict(vendedor=a["vendedor"],
                            segmentos=list(a.get("segmentos") or []))
                       for a in nu.atendimento_da_zona(z)]
        self._desenhar_atend(z["id"])
        # marca as areas da zona''')

# RD-0305: o rodape so com os clientes (os bairros ja estao no 5/26)
troca('''        texto = f"{len(marcados)} bairro(s) marcado(s), {clientes} cliente(s)."''',
      '''        texto = f"{clientes} cliente(s) nos bairros marcados."''')

open(arq, "w", encoding="utf-8").write(s)
print("aba 3 ok")
