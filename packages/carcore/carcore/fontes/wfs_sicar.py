"""WFS SICAR: leitura do snapshot e, ao vivo, GetFeature por código."""

from __future__ import annotations

import json
import ssl
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import httpx

from carcore.codigo import validar_codigo

WFS_BASE = "https://geoserver.car.gov.br/geoserver/sicar/ows"
# Contato público (repo privado não responde 200).
USER_AGENT_DEFAULT = "inovacar/0.1 (+https://prumo-rural.vercel.app)"
CACHE_TTL_S = 24 * 60 * 60
# geoserver.car.gov.br só negocia TLS 1.2 com cifra RSA (AES256-GCM-SHA384).
# Mantém verificação de certificado; só amplia a lista de cifras para esse host.
_SICAR_CIPHERS = "DEFAULT:@SECLEVEL=1"

# Resiliência ao vivo: timeout curto, 1 tentativa, pouco paralelismo.
WFS_TIMEOUT_S = 6.0
# Teto absoluto da consulta (1 byte/4s ~92s não pode prender o worker).
WFS_PRAZO_TOTAL_S = 12.0
WFS_MAX_TENTATIVAS = 1
WFS_MAX_CONCURRENT = 2
CIRCUIT_FALHAS = 5
CIRCUIT_ABERTO_S = 180.0

_lock_host = threading.Lock()
_ultima_req_host: float = 0.0
_slots = threading.BoundedSemaphore(WFS_MAX_CONCURRENT)
_circuit_lock = threading.Lock()
_circuit_falhas = 0
_circuit_aberto_ate = 0.0


class WfsIndisponivelError(RuntimeError):
    """Fonte fora do ar / timeout / 5xx / circuit / fila cheia."""


class WfsLotadoError(WfsIndisponivelError):
    """Mais de WFS_MAX_CONCURRENT consultas ao vivo em andamento."""


class WfsNaoEncontradoError(LookupError):
    """Código válido mas sem feição no WFS."""


def ssl_context_sicar() -> ssl.SSLContext:
    """Contexto TLS só para o geoserver do SICAR (certificado verificado)."""
    ctx = ssl.create_default_context()
    ctx.set_ciphers(_SICAR_CIPHERS)
    return ctx


def reset_resiliencia_para_teste() -> None:
    """Zera ritmo, slots e circuit (só testes)."""
    global _ultima_req_host, _circuit_falhas, _circuit_aberto_ate
    with _lock_host:
        _ultima_req_host = 0.0
    with _circuit_lock:
        _circuit_falhas = 0
        _circuit_aberto_ate = 0.0
    # Drena e recria o semáforo.
    while _slots.acquire(blocking=False):
        pass
    for _ in range(WFS_MAX_CONCURRENT):
        _slots.release()


def _geojson_imoveis_nome(snap_dir: Path) -> str:
    meta_path = snap_dir / "snapshot.json"
    if meta_path.is_file():
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        for rel in meta.get("arquivos") or []:
            if str(rel).endswith("_imoveis.geojson") or str(rel) == "imoveis.geojson":
                return str(rel)
    for nome in ("sorriso_imoveis.geojson", "imoveis.geojson"):
        if (snap_dir / nome).is_file():
            return nome
    raise FileNotFoundError(f"GeoJSON de imóveis ausente em {snap_dir}")


def ler_geojson_snapshot(snap_dir: Path, nome: str | None = None) -> dict[str, Any]:
    rel = nome if nome is not None else _geojson_imoveis_nome(snap_dir)
    path = snap_dir / rel
    return json.loads(path.read_text(encoding="utf-8"))


def features_imoveis(snap_dir: Path) -> list[dict[str, Any]]:
    data = ler_geojson_snapshot(snap_dir)
    return list(data.get("features") or [])


