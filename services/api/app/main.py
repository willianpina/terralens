"""API de filtros da Terralens (camada HTTP sobre `carcore.consulta`).

Só leitura: abre o DuckDB já ingerido com ``read_only=True`` e expõe o
motor de consulta. Nenhuma rede, nenhum SQL vindo de fora: todo o SQL é
montado por `carcore.consulta` com parâmetros.

``formato`` vive nesta camada (``json`` ou ``csv``); não entra no
``Filtro`` do motor nem no SQL.
"""

from __future__ import annotations

import csv
import io
import json
import os
import re
import sys
import threading
from datetime import date
from pathlib import Path
from typing import Any, Literal

import duckdb
from carcore.consulta.executar import (
    _fontes,
    _tabela_existe,
    consultar,
    geometrias_do_geojson,
    geometrias_dos_imoveis,
    municipios_disponiveis,
    resumo_municipio,
)
from carcore.consulta.filtros import Filtro
from carcore.consulta.triagem import lote_triagem
from carcore.fatos.r13_mapbiomas import alertas_do_imovel
from fastapi import Body, FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse, Response
from app.estatico import TerralensStaticFiles
from pydantic import BaseModel, Field, ValidationError, model_validator

from app.configuracao import ConfiguracaoTradutor, modo_publico
from app.dotenv_local import carregar_dotenv
from app.limite_perguntar import NOME_CONTADOR, ContadorPerguntar, limite_perguntar
from app.medidor import com_medidor
from app.tradutor import (
    MENSAGEM_FORA_DO_ESCOPO,
    PerguntaForaDoEscopo,
    TraducaoInvalida,
    Tradutor,
    TradutorIndisponivel,
    filtro_da_traducao,
    pergunta_claramente_fora_do_escopo,
)

# `.env` na raiz (se existir): preenche só o que o processo ainda não tem.
# Em pytest não carrega o `.env` do desenvolvedor (os testes isolam o env).
if "pytest" not in sys.modules:
    carregar_dotenv()

# Caminho do .duckdb lido pela API (sem segredo; só um caminho local).
ENV_DUCKDB = "TERRALENS_DUCKDB_PATH"
# GeoJSON do snapshot WFS (recurso de geometria quando `imovel.geom`
# não pode ser lido neste ambiente; sem segredo, só um caminho local).
ENV_GEOJSON = "TERRALENS_GEOJSON_PATH"

AVISO_FIXO = (
    "Leitura das bases públicas. Não é parecer nem decisão do órgão ambiental."
)

_CAMPOS_LISTA = {
    "cod_municipio_ibge",
    "condicao",
    "condicao_wfs",
    "status_imovel",
    "tipo_imovel",
    "sobreposicao_origem",
    "campos",
}
_CAMPOS_DATA = {
    "condicao_alterada_de",
    "condicao_alterada_ate",
    "retificado_de",
    "retificado_ate",
    "inscrito_de",
    "inscrito_ate",
    "tem_alerta_mapbiomas_desde",
}
_CAMPOS_FLOAT = {
    "modulos_fiscais_min",
    "modulos_fiscais_max",
    "area_ha_min",
    "area_ha_max",
}


class ConsultaHTTP(Filtro):
    """Corpo do POST: o `Filtro` do motor mais o `formato` da camada HTTP."""

    formato: Literal["json", "csv"] = "json"
    anexo: bool = False

    @model_validator(mode="before")
    @classmethod
    def _datas_iso(cls, dados: Any) -> Any:
        # O motor é strict (só aceita `date`); o JSON traz ISO 8601 em
        # texto. A conversão texto -> date acontece só nesta camada.
        if isinstance(dados, dict):
            dados = dict(dados)
            for campo in _CAMPOS_DATA:
                valor = dados.get(campo)
                if isinstance(valor, str):
                    dados[campo] = date.fromisoformat(valor)
        return dados

    def como_filtro(self) -> Filtro:
        return Filtro(**self.model_dump(exclude={"formato", "anexo"}))


