"""I2+N5: WFS ao vivo — ritmo, cache, 429/408→indisponível, só 400/404→não encontrado."""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest

from carcore.fontes.wfs_sicar import (
    WfsIndisponivelError,
    WfsNaoEncontradoError,
    buscar_ao_vivo,
)

COD = "MT-5107925-B42AC82FA038429784D951181704FC1A"


class _Resp:
    def __init__(self, status_code: int, payload: dict | None = None):
        self.status_code = status_code
        self._payload = payload or {"type": "FeatureCollection", "features": []}
        self.request = SimpleNamespace()

    def json(self) -> dict:
        return self._payload


def test_400_nao_repete() -> None:
    chamadas = {"n": 0}

    def fake_get(*_a, **_k):
        chamadas["n"] += 1
        return _Resp(400)

    with pytest.raises(WfsNaoEncontradoError):
        buscar_ao_vivo(COD, http_get=fake_get)
    assert chamadas["n"] == 1


def test_404_nao_repete() -> None:
    chamadas = {"n": 0}

    def fake_get(*_a, **_k):
        chamadas["n"] += 1
        return _Resp(404)

    with pytest.raises(WfsNaoEncontradoError):
        buscar_ao_vivo(COD, http_get=fake_get)
    assert chamadas["n"] == 1


def test_5xx_uma_tentativa_vira_indisponivel(monkeypatch: pytest.MonkeyPatch) -> None:
    from carcore.fontes.wfs_sicar import reset_resiliencia_para_teste

    reset_resiliencia_para_teste()
    chamadas = {"n": 0}

    def fake_get(*_a, **_k):
        chamadas["n"] += 1
        return _Resp(503)

    monkeypatch.setattr("carcore.fontes.wfs_sicar.time.sleep", lambda *_: None)
    with pytest.raises(WfsIndisponivelError):
        buscar_ao_vivo(COD, http_get=fake_get)
    assert chamadas["n"] == 1


@pytest.mark.parametrize("status", [408, 429])
def test_408_429_uma_tentativa_vira_indisponivel(
    monkeypatch: pytest.MonkeyPatch, status: int
) -> None:
    """429/408 não são 'não encontrado' — 1 tentativa e WfsIndisponivelError."""
    from carcore.fontes.wfs_sicar import reset_resiliencia_para_teste

    reset_resiliencia_para_teste()
    chamadas = {"n": 0}

    def fake_get(*_a, **_k):
        chamadas["n"] += 1
        return _Resp(status)

    monkeypatch.setattr("carcore.fontes.wfs_sicar.time.sleep", lambda *_: None)
    with pytest.raises(WfsIndisponivelError):
        buscar_ao_vivo(COD, http_get=fake_get)
    assert chamadas["n"] == 1


def test_timeout_exception_uma_tentativa(monkeypatch: pytest.MonkeyPatch) -> None:
    """TimeoutException pelo tipo; 1 tentativa."""
    from carcore.fontes.wfs_sicar import reset_resiliencia_para_teste

    reset_resiliencia_para_teste()
    chamadas = {"n": 0}

    def fake_get(*_a, **_k):
        chamadas["n"] += 1
        raise httpx.TimeoutException("timed out")

    monkeypatch.setattr("carcore.fontes.wfs_sicar.time.sleep", lambda *_: None)
    with pytest.raises(WfsIndisponivelError):
        buscar_ao_vivo(COD, http_get=fake_get)
    assert chamadas["n"] == 1


def test_usa_cache_em_disco(tmp_path: Path) -> None:
    cache = tmp_path / "wfs"
    payload = {"type": "FeatureCollection", "features": [{"properties": {"cod_imovel": COD}}]}
    cache.mkdir()
    (cache / f"{COD}.json").write_text(json.dumps(payload), encoding="utf-8")

    def boom(*_a, **_k):
        raise AssertionError("não deveria chamar HTTP com cache")

    data = buscar_ao_vivo(COD, cache_dir=cache, http_get=boom)
    assert data["features"][0]["properties"]["cod_imovel"] == COD


def test_grava_cache_apos_sucesso(tmp_path: Path) -> None:
    """I2: mutação 'não gravar cache' deve falhar neste teste."""
    cache = tmp_path / "wfs"
    payload = {"type": "FeatureCollection", "features": [{"properties": {"cod_imovel": COD}}]}

    def fake_get(*_a, **_k):
        return _Resp(200, payload)

    data = buscar_ao_vivo(COD, cache_dir=cache, http_get=fake_get)
    gravado = cache / f"{COD}.json"
    assert gravado.is_file(), "cache_dir informado deve gravar a resposta"
    wrapped = json.loads(gravado.read_text(encoding="utf-8"))
    assert "consultado_em" in wrapped
    assert wrapped["geojson"]["features"][0]["properties"]["cod_imovel"] == COD
    assert data["features"][0]["properties"]["cod_imovel"] == COD


def test_respeita_ritmo_1_req_por_segundo(monkeypatch: pytest.MonkeyPatch) -> None:
    """I2: mutação 'sem ritmo' (no-op em _respeitar_ritmo) falha se o intervalo sumir."""
    import carcore.fontes.wfs_sicar as wfs

    wfs.reset_resiliencia_para_teste()
    wfs._ultima_req_host = 0.0
    sleeps: list[float] = []

    def fake_sleep(s: float) -> None:
        sleeps.append(s)

    monkeypatch.setattr(wfs.time, "sleep", fake_sleep)

    def fake_get(*_a, **_k):
        return _Resp(200)

    buscar_ao_vivo(COD, http_get=fake_get)
    buscar_ao_vivo(COD, http_get=fake_get)
    ritmo = [s for s in sleeps if s >= 0.9]
    assert ritmo, f"esperado sleep de ritmo ~1s; sleeps={sleeps}"
    wfs._ultima_req_host = 0.0
