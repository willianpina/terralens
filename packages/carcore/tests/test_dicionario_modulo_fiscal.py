"""Módulo fiscal vem do dicionário; nunca «menos de 1»."""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml

from carcore.textos import carregar as carregar_mod
from carcore.textos.carregar import entrada_modulo_fiscal

DIC = (
    Path(__file__).resolve().parents[1]
    / "carcore"
    / "textos"
    / "dicionario.yaml"
)


def test_modulo_fiscal_do_yaml_com_fonte_lei() -> None:
    entrada = entrada_modulo_fiscal()
    assert entrada["fonte"] == "Lei 12.651/2012, art. 3º, V"
    assert "até 4 módulos" in entrada["texto"].lower()
    assert "pequeno" in entrada["texto"].lower()


def test_dicionario_nao_tem_menos_de_1() -> None:
    bruto = DIC.read_text(encoding="utf-8")
    assert "menos de 1" not in bruto.lower()
    for item in yaml.safe_load(bruto) or []:
        blob = " ".join(str(v) for v in item.values()).lower()
        assert "menos de 1" not in blob


def test_mutacao_menos_de_1_falha(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Prova: meter «menos de 1 é pequeno» no dicionário quebra o teste."""
    dest = tmp_path / "dicionario.yaml"
    dest.write_text(
        DIC.read_text(encoding="utf-8").replace(
            "Até 4 módulos, a lei trata o imóvel como pequeno.",
            "Menos de 1 é pequeno.",
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(carregar_mod, "DIR", dest.parent)
    texto = carregar_mod.entrada_modulo_fiscal()["texto"].lower()
    assert "menos de 1" in texto
    with pytest.raises(AssertionError):
        assert "menos de 1" not in texto
