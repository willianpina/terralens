"""Checagens LGPD: colunas IBAMA e CPF/CNPJ com dígito verificador."""

from __future__ import annotations

import re
from collections.abc import Iterable

from carcore.fontes.ibama import COLUNAS_PERMITIDAS

# Bordas estritas: não pegar códigos de CAR nem decimais colados.
# Formatação coerente: toda pontuada, só com o traço final, ou só dígitos.
# Pontuação mista (ex.: coordenada "-55.712310178612") não é documento.
_CPF_RE = re.compile(
    r"(?<![0-9A-Fa-f.])"
    r"(\d{3}\.\d{3}\.\d{3}-\d{2}|\d{9}-\d{2}|\d{11})"
    r"(?![0-9A-Fa-f.])"
)
_CNPJ_RE = re.compile(
    r"(?<![0-9A-Fa-f.])"
    r"(\d{2}\.\d{3}\.\d{3}/\d{4}-\d{2}|\d{8}/\d{4}-\d{2}|\d{12}-\d{2}|\d{14})"
    r"(?![0-9A-Fa-f.])"
)


def _digitos(valor: str) -> str:
    return re.sub(r"\D", "", valor)


def cpf_valido(valor: str) -> bool:
    d = _digitos(valor)
    if len(d) != 11 or d == d[0] * 11:
        return False
    soma = sum(int(d[i]) * (10 - i) for i in range(9))
    r = (soma * 10) % 11
    if r == 10:
        r = 0
    if r != int(d[9]):
        return False
    soma = sum(int(d[i]) * (11 - i) for i in range(10))
    r = (soma * 10) % 11
    if r == 10:
        r = 0
    return r == int(d[10])


def cnpj_valido(valor: str) -> bool:
    d = _digitos(valor)
    if len(d) != 14 or d == d[0] * 14:
        return False
    pesos1 = [5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]
    pesos2 = [6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]
    soma = sum(int(d[i]) * pesos1[i] for i in range(12))
    r = soma % 11
    dig1 = 0 if r < 2 else 11 - r
    if dig1 != int(d[12]):
        return False
    soma = sum(int(d[i]) * pesos2[i] for i in range(13))
    r = soma % 11
    dig2 = 0 if r < 2 else 11 - r
    return dig2 == int(d[13])


def encontrar_cpf_cnpj_em_textos(textos: Iterable[str]) -> list[str]:
    achados: list[str] = []
    for texto in textos:
        if texto is None:
            continue
        s = str(texto)
        for m in _CPF_RE.finditer(s):
            if cpf_valido(m.group(1)):
                achados.append(m.group(1))
        for m in _CNPJ_RE.finditer(s):
            if cnpj_valido(m.group(1)):
                achados.append(m.group(1))
    return achados


def colunas_embargo_ok(colunas: Iterable[str]) -> bool:
    return set(colunas) <= set(COLUNAS_PERMITIDAS)
