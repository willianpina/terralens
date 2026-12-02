"""Resiliência SICAR: 1 tentativa, fila 2, circuit, cache vencido, ritmo fora da trava."""

from __future__ import annotations

import json
import threading
import time
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest

from carcore.fontes.wfs_sicar import (
    CIRCUIT_FALHAS,
    WFS_PRAZO_TOTAL_S,
    WfsIndisponivelError,
    WfsLotadoError,
    buscar_ao_vivo,
    reset_resiliencia_para_teste,
)

COD = "DF-5300108-46133B985A88430BBA4A31DAF019F83E"
COD2 = "MT-5107925-B42AC82FA038429784D951181704FC1A"
# Plano B de campo (docs/campo/candidatos-df.md) — 3ª vaga; sem código inventado.
COD3 = "DF-5300108-A779C2FE1BB84166B10A69F1F856264B"
CASSETE = (
    Path(__file__).resolve().parents[3]
    / "tests"
    / "cassetes"
    / "wfs_sicar_df_46133b98.json"
)


class _Resp:
    def __init__(
        self,
        status_code: int,
        payload: dict | None = None,
        *,
        text: str | None = None,
        headers: dict | None = None,
    ):
        self.status_code = status_code
        self._payload = payload or {"type": "FeatureCollection", "features": []}
        self.request = SimpleNamespace()
        self.text = text if text is not None else ""
        self.headers = headers or {"content-type": "application/json"}
        self.content = (text or "").encode("utf-8")

    def json(self) -> dict:
        if self.text and self.text.lstrip().startswith("<"):
            raise ValueError("não é JSON")
        return self._payload


@pytest.fixture(autouse=True)
def _reset() -> None:
    reset_resiliencia_para_teste()
    yield
    reset_resiliencia_para_teste()


@pytest.mark.timeout(15)
def test_timeout_padrao_entre_5_e_8() -> None:
    from carcore.fontes import wfs_sicar as w

    assert 5.0 <= w.WFS_TIMEOUT_S <= 8.0
    assert w.WFS_MAX_TENTATIVAS == 1


@pytest.mark.timeout(20)
def test_fila_cheia_503_imediato(monkeypatch: pytest.MonkeyPatch) -> None:
    """Mutação: sem semáforo (sempre acquire) faria a 3ª esperar o sleep."""
    liberar = threading.Event()
    entraram = threading.Event()
    contador = {"n": 0}
    lock = threading.Lock()

    def http_get_lento(*_a, **_k):
        with lock:
            contador["n"] += 1
            if contador["n"] >= 2:
                entraram.set()
        liberar.wait(timeout=10)
        return _Resp(200)

    monkeypatch.setattr("carcore.fontes.wfs_sicar.time.sleep", lambda *_: None)

    def worker(cod: str) -> None:
        try:
            buscar_ao_vivo(cod, http_get=http_get_lento)
        except Exception:  # noqa: BLE001
            pass

    t1 = threading.Thread(target=worker, args=(COD,))
    t2 = threading.Thread(target=worker, args=(COD2,))
    t1.start()
    t2.start()
    assert entraram.wait(timeout=5), "as 2 vagas ao vivo não abriram"
    t0 = time.monotonic()
    with pytest.raises(WfsLotadoError):
        buscar_ao_vivo(COD3, http_get=http_get_lento)
    elapsed = time.monotonic() - t0
    liberar.set()
    t1.join(timeout=5)
    t2.join(timeout=5)
    assert elapsed < 1.0, f"3ª consulta deveria falhar imediato, levou {elapsed:.2f}s"


