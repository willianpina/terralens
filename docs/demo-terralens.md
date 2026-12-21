# Roteiro de vídeo — Terralens (≤ 3 minutos)

Demo do **Desafio 3 InovaCAR**: três superfícies com dados **reais** dos
snapshots **Sorriso/MT** (`5107925`) e **Rondonópolis/MT** (`5107602`).
Gravar na URL pública ou em local com o mesmo DuckDB ingerido (dois municípios;
ver `docs/publicar.md`).

**Duração alvo:** 2 min 45 s – 3 min 00 s.

## Antes de gravar

1. Confirmar `GET /v1/demo` → `modo_publico: true` e teto de perguntas (ex. **20**).
2. Confirmar `GET /v1/municipios` → lista com **5107925** e **5107602**.
3. Re-ingestão com MapBiomas em ambos os municípios se a triagem não mostrar
   **T-12** / coluna **[MB]** (`docs/publicar.md` §2; Sorriso `MAPBIOMAS_ID=2026-12-02`,
   Rondonópolis com `mapbiomas_alerta_municipio_5107602.json` no snapshot `2026-12-16`).
4. **Tradutor da narração oficial:** caminho aberto **Ollama + `qwen2.5:14b`**
   (`TERRALENS_TRADUTOR=ollama` em ambiente local) — benchmark em
   `docs/avaliacao-nl.md`. Na URL pública, usar o tradutor já configurado pelo
   mantenedor; **reserva** com filtros estruturados (sem modelo) se o tradutor falhar.
5. Tema **escuro** (padrão); opcionalmente mostrar alternância para **tema claro**
   (controle nas telas públicas).
6. Resolução **1280×720** ou **1920×1080**; zoom do browser **100%**.

## O que **não** mostrar neste vídeo

- **APA Dunas** / lote R10 com 17 códigos UC: existe no snapshot para prova
  técnica, mas **não** é fluxo normal da inscrição. Não filtrar por “APA Dunas”,
  não abrir triagem só com esses códigos, não apresentar como caso de uso
  principal.
- Área Administrativa, `/docs` OpenAPI (404 no modo público).
- Perguntas inventadas que não correspondam ao filtro devolvido pela API.
- Dependência narrativa de “tradutor Maritaca” como **único** caminho da demo
  (citar o aberto de referência; Maritaca só como provedor opcional).

## Roteiro (fala sugerida + ecrã)

| Tempo | Onde | O que fazer / dizer |
| --- | --- | --- |
| **0:00–0:45** | `/terralens/` (painel **d3-3**) | Abrir o painel. Usar o **seletor de município** — mostrar **Sorriso/MT** (KPIs, MapBiomas **80/69/63**, série 2026) e alternar para **Rondonópolis/MT** (**27/21/26** MapBiomas, totais IBGE conforme README §3). Mencionar aviso: leitura de bases públicas, não é parecer do órgão. Opcional: alternar tema claro/escuro. |
| **0:45–1:50** | `/terralens/consulta.html` (**d3-1**) | Pergunta em português (ex.: *“Quais imóveis com pendências em Sorriso mudaram de condição em 2026?”*) com **Ollama + qwen2.5:14b** em local, ou o tradutor da URL pública. Mostrar chips do filtro, KPIs, mapa, **Como a resposta foi obtida**. No recorte de Sorriso inteiro, o 4º KPI mostra **63** imóveis com alerta válido e a nota **106 ocorrências por imóvel**. |
| **1:50–2:35** | `/terralens/triagem.html` (**d3-2**) | Lote público (**5.836** imóveis dos dois municípios). Coluna **alertas MapBiomas validados [MB]** e rastreabilidade CC BY 4.0. Linha com **9** alertas (`BAFA0A74…`). |
| **2:35–2:55** | Triagem | Clicar em **Exportar dados**. No modal, conferir **Registros**, a tabela recolhível **Fontes** e o nome do arquivo; escolher **CSV**, **JSON** ou **Pacote ZIP** e **Baixar arquivo**. O arquivo espelha `GET /v1/triagem` (fatos públicos, sem score). O painel municipal não exporta arquivo. |
| **2:55–3:00** | Qualquer tela ou URL | Fecho: Terralens — dois municípios MT, tradutor aberto documentado, dados do snapshot; Apache-2.0. URL ou `docs/publicacoes.md`. |

## Pergunta de reserva (se o tradutor falhar)

**Filtros estruturados:** município Sorriso, condição *analisado com pendências*,
alteração de condição entre `2026-01-01` e `2026-12-31`, **Consultar com estes
filtros** — sem modelo de linguagem.

## Checklist pós-gravação

- [ ] Áudio sem dados pessoais de titular CAR.
- [ ] Nenhum frame com chave API ou ecrã Admin.
- [ ] Fluxo sem APA Dunas como exemplo principal.
- [ ] Seletor com **dois** municípios visível no painel.
- [ ] Duração ≤ 3 minutos.

## Referências

- `docs/tela-terralens.md` — descrição das telas d3-*
- `docs/escopo-pitch-d3.md` — escopo Pitch / InovaCAR D03
- `docs/publicacoes.md` — URL e commit da demo
- `docs/acessibilidade.md` — declaração WCAG (opcional mencionar em anexo)
- `docs/avaliacao-nl.md` — medição Qwen2.5 14B (18/12/2026)