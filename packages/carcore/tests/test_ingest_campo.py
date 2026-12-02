"""ingest --campo: 1 imóvel + N vizinhos com snapshot_id do campo (dado real)."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

from carcore.db import connect
from carcore.ingest.pipeline import SCHEMA_SQL, _inserir_campo

ROOT = Path(__file__).resolve().parents[3]
CAMPO_SRC = ROOT / "data" / "snapshots" / "2026-11-23"
COD = "DF-5300108-46133B985A88430BBA4A31DAF019F83E"


def test_ingest_campo_grava_imovel_e_vizinhos(tmp_path: Path) -> None:
    """(d) --campo escreve 1 propriedade + 11 vizinhos do snapshot real.

    Mutação: rodar sem ``_inserir_campo`` → count snapshot_id campo = 0.
    """
    campo_snap = tmp_path / "2026-11-23"
    shutil.copytree(CAMPO_SRC, campo_snap)
    viz = json.loads(
        (campo_snap / "campo" / "vizinhos.geojson").read_text(encoding="utf-8")
    )
    n_viz = len(viz["features"])
    assert n_viz == 11

    db = tmp_path / "campo.duckdb"
    con = connect(db)
    try:
        con.execute(SCHEMA_SQL.read_text(encoding="utf-8"))
        con.execute(
            """
            INSERT INTO imovel
            (cod_imovel, uf, cod_municipio_ibge, status_imovel, condicao,
             area_ha, m_fiscal, tipo_imovel, dat_criacao, data_atualizacao,
             geom, snapshot_id)
            VALUES ('MT-5107925-B42AC82FA038429784D951181704FC1A', 'MT', '5107925',
                    'SU', 'x', 1.0, 1.0, 'IRU', NULL, NULL, NULL, '2026-11-18')
            """
        )
        n_im, n_v, n_ap = _inserir_campo(con, campo_snap)
        assert n_im == 1
        assert n_v == n_viz
        assert n_ap >= 1

        n_campo = con.execute(
            "SELECT count(*) FROM imovel WHERE snapshot_id = ?",
            ["2026-11-23"],
        ).fetchone()[0]
        assert n_campo == 1 + n_viz

        n_alvo = con.execute(
            "SELECT count(*) FROM imovel WHERE snapshot_id = ? AND cod_imovel = ?",
            ["2026-11-23", COD],
        ).fetchone()[0]
        assert n_alvo == 1

        # B9: R3 materializada para o CAR de campo (mutação: pular INSERT → 0).
        n_r3 = con.execute(
            "SELECT count(*) FROM imovel_r3 WHERE cod_imovel = ?",
            [COD],
        ).fetchone()[0]
        assert n_r3 == 1
        row_r3 = con.execute(
            "SELECT sem_dados_temas, fonte_frase, rotulo_escolhido FROM imovel_r3 WHERE cod_imovel = ?",
            [COD],
        ).fetchone()
        assert row_r3[0] is True
        assert row_r3[1] == "wfs"
        assert row_r3[2]  # condição WFS presente
    finally:
        con.close()


def test_cli_ingest_imprime_resumo_campo(tmp_path: Path, monkeypatch) -> None:
    from typer.testing import CliRunner

    from carcore.cli import app

    snap = tmp_path / "2026-11-18"
    snap.mkdir()
    campo = tmp_path / "2026-11-23"
    campo.mkdir()
    db = tmp_path / "carcore-2026-11-18.duckdb"
    db.write_text("", encoding="utf-8")

    def _fake_ingerir(
        snapshot: Path,
        saida: Path | None = None,
        *,
        campo_dir: Path | None = None,
        stats_out: dict[str, int] | None = None,
        **_kwargs: object,
    ) -> Path:
        assert campo_dir is not None
        if stats_out is not None:
            stats_out.clear()
            stats_out.update(
                {
                    "imoveis": 42,
                    "campo_imovel": 1,
                    "campo_vizinhos": 11,
                    "campo_areas_protegidas": 1,
                }
            )
        return db

    monkeypatch.setattr(
        "carcore.ingest.pipeline.ingerir_snapshot",
        _fake_ingerir,
    )
    runner = CliRunner()
    result = runner.invoke(
        app,
        ["ingest", str(snap), "--saida", str(tmp_path), "--campo", str(campo)],
    )
    assert result.exit_code == 0, result.output
    assert "vizinhos=11" in result.output


def test_make_sh_ingest_encaminha_resumo_e_campo(tmp_path: Path) -> None:
    import os
    import subprocess
    import sys

    root = ROOT
    make_sh = root / "scripts" / "make.sh"
    stub = tmp_path / "stub_py.py"
    stub.write_text(
        """\
import sys
argv = sys.argv[1:]
if "-m" not in argv or "carcore.cli" not in argv or "ingest" not in argv:
    print("stub: argv inesperado", argv, file=sys.stderr)
    sys.exit(3)
if "--campo" not in argv:
    print("stub: faltou --campo", argv, file=sys.stderr)
    sys.exit(2)
campo = argv[argv.index("--campo") + 1]
if "2026-11-23" not in campo.replace("\\\\", "/"):
    print("stub: campo errado", campo, file=sys.stderr)
    sys.exit(2)
print("OK ingestão: stub.duckdb")
print("  imóveis: 99")
print("  campo: imóveis=1 vizinhos=11 áreas_protegidas=1")
sys.exit(0)
""",
        encoding="utf-8",
    )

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

    env = os.environ.copy()
    env["PY"] = str(sys.executable) + " " + str(stub)
    env["SNAP_ID"] = "2026-11-18"
    env["CAMPO_ID"] = "2026-11-23"
    result = subprocess.run(
        [_bash(), str(make_sh), "ingest"],
        cwd=str(root),
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=60,
    )
    out = (result.stdout or "") + (result.stderr or "")
    assert result.returncode == 0, out
    assert "vizinhos=11" in result.stdout
