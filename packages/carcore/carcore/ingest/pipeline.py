"""Ingestão: snapshot → DuckDB + GeoParquet."""

from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any

import duckdb

from carcore.codigo import CAR_RE
from carcore.db import assert_duckdb_version, connect
from carcore.fatos.agregados_painel_municipio import calcular_agregados_painel
from carcore.fatos.imovel_fato import materializar_imovel_fato
from carcore.fatos.r3_equivalencia import _calcular_um, materializar_r3
from carcore.fatos.r7_corte import DATA_CORTE_DETER_PADRAO
from carcore.fatos.r13_mapbiomas import (
    materializar_fato_indicio_outra_versao,
    materializar_fato_t12,
)
from carcore.fontes import dadosgov_sobreposicao, dadosgov_temas, ibama, inpe, wfs_sicar
from carcore.fontes.dadosgov_temas import deduplicar_temas, normalizar_linha_temas
from carcore.ingest.preview_html import escrever_previews

SCHEMA_SQL = Path(__file__).with_name("schema.sql")


def carregar_imoveis_municipio(
    snap_dir: Path, cod_municipio_ibge: str
) -> list[dict[str, Any]]:
    return wfs_sicar.imoveis_por_municipio(snap_dir, str(cod_municipio_ibge))


def _to_float(valor: Any) -> float | None:
    if valor is None or valor == "":
        return None
    try:
        return float(str(valor).replace(",", "."))
    except ValueError:
        return None


def _carregar_schema(con: Any) -> None:
    sql = SCHEMA_SQL.read_text(encoding="utf-8")
    con.execute(sql)


