"""R13 Fase 1: lista fechada, endpoint único, segredos e mecânica HTTP.

Sem rede: o transporte é um servidor falso local (MockTransport) e o relógio
é injetado. Nenhum dado deste ficheiro entra em snapshot ou teste de produto.
"""

from __future__ import annotations

import importlib.util
import json
import re
import subprocess
import sys
import uuid
from pathlib import Path
from typing import Any

import httpx
import pytest

from carcore.fontes import mapbiomas_alerta as mb
from carcore.lgpd_varredura import (
    encontrar_jwt_ou_bearer_em_textos,
    varrer_repositorio,
    varrer_segredos_repositorio,
)

ROOT = Path(__file__).resolve().parents[3]

_spec = importlib.util.spec_from_file_location(
    "baixar_mapbiomas_alerta", ROOT / "scripts" / "baixar_mapbiomas_alerta.py"
)
assert _spec is not None and _spec.loader is not None
baixar = importlib.util.module_from_spec(_spec)
sys.modules["baixar_mapbiomas_alerta"] = baixar
_spec.loader.exec_module(baixar)

CODIGO_VALIDO = "MT-5107925-BAFA0A74CB244561BFB0B4C47E16E873"


def _alerta(**sobre: Any) -> dict[str, Any]:
    alerta: dict[str, Any] = {
        "alertCode": 123,
        "detectedAt": "2025-01-10",
        "publishedAt": "2025-01-20",
        "statusAt": "2025-01-20",
        "areaHa": 10.5,
        "sources": ["fonte-teste"],
        "statusName": "published",
        "deforestationClasses": ["classe-teste"],
        "republished": False,
        "geometryWkt": "POLYGON ((0 0, 1 0, 1 1, 0 0))",
        "datum": "SIRGAS 2000",
        "crossedRuralProperties": [
            {"code": CODIGO_VALIDO, "alertAreaInCar": 2.5},
            {"code": "codigo-invalido", "alertAreaInCar": 9.9},
        ],
    }
    alerta.update(sobre)
    return alerta


class RelogioFalso:
    def __init__(self) -> None:
        self.agora_valor = 0.0
        self.dormidas: list[float] = []

    def agora(self) -> float:
        return self.agora_valor

    def dormir(self, segundos: float) -> None:
        self.dormidas.append(segundos)
        self.agora_valor += segundos


def _cliente(transporte: httpx.BaseTransport, relogio: RelogioFalso, **kw: Any):
    return mb.ClienteMapBiomas(
        "usuario-teste@example.invalid",
        "senha-teste-sem-valor-real",
        transporte=transporte,
        dormir=relogio.dormir,
        agora=relogio.agora,
        jitter=lambda: 0.25,
        **kw,
    )


def test_mapbiomas_lista_fechada() -> None:
    assert mb.CAMPOS_IMOVEL == (
        "propertyCode",
        "propertyType",
        "stateAcronym",
        "areaHa",
        "carUpdatedAt",
        "version",
        "enabled",
    )
    assert mb.CAMPOS_ALERTA == (
        "alertCode",
        "detectedAt",
        "publishedAt",
        "statusAt",
        "areaHa",
        "sources",
        "statusName",
        "deforestationClasses",
        "republished",
        "geometryWkt",
        "datum",
        "crossedRuralProperties",
    )
    assert mb.CAMPOS_CRUZAMENTO == ("code", "alertAreaInCar")

    segmento = re.search(r"collection \{ (.*?) \} metadata", mb.QUERY_MUNICIPIO)
    assert segmento is not None
    campos_municipio = set(re.findall(r"[A-Za-z][A-Za-z0-9_]*", segmento.group(1)))
    assert campos_municipio == set(mb.CAMPOS_ALERTA) | set(mb.CAMPOS_CRUZAMENTO)

    segmento_imovel = re.search(r"ruralProperty\(.*\) \{ (.*) \} \}$", mb.QUERY_IMOVEL)
    assert segmento_imovel is not None
    campos_imovel = set(re.findall(r"[A-Za-z][A-Za-z0-9_]*", segmento_imovel.group(1)))
    assert campos_imovel == (
        set(mb.CAMPOS_IMOVEL)
        | {"alerts"}
        | set(mb.CAMPOS_ALERTA)
        | set(mb.CAMPOS_CRUZAMENTO)
    )

    proibidos = (
        "actions",
        "actionsList",
        "supportCases",
        "supportCaseAuthorizations",
        "crossedEmbargoesList",
        "crossedEmbargoesRuralPropertiesList",
        "publishedImages",
        "alertImageBbox",
        "afterDeforestationSimplifiedImage",
    )
    for consulta in mb.CONSULTAS_CONHECIDAS:
        for proibido in proibidos:
            assert not re.search(rf"\b{proibido}\b", consulta), (proibido, consulta)