def imoveis_por_municipio(snap_dir: Path, cod_municipio_ibge: str) -> list[dict[str, Any]]:
    """R9: filtra por cod_municipio_ibge do WFS, nunca pelo prefixo do CAR."""
    alvo = str(cod_municipio_ibge)
    out: list[dict[str, Any]] = []
    for feat in features_imoveis(snap_dir):
        props = feat.get("properties") or {}
        if str(props.get("cod_municipio_ibge")) == alvo:
            out.append(
                {
                    "cod_imovel": props.get("cod_imovel"),
                    "uf": props.get("uf"),
                    "cod_municipio_ibge": str(props.get("cod_municipio_ibge")),
                    "status_imovel": props.get("status_imovel"),
                    "condicao": props.get("condicao"),
                    "area_ha": props.get("area"),
                    "m_fiscal": props.get("m_fiscal"),
                    "tipo_imovel": props.get("tipo_imovel"),
                    "dat_criacao": props.get("dat_criacao"),
                    "data_atualizacao": props.get("data_atualizacao"),
                    "municipio": props.get("municipio"),
                    "geometry": feat.get("geometry"),
                }
            )
    return out


def _respeitar_ritmo(min_intervalo_s: float = 1.0) -> None:
    """1 req/s: calcula a espera na trava e dorme fora dela."""
    global _ultima_req_host
    while True:
        with _lock_host:
            agora = time.monotonic()
            espera = min_intervalo_s - (agora - _ultima_req_host)
            if espera <= 0:
                _ultima_req_host = agora
                return
        time.sleep(espera)


def _agora_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _anexar_meta(
    data: dict[str, Any], consultado_em: str, *, stale: bool = False
) -> dict[str, Any]:
    out = dict(data)
    out["prumo"] = {
        "consultado_em": consultado_em,
        "fonte": "SICAR",
        "stale": stale,
    }
    return out


def _desembrulhar_cache(
    wrapped: dict[str, Any], cache_file: Path
) -> tuple[dict[str, Any], str] | None:
    if "geojson" in wrapped:
        consultado = str(wrapped.get("consultado_em") or _agora_iso())
        geo = wrapped["geojson"]
        if isinstance(geo, dict):
            return geo, consultado
    if wrapped.get("type") == "FeatureCollection":
        consultado = datetime.fromtimestamp(
            cache_file.stat().st_mtime, tz=timezone.utc
        ).isoformat()
        return wrapped, consultado
    return None


