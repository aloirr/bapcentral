"""T-0067 (protótipo): aba 2 só com os dados da pessoa. uso: python patch_aba2.py bap_planner.py"""
import re, sys
arq = sys.argv[1]
s = open(arq, encoding="utf-8").read()


def troca(velho, novo, n=1):
    global s
    achou = s.count(velho)
    assert achou == n, (achou, velho[:80])
    s = s.replace(velho, novo)


def corta(ini, fim, novo=""):
    """troca do trecho que começa em `ini` até antes de `fim`"""
    global s
    a = s.index(ini)
    b = s.index(fim, a)
    s = s[:a] + novo + s[b:]


# ---- A1: a barra de botões da página, fixa no rodapé -------------------
troca('''        f = corpo_p
        # o PAINEL DA DIREITA reserva a largura dele primeiro; a tabela
        # fica com o que sobra (ela tem rolagem lateral)
        dir_ = ttk.Frame(f, width=480)''',
      '''        f = corpo_p
        # (T-0067) UMA barra de botoes, fixa no rodape da pagina (regra 12):
        # reservada antes de tudo, nunca sai da tela em 1366x768
        barra = ttk.Frame(f)
        barra.pack(side="bottom", fill="x", pady=(10, 0))
        self.bt_salvar_pessoa = ttk.Button(
            barra, text="SALVAR O CADASTRO", style="Big.TButton",
            command=self.salvar_pessoa)
        self.bt_salvar_pessoa.pack(side="left")
        for txt, cmd in (("Novo cadastro", self.limpar_pessoa),
                         ("Replicar equipe do mês anterior",
                          self.replicar_equipe),
                         # (07/10) a equipe do mes num Excel (para o RH)
                         ("Exportar equipe do mês", self.exportar_equipe),
                         ("Importar vendedores da base",
                          self.importar_vendedores)):
            ttk.Button(barra, text=txt, command=cmd).pack(side="left",
                                                          padx=(6, 0))
        ttk.Button(barra, text="Excluir o selecionado",
                   command=self.excluir_pessoa).pack(side="right")
        # o PAINEL DA DIREITA reserva a largura dele primeiro; a tabela
        # fica com o que sobra (ela tem rolagem lateral)
        dir_ = ttk.Frame(f, width=440)''')

# ---- A2: ajuda e colunas (sem ZONAS e SEGMENTOS: moram na aba 3) -------
troca('''        ttk.Label(esq, text="Para ALTERAR: clique na linha (ou marque e use "
                            "ALTERAR O SELECIONADO), mude o que precisa no "
                            "painel da direita e clique em SALVAR A "
                            "ALTERACAO. VENDEDOR e SUPERVISOR recebem zonas "
                            "na lista da direita.",
                  style="Sub.TLabel", wraplength=680).pack(anchor="w", pady=(0, 8))''',
      '''        ttk.Label(esq, text="Zonas e segmentos de cada vendedor: aba 3. "
                            "Zonas.", style="Sub.TLabel").pack(anchor="w", pady=(0, 6))''')
troca('''        colunas = [("cargo", "CARGO", 88, "w", False),
                   ("situacao", "SITUACAO", 84, "center", False),
                   ("protheus", "PROTHEUS", 86, "w", False),
                   ("maxima", "MAXIMA", 72, "w", False),
                   ("nome", "NOME COMPLETO", 210, "w", True),
                   ("uf", "UF", 40, "center", False),
                   ("cidade", "CIDADE BASE", 100, "w", False),
                   ("interior", "INTERIOR", 64, "center", False),
                   ("chefe", "RESPONDE A", 150, "w", False),
                   ("zonas", "ZONAS", 190, "w", False),
                   ("segmentos", "SEGMENTOS", 90, "w", False)]''',
      '''        colunas = [("cargo", "CARGO", 88, "w", False),
                   ("situacao", "SITUACAO", 80, "center", False),
                   ("protheus", "PROTHEUS", 80, "w", False),
                   ("maxima", "MAXIMA", 66, "w", False),
                   ("nome", "NOME COMPLETO", 200, "w", True),
                   ("uf", "UF", 34, "center", False),
                   ("cidade", "CIDADE BASE", 96, "w", False),
                   ("interior", "INTERIOR", 74, "center", False),
                   ("chefe", "RESPONDE A", 130, "w", True)]''')

# ---- A3: os botões da tabela foram para a barra do rodapé ---------------
corta('''        bp = ttk.Frame(esq)
        bp.pack(fill="x", pady=(6, 0))''',
      '''        self.lbl_pessoa_resumo = ttk.Label(esq''')
troca('''        self.lbl_pessoa_resumo = ttk.Label(esq, text="", style="Sub.TLabel",
                                           wraplength=680)''',
      '''        self.lbl_pessoa_resumo = ttk.Label(esq, text="", style="Sub.TLabel",
                                           wraplength=760)''')
troca('''        self.lbl_pessoa_sel = ttk.Label(dir_, text="Novo cadastro",
                                        style="Cod.TLabel", wraplength=460)''',
      '''        self.lbl_pessoa_sel = ttk.Label(dir_, text="Novo cadastro",
                                        style="Cod.TLabel", wraplength=420)''')

