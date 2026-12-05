import react from "@vitejs/plugin-react";
import { defineConfig, loadEnv } from "vite";

// Frontend và backend CÙNG ORIGIN (§D.3): khi phát triển, Vite proxy /api sang FastAPI; khi demo, FastAPI phục vụ bản build.
// /rpc -> Hardhat node để wagmi đọc chuỗi local cùng origin. MetaMask tự nối RPC theo mạng đã thêm trong ví.
export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), "");
  return {
    plugins: [react()],
    server: {
      proxy: {
        "/api": { target: env.API_TARGET ?? "http://127.0.0.1:8000" },
        "/rpc": { target: env.RPC_TARGET ?? "http://127.0.0.1:8545", changeOrigin: true, rewrite: () => "/" },
      },
    },
  };
});
