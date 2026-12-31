"""Motor de correção em lote (R-006), comparação com modelo e exportação CSV."""

from __future__ import annotations

import csv
import io
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from pathlib import Path

from bm_plans.modelos import (
    LayoutOrigem,
    LinhaBruta,
    ResultadoImportacao,
    ResultadoNormalizacao,
)
from bm_plans.normalizacao.conversores import normalizar_icms_venda
from bm_plans.relatorio.csv_relatorio import neutralizar_formula_csv
from bm_plans.validacao.catalogo import (
    ALIQUOTAS_ICMS_INTERNA_POR_UF,
    CRT,
    UF_PADRAO,
    CatalogoRegras,
    RegimeNormalTipo,
    carregar_catalogo,
)
from bm_plans.validacao.regras import eh_cfop_operacao_especifica, obter_grupo_r006

_COLUNAS_PIS_COFINS_ALIQ: tuple[str, ...] = (
    "PISCREDITO",
    "COFINSCREDITO",
    "PISDEBITO",
    "COFINSDEBITO",
)
_COLUNAS_CFOP: tuple[str, ...] = ("CFOPEI", "CFOPEE", "CFOPSI", "CFOPSE")
_PARES_CST_ALIQ_PIS_COFINS: tuple[tuple[str, str], ...] = (
    ("CSTPISSAIDA", "PISDEBITO"),
    ("CSTCOFINSSAIDA", "COFINSDEBITO"),
    ("CSTPISENTRADA", "PISCREDITO"),
    ("CSTCOFINSENTRADA", "COFINSCREDITO"),
)
_CSTS_SAIDA_ZERADOS: frozenset[str] = frozenset({"04", "05", "06", "07", "08", "09"})
_CSTS_ENTRADA_CREDITO_REAL: frozenset[str] = frozenset(
    {"50", "51", "52", "53", "54", "55", "56"}
)
_CSTS_ENTRADA_ZERADOS: frozenset[str] = frozenset(
    {"70", "71", "72", "73", "74", "75"}
)
_CSTS_ENTRADA_ZERADOS_PRESUMIDO: frozenset[str] = _CSTS_ENTRADA_ZERADOS | frozenset(
    {"98", "99"}
)

_ALIQ_ZERO = Decimal("0.00")
_ALIQ_PIS_PRESUMIDO = Decimal("0.65")
_ALIQ_COFINS_PRESUMIDO = Decimal("3.00")
_ALIQ_PIS_REAL = Decimal("1.65")
_ALIQ_COFINS_REAL = Decimal("7.60")


@dataclass(frozen=True)
class OpcoesCorrecaoLote:
    """Opções configuráveis pelo usuário antes de aplicar a correção em lote."""

    aplicar_matriz_cfop_r006: bool = True
    sobrescrever_operacoes_especificas: bool = False
    usar_6404_para_st_interestadual: bool = False
    preencher_zeros_esquerda: bool = True
    preencher_aliquotas_pis_cofins: bool = False
    formatar_pis_cofins_virgula_bmweb: bool = True
    preencher_aliquota_icms_cst000: bool = True
    uf_icms: str = UF_PADRAO
    aliquota_icms_padrao: Decimal | None = None


@dataclass(frozen=True)
class AlteracaoLote:
    """Registro auditável de cada célula alterada na correção em lote."""

    linha: int
    codigo_produto: str
    coluna: str
    valor_anterior: str
    valor_novo: str
    motivo: str


@dataclass(frozen=True)
class ResultadoCorrecaoLote:
    """Saída determinística da correção em lote pronta para exportação CSV."""

    layout: LayoutOrigem
    cabecalho: tuple[str, ...]
    linhas_corrigidas: tuple[LinhaBruta, ...]
    alteracoes: tuple[AlteracaoLote, ...]
    celulas_especificas_preservadas: int


@dataclass(frozen=True)
class ResultadoComparacaoModelo:
    """Comparação estrutural entre planilha modelo e planilha do cliente."""

    layouts_compativeis: bool
    layout_modelo: LayoutOrigem
    layout_cliente: LayoutOrigem
    colunas_faltantes_no_cliente: tuple[str, ...]
    colunas_extras_no_cliente: tuple[str, ...]


