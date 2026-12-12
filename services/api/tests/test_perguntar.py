"""S06 Parte 2: POST /v1/perguntar com tradutor falso (sem rede, sem modelo).

A tradução real (Maritaca/Ollama/Grok) é medida fora da suíte, pelo
script em `avaliacao/medir.py`. Aqui prova-se o contrato: pergunta ->
tradução -> `Filtro` validado -> motor, e as guardas da decisão W5.
"""

from __future__ import annotations

import importlib.util
import io
import json
import logging
import re
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

import app.main as main_mod
import app.tradutor as tradutor_mod
from app.main import create_app
from app.tradutor import (
    MENSAGEM_FORA_DO_ESCOPO,
    GrokTradutor,
    MaritacaTradutor,
    OllamaTradutor,
    PerguntaForaDoEscopo,
    TradutorIndisponivel,
    comparar_traducao,
    criar_tradutor,
    filtro_da_traducao,
    pergunta_claramente_fora_do_escopo,
)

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

FILTRO_94 = {
    "cod_municipio_ibge": ["5107925"],
    "condicao_grupo": "analisado_com_pendencias",
    "condicao_alterada_de": "2026-01-01",
    "condicao_alterada_ate": "2026-12-31",
}
FILTRO_11 = {
    "cod_municipio_ibge": ["5107925"],
    "tem_alerta_mapbiomas_desde": "2024-01-01",
}

# Cruzam sinal CAR/rural com termos que a heurística genérica barraria sem o guard.
_PERGUNTAS_CAR_COM_TERMO_BARRAVEL = (
    "imóveis na fazenda Brasileirão em Sorriso",
    "Fazenda Brasileirão em Sorriso",
    "Propriedades do Brasileirão em Sorriso",
    "receita de regularização nos imóveis de Sorriso",
)

_PERGUNTAS_FORA_ESCOPO_HEURISTICA = (
    "receita de bolo de cenoura",
    "como fazer um bolo",
    "jogo do Brasileirão",
    "copa do mundo",
    "bitcoin",
    "me conte uma piada",
)


class TradutorFalso:
    """Devolve sempre o mesmo dicionário (ou levanta o erro dado)."""

    def __init__(self, resposta: Any = None, erro: Exception | None = None) -> None:
        self.resposta = resposta
        self.erro = erro
        self.perguntas: list[str] = []

    def traduzir(self, pergunta: str) -> dict[str, Any]:
        self.perguntas.append(pergunta)
        if self.erro is not None:
            raise self.erro
        return self.resposta


@pytest.fixture(scope="module")
def con():
    conexao = _banco.construir_banco()
    yield conexao
    conexao.close()


def _cliente(con, tradutor: TradutorFalso) -> TestClient:
    return TestClient(create_app(con, tradutor=tradutor))


def test_perguntar_devolve_o_mesmo_que_consultas(con) -> None:
    falso = TradutorFalso(resposta=dict(FILTRO_94))
    with _cliente(con, falso) as cliente:
        r = cliente.post(
            "/v1/perguntar",
            json={"pergunta": "quais imóveis pendentes em Sorriso mudaram em 2026?"},
        )
        assert r.status_code == 200, r.text
        corpo = r.json()
        assert corpo["n_resultados"] == 94
        assert corpo["area_declarada_ha"] == pytest.approx(9111.69, abs=0.01)
        assert corpo["filtro_normalizado"]["condicao_grupo"] == "analisado_com_pendencias"
        assert corpo["consulta_explicada"]
        # Equivale ao POST estruturado com o mesmo filtro.
        r2 = cliente.post("/v1/consultas", json=FILTRO_94)
        assert r2.json()["n_resultados"] == corpo["n_resultados"]
    assert falso.perguntas  # a pergunta chegou ao tradutor


def test_perguntar_mapbiomas_11(con) -> None:
    falso = TradutorFalso(resposta=dict(FILTRO_11))
    with _cliente(con, falso) as cliente:
        r = cliente.post(
            "/v1/perguntar",
            json={"pergunta": "imóveis de Sorriso com alerta MapBiomas desde 2024"},
        )
        assert r.status_code == 200, r.text
        assert r.json()["n_resultados"] == 11


