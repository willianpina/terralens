# Regra R13 — MapBiomas Alerta

Definição da R13 (linha R13 do §8.3 do plano `plano/plano-inovacar.md`, texto literal):

| R13 MapBiomas Alerta | Só `statusName = "published"`. Na ficha, lista por alerta (`alertCode`, `detectedAt`, `publishedAt`, `alertAreaInCar`, `sources`); a frase do produtor diz a **quantidade**, sem somar áreas. **Nunca somar nem deduplicar contra PRODES/DETER** (R12). Em totais, cada `alertCode` conta uma vez sobre a união dos imóveis. Data de corte (R7) sobre `detectedAt`. Se a área do imóvel no Alerta diferir mais de 1% da área do WFS, mostrar o indício de outra versão do CAR. Sem alerta: "nenhum alerta validado do MapBiomas Alerta para este CAR até dd/mm/aaaa" (nunca "sem desmatamento"). Código ausente: "não encontrado no MapBiomas Alerta". Should na sprint-02, com fallback na Fatia B da sprint-05 |

## Como esta rodada aplica a R13

- Funções puras em `carcore/fatos/r13_mapbiomas.py` sobre as tabelas
  `alerta_mapbiomas`, `alerta_mapbiomas_imovel` e `mapbiomas_cobertura`
  (snapshot congelado de 2026-12-02, sem rede e sem geometria).
- Contagem por `alertCode` único; a quantidade desde o corte usa o corte
  R7 (`detectedAt` ≥ 2024-01-01, de `meta_corte()`).
- `sem_alertas` só para imóvel coberto; fora da cobertura, `nao_consultado`.
- Citação onde o resultado usar a fonte: "MapBiomas Alerta, CC BY 4.0, acessado em 02/12/2026" (data lida do manifest/cobertura, não escrita à mão no código de consulta).

## Ainda não implementado (S07)

A cláusula da R13 sobre a diferença de área — "Se a área do imóvel no
Alerta diferir mais de 1% da área do WFS, mostrar o indício de outra
versão do CAR" — **ainda não está implementada** nesta rodada. Ela entra
na S07, quando a comparação de áreas entre o Alerta e o WFS for
construída. O texto literal da R13 acima fica como está; nada nesta
rodada calcula essa diferença nem mostra esse indício.
