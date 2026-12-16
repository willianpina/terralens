"""CLI `carcore` (typer)."""

from __future__ import annotations

from pathlib import Path

import typer

app = typer.Typer(no_args_is_help=True, add_completion=False)
textos_app = typer.Typer(no_args_is_help=True)
app.add_typer(textos_app, name="textos")

_ORIGEM_TEXTOS = Path("docs/linguagem-simples.md")
_DESTINO_TEXTOS = Path("packages/carcore/carcore/textos")


@app.command("ingest")
def ingest_cmd(
    snapshot: Path,
    saida: Path | None = None,
    campo: Path | None = typer.Option(
        None,
        "--campo",
        help="Pasta do snapshot de campo (com subpasta campo/); id distinto do SNAPSHOT_ID da API.",
        exists=True,
        file_okay=False,
        dir_okay=True,
        readable=True,
    ),
    mapbiomas: Path | None = typer.Option(
        None,
        "--mapbiomas",
        help="Pasta do snapshot MapBiomas Alerta (R13, congelado); sem rede.",
        exists=True,
        file_okay=False,
        dir_okay=True,
        readable=True,
    ),
) -> None:
    """Snapshot → DuckDB + GeoParquet. Opcionais: --campo e --mapbiomas."""
    from carcore.ingest.pipeline import ingerir_snapshot

    if not snapshot.is_dir():
        raise typer.BadParameter(f"Pasta de snapshot inválida: {snapshot}")
    # Banner imediato: a ingestão municipal pode levar minutos sem outras linhas.
    typer.echo(f"Iniciando ingestão: {snapshot}", err=False)
    if campo is not None:
        typer.echo(f"  campo: {campo}", err=False)
    if mapbiomas is not None:
        typer.echo(f"  mapbiomas: {mapbiomas}", err=False)
    stats: dict[str, int] = {}
    caminho = ingerir_snapshot(
        snapshot, saida, campo_dir=campo, mapbiomas_dir=mapbiomas, stats_out=stats
    )
    typer.echo(f"OK ingestão: {caminho}")
    typer.echo(f"  imóveis: {stats.get('imoveis', 0)}")
    if mapbiomas is not None:
        typer.echo(f"  mapbiomas alertas: {stats.get('mapbiomas_alertas', 0)}")
    if campo is not None:
        typer.echo(
            "  campo: "
            f"imóveis={stats.get('campo_imovel', 0)} "
            f"vizinhos={stats.get('campo_vizinhos', 0)} "
            f"áreas_protegidas={stats.get('campo_areas_protegidas', 0)}"
        )


@app.command("ingest-adicional")
def ingest_adicional_cmd(
    duckdb: Path = typer.Argument(
        ...,
        help="Caminho do .duckdb já ingerido (será atualizado in-place).",
        exists=True,
        file_okay=True,
        dir_okay=False,
        readable=True,
    ),
    snapshot: Path = typer.Argument(
        ...,
        help="Pasta do novo snapshot municipal.",
        exists=True,
        file_okay=False,
        dir_okay=True,
        readable=True,
    ),
    mapbiomas: Path | None = typer.Option(
        None,
        "--mapbiomas",
        help="Snapshot MapBiomas (só carrega se houver JSON do IBGE).",
        exists=True,
        file_okay=False,
        dir_okay=True,
        readable=True,
    ),
) -> None:
    """Acrescenta um município ao DuckDB existente sem re-ingerir Sorriso."""
    from carcore.ingest.pipeline import ingerir_municipio_adicional

    caminho = ingerir_municipio_adicional(
        duckdb, snapshot, mapbiomas_dir=mapbiomas
    )
    typer.echo(f"OK ingest-adicional: {caminho}")


@app.command("saude")
def saude_cmd(
    duckdb: Path | None = typer.Option(
        None,
        "--duckdb",
        help="Caminho do .duckdb (default: DUCKDB_PATH).",
        exists=False,
        dir_okay=False,
        readable=False,
    ),
    gravar: bool = typer.Option(
        True,
        "--gravar/--sem-gravar",
        help="Grava resultados em JSON ao lado do .duckdb (nunca trava o banco da API).",
    ),
) -> None:
    """Consulta mínima por fonte no DuckDB local (read_only). Sem WFS ao vivo."""
    from carcore.saude import SaudeError, verificar_saude

    try:
        resultados = verificar_saude(duckdb, gravar=gravar)
    except SaudeError as exc:
        typer.echo(f"saude FALHOU: {exc}", err=True)
        raise typer.Exit(code=1) from exc

    falhas = 0
    for r in resultados:
        marca = "ok" if r.ok else "FALHA"
        if not r.ok:
            falhas += 1
        typer.echo(f"[{marca}] {r.fonte} ({r.latencia_ms} ms) — {r.detalhe}")
    if falhas:
        typer.echo(f"saude: {falhas} fonte(s) com falha", err=True)
        raise typer.Exit(code=1)
    typer.echo(f"saude: {len(resultados)} fonte(s) ok (só snapshot local)")


@textos_app.command("build")
def textos_build(
    origem: Path = _ORIGEM_TEXTOS,
    destino: Path = _DESTINO_TEXTOS,
    faltando: Path = Path("docs/textos-faltando.md"),
) -> None:
    """Gera condicoes.yaml, status.yaml e avisos.yaml. Não inventa texto."""
    from carcore.textos.build import build_textos

    resumo = build_textos(origem, destino, faltando_path=faltando)
    typer.echo(
        f"OK textos: {resumo['ok']} ok, {resumo['pendentes']} pendentes → {destino}"
    )


def main() -> None:
    app()


if __name__ == "__main__":
    main()
