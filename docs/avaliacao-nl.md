# Avaliação da consulta em linguagem natural (decisão W5)

Instrumento: as **30 perguntas** de `services/api/avaliacao/perguntas.json`,
comparadas com o gabarito `filtro_esperado` (revisado pela equipa). Cada
pergunta é traduzida para o `Filtro` fechado do motor; a classificação é
**estrita** — **exato** (igual ao gabarito), **divergente** (válido, mas
diferente) ou **inválido** (rejeitado pelo `Filtro`). A latência mede só a
tradução; o motor roda à parte.

**Linha do tempo consolidada (referência Desafio 3):**

| Data | O quê |
| --- | --- |
| 03/12/2026 | Maritaca (`sabia-4`, `sabiazinho-4`, `S5`) via `medir.py --maritaca` |
| 16/12/2026 | `medir.py` passa a reportar **p50/p95**; Ollama não reexecutado nesse dia; hardware CPU-CASA registado |
| 18/12/2026 | Modelos abertos no Ollama local (**Qwen2.5 14B**, **S5-nano**) |

**Decisão para o Pitch / aplicação InovaCAR — Desafio 03:** o **tradutor aberto
de referência** é **Ollama + `qwen2.5:14b`** (R$ 0 de API, **22/30** estrito,
**29/30** sem a UF redundante, **0** JSON inválido, p50 **15,1 s** / p95 **23,7 s**
em CPU na CPU-CASA, 18/12/2026). O **S5-nano** foi **medido e descartado** para
este papel (4/30 estrito). A Maritaca **`sabia-4`** (**30/30**, ≈ R$ 0,0085/pergunta)
permanece **provedor opcional** fora da URL do jurado — útil na área Administrativa
ou se o mantenedor optar por serviço pago na demo (`TERRALENS_TRADUTOR=maritaca`).

Comparativo resumido alinhado ao [README §8.2](../README.md#82-comparativo-dos-testes-de-tradução-em-linguagem-natural).

## Resultados Maritaca (03/12/2026)

Medição com `python services/api/avaliacao/medir.py --maritaca` na área
Administrativa. Tokens conforme `usage` da API.

| Modelo | Exatos (estrito) | Latência média | Tokens (30 perguntas) | Custo das 30 | Custo/pergunta |
|---|---|---|---|---|---|
| sabia-4 | **30/30** | 1,05 s | 46.552 entrada + 1.099 saída | R$ 0,2547 | **R$ 0,0085** |
| sabiazinho-4 | 27/30 | 0,80 s | 46.552 entrada + 1.124 saída | R$ 0,0510 | R$ 0,0017 |
| S5 | 26/30 | 1,49 s | 48.463 entrada + 4.949 saída | R$ 0,0366 | R$ 0,0012 |

Custo calculado com a tabela oficial da Maritaca (documentação consultada em
03/12/2026; preços por milhão de tokens, sem descontos de cache, noturno ou
flex): sabia-4 R$ 5,00 entrada / R$ 20,00 saída; sabiazinho-4 R$ 1,00 / R$ 4,00;
S5 R$ 0,50 / R$ 2,50.

Leitura das divergências Maritaca: das 7 divergências agregadas nos três modelos,
**6** são o mesmo padrão — `uf: "MT"` junto de `cod_municipio_ibge: ["5107925"]`,
campo redundante que **não altera o conjunto de imóveis**. Em equivalência de
resultados, `sabiazinho-4` faria **29/30** e o `S5` **30/30**. A única
divergência com efeito real no `sabiazinho-4` é "mais de 4 módulos fiscais"
traduzido como `modulos_fiscais_min: 4.01`.

## Medição 2026-12-18 (modelos abertos — CPU-CASA)

Mesmas 30 perguntas, **Ollama 0.40.23**. O Qwen2.5 14B usou o corpo do
`OllamaTradutor` do produto (com `format` do esquema do `Filtro`). GPU GTX 1050 Ti
**não usada** (`num_gpu 0`); medição em **CPU** (i5-11400F, 32 GiB RAM).

| Modelo | Tipo | Exatos (estrito) | Divergentes | Inválidos | Latência média | p50 | p95 | Custo por pergunta |
|---|---|---|---|---|---|---|---|---|
| Ollama `qwen2.5:14b` | Local, código aberto | **22/30** | 8 | **0** | 16,0 s | 15,10 s | 23,68 s | **R$ 0** de API |
| Ollama `s5-nano` | Local (Apache-2.0) | 4/30 | 26 | 0 | 7,40 s | 5,63 s | 25,19 s | R$ 0 de API |

**Qwen2.5 14B:** das 8 divergências, **7** são só UF redundante; a pergunta 18
("Imóveis de Sorriso inscritos em 2025") **omite o município** — efeito real.
Sem UF redundante: **29/30**. **S5-nano:** avaliado em modo Instruct sem `format`
(esquema Ollama devolvia JSON inválido); **descartado** como tradutor de referência
(22 das 26 divergências ainda são só UF redundante; as demais alteram o filtro —
ex.: `area_ha_max: 49` para "menos de 50 hectares").

**Latência:** comparação com a Maritaca não é direta — `sabia-4` foi serviço
externo (~1,05 s); Qwen2.5 14B rodou só em CPU local.

A proposta registada em 16/12 (manter Maritaca na demo até Ollama ≥ 25/30
estrito) foi **substituída** para o Desafio 3 pela referência aberta acima: o
repositório documenta reprodução com **R$ 0** e medição real em 18/12; a demo
pública na URL segue o tradutor configurado pelo mantenedor
(`docs/decisao-publicacao-terralens.md`).

## Governança de escopo (`POST /v1/perguntar`)

Para não banalizar o tradutor nem devolver território a curiosidades gerais, a
camada HTTP aplica três travas (ver `services/api/app/tradutor.py`):

1. **Heurística local** antes do fornecedor (ex.: copa do mundo sem contexto
   CAR, receita culinária, curiosidades financeiras) → HTTP **422**, **sem
   consumir** o teto da demo. Perguntas com sinais de imóvel rural / CAR
   (município, embargo, MapBiomas, “como fazer a consulta…”) passam para o
   modelo.
2. **Recusa do modelo** (`{"fora_do_escopo": true}` ou filtro vazio após
   chamada ao fornecedor) → HTTP **422** e **consome** uma pergunta do teto no
   modo público (não há `devolver` de cota após a chamada).
3. **Filtro vazio** após validação Pydantic (só `limite` padrão) → **422**,
   pedindo município, condição ou outro critério explícito — também após
   chamada ao fornecedor, portanto conta no teto.

As 30 perguntas de avaliação permanecem dentro do escopo; esta governança não
altera o gabarito da medição.

## Notas de honestidade

- O custo de entrada Maritaca domina (~1.552 tokens/pergunta) porque o prompt
  inclui o esquema JSON completo do `Filtro`. Cache de prompt **não foi usado**
  na medição de 03/12.
- Saída bruta Maritaca: `medicao-maritaca-2026-12-03.txt` (local, fora do repo).
- O mesmo instrumento serve outros fornecedores: `medir.py` sem argumentos
  (Ollama) ou `--maritaca` / `--grok`.