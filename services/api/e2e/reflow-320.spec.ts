import { test, expect } from "@playwright/test";

const rotas = [
  "/terralens/",
  "/terralens/consulta.html",
  "/terralens/triagem.html",
  "/terralens/acessibilidade.html",
];

for (const rota of rotas) {
  test(`REQ-09 sem overflow horizontal em 320px — ${rota}`, async ({ page }) => {
    await page.setViewportSize({ width: 320, height: 640 });
    await page.goto(rota, { waitUntil: "networkidle" });
    const estoura = await page.evaluate(() => {
      const raiz = document.documentElement;
      return raiz.scrollWidth > raiz.clientWidth + 1;
    });
    expect(estoura).toBe(false);
  });
}
