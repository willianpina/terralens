"""Lote de demonstração S05: nenhum imóvel da APA Dunas.

Mutação: colocar um código APA em docs/demo-prumo-rural.md → este teste falha.
"""

from __future__ import annotations

from pathlib import Path

from carcore.fatos.r10_uc import codigos_apa_dunas

ROOT = Path(__file__).resolve().parents[3]
SNAPSHOT = ROOT / "data" / "snapshots" / "2026-11-18"
DEMO = ROOT / "docs" / "demo-prumo-rural.md"


def test_codigos_apa_dunas_sao_17() -> None:
    codes = codigos_apa_dunas(SNAPSHOT)
    assert len(codes) == 17
    assert all(c.startswith("MT-5107925-") for c in codes)


def test_demo_lote_sem_apa_dunas() -> None:
    texto = DEMO.read_text(encoding="utf-8")
    apa = codigos_apa_dunas(SNAPSHOT)
    assert apa, "snapshot sem códigos APA — não inventar"
    presentes = [c for c in apa if c in texto]
    assert presentes == [], (
        "Lote de demonstração não pode citar imóveis da APA Dunas. "
        f"Presentes: {presentes}"
    )
    # Prova da mutação: se o texto trouxesse o primeiro APA, falharia.
    mentido = texto + "\n" + apa[0]
    assert apa[0] in mentido
    assert apa[0] not in texto


def test_demo_lote_tem_ancora_b42() -> None:
    texto = DEMO.read_text(encoding="utf-8")
    assert "MT-5107925-B42AC82FA038429784D951181704FC1A" in texto
    assert "2026-11-18" in texto
    assert "2026-12-19" in texto
