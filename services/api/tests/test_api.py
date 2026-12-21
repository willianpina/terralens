"""S06 etapa 3: API de filtros sobre o banco sem geometria (sem rede).

O banco é o de `banco_sem_geometria.py` (snapshots reais, sem spatial),
injetado na app. Os números são os de referência já aprovados no motor.
"""

from __future__ import annotations

import csv
import importlib.util
import io
import json
import socket
from pathlib import Path

import duckdb
import pytest
from fastapi.testclient import TestClient

from app.main import create_app, escapar_formula
from carcore.consulta.sql import montar_consulta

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

PEDIDO_94 = {
    "cod_municipio_ibge": ["5107925"],
    "condicao_grupo": "analisado_com_pendencias",
    "condicao_alterada_de": "2026-01-01",
    "condicao_alterada_ate": "2026-12-31",
}


@pytest.fixture(scope="module")
def cliente():
    con = _banco.construir_banco()
    app = create_app(con)
    with TestClient(app) as c:
        yield c
    con.close()


def test_post_consultas_94(cliente: TestClient) -> None:
    r = cliente.post("/v1/consultas", json=PEDIDO_94)
    assert r.status_code == 200, r.text
    corpo = r.json()
    assert corpo["n_resultados"] == 94
    assert corpo["area_declarada_ha"] == pytest.approx(9111.69, abs=0.01)
    assert corpo["area_declarada_rotulo"] == "soma das áreas declaradas"
    assert corpo["perfil_modulos_fiscais"]["ate_4"] == 89
    assert corpo["perfil_modulos_fiscais"]["de_4_a_15"] == 3
    assert corpo["perfil_modulos_fiscais"]["acima_de_15"] == 2
    assert corpo["filtro_normalizado"]["condicao_grupo"] == "analisado_com_pendencias"
    assert corpo["consulta_explicada"]
    assert corpo["fontes"]
    assert corpo["bytes"] > 0
    assert corpo["ms"] >= 0
    assert any("Não é parecer" in a for a in corpo["avisos"])
    assert corpo["imoveis_com_alerta_mapbiomas"] is None
    assert corpo["total_alertas_mapbiomas_validados"] is None


def test_consulta_mapbiomas_validados_nulo_sem_imovel_fato(cliente: TestClient) -> None:
    r = cliente.post("/v1/consultas", json=PEDIDO_94)
    assert r.status_code == 200, r.text
    corpo = r.json()
    assert "imoveis_com_alerta_mapbiomas" in corpo
    assert corpo["imoveis_com_alerta_mapbiomas"] is None
    assert corpo["total_alertas_mapbiomas_validados"] is None


def test_consulta_traz_medidor_com_referencia_medida(cliente: TestClient) -> None:
    r = cliente.post("/v1/consultas", json=PEDIDO_94)
    assert r.status_code == 200, r.text
    ref = r.json()["referencia_download_nacional"]
    # Content-Length do CSV nacional de temas do Sicar, medido em 03/12/2026.
    assert ref["bytes"] == 3594760858
    assert ref["medido_em"] == "03/12/2026"
    assert ref["fonte"].startswith("https://")


def test_get_imoveis_mesmo_resultado_que_post(cliente: TestClient) -> None:
    r = cliente.get(
        "/v1/imoveis",
        params=[
            ("cod_municipio_ibge", "5107925"),
            ("condicao_grupo", "analisado_com_pendencias"),
            ("condicao_alterada_de", "2026-01-01"),
            ("condicao_alterada_ate", "2026-12-31"),
        ],
    )
    assert r.status_code == 200, r.text
    assert r.json()["n_resultados"] == 94
    assert r.json()["filtro_normalizado"]["cod_municipio_ibge"] == ["5107925"]
    # Convenção de lista por vírgula dá o mesmo resultado.
    r2 = cliente.get(
        "/v1/imoveis",
        params={
            "cod_municipio_ibge": "5107925,5107925",
            "condicao_grupo": "analisado_com_pendencias",
            "condicao_alterada_de": "2026-01-01",
            "condicao_alterada_ate": "2026-12-31",
        },
    )
    assert r2.status_code == 200
    assert r2.json()["n_resultados"] == 94


def test_lista_municipios_ingeridos(cliente: TestClient) -> None:
    r = cliente.get("/v1/municipios")
    assert r.status_code == 200, r.text
    municipios = r.json()["municipios"]
    assert len(municipios) >= 1
    ibges = {m["cod_municipio_ibge"] for m in municipios}
    assert "5107925" in ibges
    sorriso = next(m for m in municipios if m["cod_municipio_ibge"] == "5107925")
    assert sorriso["wfs_imoveis"] == 2897
    assert sorriso.get("nome_municipio") == "Sorriso"


