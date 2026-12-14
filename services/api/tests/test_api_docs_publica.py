"""Documentação pública estática (/terralens/api) no modo público."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import duckdb
from fastapi.testclient import TestClient

import app.main as main_mod
from app.main import create_app
from app.openapi_leitura import filtrar_openapi_leitura

ROOT = Path(__file__).resolve().parents[1]
SPEC_ESTATICO = ROOT / "app" / "static" / "api" / "openapi-leitura.json"

_spec = importlib.util.spec_from_file_location(
    "banco_sem_geometria",
    Path(__file__).resolve().parents[3]
    / "packages"
    / "carcore"
    / "tests"
    / "banco_sem_geometria.py",
)
assert _spec is not None and _spec.loader is not None
_banco = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_banco)


def _cliente_publico(tmp_path, monkeypatch) -> TestClient:
    monkeypatch.setenv("TERRALENS_MODO_PUBLICO", "1")
    monkeypatch.setattr(main_mod, "consultar", lambda *a, **k: {"linhas": []})
    app = create_app(
        con=duckdb.connect(":memory:"),
        caminho_config=tmp_path / "terralens-config.json",
    )
    return TestClient(app)


def test_modo_publico_serve_docs_estaticos(tmp_path, monkeypatch) -> None:
    cliente = _cliente_publico(tmp_path, monkeypatch)
    pagina = cliente.get("/terralens/api/")
    assert pagina.status_code == 200, pagina.text
    assert "redoc" in pagina.text.lower()
    assert cliente.get("/terralens/api/openapi-leitura.json").status_code == 200
    assert cliente.get("/docs").status_code == 404
    assert cliente.get("/openapi.json").status_code == 404


def test_openapi_leitura_sem_admin() -> None:
    doc = json.loads(SPEC_ESTATICO.read_text(encoding="utf-8"))
    paths = doc.get("paths", {})
    assert paths
    for path in paths:
        assert not path.startswith("/v1/admin"), path
    assert "/v1/consultas" in paths
    assert "/v1/municipios" in paths
    assert "/v1/municipios/{ibge}/resumo" in paths
    assert "put" not in {m.lower() for ops in paths.values() for m in ops}


def test_openapi_leitura_sincronizado_com_app() -> None:
    con = _banco.construir_banco()
    try:
        app = create_app(con)
        esperado = filtrar_openapi_leitura(app.openapi())
    finally:
        con.close()
    atual = json.loads(SPEC_ESTATICO.read_text(encoding="utf-8"))
    assert atual["paths"].keys() == esperado["paths"].keys()
    for path in atual["paths"]:
        assert not path.startswith("/v1/admin"), path