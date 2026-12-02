"""Leitura dos YAMLs de textos (dicionário, canais, alertas)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

DIR = Path(__file__).resolve().parent


def _ler_lista(nome: str) -> list[dict[str, Any]]:
    path = DIR / nome
    dados = yaml.safe_load(path.read_text(encoding="utf-8")) or []
    if not isinstance(dados, list):
        raise ValueError(f"{nome}: esperado lista YAML")
    return dados


def carregar_dicionario() -> dict[str, dict[str, Any]]:
    return {str(i["id"]): i for i in _ler_lista("dicionario.yaml")}


def carregar_condicoes() -> dict[str, dict[str, Any]]:
    return {str(i["id"]): i for i in _ler_lista("condicoes.yaml")}


def carregar_status() -> dict[str, dict[str, Any]]:
    return {str(i["id"]): i for i in _ler_lista("status.yaml")}


def carregar_canais() -> dict[str, dict[str, Any]]:
    return {str(i["id"]): i for i in _ler_lista("canais_oficiais.yaml")}


def carregar_campo() -> dict[str, dict[str, Any]]:
    """Textos da conferência de limite (M4) — ``campo.yaml`` em runtime.

    Mutação GER-S04-R2-CAMPO-YAML: só existir o arquivo sem loader → este
    dict fica vazio e os testes de runtime falham.
    """
    return {str(i["id"]): i for i in _ler_lista("campo.yaml")}


def condicao_id_de_rotulo(rotulo: str | None) -> str | None:
    """Chave ``condicao.*`` a partir do rótulo oficial do WFS (R3)."""
    if not rotulo:
        return None
    alvo = str(rotulo).strip()
    for cid, item in carregar_condicoes().items():
        oficial = item.get("rotulo_oficial")
        if oficial is not None and str(oficial).strip() == alvo:
            return cid
    return None


def status_id_de_codigo(status: str | None) -> str | None:
    """Chave ``status.*`` a partir do status_imovel do WFS (R3)."""
    if not status:
        return None
    sid = f"status.{str(status).strip().upper()}"
    return sid if sid in carregar_status() else None


def condicao_tem_notificacao(condicao_id: str | None) -> bool:
    return condicao_id == "condicao.analisado_aguardando_notificacao"


def acao_da_condicao(condicao_id: str | None, uf: str | None = None) -> str | None:
    """Ação aprovada no YAML; adapta SIMCAR (MT) → Central nas demais UFs (W8)."""
    if not condicao_id:
        return None
    item = carregar_condicoes().get(condicao_id) or {}
    acao = item.get("acao")
    if acao is None or str(acao).strip().lower() in {"", "null", "none"}:
        return None
    texto = " ".join(str(acao).split())
    uf_norm = (uf or "").strip().upper()
    if uf_norm and uf_norm != "MT":
        texto = texto.replace(
            "SIMCAR (MT)",
            "Central do Proprietário ou Possuidor",
        )
    return texto


def canal_proximo_passo(uf: str | None = None) -> dict[str, Any]:
    """Canal da ficha pela UF: SIMCAR (MT) ou Central (demais UFs).

    MIR é só link auxiliar (não integração / não próximo passo da ficha).
    URL só sai quando ``status`` é ``confirmado``.
    """
    canais = carregar_canais()
    uf_norm = (uf or "").strip().upper()
    if uf_norm == "MT":
        canal = canais.get("canal.simcar_mt")
        if not canal:
            raise ValueError("canais_oficiais.yaml sem canal.simcar_mt")
    else:
        canal = canais.get("canal.central_do_proprietario")
        if not canal:
            raise ValueError(
                "canais_oficiais.yaml sem canal.central_do_proprietario"
            )
    status = str(canal.get("status") or "")
    url_ok = status == "confirmado" and bool(canal.get("url"))
    nome = str(canal["nome"])
    artigo = str(canal.get("artigo") or "o").strip().lower()
    return {
        "id": canal["id"],
        "nome": nome,
        "url": canal["url"] if url_ok else None,
        # W8: seta no rótulo do botão principal (spec c-m1 / Plano v3.4).
        "rotulo": f"Abrir {artigo} {nome} →",
        "status": status or None,
        "url_pendente": not url_ok,
    }


def canal_link_mir() -> dict[str, Any]:
    """Meu Imóvel Rural: só link auxiliar (nunca próximo passo / integração)."""
    canais = carregar_canais()
    canal = canais.get("canal.meu_imovel_rural")
    if not canal:
        raise ValueError("canais_oficiais.yaml sem canal.meu_imovel_rural")
    status = str(canal.get("status") or "")
    url_ok = status == "confirmado" and bool(canal.get("url"))
    nome = str(canal["nome"])
    return {
        "id": canal["id"],
        "nome": nome,
        "url": canal["url"] if url_ok else None,
        "rotulo": "Ver no Meu Imóvel Rural",
        "status": status or None,
        "uso": "link",
    }


def status_prioritario(status_codigo: str | None) -> bool:
    """SU/CA têm prioridade de exibição sobre a condição (PUX S03-1)."""
    return str(status_codigo or "").strip().upper() in {"SU", "CA"}


def rotulo_status(status_codigo: str | None) -> str | None:
    """Sempre o rótulo oficial; texto_simples validado vai em campo próprio."""
    sid = status_id_de_codigo(status_codigo)
    if not sid:
        return None
    item = carregar_status().get(sid) or {}
    oficial = item.get("rotulo_oficial")
    return str(oficial).strip() if oficial is not None else None


def texto_simples_status(status_codigo: str | None) -> str | None:
    """Texto simples só se status=ok e houver texto validado; senão None."""
    sid = status_id_de_codigo(status_codigo)
    if not sid:
        return None
    item = carregar_status().get(sid) or {}
    if item.get("status") != "ok":
        return None
    simples = item.get("texto_simples")
    if not simples:
        return None
    return str(simples).strip()


def entrada_modulo_fiscal() -> dict[str, Any]:
    d = carregar_dicionario()["dicionario.modulo_fiscal"]
    texto = " ".join(str(d["texto_simples"]).split())
    return {
        "id": d["id"],
        "rotulo": d["rotulo_oficial"],
        "texto": texto,
        "fonte": d["fonte"],
    }
