import sys
import customtkinter as ctk
from tkinter import filedialog, messagebox
from typing import List, Dict, Any
from pathlib import Path
import threading
import logging
import traceback

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from validador.leitor import ler_csv
from validador.regras import validar_dados, comparar_estrutura
from validador.relatorio import gerar_relatorio_erros
from validador.fix import aplicar_correcoes_em_lote

# Configuração do Logger de sistema
LOG_FILE = "erros_sistema.log"
logging.basicConfig(
    filename=LOG_FILE,
    level=logging.ERROR,
    format='%(asctime)s - %(levelname)s - %(message)s'
)

# Tema e Cores
ctk.set_appearance_mode("Light") # Fundo Branco
ctk.set_default_color_theme("blue") # Detalhes em Azul

class ValidadorApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("BM Plans - v26.07.01")
        self.geometry("600x530")
        self.resizable(False, False)
        
        self.caminho_original = None
        self.caminho_ajustado = None
        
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
        self.progress_bar.pack(fill="x", pady=(0, 5))
        self.progress_bar.set(0)
        
        self.lbl_percent = ctk.CTkLabel(self.frame_progress, text="0%", font=ctk.CTkFont(size=12))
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

    def selecionar_ajustado(self):
        caminho = filedialog.askopenfilename(title="Selecione o CSV Ajustado", filetypes=[("CSV", "*.csv")])
        if caminho:
            self.caminho_ajustado = Path(caminho)
            self._set_entry_text(self.txt_aju, self.caminho_ajustado.name)
            self.verificar_prontidao()
            
    def verificar_prontidao(self, *args):
        # O botão só ativa se tivermos os 2 arquivos E um regime válido selecionado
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
        self.status_label.configure(text="Iniciando...", text_color="#1f538d")
        self.progress_bar.set(0)
        self.lbl_percent.configure(text="0%")
        
        # Extrai o CRT escolhido na UI antes de enviar para a thread separada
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
                # Utiliza after para atualizar a interface gráfica a partir da thread
                self.after(0, self.atualizar_progresso, atual, total)
                
            erros = validar_dados(dados_orig, dados_aju, crt_selecionado, callback_progresso=callback)
            
            output_path = self.caminho_ajustado.parent / f"erros_validacao_{self.caminho_ajustado.stem}.txt"
            
            if erros:
                gerar_relatorio_erros(erros, output_path)
                messagebox.showwarning("Validação Concluída com Erros", f"Foram encontrados {len(erros)} erro(s) de regra.\nRelatório gerado em:\n{output_path}")
                self.status_label.configure(text=f"Finalizado: {len(erros)} erro(s).", text_color="red")
            else:
                messagebox.showinfo("Sucesso", "Validação concluída com sucesso! Nenhum erro de regra encontrado.")
                self.status_label.configure(text="Sucesso! Nenhum erro encontrado.", text_color="green")
                
        except Exception as e:
            erro_str = traceback.format_exc()
            logging.error(f"Erro grave de validação:\n{erro_str}")
            messagebox.showerror("Erro Crítico no Sistema", f"Ocorreu um erro inesperado.\nVerifique o arquivo 'erros_sistema.log'.\n\nDetalhes:\n{e}")
            self.status_label.configure(text="Erro crítico de sistema.", text_color="red")
            
        finally:
            self.btn_validar.configure(state="normal")

def main() -> None:
    app = ValidadorApp()
    app.mainloop()

if __name__ == "__main__":
    main()
