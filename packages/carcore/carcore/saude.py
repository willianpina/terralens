"""Saúde das fontes: consultas mínimas só no DuckDB/snapshot local.

Não chama WFS nem nenhuma fonte ao vivo. Sempre abre o DuckDB em
``read_only`` (não conflita com a API). Quando ``gravar=True``, persiste
em JSON ao lado do banco — nunca em ``fonte_saude`` dentro do .duckdb.
"""

from __future__ import annotations

import json
import os
import re
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from carcore.db import connect

_CONSULTA_POR_FONTE: dict[str, str] = {
    "sorriso_imoveis.geojson": "SELECT count(*) FROM imovel",
    "sorriso_temas.csv": "SELECT count(*) FROM imovel_temas",
    "sorriso_sobrep.csv": "SELECT count(*) FROM sobreposicao",
    "ibama_embargos_sorriso_lista_permitida.json": "SELECT count(*) FROM embargo_ibama",
    "tb_yearly_deforestation.geojson": "SELECT count(*) FROM desmatamento_inpe LIMIT 1",
    "tb_prodes-cerrado-nb.geojson": "SELECT count(*) FROM desmatamento_inpe LIMIT 1",
    "tb_deter_amz.geojson": "SELECT count(*) FROM desmatamento_inpe LIMIT 1",
    "tb_deter-cerrado-nb.geojson": "SELECT count(*) FROM desmatamento_inpe LIMIT 1",
    "wfs/b42ac82f_temas.geojson": "SELECT count(*) FROM tema_geom LIMIT 1",
    "wfs/app_recompor_por_imovel.csv": "SELECT count(*) FROM imovel_fato LIMIT 1",
}

_META_OK = (
    "SELECT 1 FROM fonte_snapshot WHERE fonte = ? "
    "AND (linhas IS NULL OR linhas >= 0) LIMIT 1"
)

