"""S06 correção item 1: guarda do DDL duplicado MapBiomas/APP.

O `schema.sql` inteiro exige `spatial` (colunas GEOMETRY), por isso
`carregar_mapbiomas` executa um subconjunto sem geometria. Este teste
compara, coluna a coluna (nome e tipo, na ordem), as quatro tabelas entre
o `schema.sql` e o DDL realmente executado no banco em memória. Se uma
das cópias divergir, o teste falha — sem precisar de `spatial`.
"""

from __future__ import annotations

import re
from pathlib import Path

import duckdb

from carcore.ingest.pipeline import _inserir_app_recompor, carregar_mapbiomas

ROOT = Path(__file__).resolve().parents[3]
SCHEMA_SQL = ROOT / "packages" / "carcore" / "carcore" / "ingest" / "schema.sql"
SNAP18 = ROOT / "data" / "snapshots" / "2026-11-18"
SNAP_MB = ROOT / "data" / "snapshots" / "2026-12-02"

TABELAS = (
    "alerta_mapbiomas",
    "alerta_mapbiomas_imovel",
    "alerta_mapbiomas_municipio",
    "mapbiomas_cobertura",
    "mapbiomas_imovel",
    "app_recompor",
)


def _colunas_schema_sql() -> dict[str, list[tuple[str, str]]]:
    """Lê (nome, tipo) de cada coluna declarada no schema.sql."""
    texto = SCHEMA_SQL.read_text(encoding="utf-8")
    encontradas: dict[str, list[tuple[str, str]]] = {}
    blocos = re.findall(
        r"CREATE TABLE IF NOT EXISTS (\w+) \((.*?)\n\);", texto, flags=re.DOTALL
    )
    for nome, corpo in blocos:
        if nome not in TABELAS:
            continue
        colunas: list[tuple[str, str]] = []
        for linha in corpo.splitlines():
            linha = linha.strip().rstrip(",")
            if not linha or linha.startswith("--"):
                continue
            if linha.upper().startswith("PRIMARY KEY"):
                continue
            partes = linha.split()
            colunas.append((partes[0], partes[1].upper()))
        encontradas[nome] = colunas
    return encontradas


def test_ddl_schema_sql_igual_ao_executado() -> None:
    esperado = _colunas_schema_sql()
    assert set(esperado) == set(TABELAS)

    con = duckdb.connect(":memory:")
    try:
        carregar_mapbiomas(con, SNAP_MB)
        _inserir_app_recompor(con, SNAP18, "2026-11-18")
        for tabela in TABELAS:
            obtido = [
                (str(row[0]), str(row[1]).upper())
                for row in con.execute(f"DESCRIBE {tabela}").fetchall()
            ]
            assert obtido == esperado[tabela], tabela
    finally:
        con.close()
