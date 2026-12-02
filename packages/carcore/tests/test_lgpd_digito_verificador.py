"""LGPD: CPF/CNPJ válidos por dígito verificador, regex de bordas estritas."""

from __future__ import annotations

import json
from pathlib import Path

from carcore.lgpd import cnpj_valido, cpf_valido, encontrar_cpf_cnpj_em_textos

SNAPSHOT = Path(__file__).resolve().parents[3] / "data" / "snapshots" / "2026-11-18"


def _cpf_controle() -> str:
    """Gera CPF válido só para o teste (não é dado de pessoa real do snapshot)."""
    base = "390533447"
    def dv(digs: str, pesos: range) -> str:
        soma = sum(int(d) * p for d, p in zip(digs, pesos, strict=True))
        r = (soma * 10) % 11
        return "0" if r == 10 else str(r)
    d1 = dv(base, range(10, 1, -1))
    d2 = dv(base + d1, range(11, 1, -1))
    return base + d1 + d2


def test_controle_positivo_detecta_cpf_gerado() -> None:
    cpf = _cpf_controle()
    assert cpf_valido(cpf)
    texto = f"documento {cpf[:3]}.{cpf[3:6]}.{cpf[6:9]}-{cpf[9:]} anexado"
    achados = encontrar_cpf_cnpj_em_textos([texto])
    assert achados, "controle positivo deveria acusar CPF válido"


def test_zero_cpf_cnpj_no_snapshot_ibama() -> None:
    path = SNAPSHOT / "ibama_embargos_sorriso_lista_permitida.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    textos: list[str] = []
    for reg in data:
        for k, v in reg.items():
            # só campos de texto (não coordenadas nem geometria WKT numérica pura)
            if k in {
                "NUM_LATITUDE_TAD",
                "NUM_LONGITUDE_TAD",
                "QTD_AREA_EMBARGADA",
                "GEOM_AREA_EMBARGADA",
            }:
                continue
            if v is not None:
                textos.append(str(v))
    achados = encontrar_cpf_cnpj_em_textos(textos)
    assert achados == [], f"CPF/CNPJ válido no snapshot: {achados}"


def test_nao_pega_codigo_car_nem_decimal() -> None:
    car = "MT-5107925-B42AC82FA038429784D951181704FC1A"
    assert encontrar_cpf_cnpj_em_textos([car]) == []
    assert encontrar_cpf_cnpj_em_textos(["area 12.345678901 ha"]) == []


def _cnpj_controle() -> str:
    base = "042520110001"
    pesos1 = [5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]
    pesos2 = [6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]

    def dv(digs: str, pesos: list[int]) -> str:
        soma = sum(int(d) * p for d, p in zip(digs, pesos, strict=True))
        r = soma % 11
        return "0" if r < 2 else str(11 - r)

    d1 = dv(base, pesos1)
    d2 = dv(base + d1, pesos2)
    return base + d1 + d2


def test_controle_positivo_cnpj() -> None:
    cnpj = _cnpj_controle()
    assert cnpj_valido(cnpj)
    assert encontrar_cpf_cnpj_em_textos([f"CNPJ {cnpj}"])
    assert not cnpj_valido("00000000000000")


def test_coordenada_com_pontuacao_mista_nao_e_cnpj() -> None:
    """geometryWkt do MapBiomas: -55.712310178612 tem DV de CNPJ por acaso."""
    coord = "-55.712310178612"
    assert cnpj_valido(coord)  # a coincidência é real
    assert encontrar_cpf_cnpj_em_textos([f"POLYGON(({coord} -12.9))"]) == []


def test_formatos_coerentes_continuam_detectados() -> None:
    cpf = _cpf_controle()
    cnpj = _cnpj_controle()
    for texto in (
        cpf,
        f"{cpf[:9]}-{cpf[9:]}",
        f"{cpf[:3]}.{cpf[3:6]}.{cpf[6:9]}-{cpf[9:]}",
        cnpj,
        f"{cnpj[:2]}.{cnpj[2:5]}.{cnpj[5:8]}/{cnpj[8:12]}-{cnpj[12:]}",
        f"{cnpj[:8]}/{cnpj[8:12]}-{cnpj[12:]}",
        f"{cnpj[:12]}-{cnpj[12:]}",
    ):
        assert encontrar_cpf_cnpj_em_textos([f"doc {texto} fim"]), texto
