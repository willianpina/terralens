"""Extração MapBiomas Alerta (R13) — só na máquina do responsável do projeto.

Fino: parâmetros, leitura das credenciais do ambiente e gravação do snapshot.
Toda a mecânica (lista fechada, ritmo, backoff, redação) vive em
``carcore/fontes/mapbiomas_alerta.py``. Este script nunca imprime e-mail,
senha, token, cabeçalhos ou corpo de requisição/resposta do signIn.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import sys
from datetime import date, datetime
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from carcore.codigo import CAR_RE
from carcore.fatos.r7_corte import meta_corte
from carcore.fontes import mapbiomas_alerta as mb

ROOT = Path(__file__).resolve().parents[1]
FUSO = ZoneInfo("America/Sao_Paulo")
CODIGO_CAMPO_DF = "DF-5300108-46133B985A88430BBA4A31DAF019F83E"
VARIAVEIS_AMBIENTE = ("MAPBIOMAS_ALERTA_EMAIL", "MAPBIOMAS_ALERTA_SENHA")
FONTE = "MapBiomas Alerta (API v2)"
LICENCA = "CC BY 4.0"
CITACAO_MODELO = (
    "MapBiomas Alerta – Sistema de Validação e Refinamento de Alertas de "
    "Desmatamento com Imagens de Alta Resolução: acessado em {data} "
    "através do link: {link}"
)


def codigos_referencia(triagem: Path) -> list[str]:
    """7 códigos de triagem-publica.csv + imóvel de campo DF, sem duplicar."""
    codigos: list[str] = []
    # utf-8-sig: o triagem-publica.csv real começa com BOM; sem isso a coluna
    # vira "\ufeffregistro_car" e os 7 códigos somem sem aviso.
    with triagem.open(encoding="utf-8-sig", newline="") as fh:
        leitor = csv.DictReader(fh, delimiter=";")
        if "registro_car" not in (leitor.fieldnames or []):
            raise SystemExit(f"{triagem}: coluna registro_car ausente")
        for linha in leitor:
            codigo = (linha.get("registro_car") or "").strip()
            if CAR_RE.fullmatch(codigo) and codigo not in codigos:
                codigos.append(codigo)
    if CODIGO_CAMPO_DF not in codigos:
        codigos.append(CODIGO_CAMPO_DF)
    return codigos


def _contagens(alertas: list[dict[str, Any]], corte_iso: str) -> dict[str, int]:
    return {
        "alertas_total_publicados": len(alertas),
        "alertas_desde_corte_r7": mb.contar_desde_corte(alertas, corte_iso),
    }


def extrair_e_gravar(
    saida: Path,
    cliente: mb.ClienteMapBiomas,
    codigos: list[str],
    *,
    data_inicio: str = mb.DATA_INICIO_PADRAO,
    territorio_id: int = mb.TERRITORIO_SORRISO_ID,
) -> dict[str, Any]:
    """Executa a extração uma vez e grava o snapshot; devolve o manifest."""
    snapshot_id = saida.name
    agora = datetime.now(FUSO)
    data_acesso = agora.date().isoformat()
    corte_iso = str(meta_corte()["deter_view_date_min"])
    citacao = CITACAO_MODELO.format(data=data_acesso, link=mb.ENDPOINT_OFICIAL)

    cliente.autenticar()
    erro_original: BaseException | None = None
    try:
        territorios = cliente.consultar_territorios()
        confirmacao = cliente.confirmar_territorio(territorios, territorio_id)
        if confirmacao is None:
            raise mb.MapBiomasError(
                f"territoryId {territorio_id} não confirmado em territoryOptions"
            )
        ultima = cliente.consultar_ultima_publicacao()
        alertas_municipio, metadados = cliente.consultar_alertas_municipio(
            territorio_id=territorio_id, data_inicio=data_inicio
        )
        if len(alertas_municipio) != int(metadados.get("totalCount") or 0):
            raise mb.MapBiomasError(
                "Paginação incompleta: "
                f"coletados={len(alertas_municipio)} "
                f"totalCount={metadados.get('totalCount')}"
            )

        imoveis: list[dict[str, Any]] = []
        resultados: list[dict[str, Any]] = []
        for codigo in codigos:
            imovel = cliente.consultar_imovel(codigo)
            if imovel is None:
                resultados.append(
                    {
                        "codigo": codigo,
                        "resposta_api": "nulo",
                        "alertas_total_publicados": 0,
                        "alertas_desde_corte_r7": 0,
                    }
                )
                continue
            imoveis.append(imovel)
            alertas_imovel = imovel.get("alerts") or []
            resultados.append(
                {
                    "codigo": codigo,
                    "resposta_api": (
                        "achou" if alertas_imovel else "achou_sem_alertas"
                    ),
                    **_contagens(alertas_imovel, corte_iso),
                }
            )
    except BaseException as exc:  # noqa: BLE001 — relança após o signOut
        erro_original = exc
        raise
    finally:
        if cliente.sessao_ativa:
            try:
                cliente.encerrar_sessao()
            except Exception:  # noqa: BLE001
                if erro_original is None:
                    raise

    texto_municipio = mb.serializar_alertas(alertas_municipio)
    texto_imoveis = mb.serializar_imoveis(imoveis)
    total_bytes = len(texto_municipio.encode("utf-8")) + len(
        texto_imoveis.encode("utf-8")
    )
    if total_bytes > mb.LIMITE_BYTES_GRAVACAO:
        raise mb.MapBiomasLimiteError(
            f"Gravação total de {total_bytes} bytes acima do teto "
            f"de {mb.LIMITE_BYTES_GRAVACAO} bytes"
        )

    arquivos_texto = {
        mb.ARQUIVO_MUNICIPIO: texto_municipio,
        mb.ARQUIVO_IMOVEIS: texto_imoveis,
    }
    arquivos_manifest: list[dict[str, Any]] = []
    for nome in (mb.ARQUIVO_MUNICIPIO, mb.ARQUIVO_IMOVEIS):
        bruto = arquivos_texto[nome].encode("utf-8")
        arquivos_manifest.append(
            {
                "caminho": nome,
                "sha256": hashlib.sha256(bruto).hexdigest(),
                "tamanho_bytes": len(bruto),
                "fonte": FONTE,
                "url": mb.ENDPOINT_OFICIAL,
                "licenca": LICENCA,
            }
        )

    consultas = [
        {
            "nome": "signIn",
            "texto": mb.MUTACAO_SIGNIN,
            "variaveis": ["email", "password"],
        },
        {"nome": "territoryOptions", "texto": mb.QUERY_TERRITORIOS, "variaveis": {}},
        {
            "nome": "lastAlertPublication",
            "texto": mb.QUERY_ULTIMA_PUBLICACAO,
            "variaveis": {},
        },
        {
            "nome": "alerts_municipio",
            "texto": mb.QUERY_MUNICIPIO,
            "variaveis": {
                "territoryIds": [territorio_id],
                "dateType": "PublishedAt",
                "sortField": "ALERT_CODE",
                "sortDirection": "ASC",
                "limit": 100,
                "page": "1..metadata.totalPages",
                "startDate": data_inicio,
                "statusName": "published",
            },
        },
        {
            "nome": "ruralProperty",
            "texto": mb.QUERY_IMOVEL,
            "variaveis": {"carCode": codigos},
        },
        {"nome": "signOut", "texto": mb.MUTACAO_SIGNOUT, "variaveis": ["sessionToken"]},
    ]

    municipio_contagens = _contagens(alertas_municipio, corte_iso)
    manifest: dict[str, Any] = {
        "snapshot_id": snapshot_id,
        "coletado_em": data_acesso,
        "fuso": "America/Sao_Paulo",
        "gerado_em": agora.isoformat(),
        "municipio": {"nome": "Sorriso", "uf": "MT", "cod_municipio_ibge": "5107925"},
        "fonte": FONTE,
        "url": mb.ENDPOINT_OFICIAL,
        "licenca": LICENCA,
        "citacao": citacao,
        "data_acesso": data_acesso,
        "consultas": consultas,
        "territoryIds": [territorio_id],
        "territorio_confirmacao": confirmacao,
        "startDate": data_inicio,
        "data_corte_r7": corte_iso,
        "lastAlertPublication": ultima,
        "totalCount": metadados.get("totalCount"),
        "metadata": metadados,
        **municipio_contagens,
        "alertas_por_imovel_referencia": {
            r["codigo"]: {
                "alertas_total_publicados": r["alertas_total_publicados"],
                "alertas_desde_corte_r7": r["alertas_desde_corte_r7"],
            }
            for r in resultados
        },
        "resultados_por_codigo": resultados,
        "arquivos": arquivos_manifest,
    }
    snapshot_json: dict[str, Any] = {
        "snapshot_id": snapshot_id,
        "municipio": {"nome": "Sorriso", "uf": "MT", "cod_municipio_ibge": "5107925"},
        "fonte": FONTE,
        "licenca": LICENCA,
        "data_acesso": data_acesso,
        "arquivos": [mb.ARQUIVO_MUNICIPIO, mb.ARQUIVO_IMOVEIS],
        "proibidos": [],
        "nota": (
            "Snapshot MapBiomas Alerta (R13): só a lista fechada de campos; "
            "snapshot.json e manifest.json não entram no SHA256SUMS."
        ),
    }
    sums = "".join(
        f"{a['sha256']} *{a['caminho']}\n" for a in arquivos_manifest
    )

    saida.mkdir(parents=True, exist_ok=True)
    (saida / mb.ARQUIVO_MUNICIPIO).write_text(texto_municipio, encoding="utf-8")
    (saida / mb.ARQUIVO_IMOVEIS).write_text(texto_imoveis, encoding="utf-8")
    (saida / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    (saida / "snapshot.json").write_text(
        json.dumps(snapshot_json, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    (saida / "SHA256SUMS").write_text(sums, encoding="utf-8")
    return manifest


def _cliente_padrao(email: str, senha: str) -> mb.ClienteMapBiomas:
    return mb.ClienteMapBiomas(email, senha)


def main(
    argv: list[str] | None = None,
    *,
    environ: dict[str, str] | None = None,
    cliente_factory: Any = None,
) -> int:
    parser = argparse.ArgumentParser(description="Baixa o snapshot MapBiomas Alerta (R13).")
    parser.add_argument("--saida", required=True, help="data/snapshots/<AAAA-MM-DD>")
    parser.add_argument("--data-inicio", default=mb.DATA_INICIO_PADRAO)
    parser.add_argument("--territorio-id", type=int, default=mb.TERRITORIO_SORRISO_ID)
    parser.add_argument(
        "--triagem",
        default=str(
            ROOT / "data" / "snapshots" / "2026-11-18" / "triagem-publica.csv"
        ),
    )
    args = parser.parse_args(argv)

    env = os.environ if environ is None else environ
    faltando = [nome for nome in VARIAVEIS_AMBIENTE if not env.get(nome)]
    if faltando:
        print(
            "Variáveis de ambiente ausentes: " + ", ".join(faltando),
            file=sys.stderr,
        )
        return 2

    saida = Path(args.saida)
    try:
        date.fromisoformat(saida.name)
    except ValueError:
        print(
            "A pasta de saída deve ser uma data AAAA-MM-DD (fuso America/Sao_Paulo).",
            file=sys.stderr,
        )
        return 2

    email = env["MAPBIOMAS_ALERTA_EMAIL"]
    senha = env["MAPBIOMAS_ALERTA_SENHA"]
    factory = cliente_factory or _cliente_padrao
    cliente = factory(email, senha)
    try:
        manifest = extrair_e_gravar(
            saida,
            cliente,
            codigos_referencia(Path(args.triagem)),
            data_inicio=args.data_inicio,
            territorio_id=args.territorio_id,
        )
    except Exception as exc:  # noqa: BLE001 — mensagem sempre redigida
        print(mb.redigir_segredos(str(exc), (email, senha)), file=sys.stderr)
        return 1

    print(f"territorio_id={args.territorio_id} confirmado")
    print(f"alertas_municipio_total={manifest['totalCount']}")
    print(f"alertas_municipio_coletados={manifest['alertas_total_publicados']}")
    print(
        "alertas_municipio_desde_corte_r7="
        f"{manifest['alertas_desde_corte_r7']}"
    )
    for resultado in manifest["resultados_por_codigo"]:
        print(
            f"{resultado['codigo']}: resposta_api={resultado['resposta_api']} "
            f"alertas={resultado['alertas_total_publicados']} "
            f"desde_corte_r7={resultado['alertas_desde_corte_r7']}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
