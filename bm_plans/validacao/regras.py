"""Implementação das regras fiscais aprovadas (R-001 a R-005)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from enum import Enum

from bm_plans.modelos import LayoutOrigem, RegistroFiscalCanonico
from bm_plans.validacao.catalogo import CRT, CatalogoRegras, RegimeNormalTipo


class Gravidade(str, Enum):
    """Níveis de gravidade de um apontamento fiscal."""

    ERRO = "ERRO"
    ALERTA = "ALERTA"
    INFO = "INFO"


class CategoriaApontamento(str, Enum):
    """Categorias de resumo para exibição na interface e relatório."""

    ESTRUTURAL = "Estruturais"
    FISCAL = "Fiscais"
    TRIBUTARIO = "Tributários"


CATEGORIA_POR_REGRA: dict[str, CategoriaApontamento] = {
    "NORM": CategoriaApontamento.ESTRUTURAL,
    "R-001": CategoriaApontamento.ESTRUTURAL,
    "R-002": CategoriaApontamento.TRIBUTARIO,
    "R-003": CategoriaApontamento.FISCAL,
    "R-004": CategoriaApontamento.TRIBUTARIO,
    "R-005": CategoriaApontamento.TRIBUTARIO,
    "R-006": CategoriaApontamento.FISCAL,
}


def categoria_da_regra(id_regra: str) -> CategoriaApontamento:
    """Retorna a categoria de agrupamento correspondente ao ID da regra."""
    return CATEGORIA_POR_REGRA.get(id_regra, CategoriaApontamento.ESTRUTURAL)


@dataclass(frozen=True)
class ErroValidacao:
    """Apontamento padronizado: linha | coluna | valor encontrado | ID da regra | gravidade | mensagem | correção sugerida."""

    linha: int
    coluna: str
    valor_encontrado: str
    id_regra: str
    gravidade: Gravidade
    mensagem: str
    correcao_sugerida: str = ""
    codigo_produto: str = ""
    nome_produto: str = ""
    id_registro: str = ""


_ZERO = Decimal("0")
_CEM = Decimal("100")
_PIS_PRESUMIDO = Decimal("0.65")
_COFINS_PRESUMIDO = Decimal("3.00")
_PIS_REAL = Decimal("1.65")
_COFINS_REAL = Decimal("7.60")
_CSTS_SIMPLES_SAIDA = frozenset({"49", "04", "05", "06"})
_CSTS_SEM_DEBITO_NORMAL = frozenset({"04", "05", "06", "07", "08", "09"})


def _erro(
    reg: RegistroFiscalCanonico,
    *,
    coluna: str,
    valor_encontrado: str | None,
    id_regra: str,
    gravidade: Gravidade,
    mensagem: str,
    correcao_sugerida: str,
) -> ErroValidacao:
    return ErroValidacao(
        linha=reg.linha,
        coluna=coluna,
        valor_encontrado="" if valor_encontrado is None else str(valor_encontrado),
        id_regra=id_regra,
        gravidade=gravidade,
        mensagem=mensagem,
        correcao_sugerida=correcao_sugerida,
        codigo_produto=reg.codigo or "",
        nome_produto=reg.nome or "",
        id_registro=reg.id_registro or "",
    )


def validar_r001_ncm_cest(
    reg: RegistroFiscalCanonico,
    catalogo: CatalogoRegras,
    data_referencia: date | None = None,
) -> list[ErroValidacao]:
    """R-001: Validação de NCM (estrutura + tabela IBPT com zfill(8) e vigência) e CEST (7 dígitos)."""
    erros: list[ErroValidacao] = []
    ncm = reg.ncm
    cest = reg.cest

    if not ncm:
        erros.append(
            _erro(
                reg,
                coluna="CODIGONCM",
                valor_encontrado="",
                id_regra="R-001",
                gravidade=Gravidade.ERRO,
                mensagem="NCM ausente: campo obrigatório não preenchido.",
                correcao_sugerida="Informar NCM numérico com 8 dígitos diferente de zero (ex.: 22030000).",
            )
        )
    elif not ncm.isdigit() or len(ncm) > 8:
        erros.append(
            _erro(
                reg,
                coluna="CODIGONCM",
                valor_encontrado=ncm,
                id_regra="R-001",
                gravidade=Gravidade.ERRO,
                mensagem="NCM com tamanho ou formato inválido: deve conter exatamente 8 dígitos numéricos.",
                correcao_sugerida="Informar NCM numérico com 8 dígitos diferente de zero (ex.: 22030000).",
            )
        )
    elif set(ncm) == {"0"}:
        erros.append(
            _erro(
                reg,
                coluna="CODIGONCM",
                valor_encontrado=ncm,
                id_regra="R-001",
                gravidade=Gravidade.ERRO,
                mensagem="NCM inválido: não pode estar preenchido apenas com zeros.",
                correcao_sugerida="Informar NCM numérico com 8 dígitos diferente de zero (ex.: 22030000).",
            )
        )
    else:
        ncm_pad = ncm.zfill(8)
        if len(ncm) < 8:
            erros.append(
                _erro(
                    reg,
                    coluna="CODIGONCM",
                    valor_encontrado=ncm,
                    id_regra="R-001",
                    gravidade=Gravidade.ERRO,
                    mensagem=(
                        f"NCM com menos de 8 dígitos (zeros à esquerda ocultos): "
                        f"encontrado '{ncm}'."
                    ),
                    correcao_sugerida=(
                        f"Preencher com zeros à esquerda para 8 dígitos: '{ncm_pad}'."
                    ),
                )
            )

        if catalogo.ncm_ibpt_vigencias is not None:
            vigencia = catalogo.ncm_ibpt_vigencias.get(ncm_pad)
            versao_ibpt = f" (IBPT {catalogo.ibpt_versao})" if catalogo.ibpt_versao else ""
            if vigencia is None:
                erros.append(
                    _erro(
                        reg,
                        coluna="CODIGONCM",
                        valor_encontrado=ncm,
                        id_regra="R-001",
                        gravidade=Gravidade.ERRO,
                        mensagem=(
                            f"NCM inválido: código '{ncm_pad}' não encontrado na tabela IBPT{versao_ibpt}."
                        ),
                        correcao_sugerida="Substituir por NCM vigente na tabela oficial TIPI/IBPT.",
                    )
                )
            elif data_referencia is not None and data_referencia > vigencia[1]:
                fim_br = vigencia[1].strftime("%d/%m/%Y")
                erros.append(
                    _erro(
                        reg,
                        coluna="CODIGONCM",
                        valor_encontrado=ncm,
                        id_regra="R-001",
                        gravidade=Gravidade.ERRO,
                        mensagem=(
                            f"NCM expirado: código '{ncm_pad}' teve vigência encerrada em {fim_br} "
                            f"na tabela IBPT{versao_ibpt}."
                        ),
                        correcao_sugerida="Atualizar o NCM para um código vigente na tabela TIPI/IBPT.",
                    )
                )

    if cest is not None:
        if len(cest) != 7 or not cest.isdigit():
            erros.append(
                _erro(
                    reg,
                    coluna="CEST",
                    valor_encontrado=cest,
                    id_regra="R-001",
                    gravidade=Gravidade.ERRO,
                    mensagem="CEST com tamanho ou formato inválido: quando preenchido, deve conter exatamente 7 dígitos numéricos.",
                    correcao_sugerida="Informar CEST numérico com 7 dígitos diferente de zero ou deixar vazio.",
                )
            )
        elif set(cest) == {"0"}:
            erros.append(
                _erro(
                    reg,
                    coluna="CEST",
                    valor_encontrado=cest,
                    id_regra="R-001",
                    gravidade=Gravidade.ERRO,
                    mensagem="CEST inválido: não pode estar preenchido apenas com zeros.",
                    correcao_sugerida="Informar CEST numérico com 7 dígitos diferente de zero ou deixar vazio.",
                )
            )

    return erros


def validar_r002_origem_cst_csosn(
    reg: RegistroFiscalCanonico,
    crt: CRT,
    catalogo: CatalogoRegras,
) -> list[ErroValidacao]:
    """R-002: Validação de Origem, CST ICMS e CSOSN por CRT (1, 2 e 3)."""
    erros: list[ErroValidacao] = []
    coluna_origem = "ORIGEM" if reg.layout is LayoutOrigem.BMWEB else "CST"

    if crt is CRT.SIMPLES_NACIONAL:
        if reg.csosn is None or reg.csosn not in catalogo.csosn:
            erros.append(
                _erro(
                    reg,
                    coluna="CSOSN",
                    valor_encontrado=reg.csosn,
                    id_regra="R-002",
                    gravidade=Gravidade.ERRO,
                    mensagem="CSOSN inválido ou ausente para CRT 1 (Simples Nacional).",
                    correcao_sugerida=(
                        "Para CRT 1, preencher CSOSN válido de 3 dígitos "
                        "(101, 102, 103, 201, 202, 203, 300, 400, 500 ou 900)."
                    ),
                )
            )
        if reg.origem is not None and reg.origem not in catalogo.origem_icms:
            erros.append(
                _erro(
                    reg,
                    coluna=coluna_origem,
                    valor_encontrado=reg.origem,
                    id_regra="R-002",
                    gravidade=Gravidade.ERRO,
                    mensagem="Origem da mercadoria fora da Tabela A do CONFAZ (0 a 7).",
                    correcao_sugerida="Informar código de Origem válido entre 0 e 7.",
                )
            )
        return erros

    # CRT 2 e CRT 3: exigem Origem (0..8) e CST ICMS válido (Tabela B)
    if reg.origem is None or reg.origem not in catalogo.origem_icms:
        erros.append(
            _erro(
                reg,
                coluna=coluna_origem,
                valor_encontrado=reg.origem,
                id_regra="R-002",
                gravidade=Gravidade.ERRO,
                mensagem=f"Origem da mercadoria inválida ou ausente para CRT {crt.value}.",
                correcao_sugerida="Informar Origem válida da Tabela A (0 a 7).",
            )
        )

    if reg.cst_icms is None or reg.cst_icms not in catalogo.cst_icms:
        erros.append(
            _erro(
                reg,
                coluna="CST",
                valor_encontrado=reg.cst_icms,
                id_regra="R-002",
                gravidade=Gravidade.ERRO,
                mensagem=f"CST ICMS inválido ou ausente para CRT {crt.value} (fora da Tabela B do CONFAZ).",
                correcao_sugerida=(
                    "Para CRT 2 e CRT 3, preencher CST válido "
                    "(00, 10, 20, 30, 40, 41, 50, 51, 60, 70 ou 90) e Origem (0 a 7)."
                ),
            )
        )

    # Exceção explícita R-002: CSOSN='000' no DATACASH é tratado como não informado em CRT 2/3.
    return erros


def validar_r003_cfop(
    reg: RegistroFiscalCanonico,
    catalogo: CatalogoRegras,
) -> list[ErroValidacao]:
    """R-003: Coerência de CFOP (4 dígitos + prefixo 1/2/5/6 + tabela oficial)."""
    erros: list[ErroValidacao] = []
    verificacoes = (
        (reg.cfop_entrada_interna, "CFOPEI", "1", "entrada estadual (1xxx)"),
        (reg.cfop_entrada_externa, "CFOPEE", "2", "entrada interestadual (2xxx)"),
        (reg.cfop_saida_interna, "CFOPSI", "5", "saída estadual (5xxx)"),
        (reg.cfop_saida_externa, "CFOPSE", "6", "saída interestadual (6xxx)"),
    )

    for valor, coluna, prefixo, descricao in verificacoes:
        if not valor or len(valor) != 4 or not valor.isdigit():
            erros.append(
                _erro(
                    reg,
                    coluna=coluna,
                    valor_encontrado=valor,
                    id_regra="R-003",
                    gravidade=Gravidade.ERRO,
                    mensagem=f"CFOP inválido ou ausente em {coluna}: deve conter exatamente 4 dígitos numéricos.",
                    correcao_sugerida=f"Informar CFOP válido de 4 dígitos para {descricao}.",
                )
            )
            continue

        if not valor.startswith(prefixo):
            erros.append(
                _erro(
                    reg,
                    coluna=coluna,
                    valor_encontrado=valor,
                    id_regra="R-003",
                    gravidade=Gravidade.ERRO,
                    mensagem=f"CFOP '{valor}' incompatível com a coluna {coluna} (esperado {descricao}).",
                    correcao_sugerida=f"Ajustar o CFOP de {coluna} para iniciar com '{prefixo}' conforme tabela oficial.",
                )
            )
            continue

        if catalogo.cfop_validos is not None and valor not in catalogo.cfop_validos:
            erros.append(
                _erro(
                    reg,
                    coluna=coluna,
                    valor_encontrado=valor,
                    id_regra="R-003",
                    gravidade=Gravidade.ERRO,
                    mensagem=f"CFOP '{valor}' inexistente na tabela oficial de CFOP vigente.",
                    correcao_sugerida="Substituir por CFOP existente na tabela oficial do CONFAZ.",
                )
            )

    return erros


def validar_r004_pis_cofins(
    reg: RegistroFiscalCanonico,
    crt: CRT,
    catalogo: CatalogoRegras,
    regime_normal: RegimeNormalTipo | None = None,
) -> list[ErroValidacao]:
    """R-004: Validação de CST PIS/COFINS, alíquotas e Natureza da Receita por CRT."""
    erros: list[ErroValidacao] = []

    # 1. Validação estrutural e de direção dos CSTs (ERRO)
    for valor, coluna in (
        (reg.cst_pis_entrada, "CSTPISENTRADA"),
        (reg.cst_cofins_entrada, "CSTCOFINSENTRADA"),
    ):
        if valor is None or valor not in catalogo.cst_pis_cofins_entrada:
            erros.append(
                _erro(
                    reg,
                    coluna=coluna,
                    valor_encontrado=valor,
                    id_regra="R-004",
                    gravidade=Gravidade.ERRO,
                    mensagem=f"CST de entrada inválido ou incompatível em {coluna}.",
                    correcao_sugerida="Utilizar CST de entrada de 2 dígitos válido (50 a 75, 98 ou 99).",
                )
            )

    for valor, coluna in (
        (reg.cst_pis_saida, "CSTPISSAIDA"),
        (reg.cst_cofins_saida, "CSTCOFINSSAIDA"),
    ):
        if valor is None or valor not in catalogo.cst_pis_cofins_saida:
            erros.append(
                _erro(
                    reg,
                    coluna=coluna,
                    valor_encontrado=valor,
                    id_regra="R-004",
                    gravidade=Gravidade.ERRO,
                    mensagem=f"CST de saída inválido ou incompatível em {coluna}.",
                    correcao_sugerida="Utilizar CST de saída de 2 dígitos válido (01 a 09 ou 49).",
                )
            )

    # 2. Alíquotas fora da faixa percentual plausível (0 a 100) (ALERTA)
    for aliq, coluna in (
        (reg.aliquota_pis_credito, "PISCREDITO"),
        (reg.aliquota_cofins_credito, "COFINSCREDITO"),
        (reg.aliquota_pis_debito, "PISDEBITO"),
        (reg.aliquota_cofins_debito, "COFINSDEBITO"),
    ):
        if aliq is not None and (aliq < _ZERO or aliq > _CEM):
            erros.append(
                _erro(
                    reg,
                    coluna=coluna,
                    valor_encontrado=str(aliq),
                    id_regra="R-004",
                    gravidade=Gravidade.ALERTA,
                    mensagem=f"Alíquota fora da faixa percentual esperada (0% a 100%) em {coluna}.",
                    correcao_sugerida="Revisar formatação decimal da alíquota (ex.: 0.65, 1.65, 3.00, 7.60).",
                )
            )

    # 3. Coerência por CRT (ALERTA)
    if crt in (CRT.SIMPLES_NACIONAL, CRT.SIMPLES_EXCESSO):
        for cst, coluna in (
            (reg.cst_pis_saida, "CSTPISSAIDA"),
            (reg.cst_cofins_saida, "CSTCOFINSSAIDA"),
        ):
            if cst in catalogo.cst_pis_cofins_saida and cst not in _CSTS_SIMPLES_SAIDA:
                erros.append(
                    _erro(
                        reg,
                        coluna=coluna,
                        valor_encontrado=cst,
                        id_regra="R-004",
                        gravidade=Gravidade.ALERTA,
                        mensagem=f"CST de saída '{cst}' incomum para CRT {crt.value} (Simples Nacional).",
                        correcao_sugerida="No Simples Nacional, utilizar em regra CST 49 (ou 04, 05, 06 quando aplicável).",
                    )
                )
        for aliq, coluna in (
            (reg.aliquota_pis_debito, "PISDEBITO"),
            (reg.aliquota_cofins_debito, "COFINSDEBITO"),
        ):
            if aliq is not None and _ZERO < aliq <= _CEM:
                erros.append(
                    _erro(
                        reg,
                        coluna=coluna,
                        valor_encontrado=str(aliq),
                        id_regra="R-004",
                        gravidade=Gravidade.ALERTA,
                        mensagem=f"Alíquota de débito preenchida ({aliq}%) em CRT {crt.value} (Simples Nacional).",
                        correcao_sugerida="Zerar PISDEBITO/COFINSDEBITO no Simples Nacional fora da apuração normal.",
                    )
                )
    else:
        # CRT 3 — Regime Normal (Lucro Presumido: 0,65%/3,00%; Lucro Real: 1,65%/7,60%)
        aliquotas_cst01: dict[str, Decimal] | None = None
        rotulo_regime = "CRT 3"
        if regime_normal is RegimeNormalTipo.LUCRO_PRESUMIDO:
            aliquotas_cst01 = {
                "PISDEBITO": _PIS_PRESUMIDO,
                "COFINSDEBITO": _COFINS_PRESUMIDO,
            }
            rotulo_regime = "CRT 3 (Lucro Presumido)"
        elif regime_normal is RegimeNormalTipo.LUCRO_REAL:
            aliquotas_cst01 = {
                "PISDEBITO": _PIS_REAL,
                "COFINSDEBITO": _COFINS_REAL,
            }
            rotulo_regime = "CRT 3 (Lucro Real)"

        for cst, aliq, col_aliq in (
            (reg.cst_pis_saida, reg.aliquota_pis_debito, "PISDEBITO"),
            (reg.cst_cofins_saida, reg.aliquota_cofins_debito, "COFINSDEBITO"),
        ):
            if cst == "01":
                if aliquotas_cst01 is not None:
                    esperada = aliquotas_cst01[col_aliq]
                    if aliq is None or aliq != esperada:
                        esperada_br = f"{esperada:.2f}".replace(".", ",")
                        erros.append(
                            _erro(
                                reg,
                                coluna=col_aliq,
                                valor_encontrado="" if aliq is None else str(aliq),
                                id_regra="R-004",
                                gravidade=Gravidade.ALERTA,
                                mensagem=(
                                    f"CST 01 em {rotulo_regime} exige {col_aliq} = {esperada_br}%."
                                ),
                                correcao_sugerida=f"Ajustar {col_aliq} para {esperada_br}% conforme {rotulo_regime}.",
                            )
                        )
                elif aliq is None or aliq <= _ZERO:
                    erros.append(
                        _erro(
                            reg,
                            coluna=col_aliq,
                            valor_encontrado="" if aliq is None else str(aliq),
                            id_regra="R-004",
                            gravidade=Gravidade.ALERTA,
                            mensagem=f"CST 01 em CRT 3 exige alíquota de débito maior que zero em {col_aliq}.",
                            correcao_sugerida="Informar alíquota básica vigente (0,65%/3,00% Presumido ou 1,65%/7,60% Real).",
                        )
                    )
            elif cst in _CSTS_SEM_DEBITO_NORMAL and aliq is not None and _ZERO < aliq <= _CEM:
                erros.append(
                    _erro(
                        reg,
                        coluna=col_aliq,
                        valor_encontrado=str(aliq),
                        id_regra="R-004",
                        gravidade=Gravidade.ALERTA,
                        mensagem=f"CST {cst} em {rotulo_regime} exige alíquota de débito zerada em {col_aliq}.",
                        correcao_sugerida=f"Zerar {col_aliq} ou ajustar o CST de saída conforme tributação aplicável.",
                    )
                )

        if reg.layout is LayoutOrigem.DATACASH and (
            reg.cst_pis_saida in _CSTS_SEM_DEBITO_NORMAL
            or reg.cst_cofins_saida in _CSTS_SEM_DEBITO_NORMAL
        ):
            nat = reg.nat_receita_pis_cofins
            if not nat or nat == "0":
                erros.append(
                    _erro(
                        reg,
                        coluna="NATRECEITAPISCOFINS",
                        valor_encontrado=nat,
                        id_regra="R-004",
                        gravidade=Gravidade.ALERTA,
                        mensagem="NATRECEITAPISCOFINS ausente ou zerada para CST de saída sem débito (04 a 09) no DATACASH.",
                        correcao_sugerida="Preencher código coerente da Tabela 4.3.10 da EFD-Contribuições.",
                    )
                )

    return erros


def validar_r005_cclasstrib(
    reg: RegistroFiscalCanonico,
    catalogo: CatalogoRegras,
) -> list[ErroValidacao]:
    """R-005: Validação de cClassTrib (IBS/CBS - Reforma Tributária)."""
    cclasstrib = reg.cclasstrib

    if cclasstrib is None:
        return [
            _erro(
                reg,
                coluna="CCLASSTRIB",
                valor_encontrado="",
                id_regra="R-005",
                gravidade=Gravidade.ALERTA,
                mensagem="Campo cClassTrib vazio (opcional em transição 2026).",
                correcao_sugerida=(
                    "Informar o código cClassTrib de 6 dígitos conforme tabela "
                    "vigente da NT 2025.002 quando disponível."
                ),
            )
        ]

    if len(cclasstrib) != 6 or not cclasstrib.isdigit():
        return [
            _erro(
                reg,
                coluna="CCLASSTRIB",
                valor_encontrado=cclasstrib,
                id_regra="R-005",
                gravidade=Gravidade.ERRO,
                mensagem="Código cClassTrib inválido: deve conter exatamente 6 dígitos numéricos.",
                correcao_sugerida="Informar código cClassTrib de 6 dígitos (ex.: 000001 ou 200035).",
            )
        ]

    if catalogo.cclasstrib_para_cst is not None:
        cst_esperado = catalogo.cclasstrib_para_cst.get(cclasstrib)
        if cst_esperado is None:
            return [
                _erro(
                    reg,
                    coluna="CCLASSTRIB",
                    valor_encontrado=cclasstrib,
                    id_regra="R-005",
                    gravidade=Gravidade.ERRO,
                    mensagem="Código cClassTrib não encontrado na tabela oficial vigente (NT 2025.002).",
                    correcao_sugerida="Consultar a tabela oficial de Classificação Tributária do Portal da NF-e.",
                )
            ]
        if cclasstrib[:3] != cst_esperado:
            return [
                _erro(
                    reg,
                    coluna="CCLASSTRIB",
                    valor_encontrado=cclasstrib,
                    id_regra="R-005",
                    gravidade=Gravidade.ERRO,
                    mensagem=(
                        f"Prefixo de cClassTrib ('{cclasstrib[:3]}') diverge do "
                        f"CST-IBS/CBS esperado ('{cst_esperado}')."
                    ),
                    correcao_sugerida="Ajustar o código cClassTrib conforme a tabela oficial vigente.",
                )
            ]

    return []


def obter_grupo_r006(
    reg: RegistroFiscalCanonico,
    crt: CRT,
    catalogo: CatalogoRegras,
    *,
    cst_override: str | None = None,
    csosn_override: str | None = None,
) -> tuple[str | None, dict[str, str] | None, frozenset[str]]:
    """Retorna ('normal'|'st', cfops_esperados, cfopse_alternativos) conforme R-006.

    Em CRT 1 prioriza CSOSN; em CRT 2/3 prioriza CST ICMS e faz fallback para CSOSN
    quando o CST não está preenchido/mapeado mas o CSOSN é válido na matriz.
    """
    matriz = catalogo.matriz_cfop_r006
    if matriz is None:
        return None, None, frozenset()

    csosn = csosn_override if csosn_override is not None else reg.csosn
    cst = cst_override if cst_override is not None else reg.cst_icms

    def _por_csosn(cod: str | None) -> tuple[str | None, dict[str, str] | None, frozenset[str]]:
        if cod in matriz.normal.csosn:
            return "normal", matriz.normal.cfops, matriz.normal.cfopse_alternativos
        if cod in matriz.st.csosn:
            return "st", matriz.st.cfops, matriz.st.cfopse_alternativos
        return None, None, frozenset()

    def _por_cst(cod: str | None) -> tuple[str | None, dict[str, str] | None, frozenset[str]]:
        if cod in matriz.normal.cst:
            return "normal", matriz.normal.cfops, matriz.normal.cfopse_alternativos
        if cod in matriz.st.cst:
            return "st", matriz.st.cfops, matriz.st.cfopse_alternativos
        return None, None, frozenset()

    if crt is CRT.SIMPLES_NACIONAL:
        res = _por_csosn(csosn)
        if res[0] is not None:
            return res
        if not csosn or csosn == "000":
            return _por_cst(cst)
        return None, None, frozenset()

    res = _por_cst(cst)
    if res[0] is not None:
        return res
    if not cst:
        return _por_csosn(csosn)
    return None, None, frozenset()


def eh_cfop_operacao_especifica(
    cfop: str | None,
    catalogo: CatalogoRegras,
) -> bool:
    """Indica se o CFOP pertence a operação específica protegida na R-006."""
    if not cfop or len(cfop) != 4 or not cfop.isdigit():
        return False
    matriz = catalogo.matriz_cfop_r006
    if matriz is None:
        return False
    return cfop[1:] in matriz.sufixos_especificos_protegidos


def validar_r006_matriz_cfop(
    reg: RegistroFiscalCanonico,
    crt: CRT,
    catalogo: CatalogoRegras,
) -> list[ErroValidacao]:
    """R-006: Alerta de divergência entre CFOPs informados e matriz padrão por CST/CSOSN."""
    grupo, cfops_esperados, cfopse_alts = obter_grupo_r006(reg, crt, catalogo)
    if grupo is None or cfops_esperados is None:
        return []

    erros: list[ErroValidacao] = []
    campos = (
        (reg.cfop_entrada_interna, "CFOPEI"),
        (reg.cfop_entrada_externa, "CFOPEE"),
        (reg.cfop_saida_interna, "CFOPSI"),
        (reg.cfop_saida_externa, "CFOPSE"),
    )
    rotulo_grupo = "Tributação Normal" if grupo == "normal" else "ICMS-ST"

    for valor, coluna in campos:
        if not valor or len(valor) != 4 or not valor.isdigit():
            continue
        if eh_cfop_operacao_especifica(valor, catalogo):
            continue

        esperado = cfops_esperados[coluna]
        aceitos = {esperado}
        if coluna == "CFOPSE":
            aceitos |= set(cfopse_alts)

        if valor not in aceitos:
            erros.append(
                _erro(
                    reg,
                    coluna=coluna,
                    valor_encontrado=valor,
                    id_regra="R-006",
                    gravidade=Gravidade.ALERTA,
                    mensagem=(
                        f"CFOP '{valor}' incompatível com CST/CSOSN de {rotulo_grupo} "
                        f"em {coluna} (esperado {esperado})."
                    ),
                    correcao_sugerida=(
                        f"Aplicar CFOP padrão '{esperado}' para {coluna} "
                        f"({rotulo_grupo}) ou confirmar se trata de operação específica."
                    ),
                )
            )

    return erros
