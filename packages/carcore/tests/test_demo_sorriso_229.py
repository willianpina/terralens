"""Demo 0:00 — contagem real de Sorriso aguardando notificação (18/11 = 229).

Mutação: hardcode 229 no docs/demo sem bater no DuckDB → este teste ainda
prova o número na base; o doc não deve inventar outro valor.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from carcore.db import connect

ROOT = Path(__file__).resolve().parents[3]
DEMO = ROOT / "docs" / "demo-prumo-rural.md"
CONDICAO = "Analisado, aguardando atendimento a notificação"


def test_sorriso_aguardando_notificacao_229_no_duckdb(duckdb_path: Path) -> None:
    con = connect(duckdb_path, read_only=True)
    n = con.execute(
        "SELECT count(*) FROM imovel "
        "WHERE cod_municipio_ibge = '5107925' AND condicao = ?",
        [CONDICAO],
    ).fetchone()[0]
    assert n == 229
    # Doc descreve a cena 0:00 sem hardcodar um número errado.
    texto = DEMO.read_text(encoding="utf-8")
    assert "0:00" in texto or "0:00–0:15" in texto
    assert "Sorriso" in texto
    assert "aguardando notificação" in texto.lower() or "notificação" in texto
    # Não inventar outro total (ex.: 230) no roteiro.
    for mentido in ("230 imóveis", "228 imóveis", "300 imóveis"):
        assert mentido not in texto


def test_demo_nao_inventa_contagem_fora_do_banco(duckdb_path: Path) -> None:
    """Se alguém hardcodar 229 no markdown, tem de bater com o DuckDB."""
    if not DEMO.is_file():
        pytest.skip("sem docs/demo-prumo-rural.md")
    texto = DEMO.read_text(encoding="utf-8")
    con = connect(duckdb_path, read_only=True)
    n = con.execute(
        "SELECT count(*) FROM imovel "
        "WHERE cod_municipio_ibge = '5107925' AND condicao = ?",
        [CONDICAO],
    ).fetchone()[0]
    if "229" in texto:
        assert n == 229
