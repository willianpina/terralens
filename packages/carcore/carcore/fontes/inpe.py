"""INPE PRODES/DETER: só snapshot."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def ler_geojson(snap_dir: Path, nome: str) -> dict[str, Any]:
    return json.loads((snap_dir / nome).read_text(encoding="utf-8"))


def features(snap_dir: Path, nome: str) -> list[dict[str, Any]]:
    return list(ler_geojson(snap_dir, nome).get("features") or [])
