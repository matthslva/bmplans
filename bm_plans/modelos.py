"""Modelos de dados canônicos e estruturas de passagem entre camadas."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from enum import Enum


class LayoutOrigem(str, Enum):
    """Layouts de planilha suportados pelo sistema."""

    BMWEB = "BMWEB"
    DATACASH = "DATACASH"


@dataclass(frozen=True)
class LinhaBruta:
    """Representa uma linha lida do CSV antes da normalização."""

    numero_linha: int
    valores: dict[str, str]


@dataclass(frozen=True)
class ResultadoImportacao:
    """Saída da camada de importação."""

    caminho_arquivo: str
    layout: LayoutOrigem
    codificacao: str
    delimitador: str
    cabecalho: tuple[str, ...]
    colunas_ausentes: tuple[str, ...]
    colunas_desconhecidas: tuple[str, ...]
    linhas: tuple[LinhaBruta, ...]


@dataclass(frozen=True)
class ErroNormalizacao:
    """Problema encontrado ao normalizar um campo específico de uma linha."""

    linha: int
    coluna: str
    valor_encontrado: str
    mensagem: str


@dataclass(frozen=True)
class RegistroFiscalCanonico:
    """Schema canônico único gerado a partir de BMWEB ou DATACASH."""

    linha: int
    layout: LayoutOrigem
    id_registro: str | None
    codigo: str | None
    nome: str | None
    ncm: str | None
    cest: str | None
    origem: str | None
    cst_icms: str | None
    csosn: str | None
    aliquota_icms: Decimal | None
    icms_situacao_ecf: str | None
    cst_pis_entrada: str | None
    cst_pis_saida: str | None
    cst_cofins_entrada: str | None
    cst_cofins_saida: str | None
    aliquota_pis_credito: Decimal | None
    aliquota_cofins_credito: Decimal | None
    aliquota_pis_debito: Decimal | None
    aliquota_cofins_debito: Decimal | None
    cfop_entrada_interna: str | None
    cfop_entrada_externa: str | None
    cfop_saida_interna: str | None
    cfop_saida_externa: str | None
    cclasstrib: str | None
    nat_receita_pis_cofins: str | None
    grupo: str | None
    familia: str | None
    secao: str | None
    erros_normalizacao: tuple[ErroNormalizacao, ...] = ()


@dataclass(frozen=True)
class ResultadoNormalizacao:
    """Saída da camada de normalização."""

    layout: LayoutOrigem
    colunas_ausentes: tuple[str, ...]
    colunas_desconhecidas: tuple[str, ...]
    registros: tuple[RegistroFiscalCanonico, ...]
    erros: tuple[ErroNormalizacao, ...]