# ---- A5: sem zonas nem segmentos no painel; a mensagem logo abaixo ------
corta('''        # O BOTAO DE GRAVAR VEM ANTES DA LISTA DE ZONAS no empacotamento:''',
      '''        self._modo_do_cadastro(False)''',
      '''        # (T-0067) zonas e segmentos sairam do cadastro: moram na aba 3,
        # junto da zona. O SALVAR esta na barra do rodape da pagina.
        self.lbl_pessoa_msg = ttk.Label(dir_, text="", style="Sub.TLabel",
                                        wraplength=420)
        self.lbl_pessoa_msg.pack(anchor="w", pady=(8, 0))

''')

# ---- A6: _cargo_mudou sem a lista de zonas ------------------------------
troca('''        vendedor = cargo == "VENDEDOR"
        com_zona = cargo in ("VENDEDOR", "SUPERVISOR")
''', '''        vendedor = cargo == "VENDEDOR"
''')
corta('''        self.lbl_quadro_zonas.configure(''',
      '''    def _uf_base_mudou(self):''', '''
''')

# ---- A7: a lista de zonas da pessoa saiu ---------------------------------
corta('''    def _manter_zonas_da_equipe(self):''',
      '''    def exportar_equipe(self):''')

# ---- A8: a tabela sem ZONAS e SEGMENTOS -----------------------------------
corta('''        zonas_de = defaultdict(list)
        segs_de = defaultdict(set)''', '''        self._silencio = True
        try:
            self.tab_pessoas.delete''')
troca('''                            chefe or "-",
                            ", ".join(sorted(zonas_de.get(p["cod_protheus"], []))) or "-",''',
      '''                            chefe or "-"))''')
corta('''                            ("TODOS" if p["cod_protheus"] in todos_de''',
      '''            for m in marcada:
                if self.tab_pessoas.exists(m):
                    self.tab_pessoas.selection_set(m)''')
troca('''            self._silencio = False
        self._carregar_zonas_da_pessoa()
''', '''            self._silencio = False
''')

# ---- A10: a ajuda do Interior sai do meio da ficha (era o que empurrava a
# Admissao para fora da tela) e vira uma linha so, embaixo da ficha
troca('''        self.lbl_interior_ajuda = ttk.Label(
            ficha, style="Sub.TLabel", wraplength=200,
            text="INTERIOR = SIM: a rota dele e montada POR CIDADE (um dia, "
                 "uma cidade, ate o teto de visitas por dia da aba 6). "
                 "INATIVO = a cadeira esta VAGA: rota e meta continuam, mas "
                 "ele nao conta como vendedor no resumo gerencial (fica fora "
                 "do QTD VDE e a zona vai para ZONAS S/ VDE). Contabilizar "
                 "para a meta do supervisor e no Gerador de Meta, aba QUEM "
                 "CONTA NA META, mes a mes.")
        self.lbl_interior_ajuda.grid(row=5, column=2, columnspan=2,
                                     sticky="w", padx=(12, 0))''',
      '''        self.lbl_interior_ajuda = ttk.Label(
            dir_, style="Sub.TLabel", wraplength=420,
            text="INTERIOR = SIM: rota por cidade (uma cidade por dia).")''')
troca('''        self.lbl_pessoa_msg.pack(anchor="w", pady=(8, 0))
''', '''        self.lbl_interior_ajuda.pack(anchor="w", pady=(6, 0))
        self.lbl_pessoa_msg.pack(anchor="w", pady=(8, 0))
''')

# ---- A11: legenda curta (cabe numa linha) e a ajuda da admissao estreita
troca('''        legenda_de_cores(esq, [
            (COR_AVISO, "codigo PROVISORIO (o programa inventou um numero a "
                        "partir de 901) - troque pelo Protheus de verdade"),
            (COR_INATIVO, "INATIVO: a cadeira esta VAGA - tem rota e meta, "
                          "mas nao conta como vendedor no gerencial"),
            (COR_SELECAO, "pessoa que voce esta editando agora"),
        ])''', '''        legenda_de_cores(esq, [
            (COR_AVISO, "codigo PROVISORIO (901+): troque pelo Protheus"),
            (COR_INATIVO, "INATIVO: cadeira VAGA"),
            (COR_SELECAO, "editando agora"),
        ])''')
troca('''            ficha, style="Sub.TLabel", wraplength=260,''',
      '''            ficha, style="Sub.TLabel", wraplength=170,''')

troca('''                w = ttk.Combobox(ficha, textvariable=var, width=10,''',
      '''                w = ttk.Combobox(ficha, textvariable=var, width=12,''')

# RD-0302 / RD-0304: admissao so com o formato; sem o titulo repetido
troca('''            text="DD/MM/AAAA · o mês de casa e a proporção do 1º mês saem "
                 "daqui (automático)")''', '''            text="DD/MM/AAAA")''')
troca('''        ficha = ttk.LabelFrame(dir_, text=" Dados da pessoa ", padding=(12, 8))''',
      '''        ficha = ttk.LabelFrame(dir_, padding=(12, 8))''')

open(arq, "w", encoding="utf-8").write(s)
print("aba 2 ok")
