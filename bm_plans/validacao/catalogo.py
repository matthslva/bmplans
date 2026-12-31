"""Catálogo versionado de regras e tabelas fiscais com controle de vigência."""

from __future__ import annotations

import csv
import json
import sys
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal
from enum import Enum, IntEnum
from functools import lru_cache
from pathlib import Path

from bm_plans.erros import BMPlansError

_ARQUIVO_IBPT_PADRAO = "TabelaIBPTaxPE26.2.D.csv"
UF_PADRAO = "PE"

ALIQUOTAS_ICMS_INTERNA_POR_UF: dict[str, Decimal] = {
    "AC": Decimal("19.00"),
    "AL": Decimal("19.00"),
    "AM": Decimal("20.00"),
    "AP": Decimal("18.00"),
    "BA": Decimal("20.50"),
    "CE": Decimal("20.00"),
    "DF": Decimal("20.00"),
    "ES": Decimal("17.00"),
    "GO": Decimal("19.00"),
    "MA": Decimal("23.00"),
    "MG": Decimal("18.00"),
    "MS": Decimal("17.00"),
    "MT": Decimal("17.00"),
    "PA": Decimal("19.00"),
    "PB": Decimal("20.00"),
    "PE": Decimal("20.50"),
    "PI": Decimal("22.50"),
    "PR": Decimal("19.50"),
    "RJ": Decimal("20.00"),
    "RN": Decimal("20.00"),
    "RO": Decimal("19.50"),
    "RR": Decimal("20.00"),
    "RS": Decimal("17.00"),
    "SC": Decimal("17.00"),
    "SE": Decimal("19.00"),
    "SP": Decimal("18.00"),
    "TO": Decimal("20.00"),
}


def _obter_pasta_tabelas() -> Path:
    base = getattr(sys, "_MEIPASS", None)
    if base:
        candidato = Path(base) / "bm_plans" / "validacao" / "tabelas"
        if candidato.is_dir():
            return candidato
    return Path(__file__).parent / "tabelas"


class CRT(IntEnum):
    """Código de Regime Tributário."""

    SIMPLES_NACIONAL = 1
    SIMPLES_EXCESSO = 2
    REGIME_NORMAL = 3


class RegimeNormalTipo(str, Enum):
    """Subtipo do CRT 3 (Regime Normal) para validação de PIS/COFINS (R-004)."""

    LUCRO_PRESUMIDO = "presumido"
    LUCRO_REAL = "real"


class CatalogoError(BMPlansError):
    """Erro ao carregar catálogo ou tabela fiscal versionada."""


@dataclass(frozen=True)
class RegraMetadata:
    """Metadados e período de vigência de uma regra fiscal."""

    id: str
    nome: str
    vigencia_inicio: date
    vigencia_fim: date
    status: str

    def esta_vigente(self, data_referencia: date) -> bool:
        """Retorna True se a data de referência está dentro da vigência da regra."""
        return self.vigencia_inicio <= data_referencia <= self.vigencia_fim


@dataclass(frozen=True)
class MatrizCFOPGrupo:
    """Grupo da matriz R-006 (tributação normal ou ICMS-ST)."""

    cst: frozenset[str]
    csosn: frozenset[str]
    cfops: dict[str, str]
    cfopse_alternativos: frozenset[str] = frozenset()


@dataclass(frozen=True)
class MatrizCFOPR006:
    """Configuração versionada da regra R-006."""

    normal: MatrizCFOPGrupo
    st: MatrizCFOPGrupo
    sufixos_especificos_protegidos: frozenset[str]


