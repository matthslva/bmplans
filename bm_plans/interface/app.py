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
from bm_plans.normalizacao.conversores import normalizar_icms_venda
from bm_plans.relatorio import (
    exportar_relatorio_csv,
    exportar_relatorio_inconsistencias_csv,
    exportar_relatorio_ncm_invalidos_csv,
)
from bm_plans.validacao import (
    CRT,
    UF_PADRAO,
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
COR_LARANJA = "#D97706"
COR_LARANJA_ALERTA = "#EA580C"
COR_ROXO = "#7C3AED"
COR_AZUL_INFO = "#0284C7"
COR_ALERTA = "#B26A00"
COR_SUCESSO = "#1B7A43"
COR_ZEBRA = "#F8FBFF"

# Cores dos visores de quantidade por categoria e severidade: (cor_erro, cor_alerta, cor_zero)
_CORES_CARD_CATEGORIA: dict[str, tuple[str, str, str]] = {
    "Estruturais": (COR_ERRO, COR_LARANJA_ALERTA, COR_SUCESSO),
    "Fiscais": (COR_LARANJA, COR_AZUL_INFO, COR_SUCESSO),
    "Tributários": (COR_ROXO, COR_ALERTA, COR_SUCESSO),
    "geral": (COR_ERRO, COR_ALERTA, COR_SUCESSO),
}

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


def cor_visor_card(categoria: str, erros: int, alertas: int) -> str:
    """Retorna a cor hexadecimal do visor numérico conforme categoria e severidade."""
    cor_erro, cor_alerta, cor_zero = _CORES_CARD_CATEGORIA.get(
        categoria, (COR_ERRO, COR_ALERTA, COR_SUCESSO)
    )
    if erros > 0:
        return cor_erro
    if alertas > 0:
        return cor_alerta
    return cor_zero


class BMPlansApp(tk.Tk):
    """Janela principal do validador e corretor fiscal BM Plans (layout compacto sem scroll)."""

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

        # Variáveis de configuração de correção em lote (editáveis via janela Configurações)
        self._var_opt_r006 = tk.BooleanVar(value=True)
        self._var_opt_especificas = tk.BooleanVar(value=False)
        self._var_opt_6404 = tk.BooleanVar(value=False)
        self._var_opt_zeros_esq = tk.BooleanVar(value=True)
        self._var_opt_aliquotas_pis_cofins = tk.BooleanVar(value=False)
        self._var_opt_virgula_bmweb = tk.BooleanVar(value=True)
        self._var_opt_icms_cst000 = tk.BooleanVar(value=True)
        self._var_uf_icms = tk.StringVar(value=UF_PADRAO)
        aliq_ini = self._catalogo.aliquota_icms_para_uf(UF_PADRAO)
        self._var_aliq_icms_padrao = tk.StringVar(value=f"{aliq_ini:.2f}")
        self._var_resumo_opcoes = tk.StringVar(value="")

        self._janela_config: tk.Toplevel | None = None
        self._wrap_labels: list[tuple[tk.Widget, int]] = []
        self._card_sub_labels: list[tk.Label] = []
        self._cards_val_labels: dict[str, tk.Label] = {}
        self._logo_photo: tk.PhotoImage | None = None

        self._configurar_icone()
        self._configurar_estilos()
        self._construir_menu()
        self._construir_layout()
        self._atualizar_resumo_opcoes()

    def _configurar_geometria(self) -> None:
        """Define tamanho inicial proporcional à resolução do monitor sem exigir scroll."""
        largura_tela = max(800, self.winfo_screenwidth())
        altura_tela = max(600, self.winfo_screenheight())
        largura = min(1200, max(820, int(largura_tela * 0.90)))
        altura = min(740, max(560, int(altura_tela * 0.86)))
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

                img_icon = Image.open(png_path).resize((34, 34), Image.Resampling.LANCZOS)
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

        style.configure(".", font=("Segoe UI", 9), background=COR_FUNDO, foreground=COR_TEXTO)
        style.configure("Card.TFrame", background=COR_SUPERFICIE)
        style.configure("Bg.TFrame", background=COR_FUNDO)
        style.configure("CardLabel.TLabel", background=COR_SUPERFICIE, foreground=COR_TEXTO)
        style.configure(
            "CardMuted.TLabel",
            background=COR_SUPERFICIE,
            foreground=COR_TEXTO_SUAVE,
            font=("Segoe UI", 8),
        )
        style.configure(
            "Primary.TButton",
            background=COR_AZUL_PRIMARIO,
            foreground="#FFFFFF",
            font=("Segoe UI", 9, "bold"),
            padding=(14, 6),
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
            padding=(10, 5),
            borderwidth=0,
        )
        style.map(
            "Secondary.TButton",
            background=[("active", "#D6E9F8")],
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
            padding=(14, 6),
            font=("Segoe UI", 9, "bold"),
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
            rowheight=24,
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

    def _construir_menu(self) -> None:
        menubar = tk.Menu(self)

        menu_arquivo = tk.Menu(menubar, tearoff=0)
        menu_arquivo.add_command(label="Selecionar Planilha do Cliente...", command=self._selecionar_cliente)
        menu_arquivo.add_command(label="Selecionar Planilha Modelo (opcional)...", command=self._selecionar_modelo)
        menu_arquivo.add_separator()
        menu_arquivo.add_command(label="Validar Planilha", command=self._executar_validacao)
        menu_arquivo.add_separator()
        menu_arquivo.add_command(
            label="Exportar Inconsistências (ID, Código, Produto)...",
            command=self._exportar_inconsistencias,
        )
        menu_arquivo.add_command(
            label="Exportar NCM Inválidos (.csv)...",
            command=self._exportar_ncm_invalidos,
        )
        menu_arquivo.add_command(
            label="Exportar Relatório Técnico Completo (.csv)...",
            command=self._exportar_relatorio,
        )
        menu_arquivo.add_command(
            label="Exportar Planilha Corrigida (.csv)...",
            command=self._exportar_corrigida,
        )
        menu_arquivo.add_separator()
        menu_arquivo.add_command(label="Sair", command=self.destroy)
        menubar.add_cascade(label="Arquivo", menu=menu_arquivo)

        menu_config = tk.Menu(menubar, tearoff=0)
        menu_config.add_command(
            label="Parâmetros de Correção em Lote...",
            command=self._abrir_configuracoes,
        )
        menubar.add_cascade(label="Configurações", menu=menu_config)

        self.config(menu=menubar)

    def _construir_layout(self) -> None:
        # 1. Cabeçalho superior compacto (Branco + linha azul)
        header = tk.Frame(self, bg=COR_SUPERFICIE, height=54)
        header.pack(fill="x", side="top")
        header.pack_propagate(False)

        header_inner = tk.Frame(header, bg=COR_SUPERFICIE)
        header_inner.pack(fill="both", expand=True, padx=16, pady=6)

        if self._logo_photo is not None:
            tk.Label(header_inner, image=self._logo_photo, bg=COR_SUPERFICIE).pack(
                side="left", padx=(0, 10)
            )

        title_box = tk.Frame(header_inner, bg=COR_SUPERFICIE)
        title_box.pack(side="left")
        tk.Label(
            title_box,
            text=f"BM Plans v{__version__}",
            font=("Segoe UI", 13, "bold"),
            bg=COR_SUPERFICIE,
            fg=COR_AZUL_PRIMARIO,
        ).pack(anchor="w")
        tk.Label(
            title_box,
            text="Validador e Corretor de Classificação Fiscal • BMWEB & DATACASH",
            font=("Segoe UI", 8),
            bg=COR_SUPERFICIE,
            fg=COR_TEXTO_SUAVE,
        ).pack(anchor="w")

        right_box = tk.Frame(header_inner, bg=COR_SUPERFICIE)
        right_box.pack(side="right", pady=4)

        self._btn_configuracoes = ttk.Button(
            right_box,
            text="\u2699 Configurações",
            style="Secondary.TButton",
            command=self._abrir_configuracoes,
        )
        self._btn_configuracoes.pack(side="right", padx=(8, 0))

        ibpt_tag = f" • IBPT {self._catalogo.ibpt_versao}" if self._catalogo.ibpt_versao else ""
        tk.Label(
            right_box,
            text=f"Regras v{self._catalogo.versao}{ibpt_tag}",
            font=("Segoe UI", 8, "bold"),
            bg=COR_AZUL_CLARO,
            fg=COR_AZUL_PRIMARIO,
            padx=10,
            pady=4,
        ).pack(side="right")

        tk.Frame(self, bg=COR_AZUL_PRIMARIO, height=2).pack(fill="x", side="top")

        # 2. Corpo principal direto (sem scroll externo — cabe na tela inteira)
        self._main_container = tk.Frame(self, bg=COR_FUNDO)
        self._main_container.pack(fill="both", expand=True, padx=14, pady=10)

        self._construir_painel_arquivos(self._main_container)
        self._construir_cards_resumo(self._main_container)
        self._construir_abas(self._main_container)

        self._main_container.bind("<Configure>", self._on_container_configure)

    def _on_container_configure(self, event: tk.Event[tk.Misc]) -> None:
        self._atualizar_wraplengths(max(320, event.width))

    def _atualizar_wraplengths(self, largura: int) -> None:
        for widget, margem in self._wrap_labels:
            wrap = max(240, largura - margem)
            try:
                widget.configure(wraplength=wrap)
            except tk.TclError:
                pass
        wrap_card = max(120, (largura - 64) // 4 - 24)
        for lbl in self._card_sub_labels:
            try:
                lbl.configure(wraplength=wrap_card)
            except tk.TclError:
                pass

    def _criar_card(self, parent: tk.Widget, **pack_kwargs: object) -> tk.Frame:
        borda = tk.Frame(parent, bg=COR_BORDA, padx=1, pady=1)
        borda.pack(**pack_kwargs)  # type: ignore[arg-type]
        card = tk.Frame(borda, bg=COR_SUPERFICIE, padx=12, pady=8)
        card.pack(fill="both", expand=True)
        return card

    def _construir_painel_arquivos(self, parent: tk.Widget) -> None:
        card = self._criar_card(parent, fill="x", pady=(0, 8))

        self._var_cliente = tk.StringVar()
        self._var_modelo = tk.StringVar()
        self._var_crt = tk.StringVar(value="3 - Regime Normal (Lucro Presumido)")
        self._var_data = tk.StringVar(value="30/12/2026")
        self._var_status_modelo = tk.StringVar(value="")

        # Linha 1: Cliente e Modelo na mesma linha compacta
        row1 = tk.Frame(card, bg=COR_SUPERFICIE)
        row1.pack(fill="x", pady=(0, 6))
        row1.columnconfigure(1, weight=3)
        row1.columnconfigure(4, weight=2)

        tk.Label(
            row1,
            text="Planilha Cliente (.csv):",
            bg=COR_SUPERFICIE,
            fg=COR_TEXTO,
            font=("Segoe UI", 9, "bold"),
        ).grid(row=0, column=0, sticky="w", padx=(0, 6))
        ttk.Entry(row1, textvariable=self._var_cliente).grid(
            row=0, column=1, sticky="ew", padx=(0, 6)
        )
        ttk.Button(
            row1,
            text="Selecionar...",
            style="Secondary.TButton",
            command=self._selecionar_cliente,
        ).grid(row=0, column=2, sticky="w", padx=(0, 12))

        tk.Label(
            row1,
            text="Modelo (opcional):",
            bg=COR_SUPERFICIE,
            fg=COR_TEXTO_SUAVE,
            font=("Segoe UI", 9),
        ).grid(row=0, column=3, sticky="w", padx=(0, 6))
        ttk.Entry(row1, textvariable=self._var_modelo).grid(
            row=0, column=4, sticky="ew", padx=(0, 6)
        )
        ttk.Button(
            row1,
            text="...",
            style="Secondary.TButton",
            width=3,
            command=self._selecionar_modelo,
        ).grid(row=0, column=5, sticky="w", padx=(0, 4))
        ttk.Button(
            row1,
            text="Limpar",
            style="Secondary.TButton",
            command=lambda: self._var_modelo.set(""),
        ).grid(row=0, column=6, sticky="w")

        # Linha 2: CRT, UF, ICMS CST 000, Data de Referência e Botão Validar
        row2 = tk.Frame(card, bg=COR_SUPERFICIE)
        row2.pack(fill="x")
        row2.columnconfigure(1, weight=1)

        tk.Label(
            row2,
            text="Regime (CRT):",
            bg=COR_SUPERFICIE,
            fg=COR_TEXTO,
            font=("Segoe UI", 9, "bold"),
        ).grid(row=0, column=0, sticky="w", padx=(0, 6))
        ttk.Combobox(
            row2,
            textvariable=self._var_crt,
            values=list(_OPCOES_CRT.keys()),
            state="readonly",
            width=30,
        ).grid(row=0, column=1, sticky="ew", padx=(0, 10))

        tk.Label(
            row2,
            text="UF:",
            bg=COR_SUPERFICIE,
            fg=COR_TEXTO,
            font=("Segoe UI", 9, "bold"),
        ).grid(row=0, column=2, sticky="w", padx=(0, 4))
        cb_uf = ttk.Combobox(
            row2,
            textvariable=self._var_uf_icms,
            values=sorted(self._catalogo.aliquotas_icms_uf.keys()),
            state="readonly",
            width=4,
        )
        cb_uf.grid(row=0, column=3, sticky="w", padx=(0, 10))
        cb_uf.bind("<<ComboboxSelected>>", self._ao_mudar_uf)

        tk.Label(
            row2,
            text="ICMS (CST 000):",
            bg=COR_SUPERFICIE,
            fg=COR_TEXTO,
            font=("Segoe UI", 9, "bold"),
        ).grid(row=0, column=4, sticky="w", padx=(0, 4))
        ent_icms = ttk.Entry(row2, textvariable=self._var_aliq_icms_padrao, width=7)
        ent_icms.grid(row=0, column=5, sticky="w", padx=(0, 2))
        ent_icms.bind("<FocusOut>", lambda _e: self._atualizar_resumo_opcoes())
        tk.Label(
            row2,
            text="%",
            bg=COR_SUPERFICIE,
            fg=COR_TEXTO_SUAVE,
            font=("Segoe UI", 9),
        ).grid(row=0, column=6, sticky="w", padx=(0, 10))

        tk.Label(
            row2,
            text="Data ref.:",
            bg=COR_SUPERFICIE,
            fg=COR_TEXTO,
            font=("Segoe UI", 9, "bold"),
        ).grid(row=0, column=7, sticky="w", padx=(0, 4))
        ttk.Entry(row2, textvariable=self._var_data, width=11).grid(
            row=0, column=8, sticky="w", padx=(0, 10)
        )

        ttk.Button(
            row2,
            text="Validar Planilha",
            style="Primary.TButton",
            command=self._executar_validacao,
        ).grid(row=0, column=9, sticky="e")

        self._lbl_modelo_info = tk.Label(
            card,
            textvariable=self._var_status_modelo,
            anchor="w",
            justify="left",
            bg=COR_SUPERFICIE,
            fg=COR_AZUL_PRIMARIO,
            font=("Segoe UI", 8),
        )
        self._wrap_labels.append((self._lbl_modelo_info, 64))

    def _construir_cards_resumo(self, parent: tk.Widget) -> None:
        grid = tk.Frame(parent, bg=COR_FUNDO)
        grid.pack(fill="x", pady=(0, 8))
        for idx in range(4):
            grid.columnconfigure(idx, weight=1, uniform="cards")

        self._cards_vars: dict[str, tuple[tk.StringVar, tk.StringVar]] = {}
        definicoes = [
            ("geral", "Visão Geral", "Aguardando arquivo", "Layout e linhas", COR_AZUL_PRIMARIO),
            ("Estruturais", "Estruturais", "0", "NCM (IBPT), CEST e formato", COR_ERRO),
            ("Fiscais", "Fiscais", "0", "CFOP e Matriz R-006", COR_LARANJA),
            ("Tributários", "Tributários", "0", "CST/CSOSN, PIS/COFINS, cClassTrib", COR_ROXO),
        ]

        for col, (chave, titulo, valor_ini, sub_ini, cor_topo) in enumerate(definicoes):
            borda = tk.Frame(grid, bg=COR_BORDA, padx=1, pady=1)
            borda.grid(row=0, column=col, sticky="nsew", padx=(0 if col == 0 else 8, 0))
            tk.Frame(borda, bg=cor_topo, height=3).pack(fill="x")
            interno = tk.Frame(borda, bg=COR_SUPERFICIE, padx=12, pady=7)
            interno.pack(fill="both", expand=True)

            tk.Label(
                interno,
                text=titulo,
                bg=COR_SUPERFICIE,
                fg=COR_TEXTO_SUAVE,
                font=("Segoe UI", 8, "bold"),
            ).pack(anchor="w")

            var_val = tk.StringVar(value=valor_ini)
            var_sub = tk.StringVar(value=sub_ini)
            self._cards_vars[chave] = (var_val, var_sub)

            cor_inicial = COR_TEXTO if chave == "geral" else COR_SUCESSO
            lbl_val = tk.Label(
                interno,
                textvariable=var_val,
                bg=COR_SUPERFICIE,
                fg=cor_inicial,
                font=("Segoe UI", 14, "bold"),
            )
            lbl_val.pack(anchor="w", pady=(1, 1))
            self._cards_val_labels[chave] = lbl_val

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

        aba_erros = tk.Frame(self._notebook, bg=COR_SUPERFICIE, padx=12, pady=8)
        aba_lote = tk.Frame(self._notebook, bg=COR_SUPERFICIE, padx=12, pady=8)
        self._notebook.add(aba_erros, text="  Apontamentos (Erros e Avisos)  ")
        self._notebook.add(aba_lote, text="  Correção em Lote e Exportação  ")

        self._construir_aba_erros(aba_erros)
        self._construir_aba_lote(aba_lote)

    def _construir_aba_erros(self, parent: tk.Widget) -> None:
        barra = tk.Frame(parent, bg=COR_SUPERFICIE)
        barra.pack(fill="x", pady=(0, 6))

        self._var_filtro_cat = tk.StringVar(value="Todas")
        self._var_filtro_grav = tk.StringVar(value="Todas")
        self._var_filtro_regra = tk.StringVar(value="Todas")
        self._var_contagem_tabela = tk.StringVar(value="Nenhum apontamento carregado.")

        for rotulo, var, opcoes in (
            ("Categoria:", self._var_filtro_cat, ["Todas", "Estruturais", "Fiscais", "Tributários"]),
            ("Gravidade:", self._var_filtro_grav, ["Todas", "ERRO", "ALERTA"]),
            ("Regra:", self._var_filtro_regra, ["Todas", "R-001", "R-002", "R-003", "R-004", "R-005", "R-006", "NORM"]),
        ):
            tk.Label(barra, text=rotulo, bg=COR_SUPERFICIE, fg=COR_TEXTO_SUAVE, font=("Segoe UI", 8)).pack(
                side="left", padx=(0, 4)
            )
            cb = ttk.Combobox(barra, textvariable=var, values=opcoes, state="readonly", width=10)
            cb.pack(side="left", padx=(0, 8))
            cb.bind("<<ComboboxSelected>>", lambda _e: self._atualizar_tabela_erros())

        ttk.Button(
            barra,
            text="Relatório Técnico (.csv)",
            style="Secondary.TButton",
            command=self._exportar_relatorio,
        ).pack(side="right", padx=(6, 0))

        ttk.Button(
            barra,
            text="Exportar NCM Inválidos (.csv)",
            style="Secondary.TButton",
            command=self._exportar_ncm_invalidos,
        ).pack(side="right", padx=(6, 0))

        ttk.Button(
            barra,
            text="Exportar Inconsistências (.csv)",
            style="Primary.TButton",
            command=self._exportar_inconsistencias,
        ).pack(side="right")

        lbl_contagem = tk.Label(
            parent,
            textvariable=self._var_contagem_tabela,
            bg=COR_SUPERFICIE,
            fg=COR_TEXTO_SUAVE,
            font=("Segoe UI", 8),
            anchor="w",
            justify="left",
        )
        lbl_contagem.pack(fill="x", pady=(0, 4))
        self._wrap_labels.append((lbl_contagem, 64))

        frame_tv = tk.Frame(parent, bg=COR_SUPERFICIE)
        frame_tv.pack(fill="both", expand=True)

        colunas = ("linha", "codigo", "categoria", "regra", "gravidade", "coluna", "valor", "mensagem", "sugestao")
        self._tree_erros = ttk.Treeview(frame_tv, columns=colunas, show="headings", height=10)
        larguras = {
            "linha": 50,
            "codigo": 110,
            "categoria": 85,
            "regra": 60,
            "gravidade": 70,
            "coluna": 105,
            "valor": 95,
            "mensagem": 290,
            "sugestao": 250,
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
        self._var_resumo_lote = tk.StringVar(
            value="Valide uma planilha e clique em 'Pré-visualizar Correções' para inspecionar as alterações."
        )

        # Barra compacta de ações + resumo dos parâmetros configurados
        barra_topo = tk.Frame(parent, bg=COR_AZUL_CLARO, padx=10, pady=8)
        barra_topo.pack(fill="x", pady=(0, 6))

        acoes = tk.Frame(barra_topo, bg=COR_AZUL_CLARO)
        acoes.pack(fill="x")

        ttk.Button(
            acoes,
            text="Pré-visualizar Correções",
            style="Secondary.TButton",
            command=self._previsualizar_correcao,
        ).pack(side="left", padx=(0, 8))

        ttk.Button(
            acoes,
            text="Exportar Planilha Corrigida (.csv)",
            style="Primary.TButton",
            command=self._exportar_corrigida,
        ).pack(side="right")

        lbl_opcoes = tk.Label(
            barra_topo,
            textvariable=self._var_resumo_opcoes,
            bg=COR_AZUL_CLARO,
            fg=COR_TEXTO_SUAVE,
            font=("Segoe UI", 8),
            anchor="w",
            justify="left",
        )
        lbl_opcoes.pack(fill="x", pady=(5, 0))
        self._wrap_labels.append((lbl_opcoes, 84))

        lbl_resumo_lote = tk.Label(
            parent,
            textvariable=self._var_resumo_lote,
            bg=COR_SUPERFICIE,
            fg=COR_TEXTO_SUAVE,
            font=("Segoe UI", 8),
            anchor="w",
            justify="left",
        )
        lbl_resumo_lote.pack(fill="x", pady=(0, 4))
        self._wrap_labels.append((lbl_resumo_lote, 64))

        frame_tv = tk.Frame(parent, bg=COR_SUPERFICIE)
        frame_tv.pack(fill="both", expand=True)

        colunas = ("linha", "codigo", "coluna", "anterior", "novo", "motivo")
        self._tree_lote = ttk.Treeview(frame_tv, columns=colunas, show="headings", height=10)
        larguras = {
            "linha": 55,
            "codigo": 125,
            "coluna": 115,
            "anterior": 120,
            "novo": 120,
            "motivo": 390,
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

    def _ao_mudar_uf(self, _event: tk.Event[tk.Misc] | None = None) -> None:
        uf = self._var_uf_icms.get().strip().upper()
        if uf in self._catalogo.aliquotas_icms_uf:
            aliq = self._catalogo.aliquotas_icms_uf[uf]
            self._var_aliq_icms_padrao.set(f"{aliq:.2f}")
        self._atualizar_resumo_opcoes()

    def _atualizar_resumo_opcoes(self) -> None:
        ativas: list[str] = []
        if self._var_opt_r006.get():
            ativas.append("CFOP R-006")
        if self._var_opt_especificas.get():
            ativas.append("Sobrescrever CFOPs específicos")
        if self._var_opt_6404.get():
            ativas.append("ST interestadual 6404")
        if self._var_opt_zeros_esq.get():
            ativas.append("Zeros à esquerda")
        if self._var_opt_icms_cst000.get():
            uf = self._var_uf_icms.get().strip().upper() or UF_PADRAO
            aliq_txt = self._var_aliq_icms_padrao.get().strip() or "20.50"
            ativas.append(f"ICMS CST 000 ({uf}: {aliq_txt}%)")
        if self._var_opt_aliquotas_pis_cofins.get():
            ativas.append("Alíquotas PIS/COFINS (R-004)")
        if self._var_opt_virgula_bmweb.get():
            ativas.append("Vírgula decimal PIS/COFINS")
        texto = "Parâmetros ativos: " + (" • ".join(ativas) if ativas else "Nenhum parâmetro ativo")
        self._var_resumo_opcoes.set(texto)

    def _abrir_configuracoes(self) -> None:
        """Abre a janela modal de Configurações dos parâmetros de correção em lote."""
        if self._janela_config is not None and self._janela_config.winfo_exists():
            self._janela_config.lift()
            self._janela_config.focus_force()
            return

        win = tk.Toplevel(self)
        win.title("Configurações — Parâmetros de Correção em Lote")
        win.configure(bg=COR_FUNDO)
        win.transient(self)
        win.grab_set()
        win.resizable(False, False)
        self._janela_config = win

        largura, altura = 650, 500
        pos_x = self.winfo_rootx() + max(20, (self.winfo_width() - largura) // 2)
        pos_y = self.winfo_rooty() + max(20, (self.winfo_height() - altura) // 2)
        win.geometry(f"{largura}x{altura}+{pos_x}+{pos_y}")

        topo = tk.Frame(win, bg=COR_SUPERFICIE, padx=16, pady=10)
        topo.pack(fill="x")
        tk.Label(
            topo,
            text="Parâmetros de Correção em Lote",
            font=("Segoe UI", 12, "bold"),
            bg=COR_SUPERFICIE,
            fg=COR_AZUL_PRIMARIO,
        ).pack(anchor="w")
        tk.Label(
            topo,
            text="Selecione abaixo quais correções automáticas serão aplicadas ao gerar a planilha corrigida.",
            font=("Segoe UI", 8),
            bg=COR_SUPERFICIE,
            fg=COR_TEXTO_SUAVE,
        ).pack(anchor="w")
        tk.Frame(win, bg=COR_AZUL_PRIMARIO, height=2).pack(fill="x")

        corpo = tk.Frame(win, bg=COR_FUNDO, padx=16, pady=12)
        corpo.pack(fill="both", expand=True)

        opcoes_ui = (
            (
                "Aplicar Matriz Padrão de CFOPs (R-006) conforme CST/CSOSN e CRT",
                "Preenche ou corrige CFOPEI/CFOPEE/CFOPSI/CFOPSE (incluindo CFOPs vazios via CSOSN/CST) para Normal (1102/2102/5102/6102) ou ICMS-ST (1403/2403/5405/6403).",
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
                "Completa com '0' à esquerda: NCM (8), CEST (7), CST (2 BMWEB / 3 DATACASH) e CST PIS/COFINS (2).",
                self._var_opt_zeros_esq,
            ),
            (
                "Preencher alíquota ICMS padrão para CRT 3 + CST 000 (ICMSVENDA / ALIQECF)",
                "Quando CRT 3 e CST 000 estiverem com ICMSVENDA (BMWEB) ou ALIQECF (DATACASH) vazio ou zerado, aplica a alíquota da UF selecionada.",
                self._var_opt_icms_cst000,
            ),
            (
                "Preencher alíquotas de PIS/COFINS automaticamente (R-004) conforme CRT e CST",
                "Preenche PISDEBITO, COFINSDEBITO, PISCREDITO e COFINSCREDITO (CRT 1/2: 0,00%; Presumido: 0,65%/3,00%; Real: 1,65%/7,60%; isentos: 0,00%).",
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
                corpo,
                text=titulo,
                variable=var,
                bg=COR_FUNDO,
                activebackground=COR_FUNDO,
                fg=COR_TEXTO,
                selectcolor=COR_SUPERFICIE,
                font=("Segoe UI", 9, "bold"),
                justify="left",
                anchor="w",
            )
            chk.pack(anchor="w", fill="x", pady=(2, 0))
            tk.Label(
                corpo,
                text=descricao,
                bg=COR_FUNDO,
                fg=COR_TEXTO_SUAVE,
                font=("Segoe UI", 8),
                justify="left",
                anchor="w",
                wraplength=580,
            ).pack(anchor="w", fill="x", padx=(22, 0), pady=(0, 4))

        rodape = tk.Frame(win, bg=COR_SUPERFICIE, padx=16, pady=10)
        rodape.pack(fill="x", side="bottom")

        def _aplicar_e_fechar() -> None:
            self._atualizar_resumo_opcoes()
            if self._importacao_cliente is not None and self._normalizacao is not None:
                self._previsualizar_correcao(silencioso=True)
            win.destroy()

        ttk.Button(
            rodape,
            text="Aplicar e Fechar",
            style="Primary.TButton",
            command=_aplicar_e_fechar,
        ).pack(side="right")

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
        self._cards_val_labels["geral"].configure(
            fg=cor_visor_card("geral", val.total_erros, val.total_alertas)
        )

        resumo = val.resumo_por_categoria()
        for cat in CategoriaApontamento:
            v_cat, s_cat = self._cards_vars[cat.value]
            info = resumo[cat]
            v_cat.set(f"{info['total']}")
            s_cat.set(f"Erros: {info['erros']} | Alertas: {info['alertas']}")
            self._cards_val_labels[cat.value].configure(
                fg=cor_visor_card(cat.value, info["erros"], info["alertas"])
            )

        if self._comparacao_modelo is None:
            self._var_status_modelo.set("")
            self._lbl_modelo_info.pack_forget()
        else:
            if not self._comparacao_modelo.layouts_compativeis:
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
            self._lbl_modelo_info.pack(fill="x", pady=(4, 0))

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
        uf = self._var_uf_icms.get().strip().upper() or UF_PADRAO
        aliq_icms = None
        if self._var_opt_icms_cst000.get():
            texto_aliq = self._var_aliq_icms_padrao.get().strip()
            if texto_aliq:
                aliq_icms, erro_icms = normalizar_icms_venda(texto_aliq)
                if erro_icms is not None:
                    raise ValueError(
                        erro_icms.replace("ICMSVENDA", "Alíquota ICMS padrão (CST 000)")
                    )
        return OpcoesCorrecaoLote(
            aplicar_matriz_cfop_r006=self._var_opt_r006.get(),
            sobrescrever_operacoes_especificas=self._var_opt_especificas.get(),
            usar_6404_para_st_interestadual=self._var_opt_6404.get(),
            preencher_zeros_esquerda=self._var_opt_zeros_esq.get(),
            preencher_aliquotas_pis_cofins=self._var_opt_aliquotas_pis_cofins.get(),
            formatar_pis_cofins_virgula_bmweb=self._var_opt_virgula_bmweb.get(),
            preencher_aliquota_icms_cst000=self._var_opt_icms_cst000.get(),
            uf_icms=uf,
            aliquota_icms_padrao=aliq_icms,
        )

    def _previsualizar_correcao(self, *, silencioso: bool = False) -> None:
        if self._importacao_cliente is None or self._normalizacao is None:
            if not silencioso:
                messagebox.showwarning("BM Plans", "Valide uma planilha primeiro.")
            return

        try:
            opcoes = self._opcoes_lote_atuais()
        except ValueError as exc:
            messagebox.showerror("Configuração de ICMS inválida", str(exc))
            return

        resultado = corrigir_em_lote(
            self._importacao_cliente,
            self._normalizacao,
            crt=self._crt_atual,
            data_referencia=self._data_ref_atual,
            regime_normal=self._regime_normal_atual,
            opcoes=opcoes,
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

    def _exportar_inconsistencias(self) -> None:
        if self._validacao is None or self._importacao_cliente is None:
            messagebox.showwarning("BM Plans", "Valide uma planilha primeiro.")
            return

        origem = Path(self._importacao_cliente.caminho_arquivo)
        sugestao = f"{origem.stem}_inconsistencias.csv"
        destino = filedialog.asksaveasfilename(
            title="Salvar Relatório de Inconsistências (.csv)",
            initialfile=sugestao,
            defaultextension=".csv",
            filetypes=[("Arquivos CSV", "*.csv")],
        )
        if not destino:
            return

        caminho_salvo = exportar_relatorio_inconsistencias_csv(self._validacao, destino)
        messagebox.showinfo(
            "BM Plans",
            f"Relatório de inconsistências exportado com sucesso ({len(self._validacao.erros)} apontamentos):\n{caminho_salvo}",
        )

    def _exportar_ncm_invalidos(self) -> None:
        if self._validacao is None or self._importacao_cliente is None:
            messagebox.showwarning("BM Plans", "Valide uma planilha primeiro.")
            return

        total_ncm = sum(1 for e in self._validacao.erros if e.coluna == "CODIGONCM")
        if total_ncm == 0:
            messagebox.showinfo(
                "BM Plans",
                "Nenhuma inconsistência de NCM foi localizada na validação atual.",
            )
            return

        origem = Path(self._importacao_cliente.caminho_arquivo)
        sugestao = f"{origem.stem}_ncm_invalidos.csv"
        destino = filedialog.asksaveasfilename(
            title="Salvar Relatório de NCM Inválidos (.csv)",
            initialfile=sugestao,
            defaultextension=".csv",
            filetypes=[("Arquivos CSV", "*.csv")],
        )
        if not destino:
            return

        caminho_salvo = exportar_relatorio_ncm_invalidos_csv(self._validacao, destino)
        messagebox.showinfo(
            "BM Plans",
            f"Relatório de NCM inválidos exportado com sucesso ({total_ncm} apontamentos):\n{caminho_salvo}",
        )

    def _exportar_relatorio(self) -> None:
        if self._validacao is None or self._importacao_cliente is None:
            messagebox.showwarning("BM Plans", "Valide uma planilha primeiro.")
            return

        origem = Path(self._importacao_cliente.caminho_arquivo)
        sugestao = f"{origem.stem}_relatorio_tecnico.csv"
        destino = filedialog.asksaveasfilename(
            title="Salvar Relatório Técnico Completo (.csv)",
            initialfile=sugestao,
            defaultextension=".csv",
            filetypes=[("Arquivos CSV", "*.csv")],
        )
        if not destino:
            return

        caminho_salvo = exportar_relatorio_csv(self._validacao, destino)
        messagebox.showinfo(
            "BM Plans",
            f"Relatório técnico exportado com sucesso ({len(self._validacao.erros)} apontamentos):\n{caminho_salvo}",
        )


def iniciar_interface() -> None:
    """Inicia a janela principal do BM Plans."""
    app = BMPlansApp()
    app.mainloop()
