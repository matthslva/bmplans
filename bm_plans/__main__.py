"""Interface de linha de comando e inicialização da GUI do BM Plans."""

from __future__ import annotations

import argparse
import os
import sys
from datetime import date, datetime

from bm_plans import __version__
from bm_plans.correcao import (
    OpcoesCorrecaoLote,
    corrigir_em_lote,
    exportar_planilha_corrigida_csv,
)
from bm_plans.erros import BMPlansError
from bm_plans.importacao import importar_csv
from bm_plans.normalizacao import normalizar_importacao
from bm_plans.normalizacao.conversores import normalizar_icms_venda
from bm_plans.relatorio import exportar_relatorio_csv
from bm_plans.validacao import UF_PADRAO, validar_registros


def _parse_data_referencia(texto: str) -> date:
    """Aceita datas nos formatos brasileiros (DD/MM/AAAA) ou ISO (AAAA-MM-DD)."""
    valor = texto.strip()
    for fmt in ("%d/%m/%Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(valor, fmt).date()
        except ValueError:
            continue
    raise ValueError(
        f"Data de referência inválida: '{texto}'. Use DD/MM/AAAA ou AAAA-MM-DD."
    )


def main(argv: list[str] | None = None) -> int:
    # Em executáveis --windowed no Windows, stdout/stderr podem ser None.
    if sys.stdout is None:
        sys.stdout = open(os.devnull, "w", encoding="utf-8")  # noqa: SIM115
    if sys.stderr is None:
        sys.stderr = open(os.devnull, "w", encoding="utf-8")  # noqa: SIM115

    parser = argparse.ArgumentParser(
        prog="bm_plans",
        description="Validador local de planilhas CSV de classificação fiscal (BMWEB e DATACASH).",
    )
    parser.add_argument(
        "arquivo",
        nargs="?",
        help="Caminho para o arquivo .csv de entrada (omita para abrir a interface gráfica).",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"BM Plans v{__version__}",
        help="Exibe a versão atual do BM Plans e encerra.",
    )
    parser.add_argument(
        "--gui",
        action="store_true",
        help="Abre a interface gráfica local do BM Plans.",
    )
    parser.add_argument(
        "--crt",
        type=int,
        choices=(1, 2, 3),
        help="Código de Regime Tributário (1=Simples, 2=Simples Excesso, 3=Normal).",
    )
    parser.add_argument(
        "--regime-normal",
        choices=("presumido", "real"),
        help="Subtipo do CRT 3 para R-004: 'presumido' (0,65%%/3,00%%) ou 'real' (1,65%%/7,60%%).",
    )
    parser.add_argument(
        "--data-referencia",
        help="Data de referência obrigatória para validação (DD/MM/AAAA ou AAAA-MM-DD).",
    )
    parser.add_argument(
        "--saida",
        help="Caminho do arquivo .csv de saída com o relatório de inconsistências.",
    )
    parser.add_argument(
        "--corrigir-saida",
        help="Aplica correção em lote (R-006 + vírgula BMWEB) e exporta a planilha corrigida em .csv.",
    )
    parser.add_argument(
        "--preencher-aliquotas-pis-cofins",
        action="store_true",
        help="Na correção em lote, preenche automaticamente PISDEBITO/COFINSDEBITO/PISCREDITO/COFINSCREDITO (R-004).",
    )
    parser.add_argument(
        "--uf",
        default=UF_PADRAO,
        help="UF para alíquota interna padrão de ICMS em CRT 3 + CST 000 (padrão: PE = 20.50%%).",
    )
    parser.add_argument(
        "--aliquota-icms-padrao",
        help="Sobrescreve a alíquota interna padrão de ICMS (%%) para CRT 3 + CST 000 (ex.: 20.50).",
    )
    parser.add_argument(
        "--sem-icms-cst000",
        action="store_true",
        help="Desativa o preenchimento automático de ICMSVENDA/ALIQECF para CRT 3 + CST 000 na correção em lote.",
    )
    args = parser.parse_args(argv)

    if args.gui or args.arquivo is None:
        from bm_plans.interface import iniciar_interface

        iniciar_interface()
        return 0

    if (args.crt is None) != (args.data_referencia is None):
        print(
            "Erro: para executar a validação fiscal, informe ambos --crt e --data-referencia.",
            file=sys.stderr,
        )
        return 2

    try:
        importacao = importar_csv(args.arquivo)
        normalizacao = normalizar_importacao(importacao)
    except BMPlansError as exc:
        print(f"Erro: {exc}", file=sys.stderr)
        return 1

    print(f"Layout detectado: {normalizacao.layout.value}")
    print(f"Codificação: {importacao.codificacao}")
    print(f"Registros normalizados: {len(normalizacao.registros)}")
    if normalizacao.colunas_ausentes:
        print(f"Colunas ausentes: {', '.join(normalizacao.colunas_ausentes)}")
    if normalizacao.colunas_desconhecidas:
        print(
            f"Colunas desconhecidas: {', '.join(normalizacao.colunas_desconhecidas)}"
        )
    print(f"Erros de normalização: {len(normalizacao.erros)}")

    if args.crt is not None and args.data_referencia is not None:
        try:
            data_ref = _parse_data_referencia(args.data_referencia)
            validacao = validar_registros(
                normalizacao,
                crt=args.crt,
                data_referencia=data_ref,
                regime_normal=args.regime_normal,
            )
        except (BMPlansError, ValueError) as exc:
            print(f"Erro: {exc}", file=sys.stderr)
            return 1

        print(f"Versão das regras: {validacao.versao_regras}")
        print(f"Data de referência: {validacao.data_referencia.isoformat()}")
        crt_desc = f"{validacao.crt.value}"
        if validacao.regime_normal is not None:
            crt_desc += f" ({validacao.regime_normal.value})"
        print(f"CRT: {crt_desc}")
        print(f"Regras aplicadas: {', '.join(validacao.regras_aplicadas) or 'nenhuma'}")
        print(
            f"Apontamentos: {len(validacao.erros)} "
            f"(erros={validacao.total_erros}, alertas={validacao.total_alertas})"
        )

        if args.saida:
            destino = exportar_relatorio_csv(validacao, args.saida)
            print(f"Relatório CSV gerado em: {destino}")

        if args.corrigir_saida:
            aliq_icms_cli = None
            if args.aliquota_icms_padrao:
                aliq_icms_cli, err_icms = normalizar_icms_venda(
                    args.aliquota_icms_padrao
                )
                if err_icms is not None:
                    print(f"Erro: {err_icms}", file=sys.stderr)
                    return 1
            try:
                correcao = corrigir_em_lote(
                    importacao,
                    normalizacao,
                    crt=args.crt,
                    data_referencia=data_ref,
                    regime_normal=args.regime_normal,
                    opcoes=OpcoesCorrecaoLote(
                        preencher_aliquotas_pis_cofins=args.preencher_aliquotas_pis_cofins,
                        preencher_aliquota_icms_cst000=not args.sem_icms_cst000,
                        uf_icms=args.uf,
                        aliquota_icms_padrao=aliq_icms_cli,
                    ),
                )
            except (BMPlansError, ValueError) as exc:
                print(f"Erro: {exc}", file=sys.stderr)
                return 1
            destino_corr = exportar_planilha_corrigida_csv(
                correcao, args.corrigir_saida
            )
            print(
                f"Planilha corrigida gerada em: {destino_corr} "
                f"({len(correcao.alteracoes)} alterações)"
            )

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
