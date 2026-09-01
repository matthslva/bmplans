import sys
import customtkinter as ctk
from tkinter import filedialog, messagebox
from typing import List, Dict, Any, Tuple
from pathlib import Path
import threading
import logging
import traceback
import csv

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from validador.leitor import ler_csv
from validador.regras import validar_dados, comparar_estrutura
from validador.relatorio import gerar_relatorio_erros_csv
from validador.fix import aplicar_correcoes_em_lote

# Configuração do Logger de sistema
LOG_FILE = "erros_sistema.log"
logging.basicConfig(
    filename=LOG_FILE,
    level=logging.ERROR,
    format='%(asctime)s - %(levelname)s - %(message)s'
)

# Tema e Cores
ctk.set_appearance_mode("Light")
ctk.set_default_color_theme("blue")

class ValidadorApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("BM Plans - v26.08.03")
        self.geometry("600x530")
        self.resizable(False, False)
        
        self.caminho_original = None
        self.caminho_ajustado = None
        self.resultado_validacao = None
        
        # Cabeçalho
        self.lbl_title = ctk.CTkLabel(self, text="BM Plans", font=ctk.CTkFont(size=28, weight="bold"), text_color="#1f538d")
        self.lbl_title.pack(pady=(25, 5))
        
        self.lbl_subtitle = ctk.CTkLabel(self, text="Validador Fiscal e Estrutural", font=ctk.CTkFont(size=14), text_color="gray")
        self.lbl_subtitle.pack(pady=(0, 25))
        
        # Frame de Entradas (Clean Design)
        self.frame_inputs = ctk.CTkFrame(self, fg_color="transparent")
        self.frame_inputs.pack(fill="x", padx=40)
        
        # Arquivo Original
        self.lbl_orig = ctk.CTkLabel(self.frame_inputs, text="Planilha Original do Sistema:", font=ctk.CTkFont(size=13, weight="bold"))
        self.lbl_orig.grid(row=0, column=0, sticky="w", pady=(10, 2))
        
        self.txt_orig = ctk.CTkEntry(self.frame_inputs, placeholder_text="Nenhum arquivo selecionado...", width=380, state="disabled")
        self.txt_orig.grid(row=1, column=0, pady=(0, 15), padx=(0, 10))
        
        self.btn_orig = ctk.CTkButton(self.frame_inputs, text="Selecionar", command=self.selecionar_original, width=100)
        self.btn_orig.grid(row=1, column=1, pady=(0, 15))
        
        # Arquivo Ajustado
        self.lbl_aju = ctk.CTkLabel(self.frame_inputs, text="Planilha Ajustada (Cliente):", font=ctk.CTkFont(size=13, weight="bold"))
        self.lbl_aju.grid(row=2, column=0, sticky="w", pady=(5, 2))
        
        self.txt_aju = ctk.CTkEntry(self.frame_inputs, placeholder_text="Nenhum arquivo selecionado...", width=380, state="disabled")
        self.txt_aju.grid(row=3, column=0, pady=(0, 15), padx=(0, 10))
        
        self.btn_aju = ctk.CTkButton(self.frame_inputs, text="Selecionar", command=self.selecionar_ajustado, width=100)
        self.btn_aju.grid(row=3, column=1, pady=(0, 15))
        
        # Regime Tributário (CRT)
        self.lbl_crt = ctk.CTkLabel(self.frame_inputs, text="Regime Tributário do Cliente (CRT):", font=ctk.CTkFont(size=13, weight="bold"))
        self.lbl_crt.grid(row=4, column=0, sticky="w", pady=(5, 2))
        
        self.opcoes_crt = [
            "Selecione um regime...",
            "CRT 1 - Simples Nacional",
            "CRT 2 - Simples Nacional - Com excesso de sublimite de receita bruta",
            "CRT 3 - Regime Normal (Lucro Real)",
            "CRT 3 - Regime Normal (Lucro Presumido)"
        ]
        
        self.cmb_crt = ctk.CTkOptionMenu(self.frame_inputs, values=self.opcoes_crt, width=380, command=self.verificar_prontidao)
        self.cmb_crt.grid(row=5, column=0, pady=(0, 15), padx=(0, 10))
        self.cmb_crt.set(self.opcoes_crt[0])
        
        self.btn_fix = ctk.CTkButton(self.frame_inputs, text="🔧", command=self.abrir_menu_fix, width=40, height=30, font=ctk.CTkFont(size=18), fg_color="#F39C12", hover_color="#D68910")
        self.btn_fix.grid(row=5, column=1, pady=(0, 15))
        
        # Botão de Ação Principal
        self.btn_validar = ctk.CTkButton(self, text="Iniciar Validação", command=self.iniciar_processo, font=ctk.CTkFont(size=15, weight="bold"), height=45, state="disabled")
        self.btn_validar.pack(pady=(15, 10))
        
        # Progresso
        self.frame_progress = ctk.CTkFrame(self, fg_color="transparent")
        self.frame_progress.pack(fill="x", padx=40, pady=5)
        
        self.progress_bar = ctk.CTkProgressBar(self.frame_progress, mode="determinate")
        self.progress_bar.pack(side="left", fill="x", expand=True, padx=(0, 10))
        self.progress_bar.set(0)
        
        self.btn_resumo = ctk.CTkButton(self.frame_progress, text="❕", font=ctk.CTkFont(size=16, weight="bold"), width=30, height=30, fg_color="#3498DB", hover_color="#2980B9", state="disabled", command=self.abrir_resumo)
        self.btn_resumo.pack(side="right")
        
        self.lbl_percent = ctk.CTkLabel(self, text="0%", font=ctk.CTkFont(size=12))
        self.lbl_percent.pack()
        
        # Status Label
        self.status_label = ctk.CTkLabel(self, text="", text_color="#1f538d", font=ctk.CTkFont(size=13, weight="bold"))
        self.status_label.pack(pady=(0, 10))

    def _set_entry_text(self, entry: ctk.CTkEntry, text: str):
        entry.configure(state="normal")
        entry.delete(0, 'end')
        entry.insert(0, text)
        entry.configure(state="disabled")

    def abrir_menu_fix(self):
        if not self.caminho_ajustado:
            messagebox.showwarning("Aviso", "Selecione a planilha ajustada primeiro para acessar o menu de correções.")
            return
            
        janela_fix = ctk.CTkToplevel(self)
        janela_fix.title("Menu de Correções 🔧")
        janela_fix.geometry("400x350")
        janela_fix.resizable(False, False)
        
        janela_fix.grab_set()
        janela_fix.focus_force()
        
        lbl_titulo = ctk.CTkLabel(janela_fix, text="Correções em Lote", font=ctk.CTkFont(size=20, weight="bold"), text_color="#1f538d")
        lbl_titulo.pack(pady=(20, 15))
        
        lbl_desc = ctk.CTkLabel(janela_fix, text="Selecione o ajuste desejado:", font=ctk.CTkFont(size=13))
        lbl_desc.pack(pady=(0, 20))
        
        btn_f1 = ctk.CTkButton(janela_fix, text="FUNÇÃO 1", height=35)
        btn_f1.pack(pady=5, fill="x", padx=50)
        
        btn_f2 = ctk.CTkButton(janela_fix, text="FUNÇÃO 2", height=35)
        btn_f2.pack(pady=5, fill="x", padx=50)
        
        btn_f3 = ctk.CTkButton(janela_fix, text="FUNÇÃO 3", height=35)
        btn_f3.pack(pady=5, fill="x", padx=50)
        
        btn_fechar = ctk.CTkButton(janela_fix, text="Fechar", command=janela_fix.destroy, fg_color="#C0392B", hover_color="#922B21", height=35)
        btn_fechar.pack(pady=(25, 10), fill="x", padx=50)

    def selecionar_original(self):
        caminho = filedialog.askopenfilename(title="Selecione o CSV Original", filetypes=[("CSV", "*.csv")])
        if caminho:
            self.caminho_original = Path(caminho)
            self._set_entry_text(self.txt_orig, self.caminho_original.name)
            self.verificar_prontidao()
            self.desabilitar_resumo()

    def selecionar_ajustado(self):
        caminho = filedialog.askopenfilename(title="Selecione o CSV Ajustado", filetypes=[("CSV", "*.csv")])
        if caminho:
            self.caminho_ajustado = Path(caminho)
            self._set_entry_text(self.txt_aju, self.caminho_ajustado.name)
            self.verificar_prontidao()
            self.desabilitar_resumo()
            
    def desabilitar_resumo(self):
        self.btn_resumo.configure(state="disabled")
        self.resultado_validacao = None

    def verificar_prontidao(self, *args):
        if (self.caminho_original and 
            self.caminho_ajustado and 
            self.cmb_crt.get() != "Selecione um regime..."):
            self.btn_validar.configure(state="normal")
        else:
            self.btn_validar.configure(state="disabled")
            
    def atualizar_progresso(self, atual: int, total: int):
        percentual = atual / total
        self.progress_bar.set(percentual)
        self.lbl_percent.configure(text=f"{percentual * 100:.1f}%")

    def iniciar_processo(self):
        self.btn_validar.configure(state="disabled")
        self.btn_resumo.configure(state="disabled")
        self.status_label.configure(text="Iniciando...", text_color="#1f538d")
        self.progress_bar.set(0)
        self.lbl_percent.configure(text="0%")
        
        crt_selecionado = self.cmb_crt.get()
        
        threading.Thread(target=self._fluxo_validacao, args=(crt_selecionado,), daemon=True).start()

    def _fluxo_validacao(self, crt_selecionado: str):
        try:
            self.status_label.configure(text="Lendo arquivo Original...")
            cols_originais, dados_orig = ler_csv(self.caminho_original)
            
            self.status_label.configure(text="Lendo arquivo Ajustado...")
            cols_ajustadas, dados_aju = ler_csv(self.caminho_ajustado)
            
            self.status_label.configure(text="Comparando estruturas...")
            estrutura_ok, msg_erro_estrutura = comparar_estrutura(cols_originais, cols_ajustadas)
            
            if not estrutura_ok:
                messagebox.showerror("Erro de Estrutura", f"A planilha NÃO será validada devido a modificações estruturais:\n\n{msg_erro_estrutura}")
                self.status_label.configure(text="Falha estrutural (Não validado).", text_color="red")
                self.btn_validar.configure(state="normal")
                return
                
            self.status_label.configure(text="Validando dados (Regras Fiscais)...")
            
            def callback(atual, total):
                self.after(0, self.atualizar_progresso, atual, total)
                
            self.resultado_validacao = validar_dados(dados_orig, dados_aju, crt_selecionado, callback_progresso=callback)
            
            # Quando finaliza, exibe mensagem confirmando a validação em tela
            self.after(0, self.finalizar_validacao_ui)
                
        except Exception as e:
            erro_str = traceback.format_exc()
            logging.error(f"Erro grave de validação:\n{erro_str}")
            messagebox.showerror("Erro Crítico no Sistema", f"Ocorreu um erro inesperado.\nVerifique o arquivo 'erros_sistema.log'.\n\nDetalhes:\n{e}")
            self.status_label.configure(text="Erro crítico de sistema.", text_color="red")
            self.btn_validar.configure(state="normal")

    def finalizar_validacao_ui(self):
        qtd_erros = len(self.resultado_validacao["erros"])
        qtd_avisos = len(self.resultado_validacao["avisos"])
        
        if qtd_erros > 0:
            self.status_label.configure(text=f"Finalizado: {qtd_erros} erro(s).", text_color="red")
            messagebox.showwarning("Validação Concluída", f"Foram encontrados {qtd_erros} erro(s) e {qtd_avisos} aviso(s).\n\nClique no botão '❕' para exibir os detalhes.")
        else:
            self.status_label.configure(text="Sucesso! Nenhum erro encontrado.", text_color="green")
            messagebox.showinfo("Validação Concluída", f"Arquivo validado com sucesso! Nenhum erro encontrado.\n({qtd_avisos} aviso(s) gerados).\n\nClique no botão '❕' para exibir os detalhes.")
            
        self.btn_resumo.configure(state="normal")
        self.btn_validar.configure(state="normal")

    def abrir_resumo(self):
        if not self.resultado_validacao:
            return
            
        resumo_win = ctk.CTkToplevel(self)
        resumo_win.title("Detalhes da Validação ❕")
        resumo_win.geometry("450x380")
        resumo_win.resizable(False, False)
        resumo_win.grab_set()
        resumo_win.focus_force()
        
        lbl_titulo = ctk.CTkLabel(resumo_win, text="Resumo da Validação", font=ctk.CTkFont(size=20, weight="bold"), text_color="#1f538d")
        lbl_titulo.pack(pady=(20, 15))
        
        frame_stats = ctk.CTkFrame(resumo_win)
        frame_stats.pack(pady=10, padx=20, fill="x")
        
        ctk.CTkLabel(frame_stats, text=f"Total de Linhas: {self.resultado_validacao['qtd_validada']}", font=ctk.CTkFont(weight="bold")).pack(pady=2)
        ctk.CTkLabel(frame_stats, text=f"Quantidade de Avisos: {len(self.resultado_validacao['avisos'])}", text_color="#D68910", font=ctk.CTkFont(weight="bold")).pack(pady=2)
        ctk.CTkLabel(frame_stats, text=f"Quantidade de Erros: {len(self.resultado_validacao['erros'])}", text_color="red", font=ctk.CTkFont(weight="bold")).pack(pady=2)
        ctk.CTkLabel(frame_stats, text=f"Correções/Logs: {len(self.resultado_validacao['modificacoes'])}", text_color="green", font=ctk.CTkFont(weight="bold")).pack(pady=2)
        
        btn_avisos = ctk.CTkButton(resumo_win, text="Visualizar Avisos", command=lambda: self.abrir_detalhes("Avisos", self.resultado_validacao["avisos"]), fg_color="#F39C12", hover_color="#D68910")
        btn_avisos.pack(pady=10)
        
        btn_erros = ctk.CTkButton(resumo_win, text="Visualizar Erros", command=lambda: self.abrir_detalhes("Erros", self.resultado_validacao["erros"]), fg_color="#C0392B", hover_color="#922B21")
        btn_erros.pack(pady=5)
        
        btn_logs = ctk.CTkButton(resumo_win, text="Visualizar Modificações", command=lambda: self.abrir_detalhes("Modificações", self.resultado_validacao["modificacoes"]), fg_color="#27AE60", hover_color="#1E8449")
        btn_logs.pack(pady=10)

    def abrir_detalhes(self, tipo: str, dados: List[Tuple[int, str, str]]):
        det_win = ctk.CTkToplevel(self)
        det_win.title(f"Resumo de {tipo}")
        det_win.geometry("600x450")
        det_win.grab_set()
        
        lbl_titulo = ctk.CTkLabel(det_win, text=f"Resumo de {tipo}", font=ctk.CTkFont(size=18, weight="bold"))
        lbl_titulo.pack(pady=(15, 10))
        
        scroll_frame = ctk.CTkScrollableFrame(det_win, width=540, height=300)
        scroll_frame.pack(pady=5, padx=20, fill="both", expand=True)
        
        if not dados:
            lbl_vazio = ctk.CTkLabel(scroll_frame, text=f"Nenhum {tipo.lower()} encontrado.")
            lbl_vazio.pack(pady=20)
        else:
            from collections import defaultdict
            grupos = defaultdict(list)
            for linha, campo, msg in dados:
                grupos[(campo, msg)].append((linha, campo, msg))
                
            for (campo, msg), itens in grupos.items():
                item_frame = ctk.CTkFrame(scroll_frame, fg_color=("gray85", "gray20"))
                item_frame.pack(fill="x", pady=5, padx=5)
                
                texto = f"{len(itens)} {tipo.lower()}(s) de {campo}: {msg}"
                lbl = ctk.CTkLabel(item_frame, text=texto, justify="left", anchor="w", wraplength=430)
                lbl.pack(side="left", padx=10, pady=10, fill="both", expand=True)
                
                # Command needs default argument capture for 'itens' in the loop
                btn_view = ctk.CTkButton(item_frame, text="🔍", width=30, height=30, fg_color="transparent", hover_color=("gray75", "gray30"), text_color=("black", "white"), font=ctk.CTkFont(size=14), command=lambda it=itens: self.abrir_itens_especificos(tipo, it))
                btn_view.pack(side="right", padx=(2, 5), pady=5)
                
                btn_fix = ctk.CTkButton(item_frame, text="🔧", width=30, height=30, fg_color="transparent", hover_color=("gray75", "gray30"), text_color=("black", "white"), font=ctk.CTkFont(size=14))
                btn_fix.pack(side="right", padx=(5, 2), pady=5)
        
        def salvar_csv():
            if not dados:
                messagebox.showinfo("Vazio", "Não há dados para salvar.", parent=det_win)
                return
                
            file_path = filedialog.asksaveasfilename(
                parent=det_win,
                defaultextension=".csv",
                initialfile=f"relatorio_{tipo.lower()}.csv",
                title=f"Salvar Relatório de {tipo}",
                filetypes=[("CSV", "*.csv")]
            )
            if file_path:
                gerar_relatorio_erros_csv(dados, Path(file_path))
                messagebox.showinfo("Sucesso", f"Relatório de {tipo} salvo com sucesso!", parent=det_win)
        
        btn_salvar = ctk.CTkButton(det_win, text="Gerar .csv", command=salvar_csv)
        btn_salvar.pack(pady=15)

    def abrir_itens_especificos(self, tipo: str, itens: List[Tuple[int, str, str]]):
        esp_win = ctk.CTkToplevel(self)
        esp_win.title(f"Detalhamento Específico - {tipo}")
        esp_win.geometry("600x450")
        esp_win.grab_set()
        
        lbl_titulo = ctk.CTkLabel(esp_win, text="Itens Específicos", font=ctk.CTkFont(size=18, weight="bold"))
        lbl_titulo.pack(pady=(15, 10))
        
        scroll_frame = ctk.CTkScrollableFrame(esp_win, width=540, height=350)
        scroll_frame.pack(pady=5, padx=20, fill="both", expand=True)
        
        for linha, campo, msg in itens:
            item_frame = ctk.CTkFrame(scroll_frame, fg_color=("gray85", "gray20"))
            item_frame.pack(fill="x", pady=5, padx=5)
            
            texto = f"[Linha {linha}] - {campo}: {msg}"
            lbl = ctk.CTkLabel(item_frame, text=texto, justify="left", anchor="w", wraplength=500)
            lbl.pack(side="left", padx=10, pady=10, fill="both", expand=True)

def main() -> None:
    app = ValidadorApp()
    app.mainloop()

if __name__ == "__main__":
    main()
