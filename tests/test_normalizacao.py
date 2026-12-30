"""Testes unitários da camada de normalização e segurança de relatório."""

from __future__ import annotations

import unittest
from decimal import Decimal

from bm_plans.importacao import COLUNAS_BMWEB, COLUNAS_DATACASH, importar_texto_csv
from bm_plans.modelos import LayoutOrigem
from bm_plans.normalizacao import (
    normalizar_aliq_ecf,
    normalizar_codigo_texto,
    normalizar_decimal,
    normalizar_importacao,
    normalizar_origem_e_cst,
)
from bm_plans.relatorio import neutralizar_formula_csv


class TestConversores(unittest.TestCase):
    def test_normalizar_decimal_ponto_e_virgula(self) -> None:
        self.assertEqual(normalizar_decimal("20.50"), (Decimal("20.50"), None))
        self.assertEqual(normalizar_decimal("0,65"), (Decimal("0.65"), None))
        self.assertEqual(normalizar_decimal("1.234,56"), (Decimal("1234.56"), None))
        self.assertEqual(normalizar_decimal("1,234.56"), (Decimal("1234.56"), None))
        self.assertEqual(normalizar_decimal("3"), (Decimal("3"), None))
        self.assertEqual(normalizar_decimal("  "), (None, None))

    def test_normalizar_decimal_invalido(self) -> None:
        valor, erro = normalizar_decimal("ABC")
        self.assertIsNone(valor)
        self.assertIsNotNone(erro)

        valor_nan, erro_nan = normalizar_decimal("NaN")
        self.assertIsNone(valor_nan)
        self.assertIsNotNone(erro_nan)

    def test_normalizar_aliq_ecf(self) -> None:
        self.assertEqual(normalizar_aliq_ecf("1800"), (Decimal("18.00"), None, None))
        self.assertEqual(normalizar_aliq_ecf("2050"), (Decimal("20.50"), None, None))
        self.assertEqual(normalizar_aliq_ecf("0500"), (Decimal("5.00"), None, None))
        self.assertEqual(normalizar_aliq_ecf("0000"), (Decimal("0.00"), None, None))
        self.assertEqual(normalizar_aliq_ecf("FF"), (None, "FF", None))
        self.assertEqual(normalizar_aliq_ecf("ii"), (None, "II", None))
        self.assertEqual(normalizar_aliq_ecf("NN"), (None, "NN", None))
        self.assertEqual(normalizar_aliq_ecf(""), (None, None, None))

        aliq, sit, erro = normalizar_aliq_ecf("XX")
        self.assertIsNone(aliq)
        self.assertIsNone(sit)
        self.assertIsNotNone(erro)

    def test_normalizar_origem_e_cst(self) -> None:
        self.assertEqual(
            normalizar_origem_e_cst(LayoutOrigem.BMWEB, "2", "40"),
            ("2", "40"),
        )
        self.assertEqual(
            normalizar_origem_e_cst(LayoutOrigem.DATACASH, None, "240"),
            ("2", "40"),
        )
        self.assertEqual(
            normalizar_origem_e_cst(LayoutOrigem.DATACASH, None, "000"),
            ("0", "00"),
        )
        self.assertEqual(
            normalizar_origem_e_cst(LayoutOrigem.DATACASH, None, "60"),
            (None, "60"),
        )

    def test_normalizar_codigo_texto_preserva_zeros_e_remove_pontuacao(self) -> None:
        self.assertEqual(normalizar_codigo_texto("0210.20.00"), "02102000")
        self.assertEqual(normalizar_codigo_texto("00.170.53"), "0017053")
        self.assertEqual(normalizar_codigo_texto("5.102"), "5102")
        self.assertEqual(
            normalizar_codigo_texto("000000CREDITO", remover_pontuacao=False),
            "000000CREDITO",
        )


