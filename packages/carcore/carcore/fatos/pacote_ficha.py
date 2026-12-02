"""Pacote offline da ficha (só snapshot; sem CPF/nome de proprietário)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from carcore.fatos.camadas_ficha import camadas_geojson
from carcore.fatos.vizinhos_ficha import vizinhos_campo_geojson, vizinhos_geojson
from carcore.lgpd import encontrar_cpf_cnpj_em_textos
from carcore.textos.carregar import carregar_dicionario


def montar_pacote(
    snap_dir: Path,
    cod_imovel: str,
    *,
    ficha: dict[str, Any],
    coletado_em: str,
    versao_dado: str,
    campo_snap_dir: Path | None = None,
) -> dict[str, Any]:
    """JSON único: ficha + camadas + textos + vizinhos + versão do dado."""
    snap_dir = Path(snap_dir)
    camadas = camadas_geojson(snap_dir, cod_imovel)
    vizinhos = vizinhos_geojson(snap_dir, cod_imovel)
    # DF / campo: se o município não tem geojson de vizinhos, usa o snapshot de campo.
    if not (vizinhos.get("features") or []) and campo_snap_dir is not None:
        vizinhos = vizinhos_campo_geojson(Path(campo_snap_dir), cod_imovel)
    dic = carregar_dicionario()
    textos = {
        k: {
            "rotulo": v.get("nome_simples") or v.get("rotulo_oficial"),
            "texto": " ".join(str(v.get("texto_simples") or "").split()) or None,
            "fonte": v.get("fonte"),
        }
        for k, v in dic.items()
    }
    # Garantia LGPD: nunca serializar chaves de pessoa.
    assert_sem_dados_pessoais(ficha)
    assert_sem_dados_pessoais(camadas)
    assert_sem_dados_pessoais(vizinhos)

    return {
        "cod_imovel": cod_imovel,
        "versao_dado": versao_dado,
        "coletado_em": coletado_em,
        "fonte": "SICAR (camadas do CAR)",
        "ficha": ficha,
        "camadas": camadas,
        "textos": textos,
        "vizinhos": vizinhos,
        "avisos": [
            *(ficha.get("avisos") or []),
            "Offline: os dados guardados podem estar desatualizados.",
        ],
    }


def tamanho_bytes(pacote: dict[str, Any]) -> int:
    return len(
        json.dumps(pacote, ensure_ascii=False, separators=(",", ":")).encode(
            "utf-8"
        )
    )


def assert_sem_dados_pessoais(obj: Any, caminho: str = "") -> None:
    """Recusa chaves/valores com dado pessoal (ficha, pacote, camadas)."""
    proibidos = (
        "cpf",
        "cnpj",
        "nome_proprietario",
        "nome_proponente",
        "des_tad",
        "nome_imovel",
        "telefone",
    )
    if isinstance(obj, dict):
        for k, v in obj.items():
            kl = str(k).lower()
            if any(p in kl for p in proibidos):
                raise ValueError(f"dado pessoal no pacote: {caminho}.{k}")
            assert_sem_dados_pessoais(v, f"{caminho}.{k}")
    elif isinstance(obj, list):
        for i, item in enumerate(obj):
            assert_sem_dados_pessoais(item, f"{caminho}[{i}]")
    elif isinstance(obj, str):
        if encontrar_cpf_cnpj_em_textos([obj]):
            raise ValueError(f"CPF/CNPJ em valor do pacote: {caminho}")


def escrever_pacote_estatico(
    destino: Path,
    pacote: dict[str, Any],
) -> Path:
    """Arquivo estático para imóvel do recorte (publicação)."""
    destino = Path(destino)
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(
        json.dumps(pacote, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return destino

