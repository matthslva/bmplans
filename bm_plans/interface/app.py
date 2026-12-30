"""Interface gráfica local (azul e branco) do BM Plans usando Tkinter/ttk."""

from __future__ import annotations

import sys
import tkinter as tk
from datetime import date, datetime
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from bm_plans import __version__
from bm_plans.correcao import (
    OpcoesCorrecaoLote,
    ResultadoComparacaoModelo,
    ResultadoCorrecaoLote,
    comparar_com_modelo,
    corrigir_em_lote,
    exportar_planilha_corrigida_csv,
)
from bm_plans.erros import BMPlansError
from bm_plans.importacao import importar_csv
from bm_plans.modelos import ResultadoImportacao, ResultadoNormalizacao
from bm_plans.normalizacao import normalizar_importacao
from bm_plans.relatorio import exportar_relatorio_csv
from bm_plans.validacao import (
    CRT,
    CategoriaApontamento,
    Gravidade,
    RegimeNormalTipo,
    ResultadoValidacao,
    carregar_catalogo,
    categoria_da_regra,
    validar_registros,
)

# Paleta clean azul e branco inspirada na identidade BM Informática
COR_FUNDO = "#F4F7FB"
COR_SUPERFICIE = "#FFFFFF"
COR_AZUL_PRIMARIO = "#0067A5"
COR_AZUL_HOVER = "#005182"
COR_AZUL_CLARO = "#EBF4FB"
COR_BORDA = "#D6E2EE"
COR_TEXTO = "#0F2942"
COR_TEXTO_SUAVE = "#51667B"
COR_ERRO = "#C62828"
COR_ALERTA = "#B26A00"
COR_SUCESSO = "#1B7A43"
COR_ZEBRA = "#F8FBFF"

_OPCOES_CRT: dict[str, tuple[CRT, RegimeNormalTipo | None]] = {
    "1 - Simples Nacional": (CRT.SIMPLES_NACIONAL, None),
    "2 - Simples Nacional (Excesso de Sublimite)": (CRT.SIMPLES_EXCESSO, None),
    "3 - Regime Normal (Lucro Presumido)": (
        CRT.REGIME_NORMAL,
        RegimeNormalTipo.LUCRO_PRESUMIDO,
    ),
    "3 - Regime Normal (Lucro Real)": (
        CRT.REGIME_NORMAL,
        RegimeNormalTipo.LUCRO_REAL,
    ),
}

def _obter_pasta_assets() -> Path:
    base = getattr(sys, "_MEIPASS", None)
    if base:
        candidato = Path(base) / "assets"
        if candidato.is_dir():
            return candidato
    return Path(__file__).resolve().parents[2] / "assets"


