import json
from pathlib import Path
from typing import List, Dict, Any, Tuple, Callable, Optional

def comparar_estrutura(colunas_originais: List[str], colunas_ajustadas: List[str]) -> Tuple[bool, str]:
    if len(colunas_originais) != len(colunas_ajustadas):
        return False, f"Quantidade de colunas diferente. Original possui {len(colunas_originais)}, e o ajustado possui {len(colunas_ajustadas)}."
    for i, (col_orig, col_aju) in enumerate(zip(colunas_originais, colunas_ajustadas)):
        if col_orig.strip().lower() != col_aju.strip().lower():
            return False, f"Modificação na coluna {i+1}.\nEsperado: '{col_orig}'\nEncontrado: '{col_aju}'"
    return True, ""

def carregar_cclasstrib() -> List[str]:
    caminho_json = Path(__file__).resolve().parent.parent.parent / 'classificacao_tributaria.json'
    try:
        with open(caminho_json, 'r', encoding='utf-8') as f:
            dados = json.load(f)
            return [str(item.get("Código da Classificação Tributária", "")).zfill(6) for item in dados]
    except Exception as e:
        print(f"Erro ao carregar CClassTrib: {e}")
        return []

CCLASS_VALIDOS = carregar_cclasstrib()

CSOSN_VALIDOS = ['101', '102', '103', '201', '202', '203', '300', '400', '500', '900']

ORIGEM_VALIDOS = ['0', '1', '2', '3', '4', '5', '6', '7', '8']

CST_PIS_COFINS_VALIDOS = [
    '01', '02', '03', '04', '05', '06', '07', '08', '09', '49',
    '50', '51', '52', '53', '54', '55', '56',
    '60', '61', '62', '63', '64', '65', '66', '67',
    '70', '71', '72', '73', '74', '75', '98', '99',
    '1', '2', '3', '4', '5', '6', '7', '8', '9' # Sem zero à esquerda
]

def formatar_campo(linha: Dict[str, Any], campo: str) -> str:
    for k, v in linha.items():
        if k.strip().upper() == campo.upper():
            return str(v).strip() if v is not None else ""
    return ""

def set_campo(linha: Dict[str, Any], campo: str, valor: str):
    for k in linha.keys():
        if k.strip().upper() == campo.upper():
            linha[k] = valor
            return

