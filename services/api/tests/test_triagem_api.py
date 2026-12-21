"""S07 adiantada: GET /v1/triagem sobre `imovel_fato` (sem rede, sem spatial)."""

from __future__ import annotations

import duckdb
import pytest
from fastapi.testclient import TestClient

from app.main import create_app

FONTE = "SICAR/WFS + dados.gov.br/CAR + IBAMA + INPE"


def _con_com_fatos() -> duckdb.DuckDBPyConnection:
    con = duckdb.connect(":memory:")
    con.execute(
        "CREATE TABLE imovel_fato ("
        "cod_imovel VARCHAR, tipo_fato VARCHAR, valor VARCHAR, "
        "unidade VARCHAR, fonte VARCHAR, data_fonte VARCHAR, "
        "snapshot_ids VARCHAR, regra VARCHAR)"
    )
    linhas = [
        ("MT-1", "condicao_wfs", "Aguardando análise", None, "R3"),
        ("MT-1", "prodes_2020_2025_poligonos_intersectantes", "9", "poligono", "R5"),
        ("MT-1", "deter_2024_2026_desmatamento_intersectante", "2", "alerta", "R6"),
        ("MT-1", "alertas_mapbiomas_validados", "3", "alerta", "R13"),
        ("MT-2", "condicao_wfs", "Em análise", None, "R3"),
    ]
    for cod, tipo, valor, unidade, regra in linhas:
        con.execute(
            "INSERT INTO imovel_fato VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            [cod, tipo, valor, unidade, FONTE, "18/11/2026",
             '["2026-11-18"]', regra],
        )
    return con


@pytest.fixture(scope="module")
def cliente():
    con = _con_com_fatos()
    with TestClient(create_app(con)) as c:
        yield c
    con.close()


def test_get_triagem_json(cliente: TestClient) -> None:
    r = cliente.get("/v1/triagem")
    assert r.status_code == 200, r.text
    corpo = r.json()
    assert corpo["total"] == 2
    por_cod = {ln["registro_car"]: ln for ln in corpo["linhas"]}
    assert por_cod["MT-1"]["prodes_2020_2025_poligonos_intersectantes"] == "9"
    assert por_cod["MT-1"]["alertas_mapbiomas_validados"] == "3"
    assert por_cod["MT-2"]["deter_2024_2026_desmatamento_intersectante"] == (
        "não informado"
    )
    imovel = {i["cod_imovel"]: i for i in corpo["imoveis"]}["MT-1"]
    regras = {f["tipo_fato"]: f["regra"] for f in imovel["fatos"]}
    assert regras["prodes_2020_2025_poligonos_intersectantes"] == "R5"
    assert regras["alertas_mapbiomas_validados"] == "R13"
    assert "Não é parecer nem decisão" in corpo["avisos"][0]


def test_get_triagem_csv_equivalente(cliente: TestClient) -> None:
    r = cliente.get("/v1/triagem", params={"formato": "csv"})
    assert r.status_code == 200, r.text
    assert r.headers["content-type"].startswith("text/csv")
    assert "attachment" in r.headers.get("content-disposition", "")
    assert "triagem-terralens.csv" in r.headers.get("content-disposition", "")
    linhas = r.text.strip().splitlines()
    assert "alertas_mapbiomas_validados" in linhas[0]
    assert "indicio_outra_versao_car" in linhas[0]
    assert linhas[0].startswith("registro_car,condicao_wfs,")
    assert any(ln.startswith("MT-1,") for ln in linhas)
    assert "Não é parecer nem decisão" in r.text


def test_formato_invalido_422(cliente: TestClient) -> None:
    r = cliente.get("/v1/triagem", params={"formato": "xml"})
    assert r.status_code == 422
    assert "formato" in r.json()["detail"]


def test_sem_tabela_lote_vazio_sem_erro() -> None:
    con = duckdb.connect(":memory:")
    with TestClient(create_app(con)) as c:
        r = c.get("/v1/triagem")
    con.close()
    assert r.status_code == 200, r.text
    corpo = r.json()
    assert corpo["total"] == 0
    assert any("indisponível neste banco" in a for a in corpo["avisos"])


# Códigos reais citados no projeto (Sorriso-MT e o imóvel de campo do DF).
COD_COM_FATOS = "MT-5107925-B42AC82FA038429784D951181704FC1A"
COD_SEM_FATOS = "DF-5300108-46133B985A88430BBA4A31DAF019F83E"


def _con_com_fatos_car() -> duckdb.DuckDBPyConnection:
    con = duckdb.connect(":memory:")
    con.execute(
        "CREATE TABLE imovel_fato ("
        "cod_imovel VARCHAR, tipo_fato VARCHAR, valor VARCHAR, "
        "unidade VARCHAR, fonte VARCHAR, data_fonte VARCHAR, "
        "snapshot_ids VARCHAR, regra VARCHAR)"
    )
    con.execute(
        "INSERT INTO imovel_fato VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        [COD_COM_FATOS, "condicao_wfs", "Analisado com pendências", None,
         FONTE, "18/11/2026", '["2026-11-18"]', "R3"],
    )
    return con


@pytest.fixture(scope="module")
def cliente_post():
    con = _con_com_fatos_car()
    with TestClient(create_app(con)) as c:
        yield c
    con.close()


def test_post_triagem_separa_encontrados_sem_fatos_e_invalidos(
    cliente_post: TestClient,
) -> None:
    r = cliente_post.post(
        "/v1/triagem",
        json={
            "codigos": [COD_COM_FATOS.lower(), COD_SEM_FATOS, "codigo-invalido"]
        },
    )
    assert r.status_code == 200, r.text
    corpo = r.json()
    assert corpo["total"] == 1
    assert corpo["linhas"][0]["registro_car"] == COD_COM_FATOS
    assert corpo["codigos_sem_fatos"] == [COD_SEM_FATOS]
    assert corpo["codigos_invalidos"] == ["CODIGO-INVALIDO"]


def test_post_triagem_lista_vazia_ou_acima_de_500_da_422(
    cliente_post: TestClient,
) -> None:
    r = cliente_post.post("/v1/triagem", json={"codigos": []})
    assert r.status_code == 422
    muitos = [f"MT-5107925-{i:032X}" for i in range(501)]
    r = cliente_post.post("/v1/triagem", json={"codigos": muitos})
    assert r.status_code == 422
