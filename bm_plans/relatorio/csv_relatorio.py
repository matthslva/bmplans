"""Geração de relatório de inconsistências fiscais em CSV seguro."""

from __future__ import annotations

import csv
import io
from pathlib import Path

from bm_plans.validacao.motor import ResultadoValidacao

_PREFIXOS_FORMULA = ("=", "+", "-", "@", "\t", "\r")

COLUNAS_RELATORIO: tuple[str, ...] = (
    "linha",
    "codigo_produto",
    "nome_produto",
    "coluna",
    "valor_encontrado",
    "id_regra",
    "gravidade",
    "mensagem",
    "correcao_sugerida",
    "versao_regras",
    "data_referencia",
)

COLUNAS_RELATORIO_INCONSISTENCIAS: tuple[str, ...] = (
    "ID",
    "CÓDIGO",
    "PRODUTO",
    "INCONSISTÊNCIA LOCALIZADA",
)


def neutralizar_formula_csv(valor: str) -> str:
    """Neutraliza potencial injeção de fórmula em células exportadas para CSV."""
    if valor and valor[0] in _PREFIXOS_FORMULA:
        return f"'{valor}"
    return valor


def gerar_texto_relatorio_csv(resultado: ResultadoValidacao) -> str:
    """Gera o conteúdo CSV do relatório de validação em memória (separador ';')."""
    buffer = io.StringIO(newline="")
    writer = csv.writer(buffer, delimiter=";", lineterminator="\n")
    writer.writerow(COLUNAS_RELATORIO)

    data_iso = resultado.data_referencia.isoformat()
    versao = resultado.versao_regras

    for erro in resultado.erros:
        writer.writerow(
            [
                erro.linha,
                neutralizar_formula_csv(erro.codigo_produto),
                neutralizar_formula_csv(erro.nome_produto),
                neutralizar_formula_csv(erro.coluna),
                neutralizar_formula_csv(erro.valor_encontrado),
                neutralizar_formula_csv(erro.id_regra),
                erro.gravidade.value,
                neutralizar_formula_csv(erro.mensagem),
                neutralizar_formula_csv(erro.correcao_sugerida),
                neutralizar_formula_csv(versao),
                data_iso,
            ]
        )

    return buffer.getvalue()


def exportar_relatorio_csv(
    resultado: ResultadoValidacao,
    caminho_saida: str | Path,
) -> Path:
    """Grava o relatório de inconsistências em arquivo .csv (UTF-8 com BOM)."""
    destino = Path(caminho_saida)
    destino.parent.mkdir(parents=True, exist_ok=True)
    conteudo = gerar_texto_relatorio_csv(resultado)
    destino.write_text(conteudo, encoding="utf-8-sig", newline="")
    return destino


def gerar_texto_relatorio_inconsistencias_csv(resultado: ResultadoValidacao) -> str:
    """Gera CSV simplificado de inconsistências (ID;CÓDIGO;PRODUTO;INCONSISTÊNCIA LOCALIZADA)."""
    buffer = io.StringIO(newline="")
    writer = csv.writer(buffer, delimiter=";", lineterminator="\n")
    writer.writerow(COLUNAS_RELATORIO_INCONSISTENCIAS)

    for erro in resultado.erros:
        id_valor = erro.id_registro or str(erro.linha)
        detalhe_valor = f" (valor: '{erro.valor_encontrado}')" if erro.valor_encontrado else ""
        inconsistencia = (
            f"[{erro.id_regra} | {erro.gravidade.value} | {erro.coluna}] "
            f"{erro.mensagem}{detalhe_valor}"
        )
        writer.writerow(
            [
                neutralizar_formula_csv(id_valor),
                neutralizar_formula_csv(erro.codigo_produto),
                neutralizar_formula_csv(erro.nome_produto),
                neutralizar_formula_csv(inconsistencia),
            ]
        )

    return buffer.getvalue()


def exportar_relatorio_inconsistencias_csv(
    resultado: ResultadoValidacao,
    caminho_saida: str | Path,
) -> Path:
    """Exporta o relatório de inconsistências (ID, CÓDIGO, PRODUTO, INCONSISTÊNCIA LOCALIZADA)."""
    destino = Path(caminho_saida)
    destino.parent.mkdir(parents=True, exist_ok=True)
    conteudo = gerar_texto_relatorio_inconsistencias_csv(resultado)
    destino.write_text(conteudo, encoding="utf-8-sig", newline="")
    return destino


def gerar_texto_relatorio_ncm_invalidos_csv(resultado: ResultadoValidacao) -> str:
    """Gera CSV (ID;CÓDIGO;PRODUTO;INCONSISTÊNCIA LOCALIZADA) filtrado apenas para NCMs inválidos/expirados."""
    buffer = io.StringIO(newline="")
    writer = csv.writer(buffer, delimiter=";", lineterminator="\n")
    writer.writerow(COLUNAS_RELATORIO_INCONSISTENCIAS)

    for erro in resultado.erros:
        if erro.coluna != "CODIGONCM":
            continue
        id_valor = erro.id_registro or str(erro.linha)
        detalhe_valor = f" (valor: '{erro.valor_encontrado}')" if erro.valor_encontrado else ""
        inconsistencia = (
            f"[{erro.id_regra} | {erro.gravidade.value} | {erro.coluna}] "
            f"{erro.mensagem}{detalhe_valor}"
        )
        writer.writerow(
            [
                neutralizar_formula_csv(id_valor),
                neutralizar_formula_csv(erro.codigo_produto),
                neutralizar_formula_csv(erro.nome_produto),
                neutralizar_formula_csv(inconsistencia),
            ]
        )

    return buffer.getvalue()


def exportar_relatorio_ncm_invalidos_csv(
    resultado: ResultadoValidacao,
    caminho_saida: str | Path,
) -> Path:
    """Exporta CSV filtrado apenas com inconsistências de NCM (inválido/expirado)."""
    destino = Path(caminho_saida)
    destino.parent.mkdir(parents=True, exist_ok=True)
    conteudo = gerar_texto_relatorio_ncm_invalidos_csv(resultado)
    destino.write_text(conteudo, encoding="utf-8-sig", newline="")
    return destino
