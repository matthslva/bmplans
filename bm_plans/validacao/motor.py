"""Motor determinístico de validação fiscal por CRT e data de referência."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from bm_plans.modelos import LayoutOrigem, ResultadoNormalizacao
from bm_plans.validacao.catalogo import (
    CRT,
    CatalogoRegras,
    RegimeNormalTipo,
    carregar_catalogo,
)
from bm_plans.validacao.regras import (
    CategoriaApontamento,
    ErroValidacao,
    Gravidade,
    categoria_da_regra,
    validar_r001_ncm_cest,
    validar_r002_origem_cst_csosn,
    validar_r003_cfop,
    validar_r004_pis_cofins,
    validar_r005_cclasstrib,
    validar_r006_matriz_cfop,
)


@dataclass(frozen=True)
class ResultadoValidacao:
    """Resultado determinístico da camada de validação."""

    versao_regras: str
    data_referencia: date
    crt: CRT
    layout: LayoutOrigem
    total_registros: int
    regras_aplicadas: tuple[str, ...]
    erros: tuple[ErroValidacao, ...] = ()
    regime_normal: RegimeNormalTipo | None = None

    @property
    def total_erros(self) -> int:
        return sum(1 for e in self.erros if e.gravidade is Gravidade.ERRO)

    @property
    def total_alertas(self) -> int:
        return sum(1 for e in self.erros if e.gravidade is Gravidade.ALERTA)

    def resumo_por_categoria(self) -> dict[CategoriaApontamento, dict[str, int]]:
        """Agrupa totais de erros e alertas em Estruturais, Fiscais e Tributários."""
        resumo: dict[CategoriaApontamento, dict[str, int]] = {
            cat: {"erros": 0, "alertas": 0, "total": 0}
            for cat in CategoriaApontamento
        }
        for erro in self.erros:
            cat = categoria_da_regra(erro.id_regra)
            if erro.gravidade is Gravidade.ERRO:
                resumo[cat]["erros"] += 1
            elif erro.gravidade is Gravidade.ALERTA:
                resumo[cat]["alertas"] += 1
            resumo[cat]["total"] += 1
        return resumo


def _normalizar_crt(crt: CRT | int) -> CRT:
    if isinstance(crt, CRT):
        return crt
    try:
        return CRT(int(crt))
    except (ValueError, TypeError) as exc:
        raise ValueError(f"CRT inválido: '{crt}'. Valores aceitos: 1, 2 ou 3.") from exc


def _normalizar_regime_normal(
    regime_normal: RegimeNormalTipo | str | None,
) -> RegimeNormalTipo | None:
    if regime_normal is None or isinstance(regime_normal, RegimeNormalTipo):
        return regime_normal
    try:
        return RegimeNormalTipo(str(regime_normal).strip().lower())
    except ValueError as exc:
        raise ValueError(
            f"Regime normal inválido: '{regime_normal}'. Valores aceitos: 'presumido' ou 'real'."
        ) from exc


def validar_registros(
    resultado_normalizacao: ResultadoNormalizacao,
    *,
    crt: CRT | int,
    data_referencia: date,
    regime_normal: RegimeNormalTipo | str | None = None,
    catalogo: CatalogoRegras | None = None,
) -> ResultadoValidacao:
    """Executa R-001 a R-006 sobre os registros normalizados de forma determinística.

    A data_referencia é obrigatória (nunca presumida como a data atual).
    """
    if not isinstance(data_referencia, date):
        raise TypeError("data_referencia deve ser uma instância de datetime.date.")

    crt_enum = _normalizar_crt(crt)
    regime_enum = _normalizar_regime_normal(regime_normal)
    cat = catalogo if catalogo is not None else carregar_catalogo(2026)

    regras_ativas: list[str] = []
    for id_regra in ("R-001", "R-002", "R-003", "R-004", "R-005", "R-006"):
        if cat.regra_vigente(id_regra, data_referencia):
            regras_ativas.append(id_regra)
    regras_ativas_set = frozenset(regras_ativas)

    apontamentos: list[ErroValidacao] = []

    for reg in resultado_normalizacao.registros:
        for err_norm in reg.erros_normalizacao:
            apontamentos.append(
                ErroValidacao(
                    linha=err_norm.linha,
                    coluna=err_norm.coluna,
                    valor_encontrado=err_norm.valor_encontrado,
                    id_regra="NORM",
                    gravidade=Gravidade.ERRO,
                    mensagem=err_norm.mensagem,
                    correcao_sugerida="Corrigir o formato do valor na planilha de origem.",
                    codigo_produto=reg.codigo or "",
                    nome_produto=reg.nome or "",
                    id_registro=reg.id_registro or "",
                )
            )

        if "R-001" in regras_ativas_set:
            apontamentos.extend(validar_r001_ncm_cest(reg, cat, data_referencia=data_referencia))
        if "R-002" in regras_ativas_set:
            apontamentos.extend(validar_r002_origem_cst_csosn(reg, crt_enum, cat))
        if "R-003" in regras_ativas_set:
            apontamentos.extend(validar_r003_cfop(reg, cat))
        if "R-004" in regras_ativas_set:
            apontamentos.extend(validar_r004_pis_cofins(reg, crt_enum, cat, regime_enum))
        if "R-005" in regras_ativas_set:
            apontamentos.extend(validar_r005_cclasstrib(reg, cat))
        if "R-006" in regras_ativas_set:
            apontamentos.extend(validar_r006_matriz_cfop(reg, crt_enum, cat))

    return ResultadoValidacao(
        versao_regras=cat.versao,
        data_referencia=data_referencia,
        crt=crt_enum,
        layout=resultado_normalizacao.layout,
        total_registros=len(resultado_normalizacao.registros),
        regras_aplicadas=tuple(regras_ativas),
        erros=tuple(apontamentos),
        regime_normal=regime_enum if crt_enum is CRT.REGIME_NORMAL else None,
    )