@dataclass(frozen=True)
class CatalogoRegras:
    """Conjunto versionado de regras e tabelas oficiais para um exercício."""

    versao: str
    vigencia_inicio: date
    vigencia_fim: date
    regras: dict[str, RegraMetadata]
    origem_icms: frozenset[str]
    cst_icms: frozenset[str]
    csosn: frozenset[str]
    cst_pis_cofins_saida: frozenset[str]
    cst_pis_cofins_entrada: frozenset[str]
    cclasstrib_para_cst: dict[str, str] | None = None
    cfop_validos: frozenset[str] | None = None
    matriz_cfop_r006: MatrizCFOPR006 | None = None
    ncm_ibpt_vigencias: dict[str, tuple[date, date]] | None = None
    ibpt_versao: str | None = None
    aliquotas_icms_uf: dict[str, Decimal] = field(
        default_factory=lambda: dict(ALIQUOTAS_ICMS_INTERNA_POR_UF)
    )

    def aliquota_icms_para_uf(self, uf: str) -> Decimal:
        """Retorna a alíquota interna padrão de ICMS para a UF informada."""
        sigla = uf.strip().upper()
        if sigla not in self.aliquotas_icms_uf:
            raise ValueError(
                f"UF inválida: '{uf}'. Informe uma sigla válida (ex.: PE, SP, RJ)."
            )
        return self.aliquotas_icms_uf[sigla]

    def regra_vigente(self, id_regra: str, data_referencia: date) -> bool:
        """Verifica se a regra existe no catálogo e está vigente na data informada."""
        meta = self.regras.get(id_regra)
        if meta is None:
            return False
        return meta.esta_vigente(data_referencia)


def _resolver_caminho_catalogo(origem: str | Path | int) -> Path:
    pasta_tabelas = _obter_pasta_tabelas()
    if isinstance(origem, int):
        return pasta_tabelas / f"{origem}.json"
    caminho = Path(origem)
    if caminho.exists():
        return caminho
    candidato = pasta_tabelas / f"{origem}.json"
    if candidato.exists():
        return candidato
    return caminho


@lru_cache(maxsize=4)
def _carregar_tabela_ibpt_cached(
    caminho_str: str,
) -> tuple[dict[str, tuple[date, date]], str | None]:
    """Carrega NCMs (tipo 0, 8 dígitos) e vigências da tabela IBPT em memória."""
    caminho = Path(caminho_str)
    if not caminho.is_file():
        return {}, None

    ncms: dict[str, tuple[date, date]] = {}
    versao_ibpt: str | None = None

    with caminho.open("r", encoding="utf-8-sig", errors="replace", newline="") as f:
        reader = csv.DictReader(f, delimiter=";")
        for row in reader:
            tipo = (row.get("tipo") or "").strip()
            codigo_raw = (row.get("codigo") or "").strip()
            if tipo and tipo != "0":
                continue
            if not codigo_raw.isdigit() or len(codigo_raw) > 8:
                continue
            codigo = codigo_raw.zfill(8)
            if codigo == "00000000":
                continue

            ini_str = (row.get("vigenciainicio") or "").strip()
            fim_str = (row.get("vigenciafim") or "").strip()
            try:
                v_ini = datetime.strptime(ini_str, "%d/%m/%Y").date()
                v_fim = datetime.strptime(fim_str, "%d/%m/%Y").date()
            except ValueError:
                continue

            if versao_ibpt is None:
                v = (row.get("versao") or "").strip()
                if v:
                    versao_ibpt = v

            existente = ncms.get(codigo)
            if existente is None:
                ncms[codigo] = (v_ini, v_fim)
            else:
                ncms[codigo] = (min(existente[0], v_ini), max(existente[1], v_fim))

    return ncms, versao_ibpt


def carregar_tabela_ibpt(
    caminho: str | Path | None = None,
) -> tuple[dict[str, tuple[date, date]], str | None]:
    """Carrega a tabela IBPT de NCMs (usa TabelaIBPTaxPE26.2.D.csv por padrão)."""
    alvo = Path(caminho) if caminho is not None else (_obter_pasta_tabelas() / _ARQUIVO_IBPT_PADRAO)
    return _carregar_tabela_ibpt_cached(str(alvo.resolve()))


