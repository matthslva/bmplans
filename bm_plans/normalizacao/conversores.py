"""Conversores determinísticos para normalização de campos fiscais."""

from __future__ import annotations

import re
from decimal import Decimal, InvalidOperation

from bm_plans.modelos import LayoutOrigem

_RE_PONTUACAO_CODIGO = re.compile(r"[\.\-/\s]+")
_RE_PADRAO_DATA = re.compile(
    r"(\d{4}-\d{1,2}-\d{1,2}|\d{1,2}/\d{1,2}/\d{2,4}|\d{1,2}:\d{2})"
)
_RE_ICMS_DECIMAL = re.compile(r"^\d{1,3}([.,]\d{1,2})?$")
_SITUACOES_ECF_CONHECIDAS = frozenset({"FF", "II", "NN"})
_DUAS_CASAS = Decimal("0.01")
_ZERO = Decimal("0")
_CEM = Decimal("100")


def parece_data(valor: str | None) -> bool:
    """Detecta valores convertidos para data/hora pelo Excel (ex.: '2026-05-20 0:00:00')."""
    if not valor:
        return False
    return bool(_RE_PADRAO_DATA.search(valor.strip()))


def normalizar_texto(valor: str | None) -> str | None:
    """Remove espaços nas extremidades e retorna None se vazio."""
    if valor is None:
        return None
    limpo = valor.strip()
    return limpo if limpo else None


def normalizar_codigo_texto(
    valor: str | None,
    *,
    remover_pontuacao: bool = True,
) -> str | None:
    """Preserva códigos como texto (incluindo zeros à esquerda) e remove pontuação opcional."""
    limpo = normalizar_texto(valor)
    if limpo is None:
        return None
    if remover_pontuacao:
        limpo = _RE_PONTUACAO_CODIGO.sub("", limpo)
        return limpo if limpo else None
    return limpo


def normalizar_decimal(valor: str | None) -> tuple[Decimal | None, str | None]:
    """Converte string numérica (ponto ou vírgula decimal) em Decimal exato."""
    limpo = normalizar_texto(valor)
    if limpo is None:
        return None, None

    candidato = limpo.replace(" ", "")
    if "," in candidato and "." in candidato:
        if candidato.rfind(",") > candidato.rfind("."):
            candidato = candidato.replace(".", "").replace(",", ".")
        else:
            candidato = candidato.replace(",", "")
    elif "," in candidato:
        candidato = candidato.replace(",", ".")

    try:
        numero = Decimal(candidato)
    except InvalidOperation:
        return None, f"Valor decimal inválido: '{limpo}'."

    if not numero.is_finite():
        return None, f"Valor decimal não finito: '{limpo}'."

    return numero, None


def normalizar_icms_venda(valor: str | None) -> tuple[Decimal | None, str | None]:
    """Valida e normaliza ICMSVENDA aceitando apenas alíquota decimal entre 0,00 e 100,00."""
    limpo = normalizar_texto(valor)
    if limpo is None:
        return None, None

    if parece_data(limpo):
        return (
            None,
            (
                f"Valor de ICMSVENDA em formato de data ('{limpo}'): "
                "esperado número decimal entre 0.00 e 100.00 (ex.: 20.00, 20.50)."
            ),
        )

    compacto = limpo.replace(" ", "")
    if len(compacto) > 6 or not _RE_ICMS_DECIMAL.match(compacto):
        return (
            None,
            (
                f"Valor de ICMSVENDA inválido ('{limpo}'): "
                "esperado número decimal com até 2 casas entre 0.00 e 100.00 (ex.: 0.00, 20.50)."
            ),
        )

    numero, erro = normalizar_decimal(compacto)
    if erro is not None or numero is None:
        return None, erro

    if numero < _ZERO or numero > _CEM:
        return (
            None,
            f"Valor de ICMSVENDA fora da faixa permitida (0% a 100%): '{limpo}'.",
        )

    return numero.quantize(_DUAS_CASAS), None


def normalizar_aliq_ecf(
    valor: str | None,
) -> tuple[Decimal | None, str | None, str | None]:
    """Normaliza ALIQECF (DATACASH): ex. '1800' -> Decimal('18.00'), 'FF'/'II'/'NN' -> situação ECF."""
    limpo = normalizar_texto(valor)
    if limpo is None:
        return None, None, None

    if parece_data(limpo):
        return (
            None,
            None,
            (
                f"Valor ALIQECF em formato de data ('{limpo}'): "
                "esperado alíquota numérica (ex.: 1800 ou 20.50) ou situação ECF (FF, II, NN)."
            ),
        )

    token = limpo.upper()
    if token in _SITUACOES_ECF_CONHECIDAS:
        return None, token, None

    if token.isdigit():
        aliquota = (Decimal(token) / Decimal("100")).quantize(_DUAS_CASAS)
        if aliquota < _ZERO or aliquota > _CEM:
            return None, None, f"Valor ALIQECF fora da faixa permitida (0% a 100%): '{limpo}'."
        return aliquota, None, None

    if "," in token or "." in token:
        aliquota, erro = normalizar_icms_venda(token)
        if erro is not None:
            return None, None, erro.replace("ICMSVENDA", "ALIQECF")
        return aliquota, None, None

    return None, None, f"Valor ALIQECF inválido: '{limpo}'."


def normalizar_origem_e_cst(
    layout: LayoutOrigem,
    valor_origem: str | None,
    valor_cst: str | None,
) -> tuple[str | None, str | None]:
    """Separa origem (1 dígito) e CST ICMS (2 dígitos) conforme o layout."""
    if layout is LayoutOrigem.BMWEB:
        return (
            normalizar_codigo_texto(valor_origem),
            normalizar_codigo_texto(valor_cst),
        )

    cst_limpo = normalizar_codigo_texto(valor_cst)
    if cst_limpo is not None and len(cst_limpo) == 3 and cst_limpo.isdigit():
        return cst_limpo[0], cst_limpo[1:]

    return None, cst_limpo
