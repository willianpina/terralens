"""S06 tela: /terralens servida pela API (mesma origem), painel d3-3.

A página é estática e fiel à tela aprovada; nenhum número de referência
pode estar escrito nela — tudo vem de /v1/municipios/{ibge}/resumo.
"""

from __future__ import annotations

import importlib.util
import re
from pathlib import Path
from typing import Any

import app.main as main_mod
import duckdb
import pytest
from app.main import create_app
from fastapi.testclient import TestClient

_spec = importlib.util.spec_from_file_location(
    "banco_sem_geometria",
    Path(__file__).resolve().parents[3]
    / "packages"
    / "carcore"
    / "tests"
    / "banco_sem_geometria.py",
)
assert _spec is not None and _spec.loader is not None
_banco = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_banco)


@pytest.fixture(scope="module")
def cliente():
    con = _banco.construir_banco()
    app = create_app(con)
    with TestClient(app) as c:
        yield c
    con.close()


def test_tela_servida_na_mesma_origem(cliente: TestClient) -> None:
    r = cliente.get("/terralens/")
    assert r.status_code == 200, r.text
    assert "TERRALENS" in r.text
    assert "Painel municipal" in r.text
    # O aviso fixo está na página mesmo antes de carregar os dados.
    assert "Não é parecer nem decisão do órgão ambiental" in r.text


def test_tela_busca_os_numeros_na_api(cliente: TestClient) -> None:
    r = cliente.get("/terralens/")
    assert r.status_code == 200
    # A página pede o resumo ao vivo; os valores de referência não estão
    # escritos nela (placeholders até a resposta chegar).
    assert "/v1/municipios/5107925/resumo" in r.text
    assert "2.897" not in r.text
    assert "9.111" not in r.text
    assert "1.138" not in r.text


PEDIDO_PENDENTES_2026 = {
    "cod_municipio_ibge": ["5107925"],
    "condicao_grupo": "analisado_com_pendencias",
    "condicao_alterada_de": "2026-01-01",
    "condicao_alterada_ate": "2026-12-31",
}


class _TradutorFalso:
    """Tradutor determinístico: devolve sempre o filtro dado."""

    def __init__(self, resposta: dict[str, Any]) -> None:
        self.resposta = resposta

    def traduzir(self, pergunta: str) -> dict[str, Any]:
        return dict(self.resposta)


def test_tela_consulta_servida_com_os_elementos_da_d3_1(cliente: TestClient) -> None:
    r = cliente.get("/terralens/consulta.html")
    assert r.status_code == 200, r.text
    assert "TERRALENS" in r.text
    assert "Consulta inteligente" in r.text
    # Aviso fixo visível mesmo antes de qualquer resposta da API.
    assert "Não é parecer nem decisão do órgão ambiental" in r.text
    # Pergunta, filtro confirmado, resultados e mapa da tela aprovada.
    for elemento in (
        'id="pergunta"',
        'id="btn-perguntar"',
        'id="chips-filtro"',
        'id="consulta-explicada"',
        'id="k-imoveis"',
        'id="k-area"',
        'id="k-perfil"',
        'id="resultados"',
        'id="mapa"',
        'id="btn-csv"',
        'id="form-estruturado"',
        'id="filtros-estruturados"',
    ):
        assert elemento in r.text, elemento
    # A página fala com os três endpoints, na mesma origem.
    assert "/v1/perguntar" in r.text
    assert "/v1/consultas" in r.text
    assert "/v1/mapa" in r.text
    # Degradação desenhada: sem geometria, a tabela continua a mandar.
    assert "geometria indisponível neste ambiente" in r.text
    assert "não consegui traduzir" in r.text


def test_navegacao_painel_consulta_nas_duas_paginas(cliente: TestClient) -> None:
    painel = cliente.get("/terralens/")
    consulta = cliente.get("/terralens/consulta.html")
    for pagina in (painel.text, consulta.text):
        assert 'href="/terralens/"' in pagina
        assert 'href="/terralens/consulta.html"' in pagina
    assert 'href="/terralens/" aria-current="page"' in painel.text
    assert 'href="/terralens/consulta.html" aria-current="page"' in consulta.text


def test_tela_consulta_sem_numeros_de_referencia(cliente: TestClient) -> None:
    r = cliente.get("/terralens/consulta.html")
    assert r.status_code == 200
    # Nenhum número de referência escrito na página: tudo vem da API.
    for proibido in ("2.897", "9.111", "1.138", "89/3/2"):
        assert proibido not in r.text, proibido
    assert not re.search(r"\b94\b", r.text)


