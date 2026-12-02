"""Canais oficiais por UF (responsável do projeto, 22/11/2026)."""

from __future__ import annotations

from pathlib import Path

import pytest

from carcore.textos.carregar import canal_proximo_passo, carregar_canais

ROOT = Path(__file__).resolve().parents[3]
MIR_URL = "https://meuimovelrural.sistema.gov.br/"
SIMCAR_URL = (
    "https://monitoramento.sema.mt.gov.br/simcar/tecnico.app/autenticar"
)
CP_URL = "https://car.gov.br/#/central/acesso"


def test_canais_confirmados_por_uf() -> None:
    canais = carregar_canais()
    simcar = canais["canal.simcar_mt"]
    cp = canais["canal.central_do_proprietario"]
    mir = canais["canal.meu_imovel_rural"]
    assert simcar["status"] == "confirmado"
    assert simcar["url"] == SIMCAR_URL
    assert cp["status"] == "confirmado"
    assert cp["url"] == CP_URL
    assert mir["url"] == MIR_URL
    assert "proximo_passo_ficha" not in (mir.get("uso") or [])


def test_proximo_passo_mt_e_simcar() -> None:
    passo = canal_proximo_passo("MT")
    assert passo["nome"] == "SIMCAR"
    assert passo["url"] == SIMCAR_URL
    assert passo["url_pendente"] is False


def test_proximo_passo_outras_ufs_central() -> None:
    passo = canal_proximo_passo("GO")
    assert passo["nome"] == "Central do Proprietário ou Possuidor"
    assert passo["rotulo"] == "Abrir a Central do Proprietário ou Possuidor →"
    assert passo["url"] == CP_URL
    assert "/" not in passo["nome"]


def test_proximo_passo_mt_rotulo_genero() -> None:
    passo = canal_proximo_passo("MT")
    assert passo["rotulo"] == "Abrir o SIMCAR →"
    # Mutação: sem seta ou MIR como primário → falha.
    assert "→" in passo["rotulo"]
    assert "Meu Imóvel" not in passo["rotulo"]


def test_link_mir_nao_e_proximo_passo() -> None:
    from carcore.textos.carregar import canal_link_mir

    mir = canal_link_mir()
    assert mir["nome"] == "Meu Imóvel Rural"
    assert mir["rotulo"] == "Ver no Meu Imóvel Rural"
    assert mir["uso"] == "link"
    assert mir["url"] == MIR_URL
    mt = canal_proximo_passo("MT")
    assert mt["id"] != mir["id"]
    assert mir["id"] == "canal.meu_imovel_rural"
    assert mt["rotulo"] != mir["rotulo"]


def test_mutacao_a_confirmar_esconde_url(monkeypatch: pytest.MonkeyPatch) -> None:
    import carcore.textos.carregar as mod

    real = mod.carregar_canais

    def canais_pendentes():
        c = real()
        c["canal.simcar_mt"] = {**c["canal.simcar_mt"], "status": "a_confirmar"}
        return c

    monkeypatch.setattr(mod, "carregar_canais", canais_pendentes)
    passo = mod.canal_proximo_passo("MT")
    assert passo["url"] is None
    assert passo["url_pendente"] is True


def test_textos_faltando_sem_urls_candidatas_antigas() -> None:
    txt = (ROOT / "docs" / "textos-faltando.md").read_text(encoding="utf-8")
    assert "gov.br/car/pt-br/servicos/central-do-proprietario" not in txt
    assert "## Canais oficiais" not in txt
    # Ação da notificação saiu de textos-faltando (aprovada no YAML / W8).
    assert "condicao.analisado_aguardando_notificacao.acao" not in txt
    assert "dicionario.reserva_legal_averbada" in txt
    assert "dicionario.reserva_legal_proposta" in txt