_PATH_RE = re.compile(
    r"([A-Za-z]:\\|/)[^\s\"']+\.(?:duckdb|json|geojson|csv)|"
    r"(?:DUCKDB_PATH|[/\\](?:opt|data|home|Users)[/\\][^\s\"']+)",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class ResultadoSaude:
    fonte: str
    ok: bool
    detalhe: str
    latencia_ms: int


class SaudeError(RuntimeError):
    """Banco ausente, ilegível ou sem schema mínimo."""


def sanitizar_detalhe(texto: str) -> str:
    """Remove caminhos de arquivo da mensagem pública."""
    if not texto:
        return "erro"
    limpo = _PATH_RE.sub("[caminho]", texto)
    if "erro:" in limpo.lower() or "exception" in limpo.lower():
        if "[caminho]" in limpo or "Could not set lock" in texto:
            return "erro"
    return limpo


def caminho_json_saude(duckdb_path: Path) -> Path:
    env = os.environ.get("SAUDE_JSON_PATH", "").strip()
    if env:
        return Path(env)
    return duckdb_path.with_suffix(duckdb_path.suffix + ".saude.json")


def _resolver_duckdb(path: Path | str | None) -> Path:
    if path is not None:
        return Path(path)
    env = os.environ.get("DUCKDB_PATH", "").strip()
    if env:
        return Path(env)
    raise SaudeError(
        "DUCKDB_PATH não definido. Informe --duckdb ou a variável de ambiente."
    )


def _consulta_para(fonte: str) -> str | None:
    if fonte in _CONSULTA_POR_FONTE:
        return _CONSULTA_POR_FONTE[fonte]
    if fonte.startswith("tb_"):
        return "SELECT count(*) FROM desmatamento_inpe LIMIT 1"
    if fonte.startswith("wfs/"):
        return "SELECT count(*) FROM tema_geom LIMIT 1"
    return None


def _tem_tabela(con: Any, nome: str) -> bool:
    row = con.execute(
        "SELECT 1 FROM information_schema.tables WHERE table_name = ? LIMIT 1",
        [nome],
    ).fetchone()
    return row is not None


def checar_spatial(con: Any) -> ResultadoSaude:
    """Consulta espacial real (prova que LOAD spatial funciona)."""
    inicio = time.perf_counter()
    try:
        row = con.execute(
            "SELECT ST_AsText(ST_Point(0, 0))"
        ).fetchone()
        ok = bool(row and row[0])
        return ResultadoSaude(
            fonte="_spatial",
            ok=ok,
            detalhe="consulta espacial ok" if ok else "consulta espacial vazia",
            latencia_ms=int((time.perf_counter() - inicio) * 1000),
        )
    except Exception:  # noqa: BLE001
        return ResultadoSaude(
            fonte="_spatial",
            ok=False,
            detalhe="erro",
            latencia_ms=int((time.perf_counter() - inicio) * 1000),
        )


def _testar_fonte(con: Any, fonte: str) -> ResultadoSaude:
    inicio = time.perf_counter()
    sql = _consulta_para(fonte)
    try:
        if sql is None:
            row = con.execute(_META_OK, [fonte]).fetchone()
            if row is None:
                return ResultadoSaude(
                    fonte=fonte,
                    ok=False,
                    detalhe="ausente em fonte_snapshot",
                    latencia_ms=int((time.perf_counter() - inicio) * 1000),
                )
            detalhe = "metadado fonte_snapshot ok"
        else:
            tabela = sql.split(" FROM ", 1)[1].split()[0]
            if not _tem_tabela(con, tabela):
                return ResultadoSaude(
                    fonte=fonte,
                    ok=False,
                    detalhe=f"tabela {tabela} inexistente",
                    latencia_ms=int((time.perf_counter() - inicio) * 1000),
                )
            n = con.execute(sql).fetchone()[0]
            detalhe = f"consulta local ok (n={n})"
        return ResultadoSaude(
            fonte=fonte,
            ok=True,
            detalhe=detalhe,
            latencia_ms=int((time.perf_counter() - inicio) * 1000),
        )
    except Exception as exc:  # noqa: BLE001
        return ResultadoSaude(
            fonte=fonte,
            ok=False,
            detalhe=sanitizar_detalhe(f"erro: {exc}"),
            latencia_ms=int((time.perf_counter() - inicio) * 1000),
        )


def _gravar_json(path: Path, resultados: list[ResultadoSaude]) -> None:
    payload = {
        "testado_em": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "fontes": [
            {
                **asdict(r),
                "detalhe": sanitizar_detalhe(r.detalhe),
            }
            for r in resultados
        ],
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(path)


def ler_json_saude(duckdb_path: Path | str | None = None) -> list[dict[str, Any]]:
    path = caminho_json_saude(_resolver_duckdb(duckdb_path))
    if not path.is_file():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return []
    fontes = data.get("fontes")
    if not isinstance(fontes, list):
        return []
    out: list[dict[str, Any]] = []
    for f in fontes:
        if not isinstance(f, dict):
            continue
        out.append(
            {
                "fonte": f.get("fonte"),
                "testado_em": data.get("testado_em"),
                "ok": bool(f.get("ok")),
                "detalhe": sanitizar_detalhe(str(f.get("detalhe") or "")),
                "latencia_ms": f.get("latencia_ms"),
            }
        )
    return out


def verificar_saude(
    duckdb_path: Path | str | None = None,
    *,
    gravar: bool = True,
) -> list[ResultadoSaude]:
    """Testa cada fonte do snapshot local. Sem rede. Sempre read_only no .duckdb.

    Raises:
        SaudeError: arquivo ausente, não é DuckDB ou sem fonte_snapshot.
    """
    path = _resolver_duckdb(duckdb_path)
    if not path.is_file():
        raise SaudeError(f"DuckDB não encontrado: {path}")

    try:
        # Sempre read_only: a API pode manter o mesmo arquivo aberto.
        con = connect(path, read_only=True)
    except Exception as exc:
        raise SaudeError(
            sanitizar_detalhe(f"não foi possível abrir o DuckDB: {exc}")
        ) from exc

    try:
        if not _tem_tabela(con, "fonte_snapshot"):
            raise SaudeError("tabela fonte_snapshot ausente (banco incompleto)")
        fontes = [
            row[0]
            for row in con.execute(
                "SELECT DISTINCT fonte FROM fonte_snapshot ORDER BY fonte"
            ).fetchall()
        ]
        if not fontes:
            raise SaudeError("fonte_snapshot vazia")

        resultados = [checar_spatial(con)]
        resultados.extend(_testar_fonte(con, f) for f in fontes)
        if gravar:
            try:
                _gravar_json(caminho_json_saude(path), resultados)
            except OSError:
                pass
        return resultados
    finally:
        con.close()
