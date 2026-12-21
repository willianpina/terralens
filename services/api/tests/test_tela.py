"""S06 tela: /terralens servida pela API (mesma origem), painel d3-3.

A página é estática e fiel à tela aprovada; nenhum número de referência
pode estar escrito nela — tudo vem de /v1/municipios/{ibge}/resumo.
"""

from __future__ import annotations

import importlib.util
import json
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import duckdb
import pytest
from fastapi.testclient import TestClient

import app.main as main_mod
from app.main import create_app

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
    assert "Área de preservação permanente a recompor" in r.text


_REDUCED_MOTION_CSS = "@media (prefers-reduced-motion:reduce)"


def test_scroll_hbar_js_referenciado_e_http_200(cliente: TestClient) -> None:
    """Barra horizontal custom: script estático referenciado e servido pela API."""
    for url in ("/terralens/consulta.html", "/terralens/triagem.html"):
        html = cliente.get(url).text
        assert 'src="/terralens/assets/scroll-hbar.js"' in html, url
    js = cliente.get("/terralens/assets/scroll-hbar.js")
    assert js.status_code == 200, js.text
    assert "function ligarBarraScrollHorizontal" in js.text


def test_tabela_triagem_focavel_para_scroll_teclado(cliente: TestClient) -> None:
    """REQ-11: região rolável da triagem (d3-2) acessível por teclado — complemento ao axe.

    Prova de mutação: remover ``tabindex="0"`` da região horizontal faz ``npm run test:axe`` falhar.
    """
    html = cliente.get("/terralens/triagem.html").text
    assert 'class="tabela-hscroll" tabindex="0" role="region"' in html
    assert 'aria-label="Rolagem horizontal da tabela de triagem"' in html


def test_pagina_acessibilidade_e_links_no_rodape(cliente: TestClient) -> None:
    """REQ-10: declaração WCAG 2.2 AA e link no rail das três telas d3.

    Prova de mutação: remover o link ``acessibilidade.html`` do rail faz falhar aqui.
    """
    pagina = cliente.get("/terralens/acessibilidade.html")
    assert pagina.status_code == 200, pagina.text
    texto_a11y = pagina.text
    assert "WCAG 2.2" in texto_a11y and "nível AA" in texto_a11y
    assert "Desafio 3" not in texto_a11y
    assert "InovaCAR" not in texto_a11y
    assert "telas públicas desta vitrine" in texto_a11y
    assert "docs/acessibilidade.md" in texto_a11y
    assert "test_tela.py" not in texto_a11y
    assert "reflow-320" not in texto_a11y
    assert "não é parecer" in texto_a11y
    assert "Limites do que esta vitrine mostra" in texto_a11y
    assert "Reportar barreiras" in texto_a11y
    assert 'id="lista-fontes"' in texto_a11y
    assert 'id="fontes-titulo"' in texto_a11y
    assert "/v1/fontes" in texto_a11y
    assert 'id="conteudo"' in texto_a11y
    link_rail = 'href="/terralens/acessibilidade.html" class="fim"'
    assert 'aria-label="Acessibilidade"' in pagina.text
    assert link_rail in pagina.text
    for url in ("/terralens/", "/terralens/consulta.html", "/terralens/triagem.html"):
        html = cliente.get(url).text
        assert link_rail in html, url
        assert 'href="/terralens/acessibilidade.html">Acessibilidade (WCAG 2.2 AA)</a>' not in html


def test_reflow_320_css_nas_tres_telas_d3(cliente: TestClient) -> None:
    """REQ-09: media query 320px evita overflow horizontal na página.

    Prova de mutação: apagar o bloco ``/* REQ-09 reflow 320 */`` faz falhar aqui.
    Playwright complementa em ``services/api/e2e/reflow-320.spec.ts``.
    """
    for url in (
        "/terralens/",
        "/terralens/consulta.html",
        "/terralens/triagem.html",
        "/terralens/acessibilidade.html",
    ):
        html = cliente.get(url).text
        assert "/* REQ-09 reflow 320 */" in html, url
        assert "@media (max-width:320px)" in html, url


def test_mapa_zoom_acessivel_por_teclado_na_consulta(cliente: TestClient) -> None:
    """REQ-08: botões +/− focáveis, com nome acessível e Enter/Espaço.

    Prova de mutação: remover ``ligarBotaoZoomMapa`` ou o listener keydown faz falhar.
    """
    html = cliente.get("/terralens/consulta.html").text
    assert 'id="mapa-btn-mais"' in html
    assert 'id="mapa-btn-menos"' in html
    assert 'aria-label="Aproximar"' in html
    assert 'aria-label="Afastar"' in html
    assert 'role="group" aria-label="Zoom do mapa"' in html
    assert "ligarBotaoZoomMapa" in html
    assert 'e.key !== "Enter" && e.key !== " "' in html
    assert "zoomMapaAproximar" in html and "zoomMapaAfastar" in html