def comparar_com_modelo(
    importacao_modelo: ResultadoImportacao,
    importacao_cliente: ResultadoImportacao,
) -> ResultadoComparacaoModelo:
    """Compara o layout e as colunas de uma planilha modelo com a planilha do cliente."""
    modelo_set = frozenset(importacao_modelo.cabecalho)
    cliente_set = frozenset(importacao_cliente.cabecalho)

    faltantes = tuple(c for c in importacao_modelo.cabecalho if c not in cliente_set)
    extras = tuple(c for c in importacao_cliente.cabecalho if c not in modelo_set)

    return ResultadoComparacaoModelo(
        layouts_compativeis=importacao_modelo.layout is importacao_cliente.layout,
        layout_modelo=importacao_modelo.layout,
        layout_cliente=importacao_cliente.layout,
        colunas_faltantes_no_cliente=faltantes,
        colunas_extras_no_cliente=extras,
    )


def _formatar_decimal_com_virgula(valor: str) -> str:
    """Converte ponto decimal em vírgula para exportação BMWEB (ex.: '1.65' -> '1,65')."""
    limpo = valor.strip()
    if not limpo:
        return valor
    if "." in limpo and "," not in limpo:
        candidato = limpo.replace(".", "", 1)
        if candidato.lstrip("+-").isdigit():
            return limpo.replace(".", ",")
    return valor


def _preencher_zeros_esquerda(
    valor: str,
    tamanho: int,
    *,
    ignorar_so_zeros: bool = False,
) -> str:
    """Preenche com '0' à esquerda códigos numéricos mais curtos que o tamanho padrão."""
    limpo = valor.strip().replace(".", "").replace("-", "").replace(" ", "")
    if not limpo or not limpo.isdigit():
        return valor
    if len(limpo) >= tamanho:
        return valor
    if ignorar_so_zeros and set(limpo) == {"0"}:
        return valor
    return limpo.zfill(tamanho)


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


def _aliquota_pis_cofins_esperada(
    coluna_aliq: str,
    cst: str,
    crt: CRT,
    regime_normal: RegimeNormalTipo | None,
    catalogo: CatalogoRegras,
) -> Decimal | None:
    """Retorna a alíquota padrão (R-004) para a coluna/CST/CRT ou None se não aplicável."""
    eh_saida = coluna_aliq in ("PISDEBITO", "COFINSDEBITO")
    eh_pis = coluna_aliq in ("PISDEBITO", "PISCREDITO")

    if eh_saida:
        if cst not in catalogo.cst_pis_cofins_saida:
            return None
    else:
        if cst not in catalogo.cst_pis_cofins_entrada:
            return None

    if crt in (CRT.SIMPLES_NACIONAL, CRT.SIMPLES_EXCESSO):
        return _ALIQ_ZERO

    # CRT 3 — Regime Normal
    if eh_saida:
        if cst == "01":
            if regime_normal is RegimeNormalTipo.LUCRO_PRESUMIDO:
                return _ALIQ_PIS_PRESUMIDO if eh_pis else _ALIQ_COFINS_PRESUMIDO
            if regime_normal is RegimeNormalTipo.LUCRO_REAL:
                return _ALIQ_PIS_REAL if eh_pis else _ALIQ_COFINS_REAL
            return None
        if cst in _CSTS_SAIDA_ZERADOS:
            return _ALIQ_ZERO
        return None

    # Entrada em CRT 3
    if regime_normal is RegimeNormalTipo.LUCRO_REAL:
        if cst in _CSTS_ENTRADA_CREDITO_REAL:
            return _ALIQ_PIS_REAL if eh_pis else _ALIQ_COFINS_REAL
        if cst in _CSTS_ENTRADA_ZERADOS:
            return _ALIQ_ZERO
        return None

    if regime_normal is RegimeNormalTipo.LUCRO_PRESUMIDO:
        if cst in _CSTS_ENTRADA_ZERADOS_PRESUMIDO:
            return _ALIQ_ZERO
        return None

    if cst in _CSTS_ENTRADA_ZERADOS:
        return _ALIQ_ZERO
    return None


def _rotulo_regime(crt: CRT, regime_normal: RegimeNormalTipo | None) -> str:
    if crt is CRT.REGIME_NORMAL and regime_normal is not None:
        sub = (
            "Lucro Presumido"
            if regime_normal is RegimeNormalTipo.LUCRO_PRESUMIDO
            else "Lucro Real"
        )
        return f"CRT 3 - {sub}"
    return f"CRT {crt.value}"


