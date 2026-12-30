"""Catálogo versionado de regras e tabelas fiscais com controle de vigência."""

from __future__ import annotations

import json
import sys
from dataclasses import dataclass
from datetime import date
from enum import Enum, IntEnum
from pathlib import Path

from bm_plans.erros import BMPlansError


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
    )
