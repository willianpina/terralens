"""B1: snapshot-verificar só lê; adulteração deve falhar."""

from __future__ import annotations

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


def _run_verificar(snap_dir: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [_bash(), str(VERIFICAR), str(snap_dir)],
        capture_output=True,
        text=True,
        check=False,
    )


def test_verificar_script_existe() -> None:
    assert VERIFICAR.is_file(), "scripts/verificar_snapshot.sh deve existir (B1)"


def test_adulteracao_falha_e_nao_reescreve_hashes(tmp_path: Path) -> None:
    """Cópia adulterada: verificar exit ≠ 0 e SHA256SUMS/manifest intactos."""
    dest = tmp_path / "2026-11-18"
    shutil.copytree(SNAP, dest)

    sums_antes = (dest / "SHA256SUMS").read_bytes()
    manifest_antes = (dest / "manifest.json").read_bytes()

    alvo = dest / "triagem-publica.csv"
    alvo.write_text(alvo.read_text(encoding="utf-8") + "\n# adulterado\n", encoding="utf-8")

    result = _run_verificar(dest)
    assert result.returncode != 0, (
        "Adulteração deveria falhar o verificar; "
        f"stdout={result.stdout!r} stderr={result.stderr!r}"
    )
    assert (dest / "SHA256SUMS").read_bytes() == sums_antes
    assert (dest / "manifest.json").read_bytes() == manifest_antes


def test_snapshot_integro_passa() -> None:
    result = _run_verificar(SNAP)
    assert result.returncode == 0, result.stderr or result.stdout