class PerguntaHTTP(BaseModel):
    """Corpo do POST /v1/perguntar: a pergunta e o `formato` da camada HTTP."""

    pergunta: str = Field(min_length=1, max_length=500)
    formato: Literal["json", "csv"] = "json"
    anexo: bool = False


class EscolhaTradutorHTTP(BaseModel):
    """Corpo do PUT /v1/admin/tradutor: fornecedor e modelo escolhidos."""

    fornecedor: str
    modelo: str | None = None


class ChaveMaritacaHTTP(BaseModel):
    """Corpo do PUT /v1/admin/tradutor/chave: a chave lançada na tela.

    O valor só entra; nunca sai em nenhuma resposta (o estado expõe
    apenas se existe e de onde veio).
    """

    chave: str = Field(min_length=1, max_length=300)


# Formato oficial do código do CAR (regra 12 das sprints): valida-se
# antes de qualquer consulta, código a código.
_RE_CODIGO_CAR = re.compile(r"^[A-Z]{2}-\d{7}-[0-9A-F]{32}$")


class TriagemHTTP(BaseModel):
    """Corpo do POST /v1/triagem: códigos submetidos e `formato`.

    1 a 500 códigos por lote. A separação válidos/inválidos é por
    código: inválido nunca é descartado em silêncio — volta na
    resposta, em `codigos_invalidos`.
    """

    codigos: list[str] = Field(min_length=1, max_length=500)
    formato: Literal["json", "csv"] = "json"
    anexo: bool = False

    def separar_codigos(self) -> tuple[list[str], list[str]]:
        """(válidos, inválidos), normalizados e sem duplicados."""
        validos: list[str] = []
        invalidos: list[str] = []
        for bruto in self.codigos:
            codigo = bruto.strip().upper()
            if not codigo:
                continue
            destino = validos if _RE_CODIGO_CAR.match(codigo) else invalidos
            destino.append(codigo)
        return sorted(set(validos)), sorted(set(invalidos))


def escapar_formula(valor: Any) -> str:
    """Proteção contra injeção de fórmula em leitores de CSV (regra 12).

    Células que começam por ``=``, ``+``, ``-`` ou ``@`` ganham um
    apóstrofo à frente, para a folha de cálculo as tratar como texto.
    """
    texto = "" if valor is None else str(valor)
    if texto.lstrip()[:1] in ("=", "+", "-", "@"):
        return "'" + texto
    return texto


def _csv_bytes(resultado: dict[str, Any]) -> bytes:
    linhas = resultado["linhas"]
    colunas = list(linhas[0].keys()) if linhas else ["cod_imovel"]
    fontes = resultado.get("fontes") or []
    fonte_txt = "; ".join(str(f.get("nome", "")) for f in fontes)
    coletado_txt = "; ".join(str(f.get("coletado_em", "")) for f in fontes)
    versao_txt = "; ".join(str(f.get("versao_do_dado", "")) for f in fontes)
    aviso_txt = " | ".join(resultado.get("avisos") or [])
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow([*colunas, "fonte", "coletado_em", "versao_dado", "aviso"])
    for linha in linhas:
        writer.writerow(
            [
                *[escapar_formula(linha.get(c, "não informado")) for c in colunas],
                escapar_formula(fonte_txt),
                escapar_formula(coletado_txt),
                escapar_formula(versao_txt),
                escapar_formula(aviso_txt),
            ]
        )
    return buf.getvalue().encode("utf-8")


def _anexo_pedido(valor: Any) -> bool:
    if isinstance(valor, bool):
        return valor
    texto = str(valor or "").strip().lower()
    return texto in {"1", "true", "sim"}


def _disposicao(nome: str) -> dict[str, str]:
    return {"Content-Disposition": f'attachment; filename="{nome}"'}