def test_prefers_reduced_motion_nas_tres_telas_d3(cliente: TestClient) -> None:
    """REQ-07: bloco @media nas três páginas d3.

    Prova de mutação: apagar o bloco de uma página faz falhar aqui.
    """
    for url in ("/terralens/", "/terralens/consulta.html", "/terralens/triagem.html"):
        html = cliente.get(url).text
        assert _REDUCED_MOTION_CSS in html, url
        assert "scroll-behavior:auto!important" in html, url


def test_skip_para_conteudo_nas_tres_telas_d3(cliente: TestClient) -> None:
    """Link de salto (REQ-06): igual em painel, consulta e triagem.

    Prova de mutação: remover ``class="skip"`` do painel faz falhar aqui.
    """
    for url in ("/terralens/", "/terralens/consulta.html", "/terralens/triagem.html"):
        html = cliente.get(url).text
        assert '<a class="skip" href="#conteudo">Ir para o conteúdo</a>' in html, url
        assert 'id="conteudo"' in html, url


def test_tela_busca_os_numeros_na_api(cliente: TestClient) -> None:
    r = cliente.get("/terralens/")
    assert r.status_code == 200
    # A página pede o resumo ao vivo; os valores de referência não estão
    # escritos nela (placeholders até a resposta chegar).
    assert "/v1/municipios" in r.text
    assert 'id="sel-municipio"' in r.text
    assert "carregarCatalogoMunicipios" in r.text
    assert "2.897" not in r.text
    assert "9.111" not in r.text
    assert "1.138" not in r.text
    # Mapa municipal amostra A: pede /v1/mapa; sem placeholder “fase seguinte”.
    assert "/v1/mapa" in r.text
    assert 'id="mapa"' in r.text
    assert 'id="mapa-estado"' in r.text
    assert "fase seguinte" not in r.text.lower()
    assert "limite: 1000" in r.text  # amostra no teto vigente
    assert "mapbiomas.citacao" in r.text or "d.mapbiomas.citacao" in r.text
    assert "não consultado neste município" in r.text  # ramo sem cobertura
    assert 'id="ibama-termos"' in r.text
    assert 'id="mapa-legenda"' in r.text
    assert "Indício a partir de bases públicas" in r.text
    assert "preencherCartoesAmbientais" in r.text
    assert 'id="dist-insight"' in r.text
    assert 'id="dist-total"' not in r.text
    assert "Maior fatia:" in r.text
    assert 'id="k-pend-2026"' in r.text
    assert "Com pendências · 2026" in r.text
    assert "contexto_2026" in r.text
    assert 'id="k-mb"' not in r.text
    assert "Alertas de desmatamento" not in r.text
    assert 'rel="icon" href="/terralens/assets/favicon.svg"' in r.text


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
        'id="k-alertas-mb"',
        'id="k-alertas-mb-nota"',
        'id="resultados"',
        'id="mapa"',
        'id="btn-csv"',
        'id="btn-json"',
        'id="btn-zip"',
        'id="btn-exportar-dados"',
        'id="form-estruturado"',
        'id="filtros-estruturados"',
    ):
        assert elemento in r.text, elemento
    # A página fala com os três endpoints, na mesma origem.
    assert "/v1/perguntar" in r.text
    assert "/v1/consultas" in r.text
    assert "/v1/mapa" in r.text
    assert "/terralens/assets/rotulos-leigo.js" in r.text
    assert "/terralens/assets/exportacao.js" in r.text
    assert "assets/exportacao.css" in r.text
    assert "Baixar CSV" in r.text
    assert "Baixar JSON" in r.text
    assert "Exportar dados" in r.text
    assert "TerralensExportacao.abrirModal" in r.text
    assert "createObjectURL" not in r.text
    # Favicon na barra do browser; Enter na pergunta dispara a consulta.
    assert 'rel="icon" href="/terralens/assets/favicon.svg"' in r.text
    assert 'e.key === "Enter"' in r.text
    # Tooltip do rail: fundo opaco; .rail span não pode encolher o .tip a 32px.
    assert "background:#121a24" in r.text
    assert ".rail > a,.rail > span" in r.text
    assert "position:fixed;left:0;top:0;width:48px" in r.text
    assert "margin-left:48px" in r.text
    # Degradação desenhada: sem geometria, a tabela continua a mandar.
    assert "geometria indisponível neste ambiente" in r.text
    assert "não consegui traduzir" in r.text
    # Mapa único + zoom sob demanda (clique / arrastar área), acima da tabela.
    assert "Distribuição do resultado" in r.text
    assert 'id="distribuicao"' in r.text
    assert 'href="#distribuicao"' in r.text
    assert 'id="painel-resultado"' in r.text
    assert 'id="painel-resultado" hidden' in r.text
    assert "revelarPainelResultado" in r.text
    assert 'id="link-ver-consulta" hidden' in r.text
    assert 'id="mapa-cena"' in r.text
    assert 'id="mapa-zoom-painel"' in r.text
    assert "Arraste área = painel" in r.text
    assert "Roda para zoom" in r.text
    assert "mapa-legenda" in r.text
    assert "Resultado da consulta" in r.text
    assert "Demais perímetros" in r.text
    assert 'viewBox="0 0 720 420"' in r.text
    assert "MAPA_ALTURA = 420" in r.text
    assert "abrirZoomMapa" in r.text
    assert "ligarInteracaoMapa" in r.text
    assert "zoomMapaEm" in r.text
    assert 'id="mapa-btn-mais"' in r.text
    assert 'id="mapa-btn-menos"' in r.text
    assert 'id="mapa-btn-reset"' in r.text
    assert 'id="mapa-norte"' in r.text
    assert 'id="mapa-escala"' in r.text
    assert "Contorno da amostra municipal" in r.text
    assert "convexHull" in r.text
    assert "estilosMapa" in r.text
    assert "resultadoFill" in r.text
    assert "demaisStroke" in r.text
    assert "limite: 1000" in r.text
    assert r.text.index('id="mapa"') < r.text.index('id="resultados"')
    assert "Com alerta MapBiomas (válidos)" in r.text
    assert 'id="k-alertas-mb">não informado<' in r.text
    assert "imoveis_com_alerta_mapbiomas" in r.text
    assert "total_alertas_mapbiomas_validados" in r.text
    # Nota do 4º KPI: deixa explícito que o total é a soma por imóvel (ocorrências),
    # não a contagem de alertas únicos do município; singular quando for 1.
    assert "ocorrências por imóvel" in r.text
    assert "ocorrência por imóvel" in r.text
    assert " alertas válidos;" not in r.text


