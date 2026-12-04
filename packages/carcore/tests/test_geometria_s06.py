"""S06 consulta d3-1: leitura de geometria dos imóveis do resultado.

Dois caminhos separados, como manda o plano:

- **Caminho provado neste PC** — um `con` falso, duck-typed, regista o
  SQL e os parâmetros: prova-se a montagem (`ST_AsGeoJSON`, só
  placeholders `?`, lotes, deduplicação) sem precisar de `spatial`.
- **Caminho real** — um teste `@pytest.mark.spatial` com uma tabela
  mínima com geometria; neste PC sem a extensão ele falha (esperado) e
  a prova é no CI / na máquina da demonstração.

O caminho degradado (sem `spatial` / sem coluna `geom`) é provado na
camada HTTP, em `services/api/tests/test_tela.py`, contra o banco sem
geometria.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from carcore.consulta.executar import geometrias_do_geojson, geometrias_dos_imoveis
from carcore.db import connect as conectar_com_spatial

GEO_A = {"type": "Polygon", "coordinates": [[[0.0, 0.0], [1.0, 0.0], [1.0, 1.0], [0.0, 0.0]]]}
GEO_B = {"type": "Polygon", "coordinates": [[[2.0, 2.0], [3.0, 2.0], [3.0, 3.0], [2.0, 2.0]]]}


class _CursorFalso:
    def __init__(self, linhas: list[tuple[Any, Any]]) -> None:
        self._linhas = linhas

    def fetchall(self) -> list[tuple[Any, Any]]:
        return list(self._linhas)


class ConFalso:
    """`con` duck-typed: responde às consultas de geometria pelos parâmetros.

    Regista cada `(sql, parametros)` para os testes provarem a montagem:
    se a função interpolasse códigos no texto SQL, eles apareceriam
    aqui e as linhas (devolvidas só por parâmetro) deixariam de bater.
    """

    def __init__(
        self, geometrias: dict[str, Any], erro_load: Exception | None = None
    ) -> None:
        self._geometrias = geometrias
        self._erro_load = erro_load
        self.chamadas: list[tuple[str, list[Any] | None]] = []

    def execute(self, sql: str, parametros: Any = None) -> _CursorFalso:
        registados = list(parametros) if parametros is not None else None
        self.chamadas.append((sql, registados))
        if sql.startswith("LOAD spatial") and self._erro_load is not None:
            raise self._erro_load
        if "ST_AsGeoJSON" not in sql:
            # LOAD spatial e outras instruções sem linhas.
            return _CursorFalso([])
        assert registados is not None
        return _CursorFalso(
            [(cod, self._geometrias[cod]) for cod in registados if cod in self._geometrias]
        )

    @property
    def consultas_geometria(self) -> list[tuple[str, list[Any] | None]]:
        return [(s, p) for s, p in self.chamadas if "ST_AsGeoJSON" in s]


def test_sem_codigos_nao_consulta() -> None:
    con = ConFalso({})
    assert geometrias_dos_imoveis(con, []) == {}
    # Sem códigos, nenhuma consulta de geometria — mas a disponibilidade
    # é sondada com o LOAD, para o ambiente sem geometria emergir.
    assert con.consultas_geometria == []
    assert [sql for sql, _ in con.chamadas] == ["LOAD spatial;"]


def test_sem_codigos_propaga_falha_do_load() -> None:
    con = ConFalso({}, erro_load=RuntimeError("spatial em falta"))
    with pytest.raises(RuntimeError, match="spatial em falta"):
        geometrias_dos_imoveis(con, [])
    assert con.consultas_geometria == []


def test_montagem_com_placeholders_e_parametros() -> None:
    con = ConFalso({"CAR-A": json.dumps(GEO_A), "CAR-B": json.dumps(GEO_B)})
    resultado = geometrias_dos_imoveis(con, ["CAR-A", "CAR-B"])

    assert resultado == {"CAR-A": GEO_A, "CAR-B": GEO_B}
    assert len(con.consultas_geometria) == 1
    sql, parametros = con.consultas_geometria[0]
    assert parametros == ["CAR-A", "CAR-B"]
    assert "ST_AsGeoJSON(geom)" in sql
    assert "FROM imovel" in sql
    assert "IN (?, ?)" in sql
    assert "geom IS NOT NULL" in sql
    # Nenhum código interpolado no texto do SQL.
    assert "CAR-A" not in sql
    assert "CAR-B" not in sql
    # Em runtime só LOAD, nunca INSTALL.
    assert any(sql.startswith("LOAD spatial") for sql, _ in con.chamadas)
    assert not any("INSTALL" in sql for sql, _ in con.chamadas)


def test_em_lotes_respeita_o_tamanho() -> None:
    codigos = [f"CAR-{i}" for i in range(5)]
    con = ConFalso({cod: json.dumps(GEO_A) for cod in codigos})

    resultado = geometrias_dos_imoveis(con, codigos, tamanho_lote=2)

    assert set(resultado) == set(codigos)
    tamanhos = [len(p or []) for _, p in con.consultas_geometria]
    assert tamanhos == [2, 2, 1]


def test_codigos_repetidos_so_sao_pedidos_uma_vez() -> None:
    con = ConFalso({"CAR-A": json.dumps(GEO_A), "CAR-B": json.dumps(GEO_B)})

    resultado = geometrias_dos_imoveis(con, ["CAR-A", "CAR-A", "CAR-B", "CAR-A"])

    assert resultado == {"CAR-A": GEO_A, "CAR-B": GEO_B}
    assert len(con.consultas_geometria) == 1
    _, parametros = con.consultas_geometria[0]
    assert parametros == ["CAR-A", "CAR-B"]


def test_ignora_ausentes_e_aceita_geometria_ja_descodificada() -> None:
    con = ConFalso(
        {
            "CAR-A": None,  # linha devolvida sem geometria: não entra
            "CAR-B": GEO_B,  # já objeto (não texto): passa como está
            "CAR-C": json.dumps(GEO_A),  # texto GeoJSON: é descodificado
        }
    )

    resultado = geometrias_dos_imoveis(con, ["CAR-A", "CAR-B", "CAR-C", "CAR-FORA"])

    assert resultado == {"CAR-B": GEO_B, "CAR-C": GEO_A}


def test_tamanho_de_lote_invalido() -> None:
    con = ConFalso({"CAR-A": json.dumps(GEO_A)})
    with pytest.raises(ValueError, match="tamanho_lote"):
        geometrias_dos_imoveis(con, ["CAR-A"], tamanho_lote=0)
    assert con.consultas_geometria == []


def _geojson_de_teste(tmp_path: Path) -> Path:
    caminho = tmp_path / "snapshot_imoveis.geojson"
    dados = {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "properties": {"cod_imovel": "CAR-A"},
                "geometry": GEO_A,
            },
            {
                "type": "Feature",
                "properties": {"cod_imovel": "CAR-B"},
                "geometry": GEO_B,
            },
            {
                "type": "Feature",
                "properties": {"cod_imovel": "CAR-SEM-GEOMETRIA"},
                "geometry": None,
            },
        ],
    }
    caminho.write_text(json.dumps(dados), encoding="utf-8")
    return caminho


def test_geometrias_do_geojson_devolve_so_os_pedidos(tmp_path: Path) -> None:
    caminho = _geojson_de_teste(tmp_path)
    resultado = geometrias_do_geojson(["CAR-B", "CAR-A", "CAR-B"], caminho)
    assert resultado == {"CAR-B": GEO_B, "CAR-A": GEO_A}


def test_geometrias_do_geojson_ausente_nao_inventa(tmp_path: Path) -> None:
    caminho = _geojson_de_teste(tmp_path)
    assert geometrias_do_geojson(["CAR-INEXISTENTE"], caminho) == {}
    assert geometrias_do_geojson(["CAR-SEM-GEOMETRIA"], caminho) == {}
    assert geometrias_do_geojson([], caminho) == {}


def test_geometrias_do_geojson_ficheiro_em_falta(tmp_path: Path) -> None:
    with pytest.raises(OSError):
        geometrias_do_geojson(["CAR-A"], tmp_path / "nao-existe.geojson")


@pytest.mark.spatial
def test_geometrias_reais_com_spatial() -> None:
    """Prova real (CI): tabela mínima com `geom`, polígono por imóvel."""
    con = conectar_com_spatial(":memory:")
    try:
        con.execute("CREATE TABLE imovel (cod_imovel VARCHAR, geom GEOMETRY)")
        con.execute(
            "INSERT INTO imovel VALUES "
            "('CAR-A', ST_GeomFromText('POLYGON ((0 0, 2 0, 2 2, 0 2, 0 0))')), "
            "('CAR-B', ST_GeomFromText('POLYGON ((5 5, 6 5, 6 6, 5 6, 5 5))')), "
            "('CAR-SEM', NULL)"
        )

        resultado = geometrias_dos_imoveis(con, ["CAR-A", "CAR-SEM", "CAR-INEXISTENTE"])

        # Um polígono só para o imóvel pedido com geometria: o de fora
        # do pedido não entra e o sem geometria não é inventado.
        assert set(resultado) == {"CAR-A"}
        assert resultado["CAR-A"]["type"] == "Polygon"
        assert resultado["CAR-A"]["coordinates"] == [
            [[0.0, 0.0], [2.0, 0.0], [2.0, 2.0], [0.0, 2.0], [0.0, 0.0]]
        ]
    finally:
        con.close()