def test_pergunta_com_tradutor_falso_devolve_os_resultados_da_tela() -> None:
    """Aceitação d3-1: pergunta -> filtro visível -> resultados ao vivo."""
    con = _banco.construir_banco()
    try:
        app = create_app(con, tradutor=_TradutorFalso(PEDIDO_PENDENTES_2026))
        with TestClient(app) as cliente_falso:
            r = cliente_falso.post(
                "/v1/perguntar",
                json={"pergunta": "quais imóveis pendentes em Sorriso mudaram em 2026?"},
            )
            assert r.status_code == 200, r.text
            corpo = r.json()
            # Os mesmos números que a página mostra em KPIs e chips.
            assert corpo["n_resultados"] == 94
            assert corpo["area_declarada_ha"] == pytest.approx(9111.69, abs=0.01)
            perfil = corpo["perfil_modulos_fiscais"]
            assert (perfil["ate_4"], perfil["de_4_a_15"], perfil["acima_de_15"]) == (89, 3, 2)
            assert corpo["filtro_normalizado"]["condicao_grupo"] == "analisado_com_pendencias"
            assert corpo["consulta_explicada"]
            assert len(corpo["linhas"]) == 94
    finally:
        con.close()


def test_mapa_degradado_sem_spatial_503_e_restantes_vivos(cliente: TestClient) -> None:
    # O banco de teste não tem geometria: neste ambiente o mapa degrada.
    r = cliente.post("/v1/mapa", json=PEDIDO_PENDENTES_2026)
    assert r.status_code == 503, r.text
    assert "geometria indisponível neste ambiente" in r.json()["detail"]

    # Nunca 500 e nunca mapa fingido: a consulta e o painel continuam.
    r_consulta = cliente.post("/v1/consultas", json=PEDIDO_PENDENTES_2026)
    assert r_consulta.status_code == 200
    assert r_consulta.json()["n_resultados"] == 94
    r_resumo = cliente.get("/v1/municipios/5107925/resumo")
    assert r_resumo.status_code == 200
    assert r_resumo.json()["wfs_imoveis"] == 2897
    assert cliente.get("/terralens/consulta.html").status_code == 200


def test_mapa_indisponivel_fica_memorizado(monkeypatch: pytest.MonkeyPatch) -> None:
    """Sem geometria neste ambiente, o `LOAD spatial` tenta-se uma vez.

    No Windows, cada tentativa pode abrir a janela de erro do sistema
    sobre a DLL bloqueada; a API lembra a falha e responde 503 sem
    voltar a tentar neste processo.
    """
    con = _banco.construir_banco()
    try:
        app = create_app(con)
        chamadas = {"n": 0}

        def geometrias_em_falha(con_: Any, codigos: list[str]) -> dict[str, Any]:
            chamadas["n"] += 1
            raise duckdb.Error("extensão spatial bloqueada neste ambiente")

        monkeypatch.setattr(main_mod, "geometrias_dos_imoveis", geometrias_em_falha)
        with TestClient(app) as cliente_mapa:
            r1 = cliente_mapa.post("/v1/mapa", json=PEDIDO_PENDENTES_2026)
            r2 = cliente_mapa.post("/v1/mapa", json=PEDIDO_PENDENTES_2026)
        assert r1.status_code == 503
        assert r2.status_code == 503
        assert chamadas["n"] == 1
    finally:
        con.close()


def test_mapa_filtro_invalido_422(cliente: TestClient) -> None:
    r = cliente.post("/v1/mapa", json={"campo_que_nao_existe": 1})
    assert r.status_code == 422


