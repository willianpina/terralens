"""WFS SICAR ao vivo: cassete real gravado (CI nunca chama a fonte)."""

from __future__ import annotations

import time
from pathlib import Path

import pytest

from carcore.codigo import validar_codigo
from carcore.fontes.wfs_sicar import (
    CACHE_TTL_S,
    _SICAR_CIPHERS,
    buscar_ao_vivo,
    ssl_context_sicar,
)

CASSETE = (
    Path(__file__).resolve().parents[3]
    / "tests"
    / "cassetes"
    / "wfs_sicar_df_46133b98.json"
)
COD_DF = "DF-5300108-46133B985A88430BBA4A31DAF019F83E"


def test_wfs_sicar_cassete_por_codigo() -> None:
    assert CASSETE.is_file(), "cassete real DF ausente"
    data = buscar_ao_vivo(COD_DF, cassete=CASSETE)
    assert data.get("type") == "FeatureCollection"
    feats = data.get("features") or []
    assert feats
    props = feats[0]["properties"]
    cod = props["cod_imovel"]
    assert validar_codigo(cod) == COD_DF
    assert props["municipio"] == "Brasília"
    assert props["area"] == pytest.approx(20.9787, rel=1e-4)
    assert feats[0].get("geometry")
    assert data.get("prumo", {}).get("fonte") == "SICAR"
    assert data.get("prumo", {}).get("consultado_em")


def test_cache_expira_em_24h(tmp_path: Path) -> None:
    """Prova: arquivo de cache velho não é reutilizado."""
    import os

    import httpx

    from carcore.fontes import wfs_sicar

    cache = tmp_path / "cache"
    cache.mkdir()
    data = buscar_ao_vivo(COD_DF, cassete=CASSETE, cache_dir=cache)
    cache_file = cache / f"{COD_DF}.json"
    assert cache_file.is_file()

    # Cache fresco: não chama rede.
    def boom_fresco(*_a, **_k):
        raise AssertionError("cache fresco não deve chamar rede")

    hit = buscar_ao_vivo(COD_DF, cache_dir=cache, http_get=boom_fresco)
    assert hit["features"]
    assert data["features"]

    # Cache velho: tenta rede; se falhar, serve o cache vencido (stale).
    velho = time.time() - (CACHE_TTL_S + 10)
    os.utime(cache_file, (velho, velho))
    chamado = {"n": 0}

    def boom_velho(*_a, **_k):
        chamado["n"] += 1
        raise httpx.ConnectError("simulado")

    wfs_sicar.reset_resiliencia_para_teste()
    stale = buscar_ao_vivo(
        COD_DF,
        cache_dir=cache,
        http_get=boom_velho,
        timeout_s=6.0,
    )
    assert chamado["n"] >= 1
    assert stale["prumo"]["stale"] is True
    assert stale["features"]
    # Mutação: sem fallback stale, a chamada acima levantaria WfsIndisponivelError.


def test_ssl_context_sicar_verifica_certificado() -> None:
    ctx = ssl_context_sicar()
    assert ctx.verify_mode != 0  # CERT_NONE seria 0
    # Prova: desligar verificação seria mentira.
    mentido = __import__("ssl").CERT_NONE
    assert ctx.verify_mode != mentido


def test_ssl_context_sicar_cifras_seclevel() -> None:
    """CAR-R2-TLS: geoserver exige cifra RSA; SECLEVEL=1 documentado.

    Mutação: tirar @SECLEVEL=1 da string → este teste falha.
    """
    assert "DEFAULT:@SECLEVEL=1" == _SICAR_CIPHERS
    ctx = ssl_context_sicar()
    assert ctx.verify_mode != 0


def test_malicioso_nunca_chega_ao_wfs(monkeypatch: pytest.MonkeyPatch) -> None:
    from carcore.fontes import wfs_sicar

    chamado = {"n": 0}

    def fake_get(*_a, **_k):  # type: ignore[no-untyped-def]
        chamado["n"] += 1
        raise AssertionError("não deveria chamar HTTP")

    monkeypatch.setattr(wfs_sicar.httpx.Client, "get", fake_get)
    with pytest.raises(ValueError):
        wfs_sicar.buscar_ao_vivo("' OR 1=1")
    assert chamado["n"] == 0