def test_mapbiomas_recusa_coluna_extra(tmp_path: Path) -> None:
    destino = tmp_path / "alertas.json"
    with pytest.raises(ValueError, match="lista fechada"):
        mb.gravar_alertas_municipio(destino, [_alerta(colunaExtra="valor-teste")])
    assert not destino.exists()

    with pytest.raises(ValueError, match="lista fechada"):
        mb.gravar_alertas_municipio(
            destino,
            [
                _alerta(
                    crossedRuralProperties=[
                        {"code": CODIGO_VALIDO, "alertAreaInCar": 1.0, "extra": 1}
                    ]
                )
            ],
        )
    assert not destino.exists()

    destino_imovel = tmp_path / "imoveis.json"
    with pytest.raises(ValueError, match="lista fechada"):
        mb.gravar_imoveis_referencia(
            destino_imovel,
            [
                {
                    "propertyCode": CODIGO_VALIDO,
                    "propertyType": "CAR",
                    "stateAcronym": "MT",
                    "areaHa": 1.0,
                    "carUpdatedAt": "2025-01-01",
                    "version": 1,
                    "enabled": True,
                    "alerts": [],
                    "colunaExtra": "valor-teste",
                }
            ],
        )
    assert not destino_imovel.exists()

    # Cruzamento com código fora do CAR_RE é filtrado, não gravado.
    mb.gravar_alertas_municipio(destino, [_alerta()])
    gravado = json.loads(destino.read_text(encoding="utf-8"))
    assert gravado[0]["crossedRuralProperties"] == [
        {"code": CODIGO_VALIDO, "alertAreaInCar": 2.5}
    ]


def test_mapbiomas_so_endpoint_oficial() -> None:
    chamadas: list[str] = []

    def manipulador(request: httpx.Request) -> httpx.Response:
        chamadas.append(str(request.url))
        return httpx.Response(200, json={"data": {}})

    transporte = httpx.MockTransport(manipulador)
    for url in (
        "https://elasticsearch.example.invalid/_search",
        "https://plataforma.alerta.mapbiomas.org/api/v2/graphql/",
        "http://plataforma.alerta.mapbiomas.org/api/v2/graphql",
    ):
        with pytest.raises(ValueError, match="não permitido"):
            mb.ClienteMapBiomas("a@example.invalid", "b", transporte=transporte, endpoint=url)  # type: ignore[arg-type]
    assert chamadas == []
    assert mb.validar_endpoint(mb.ENDPOINT_OFICIAL) == mb.ENDPOINT_OFICIAL


