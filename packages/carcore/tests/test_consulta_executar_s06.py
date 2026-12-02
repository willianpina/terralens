"""S06 Fase 4: consultar, paginação, avisos e filtro MapBiomas."""

from __future__ import annotations

import importlib.util
import json
import socket
from datetime import date
from pathlib import Path

import pytest

from carcore.consulta.executar import consultar, resumo_municipio
from carcore.consulta.filtros import Filtro

_spec = importlib.util.spec_from_file_location(
    "banco_sem_geometria", Path(__file__).with_name("banco_sem_geometria.py")
)
assert _spec is not None and _spec.loader is not None
_banco = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_banco)
construir_banco = _banco.construir_banco
SNAP18 = _banco.SNAP18
SNAP_MB = _banco.SNAP_MB

BAFA = "MT-5107925-BAFA0A74CB244561BFB0B4C47E16E873"
CB = "MT-5107925-15CB2D5A861C4808B62546AE61626BDA"


@pytest.fixture(scope="module")
def con_exec():
    con = construir_banco()
    yield con
    con.close()


def test_consulta_94(con_exec) -> None:
    r = consultar(
        con_exec,
        Filtro(
            cod_municipio_ibge=["5107925"],
            condicao_grupo="analisado_com_pendencias",
            condicao_alterada_de=date(2026, 1, 1),
            condicao_alterada_ate=date(2026, 12, 31),
        ),
    )
    assert r["n_resultados"] == 94
    assert r["area_declarada_ha"] == pytest.approx(9111.69, abs=0.01)
    assert r["perfil_modulos_fiscais"]["ate_4"] == 89
    assert r["perfil_modulos_fiscais"]["de_4_a_15"] == 3
    assert r["perfil_modulos_fiscais"]["acima_de_15"] == 2
    assert any("parecer" in a for a in r["avisos"])
    assert any("última mudança de condição" in a for a in r["avisos"])
    assert r["fontes"]


def test_consulta_paginacao_sem_repetir(con_exec) -> None:
    base = {
        "cod_municipio_ibge": ["5107925"],
        "condicao_grupo": "analisado_com_pendencias",
        "condicao_alterada_de": date(2026, 1, 1),
        "condicao_alterada_ate": date(2026, 12, 31),
        "limite": 10,
    }
    vistos: list[str] = []
    cursor = None
    total = None
    for _ in range(20):
        r = consultar(con_exec, Filtro(cursor=cursor, **base))
        total = r["n_resultados"]
        vistos.extend(linha["cod_imovel"] for linha in r["linhas"])
        cursor = r["proximo_cursor"]
        if cursor is None:
            break
    assert total == 94
    assert len(vistos) == 94
    assert len(set(vistos)) == 94


def _esperado_mapbiomas(corte: str) -> tuple[set[str], int]:
    """Esperado independente: JSON do snapshot em Python, sem SQL."""
    wfs = json.loads((SNAP18 / "sorriso_imoveis.geojson").read_bytes().decode("utf-8"))
    wfs_codes = {f["properties"]["cod_imovel"] for f in wfs["features"]}
    alertas: dict[int, dict] = {}
    for nome in ("mapbiomas_alerta_municipio_5107925.json",):
        for a in json.loads((SNAP_MB / nome).read_bytes().decode("utf-8")):
            alertas[a["alertCode"]] = a
    for imovel in json.loads(
        (SNAP_MB / "mapbiomas_alerta_imoveis_referencia.json").read_bytes().decode("utf-8")
    ):
        for a in imovel.get("alerts") or []:
            alertas.setdefault(a["alertCode"], a)
    codigos: set[str] = set()
    todos: set[str] = set()
    for a in alertas.values():
        for c in a.get("crossedRuralProperties") or []:
            todos.add(c["code"])
            if a["detectedAt"][:10] >= corte:
                codigos.add(c["code"])
    return codigos & wfs_codes, len(todos - wfs_codes)


def test_mapbiomas_desde_2024_independente(con_exec) -> None:
    esperado, fora_do_wfs_total = _esperado_mapbiomas("2024-01-01")
    # Fato real mostrado, não escondido: códigos cruzados fora do WFS 18/11.
    assert fora_do_wfs_total == 28
    r = consultar(
        con_exec,
        Filtro(
            cod_municipio_ibge=["5107925"],
            tem_alerta_mapbiomas_desde=date(2024, 1, 1),
            limite=1000,
        ),
    )
    obtidos = {linha["cod_imovel"] for linha in r["linhas"]}
    assert obtidos == esperado
    assert r["n_resultados"] == len(esperado) == 11
    assert any("MapBiomas Alerta, CC BY 4.0, acessado em 02/12/2026" in a for a in r["avisos"])


def test_mapbiomas_desde_2019_inclui_referencias(con_exec) -> None:
    r = consultar(
        con_exec,
        Filtro(
            cod_municipio_ibge=["5107925"],
            tem_alerta_mapbiomas_desde=date(2019, 1, 1),
            limite=1000,
        ),
    )
    obtidos = {linha["cod_imovel"] for linha in r["linhas"]}
    assert BAFA in obtidos
    assert CB in obtidos
    esperado, _fora = _esperado_mapbiomas("2019-01-01")
    assert obtidos == esperado


def test_mapbiomas_sem_rede_socket_bloqueado(con_exec, monkeypatch: pytest.MonkeyPatch) -> None:
    def bloqueado(*args, **kwargs):
        raise AssertionError("rede não pode ser usada")

    monkeypatch.setattr(socket, "socket", bloqueado)
    r = consultar(
        con_exec,
        Filtro(
            cod_municipio_ibge=["5107925"],
            tem_alerta_mapbiomas_desde=date(2024, 1, 1),
        ),
    )
    assert r["n_resultados"] == 11


def test_mapbiomas_municipio_fora_da_cobertura_aviso(con_exec) -> None:
    r = consultar(
        con_exec,
        Filtro(
            cod_municipio_ibge=["5300108"],
            tem_alerta_mapbiomas_desde=date(2024, 1, 1),
        ),
    )
    assert any("fora da cobertura" in a for a in r["avisos"])


def test_resumo_mapbiomas_unicos(con_exec) -> None:
    resumo = resumo_municipio(con_exec, "5107925")
    # Contagem por alertCode único sobre a união dos imóveis do município.
    esperado_alertas: set[int] = set()
    wfs = json.loads((SNAP18 / "sorriso_imoveis.geojson").read_bytes().decode("utf-8"))
    wfs_codes = {f["properties"]["cod_imovel"] for f in wfs["features"]}
    alertas: dict[int, dict] = {}
    for a in json.loads(
        (SNAP_MB / "mapbiomas_alerta_municipio_5107925.json").read_bytes().decode("utf-8")
    ):
        alertas[a["alertCode"]] = a
    for imovel in json.loads(
        (SNAP_MB / "mapbiomas_alerta_imoveis_referencia.json").read_bytes().decode("utf-8")
    ):
        for a in imovel.get("alerts") or []:
            alertas.setdefault(a["alertCode"], a)
    for a in alertas.values():
        for c in a.get("crossedRuralProperties") or []:
            if c["code"] in wfs_codes:
                esperado_alertas.add(a["alertCode"])
    assert resumo["mapbiomas"]["alertas_unicos"] == len(esperado_alertas)
    assert "MapBiomas Alerta, CC BY 4.0" in resumo["mapbiomas"]["citacao"]
