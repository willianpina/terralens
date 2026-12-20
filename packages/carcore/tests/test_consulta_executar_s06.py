"""S06 Fase 4: consultar, paginação, avisos e filtro MapBiomas."""

from __future__ import annotations

import importlib.util
import json
import re
import socket
from datetime import date
from pathlib import Path

import pytest

from carcore.consulta.executar import consultar, resumo_municipio
from carcore.consulta.filtros import Filtro
from carcore.consulta.sql import montar_fragmentos

_spec = importlib.util.spec_from_file_location(
    "banco_sem_geometria", Path(__file__).with_name("banco_sem_geometria.py")
)
assert _spec is not None and _spec.loader is not None
_banco = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_banco)
construir_banco = _banco.construir_banco
SNAP18 = _banco.SNAP18
SNAP_MB = _banco.SNAP_MB

BAFA = "MT-5107925-BAFA0A74CB244561BFB0B4C47E16E873"
CB = "MT-5107925-15CB2D5A861C4808B62546AE61626BDA"


@pytest.fixture(scope="module")
def con_exec():
    con = construir_banco()
    yield con
    con.close()


def test_consulta_94(con_exec) -> None:
    r = consultar(
        con_exec,
        Filtro(
            cod_municipio_ibge=["5107925"],
            condicao_grupo="analisado_com_pendencias",
            condicao_alterada_de=date(2026, 1, 1),
            condicao_alterada_ate=date(2026, 12, 31),
        ),
    )
    assert r["n_resultados"] == 94
    assert r["area_declarada_ha"] == pytest.approx(9111.69, abs=0.01)
    assert r["perfil_modulos_fiscais"]["ate_4"] == 89
    assert r["perfil_modulos_fiscais"]["de_4_a_15"] == 3
    assert r["perfil_modulos_fiscais"]["acima_de_15"] == 2
    assert any("parecer" in a for a in r["avisos"])
    assert any("última mudança de condição" in a for a in r["avisos"])
    assert r["fontes"]


def test_consulta_paginacao_sem_repetir(con_exec) -> None:
    base = {
        "cod_municipio_ibge": ["5107925"],
        "condicao_grupo": "analisado_com_pendencias",
        "condicao_alterada_de": date(2026, 1, 1),
        "condicao_alterada_ate": date(2026, 12, 31),
        "limite": 10,
    }
    vistos: list[str] = []
    cursor = None
    total = None
    for _ in range(20):
        r = consultar(con_exec, Filtro(cursor=cursor, **base))
        total = r["n_resultados"]
        vistos.extend(linha["cod_imovel"] for linha in r["linhas"])
        cursor = r["proximo_cursor"]
        if cursor is None:
            break
    assert total == 94
    assert len(vistos) == 94
    assert len(set(vistos)) == 94


def _esperado_mapbiomas(corte: str) -> tuple[set[str], int]:
    """Esperado independente: JSON do snapshot em Python, sem SQL."""
    wfs = json.loads((SNAP18 / "sorriso_imoveis.geojson").read_bytes().decode("utf-8"))
    wfs_codes = {f["properties"]["cod_imovel"] for f in wfs["features"]}
    alertas: dict[int, dict] = {}
    for nome in ("mapbiomas_alerta_municipio_5107925.json",):
        for a in json.loads((SNAP_MB / nome).read_bytes().decode("utf-8")):
            alertas[a["alertCode"]] = a
    for imovel in json.loads(
        (SNAP_MB / "mapbiomas_alerta_imoveis_referencia.json").read_bytes().decode("utf-8")
    ):
        for a in imovel.get("alerts") or []:
            alertas.setdefault(a["alertCode"], a)
    codigos: set[str] = set()
    todos: set[str] = set()
    for a in alertas.values():
        for c in a.get("crossedRuralProperties") or []:
            todos.add(c["code"])
            if a["detectedAt"][:10] >= corte:
                codigos.add(c["code"])
    return codigos & wfs_codes, len(todos - wfs_codes)


def test_mapbiomas_desde_2024_independente(con_exec) -> None:
    esperado, fora_do_wfs_total = _esperado_mapbiomas("2024-01-01")
    # Fato real mostrado, não escondido: códigos cruzados fora do WFS 18/11.
    assert fora_do_wfs_total == 28
    r = consultar(
        con_exec,
        Filtro(
            cod_municipio_ibge=["5107925"],
            tem_alerta_mapbiomas_desde=date(2024, 1, 1),
            limite=1000,
        ),
    )
    obtidos = {linha["cod_imovel"] for linha in r["linhas"]}
    assert obtidos == esperado
    assert r["n_resultados"] == len(esperado) == 11
    assert any("MapBiomas Alerta, CC BY 4.0, acessado em 02/12/2026" in a for a in r["avisos"])