def test_mapa_monta_feature_collection_do_resultado(
    cliente: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Montagem do GeoJSON sem spatial: geometrias injetadas no motor.

    A prova real com `ST_AsGeoJSON` é o teste `spatial` do carcore (CI);
    aqui prova-se que o endpoint só desenha imóveis devolvidos pela
    consulta e que conta/avisa truncagem e falta de geometria.
    """
    poligono = {
        "type": "Polygon",
        "coordinates": [[[0.0, 0.0], [1.0, 0.0], [1.0, 1.0], [0.0, 0.0]]],
    }

    def geometrias_falsas(con: Any, codigos: list[str]) -> dict[str, Any]:
        # Só os dois primeiros devolvidos têm geometria neste cenário.
        return {cod: poligono for cod in codigos[:2]}

    monkeypatch.setattr(main_mod, "geometrias_dos_imoveis", geometrias_falsas)
    # A app partilhada pode já ter memorizado a indisponibilidade da
    # geometria (teste da degradação); este cenário injeta geometrias.
    cliente.app.state.mapa_indisponivel = False

    pedido = {**PEDIDO_PENDENTES_2026, "limite": 3}
    devolvidos = cliente.post("/v1/consultas", json=pedido).json()["linhas"]
    codigos_devolvidos = [linha["cod_imovel"] for linha in devolvidos]

    r = cliente.post("/v1/mapa", json=pedido)
    assert r.status_code == 200, r.text
    corpo = r.json()
    assert corpo["type"] == "FeatureCollection"
    assert corpo["n_resultados"] == 94
    assert corpo["n_devolvidos"] == 3
    assert corpo["n_geometrias"] == 2
    assert corpo["truncado"] is True
    codigos_mapa = [f["properties"]["cod_imovel"] for f in corpo["features"]]
    assert codigos_mapa == codigos_devolvidos[:2]
    # Nenhuma geometria de imóvel fora do resultado.
    assert set(codigos_mapa) <= set(codigos_devolvidos)
    assert all(f["type"] == "Feature" for f in corpo["features"])
    assert all(f["geometry"] == poligono for f in corpo["features"])
    assert any("Mapa limitado aos 3 imóveis" in a for a in corpo["avisos"])
    assert any("Geometria não informada para 1" in a for a in corpo["avisos"])


def test_tela_triagem_servida_com_os_elementos_da_d3_2(cliente: TestClient) -> None:
    r = cliente.get("/terralens/triagem.html")
    assert r.status_code == 200, r.text
    assert "TERRALENS" in r.text
    assert "Triagem em lote" in r.text
    assert "Fatos públicos, imóvel a imóvel" in r.text
    # Aviso fixo visível mesmo antes de qualquer resposta da API.
    assert "Não é parecer nem decisão do órgão ambiental" in r.text
    # Lote, rastreabilidade, dicionário, limites e exportação da d3-2.
    for elemento in (
        'id="lote-tabela"',
        'id="lote-body"',
        'id="rastreabilidade"',
        'id="btn-exportar"',
        'id="chip-lote"',
        'id="fontes"',
    ):
        assert elemento in r.text, elemento
    assert "/v1/triagem" in r.text
    # A regra do modelo está escrita na página: sem score.
    assert "Sem score de conformidade" in r.text


def test_navegacao_inclui_triagem_nas_tres_paginas(cliente: TestClient) -> None:
    for url in ("/terralens/", "/terralens/consulta.html", "/terralens/triagem.html"):
        pagina = cliente.get(url).text
        assert 'href="/terralens/triagem.html"' in pagina, url
    triagem = cliente.get("/terralens/triagem.html").text
    assert 'href="/terralens/triagem.html" aria-current="page"' in triagem


def test_tela_admin_servida_com_a_escolha_do_tradutor(cliente: TestClient) -> None:
    r = cliente.get("/terralens/admin.html")
    assert r.status_code == 200, r.text
    assert "TERRALENS" in r.text
    assert "Administração" in r.text
    # Os dois fornecedores e os controlos da escolha estão na página.
    for elemento in (
        'id="form-tradutor"',
        'id="rad-maritaca"',
        'id="rad-ollama"',
        'id="sel-modelo-maritaca"',
        'id="inp-modelo-ollama"',
        'id="btn-guardar"',
        'id="btn-guardar-testar"',
        'id="chave-estado"',
        'id="teste-resultado"',
        'id="inp-chave-maritaca"',
        'id="btn-chave-guardar"',
        'id="btn-chave-remover"',
        'id="chave-nota"',
    ):
        assert elemento in r.text, elemento
    assert "Maritaca AI" in r.text
    assert "Ollama (local)" in r.text
    assert "/v1/admin/tradutor" in r.text
    # A chave lança-se num campo de palavra-passe, nunca pré-preenchido.
    assert 'type="password"' in r.text
    # Sem ruído técnico: nada de caminhos de ficheiros nem painéis de
    # estado redundantes — o estado lê-se no próprio formulário.
    assert "Guardado em" not in r.text
    assert "terralens-config" not in r.text
    assert "O que muda com cada fornecedor" not in r.text
    # A área diz com todas as letras que não tem login.
    assert "Área sem autenticação" in r.text


def test_navegacao_inclui_admin_nas_quatro_paginas(cliente: TestClient) -> None:
    for url in (
        "/terralens/",
        "/terralens/consulta.html",
        "/terralens/triagem.html",
        "/terralens/admin.html",
    ):
        pagina = cliente.get(url).text
        assert 'href="/terralens/admin.html"' in pagina, url
    admin = cliente.get("/terralens/admin.html").text
    assert 'href="/terralens/admin.html" aria-current="page"' in admin


def test_tela_triagem_sem_numeros_de_referencia(cliente: TestClient) -> None:
    r = cliente.get("/terralens/triagem.html")
    assert r.status_code == 200
    # Nem códigos do lote nem valores do modelo escrito à mão: a página
    # só mostra o que /v1/triagem devolver.
    for proibido in ("5107925", "B42AC82F", "86.5891", "7.244", "991.5942"):
        assert proibido not in r.text, proibido


def test_resumo_http_traz_distribuicao_e_serie(cliente: TestClient) -> None:
    corpo = cliente.get("/v1/municipios/5107925/resumo").json()
    distribuicao = {d["condicao"]: d["imoveis"] for d in corpo["condicao_distribuicao"]}
    assert distribuicao["Aguardando análise"] == 1138
    assert sum(distribuicao.values()) == 2897
    serie = corpo["ultima_mudanca_mensal_2026"]
    assert [s["total"] for s in serie] == [60, 18, 29, 188, 60, 52, 42, 40, 45, 41, 37, 0]
    assert sum(s["com_pendencias"] for s in serie) == 94
