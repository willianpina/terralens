"""Embargo/desmatamento: frase da API a partir dos fatos, vazia se faltam."""

from __future__ import annotations

from carcore.fatos.embargo_desmatamento import (
    FATO_DETER,
    FATO_EMBARGO,
    FATO_PRODES,
    leitura_embargo_desmatamento,
)

_FATOS_ZERO = [
    {"tipo_fato": FATO_EMBARGO, "valor": "0"},
    {"tipo_fato": FATO_PRODES, "valor": "0"},
    {"tipo_fato": FATO_DETER, "valor": "0"},
]


def test_zero_manda_status_e_frase_com_janelas_reais() -> None:
    leitura = leitura_embargo_desmatamento(_FATOS_ZERO)
    assert leitura["status"] == "não consta"
    assert "PRODES (2020–25)" in leitura["frase"]
    assert "DETER (2024–26)" in leitura["frase"]
    assert "sem embargo" in leitura["frase"].lower()
    assert "https://" not in leitura["frase"]


def test_registro_nao_diz_que_nao_consta() -> None:
    fatos = [
        {"tipo_fato": FATO_EMBARGO, "valor": "1.25"},
        {"tipo_fato": FATO_PRODES, "valor": "2"},
        {"tipo_fato": FATO_DETER, "valor": "0"},
    ]
    leitura = leitura_embargo_desmatamento(fatos)
    assert leitura["status"] == "consta"
    assert "não consta" not in leitura["status"]
    assert "sem embargo" not in leitura["frase"].lower()
    assert "sem polígono" not in leitura["frase"].lower()
    assert "1,25" in leitura["frase"]
    assert "2" in leitura["frase"]


def test_mutacao_omitir_ou_zerar_fatos_esvazia_e_restaurar_volta() -> None:
    certo = leitura_embargo_desmatamento(_FATOS_ZERO)
    assert certo["frase"]
    omitidos = [f for f in _FATOS_ZERO if f["tipo_fato"] != FATO_PRODES]
    vazio = leitura_embargo_desmatamento(omitidos)
    assert vazio == {"status": "", "frase": ""}
    zerados = [
        {**f, "valor": ""} if f["tipo_fato"] == FATO_EMBARGO else f
        for f in _FATOS_ZERO
    ]
    assert leitura_embargo_desmatamento(zerados)["frase"] == ""
    de_novo = leitura_embargo_desmatamento(_FATOS_ZERO)
    assert de_novo == certo
