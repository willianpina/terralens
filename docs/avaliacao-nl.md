# Avaliação da consulta em linguagem natural (decisão W5)

Medição das 30 perguntas de `services/api/avaliacao/perguntas.json`
contra os três modelos da Maritaca AI oferecidos na área
Administrativa, em 03/12/2026, com
`python services/api/avaliacao/medir.py --maritaca`.

Método: cada pergunta é traduzida pelo modelo para o `Filtro` fechado
do motor e comparada com o gabarito (`filtro_esperado`, revisado pela
equipa). A classificação é estrita — **exato** (Filtro validado igual
ao gabarito), **divergente** (Filtro válido, mas diferente) ou
**invalido** (saída que o `Filtro` rejeita). A latência é só a da
tradução (chamada ao fornecedor); a execução no motor é medida à
parte. Os tokens são os que a API da Maritaca reporta em `usage`.

## Resultados

| Modelo | Exatos (estrito) | Latência média | Tokens (30 perguntas) | Custo das 30 | Custo/pergunta |
|---|---|---|---|---|---|
| sabia-4 | **30/30** | 1,05 s | 46.552 entrada + 1.099 saída | R$ 0,2547 | **R$ 0,0085** |
| sabiazinho-4 | 27/30 | 0,80 s | 46.552 entrada + 1.124 saída | R$ 0,0510 | R$ 0,0017 |
| S5 | 26/30 | 1,49 s | 48.463 entrada + 4.949 saída | R$ 0,0366 | R$ 0,0012 |

Custo calculado com a tabela oficial da Maritaca (documentação
consultada em 03/12/2026; preços por milhão de tokens, sem descontos
de cache, noturno ou flex): sabia-4 R$ 5,00 entrada / R$ 20,00 saída;
sabiazinho-4 R$ 1,00 / R$ 4,00; S5 R$ 0,50 / R$ 2,50.

## Medição 2026-12-16 (fechamento inscrição — CPU-CASA)

- **Maritaca sabia-4:** não reexecutado (chave não disponível nesta sessão). Referência permanece **30/30**, latência média **1,05 s** (03/12/2026 acima).
- **Ollama (`qwen2.5:14b` padrão):** **não medido** — serviço Ollama não estava em execução local em 16/12. Hardware disponível: 32 GiB RAM, i5-11400F, GTX 1050 Ti 4 GiB.
- **Script:** `medir.py` passou a reportar **p50/p95** de latência além da média (sem alterar classificação exato/divergente/inválido).

**Proposta (Etapa 4.6):** manter **Maritaca sabia-4** como fornecedor da demo pública até correr Ollama com **≥ 25/30** exatos e p95 aceitável; o caminho aberto (`TERRALENS_TRADUTOR=ollama`) segue documentado no README para quem reproduz o código.

## Medição 2026-12-18 (modelos abertos no Ollama local — CPU-CASA)

Medição das mesmas 30 perguntas de `services/api/avaliacao/perguntas.json`,
com a mesma classificação estrita (exato · divergente · inválido), feita na
CPU-CASA em 18/12/2026 com o **Ollama 0.40.23**. O Qwen2.5 14B usou o mesmo
corpo do `OllamaTradutor` do produto (com `format` do esquema do `Filtro`).
A GPU **GTX 1050 Ti não foi usada** (PTX CUDA incompatível com esta versão do
Ollama; `num_gpu 0`), portanto a medição correu **em CPU**: Intel Core
i5-11400F, 32 GiB de RAM.

| Modelo | Tipo | Exatos (estrito) | Divergentes | Inválidos | Latência média | p50 | p95 | Custo por pergunta |
|---|---|---|---|---|---|---|---|---|
| Ollama `qwen2.5:14b` | Local, código aberto | **22/30** | 8 | **0** | 16,0 s | 15,10 s | 23,68 s | **R$ 0** de API |
| Ollama `s5-nano` (Maritaca S5-nano, GGUF Q4_K_M, Apache-2.0) | Local, código aberto | 4/30 | 26 | 0 | 7,40 s | 5,63 s | 25,19 s | R$ 0 de API |