def carregar_catalogo(origem: str | Path | int = 2026) -> CatalogoRegras:
    """Carrega um catálogo fiscal versionado a partir de JSON."""
    caminho = _resolver_caminho_catalogo(origem)
    if not caminho.is_file():
        raise CatalogoError(f"Catálogo de regras não encontrado: {caminho}")

    try:
        dados = json.loads(caminho.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise CatalogoError(f"Falha ao ler catálogo '{caminho}': {exc}") from exc

    regras: dict[str, RegraMetadata] = {}
    for id_regra, info in dados.get("regras", {}).items():
        regras[id_regra] = RegraMetadata(
            id=id_regra,
            nome=str(info["nome"]),
            vigencia_inicio=date.fromisoformat(info["vigencia_inicio"]),
            vigencia_fim=date.fromisoformat(info["vigencia_fim"]),
            status=str(info.get("status", "APROVADA")),
        )

    cfop_bruto = dados.get("cfop_validos")
    cfop_validos = frozenset(cfop_bruto) if isinstance(cfop_bruto, list) else None

    cclasstrib_bruto = dados.get("cclasstrib_para_cst")
    cclasstrib_para_cst = (
        {str(k): str(v) for k, v in cclasstrib_bruto.items()}
        if isinstance(cclasstrib_bruto, dict)
        else None
    )

    matriz_bruta = dados.get("matriz_cfop_r006")
    matriz_cfop_r006: MatrizCFOPR006 | None = None
    if isinstance(matriz_bruta, dict):
        normal_b = matriz_bruta["normal"]
        st_b = matriz_bruta["st"]
        matriz_cfop_r006 = MatrizCFOPR006(
            normal=MatrizCFOPGrupo(
                cst=frozenset(normal_b["cst"]),
                csosn=frozenset(normal_b["csosn"]),
                cfops={str(k): str(v) for k, v in normal_b["cfops"].items()},
                cfopse_alternativos=frozenset(normal_b.get("cfopse_alternativos", ())),
            ),
            st=MatrizCFOPGrupo(
                cst=frozenset(st_b["cst"]),
                csosn=frozenset(st_b["csosn"]),
                cfops={str(k): str(v) for k, v in st_b["cfops"].items()},
                cfopse_alternativos=frozenset(st_b.get("cfopse_alternativos", ())),
            ),
            sufixos_especificos_protegidos=frozenset(
                matriz_bruta.get("sufixos_especificos_protegidos", ())
            ),
        )

    ibpt_arquivo = dados.get("tabela_ibpt", _ARQUIVO_IBPT_PADRAO)
    ncm_ibpt_vigencias: dict[str, tuple[date, date]] | None = None
    ibpt_versao: str | None = None
    aliquotas_icms_uf: dict[str, Decimal] = field(
        default_factory=lambda: dict(ALIQUOTAS_ICMS_INTERNA_POR_UF)
    )

    def aliquota_icms_para_uf(self, uf: str) -> Decimal:
        """Retorna a alíquota interna padrão de ICMS para a UF informada."""
        sigla = uf.strip().upper()
        if sigla not in self.aliquotas_icms_uf:
            raise ValueError(
                f"UF inválida: '{uf}'. Informe uma sigla válida (ex.: PE, SP, RJ)."
            )
        return self.aliquotas_icms_uf[sigla]
    if ibpt_arquivo:
        caminho_ibpt = _obter_pasta_tabelas() / str(ibpt_arquivo)
        if caminho_ibpt.is_file():
            ncm_ibpt_vigencias, ibpt_versao = carregar_tabela_ibpt(caminho_ibpt)

    aliquotas_uf_bruto = dados.get("aliquotas_icms_uf")
    if isinstance(aliquotas_uf_bruto, dict) and aliquotas_uf_bruto:
        aliquotas_icms_uf = {
            str(k).strip().upper(): Decimal(str(v))
            for k, v in aliquotas_uf_bruto.items()
        }
    else:
        aliquotas_icms_uf = dict(ALIQUOTAS_ICMS_INTERNA_POR_UF)

    return CatalogoRegras(
        versao=str(dados["versao"]),
        vigencia_inicio=date.fromisoformat(dados["vigencia_inicio"]),
        vigencia_fim=date.fromisoformat(dados["vigencia_fim"]),
        regras=regras,
        origem_icms=frozenset(dados["origem_icms"]),
        cst_icms=frozenset(dados["cst_icms"]),
        csosn=frozenset(dados["csosn"]),
        cst_pis_cofins_saida=frozenset(dados["cst_pis_cofins_saida"]),
        cst_pis_cofins_entrada=frozenset(dados["cst_pis_cofins_entrada"]),
        cclasstrib_para_cst=cclasstrib_para_cst,
        cfop_validos=cfop_validos,
        matriz_cfop_r006=matriz_cfop_r006,
        ncm_ibpt_vigencias=ncm_ibpt_vigencias,
        ibpt_versao=ibpt_versao,
        aliquotas_icms_uf=aliquotas_icms_uf,
    )
