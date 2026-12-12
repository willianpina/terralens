# Registo de publicações — Terralens (demo InovaCAR D03)

Ficha **imutável de referência** da demo pública no arranque do épico
*fechamento D03 + MapBiomas* (2026-12-11). Atualizações futuras de deploy
devem acrescentar uma nova secção datada; não reescrever o baseline abaixo.

## Baseline em produção (W4)

| Campo | Valor |
| --- | --- |
| **URL da demo** | https://147-15-35-197.sslip.io/terralens |
| **Commit deployado** | `6baae19` |
| **Validade TLS (certificado)** | **04/03/2027** |

### Superfícies expostas nesta URL

- Painel municipal: `/terralens/`
- Consulta inteligente: `/terralens/consulta.html`
- Triagem em lote: `/terralens/triagem.html`
- Acessibilidade: `/terralens/acessibilidade.html` *(após republicação com este épico)*

Modo público: `GET https://147-15-35-197.sslip.io/v1/demo` deve reportar
`modo_publico: true`. Admin e OpenAPI ficam 404 (ver
`docs/decisao-publicacao-terralens.md`).

### Nota pós-épico (T-12 / MapBiomas na triagem)

O commit `6baae19` antecede a materialização **T-12** na ingestão e a coluna
`alertas_mapbiomas_validados` na triagem ao vivo. Depois de merge e deploy
deste épico, o mantenedor deve:

1. Seguir `docs/publicar.md` §2 (re-ingestão com `MAPBIOMAS_ID=2026-12-02`).
2. Republicar e registar **nova** linha neste ficheiro (URL, commit novo, TLS).

## Republicação 2026-12-12 (consulta/triagem UX + escopo NL)

| Campo | Valor |
| --- | --- |
| **URL da demo** | https://147-15-35-197.sslip.io/terralens |
| **Commit** | `38f8298` |
| **Validade TLS** | Igual ao baseline (**04/03/2027**, salvo renovação no host) |

Alterações: barra horizontal da tabela (`scroll-hbar.js`), região `.tabela-scroller` em consulta e triagem, filtro heurístico de perguntas fora do escopo CAR na API (`/v1/perguntar`). **Não** exige re-ingestão DuckDB (§2 de `docs/publicar.md`); bastam `git pull` e `systemctl restart terralens-api`.

## Como verificar TLS

No host ou máquina com acesso à URL:

```bash
echo | openssl s_client -connect 147-15-35-197.sslip.io:443 -servername 147-15-35-197.sslip.io 2>/dev/null | openssl x509 -noout -enddate
```

A data `notAfter` deve coincidir com a validade registada na tabela acima
(enquanto o certificado não for renovado).

## Referências

- `docs/demo-terralens.md` — roteiro de vídeo ≤ 3 min (InovaCAR)
- `docs/licencas-fontes.md` — MapBiomas CC BY 4.0 e demais fontes
- `docs/pos-inscricao.md` — escopo pós-inscrição (Gov.br, etc.)
- `docs/publicar.md` — procedimento de deploy e re-ingestão
- `docs/decisao-publicacao-terralens.md` — contrato modo público