def test_pergunta_copa_mundo_barrada_sem_tradutor(con) -> None:
    falso = TradutorFalso(resposta=dict(FILTRO_94))
    with _cliente(con, falso) as cliente:
        r = cliente.post(
            "/v1/perguntar",
            json={"pergunta": "Quem venceu a copa do mundo esse ano?"},
        )
        assert r.status_code == 422, r.text
        assert MENSAGEM_FORA_DO_ESCOPO in r.json()["detail"]
    assert falso.perguntas == []


def test_modelo_fora_do_escopo_422_consome_cota_modo_publico(
    con, tmp_path, monkeypatch
) -> None:
    """Após chamada ao provedor, 422 não devolve cota; 4ª pergunta no teto 3 → 429."""
    monkeypatch.setenv("TERRALENS_MODO_PUBLICO", "1")
    monkeypatch.setenv("TERRALENS_PERGUNTAR_LIMITE", "3")
    falso = TradutorFalso(resposta={"fora_do_escopo": True})
    pergunta = "Explique a teoria da relatividade"
    with TestClient(
        create_app(
            con,
            tradutor=falso,
            caminho_config=tmp_path / "terralens-config.json",
        )
    ) as cliente:
        assert cliente.get("/v1/demo").json()["modo_publico"] is True
        for _ in range(3):
            r = cliente.post("/v1/perguntar", json={"pergunta": pergunta})
            assert r.status_code == 422, r.text
            assert MENSAGEM_FORA_DO_ESCOPO in r.json()["detail"]
        assert cliente.get("/v1/demo").json()["perguntar"] == {
            "limite": 3,
            "usados": 3,
            "restantes": 0,
        }
        r4 = cliente.post("/v1/perguntar", json={"pergunta": pergunta})
        assert r4.status_code == 429, r4.text
    assert len(falso.perguntas) == 3


def test_filtro_vazio_do_modelo_422(con, monkeypatch) -> None:
    executou: list[Any] = []
    monkeypatch.setattr(
        main_mod, "consultar", lambda *a, **k: executou.append((a, k))
    )
    falso = TradutorFalso(resposta={})
    with _cliente(con, falso) as cliente:
        r = cliente.post(
            "/v1/perguntar",
            json={"pergunta": "me mostre algo interessante sobre o cadastro"},
        )
        assert r.status_code == 422, r.text
        assert "não identifiquei critérios" in r.json()["detail"]
    assert executou == []


def test_heuristica_copa_do_mundo() -> None:
    assert pergunta_claramente_fora_do_escopo("Quem venceu a copa do mundo esse ano?")


@pytest.mark.parametrize(
    "pergunta",
    (
        "Como fazer a consulta de imóveis embargados em Sinop?",
        "Como fazer para ver o passivo ambiental em imóveis do Mato Grosso?",
        *_PERGUNTAS_CAR_COM_TERMO_BARRAVEL,
    ),
)
def test_heuristica_nao_barra_perguntas_legitimas_car(pergunta: str) -> None:
    assert not pergunta_claramente_fora_do_escopo(pergunta)


@pytest.mark.parametrize("pergunta", _PERGUNTAS_CAR_COM_TERMO_BARRAVEL)
def test_heuristica_car_com_termo_barravel_chega_ao_tradutor(con, pergunta: str) -> None:
    falso = TradutorFalso(resposta=dict(FILTRO_94))
    with _cliente(con, falso) as cliente:
        r = cliente.post("/v1/perguntar", json={"pergunta": pergunta})
        assert r.status_code == 200, r.text
    assert falso.perguntas == [pergunta]


def test_mutacao_desliga_sinais_car_brasileirao_na_fazenda_e_barrado(
    monkeypatch,
) -> None:
    """Prova de mutação: sem ``_SINAIS_DOMINIO_CAR``, Brasileirão na fazenda vira 422 local."""
    pergunta = "Fazenda Brasileirão em Sorriso"
    assert not pergunta_claramente_fora_do_escopo(pergunta)
    monkeypatch.setattr(tradutor_mod, "_SINAIS_DOMINIO_CAR", re.compile(r"$^"))
    assert tradutor_mod.pergunta_claramente_fora_do_escopo(pergunta)