def test_mapbiomas_desde_2019_inclui_referencias(con_exec) -> None:
    r = consultar(
        con_exec,
        Filtro(
            cod_municipio_ibge=["5107925"],
            tem_alerta_mapbiomas_desde=date(2019, 1, 1),
            limite=1000,
        ),
    )
    obtidos = {linha["cod_imovel"] for linha in r["linhas"]}
    assert BAFA in obtidos
    assert CB in obtidos
    esperado, _fora = _esperado_mapbiomas("2019-01-01")
    assert obtidos == esperado


def test_mapbiomas_sem_rede_socket_bloqueado(con_exec, monkeypatch: pytest.MonkeyPatch) -> None:
    def bloqueado(*args, **kwargs):
        raise AssertionError("rede não pode ser usada")

    monkeypatch.setattr(socket, "socket", bloqueado)
    r = consultar(
        con_exec,
        Filtro(
            cod_municipio_ibge=["5107925"],
            tem_alerta_mapbiomas_desde=date(2024, 1, 1),
        ),
    )
    assert r["n_resultados"] == 11


def test_mapbiomas_municipio_fora_da_cobertura_aviso(con_exec) -> None:
    r = consultar(
        con_exec,
        Filtro(
            cod_municipio_ibge=["5300108"],
            tem_alerta_mapbiomas_desde=date(2024, 1, 1),
        ),
    )
    assert any("fora da cobertura" in a for a in r["avisos"])


_RECORTE_94 = {
    "cod_municipio_ibge": ["5107925"],
    "condicao_grupo": "analisado_com_pendencias",
    "condicao_alterada_de": date(2026, 1, 1),
    "condicao_alterada_ate": date(2026, 12, 31),
}


def test_consulta_contagem_por_fragmentos_explicitos(con_exec) -> None:
    """Item 4: contagem e página vêm dos fragmentos, sem fatiar o SQL."""
    p1 = consultar(con_exec, Filtro(limite=10, **_RECORTE_94))
    p2 = consultar(
        con_exec, Filtro(limite=10, cursor=p1["proximo_cursor"], **_RECORTE_94)
    )
    # O total é do recorte inteiro, não da página nem do resto pós-cursor.
    assert p1["n_resultados"] == 94
    assert p2["n_resultados"] == 94
    codigos_p1 = {linha["cod_imovel"] for linha in p1["linhas"]}
    codigos_p2 = {linha["cod_imovel"] for linha in p2["linhas"]}
    assert len(codigos_p1) == 10
    assert len(codigos_p2) == 10
    assert not (codigos_p1 & codigos_p2)

    frag = montar_fragmentos(
        Filtro(limite=10, cursor=p1["proximo_cursor"], **_RECORTE_94)
    )
    # Limite à parte: os parâmetros do filtro terminam no cursor, e a
    # contagem monta-se do FROM/WHERE sem cursor nem LIMIT.
    assert frag.limite == 10
    assert frag.parametros == [*frag.parametros_filtro, 10]
    assert frag.parametros_filtro[-1] == p1["proximo_cursor"]
    frag_total = montar_fragmentos(Filtro(limite=10, **_RECORTE_94))
    n = con_exec.execute(
        "SELECT count(*) " + frag_total.from_where,
        list(frag_total.parametros_filtro),
    ).fetchone()[0]
    assert n == 94

    fonte = (
        Path(__file__).resolve().parents[1] / "carcore" / "consulta" / "executar.py"
    ).read_text(encoding="utf-8")
    assert 'split(" ORDER BY ")' not in fonte
    assert "params_base[:-1]" not in fonte


def test_modulos_fiscais_expressao_unificada(con_exec) -> None:
    """Item 5: filtro, coluna e perfil usam coalesce(Temas, WFS)."""
    r = consultar(
        con_exec,
        Filtro(
            cod_municipio_ibge=["5107925"],
            modulos_fiscais_min=0,
            limite=1000,
            campos=["cod_imovel", "modulos_fiscais"],
        ),
    )
    # Com só t.modulos_fiscais seriam 2260 (só quem tem Temas). A expressão
    # unificada inclui os imóveis sem Temas pelo m_fiscal do WFS: 2897.
    assert r["n_resultados"] == 2897
    perfil = r["perfil_modulos_fiscais"]
    assert (
        perfil["ate_4"] + perfil["de_4_a_15"] + perfil["acima_de_15"]
        + perfil["nao_informado"]
        == 2897
    )
    assert perfil["nao_informado"] == 0
    assert all(
        linha["modulos_fiscais"] != "não informado" for linha in r["linhas"]
    )