def test_resumo_municipio_http(cliente: TestClient) -> None:
    r = cliente.get("/v1/municipios/5107925/resumo")
    assert r.status_code == 200, r.text
    corpo = r.json()
    assert corpo["nome_municipio"] == "Sorriso"
    assert corpo["uf"] == "MT"
    assert corpo["wfs_imoveis"] == 2897
    assert corpo["temas_codigos"] == 2260
    assert corpo["sobreposicao_origem"]["TERRAS DA UNIÃO"] == 484
    assert corpo["sobreposicao_origem"]["ASSENTAMENTOS"] == 279
    assert corpo["sobreposicao_origem"]["UNIDADE DE CONSERVAÇÃO"] == 17
    assert corpo["sobreposicao_origem"]["ÁREAS EMBARGADAS SOBREPOSIÇÃO"] == 3
    assert corpo["tem_app_a_recompor"] == 369
    assert corpo["contexto_2026"] == {
        "aguardando_regularizacao": 372,
        "com_pendencias": 94,
        "em_conformidade": 53,
        "em_regularizacao": 6,
        "total": 525,
    }
    assert corpo["mapbiomas"]["alertas_municipio_total"] == 80
    assert corpo["mapbiomas"]["alertas_cruzados_imoveis"] == 69
    assert corpo["mapbiomas"]["imoveis_com_alerta"] == 63
    assert "alertas_unicos" not in corpo["mapbiomas"]
    assert corpo["ibama"]["termos"] == 84
    assert corpo["ibama"]["vigentes_com_poligono"] == 10
    assert corpo["deter_2026"]["alertas"] == 12
    assert corpo["prodes_2025"]["area_ha_no_limite"] == pytest.approx(28.7, abs=0.1)


def test_resumo_ibge_invalido_422(cliente: TestClient) -> None:
    assert cliente.get("/v1/municipios/123/resumo").status_code == 422
    assert cliente.get("/v1/municipios/abcdefg/resumo").status_code == 422


def test_tem_app_369_via_http(cliente: TestClient) -> None:
    r = cliente.get(
        "/v1/imoveis",
        params={"cod_municipio_ibge": "5107925", "tem_app_a_recompor": "true"},
    )
    assert r.status_code == 200, r.text
    assert r.json()["n_resultados"] == 369


def test_mapbiomas_desde_2024_11(cliente: TestClient) -> None:
    r = cliente.post(
        "/v1/consultas",
        json={
            "cod_municipio_ibge": ["5107925"],
            "tem_alerta_mapbiomas_desde": "2024-01-01",
        },
    )
    assert r.status_code == 200, r.text
    corpo = r.json()
    assert corpo["n_resultados"] == 11
    assert any(
        "MapBiomas Alerta, CC BY 4.0, acessado em 02/12/2026" in a
        for a in corpo["avisos"]
    )


def test_campo_desconhecido_422(cliente: TestClient) -> None:
    r = cliente.post("/v1/consultas", json={"campo_que_nao_existe": 1})
    assert r.status_code == 422
    r = cliente.get("/v1/imoveis", params={"campo_que_nao_existe": "1"})
    assert r.status_code == 422
    r = cliente.post("/v1/consultas", json={"limite": 1001})
    assert r.status_code == 422


def test_injecao_nao_altera_sql(cliente: TestClient) -> None:
    malicioso = "'; DROP TABLE imovel; --"
    r = cliente.get("/v1/imoveis", params={"adesao_pra": malicioso})
    assert r.status_code == 200, r.text
    # O banco continua íntegro depois do pedido.
    r2 = cliente.get("/v1/municipios/5107925/resumo")
    assert r2.status_code == 200
    assert r2.json()["wfs_imoveis"] == 2897


def test_formato_nao_muda_sql() -> None:
    """`formato` é da camada HTTP: o SQL do motor é o mesmo."""
    from app.main import ConsultaHTTP

    a = ConsultaHTTP(**PEDIDO_94, formato="json")
    b = ConsultaHTTP(**PEDIDO_94, formato="csv")
    assert montar_consulta(a.como_filtro()) == montar_consulta(b.como_filtro())
    assert "formato" not in a.como_filtro().model_dump()
    assert "anexo" not in a.como_filtro().model_dump()


def test_csv_mesmo_n_e_aviso(cliente: TestClient) -> None:
    r_json = cliente.post("/v1/consultas", json=PEDIDO_94)
    r_csv = cliente.post("/v1/consultas", json={**PEDIDO_94, "formato": "csv"})
    assert r_csv.status_code == 200
    assert r_csv.headers["content-type"].startswith("text/csv")
    assert "attachment" in r_csv.headers.get("content-disposition", "")
    assert "consulta-terralens.csv" in r_csv.headers.get("content-disposition", "")
    texto = r_csv.content.decode("utf-8")
    linhas = list(csv.reader(io.StringIO(texto)))
    cabecalho, registos = linhas[0], linhas[1:]
    assert len(registos) == r_json.json()["n_resultados"] == 94
    for coluna in ("fonte", "coletado_em", "versao_dado", "aviso"):
        assert coluna in cabecalho
    idx_aviso = cabecalho.index("aviso")
    assert all("Não é parecer" in linha[idx_aviso] for linha in registos)
    idx_fonte = cabecalho.index("fonte")
    assert all(linha[idx_fonte] for linha in registos)