def _ler_cache(cache_file: Path, *, permitir_vencido: bool = False) -> dict[str, Any] | None:
    if not cache_file.is_file():
        return None
    age = time.time() - cache_file.stat().st_mtime
    vencido = age > CACHE_TTL_S
    if vencido and not permitir_vencido:
        return None
    try:
        wrapped = json.loads(cache_file.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    if not isinstance(wrapped, dict):
        return None
    par = _desembrulhar_cache(wrapped, cache_file)
    if par is None:
        return None
    geo, consultado = par
    return _anexar_meta(geo, consultado, stale=vencido)


def ler_cache_fresco(codigo: str, cache_dir: Path | None) -> dict[str, Any] | None:
    """Hit de cache dentro do TTL — sem rede. None se ausente ou vencido."""
    if not cache_dir:
        return None
    try:
        cod = validar_codigo(codigo)
    except ValueError:
        return None
    return _ler_cache(Path(cache_dir) / f"{cod}.json", permitir_vencido=False)


def _gravar_cache(cache_file: Path, data: dict[str, Any], consultado_em: str) -> None:
    payload = {"consultado_em": consultado_em, "geojson": data}
    cache_file.write_text(
        json.dumps(payload, ensure_ascii=False),
        encoding="utf-8",
    )


def _circuit_aberto() -> bool:
    with _circuit_lock:
        return time.monotonic() < _circuit_aberto_ate


def _circuit_registrar_falha() -> None:
    global _circuit_falhas, _circuit_aberto_ate
    with _circuit_lock:
        _circuit_falhas += 1
        if _circuit_falhas >= CIRCUIT_FALHAS:
            _circuit_aberto_ate = time.monotonic() + CIRCUIT_ABERTO_S


def _circuit_registrar_sucesso() -> None:
    global _circuit_falhas
    with _circuit_lock:
        _circuit_falhas = 0


def _chamar_com_prazo(fn: Any, *, prazo_ate: float) -> Any:
    """Executa fn; se passar do prazo absoluto, TimeoutException (não espera 92s)."""
    box: dict[str, Any] = {}

    def run() -> None:
        try:
            box["ok"] = fn()
        except BaseException as exc:  # noqa: BLE001 — propaga no caller
            box["err"] = exc

    restante = prazo_ate - time.monotonic()
    if restante <= 0:
        raise httpx.TimeoutException("prazo total SICAR esgotado")
    t = threading.Thread(target=run, daemon=True)
    t.start()
    t.join(timeout=restante)
    if t.is_alive():
        raise httpx.TimeoutException("prazo total SICAR esgotado")
    if "err" in box:
        raise box["err"]
    return box["ok"]


def _http_get_feature(
    *,
    params: dict[str, str],
    headers: dict[str, str],
    timeout_s: float,
    http_get: Any | None,
    prazo_ate: float,
) -> Any:
    def _uma_vez() -> Any:
        if http_get is not None:
            return http_get(
                WFS_BASE, params=params, headers=headers, timeout=timeout_s
            )
        with httpx.Client(
            timeout=timeout_s,
            headers=headers,
            verify=ssl_context_sicar(),
        ) as client:
            return client.get(WFS_BASE, params=params)

    return _chamar_com_prazo(_uma_vez, prazo_ate=prazo_ate)


def _corpo_parece_xml_erro(resp: Any) -> bool:
    """HTTP 200 com ExceptionReport/XML do GeoServer ≠ GeoJSON válido."""
    ctype = ""
    try:
        ctype = str((getattr(resp, "headers", None) or {}).get("content-type") or "")
    except Exception:  # noqa: BLE001
        ctype = ""
    if "json" in ctype.lower():
        return False
    texto = ""
    try:
        raw = getattr(resp, "text", None)
        if callable(raw):
            texto = str(raw() or "")
        elif raw is not None:
            texto = str(raw)
        elif hasattr(resp, "content"):
            c = resp.content
            texto = c.decode("utf-8", errors="replace") if isinstance(c, bytes) else str(c)
    except Exception:  # noqa: BLE001
        return "xml" in ctype.lower()
    amostra = texto.lstrip()[:800].lower()
    if not amostra:
        return "xml" in ctype.lower()
    return (
        amostra.startswith("<?xml")
        or "<exceptionreport" in amostra
        or "ows:exception" in amostra
        or ("xml" in ctype.lower() and "featurecollection" not in amostra)
    )


def buscar_ao_vivo(
    codigo: str,
    *,
    cache_dir: Path | None = None,
    cassete: Path | None = None,
    user_agent: str = USER_AGENT_DEFAULT,
    timeout_s: float = WFS_TIMEOUT_S,
    http_get: Any | None = None,
) -> dict[str, Any]:
    """GetFeature WFS 2.0.0 por código. 1 tentativa; ritmo 1 req/s fora da trava."""
    if not (5.0 <= float(timeout_s) <= 8.0):
        timeout_s = WFS_TIMEOUT_S
    cod = validar_codigo(codigo)
    uf = cod[:2].lower()
    prazo_ate = time.monotonic() + WFS_PRAZO_TOTAL_S
    if cassete and cassete.is_file():
        raw = json.loads(cassete.read_text(encoding="utf-8"))
        consultado = _agora_iso()
        if isinstance(raw, dict) and "geojson" in raw:
            consultado = str(raw.get("consultado_em") or consultado)
            geo = raw["geojson"]
            assert isinstance(geo, dict)
            out = _anexar_meta(geo, consultado)
        else:
            out = _anexar_meta(raw, consultado)
        if cache_dir:
            Path(cache_dir).mkdir(parents=True, exist_ok=True)
            _gravar_cache(Path(cache_dir) / f"{cod}.json", out, consultado)
        return out

    cache_file: Path | None = None
    if cache_dir:
        cache_dir = Path(cache_dir)
        cache_dir.mkdir(parents=True, exist_ok=True)
        cache_file = cache_dir / f"{cod}.json"
        hit = _ler_cache(cache_file, permitir_vencido=False)
        if hit is not None:
            return hit

    if _circuit_aberto():
        if cache_file is not None:
            stale = _ler_cache(cache_file, permitir_vencido=True)
            if stale is not None:
                return stale
        raise WfsIndisponivelError(f"WFS SICAR circuit aberto para {cod}")

    if not _slots.acquire(blocking=False):
        if cache_file is not None:
            stale = _ler_cache(cache_file, permitir_vencido=True)
            if stale is not None:
                return stale
        raise WfsLotadoError(f"WFS SICAR lotado para {cod}")

    try:
        layer = f"sicar:sicar_imoveis_{uf}"
        cql = f"cod_imovel='{cod}'"
        params = {
            "service": "WFS",
            "version": "2.0.0",
            "request": "GetFeature",
            "typeNames": layer,
            "outputFormat": "application/json",
            "srsName": "EPSG:4674",
            "cql_filter": cql,
        }
        headers = {"User-Agent": user_agent}
        ultimo_erro: Exception | None = None

        for tentativa in range(WFS_MAX_TENTATIVAS):
            _respeitar_ritmo(1.0)
            try:
                resp = _http_get_feature(
                    params=params,
                    headers=headers,
                    timeout_s=timeout_s,
                    http_get=http_get,
                    prazo_ate=prazo_ate,
                )
                status = resp.status_code
                if status in {400, 404}:
                    raise WfsNaoEncontradoError(
                        f"WFS rejeitou a consulta ({status}) para {cod}"
                        if status == 400
                        else cod
                    )
                if status in {408, 429} or status >= 500:
                    raise httpx.HTTPStatusError(
                        f"HTTP {status}",
                        request=resp.request,
                        response=resp,
                    )
                if 400 <= status < 500:
                    raise WfsIndisponivelError(
                        f"WFS SICAR indisponível ({status}) para {cod}"
                    )
                if _corpo_parece_xml_erro(resp):
                    raise httpx.HTTPStatusError(
                        f"WFS SICAR XML de erro (HTTP {status}) para {cod}",
                        request=getattr(resp, "request", None) or SimpleNamespace(),
                        response=resp,
                    )
                try:
                    data = resp.json()
                except Exception as exc:
                    if _corpo_parece_xml_erro(resp):
                        raise httpx.HTTPStatusError(
                            f"WFS SICAR XML de erro para {cod}",
                            request=getattr(resp, "request", None) or SimpleNamespace(),
                            response=resp,
                        ) from exc
                    raise WfsIndisponivelError(
                        f"WFS SICAR resposta inválida para {cod}"
                    ) from exc
                consultado = _agora_iso()
                if cache_file is not None:
                    _gravar_cache(cache_file, data, consultado)
                _circuit_registrar_sucesso()
                return _anexar_meta(data, consultado)
            except WfsNaoEncontradoError:
                raise
            except WfsIndisponivelError:
                raise
            except (httpx.TimeoutException, httpx.HTTPStatusError, httpx.TransportError) as exc:
                ultimo_erro = exc
                if tentativa < WFS_MAX_TENTATIVAS - 1:
                    time.sleep(2**tentativa)
                continue

        _circuit_registrar_falha()
        if cache_file is not None:
            stale = _ler_cache(cache_file, permitir_vencido=True)
            if stale is not None:
                return stale
        raise WfsIndisponivelError(f"WFS SICAR indisponível para {cod}: {ultimo_erro}")
    finally:
        _slots.release()
