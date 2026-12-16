"""Resolver de arquivos municipais via snapshot.json."""

from __future__ import annotations

from pathlib import Path

from carcore.snapshot_arquivos import resolver_arquivo

SNAP = Path(__file__).resolve().parents[3] / "data" / "snapshots" / "2026-11-18"


def test_resolver_temas_sorriso() -> None:
    assert resolver_arquivo(SNAP, sufixo="_temas.csv") == "sorriso_temas.csv"