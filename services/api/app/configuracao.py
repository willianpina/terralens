"""Escolha do tradutor feita na área Administrativa (persistida no servidor).

A escolha (fornecedor + modelo) vive num JSON pequeno ao lado do
banco — `terralens-config.json` — e é aplicada sem reiniciar o
serviço. Esse ficheiro **nunca** guarda segredos.

A chave da Maritaca resolve-se assim (decisão 04/12/2026 +
endurecimento W4):
- modo público (`TERRALENS_MODO_PUBLICO=1`): **só**
  `TERRALENS_MARITACA_API_KEY` (secret do host); o ficheiro
  `terralens-segredos.json` é ignorado de propósito;
- modo local: ficheiro `terralens-segredos.json` (tela Admin),
  senão a variável de ambiente.

A API só expõe se ela existe (`chave_configurada`) — nunca o valor.
No modo público a área Admin não é servida. Ver
`docs/decisao-publicacao-terralens.md`.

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
ENV_MODO_PUBLICO = "TERRALENS_MODO_PUBLICO"
NOME_FICHEIRO = "terralens-config.json"
NOME_SEGREDOS = "terralens-segredos.json"


def modo_publico() -> bool:
    """True quando o host é a demo pública (admin fora da internet)."""
    valor = (os.environ.get(ENV_MODO_PUBLICO) or "").strip().lower()
    return valor in ("1", "true", "sim", "yes", "on")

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
        self.caminho_segredos = self.caminho.with_name(NOME_SEGREDOS)
        self._guardado: dict[str, Any] = self._ler()
        self._segredos: dict[str, Any] = self._ler_segredos()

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

    def _ler_segredos(self) -> dict[str, Any]:
        try:
            dados = json.loads(self.caminho_segredos.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return {}
        if not isinstance(dados, dict):
            return {}
        chave = dados.get("maritaca_api_key")
        if isinstance(chave, str) and chave.strip():
            return {"maritaca_api_key": chave.strip()}
        return {}

    def _escrever(self, caminho: Path, dados: dict[str, Any]) -> None:
        """Escrita atómica via temporário (nunca um ficheiro a meio)."""
        caminho.parent.mkdir(parents=True, exist_ok=True)
        temporario = caminho.with_name(caminho.name + ".tmp")
        temporario.write_text(
            json.dumps(dados, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        temporario.replace(caminho)

    @property
    def fornecedor(self) -> str:
        if "fornecedor" in self._guardado:
            return str(self._guardado["fornecedor"])
        nome = (os.environ.get(ENV_TRADUTOR) or "").lower()
        return nome if nome in FORNECEDORES_UI else "maritaca"

    @property
    def modelo(self) -> str:
        """Modelo explicitamente escolhido ('' = defeito do adaptador).

        Um modelo da Maritaca que já não é oferecido (descontinuado
        pelo fornecedor, como o sabia-3) é ignorado: volta ao defeito
        em vez de fazer todas as perguntas falharem.
        """
        guardado = str(self._guardado.get("modelo") or "")
        if (
            guardado
            and self.fornecedor == "maritaca"
            and guardado not in MODELOS_MARITACA
        ):
            return ""
        return guardado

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
        self._escrever(self.caminho, dados)
        self._guardado = dados

    def guardar_chave_maritaca(self, chave: str) -> None:
        """Guarda a chave lançada na tela (ficheiro de segredos próprio)."""
        limpa = (chave or "").strip()
        if not limpa:
            raise ValueError("a chave da Maritaca não pode ser vazia")
        if len(limpa) > 300:
            raise ValueError("a chave da Maritaca é demasiado longa")
        self._escrever(self.caminho_segredos, {"maritaca_api_key": limpa})
        try:
            os.chmod(self.caminho_segredos, 0o600)
        except OSError:
            pass  # Windows: as ACL da pasta do utilizador mandam.
        self._segredos = {"maritaca_api_key": limpa}

    def remover_chave_maritaca(self) -> None:
        """Apaga a chave guardada na tela (a do ambiente não se toca)."""
        self._segredos = {}
        try:
            self.caminho_segredos.unlink()
        except FileNotFoundError:
            pass

    def chave_maritaca(self) -> str | None:
        """Chave da Maritaca conforme o modo (público = só ambiente)."""
        ambiente = (os.environ.get(ENV_MARITACA_API_KEY) or "").strip() or None
        if modo_publico():
            return ambiente
        ficheiro = self._segredos.get("maritaca_api_key")
        if isinstance(ficheiro, str) and ficheiro.strip():
            return ficheiro.strip()
        return ambiente

    def construir(self) -> Tradutor:
        """Tradutor ativo conforme a escolha (modelo vazio = defeito)."""
        return construir_tradutor(
            self.fornecedor, self.modelo or None, chave_maritaca=self.chave_maritaca()
        )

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
                "chave_configurada": self.chave_maritaca() is not None,
                "modelos": list(MODELOS_MARITACA),
            },
            "ollama": {
                "url": os.environ.get(ENV_OLLAMA_URL) or OLLAMA_PADRAO_URL,
            },
            "avisos": [
                "Área sem autenticação: ambiente de demonstração local.",
                ("Com a Maritaca, a pergunta sai desta máquina para a API "
                "da Maritaca AI; com o Ollama, nada sai desta máquina."),
                ("A chave da Maritaca lança-se nesta tela e fica "
                "guardada só no servidor; nunca é mostrada no browser."),
            ],
        }
