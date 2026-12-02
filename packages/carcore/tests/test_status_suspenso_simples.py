"""SU/CA: rotulo_status = rótulo oficial; texto inventado fica pendente (R5-2)."""

from __future__ import annotations

from carcore.textos.carregar import rotulo_status, texto_simples_status


def test_suspenso_rotulo_oficial() -> None:
    assert rotulo_status("SU") == "Suspenso"
    assert texto_simples_status("SU") is None


def test_cancelado_rotulo_oficial() -> None:
    assert rotulo_status("CA") == "Cancelado"
    assert texto_simples_status("CA") is None
