"""carcore saude: consultas locais; falha se DuckDB ausente ou quebrado."""

from __future__ import annotations

from pathlib import Path

import pytest

from carcore.db import connect
from carcore.saude import (
    SaudeError,
    caminho_json_saude,
    ler_json_saude,
    sanitizar_detalhe,
    verificar_saude,
)


def test_saude_ok_no_duckdb_de_ingestao(duckdb_path: Path) -> None:
    resultados = verificar_saude(duckdb_path, gravar=True)
    assert resultados, "deve testar ao menos uma fonte"
    assert all(r.ok for r in resultados), [r for r in resultados if not r.ok]
    assert any(r.fonte == "_spatial" for r in resultados)
    gravado = ler_json_saude(duckdb_path)
    assert len(gravado) >= len(resultados)
    assert caminho_json_saude(duckdb_path).is_file()


def test_saude_read_only_com_api_segurando_banco(duckdb_path: Path) -> None:
    """Prova: saude não trava se outra conexão já abriu o .duckdb."""
    con = connect(duckdb_path, read_only=True)
    try:
        resultados = verificar_saude(duckdb_path, gravar=True)
        assert all(r.ok for r in resultados)
    finally:
        con.close()


def test_saude_falha_quando_duckdb_ausente(tmp_path: Path) -> None:
    missing = tmp_path / "nao-existe.duckdb"
    with pytest.raises(SaudeError, match="não encontrado"):
        verificar_saude(missing, gravar=False)


def test_saude_falha_quando_duckdb_quebrado(tmp_path: Path) -> None:
    """Prova de falha: arquivo que não é DuckDB válido."""
    broken = tmp_path / "quebrado.duckdb"
    broken.write_bytes(b"isto nao e um banco duckdb")
    with pytest.raises(SaudeError, match="não foi possível abrir"):
        verificar_saude(broken, gravar=False)


def test_saude_falha_sem_fonte_snapshot(tmp_path: Path) -> None:
    """Prova de falha: banco vazio sem schema de proveniência."""
    vazio = tmp_path / "vazio.duckdb"
    con = connect(vazio)
    try:
        con.execute("CREATE TABLE x (id INTEGER)")
    finally:
        con.close()
    with pytest.raises(SaudeError, match="fonte_snapshot"):
        verificar_saude(vazio, gravar=False)


def test_sanitizar_detalhe_remove_caminho() -> None:
    bruto = "erro: Could not set lock on file /opt/prumo-rural/data/duckdb/x.duckdb"
    assert "opt" not in sanitizar_detalhe(bruto)
    assert sanitizar_detalhe(bruto) == "erro"
    # Prova: sem sanitizar, o caminho vaza.
    mentido = bruto
    assert "/opt/" in mentido
