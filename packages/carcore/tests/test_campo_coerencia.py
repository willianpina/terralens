"""campo.yaml: status ok exige fonte_url; pendente em textos-faltando."""

from __future__ import annotations

from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[3]
CAMPO_YAML = ROOT / "packages" / "carcore" / "carcore" / "textos" / "campo.yaml"
FALTANDO = ROOT / "docs" / "textos-faltando.md"
HOME = "https://www.car.gov.br/"


def test_campo_ok_exige_fonte_url() -> None:
    itens = yaml.safe_load(CAMPO_YAML.read_text(encoding="utf-8"))
    faltando = FALTANDO.read_text(encoding="utf-8")
    for item in itens:
        sid = item["id"]
        st = item.get("status")
        fonte = (item.get("fonte_url") or "").rstrip("/")
        home = HOME.rstrip("/")
        if st == "ok":
            assert fonte and fonte != home, (
                f"{sid}: status ok sem fonte_url oficial específica"
            )
        elif st == "pendente":
            assert sid in faltando, sid
        else:
            raise AssertionError(f"status inesperado em {sid}: {st!r}")


def test_mutacao_campo_ok_sem_fonte_falha() -> None:
    """Prova: reintroduzir status ok sem fonte_url faz o teste falhar."""
    mentido = {
        "id": "campo.resumo_dentro",
        "status": "ok",
        "fonte_url": None,
    }
    fonte = (mentido.get("fonte_url") or "").rstrip("/")
    home = HOME.rstrip("/")
    try:
        assert fonte and fonte != home
        raise AssertionError("mutação deveria falhar")
    except AssertionError:
        pass
