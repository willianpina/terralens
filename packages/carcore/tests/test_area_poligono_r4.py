"""R4: área no fuso UTM do centróide; zona pela longitude; interseção > 0,01 ha."""

from __future__ import annotations

from pathlib import Path

import pytest

from carcore.db import connect
from carcore.fatos.r4_area import (
    LIMIAR_INTERSECAO_HA,
    epsg_utm_sirgas,
    intersecao_conta,
    zona_utm_de_longitude,
)
from carcore.fontes.wfs_sicar import imoveis_por_municipio

SNAPSHOT = Path(__file__).resolve().parents[3] / "data" / "snapshots" / "2026-11-18"
COD_B42 = "MT-5107925-B42AC82FA038429784D951181704FC1A"
# Medição do parecer (EPSG:31981, UTM 21S): 86,5891 ha; publicado no WFS: 86,588 ha
AREA_UTM_HA = 86.5891
AREA_PUBLICADA_HA = 86.588


def test_area_b42_utm_do_centroide() -> None:
    imoveis = imoveis_por_municipio(SNAPSHOT, "5107925")
    b42 = next(i for i in imoveis if i["cod_imovel"] == COD_B42)
    assert round(float(b42["area_ha"]), 3) == AREA_PUBLICADA_HA

    con = connect()
    geojson = SNAPSHOT / "sorriso_imoveis.geojson"
    row = con.execute(
        """
        SELECT
          ST_X(ST_Centroid(geom)) AS lon,
          ST_Y(ST_Centroid(geom)) AS lat,
          ST_Area(ST_Transform(geom, 'EPSG:4674', 'EPSG:31981')) / 10000.0 AS area_ha
        FROM ST_Read(?)
        WHERE cod_imovel = ?
        """,
        [geojson.as_posix(), COD_B42],
    ).fetchone()
    lon, lat, area_ha = row
    assert lon < -48  # oeste
    assert epsg_utm_sirgas(float(lon), float(lat)) == 31981
    assert abs(float(area_ha) - AREA_UTM_HA) < 0.00015
    assert abs(AREA_UTM_HA - AREA_PUBLICADA_HA) < 0.002


def test_zona_pela_longitude_df_go_perto_de_48() -> None:
    """Imóvel do DF/GO perto de 48° O cai na zona certa (22 ou 23)."""
    # A leste de 48° O (ex.: Brasília ~47,9° O) → zona 23 → EPSG:31983 (23S)
    assert zona_utm_de_longitude(-47.9) == 23
    assert epsg_utm_sirgas(-47.9, -15.8) == 31983
    # A oeste de 48° O → zona 22 → EPSG:31982 (22S)
    assert zona_utm_de_longitude(-48.1) == 22
    assert epsg_utm_sirgas(-48.1, -15.8) == 31982


def test_zona_norte_do_equador_roraima_amapa() -> None:
    """S6: hemisfério norte usa EPSG 319xx N (não 31960+zona do sul)."""
    # Boa Vista ~ -60,8° O, 2,8° N → zona 20N → 31974
    assert zona_utm_de_longitude(-60.8) == 20
    assert epsg_utm_sirgas(-60.8, 2.8) == 31974
    # Macapá ~ -51° O, 0,03° N → zona 22N → 31976
    assert epsg_utm_sirgas(-51.0, 0.03) == 31976
    # Mutação para fórmula só-sul (31960+zona) falharia aqui:
    assert epsg_utm_sirgas(-60.8, 2.8) != 31960 + 20


@pytest.mark.parametrize(
    "area, conta",
    [
        (0.01, False),
        (0.0100001, True),
        (0.0, False),
        (None, False),
        (1.0, True),
    ],
)
def test_intersecao_so_acima_de_0_01_ha(area: float | None, conta: bool) -> None:
    assert intersecao_conta(area) is conta
    assert LIMIAR_INTERSECAO_HA == 0.01
