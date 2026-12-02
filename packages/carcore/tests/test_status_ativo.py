"""D1: STATUS_ATIVO = {AT, PE}; SU/CA fora; PE real do snapshot."""

from __future__ import annotations

import inspect
from pathlib import Path

import pytest

from carcore.fatos.sobreposicao_car import STATUS_ATIVO, car_envolvente

SNAPSHOT = Path(__file__).resolve().parents[3] / "data" / "snapshots" / "2026-11-18"
# AT dentro de PE (snapshot 18/11) — só aparece com PE em STATUS_ATIVO.
COD_ALVO_PE = "MT-5107925-F6EDAC53E98B40F2AEEA6AEDC96A2CE2"
COD_PE = "MT-5107925-3EAAD0D8A40840EEA7225D5081AAB315"


def test_status_ativo_at_e_pe() -> None:
    assert STATUS_ATIVO == frozenset({"AT", "PE"})
    assert "SU" not in STATUS_ATIVO
    assert "CA" not in STATUS_ATIVO


def test_sql_usa_constante_sem_literais_pe_su() -> None:
    src = inspect.getsource(car_envolvente)
    assert "STATUS_ATIVO" in src
    assert "'PE'" not in src
    assert "'SU'" not in src
    assert "'AT'" not in src


def test_envolvente_pe_real_do_snapshot() -> None:
    """D1: alvo AT coberto por PE → alerta com status PE."""
    env = car_envolvente(SNAPSHOT, COD_ALVO_PE)
    assert env is not None
    assert env["cod_imovel_outro"] == COD_PE
    assert env["status_imovel"] == "PE"
    assert env["todo_dentro"] is True


def test_mutacao_so_at_perde_envolvente_pe(monkeypatch: pytest.MonkeyPatch) -> None:
    """Prova: STATUS_ATIVO só AT não encontra o PE envolvente."""
    import carcore.fatos.sobreposicao_car as mod

    monkeypatch.setattr(mod, "STATUS_ATIVO", frozenset({"AT"}))
    env = mod.car_envolvente(SNAPSHOT, COD_ALVO_PE)
    assert env is None or env.get("status_imovel") != "PE"