def _resposta(
    resultado: dict[str, Any],
    formato: str,
    *,
    anexo: bool = False,
    nome: str = "terralens",
) -> Response:
    if formato == "csv":
        return Response(
            content=_csv_bytes(resultado),
            media_type="text/csv; charset=utf-8",
            headers=_disposicao(f"{nome}.csv"),
        )
    corpo = json.dumps(resultado, ensure_ascii=False, default=str).encode("utf-8")
    payload = dict(resultado)
    payload["bytes"] = len(corpo)
    cabecalhos = _disposicao(f"{nome}.json") if anexo else None
    return JSONResponse(content=payload, headers=cabecalhos)


def _filtro_da_query(request: Request) -> tuple[Filtro, str]:
    """Query string -> `Filtro`. Listas: chave repetida ou valores por vírgula."""
    bruto: dict[str, Any] = {}
    formato = "json"
    for chave in request.query_params:
        valores = request.query_params.getlist(chave)
        if chave == "formato":
            formato = valores[-1]
            if formato not in ("json", "csv"):
                raise HTTPException(status_code=422, detail="formato deve ser json ou csv")
            continue
        if chave == "anexo":
            continue
        if chave in _CAMPOS_LISTA:
            itens: list[str] = []
            for valor in valores:
                itens.extend(parte for parte in valor.split(",") if parte != "")
            bruto[chave] = itens
        elif chave in _CAMPOS_DATA:
            try:
                bruto[chave] = date.fromisoformat(valores[-1])
            except ValueError as exc:
                raise HTTPException(status_code=422, detail=f"{chave} inválida") from exc
        elif chave in _CAMPOS_FLOAT:
            try:
                bruto[chave] = float(valores[-1])
            except ValueError as exc:
                raise HTTPException(status_code=422, detail=f"{chave} inválido") from exc
        elif chave == "limite":
            try:
                bruto[chave] = int(valores[-1])
            except ValueError as exc:
                raise HTTPException(status_code=422, detail="limite inválido") from exc
        elif chave == "tem_app_a_recompor":
            texto = valores[-1].lower()
            if texto not in ("true", "false"):
                raise HTTPException(
                    status_code=422, detail="tem_app_a_recompor deve ser true ou false"
                )
            bruto[chave] = texto == "true"
        else:
            # Campo desconhecido ou escalar simples: o Filtro decide
            # (extra=forbid -> 422; escalares válidos passam como texto).
            bruto[chave] = valores[-1]
    try:
        return Filtro(**bruto), formato
    except ValidationError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


