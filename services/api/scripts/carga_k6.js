/**
 * Carga de leitura Terralens (k6). Ver docs/escala.md.
 *
 *   k6 run services/api/scripts/carga_k6.js -e TERRALENS_BASE=http://127.0.0.1:8000
 */
import http from "k6/http";
import { check, sleep } from "k6";

const BASE = __ENV.TERRALENS_BASE || "http://127.0.0.1:8000";
const IBGE = __ENV.TERRALENS_IBGE || "5107925";

export const options = {
  scenarios: {
    leitura: {
      executor: "constant-arrival-rate",
      rate: 5,
      timeUnit: "1s",
      duration: "30s",
      preAllocatedVUs: 12,
      maxVUs: 24,
    },
  },
  thresholds: {
    http_req_failed: ["rate<0.05"],
  },
};

const headersJson = { "Content-Type": "application/json" };

export default function () {
  const resLista = http.get(`${BASE}/v1/municipios`);
  check(resLista, { "lista municipios 200": (r) => r.status === 200 });

  const resumo = http.get(`${BASE}/v1/municipios/${IBGE}/resumo`);
  check(resumo, { "resumo 200": (r) => r.status === 200 });

  const consulta = http.post(
    `${BASE}/v1/consultas`,
    JSON.stringify({
      cod_municipio_ibge: [IBGE],
      condicao_grupo: "analisado_com_pendencias",
      limite: 50,
    }),
    { headers: headersJson }
  );
  check(consulta, { "consulta 200": (r) => r.status === 200 });

  const mapa = http.post(
    `${BASE}/v1/mapa`,
    JSON.stringify({ cod_municipio_ibge: [IBGE], limite: 100 }),
    { headers: headersJson }
  );
  check(mapa, {
    "mapa 200 ou 503": (r) => r.status === 200 || r.status === 503,
  });

  const triagem = http.get(`${BASE}/v1/triagem`);
  check(triagem, { "triagem 200": (r) => r.status === 200 });

  sleep(0.05);
}