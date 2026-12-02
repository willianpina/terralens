"""MapBiomas Alerta (API GraphQL v2): cliente de lista fechada (R13).

Regras permanentes (plano §8.4, sprint-02 item extra e política oficial):
- Só o endpoint oficial abaixo; qualquer outra URL é recusada antes da rede.
- Só os campos da lista fechada são pedidos e gravados; chave fora da lista
  faz a gravação falhar (estilo ``fontes/ibama.py::ler_embargos``).
- Segredos (e-mail, senha, token) nunca aparecem em log, exceção, ``repr``
  ou arquivo: toda mensagem sai por :func:`redigir_segredos`.
- Requisições sequenciais, pausa de 1 s, backoff com jitter em 429/5xx,
  um ``signIn`` por execução e no máximo uma renovação de token.
"""

from __future__ import annotations

import json
import logging
import random
import re
import time
from collections.abc import Callable, Iterable
from pathlib import Path
from typing import Any

import httpx

from carcore.codigo import CAR_RE

# Desliga o log de httpx/httpcore neste módulo: cabeçalhos nunca vão para log.
for _nome_log in ("httpx", "httpcore"):
    _logger_transporte = logging.getLogger(_nome_log)
    _logger_transporte.setLevel(logging.CRITICAL)
    _logger_transporte.propagate = False

ENDPOINT_OFICIAL = "https://plataforma.alerta.mapbiomas.org/api/v2/graphql"
ENDPOINTS_PERMITIDOS = frozenset({ENDPOINT_OFICIAL})
USER_AGENT = "inovacar/0.1 (+https://prumo-rural.vercel.app)"
TERRITORIO_SORRISO_ID = 16758
LIMITE_ALERTAS_MUNICIPIO = 2000
LIMITE_BYTES_GRAVACAO = 25 * 1024 * 1024
PAUSA_ENTRE_REQUISICOES_S = 1.0
MAX_TENTATIVAS_HTTP = 4
DATA_INICIO_PADRAO = "2019-01-01"

ARQUIVO_MUNICIPIO = "mapbiomas_alerta_municipio_5107925.json"
ARQUIVO_IMOVEIS = "mapbiomas_alerta_imoveis_referencia.json"