class TestNormalizadorCanonico(unittest.TestCase):
    def test_equivalencia_canonica_entre_bmweb_e_datacash(self) -> None:
        csv_bmweb = (
            ";".join(COLUNAS_BMWEB)
            + "\n"
            + "100;0000000000100;PRODUTO TESTE;0210.20.00;00.170.53;2;40;300;18.00;"
            + "50;01;50;01;1102;2102;5102;6102;GERAL;FAM A;SEC B;1.65;7.60;0.65;3.00;000001\n"
        )
        csv_datacash = (
            ";".join(COLUNAS_DATACASH)
            + ";\n"
            + "100;0000000000100;PRODUTO TESTE;02102000;240;300;1800;"
            + "50;01;50;01;1,65;7,60;0,65;3,00;1102;2102;5102;6102;104;GERAL;0017053;000001;\n"
        )

        norm_bmweb = normalizar_importacao(importar_texto_csv(csv_bmweb))
        norm_datacash = normalizar_importacao(importar_texto_csv(csv_datacash))

        self.assertEqual(norm_bmweb.erros, ())
        self.assertEqual(norm_datacash.erros, ())

        r_b = norm_bmweb.registros[0]
        r_d = norm_datacash.registros[0]

        self.assertEqual(r_b.codigo, r_d.codigo)
        self.assertEqual(r_b.ncm, r_d.ncm)
        self.assertEqual(r_b.cest, r_d.cest)
        self.assertEqual(r_b.origem, r_d.origem)
        self.assertEqual(r_b.cst_icms, r_d.cst_icms)
        self.assertEqual(r_b.csosn, r_d.csosn)
        self.assertEqual(r_b.aliquota_icms, r_d.aliquota_icms)
        self.assertEqual(r_b.aliquota_pis_credito, r_d.aliquota_pis_credito)
        self.assertEqual(r_b.aliquota_cofins_credito, r_d.aliquota_cofins_credito)
        self.assertEqual(r_b.aliquota_pis_debito, r_d.aliquota_pis_debito)
        self.assertEqual(r_b.aliquota_cofins_debito, r_d.aliquota_cofins_debito)
        self.assertEqual(r_b.cfop_saida_interna, r_d.cfop_saida_interna)
        self.assertEqual(r_b.cclasstrib, r_d.cclasstrib)

        # Campos específicos de cada layout
        self.assertEqual(r_b.familia, "FAM A")
        self.assertEqual(r_b.secao, "SEC B")
        self.assertIsNone(r_b.nat_receita_pis_cofins)
        self.assertIsNone(r_d.familia)
        self.assertIsNone(r_d.secao)
        self.assertEqual(r_d.nat_receita_pis_cofins, "104")

    def test_registra_erro_normalizacao_sem_interromper_lote(self) -> None:
        csv_bmweb = (
            ";".join(COLUNAS_BMWEB)
            + "\n"
            + "1;0001;OK;48181000;;0;00;102;INVALIDO;50;01;50;01;1102;2102;5102;6102;G;F;S;0;0;0;0;000001\n"
        )
        norm = normalizar_importacao(importar_texto_csv(csv_bmweb))
        self.assertEqual(len(norm.registros), 1)
        self.assertIsNone(norm.registros[0].aliquota_icms)
        self.assertEqual(len(norm.erros), 1)
        self.assertEqual(norm.erros[0].linha, 2)
        self.assertEqual(norm.erros[0].coluna, "ICMSVENDA")

    def test_determinismo_normalizacao(self) -> None:
        csv_datacash = (
            ";".join(COLUNAS_DATACASH)
            + ";\n"
            + "1;0001;PROD;30049046;060;500;FF;70;01;70;01;0;0;0,65;3;1102;2102;5102;6102;;G;1300100;000001;\n"
        )
        imp = importar_texto_csv(csv_datacash)
        self.assertEqual(normalizar_importacao(imp), normalizar_importacao(imp))

    def test_neutralizar_formula_csv(self) -> None:
        self.assertEqual(neutralizar_formula_csv("=SUM(A1:A2)"), "'=SUM(A1:A2)")
        self.assertEqual(neutralizar_formula_csv("+1+1"), "'+1+1")
        self.assertEqual(neutralizar_formula_csv("-2"), "'-2")
        self.assertEqual(neutralizar_formula_csv("@cmd"), "'@cmd")
        self.assertEqual(neutralizar_formula_csv("NORMAL"), "NORMAL")


if __name__ == "__main__":
    unittest.main()
