from typing import List, Dict, Any, Tuple, Callable, Optional

def comparar_estrutura(colunas_originais: List[str], colunas_ajustadas: List[str]) -> Tuple[bool, str]:
    """
    Verifica se a estrutura (ordem e nome das colunas) foi modificada
    no arquivo ajustado em relação ao original.
    """
    if len(colunas_originais) != len(colunas_ajustadas):
        return False, f"Quantidade de colunas diferente. Original possui {len(colunas_originais)}, e o ajustado possui {len(colunas_ajustadas)}."
    
    for i, (col_orig, col_aju) in enumerate(zip(colunas_originais, colunas_ajustadas)):
        if col_orig.strip().lower() != col_aju.strip().lower():
            return False, f"Modificação na coluna {i+1}.\nEsperado: '{col_orig}'\nEncontrado: '{col_aju}'"
            
    return True, ""

def validar_dados(
    dados_originais: List[Dict[str, Any]], 
    dados_ajustados: List[Dict[str, Any]],
    crt_selecionado: str,
    callback_progresso: Optional[Callable[[int, int], None]] = None
) -> List[Tuple[int, str]]:
    """
    Aplica as regras fiscais sobre os dados lidos, baseadas no Regime Tributário.
    
    Args:
        dados_originais: Dados da planilha base.
        dados_ajustados: Dados da planilha a ser validada.
        crt_selecionado: Regime Tributário escolhido na interface.
        callback_progresso: Função opcional para reportar progresso (atual, total).
        
    Returns:
        Lista de tuplas no formato (numero_da_linha, mensagem_de_erro).
    """
    erros: List[Tuple[int, str]] = []
    total = len(dados_ajustados)
    
    # Exemplo simulando uma validação linha a linha
    for i, linha in enumerate(dados_ajustados, start=1):
        # TODO: Implementar as regras de negócio
        pass
        
        # Reporta o progresso a cada X iterações ou no final (evita travar a UI atualizando sempre)
        if callback_progresso and (i % max(1, total // 100) == 0 or i == total):
            callback_progresso(i, total)
            
    return erros
