"""Modo público: admin ausente, chave por env, teto em /v1/perguntar."""

from __future__ import annotations

import json

import duckdb
from fastapi.testclient import TestClient

import app.main as main_mod
from app.main import create_app
from app.tradutor import MaritacaTradutor, TradutorIndisponivel

RESULTADO_MINIMO = {
    "n_resultados": 0,
    "n_devolvidos": 0,
    "area_declarada_ha": None,
    "modulos_fiscais_nao_informados": 0,
    "imoveis": [],
    "filtro_normalizado": {},
    "consulta_explicada": "teste",
    "avisos": [],
    "fontes": [],
}


class TradutorFalso:
    fornecedor = "falso"

    def __init__(self) -> None:
        self.perguntas: list[str] = []

    def traduzir(self, pergunta: str) -> dict:
        self.perguntas.append(pergunta)
        return {"cod_municipio_ibge": ["5107925"]}


def _app_publico(tmp_path, monkeypatch, *, limite: str = "100"):
    monkeypatch.setenv("TERRALENS_MODO_PUBLICO", "1")
    monkeypatch.setenv("TERRALENS_PERGUNTAR_LIMITE", limite)
    monkeypatch.delenv("TERRALENS_TRADUTOR", raising=False)
    monkeypatch.setattr(main_mod, "consultar", lambda *a, **k: dict(RESULTADO_MINIMO))
    tradutor = TradutorFalso()
    app = create_app(
        con=duckdb.connect(":memory:"),
        tradutor=tradutor,
        caminho_config=tmp_path / "terralens-config.json",
    )
    return app, TestClient(app), tradutor


def test_demo_expoe_modo_publico_e_teto(tmp_path, monkeypatch) -> None:
    _, cliente, _ = _app_publico(tmp_path, monkeypatch, limite="100")
    corpo = cliente.get("/v1/demo").json()
    assert corpo["modo_publico"] is True
    assert corpo["perguntar"] == {"limite": 100, "usados": 0, "restantes": 100}


