"""R11: campo ausente / ilegível; camada de reserva legal que existir."""

from __future__ import annotations

from typing import Any

from carcore.util import campo_ausente

# Ordem de preferência quando mais de uma área de RL existir na fonte.
CAMADAS_RL = (
    "arl_aprovada_nao_averbada",
    "arl_averbada",
    "arl_proposta",
)

# Rótulo WFS/Consulta Pública → nome oficial da camada (legenda).
_ROTULO_RL_PARA_CAMADA = {
    "reserva legal aprovada e não averbada": "arl_aprovada_nao_averbada",
    "reserva legal aprovada e nao averbada": "arl_aprovada_nao_averbada",
    "reserva legal averbada": "arl_averbada",
    "reserva legal proposta": "arl_proposta",
}

# Chaves Temas (área) → nome oficial da camada.
_AREA_RL_PARA_CAMADA = {
    "area_reserva_legal_aprovada_nao_averbada": "arl_aprovada_nao_averbada",
    "area_reserva_legal_averbada": "arl_averbada",
    "area_reserva_legal_proposta": "arl_proposta",
}


def valor_r11(valor: Any) -> Any:
    """Vazio → «não informado»; ilegível → «não informado na fonte»; 0 permanece 0."""
    if valor == 0 or valor == 0.0:
        return valor
    return campo_ausente(valor)


def _camada_de_rotulo(rotulo: str) -> str | None:
    chave = " ".join(str(rotulo).strip().lower().split())
    return _ROTULO_RL_PARA_CAMADA.get(chave)


def camada_reserva_legal(atributos: dict[str, Any]) -> str | None:
    """Nome oficial da RL que existir (no B42: arl_aprovada_nao_averbada)."""
    # 1) Rótulo em temas_ambientais / camada / tema
    for chave in ("temas_ambientais", "camada", "tema", "nome"):
        bruto = atributos.get(chave)
        if bruto is None or bruto == "":
            continue
        mapeado = _camada_de_rotulo(str(bruto))
        if mapeado:
            return mapeado

    # 2) Áreas do CSV Temas
    for chave, camada in _AREA_RL_PARA_CAMADA.items():
        bruto = atributos.get(chave)
        if bruto is None or bruto == "":
            continue
        try:
            float(str(bruto).replace(",", "."))
            return camada
        except ValueError:
            if str(bruto).startswith("[Ljava.lang.String;@"):
                return camada
    return None


def camada_rl_nas_features(features: list[dict[str, Any]]) -> str | None:
    """Percorre feições GeoJSON e devolve a RL oficial que existir."""
    for feat in features:
        props = feat.get("properties") or feat
        camada = camada_reserva_legal(props if isinstance(props, dict) else {})
        if camada:
            return camada
    return None
