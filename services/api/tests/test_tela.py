"""S06 tela: /terralens servida pela API (mesma origem), painel d3-3.

A página é estática e fiel à tela aprovada; nenhum número de referência
pode estar escrito nela — tudo vem de /v1/municipios/{ibge}/resumo.
"""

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


def test_tela_servida_na_mesma_origem(cliente: TestClient) -> None:
    r = cliente.get("/terralens/")
    assert r.status_code == 200, r.text
    assert "TERRALENS" in r.text
    assert "Painel municipal" in r.text
    # O aviso fixo está na página mesmo antes de carregar os dados.
    assert "Não é parecer nem decisão do órgão ambiental" in r.text


def test_tela_busca_os_numeros_na_api(cliente: TestClient) -> None:
    r = cliente.get("/terralens/")
    assert r.status_code == 200
    # A página pede o resumo ao vivo; os valores de referência não estão
    # escritos nela (placeholders até a resposta chegar).
    assert "/v1/municipios/5107925/resumo" in r.text
    assert "2.897" not in r.text
    assert "9.111" not in r.text
    assert "1.138" not in r.text


def test_resumo_http_traz_distribuicao_e_serie(cliente: TestClient) -> None:
    corpo = cliente.get("/v1/municipios/5107925/resumo").json()
    distribuicao = {d["condicao"]: d["imoveis"] for d in corpo["condicao_distribuicao"]}
    assert distribuicao["Aguardando análise"] == 1138
    assert sum(distribuicao.values()) == 2897
    serie = corpo["ultima_mudanca_mensal_2026"]
    assert [s["total"] for s in serie] == [60, 18, 29, 188, 60, 52, 42, 40, 45, 41, 37, 0]
    assert sum(s["com_pendencias"] for s in serie) == 94
