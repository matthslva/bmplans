"""Camada de validação fiscal determinística (R-001 a R-006)."""

from bm_plans.validacao.catalogo import (
    CRT,
    CatalogoError,
    CatalogoRegras,
    MatrizCFOPGrupo,
    MatrizCFOPR006,
    RegimeNormalTipo,
    RegraMetadata,
    carregar_catalogo,
)
from bm_plans.validacao.motor import ResultadoValidacao, validar_registros
from bm_plans.validacao.regras import (
    CATEGORIA_POR_REGRA,
    CategoriaApontamento,
    ErroValidacao,
    Gravidade,
    categoria_da_regra,
    eh_cfop_operacao_especifica,
    obter_grupo_r006,
    validar_r001_ncm_cest,
    validar_r002_origem_cst_csosn,
    validar_r003_cfop,
    validar_r004_pis_cofins,
    validar_r005_cclasstrib,
    validar_r006_matriz_cfop,
)

__all__ = [
    "CATEGORIA_POR_REGRA",
    "CRT",
    "CatalogoError",
    "CatalogoRegras",
    "CategoriaApontamento",
    "ErroValidacao",
    "Gravidade",
    "MatrizCFOPGrupo",
    "MatrizCFOPR006",
    "RegimeNormalTipo",
    "RegraMetadata",
    "ResultadoValidacao",
    "carregar_catalogo",
    "categoria_da_regra",
    "eh_cfop_operacao_especifica",
    "obter_grupo_r006",
    "validar_r001_ncm_cest",
    "validar_r002_origem_cst_csosn",
    "validar_r003_cfop",
    "validar_r004_pis_cofins",
    "validar_r005_cclasstrib",
    "validar_r006_matriz_cfop",
    "validar_registros",
]