@pytest.mark.timeout(15)
def test_cache_vencido_quando_sicar_falha(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    cache = tmp_path / "wfs"
    cache.mkdir()
    assert CASSETE.is_file(), "cassete real DF ausente"
    cassete = json.loads(CASSETE.read_text(encoding="utf-8"))
    props = cassete["geojson"]["features"][0]["properties"]
    # Envelope com data/área da cassete (nada inventado); só envelhece o arquivo.
    payload = {
        "consultado_em": cassete["consultado_em"],
        "geojson": {
            "type": "FeatureCollection",
            "features": [
                {
                    "properties": {
                        "cod_imovel": props["cod_imovel"],
                        "area": props["area"],
                    }
                }
            ],
        },
    }
    caminho = cache / f"{COD}.json"
    caminho.write_text(json.dumps(payload), encoding="utf-8")
    # Envelhece além do TTL.
    antigo = time.time() - (25 * 60 * 60)
    import os

    os.utime(caminho, (antigo, antigo))

    def boom(*_a, **_k):
        raise httpx.TimeoutException("pendurado")

    monkeypatch.setattr("carcore.fontes.wfs_sicar.time.sleep", lambda *_: None)
    data = buscar_ao_vivo(COD, cache_dir=cache, http_get=boom)
    assert data["prumo"]["stale"] is True
    assert data["prumo"]["consultado_em"] == cassete["consultado_em"]
    assert data["features"][0]["properties"]["area"] == props["area"]


@pytest.mark.timeout(30)
def test_circuit_abre_apos_n_falhas(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("carcore.fontes.wfs_sicar.time.sleep", lambda *_: None)

    def boom(*_a, **_k):
        raise httpx.TimeoutException("x")

    for _ in range(CIRCUIT_FALHAS):
        with pytest.raises(WfsIndisponivelError):
            buscar_ao_vivo(COD, http_get=boom)

    t0 = time.monotonic()
    with pytest.raises(WfsIndisponivelError):
        buscar_ao_vivo(COD2, http_get=boom)
    assert time.monotonic() - t0 < 1.0



@pytest.mark.timeout(30)
def test_prazo_total_corta_gotejamento_antes_de_92s(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Servidor 1 byte/4s ~92s: prazo absoluto falha bem antes.

    Mutação: remover _chamar_com_prazo → join espera o gotejo e estoura >30s.
    """
    import carcore.fontes.wfs_sicar as wfs

    monkeypatch.setattr(wfs, "WFS_PRAZO_TOTAL_S", 1.5)
    # Não patchar time.sleep: é o mesmo módulo que wfs.time; usamos Event.
    liberar = threading.Event()

    def goteja(*_a, **_k):
        liberar.wait(timeout=5.0)
        return _Resp(200)

    t0 = time.monotonic()
    with pytest.raises(WfsIndisponivelError):
        buscar_ao_vivo(COD, http_get=goteja, timeout_s=6.0)
    elapsed = time.monotonic() - t0
    assert elapsed < 4.0, f"deveria cortar pelo prazo, levou {elapsed:.2f}s"
    assert WFS_PRAZO_TOTAL_S <= 30.0


@pytest.mark.timeout(20)
def test_http_200_xml_geoserver_e_falha_e_serve_cache_vencido(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """200 + ExceptionReport XML → falha SICAR, circuito, cache vencido.

    Mutação: tratar 200 XML como sucesso (resp.json) → não abre circuito / não stale.
    """
    cache = tmp_path / "wfs"
    cache.mkdir()
    assert CASSETE.is_file(), "cassete real DF ausente"
    cassete = json.loads(CASSETE.read_text(encoding="utf-8"))
    props = cassete["geojson"]["features"][0]["properties"]
    # Envelope com data/área da cassete (nada inventado); só envelhece o arquivo.
    payload = {
        "consultado_em": cassete["consultado_em"],
        "geojson": {
            "type": "FeatureCollection",
            "features": [
                {
                    "properties": {
                        "cod_imovel": props["cod_imovel"],
                        "area": props["area"],
                    }
                }
            ],
        },
    }
    caminho = cache / f"{COD}.json"
    caminho.write_text(json.dumps(payload), encoding="utf-8")
    antigo = time.time() - (25 * 60 * 60)
    import os

    os.utime(caminho, (antigo, antigo))
    monkeypatch.setattr("carcore.fontes.wfs_sicar.time.sleep", lambda *_: None)

    xml = (
        '<?xml version="1.0"?>'
        '<ows:ExceptionReport xmlns:ows='
        '"http://www.opengis.net/ows/1.1">'
        '<ows:Exception><ows:ExceptionText>err</ows:ExceptionText>'
        '</ows:Exception></ows:ExceptionReport>'
    )

    def xml_200(*_a, **_k):
        return _Resp(
            200,
            text=xml,
            headers={"content-type": "application/xml"},
        )

    data = buscar_ao_vivo(COD, cache_dir=cache, http_get=xml_200)
    assert data["prumo"]["stale"] is True
    assert data["features"][0]["properties"]["area"] == props["area"]

    reset_resiliencia_para_teste()
    for _ in range(CIRCUIT_FALHAS):
        with pytest.raises(WfsIndisponivelError):
            buscar_ao_vivo(COD2, http_get=xml_200)
    t0 = time.monotonic()
    with pytest.raises(WfsIndisponivelError):
        buscar_ao_vivo(COD3, http_get=xml_200)
    assert time.monotonic() - t0 < 1.0


def test_ritmo_nao_dorme_dentro_da_trava(monkeypatch: pytest.MonkeyPatch) -> None:
    """Mutação: sleep dentro do with lock faria este teste falhar."""
    import carcore.fontes.wfs_sicar as wfs

    sleeps_com_lock: list[bool] = []
    lock_real = wfs._lock_host

    class SpyLock:
        def __enter__(self):
            lock_real.acquire()
            return self

        def __exit__(self, *a):
            lock_real.release()

    def fake_sleep(s: float) -> None:
        sleeps_com_lock.append(lock_real.locked())
        # avança o relógio sem bloquear o teste
        wfs._ultima_req_host = time.monotonic() - 2.0

    monkeypatch.setattr(wfs, "_lock_host", SpyLock())
    monkeypatch.setattr(wfs.time, "sleep", fake_sleep)
    wfs._ultima_req_host = time.monotonic()

    def fake_get(*_a, **_k):
        return _Resp(200)

    buscar_ao_vivo(COD, http_get=fake_get)
    buscar_ao_vivo(COD2, http_get=fake_get)
    assert sleeps_com_lock, "esperado sleep de ritmo"
    assert all(not locked for locked in sleeps_com_lock), sleeps_com_lock
