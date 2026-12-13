"""OpenAPI filtrado para a documentação pública estática (/terralens/api)."""

from __future__ import annotations

from typing import Any

ROTAS_LEITURA = frozenset(
    {
        "/v1/demo",
        "/v1/fontes",
        "/v1/imoveis",
        "/v1/municipios",
        "/v1/municipios/{ibge}/resumo",
        "/v1/triagem",
        "/v1/consultas",
        "/v1/mapa",
        "/v1/perguntar",
    }
)

_METODOS_PERMITIDOS = frozenset({"get", "post"})


def filtrar_openapi_leitura(schema: dict[str, Any]) -> dict[str, Any]:
    """Mantém só rotas de leitura da vitrine; exclui Admin e métodos de escrita."""
    paths: dict[str, Any] = {}
    for path, operacoes in schema.get("paths", {}).items():
        if path.startswith("/v1/admin"):
            continue
        if path not in ROTAS_LEITURA:
            continue
        filtradas: dict[str, Any] = {}
        for metodo, espec in operacoes.items():
            chave = metodo.lower()
            if chave not in _METODOS_PERMITIDOS:
                continue
            filtradas[chave] = espec
        if filtradas:
            paths[path] = filtradas

    saida = dict(schema)
    saida["paths"] = paths
    info = dict(saida.get("info") or {})
    info["description"] = (
        "Documentação de leitura da API pública Terralens (demo InovaCAR). "
        "Rotas administrativas e de configuração não são expostas nesta URL."
    )
    saida["info"] = info
    return saida