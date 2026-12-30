"""Testes automatizados do motor de validação (R-001 a R-005) e relatório CSV."""

from __future__ import annotations

import csv
import tempfile
import unittest
from dataclasses import replace
from datetime import date
from decimal import Decimal
from pathlib import Path

from bm_plans import (
    COLUNAS_RELATORIO,
    CRT,
    Gravidade,
    LayoutOrigem,
    RegimeNormalTipo,
    RegistroFiscalCanonico,
    ResultadoNormalizacao,
    carregar_catalogo,
    exportar_relatorio_csv,
    gerar_texto_relatorio_csv,
    importar_csv,
    normalizar_importacao,
    validar_registros,
)

_DATA_VALIDA_INICIO = date(2026, 1, 1)
_DATA_VALIDA_MEIO = date(2026, 6, 15)
_DATA_VALIDA_FIM = date(2026, 12, 31)
_DATA_ANTES_VIGENCIA = date(2025, 12, 31)
_DATA_APOS_VIGENCIA = date(2027, 1, 1)


def _registro_base(**overrides: object) -> RegistroFiscalCanonico:
    padrao = dict(
        linha=2,
        layout=LayoutOrigem.BMWEB,
        id_registro="1",
        codigo="0000000000001",
        nome="PRODUTO TESTE",
        ncm="22030000",
        cest="2200100",
        origem="0",
        cst_icms="00",
        csosn="102",
        aliquota_icms=Decimal("18.00"),
        icms_situacao_ecf=None,
        cst_pis_entrada="50",
        cst_pis_saida="01",
        cst_cofins_entrada="50",
        cst_cofins_saida="01",
        aliquota_pis_credito=Decimal("1.65"),
        aliquota_cofins_credito=Decimal("7.60"),
        aliquota_pis_debito=Decimal("1.65"),
        aliquota_cofins_debito=Decimal("7.60"),
        cfop_entrada_interna="1102",
        cfop_entrada_externa="2102",
        cfop_saida_interna="5102",
        cfop_saida_externa="6102",
        cclasstrib="000001",
        nat_receita_pis_cofins=None,
        grupo="GERAL",
        familia="FAM",
        secao="SEC",
        erros_normalizacao=(),
    )
    padrao.update(overrides)
    return RegistroFiscalCanonico(**padrao)  # type: ignore[arg-type]


def _normalizacao_de(*registros: RegistroFiscalCanonico) -> ResultadoNormalizacao:
    layout = registros[0].layout if registros else LayoutOrigem.BMWEB
    return ResultadoNormalizacao(
        layout=layout,
        colunas_ausentes=(),
        colunas_desconhecidas=(),
        registros=registros,
        erros=(),
    )