def test_fontes_sem_hora_inventada_e_nome_real(con_exec) -> None:
    """Item 6: sem 00:00 inventado; nome é o campo `fonte`, não genérico."""
    r = consultar(con_exec, Filtro(cod_municipio_ibge=["5107925"], limite=1))
    fontes = r["fontes"]
    assert fontes
    for fonte in fontes:
        assert not fonte["nome"].startswith("Snapshot "), fonte
        assert not fonte["coletado_em"].endswith(" 00:00"), fonte
        assert re.fullmatch(r"\d{2}/\d{2}/\d{4}( \d{2}:\d{2})?", fonte["coletado_em"]), fonte
        assert re.fullmatch(r"\d{4}-\d{2}-\d{2}", fonte["versao_do_dado"]), fonte
    # Nome real gravado a partir do manifest do snapshot MapBiomas.
    assert any("MapBiomas Alerta (API v2)" == f["nome"] for f in fontes), fontes
    assert any(f["versao_do_dado"] == "2026-12-02" for f in fontes)
    assert any(
        f["nome"] == "sorriso_imoveis.geojson" and f["coletado_em"] == "18/11/2026"
        for f in fontes
    ), fontes


def test_app_fora_da_cobertura_aviso(con_exec) -> None:
    """Item 9: APP não consultada fora de Sorriso; em Sorriso, sem aviso."""
    fora = consultar(
        con_exec,
        Filtro(cod_municipio_ibge=["5300108"], tem_app_a_recompor=False),
    )
    assert any(
        "APP a recompor não foi consultada" in a and "5300108" in a
        for a in fora["avisos"]
    ), fora["avisos"]
    fora_true = consultar(
        con_exec,
        Filtro(cod_municipio_ibge=["5300108"], tem_app_a_recompor=True),
    )
    assert any(
        "APP a recompor não foi consultada" in a for a in fora_true["avisos"]
    )
    dentro = consultar(
        con_exec,
        Filtro(cod_municipio_ibge=["5107925"], tem_app_a_recompor=True),
    )
    assert dentro["n_resultados"] == 369
    assert not any(
        "APP a recompor não foi consultada" in a for a in dentro["avisos"]
    )
    assert not any("só foi consultada" in a for a in dentro["avisos"])

    # Correção 2, item 3: sem município no filtro, o aviso também sai,
    # citando a cobertura (5107925), para False e para True.
    for valor in (False, True):
        sem_municipio = consultar(con_exec, Filtro(tem_app_a_recompor=valor))
        assert any(
            "só foi consultada" in a and "5107925" in a
            for a in sem_municipio["avisos"]
        ), (valor, sem_municipio["avisos"])


def test_resumo_mapbiomas_filtra_por_municipio_e_snapshot(con_exec) -> None:
    """Etapa 3, resíduo 1: recorte extra no acervo não muda o 80 de Sorriso.

    Mecânica: INSERT de um alerta real (1039437) com outro município e
    com outro snapshot numa cópia viva do banco de teste (o snapshot em
    disco não é tocado). Sem o WHERE de recorte, o total seria 82.
    """
    con_exec.execute(
        "INSERT INTO alerta_mapbiomas_municipio VALUES (1039437, '5300108', '2026-12-02')"
    )
    con_exec.execute(
        "INSERT INTO alerta_mapbiomas_municipio VALUES (1039437, '5107925', '2099-01-01')"
    )
    try:
        assert (
            con_exec.execute(
                "SELECT count(*) FROM alerta_mapbiomas_municipio"
            ).fetchone()[0]
            == 82
        )
        resumo = resumo_municipio(con_exec, "5107925")
        assert resumo["mapbiomas"]["alertas_municipio_total"] == 80
        assert resumo["mapbiomas"]["alertas_cruzados_imoveis"] == 69
        assert resumo["mapbiomas"]["imoveis_com_alerta"] == 63
    finally:
        con_exec.execute(
            "DELETE FROM alerta_mapbiomas_municipio "
            "WHERE alert_code = 1039437 AND cod_municipio_ibge = '5300108'"
        )
        con_exec.execute(
            "DELETE FROM alerta_mapbiomas_municipio "
            "WHERE alert_code = 1039437 AND snapshot_id = '2099-01-01'"
        )