def _parse_data_br_ou_iso(texto: str) -> date:
    valor = texto.strip()
    for fmt in ("%d/%m/%Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(valor, fmt).date()
        except ValueError:
            continue
    raise ValueError(
        f"Data de referência inválida: '{texto}'. Use DD/MM/AAAA ou AAAA-MM-DD."
    )


class BMPlansApp(tk.Tk):
    """Janela principal do validador e corretor fiscal BM Plans."""

    def __init__(self) -> None:
        super().__init__()
        self.title(f"BM Plans v{__version__} — Validador de Classificação Fiscal")
        self.configure(bg=COR_FUNDO)
        self._configurar_geometria()

        self._catalogo = carregar_catalogo(2026)
        self._importacao_cliente: ResultadoImportacao | None = None
        self._importacao_modelo: ResultadoImportacao | None = None
        self._comparacao_modelo: ResultadoComparacaoModelo | None = None
        self._normalizacao: ResultadoNormalizacao | None = None
        self._validacao: ResultadoValidacao | None = None
        self._correcao: ResultadoCorrecaoLote | None = None
        self._crt_atual: CRT = CRT.REGIME_NORMAL
        self._regime_normal_atual: RegimeNormalTipo | None = (
            RegimeNormalTipo.LUCRO_PRESUMIDO
        )
        self._data_ref_atual: date = date(2026, 12, 30)

        self._wrap_labels: list[tuple[tk.Widget, int]] = []
        self._card_sub_labels: list[tk.Label] = []
        self._logo_photo: tk.PhotoImage | None = None
        self._configurar_icone()
        self._configurar_estilos()
        self._construir_layout()

    def _configurar_geometria(self) -> None:
        """Define tamanho inicial proporcional à resolução do monitor com minsize seguro."""
        largura_tela = max(800, self.winfo_screenwidth())
        altura_tela = max(600, self.winfo_screenheight())
        largura = min(1180, max(760, int(largura_tela * 0.90)))
        altura = min(760, max(540, int(altura_tela * 0.86)))
        pos_x = max(0, (largura_tela - largura) // 2)
        pos_y = max(0, (altura_tela - altura) // 2 - 20)
        self.geometry(f"{largura}x{altura}+{pos_x}+{pos_y}")
        self.minsize(min(760, largura_tela - 40), min(500, altura_tela - 60))

    def _configurar_icone(self) -> None:
        pasta_assets = _obter_pasta_assets()
        ico_path = pasta_assets / "logo.ico"
        png_path = pasta_assets / "logo.png"
        if ico_path.is_file():
            try:
                self.iconbitmap(str(ico_path))
            except tk.TclError:
                pass
        if png_path.is_file():
            try:
                from PIL import Image, ImageTk  # type: ignore[import-not-found]

                img_icon = Image.open(png_path).resize((40, 40), Image.Resampling.LANCZOS)
                self._logo_photo = ImageTk.PhotoImage(img_icon)
                self.iconphoto(False, self._logo_photo)
            except Exception:
                self._logo_photo = None

    def _configurar_estilos(self) -> None:
        style = ttk.Style(self)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass

        style.configure(".", font=("Segoe UI", 10), background=COR_FUNDO, foreground=COR_TEXTO)
        style.configure("Card.TFrame", background=COR_SUPERFICIE)
        style.configure("Bg.TFrame", background=COR_FUNDO)
        style.configure("CardLabel.TLabel", background=COR_SUPERFICIE, foreground=COR_TEXTO)
        style.configure(
            "CardMuted.TLabel",
            background=COR_SUPERFICIE,
            foreground=COR_TEXTO_SUAVE,
            font=("Segoe UI", 9),
        )
        style.configure(
            "Primary.TButton",
            background=COR_AZUL_PRIMARIO,
            foreground="#FFFFFF",
            font=("Segoe UI", 10, "bold"),
            padding=(16, 8),
            borderwidth=0,
        )
        style.map(
            "Primary.TButton",
            background=[("active", COR_AZUL_HOVER), ("disabled", "#9BBCD1")],
            foreground=[("disabled", "#F0F4F8")],
        )
        style.configure(
            "Secondary.TButton",
            background=COR_AZUL_CLARO,
            foreground=COR_AZUL_PRIMARIO,
            font=("Segoe UI", 9, "bold"),
            padding=(12, 6),
            borderwidth=0,
        )
        style.map(
            "Secondary.TButton",
            background=[("active", "#D6E9F8")],
        )
        style.configure(
            "Card.TCheckbutton",
            background=COR_SUPERFICIE,
            foreground=COR_TEXTO,
            font=("Segoe UI", 10),
        )
        style.configure(
            "TNotebook",
            background=COR_FUNDO,
            borderwidth=0,
        )
        style.configure(
            "TNotebook.Tab",
            background="#E6EEF6",
            foreground=COR_TEXTO_SUAVE,
            padding=(16, 8),
            font=("Segoe UI", 10, "bold"),
        )
        style.map(
            "TNotebook.Tab",
            background=[("selected", COR_SUPERFICIE)],
            foreground=[("selected", COR_AZUL_PRIMARIO)],
        )
        style.configure(
            "Treeview",
            background=COR_SUPERFICIE,
            fieldbackground=COR_SUPERFICIE,
            foreground=COR_TEXTO,
            rowheight=26,
            borderwidth=0,
            font=("Segoe UI", 9),
        )
        style.configure(
            "Treeview.Heading",
            background=COR_AZUL_CLARO,
            foreground=COR_TEXTO,
            font=("Segoe UI", 9, "bold"),
            relief="flat",
        )
        style.map(
            "Treeview",
            background=[("selected", "#D6E9F8")],
            foreground=[("selected", COR_TEXTO)],
        )

    def _construir_layout(self) -> None:
        # 1. Cabeçalho superior (Branco + linha azul)
        header = tk.Frame(self, bg=COR_SUPERFICIE, height=68)
        header.pack(fill="x", side="top")
        header.pack_propagate(False)

        header_inner = tk.Frame(header, bg=COR_SUPERFICIE)
        header_inner.pack(fill="both", expand=True, padx=20, pady=10)

        if self._logo_photo is not None:
            tk.Label(header_inner, image=self._logo_photo, bg=COR_SUPERFICIE).pack(
                side="left", padx=(0, 12)
            )

        title_box = tk.Frame(header_inner, bg=COR_SUPERFICIE)
        title_box.pack(side="left")
        tk.Label(
            title_box,
            text=f"BM Plans v{__version__}",
            font=("Segoe UI", 15, "bold"),
            bg=COR_SUPERFICIE,
            fg=COR_AZUL_PRIMARIO,
        ).pack(anchor="w")
        tk.Label(
            title_box,
            text="Validador e Corretor de Classificação Fiscal • BMWEB & DATACASH",
            font=("Segoe UI", 9),
            bg=COR_SUPERFICIE,
            fg=COR_TEXTO_SUAVE,
        ).pack(anchor="w")

        tk.Label(
            header_inner,
            text=f"Regras v{self._catalogo.versao}",
            font=("Segoe UI", 9, "bold"),
            bg=COR_AZUL_CLARO,
            fg=COR_AZUL_PRIMARIO,
            padx=12,
            pady=4,
        ).pack(side="right", pady=8)

        tk.Frame(self, bg=COR_AZUL_PRIMARIO, height=2).pack(fill="x", side="top")

        # Corpo principal rolável (Canvas + Scrollbar + Mouse Wheel)
        body = tk.Frame(self, bg=COR_FUNDO)
        body.pack(fill="both", expand=True)

        self._main_canvas = tk.Canvas(
            body,
            bg=COR_FUNDO,
            highlightthickness=0,
            borderwidth=0,
        )
        self._main_vscroll = ttk.Scrollbar(
            body, orient="vertical", command=self._main_canvas.yview
        )
        self._main_canvas.configure(yscrollcommand=self._main_vscroll.set)

        self._main_vscroll.pack(side="right", fill="y")
        self._main_canvas.pack(side="left", fill="both", expand=True)

        self._scroll_container = tk.Frame(self._main_canvas, bg=COR_FUNDO)
        self._canvas_window_id = self._main_canvas.create_window(
            (0, 0), window=self._scroll_container, anchor="nw"
        )

        container = tk.Frame(self._scroll_container, bg=COR_FUNDO)
        container.pack(fill="both", expand=True, padx=18, pady=12)

        self._construir_painel_arquivos(container)
        self._construir_cards_resumo(container)
        self._construir_abas(container)

        self._scroll_container.bind("<Configure>", self._on_scroll_container_configure)
        self._main_canvas.bind("<Configure>", self._on_canvas_configure)
        self.bind_all("<MouseWheel>", self._on_mousewheel, add="+")
        self.bind_all("<Button-4>", self._on_mousewheel, add="+")
        self.bind_all("<Button-5>", self._on_mousewheel, add="+")

    def _on_scroll_container_configure(self, _event: tk.Event[tk.Misc]) -> None:
        self._atualizar_scrollregion()

    def _on_canvas_configure(self, event: tk.Event[tk.Misc]) -> None:
        largura = max(320, event.width)
        self._main_canvas.itemconfigure(self._canvas_window_id, width=largura)
        self._atualizar_wraplengths(largura)
        self._atualizar_scrollregion(altura_viewport=event.height)

    def _atualizar_scrollregion(self, altura_viewport: int | None = None) -> None:
        if altura_viewport is None:
            altura_viewport = self._main_canvas.winfo_height()
        altura_req = self._scroll_container.winfo_reqheight()
        if altura_viewport > 1:
            altura_alvo = max(altura_req, altura_viewport)
            self._main_canvas.itemconfigure(self._canvas_window_id, height=altura_alvo)
        self._main_canvas.configure(scrollregion=self._main_canvas.bbox("all"))

    def _atualizar_wraplengths(self, largura_canvas: int) -> None:
        for widget, margem in self._wrap_labels:
            wrap = max(240, largura_canvas - margem)
            try:
                widget.configure(wraplength=wrap)
            except tk.TclError:
                pass
        wrap_card = max(120, (largura_canvas - 84) // 4 - 28)
        for lbl in self._card_sub_labels:
            try:
                lbl.configure(wraplength=wrap_card)
            except tk.TclError:
                pass

    def _widget_dentro_de(self, widget: tk.Misc | None, ancestral: tk.Misc) -> bool:
        atual = widget
        while atual is not None:
            if atual is ancestral:
                return True
            atual = getattr(atual, "master", None)
        return False

    def _on_mousewheel(self, event: tk.Event[tk.Misc]) -> None:
        # Mantém a rolagem nativa quando o cursor está sobre uma Treeview rolável
        alvo = getattr(event, "widget", None)
        for tree in (getattr(self, "_tree_erros", None), getattr(self, "_tree_lote", None)):
            if tree is not None and self._widget_dentro_de(alvo, tree):
                top, bottom = tree.yview()
                if not (top <= 0.0 and bottom >= 1.0):
                    return

        top, bottom = self._main_canvas.yview()
        if top <= 0.0 and bottom >= 1.0:
            return

        if getattr(event, "num", None) == 4:
            delta = -1
        elif getattr(event, "num", None) == 5:
            delta = 1
        else:
            raw = getattr(event, "delta", 0)
            if raw == 0:
                return
            delta = -1 if raw > 0 else 1

        self._main_canvas.yview_scroll(delta * 3, "units")

    def _criar_card(self, parent: tk.Widget, **pack_kwargs: object) -> tk.Frame:
        borda = tk.Frame(parent, bg=COR_BORDA, padx=1, pady=1)
        borda.pack(**pack_kwargs)  # type: ignore[arg-type]
        card = tk.Frame(borda, bg=COR_SUPERFICIE, padx=16, pady=12)
        card.pack(fill="both", expand=True)
        return card

    def _construir_painel_arquivos(self, parent: tk.Widget) -> None:
        card = self._criar_card(parent, fill="x", pady=(0, 12))

        self._var_cliente = tk.StringVar()
        self._var_modelo = tk.StringVar()
        self._var_crt = tk.StringVar(value="3 - Regime Normal (Lucro Presumido)")
        self._var_data = tk.StringVar(value="30/12/2026")
        self._var_status_modelo = tk.StringVar(value="")

        # Linha 1: Planilha do Cliente
        row1 = tk.Frame(card, bg=COR_SUPERFICIE)
        row1.pack(fill="x", pady=(0, 8))
        tk.Label(
            row1,
            text="Planilha do Cliente (.csv):",
            width=24,
            anchor="w",
            bg=COR_SUPERFICIE,
            fg=COR_TEXTO,
            font=("Segoe UI", 9, "bold"),
        ).pack(side="left")
        ttk.Entry(row1, textvariable=self._var_cliente).pack(
            side="left", fill="x", expand=True, padx=(0, 8)
        )
        ttk.Button(
            row1,
            text="Selecionar...",
            style="Secondary.TButton",
            command=self._selecionar_cliente,
        ).pack(side="left")

        # Linha 2: Planilha Modelo (Opcional)
        row2 = tk.Frame(card, bg=COR_SUPERFICIE)
        row2.pack(fill="x", pady=(0, 10))
        tk.Label(
            row2,
            text="Planilha Modelo (opcional):",
            width=24,
            anchor="w",
            bg=COR_SUPERFICIE,
            fg=COR_TEXTO_SUAVE,
            font=("Segoe UI", 9),
        ).pack(side="left")
        ttk.Entry(row2, textvariable=self._var_modelo).pack(
            side="left", fill="x", expand=True, padx=(0, 8)
        )
        ttk.Button(
            row2,
            text="Selecionar...",
            style="Secondary.TButton",
            command=self._selecionar_modelo,
        ).pack(side="left", padx=(0, 6))
        ttk.Button(
            row2,
            text="Limpar",
            style="Secondary.TButton",
            command=lambda: self._var_modelo.set(""),
        ).pack(side="left")

        # Linha 3: CRT, Data de Referência e Botão Principal (grid responsivo)
        row3 = tk.Frame(card, bg=COR_SUPERFICIE)
        row3.pack(fill="x")
        row3.columnconfigure(1, weight=1)

        tk.Label(
            row3,
            text="Regime (CRT):",
            width=24,
            anchor="w",
            bg=COR_SUPERFICIE,
            fg=COR_TEXTO,
            font=("Segoe UI", 9, "bold"),
        ).grid(row=0, column=0, sticky="w")
        ttk.Combobox(
            row3,
            textvariable=self._var_crt,
            values=list(_OPCOES_CRT.keys()),
            state="readonly",
            width=32,
        ).grid(row=0, column=1, sticky="ew", padx=(0, 12))

        tk.Label(
            row3,
            text="Data de referência:",
            bg=COR_SUPERFICIE,
            fg=COR_TEXTO,
            font=("Segoe UI", 9, "bold"),
        ).grid(row=0, column=2, sticky="w", padx=(0, 6))
        ttk.Entry(row3, textvariable=self._var_data, width=12).grid(
            row=0, column=3, sticky="w", padx=(0, 12)
        )

        ttk.Button(
            row3,
            text="Validar Planilha",
            style="Primary.TButton",
            command=self._executar_validacao,
        ).grid(row=0, column=4, sticky="e")

        self._lbl_modelo_info = tk.Label(
            card,
            textvariable=self._var_status_modelo,
            anchor="w",
            justify="left",
            bg=COR_SUPERFICIE,
            fg=COR_AZUL_PRIMARIO,
            font=("Segoe UI", 9),
        )
        self._lbl_modelo_info.pack(fill="x", pady=(6, 0))
        self._wrap_labels.append((self._lbl_modelo_info, 72))

    def _construir_cards_resumo(self, parent: tk.Widget) -> None:
        grid = tk.Frame(parent, bg=COR_FUNDO)
        grid.pack(fill="x", pady=(0, 12))
        for idx in range(4):
            grid.columnconfigure(idx, weight=1, uniform="cards")

        self._cards_vars: dict[str, tuple[tk.StringVar, tk.StringVar]] = {}
        definicoes = [
            ("geral", "Visão Geral", "Aguardando arquivo", "Layout e linhas", COR_AZUL_PRIMARIO),
            ("Estruturais", "Estruturais", "0", "NCM, CEST e formato", "#0284C7"),
            ("Fiscais", "Fiscais", "0", "CFOP e Matriz R-006", "#2563EB"),
            ("Tributários", "Tributários", "0", "CST/CSOSN, PIS/COFINS, cClassTrib", "#0067A5"),
        ]

        for col, (chave, titulo, valor_ini, sub_ini, cor_topo) in enumerate(definicoes):
            borda = tk.Frame(grid, bg=COR_BORDA, padx=1, pady=1)
            borda.grid(row=0, column=col, sticky="nsew", padx=(0 if col == 0 else 8, 0))
            tk.Frame(borda, bg=cor_topo, height=3).pack(fill="x")
            interno = tk.Frame(borda, bg=COR_SUPERFICIE, padx=14, pady=10)
            interno.pack(fill="both", expand=True)

            tk.Label(
                interno,
                text=titulo,
                bg=COR_SUPERFICIE,
                fg=COR_TEXTO_SUAVE,
                font=("Segoe UI", 9, "bold"),
            ).pack(anchor="w")

            var_val = tk.StringVar(value=valor_ini)
            var_sub = tk.StringVar(value=sub_ini)
            self._cards_vars[chave] = (var_val, var_sub)

            tk.Label(
                interno,
                textvariable=var_val,
                bg=COR_SUPERFICIE,
                fg=COR_TEXTO,
                font=("Segoe UI", 13, "bold"),
            ).pack(anchor="w", pady=(2, 2))
            lbl_sub = tk.Label(
                interno,
                textvariable=var_sub,
                bg=COR_SUPERFICIE,
                fg=COR_TEXTO_SUAVE,
                font=("Segoe UI", 8),
                justify="left",
                anchor="w",
            )
            lbl_sub.pack(anchor="w", fill="x")
            self._card_sub_labels.append(lbl_sub)

    def _construir_abas(self, parent: tk.Widget) -> None:
        self._notebook = ttk.Notebook(parent)
        self._notebook.pack(fill="both", expand=True)

        aba_erros = tk.Frame(self._notebook, bg=COR_SUPERFICIE, padx=14, pady=12)
        aba_lote = tk.Frame(self._notebook, bg=COR_SUPERFICIE, padx=14, pady=12)
        self._notebook.add(aba_erros, text="  Apontamentos (Erros e Avisos)  ")
        self._notebook.add(aba_lote, text="  Correção em Lote (R-006) e Exportação  ")

        self._construir_aba_erros(aba_erros)
        self._construir_aba_lote(aba_lote)

    def _construir_aba_erros(self, parent: tk.Widget) -> None:
        barra = tk.Frame(parent, bg=COR_SUPERFICIE)
        barra.pack(fill="x", pady=(0, 8))

        self._var_filtro_cat = tk.StringVar(value="Todas")
        self._var_filtro_grav = tk.StringVar(value="Todas")
        self._var_filtro_regra = tk.StringVar(value="Todas")
        self._var_contagem_tabela = tk.StringVar(value="Nenhum apontamento carregado.")

        for rotulo, var, opcoes in (
            ("Categoria:", self._var_filtro_cat, ["Todas", "Estruturais", "Fiscais", "Tributários"]),
            ("Gravidade:", self._var_filtro_grav, ["Todas", "ERRO", "ALERTA"]),
            ("Regra:", self._var_filtro_regra, ["Todas", "R-001", "R-002", "R-003", "R-004", "R-005", "R-006", "NORM"]),
        ):
            tk.Label(barra, text=rotulo, bg=COR_SUPERFICIE, fg=COR_TEXTO_SUAVE, font=("Segoe UI", 9)).pack(
                side="left", padx=(0, 4)
            )
            cb = ttk.Combobox(barra, textvariable=var, values=opcoes, state="readonly", width=11)
            cb.pack(side="left", padx=(0, 10))
            cb.bind("<<ComboboxSelected>>", lambda _e: self._atualizar_tabela_erros())

        ttk.Button(
            barra,
            text="Exportar Relatório (.csv)",
            style="Secondary.TButton",
            command=self._exportar_relatorio,
        ).pack(side="right")

        lbl_contagem = tk.Label(
            parent,
            textvariable=self._var_contagem_tabela,
            bg=COR_SUPERFICIE,
            fg=COR_TEXTO_SUAVE,
            font=("Segoe UI", 9),
            anchor="w",
            justify="left",
        )
        lbl_contagem.pack(fill="x", pady=(0, 6))
        self._wrap_labels.append((lbl_contagem, 72))

        frame_tv = tk.Frame(parent, bg=COR_SUPERFICIE)
        frame_tv.pack(fill="both", expand=True)

        colunas = ("linha", "codigo", "categoria", "regra", "gravidade", "coluna", "valor", "mensagem", "sugestao")
        self._tree_erros = ttk.Treeview(frame_tv, columns=colunas, show="headings", height=10)
        larguras = {
            "linha": 55,
            "codigo": 115,
            "categoria": 90,
            "regra": 65,
            "gravidade": 75,
            "coluna": 110,
            "valor": 95,
            "mensagem": 290,
            "sugestao": 260,
        }
        titulos = {
            "linha": "Linha",
            "codigo": "Código",
            "categoria": "Categoria",
            "regra": "Regra",
            "gravidade": "Gravidade",
            "coluna": "Coluna",
            "valor": "Valor",
            "mensagem": "Mensagem",
            "sugestao": "Correção Sugerida",
        }
        for col in colunas:
            self._tree_erros.heading(col, text=titulos[col])
            self._tree_erros.column(col, width=larguras[col], anchor="w")

        self._tree_erros.tag_configure("ERRO", foreground=COR_ERRO)
        self._tree_erros.tag_configure("ALERTA", foreground=COR_ALERTA)
        self._tree_erros.tag_configure("zebra", background=COR_ZEBRA)

        scroll_y = ttk.Scrollbar(frame_tv, orient="vertical", command=self._tree_erros.yview)
        scroll_x = ttk.Scrollbar(frame_tv, orient="horizontal", command=self._tree_erros.xview)
        self._tree_erros.configure(yscrollcommand=scroll_y.set, xscrollcommand=scroll_x.set)

        self._tree_erros.grid(row=0, column=0, sticky="nsew")
        scroll_y.grid(row=0, column=1, sticky="ns")
        scroll_x.grid(row=1, column=0, sticky="ew")
        frame_tv.rowconfigure(0, weight=1)
        frame_tv.columnconfigure(0, weight=1)

    def _construir_aba_lote(self, parent: tk.Widget) -> None:
        self._var_opt_r006 = tk.BooleanVar(value=True)
        self._var_opt_especificas = tk.BooleanVar(value=False)
        self._var_opt_6404 = tk.BooleanVar(value=False)
        self._var_opt_zeros_esq = tk.BooleanVar(value=True)
        self._var_opt_aliquotas_pis_cofins = tk.BooleanVar(value=False)
        self._var_opt_virgula_bmweb = tk.BooleanVar(value=True)
        self._var_resumo_lote = tk.StringVar(
            value="Valide uma planilha e clique em 'Pré-visualizar Correções' para inspecionar as alterações."
        )

        opcoes_box = tk.Frame(parent, bg=COR_AZUL_CLARO, padx=14, pady=10)
        opcoes_box.pack(fill="x", pady=(0, 10))

        tk.Label(
            opcoes_box,
            text="Opções de Correção em Lote",
            bg=COR_AZUL_CLARO,
            fg=COR_AZUL_PRIMARIO,
            font=("Segoe UI", 10, "bold"),
        ).pack(anchor="w", pady=(0, 6))

        opcoes_ui = (
            (
                "Aplicar Matriz Padrão de CFOPs (R-006) conforme CST/CSOSN e CRT",
                "Ajusta CFOPEI/CFOPEE/CFOPSI/CFOPSE para Tributação Normal (1102/2102/5102/6102) ou ICMS-ST (1403/2403/5405/6403).",
                self._var_opt_r006,
            ),
            (
                "Sobrescrever operações específicas (x101, x401, x551, x556, x604, x202, x411, x910)",
                "Desmarcado (recomendado): preserva produção própria, ativo imobilizado, uso e consumo (1556/2556), devoluções e bonificações.",
                self._var_opt_especificas,
            ),
            (
                "Usar CFOP 6404 em vez de 6403 para ST interestadual (CFOPSE)",
                "Aplicável apenas para itens com ICMS-ST quando a operação interestadual exigir retenção/substituto (6404).",
                self._var_opt_6404,
            ),
            (
                "Preencher zeros à esquerda em códigos curtos (NCM, CEST e CSTs)",
                "Completa com '0' à esquerda campos numéricos abaixo do tamanho padrão: NCM (8), CEST (7), CST (2 BMWEB / 3 DATACASH) e CST PIS/COFINS (2).",
                self._var_opt_zeros_esq,
            ),
            (
                "Preencher alíquotas de PIS/COFINS automaticamente (R-004) conforme CRT e CST",
                "Preenche PISDEBITO, COFINSDEBITO, PISCREDITO e COFINSCREDITO pelo regime selecionado (CRT 1/2: 0,00%; Presumido: 0,65%/3,00%; Real: 1,65%/7,60%; isentos/monofásicos: 0,00%).",
                self._var_opt_aliquotas_pis_cofins,
            ),
            (
                "Exportar alíquotas de PIS/COFINS com vírgula (,) (BMWEB e DATACASH)",
                "Converte ponto decimal em vírgula em PISCREDITO, COFINSCREDITO, PISDEBITO e COFINSDEBITO (ex.: 0.00 → 0,00; 1.65 → 1,65).",
                self._var_opt_virgula_bmweb,
            ),
        )

        for titulo, descricao, var in opcoes_ui:
            chk = tk.Checkbutton(
                opcoes_box,
                text=titulo,
                variable=var,
                bg=COR_AZUL_CLARO,
                activebackground=COR_AZUL_CLARO,
                fg=COR_TEXTO,
                selectcolor=COR_SUPERFICIE,
                font=("Segoe UI", 9, "bold"),
                justify="left",
                anchor="w",
            )
            chk.pack(anchor="w", fill="x", pady=(2, 0))
            self._wrap_labels.append((chk, 110))

            lbl_desc = tk.Label(
                opcoes_box,
                text=descricao,
                bg=COR_AZUL_CLARO,
                fg=COR_TEXTO_SUAVE,
                font=("Segoe UI", 8),
                justify="left",
                anchor="w",
            )
            lbl_desc.pack(anchor="w", fill="x", padx=(24, 0), pady=(0, 3))
            self._wrap_labels.append((lbl_desc, 130))

        acoes = tk.Frame(parent, bg=COR_SUPERFICIE)
        acoes.pack(fill="x", pady=(0, 6))

        ttk.Button(
            acoes,
            text="Pré-visualizar Correções",
            style="Secondary.TButton",
            command=self._previsualizar_correcao,
        ).pack(side="left", padx=(0, 10))

        ttk.Button(
            acoes,
            text="Exportar Planilha Corrigida (.csv)",
            style="Primary.TButton",
            command=self._exportar_corrigida,
        ).pack(side="left")

        lbl_resumo_lote = tk.Label(
            parent,
            textvariable=self._var_resumo_lote,
            bg=COR_SUPERFICIE,
            fg=COR_TEXTO_SUAVE,
            font=("Segoe UI", 9),
            anchor="w",
            justify="left",
        )
        lbl_resumo_lote.pack(fill="x", pady=(0, 8))
        self._wrap_labels.append((lbl_resumo_lote, 72))

        frame_tv = tk.Frame(parent, bg=COR_SUPERFICIE)
        frame_tv.pack(fill="both", expand=True)

        colunas = ("linha", "codigo", "coluna", "anterior", "novo", "motivo")
        self._tree_lote = ttk.Treeview(frame_tv, columns=colunas, show="headings", height=8)
        larguras = {
            "linha": 60,
            "codigo": 130,
            "coluna": 120,
            "anterior": 120,
            "novo": 120,
            "motivo": 380,
        }
        titulos = {
            "linha": "Linha",
            "codigo": "Código",
            "coluna": "Coluna",
            "anterior": "Valor Atual",
            "novo": "Valor Corrigido",
            "motivo": "Motivo",
        }
        for col in colunas:
            self._tree_lote.heading(col, text=titulos[col])
            self._tree_lote.column(col, width=larguras[col], anchor="w")

        scroll_y = ttk.Scrollbar(frame_tv, orient="vertical", command=self._tree_lote.yview)
        scroll_x = ttk.Scrollbar(frame_tv, orient="horizontal", command=self._tree_lote.xview)
        self._tree_lote.configure(yscrollcommand=scroll_y.set, xscrollcommand=scroll_x.set)
        self._tree_lote.grid(row=0, column=0, sticky="nsew")
        scroll_y.grid(row=0, column=1, sticky="ns")
        scroll_x.grid(row=1, column=0, sticky="ew")
        frame_tv.rowconfigure(0, weight=1)
        frame_tv.columnconfigure(0, weight=1)

    def _selecionar_cliente(self) -> None:
        caminho = filedialog.askopenfilename(
            title="Selecionar Planilha do Cliente (.csv)",
            filetypes=[("Arquivos CSV", "*.csv;*.CSV"), ("Todos os arquivos", "*.*")],
        )
        if caminho:
            self._var_cliente.set(caminho)

    def _selecionar_modelo(self) -> None:
        caminho = filedialog.askopenfilename(
            title="Selecionar Planilha Modelo (.csv)",
            filetypes=[("Arquivos CSV", "*.csv;*.CSV"), ("Todos os arquivos", "*.*")],
        )
        if caminho:
            self._var_modelo.set(caminho)

    def _executar_validacao(self) -> None:
        caminho_cliente = self._var_cliente.get().strip()
        if not caminho_cliente:
            messagebox.showwarning("BM Plans", "Selecione a planilha do cliente (.csv) antes de validar.")
            return

        try:
            data_ref = _parse_data_br_ou_iso(self._var_data.get())
            crt, regime_normal = _OPCOES_CRT[self._var_crt.get()]
            imp_cliente = importar_csv(caminho_cliente)
            norm = normalizar_importacao(imp_cliente)
            val = validar_registros(
                norm,
                crt=crt,
                data_referencia=data_ref,
                regime_normal=regime_normal,
                catalogo=self._catalogo,
            )

            caminho_modelo = self._var_modelo.get().strip()
            comp_modelo: ResultadoComparacaoModelo | None = None
            if caminho_modelo:
                imp_modelo = importar_csv(caminho_modelo)
                comp_modelo = comparar_com_modelo(imp_modelo, imp_cliente)
                self._importacao_modelo = imp_modelo
            else:
                self._importacao_modelo = None
        except (BMPlansError, ValueError) as exc:
            messagebox.showerror("Erro na validação", str(exc))
            return

        self._importacao_cliente = imp_cliente
        self._comparacao_modelo = comp_modelo
        self._normalizacao = norm
        self._validacao = val
        self._correcao = None
        self._crt_atual = crt
        self._regime_normal_atual = regime_normal
        self._data_ref_atual = data_ref

        self._atualizar_cards_e_modelo()
        self._atualizar_tabela_erros()
        self._previsualizar_correcao(silencioso=True)

    def _atualizar_cards_e_modelo(self) -> None:
        if self._validacao is None or self._importacao_cliente is None:
            return

        val = self._validacao
        v_geral, s_geral = self._cards_vars["geral"]
        v_geral.set(f"{val.layout.value} • {val.total_registros} linhas")
        s_geral.set(
            f"Erros: {val.total_erros} | Alertas: {val.total_alertas} | "
            f"Codificação: {self._importacao_cliente.codificacao}"
        )

        resumo = val.resumo_por_categoria()
        for cat in CategoriaApontamento:
            v_cat, s_cat = self._cards_vars[cat.value]
            info = resumo[cat]
            v_cat.set(f"{info['total']}")
            s_cat.set(f"Erros: {info['erros']} | Alertas: {info['alertas']}")

        if self._comparacao_modelo is None:
            self._var_status_modelo.set("")
        elif not self._comparacao_modelo.layouts_compativeis:
            self._var_status_modelo.set(
                f"Atenção: layout do modelo ({self._comparacao_modelo.layout_modelo.value}) "
                f"difere do cliente ({self._comparacao_modelo.layout_cliente.value})."
            )
        elif self._comparacao_modelo.colunas_faltantes_no_cliente:
            falt = ", ".join(self._comparacao_modelo.colunas_faltantes_no_cliente)
            self._var_status_modelo.set(
                f"Comparação com modelo ({self._comparacao_modelo.layout_modelo.value}): "
                f"colunas ausentes no cliente: {falt}."
            )
        else:
            self._var_status_modelo.set(
                f"Planilha do cliente compatível com o modelo ({self._comparacao_modelo.layout_modelo.value})."
            )

    def _atualizar_tabela_erros(self) -> None:
        for item in self._tree_erros.get_children():
            self._tree_erros.delete(item)

        if self._validacao is None:
            return

        f_cat = self._var_filtro_cat.get()
        f_grav = self._var_filtro_grav.get()
        f_regra = self._var_filtro_regra.get()

        exibidos = 0
        for idx, err in enumerate(self._validacao.erros):
            cat = categoria_da_regra(err.id_regra).value
            if f_cat != "Todas" and cat != f_cat:
                continue
            if f_grav != "Todas" and err.gravidade.value != f_grav:
                continue
            if f_regra != "Todas" and err.id_regra != f_regra:
                continue

            tags = [err.gravidade.value]
            if idx % 2 == 1:
                tags.append("zebra")
            self._tree_erros.insert(
                "",
                "end",
                values=(
                    err.linha,
                    err.codigo_produto,
                    cat,
                    err.id_regra,
                    err.gravidade.value,
                    err.coluna,
                    err.valor_encontrado,
                    err.mensagem,
                    err.correcao_sugerida,
                ),
                tags=tuple(tags),
            )
            exibidos += 1

        self._var_contagem_tabela.set(
            f"Exibindo {exibidos} de {len(self._validacao.erros)} apontamentos."
        )

    def _opcoes_lote_atuais(self) -> OpcoesCorrecaoLote:
        return OpcoesCorrecaoLote(
            aplicar_matriz_cfop_r006=self._var_opt_r006.get(),
            sobrescrever_operacoes_especificas=self._var_opt_especificas.get(),
            usar_6404_para_st_interestadual=self._var_opt_6404.get(),
            preencher_zeros_esquerda=self._var_opt_zeros_esq.get(),
            preencher_aliquotas_pis_cofins=self._var_opt_aliquotas_pis_cofins.get(),
            formatar_pis_cofins_virgula_bmweb=self._var_opt_virgula_bmweb.get(),
        )

    def _previsualizar_correcao(self, *, silencioso: bool = False) -> None:
        if self._importacao_cliente is None or self._normalizacao is None:
            if not silencioso:
                messagebox.showwarning("BM Plans", "Valide uma planilha primeiro.")
            return

        resultado = corrigir_em_lote(
            self._importacao_cliente,
            self._normalizacao,
            crt=self._crt_atual,
            data_referencia=self._data_ref_atual,
            regime_normal=self._regime_normal_atual,
            opcoes=self._opcoes_lote_atuais(),
            catalogo=self._catalogo,
        )
        self._correcao = resultado

        for item in self._tree_lote.get_children():
            self._tree_lote.delete(item)

        for alt in resultado.alteracoes:
            self._tree_lote.insert(
                "",
                "end",
                values=(
                    alt.linha,
                    alt.codigo_produto,
                    alt.coluna,
                    alt.valor_anterior,
                    alt.valor_novo,
                    alt.motivo,
                ),
            )

        self._var_resumo_lote.set(
            f"{len(resultado.alteracoes)} alterações previstas • "
            f"{resultado.celulas_especificas_preservadas} CFOPs específicos preservados"
        )

    def _exportar_corrigida(self) -> None:
        if self._importacao_cliente is None or self._normalizacao is None:
            messagebox.showwarning("BM Plans", "Valide uma planilha primeiro.")
            return

        self._previsualizar_correcao(silencioso=True)
        if self._correcao is None:
            return

        origem = Path(self._importacao_cliente.caminho_arquivo)
        sugestao = f"{origem.stem}_corrigida.csv"
        destino = filedialog.asksaveasfilename(
            title="Salvar Planilha Corrigida (.csv)",
            initialfile=sugestao,
            defaultextension=".csv",
            filetypes=[("Arquivos CSV", "*.csv")],
        )
        if not destino:
            return

        caminho_salvo = exportar_planilha_corrigida_csv(self._correcao, destino)
        messagebox.showinfo(
            "BM Plans",
            f"Planilha corrigida exportada com sucesso ({len(self._correcao.alteracoes)} alterações):\n{caminho_salvo}",
        )

    def _exportar_relatorio(self) -> None:
        if self._validacao is None or self._importacao_cliente is None:
            messagebox.showwarning("BM Plans", "Valide uma planilha primeiro.")
            return

        origem = Path(self._importacao_cliente.caminho_arquivo)
        sugestao = f"{origem.stem}_relatorio.csv"
        destino = filedialog.asksaveasfilename(
            title="Salvar Relatório de Inconsistências (.csv)",
            initialfile=sugestao,
            defaultextension=".csv",
            filetypes=[("Arquivos CSV", "*.csv")],
        )
        if not destino:
            return

        caminho_salvo = exportar_relatorio_csv(self._validacao, destino)
        messagebox.showinfo(
            "BM Plans",
            f"Relatório exportado com sucesso ({len(self._validacao.erros)} apontamentos):\n{caminho_salvo}",
        )


def iniciar_interface() -> None:
    """Inicia a janela principal do BM Plans."""
    app = BMPlansApp()
    app.mainloop()
