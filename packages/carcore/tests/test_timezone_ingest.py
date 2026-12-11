"""I5+N6: datas do imóvel independem do fuso da máquina (subprocess + TZ)."""

from __future__ import annotations

import os
import subprocess
import sys
import textwrap
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
SNAPSHOT = ROOT / "data" / "snapshots" / "2026-11-18"
COD_B42 = "MT-5107925-B42AC82FA038429784D951181704FC1A"
CARCORE = ROOT / "packages" / "carcore"


def test_connect_fixa_timezone_utc() -> None:
    """Mutação: remover SET TimeZone='UTC' falha em qualquer SO."""
    from carcore.db import connect

    con = connect(":memory:")
    tz = con.execute("SELECT current_setting('TimeZone')").fetchone()[0]
    assert tz == "UTC", f"connect() deve forçar UTC; veio {tz!r}"


def _epoch_b42_em_subprocesso(tmp: Path, tz: str) -> float:
    """Roda ingestão + SELECT epoch em processo filho com TZ fixo (N6)."""
    out = tmp / tz.replace("/", "_")
    out.mkdir(parents=True, exist_ok=True)
    script = textwrap.dedent(
        f"""
        import os, sys, time
        from pathlib import Path
        # N6: TZ no ambiente do processo (Unix); tzset quando existir.
        os.environ["TZ"] = {tz!r}
        if hasattr(time, "tzset"):
            time.tzset()
        sys.path.insert(0, {str(CARCORE)!r})
        from carcore.db import connect
        from carcore.ingest.pipeline import ingerir_snapshot
        snap = Path({str(SNAPSHOT)!r})
        out = Path({str(out)!r})
        db = ingerir_snapshot(snap, out)
        con = connect(db, read_only=True)
        row = con.execute(
            "SELECT epoch(data_atualizacao) FROM imovel WHERE cod_imovel = ?",
            [{COD_B42!r}],
        ).fetchone()
        assert row and row[0] is not None
        print(float(row[0]))
        """
    )
    env = {**os.environ, "TZ": tz}
    proc = subprocess.run(
        [sys.executable, "-c", script],
        capture_output=True,
        text=True,
        env=env,
        check=False,
        cwd=str(CARCORE),
    )
    if proc.returncode != 0:
        raise AssertionError(
            f"subprocess TZ={tz} falhou rc={proc.returncode}\n"
            f"stdout={proc.stdout}\nstderr={proc.stderr}"
        )
    lines = [ln.strip() for ln in proc.stdout.splitlines() if ln.strip()]
    assert lines, f"sem epoch na saída TZ={tz}: {proc.stdout!r}"
    return float(lines[-1])


@pytest.mark.timeout(600)
@pytest.mark.skipif(
    sys.platform == "win32",
    reason=(
        "N6 no Windows: subprocess sem saída útil (DLL spatial / TZ do DuckDB); "
        "test_connect_fixa_timezone_utc cobre a mutação SET TimeZone='UTC'."
    ),
)
def test_data_atualizacao_b42_epoch_igual_em_utc_e_brt(tmp_path: Path) -> None:
    """N6: ingestão em subprocess com TZ=UTC e TZ=America/Sao_Paulo → mesmo epoch.

    No Linux, sem SET TimeZone='UTC' os epochs divergem e este teste falha.
    No Windows o fuso padrão do DuckDB não segue TZ; o teste acima
    (test_connect_fixa_timezone_utc) pega a mutação.
    """
    utc = _epoch_b42_em_subprocesso(tmp_path, "UTC")
    brt = _epoch_b42_em_subprocesso(tmp_path, "America/Sao_Paulo")
    assert utc == brt, f"diff epoch TZ: UTC={utc} BRT={brt}"
    assert utc > 1_000_000_000, utc
