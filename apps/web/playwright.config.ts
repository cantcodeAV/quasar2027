import { defineConfig } from "@playwright/test";

/** Needs PostgreSQL running, `npm run build`, and Docker for the sandbox. Uses its own database. */
export default defineConfig({
  testDir: "./tests",
  fullyParallel: true,
  workers: 4,
  timeout: 60_000,
  expect: { timeout: 15_000 },
  reporter: "list",
  use: { baseURL: "http://localhost:3100", trace: "off", timezoneId: "America/New_York" },
  webServer: [
    { command: "uv run python -m app.scripts.e2e_server 8100", cwd: "../api", url: "http://127.0.0.1:8100/health", timeout: 60_000, gracefulShutdown: { signal: "SIGTERM", timeout: 3000 } },
    { command: "npx next start --port 3100", url: "http://localhost:3100", env: { API_URL: "http://127.0.0.1:8100/api/v1" } },
    // Same site with nothing behind it, for the "API is down" checks.
    { command: "npx next start --port 3101", url: "http://localhost:3101", env: { API_URL: "http://127.0.0.1:9/api/v1" } },
  ],
});
