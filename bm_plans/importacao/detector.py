"""Detecção automática de layout CSV (BMWEB vs DATACASH) e validação de colunas."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from bm_plans.erros import LayoutInvalidoError
from bm_plans.modelos import LayoutOrigem

COLUNAS_BMWEB: tuple[str, ...] = (
    "ID",
    "CODIGO",
    "NOME",
    "CODIGONCM",
    "CEST",
    "ORIGEM",
    "CST",
    "CSOSN",
    "ICMSVENDA",
    "CSTPISENTRADA",
    "CSTPISSAIDA",
    "CSTCOFINSENTRADA",
    "CSTCOFINSSAIDA",
    "CFOPEI",
    "CFOPEE",
    "CFOPSI",
    "CFOPSE",
    "GRUPO",
    "FAMILIA",
    "SECAO",
    "PISCREDITO",
    "COFINSCREDITO",
    "PISDEBITO",
    "COFINSDEBITO",
    "CCLASSTRIB",
)

COLUNAS_DATACASH: tuple[str, ...] = (
    "ID",
    "CODIGO",
    "NOME",
    "CODIGONCM",
    "CST",
    "CSOSN",
    "ALIQECF",
    "CSTPISENTRADA",
    "CSTPISSAIDA",
    "CSTCOFINSENTRADA",
    "CSTCOFINSSAIDA",
    "PISCREDITO",
    "COFINSCREDITO",
    "PISDEBITO",
    "COFINSDEBITO",
    "CFOPEI",
    "CFOPEE",
    "CFOPSI",
    "CFOPSE",
    "NATRECEITAPISCOFINS",
    "GRUPO",
    "CEST",
    "CCLASSTRIB",
)

_COLUNAS_EXCLUSIVAS_BMWEB: frozenset[str] = frozenset(
    {"ICMSVENDA", "ORIGEM", "FAMILIA", "SECAO"}
)
_COLUNAS_EXCLUSIVAS_DATACASH: frozenset[str] = frozenset(
    {"ALIQECF", "NATRECEITAPISCOFINS"}
)
_COLUNAS_BASE_FISCAIS: frozenset[str] = frozenset(
    {"CODIGO", "CODIGONCM", "CST", "CSOSN"}
)

COLUNAS_POR_LAYOUT: dict[LayoutOrigem, tuple[str, ...]] = {
    LayoutOrigem.BMWEB: COLUNAS_BMWEB,
    LayoutOrigem.DATACASH: COLUNAS_DATACASH,
}


@dataclass(frozen=True)
class DeteccaoLayout:
    """Resultado da análise de cabeçalho e detecção de layout."""

    layout: LayoutOrigem
    cabecalho_normalizado: tuple[str, ...]
    colunas_ausentes: tuple[str, ...]
    colunas_desconhecidas: tuple[str, ...]


def limpar_cabecalho(cabecalho_bruto: Sequence[str]) -> tuple[str, ...]:
    """Normaliza nomes de colunas (strip + uppercase) e remove colunas vazias à direita."""
    normalizado = [col.strip().upper() for col in cabecalho_bruto]
    while normalizado and normalizado[-1] == "":
        normalizado.pop()
    return tuple(normalizado)


def detectar_layout(cabecalho_bruto: Sequence[str]) -> DeteccaoLayout:
    """Detecta automaticamente se o cabeçalho pertence ao layout BMWEB ou DATACASH."""
    cabecalho = limpar_cabecalho(cabecalho_bruto)
    if not cabecalho:
        raise LayoutInvalidoError(
            "Cabeçalho vazio: o arquivo CSV não possui colunas identificáveis."
        )

    if len(cabecalho) == 1:
        raise LayoutInvalidoError(
            "Apenas uma coluna encontrada no cabeçalho. "
            "Verifique se o separador do arquivo é ponto e vírgula (';').",
            cabecalho_encontrado=cabecalho,
        )

    vistas: set[str] = set()
    duplicadas: list[str] = []
    for col in cabecalho:
        if col == "":
            continue
        if col in vistas and col not in duplicadas:
            duplicadas.append(col)
        vistas.add(col)

    if duplicadas:
        raise LayoutInvalidoError(
            f"Cabeçalho inválido: colunas duplicadas encontradas ({', '.join(duplicadas)}).",
            cabecalho_encontrado=cabecalho,
        )

    colunas_set = frozenset(col for col in cabecalho if col)
    sinais_bmweb = colunas_set & _COLUNAS_EXCLUSIVAS_BMWEB
    sinais_datacash = colunas_set & _COLUNAS_EXCLUSIVAS_DATACASH

    if sinais_bmweb and sinais_datacash:
        raise LayoutInvalidoError(
            "Layout ambíguo: o cabeçalho mistura colunas exclusivas de BMWEB "
            f"({', '.join(sorted(sinais_bmweb))}) e DATACASH "
            f"({', '.join(sorted(sinais_datacash))}).",
            cabecalho_encontrado=cabecalho,
        )

    if not sinais_bmweb and not sinais_datacash:
        raise LayoutInvalidoError(
            "Layout não reconhecido: o cabeçalho não possui colunas características "
            "de BMWEB (ex.: ICMSVENDA, ORIGEM) nem de DATACASH (ex.: ALIQECF, NATRECEITAPISCOFINS).",
            cabecalho_encontrado=cabecalho,
        )

    if len(colunas_set & _COLUNAS_BASE_FISCAIS) < 2:
        raise LayoutInvalidoError(
            "Layout inválido: faltam colunas fiscais básicas esperadas "
            "(ex.: CODIGO, CODIGONCM, CST, CSOSN).",
            cabecalho_encontrado=cabecalho,
        )

    if sinais_bmweb:
        layout = LayoutOrigem.BMWEB
    else:
        layout = LayoutOrigem.DATACASH

    esperadas = COLUNAS_POR_LAYOUT[layout]
    esperadas_set = frozenset(esperadas)

    colunas_ausentes = tuple(col for col in esperadas if col not in colunas_set)
    colunas_desconhecidas = tuple(
        col for col in cabecalho if col and col not in esperadas_set
    )

    return DeteccaoLayout(
        layout=layout,
        cabecalho_normalizado=cabecalho,
        colunas_ausentes=colunas_ausentes,
        colunas_desconhecidas=colunas_desconhecidas,
    )
