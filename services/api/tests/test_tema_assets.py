"""Assets e referências do alternador de tema claro/escuro na vitrine."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.main import create_app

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


@pytest.fixture(scope="module")
def cliente():
    con = _banco.construir_banco()
    app = create_app(con)
    with TestClient(app) as c:
        yield c
    con.close()


def test_assets_tema_servidos(cliente: TestClient) -> None:
    for caminho in (
        "/terralens/assets/tema.css",
        "/terralens/assets/tema.js",
        "/terralens/assets/exportacao.css",
        "/terralens/assets/exportacao.js",
    ):
        r = cliente.get(caminho)
        assert r.status_code == 200, caminho
        assert r.text.strip(), caminho


@pytest.mark.parametrize(
    "url",
    [
        "/terralens/",
        "/terralens/consulta.html",
        "/terralens/triagem.html",
        "/terralens/acessibilidade.html",
        "/terralens/admin-indisponivel.html",
        "/terralens/admin.html",
    ],
)
def test_paginas_referenciam_tema(cliente: TestClient, url: str) -> None:
    html = cliente.get(url).text
    assert 'href="assets/tema.css"' in html, url
    assert 'src="assets/tema.js"' in html, url