def test_aviso_cobertura_mapbiomas_derivado_dos_dados(con_exec) -> None:
    """Etapa 3, resíduo 2: aviso cita o código IBGE do dado, sem literal."""
    r = consultar(
        con_exec,
        Filtro(
            cod_municipio_ibge=["5107925"],
            tem_alerta_mapbiomas_desde=date(2024, 1, 1),
        ),
    )
    cobertura = [a for a in r["avisos"] if a.startswith("Cobertura MapBiomas")]
    assert len(cobertura) == 1
    assert "5107925" in cobertura[0]
    fonte = (
        Path(__file__).resolve().parents[1] / "carcore" / "consulta" / "executar.py"
    ).read_text(encoding="utf-8")
    assert "Sorriso-MT" not in fonte


def test_resumo_mapbiomas_usa_snapshot_por_municipio(con_exec) -> None:
    """Vários snapshots MapBiomas: o resumo segue a cobertura do IBGE consultado."""
    con_exec.execute(
        """
        INSERT INTO mapbiomas_cobertura
        (cod_municipio_ibge, territory_id, cod_imovel, resposta_api, snapshot_id, data_acesso)
        VALUES ('5107602', 17423, NULL, 'snapshot', '2026-12-16', '2026-12-16')
        """
    )
    con_exec.execute(
        "INSERT INTO alerta_mapbiomas_municipio VALUES (900001, '5107602', '2026-12-16')"
    )
    try:
        sorriso = resumo_municipio(con_exec, "5107925")
        rondon = resumo_municipio(con_exec, "5107602")
        assert sorriso["mapbiomas"]["alertas_municipio_total"] == 80
        assert "02/12/2026" in sorriso["mapbiomas"]["citacao"]
        assert rondon["mapbiomas"]["alertas_municipio_total"] == 1
        assert "16/12/2026" in rondon["mapbiomas"]["citacao"]
    finally:
        con_exec.execute(
            "DELETE FROM alerta_mapbiomas_municipio "
            "WHERE cod_municipio_ibge = '5107602'"
        )
        con_exec.execute(
            "DELETE FROM mapbiomas_cobertura WHERE cod_municipio_ibge = '5107602'"
        )


def test_resumo_mapbiomas_fonte_municipio(con_exec) -> None:
    """Correção 2, item 2: resumo publica 80 (fonte) e 69 (município ∩ WFS).

    Esperado em Python puro, só do ficheiro do município e do WFS de
    18/11 — o alerta 1039437, que só existe no ficheiro de referência,
    não entra em nenhum total público do resumo.
    """
    resumo = resumo_municipio(con_exec, "5107925")
    wfs = json.loads((SNAP18 / "sorriso_imoveis.geojson").read_bytes().decode("utf-8"))
    wfs_codes = {f["properties"]["cod_imovel"] for f in wfs["features"]}
    esperado_alertas: set[int] = set()
    esperado_imoveis: set[str] = set()
    for a in json.loads(
        (SNAP_MB / "mapbiomas_alerta_municipio_5107925.json").read_bytes().decode("utf-8")
    ):
        for c in a.get("crossedRuralProperties") or []:
            if c["code"] in wfs_codes:
                esperado_alertas.add(a["alertCode"])
                esperado_imoveis.add(c["code"])
    assert 1039437 not in esperado_alertas
    assert len(esperado_alertas) == 69
    assert resumo["mapbiomas"]["alertas_municipio_total"] == 80
    assert resumo["mapbiomas"]["alertas_cruzados_imoveis"] == len(esperado_alertas)
    assert resumo["mapbiomas"]["imoveis_com_alerta"] == len(esperado_imoveis) == 63
    assert "alertas_unicos" not in resumo["mapbiomas"]
    assert "MapBiomas Alerta, CC BY 4.0" in resumo["mapbiomas"]["citacao"]


