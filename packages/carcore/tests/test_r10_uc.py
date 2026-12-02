"""R10: 17 UC do CSV citam Dunas do Litoral Oeste → a conferir (UF oficial)."""

from __future__ import annotations

from pathlib import Path

import pytest

from carcore.fatos.r10_uc import (
    UC_DUNAS_LITORAL_OESTE,
    marcar_uc,
    resumir_uc_sorriso,
)

SNAPSHOT = Path(__file__).resolve().parents[3] / "data" / "snapshots" / "2026-11-18"


def test_17_uc_citam_dunas_e_ficam_a_conferir() -> None:
    resumo = resumir_uc_sorriso(SNAPSHOT)
    diff = {
        k: {"esperado": v, "obtido": resumo[k]}
        for k, v in {
            "n_linhas_uc": 17,
            "citam_dunas_litoral_oeste": 17,
            "todas_a_conferir": True,
            "uf_uc": "CE",
        }.items()
        if resumo[k] != v
    }
    assert not diff, (
        "Diff R10 UC (snapshot 18/11):\n"
        f"  detalhes={diff}\n"
        f"  fonte_uf={resumo.get('fonte_uf')}"
    )
    assert "SEMA-CE" in resumo["fonte_uf"]
    assert "24.957/1998" in resumo["fonte_uf"]
    assert "ICMBio" not in resumo["fonte_uf"]


def test_marcar_uc_sem_presumir_uf() -> None:
    m = marcar_uc(UC_DUNAS_LITORAL_OESTE, uf_imovel="MT")
    assert m["status"] == "a conferir"
    assert m["uf_uc"] == "CE"
    assert m["fonte_uf"]
    assert "SEMA-CE" in m["fonte_uf"]


def test_mutacao_atribuir_icmbio_falha() -> None:
    """Prova I4: recolocar ICMBio na fonte tem de falhar."""
    resumo = resumir_uc_sorriso(SNAPSHOT)
    with pytest.raises(AssertionError):
        assert "ICMBio" in resumo["fonte_uf"]
