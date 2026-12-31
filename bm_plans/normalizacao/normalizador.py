"""Normalização de registros brutos (BMWEB e DATACASH) para o modelo canônico."""

from __future__ import annotations

from decimal import Decimal

from bm_plans.modelos import (
    ErroNormalizacao,
    LayoutOrigem,
    LinhaBruta,
    RegistroFiscalCanonico,
    ResultadoImportacao,
    ResultadoNormalizacao,
)
from bm_plans.normalizacao.conversores import (
    normalizar_aliq_ecf,
    normalizar_codigo_texto,
    normalizar_decimal,
    normalizar_icms_venda,
    normalizar_origem_e_cst,
    normalizar_texto,
)


def _obter_decimal(
    valores: dict[str, str],
    coluna: str,
    numero_linha: int,
    erros: list[ErroNormalizacao],
) -> Decimal | None:
    bruto = valores.get(coluna)
    valor, msg_erro = normalizar_decimal(bruto)
    if msg_erro is not None:
        erros.append(
            ErroNormalizacao(
                linha=numero_linha,
                coluna=coluna,
                valor_encontrado=bruto or "",
                mensagem=msg_erro,
            )
        )
    return valor


def normalizar_linha(
    linha: LinhaBruta,
    layout: LayoutOrigem,
) -> RegistroFiscalCanonico:
    """Converte uma LinhaBruta de BMWEB ou DATACASH em RegistroFiscalCanonico."""
    v = linha.valores
    erros: list[ErroNormalizacao] = []

    origem, cst_icms = normalizar_origem_e_cst(
        layout=layout,
        valor_origem=v.get("ORIGEM"),
        valor_cst=v.get("CST"),
    )

    aliquota_icms: Decimal | None
    icms_situacao_ecf: str | None = None

    if layout is LayoutOrigem.BMWEB:
        bruto_icms = v.get("ICMSVENDA")
        aliquota_icms, msg_icms = normalizar_icms_venda(bruto_icms)
        if msg_icms is not None:
            erros.append(
                ErroNormalizacao(
                    linha=linha.numero_linha,
                    coluna="ICMSVENDA",
                    valor_encontrado=bruto_icms or "",
                    mensagem=msg_icms,
                )
            )
    else:
        bruto_ecf = v.get("ALIQECF")
        aliquota_icms, icms_situacao_ecf, msg_ecf = normalizar_aliq_ecf(bruto_ecf)
        if msg_ecf is not None:
            erros.append(
                ErroNormalizacao(
                    linha=linha.numero_linha,
                    coluna="ALIQECF",
                    valor_encontrado=bruto_ecf or "",
                    mensagem=msg_ecf,
                )
            )

    return RegistroFiscalCanonico(
        linha=linha.numero_linha,
        layout=layout,
        id_registro=normalizar_codigo_texto(v.get("ID"), remover_pontuacao=False),
        codigo=normalizar_codigo_texto(v.get("CODIGO"), remover_pontuacao=False),
        nome=normalizar_texto(v.get("NOME")),
        ncm=normalizar_codigo_texto(v.get("CODIGONCM")),
        cest=normalizar_codigo_texto(v.get("CEST")),
        origem=origem,
        cst_icms=cst_icms,
        csosn=normalizar_codigo_texto(v.get("CSOSN")),
        aliquota_icms=aliquota_icms,
        icms_situacao_ecf=icms_situacao_ecf,
        cst_pis_entrada=normalizar_codigo_texto(v.get("CSTPISENTRADA")),
        cst_pis_saida=normalizar_codigo_texto(v.get("CSTPISSAIDA")),
        cst_cofins_entrada=normalizar_codigo_texto(v.get("CSTCOFINSENTRADA")),
        cst_cofins_saida=normalizar_codigo_texto(v.get("CSTCOFINSSAIDA")),
        aliquota_pis_credito=_obter_decimal(v, "PISCREDITO", linha.numero_linha, erros),
        aliquota_cofins_credito=_obter_decimal(
            v, "COFINSCREDITO", linha.numero_linha, erros
        ),
        aliquota_pis_debito=_obter_decimal(v, "PISDEBITO", linha.numero_linha, erros),
        aliquota_cofins_debito=_obter_decimal(
            v, "COFINSDEBITO", linha.numero_linha, erros
        ),
        cfop_entrada_interna=normalizar_codigo_texto(v.get("CFOPEI")),
        cfop_entrada_externa=normalizar_codigo_texto(v.get("CFOPEE")),
        cfop_saida_interna=normalizar_codigo_texto(v.get("CFOPSI")),
        cfop_saida_externa=normalizar_codigo_texto(v.get("CFOPSE")),
        cclasstrib=normalizar_codigo_texto(v.get("CCLASSTRIB")),
        nat_receita_pis_cofins=(
            normalizar_codigo_texto(v.get("NATRECEITAPISCOFINS"))
            if layout is LayoutOrigem.DATACASH
            else None
        ),
        grupo=normalizar_texto(v.get("GRUPO")),
        familia=normalizar_texto(v.get("FAMILIA"))
        if layout is LayoutOrigem.BMWEB
        else None,
        secao=normalizar_texto(v.get("SECAO"))
        if layout is LayoutOrigem.BMWEB
        else None,
        erros_normalizacao=tuple(erros),
    )


def normalizar_importacao(
    resultado: ResultadoImportacao,
) -> ResultadoNormalizacao:
    """Normaliza todas as linhas importadas para o schema canônico único."""
    registros: list[RegistroFiscalCanonico] = []
    todos_erros: list[ErroNormalizacao] = []

    for linha in resultado.linhas:
        registro = normalizar_linha(linha, resultado.layout)
        registros.append(registro)
        todos_erros.extend(registro.erros_normalizacao)

    return ResultadoNormalizacao(
        layout=resultado.layout,
        colunas_ausentes=resultado.colunas_ausentes,
        colunas_desconhecidas=resultado.colunas_desconhecidas,
        registros=tuple(registros),
        erros=tuple(todos_erros),
    )