def _esta_vazio_ou_zerado(valor: str) -> bool:
    """Retorna True quando o valor está vazio ou representa zero ('0', '0.00', '0,00', '0000')."""
    limpo = valor.strip()
    if not limpo:
        return True
    sem_sep = limpo.replace(".", "").replace(",", "")
    return sem_sep.isdigit() and set(sem_sep) == {"0"}


def _eh_cst_000(layout: LayoutOrigem, valores: dict[str, str]) -> bool:
    """Identifica CST 000 (Origem 0 + Tributada integralmente 00) em BMWEB e DATACASH."""
    cst = valores.get("CST", "").strip()
    if layout is LayoutOrigem.DATACASH:
        return cst == "000"
    if cst == "000":
        return True
    origem = valores.get("ORIGEM", "").strip()
    return origem == "0" and cst == "00"


def _formatar_aliquota_icms_layout(aliquota: Decimal, layout: LayoutOrigem) -> str:
    """Formata a alíquota ICMS conforme o layout ('20.50' no BMWEB, '2050' no DATACASH)."""
    quant = aliquota.quantize(Decimal("0.01"))
    if layout is LayoutOrigem.DATACASH:
        centesimos = int((quant * Decimal("100")).quantize(Decimal("1")))
        return f"{centesimos:04d}"
    return f"{quant:.2f}"


def _resolver_aliquota_icms_padrao(
    opcoes: OpcoesCorrecaoLote,
    catalogo: CatalogoRegras,
) -> tuple[str, Decimal]:
    """Resolve UF normalizada e alíquota ICMS padrão para CRT 3 + CST 000."""
    uf_norm = (opcoes.uf_icms or UF_PADRAO).strip().upper()
    if opcoes.aliquota_icms_padrao is not None:
        aliq = Decimal(opcoes.aliquota_icms_padrao).quantize(Decimal("0.01"))
        if aliq < _ALIQ_ZERO or aliq > Decimal("100.00"):
            raise ValueError(
                f"Alíquota ICMS padrão fora da faixa permitida (0% a 100%): '{opcoes.aliquota_icms_padrao}'."
            )
        return uf_norm, aliq
    if uf_norm in catalogo.aliquotas_icms_uf:
        return uf_norm, catalogo.aliquotas_icms_uf[uf_norm]
    if uf_norm in ALIQUOTAS_ICMS_INTERNA_POR_UF:
        return uf_norm, ALIQUOTAS_ICMS_INTERNA_POR_UF[uf_norm]
    raise ValueError(f"UF inválida para alíquota ICMS padrão: '{opcoes.uf_icms}'.")