@pytest.mark.parametrize("pergunta", _PERGUNTAS_FORA_ESCOPO_HEURISTICA)
def test_heuristica_bloqueia_fora_escopo_sem_tradutor(con, pergunta: str) -> None:
    assert pergunta_claramente_fora_do_escopo(pergunta)
    falso = TradutorFalso(resposta=dict(FILTRO_94))
    with _cliente(con, falso) as cliente:
        r = cliente.post("/v1/perguntar", json={"pergunta": pergunta})
        assert r.status_code == 422, r.text
        assert MENSAGEM_FORA_DO_ESCOPO in r.json()["detail"]
    assert falso.perguntas == []


def test_filtro_da_traducao_rejeita_fora_do_escopo() -> None:
    with pytest.raises(PerguntaForaDoEscopo):
        filtro_da_traducao({"fora_do_escopo": True})


def test_traducao_invalida_422_e_motor_nao_executa(con, monkeypatch) -> None:
    executou: list[Any] = []
    monkeypatch.setattr(
        main_mod, "consultar", lambda *a, **k: executou.append((a, k))
    )
    falso = TradutorFalso(resposta={"campo_inventado": "x"})
    with _cliente(con, falso) as cliente:
        r = cliente.post("/v1/perguntar", json={"pergunta": "qualquer coisa"})
        assert r.status_code == 422, r.text
        assert "não consegui traduzir" in r.json()["detail"]
    assert executou == []  # o motor nunca foi chamado


def test_traducao_nao_json_422(con) -> None:
    falso = TradutorFalso(resposta=["não", "é", "objeto"])
    with _cliente(con, falso) as cliente:
        r = cliente.post("/v1/perguntar", json={"pergunta": "qualquer coisa"})
        assert r.status_code == 422, r.text
        assert "não consegui traduzir" in r.json()["detail"]


def test_tradutor_indisponivel_503_e_api_continua_viva(con) -> None:
    falso = TradutorFalso(erro=TradutorIndisponivel("Ollama não respondeu"))
    with _cliente(con, falso) as cliente:
        r = cliente.post("/v1/perguntar", json={"pergunta": "qualquer coisa"})
        assert r.status_code == 503, r.text
        assert "tradutor indisponível" in r.json()["detail"]
        # Os endpoints sem tradução não dependem do modelo.
        r2 = cliente.get("/v1/municipios/5107925/resumo")
        assert r2.status_code == 200
        assert r2.json()["wfs_imoveis"] == 2897


def test_pergunta_nao_aparece_na_resposta_nem_nos_logs(con, caplog) -> None:
    marcador = "PERGUNTA-SECRETA-12345"
    falso = TradutorFalso(resposta=dict(FILTRO_11))
    with _cliente(con, falso) as cliente, caplog.at_level(logging.DEBUG):
        r = cliente.post("/v1/perguntar", json={"pergunta": marcador})
        assert r.status_code == 200, r.text
    assert marcador not in r.text
    assert marcador not in caplog.text


def test_pergunta_vazia_422(con) -> None:
    falso = TradutorFalso(resposta=dict(FILTRO_11))
    with _cliente(con, falso) as cliente:
        r = cliente.post("/v1/perguntar", json={"pergunta": ""})
        assert r.status_code == 422
    assert falso.perguntas == []  # nem chega ao tradutor


def test_comparar_traducao_classifica() -> None:
    assert comparar_traducao(FILTRO_94, dict(FILTRO_94)) == "exato"
    divergente = dict(FILTRO_94, condicao_grupo="em_analise")
    assert comparar_traducao(FILTRO_94, divergente) == "divergente"
    assert comparar_traducao(FILTRO_94, {"campo_inventado": 1}) == "invalido"
    assert comparar_traducao(FILTRO_94, "texto solto") == "invalido"


def test_filtro_da_traducao_converte_datas() -> None:
    filtro = filtro_da_traducao(dict(FILTRO_11))
    assert filtro.tem_alerta_mapbiomas_desde is not None
    assert filtro.tem_alerta_mapbiomas_desde.isoformat() == "2024-01-01"


def test_criar_tradutor_por_ambiente(monkeypatch) -> None:
    monkeypatch.delenv("TERRALENS_TRADUTOR", raising=False)
    assert isinstance(criar_tradutor(), MaritacaTradutor)
    monkeypatch.setenv("TERRALENS_TRADUTOR", "ollama")
    assert isinstance(criar_tradutor(), OllamaTradutor)
    monkeypatch.setenv("TERRALENS_TRADUTOR", "grok")
    assert isinstance(criar_tradutor(), GrokTradutor)
    monkeypatch.setenv("TERRALENS_TRADUTOR", "desconhecido")
    with pytest.raises(ValueError, match="maritaca.*ollama.*grok"):
        criar_tradutor()


