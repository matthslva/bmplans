"""BM Plans — Validador de planilhas de classificação fiscal brasileira."""

__version__ = "0.2.0"

from bm_plans.correcao import (
    AlteracaoLote,
    OpcoesCorrecaoLote,
    ResultadoComparacaoModelo,
    ResultadoCorrecaoLote,
    comparar_com_modelo,
    corrigir_em_lote,
    exportar_planilha_corrigida_csv,
    gerar_texto_planilha_corrigida_csv,
)
from bm_plans.erros import (
    ArquivoInvalidoError,
    BMPlansError,
    LayoutInvalidoError,
)
from bm_plans.importacao import importar_csv
from bm_plans.modelos import (
    ErroNormalizacao,
    LayoutOrigem,
    LinhaBruta,
    RegistroFiscalCanonico,
    ResultadoImportacao,
    ResultadoNormalizacao,
)
from bm_plans.normalizacao import normalizar_importacao
from bm_plans.relatorio import (
    COLUNAS_RELATORIO,
    COLUNAS_RELATORIO_INCONSISTENCIAS,
    exportar_relatorio_csv,
    exportar_relatorio_inconsistencias_csv,
    exportar_relatorio_ncm_invalidos_csv,
    gerar_texto_relatorio_csv,
    gerar_texto_relatorio_inconsistencias_csv,
    gerar_texto_relatorio_ncm_invalidos_csv,
    neutralizar_formula_csv,
)
from bm_plans.validacao import (
    CRT,
    CatalogoError,
    CatalogoRegras,
    CategoriaApontamento,
    ErroValidacao,
    Gravidade,
    RegimeNormalTipo,
    ResultadoValidacao,
    carregar_catalogo,
    categoria_da_regra,
    validar_registros,
)

__all__ = [
    "__version__",
    "COLUNAS_RELATORIO",
    "COLUNAS_RELATORIO_INCONSISTENCIAS",
    "CRT",
    "AlteracaoLote",
    "ArquivoInvalidoError",
    "BMPlansError",
    "CatalogoError",
    "CatalogoRegras",
    "CategoriaApontamento",
    "ErroNormalizacao",
    "ErroValidacao",
    "Gravidade",
    "LayoutInvalidoError",
    "LayoutOrigem",
    "LinhaBruta",
    "OpcoesCorrecaoLote",
    "RegimeNormalTipo",
    "RegistroFiscalCanonico",
    "ResultadoComparacaoModelo",
    "ResultadoCorrecaoLote",
    "ResultadoImportacao",
    "ResultadoNormalizacao",
    "ResultadoValidacao",
    "carregar_catalogo",
    "categoria_da_regra",
    "comparar_com_modelo",
    "corrigir_em_lote",
    "exportar_planilha_corrigida_csv",
    "exportar_relatorio_csv",
    "exportar_relatorio_inconsistencias_csv",
    "exportar_relatorio_ncm_invalidos_csv",
    "gerar_texto_planilha_corrigida_csv",
    "gerar_texto_relatorio_csv",
    "gerar_texto_relatorio_inconsistencias_csv",
    "gerar_texto_relatorio_ncm_invalidos_csv",
    "importar_csv",
    "neutralizar_formula_csv",
    "normalizar_importacao",
    "validar_registros",
]