def corrigir_em_lote(
    importacao: ResultadoImportacao,
    normalizacao: ResultadoNormalizacao,
    *,
    crt: CRT | int,
    data_referencia: date,
    regime_normal: RegimeNormalTipo | str | None = None,
    opcoes: OpcoesCorrecaoLote | None = None,
    catalogo: CatalogoRegras | None = None,
) -> ResultadoCorrecaoLote:
    """Aplica correções em lote (R-004, R-006, zeros à esquerda e vírgula BMWEB) sem alterar os dados originais."""
    if not isinstance(data_referencia, date):
        raise TypeError("data_referencia deve ser uma instância de datetime.date.")

    crt_enum = _normalizar_crt(crt)
    regime_enum = _normalizar_regime_normal(regime_normal)
    opts = opcoes if opcoes is not None else OpcoesCorrecaoLote()
    cat = catalogo if catalogo is not None else carregar_catalogo(2026)

    r004_vigente = cat.regra_vigente("R-004", data_referencia)
    r006_vigente = cat.regra_vigente("R-006", data_referencia)
    reg_por_linha = {reg.linha: reg for reg in normalizacao.registros}
    usar_virgula = opts.formatar_pis_cofins_virgula_bmweb
    rotulo_reg = _rotulo_regime(crt_enum, regime_enum)
    uf_icms_norm, aliq_icms_padrao = (
        _resolver_aliquota_icms_padrao(opts, cat)
        if opts.preencher_aliquota_icms_cst000
        else ((opts.uf_icms or UF_PADRAO).strip().upper(), _ALIQ_ZERO)
    )

    linhas_corrigidas: list[LinhaBruta] = []
    alteracoes: list[AlteracaoLote] = []
    preservadas = 0

    for linha_bruta in importacao.linhas:
        novos_valores = dict(linha_bruta.valores)
        reg = reg_por_linha.get(linha_bruta.numero_linha)
        codigo_prod = (reg.codigo if reg else linha_bruta.valores.get("CODIGO", "")) or ""

        if opts.preencher_zeros_esquerda:
            tam_cst = 2 if importacao.layout is LayoutOrigem.BMWEB else 3
            regras_padding = (
                ("CODIGONCM", 8, True),
                ("CEST", 7, True),
                ("CST", tam_cst, False),
                ("CSTPISENTRADA", 2, False),
                ("CSTPISSAIDA", 2, False),
                ("CSTCOFINSENTRADA", 2, False),
                ("CSTCOFINSSAIDA", 2, False),
            )
            for col, tam, ignorar_zeros in regras_padding:
                if col not in novos_valores:
                    continue
                atual = novos_valores[col]
                preenchido = _preencher_zeros_esquerda(
                    atual, tam, ignorar_so_zeros=ignorar_zeros
                )
                if preenchido != atual:
                    novos_valores[col] = preenchido
                    alteracoes.append(
                        AlteracaoLote(
                            linha=linha_bruta.numero_linha,
                            codigo_produto=codigo_prod,
                            coluna=col,
                            valor_anterior=atual,
                            valor_novo=preenchido,
                            motivo=f"Correção estrutural: zeros à esquerda ({tam} dígitos)",
                        )
                    )

        if opts.aplicar_matriz_cfop_r006 and r006_vigente and reg is not None:
            cst_atual_bruto = novos_valores.get("CST", "").strip().replace(".", "")
            if importacao.layout is LayoutOrigem.DATACASH and len(cst_atual_bruto) == 3 and cst_atual_bruto.isdigit():
                cst_para_r006: str | None = cst_atual_bruto[1:]
            else:
                cst_para_r006 = cst_atual_bruto or None
            csosn_atual_bruto = novos_valores.get("CSOSN", "").strip().replace(".", "")
            csosn_para_r006: str | None = csosn_atual_bruto or None

            grupo, cfops_esperados, cfopse_alts = obter_grupo_r006(
                reg,
                crt_enum,
                cat,
                cst_override=cst_para_r006,
                csosn_override=csosn_para_r006,
            )
            if grupo is not None and cfops_esperados is not None:
                rotulo = "Normal" if grupo == "normal" else "ICMS-ST"
                for col in _COLUNAS_CFOP:
                    if col not in novos_valores:
                        continue
                    atual_bruto = novos_valores[col]
                    atual_limpo = atual_bruto.strip().replace(".", "")

                    if (
                        atual_limpo
                        and not opts.sobrescrever_operacoes_especificas
                        and eh_cfop_operacao_especifica(atual_limpo, cat)
                    ):
                        preservadas += 1
                        continue

                    alvo = cfops_esperados[col]
                    if (
                        col == "CFOPSE"
                        and grupo == "st"
                        and opts.usar_6404_para_st_interestadual
                        and "6404" in cfopse_alts
                    ):
                        alvo = "6404"

                    if atual_limpo != alvo:
                        novos_valores[col] = alvo
                        alteracoes.append(
                            AlteracaoLote(
                                linha=linha_bruta.numero_linha,
                                codigo_produto=codigo_prod,
                                coluna=col,
                                valor_anterior=atual_bruto,
                                valor_novo=alvo,
                                motivo=f"R-006 ({rotulo} / CRT {crt_enum.value})",
                            )
                        )

        if (
            opts.preencher_aliquota_icms_cst000
            and crt_enum is CRT.REGIME_NORMAL
            and _eh_cst_000(importacao.layout, novos_valores)
        ):
            col_icms = (
                "ICMSVENDA"
                if importacao.layout is LayoutOrigem.BMWEB
                else "ALIQECF"
            )
            if col_icms in novos_valores:
                atual_icms_bruto = novos_valores[col_icms]
                if _esta_vazio_ou_zerado(atual_icms_bruto):
                    alvo_icms = _formatar_aliquota_icms_layout(
                        aliq_icms_padrao, importacao.layout
                    )
                    if atual_icms_bruto.strip() != alvo_icms:
                        novos_valores[col_icms] = alvo_icms
                        alteracoes.append(
                            AlteracaoLote(
                                linha=linha_bruta.numero_linha,
                                codigo_produto=codigo_prod,
                                coluna=col_icms,
                                valor_anterior=atual_icms_bruto,
                                valor_novo=alvo_icms,
                                motivo=(
                                    f"ICMS padrão {uf_icms_norm} ({aliq_icms_padrao:.2f}%) "
                                    "para CRT 3 + CST 000"
                                ),
                            )
                        )

        if "ICMSVENDA" in novos_valores:
            atual_icms = novos_valores["ICMSVENDA"]
            if atual_icms.strip():
                icms_dec, icms_erro = normalizar_icms_venda(atual_icms)
                if icms_erro is None and icms_dec is not None:
                    icms_fmt = f"{icms_dec:.2f}"
                    if atual_icms != icms_fmt:
                        novos_valores["ICMSVENDA"] = icms_fmt
                        alteracoes.append(
                            AlteracaoLote(
                                linha=linha_bruta.numero_linha,
                                codigo_produto=codigo_prod,
                                coluna="ICMSVENDA",
                                valor_anterior=atual_icms,
                                valor_novo=icms_fmt,
                                motivo="Normalização decimal de ICMSVENDA",
                            )
                        )

        if opts.preencher_aliquotas_pis_cofins and r004_vigente:
            for col_cst, col_aliq in _PARES_CST_ALIQ_PIS_COFINS:
                if col_aliq not in novos_valores:
                    continue
                cst_atual = novos_valores.get(col_cst, "").strip()
                esperada = _aliquota_pis_cofins_esperada(
                    col_aliq, cst_atual, crt_enum, regime_enum, cat
                )
                if esperada is None:
                    continue
                alvo_fmt = f"{esperada:.2f}"
                if usar_virgula:
                    alvo_fmt = alvo_fmt.replace(".", ",")
                atual = novos_valores[col_aliq]
                if atual.strip() != alvo_fmt:
                    novos_valores[col_aliq] = alvo_fmt
                    alteracoes.append(
                        AlteracaoLote(
                            linha=linha_bruta.numero_linha,
                            codigo_produto=codigo_prod,
                            coluna=col_aliq,
                            valor_anterior=atual,
                            valor_novo=alvo_fmt,
                            motivo=f"R-004 ({rotulo_reg} / CST {cst_atual})",
                        )
                    )

        if opts.formatar_pis_cofins_virgula_bmweb:
            for col in _COLUNAS_PIS_COFINS_ALIQ:
                if col not in novos_valores:
                    continue
                atual = novos_valores[col]
                convertido = _formatar_decimal_com_virgula(atual)
                if convertido != atual:
                    novos_valores[col] = convertido
                    alteracoes.append(
                        AlteracaoLote(
                            linha=linha_bruta.numero_linha,
                            codigo_produto=codigo_prod,
                            coluna=col,
                            valor_anterior=atual,
                            valor_novo=convertido,
                            motivo=f"Formatação {importacao.layout.value}: vírgula decimal em PIS/COFINS",
                        )
                    )

        linhas_corrigidas.append(
            LinhaBruta(numero_linha=linha_bruta.numero_linha, valores=novos_valores)
        )

    return ResultadoCorrecaoLote(
        layout=importacao.layout,
        cabecalho=importacao.cabecalho,
        linhas_corrigidas=tuple(linhas_corrigidas),
        alteracoes=tuple(alteracoes),
        celulas_especificas_preservadas=preservadas,
    )


def gerar_texto_planilha_corrigida_csv(resultado: ResultadoCorrecaoLote) -> str:
    """Gera o texto CSV da planilha corrigida (separador ';', com neutralização de fórmula)."""
    buffer = io.StringIO(newline="")
    writer = csv.writer(buffer, delimiter=";", lineterminator="\n")
    writer.writerow(resultado.cabecalho)
    for linha in resultado.linhas_corrigidas:
        writer.writerow(
            [
                neutralizar_formula_csv(linha.valores.get(col, ""))
                for col in resultado.cabecalho
            ]
        )
    return buffer.getvalue()


def exportar_planilha_corrigida_csv(
    resultado: ResultadoCorrecaoLote,
    caminho_saida: str | Path,
) -> Path:
    """Exporta a planilha corrigida em .csv (UTF-8 com BOM, sem alterar a original)."""
    destino = Path(caminho_saida)
    destino.parent.mkdir(parents=True, exist_ok=True)
    conteudo = gerar_texto_planilha_corrigida_csv(resultado)
    destino.write_text(conteudo, encoding="utf-8-sig", newline="")
    return destino
