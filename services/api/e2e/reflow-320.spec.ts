import { test, expect, type Page } from "@playwright/test";

const rotas = [
  "/terralens/",
  "/terralens/consulta.html",
  "/terralens/triagem.html",
  "/terralens/acessibilidade.html",
];

/** Conteúdo que ultrapassa a viewport sem estar num contêiner rolável explícito. */
async function conteudoEstouraSemRolagem(page: Page): Promise<string[]> {
  return page.evaluate(() => {
    const vw = document.documentElement.clientWidth;
    const ancestralRolavel = (el: Element): boolean => {
      let anc: Element | null = el;
      while (anc) {
        const st = getComputedStyle(anc as HTMLElement);
        const ox = st.overflowX;
        if (ox === "auto" || ox === "scroll" || ox === "overlay") {
          const h = anc as HTMLElement;
          if (h.scrollWidth > h.clientWidth + 1) {
            return true;
          }
        }
        anc = anc.parentElement;
      }
      return false;
    };
    const culpados: string[] = [];
    for (const el of document.body.querySelectorAll("*")) {
      const h = el as HTMLElement;
      const r = h.getBoundingClientRect();
      if (r.width < 1 || r.height < 1) {
        continue;
      }
      if (r.right <= vw + 1) {
        continue;
      }
      if (ancestralRolavel(el)) {
        continue;
      }
      const tag = h.tagName.toLowerCase();
      const id = h.id ? `#${h.id}` : "";
      culpados.push(`${tag}${id}→${Math.round(r.right)}px`);
    }
    return culpados;
  });
}

for (const rota of rotas) {
  test(`REQ-09 sem overflow horizontal em 320px — ${rota}`, async ({ page }) => {
    await page.setViewportSize({ width: 320, height: 640 });
    await page.goto(rota, { waitUntil: "networkidle" });
    const estoura = await page.evaluate(() => {
      const raiz = document.documentElement;
      return raiz.scrollWidth > raiz.clientWidth + 1;
    });
    expect(estoura).toBe(false);
    const culpados = await conteudoEstouraSemRolagem(page);
    expect(culpados, JSON.stringify(culpados, null, 2)).toEqual([]);
  });
}

test("detector REQ-09 falha com bloco de 600px fora de rolagem", async ({ page }) => {
  await page.setViewportSize({ width: 320, height: 640 });
  await page.goto("/terralens/", { waitUntil: "networkidle" });
  await page.evaluate(() => {
    const bloco = document.createElement("div");
    bloco.id = "prova-reflow-600";
    bloco.style.width = "600px";
    bloco.style.height = "12px";
    document.body.appendChild(bloco);
  });
  const culpados = await conteudoEstouraSemRolagem(page);
  expect(culpados.some((c) => c.includes("prova-reflow-600"))).toBe(true);
});
