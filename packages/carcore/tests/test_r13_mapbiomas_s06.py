"""S06 Fase 2: R13 como funções puras sobre o snapshot congelado."""

from __future__ import annotations

from pathlib import Path

import duckdb
import pytest

from carcore.fatos import r13_mapbiomas as r13
from carcore.ingest.pipeline import carregar_mapbiomas

ROOT = Path(__file__).resolve().parents[3]
SNAP = ROOT / "data" / "snapshots" / "2026-12-02"
BAFA = "MT-5107925-BAFA0A74CB244561BFB0B4C47E16E873"
CB = "MT-5107925-15CB2D5A861C4808B62546AE61626BDA"
SEM_ALERTA = "MT-5107925-B42AC82FA038429784D951181704FC1A"
DF = "DF-5300108-46133B985A88430BBA4A31DAF019F83E"
# Código real que cruza um alerta do snapshot, de outro município (5108501).
OUTRO_MUN = "MT-5108501-73F9169A5E424D8CBA287E4E3868A788"

TEXTO_R13 = (
    'Só `statusName = "published"`. Na ficha, lista por alerta '
    "(`alertCode`, `detectedAt`, `publishedAt`, `alertAreaInCar`, `sources`); "
    "a frase do produtor diz a **quantidade**, sem somar áreas. "
    "**Nunca somar nem deduplicar contra PRODES/DETER** (R12). "
    "Em totais, cada `alertCode` conta uma vez sobre a união dos imóveis. "
    "Data de corte (R7) sobre `detectedAt`. "
    "Se a área do imóvel no Alerta diferir mais de 1% da área do WFS, "
    "mostrar o indício de outra versão do CAR. "
    'Sem alerta: "nenhum alerta validado do MapBiomas Alerta para este CAR '
    'até dd/mm/aaaa" (nunca "sem desmatamento"). '
    'Código ausente: "não encontrado no MapBiomas Alerta". '
    "Should na sprint-02, com fallback na Fatia B da sprint-05"
)


@pytest.fixture(scope="module")
def con_r13():
    con = duckdb.connect(":memory:")
    carregar_mapbiomas(con, SNAP)
    con.execute(
        "CREATE TABLE imovel (cod_imovel VARCHAR, cod_municipio_ibge VARCHAR)"
    )
    # Município do WFS (nunca o prefixo): Sorriso para os de MT de referência
    # e o DF; OUTRO_MUN fica com o município real 5108501, fora da cobertura.
    for cod, mun in [
        (BAFA, "5107925"),
        (CB, "5107925"),
        (SEM_ALERTA, "5107925"),
        (DF, "5300108"),
        (OUTRO_MUN, "5108501"),
    ]:
        con.execute("INSERT INTO imovel VALUES (?, ?)", [cod, mun])
    yield con
    con.close()


def test_r13_documento_literal() -> None:
    texto = (ROOT / "docs" / "regra-r13.md").read_text(encoding="utf-8")
    assert TEXTO_R13 in " ".join(texto.split()).replace("  ", " ") or TEXTO_R13 in texto


def test_r13_clausula_area_maior_1pct_e_s07() -> None:
    """Item 7: cláusula de área >1% registada como não implementada (S07)."""
    regra = (ROOT / "docs" / "regra-r13.md").read_text(encoding="utf-8")
    s06 = (ROOT / "docs" / "terralens-s06.md").read_text(encoding="utf-8")
    assert "ainda não está implementada" in regra
    assert "S07" in regra
    assert "ainda não" in s06
    assert "S07" in s06


def test_r13_bafa_9_e_1_desde_corte(con_r13) -> None:
    r = r13.alertas_do_imovel(con_r13, BAFA)
    assert r["estado"] == "com_alertas"
    assert r["quantidade"] == 9
    assert r["quantidade_desde_corte"] == 1
    assert len(r["alertas"]) == 9
    assert r13.contar_alertas_validados(con_r13, BAFA) == 9


def test_r13_15cb_3_e_0(con_r13) -> None:
    r = r13.alertas_do_imovel(con_r13, CB)
    assert r["estado"] == "com_alertas"
    assert r["quantidade"] == 3
    assert r["quantidade_desde_corte"] == 0


def test_r13_sem_alertas_referencia(con_r13) -> None:
    r = r13.alertas_do_imovel(con_r13, SEM_ALERTA)
    assert r["estado"] == "sem_alertas"
    assert "nenhum alerta validado do MapBiomas Alerta" in r["texto"]
    assert "sem desmatamento" not in r["texto"]


def test_r13_df_sem_alertas_consultado(con_r13) -> None:
    r = r13.alertas_do_imovel(con_r13, DF)
    assert r["estado"] == "sem_alertas"


def test_r13_nao_consultado_puro(con_r13) -> None:
    """Imóvel do WFS de município fora da cobertura, sem alerta: nunca sem_alertas."""
    con = duckdb.connect(":memory:")
    try:
        carregar_mapbiomas(con, SNAP)
        con.execute(
            "CREATE TABLE imovel (cod_imovel VARCHAR, cod_municipio_ibge VARCHAR)"
        )
        # SEM_ALERTA é referência (coberto); removendo a cobertura de
        # referência não é possível aqui, por isso usa-se o mesmo código
        # com município do WFS fora e apaga-se a linha de referência numa
        # cópia lógica: consulta-se um código real cruzado sem referência.
        cod = OUTRO_MUN
        # Retira os alertas deste código para isolar o ramo de cobertura.
        con.execute(
            "DELETE FROM alerta_mapbiomas_imovel WHERE cod_imovel = ?", [cod]
        )
        con.execute("INSERT INTO imovel VALUES (?, ?)", [cod, "5108501"])
        r = r13.alertas_do_imovel(con, cod)
        assert r["estado"] == "nao_consultado"
        assert "nenhum alerta" not in r.get("texto", "")
    finally:
        con.close()
