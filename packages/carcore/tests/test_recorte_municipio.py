"""R9: recorte por cod_municipio_ibge, nunca pelo prefixo do código do CAR.

Testes escritos antes do código de ingestão (TDD, sprint-01).
"""

from __future__ import annotations

from pathlib import Path

import pytest

from carcore.fatos.r9_app_recompor import (
    COD_SORRISO_IBGE,
    contar_app_recompor,
    imoveis_com_prefixo_outro_municipio,
)
from carcore.ingest.pipeline import carregar_imoveis_municipio

SNAPSHOT = Path(__file__).resolve().parents[3] / "data" / "snapshots" / "2026-11-18"
COD_E41 = "MT-5105903-E41ACB34868E46478FBA5311C0BD51BF"


@pytest.fixture(scope="module")
def snap_dir() -> Path:
    assert SNAPSHOT.is_dir(), f"Snapshot ausente: {SNAPSHOT}"
    return SNAPSHOT


def test_sorriso_tem_2897_imoveis_pelo_cod_municipio_ibge(snap_dir: Path) -> None:
    imoveis = carregar_imoveis_municipio(snap_dir, COD_SORRISO_IBGE)
    assert len(imoveis) == 2897


def test_sete_imoveis_com_prefixo_de_outro_municipio_permanecem(snap_dir: Path) -> None:
    imoveis = carregar_imoveis_municipio(snap_dir, COD_SORRISO_IBGE)
    outros = imoveis_com_prefixo_outro_municipio(imoveis, COD_SORRISO_IBGE)
    assert len(outros) == 7
    assert COD_E41 in {i["cod_imovel"] for i in imoveis}
    assert COD_E41 in {i["cod_imovel"] for i in outros}


def test_app_a_recompor_369_imoveis_e_422_feicoes(snap_dir: Path) -> None:
    """APP a recompor = feições app_escadinha_* dos imóveis em imovel com o IBGE do município."""
    resumo = contar_app_recompor(snap_dir, COD_SORRISO_IBGE)
    assert resumo["imoveis"] == 369
    assert resumo["feicoes"] == 422
    assert COD_E41 in resumo["codigos"]


def test_recorte_nunca_usa_prefixo_do_car(snap_dir: Path) -> None:
    """Se filtrássemos pelo prefixo MT-5107925, o E41 sairia — R9 exige que continue."""
    imoveis = carregar_imoveis_municipio(snap_dir, COD_SORRISO_IBGE)
    por_prefixo = [i for i in imoveis if i["cod_imovel"].startswith(f"MT-{COD_SORRISO_IBGE}")]
    assert len(por_prefixo) == 2890
    assert len(imoveis) - len(por_prefixo) == 7
