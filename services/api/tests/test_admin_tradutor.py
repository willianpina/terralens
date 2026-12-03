"""Área Administrativa do tradutor: estado, escolha persistida, chave na tela.

Prova o contrato de `GET/PUT /v1/admin/tradutor` e da chave
(`PUT/DELETE /v1/admin/tradutor/chave`): o defeito é a Maritaca
(sabia-4) sem chave; a escolha do fornecedor persiste num JSON ao
lado do banco e vale sem reiniciar; a chave lança-se **só** nesta
tela, fica em `terralens-segredos.json` no servidor e nunca volta em
nenhuma resposta; escolhas fora da área são 422.
"""

from __future__ import annotations

import json
from pathlib import Path

import duckdb
from fastapi.testclient import TestClient

from app.main import create_app
from app.tradutor import MaritacaTradutor, OllamaTradutor

CHAVE_TELA = "chave-da-tela-sentinela"


def _app(tmp_path: Path, monkeypatch):
    monkeypatch.delenv("TERRALENS_TRADUTOR", raising=False)
    app = create_app(
        con=duckdb.connect(":memory:"),
        caminho_config=tmp_path / "terralens-config.json",
    )
    return app, TestClient(app)


def test_estado_padrao_maritaca_sem_chave(tmp_path, monkeypatch) -> None:
    _, cliente = _app(tmp_path, monkeypatch)
    resposta = cliente.get("/v1/admin/tradutor")
    assert resposta.status_code == 200
    estado = resposta.json()
    assert estado["fornecedor"] == "maritaca"
    assert estado["modelo"] == "sabia-4"
    assert estado["maritaca"]["chave_configurada"] is False
    assert estado["maritaca"]["modelos"] == ["sabia-4", "sabiazinho-4", "S5"]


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
        json={"fornecedor": "maritaca", "modelo": "sabiazinho-4"},
    )
    assert resposta.status_code == 200
    assert isinstance(app.state.tradutor, MaritacaTradutor)
    assert app.state.tradutor.modelo == "sabiazinho-4"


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
    assert "sabia-4" in resposta.json()["detail"]


def test_guardar_chave_na_tela_nunca_volta_e_e_a_usada(tmp_path, monkeypatch) -> None:
    app, cliente = _app(tmp_path, monkeypatch)
    resposta = cliente.put("/v1/admin/tradutor/chave", json={"chave": CHAVE_TELA})
    assert resposta.status_code == 200
    assert resposta.json()["maritaca"]["chave_configurada"] is True
    assert CHAVE_TELA not in resposta.text

    # Nem o GET seguinte devolve a chave; o segredo vive só no ficheiro.
    assert CHAVE_TELA not in cliente.get("/v1/admin/tradutor").text
    segredos = tmp_path / "terralens-segredos.json"
    assert json.loads(segredos.read_text(encoding="utf-8")) == {
        "maritaca_api_key": CHAVE_TELA
    }
    # E nunca no ficheiro de configuração da escolha.
    cliente.put("/v1/admin/tradutor", json={"fornecedor": "maritaca"})
    config = (tmp_path / "terralens-config.json").read_text(encoding="utf-8")
    assert CHAVE_TELA not in config

    # É essa chave que o tradutor ativo usa ao traduzir.
    chamadas: list[dict] = []

    def post_falso(url: str, corpo: dict, timeout: float, cabecalhos=None):
        chamadas.append(cabecalhos)
        return {"choices": [{"message": {"content": "{}"}}]}

    monkeypatch.setattr("app.tradutor._post_json", post_falso)
    assert app.state.tradutor.traduzir("Imóveis de Sorriso") == {}
    assert chamadas == [{"Authorization": f"Bearer {CHAVE_TELA}"}]


def test_chave_da_tela_sobrevive_a_uma_nova_app(tmp_path, monkeypatch) -> None:
    _, cliente = _app(tmp_path, monkeypatch)
    cliente.put("/v1/admin/tradutor/chave", json={"chave": "chave-persistente"})
    app2 = create_app(
        con=duckdb.connect(":memory:"),
        caminho_config=tmp_path / "terralens-config.json",
    )
    estado = TestClient(app2).get("/v1/admin/tradutor").json()
    assert estado["maritaca"]["chave_configurada"] is True


def test_remover_chave_da_tela(tmp_path, monkeypatch) -> None:
    _, cliente = _app(tmp_path, monkeypatch)
    cliente.put("/v1/admin/tradutor/chave", json={"chave": "chave-a-remover"})
    resposta = cliente.delete("/v1/admin/tradutor/chave")
    assert resposta.status_code == 200
    assert resposta.json()["maritaca"]["chave_configurada"] is False
    assert not (tmp_path / "terralens-segredos.json").exists()


def test_guardar_chave_vazia_da_422(tmp_path, monkeypatch) -> None:
    _, cliente = _app(tmp_path, monkeypatch)
    resposta = cliente.put("/v1/admin/tradutor/chave", json={"chave": "   "})
    assert resposta.status_code == 422
    assert "vazia" in resposta.json()["detail"]


def test_modelo_descontinuado_guardado_volta_ao_defeito(tmp_path, monkeypatch) -> None:
    caminho = tmp_path / "terralens-config.json"
    caminho.write_text(
        json.dumps({"fornecedor": "maritaca", "modelo": "sabia-3"}),
        encoding="utf-8",
    )
    monkeypatch.delenv("TERRALENS_TRADUTOR", raising=False)
    app = create_app(con=duckdb.connect(":memory:"), caminho_config=caminho)
    estado = TestClient(app).get("/v1/admin/tradutor").json()
    assert estado["modelo"] == "sabia-4"
    assert isinstance(app.state.tradutor, MaritacaTradutor)
    assert app.state.tradutor.modelo == "sabia-4"


def test_ficheiro_corrompido_volta_ao_padrao(tmp_path, monkeypatch) -> None:
    caminho = tmp_path / "terralens-config.json"
    caminho.write_text("isto não é json", encoding="utf-8")
    monkeypatch.delenv("TERRALENS_TRADUTOR", raising=False)
    app = create_app(con=duckdb.connect(":memory:"), caminho_config=caminho)
    estado = TestClient(app).get("/v1/admin/tradutor").json()
    assert estado["fornecedor"] == "maritaca"
    assert isinstance(app.state.tradutor, MaritacaTradutor)
