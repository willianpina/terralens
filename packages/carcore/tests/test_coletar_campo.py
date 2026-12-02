"""Coletor de campo: filtro UTM/tolerância, LGPD e snapshot real (sem rede).

Mutações (S04 r2):
- C1/C2: remover exclusão RPPN → feição RPPN sem ``nome`` passa (este teste falha).
- C5: ``nome`` permitido no SICAR → whitelist do snapshot falha.
- C7: ignorar tolerancia_m → vizinho longe entra.
- C8: UTM errada → EPSG diverge.
- C9: chave ``nome`` extra no SICAR → whitelist falha.
"""

from __future__ import annotations

import json
from copy import deepcopy
from pathlib import Path

import pytest

from carcore.campo.coletar import (
    TOLERANCIA_PADRAO_M,
    ColetaCampoError,
    camada_rppn_ou_particular,
    camada_uc_publica,
    filtrar_vizinhos,
    sanitizar_ibram_props,
    sanitizar_props_sicar,
)
from carcore.lgpd import cpf_valido

ROOT = Path(__file__).resolve().parents[3]
CAMPO = ROOT / "data" / "snapshots" / "2026-11-23" / "campo"
COD = "DF-5300108-46133B985A88430BBA4A31DAF019F83E"


@pytest.fixture(scope="module")
def snap_imovel() -> dict:
    return json.loads((CAMPO / "imovel.geojson").read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def snap_vizinhos() -> dict:
    return json.loads((CAMPO / "vizinhos.geojson").read_text(encoding="utf-8"))


def test_snapshot_real_onze_vizinhos_e_areas(snap_vizinhos: dict) -> None:
    """Snapshot 23/11: 11 vizinhos; contenedores 3527,19 ha e 63232,18 ha."""
    feats = snap_vizinhos["features"]
    assert len(feats) == 11
    areas = {
        f["properties"]["cod_imovel"]: float(f["properties"]["area"])
        for f in feats
        if f["properties"].get("relacao") == "contem_o_imovel"
    }
    assert len(areas) == 2
    vals = sorted(areas.values())
    assert abs(vals[0] - 3527.1905) < 0.01
    assert abs(vals[1] - 63232.1774) < 0.01


def test_tolerancia_padrao_50m() -> None:
    assert TOLERANCIA_PADRAO_M == 50.0


def _candidatos_sicar(fc: dict) -> dict:
    """Remove campos derivados do filtro para reaplicar sanitizar/filtrar."""
    out = deepcopy(fc)
    for f in out["features"]:
        props = f.get("properties") or {}
        for d in ("distancia_m", "sobreposicao_m2", "relacao"):
            props.pop(d, None)
    return out


def test_filtro_com_snapshot_reproduz_onze(
    snap_imovel: dict, snap_vizinhos: dict
) -> None:
    """Reaplicar o filtro aos 11 vizinhos reais com 50 m → mesmos 11."""
    candidatos = _candidatos_sicar(snap_vizinhos)
    out = filtrar_vizinhos(
        snap_imovel, candidatos, tolerancia_m=50.0, cod_imovel=COD
    )
    assert len(out["features"]) == 11
    assert out["epsg_utm"] == 31983
    assert out["tolerancia_m"] == 50.0


def test_mutacao_ignorar_tolerancia_falha(
    snap_imovel: dict, snap_vizinhos: dict
) -> None:
    """Mutação C7: tolerancia enorme inclui geometria deslocada para longe."""
    longe = _candidatos_sicar(snap_vizinhos)
    geom = longe["features"][0]["geometry"]

    def _shift(coords):
        if isinstance(coords[0], (int, float)):
            return [coords[0] + 0.05, coords[1]]
        return [_shift(c) for c in coords]

    longe["features"][0]["geometry"]["coordinates"] = _shift(geom["coordinates"])
    longe["features"][0]["properties"]["cod_imovel"] = "DF-5300108-" + "A" * 32

    apertado = filtrar_vizinhos(
        snap_imovel, longe, tolerancia_m=50.0, cod_imovel=COD
    )
    amplo = filtrar_vizinhos(
        snap_imovel, longe, tolerancia_m=10_000.0, cod_imovel=COD
    )
    cod_longe = longe["features"][0]["properties"]["cod_imovel"]
    assert cod_longe not in {
        f["properties"]["cod_imovel"] for f in apertado["features"]
    }
    assert cod_longe in {
        f["properties"]["cod_imovel"] for f in amplo["features"]
    }


def test_mutacao_utm_errado_falha(
    snap_imovel: dict, snap_vizinhos: dict, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Mutação C8: forçar EPSG de outra zona muda o EPSG marcado."""
    from carcore.campo import coletar as mod

    candidatos = _candidatos_sicar(snap_vizinhos)
    bom = filtrar_vizinhos(
        snap_imovel, candidatos, tolerancia_m=50.0, cod_imovel=COD
    )
    monkeypatch.setattr(mod, "epsg_utm_sirgas", lambda lon, lat: 31981)
    errado = filtrar_vizinhos(
        snap_imovel, candidatos, tolerancia_m=50.0, cod_imovel=COD
    )
    assert errado["epsg_utm"] == 31981
    assert errado["epsg_utm"] != bom["epsg_utm"]


def _cpf_ataque_digitos() -> str:
    d = [5, 2, 9, 9, 8, 2, 2, 4, 7, 2, 5]
    return "".join(str(x) for x in d)


def test_lgpd_cpf_ou_nome_aborta(
    snap_imovel: dict, snap_vizinhos: dict
) -> None:
    digitos = _cpf_ataque_digitos()
    assert cpf_valido(digitos)
    bbox = _candidatos_sicar(snap_vizinhos)
    bbox["features"][0]["properties"]["cpf"] = digitos
    with pytest.raises(ColetaCampoError, match="LGPD|não permitido|proibido|CPF"):
        filtrar_vizinhos(snap_imovel, bbox, tolerancia_m=50.0, cod_imovel=COD)


def test_whitelist_sicar_snapshot_sem_nome(snap_vizinhos: dict) -> None:
    """Mutação C5/C9: chave ``nome`` no SICAR deve falhar a whitelist."""
    for f in snap_vizinhos["features"]:
        props = dict(f["properties"])
        # Remove derivados do filtro antes de re-sanitizar.
        for d in ("distancia_m", "sobreposicao_m2", "relacao"):
            props.pop(d, None)
        limpo = sanitizar_props_sicar(props, contexto="snap")
        assert "nome" not in limpo
    with pytest.raises(ColetaCampoError, match="não permitido"):
        sanitizar_props_sicar(
            {"cod_imovel": COD, "area": 1.0, "nome": "titular"},
            contexto="mutacao-c5",
        )


def test_ibram_nome_apa_passa() -> None:
    props = {
        "OBJECTID": 1,
        "categoria_manejo_sigla": "APA",
        "nome": "APA do Planalto Central",
    }
    out = sanitizar_ibram_props(props, camada="APA", contexto="ibram:APA[0]")
    assert out["nome"] == "APA do Planalto Central"
    assert camada_uc_publica("APA") is True


def test_ibram_rppn_sem_nome_aborta() -> None:
    """Mutação C1/C2: RPPN aborta pela categoria/camada, mesmo sem chave ``nome``."""
    props = {"OBJECTID": 2, "categoria_manejo_sigla": "RPPN", "sigla": "RPPN"}
    with pytest.raises(ColetaCampoError, match="RPPN|particular|LGPD"):
        sanitizar_ibram_props(
            props,
            camada="Reserva Particular do Patrimonio Natural - RPPN",
            contexto="ibram:RPPN[0]",
        )
    assert camada_rppn_ou_particular(
        "Reserva Particular do Patrimonio Natural - RPPN"
    )
    assert camada_uc_publica("RPPN") is False


def test_ibram_categoria_rppn_em_camada_generica_aborta() -> None:
    """Decisão por feição: categoria RPPN em camada genérica também aborta."""
    props = {
        "OBJECTID": 3,
        "categoria_manejo_sigla": "RPPN",
    }
    with pytest.raises(ColetaCampoError, match="RPPN|particular|LGPD"):
        sanitizar_ibram_props(
            props,
            camada="Unidade de Conservação",
            contexto="ibram:UC[0]",
        )


def test_ibram_nome_rppn_aborta() -> None:
    props = {
        "OBJECTID": 2,
        "categoria_manejo_sigla": "RPPN",
        "nome": "Reserva da Família",
    }
    with pytest.raises(ColetaCampoError, match="RPPN|LGPD|proibido"):
        sanitizar_ibram_props(props, camada="RPPN", contexto="ibram:RPPN[1]")


def test_ibram_cpf_em_valor_aborta_mesmo_em_apa() -> None:
    digitos = _cpf_ataque_digitos()
    assert cpf_valido(digitos)
    with pytest.raises(ColetaCampoError, match="LGPD|CPF"):
        sanitizar_ibram_props(
            {"OBJECTID": 1, "nome": digitos, "categoria_manejo_sigla": "APA"},
            camada="APA",
            contexto="ibram:APA[cpf]",
        )