def test_consulta_municipio_sem_uf_repetida_na_tabela_e_nos_chips(
    cliente: TestClient,
) -> None:
    # A coluna Estado já mostra a UF: Município (tabela) e chips de filtro
    # mostram só o nome; o title da célula mantém o código IBGE.
    r = cliente.get("/terralens/consulta.html")
    assert r.status_code == 200
    inicio = r.text.index("function rotuloMunicipioTabela(ibge) {")
    fim = r.text.index("function legivelMunicipioFiltro(valor) {")
    corpo = r.text[inicio:fim]
    assert "return m.nome_municipio;" in corpo
    assert "m.uf" not in corpo
    assert '" · "' not in corpo
    assert "return rotuloMunicipioTabela(valor);" in r.text[fim:]
    assert 'td.title = "IBGE " + bruto;' in r.text


def test_telas_d3_tem_breakpoints_de_celular(cliente: TestClient) -> None:
    """Telas públicas no telemóvel: as três páginas partilham o layout ≤720px."""
    for url in ("/terralens/", "/terralens/consulta.html", "/terralens/triagem.html"):
        texto = cliente.get(url).text
        assert "max-width:720px" in texto, url
        assert "position:fixed" in texto and "bottom:0" in texto, url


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
            assert corpo["imoveis_com_alerta_mapbiomas"] is None
            assert corpo["total_alertas_mapbiomas_validados"] is None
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