def test_demo_teto_padrao_cem_sem_env(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("TERRALENS_MODO_PUBLICO", "1")
    monkeypatch.delenv("TERRALENS_PERGUNTAR_LIMITE", raising=False)
    monkeypatch.setattr(main_mod, "consultar", lambda *a, **k: dict(RESULTADO_MINIMO))
    app = create_app(
        con=duckdb.connect(":memory:"),
        tradutor=TradutorFalso(),
        caminho_config=tmp_path / "terralens-config.json",
    )
    corpo = TestClient(app).get("/v1/demo").json()
    assert corpo["perguntar"]["limite"] == 100


def test_admin_api_e_pagina_dao_404_no_modo_publico(tmp_path, monkeypatch) -> None:
    _, cliente, _ = _app_publico(tmp_path, monkeypatch)
    assert cliente.get("/v1/admin/tradutor").status_code == 404
    assert (
        cliente.put("/v1/admin/tradutor", json={"fornecedor": "ollama"}).status_code
        == 404
    )
    assert (
        cliente.put(
            "/v1/admin/tradutor/chave", json={"chave": "nao-deve-passar"}
        ).status_code
        == 404
    )
    assert cliente.delete("/v1/admin/tradutor/chave").status_code == 404
    pagina_admin = cliente.get("/terralens/admin.html")
    assert pagina_admin.status_code == 200, pagina_admin.text
    assert "Configuração não está nesta vitrine" in pagina_admin.text
    assert 'id="form-tradutor"' not in pagina_admin.text


def test_chave_por_ambiente_sem_ficheiro(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("TERRALENS_MODO_PUBLICO", "1")
    monkeypatch.setenv("TERRALENS_MARITACA_API_KEY", "chave-do-host")
    monkeypatch.delenv("TERRALENS_TRADUTOR", raising=False)
    app = create_app(
        con=duckdb.connect(":memory:"),
        caminho_config=tmp_path / "terralens-config.json",
    )
    assert isinstance(app.state.tradutor, MaritacaTradutor)
    assert app.state.tradutor._chave == "chave-do-host"
    assert TestClient(app).get("/v1/admin/tradutor").status_code == 404


def test_modo_publico_ignora_ficheiro_de_segredos(tmp_path, monkeypatch) -> None:
    """Mesmo com JSON ao lado do banco, o público só usa o secret do host."""
    monkeypatch.setenv("TERRALENS_MODO_PUBLICO", "1")
    monkeypatch.setenv("TERRALENS_MARITACA_API_KEY", "chave-do-host")
    monkeypatch.delenv("TERRALENS_TRADUTOR", raising=False)
    config = tmp_path / "terralens-config.json"
    (tmp_path / "terralens-segredos.json").write_text(
        json.dumps({"maritaca_api_key": "chave-do-ficheiro-nao-usar"}),
        encoding="utf-8",
    )
    app = create_app(
        con=duckdb.connect(":memory:"),
        caminho_config=config,
    )
    assert isinstance(app.state.tradutor, MaritacaTradutor)
    assert app.state.tradutor._chave == "chave-do-host"


def test_modo_publico_desliga_openapi(tmp_path, monkeypatch) -> None:
    _, cliente, _ = _app_publico(tmp_path, monkeypatch)
    assert cliente.get("/docs").status_code == 404
    assert cliente.get("/redoc").status_code == 404
    assert cliente.get("/openapi.json").status_code == 404


def test_perguntar_respeita_teto_de_20(tmp_path, monkeypatch) -> None:
    _, cliente, tradutor = _app_publico(tmp_path, monkeypatch, limite="2")
    assert (
        cliente.post("/v1/perguntar", json={"pergunta": "Imóveis de Sorriso"}).status_code
        == 200
    )
    assert (
        cliente.post("/v1/perguntar", json={"pergunta": "Imóveis de Sorriso"}).status_code
        == 200
    )
    esgotado = cliente.post("/v1/perguntar", json={"pergunta": "Imóveis de Sorriso"})
    assert esgotado.status_code == 429
    assert "limite" in esgotado.json()["detail"]
    assert len(tradutor.perguntas) == 2
    demo = cliente.get("/v1/demo").json()["perguntar"]
    assert demo == {"limite": 2, "usados": 2, "restantes": 0}


def test_tradutor_indisponivel_devolve_cota(tmp_path, monkeypatch) -> None:
    class _Cai:
        fornecedor = "falso"

        def traduzir(self, pergunta: str) -> dict:
            raise TradutorIndisponivel("sem chave")

    monkeypatch.setenv("TERRALENS_MODO_PUBLICO", "1")
    monkeypatch.setenv("TERRALENS_PERGUNTAR_LIMITE", "1")
    monkeypatch.delenv("TERRALENS_TRADUTOR", raising=False)
    monkeypatch.setattr(main_mod, "consultar", lambda *a, **k: dict(RESULTADO_MINIMO))
    app = create_app(
        con=duckdb.connect(":memory:"),
        tradutor=_Cai(),
        caminho_config=tmp_path / "terralens-config.json",
    )
    cliente = TestClient(app)
    assert (
        cliente.post("/v1/perguntar", json={"pergunta": "Imóveis de Sorriso"}).status_code
        == 503
    )
    assert cliente.get("/v1/demo").json()["perguntar"] == {
        "limite": 1,
        "usados": 0,
        "restantes": 1,
    }


def test_consultas_por_filtro_nao_contam_no_teto(tmp_path, monkeypatch) -> None:
    _, cliente, _ = _app_publico(tmp_path, monkeypatch, limite="1")
    for _ in range(3):
        assert (
            cliente.post(
                "/v1/consultas", json={"cod_municipio_ibge": ["5107925"]}
            ).status_code
            == 200
        )
    assert cliente.get("/v1/demo").json()["perguntar"]["usados"] == 0


def test_teto_persiste_entre_apps(tmp_path, monkeypatch) -> None:
    _, cliente, _ = _app_publico(tmp_path, monkeypatch, limite="1")
    assert (
        cliente.post("/v1/perguntar", json={"pergunta": "Imóveis de Sorriso"}).status_code
        == 200
    )
    monkeypatch.setenv("TERRALENS_MODO_PUBLICO", "1")
    monkeypatch.setenv("TERRALENS_PERGUNTAR_LIMITE", "1")
    monkeypatch.setattr(main_mod, "consultar", lambda *a, **k: dict(RESULTADO_MINIMO))
    app2 = create_app(
        con=duckdb.connect(":memory:"),
        tradutor=TradutorFalso(),
        caminho_config=tmp_path / "terralens-config.json",
    )
    assert (
        TestClient(app2)
        .post("/v1/perguntar", json={"pergunta": "outra"})
        .status_code
        == 429
    )


def test_modo_local_mantem_admin_sem_teto(tmp_path, monkeypatch) -> None:
    monkeypatch.delenv("TERRALENS_MODO_PUBLICO", raising=False)
    monkeypatch.delenv("TERRALENS_PERGUNTAR_LIMITE", raising=False)
    monkeypatch.delenv("TERRALENS_TRADUTOR", raising=False)
    app = create_app(
        con=duckdb.connect(":memory:"),
        caminho_config=tmp_path / "terralens-config.json",
    )
    cliente = TestClient(app)
    assert cliente.get("/v1/demo").json() == {
        "modo_publico": False,
        "perguntar": {"limite": None, "usados": None, "restantes": None},
    }
    assert cliente.get("/v1/admin/tradutor").status_code == 200