def validar_dados(
    dados_originais: List[Dict[str, Any]], 
    dados_ajustados: List[Dict[str, Any]],
    crt_selecionado: str,
    callback_progresso: Optional[Callable[[int, int], None]] = None
) -> Dict[str, Any]:
    
    erros = []
    avisos = []
    modificacoes = []
    total = len(dados_ajustados)
    
    is_crt1 = "CRT 1" in crt_selecionado
    is_crt3 = "CRT 3" in crt_selecionado

    tem_cclasstrib_preenchido = any(formatar_campo(linha, "CCLASSTRIB") for linha in dados_ajustados)

    for i, linha in enumerate(dados_ajustados, start=1):
        codigo = formatar_campo(linha, "CODIGO")
        nome = formatar_campo(linha, "NOME")
        ncm = formatar_campo(linha, "CODIGONCM")
        cest = formatar_campo(linha, "CEST")
        origem = formatar_campo(linha, "ORIGEM")
        cst = formatar_campo(linha, "CST")
        csosn = formatar_campo(linha, "CSOSN")
        icmsvenda = formatar_campo(linha, "ICMSVENDA")
        
        cst_pis_ent = formatar_campo(linha, "CSTPISENTRADA")
        cst_pis_sai = formatar_campo(linha, "CSTPISSAIDA")
        cst_cofins_ent = formatar_campo(linha, "CSTCOFINSENTRADA")
        cst_cofins_sai = formatar_campo(linha, "CSTCOFINSSAIDA")
        
        cfopei = formatar_campo(linha, "CFOPEI")
        cfopee = formatar_campo(linha, "CFOPEE")
        cfopsi = formatar_campo(linha, "CFOPSI")
        cfopse = formatar_campo(linha, "CFOPSE")
        
        cclasstrib = formatar_campo(linha, "CCLASSTRIB")

        # Validações gerais de tamanho e obrigatoriedade
        if len(codigo) > 14:
            erros.append((i, "CODIGO", f"Tamanho excedido ({len(codigo)}). Máximo 14 caracteres."))
        
        if not ncm:
            erros.append((i, "CODIGONCM", "Obrigatório não preenchido."))
        elif len(ncm) > 8:
            erros.append((i, "CODIGONCM", f"Tamanho excedido ({len(ncm)}). Máximo 8 caracteres."))
            
        if len(cest) > 7:
            erros.append((i, "CEST", f"Tamanho excedido ({len(cest)}). Máximo 7 caracteres."))
            
        if not origem:
            erros.append((i, "ORIGEM", "Obrigatório não preenchido."))
        elif len(origem) > 1:
            erros.append((i, "ORIGEM", f"Tamanho excedido ({len(origem)}). Máximo 1 caractere."))
        elif origem not in ORIGEM_VALIDOS:
            erros.append((i, "ORIGEM", f"Valor inválido ({origem})."))

        if is_crt3 and not cst:
            erros.append((i, "CST", "Obrigatório para CRT 3."))
        if len(cst) > 2:
            erros.append((i, "CST", f"Tamanho excedido ({len(cst)}). Máximo 2 caracteres."))
            
        if is_crt1 and not csosn:
            erros.append((i, "CSOSN", "Obrigatório para CRT 1."))
        if len(csosn) > 3:
            erros.append((i, "CSOSN", f"Tamanho excedido ({len(csosn)}). Máximo 3 caracteres."))
            
        for c_field, val in [("CSTPISENTRADA", cst_pis_ent), ("CSTPISSAIDA", cst_pis_sai), ("CSTCOFINSENTRADA", cst_cofins_ent), ("CSTCOFINSSAIDA", cst_cofins_sai)]:
            if len(val) > 2:
                erros.append((i, c_field, f"Tamanho excedido ({len(val)}). Máximo 2 caracteres."))
            elif val and val not in CST_PIS_COFINS_VALIDOS:
                 erros.append((i, c_field, f"Código inválido ({val})."))
                 
        for cfop_field, val in [("CFOPEI", cfopei), ("CFOPEE", cfopee), ("CFOPSI", cfopsi), ("CFOPSE", cfopse)]:
            if len(val) > 4:
                erros.append((i, cfop_field, f"Tamanho excedido ({len(val)}). Máximo 4 caracteres."))
                
        # Substituir , por .
        for campo_dec in ["PISCREDITO", "COFINSCREDITO", "PISDEBITO", "COFINSDEBITO"]:
            valor_dec = formatar_campo(linha, campo_dec)
            if valor_dec and "," in valor_dec:
                novo_valor = valor_dec.replace(",", ".")
                set_campo(linha, campo_dec, novo_valor)
                modificacoes.append((i, campo_dec, f"Vírgula substituída por ponto: {novo_valor}"))

        # CClasstrib
        if tem_cclasstrib_preenchido:
            if not cclasstrib:
                erros.append((i, "CCLASSTRIB", "Campo ausente, mas outros produtos possuem. Deve estar presente em todos se utilizado."))
            else:
                cclasstrib_padrao = cclasstrib.zfill(6)
                if cclasstrib != cclasstrib_padrao:
                    set_campo(linha, "CCLASSTRIB", cclasstrib_padrao)
                    modificacoes.append((i, "CCLASSTRIB", f"Preenchido com zeros à esquerda: {cclasstrib_padrao}"))
                
                if CCLASS_VALIDOS and cclasstrib_padrao not in CCLASS_VALIDOS:
                    erros.append((i, "CCLASSTRIB", f"Código '{cclasstrib_padrao}' inválido ou não encontrado na base legal."))
        
        # Regras Fiscais Específicas
        if is_crt1:
            if csosn and csosn not in CSOSN_VALIDOS:
                erros.append((i, "CSOSN", f"Valor inválido para o regime ({csosn})."))
            
            # Compatibilidade CSOSN e CST
            csosn_st = csosn in ['201', '202', '203', '500']
            cst_padrao = cst.zfill(2) if cst else ""
            cst_st = cst_padrao in ['10', '30', '60', '70']
            
            if csosn and cst_padrao:
                if csosn_st != cst_st:
                    avisos.append((i, "CSOSN/CST", f"CSOSN ({csosn}) divergente do CST ({cst_padrao})."))
            
            # Zerar PIS/COFINS e ICMSVENDA
            if cst_pis_ent or cst_pis_sai or cst_cofins_ent or cst_cofins_sai:
                set_campo(linha, "CSTPISENTRADA", "")
                set_campo(linha, "CSTPISSAIDA", "")
                set_campo(linha, "CSTCOFINSENTRADA", "")
                set_campo(linha, "CSTCOFINSSAIDA", "")
                modificacoes.append((i, "PIS/COFINS", "Campos de PIS e COFINS foram zerados (não necessários para CRT 1)."))
                
            if icmsvenda:
                set_campo(linha, "ICMSVENDA", "")
                modificacoes.append((i, "ICMSVENDA", "Campo ICMSVENDA zerado (não necessário para CRT 1)."))

        if callback_progresso and (i % max(1, total // 100) == 0 or i == total):
            callback_progresso(i, total)
            
    return {
        "qtd_validada": total,
        "erros": erros,
        "avisos": avisos,
        "modificacoes": modificacoes
    }
