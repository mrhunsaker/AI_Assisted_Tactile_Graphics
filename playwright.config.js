import { defineConfig } from "@playwright/test";

export default defineConfig({
  testDir: "./tests/e2e",
  timeout: 30_000,
  reporter: "list",
  use: {
    baseURL: "http://127.0.0.1:7572",
    browserName: "chromium",
    headless: true,
  },
  webServer: {
    command: "uv run --locked python -m app.main",
    url: "http://127.0.0.1:7572",
    timeout: 60_000,
    reuseExistingServer: !process.env.CI,
    env: { HOST: "127.0.0.1", PORT: "7572", LLM_PROVIDER: "ollama" },
  },
});
