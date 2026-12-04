"""Medidor de economia: bytes da resposta vs. download da base nacional.

A referência é medida, não estimada: o CSV nacional de temas
ambientais do Sicar (dados.gov.br) tinha **3.594.760.858 bytes**
(≈ 3,59 GB) no cabeçalho HTTP da fonte oficial em 03/12/2026
(``Content-Length``; ficheiro republicado em 17/11/2026). É o
ficheiro que hoje seria preciso baixar para responder, fora da
Terralens, a perguntas sobre os temas ambientais dos imóveis — o
resultado esperado nº 2 do Desafio 3 é reduzir exatamente esse
tráfego. A data viaja na resposta para a frase nunca ficar órfã;
quando a fonte republicar, mede-se de novo e atualiza-se aqui.
"""

from __future__ import annotations

from typing import Any

REFERENCIA_DOWNLOAD = {
    "descricao": "CSV nacional de temas ambientais do Sicar (dados.gov.br)",
    "bytes": 3594760858,
    "fonte": (
        "https://ns-fastopsmfs-prod-sp.s3-sp-govcloud.dataprev.gov.br/"
        "gcc-bucket-ap1413-dados-abertos-bucket-dados-abertos-prd-sp/"
        "sicar/D.DLK.FRM.000.TEMAS_AMBIENTAIS.CSV"
    ),
    "medido_em": "03/12/2026",
}


def com_medidor(resultado: dict[str, Any]) -> dict[str, Any]:
    """Junta a referência de download nacional ao resultado da consulta.

    O tamanho da própria resposta (`bytes`) é acrescentado pela
    camada HTTP em `_resposta`; aqui só entra a referência medida.
    """
    saida = dict(resultado)
    saida["referencia_download_nacional"] = dict(REFERENCIA_DOWNLOAD)
    return saida