def _registrar_manifest(con: Any, snap_dir: Path, snapshot_id: str) -> None:
    manifest_path = snap_dir / "manifest.json"
    if not manifest_path.is_file():
        return
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    hora = manifest.get("coletado_hora") or "hora não registrada"
    for arq in manifest.get("arquivos") or []:
        fid = f"{snapshot_id}:{arq['caminho']}"
        con.execute(
            """
            INSERT OR REPLACE INTO fonte_snapshot
            (id, fonte, url, baixado_em, sha256, bytes, linhas, http_status, parametros,
             licenca, etag, last_modified, data_referencia_publicador, modo,
             versao_pipeline, tamanho_bytes, snapshot_id)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                fid,
                arq.get("fonte") or arq["caminho"],
                arq.get("url"),
                manifest.get("coletado_em"),
                arq.get("sha256"),
                arq.get("tamanho_bytes"),
                arq.get("linhas"),
                None,
                json.dumps(
                    {
                        "srid_suposto": arq.get("srid_suposto"),
                        "coletado_hora": hora,
                    },
                    ensure_ascii=False,
                ),
                arq.get("licenca"),
                None,
                None,
                manifest.get("coletado_em"),
                "snapshot",
                None,
                arq.get("tamanho_bytes"),
                snapshot_id,
            ],
        )


_DDL_MAPBIOMAS = """
CREATE TABLE IF NOT EXISTS fonte_snapshot (
  id VARCHAR PRIMARY KEY, fonte VARCHAR NOT NULL, url VARCHAR,
  baixado_em TIMESTAMP, sha256 VARCHAR, bytes BIGINT, linhas BIGINT,
  http_status INTEGER, parametros VARCHAR, licenca VARCHAR, etag VARCHAR,
  last_modified VARCHAR, data_referencia_publicador VARCHAR,
  modo VARCHAR NOT NULL, versao_pipeline VARCHAR, tamanho_bytes BIGINT,
  snapshot_id VARCHAR NOT NULL
);
CREATE TABLE IF NOT EXISTS alerta_mapbiomas (
  alert_code BIGINT PRIMARY KEY, detected_at DATE, published_at DATE,
  status_at DATE, area_ha DOUBLE, sources VARCHAR, status_name VARCHAR,
  deforestation_classes VARCHAR, republished BOOLEAN, datum VARCHAR,
  snapshot_id VARCHAR NOT NULL
);
CREATE TABLE IF NOT EXISTS alerta_mapbiomas_imovel (
  cod_imovel VARCHAR NOT NULL, alert_code BIGINT NOT NULL,
  alert_area_in_car_ha DOUBLE, snapshot_id VARCHAR NOT NULL,
  PRIMARY KEY (cod_imovel, alert_code)
);
CREATE TABLE IF NOT EXISTS alerta_mapbiomas_municipio (
  alert_code BIGINT NOT NULL, cod_municipio_ibge VARCHAR NOT NULL,
  snapshot_id VARCHAR NOT NULL,
  PRIMARY KEY (snapshot_id, cod_municipio_ibge, alert_code)
);
CREATE TABLE IF NOT EXISTS mapbiomas_cobertura (
  cod_municipio_ibge VARCHAR, territory_id BIGINT, cod_imovel VARCHAR,
  resposta_api VARCHAR, snapshot_id VARCHAR NOT NULL, data_acesso VARCHAR
);
CREATE TABLE IF NOT EXISTS mapbiomas_imovel (
  cod_imovel VARCHAR PRIMARY KEY, area_ha DOUBLE, snapshot_id VARCHAR NOT NULL
);
"""


def _ler_json_utf8(path: Path) -> Any:
    return json.loads(path.read_bytes().decode("utf-8"))


def carregar_mapbiomas(con: Any, snap_dir: Path) -> dict[str, int]:
    """Carrega o snapshot MapBiomas Alerta (R13) sem ``spatial`` e sem rede.

    Lê só os JSON do snapshot congelado (UTF-8, bytes crus). Guarda alertas
    ``published`` uma vez por ``alert_code`` (união do ficheiro do município
    com o dos imóveis de referência), os pares imóvel-alerta de
    ``crossedRuralProperties`` sem duplicar e a cobertura real. A geometria
    (``geometryWkt``) nunca é carregada.
    """
    snap_dir = Path(snap_dir)
    snapshot_id = snap_dir.name
    manifest = _ler_json_utf8(snap_dir / "manifest.json")
    cod_municipio_recorte = str(
        (manifest.get("municipio") or {}).get("cod_municipio_ibge")
    )
    con.execute(_DDL_MAPBIOMAS)
    _registrar_manifest(con, snap_dir, snapshot_id)
    municipio_files = sorted(snap_dir.glob("mapbiomas_alerta_municipio_*.json"))
    referencia_files = sorted(snap_dir.glob("mapbiomas_alerta_imoveis_referencia.json"))
    if not municipio_files:
        raise FileNotFoundError(f"JSON do município MapBiomas ausente em {snap_dir}")
    descartados = 0
    alertas_municipio = 0
    alertas_desde_corte_municipio = 0
    codigos_municipio: set[int] = set()
    corte_iso = DATA_CORTE_DETER_PADRAO.isoformat()

    def _gravar(alerta: dict[str, Any], *, do_municipio: bool = False) -> bool:
        nonlocal descartados
        if alerta.get("statusName") != "published":
            return False
        codigo_alerta = int(alerta["alertCode"])
        if do_municipio:
            # Origem fechada: «está no ficheiro do município», gravada
            # com o recorte (município e snapshot) a que pertence.
            con.execute(
                "INSERT OR IGNORE INTO alerta_mapbiomas_municipio "
                "(alert_code, cod_municipio_ibge, snapshot_id) VALUES (?, ?, ?)",
                [codigo_alerta, cod_municipio_recorte, snapshot_id],
            )
        con.execute(
            "INSERT OR REPLACE INTO alerta_mapbiomas (alert_code, detected_at, published_at, status_at, area_ha, sources, status_name, deforestation_classes, republished, datum, snapshot_id) VALUES "
            "(?, CAST(? AS DATE), CAST(? AS DATE), CAST(? AS DATE), ?, ?, ?, ?, ?, ?, ?)",
            [
                codigo_alerta,
                alerta.get("detectedAt"),
                alerta.get("publishedAt"),
                alerta.get("statusAt"),
                alerta.get("areaHa"),
                json.dumps(alerta.get("sources") or [], ensure_ascii=False),
                alerta.get("statusName"),
                json.dumps(alerta.get("deforestationClasses") or [], ensure_ascii=False),
                alerta.get("republished"),
                alerta.get("datum"),
                snapshot_id,
            ],
        )
        for cruz in alerta.get("crossedRuralProperties") or []:
            cod = cruz.get("code")
            if not isinstance(cod, str) or not CAR_RE.fullmatch(cod):
                descartados += 1
                continue
            con.execute(
                "INSERT OR REPLACE INTO alerta_mapbiomas_imovel (cod_imovel, alert_code, alert_area_in_car_ha, snapshot_id) VALUES (?, ?, ?, ?)",
                [cod, codigo_alerta, cruz.get("alertAreaInCar"), snapshot_id],
            )
        return True

    for path in municipio_files:
        for alerta in _ler_json_utf8(path):
            if _gravar(alerta, do_municipio=True):
                alertas_municipio += 1
                codigo = int(alerta["alertCode"])
                if codigo not in codigos_municipio:
                    codigos_municipio.add(codigo)
                    if str(alerta.get("detectedAt") or "")[:10] >= corte_iso:
                        alertas_desde_corte_municipio += 1
    for path in referencia_files:
        for imovel_ref in _ler_json_utf8(path):
            cod_prop = imovel_ref.get("propertyCode")
            if isinstance(cod_prop, str) and CAR_RE.fullmatch(cod_prop):
                area_prop = imovel_ref.get("areaHa")
                if area_prop is not None:
                    con.execute(
                        "INSERT OR REPLACE INTO mapbiomas_imovel "
                        "(cod_imovel, area_ha, snapshot_id) VALUES (?, ?, ?)",
                        [cod_prop, float(area_prop), snapshot_id],
                    )
            for alerta in imovel_ref.get("alerts") or []:
                _gravar(alerta)

    con.execute("DELETE FROM mapbiomas_cobertura WHERE snapshot_id = ?", [snapshot_id])
    municipio = manifest.get("municipio") or {}
    territorio = manifest.get("territorio_confirmacao") or {}
    territory_id = territorio.get("code")
    if territory_id is None and manifest.get("territoryIds"):
        territory_id = manifest["territoryIds"][0]
    data_acesso = manifest.get("data_acesso") or manifest.get("coletado_em")
    con.execute(
        "INSERT INTO mapbiomas_cobertura (cod_municipio_ibge, territory_id, cod_imovel, resposta_api, snapshot_id, data_acesso) VALUES (?, ?, ?, ?, ?, ?)",
        [str(municipio.get("cod_municipio_ibge")), territory_id, None, None, snapshot_id, data_acesso],
    )
    n_ref = 0
    for item in manifest.get("resultados_por_codigo") or []:
        con.execute(
            "INSERT INTO mapbiomas_cobertura (cod_municipio_ibge, territory_id, cod_imovel, resposta_api, snapshot_id, data_acesso) VALUES (?, ?, ?, ?, ?, ?)",
            [None, None, item.get("codigo"), item.get("resposta_api"), snapshot_id, data_acesso],
        )
        n_ref += 1
    total = con.execute(
        "SELECT count(*) FROM alerta_mapbiomas WHERE snapshot_id = ?", [snapshot_id]
    ).fetchone()[0]
    # O 10 desde o corte é da FONTE DO MUNICÍPIO (contado acima, alerta a
    # alerta do ficheiro do município), nunca um COUNT sobre a tabela da
    # união: a união inclui alertas que só existem no ficheiro de
    # referência e mudaria o número se as datas deles mudassem.
    desde = alertas_desde_corte_municipio
    pares = con.execute(
        "SELECT count(*) FROM alerta_mapbiomas_imovel WHERE snapshot_id = ?", [snapshot_id]
    ).fetchone()[0]
    return {
        "alertas": int(total),
        "alertas_municipio": int(alertas_municipio),
        "alertas_desde_corte": int(desde),
        "pares_imovel_alerta": int(pares),
        "codigos_descartados": int(descartados),
        "cobertura_imoveis_referencia": int(n_ref),
    }


def _inserir_app_recompor(con: Any, snap_dir: Path, snapshot_id: str) -> int:
    """R9: carrega ``wfs/app_recompor_por_imovel.csv`` (sem geometria)."""
    path = snap_dir / "wfs" / "app_recompor_por_imovel.csv"
    if not path.is_file():
        return 0
    con.execute(
        "CREATE TABLE IF NOT EXISTS app_recompor "
        "(cod_imovel VARCHAR PRIMARY KEY, area_ha DOUBLE, feicoes DOUBLE, "
        "snapshot_id VARCHAR NOT NULL)"
    )
    n = 0
    with path.open(encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            cod = (row.get("cod") or "").strip()
            if not cod:
                continue
            con.execute(
                "INSERT OR REPLACE INTO app_recompor VALUES (?, ?, ?, ?)",
                [cod, _to_float(row.get("a")), _to_float(row.get("n")), snapshot_id],
            )
            n += 1
    return n


def _inserir_imoveis(
    con: Any,
    snap_dir: Path,
    snapshot_id: str,
    cod_municipio_ibge: str,
) -> int:
    """Carga em lote via ST_Read (GeoJSON) + ST_MakeValid; SRID 4674 no manifest."""
    geojson = (snap_dir / "sorriso_imoveis.geojson").as_posix()
    con.execute(
        """
        CREATE TEMP TABLE _imovel_raw AS
        SELECT
          cod_imovel,
          uf,
          CAST(cod_municipio_ibge AS VARCHAR) AS cod_municipio_ibge,
          status_imovel,
          condicao,
          area AS area_ha,
          m_fiscal,
          tipo_imovel,
          TRY_CAST(dat_criacao AS TIMESTAMPTZ) AS dat_criacao,
          TRY_CAST(data_atualizacao AS TIMESTAMPTZ) AS data_atualizacao,
          geom,
          ST_IsValid(geom) AS geom_ok
        FROM ST_Read(?)
        WHERE CAST(cod_municipio_ibge AS VARCHAR) = ?
        """,
        [geojson, str(cod_municipio_ibge)],
    )
    make_valid = con.execute(
        "SELECT count(*) FROM _imovel_raw WHERE geom_ok IS FALSE"
    ).fetchone()[0]
    con.execute(
        """
        INSERT OR REPLACE INTO imovel
        SELECT
          cod_imovel,
          uf,
          cod_municipio_ibge,
          status_imovel,
          condicao,
          area_ha,
          m_fiscal,
          tipo_imovel,
          dat_criacao,
          data_atualizacao,
          CASE
            WHEN geom IS NULL THEN NULL
            WHEN geom_ok THEN geom
            ELSE ST_MakeValid(geom)
          END,
          ?
        FROM _imovel_raw
        """,
        [snapshot_id],
    )
    con.execute(
        "INSERT OR REPLACE INTO ingest_stats VALUES ('geoms_make_valid', ?)",
        [int(make_valid)],
    )
    return int(make_valid)


def _inserir_temas(con: Any, snap_dir: Path, snapshot_id: str) -> int:
    from carcore.snapshot_arquivos import resolver_arquivo

    arq = resolver_arquivo(
        snap_dir, sufixo="_temas.csv", padroes_fallback=("sorriso_temas.csv",)
    )
    bruto = dadosgov_temas.ler_temas_bruto(snap_dir, arquivo=arq)
    dedup = deduplicar_temas(bruto)
    for row in dedup:
        n = normalizar_linha_temas(row, snapshot_id)
        con.execute(
            """
            INSERT OR REPLACE INTO imovel_temas VALUES (
              ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?
            )
            """,
            [
                n["registro_car"],
                n["situacao_cadastro"],
                n["condicao_cadastro"],
                n["condicao_cadastro_normalizada"],
                n["data_inscricao"],
                n["data_alteracao_condicao"],
                n["data_ultima_retificacao"],
                _to_float(n["modulos_fiscais"]),
                n["tipo_imovel_rural"],
                n["solicitacao_adesao_pra"],
                _to_float(n["area_do_imovel"]),
                _to_float(n["area_liquida"]),
                _to_float(n["area_remanescente_vegetacao_nativa"]),
                _to_float(n["area_reserva_legal_proposta"]),
                _to_float(n["area_reserva_legal_averbada"]),
                _to_float(n["area_reserva_legal_aprovada_nao_averbada"]),
                _to_float(n["area_preservacao_permanente"]),
                _to_float(n["area_uso_restrito"]),
                _to_float(n["area_rural_consolidada"]),
                _to_float(n["area_servidao_administrativa"]),
                _to_float(n["area_pousio"]),
                _to_float(n["lat"]),
                _to_float(n["lon"]),
                snapshot_id,
            ],
        )
    return len(dedup)


def _inserir_embargos(con: Any, snap_dir: Path, snapshot_id: str) -> int:
    from carcore.snapshot_arquivos import resolver_arquivo

    arq = resolver_arquivo(
        snap_dir,
        sufixo="_lista_permitida.json",
        padroes_fallback=("ibama_embargos_sorriso_lista_permitida.json",),
    )
    regs = ibama.ler_embargos(snap_dir, arquivo=arq)
    for r in regs:
        con.execute(
            """
            INSERT INTO embargo_ibama VALUES (
              ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, NULL, ?
            )
            """,
            [
                r.get("NUM_TAD"),
                r.get("SER_TAD"),
                r.get("DAT_EMBARGO"),
                r.get("SIT_CANCELADO"),
                r.get("SIT_DESEMBARGO"),
                r.get("DAT_DESEMBARGO"),
                r.get("COD_MUNICIPIO"),
                r.get("UF"),
                _to_float(r.get("QTD_AREA_EMBARGADA")),
                r.get("TIPO_AREA"),
                r.get("GEOM_AREA_EMBARGADA"),
                _to_float(r.get("NUM_LATITUDE_TAD")),
                _to_float(r.get("NUM_LONGITUDE_TAD")),
                "poligono" if r.get("GEOM_AREA_EMBARGADA") else "ponto",
                snapshot_id,
            ],
        )
    return len(regs)


_SOBREP_OBRIGATORIAS = (
    "registro_car",
    "origem",
    "descricao",
    "area_de_conflito",
    "percentual",
    "data_processamento",
)


def _inserir_sobrep(con: Any, snap_dir: Path, snapshot_id: str) -> int:
    from carcore.snapshot_arquivos import resolver_arquivo

    arq = resolver_arquivo(
        snap_dir, sufixo="_sobrep.csv", padroes_fallback=("sorriso_sobrep.csv",)
    )
    rows = dadosgov_sobreposicao.ler_sobreposicao(snap_dir, arquivo=arq)
    if not rows:
        return 0
    faltando = [c for c in _SOBREP_OBRIGATORIAS if c not in rows[0]]
    if faltando:
        raise KeyError(
            f"CSV Sobreposição sem colunas obrigatórias: {faltando}. "
            f"Presentes: {sorted(rows[0].keys())}"
        )
    for i, r in enumerate(rows):
        con.execute(
            """
            INSERT INTO sobreposicao VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                i + 1,
                r["registro_car"],
                r["origem"],
                r["descricao"],
                _to_float(r["area_de_conflito"]),
                _to_float(r["percentual"]),
                r["data_processamento"],
                None,
                snapshot_id,
            ],
        )
    return len(rows)