def test_mapa_usa_geojson_do_snapshot_quando_o_banco_nao_le(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Recurso local: sem `spatial`, o mapa desenha do GeoJSON do snapshot.

    Os polígonos são os do ficheiro de onde o banco foi ingerido —
    nunca inventados — e um aviso diz de onde o mapa veio.
    """
    con = _banco.construir_banco()
    try:
        app = create_app(con)
        with TestClient(app) as cliente_mapa:
            devolvidos = cliente_mapa.post(
                "/v1/consultas", json={**PEDIDO_PENDENTES_2026, "limite": 3}
            ).json()["linhas"]
            codigos = [linha["cod_imovel"] for linha in devolvidos]

            def geometrias_em_falha(con_: Any, cods: list[str]) -> dict[str, Any]:
                raise duckdb.Error("extensão spatial bloqueada neste ambiente")

            monkeypatch.setattr(main_mod, "geometrias_dos_imoveis", geometrias_em_falha)
            poligono = {
                "type": "MultiPolygon",
                "coordinates": [[[[0.0, 0.0], [1.0, 0.0], [1.0, 1.0], [0.0, 0.0]]]],
            }
            caminho = tmp_path / "sorriso_imoveis.geojson"
            caminho.write_text(
                json.dumps(
                    {
                        "type": "FeatureCollection",
                        "features": [
                            {
                                "type": "Feature",
                                "properties": {"cod_imovel": cod},
                                "geometry": poligono,
                            }
                            for cod in codigos[:2]
                        ],
                    }
                ),
                encoding="utf-8",
            )
            app.state.caminho_geojson = caminho

            pedido = {**PEDIDO_PENDENTES_2026, "limite": 3}
            r = cliente_mapa.post("/v1/mapa", json=pedido)
            assert r.status_code == 200, r.text
            corpo = r.json()
            assert corpo["n_geometrias"] == 2
            assert [f["properties"]["cod_imovel"] for f in corpo["features"]] == codigos[:2]
            for feat, linha in zip(corpo["features"], devolvidos[:2], strict=True):
                assert feat["properties"]["condicao_wfs"] == linha["condicao_wfs"]
            assert any("GeoJSON do snapshot" in a for a in corpo["avisos"])
            # Repetível: a falha do banco está memorizada e o recurso
            # continua a servir o mapa.
            r2 = cliente_mapa.post("/v1/mapa", json=pedido)
            assert r2.status_code == 200
    finally:
        con.close()


def test_mapa_sem_nenhuma_fonte_de_geometria_503(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    con = _banco.construir_banco()
    try:
        app = create_app(con, caminho_geojson=tmp_path / "nao-existe.geojson")

        def geometrias_em_falha(con_: Any, cods: list[str]) -> dict[str, Any]:
            raise duckdb.Error("extensão spatial bloqueada neste ambiente")

        monkeypatch.setattr(main_mod, "geometrias_dos_imoveis", geometrias_em_falha)
        with TestClient(app) as cliente_mapa:
            r = cliente_mapa.post("/v1/mapa", json=PEDIDO_PENDENTES_2026)
        assert r.status_code == 503
        assert "geometria indisponível neste ambiente" in r.json()["detail"]
    finally:
        con.close()


def test_pedidos_concorrentes_nao_se_atropelam(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A página pede consulta, resumo e mapa em paralelo sobre a mesma
    ligação DuckDB: a API serializa o acesso ao motor.

    Sem a trava, o DuckDB falha sob concorrência — o mapa degradava
    por engano ("geometria indisponível") e o resumo devolvia 500. O
    motor falso dorme dentro da chamada: se dois pedidos entrarem ao
    mesmo tempo, o contador apanha-os.
    """
    estado = {"dentro": 0, "maximo": 0}
    trava_contagem = threading.Lock()

    def vigiar() -> None:
        with trava_contagem:
            estado["dentro"] += 1
            estado["maximo"] = max(estado["maximo"], estado["dentro"])
        time.sleep(0.1)
        with trava_contagem:
            estado["dentro"] -= 1

    def consultar_falso(con: Any, filtro: Any) -> dict[str, Any]:
        vigiar()
        return {
            "linhas": [],
            "n_resultados": 0,
            "avisos": [],
            "fontes": [],
            "filtro_normalizado": {},
            "consulta_explicada": "",
        }

    def resumo_falso(con: Any, ibge: str) -> dict[str, Any]:
        vigiar()
        return {"ibge": ibge}

    monkeypatch.setattr(main_mod, "consultar", consultar_falso)
    monkeypatch.setattr(main_mod, "resumo_municipio", resumo_falso)
    app = create_app(con=object())

    def pedir(modo: str) -> int:
        with TestClient(app) as cliente:
            if modo == "consulta":
                return cliente.post("/v1/consultas", json={}).status_code
            return cliente.get("/v1/municipios/5107925/resumo").status_code

    with ThreadPoolExecutor(max_workers=8) as pool:
        estados = list(pool.map(pedir, ["consulta", "resumo"] * 6))
    assert estados == [200] * 12
    assert estado["maximo"] == 1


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
        'id="btn-exportar-dados"',
        'id="btn-json"',
        'id="btn-zip"',
        'id="chip-lote"',
        'id="codigos"',
        'id="btn-triar"',
        'id="btn-lote-completo"',
    ):
        assert elemento in r.text, elemento
    assert "/v1/triagem" in r.text
    assert "/terralens/assets/exportacao.js" in r.text
    assert "Baixar CSV" in r.text
    assert "Baixar JSON" in r.text
    assert "Exportar dados" in r.text
    assert "TerralensExportacao.abrirModal" in r.text
    assert "createObjectURL" not in r.text
    # A regra do modelo está escrita na página: sem score.
    assert "Sem score de conformidade" in r.text
    assert "/terralens/assets/rotulos-leigo.js" in r.text
    assert "Alertas MapBiomas (validados)" in r.text
    assert 'data-tecnico="alertas_mapbiomas_validados"' in r.text
    assert "alertas_mapbiomas_validados" in r.text
    assert "indicio_outra_versao_car" in r.text


