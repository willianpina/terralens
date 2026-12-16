"""Resolve nomes de arquivos municipais a partir de snapshot.json."""

from __future__ import annotations

import json
from pathlib import Path


def resolver_arquivo(
    snap_dir: Path,
    *,
    sufixo: str,
    padroes_fallback: tuple[str, ...] = (),
) -> str:
    """Retorna o caminho relativo listado em snapshot.json (ou fallback fixo)."""
    snap_dir = Path(snap_dir)
    meta_path = snap_dir / "snapshot.json"
    if meta_path.is_file():
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        for nome in meta.get("arquivos") or []:
            if str(nome).endswith(sufixo):
                return str(nome)
    for nome in padroes_fallback:
        if (snap_dir / nome).is_file():
            return nome
    raise FileNotFoundError(
        f"Arquivo *{sufixo} ausente em {snap_dir} (snapshot.json ou fallback)"
    )