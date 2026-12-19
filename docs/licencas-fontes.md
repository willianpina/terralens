# Licenças e fontes de dados

Referência para jurados, mantenedores e inscrição InovaCAR. Os textos de
**citação** que a aplicação mostra ao utilizador vêm dos snapshots e do
motor (`/v1/fontes`, rodapé das telas, coluna MapBiomas na triagem).

## Código Terralens

| Obra | Licença | Onde |
| --- | --- | --- |
| Repositório Terralens (API + telas + `carcore` integrado) | **Apache License 2.0** | [LICENSE](../LICENSE) na raiz |

## MapBiomas Alerta (R13 / T-12)

| Campo | Valor |
| --- | --- |
| **Licença dos dados** | **Creative Commons Attribution 4.0 International (CC BY 4.0)** |
| **Cobertura municipal na demo** | Sorriso/MT (`5107925`) — snapshot `2026-12-02`; Rondonópolis/MT (`5107602`) — `mapbiomas_alerta_municipio_5107602.json` no snapshot `2026-12-16` |
| **Acesso registado** | Sorriso: 2026-12-02 · Rondonópolis: 2026-12-16 (API GraphQL pública) |

**Citações obrigatórias** (espelhadas em `manifest.json`, README §10 e
`carcore/fatos/r13_mapbiomas.py`):

> **Sorriso/MT:** MapBiomas Alerta – Sistema de Validação e Refinamento de Alertas de
> Desmatamento com Imagens de Alta Resolução: acessado em 2026-12-02 através
> do link: https://plataforma.alerta.mapbiomas.org/api/v2/graphql

> **Rondonópolis/MT:** MapBiomas Alerta – Sistema de Validação e Refinamento de Alertas de
> Desmatamento com Imagens de Alta Resolução: acessado em 2026-12-16 através
> do link: https://plataforma.alerta.mapbiomas.org/api/v2/graphql

Totais municipais verificados: Sorriso **80** alertas / **69** cruzados / **63**
imóveis; Rondonópolis **27** / **21** / **26** (README §3).

Na interface, os totais municipais e a coluna
`alertas_mapbiomas_validados` incluem variantes curtas com **CC BY 4.0**
(por exemplo: *MapBiomas Alerta, CC BY 4.0, acessado em DD/MM/AAAA*).

Documentação técnica: `docs/mapbiomas-alerta-api.md`, regra `docs/regra-r13.md`.

## Snapshot municipal Sorriso (demonstração)

Ficheiros sob `data/snapshots/2026-11-18/` (CAR, temas, sobreposições, WFS,
PRODES/DETER, IBAMA, etc.). Licenças por ficheiro em `manifest.json`; o script
`scripts/enriquecer_manifest.py` documenta URLs de colecta e notas
*“a confirmar na publicação oficial da fonte”* para camadas federais.

| Origem (resumo) | Tipo | Nota de licença |
| --- | --- | --- |
| Sicar / SFB — WFS perímetros e temas | Dados abertos governamentais | Atribuir ao cadastro público CAR/Sicar conforme portal oficial |
| Dataprev — CSV temas/sobreposição | Dados abertos Enap/SFB | Conforme edital e portal de dados abertos |
| INPE — TerraBrasilis (PRODES, DETER) | Dados públicos INPE | Política de uso INPE/TerraBrasilis |
| IBAMA — termos de embargo | Dados públicos IBAMA | Portal de dados abertos IBAMA |
| GeoJSON derivados / métricas locais | Derivado do snapshot | Apache-2.0 (código) + citação da fonte upstream |

**Não** misturar totais MapBiomas municipais com contagens PRODES/DETER por
imóvel — regras distintas (`docs/regra-r13.md`, R12).

## Serviços na demo (não são “fontes CAR”)

| Serviço | Papel na documentação D03 | Dados enviados |
| --- | --- | --- |
| **Ollama + `qwen2.5:14b`** | **Tradutor aberto de referência** (R$ 0 de API; medição 18/12/2026) | Local; só o texto da pergunta |
| Maritaca AI (`sabia-4`) | **Provedor opcional** / área Administrativa (`TERRALENS_TRADUTOR=maritaca`) | Só o texto da pergunta (não persistido) |

A URL pública do jurado usa o tradutor definido pelo mantenedor em
`docs/decisao-publicacao-terralens.md` (não é pré-requisito Maritaca para
reproduzir o código). Custos e limites: README §8, `docs/avaliacao-nl.md`.

## Como verificar na aplicação

```bash
curl -sS "https://147-15-35-197.sslip.io/v1/fontes"   # ou URL local
```

Resposta JSON lista nome, `coletado_em`, `versao_do_dado` por fonte ingerida.

## Referências

- `docs/pos-inscricao.md` — o que fica para depois da inscrição
- `data/snapshots/*/manifest.json` — registo por snapshot
- `CARCORE_ORIGEM.md` — origem do núcleo `carcore`