Leitura das divergências do **Qwen2.5 14B**:

- Das 8 divergências, **7** são o mesmo padrão já visto na Maritaca: o modelo
  acrescenta `uf: "MT"` junto de `cod_municipio_ibge: ["5107925"]`, campo
  redundante que não altera o conjunto de imóveis devolvido.
- A divergência restante (pergunta 18, "Imóveis de Sorriso inscritos em 2025")
  **omite o município** e acrescenta `cursor: null`: essa tem efeito real.
- Desconsiderando apenas a UF redundante, o Qwen2.5 14B equivale a **29/30**.
- Nenhum **JSON inválido** (0/30) e nenhuma indisponibilidade.

Leitura das divergências do **S5-nano**: foi executado em modo Instruct
(`think` desligado), sem `format` do esquema, porque o esquema do Ollama
devolvia JSON escapado e inválido. 22 das 26 divergências são só a UF
redundante; as demais alteram o filtro (condição duplicada em `condicao`,
"menos de 50 hectares" traduzido como `area_ha_max: 49`, início do período de
retificação em 2025 em vez de 2026).

**Latência:** a comparação com a Maritaca não é direta — o `sabia-4` foi medido
como serviço externo (média 1,05 s) e o Qwen2.5 14B rodou só em CPU nesta máquina.

## Leitura das divergências

Das 7 divergências, 6 são o mesmo padrão: o modelo acrescenta
`uf: "MT"` junto de `cod_municipio_ibge: ["5107925"]` (Sorriso-MT) —
campo redundante que **não altera o conjunto de imóveis devolvido**.
Em equivalência de resultados, sabiazinho-4 faria 29/30 e o S5 30/30.
A única divergência com efeito real é do sabiazinho-4: "mais de 4
módulos fiscais" traduzido como `modulos_fiscais_min: 4.01`.

## Governança de escopo (`POST /v1/perguntar`)

Para não banalizar o tradutor nem devolver território a curiosidades
gerais, a camada HTTP aplica três travas (ver `services/api/app/tradutor.py`):

1. **Heurística local** antes do fornecedor (ex.: copa do mundo sem contexto
   CAR, receita culinária, curiosidades financeiras) → HTTP **422**, **sem
   consumir** o teto da demo. Perguntas com sinais de imóvel rural / CAR
   (município, embargo, MapBiomas, “como fazer a consulta…”) passam para o
   modelo.
2. **Recusa do modelo** (`{"fora_do_escopo": true}` ou filtro vazio após
   chamada paga) → HTTP **422** e **consome** uma pergunta do teto no modo
   público (a Maritaca já foi chamada; não há `devolver` de cota).
3. **Filtro vazio** após validação Pydantic (só `limite` padrão) → **422**,
   pedindo município, condição ou outro critério explícito — também após
   chamada ao fornecedor, portanto conta no teto.

As 30 perguntas de avaliação permanecem dentro do escopo; esta governança
não altera o gabarito da medição.

## Decisão

O **sabia-4 continua a ser o modelo por defeito**: é o único com
30/30 na comparação estrita, custa menos de um centavo por pergunta
(R$ 0,0085) e responde em ~1 s. O sabiazinho-4 (5× mais barato e mais
rápido) fica como alternativa na área Administrativa; o S5, apesar do
menor custo por pergunta, é o mais lento nesta tarefa.

Notas de honestidade da medição:

- O custo de entrada domina (~1.552 tokens/pergunta) porque o prompt
  inclui o esquema JSON completo do `Filtro`. Cache de prompt do
  fornecedor reduziria esse custo, mas **não foi usado** nesta
  medição — os valores acima são os da tarifa cheia.
- A saída bruta da medição ficou guardada localmente
  (`medicao-maritaca-2026-12-03.txt`, fora do repositório).
- Medição anterior com outros fornecedores (Ollama local, Grok) usa o
  mesmo instrumento: `medir.py` sem argumentos ou com `--grok`.
