"""Páginas HTML estáticas para pré-visualização de link (Fatia A item 12).

No recorte: título/descrição reais. Fora: genérico, sem dado do imóvel.
"""

from __future__ import annotations

import html
from pathlib import Path
from typing import Any


def _pagina(titulo: str, descricao: str, codigo: str | None = None) -> str:
    t = html.escape(titulo)
    d = html.escape(descricao)
    canonica = (
        f"/prumo-rural/?codigo={html.escape(codigo)}"
        if codigo
        else "/prumo-rural/"
    )
    return f"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="utf-8"/>
<title>{t}</title>
<meta name="description" content="{d}"/>
<meta property="og:title" content="{t}"/>
<meta property="og:description" content="{d}"/>
<meta property="og:type" content="website"/>
<link rel="canonical" href="{canonica}"/>
<meta http-equiv="refresh" content="0;url={canonica}"/>
</head>
<body>
<p>{t}</p>
<p>{d}</p>
<p><a href="{canonica}">Abrir ficha</a></p>
</body>
</html>
"""


def gerar_preview_imovel(
    codigo: str,
    *,
    municipio: str | None,
    frase: str | None,
) -> str:
    mun = (municipio or "").strip() or "imóvel rural"
    frase_ok = (frase or "").strip() or (
        "Leitura das bases públicas. Não é decisão do órgão ambiental."
    )
    titulo = f"Prumo Rural · {codigo} · {mun}"
    return _pagina(titulo, frase_ok[:200], codigo)


def gerar_preview_generico() -> str:
    return _pagina(
        "Prumo Rural — Entenda seu CAR",
        "Leitura das bases públicas do CAR. Não é parecer nem decisão do órgão ambiental.",
        None,
    )


def _com_consentimento(item: dict[str, Any]) -> bool:
    """Prévia do imóvel só com consentimento (plano: traçado/fotos e ficha nomeada)."""
    valor = item.get("consentimento")
    if valor is True:
        return True
    if isinstance(valor, str) and valor.strip().lower() in {"1", "true", "sim", "s"}:
        return True
    return False


def escrever_previews(
    saida: Path,
    imoveis: list[dict[str, Any]],
) -> int:
    """Index genérico sempre. HTML do imóvel só quando consentimento é verdadeiro."""
    saida.mkdir(parents=True, exist_ok=True)
    (saida / "index.html").write_text(gerar_preview_generico(), encoding="utf-8")
    n = 1
    for item in imoveis:
        if not _com_consentimento(item):
            continue
        codigo = str(item.get("cod_imovel") or "").strip()
        if not codigo:
            continue
        html_doc = gerar_preview_imovel(
            codigo,
            municipio=item.get("municipio_rotulo") or item.get("municipio"),
            frase=item.get("frase_principal"),
        )
        # Nome de arquivo seguro (código CAR já é [A-Z0-9-]).
        path = saida / f"{codigo}.html"
        path.write_text(html_doc, encoding="utf-8")
        n += 1
    return n
