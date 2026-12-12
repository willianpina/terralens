"""Tradução português -> `Filtro` (decisão W5; camada HTTP, fora do motor).

O modelo só propõe um dicionário; quem valida é o `Filtro` fechado do
motor (`filtro_da_traducao`). A pergunta nunca é registada nem
persistida: só o filtro traduzido circula, e a resposta já o expõe como
``filtro_normalizado``.

Fornecedores (um adaptador por fornecedor, trocável por ambiente e
pela área Administrativa): ``MaritacaTradutor`` (Maritaca AI, modelo
``sabia-4``; defeito desde 03/12/2026 — a pergunta sai desta máquina
para a API da Maritaca), ``OllamaTradutor`` (modelo aberto local;
custo zero, sem rede externa) e ``GrokTradutor`` (xAI; só para a
medição das 30 perguntas). A chave da Maritaca vive só no servidor
(ambiente ou ficheiro de segredos da área Administrativa) e nunca é
devolvida ao browser.
Sem dependências novas: HTTP com ``urllib`` da biblioteca padrão.
"""

from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request
from datetime import date
from typing import Any, Protocol

from carcore.consulta.filtros import Filtro
from pydantic import ValidationError

ENV_TRADUTOR = "TERRALENS_TRADUTOR"
ENV_OLLAMA_URL = "TERRALENS_OLLAMA_URL"
ENV_OLLAMA_MODELO = "TERRALENS_OLLAMA_MODELO"
ENV_MARITACA_API_KEY = "TERRALENS_MARITACA_API_KEY"
ENV_MARITACA_MODELO = "TERRALENS_MARITACA_MODELO"
ENV_GROK_MODELO = "TERRALENS_GROK_MODELO"
ENV_XAI_API_KEY = "XAI_API_KEY"
ENV_TIMEOUT = "TERRALENS_TRADUTOR_TIMEOUT"

OLLAMA_PADRAO_URL = "http://127.0.0.1:11434"
OLLAMA_PADRAO_MODELO = "qwen2.5:14b"
MARITACA_URL = "https://chat.maritaca.ai/api/chat/completions"
MARITACA_PADRAO_MODELO = "sabia-4"
# Modelos da Maritaca oferecidos na área Administrativa (sabia-4 é o
# defeito; sabiazinho-4 é a alternativa rápida e mais barata; S5 é o
# topo atual). O sabia-3 foi descontinuado pela Maritaca (404 ao
# vivo, 03/12/2026); os três foram provados contra o `Filtro`.
MODELOS_MARITACA = ("sabia-4", "sabiazinho-4", "S5")
GROK_PADRAO_MODELO = "grok-4.3"
GROK_URL = "https://api.x.ai/v1/chat/completions"

# Campos de data do Filtro: o modelo devolve texto ISO; a conversão
# texto -> date acontece nesta camada (o motor é strict).
_CAMPOS_DATA = frozenset(
    {
        "condicao_alterada_de",
        "condicao_alterada_ate",
        "retificado_de",
        "retificado_ate",
        "inscrito_de",
        "inscrito_ate",
        "tem_alerta_mapbiomas_desde",
    }
)

_CHAVE_FORA_DO_ESCOPO = "fora_do_escopo"

MENSAGEM_FORA_DO_ESCOPO = (
    "Esta pergunta não é sobre imóveis rurais (CAR) nem sobre os fatos "
    "públicos que a Terralens consulta (condição, sobreposições declaradas, "
    "embargo, PRODES, DETER, APP a recompor, alertas MapBiomas). Reformule "
    "a pergunta ou use os filtros estruturados abaixo."
)

MENSAGEM_FILTRO_VAZIO = (
    "não identifiquei critérios sobre imóveis rurais nesta pergunta; "
    "indique município, condição, datas ou outro fato do CAR que deseja "
    "consultar, ou use os filtros estruturados."
)

