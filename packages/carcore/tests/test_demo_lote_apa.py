"""R10: códigos da APA Dunas no snapshot de Sorriso (lista fechada)."""

from __future__ import annotations

from pathlib import Path

from carcore.fatos.r10_uc import codigos_apa_dunas

SNAPSHOT = Path(__file__).resolve().parents[3] / "data" / "snapshots" / "2026-11-18"


def test_codigos_apa_dunas_sao_17() -> None:
    codes = codigos_apa_dunas(SNAPSHOT)
    assert len(codes) == 17
    assert all(c.startswith("MT-5107925-") for c in codes)