def test_exportacao_compartilhada_grava_um_arquivo_por_acao(cliente: TestClient) -> None:
    js = cliente.get("/terralens/assets/exportacao.js")
    css = cliente.get("/terralens/assets/exportacao.css")
    assert js.status_code == 200, js.text
    assert css.status_code == 200, css.text
    assert "emCurso" in js.text
    assert "ESPERA_DUPLO_CLIQUE_MS" in js.text
    assert "empacotarZip" in js.text
    assert "showSaveFilePicker" in js.text
    assert "baixarBlobUnico" in js.text
    assert "abrirModal" in js.text
    assert "Baixar arquivo" in js.text
    assert "Arquivo salvo:" in js.text
    assert "aria-modal" in js.text
    assert "Escape" in js.text
    assert js.text.count("ligacao.click()") == 1
    assert "exportacao-modal" in css.text
    assert "backdrop-filter" in css.text
    painel = cliente.get("/terralens/").text
    assert "createObjectURL" not in painel
    assert 'id="btn-csv"' not in painel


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
    assert 'id="demo-publica-plano"' in r.text
    assert "agosto de 2027" in r.text
    assert "acessibilidade.html" in r.text
    assert "Desafio 3" not in r.text
    assert "InovaCAR" not in r.text


def test_rail_tem_icone_acessibilidade_nas_quatro_telas(cliente: TestClient) -> None:
    """Ícone fixo no rail: declaração WCAG e limites da demo (não é demo-local)."""
    for url in (
        "/terralens/",
        "/terralens/consulta.html",
        "/terralens/triagem.html",
        "/terralens/acessibilidade.html",
    ):
        html = cliente.get(url).text
        assert 'href="/terralens/acessibilidade.html" class="fim"' in html, url
        assert 'aria-label="Acessibilidade"' in html, url


def test_rail_oculta_admin_e_openapi_ate_confirmar_demo_local(cliente: TestClient) -> None:
    """Demo pública: Admin e /docs começam hidden; modo-demo.js só revela fora do modo público."""
    for url in (
        "/terralens/",
        "/terralens/consulta.html",
        "/terralens/triagem.html",
        "/terralens/acessibilidade.html",
    ):
        html = cliente.get(url).text
        assert "/terralens/assets/modo-demo.js" in html, url
        assert 'class="demo-local" hidden' in html, url
        assert "d.modo_publico" in cliente.get("/terralens/assets/modo-demo.js").text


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


def test_painel_e_triagem_exibem_varias_versoes_de_fonte(cliente: TestClient) -> None:
    corpo = cliente.get("/v1/municipios/5107925/resumo").json()
    versoes = {f["versao_do_dado"] for f in corpo.get("fontes", [])}
    assert "2026-11-18" in versoes
    assert "2026-12-02" in versoes
    painel = cliente.get("/terralens/").text
    triagem = cliente.get("/terralens/triagem.html").text
    assert 'id="tag-versoes-fontes"' not in painel
    assert 'id="tag-versoes-fontes"' not in triagem


def test_resumo_http_traz_distribuicao_e_serie(cliente: TestClient) -> None:
    corpo = cliente.get("/v1/municipios/5107925/resumo").json()
    distribuicao = {d["condicao"]: d["imoveis"] for d in corpo["condicao_distribuicao"]}
    assert distribuicao["Aguardando análise"] == 1138
    assert sum(distribuicao.values()) == 2897
    serie = corpo["ultima_mudanca_mensal_2026"]
    assert [s["total"] for s in serie] == [60, 18, 29, 188, 60, 52, 42, 40, 45, 41, 37, 0]
    assert sum(s["com_pendencias"] for s in serie) == 94
