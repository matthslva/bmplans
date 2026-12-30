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
