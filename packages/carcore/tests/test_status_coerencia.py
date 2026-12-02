"""Coerência status.yaml: ok exige fonte ≠ home; pendente em textos-faltando."""

from __future__ import annotations

from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[3]
STATUS_YAML = ROOT / "packages" / "carcore" / "carcore" / "textos" / "status.yaml"
FALTANDO = ROOT / "docs" / "textos-faltando.md"
LINGUAGEM = ROOT / "docs" / "linguagem-simples.md"
HOME = "https://www.car.gov.br/"


def test_status_ok_e_pendente_coerentes() -> None:
    itens = yaml.safe_load(STATUS_YAML.read_text(encoding="utf-8"))
    faltando = FALTANDO.read_text(encoding="utf-8")
    linguagem = LINGUAGEM.read_text(encoding="utf-8")
    for item in itens:
        sid = item["id"]
        st = item.get("status")
        fonte = (item.get("fonte_url") or "").rstrip("/")
        home = HOME.rstrip("/")
        if st == "ok":
            assert fonte and fonte != home, sid
            assert sid in linguagem or (item.get("texto_simples") or "") in linguagem, sid
        elif st == "pendente":
            assert sid in faltando, sid
        else:
            raise AssertionError(f"status inesperado em {sid}: {st!r}")