# Sinais do domínio CAR: heurística nunca barra antes do fornecedor.
_SINAIS_DOMINIO_CAR = re.compile(
    r"|".join(
        (
            r"\bcar\b",
            r"cadastro ambiental",
            r"im[óo]ve(l|is)",
            r"rural",
            r"fazenda(s)?",
            r"propriedade(s)?",
            r"s[íi]tio(s)?",
            r"lote(s)?",
            r"matr[íi]cula",
            r"munic[íi]pio",
            r"\bapp\b",
            r"reserva legal",
            r"passivo ambiental",
            r"embarg",
            r"desmatamento",
            r"\b[aá]rea\b",
            r"hectar",
            r"\bha\b",
            r"mapbiomas",
            r"sicar",
            r"bioma",
            r"sobreposi",
            r"condi[çc][ãa]o",
            r"pend[êe]ncia",
            r"\bprodes\b",
            r"\bdeter\b",
            r"consulta",
            r"triagem",
            r"per[íi]metro",
            r"wfs",
        )
    ),
    re.IGNORECASE,
)

# Culinária e afins — sem ``como fazer`` genérico (evita falso positivo em consultas CAR).
_PADROES_FORA_CULINARIA = re.compile(
    r"\breceita de\b"
    r"|\bcomo fazer (um |uma )?"
    r"(bolo|arroz|caf[ée]|brigadeiro|p[ãa]o|lasanha|suco|feijoada|macarrão|macarrao)\b",
    re.IGNORECASE,
)

# Curiosidades gerais sem sinal CAR (só avaliadas se ``_SINAIS_DOMINIO_CAR`` não casou).
_PADROES_FORA_GENERICOS = re.compile(
    r"|".join(
        (
            r"\bcopa do mundo\b",
            r"\bcampe(ã|õ)o do mundo\b",
            r"\bmundial de futebol\b",
            r"\bfutebol\b",
            r"\b(sele(ç|c)(ã|a)o brasileira|libertadores|brasileir(ã|a)o)\b",
            r"\b(bitcoin|criptomoeda|dólar|bolsa de valores)\b",
            r"\b(piada|conte (uma )?históri(a|as))\b",
            r"\bquem (ganhou|venceu) (o |a )?(copa|mundial|jogo)\b",
        )
    ),
    re.IGNORECASE,
)

_CAMPOS_CRITERIO_FILTRO = frozenset(
    {
        "uf",
        "cod_municipio_ibge",
        "condicao",
        "condicao_grupo",
        "condicao_alterada_de",
        "condicao_alterada_ate",
        "condicao_wfs",
        "status_imovel",
        "tipo_imovel",
        "modulos_fiscais_min",
        "modulos_fiscais_max",
        "area_ha_min",
        "area_ha_max",
        "retificado_de",
        "retificado_ate",
        "inscrito_de",
        "inscrito_ate",
        "adesao_pra",
        "sobreposicao_origem",
        "tem_app_a_recompor",
        "tem_alerta_mapbiomas_desde",
    }
)

_INSTRUCOES = """Você traduz perguntas em português sobre imóveis rurais \
(CAR) para um filtro JSON fechado. Responda APENAS com um objeto JSON, \
sem texto antes ou depois.

Escopo (governança):
- Só traduza perguntas sobre imóveis rurais cadastrados no CAR e fatos \
públicos que a Terralens expõe (condição, mudança de condição, área, \
módulos fiscais, APP a recompor, alertas MapBiomas, etc.).
- Perguntas de curiosidade geral (esportes, política, receitas, clima \
urbano, filosofia, outro cadastro) NÃO devem virar filtro: responda \
exatamente {"fora_do_escopo": true} e nenhum outro campo.
- Nunca invente município nem território para encaixar uma pergunta fora \
do tema.

Regras:
- Use somente os campos do esquema; nunca invente campos (exceto \
fora_do_escopo quando indicado acima).
- Omita os campos que a pergunta não pede.
- Datas no formato AAAA-MM-DD. "desde 2024" vira "2024-01-01"; um ano \
inteiro vira de "AAAA-01-01" até "AAAA-12-31".
- cod_municipio_ibge é uma lista de códigos IBGE de 7 dígitos \
(Sorriso-MT = "5107925").
- "pendentes" = condicao_grupo "analisado_com_pendencias"; \
"em conformidade" = "analisado_em_conformidade"; "aguardando \
regularização" = "analisado_aguardando_regularizacao"; "em \
regularização" = "em_regularizacao"; "aguardando análise" = \
"aguardando_analise"; "em análise" = "em_analise"; "cancelados" = \
"cancelado".
- "com APP a recompor" = tem_app_a_recompor true.
- "alerta MapBiomas desde AAAA" = tem_alerta_mapbiomas_desde \
"AAAA-01-01".
- Módulos fiscais e hectares são números (modulos_fiscais_min/max, \
area_ha_min/max).

Esquema dos campos (JSON Schema):
"""


