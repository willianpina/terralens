"""Escolha do tradutor feita na área Administrativa (persistida no servidor).

A escolha (fornecedor + modelo) vive num JSON pequeno ao lado do
banco — `terralens-config.json` — e é aplicada sem reiniciar o
serviço. **Nunca** guarda segredos: a chave da Maritaca vem só de
`TERRALENS_MARITACA_API_KEY` no ambiente do servidor e aqui só se
regista se ela existe (`chave_configurada`), nunca o valor.

Ordem de resolução do fornecedor inicial: ficheiro guardado →
`TERRALENS_TRADUTOR` (se for maritaca/ollama) → maritaca (defeito).
O Grok fica fora desta área: é só o instrumento da medição das 30
perguntas (`services/api/avaliacao/medir.py`).
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from app.tradutor import (
    ENV_MARITACA_API_KEY,
    ENV_MARITACA_MODELO,
    ENV_OLLAMA_MODELO,
    ENV_OLLAMA_URL,
    ENV_TRADUTOR,
    MARITACA_PADRAO_MODELO,
    MODELOS_MARITACA,
    OLLAMA_PADRAO_MODELO,
    OLLAMA_PADRAO_URL,
    Tradutor,
    construir_tradutor,
)

ENV_CAMINHO_CONFIG = "TERRALENS_CONFIG_PATH"
ENV_DUCKDB = "TERRALENS_DUCKDB_PATH"
NOME_FICHEIRO = "terralens-config.json"

# Fornecedores que a área Administrativa pode escolher (sem o Grok).
FORNECEDORES_UI = ("maritaca", "ollama")


def caminho_padrao() -> Path:
    """Onde vive a configuração: env, ao lado do DuckDB, ou a raiz."""
    explicito = os.environ.get(ENV_CAMINHO_CONFIG)
    if explicito:
        return Path(explicito)
    duckdb_path = os.environ.get(ENV_DUCKDB)
    if duckdb_path:
        return Path(duckdb_path).with_name(NOME_FICHEIRO)
    return Path(NOME_FICHEIRO)


class ConfiguracaoTradutor:
    """Fornecedor/modelo ativos + persistência da escolha do admin."""

    def __init__(self, caminho: Path | None = None) -> None:
        self.caminho = Path(caminho) if caminho is not None else caminho_padrao()
        self._guardado: dict[str, Any] = self._ler()

    def _ler(self) -> dict[str, Any]:
        try:
            dados = json.loads(self.caminho.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return {}
        if not isinstance(dados, dict):
            return {}
        limpo: dict[str, Any] = {}
        if dados.get("fornecedor") in FORNECEDORES_UI:
            limpo["fornecedor"] = dados["fornecedor"]
        if isinstance(dados.get("modelo"), str) and dados["modelo"].strip():
            limpo["modelo"] = dados["modelo"].strip()
        return limpo

    @property
    def fornecedor(self) -> str:
        if "fornecedor" in self._guardado:
            return str(self._guardado["fornecedor"])
        nome = (os.environ.get(ENV_TRADUTOR) or "").lower()
        return nome if nome in FORNECEDORES_UI else "maritaca"

    @property
    def modelo(self) -> str:
        """Modelo explicitamente escolhido ('' = defeito do adaptador)."""
        return str(self._guardado.get("modelo") or "")

    def guardar(self, fornecedor: str, modelo: str | None) -> None:
        """Valida e persiste a escolha (escrita atómica via temporário)."""
        if fornecedor not in FORNECEDORES_UI:
            raise ValueError("fornecedor deve ser maritaca ou ollama")
        modelo_limpo = (modelo or "").strip()
        if (
            fornecedor == "maritaca"
            and modelo_limpo
            and modelo_limpo not in MODELOS_MARITACA
        ):
            raise ValueError(
                "modelo da Maritaca deve ser um de: " + ", ".join(MODELOS_MARITACA)
            )
        if len(modelo_limpo) > 100:
            raise ValueError("modelo demasiado longo")
        dados = {"fornecedor": fornecedor, "modelo": modelo_limpo}
        self.caminho.parent.mkdir(parents=True, exist_ok=True)
        temporario = self.caminho.with_name(self.caminho.name + ".tmp")
        temporario.write_text(
            json.dumps(dados, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        temporario.replace(self.caminho)
        self._guardado = dados

    def construir(self) -> Tradutor:
        """Tradutor ativo conforme a escolha (modelo vazio = defeito)."""
        return construir_tradutor(self.fornecedor, self.modelo or None)

    def _modelo_efetivo(self) -> str:
        if self.modelo:
            return self.modelo
        if self.fornecedor == "ollama":
            return os.environ.get(ENV_OLLAMA_MODELO) or OLLAMA_PADRAO_MODELO
        return os.environ.get(ENV_MARITACA_MODELO) or MARITACA_PADRAO_MODELO

    def estado(self) -> dict[str, Any]:
        """Estado para a área Administrativa — sem nenhum segredo."""
        return {
            "fornecedor": self.fornecedor,
            "modelo": self._modelo_efetivo(),
            "modelo_explicito": self.modelo or None,
            "ficheiro_configuracao": str(self.caminho),
            "maritaca": {
                "chave_configurada": bool(os.environ.get(ENV_MARITACA_API_KEY)),
                "modelos": list(MODELOS_MARITACA),
            },
            "ollama": {
                "url": os.environ.get(ENV_OLLAMA_URL) or OLLAMA_PADRAO_URL,
            },
            "avisos": [
                "Área sem autenticação: ambiente de demonstração local.",
                "Com a Maritaca, a pergunta sai desta máquina para a API "
                "da Maritaca AI; com o Ollama, nada sai desta máquina.",
                "A chave da Maritaca vive só no servidor "
                f"({ENV_MARITACA_API_KEY}); nunca aparece no browser.",
            ],
        }