def test_mapbiomas_nunca_vaza_segredo(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    sufixo = uuid.uuid4().hex
    email = f"EMAIL-SENTINELA-{sufixo}@example.invalid"
    senha = f"SENHA-SENTINELA-{sufixo}"
    token = f"TOKEN-SENTINELA-{sufixo}"
    segredos = (email, senha, token)

    # 1) signIn falha e a API (falsa) devolve o segredo na mensagem de erro.
    def falha_signin(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={"errors": [{"message": f"falha com {email} e {senha}"}]},
        )

    relogio = RelogioFalso()
    cliente = mb.ClienteMapBiomas(
        email,
        senha,
        transporte=httpx.MockTransport(falha_signin),
        dormir=relogio.dormir,
        agora=relogio.agora,
    )
    with caplog.at_level("CRITICAL"):
        with pytest.raises(mb.MapBiomasError) as excinfo:
            cliente.autenticar()
    for segredo in segredos:
        assert segredo not in str(excinfo.value)
        assert segredo not in repr(excinfo.value)
        assert segredo not in repr(cliente)
        assert segredo not in caplog.text

    # 2) Consulta falha e a API (falsa) devolve o token recebido na mensagem.
    def falha_consulta(request: httpx.Request) -> httpx.Response:
        carga = json.loads(request.content.decode("utf-8"))
        if "signIn" in carga["query"]:
            return httpx.Response(200, json={"data": {"signIn": {"token": token}}})
        autorizacao = request.headers.get("Authorization", "")
        return httpx.Response(
            200, json={"errors": [{"message": f"falha com {autorizacao}"}]}
        )

    relogio2 = RelogioFalso()
    cliente2 = mb.ClienteMapBiomas(
        email,
        senha,
        transporte=httpx.MockTransport(falha_consulta),
        dormir=relogio2.dormir,
        agora=relogio2.agora,
    )
    with caplog.at_level("CRITICAL"):
        cliente2.autenticar()
        with pytest.raises(mb.MapBiomasError) as excinfo2:
            cliente2.consultar_ultima_publicacao()
    for segredo in segredos:
        assert segredo not in str(excinfo2.value)
        assert segredo not in repr(cliente2)
        assert segredo not in caplog.text

    # 3) Gravação com chave extra cujo valor é o token: erro e ficheiro limpos.
    destino = tmp_path / "alertas.json"
    with pytest.raises(ValueError) as excinfo3:
        mb.gravar_alertas_municipio(destino, [_alerta(colunaExtra=token)])
    assert token not in str(excinfo3.value)
    assert not destino.exists()


def test_mapbiomas_ambiente_ausente(capsys: pytest.CaptureFixture[str]) -> None:
    fabricas: list[tuple[str, str]] = []

    def fabrica(email: str, senha: str) -> Any:
        fabricas.append((email, senha))
        raise AssertionError("não deve construir cliente sem ambiente")

    codigo = baixar.main(
        ["--saida", "data/snapshots/2999-01-01"],
        environ={},
        cliente_factory=fabrica,
    )
    capturado = capsys.readouterr()
    assert codigo != 0
    assert "MAPBIOMAS_ALERTA_EMAIL" in capturado.err
    assert "MAPBIOMAS_ALERTA_SENHA" in capturado.err
    assert fabricas == []


def test_mapbiomas_mecanica_http() -> None:
    registos: list[tuple[str, dict[str, Any]]] = []

    def manipulador(request: httpx.Request) -> httpx.Response:
        carga = json.loads(request.content.decode("utf-8"))
        consulta = carga["query"]
        variaveis = carga.get("variables") or {}
        if "signOut" in consulta:
            registos.append(("signOut", variaveis))
            return httpx.Response(
                200, json={"data": {"signOut": {"message": "ok", "status": "ok"}}}
            )
        if "signIn" in consulta:
            registos.append(("signIn", {}))
            return httpx.Response(
                200, json={"data": {"signIn": {"token": "token-mecanica"}}}
            )
        if "territoryOptions" in consulta:
            registos.append(("territoryOptions", variaveis))
            return httpx.Response(
                200,
                json={
                    "data": {
                        "territoryOptions": [
                            {
                                "category": "teste",
                                "categoryName": "Municípios",
                                "territories": [{"code": 16758, "name": "Sorriso"}],
                            }
                        ]
                    }
                },
            )
        registos.append(("alerts", variaveis))
        pagina = int(variaveis.get("page") or 1)
        return httpx.Response(
            200,
            json={
                "data": {
                    "alerts": {
                        "collection": [_alerta(alertCode=pagina)],
                        "metadata": {
                            "currentPage": pagina,
                            "limitValue": 100,
                            "totalCount": 2,
                            "totalPages": 2,
                        },
                    }
                }
            },
        )

    relogio = RelogioFalso()
    cliente = _cliente(httpx.MockTransport(manipulador), relogio)
    cliente.autenticar()
    cliente.autenticar()  # segundo pedido não faz novo signIn
    territorios = cliente.consultar_territorios()
    assert cliente.confirmar_territorio(territorios, 16758) is not None
    alertas, metadados = cliente.consultar_alertas_municipio()
    cliente.encerrar_sessao()

    assert cliente.signins == 1
    assert [r[0] for r in registos] == [
        "signIn",
        "territoryOptions",
        "alerts",
        "alerts",
        "signOut",
    ]
    assert [r[1].get("page") for r in registos if r[0] == "alerts"] == [1, 2]
    assert metadados["totalCount"] == 2
    assert [a["alertCode"] for a in alertas] == [1, 2]
    # Pausa >= 1 s entre requisições, só com o relógio injetado (sem sleep real).
    assert relogio.dormidas
    assert all(espera >= 1.0 for espera in relogio.dormidas)


def test_mapbiomas_mecanica_http_backoff_e_limite() -> None:
    tentativas = {"alerts": 0}

    def manipulador(request: httpx.Request) -> httpx.Response:
        carga = json.loads(request.content.decode("utf-8"))
        if "signIn" in carga["query"]:
            return httpx.Response(
                200, json={"data": {"signIn": {"token": "token-mecanica"}}}
            )
        tentativas["alerts"] += 1
        if tentativas["alerts"] == 1:
            return httpx.Response(429, json={})
        if tentativas["alerts"] == 2:
            return httpx.Response(503, json={})
        return httpx.Response(
            200,
            json={
                "data": {
                    "alerts": {
                        "collection": [_alerta()],
                        "metadata": {
                            "currentPage": 1,
                            "limitValue": 100,
                            "totalCount": 1,
                            "totalPages": 1,
                        },
                    }
                }
            },
        )

    relogio = RelogioFalso()
    cliente = _cliente(httpx.MockTransport(manipulador), relogio)
    cliente.autenticar()
    alertas, _ = cliente.consultar_alertas_municipio()
    assert len(alertas) == 1
    assert tentativas["alerts"] == 3
    # Backoff com jitter: 1 + 0.25 e 2 + 0.25 (além da pausa de 1 s).
    assert 1.25 in relogio.dormidas
    assert 2.25 in relogio.dormidas

    tentativas_limite = {"alerts": 0}

    def sempre_500(request: httpx.Request) -> httpx.Response:
        carga = json.loads(request.content.decode("utf-8"))
        if "signIn" in carga["query"]:
            return httpx.Response(
                200, json={"data": {"signIn": {"token": "token-mecanica"}}}
            )
        tentativas_limite["alerts"] += 1
        return httpx.Response(500, json={})

    relogio2 = RelogioFalso()
    cliente2 = _cliente(httpx.MockTransport(sempre_500), relogio2)
    cliente2.autenticar()
    with pytest.raises(mb.MapBiomasError, match="após 4 tentativas"):
        cliente2.consultar_alertas_municipio()
    assert tentativas_limite["alerts"] == mb.MAX_TENTATIVAS_HTTP


def test_mapbiomas_mecanica_http_renova_uma_vez() -> None:
    estado = {"alerts": 0, "signins": 0}

    def manipulador(request: httpx.Request) -> httpx.Response:
        carga = json.loads(request.content.decode("utf-8"))
        if "signIn" in carga["query"]:
            estado["signins"] += 1
            return httpx.Response(
                200,
                json={"data": {"signIn": {"token": f"token-{estado['signins']}"}}},
            )
        estado["alerts"] += 1
        if estado["alerts"] == 1:
            return httpx.Response(401, json={})
        return httpx.Response(
            200, json={"data": {"lastAlertPublication": {"publishedAt": "x", "total": 1}}}
        )

    relogio = RelogioFalso()
    cliente = _cliente(httpx.MockTransport(manipulador), relogio)
    cliente.autenticar()
    cliente.consultar_ultima_publicacao()
    assert cliente.signins == 2
    assert cliente.renovacoes == 1

    estado2 = {"alerts": 0, "signins": 0}

    def sempre_401(request: httpx.Request) -> httpx.Response:
        carga = json.loads(request.content.decode("utf-8"))
        if "signIn" in carga["query"]:
            estado2["signins"] += 1
            return httpx.Response(
                200,
                json={"data": {"signIn": {"token": f"token-{estado2['signins']}"}}},
            )
        estado2["alerts"] += 1
        return httpx.Response(401, json={})

    relogio2 = RelogioFalso()
    cliente2 = _cliente(httpx.MockTransport(sempre_401), relogio2)
    cliente2.autenticar()
    with pytest.raises(mb.MapBiomasError):
        cliente2.consultar_ultima_publicacao()
    # Um signIn inicial + no máximo uma renovação; nunca em laço.
    assert cliente2.signins == 2
    assert estado2["alerts"] == 2


def test_varredura_sem_jwt_nem_bearer(tmp_path: Path) -> None:
    jwt = "eyJ" + "A" * 24 + "." + "B" * 24 + "." + "C" * 24
    portador = "Authorization: Bearer " + "D" * 32
    assert encontrar_jwt_ou_bearer_em_textos([jwt]) == ["JWT"]
    assert encontrar_jwt_ou_bearer_em_textos([portador]) == ["Authorization: Bearer"]
    assert encontrar_jwt_ou_bearer_em_textos(["texto limpo"]) == []

    snap = tmp_path / "data" / "snapshots" / "2999-01-01"
    snap.mkdir(parents=True)
    (snap / "mapbiomas_alerta_municipio_5107925.json").write_text(
        json.dumps({"valor": jwt}), encoding="utf-8"
    )
    (tmp_path / "nota.md").write_text(portador, encoding="utf-8")

    achados_segredos = varrer_segredos_repositorio(tmp_path)
    arquivos = {a["arquivo"] for a in achados_segredos}
    assert any("mapbiomas_alerta_municipio" in a for a in arquivos), achados_segredos
    assert any(a == "nota.md" for a in arquivos), achados_segredos
    # O valor real do token nunca volta como trecho do achado.
    assert all(jwt not in a["trecho"] for a in achados_segredos)

    achados = varrer_repositorio(tmp_path, incluir_snapshot=False)
    assert {a["trecho"] for a in achados} >= {"JWT", "Authorization: Bearer"}

    limpo = tmp_path / "limpo"
    limpo.mkdir()
    (limpo / "ok.md").write_text("sem segredo", encoding="utf-8")
    assert varrer_segredos_repositorio(limpo) == []


def test_mapbiomas_gitignore_protege_sem_esconder_snapshot() -> None:
    def ignorado(caminho: str) -> bool:
        resultado = subprocess.run(
            ["git", "check-ignore", "-q", caminho],
            cwd=ROOT,
            check=False,
        )
        return resultado.returncode == 0

    assert ignorado("data/snapshots/2999-01-01/mapbiomas_token.json")
    assert ignorado("qualquer/mapbiomas_cache.json")
    assert not ignorado(
        "data/snapshots/2999-01-01/mapbiomas_alerta_municipio_5107925.json"
    )
    assert not ignorado(
        "data/snapshots/2999-01-01/mapbiomas_alerta_imoveis_referencia.json"
    )


def test_codigos_referencia_le_csv_com_bom(tmp_path: Path) -> None:
    """O triagem-publica.csv real tem BOM; os códigos não podem sumir."""
    a = "MT-5107925-B42AC82FA038429784D951181704FC1A"
    b = "MT-5107925-1F4C3847B6234DB084D1C7A2789FC79D"
    csv_bom = tmp_path / "triagem-publica.csv"
    csv_bom.write_bytes(
        ("\ufeffregistro_car;fonte\n" + f"{a};x\n{b};y\n{a};z\n").encode("utf-8")
    )
    assert baixar.codigos_referencia(csv_bom) == [a, b, baixar.CODIGO_CAMPO_DF]


def test_codigos_referencia_para_sem_coluna(tmp_path: Path) -> None:
    csv_ruim = tmp_path / "triagem-publica.csv"
    csv_ruim.write_text("outra_coluna;fonte\nx;y\n", encoding="utf-8")
    with pytest.raises(SystemExit):
        baixar.codigos_referencia(csv_ruim)


def test_gravar_texto_lf_nao_vira_crlf(tmp_path: Path) -> None:
    """O SHA256 do manifest é do texto com LF; o arquivo gravado tem que ser igual."""
    import hashlib

    texto = '{\n  "a": 1\n}\n'
    destino = tmp_path / "x.json"
    mb.gravar_texto_lf(destino, texto)
    bruto = destino.read_bytes()
    assert b"\r" not in bruto
    assert hashlib.sha256(bruto).hexdigest() == hashlib.sha256(texto.encode("utf-8")).hexdigest()
    mb.gravar_alertas_municipio(tmp_path / "alertas.json", [_alerta()])
    assert b"\r" not in (tmp_path / "alertas.json").read_bytes()


def test_snapshot_mapbiomas_nunca_usa_write_text() -> None:
    """write_text troca o fim de linha no Windows; o snapshot só usa gravar_texto_lf."""
    for caminho in (
        ROOT / "scripts" / "baixar_mapbiomas_alerta.py",
        ROOT / "packages" / "carcore" / "carcore" / "fontes" / "mapbiomas_alerta.py",
    ):
        assert ".write_text(" not in caminho.read_text(encoding="utf-8"), caminho
