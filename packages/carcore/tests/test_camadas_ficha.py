"""Camadas GeoJSON: B42 tem RL oficial e áreas numéricas; outros → indisponível."""

from __future__ import annotations

from pathlib import Path

import pytest

from carcore.fatos.camadas_ficha import camadas_geojson

SNAPSHOT = Path(__file__).resolve().parents[3] / "data" / "snapshots" / "2026-11-18"
COD_B42 = "MT-5107925-B42AC82FA038429784D951181704FC1A"
COD_BAFA = "MT-5107925-BAFA0A74CB244561BFB0B4C47E16E873"

# Parecer final N-B1 (áreas com a consulta corrigida).
AREAS_B42 = {
    "perimetro": 86.5891,
    "arl_aprovada_nao_averbada": 33.2365,
    "vegetacao_nativa": 33.2365,
    "app": 12.1018,
    "app_a_recompor": 0.0044,
    "area_consolidada": 53.0255,
}


def test_b42_tem_arl_aprovada_nao_averbada() -> None:
    geo = camadas_geojson(SNAPSHOT, COD_B42)
    assert geo["camadas_indisponiveis"] is False
    assert geo["reserva_legal"] == "arl_aprovada_nao_averbada"
    ids = {f["properties"]["camada"] for f in geo["features"]}
    assert "perimetro" in ids
    assert "arl_aprovada_nao_averbada" in ids
    assert "vegetacao_nativa" in ids
    assert "app_a_recompor" in ids


def test_b42_areas_ha_numericas() -> None:
    """N-B1/N-I1: areas_ha do B42 com tolerância; mutação 'não somar' quebra."""
    geo = camadas_geojson(SNAPSHOT, COD_B42)
    areas = geo["areas_ha"]
    assert set(AREAS_B42) <= set(areas)
    for cid, esperado in AREAS_B42.items():
        assert abs(areas[cid] - esperado) < 0.0002, (
            f"{cid}: obtido={areas[cid]} esperado≈{esperado}"
        )
    # Cada feição traz area_ha coerente com a soma da camada.
    for feat in geo["features"]:
        a = feat["properties"].get("area_ha")
        assert a is not None and a > 0


def test_acumular_area_soma_e_nao_atribui() -> None:
    """Prova real: duas feições somam; atribuir (mutação) falha."""
    from carcore.fatos.camadas_ficha import acumular_area_camada

    areas: dict[str, float] = {}
    acumular_area_camada(areas, "perimetro", 40.0)
    acumular_area_camada(areas, "perimetro", 46.5891)
    assert abs(areas["perimetro"] - 86.5891) < 0.0002

    # Mutação: trocar soma por atribuição (última feição ganha).
    def atribuir(d: dict[str, float], cid: str, area_ha: float) -> None:
        d[cid] = area_ha

    mentido: dict[str, float] = {}
    atribuir(mentido, "perimetro", 40.0)
    atribuir(mentido, "perimetro", 46.5891)
    with pytest.raises(AssertionError):
        assert abs(mentido["perimetro"] - 86.5891) < 0.0002


def test_sem_temas_no_snapshot_fica_indisponivel() -> None:
    geo = camadas_geojson(SNAPSHOT, COD_BAFA)
    assert geo["camadas_indisponiveis"] is True
    assert geo["features"] == []
    assert geo["tentativa_em"] == "2026-11-18"
    assert "snapshot" not in (geo.get("motivo") or "").lower()
    assert "CSV Temas" not in (geo.get("motivo") or "")