def test_grok_sem_chave_indisponivel(monkeypatch) -> None:
    monkeypatch.delenv("XAI_API_KEY", raising=False)
    with pytest.raises(TradutorIndisponivel, match="XAI_API_KEY"):
        GrokTradutor().traduzir("qualquer pergunta")


def test_maritaca_sem_chave_indisponivel() -> None:
    with pytest.raises(TradutorIndisponivel, match="TERRALENS_MARITACA_API_KEY"):
        MaritacaTradutor().traduzir("qualquer pergunta")


def test_maritaca_traduz_com_resposta_da_api(monkeypatch) -> None:
    chamadas: list[dict[str, Any]] = []

    def post_falso(url: str, corpo: dict[str, Any], timeout: float, cabecalhos=None):
        chamadas.append({"url": url, "corpo": corpo, "cabecalhos": cabecalhos})
        return {
            "choices": [
                {
                    "message": {
                        "content": '{"cod_municipio_ibge": ["5107925"]}',
                    }
                }
            ]
        }

    monkeypatch.setattr("app.tradutor._post_json", post_falso)
    obtido = MaritacaTradutor(chave="chave-de-teste").traduzir("Imóveis de Sorriso")
    assert obtido == {"cod_municipio_ibge": ["5107925"]}
    assert chamadas[0]["url"] == "https://chat.maritaca.ai/api/chat/completions"
    assert chamadas[0]["corpo"]["model"] == "sabia-4"
    assert chamadas[0]["cabecalhos"] == {"Authorization": "Bearer chave-de-teste"}


def test_maritaca_regista_uso_de_tokens_da_resposta(monkeypatch) -> None:
    def post_falso(url: str, corpo: dict[str, Any], timeout: float, cabecalhos=None):
        return {
            "choices": [{"message": {"content": '{"uf": "MT"}'}}],
            "usage": {
                "prompt_tokens": 812,
                "completion_tokens": 21,
                "total_tokens": 833,
            },
        }

    monkeypatch.setattr("app.tradutor._post_json", post_falso)
    tradutor = MaritacaTradutor(chave="chave-de-teste")
    assert tradutor.ultimo_uso is None
    tradutor.traduzir("Imóveis do Mato Grosso analisados com pendências")
    assert tradutor.ultimo_uso == {
        "prompt_tokens": 812,
        "completion_tokens": 21,
        "total_tokens": 833,
    }


def test_erro_http_do_fornecedor_mostra_estado_e_mensagem(monkeypatch) -> None:
    def urlopen_falso(pedido, timeout=None):
        raise urllib.error.HTTPError(
            pedido.full_url,
            404,
            "Not Found",
            {},
            io.BytesIO(b'{"error": {"message": "modelo deprecado"}}'),
        )

    monkeypatch.setattr(urllib.request, "urlopen", urlopen_falso)
    with pytest.raises(TradutorIndisponivel, match=r"HTTP 404.*modelo deprecado"):
        MaritacaTradutor(chave="chave-teste").traduzir("qualquer pergunta")


def test_sem_resposta_do_fornecedor_mantem_mensagem_de_acesso(monkeypatch) -> None:
    def urlopen_falso(pedido, timeout=None):
        raise urllib.error.URLError("ligação recusada")

    monkeypatch.setattr(urllib.request, "urlopen", urlopen_falso)
    with pytest.raises(TradutorIndisponivel, match="não está acessível"):
        MaritacaTradutor(chave="chave-teste").traduzir("qualquer pergunta")


def test_avaliacao_tem_30_perguntas_validas() -> None:
    caminho = Path(__file__).resolve().parents[1] / "avaliacao" / "perguntas.json"
    dados = json.loads(caminho.read_text(encoding="utf-8"))
    perguntas = dados["perguntas"]
    assert len(perguntas) == 30
    for item in perguntas:
        assert isinstance(item["pergunta"], str) and item["pergunta"]
        # O esperado tem de caber no Filtro fechado, senão a medição mente.
        filtro_da_traducao(item["filtro_esperado"])
