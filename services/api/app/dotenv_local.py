"""Carrega `.env` da raiz do repo (stdlib, sem python-dotenv).

Só preenche chaves que ainda não estão em ``os.environ`` — o ambiente
do processo e o secret do host ganham sempre. Não regista valores.
"""

from __future__ import annotations

import os
from pathlib import Path

_carregado = False


def _raiz_projeto() -> Path:
    # services/api/app/dotenv_local.py → raiz Terralens
    return Path(__file__).resolve().parents[3]


def _aplicar_linha(linha: str) -> None:
    texto = linha.strip()
    if not texto or texto.startswith("#"):
        return
    if texto.startswith("export "):
        texto = texto[7:].strip()
    if "=" not in texto:
        return
    chave, _, valor = texto.partition("=")
    chave = chave.strip()
    if not chave or chave in os.environ:
        return
    valor = valor.strip()
    if len(valor) >= 2 and valor[0] == valor[-1] and valor[0] in ("'", '"'):
        valor = valor[1:-1]
    os.environ[chave] = valor


def carregar_dotenv(caminho: Path | None = None) -> Path | None:
    """Lê um `.env` uma vez por processo. Devolve o caminho usado ou None."""
    global _carregado
    if _carregado and caminho is None:
        return None
    ficheiro = Path(caminho) if caminho is not None else _raiz_projeto() / ".env"
    if not ficheiro.is_file():
        if caminho is None:
            _carregado = True
        return None
    try:
        for linha in ficheiro.read_text(encoding="utf-8").splitlines():
            _aplicar_linha(linha)
    except OSError:
        return None
    if caminho is None:
        _carregado = True
    return ficheiro
