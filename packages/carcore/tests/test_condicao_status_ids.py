"""B1.e: condicao_id / status_id a partir dos rótulos oficiais (R3)."""

from __future__ import annotations

import pytest

from carcore.textos.carregar import (
    condicao_id_de_rotulo,
    status_id_de_codigo,
)


def test_condicao_id_dos_rotulos_wfs() -> None:
    assert (
        condicao_id_de_rotulo("Analisado, aguardando atendimento a notificação")
        == "condicao.analisado_aguardando_notificacao"
    )
    assert (
        condicao_id_de_rotulo("Analisado, em conformidade com a Lei nº 12.651/2012")
        == "condicao.analisado_em_conformidade"
    )
    assert condicao_id_de_rotulo("Aguardando análise") == "condicao.aguardando_analise"


def test_status_id_dos_codigos_wfs() -> None:
    assert status_id_de_codigo("SU") == "status.SU"
    assert status_id_de_codigo("AT") == "status.AT"
    assert status_id_de_codigo("pe") == "status.PE"
    assert status_id_de_codigo("XX") is None


def test_mutacao_rotulo_errado_nao_mapeia() -> None:
    """Prova: rótulo inventado não vira condicao_id."""
    assert condicao_id_de_rotulo("rótulo que não existe no WFS") is None
    with pytest.raises(AssertionError):
        assert (
            condicao_id_de_rotulo("rótulo que não existe no WFS")
            == "condicao.analisado_aguardando_notificacao"
        )