class TradutorIndisponivel(Exception):
    """O fornecedor não respondeu (serviço em baixo, sem chave, timeout)."""


class TraducaoInvalida(Exception):
    """A saída do modelo não é um objeto JSON aproveitável."""


class PerguntaForaDoEscopo(Exception):
    """Pergunta banal ou fora do domínio CAR/Terralens."""


class Tradutor(Protocol):
    def traduzir(self, pergunta: str) -> dict[str, Any]:
        """Pergunta em português -> dicionário candidato a `Filtro`."""
        ...


def _mensagens(pergunta: str) -> list[dict[str, str]]:
    esquema = json.dumps(Filtro.model_json_schema(), ensure_ascii=False)
    return [
        {"role": "system", "content": _INSTRUCOES + esquema},
        {"role": "user", "content": pergunta},
    ]


def _post_json(
    url: str, corpo: dict[str, Any], timeout: float, cabecalhos: dict[str, str] | None = None
) -> dict[str, Any]:
    pedido = urllib.request.Request(
        url,
        data=json.dumps(corpo).encode("utf-8"),
        headers={"Content-Type": "application/json", **(cabecalhos or {})},
        method="POST",
    )
    try:
        with urllib.request.urlopen(pedido, timeout=timeout) as resposta:
            return json.loads(resposta.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        # O fornecedor respondeu e recusou (chave, modelo
        # descontinuado, limite): o estado e a mensagem dele são a
        # informação acionável — mostrá-los não expõe segredo nenhum.
        detalhe = _mensagem_de_erro_http(exc)
        sufixo = f": {detalhe}" if detalhe else ""
        raise TradutorIndisponivel(
            f"o fornecedor de tradução recusou o pedido (HTTP {exc.code}){sufixo}"
        ) from exc
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        # Sem resposta (serviço em baixo, timeout, rede): a causa
        # técnica fica na cadeia da exceção (registo do servidor).
        raise TradutorIndisponivel(
            "fornecedor de tradução não respondeu: o serviço de "
            "tradução não está acessível neste ambiente"
        ) from exc
    except json.JSONDecodeError as exc:
        raise TraducaoInvalida("o fornecedor devolveu uma resposta que não é JSON") from exc


def _mensagem_de_erro_http(exc: urllib.error.HTTPError) -> str:
    """Mensagem de erro do fornecedor (corpo OpenAI-compatível), truncada."""
    try:
        bruto = exc.read().decode("utf-8", errors="replace")
    except Exception:
        return ""
    try:
        dados = json.loads(bruto)
        mensagem = (dados.get("error") or {}).get("message") or ""
    except (json.JSONDecodeError, AttributeError):
        mensagem = bruto
    return " ".join(str(mensagem).split())[:200]


def _extrair_json(texto: str) -> dict[str, Any]:
    try:
        dados = json.loads(texto)
    except json.JSONDecodeError as exc:
        raise TraducaoInvalida("o modelo não devolveu JSON válido") from exc
    if not isinstance(dados, dict):
        raise TraducaoInvalida("o modelo não devolveu um objeto JSON")
    return dados


class MaritacaTradutor:
    """Maritaca AI (sabia-4 por defeito): API paga brasileira, PT forte.

    A pergunta sai desta máquina para `chat.maritaca.ai`. A chave é
    injetada pela configuração (ficheiro da área Administrativa ou
    ``TERRALENS_MARITACA_API_KEY`` no deploy público) e vive só no
    servidor. ``ultimo_uso`` guarda o consumo de tokens da última
    resposta (``usage`` da API), para o custo por pergunta ser medido,
    nunca estimado (medição das 30 perguntas; README da sprint-08).
    """

    fornecedor = "maritaca"

    def __init__(self, modelo: str | None = None, chave: str | None = None) -> None:
        self.modelo = modelo or os.environ.get(ENV_MARITACA_MODELO) or MARITACA_PADRAO_MODELO
        # Chave explícita (config) tem prioridade; senão a do ambiente.
        self._chave = chave or (os.environ.get(ENV_MARITACA_API_KEY) or "").strip() or None
        self.timeout = float(os.environ.get(ENV_TIMEOUT) or 60)
        self.ultimo_uso: dict[str, Any] | None = None

    def traduzir(self, pergunta: str) -> dict[str, Any]:
        chave = self._chave
        if not chave:
            raise TradutorIndisponivel(
                "chave da Maritaca não configurada: defina "
                f"{ENV_MARITACA_API_KEY} ou lance-a na área Administrativa"
            )
        resposta = _post_json(
            MARITACA_URL,
            {
                "model": self.modelo,
                "messages": _mensagens(pergunta),
                "response_format": {"type": "json_object"},
            },
            timeout=self.timeout,
            cabecalhos={"Authorization": f"Bearer {chave}"},
        )
        uso = resposta.get("usage")
        self.ultimo_uso = uso if isinstance(uso, dict) else None
        escolhas = resposta.get("choices") or []
        conteudo = ((escolhas[0].get("message") or {}).get("content")) if escolhas else ""
        return _extrair_json(conteudo or "")


class OllamaTradutor:
    """Modelo aberto servido pelo Ollama local (demonstração; custo zero)."""

    fornecedor = "ollama"

    def __init__(self, base_url: str | None = None, modelo: str | None = None) -> None:
        self.base_url = (base_url or os.environ.get(ENV_OLLAMA_URL) or OLLAMA_PADRAO_URL).rstrip("/")
        self.modelo = modelo or os.environ.get(ENV_OLLAMA_MODELO) or OLLAMA_PADRAO_MODELO
        self.timeout = float(os.environ.get(ENV_TIMEOUT) or 60)

    def traduzir(self, pergunta: str) -> dict[str, Any]:
        resposta = _post_json(
            f"{self.base_url}/api/chat",
            {
                "model": self.modelo,
                "messages": _mensagens(pergunta),
                "stream": False,
                "format": Filtro.model_json_schema(),
            },
            timeout=self.timeout,
        )
        conteudo = ((resposta.get("message") or {}).get("content")) or ""
        return _extrair_json(conteudo)


class GrokTradutor:
    """xAI Grok (só para a medição das 30 perguntas; API paga, sem tier gratuito)."""

    fornecedor = "grok"

    def __init__(self, modelo: str | None = None) -> None:
        self.modelo = modelo or os.environ.get(ENV_GROK_MODELO) or GROK_PADRAO_MODELO
        self.timeout = float(os.environ.get(ENV_TIMEOUT) or 60)

    def traduzir(self, pergunta: str) -> dict[str, Any]:
        chave = os.environ.get(ENV_XAI_API_KEY)
        if not chave:
            raise TradutorIndisponivel(
                f"defina {ENV_XAI_API_KEY} para usar o Grok na medição"
            )
        resposta = _post_json(
            GROK_URL,
            {
                "model": self.modelo,
                "messages": _mensagens(pergunta),
                "response_format": {"type": "json_object"},
            },
            timeout=self.timeout,
            cabecalhos={"Authorization": f"Bearer {chave}"},
        )
        escolhas = resposta.get("choices") or []
        conteudo = ((escolhas[0].get("message") or {}).get("content")) if escolhas else ""
        return _extrair_json(conteudo or "")


def construir_tradutor(
    fornecedor: str, modelo: str | None = None, chave_maritaca: str | None = None
) -> Tradutor:
    """Adaptador pelo nome (maritaca, ollama ou grok) e modelo opcional."""
    nome = fornecedor.lower()
    if nome == "maritaca":
        return MaritacaTradutor(modelo=modelo, chave=chave_maritaca)
    if nome == "ollama":
        return OllamaTradutor(modelo=modelo)
    if nome == "grok":
        return GrokTradutor(modelo=modelo)
    raise ValueError(
        f"fornecedor de tradução deve ser 'maritaca', 'ollama' ou 'grok' (veio '{nome}')"
    )


def criar_tradutor() -> Tradutor:
    """Fábrica por ambiente: ``TERRALENS_TRADUTOR`` (defeito: maritaca)."""
    nome = (os.environ.get(ENV_TRADUTOR) or "maritaca").lower()
    return construir_tradutor(nome)


def pergunta_claramente_fora_do_escopo(pergunta: str) -> bool:
    """Heurística local: evita chamar o fornecedor em perguntas banalizadas."""
    texto = " ".join(pergunta.split())
    if not texto:
        return False
    if _SINAIS_DOMINIO_CAR.search(texto):
        return False
    if _PADROES_FORA_CULINARIA.search(texto):
        return True
    return _PADROES_FORA_GENERICOS.search(texto) is not None


def filtro_sem_criterio_substantivo(filtro: Filtro) -> bool:
    """True quando só limite/cursor/campos vieram do modelo (consulta aberta demais)."""
    for nome in _CAMPOS_CRITERIO_FILTRO:
        if getattr(filtro, nome) is not None:
            return False
    return True


def _levantar_se_fora_do_escopo(bruto: dict[str, Any]) -> dict[str, Any]:
    if bruto.get(_CHAVE_FORA_DO_ESCOPO) is True:
        raise PerguntaForaDoEscopo(MENSAGEM_FORA_DO_ESCOPO)
    if _CHAVE_FORA_DO_ESCOPO in bruto:
        bruto = {chave: valor for chave, valor in bruto.items() if chave != _CHAVE_FORA_DO_ESCOPO}
    return bruto


def filtro_da_traducao(bruto: Any) -> Filtro:
    """Dicionário do modelo -> `Filtro` validado (a rede de segurança da W5).

    Datas ISO em texto são convertidas aqui; tudo o resto é o Pydantic
    strict do motor que decide (`ValidationError` propaga para a camada
    HTTP virar 422).
    """
    if not isinstance(bruto, dict):
        raise TraducaoInvalida("o modelo não devolveu um objeto JSON")
    dados = _levantar_se_fora_do_escopo(dict(bruto))
    for campo in _CAMPOS_DATA:
        valor = dados.get(campo)
        if isinstance(valor, str):
            try:
                dados[campo] = date.fromisoformat(valor)
            except ValueError as exc:
                raise TraducaoInvalida(f"data inválida em {campo}: {valor}") from exc
    filtro = Filtro(**dados)
    if filtro_sem_criterio_substantivo(filtro):
        raise PerguntaForaDoEscopo(MENSAGEM_FILTRO_VAZIO)
    return filtro


def comparar_traducao(esperado: dict[str, Any], bruto: Any) -> str:
    """Classifica uma tradução na medição: exato, divergente ou invalido."""
    try:
        obtido = filtro_da_traducao(bruto)
    except (TraducaoInvalida, ValidationError, PerguntaForaDoEscopo):
        return "invalido"
    referencia = filtro_da_traducao(esperado)
    return "exato" if obtido == referencia else "divergente"
