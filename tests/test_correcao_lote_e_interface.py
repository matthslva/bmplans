"""Testes automatizados da R-006, correção em lote, resumo categorizado e interface."""

from __future__ import annotations

import csv
import tempfile
import unittest
from datetime import date
from decimal import Decimal
from pathlib import Path

from bm_plans import (
    ALIQUOTAS_ICMS_INTERNA_POR_UF,
    CRT,
    UF_PADRAO,
    CategoriaApontamento,
    Gravidade,
    OpcoesCorrecaoLote,
    RegimeNormalTipo,
    __version__,
    carregar_catalogo,
    comparar_com_modelo,
    corrigir_em_lote,
    exportar_planilha_corrigida_csv,
    normalizar_importacao,
    validar_registros,
)
from bm_plans.importacao import COLUNAS_BMWEB, COLUNAS_DATACASH, importar_texto_csv

_DATA_REF = date(2026, 12, 30)
_PASTA_PROJETO = Path(__file__).resolve().parents[1]


class TestRegraR006ECorrecaoLote(unittest.TestCase):
    def test_r006_alerta_e_correcao_bmweb_crt3_com_virgula_pis_cofins(self) -> None:
        # Linha 2: CST=60 (ST) com CFOPs de Normal (1102/2102/5102/6102) e PIS/COFINS com ponto
        # Linha 3: CST=00 (Normal) com CFOP específico de ativo (1604/5604) que deve ser preservado
        csv_bmweb = (
            ";".join(COLUNAS_BMWEB)
            + "\n"
            + "1;0001;PROD ST;22030000;2200100;0;60;500;0.00;50;01;50;01;"
            + "1102;2102;5102;6102;GERAL;FAM;SEC;1.65;7.60;0.65;3.00;000001\n"
            + "2;0002;ATIVO IMOB;84713012;;0;00;102;18.00;50;01;50;01;"
            + "1604;2102;5604;6102;GERAL;FAM;SEC;0.00;0.00;0.00;0.00;000001\n"
        )
        imp = importar_texto_csv(csv_bmweb)
        norm = normalizar_importacao(imp)

        val = validar_registros(norm, crt=CRT.REGIME_NORMAL, data_referencia=_DATA_REF)
        alertas_r6 = [e for e in val.erros if e.id_regra == "R-006"]
        self.assertEqual(len(alertas_r6), 4)
        self.assertTrue(all(e.linha == 2 and e.gravidade is Gravidade.ALERTA for e in alertas_r6))

        # Resumo categorizado deve classificar R-006 em Fiscais
        resumo = val.resumo_por_categoria()
        self.assertEqual(resumo[CategoriaApontamento.FISCAL]["alertas"], 4)

        # Correção em lote padrão (preserva operações específicas)
        corr = corrigir_em_lote(imp, norm, crt=CRT.REGIME_NORMAL, data_referencia=_DATA_REF)
        self.assertEqual(corr.celulas_especificas_preservadas, 2)  # 1604 e 5604

        l2 = corr.linhas_corrigidas[0].valores
        self.assertEqual(l2["CFOPEI"], "1403")
        self.assertEqual(l2["CFOPEE"], "2403")
        self.assertEqual(l2["CFOPSI"], "5405")
        self.assertEqual(l2["CFOPSE"], "6403")
        self.assertEqual(l2["PISCREDITO"], "1,65")
        self.assertEqual(l2["COFINSCREDITO"], "7,60")
        self.assertEqual(l2["PISDEBITO"], "0,65")
        self.assertEqual(l2["COFINSDEBITO"], "3,00")

        l3 = corr.linhas_corrigidas[1].valores
        self.assertEqual(l3["CFOPEI"], "1604")
        self.assertEqual(l3["CFOPSI"], "5604")
        self.assertEqual(l3["PISCREDITO"], "0,00")

        # Original não foi mutado
        self.assertEqual(imp.linhas[0].valores["CFOPEI"], "1102")
        self.assertEqual(imp.linhas[0].valores["PISCREDITO"], "1.65")

        # Exportação CSV preservando vírgulas e cabeçalho BMWEB
        with tempfile.TemporaryDirectory() as tmpdir:
            saida = Path(tmpdir) / "bmweb_corrigida.csv"
            exportar_planilha_corrigida_csv(corr, saida)
            with saida.open("r", encoding="utf-8-sig", newline="") as f:
                rows = list(csv.DictReader(f, delimiter=";"))
            self.assertEqual(rows[0]["CFOPEI"], "1403")
            self.assertEqual(rows[0]["PISCREDITO"], "1,65")
            self.assertEqual(rows[0]["COFINSDEBITO"], "3,00")

    def test_correcao_crt1_datacash_e_opcao_6404(self) -> None:
        csv_dc = (
            ";".join(COLUNAS_DATACASH)
            + ";\n"
            + "10;0010;PROD ST SN;22030000;060;500;FF;70;04;70;04;0;0;0;0;"
            + "1102;2102;5102;6102;104;GERAL;2200100;000001;\n"
        )
        imp = importar_texto_csv(csv_dc)
        norm = normalizar_importacao(imp)

        corr = corrigir_em_lote(
            imp,
            norm,
            crt=CRT.SIMPLES_NACIONAL,
            data_referencia=_DATA_REF,
            opcoes=OpcoesCorrecaoLote(usar_6404_para_st_interestadual=True),
        )
        vals = corr.linhas_corrigidas[0].valores
        self.assertEqual(vals["CFOPEI"], "1403")
        self.assertEqual(vals["CFOPEE"], "2403")
        self.assertEqual(vals["CFOPSI"], "5405")
        self.assertEqual(vals["CFOPSE"], "6404")

    def test_sobrescrever_operacoes_especificas_quando_confirmado(self) -> None:
        csv_bmweb = (
            ";".join(COLUNAS_BMWEB)
            + "\n"
            + "1;0001;PROD PROPRIA;22030000;;0;00;102;18.00;50;01;50;01;"
            + "1101;2101;5101;6101;GERAL;FAM;SEC;0.00;0.00;0.00;0.00;000001\n"
        )
        imp = importar_texto_csv(csv_bmweb)
        norm = normalizar_importacao(imp)

        corr_sobrescreve = corrigir_em_lote(
            imp,
            norm,
            crt=CRT.REGIME_NORMAL,
            data_referencia=_DATA_REF,
            opcoes=OpcoesCorrecaoLote(sobrescrever_operacoes_especificas=True),
        )
        vals = corr_sobrescreve.linhas_corrigidas[0].valores
        self.assertEqual(vals["CFOPEI"], "1102")
        self.assertEqual(vals["CFOPSI"], "5102")

    def test_r006_respeita_vigencia_na_correcao_em_lote(self) -> None:
        csv_bmweb = (
            ";".join(COLUNAS_BMWEB)
            + "\n"
            + "1;0001;PROD ST;22030000;;0;60;500;0.00;50;01;50;01;"
            + "1102;2102;5102;6102;GERAL;FAM;SEC;0;0;0;0;000001\n"
        )
        imp = importar_texto_csv(csv_bmweb)
        norm = normalizar_importacao(imp)
        corr_fora = corrigir_em_lote(
            imp,
            norm,
            crt=CRT.REGIME_NORMAL,
            data_referencia=date(2025, 12, 31),
        )
        self.assertEqual(corr_fora.linhas_corrigidas[0].valores["CFOPEI"], "1102")

    def test_preserva_cfop_uso_e_consumo_556(self) -> None:
        csv_bmweb = (
            ";".join(COLUNAS_BMWEB)
            + "\n"
            + "1;0001;USO E CONSUMO;22030000;;0;60;500;0.00;50;01;50;01;"
            + "1556;2556;5102;6102;GERAL;FAM;SEC;0;0;0;0;000001\n"
        )
        imp = importar_texto_csv(csv_bmweb)
        norm = normalizar_importacao(imp)

        val = validar_registros(norm, crt=CRT.REGIME_NORMAL, data_referencia=_DATA_REF)
        r6_cols = {e.coluna for e in val.erros if e.id_regra == "R-006"}
        self.assertEqual(r6_cols, {"CFOPSI", "CFOPSE"})

        corr = corrigir_em_lote(imp, norm, crt=CRT.REGIME_NORMAL, data_referencia=_DATA_REF)
        vals = corr.linhas_corrigidas[0].valores
        self.assertEqual(vals["CFOPEI"], "1556")
        self.assertEqual(vals["CFOPEE"], "2556")
        self.assertEqual(vals["CFOPSI"], "5405")
        self.assertEqual(vals["CFOPSE"], "6403")
        self.assertEqual(corr.celulas_especificas_preservadas, 2)

    def test_correcao_estrutural_zeros_a_esquerda_bmweb_e_datacash(self) -> None:
        csv_bmweb = (
            ";".join(COLUNAS_BMWEB)
            + "\n"
            + "1;0001;PROD CURTO;2102000;17053;0;0;102;18.00;50;1;50;1;"
            + "1102;2102;5102;6102;GERAL;FAM;SEC;0;0;0;0;000001\n"
            + "2;0002;NCM ZEROS;000;;0;00;102;18.00;50;01;50;01;"
            + "1102;2102;5102;6102;GERAL;FAM;SEC;0;0;0;0;000001\n"
        )
        imp_b = importar_texto_csv(csv_bmweb)
        corr_b = corrigir_em_lote(
            imp_b,
            normalizar_importacao(imp_b),
            crt=CRT.REGIME_NORMAL,
            data_referencia=_DATA_REF,
            opcoes=OpcoesCorrecaoLote(aplicar_matriz_cfop_r006=False),
        )
        v1 = corr_b.linhas_corrigidas[0].valores
        self.assertEqual(v1["CODIGONCM"], "02102000")
        self.assertEqual(v1["CEST"], "0017053")
        self.assertEqual(v1["CST"], "00")
        self.assertEqual(v1["CSTPISSAIDA"], "01")
        self.assertEqual(v1["CSTCOFINSSAIDA"], "01")
        # NCM só com zeros não é mascarado para 00000000
        self.assertEqual(corr_b.linhas_corrigidas[1].valores["CODIGONCM"], "000")

        csv_dc = (
            ";".join(COLUNAS_DATACASH)
            + ";\n"
            + "10;0010;PROD DC;2102000;60;500;FF;70;1;70;1;0;0;0;0;"
            + "1403;2403;5405;6403;104;GERAL;17053;000001;\n"
        )
        imp_d = importar_texto_csv(csv_dc)
        corr_d = corrigir_em_lote(
            imp_d,
            normalizar_importacao(imp_d),
            crt=CRT.REGIME_NORMAL,
            data_referencia=_DATA_REF,
            opcoes=OpcoesCorrecaoLote(aplicar_matriz_cfop_r006=False),
        )
        vd = corr_d.linhas_corrigidas[0].valores
        self.assertEqual(vd["CODIGONCM"], "02102000")
        self.assertEqual(vd["CEST"], "0017053")
        self.assertEqual(vd["CST"], "060")
        self.assertEqual(vd["CSTPISSAIDA"], "01")

    def test_comparacao_com_modelo(self) -> None:
        modelo = importar_texto_csv(";".join(COLUNAS_BMWEB) + "\n")
        cliente = importar_texto_csv(
            ";".join([c for c in COLUNAS_BMWEB if c != "SECAO"] + ["EXTRA_COL"]) + "\n"
        )
        comp = comparar_com_modelo(modelo, cliente)
        self.assertTrue(comp.layouts_compativeis)
        self.assertEqual(comp.colunas_faltantes_no_cliente, ("SECAO",))
        self.assertEqual(comp.colunas_extras_no_cliente, ("EXTRA_COL",))

    def test_preenchimento_aliquotas_pis_cofins_crt1_e_crt2(self) -> None:
        csv_bmweb = (
            ";".join(COLUNAS_BMWEB)
            + "\n"
            + "1;0001;PROD SN;22030000;;0;00;102;18.00;70;49;70;49;"
            + "1102;2102;5102;6102;GERAL;FAM;SEC;1.65;7.60;0.65;3.00;000001\n"
            + "2;0002;CST INVALIDO;22030000;;0;00;102;18.00;01;50;01;50;"
            + "1102;2102;5102;6102;GERAL;FAM;SEC;1.23;4.56;2.34;5.67;000001\n"
        )
        imp = importar_texto_csv(csv_bmweb)
        norm = normalizar_importacao(imp)

        for crt in (CRT.SIMPLES_NACIONAL, CRT.SIMPLES_EXCESSO):
            corr = corrigir_em_lote(
                imp,
                norm,
                crt=crt,
                data_referencia=_DATA_REF,
                opcoes=OpcoesCorrecaoLote(
                    aplicar_matriz_cfop_r006=False,
                    preencher_aliquotas_pis_cofins=True,
                ),
            )
            l1 = corr.linhas_corrigidas[0].valores
            self.assertEqual(l1["PISDEBITO"], "0,00")
            self.assertEqual(l1["COFINSDEBITO"], "0,00")
            self.assertEqual(l1["PISCREDITO"], "0,00")
            self.assertEqual(l1["COFINSCREDITO"], "0,00")

            # Linha 2 tem CSTs incompatíveis com entrada/saída: não sobrescreve alíquotas
            l2 = corr.linhas_corrigidas[1].valores
            self.assertEqual(l2["PISDEBITO"], "2,34")
            self.assertEqual(l2["COFINSDEBITO"], "5,67")
            self.assertEqual(l2["PISCREDITO"], "1,23")
            self.assertEqual(l2["COFINSCREDITO"], "4,56")

    def test_preenchimento_aliquotas_pis_cofins_crt3_presumido_bmweb(self) -> None:
        csv_bmweb = (
            ";".join(COLUNAS_BMWEB)
            + "\n"
            + "1;0001;TRIB PRESUMIDO;22030000;;0;00;102;18.00;70;1;70;1;"
            + "1102;2102;5102;6102;GERAL;FAM;SEC;1.65;7.60;;0.00;000001\n"
            + "2;0002;MONO PRESUMIDO;22030000;;0;00;102;18.00;70;04;70;06;"
            + "1102;2102;5102;6102;GERAL;FAM;SEC;0.65;3.00;0.65;3.00;000001\n"
            + "3;0003;DIF PRESUMIDO;22030000;;0;00;102;18.00;50;02;50;02;"
            + "1102;2102;5102;6102;GERAL;FAM;SEC;1.20;5.50;2.10;9.65;000001\n"
        )
        imp = importar_texto_csv(csv_bmweb)
        norm = normalizar_importacao(imp)

        corr = corrigir_em_lote(
            imp,
            norm,
            crt=CRT.REGIME_NORMAL,
            regime_normal=RegimeNormalTipo.LUCRO_PRESUMIDO,
            data_referencia=_DATA_REF,
            opcoes=OpcoesCorrecaoLote(
                aplicar_matriz_cfop_r006=False,
                preencher_zeros_esquerda=True,
                preencher_aliquotas_pis_cofins=True,
            ),
        )
        # Linha 1: CST '1' -> '01' via zeros à esquerda e preenche 0,65 / 3,00; entrada 70 -> 0,00
        l1 = corr.linhas_corrigidas[0].valores
        self.assertEqual(l1["CSTPISSAIDA"], "01")
        self.assertEqual(l1["PISDEBITO"], "0,65")
        self.assertEqual(l1["COFINSDEBITO"], "3,00")
        self.assertEqual(l1["PISCREDITO"], "0,00")
        self.assertEqual(l1["COFINSCREDITO"], "0,00")

        # Linha 2: CSTs 04 e 06 -> 0,00
        l2 = corr.linhas_corrigidas[1].valores
        self.assertEqual(l2["PISDEBITO"], "0,00")
        self.assertEqual(l2["COFINSDEBITO"], "0,00")
        self.assertEqual(l2["PISCREDITO"], "0,00")
        self.assertEqual(l2["COFINSCREDITO"], "0,00")

        # Linha 3: CST 02 (alíquota diferenciada) e entrada 50 não são sobrescritos no Presumido
        l3 = corr.linhas_corrigidas[2].valores
        self.assertEqual(l3["PISDEBITO"], "2,10")
        self.assertEqual(l3["COFINSDEBITO"], "9,65")
        self.assertEqual(l3["PISCREDITO"], "1,20")
        self.assertEqual(l3["COFINSCREDITO"], "5,50")

        # Sem duplicidade de AlteracaoLote para a mesma célula na linha 1
        chaves_l1 = [(a.linha, a.coluna) for a in corr.alteracoes if a.linha == 2]
        self.assertEqual(len(chaves_l1), len(set(chaves_l1)))

    def test_preenchimento_aliquotas_pis_cofins_crt3_real_bmweb_e_datacash(self) -> None:
        csv_bmweb = (
            ";".join(COLUNAS_BMWEB)
            + "\n"
            + "1;0001;TRIB REAL;22030000;;0;00;102;18.00;50;01;56;01;"
            + "1102;2102;5102;6102;GERAL;FAM;SEC;0.00;0.00;0.65;3.00;000001\n"
            + "2;0002;ISENTO REAL;22030000;;0;00;102;18.00;73;07;75;09;"
            + "1102;2102;5102;6102;GERAL;FAM;SEC;1.65;7.60;1.65;7.60;000001\n"
        )
        imp_b = importar_texto_csv(csv_bmweb)
        corr_b = corrigir_em_lote(
            imp_b,
            normalizar_importacao(imp_b),
            crt=CRT.REGIME_NORMAL,
            regime_normal=RegimeNormalTipo.LUCRO_REAL,
            data_referencia=_DATA_REF,
            opcoes=OpcoesCorrecaoLote(
                aplicar_matriz_cfop_r006=False,
                preencher_aliquotas_pis_cofins=True,
            ),
        )
        l1 = corr_b.linhas_corrigidas[0].valores
        self.assertEqual(l1["PISDEBITO"], "1,65")
        self.assertEqual(l1["COFINSDEBITO"], "7,60")
        self.assertEqual(l1["PISCREDITO"], "1,65")
        self.assertEqual(l1["COFINSCREDITO"], "7,60")

        l2 = corr_b.linhas_corrigidas[1].valores
        self.assertEqual(l2["PISDEBITO"], "0,00")
        self.assertEqual(l2["COFINSDEBITO"], "0,00")
        self.assertEqual(l2["PISCREDITO"], "0,00")
        self.assertEqual(l2["COFINSCREDITO"], "0,00")

        # DATACASH também exporta alíquotas PIS/COFINS com vírgula decimal (evita erro de float pt-BR)
        csv_dc = (
            ";".join(COLUNAS_DATACASH)
            + ";\n"
            + "10;0010;PROD DC REAL;22030000;000;102;18;50;01;50;01;0.00;0.00;0.00;0.00;"
            + "1102;2102;5102;6102;0;GERAL;;000001;\n"
            + "11;0011;PROD DC ISENTO;22030000;060;500;FF;70;04;70;04;0.00;0.00;0.00;0.00;"
            + "1403;2403;5405;6403;104;GERAL;2200100;000001;\n"
        )
        imp_d = importar_texto_csv(csv_dc)
        corr_d = corrigir_em_lote(
            imp_d,
            normalizar_importacao(imp_d),
            crt=CRT.REGIME_NORMAL,
            regime_normal="real",
            data_referencia=_DATA_REF,
            opcoes=OpcoesCorrecaoLote(
                aplicar_matriz_cfop_r006=False,
                preencher_aliquotas_pis_cofins=True,
            ),
        )
        vd = corr_d.linhas_corrigidas[0].valores
        self.assertEqual(vd["PISDEBITO"], "1,65")
        self.assertEqual(vd["COFINSDEBITO"], "7,60")
        self.assertEqual(vd["PISCREDITO"], "1,65")
        self.assertEqual(vd["COFINSCREDITO"], "7,60")

        vd2 = corr_d.linhas_corrigidas[1].valores
        self.assertEqual(vd2["PISDEBITO"], "0,00")
        self.assertEqual(vd2["COFINSDEBITO"], "0,00")
        self.assertEqual(vd2["PISCREDITO"], "0,00")
        self.assertEqual(vd2["COFINSCREDITO"], "0,00")

        # Mesmo com preencher_aliquotas_pis_cofins=False, DATACASH converte '0.00' para '0,00'
        corr_d_virgula = corrigir_em_lote(
            imp_d,
            normalizar_importacao(imp_d),
            crt=CRT.REGIME_NORMAL,
            data_referencia=_DATA_REF,
            opcoes=OpcoesCorrecaoLote(
                aplicar_matriz_cfop_r006=False,
                preencher_aliquotas_pis_cofins=False,
            ),
        )
        vd_v = corr_d_virgula.linhas_corrigidas[0].valores
        self.assertEqual(vd_v["PISDEBITO"], "0,00")
        self.assertEqual(vd_v["COFINSDEBITO"], "0,00")
        self.assertEqual(vd_v["PISCREDITO"], "0,00")
        self.assertEqual(vd_v["COFINSCREDITO"], "0,00")

    def test_preenchimento_aliquotas_respeita_vigencia_r004(self) -> None:
        csv_bmweb = (
            ";".join(COLUNAS_BMWEB)
            + "\n"
            + "1;0001;FORA VIG;22030000;;0;00;102;18.00;50;01;50;01;"
            + "1102;2102;5102;6102;GERAL;FAM;SEC;0,00;0,00;0,00;0,00;000001\n"
        )
        imp = importar_texto_csv(csv_bmweb)
        corr = corrigir_em_lote(
            imp,
            normalizar_importacao(imp),
            crt=CRT.REGIME_NORMAL,
            regime_normal=RegimeNormalTipo.LUCRO_REAL,
            data_referencia=date(2025, 12, 31),
            opcoes=OpcoesCorrecaoLote(
                aplicar_matriz_cfop_r006=False,
                preencher_aliquotas_pis_cofins=True,
            ),
        )
        self.assertEqual(corr.linhas_corrigidas[0].valores["PISDEBITO"], "0,00")

    def test_preenchimento_automatico_cfop_via_csosn_com_cfops_vazios(self) -> None:
        csv_bmweb = (
            ";".join(COLUNAS_BMWEB)
            + "\n"
            + "1;0001;PROD CSOSN 102;22030000;;0;;102;20,5;70;49;70;49;"
            + ";;;;GERAL;FAM;SEC;0;0;0;0;000001\n"
            + "2;0002;PROD CSOSN 500;22030000;;0;;500;0.00;70;49;70;49;"
            + ";;;;GERAL;FAM;SEC;0;0;0;0;000001\n"
        )
        imp = importar_texto_csv(csv_bmweb)
        norm = normalizar_importacao(imp)

        # CRT 1 (Simples Nacional) e também fallback em CRT 3 quando CST está vazio
        for crt in (CRT.SIMPLES_NACIONAL, CRT.REGIME_NORMAL):
            corr = corrigir_em_lote(imp, norm, crt=crt, data_referencia=_DATA_REF)
            l1 = corr.linhas_corrigidas[0].valores
            self.assertEqual(l1["CFOPEI"], "1102")
            self.assertEqual(l1["CFOPEE"], "2102")
            self.assertEqual(l1["CFOPSI"], "5102")
            self.assertEqual(l1["CFOPSE"], "6102")
            self.assertEqual(l1["ICMSVENDA"], "20.50")

            l2 = corr.linhas_corrigidas[1].valores
            self.assertEqual(l2["CFOPEI"], "1403")
            self.assertEqual(l2["CFOPEE"], "2403")
            self.assertEqual(l2["CFOPSI"], "5405")
            self.assertEqual(l2["CFOPSE"], "6403")

    def test_preenchimento_icms_cst000_crt3_bmweb_e_datacash(self) -> None:
        cat = carregar_catalogo(2026)
        self.assertEqual(len(cat.aliquotas_icms_uf), 27)
        self.assertEqual(cat.aliquota_icms_para_uf(UF_PADRAO), Decimal("20.50"))
        self.assertEqual(ALIQUOTAS_ICMS_INTERNA_POR_UF["PE"], Decimal("20.50"))

        # BMWEB: CST 000 (ORIGEM=0 + CST=00) vazio/zerado -> preenche 20.50 (PE);
        # linha 3 já tem 18.00 -> preserva; linha 4 CST 60 zerado -> não preenche;
        # linha 5 ORIGEM=1 + CST=00 (CST 100) zerado -> não preenche
        csv_bmweb = (
            ";".join(COLUNAS_BMWEB)
            + "\n"
            + "1;0001;CST000 VAZIO;22030000;;0;00;102;;50;01;50;01;"
            + "1102;2102;5102;6102;GERAL;FAM;SEC;0;0;0;0;000001\n"
            + "2;0002;CST000 ZERO;22030000;;0;00;102;0,00;50;01;50;01;"
            + "1102;2102;5102;6102;GERAL;FAM;SEC;0;0;0;0;000001\n"
            + "3;0003;CST000 PREENCH;22030000;;0;00;102;18.00;50;01;50;01;"
            + "1102;2102;5102;6102;GERAL;FAM;SEC;0;0;0;0;000001\n"
            + "4;0004;CST60 ZERO;22030000;;0;60;500;0.00;50;01;50;01;"
            + "1403;2403;5405;6403;GERAL;FAM;SEC;0;0;0;0;000001\n"
            + "5;0005;CST100 ZERO;22030000;;1;00;102;0.00;50;01;50;01;"
            + "1102;2102;5102;6102;GERAL;FAM;SEC;0;0;0;0;000001\n"
        )
        imp_b = importar_texto_csv(csv_bmweb)
        norm_b = normalizar_importacao(imp_b)

        # Padrão PE (20.50) em CRT 3
        corr_pe = corrigir_em_lote(imp_b, norm_b, crt=CRT.REGIME_NORMAL, data_referencia=_DATA_REF)
        self.assertEqual(corr_pe.linhas_corrigidas[0].valores["ICMSVENDA"], "20.50")
        self.assertEqual(corr_pe.linhas_corrigidas[1].valores["ICMSVENDA"], "20.50")
        self.assertEqual(corr_pe.linhas_corrigidas[2].valores["ICMSVENDA"], "18.00")
        self.assertEqual(corr_pe.linhas_corrigidas[3].valores["ICMSVENDA"], "0.00")
        self.assertEqual(corr_pe.linhas_corrigidas[4].valores["ICMSVENDA"], "0.00")

        # Sobrescrita de UF (SP = 18.00) e valor manual (22.00)
        corr_sp = corrigir_em_lote(
            imp_b,
            norm_b,
            crt=CRT.REGIME_NORMAL,
            data_referencia=_DATA_REF,
            opcoes=OpcoesCorrecaoLote(uf_icms="SP"),
        )
        self.assertEqual(corr_sp.linhas_corrigidas[0].valores["ICMSVENDA"], "18.00")

        corr_manual = corrigir_em_lote(
            imp_b,
            norm_b,
            crt=CRT.REGIME_NORMAL,
            data_referencia=_DATA_REF,
            opcoes=OpcoesCorrecaoLote(uf_icms="PE", aliquota_icms_padrao=Decimal("22.00")),
        )
        self.assertEqual(corr_manual.linhas_corrigidas[0].valores["ICMSVENDA"], "22.00")

        # Em CRT 1 (Simples Nacional), não preenche ICMSVENDA
        corr_sn = corrigir_em_lote(imp_b, norm_b, crt=CRT.SIMPLES_NACIONAL, data_referencia=_DATA_REF)
        self.assertEqual(corr_sn.linhas_corrigidas[0].valores["ICMSVENDA"], "")

        # DATACASH: CST=000 com ALIQECF='0000' ou '' -> preenche '2050' (PE) ou '1800' (SP)
        csv_dc = (
            ";".join(COLUNAS_DATACASH)
            + ";\n"
            + "10;0010;DC CST000 ZERO;22030000;000;102;0000;50;01;50;01;0;0;0;0;"
            + "1102;2102;5102;6102;0;GERAL;;000001;\n"
            + "11;0011;DC CST000 VAZIO;22030000;000;102;;50;01;50;01;0;0;0;0;"
            + "1102;2102;5102;6102;0;GERAL;;000001;\n"
            + "12;0012;DC CST000 1200;22030000;000;102;1200;50;01;50;01;0;0;0;0;"
            + "1102;2102;5102;6102;0;GERAL;;000001;\n"
            + "13;0013;DC CST060 FF;22030000;060;500;FF;70;04;70;04;0;0;0;0;"
            + "1403;2403;5405;6403;104;GERAL;2200100;000001;\n"
        )
        imp_d = importar_texto_csv(csv_dc)
        norm_d = normalizar_importacao(imp_d)
        corr_dc = corrigir_em_lote(imp_d, norm_d, crt=CRT.REGIME_NORMAL, data_referencia=_DATA_REF)
        self.assertEqual(corr_dc.linhas_corrigidas[0].valores["ALIQECF"], "2050")
        self.assertEqual(corr_dc.linhas_corrigidas[1].valores["ALIQECF"], "2050")
        self.assertEqual(corr_dc.linhas_corrigidas[2].valores["ALIQECF"], "1200")
        self.assertEqual(corr_dc.linhas_corrigidas[3].valores["ALIQECF"], "FF")


