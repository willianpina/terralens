"""Consulta Pública: só snapshot (sem chamada ao vivo)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def ler_tema_geom(snap_dir: Path, nome: str = "wfs/b42ac82f_temas.geojson") -> dict[str, Any]:
    return json.loads((snap_dir / nome).read_text(encoding="utf-8"))
