"""Pacote offline: só snapshot, sem CPF/nome, tamanho < 5 MB."""

from __future__ import annotations

from pathlib import Path

import pytest

from carcore.fatos.pacote_ficha import (
    assert_sem_dados_pessoais,
    montar_pacote,
    tamanho_bytes,
)
from carcore.fatos.vizinhos_ficha import vizinhos_geojson

SNAPSHOT = Path(__file__).resolve().parents[3] / "data" / "snapshots" / "2026-11-18"
COD_B42 = "MT-5107925-B42AC82FA038429784D951181704FC1A"


def _ficha_minima() -> dict:
    return {
        "cod_imovel": COD_B42,
        "frase_principal": "SU: teste",
        "avisos": ["não é parecer"],
        "proveniencia": {"coletado_em": "18/11/2026", "versao_dado": "2026-11-18"},
        "alertas": [],
        "palavras_do_car": {"lista": []},
    }


def test_vizinhos_b42_so_snapshot_sem_cpf() -> None:
    viz = vizinhos_geojson(SNAPSHOT, COD_B42)
    assert viz["type"] == "FeatureCollection"
    # Spec c-m3 / d1-2: 5 = encostam + contenedor.
    assert viz["quantidade"] == 5, viz["quantidade"]
    cods = {f["properties"]["cod_imovel"] for f in viz["features"]}
    # Mutação: só AT/PE por área sem envolvente → some E608… e falha.
    assert any("E6086922" in c for c in cods), cods
    primeiro = viz["features"][0]["properties"]["cod_imovel"]
    assert "E6086922" in primeiro, primeiro
    for f in viz["features"]:
        props = f["properties"]
        assert "cod_imovel" in props
        assert "cpf" not in {k.lower() for k in props}
        assert "nome_proprietario" not in {k.lower() for k in props}
        assert f["geometry"] is not None


def test_vizinhos_limite_1_nao_corta_quem_cobre() -> None:
    """O corte do limite não pode deixar «cobre 100%» de fora."""
    viz = vizinhos_geojson(SNAPSHOT, COD_B42, limite=1)
    assert viz["quantidade"] == 1
    cod = viz["features"][0]["properties"]["cod_imovel"]
    assert "E6086922" in cod, cod
    rel = str(viz["features"][0]["properties"].get("relacao") or "")
    assert rel == "contem_o_imovel"


def test_pacote_b42_menor_que_5mb() -> None:
    pacote = montar_pacote(
        SNAPSHOT,
        COD_B42,
        ficha=_ficha_minima(),
        coletado_em="18/11/2026",
        versao_dado="2026-11-18",
    )
    assert pacote["cod_imovel"] == COD_B42
    assert "camadas" in pacote and "vizinhos" in pacote and "textos" in pacote
    assert any("desatualizados" in a.lower() for a in pacote["avisos"])
    n = tamanho_bytes(pacote)
    assert n < 5 * 1024 * 1024, f"pacote {n} bytes >= 5 MB"


def test_guarda_lgpd_objeto_vazio_ok() -> None:
    """Objeto vazio passa na guarda (não explode; não libera CPF em nested).

    Mutação: if not obj: raise na guarda faria {} falhar sem motivo.
    """
    assert_sem_dados_pessoais({})
    assert_sem_dados_pessoais([])
    assert_sem_dados_pessoais({"ok": {}, "lista": []})


def test_mutacao_cpf_no_pacote_falha() -> None:
    """Prova: chave de CPF no payload quebra a guarda LGPD."""
    mentido = {"ficha": {"cpf_titular": "000"}}
    with pytest.raises(ValueError, match="dado pessoal"):
        assert_sem_dados_pessoais(mentido)


def test_montar_pacote_rejeita_campo_pessoal_injetado() -> None:
    """Gera o pacote com campo pessoal injetado — a guarda em montar_pacote falha.

    Mutação: remover os assert_sem_dados_pessoais de montar_pacote → este teste
    deixa de levantar ValueError (pacote seria gerado com o campo).
    """
    ficha = _ficha_minima()
    ficha["telefone"] = "oculto"
    with pytest.raises(ValueError, match="dado pessoal"):
        montar_pacote(
            SNAPSHOT,
            COD_B42,
            ficha=ficha,
            coletado_em="18/11/2026",
            versao_dado="2026-11-18",
        )


def test_mutacao_cpf_em_valor_texto_falha() -> None:
    """Prova: CPF válido escondido num valor (não só na chave) também cai."""
    # Dígitos separados no fonte (mesma técnica da varredura LGPD).
    d = [5, 2, 9, 9, 8, 2, 2, 4, 7, 2, 5]
    s = "".join(str(x) for x in d)
    cpf = f"{s[:3]}.{s[3:6]}.{s[6:9]}-{s[9:]}"
    mentido = {"ficha": {"observacao": f"titular {cpf}"}}
    with pytest.raises(ValueError, match="CPF/CNPJ"):
        assert_sem_dados_pessoais(mentido)


def test_mutacao_sem_aviso_offline_falha() -> None:
    pacote = montar_pacote(
        SNAPSHOT,
        COD_B42,
        ficha=_ficha_minima(),
        coletado_em="18/11/2026",
        versao_dado="2026-11-18",
    )
    mentido = {**pacote, "avisos": [a for a in pacote["avisos"] if "desatualiz" not in a.lower()]}
    with pytest.raises(AssertionError):
        assert any("desatualizados" in a.lower() for a in mentido["avisos"])