class TestAssetsEInterface(unittest.TestCase):
    def test_icones_gerados_a_partir_da_logo(self) -> None:
        ico = _PASTA_PROJETO / "assets" / "logo.ico"
        png = _PASTA_PROJETO / "assets" / "logo.png"
        self.assertTrue(ico.is_file() and ico.stat().st_size > 0)
        self.assertTrue(png.is_file() and png.stat().st_size > 0)

    def test_instancia_interface_tkinter_sem_erros(self) -> None:
        import tkinter as tk
        from bm_plans.interface import BMPlansApp
        from bm_plans.interface.app import COR_ERRO, COR_LARANJA, COR_ROXO, COR_SUCESSO, cor_visor_card

        # Cores dos visores de cards por categoria e severidade
        self.assertEqual(cor_visor_card("Estruturais", 2, 0), COR_ERRO)
        self.assertEqual(cor_visor_card("Fiscais", 1, 0), COR_LARANJA)
        self.assertEqual(cor_visor_card("Tributários", 3, 1), COR_ROXO)
        self.assertEqual(cor_visor_card("Estruturais", 0, 0), COR_SUCESSO)

        try:
            app = BMPlansApp()
        except tk.TclError:
            self.skipTest("Ambiente sem display gráfico disponível para Tkinter.")
            return
        try:
            app.withdraw()
            app.update_idletasks()
            self.assertEqual(__version__, "0.2.0")
            self.assertIn(f"BM Plans v{__version__}", app.title())
            self.assertIn("Estruturais", app._cards_vars)
            self.assertIn("Fiscais", app._cards_vars)
            self.assertIn("Tributários", app._cards_vars)
            self.assertIn("Estruturais", app._cards_val_labels)
            self.assertFalse(app._opcoes_lote_atuais().preencher_aliquotas_pis_cofins)
            app._var_opt_aliquotas_pis_cofins.set(True)
            self.assertTrue(app._opcoes_lote_atuais().preencher_aliquotas_pis_cofins)

            # Tela principal sem scroll externo e botão único de Configurações com engrenagem
            self.assertFalse(hasattr(app, "_main_canvas"))
            self.assertIn("\u2699", app._btn_configuracoes.cget("text"))

            # UF padrão PE (20.50%), troca de UF atualiza alíquota e permite edição manual
            self.assertEqual(app._var_uf_icms.get(), "PE")
            self.assertEqual(app._var_aliq_icms_padrao.get(), "20.50")
            app._var_uf_icms.set("SP")
            app._ao_mudar_uf()
            self.assertEqual(app._var_aliq_icms_padrao.get(), "18.00")
            app._var_aliq_icms_padrao.set("21.50")
            self.assertEqual(app._opcoes_lote_atuais().aliquota_icms_padrao, Decimal("21.50"))

            app._abrir_configuracoes()
            self.assertIsNotNone(app._janela_config)
            assert app._janela_config is not None
            self.assertTrue(app._janela_config.winfo_exists())
            app._janela_config.destroy()
        finally:
            app.destroy()


if __name__ == "__main__":
    unittest.main()
