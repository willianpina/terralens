"""Área Administrativa do tradutor: estado, escolha persistida, sem segredos.

Prova o contrato de `GET/PUT /v1/admin/tradutor`: o defeito é a
Maritaca (sabia-3), a escolha do Ollama persiste num JSON ao lado do
banco e passa a valer sem reiniciar, escolhas fora da área são 422, e
o valor da chave (`TERRALENS_MARITACA_API_KEY`) nunca aparece — nem
na resposta, nem no ficheiro de configuração.
"""

from __future__ import annotations

import json
from pathlib import Path

import duckdb
from fastapi.testclient import TestClient

from app.main import create_app
from app.tradutor import MaritacaTradutor, OllamaTradutor

CHAVE_SENTINELA = "chave-sentinela-que-nunca-pode-aparecer"


def _app(tmp_path: Path, monkeypatch):
    monkeypatch.setenv("TERRALENS_MARITACA_API_KEY", CHAVE_SENTINELA)
    app = create_app(
        con=duckdb.connect(":memory:"),
        caminho_config=tmp_path / "terralens-config.json",
    )
    return app, TestClient(app)


def test_estado_padrao_maritaca_sem_vazar_a_chave(tmp_path, monkeypatch) -> None:
    _, cliente = _app(tmp_path, monkeypatch)
    resposta = cliente.get("/v1/admin/tradutor")
    assert resposta.status_code == 200
    estado = resposta.json()
    assert estado["fornecedor"] == "maritaca"
    assert estado["modelo"] == "sabia-3"
    assert estado["maritaca"]["chave_configurada"] is True
    assert estado["maritaca"]["modelos"] == ["sabia-3", "sabiazinho-3"]
    assert CHAVE_SENTINELA not in resposta.text


def test_estado_sem_chave_assinala_nao_configurada(tmp_path, monkeypatch) -> None:
    monkeypatch.delenv("TERRALENS_MARITACA_API_KEY", raising=False)
    app = create_app(
        con=duckdb.connect(":memory:"),
        caminho_config=tmp_path / "terralens-config.json",
    )
    estado = TestClient(app).get("/v1/admin/tradutor").json()
    assert estado["maritaca"]["chave_configurada"] is False


def test_guardar_ollama_persiste_e_aplica_sem_reiniciar(tmp_path, monkeypatch) -> None:
    app, cliente = _app(tmp_path, monkeypatch)
    resposta = cliente.put(
        "/v1/admin/tradutor",
        json={"fornecedor": "ollama", "modelo": "qwen2.5:7b"},
    )
    assert resposta.status_code == 200
    assert resposta.json()["fornecedor"] == "ollama"
    assert resposta.json()["modelo"] == "qwen2.5:7b"
    assert isinstance(app.state.tradutor, OllamaTradutor)
    assert app.state.tradutor.modelo == "qwen2.5:7b"

    ficheiro = tmp_path / "terralens-config.json"
    assert json.loads(ficheiro.read_text(encoding="utf-8")) == {
        "fornecedor": "ollama",
        "modelo": "qwen2.5:7b",
    }
    assert CHAVE_SENTINELA not in ficheiro.read_text(encoding="utf-8")


def test_escolha_sobrevive_a_uma_nova_app(tmp_path, monkeypatch) -> None:
    _, cliente = _app(tmp_path, monkeypatch)
    cliente.put(
        "/v1/admin/tradutor",
        json={"fornecedor": "ollama", "modelo": "qwen2.5:7b"},
    )
    app2 = create_app(
        con=duckdb.connect(":memory:"),
        caminho_config=tmp_path / "terralens-config.json",
    )
    estado = TestClient(app2).get("/v1/admin/tradutor").json()
    assert estado["fornecedor"] == "ollama"
    assert isinstance(app2.state.tradutor, OllamaTradutor)


def test_guardar_maritaca_com_sabiazinho(tmp_path, monkeypatch) -> None:
    app, cliente = _app(tmp_path, monkeypatch)
    resposta = cliente.put(
        "/v1/admin/tradutor",
        json={"fornecedor": "maritaca", "modelo": "sabiazinho-3"},
    )
    assert resposta.status_code == 200
    assert isinstance(app.state.tradutor, MaritacaTradutor)
    assert app.state.tradutor.modelo == "sabiazinho-3"


def test_guardar_fornecedor_fora_da_area_da_422(tmp_path, monkeypatch) -> None:
    _, cliente = _app(tmp_path, monkeypatch)
    resposta = cliente.put("/v1/admin/tradutor", json={"fornecedor": "grok"})
    assert resposta.status_code == 422
    assert "maritaca ou ollama" in resposta.json()["detail"]


def test_guardar_modelo_maritaca_desconhecido_da_422(tmp_path, monkeypatch) -> None:
    _, cliente = _app(tmp_path, monkeypatch)
    resposta = cliente.put(
        "/v1/admin/tradutor",
        json={"fornecedor": "maritaca", "modelo": "sabia-9"},
    )
    assert resposta.status_code == 422
    assert "sabia-3" in resposta.json()["detail"]


def test_ficheiro_corrompido_volta_ao_padrao(tmp_path, monkeypatch) -> None:
    caminho = tmp_path / "terralens-config.json"
    caminho.write_text("isto não é json", encoding="utf-8")
    monkeypatch.delenv("TERRALENS_TRADUTOR", raising=False)
    app = create_app(con=duckdb.connect(":memory:"), caminho_config=caminho)
    estado = TestClient(app).get("/v1/admin/tradutor").json()
    assert estado["fornecedor"] == "maritaca"
    assert isinstance(app.state.tradutor, MaritacaTradutor)
