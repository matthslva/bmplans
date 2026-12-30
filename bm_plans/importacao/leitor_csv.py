"""Leitura segura de arquivos CSV (UTF-8 / Latin-1) sem alterar o arquivo original."""

from __future__ import annotations

import csv
import io
from pathlib import Path

from bm_plans.erros import ArquivoInvalidoError
from bm_plans.importacao.detector import detectar_layout
from bm_plans.modelos import LinhaBruta, ResultadoImportacao

TAMANHO_MAXIMO_PADRAO_BYTES = 50 * 1024 * 1024  # 50 MB
EXTENSOES_PERMITIDAS = frozenset({".csv"})
DELIMITADOR_PADRAO = ";"
CODIFICACOES_TENTATIVA = ("utf-8-sig", "utf-8", "latin-1")


def _decodificar_bytes(conteudo: bytes) -> tuple[str, str]:
    """Tenta decodificar o conteúdo em UTF-8 (com/sem BOM) e fallback para Latin-1."""
    for codificacao in CODIFICACOES_TENTATIVA:
        try:
            return conteudo.decode(codificacao), codificacao
        except UnicodeDecodeError:
            continue
    raise ArquivoInvalidoError(
        "Não foi possível decodificar o arquivo usando UTF-8 ou Latin-1."
    )


def importar_csv(
    caminho: str | Path,
    *,
    tamanho_maximo_bytes: int = TAMANHO_MAXIMO_PADRAO_BYTES,
    delimitador: str = DELIMITADOR_PADRAO,
) -> ResultadoImportacao:
    """Importa um arquivo CSV de classificação fiscal e detecta seu layout automaticamente."""
    arquivo = Path(caminho)

    if not arquivo.exists():
        raise ArquivoInvalidoError(f"Arquivo não encontrado: {arquivo}")
    if not arquivo.is_file():
        raise ArquivoInvalidoError(f"O caminho informado não é um arquivo: {arquivo}")

    extensao = arquivo.suffix.lower()
    if extensao not in EXTENSOES_PERMITIDAS:
        raise ArquivoInvalidoError(
            f"Extensão não suportada ('{extensao or 'sem extensão'}'). "
            "Apenas arquivos .csv são aceitos."
        )

    tamanho = arquivo.stat().st_size
    if tamanho == 0:
        raise ArquivoInvalidoError("O arquivo CSV está vazio.")
    if tamanho > tamanho_maximo_bytes:
        raise ArquivoInvalidoError(
            f"O arquivo excede o limite permitido de {tamanho_maximo_bytes} bytes "
            f"(tamanho atual: {tamanho} bytes)."
        )

    conteudo_bytes = arquivo.read_bytes()
    texto, codificacao = _decodificar_bytes(conteudo_bytes)

    return importar_texto_csv(
        texto,
        caminho_arquivo=str(arquivo),
        codificacao=codificacao,
        delimitador=delimitador,
    )


def importar_texto_csv(
    texto: str,
    *,
    caminho_arquivo: str = "<memoria>",
    codificacao: str = "utf-8",
    delimitador: str = DELIMITADOR_PADRAO,
) -> ResultadoImportacao:
    """Importa conteúdo CSV já decodificado em texto (útil para testes e pipes)."""
    if not texto.strip():
        raise ArquivoInvalidoError("O conteúdo CSV está vazio.")

    stream = io.StringIO(texto, newline="")
    reader = csv.reader(stream, delimiter=delimitador)

    try:
        cabecalho_bruto = next(reader)
    except StopIteration as exc:
        raise ArquivoInvalidoError("O arquivo CSV não contém cabeçalho.") from exc

    deteccao = detectar_layout(cabecalho_bruto)
    cabecalho = deteccao.cabecalho_normalizado
    num_colunas = len(cabecalho)

    linhas: list[LinhaBruta] = []
    for row in reader:
        numero_linha = reader.line_num
        if not any(celula.strip() for celula in row):
            continue

        valores: dict[str, str] = {}
        for idx in range(num_colunas):
            nome_col = cabecalho[idx]
            if not nome_col:
                continue
            valores[nome_col] = row[idx] if idx < len(row) else ""

        linhas.append(LinhaBruta(numero_linha=numero_linha, valores=valores))

    return ResultadoImportacao(
        caminho_arquivo=caminho_arquivo,
        layout=deteccao.layout,
        codificacao=codificacao,
        delimitador=delimitador,
        cabecalho=cabecalho,
        colunas_ausentes=deteccao.colunas_ausentes,
        colunas_desconhecidas=deteccao.colunas_desconhecidas,
        linhas=tuple(linhas),
    )
