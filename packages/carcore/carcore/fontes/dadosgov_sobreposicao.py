"""CSV Sobreposição: leitura do snapshot."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from carcore.db import connect


def ler_sobreposicao(snap_dir: Path, arquivo: str = "sorriso_sobrep.csv") -> list[dict[str, Any]]:
    path = snap_dir / arquivo
    con = connect()
    con.execute(
        """
        CREATE TABLE sobrep AS
        SELECT * FROM read_csv_auto(?, header=true, all_varchar=true, sample_size=-1)
        """,
        [str(path)],
    )
    cols = [r[0] for r in con.execute("DESCRIBE sobrep").fetchall()]
    rows = con.execute("SELECT * FROM sobrep").fetchall()
    return [dict(zip(cols, row, strict=True)) for row in rows]
