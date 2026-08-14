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

import json
from pathlib import Path

# Carregar classificacao_tributaria.json
def carregar_cclasstrib() -> List[str]:
    caminho_json = Path(__file__).resolve().parent.parent.parent / 'classificacao_tributaria.json'
    try:
        with open(caminho_json, 'r', encoding='utf-8') as f:
            dados = json.load(f)
            # Filtra onde NFe ou NFCe é Sim (ou apenas pega todos os códigos)
            return [str(item.get("Código da Classificação Tributária")).zfill(6) for item in dados if item.get("NFCe", "Sim") == "Sim"]
    except Exception as e:
        print(f"Erro ao carregar CClassTrib: {e}")
        return []

CCLASS_VALIDOS = carregar_cclasstrib()

def comparar_estrutura(colunas_originais: List[str], colunas_ajustadas: List[str]) -> Tuple[bool, str]:
    if len(colunas_originais) != len(colunas_ajustadas):
        return False, f"Quantidade de colunas diferente. Original possui {len(colunas_originais)}, e o ajustado possui {len(colunas_ajustadas)}."
    for i, (col_orig, col_aju) in enumerate(zip(colunas_originais, colunas_ajustadas)):
        if col_orig.strip().lower() != col_aju.strip().lower():
            return False, f"Modificação na coluna {i+1}.\nEsperado: '{col_orig}'\nEncontrado: '{col_aju}'"
    return True, ""

def formatar_campo(linha: Dict[str, Any], campo: str) -> str:
    """Busca um campo no dicionário de forma case-insensitive e retorna como string."""
    for k, v in linha.items():
        if k.strip().lower() == campo.lower():
            return str(v).strip() if v is not None else ""
    return ""

def validar_dados(
    dados_originais: List[Dict[str, Any]], 
    dados_ajustados: List[Dict[str, Any]],
    crt_selecionado: str,
    callback_progresso: Optional[Callable[[int, int], None]] = None
) -> List[Tuple[int, str]]:
    
    erros: List[Tuple[int, str]] = []
    total = len(dados_ajustados)
    
    is_simples = "CRT 1" in crt_selecionado or "CRT 2" in crt_selecionado
    is_crt1 = "CRT 1" in crt_selecionado
    is_crt2 = "CRT 2" in crt_selecionado
    
    # Verifica se algum produto tem CClassTrib preenchido
    tem_cclasstrib_preenchido = any(formatar_campo(linha, "CClassTrib") for linha in dados_ajustados)
    
    for i, linha in enumerate(dados_ajustados, start=1):
        if is_simples:
            csosn = formatar_campo(linha, "CSOSN")
            cst = formatar_campo(linha, "CST")
            cfop = formatar_campo(linha, "CFOP")
            cclasstrib = formatar_campo(linha, "CClassTrib")
            icms_venda = formatar_campo(linha, "ICMS Venda") or formatar_campo(linha, "Alíquota ICMS") or "0"
            
            try:
                icms_venda_val = float(icms_venda.replace(',', '.'))
            except:
                icms_venda_val = 0.0

            # Validações de Tamanho
            if len(csosn) > 0 and len(csosn) != 3:
                erros.append((i, f"ERRO: Tamanho do código CSOSN inválido ({csosn}). Deve ter exatamente 3 caracteres."))
            
            if len(cst) > 0 and len(cst) > 2:
                erros.append((i, f"ERRO: Tamanho do código CST inválido ({cst}). Não deve ser maior que 2 caracteres."))
            
            # Padroniza tamanho (00, 40 etc)
            cst_padrao = cst.zfill(2) if len(cst) > 0 else ""
            
            # CSOSN vs CST (Compatibilidade ST / Não ST)
            csosn_st = csosn in ['201', '202', '203', '500']
            cst_st = cst_padrao in ['10', '30', '60', '70']
            
            if len(csosn) == 3 and len(cst) > 0:
                if csosn_st != cst_st:
                    erros.append((i, f"AVISO: CSOSN ({csosn}) incompatível com o CST ({cst_padrao})."))
            
            # CFOP
            if len(cfop) >= 4:
                # Simplificação: CFOPs de ST geralmente têm o segundo dígito 4 ou 6 (ex: 5405, 5656)
                cfop_st = cfop[1] in ['4', '6'] and cfop[0] in ['5', '6']
                
                # CSOSN vs CFOP
                if len(csosn) == 3 and csosn_st != cfop_st:
                    erros.append((i, f"ERRO: CSOSN ({csosn}) incompatível com CFOP ({cfop})."))
                
                # CST vs CFOP
                if len(cst) > 0 and cst_st != cfop_st:
                    erros.append((i, f"AVISO: CST ({cst_padrao}) incompatível com CFOP ({cfop})."))
                    
            # PIS / COFINS
            pis = formatar_campo(linha, "PIS")
            cofins = formatar_campo(linha, "COFINS")
            aliquota_pis = formatar_campo(linha, "Alíquota PIS")
            aliquota_cofins = formatar_campo(linha, "Alíquota COFINS")
            if (pis or cofins or aliquota_pis or aliquota_cofins) and is_simples:
                erros.append((i, f"AVISO: Empresa do Simples Nacional com campos PIS/COFINS preenchidos."))

            # CClassTrib
            if tem_cclasstrib_preenchido:
                if not cclasstrib:
                    erros.append((i, f"ERRO: CClassTrib ausente neste item, mas preenchido em outros. Deve ser preenchido para todos se utilizado."))
                else:
                    cclasstrib_padrao = cclasstrib.zfill(6)
                    if CCLASS_VALIDOS and cclasstrib_padrao not in CCLASS_VALIDOS:
                        erros.append((i, f"ERRO: CClassTrib '{cclasstrib}' inválido ou não permitido para NFC-e."))
            
            # ICMS
            if is_crt1 and icms_venda_val > 0:
                erros.append((i, f"AVISO: CRT 1 não destaca ICMS, mas Alíquota ICMS é maior que zero ({icms_venda_val})."))
                
            if is_crt2:
                # Verifica se há destaque (icms > 0) e se o CSOSN permite (ex: 900)
                # Esta regra é genérica conforme "validar se o CST/CSOSN fazem sentido no destaque"
                if icms_venda_val > 0 and csosn not in ['900'] and cst_padrao not in ['00', '20', '90']:
                    erros.append((i, f"AVISO: CRT 2 apresenta destaque de ICMS ({icms_venda_val}), mas CSOSN/CST ({csosn}/{cst}) pode não permitir destaque."))

        if callback_progresso and (i % max(1, total // 100) == 0 or i == total):
            callback_progresso(i, total)
            
    return erros
