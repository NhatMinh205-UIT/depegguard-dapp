import { defineConfig, devices } from "@playwright/test";
import { mkdirSync, rmSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

// Cần Hardhat node ở 127.0.0.1:8545 đã deploy (ở gốc repo: npm run node:local, npm run deploy:local).
// Playwright tự bật backend FastAPI (cổng 8010, DB riêng cho test) và Vite (5173, proxy /api sang 8010).
//
// Chạy được trên Windows, macOS, Linux: không dùng cú pháp shell riêng (`VAR=x lệnh`, `mkdir -p`, `cd`);
// biến môi trường truyền qua `env`, thư mục chạy qua `cwd`, đường dẫn Python theo hệ điều hành.
const HERE = dirname(fileURLToPath(import.meta.url));
const BACKEND = resolve(HERE, "..", "backend");

// Python của .venv ở gốc repo (Windows: .venv\Scripts\python.exe). Dùng Python khác thì đặt E2E_PYTHON.
const PYTHON = process.env.E2E_PYTHON
  ?? resolve(HERE, "..", ".venv", process.platform === "win32" ? "Scripts/python.exe" : "bin/python");

// DB của lượt test: KHÔNG để trong test-results/ vì Playwright xoá thư mục đó đầu mỗi lượt,
// mà Windows không cho xoá tệp SQLite đang được backend mở (EBUSY).
const DB_DIR = join(HERE, ".e2e");
mkdirSync(DB_DIR, { recursive: true });
const DB_FILE = join(DB_DIR, "e2e.db");
// Mỗi lượt một DB mới (thao tác của lượt trước không làm lệch test). Backend còn chạy từ lượt trước
// (reuseExistingServer) thì Windows khoá tệp: bỏ qua, dùng tiếp DB đó.
// Chỉ xoá ở tiến trình chính: worker cũng nạp lại tệp cấu hình này, xoá lúc đó là mất DB giữa chừng.
if (!process.env.TEST_WORKER_INDEX) {
  try { rmSync(DB_FILE, { force: true }); } catch { /* tệp đang mở */ }
}
const DB_URL = `sqlite:///${DB_FILE.replace(/\\/g, "/")}`;

// Gói bằng chứng (B5): vault RSA riêng cho test trong .e2e/vault (đã .gitignore), tạo một lần; IPFS chạy khô.
// Ghi đè chain/RPC/Pinata để test luôn chạy trên Hardhat node, kể cả khi backend/.env đang cấu hình Sepolia.
const BACKEND_ENV = {
  DG_DATABASE_URL: DB_URL,
  DG_CHAIN_ID: "31337",
  DG_RPC_URL: "http://127.0.0.1:8545",
  DG_PINATA_JWT: "",
  DG_VAULT_DIR: join(DB_DIR, "vault"),
  DG_VAULT_KEY_PASSPHRASE: "mat-khau-vault-chi-de-test-e2e",
};

const q = (p: string) => `"${p}"`; // đường dẫn có dấu cách hoặc ký tự có dấu (vd "cũ")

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
      command: `${q(PYTHON)} scripts/vault_keys.py new-vault --if-missing && ${q(PYTHON)} -m alembic upgrade head && ` +
        `${q(PYTHON)} -m uvicorn depegguard.main:app --port 8010`,
      cwd: BACKEND,
      env: BACKEND_ENV,
      url: "http://127.0.0.1:8010/api/config", reuseExistingServer: true, timeout: 60_000,
    },
    {
      command: "npm run dev",
      cwd: HERE,
      env: { API_TARGET: "http://127.0.0.1:8010" },
      url: "http://localhost:5173", reuseExistingServer: true, timeout: 60_000,
    },
  ],
});
