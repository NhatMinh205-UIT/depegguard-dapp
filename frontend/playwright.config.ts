import { defineConfig, devices } from "@playwright/test";

// Cần Hardhat node ở 127.0.0.1:8545 đã deploy (ở gốc repo: npm run node:local, npm run deploy:local).
// Playwright tự bật backend FastAPI (cổng 8010, DB riêng cho test) và Vite (5173, proxy /api sang 8010).
const DB = "sqlite:///../frontend/test-results/e2e.db";

export default defineConfig({
  testDir: "tests",
  testMatch: "*.spec.ts",
  globalSetup: "./tests/seed.ts",
  timeout: 60_000,
  workers: 1,
  reporter: [["list"]],
  use: { baseURL: "http://localhost:5173", ...devices["Desktop Chrome"] },
  webServer: [
    {
      command: `mkdir -p test-results && cd ../backend && DG_DATABASE_URL=${DB} ../.venv/bin/alembic upgrade head && ` +
        `DG_DATABASE_URL=${DB} ../.venv/bin/uvicorn depegguard.main:app --port 8010`,
      url: "http://127.0.0.1:8010/api/config", reuseExistingServer: true, timeout: 60_000,
    },
    { command: "API_TARGET=http://127.0.0.1:8010 npm run dev", url: "http://localhost:5173", reuseExistingServer: true, timeout: 60_000 },
  ],
});
