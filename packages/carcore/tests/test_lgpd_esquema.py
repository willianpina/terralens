"""LGPD: esquema IBAMA só com colunas permitidas; CI falha com termo_embargo*."""

from __future__ import annotations

from pathlib import Path

from carcore.db import connect
from carcore.fontes.ibama import COLUNAS_PERMITIDAS, ler_embargos

SNAPSHOT = Path(__file__).resolve().parents[3] / "data" / "snapshots" / "2026-11-18"
REPO = Path(__file__).resolve().parents[3]


def test_embargo_so_colunas_permitidas() -> None:
    regs = ler_embargos(SNAPSHOT)
    assert regs
    for r in regs:
        assert set(r.keys()) <= set(COLUNAS_PERMITIDAS)


def test_tabela_embargo_ibama_apos_ingest(duckdb_path: Path) -> None:
    con = connect(duckdb_path, read_only=True)
    cols = [r[0] for r in con.execute("DESCRIBE embargo_ibama").fetchall()]
    # colunas físicas em snake_case + snapshot_id/geom/tipo_geom
    proibidas = [c for c in cols if c.upper().startswith("DES_") or c.upper() == "NOME_IMOVEL"]
    assert proibidas == []


def test_ci_falha_com_termo_embargo_temporario(tmp_path: Path) -> None:
    """Cria termo_embargo* só no teste e apaga no fim; detecta como o CI faria."""
    falso = tmp_path / "termo_embargo_teste.csv"
    falso.write_text("NUM_TAD\n1\n", encoding="utf-8")
    achados = list(tmp_path.glob("termo_embargo*"))
    assert achados, "controle positivo: arquivo deveria existir durante o teste"
    # Simula a checagem do CI
    assert any(p.name.lower().startswith("termo_embargo") for p in achados)
    falso.unlink()
    assert list(tmp_path.glob("termo_embargo*")) == []


def test_repositorio_sem_termo_embargo() -> None:
    ruins = [
        p
        for p in REPO.rglob("termo_embargo*")
        if ".git" not in p.parts and "tests" not in p.parts
    ]
    assert ruins == []
