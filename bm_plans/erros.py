"""Exceções de domínio do projeto BM Plans."""

from __future__ import annotations


class BMPlansError(Exception):
    """Exceção base do BM Plans."""


class ArquivoInvalidoError(BMPlansError):
    """Erro ao validar tipo, existência, tamanho ou leitura do arquivo de entrada."""


class LayoutInvalidoError(BMPlansError):
    """Erro quando o layout CSV não corresponde a BMWEB nem DATACASH ou é ambíguo."""

    def __init__(
        self,
        mensagem: str,
        *,
        cabecalho_encontrado: tuple[str, ...] = (),
    ) -> None:
        super().__init__(mensagem)
        self.cabecalho_encontrado = cabecalho_encontrado