class TestRegrasFiscais(unittest.TestCase):
    def setUp(self) -> None:
        self.catalogo = carregar_catalogo(2026)

    # --- R-001: Validação Estrutural de NCM e CEST ---
    def test_r001_valido_e_invalido(self) -> None:
        # Caso válido (NCM 8 dígitos + CEST 7 dígitos)
        res_ok = validar_registros(
            _normalizacao_de(_registro_base(ncm="22030000", cest="2200100")),
            crt=CRT.REGIME_NORMAL,
            data_referencia=_DATA_VALIDA_MEIO,
        )
        self.assertEqual([e for e in res_ok.erros if e.id_regra == "R-001"], [])

        # Caso válido (CEST vazio é permitido; sem validação contra tabelas externas)
        res_sem_cest = validar_registros(
            _normalizacao_de(_registro_base(ncm="99999999", cest=None)),
            crt=CRT.REGIME_NORMAL,
            data_referencia=_DATA_VALIDA_MEIO,
        )
        self.assertEqual([e for e in res_sem_cest.erros if e.id_regra == "R-001"], [])

        # NCM vazio -> ERRO
        res_vazio = validar_registros(
            _normalizacao_de(_registro_base(ncm=None, cest=None)),
            crt=CRT.REGIME_NORMAL,
            data_referencia=_DATA_VALIDA_MEIO,
        )
        erros_vazio = [e for e in res_vazio.erros if e.id_regra == "R-001"]
        self.assertEqual(len(erros_vazio), 1)
        self.assertEqual(erros_vazio[0].coluna, "CODIGONCM")
        self.assertEqual(erros_vazio[0].gravidade, Gravidade.ERRO)

        # NCM e CEST com tamanho inválido -> ERRO em ambos
        res_fmt = validar_registros(
            _normalizacao_de(_registro_base(ncm="2203", cest="22001")),
            crt=CRT.REGIME_NORMAL,
            data_referencia=_DATA_VALIDA_MEIO,
        )
        erros_r1 = [e for e in res_fmt.erros if e.id_regra == "R-001"]
        self.assertEqual({e.coluna for e in erros_r1}, {"CODIGONCM", "CEST"})
        self.assertTrue(all(e.gravidade is Gravidade.ERRO for e in erros_r1))

        # NCM e CEST preenchidos apenas com zeros -> ERRO em ambos
        res_zeros = validar_registros(
            _normalizacao_de(_registro_base(ncm="00000000", cest="0000000")),
            crt=CRT.REGIME_NORMAL,
            data_referencia=_DATA_VALIDA_MEIO,
        )
        erros_zeros = [e for e in res_zeros.erros if e.id_regra == "R-001"]
        self.assertEqual({e.coluna for e in erros_zeros}, {"CODIGONCM", "CEST"})
        self.assertTrue(all(e.gravidade is Gravidade.ERRO for e in erros_zeros))

    # --- R-002: Origem, CST e CSOSN por CRT ---
    def test_r002_crt1_crt2_crt3(self) -> None:
        # CRT 1 válido
        reg_crt1_ok = _registro_base(
            csosn="102",
            cst_pis_saida="49",
            cst_cofins_saida="49",
            aliquota_pis_debito=Decimal("0"),
            aliquota_cofins_debito=Decimal("0"),
        )
        res_1 = validar_registros(
            _normalizacao_de(reg_crt1_ok),
            crt=CRT.SIMPLES_NACIONAL,
            data_referencia=_DATA_VALIDA_MEIO,
        )
        self.assertEqual([e for e in res_1.erros if e.id_regra == "R-002"], [])

        # CRT 1 inválido (CSOSN=000)
        res_1_inv = validar_registros(
            _normalizacao_de(_registro_base(csosn="000")),
            crt=CRT.SIMPLES_NACIONAL,
            data_referencia=_DATA_VALIDA_MEIO,
        )
        r2_1 = [e for e in res_1_inv.erros if e.id_regra == "R-002"]
        self.assertEqual(len(r2_1), 1)
        self.assertEqual(r2_1[0].coluna, "CSOSN")
        self.assertEqual(r2_1[0].gravidade, Gravidade.ERRO)

        # CRT 2 e CRT 3 válidos com CSOSN=000 no DATACASH (exceção explícita R-002)
        reg_dc = _registro_base(
            layout=LayoutOrigem.DATACASH,
            origem="0",
            cst_icms="00",
            csosn="000",
        )
        for crt_val in (CRT.SIMPLES_EXCESSO, CRT.REGIME_NORMAL):
            res_dc = validar_registros(
                _normalizacao_de(reg_dc),
                crt=crt_val,
                data_referencia=_DATA_VALIDA_MEIO,
            )
            self.assertEqual([e for e in res_dc.erros if e.id_regra == "R-002"], [])

        # CRT 3 válido com Origem=7 (limite superior da Tabela A conforme CST-CSOSN.pdf)
        res_orig7 = validar_registros(
            _normalizacao_de(_registro_base(origem="7", cst_icms="00")),
            crt=CRT.REGIME_NORMAL,
            data_referencia=_DATA_VALIDA_MEIO,
        )
        self.assertEqual([e for e in res_orig7.erros if e.id_regra == "R-002"], [])

        # CRT 3 inválido (CST=99 e Origem=8, fora de 0 a 7)
        res_3_inv = validar_registros(
            _normalizacao_de(_registro_base(origem="8", cst_icms="99")),
            crt=CRT.REGIME_NORMAL,
            data_referencia=_DATA_VALIDA_MEIO,
        )
        r2_3 = [e for e in res_3_inv.erros if e.id_regra == "R-002"]
        self.assertEqual({e.coluna for e in r2_3}, {"ORIGEM", "CST"})

    # --- R-003: CFOP ---
    def test_r003_valido_e_invalido(self) -> None:
        cat_cfop = replace(
            self.catalogo,
            cfop_validos=frozenset({"1102", "2102", "5102", "6102"}),
        )
        res_ok = validar_registros(
            _normalizacao_de(_registro_base()),
            crt=CRT.REGIME_NORMAL,
            data_referencia=_DATA_VALIDA_MEIO,
            catalogo=cat_cfop,
        )
        self.assertEqual([e for e in res_ok.erros if e.id_regra == "R-003"], [])

        # Prefixo errado (5102 em CFOPEI) + formato curto (210) + inexistente na tabela (6999)
        res_inv = validar_registros(
            _normalizacao_de(
                _registro_base(
                    cfop_entrada_interna="5102",
                    cfop_entrada_externa="210",
                    cfop_saida_externa="6999",
                )
            ),
            crt=CRT.REGIME_NORMAL,
            data_referencia=_DATA_VALIDA_MEIO,
            catalogo=cat_cfop,
        )
        r3 = [e for e in res_inv.erros if e.id_regra == "R-003"]
        self.assertEqual({e.coluna for e in r3}, {"CFOPEI", "CFOPEE", "CFOPSE"})
        self.assertTrue(all(e.gravidade is Gravidade.ERRO for e in r3))

    # --- R-004: PIS/COFINS ---
    def test_r004_crt1_crt3_e_datacash_nat_receita(self) -> None:
        # CRT 3 válido
        res_ok = validar_registros(
            _normalizacao_de(_registro_base()),
            crt=CRT.REGIME_NORMAL,
            data_referencia=_DATA_VALIDA_MEIO,
        )
        self.assertEqual([e for e in res_ok.erros if e.id_regra == "R-004"], [])

        # CST de entrada na coluna de saída -> ERRO
        res_inv_cst = validar_registros(
            _normalizacao_de(_registro_base(cst_pis_saida="50", cst_pis_entrada="01")),
            crt=CRT.REGIME_NORMAL,
            data_referencia=_DATA_VALIDA_MEIO,
        )
        erros_r4 = [
            e
            for e in res_inv_cst.erros
            if e.id_regra == "R-004" and e.gravidade is Gravidade.ERRO
        ]
        self.assertEqual({e.coluna for e in erros_r4}, {"CSTPISSAIDA", "CSTPISENTRADA"})

        # CRT 3 com CST 01 e alíquota zerada -> ALERTA
        res_zero = validar_registros(
            _normalizacao_de(
                _registro_base(
                    cst_pis_saida="01",
                    cst_cofins_saida="01",
                    aliquota_pis_debito=Decimal("0"),
                    aliquota_cofins_debito=Decimal("0"),
                )
            ),
            crt=CRT.REGIME_NORMAL,
            data_referencia=_DATA_VALIDA_MEIO,
        )
        alertas_r4 = [e for e in res_zero.erros if e.id_regra == "R-004"]
        self.assertEqual({e.coluna for e in alertas_r4}, {"PISDEBITO", "COFINSDEBITO"})
        self.assertTrue(all(e.gravidade is Gravidade.ALERTA for e in alertas_r4))

        # CRT 3 no DATACASH com CST 06 sem NATRECEITAPISCOFINS -> ALERTA
        res_nat = validar_registros(
            _normalizacao_de(
                _registro_base(
                    layout=LayoutOrigem.DATACASH,
                    cst_pis_saida="06",
                    cst_cofins_saida="06",
                    aliquota_pis_debito=Decimal("0"),
                    aliquota_cofins_debito=Decimal("0"),
                    nat_receita_pis_cofins="0",
                )
            ),
            crt=CRT.REGIME_NORMAL,
            data_referencia=_DATA_VALIDA_MEIO,
        )
        alertas_nat = [e for e in res_nat.erros if e.id_regra == "R-004"]
        self.assertEqual([e.coluna for e in alertas_nat], ["NATRECEITAPISCOFINS"])

        # CRT 3 — Lucro Presumido (0,65% / 3,00%) vs Lucro Real (1,65% / 7,60%)
        reg_presumido = _registro_base(
            cst_pis_saida="01",
            cst_cofins_saida="01",
            aliquota_pis_debito=Decimal("0.65"),
            aliquota_cofins_debito=Decimal("3.00"),
        )
        reg_real = _registro_base(
            cst_pis_saida="01",
            cst_cofins_saida="01",
            aliquota_pis_debito=Decimal("1.65"),
            aliquota_cofins_debito=Decimal("7.60"),
        )
        res_pres_ok = validar_registros(
            _normalizacao_de(reg_presumido),
            crt=CRT.REGIME_NORMAL,
            regime_normal=RegimeNormalTipo.LUCRO_PRESUMIDO,
            data_referencia=_DATA_VALIDA_MEIO,
        )
        self.assertEqual([e for e in res_pres_ok.erros if e.id_regra == "R-004"], [])

        res_pres_err = validar_registros(
            _normalizacao_de(reg_real),
            crt=CRT.REGIME_NORMAL,
            regime_normal=RegimeNormalTipo.LUCRO_PRESUMIDO,
            data_referencia=_DATA_VALIDA_MEIO,
        )
        self.assertEqual(
            {e.coluna for e in res_pres_err.erros if e.id_regra == "R-004"},
            {"PISDEBITO", "COFINSDEBITO"},
        )

        res_real_ok = validar_registros(
            _normalizacao_de(reg_real),
            crt=CRT.REGIME_NORMAL,
            regime_normal=RegimeNormalTipo.LUCRO_REAL,
            data_referencia=_DATA_VALIDA_MEIO,
        )
        self.assertEqual([e for e in res_real_ok.erros if e.id_regra == "R-004"], [])

        res_real_err = validar_registros(
            _normalizacao_de(reg_presumido),
            crt=CRT.REGIME_NORMAL,
            regime_normal=RegimeNormalTipo.LUCRO_REAL,
            data_referencia=_DATA_VALIDA_MEIO,
        )
        self.assertEqual(
            {e.coluna for e in res_real_err.erros if e.id_regra == "R-004"},
            {"PISDEBITO", "COFINSDEBITO"},
        )

        # CRT 1 com CST 01 e débito > 0 -> ALERTAs
        res_sn = validar_registros(
            _normalizacao_de(_registro_base()),
            crt=CRT.SIMPLES_NACIONAL,
            data_referencia=_DATA_VALIDA_MEIO,
        )
        alertas_sn = [e for e in res_sn.erros if e.id_regra == "R-004"]
        self.assertEqual(
            {e.coluna for e in alertas_sn},
            {"CSTPISSAIDA", "CSTCOFINSSAIDA", "PISDEBITO", "COFINSDEBITO"},
        )

    # --- R-005: cClassTrib ---
    def test_r005_valido_vazio_e_invalido(self) -> None:
        # Válido (consta em CCLASSTRIB_NFCE.json / 2026.json)
        for cod_valido in ("000001", "200035"):
            res_ok = validar_registros(
                _normalizacao_de(_registro_base(cclasstrib=cod_valido)),
                crt=CRT.REGIME_NORMAL,
                data_referencia=_DATA_VALIDA_MEIO,
            )
            self.assertEqual([e for e in res_ok.erros if e.id_regra == "R-005"], [])

        # Código ausente em CCLASSTRIB_NFCE.json (ex.: 200015) -> ERRO
        res_nao_nfce = validar_registros(
            _normalizacao_de(_registro_base(cclasstrib="200015")),
            crt=CRT.REGIME_NORMAL,
            data_referencia=_DATA_VALIDA_MEIO,
        )
        r5_nao_nfce = [e for e in res_nao_nfce.erros if e.id_regra == "R-005"]
        self.assertEqual(len(r5_nao_nfce), 1)
        self.assertEqual(r5_nao_nfce[0].gravidade, Gravidade.ERRO)

        # Vazio -> ALERTA (transição 2026)
        res_vazio = validar_registros(
            _normalizacao_de(_registro_base(cclasstrib=None)),
            crt=CRT.REGIME_NORMAL,
            data_referencia=_DATA_VALIDA_MEIO,
        )
        r5_vazio = [e for e in res_vazio.erros if e.id_regra == "R-005"]
        self.assertEqual(len(r5_vazio), 1)
        self.assertEqual(r5_vazio[0].gravidade, Gravidade.ALERTA)

        # Formato inválido (< 6 dígitos) -> ERRO
        res_curto = validar_registros(
            _normalizacao_de(_registro_base(cclasstrib="200")),
            crt=CRT.REGIME_NORMAL,
            data_referencia=_DATA_VALIDA_MEIO,
        )
        r5_curto = [e for e in res_curto.erros if e.id_regra == "R-005"]
        self.assertEqual(len(r5_curto), 1)
        self.assertEqual(r5_curto[0].gravidade, Gravidade.ERRO)

        # 6 dígitos inexistente na tabela oficial -> ERRO
        res_inex = validar_registros(
            _normalizacao_de(_registro_base(cclasstrib="999999")),
            crt=CRT.REGIME_NORMAL,
            data_referencia=_DATA_VALIDA_MEIO,
        )
        r5_inex = [e for e in res_inex.erros if e.id_regra == "R-005"]
        self.assertEqual(len(r5_inex), 1)
        self.assertEqual(r5_inex[0].gravidade, Gravidade.ERRO)

    # --- Limites de vigência (todas as regras R-001..R-005) ---
    def test_limites_vigencia_todas_regras(self) -> None:
        reg_tudo_invalido = _registro_base(
            ncm="123",
            cst_icms="99",
            cfop_entrada_interna="9999",
            cst_pis_saida="50",
            cclasstrib="200",
        )
        norm = _normalizacao_de(reg_tudo_invalido)

        # Fora da vigência (antes e depois) -> nenhuma regra aplicada
        for data_fora in (_DATA_ANTES_VIGENCIA, _DATA_APOS_VIGENCIA):
            res_fora = validar_registros(
                norm, crt=CRT.REGIME_NORMAL, data_referencia=data_fora
            )
            self.assertEqual(res_fora.regras_aplicadas, ())
            self.assertEqual(res_fora.erros, ())

        # Exatamente nos limites de início e fim -> todas as 6 regras aplicadas
        for data_limite in (_DATA_VALIDA_INICIO, _DATA_VALIDA_FIM):
            res_lim = validar_registros(
                norm, crt=CRT.REGIME_NORMAL, data_referencia=data_limite
            )
            self.assertEqual(
                res_lim.regras_aplicadas,
                ("R-001", "R-002", "R-003", "R-004", "R-005", "R-006"),
            )
            self.assertEqual(
                {e.id_regra for e in res_lim.erros},
                {"R-001", "R-002", "R-003", "R-004", "R-005"},
            )

    def test_crt_invalido_dispara_erro(self) -> None:
        with self.assertRaises(ValueError):
            validar_registros(
                _normalizacao_de(_registro_base()),
                crt=9,
                data_referencia=_DATA_VALIDA_MEIO,
            )


