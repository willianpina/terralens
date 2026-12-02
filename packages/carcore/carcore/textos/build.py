"""Gera YAMLs de linguagem simples a partir de docs/linguagem-simples.md.

Não inventa texto: entradas sem conteúdo oficial ficam pendentes e vão para
docs/textos-faltando.md.
"""

from __future__ import annotations

import re
from datetime import datetime
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import yaml

BRT = ZoneInfo("America/Sao_Paulo")

_ENTRY_RE = re.compile(
    r"^###\s+(?P<id>\S+)\s*$"
    r"(?P<body>.*?)(?=^###\s+\S+|\Z)",
    re.MULTILINE | re.DOTALL,
)
_FIELD_RE = re.compile(
    r"^-\s+(?P<key>rotulo_oficial|texto_simples|acao|fonte_url|status)\s*:\s*(?P<val>.*)\s*$",
    re.MULTILINE,
)

SECOES = {
    "condicao.": "condicoes.yaml",
    "status.": "status.yaml",
    "aviso.": "avisos.yaml",
}


def _parse_markdown(texto: str) -> list[dict[str, Any]]:
    entradas: list[dict[str, Any]] = []
    chaves = {"rotulo_oficial", "texto_simples", "acao", "fonte_url", "status"}
    for m in _ENTRY_RE.finditer(texto):
        eid = m.group("id").strip()
        body = m.group("body")
        campos: dict[str, str] = {}
        for linha in body.splitlines():
            ln = linha.strip()
            if not ln.startswith("- "):
                continue
            resto = ln[2:]
            if ":" not in resto:
                continue
            chave, _, valor = resto.partition(":")
            chave = chave.strip()
            valor = valor.strip()
            if chave not in chaves:
                continue
            # Valor vazio ou que parece ser o próximo campo → ausente
            if not valor or valor.lstrip("- ").split(":", 1)[0].strip() in chaves:
                campos[chave] = ""
            else:
                campos[chave] = valor
        status = (campos.get("status") or "pendente").lower()
        rotulo = campos.get("rotulo_oficial") or ""
        texto_simples = campos.get("texto_simples") or ""
        acao = campos.get("acao") or ""
        fonte = campos.get("fonte_url") or ""
        if not texto_simples or not fonte or status != "ok":
            status = "pendente"
        entradas.append(
            {
                "id": eid,
                "rotulo_oficial": rotulo or None,
                "texto_simples": texto_simples or None,
                "acao": acao or None,
                "fonte_url": fonte or None,
                "status": status,
            }
        )
    return entradas


def build_textos(
    origem: Path,
    destino: Path,
    *,
    faltando_path: Path | None = None,
) -> dict[str, int]:
    origem = Path(origem)
    destino = Path(destino)
    destino.mkdir(parents=True, exist_ok=True)

    if not origem.is_file():
        raise FileNotFoundError(f"Arquivo não encontrado: {origem}")

    entradas = _parse_markdown(origem.read_text(encoding="utf-8"))
    buckets: dict[str, list[dict[str, Any]]] = {
        "condicoes.yaml": [],
        "status.yaml": [],
        "avisos.yaml": [],
    }
    pendentes: list[dict[str, str]] = []

    # Preserva rotulo_oficial já gravado se o MD vier vazio (A1/A3).
    existentes: dict[str, dict[str, Any]] = {}
    for nome in buckets:
        path = destino / nome
        if path.is_file():
            for item in yaml.safe_load(path.read_text(encoding="utf-8")) or []:
                if isinstance(item, dict) and item.get("id"):
                    existentes[str(item["id"])] = item

    for e in entradas:
        arquivo = None
        for prefixo, nome in SECOES.items():
            if e["id"].startswith(prefixo):
                arquivo = nome
                break
        if arquivo is None:
            continue
        rotulo = e["rotulo_oficial"]
        if not rotulo and e["id"] in existentes:
            rotulo = existentes[e["id"]].get("rotulo_oficial")
        item = {
            "id": e["id"],
            "rotulo_oficial": rotulo,
            "texto_simples": e["texto_simples"],
            "acao": e["acao"],
            "fonte_url": e["fonte_url"],
            "status": e["status"],
        }
        buckets[arquivo].append(item)
        if e["status"] == "pendente":
            pendentes.append(
                {
                    "id": e["id"],
                    "secao": arquivo,
                    "motivo": "sem texto_simples/fonte_url oficiais ou status=pendente",
                }
            )

    for nome, itens in buckets.items():
        (destino / nome).write_text(
            yaml.safe_dump(itens, allow_unicode=True, sort_keys=False),
            encoding="utf-8",
        )

    if faltando_path is not None:
        faltando = Path(faltando_path)
        faltando.parent.mkdir(parents=True, exist_ok=True)
        # Seções manuais (## …) ficam intactas após a tabela gerada.
        manual = ""
        if faltando.is_file():
            antigo = faltando.read_text(encoding="utf-8")
            m = re.search(r"\n## ", antigo)
            if m:
                manual = antigo[m.start() :]
        agora = datetime.now(BRT).strftime("%Y-%m-%d %H:%M %Z")
        linhas = [
            "# Textos faltando",
            "",
            f"Atualizado por `carcore textos build` em {agora}.",
            "",
            "Não inventar texto. A equipe (Georgia) completa a partir do FAQ do CAR e dos manuais oficiais.",
            "",
            "| id | seção | motivo | visto_em |",
            "|---|---|---|---|",
        ]
        if pendentes:
            for p in pendentes:
                linhas.append(
                    f"| {p['id']} | {p['secao']} | {p['motivo']} | {agora} |"
                )
        else:
            linhas.append("| _(nenhum)_ | | | |")
        linhas.append("")
        faltando.write_text("\n".join(linhas) + manual, encoding="utf-8")

    ok = sum(1 for e in entradas if e["status"] == "ok")
    return {"ok": ok, "pendentes": len(pendentes), "total": len(entradas)}