def create_app(
    con: Any | None = None,
    tradutor: Tradutor | None = None,
    caminho_config: Path | None = None,
    caminho_geojson: Path | None = None,
) -> FastAPI:
    """Cria a app. Sem conexão injetada, lê ``TERRALENS_DUCKDB_PATH`` só-leitura.

    O tradutor (W5) é injetável para os testes correrem sem rede nem
    modelo real; sem injeção, vem da configuração persistida pela área
    Administrativa (`ConfiguracaoTradutor`; defeito: Maritaca sabia-4).
    """
    if con is None:
        caminho = os.environ.get(ENV_DUCKDB)
        if not caminho:
            raise RuntimeError(
                f"Defina {ENV_DUCKDB} com o caminho do .duckdb já ingerido"
            )
        con = duckdb.connect(caminho, read_only=True)

    # Modo público: sem Admin, sem OpenAPI e chave só por secret do host.
    publico = modo_publico()
    app = FastAPI(
        title="Terralens — API de filtros",
        description=(
            "API de filtros sobre snapshots públicos locais. "
            f"Aviso: {AVISO_FIXO} MapBiomas Alerta nunca é somado com "
            "PRODES ou DETER."
        ),
        version="0.1.0",
        docs_url=None if publico else "/docs",
        redoc_url=None if publico else "/redoc",
        openapi_url=None if publico else "/openapi.json",
    )
    app.state.con = con
    # A página dispara consulta, resumo e mapa em paralelo sobre a
    # mesma ligação DuckDB, que não admite uso concorrente: sem
    # serializar, uns pedidos falham ao acaso (o mapa degradava por
    # engano e o resumo devolvia 500). Todo o acesso ao motor passa
    # por esta trava; a tradução (rede) fica de fora.
    app.state.trava_motor = threading.Lock()
    app.state.config_tradutor = ConfiguracaoTradutor(caminho_config)
    app.state.tradutor = (
        tradutor if tradutor is not None else app.state.config_tradutor.construir()
    )
    app.state.modo_publico = publico
    _limite = limite_perguntar(app.state.modo_publico)
    _caminho_contador = (
        app.state.config_tradutor.caminho.with_name(NOME_CONTADOR)
        if _limite > 0
        else None
    )
    app.state.contador_perguntar = ContadorPerguntar(_limite, _caminho_contador)
    # Memória da indisponibilidade da geometria neste ambiente: uma
    # vez falhado o `LOAD spatial`, não se volta a tentar neste
    # processo (no Windows, cada tentativa pode abrir a janela de
    # erro do sistema sobre a DLL bloqueada).
    app.state.mapa_indisponivel = False
    # Recurso local de geometria: o GeoJSON do snapshot WFS, quando
    # configurado (parâmetro ou TERRALENS_GEOJSON_PATH).
    app.state.caminho_geojson = (
        caminho_geojson
        if caminho_geojson is not None
        else (Path(os.environ[ENV_GEOJSON]) if os.environ.get(ENV_GEOJSON) else None)
    )
    app.state.geojson_indisponivel = False

    # A tela é servida pela própria API (mesma origem; sem CORS): os
    # ficheiros estáticos fiéis às telas aprovadas vivem em app/static.
    _estatico = Path(__file__).parent / "static"

    # Modo público: API admin 404; URL /admin.html mostra vitrine informativa
    # (não o formulário nem texto cru de erro).
    if app.state.modo_publico:
        _pagina_admin_off = _estatico / "admin-indisponivel.html"

        @app.get("/terralens/admin.html", response_class=HTMLResponse)
        def _admin_html_demo_publica() -> HTMLResponse:
            return HTMLResponse(
                _pagina_admin_off.read_text(encoding="utf-8"),
                headers={"Cache-Control": "no-store"},
            )
    if _estatico.is_dir():
        app.mount(
            "/terralens",
            TerralensStaticFiles(
                directory=_estatico,
                html=True,
                bloquear_admin=app.state.modo_publico,
            ),
            name="terralens",
        )

    @app.get("/v1/demo")
    def estado_demo(request: Request) -> dict[str, Any]:
        """Estado da demo pública: modo, teto de perguntas (sem segredos)."""
        contador: ContadorPerguntar = request.app.state.contador_perguntar
        return {
            "modo_publico": bool(request.app.state.modo_publico),
            "perguntar": contador.estado(),
        }

    @app.get("/v1/imoveis")
    def listar_imoveis(request: Request) -> Response:
        filtro, formato = _filtro_da_query(request)
        with request.app.state.trava_motor:
            resultado = consultar(request.app.state.con, filtro)
        return _resposta(
            com_medidor(resultado),
            formato,
            anexo=_anexo_pedido(request.query_params.get("anexo")),
            nome="consulta-terralens",
        )

    @app.get("/v1/triagem")
    def obter_triagem(request: Request) -> Response:
        """Lote de triagem (tela d3-2): fatos públicos por imóvel.

        Lê `imovel_fato` do banco local (pivot no motor, sem spatial
        e sem rede). Sem a tabela, devolve o lote vazio com aviso —
        nunca um erro nem linhas inventadas. Sem score.
        """
        formato = request.query_params.get("formato", "json")
        if formato not in ("json", "csv"):
            raise HTTPException(
                status_code=422, detail="formato deve ser json ou csv"
            )
        with request.app.state.trava_motor:
            resultado = lote_triagem(request.app.state.con)
        return _resposta(
            resultado,
            formato,
            anexo=_anexo_pedido(request.query_params.get("anexo")),
            nome="triagem-terralens",
        )

    @app.post("/v1/triagem")
    def triar_codigos(request: Request, pedido: TriagemHTTP) -> Response:
        """Triagem de códigos submetidos (1 a 500; tela d3-2).

        Cada código é normalizado (maiúsculas, sem espaços) e
        conferido com o formato do CAR antes de qualquer consulta.
        Os inválidos voltam em `codigos_invalidos`; os bem formados
        sem fatos neste snapshot, em `codigos_sem_fatos` (motor).
        Sem score, sem rede.
        """
        validos, invalidos = pedido.separar_codigos()
        with request.app.state.trava_motor:
            resultado = lote_triagem(request.app.state.con, validos)
        resultado["codigos_invalidos"] = invalidos
        return _resposta(
            resultado,
            pedido.formato,
            anexo=pedido.anexo,
            nome="triagem-terralens",
        )

    @app.get("/v1/imoveis/{cod_imovel}/alertas-mapbiomas")
    def alertas_mapbiomas_imovel(request: Request, cod_imovel: str) -> dict[str, Any]:
        """R13 por imóvel: ``alertas_do_imovel`` (estado, lista, indício >1% quando houver)."""
        codigo = cod_imovel.strip().upper()
        if not _RE_CODIGO_CAR.match(codigo):
            raise HTTPException(
                status_code=422,
                detail="código do CAR inválido; use UF-IBGE7-32hex",
            )
        with request.app.state.trava_motor:
            if not _tabela_existe(request.app.state.con, "alerta_mapbiomas_imovel"):
                raise HTTPException(
                    status_code=503,
                    detail=(
                        "MapBiomas Alerta não materializado neste banco; "
                        "re-ingira com --mapbiomas"
                    ),
                )
            return alertas_do_imovel(request.app.state.con, codigo)

    @app.post("/v1/consultas")
    def criar_consulta(
        request: Request,
        pedido: ConsultaHTTP = Body(
            examples=[
                {
                    "cod_municipio_ibge": ["5107925"],
                    "condicao_grupo": "analisado_com_pendencias",
                    "condicao_alterada_de": "2026-01-01",
                    "condicao_alterada_ate": "2026-12-31",
                }
            ]
        ),
    ) -> Response:
        with request.app.state.trava_motor:
            resultado = consultar(request.app.state.con, pedido.como_filtro())
        return _resposta(
            com_medidor(resultado),
            pedido.formato,
            anexo=pedido.anexo,
            nome="consulta-terralens",
        )

    @app.post("/v1/mapa")
    def mapa(request: Request, pedido: ConsultaHTTP) -> dict[str, Any]:
        """Polígonos do resultado da consulta, em GeoJSON (tela `d3-1`).

        Recurso próprio, separado do `formato` json/csv de
        `/v1/consultas`: reutiliza o motor (`consultar` +
        `geometrias_dos_imoveis`, que é quem tem o SQL) e só monta a
        FeatureCollection. Um polígono por imóvel **devolvido** pela
        consulta — nunca geometria de imóvel fora do resultado.

        Sem extensão `spatial` ou sem a coluna `geom` neste ambiente, a
        geometria não pode ser lida: responde `503` em PT-BR e a tabela
        (via `/v1/consultas`) continua utilizável. Nunca `500`, nunca
        um mapa fingido. Com o GeoJSON do snapshot configurado
        (`TERRALENS_GEOJSON_PATH`), ele é a segunda fonte local e um
        aviso diz que o mapa veio dele.
        """
        filtro = pedido.como_filtro()
        if filtro.campos and "cod_imovel" not in filtro.campos:
            # O mapa liga geometria por código; sem ele nos campos
            # pedidos, a página devolvida não o traria.
            filtro = filtro.model_copy(
                update={"campos": [*filtro.campos, "cod_imovel"]}
            )
        with request.app.state.trava_motor:
            resultado = consultar(request.app.state.con, filtro)
            codigos = [
                str(linha["cod_imovel"])
                for linha in resultado["linhas"]
                if linha.get("cod_imovel")
            ]
            # Geometria por duas fontes locais, nesta ordem: a coluna
            # `imovel.geom` do banco (via `spatial`) e, quando ela não
            # pode ser lida neste ambiente, o GeoJSON do snapshot WFS
            # configurado. Cada falha fica memorizada para não se
            # repetir a tentativa a cada pergunta; sem nenhuma, 503.
            geometrias: dict[str, Any] | None = None
            via_geojson = False
            erro_geometria: Exception | None = None
            if not request.app.state.mapa_indisponivel:
                try:
                    geometrias = geometrias_dos_imoveis(
                        request.app.state.con, codigos
                    )
                except duckdb.Error as exc:
                    request.app.state.mapa_indisponivel = True
                    erro_geometria = exc
            if (
                geometrias is None
                and request.app.state.caminho_geojson is not None
                and not request.app.state.geojson_indisponivel
            ):
                try:
                    geometrias = geometrias_do_geojson(
                        codigos, request.app.state.caminho_geojson
                    )
                    via_geojson = True
                except (OSError, ValueError) as exc:
                    request.app.state.geojson_indisponivel = True
                    erro_geometria = exc
        if geometrias is None:
            raise HTTPException(
                status_code=503,
                detail="geometria indisponível neste ambiente",
            ) from erro_geometria

        features: list[dict[str, Any]] = []
        for linha in resultado["linhas"]:
            cod = str(linha.get("cod_imovel") or "")
            if not cod or cod not in geometrias:
                continue
            props: dict[str, Any] = {"cod_imovel": cod}
            cond = linha.get("condicao_wfs")
            if cond is not None:
                props["condicao_wfs"] = cond
            features.append(
                {
                    "type": "Feature",
                    "properties": props,
                    "geometry": geometrias[cod],
                }
            )
        avisos = list(resultado["avisos"])
        if via_geojson:
            avisos.append(
                "Mapa desenhado a partir do GeoJSON do snapshot; a "
                "geometria da base (imovel.geom) não está acessível "
                "neste ambiente"
            )
        truncado = resultado["n_resultados"] > len(codigos)
        if truncado:
            avisos.append(
                f"Mapa limitado aos {len(codigos)} imóveis devolvidos "
                f"pela consulta, de {resultado['n_resultados']} no total; "
                "aumente o limite do filtro para desenhar mais imóveis"
            )
        sem_geometria = len(codigos) - len(features)
        if sem_geometria:
            avisos.append(
                f"Geometria não informada para {sem_geometria} dos "
                "imóveis devolvidos; eles continuam na tabela, sem "
                "desenho no mapa"
            )
        return {
            "type": "FeatureCollection",
            "features": features,
            "n_resultados": resultado["n_resultados"],
            "n_devolvidos": len(codigos),
            "n_geometrias": len(features),
            "truncado": truncado,
            "filtro_normalizado": resultado["filtro_normalizado"],
            "consulta_explicada": resultado["consulta_explicada"],
            "avisos": avisos,
            "fontes": resultado["fontes"],
        }

    @app.post("/v1/perguntar")
    def perguntar(request: Request, pedido: PerguntaHTTP) -> Response:
        # A pergunta nunca é registada: só o filtro traduzido circula, e
        # ele só executa depois de validado pelo Filtro fechado do motor.
        # Teto (modo público): reserva antes do fornecedor pago; devolve
        # a cota se o tradutor estiver indisponível (sem chamada cobrada).
        if pergunta_claramente_fora_do_escopo(pedido.pergunta):
            raise HTTPException(status_code=422, detail=MENSAGEM_FORA_DO_ESCOPO)
        contador: ContadorPerguntar = request.app.state.contador_perguntar
        if not contador.consumir():
            raise HTTPException(
                status_code=429,
                detail=(
                    "limite de perguntas em linguagem natural esgotado nesta "
                    "demonstração; use os filtros manuais, o painel ou a triagem"
                ),
            )
        try:
            bruto = request.app.state.tradutor.traduzir(pedido.pergunta)
            filtro = filtro_da_traducao(bruto)
        except PerguntaForaDoEscopo as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        except TradutorIndisponivel as exc:
            contador.devolver()
            raise HTTPException(
                status_code=503, detail=f"tradutor indisponível: {exc}"
            ) from exc
        except TraducaoInvalida as exc:
            raise HTTPException(
                status_code=422, detail=f"não consegui traduzir a pergunta: {exc}"
            ) from exc
        except ValidationError as exc:
            campos = sorted(
                {".".join(str(p) for p in erro["loc"]) for erro in exc.errors()}
            )
            raise HTTPException(
                status_code=422,
                detail=(
                    "não consegui traduzir a pergunta para um filtro válido "
                    f"(campos: {', '.join(campos)})"
                ),
            ) from exc
        with request.app.state.trava_motor:
            resultado = consultar(request.app.state.con, filtro)
        return _resposta(
            com_medidor(resultado),
            pedido.formato,
            anexo=pedido.anexo,
            nome="consulta-terralens",
        )

    @app.get("/v1/municipios")
    def listar_municipios(request: Request) -> dict[str, Any]:
        with request.app.state.trava_motor:
            return municipios_disponiveis(request.app.state.con)

    @app.get("/v1/municipios/{ibge}/resumo")
    def resumo(request: Request, ibge: str) -> dict[str, Any]:
        if not re.fullmatch(r"\d{7}", ibge):
            raise HTTPException(
                status_code=422, detail="cod_municipio_ibge deve ter 7 dígitos"
            )
        with request.app.state.trava_motor:
            return resumo_municipio(request.app.state.con, ibge)

    @app.get("/v1/fontes")
    def fontes(request: Request) -> dict[str, Any]:
        with request.app.state.trava_motor:
            return {"fontes": _fontes(request.app.state.con)}

    def _admin_bloqueado(request: Request) -> None:
        if request.app.state.modo_publico:
            raise HTTPException(status_code=404, detail="não encontrado")

    @app.get("/v1/admin/tradutor")
    def estado_tradutor(request: Request) -> dict[str, Any]:
        """Estado do tradutor para a área Administrativa (sem segredos).

        Devolve fornecedor/modelo ativos e se a chave da Maritaca está
        configurada no servidor — nunca o valor da chave. Ausente no
        modo público.
        """
        _admin_bloqueado(request)
        return request.app.state.config_tradutor.estado()

    @app.put("/v1/admin/tradutor")
    def escolher_tradutor(
        request: Request, pedido: EscolhaTradutorHTTP
    ) -> dict[str, Any]:
        """Troca o fornecedor/modelo do tradutor, sem reiniciar.

        A escolha fica persistida no servidor (`terralens-config.json`
        ao lado do banco) e o `/v1/perguntar` passa a usar o novo
        tradutor na pergunta seguinte. Área sem autenticação: é o
        ambiente de demonstração local. Ausente no modo público.
        """
        _admin_bloqueado(request)
        config = request.app.state.config_tradutor
        try:
            config.guardar(pedido.fornecedor, pedido.modelo)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        request.app.state.tradutor = config.construir()
        return config.estado()

    @app.put("/v1/admin/tradutor/chave")
    def guardar_chave_maritaca(
        request: Request, pedido: ChaveMaritacaHTTP
    ) -> dict[str, Any]:
        """Guarda a chave da Maritaca lançada na tela Administrativa.

        Fica em `terralens-segredos.json` no servidor (fora do
        repositório) e passa a valer sem reiniciar. A resposta é o
        estado, que nunca inclui o valor da chave. Ausente no modo
        público (aí a chave entra por `TERRALENS_MARITACA_API_KEY`).
        """
        _admin_bloqueado(request)
        config = request.app.state.config_tradutor
        try:
            config.guardar_chave_maritaca(pedido.chave)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        request.app.state.tradutor = config.construir()
        return config.estado()

    @app.delete("/v1/admin/tradutor/chave")
    def remover_chave_maritaca(request: Request) -> dict[str, Any]:
        """Apaga a chave guardada na tela (a do ambiente não se toca)."""
        _admin_bloqueado(request)
        config = request.app.state.config_tradutor
        config.remover_chave_maritaca()
        request.app.state.tradutor = config.construir()
        return config.estado()

    return app