def test_csv_mapbiomas_tem_citacao(cliente: TestClient) -> None:
    r = cliente.post(
        "/v1/consultas",
        json={
            "cod_municipio_ibge": ["5107925"],
            "tem_alerta_mapbiomas_desde": "2024-01-01",
            "formato": "csv",
        },
    )
    assert r.status_code == 200
    assert "MapBiomas Alerta, CC BY 4.0, acessado em 02/12/2026" in r.content.decode(
        "utf-8"
    )


def test_json_anexo_pede_um_unico_arquivo(cliente: TestClient) -> None:
    r = cliente.post("/v1/consultas", json={**PEDIDO_94, "anexo": True})
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("application/json")
    assert "attachment" in r.headers.get("content-disposition", "")
    assert "consulta-terralens.json" in r.headers.get("content-disposition", "")
    assert r.json()["n_resultados"] == 94


def test_get_imoveis_csv_anexo_nao_quebra_filtro(cliente: TestClient) -> None:
    r = cliente.get(
        "/v1/imoveis",
        params={
            "cod_municipio_ibge": "5107925",
            "condicao_grupo": "analisado_com_pendencias",
            "condicao_alterada_de": "2026-01-01",
            "condicao_alterada_ate": "2026-12-31",
            "formato": "csv",
            "anexo": "1",
        },
    )
    assert r.status_code == 200, r.text
    assert r.headers["content-type"].startswith("text/csv")
    assert "consulta-terralens.csv" in r.headers.get("content-disposition", "")


def test_escapar_formula_mecanica() -> None:
    assert escapar_formula("=CMD|calc") == "'=CMD|calc"
    assert escapar_formula("+1+1") == "'+1+1"
    assert escapar_formula("-2") == "'-2"
    assert escapar_formula("@SUM(A1)") == "'@SUM(A1)"
    assert escapar_formula("texto normal") == "texto normal"
    assert escapar_formula(42) == "42"


def test_fontes_endpoint(cliente: TestClient) -> None:
    r = cliente.get("/v1/fontes")
    assert r.status_code == 200, r.text
    fontes = r.json()["fontes"]
    assert fontes
    assert any(f["nome"] == "MapBiomas Alerta (API v2)" for f in fontes)
    assert all(not f["coletado_em"].endswith(" 00:00") for f in fontes)


def test_sem_rede_socket_bloqueado(cliente: TestClient, monkeypatch) -> None:
    # Sem rede: qualquer tentativa de LIGAR (connect/create_connection/
    # resolução DNS) levanta. O construtor socket.socket fica livre só
    # porque o portal do TestClient e o asyncio do Windows usam pipes
    # internos já abertos — nenhuma ligação TCP consegue sair. (No motor,
    # test_mapbiomas_sem_rede_socket_bloqueado bloqueia o próprio
    # socket.socket.)
    def bloqueado(*args, **kwargs):
        raise AssertionError("rede não pode ser usada")

    monkeypatch.setattr(socket, "create_connection", bloqueado)
    monkeypatch.setattr(socket, "getaddrinfo", bloqueado)
    monkeypatch.setattr(socket.socket, "connect", bloqueado)
    monkeypatch.setattr(socket.socket, "connect_ex", bloqueado)
    r = cliente.post("/v1/consultas", json=PEDIDO_94)
    assert r.status_code == 200
    assert r.json()["n_resultados"] == 94


def test_openapi_exemplos_reais(cliente: TestClient) -> None:
    r = cliente.get("/openapi.json")
    assert r.status_code == 200
    doc = json.dumps(r.json(), ensure_ascii=False)
    assert "Não é parecer nem decisão do órgão ambiental" in doc
    assert "analisado_com_pendencias" in doc
    assert "/v1/consultas" in doc
    assert "/v1/municipios/{ibge}/resumo" in doc


def test_abertura_somente_leitura(tmp_path: Path, monkeypatch) -> None:
    """A conexão que a API abre por caminho (env) é só-leitura."""
    caminho = tmp_path / "mini.duckdb"
    con = duckdb.connect(str(caminho))
    con.execute("CREATE TABLE t (a INTEGER)")
    con.close()
    monkeypatch.setenv("TERRALENS_DUCKDB_PATH", str(caminho))
    app = create_app()
    try:
        with pytest.raises(Exception):
            app.state.con.execute("INSERT INTO t VALUES (1)")
    finally:
        app.state.con.close()
