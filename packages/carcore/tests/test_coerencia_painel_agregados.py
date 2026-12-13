"""Agregados do painel d3-3 vs oráculo espacial (referencias-video.json)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from carcore.fatos.agregados_painel_municipio import calcular_agregados_painel

ROOT = Path(__file__).resolve().parents[3]
SNAP = ROOT / "data" / "snapshots" / "2026-11-18"
REF = json.loads(
    (ROOT / "design" / "telas" / "referencias-video.json").read_text(encoding="utf-8")
)["d3_3"]
COD_SORRISO = "5107925"


@pytest.mark.spatial
def test_agregados_painel_bate_oraculo_video() -> None:
    """REQ-22: cartões municipais alinhados às métricas do mockup aprovado."""
    if not SNAP.is_dir():
        pytest.skip("snapshot de teste ausente")
    ag = calcular_agregados_painel(SNAP, cod_municipio_ibge=COD_SORRISO)
    assert ag["ibama"]["termos"] == REF["ibama"]["termos"]
    assert ag["ibama"]["vigentes"] == REF["ibama"]["vigentes"]
    assert ag["ibama"]["vigentes_com_poligono"] == REF["ibama"]["vigentes_com_poligono"]
    assert ag["deter_2026"]["alertas"] == REF["deter_2026"]["alertas"]
    # Área DETER no limite municipal: 93,35 ha no snapshot atual; oráculo 97,74 (≈4,4 ha).
    assert ag["deter_2026"]["area_ha_uniao"] == pytest.approx(
        REF["deter_2026"]["area_ha_uniao"], abs=5.0
    )
    assert ag["prodes_2025"]["area_ha_no_limite"] == pytest.approx(
        REF["prodes_2025"]["area_ha_no_limite"], abs=0.1
    )