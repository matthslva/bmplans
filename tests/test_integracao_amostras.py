"""Testes de integração com as planilhas reais de amostra (BMWEB e DATACASH)."""

from __future__ import annotations

import unittest
from decimal import Decimal
from pathlib import Path

from bm_plans import LayoutOrigem, importar_csv, normalizar_importacao

_PASTA_AMOSTRAS = Path(
    r"C:\Users\helpd\OpenBot\Shared\Transfers\f58a7fb5-cdc2-4800-96fe-4693da2d53db"
)
_AMOSTRA_BMWEB = _PASTA_AMOSTRAS / "PLANILHA_BMWEB.csv"
_AMOSTRA_DATACASH = _PASTA_AMOSTRAS / "PLANILHA_DATACASH.CSV"


class TestIntegracaoAmostras(unittest.TestCase):
    @unittest.skipUnless(_AMOSTRA_BMWEB.exists(), "Amostra BMWEB não disponível.")
    def test_amostra_bmweb_completa(self) -> None:
        imp = importar_csv(_AMOSTRA_BMWEB)
        self.assertEqual(imp.layout, LayoutOrigem.BMWEB)
        self.assertEqual(imp.colunas_ausentes, ())
        self.assertEqual(imp.colunas_desconhecidas, ())
        self.assertEqual(len(imp.linhas), 902)

        norm = normalizar_importacao(imp)
        self.assertEqual(len(norm.registros), 902)
        self.assertEqual(norm.erros, ())

        primeiro = norm.registros[0]
        self.assertEqual(primeiro.linha, 2)
        self.assertEqual(primeiro.codigo, "0000000000992")
        self.assertEqual(primeiro.ncm, "48181000")
        self.assertEqual(primeiro.origem, "0")
        self.assertEqual(primeiro.cst_icms, "00")
        self.assertEqual(primeiro.csosn, "102")
        self.assertEqual(primeiro.aliquota_icms, Decimal("20.50"))
        self.assertEqual(primeiro.aliquota_pis_credito, Decimal("1.65"))
        self.assertEqual(primeiro.aliquota_cofins_credito, Decimal("7.60"))
        self.assertEqual(primeiro.cclasstrib, "200035")

    @unittest.skipUnless(_AMOSTRA_DATACASH.exists(), "Amostra DATACASH não disponível.")
    def test_amostra_datacash_completa(self) -> None:
        imp = importar_csv(_AMOSTRA_DATACASH)
        self.assertEqual(imp.layout, LayoutOrigem.DATACASH)
        self.assertEqual(imp.codificacao, "latin-1")
        self.assertEqual(imp.colunas_ausentes, ())
        self.assertEqual(imp.colunas_desconhecidas, ())
        self.assertEqual(len(imp.linhas), 1743)

        norm = normalizar_importacao(imp)
        self.assertEqual(len(norm.registros), 1743)
        self.assertEqual(norm.erros, ())

        primeiro = norm.registros[0]
        self.assertEqual(primeiro.linha, 2)
        self.assertEqual(primeiro.codigo, "0000000002556")
        self.assertEqual(primeiro.ncm, "30049046")
        self.assertEqual(primeiro.origem, "0")
        self.assertEqual(primeiro.cst_icms, "00")
        self.assertEqual(primeiro.aliquota_icms, Decimal("18.00"))
        self.assertIsNone(primeiro.icms_situacao_ecf)
        self.assertEqual(primeiro.aliquota_pis_debito, Decimal("0.65"))
        self.assertEqual(primeiro.aliquota_cofins_debito, Decimal("3"))

        situacoes_ecf = {
            r.icms_situacao_ecf for r in norm.registros if r.icms_situacao_ecf
        }
        self.assertEqual(situacoes_ecf, {"FF", "II", "NN"})

        origens_extraidas = {r.origem for r in norm.registros if r.origem}
        self.assertTrue({"0", "1", "2"}.issubset(origens_extraidas))


if __name__ == "__main__":
    unittest.main()
