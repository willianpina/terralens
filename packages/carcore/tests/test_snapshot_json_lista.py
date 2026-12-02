"""(c) Lista errada em snapshot.json faz verificar_snapshot.sh falhar."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SNAP = ROOT / "data" / "snapshots" / "2026-11-18"
VERIFICAR = ROOT / "scripts" / "verificar_snapshot.sh"


def _bash() -> str:
    candidatos = [
        os.environ.get("BASH"),
        r"C:\Program Files\Git\bin\bash.exe",
        "bash",
    ]
    for c in candidatos:
        if c and (Path(c).is_file() or c == "bash"):
            return c
    return "bash"


def test_lista_errada_em_snapshot_json_falha(tmp_path: Path) -> None:
    dest = tmp_path / "2026-11-18"
    shutil.copytree(SNAP, dest)
    meta = json.loads((dest / "snapshot.json").read_text(encoding="utf-8"))
    # Mutação: inventa arquivo na lista.
    meta["arquivos"] = list(meta["arquivos"]) + ["arquivo_fantasma.geojson"]
    (dest / "snapshot.json").write_text(
        json.dumps(meta, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    result = subprocess.run(
        [_bash(), str(VERIFICAR), str(dest)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode != 0, result.stdout + result.stderr
    assert "fantasma" in (result.stderr + result.stdout) or "snapshot.json" in (
        result.stderr + result.stdout
    )


def test_snapshot_json_integro_passa() -> None:
    result = subprocess.run(
        [_bash(), str(VERIFICAR), str(SNAP)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr or result.stdout
