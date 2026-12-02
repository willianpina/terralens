"""I4: connect() não chama INSTALL spatial."""

from __future__ import annotations

import duckdb
import pytest

from carcore import db as dbmod


def test_connect_so_faz_load(monkeypatch: pytest.MonkeyPatch) -> None:
    cmds: list[str] = []

    class FakeCon:
        def execute(self, sql: str, *args, **kwargs):  # type: ignore[no-untyped-def]
            cmds.append(sql.strip().split(";")[0].strip().upper())
            if sql.strip().upper().startswith("LOAD SPATIAL") and "INSTALL" in "".join(
                cmds
            ):
                pass
            return self

        def fetchone(self):
            return ("true",)

    def fake_connect(*_a, **_k):
        return FakeCon()

    monkeypatch.setattr(dbmod.duckdb, "connect", fake_connect)
    # Simula LOAD ok
    con = dbmod.connect()
    assert con is not None
    assert any(c.startswith("LOAD SPATIAL") for c in cmds)
    assert not any(c.startswith("INSTALL SPATIAL") for c in cmds)


def test_mensagem_clara_se_spatial_faltar(monkeypatch: pytest.MonkeyPatch) -> None:
    class FakeCon:
        def execute(self, sql: str, *args, **kwargs):  # type: ignore[no-untyped-def]
            if "LOAD" in sql.upper():
                raise duckdb.Error("extension not found")
            return self

    monkeypatch.setattr(dbmod.duckdb, "connect", lambda *a, **k: FakeCon())
    with pytest.raises(RuntimeError, match="spatial"):
        dbmod.connect()