def _export_geoparquet(con: Any, out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    con.execute(
        f"COPY (SELECT * EXCLUDE (geom), ST_AsWKB(geom) AS geom_wkb FROM imovel) "
        f"TO '{(out_dir / 'imovel.parquet').as_posix()}' (FORMAT PARQUET)"
    )


def _geojson_imovel_path(snap_dir: Path) -> Path:
    """Resolve o GeoJSON de imóveis: prefer ``snapshot.json`` / nomes conhecidos."""
    meta_path = snap_dir / "snapshot.json"
    if meta_path.is_file():
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        for rel in meta.get("arquivos") or []:
            if str(rel).endswith("_imoveis.geojson") or str(rel) == "imoveis.geojson":
                cand = snap_dir / rel
                if cand.is_file():
                    return cand
    for nome in ("sorriso_imoveis.geojson", "imoveis.geojson"):
        cand = snap_dir / nome
        if cand.is_file():
            return cand
    raise FileNotFoundError(f"GeoJSON de imóveis ausente em {snap_dir}")


def _inserir_geojson_imoveis(
    con: Any,
    geojson: Path,
    snapshot_id: str,
    *,
    filtrar_municipio: str | None = None,
) -> int:
    """Insere feições de um GeoJSON na tabela ``imovel``."""
    path = geojson.as_posix()
    if filtrar_municipio:
        con.execute(
            """
            CREATE OR REPLACE TEMP TABLE _imovel_raw AS
            SELECT
              cod_imovel,
              uf,
              CAST(cod_municipio_ibge AS VARCHAR) AS cod_municipio_ibge,
              status_imovel,
              condicao,
              area AS area_ha,
              m_fiscal,
              tipo_imovel,
              TRY_CAST(dat_criacao AS TIMESTAMPTZ) AS dat_criacao,
              TRY_CAST(data_atualizacao AS TIMESTAMPTZ) AS data_atualizacao,
              geom,
              ST_IsValid(geom) AS geom_ok
            FROM ST_Read(?)
            WHERE CAST(cod_municipio_ibge AS VARCHAR) = ?
            """,
            [path, str(filtrar_municipio)],
        )
    else:
        con.execute(
            """
            CREATE OR REPLACE TEMP TABLE _imovel_raw AS
            SELECT
              cod_imovel,
              uf,
              CAST(cod_municipio_ibge AS VARCHAR) AS cod_municipio_ibge,
              status_imovel,
              condicao,
              area AS area_ha,
              m_fiscal,
              tipo_imovel,
              TRY_CAST(dat_criacao AS TIMESTAMPTZ) AS dat_criacao,
              TRY_CAST(data_atualizacao AS TIMESTAMPTZ) AS data_atualizacao,
              geom,
              ST_IsValid(geom) AS geom_ok
            FROM ST_Read(?)
            """,
            [path],
        )
    make_valid = con.execute(
        "SELECT count(*) FROM _imovel_raw WHERE geom_ok IS FALSE"
    ).fetchone()[0]
    con.execute(
        """
        INSERT OR REPLACE INTO imovel
        SELECT
          cod_imovel,
          uf,
          cod_municipio_ibge,
          status_imovel,
          condicao,
          area_ha,
          m_fiscal,
          tipo_imovel,
          dat_criacao,
          data_atualizacao,
          CASE
            WHEN geom IS NULL THEN NULL
            WHEN geom_ok THEN geom
            ELSE ST_MakeValid(geom)
          END,
          ?
        FROM _imovel_raw
        """,
        [snapshot_id],
    )
    return int(make_valid)


def _inserir_imoveis(
    con: Any,
    snap_dir: Path,
    snapshot_id: str,
    cod_municipio_ibge: str,
) -> int:
    """Carga em lote via ST_Read (GeoJSON) + ST_MakeValid; SRID 4674 no manifest."""
    geojson = _geojson_imovel_path(snap_dir)
    make_valid = _inserir_geojson_imoveis(
        con, geojson, snapshot_id, filtrar_municipio=str(cod_municipio_ibge)
    )
    con.execute(
        "INSERT OR REPLACE INTO ingest_stats VALUES ('geoms_make_valid', ?)",
        [int(make_valid)],
    )
    return int(make_valid)


def _inserir_campo(con: Any, campo_snap_dir: Path) -> tuple[int, int, int]:
    """Carrega ``campo/imovel.geojson``, ``vizinhos.geojson`` e áreas protegidas.

    O ``snapshot_id`` das linhas é o nome da pasta do snapshot de campo.
    """
    campo_snap_dir = Path(campo_snap_dir)
    snapshot_id = campo_snap_dir.name
    campo_dir = campo_snap_dir / "campo"
    if not campo_dir.is_dir():
        raise FileNotFoundError(f"Pasta campo/ ausente em {campo_snap_dir}")

    imovel_path = campo_dir / "imovel.geojson"
    viz_path = campo_dir / "vizinhos.geojson"
    if not imovel_path.is_file():
        raise FileNotFoundError(imovel_path)

    n_make = _inserir_geojson_imoveis(con, imovel_path, snapshot_id)
    n_imovel = len(
        json.loads(imovel_path.read_text(encoding="utf-8")).get("features") or []
    )
    n_viz = 0
    if viz_path.is_file():
        # Vizinhos podem ter props extras (distancia_m…); ST_Read lê as colunas pedidas.
        n_make += _inserir_geojson_imoveis(con, viz_path, snapshot_id)
        n_viz = len(
            json.loads(viz_path.read_text(encoding="utf-8")).get("features") or []
        )

    n_ap = 0
    ap_path = campo_dir / "areas_protegidas.geojson"
    if ap_path.is_file():
        # Insere via Python para gravar camada / categoria_manejo_sigla.
        fc = json.loads(ap_path.read_text(encoding="utf-8"))
        for i, feat in enumerate(fc.get("features") or []):
            props = feat.get("properties") or {}
            geom = feat.get("geometry")
            if not geom:
                continue
            fid = f"{snapshot_id}:ap:{i}"
            con.execute(
                """
                INSERT OR REPLACE INTO area_protegida
                (id, camada, categoria_manejo_sigla, geom, snapshot_id)
                VALUES (?, ?, ?, ST_GeomFromGeoJSON(?), ?)
                """,
                [
                    fid,
                    props.get("camada"),
                    props.get("categoria_manejo_sigla"),
                    json.dumps(geom),
                    snapshot_id,
                ],
            )
            n_ap += 1

    con.execute(
        "INSERT OR REPLACE INTO ingest_stats VALUES ('campo_imovel', ?)",
        [n_imovel],
    )
    con.execute(
        "INSERT OR REPLACE INTO ingest_stats VALUES ('campo_vizinhos', ?)",
        [n_viz],
    )
    con.execute(
        "INSERT OR REPLACE INTO ingest_stats VALUES ('campo_areas_protegidas', ?)",
        [n_ap],
    )
    # Campo só tem WFS (sem CSV Temas): materializa R3 mínima.
    # Sem isto a ficha 500 «imovel_r3 does not exist» / R3 não materializada.
    _materializar_r3_campo(con, snapshot_id)
    _ = n_make
    return n_imovel, n_viz, n_ap


def _materializar_r3_campo(con: Any, snapshot_id: str) -> int:
    """Insere imovel_r3 (sem_dados_temas) para imóveis do snapshot de campo.

    Mutação: pular este INSERT → ficha do CAR de campo responde 500.
    """
    rows = con.execute(
        """
        SELECT cod_imovel, status_imovel, condicao, data_atualizacao
        FROM imovel WHERE snapshot_id = ?
        """,
        [snapshot_id],
    ).fetchall()
    snap_json = json.dumps([snapshot_id], ensure_ascii=False)
    n = 0
    for cod, status, condicao, data_wfs in rows:
        wfs = {
            "cod_imovel": cod,
            "status_imovel": status,
            "condicao": condicao,
            "data_atualizacao": (
                data_wfs.isoformat() if hasattr(data_wfs, "isoformat") else data_wfs
            ),
        }
        r = _calcular_um(wfs, None, set())
        r["regra"] = "R3"
        r["snapshot_ids"] = snap_json
        r["snapshot_id"] = snapshot_id
        con.execute(
            """
            INSERT OR REPLACE INTO imovel_r3 VALUES (
              ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?
            )
            """,
            [
                r["cod_imovel"],
                r["divergencia_fontes"],
                r["sem_dados_temas"],
                r.get("status"),
                r.get("rotulo_wfs"),
                r.get("rotulo_temas"),
                r.get("rotulo_temas_normalizado"),
                r.get("rotulo_escolhido"),
                r.get("fonte_frase"),
                r.get("empate_datas"),
                r.get("data_wfs"),
                r.get("data_temas"),
                r["regra"],
                r["snapshot_ids"],
                r["snapshot_id"],
            ],
        )
        n += 1
    return n


def ingerir_snapshot(
    snap_dir: Path,
    saida: Path | None = None,
    *,
    cod_municipio_ibge: str = "5107925",
    campo_dir: Path | None = None,
    mapbiomas_dir: Path | None = None,
    stats_out: dict[str, int] | None = None,
) -> Path:
    """Normaliza, valida referência básica e grava .duckdb + GeoParquet.

    ``campo_dir`` (opcional): pasta do snapshot de campo; carrega ``campo/`` com
    o ``snapshot_id`` da pasta de campo (Sorriso / API SNAPSHOT_ID permanece).

    ``stats_out`` (opcional): preenchido com contagens reais
    (``imoveis``, ``campo_imovel``, ``campo_vizinhos``, ``campo_areas_protegidas``).
    """
    assert_duckdb_version()
    snap_dir = Path(snap_dir)
    snapshot_id = snap_dir.name
    # Município do snapshot.json quando existir.
    meta_path = snap_dir / "snapshot.json"
    if meta_path.is_file():
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        mun = (meta.get("municipio") or {}).get("cod_municipio_ibge")
        if mun:
            cod_municipio_ibge = str(mun)
    out = Path(saida) if saida else snap_dir.parent.parent / "duckdb"
    out.mkdir(parents=True, exist_ok=True)
    db_path = out / f"carcore-{snapshot_id}.duckdb"
    if db_path.exists():
        db_path.unlink()

    con = connect(db_path)
    _carregar_schema(con)
    _registrar_manifest(con, snap_dir, snapshot_id)

    _inserir_imoveis(con, snap_dir, snapshot_id, cod_municipio_ibge)
    n_imoveis = con.execute("SELECT count(*) FROM imovel").fetchone()[0]
    n_temas = _inserir_temas(con, snap_dir, snapshot_id)
    _inserir_embargos(con, snap_dir, snapshot_id)
    _inserir_sobrep(con, snap_dir, snapshot_id)
    _inserir_app_recompor(con, snap_dir, snapshot_id)
    mapbiomas_stats: dict[str, int] = {}
    if mapbiomas_dir is not None:
        mapbiomas_stats = carregar_mapbiomas(con, Path(mapbiomas_dir))

    # INPE: registra contagem de feições no snapshot (geoms na sprint-02 fatos)
    for nome, produto in (
        ("tb_yearly_deforestation.geojson", "PRODES_AMZ"),
        ("tb_prodes-cerrado-nb.geojson", "PRODES_CERRADO"),
        ("tb_deter_amz.geojson", "DETER_AMZ"),
        ("tb_deter-cerrado-nb.geojson", "DETER_CERRADO"),
    ):
        feats = inpe.features(snap_dir, nome)
        con.execute(
            "INSERT OR REPLACE INTO ingest_stats VALUES (?, ?)",
            [f"features_{produto}", len(feats)],
        )

    con.execute(
        "INSERT OR REPLACE INTO ingest_stats VALUES ('imoveis', ?)",
        [int(n_imoveis)],
    )
    con.execute(
        "INSERT OR REPLACE INTO ingest_stats VALUES ('imovel_temas', ?)",
        [n_temas],
    )

    for r in materializar_r3(
        snap_dir,
        cod_municipio_ibge=cod_municipio_ibge,
        snapshot_id=snapshot_id,
    ):
        con.execute(
            """
            INSERT OR REPLACE INTO imovel_r3 VALUES (
              ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?
            )
            """,
            [
                r["cod_imovel"],
                r["divergencia_fontes"],
                r["sem_dados_temas"],
                r.get("status"),
                r.get("rotulo_wfs"),
                r.get("rotulo_temas"),
                r.get("rotulo_temas_normalizado"),
                r.get("rotulo_escolhido"),
                r.get("fonte_frase"),
                r.get("empate_datas"),
                r.get("data_wfs"),
                r.get("data_temas"),
                r["regra"],
                r["snapshot_ids"],
                r["snapshot_id"],
            ],
        )

    # Fatos R5–R11 por imóvel (município inteiro); R13/T-12 só no lote da triagem.
    codigos_municipio = [
        str(r[0])
        for r in con.execute(
            "SELECT cod_imovel FROM imovel WHERE cod_municipio_ibge = ?",
            [cod_municipio_ibge],
        ).fetchall()
    ]
    triagem_csv = snap_dir / "triagem-publica.csv"
    codigos_triagem: list[str] = []
    if triagem_csv.is_file():
        with triagem_csv.open(encoding="utf-8-sig", newline="") as f:
            codigos_triagem = [
                row["registro_car"]
                for row in csv.DictReader(f, delimiter=";")
            ]

    lote_fatos = 120
    for inicio in range(0, len(codigos_municipio), lote_fatos):
        pedaco = codigos_municipio[inicio : inicio + lote_fatos]
        for fato in materializar_imovel_fato(
            snap_dir,
            pedaco,
            snapshot_id=snapshot_id,
            cod_municipio_ibge=cod_municipio_ibge,
        ):
            con.execute(
                """
                INSERT OR REPLACE INTO imovel_fato
                (cod_imovel, tipo_fato, valor, unidade, fonte, data_fonte,
                 snapshot_ids, regra)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    fato["cod_imovel"],
                    fato["tipo_fato"],
                    fato["valor"],
                    fato.get("unidade"),
                    fato.get("fonte"),
                    fato.get("data_fonte"),
                    fato["snapshot_ids"],
                    fato["regra"],
                ],
            )
    if mapbiomas_dir is not None:
        mb_snap = Path(mapbiomas_dir).name
        for cod in codigos_triagem:
            fato_r13 = materializar_fato_t12(
                con,
                cod,
                snapshot_id=snapshot_id,
                mapbiomas_snapshot_id=mb_snap,
            )
            fatos_r13 = [fato_r13] if fato_r13 is not None else []
            fato_indicio = materializar_fato_indicio_outra_versao(
                con,
                cod,
                snapshot_id=snapshot_id,
                mapbiomas_snapshot_id=mb_snap,
            )
            if fato_indicio is not None:
                fatos_r13.append(fato_indicio)
            for fato_mb in fatos_r13:
                con.execute(
                    """
                    INSERT OR REPLACE INTO imovel_fato
                    (cod_imovel, tipo_fato, valor, unidade, fonte, data_fonte,
                     snapshot_ids, regra)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    [
                        fato_mb["cod_imovel"],
                        fato_mb["tipo_fato"],
                        fato_mb["valor"],
                        fato_mb.get("unidade"),
                        fato_mb.get("fonte"),
                        fato_mb.get("data_fonte"),
                        fato_mb["snapshot_ids"],
                        fato_mb["regra"],
                    ],
                )
    if codigos_municipio:
        con.execute(
            "INSERT OR REPLACE INTO ingest_stats VALUES ('imovel_fato', ?)",
            [len(codigos_municipio)],
        )
        agregados = calcular_agregados_painel(
            snap_dir, cod_municipio_ibge=cod_municipio_ibge
        )
        con.execute(
            """
            INSERT OR REPLACE INTO municipio_painel_agregado
            (cod_municipio_ibge, snapshot_id, payload)
            VALUES (?, ?, ?)
            """,
            [
                cod_municipio_ibge,
                snapshot_id,
                json.dumps(agregados, ensure_ascii=False),
            ],
        )

    n_c_im, n_c_viz, n_c_ap = 0, 0, 0
    if campo_dir is not None:
        n_c_im, n_c_viz, n_c_ap = _inserir_campo(con, Path(campo_dir))
        n_imoveis = con.execute("SELECT count(*) FROM imovel").fetchone()[0]
        con.execute(
            "INSERT OR REPLACE INTO ingest_stats VALUES ('imoveis', ?)",
            [int(n_imoveis)],
        )

    try:
        _export_geoparquet(con, out / f"geoparquet-{snapshot_id}")
    except (duckdb.Error, OSError) as exc:
        # GeoParquet é desejável; não bloqueia se ST_AsWKB falhar em ambiente mínimo
        con.execute(
            "INSERT OR REPLACE INTO ingest_stats VALUES ('geoparquet_erro', 1)"
        )
        _ = exc

    con.close()
    # Prévia HTML: index genérico. Página do imóvel só entra com consentimento.
    escrever_previews(out / "preview-html", [])
    if stats_out is not None:
        stats_out.clear()
        stats_out.update(
            {
                "imoveis": int(n_imoveis),
                "campo_imovel": int(n_c_im),
                "campo_vizinhos": int(n_c_viz),
                "campo_areas_protegidas": int(n_c_ap),
                "mapbiomas_alertas": int(mapbiomas_stats.get("alertas", 0)),
            }
        )
    return db_path


def ingerir_municipio_adicional(
    db_path: Path,
    snap_dir: Path,
    *,
    mapbiomas_dir: Path | None = None,
) -> Path:
    """Acrescenta um snapshot municipal a um DuckDB já ingerido (não apaga Sorriso)."""
    assert_duckdb_version()
    snap_dir = Path(snap_dir)
    db_path = Path(db_path)
    if not db_path.is_file():
        raise FileNotFoundError(f"DuckDB ausente: {db_path}")
    snapshot_id = snap_dir.name
    meta_path = snap_dir / "snapshot.json"
    if not meta_path.is_file():
        raise FileNotFoundError(f"snapshot.json ausente em {snap_dir}")
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    mun = meta.get("municipio") or {}
    cod_municipio_ibge = str(mun.get("cod_municipio_ibge") or "").strip()
    if not cod_municipio_ibge:
        raise ValueError("snapshot.json sem municipio.cod_municipio_ibge")

    con = connect(db_path)
    _registrar_manifest(con, snap_dir, snapshot_id)
    _inserir_imoveis(con, snap_dir, snapshot_id, cod_municipio_ibge)
    _inserir_temas(con, snap_dir, snapshot_id)
    _inserir_embargos(con, snap_dir, snapshot_id)
    _inserir_sobrep(con, snap_dir, snapshot_id)
    _inserir_app_recompor(con, snap_dir, snapshot_id)

    if mapbiomas_dir is not None:
        mb = Path(mapbiomas_dir)
        if (mb / f"mapbiomas_alerta_municipio_{cod_municipio_ibge}.json").is_file():
            carregar_mapbiomas(con, mb)

    for r in materializar_r3(
        snap_dir,
        cod_municipio_ibge=cod_municipio_ibge,
        snapshot_id=snapshot_id,
    ):
        con.execute(
            """
            INSERT OR REPLACE INTO imovel_r3 VALUES (
              ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?
            )
            """,
            [
                r["cod_imovel"],
                r["divergencia_fontes"],
                r["sem_dados_temas"],
                r.get("status"),
                r.get("rotulo_wfs"),
                r.get("rotulo_temas"),
                r.get("rotulo_temas_normalizado"),
                r.get("rotulo_escolhido"),
                r.get("fonte_frase"),
                r.get("empate_datas"),
                r.get("data_wfs"),
                r.get("data_temas"),
                r["regra"],
                r["snapshot_ids"],
                r["snapshot_id"],
            ],
        )

    codigos_municipio = [
        str(r[0])
        for r in con.execute(
            "SELECT cod_imovel FROM imovel WHERE cod_municipio_ibge = ?",
            [cod_municipio_ibge],
        ).fetchall()
    ]
    triagem_csv = snap_dir / "triagem-publica.csv"
    codigos_triagem: list[str] = []
    if triagem_csv.is_file():
        with triagem_csv.open(encoding="utf-8-sig", newline="") as f:
            codigos_triagem = [
                row["registro_car"]
                for row in csv.DictReader(f, delimiter=";")
            ]

    lote_fatos = 120
    for inicio in range(0, len(codigos_municipio), lote_fatos):
        pedaco = codigos_municipio[inicio : inicio + lote_fatos]
        for fato in materializar_imovel_fato(
            snap_dir,
            pedaco,
            snapshot_id=snapshot_id,
            cod_municipio_ibge=cod_municipio_ibge,
        ):
            con.execute(
                """
                INSERT OR REPLACE INTO imovel_fato
                (cod_imovel, tipo_fato, valor, unidade, fonte, data_fonte,
                 snapshot_ids, regra)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    fato["cod_imovel"],
                    fato["tipo_fato"],
                    fato["valor"],
                    fato.get("unidade"),
                    fato.get("fonte"),
                    fato.get("data_fonte"),
                    fato["snapshot_ids"],
                    fato["regra"],
                ],
            )

    if mapbiomas_dir is not None and codigos_triagem:
        mb_snap = Path(mapbiomas_dir).name
        for cod in codigos_triagem:
            fato_r13 = materializar_fato_t12(
                con,
                cod,
                snapshot_id=snapshot_id,
                mapbiomas_snapshot_id=mb_snap,
            )
            fatos_r13 = [fato_r13] if fato_r13 is not None else []
            fato_indicio = materializar_fato_indicio_outra_versao(
                con,
                cod,
                snapshot_id=snapshot_id,
                mapbiomas_snapshot_id=mb_snap,
            )
            if fato_indicio is not None:
                fatos_r13.append(fato_indicio)
            for fato_mb in fatos_r13:
                con.execute(
                    """
                    INSERT OR REPLACE INTO imovel_fato
                    (cod_imovel, tipo_fato, valor, unidade, fonte, data_fonte,
                     snapshot_ids, regra)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    [
                        fato_mb["cod_imovel"],
                        fato_mb["tipo_fato"],
                        fato_mb["valor"],
                        fato_mb.get("unidade"),
                        fato_mb.get("fonte"),
                        fato_mb.get("data_fonte"),
                        fato_mb["snapshot_ids"],
                        fato_mb["regra"],
                    ],
                )

    if codigos_municipio:
        agregados = calcular_agregados_painel(
            snap_dir, cod_municipio_ibge=cod_municipio_ibge
        )
        con.execute(
            """
            INSERT OR REPLACE INTO municipio_painel_agregado
            (cod_municipio_ibge, snapshot_id, payload)
            VALUES (?, ?, ?)
            """,
            [
                cod_municipio_ibge,
                snapshot_id,
                json.dumps(agregados, ensure_ascii=False),
            ],
        )

    n_imoveis = con.execute("SELECT count(*) FROM imovel").fetchone()[0]
    con.execute(
        "INSERT OR REPLACE INTO ingest_stats VALUES ('imoveis', ?)",
        [int(n_imoveis)],
    )
    con.close()
    return db_path
