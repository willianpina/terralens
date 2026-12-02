"""I1: produção usa UTM do centróide — fixar zona (31981/31982) falha."""

from __future__ import annotations

import inspect
import re
from pathlib import Path

from carcore.fatos import imovel_fato, r5_prodes, r6_deter, r12_dedup, sobreposicao_car
from carcore.fatos.r4_area import sql_area_ha_utm, sql_epsg_utm_do_centroide

SNAPSHOT = Path(__file__).resolve().parents[3] / "data" / "snapshots" / "2026-11-18"
COD_B42 = "MT-5107925-B42AC82FA038429784D951181704FC1A"

_MODULOS = (imovel_fato, r5_prodes, r6_deter, r12_dedup, sobreposicao_car)
_EPSG_FIXO = re.compile(r"EPSG:3198[0-9]")


def test_sql_epsg_usa_centroide_nunca_fixo() -> None:
    expr = sql_epsg_utm_do_centroide("a.geom")
    assert "ST_Centroid" in expr
    assert "31981" not in expr  # zona sai do centróide
    area = sql_area_ha_utm("g", ref_geom_expr="a.geom")
    assert "ST_Centroid" in area


def test_modulos_producao_usam_zona_calculada() -> None:
    """Guarda pela zona calculada: literal EPSG:3198x ou sumir sql_area_ha_utm falha."""
    for mod in _MODULOS:
        src = inspect.getsource(mod)
        assert "sql_area_ha_utm" in src, f"{mod.__name__}: falta sql_area_ha_utm"
        assert _EPSG_FIXO.search(src) is None, (
            f"{mod.__name__}: EPSG UTM fixo; use sql_area_ha_utm / centróide"
        )


def test_mutacao_fixar_31982_quebra() -> None:
    """Prova I1: trocar sql_area_ha_utm por EPSG:31982 no fonte falharia a guarda."""
    src = inspect.getsource(imovel_fato)
    mentido = src.replace(
        "sql_area_ha_utm(",
        "('ST_Area(ST_Transform(geom, \\'EPSG:4674\\', \\'EPSG:31982\\'))/10000.0') or sql_area_ha_utm(",
        1,
    )
    assert _EPSG_FIXO.search(mentido)
    with __import__("pytest").raises(AssertionError):
        assert _EPSG_FIXO.search(mentido) is None


def test_imovel_fato_ainda_cruza_b42() -> None:
    """Sanidade: após I1, cruzamento no B42 (zona 21) continua válido."""
    from carcore.fatos.imovel_fato import fatos_triagem

    linhas = {r["registro_car"]: r for r in fatos_triagem(SNAPSHOT)}
    assert COD_B42 in linhas
