from pathlib import Path
from typing import List, Tuple

def gerar_relatorio_erros(erros: List[Tuple[int, str]], output_path: Path) -> None:
    """
    Gera um relatório em arquivo texto com os erros encontrados.
    
    Args:
        erros: Lista de tuplas (linha, mensagem_erro).
        output_path: Caminho para salvar o relatório.
    """
    with open(output_path, mode='w', encoding='utf-8') as f:
        f.write("RELATÓRIO DE ERROS DE VALIDAÇÃO FISCAL\n")
        f.write("=" * 40 + "\n\n")
        
        if not erros:
            f.write("Nenhum erro encontrado.\n")
            return
            
        f.write(f"Total de erros encontrados: {len(erros)}\n\n")
        
        for linha, motivo in erros:
            f.write(f"Linha {linha}: {motivo}\n")
