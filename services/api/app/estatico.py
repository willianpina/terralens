"""Estáticos da Terralens com exceções do modo público."""

from __future__ import annotations

from pathlib import Path

from starlette.staticfiles import StaticFiles


class TerralensStaticFiles(StaticFiles):
    """Não serve admin.html na internet (o mount passaria por cima da rota 404)."""

    def __init__(self, *args: object, bloquear_admin: bool = False, **kwargs: object) -> None:
        super().__init__(*args, **kwargs)
        self._bloquear_admin = bloquear_admin

    def lookup_path(self, path: str) -> tuple[str, Path | None]:
        if self._bloquear_admin:
            nome = path.split("?", 1)[0].lstrip("/").rstrip("/")
            if nome == "admin.html":
                return "", None
        return super().lookup_path(path)