class TestRelatorioCSV(unittest.TestCase):
    def test_exportacao_csv_deterministica_e_segura(self) -> None:
        reg = _registro_base(
            nome="=CMD('calc')",
            ncm="2203",
            cclasstrib="200",
        )
        norm = _normalizacao_de(reg)
        res1 = validar_registros(norm, crt=CRT.REGIME_NORMAL, data_referencia=_DATA_VALIDA_FIM)
        res2 = validar_registros(norm, crt=CRT.REGIME_NORMAL, data_referencia=_DATA_VALIDA_FIM)

        self.assertEqual(res1, res2)
        self.assertEqual(
            gerar_texto_relatorio_csv(res1),
            gerar_texto_relatorio_csv(res2),
        )

        with tempfile.TemporaryDirectory() as tmpdir:
            saida = Path(tmpdir) / "relatorio.csv"
            exportar_relatorio_csv(res1, saida)
            self.assertTrue(saida.is_file())

            with saida.open("r", encoding="utf-8-sig", newline="") as f:
                rows = list(csv.DictReader(f, delimiter=";"))

            self.assertGreaterEqual(len(rows), 2)
            self.assertEqual(tuple(rows[0].keys()), COLUNAS_RELATORIO)
            self.assertEqual(rows[0]["nome_produto"], "'=CMD('calc')")
            self.assertEqual(rows[0]["versao_regras"], "2026.5")
            self.assertEqual(rows[0]["data_referencia"], "2026-12-31")


