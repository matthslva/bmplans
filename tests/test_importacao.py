"""Testes unitários da camada de importação e detecção de layout."""

from __future__ import annotations

import hashlib
import tempfile
import unittest
from pathlib import Path

from bm_plans.erros import ArquivoInvalidoError, LayoutInvalidoError
from bm_plans.importacao import (
    COLUNAS_BMWEB,
    COLUNAS_DATACASH,
    detectar_layout,
    importar_csv,
    importar_texto_csv,
)
from bm_plans.modelos import LayoutOrigem


class TestDeteccaoLayout(unittest.TestCase):
    def test_detecta_bmweb_completo(self) -> None:
        det = detectar_layout(COLUNAS_BMWEB)
        self.assertEqual(det.layout, LayoutOrigem.BMWEB)
        self.assertEqual(det.colunas_ausentes, ())
        self.assertEqual(det.colunas_desconhecidas, ())

    def test_detecta_datacash_com_coluna_vazia_no_fim(self) -> None:
        cabecalho = list(COLUNAS_DATACASH) + [""]
        det = detectar_layout(cabecalho)
        self.assertEqual(det.layout, LayoutOrigem.DATACASH)
        self.assertEqual(det.colunas_ausentes, ())
        self.assertEqual(det.colunas_desconhecidas, ())

    def test_detecta_case_insensitive_e_espacos(self) -> None:
        cabecalho = [f" {c.lower()} " for c in COLUNAS_BMWEB]
        det = detectar_layout(cabecalho)
        self.assertEqual(det.layout, LayoutOrigem.BMWEB)

    def test_reporta_colunas_ausentes_e_desconhecidas(self) -> None:
        cabecalho = [c for c in COLUNAS_BMWEB if c != "CCLASSTRIB"] + ["COLUNA_EXTRA"]
        det = detectar_layout(cabecalho)
        self.assertEqual(det.layout, LayoutOrigem.BMWEB)
        self.assertEqual(det.colunas_ausentes, ("CCLASSTRIB",))
        self.assertEqual(det.colunas_desconhecidas, ("COLUNA_EXTRA",))

    def test_rejeita_cabecalho_vazio(self) -> None:
        with self.assertRaises(LayoutInvalidoError):
            detectar_layout([])

    def test_rejeita_delimitador_incorreto_uma_coluna(self) -> None:
        with self.assertRaises(LayoutInvalidoError) as ctx:
            detectar_layout(["ID,CODIGO,NOME,CODIGONCM,ICMSVENDA"])
        self.assertIn("ponto e vírgula", str(ctx.exception))

    def test_rejeita_layout_desconhecido(self) -> None:
        with self.assertRaises(LayoutInvalidoError):
            detectar_layout(["ID", "CODIGO", "NOME", "VALOR"])

    def test_rejeita_layout_ambiguo(self) -> None:
        with self.assertRaises(LayoutInvalidoError) as ctx:
            detectar_layout(["ID", "CODIGO", "CODIGONCM", "CST", "ICMSVENDA", "ALIQECF"])
        self.assertIn("ambíguo", str(ctx.exception).lower())

    def test_rejeita_colunas_duplicadas(self) -> None:
        with self.assertRaises(LayoutInvalidoError) as ctx:
            detectar_layout(["ID", "CODIGO", "CODIGONCM", "CST", "ICMSVENDA", "CST"])
        self.assertIn("duplicadas", str(ctx.exception).lower())

    def test_rejeita_sinal_isolado_sem_colunas_fiscais_base(self) -> None:
        with self.assertRaises(LayoutInvalidoError):
            detectar_layout(["ID", "ORIGEM", "DESCRICAO"])


class TestImportacaoCSV(unittest.TestCase):
    def test_importa_utf8_e_preserva_arquivo_original(self) -> None:
        conteudo = (
            ";".join(COLUNAS_BMWEB)
            + "\n"
            + "1;0000000000001;PRODUTO AÇÃO;48181000;;0;00;102;20.50;50;01;50;01;"
            + "1102;2102;5102;6102;GERAL;FAM;SEC;1.65;7.60;0.65;3.00;000001\n"
        )
        with tempfile.TemporaryDirectory() as tmpdir:
            caminho = Path(tmpdir) / "bmweb.csv"
            caminho.write_bytes(conteudo.encode("utf-8-sig"))
            hash_antes = hashlib.sha256(caminho.read_bytes()).hexdigest()

            res = importar_csv(caminho)

            hash_depois = hashlib.sha256(caminho.read_bytes()).hexdigest()
            self.assertEqual(hash_antes, hash_depois)
            self.assertEqual(res.layout, LayoutOrigem.BMWEB)
            self.assertEqual(res.codificacao, "utf-8-sig")
            self.assertEqual(len(res.linhas), 1)
            self.assertEqual(res.linhas[0].numero_linha, 2)
            self.assertEqual(res.linhas[0].valores["NOME"], "PRODUTO AÇÃO")

    def test_importa_latin1_datacash(self) -> None:
        conteudo = (
            ";".join(COLUNAS_DATACASH)
            + ";\n"
            + "10;0000000000010;SABÃO EM PÓ;30049046;000;102;1800;70;01;70;01;"
            + "0;0;0,65;3;1102;2102;5102;6102;104;LIMPEZA;1300100;000001;\n"
        )
        with tempfile.TemporaryDirectory() as tmpdir:
            caminho = Path(tmpdir) / "datacash.CSV"
            caminho.write_bytes(conteudo.encode("latin-1"))

            res = importar_csv(caminho)

            self.assertEqual(res.layout, LayoutOrigem.DATACASH)
            self.assertEqual(res.codificacao, "latin-1")
            self.assertEqual(len(res.linhas), 1)
            self.assertEqual(res.linhas[0].valores["NOME"], "SABÃO EM PÓ")

    def test_ignora_linhas_em_branco(self) -> None:
        conteudo = (
            ";".join(COLUNAS_BMWEB)
            + "\n\n"
            + "1;0001;A;48181000;;0;00;102;18.00;50;01;50;01;1102;2102;5102;6102;G;F;S;0;0;0;0;000001\n"
            + "   ;   \n"
        )
        res = importar_texto_csv(conteudo)
        self.assertEqual(len(res.linhas), 1)
        self.assertEqual(res.linhas[0].numero_linha, 3)

    def test_rejeita_extensao_invalida(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            caminho = Path(tmpdir) / "planilha.xlsx"
            caminho.write_bytes(b"dados")
            with self.assertRaises(ArquivoInvalidoError):
                importar_csv(caminho)

    def test_rejeita_arquivo_inexistente(self) -> None:
        with self.assertRaises(ArquivoInvalidoError):
            importar_csv("nao_existe_12345.csv")

    def test_rejeita_arquivo_vazio(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            caminho = Path(tmpdir) / "vazio.csv"
            caminho.write_bytes(b"")
            with self.assertRaises(ArquivoInvalidoError):
                importar_csv(caminho)

    def test_rejeita_arquivo_acima_do_limite(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            caminho = Path(tmpdir) / "grande.csv"
            caminho.write_bytes(b"A" * 200)
            with self.assertRaises(ArquivoInvalidoError):
                importar_csv(caminho, tamanho_maximo_bytes=100)


if __name__ == "__main__":
    unittest.main()
