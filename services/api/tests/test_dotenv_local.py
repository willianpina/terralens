"""Carregamento do `.env` local (sem sobrescrever o ambiente)."""

from __future__ import annotations

import os
from pathlib import Path

from app.dotenv_local import carregar_dotenv


def test_dotenv_preenche_so_chaves_ausentes(tmp_path: Path, monkeypatch) -> None:
    ficheiro = tmp_path / ".env"
    ficheiro.write_text(
        "TERRALENS_DOTENV_TESTE_A=do-ficheiro\n"
        "TERRALENS_DOTENV_TESTE_B=ignorado\n"
        "# comentario\n"
        "export TERRALENS_DOTENV_TESTE_C='com aspas'\n",
        encoding="utf-8",
    )
    monkeypatch.delenv("TERRALENS_DOTENV_TESTE_A", raising=False)
    monkeypatch.setenv("TERRALENS_DOTENV_TESTE_B", "do-processo")
    monkeypatch.delenv("TERRALENS_DOTENV_TESTE_C", raising=False)

    assert carregar_dotenv(ficheiro) == ficheiro
    assert os.environ.get("TERRALENS_DOTENV_TESTE_A") == "do-ficheiro"
    assert os.environ.get("TERRALENS_DOTENV_TESTE_B") == "do-processo"
    assert os.environ.get("TERRALENS_DOTENV_TESTE_C") == "com aspas"


def test_dotenv_ausente_devolve_none(tmp_path: Path) -> None:
    assert carregar_dotenv(tmp_path / "nao-existe.env") is None
