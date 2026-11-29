// Hardhat 3 — chỉ phục vụ G0 (docs/KE_HOACH_CHOT_2026-11-14.md §C.4, §L.6): build contract v1 nguyên trạng
// để so tương đương với scripts/compile.py. Chưa có mạng Sepolia, chưa có plugin (toolbox, Ignition, verify).
// Không cần secret, không cần kết nối ngoài (trừ lần đầu Hardhat tải solc 0.8.24).
import type { HardhatUserConfig } from "hardhat/config";

// Mọi thiết lập ảnh hưởng bytecode ghi rõ, khớp scripts/compile.py:
// solc 0.8.24, optimizer bật 200 runs, EVM shanghai, không dùng IR (viaIR=false),
// metadata giữ mặc định của solc (bytecodeHash "ipfs", appendCBOR true).
const v1Settings = {
  version: "0.8.24",
  settings: {
    optimizer: { enabled: true, runs: 200 },
    evmVersion: "shanghai",
    viaIR: false,
    metadata: { bytecodeHash: "ipfs", appendCBOR: true },
  },
};

const config: HardhatUserConfig = {
  solidity: {
    // Hai profile giống hệt nhau để build và (sau này) verify không lệch bytecode.
    profiles: {
      default: v1Settings,
      production: v1Settings,
    },
  },
  paths: {
    sources: "./contracts",
    artifacts: "./build-hh/artifacts",
    cache: "./build-hh/cache",
  },
};

export default config;
