import { defineConfig } from "@playwright/test";

export default defineConfig({
  testDir: ".",
  timeout: 60_000,
  use: {
    baseURL: "http://127.0.0.1:18765",
  },
  webServer: {
    command: "python serve_test.py",
    cwd: __dirname,
    url: "http://127.0.0.1:18765/terralens/",
    reuseExistingServer: !process.env.CI,
    timeout: 120_000,
  },
});