class TestIntegracaoValidacaoAmostras(unittest.TestCase):
    _PASTA = Path(
        r"C:\Users\helpd\OpenBot\Shared\Transfers\f58a7fb5-cdc2-4800-96fe-4693da2d53db"
    )

    @unittest.skipUnless((_PASTA / "PLANILHA_BMWEB.csv").exists(), "Amostra BMWEB ausente.")
    def test_pipeline_completo_bmweb(self) -> None:
        norm = normalizar_importacao(importar_csv(self._PASTA / "PLANILHA_BMWEB.csv"))
        res = validar_registros(norm, crt=CRT.REGIME_NORMAL, data_referencia=_DATA_VALIDA_FIM)
        self.assertEqual(res.total_registros, 902)
        self.assertEqual(res.versao_regras, "2026.5")
        self.assertGreater(len(res.erros), 0)

    @unittest.skipUnless((_PASTA / "PLANILHA_DATACASH.CSV").exists(), "Amostra DATACASH ausente.")
    def test_pipeline_completo_datacash(self) -> None:
        norm = normalizar_importacao(importar_csv(self._PASTA / "PLANILHA_DATACASH.CSV"))
        res = validar_registros(norm, crt=CRT.SIMPLES_NACIONAL, data_referencia=_DATA_VALIDA_FIM)
        self.assertEqual(res.total_registros, 1743)
        self.assertEqual(res.versao_regras, "2026.5")
        self.assertGreater(len(res.erros), 0)


if __name__ == "__main__":
    unittest.main()
