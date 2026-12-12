import { test, expect } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";

/** Telas públicas do Desafio 3 (d3-3, d3-1, d3-2) — mesmo escopo de REQ-10/REQ-11. */
const rotasDesafio3 = [
  { path: "/terralens/", rotulo: "painel d3-3" },
  { path: "/terralens/consulta.html", rotulo: "consulta d3-1" },
  { path: "/terralens/triagem.html", rotulo: "triagem d3-2" },
  { path: "/terralens/acessibilidade.html", rotulo: "declaração a11y" },
] as const;

const larguras = [320, 360, 390] as const;

for (const { path, rotulo } of rotasDesafio3) {
  for (const largura of larguras) {
    test(`REQ-11 axe zero serious/critical — ${rotulo} @ ${largura}px`, async ({ page }) => {
      await page.setViewportSize({ width: largura, height: 720 });
      await page.goto(path, { waitUntil: "networkidle" });
      const resultado = await new AxeBuilder({ page })
        .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"])
        .analyze();
      const graves = resultado.violations.filter(
        (v) => v.impact === "serious" || v.impact === "critical"
      );
      expect(graves, JSON.stringify(graves, null, 2)).toEqual([]);
    });
  }
}
