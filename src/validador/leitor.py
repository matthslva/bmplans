import csv
from pathlib import Path
from typing import List, Dict, Any, Tuple

def detectar_delimitador(filepath: Path, encoding: str) -> str:
    """Tenta detectar o delimitador do CSV lendo a primeira linha."""
    with open(filepath, 'r', encoding=encoding) as f:
        linha = f.readline()
        if ';' in linha:
            return ';'
        elif '\t' in linha:
            return '\t'
        elif '|' in linha:
            return '|'
        return ',' # Padrão vírgula

def ler_csv(filepath: Path) -> Tuple[List[str], List[Dict[str, Any]]]:
    """
    Lê um arquivo CSV de um sistema legado, tentando adivinhar encoding e delimitador.
    Retorna uma tupla contendo a lista de colunas e os dados lidos.
    """
    # Ordem de tentativa: UTF-8 primeiro, depois encodings legados comuns no Brasil
    encodings_tentativas = ['utf-8', 'cp1252', 'latin1', 'iso-8859-1']
    dados: List[Dict[str, Any]] = []
    colunas_encontradas: List[str] = []
    
    for enc in encodings_tentativas:
        try:
            delimitador = detectar_delimitador(filepath, enc)
            
            with open(filepath, mode='r', encoding=enc) as f:
                leitor = csv.DictReader(f, delimiter=delimitador)
                
                # Salva as colunas exatamente como vieram
                colunas = leitor.fieldnames
                colunas_encontradas = list(colunas) if colunas else []
                
                for linha in leitor:
                    # Limpa espaços em branco extras nas chaves e valores
                    linha_limpa: Dict[str, Any] = {}
                    for k, v in linha.items():
                        chave = k.strip() if k else 'coluna_desconhecida'
                        valor = v.strip() if isinstance(v, str) else v
                        linha_limpa[chave] = valor
                    dados.append(linha_limpa)
            return colunas_encontradas, dados # Retorna ao conseguir ler sem erros de decode
        except UnicodeDecodeError:
            continue # Tenta o próximo encoding
        except Exception as e:
            raise RuntimeError(f"Erro ao ler o CSV com encoding {enc}: {e}")
            
    raise ValueError(f"Falha ao decodificar o arquivo {filepath}. Encodings tentados: {encodings_tentativas}")
