from pathlib import Path
from typing import List, Tuple
import csv

def gerar_relatorio_erros_csv(erros: List[Tuple[int, str, str]], output_path: Path) -> None:
    """
    Gera um relatório em arquivo CSV com os erros encontrados.
    
    Args:
        erros: Lista de tuplas (linha, campo, mensagem_erro).
        output_path: Caminho para salvar o relatório.
    """
    with open(output_path, mode='w', encoding='utf-8', newline='') as f:
        writer = csv.writer(f, delimiter=';')
        writer.writerow(["Linha", "Campo", "Mensagem"])
        for linha, campo, motivo in erros:
            writer.writerow([linha, campo, motivo])
