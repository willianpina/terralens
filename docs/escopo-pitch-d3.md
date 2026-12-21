# Escopo — Pitch e aplicação InovaCAR Desafio 03

Documento de **produto** para fechar o escopo do Pitch e dos anexos do edital
Enap 299/2026 — Desafio 03. Todos os números abaixo vêm do [README](../README.md)
(seções 1, 3, 4, 6 e 8), de `docs/avaliacao-nl.md` e de `docs/escala.md` —
sem métricas inventadas.

## Problema

O CAR reúne milhões de perímetros **declarados**; desmatamento e embargo vêm de
**outras** fontes (MapBiomas Alerta, PRODES, DETER, IBAMA). Quem fiscaliza, concede
crédito ou pesquisa precisa cruzar bases manualmente, sem rastreabilidade clara por
fato. O Terralens entrega **leitura auditável** das bases públicas — não parecer
nem certidão do órgão.

## O que demonstramos hoje

| Superfície | Valor para o jurado |
| --- | --- |
| **Painel municipal (d3-3)** | KPIs por município, mapa amostra, MapBiomas municipal, IBAMA, PRODES/DETER, série 2026. Sem exportação de arquivo |
| **Consulta inteligente (d3-1)** | Pergunta em português → `Filtro` fechado explicado + mapa/tabela; botão **Exportar dados** (CSV, JSON ou Pacote ZIP) |
| **Triagem em lote (d3-2)** | Até 500 CARs por pedido; coluna **`alertas_mapbiomas_validados` [MB]** com CC BY 4.0; o mesmo botão **Exportar dados** |

URL pública: https://147-15-35-197.sslip.io/terralens/ — registo em
`docs/publicacoes.md`. Modo visitante: `GET /v1/demo` → `modo_publico: true`.

## Diferenciação frente à Consulta Pública do CAR

A [Consulta Pública do CAR](https://consulta.car.gov.br/) mostra o **declarado**
no SICAR. O Terralens **não substitui** o portal; **complementa** com:

- Cruzamento **MapBiomas Alerta** validado (Regra R13, `alertCode` único).
- Triagem em **lote** com **Exportar dados** (CSV, JSON ou Pacote ZIP) e fonte por fato.
- Salvaguarda **`indicio_outra_versao_car`** quando área diverge >1% entre bases.
- Pergunta em linguagem natural com filtro **fechado** (sem SQL livre) e explicação na tela.

Tabela completa: README §4.

## Cobertura multi-município (Mato Grosso)

| IBGE | Município | CAR (perímetros) | MapBiomas (alertas · cruzados · imóveis) | Snapshot CAR |
| --- | --- | ---: | ---: | --- |
| `5107925` | Sorriso/MT | 2.897 | 80 · 69 · 63 | `2026-11-18` |
| `5107602` | Rondonópolis/MT | 2.939 | 27 · 21 · 26 | `2026-12-16` |

- **API:** `GET /v1/municipios` lista IBGE presentes no DuckDB; painel com **seletor**.
- **Triagem pública:** lote com **5.836** imóveis (dois municípios).
- **Carga:** k6 documentado em `docs/escala.md` (CPU-CASA, 16/12/2026).

## Tradutor aberto de referência (benchmark real)

Para o Desafio 03 promovemos reprodução **sem custo de API**:

| Modelo | Exatos (estrito) | Sem UF redundante | JSON inválido | p50 / p95 | Custo |
| --- | --- | --- | --- | --- | --- |
| **Ollama `qwen2.5:14b`** | **22/30** | **29/30** | **0** | 15,1 s / 23,7 s | **R$ 0** |
| Ollama `s5-nano` | 4/30 | 26/30 | 0 | 5,63 s / 25,19 s | R$ 0 (descartado para referência) |
| Maritaca `sabia-4` (opcional) | 30/30 | 30/30 | — | ~1,05 s média | ≈ R$ 0,0085/pergunta |

Medição 18/12/2026, CPU-CASA, Ollama 0.40.23, só CPU — detalhes em
`docs/avaliacao-nl.md`. **Maritaca** é provedor opcional fora da narrativa obrigatória
da URL do jurado.

## Matriz de custos (resumo README §8.3)

| Item | Custo |
| --- | --- |
| Código Terralens (Apache-2.0) | R$ 0 |
| Dados públicos (CAR, INPE, IBAMA, MapBiomas CC BY 4.0) | R$ 0 (+ atribuição MapBiomas) |
| Pergunta NL com Ollama + `qwen2.5:14b` | R$ 0 de API |
| Pergunta NL com Maritaca (opcional) | ≈ R$ 0,0085; teto 20 ≈ R$ 0,17 |
| Painel, consulta estruturada, triagem, mapa | R$ 0 (sem LLM) |
| Infraestrutura VM demo | Documentada; sem preço de servidor no repo |

## Governança da demo

- Teto **`POST /v1/perguntar`:** **20** por instância em produção
  (`TERRALENS_PERGUNTAR_LIMITE=20`, `GET /v1/demo`).
- Heurística de escopo CAR e HTTP 422 — `docs/avaliacao-nl.md`.
- Modo público: Admin e OpenAPI dinâmicos em **404**; LGPD e a11y WCAG 2.2 AA
  documentados.

## Roteiro sugerido do Pitch (≤ 3 min)

Siga `docs/demo-terralens.md`:

1. Painel com **seletor** Sorriso → Rondonópolis e bloco MapBiomas municipal.
2. Consulta em português com **tradutor aberto** (ou filtros estruturados de reserva).
3. Triagem com coluna **[MB]** e **Exportar dados** (CSV, JSON ou Pacote ZIP no modal).
4. Fecho: código aberto, snapshots verificáveis, complemento auditável ao CAR oficial.

Opcional: alternância tema claro/escuro (acessibilidade).

## Fora deste escopo (pós-inscrição)

Login Gov.br, quota por IP, refresh automático de snapshot — `docs/pos-inscricao.md`.
Contrato de publicação (fora do âmbito deste resumo): `docs/decisao-publicacao-terralens.md`.

## Referências cruzadas

| Documento | Conteúdo |
| --- | --- |
| [README](../README.md) | Vitrine, indicadores, arquitetura, curl, comparativo NL, matriz de custos |
| [docs/avaliacao-nl.md](avaliacao-nl.md) | Decisão W5 e medições 03/12 e 18/12 |
| [docs/escala.md](escala.md) | Segundo município, k6 |
| [docs/demo-terralens.md](demo-terralens.md) | Script do vídeo |
| [docs/checklist-fechamento-d03.md](checklist-fechamento-d03.md) | Fechamento técnico D03 |
| [docs/licencas-fontes.md](licencas-fontes.md) | Atribuições MapBiomas por município |