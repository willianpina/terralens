"""Validação do código do CAR antes de qualquer CQL."""

from __future__ import annotations

import pytest

from carcore.codigo import normalizar_codigo, validar_codigo


def test_aceita_com_hifen_minusculas_e_espacos() -> None:
    assert (
        validar_codigo(" mt-5107925-b42ac82fa038429784d951181704fc1a ")
        == "MT-5107925-B42AC82FA038429784D951181704FC1A"
    )


def test_aceita_sem_hifen() -> None:
    assert (
        validar_codigo("MT5107925B42AC82FA038429784D951181704FC1A")
        == "MT-5107925-B42AC82FA038429784D951181704FC1A"
    )


@pytest.mark.parametrize(
    "ruim",
    [
        "' OR 1=1",
        "MT-5107925-(SELECT)",
        "MT-5107925-B42AC82FA038429784D951181704FC1A)",
        "xx",
        "",
        "MT-٥١٠٧٩٢٥-B42AC82FA038429784D951181704FC1A",  # dígitos Unicode
        "MT-５１０７９２５-B42AC82FA038429784D951181704FC1A",  # fullwidth
    ],
)
def test_rejeita_malicioso_ou_invalido(ruim: str) -> None:
    with pytest.raises(ValueError):
        validar_codigo(ruim)
    from carcore.codigo import CAR_RE

    assert CAR_RE.fullmatch(normalizar_codigo(ruim)) is None


def test_remove_tab_e_nbsp() -> None:
    assert (
        validar_codigo("\t MT-5107925-B42AC82FA038429784D951181704FC1A \u00a0")
        == "MT-5107925-B42AC82FA038429784D951181704FC1A"
    )
    assert (
        validar_codigo("MT-5107925-\u00a0B42AC82FA038429784D951181704FC1A")
        == "MT-5107925-B42AC82FA038429784D951181704FC1A"
    )