CAMPOS_IMOVEL = (
    "propertyCode",
    "propertyType",
    "stateAcronym",
    "areaHa",
    "carUpdatedAt",
    "version",
    "enabled",
)
CAMPOS_ALERTA = (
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
CAMPOS_CRUZAMENTO = ("code", "alertAreaInCar")
CAMPOS_METADATA = ("currentPage", "limitValue", "totalCount", "totalPages")

_CAMPOS_IMOVEL_SET = frozenset(CAMPOS_IMOVEL)
_CAMPOS_ALERTA_SET = frozenset(CAMPOS_ALERTA)
_CAMPOS_CRUZAMENTO_SET = frozenset(CAMPOS_CRUZAMENTO)

_JWT_RE = re.compile(r"eyJ[A-Za-z0-9_-]{10,}(?:\.[A-Za-z0-9_-]{10,}){1,2}")
_BEARER_RE = re.compile(r"(?i)(Authorization\s*:\s*Bearer\s+)[A-Za-z0-9._\-~+/=]+")


class MapBiomasError(RuntimeError):
    """Erro da API/cliente já redigido (sem segredo no texto)."""


class MapBiomasLimiteError(MapBiomasError):
    """Teto de volume (alertas ou bytes) atingido — parar e mostrar números."""


def redigir_segredos(texto: Any, segredos: Iterable[str] = ()) -> str:
    """Remove segredos conhecidos e padrões de token do texto."""
    saida = "" if texto is None else str(texto)
    for segredo in segredos:
        valor = str(segredo or "")
        if valor:
            saida = saida.replace(valor, "[redigido]")
    saida = _BEARER_RE.sub(r"\1[redigido]", saida)
    saida = _JWT_RE.sub("[redigido]", saida)
    return saida


def validar_endpoint(url: str) -> str:
    """Lista de permissão: só o endpoint GraphQL oficial."""
    if url not in ENDPOINTS_PERMITIDOS:
        raise ValueError("Endpoint não permitido para o MapBiomas Alerta")
    return url


def _fragmento_alerta() -> str:
    partes: list[str] = []
    for campo in CAMPOS_ALERTA:
        if campo == "crossedRuralProperties":
            partes.append(
                "crossedRuralProperties { " + " ".join(CAMPOS_CRUZAMENTO) + " }"
            )
        else:
            partes.append(campo)
    return " ".join(partes)


QUERY_MUNICIPIO = (
    "query AlertasMunicipio($territoryIds: [Int!], $dateType: DateTypes, "
    "$sortField: AlertSortField, $sortDirection: SortDirection, $limit: Int, "
    "$page: Int, $startDate: BaseDate, $statusName: String) { alerts("
    "territoryIds: $territoryIds, dateType: $dateType, sortField: $sortField, "
    "sortDirection: $sortDirection, limit: $limit, page: $page, "
    "startDate: $startDate, statusName: $statusName) { collection { "
    + _fragmento_alerta()
    + " } metadata { "
    + " ".join(CAMPOS_METADATA)
    + " } } }"
)

QUERY_IMOVEL = (
    "query ImovelReferencia($carCode: String!) { ruralProperty(carCode: $carCode) { "
    + " ".join(CAMPOS_IMOVEL)
    + " alerts { "
    + _fragmento_alerta()
    + " } } }"
)

QUERY_TERRITORIOS = (
    "query Territorios { territoryOptions { category categoryName "
    "territories { code name } } }"
)
QUERY_ULTIMA_PUBLICACAO = (
    "query UltimaPublicacao { lastAlertPublication { publishedAt total } }"
)
MUTACAO_SIGNIN = (
    "mutation SignIn($email: String!, $password: String!) { "
    "signIn(email: $email, password: $password) { token } }"
)
MUTACAO_SIGNOUT = (
    "mutation SignOut($sessionToken: String!) { "
    "signOut(sessionToken: $sessionToken) { message status } }"
)

CONSULTAS_CONHECIDAS = (
    QUERY_MUNICIPIO,
    QUERY_IMOVEL,
    QUERY_TERRITORIOS,
    QUERY_ULTIMA_PUBLICACAO,
    MUTACAO_SIGNIN,
    MUTACAO_SIGNOUT,
)


def validar_cruzamento(cruzamento: Any) -> dict[str, Any]:
    if not isinstance(cruzamento, dict):
        raise ValueError("Cruzamento do MapBiomas com tipo inesperado")
    extras = [k for k in cruzamento if k not in _CAMPOS_CRUZAMENTO_SET]
    if extras:
        raise ValueError(
            f"Campos de cruzamento fora da lista fechada: {sorted(extras)}"
        )
    return {campo: cruzamento.get(campo) for campo in CAMPOS_CRUZAMENTO}


def validar_alerta(alerta: Any) -> dict[str, Any]:
    """Valida um alerta contra a lista fechada; filtra códigos pelo CAR_RE."""
    if not isinstance(alerta, dict):
        raise ValueError("Alerta do MapBiomas com tipo inesperado")
    extras = [k for k in alerta if k not in _CAMPOS_ALERTA_SET]
    if extras:
        raise ValueError(f"Campos de alerta fora da lista fechada: {sorted(extras)}")
    limpo: dict[str, Any] = {}
    for campo in CAMPOS_ALERTA:
        if campo != "crossedRuralProperties":
            limpo[campo] = alerta.get(campo)
            continue
        cruzamentos = alerta.get(campo)
        if cruzamentos is None:
            limpo[campo] = []
            continue
        if not isinstance(cruzamentos, list):
            raise ValueError("crossedRuralProperties com tipo inesperado")
        mantidos: list[dict[str, Any]] = []
        for cruzamento in cruzamentos:
            item = validar_cruzamento(cruzamento)
            codigo = item.get("code")
            if isinstance(codigo, str) and CAR_RE.fullmatch(codigo):
                mantidos.append(item)
        limpo[campo] = mantidos
    return limpo


def validar_imovel(imovel: Any) -> dict[str, Any]:
    """Valida um imóvel (e os seus alertas) contra a lista fechada."""
    if not isinstance(imovel, dict):
        raise ValueError("Imóvel do MapBiomas com tipo inesperado")
    permitidos = _CAMPOS_IMOVEL_SET | {"alerts"}
    extras = [k for k in imovel if k not in permitidos]
    if extras:
        raise ValueError(f"Campos de imóvel fora da lista fechada: {sorted(extras)}")
    limpo: dict[str, Any] = {campo: imovel.get(campo) for campo in CAMPOS_IMOVEL}
    alertas = imovel.get("alerts")
    if alertas is None:
        limpo["alerts"] = []
    elif isinstance(alertas, list):
        limpo["alerts"] = [validar_alerta(a) for a in alertas]
    else:
        raise ValueError("alerts do imóvel com tipo inesperado")
    return limpo


def serializar_alertas(alertas: Iterable[dict[str, Any]]) -> str:
    limpos = [validar_alerta(a) for a in alertas]
    texto = json.dumps(limpos, ensure_ascii=False, indent=2) + "\n"
    if len(texto.encode("utf-8")) > LIMITE_BYTES_GRAVACAO:
        raise MapBiomasLimiteError(
            f"Gravação de alertas acima do teto de {LIMITE_BYTES_GRAVACAO} bytes"
        )
    return texto


def serializar_imoveis(imoveis: Iterable[dict[str, Any]]) -> str:
    limpos = [validar_imovel(i) for i in imoveis]
    texto = json.dumps(limpos, ensure_ascii=False, indent=2) + "\n"
    if len(texto.encode("utf-8")) > LIMITE_BYTES_GRAVACAO:
        raise MapBiomasLimiteError(
            f"Gravação de imóveis acima do teto de {LIMITE_BYTES_GRAVACAO} bytes"
        )
    return texto


def gravar_texto_lf(caminho: Path, texto: str) -> None:
    """Grava UTF-8 byte a byte, sempre com LF.

    write_text no Windows troca LF por CRLF, e o SHA256 do manifest (calculado
    sobre o texto com LF) deixa de bater com o arquivo gravado.
    """
    caminho.write_bytes(texto.encode("utf-8"))


def gravar_alertas_municipio(caminho: Path, alertas: Iterable[dict[str, Any]]) -> None:
    """Grava alertas; recusa qualquer chave fora da lista antes de escrever."""
    texto = serializar_alertas(alertas)
    caminho.parent.mkdir(parents=True, exist_ok=True)
    gravar_texto_lf(caminho, texto)


def gravar_imoveis_referencia(
    caminho: Path, imoveis: Iterable[dict[str, Any]]
) -> None:
    """Grava imóveis de referência; recusa chave fora da lista."""
    texto = serializar_imoveis(imoveis)
    caminho.parent.mkdir(parents=True, exist_ok=True)
    gravar_texto_lf(caminho, texto)


def contar_desde_corte(alertas: Iterable[dict[str, Any]], corte_iso: str) -> int:
    """Conta alertas com detectedAt >= corte (R7); sem somar áreas."""
    total = 0
    for alerta in alertas:
        detectado = alerta.get("detectedAt")
        if isinstance(detectado, str) and detectado[:10] >= corte_iso:
            total += 1
    return total


class ClienteMapBiomas:
    """Cliente GraphQL sequencial, com lista de permissão e redação.

    ``transporte``/``dormir``/``agora``/``jitter`` são injetáveis só para os
    testes de mecânica (servidor falso local, sem rede e sem dado de produto).
    """

    def __init__(
        self,
        email: str,
        senha: str,
        *,
        endpoint: str = ENDPOINT_OFICIAL,
        user_agent: str = USER_AGENT,
        transporte: httpx.BaseTransport | None = None,
        dormir: Callable[[float], None] = time.sleep,
        agora: Callable[[], float] = time.monotonic,
        jitter: Callable[[], float] = random.random,
        timeout_s: float = 120.0,
    ) -> None:
        self._endpoint = validar_endpoint(endpoint)
        self._email = email
        self._senha = senha
        self._user_agent = user_agent
        self._transporte = transporte
        self._dormir = dormir
        self._agora = agora
        self._jitter = jitter
        self._timeout_s = timeout_s
        self._token: str | None = None
        self._signins = 0
        self._renovacoes = 0
        self._ultima_requisicao_em: float | None = None

    def __repr__(self) -> str:
        return (
            f"ClienteMapBiomas(endpoint={self._endpoint!r}, "
            f"autenticado={self._token is not None}, signins={self._signins})"
        )

    @property
    def signins(self) -> int:
        return self._signins

    @property
    def renovacoes(self) -> int:
        return self._renovacoes

    @property
    def sessao_ativa(self) -> bool:
        return self._token is not None

    def _segredos(self) -> tuple[str, ...]:
        return tuple(s for s in (self._email, self._senha, self._token) if s)

    def _erro(self, texto: Any) -> MapBiomasError:
        return MapBiomasError(redigir_segredos(texto, self._segredos()))

    def _respeitar_pausa(self) -> None:
        if self._ultima_requisicao_em is not None:
            espera = PAUSA_ENTRE_REQUISICOES_S - (
                self._agora() - self._ultima_requisicao_em
            )
            if espera > 0:
                self._dormir(espera)
        self._ultima_requisicao_em = self._agora()

    def _post(self, consulta: str, variaveis: dict[str, Any], *, com_token: bool) -> Any:
        headers = {"User-Agent": self._user_agent, "Content-Type": "application/json"}
        if com_token and self._token:
            headers["Authorization"] = f"Bearer {self._token}"
        corpo = {"query": consulta, "variables": variaveis}
        with httpx.Client(
            timeout=self._timeout_s,
            transport=self._transporte,
            follow_redirects=False,
        ) as cliente_http:
            return cliente_http.post(self._endpoint, json=corpo, headers=headers)

    def _graphql(
        self,
        consulta: str,
        variaveis: dict[str, Any],
        *,
        com_token: bool = True,
        _renovou: bool = False,
    ) -> dict[str, Any]:
        ultimo_status: int | None = None
        for tentativa in range(MAX_TENTATIVAS_HTTP):
            self._respeitar_pausa()
            try:
                resposta = self._post(consulta, variaveis, com_token=com_token)
            except httpx.HTTPError as exc:
                raise self._erro(f"Falha de transporte com a API: {exc}") from None
            ultimo_status = int(resposta.status_code)
            if ultimo_status in (429,) or ultimo_status >= 500:
                if tentativa < MAX_TENTATIVAS_HTTP - 1:
                    self._dormir(float(2**tentativa) + float(self._jitter()))
                    continue
                raise self._erro(
                    f"HTTP {ultimo_status} após {MAX_TENTATIVAS_HTTP} tentativas"
                )
            if ultimo_status == 401 and com_token and not _renovou:
                if self._renovacoes >= 1:
                    raise self._erro("Token expirado e renovação já utilizada")
                self._renovacoes += 1
                self._fazer_signin()
                return self._graphql(
                    consulta, variaveis, com_token=com_token, _renovou=True
                )
            if ultimo_status >= 400:
                raise self._erro(f"HTTP {ultimo_status} da API do MapBiomas Alerta")
            try:
                carga = resposta.json()
            except ValueError:
                raise self._erro("Resposta da API não é JSON válido") from None
            if not isinstance(carga, dict):
                raise self._erro("Resposta da API com formato inesperado")
            erros = carga.get("errors")
            if erros:
                mensagens = "; ".join(
                    str(e.get("message") if isinstance(e, dict) else e) for e in erros
                )
                raise self._erro(f"Erro GraphQL da API: {mensagens}")
            dados = carga.get("data")
            if not isinstance(dados, dict):
                raise self._erro("Resposta da API sem campo data")
            return dados
        raise self._erro(f"HTTP {ultimo_status} após {MAX_TENTATIVAS_HTTP} tentativas")

    def _fazer_signin(self) -> None:
        dados = self._graphql(
            MUTACAO_SIGNIN,
            {"email": self._email, "password": self._senha},
            com_token=False,
        )
        signin = dados.get("signIn")
        token = signin.get("token") if isinstance(signin, dict) else None
        if not isinstance(token, str) or not token:
            raise self._erro("signIn sem token na resposta")
        self._token = token
        self._signins += 1

    def autenticar(self) -> None:
        """Um único signIn por execução (novo signIn invalida o anterior)."""
        if self._token is not None:
            return
        self._fazer_signin()

    def encerrar_sessao(self) -> None:
        """signOut no fim, se houver sessão; limpa o token local sempre."""
        token = self._token
        if token is None:
            return
        try:
            self._graphql(
                MUTACAO_SIGNOUT, {"sessionToken": token}, com_token=True
            )
        finally:
            self._token = None

    def consultar_territorios(self) -> list[dict[str, Any]]:
        dados = self._graphql(QUERY_TERRITORIOS, {})
        bruto = dados.get("territoryOptions")
        if not isinstance(bruto, list):
            raise self._erro("territoryOptions com formato inesperado")
        limpos: list[dict[str, Any]] = []
        for categoria in bruto:
            if not isinstance(categoria, dict):
                continue
            territorios: list[dict[str, Any]] = []
            for item in categoria.get("territories") or []:
                if isinstance(item, dict):
                    territorios.append(
                        {"code": item.get("code"), "name": item.get("name")}
                    )
            limpos.append(
                {
                    "category": categoria.get("category"),
                    "categoryName": categoria.get("categoryName"),
                    "territories": territorios,
                }
            )
        return limpos

    def confirmar_territorio(
        self, territorios: list[dict[str, Any]], territorio_id: int
    ) -> dict[str, Any] | None:
        for categoria in territorios:
            for item in categoria.get("territories") or []:
                if item.get("code") == territorio_id:
                    return {
                        "category": categoria.get("category"),
                        "categoryName": categoria.get("categoryName"),
                        "code": item.get("code"),
                        "name": item.get("name"),
                    }
        return None

    def consultar_ultima_publicacao(self) -> dict[str, Any]:
        dados = self._graphql(QUERY_ULTIMA_PUBLICACAO, {})
        bruto = dados.get("lastAlertPublication")
        if not isinstance(bruto, dict):
            raise self._erro("lastAlertPublication com formato inesperado")
        return {"publishedAt": bruto.get("publishedAt"), "total": bruto.get("total")}

    def consultar_alertas_municipio(
        self,
        *,
        territorio_id: int = TERRITORIO_SORRISO_ID,
        data_inicio: str = DATA_INICIO_PADRAO,
    ) -> tuple[list[dict[str, Any]], dict[str, Any]]:
        """Pagina alerts (ASC, limit 100) até metadata.totalPages."""
        alertas: list[dict[str, Any]] = []
        pagina = 1
        total_paginas = 1
        metadados: dict[str, Any] = {}
        while pagina <= total_paginas:
            variaveis = {
                "territoryIds": [territorio_id],
                "dateType": "PublishedAt",
                "sortField": "ALERT_CODE",
                "sortDirection": "ASC",
                "limit": 100,
                "page": pagina,
                "startDate": data_inicio,
                "statusName": "published",
            }
            dados = self._graphql(QUERY_MUNICIPIO, variaveis)
            bruto = dados.get("alerts")
            if not isinstance(bruto, dict):
                raise self._erro("alerts com formato inesperado")
            meta = bruto.get("metadata")
            if not isinstance(meta, dict):
                raise self._erro("alerts.metadata com formato inesperado")
            if pagina == 1:
                metadados = {c: meta.get(c) for c in CAMPOS_METADATA}
                total = metadados.get("totalCount")
                if isinstance(total, int) and total > LIMITE_ALERTAS_MUNICIPIO:
                    raise MapBiomasLimiteError(
                        f"totalCount do município = {total} acima do teto "
                        f"de {LIMITE_ALERTAS_MUNICIPIO} alertas"
                    )
                total_paginas = int(meta.get("totalPages") or 1)
            colecao = bruto.get("collection")
            if not isinstance(colecao, list):
                raise self._erro("alerts.collection com formato inesperado")
            alertas.extend(validar_alerta(a) for a in colecao)
            pagina += 1
        return alertas, metadados

    def consultar_imovel(self, codigo: str) -> dict[str, Any] | None:
        """ruralProperty por código; None quando a API devolve nulo."""
        if not CAR_RE.fullmatch(codigo):
            raise ValueError("Código do CAR inválido para a consulta")
        dados = self._graphql(QUERY_IMOVEL, {"carCode": codigo})
        bruto = dados.get("ruralProperty")
        if bruto is None:
            return None
        return validar_imovel(bruto)
