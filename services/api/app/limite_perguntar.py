"""Teto de uso do POST /v1/perguntar (caminho pago da Maritaca).

No modo público a demo limita as perguntas em linguagem natural para
evitar gasto desnecessário com o fornecedor. Consultas por filtro,
painel, triagem e mapa **não** passam por aqui — custam só CPU local.

O contador persiste num ficheiro ao lado da configuração (sobrevive a
reinícios do processo). ``limite <= 0`` = sem teto.
"""

from __future__ import annotations

import json
import os
import threading
from pathlib import Path

ENV_PERGUNTAR_LIMITE = "TERRALENS_PERGUNTAR_LIMITE"
NOME_CONTADOR = "terralens-perguntar-contador.json"


def limite_perguntar(modo_publico: bool) -> int:
    """Lê o teto: env explícito, senão 100 no modo público, senão 0."""
    bruto = os.environ.get(ENV_PERGUNTAR_LIMITE)
    if bruto is not None and str(bruto).strip() != "":
        try:
            return max(0, int(bruto))
        except ValueError:
            return 100 if modo_publico else 0
    return 100 if modo_publico else 0


class ContadorPerguntar:
    """Conta tentativas de /v1/perguntar até ao teto configurado."""

    def __init__(self, limite: int, caminho: Path | None = None) -> None:
        self.limite = max(0, int(limite))
        self.caminho = Path(caminho) if caminho is not None else None
        self._trava = threading.Lock()
        self._usados = self._ler() if self.limite > 0 else 0

    def _ler(self) -> int:
        if self.caminho is None:
            return 0
        try:
            dados = json.loads(self.caminho.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return 0
        if not isinstance(dados, dict):
            return 0
        try:
            return max(0, int(dados.get("usados", 0)))
        except (TypeError, ValueError):
            return 0

    def _escrever(self) -> None:
        if self.caminho is None:
            return
        self.caminho.parent.mkdir(parents=True, exist_ok=True)
        temporario = self.caminho.with_name(self.caminho.name + ".tmp")
        temporario.write_text(
            json.dumps({"usados": self._usados}, ensure_ascii=False, indent=2)
            + "\n",
            encoding="utf-8",
        )
        temporario.replace(self.caminho)

    @property
    def usados(self) -> int:
        with self._trava:
            return self._usados

    @property
    def restantes(self) -> int | None:
        """None = sem teto; senão quantas perguntas ainda cabem."""
        if self.limite <= 0:
            return None
        with self._trava:
            return max(0, self.limite - self._usados)

    def estado(self) -> dict[str, int | None]:
        with self._trava:
            if self.limite <= 0:
                return {"limite": None, "usados": None, "restantes": None}
            return {
                "limite": self.limite,
                "usados": self._usados,
                "restantes": max(0, self.limite - self._usados),
            }

    def consumir(self) -> bool:
        """Reserva uma pergunta. False = teto esgotado (não incrementa)."""
        if self.limite <= 0:
            return True
        with self._trava:
            if self._usados >= self.limite:
                return False
            self._usados += 1
            self._escrever()
            return True

    def devolver(self) -> None:
        """Desfaz a última reserva (tradutor indisponível, sem custo)."""
        if self.limite <= 0:
            return
        with self._trava:
            if self._usados <= 0:
                return
            self._usados -= 1
            self._escrever()