def test_resumo_distribuicao_e_serie_mensal(con_exec) -> None:
    """Painel d3-3: distribuição completa (2.897) e série mensal de 2026.

    Esperados conferidos contra `metricas.json` do planejamento, que
    veio das mesmas amostras reais do snapshot de 18/11.
    """
    resumo = resumo_municipio(con_exec, "5107925")
    distribuicao = {d["condicao"]: d["imoveis"] for d in resumo["condicao_distribuicao"]}
    assert distribuicao == {
        "Aguardando análise": 1138,
        "Analisado, aguardando regularização ambiental (Lei nº 12.651/2012)": 893,
        "Analisado, em conformidade com a Lei nº 12.651/2012": 346,
        "Analisado, aguardando atendimento a notificação": 229,
        "Cancelado por decisão administrativa": 202,
        "Em análise": 62,
        "Analisado, em regularização ambiental (Lei nº 12.651/2012)": 21,
        "Cancelado por decisão judicial": 6,
    }
    assert sum(distribuicao.values()) == resumo["wfs_imoveis"] == 2897
    serie = resumo["ultima_mudanca_mensal_2026"]
    assert [s["mes"] for s in serie] == list(range(1, 13))
    assert [s["total"] for s in serie] == [60, 18, 29, 188, 60, 52, 42, 40, 45, 41, 37, 0]
    assert [s["com_pendencias"] for s in serie] == [0, 0, 0, 69, 0, 6, 3, 3, 4, 2, 7, 0]
    assert sum(s["total"] for s in serie) == 612
    assert sum(s["com_pendencias"] for s in serie) == 94


def test_mapbiomas_validados_agregado_indisponivel_sem_imovel_fato(con_exec) -> None:
    """Banco de teste sem ``imovel_fato``: KPI não pode fingir zero."""
    r = consultar(con_exec, Filtro(**_RECORTE_94))
    assert r["imoveis_com_alerta_mapbiomas"] is None
    assert r["total_alertas_mapbiomas_validados"] is None


def test_mapbiomas_validados_agregado_indisponivel_tabela_vazia(con_exec) -> None:
    con_exec.execute(
        """
        CREATE TABLE IF NOT EXISTS imovel_fato (
          cod_imovel VARCHAR, tipo_fato VARCHAR, valor VARCHAR,
          unidade VARCHAR, fonte VARCHAR, data_fonte VARCHAR,
          snapshot_ids VARCHAR, regra VARCHAR,
          PRIMARY KEY (cod_imovel, tipo_fato, regra)
        )
        """
    )
    try:
        r = consultar(con_exec, Filtro(**_RECORTE_94))
        assert r["imoveis_com_alerta_mapbiomas"] is None
        assert r["total_alertas_mapbiomas_validados"] is None
    finally:
        con_exec.execute("DROP TABLE IF EXISTS imovel_fato")


def test_mapbiomas_validados_agregado_no_mesmo_recorte(con_exec) -> None:
    con_exec.execute(
        """
        CREATE TABLE IF NOT EXISTS imovel_fato (
          cod_imovel VARCHAR, tipo_fato VARCHAR, valor VARCHAR,
          unidade VARCHAR, fonte VARCHAR, data_fonte VARCHAR,
          snapshot_ids VARCHAR, regra VARCHAR,
          PRIMARY KEY (cod_imovel, tipo_fato, regra)
        )
        """
    )
    amostra = consultar(con_exec, Filtro(limite=3, **_RECORTE_94))
    cod_a, cod_b = (linha["cod_imovel"] for linha in amostra["linhas"][:2])
    cod_fora = BAFA
    inserts = [
        (cod_a, "alertas_mapbiomas_validados", "3", "alerta", "mb", "01/12/2026", "[]", "R13"),
        (cod_b, "alertas_mapbiomas_validados", "1", "alerta", "mb", "01/12/2026", "[]", "R13"),
        (
            cod_b,
            "alertas_mapbiomas_validados",
            "não informado",
            None,
            "mb",
            "01/12/2026",
            "[]",
            "R13-area",
        ),
        (cod_fora, "alertas_mapbiomas_validados", "9", "alerta", "mb", "01/12/2026", "[]", "R13"),
    ]
    try:
        for row in inserts:
            con_exec.execute(
                "INSERT OR REPLACE INTO imovel_fato VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                list(row),
            )
        r = consultar(con_exec, Filtro(**_RECORTE_94))
        assert r["imoveis_com_alerta_mapbiomas"] == 2
        assert r["total_alertas_mapbiomas_validados"] == 4
        assert r["n_resultados"] == 94
    finally:
        con_exec.execute("DELETE FROM imovel_fato")
        con_exec.execute("DROP TABLE IF EXISTS imovel_fato")
