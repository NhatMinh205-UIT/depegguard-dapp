// Hardhat 3 — pipeline contract (docs/KE_HOACH_CHOT_2026-11-14.md §C.4).
//   G0  : build song song scripts/compile.py, export build-hh/export (EQ1–EQ3).
//   G1-a: test Solidity (+ fuzz) và test TypeScript cho Registry v2; Ignition deploy trên mạng local.
//   N12 : mạng sepolia + verify Etherscan. Bí mật KHÔNG nằm trong tệp này: đọc qua configVariable, chỉ khi dùng
//         đúng mạng/tác vụ đó (test, build, mạng local không cần). Thứ tự Hardhat tìm giá trị: biến môi trường,
//         rồi hardhat-keystore (tệp mã hoá trên máy, đặt bằng `npx hardhat keystore set <TÊN>`).
//           SEPOLIA_RPC_URL      URL RPC Sepolia (Alchemy/Infura) — có khoá API trong URL
//           SEPOLIA_PRIVATE_KEY  khoá riêng ví ADMIN/deployer (K3); Ignition cần để ký, MetaMask không ký thay được
//           ETHERSCAN_API_KEY    khoá Etherscan API v2 (một khoá dùng cho mọi chain) để verify
import { configVariable, defineConfig } from "hardhat/config";
import hardhatToolboxViem from "@nomicfoundation/hardhat-toolbox-viem";

// Mọi thiết lập ảnh hưởng bytecode ghi rõ, khớp scripts/compile.py:
// solc 0.8.24, optimizer bật 200 runs, EVM shanghai, không dùng IR (viaIR=false),
// metadata giữ mặc định của solc (bytecodeHash "ipfs", appendCBOR true).
const v1Settings = {
  version: "0.8.24",
  settings: {
    optimizer: { enabled: true, runs: 200 },
    evmVersion: "shanghai",
    viaIR: false,
    metadata: { bytecodeHash: "ipfs" as const, appendCBOR: true },
  },
};

export default defineConfig({
  plugins: [hardhatToolboxViem],
  solidity: {
    // Hai profile giống hệt nhau để build và (sau này) verify không lệch bytecode.
    profiles: {
      default: v1Settings,
      production: v1Settings,
    },
    // Test Solidity biên dịch tách khỏi contract: build/export của contract không phụ thuộc tệp test.
    splitTestsCompilation: true,
  },
  paths: {
    sources: "./contracts",
    tests: {
      solidity: "./test/solidity",   // *.t.sol (forge-std); Python test vẫn ở ./tests
      nodejs: "./test/nodejs",       // TypeScript (node:test + viem)
    },
    artifacts: "./build-hh/artifacts",
    cache: "./build-hh/cache",
  },
  test: {
    solidity: {
      profiles: {
        // Mặc định: 512 lượt fuzz, seed cố định (lặp lại được kết quả giữa các máy).
        default: {
          fuzz: { runs: 512, seed: "0x7727ea51af0441c20da14dcd68a15dac8c9ebd589c5be8fa8c87c1d3720450bc" },
          invariant: { runs: 128, depth: 64 },
        },
        // Kiểm kỹ trước khi đóng băng ABI / trước demo:  npx hardhat test solidity --test-profile deep
        deep: {
          fuzz: { runs: 10_000, seed: "0x7727ea51af0441c20da14dcd68a15dac8c9ebd589c5be8fa8c87c1d3720450bc" },
          invariant: { runs: 512, depth: 256 },
        },
      },
    },
  },
  networks: {
    // Mạng mô phỏng trong tiến trình (test, Ignition không --network).
    hardhatLocal: { type: "edr-simulated", chainType: "l1" },
    // Hardhat node chạy riêng: npx hardhat node  ->  http://127.0.0.1:8545 (chain 31337).
    localhost: { type: "http", chainType: "l1", url: "http://127.0.0.1:8545" },
    // Sepolia (chain 11155111). Chỉ deploy sau khi PRE báo "Sẵn sàng deploy" VÀ T1 duyệt K6.
    sepolia: {
      type: "http",
      chainType: "l1",
      chainId: 11155111,
      url: configVariable("SEPOLIA_RPC_URL"),
      accounts: [configVariable("SEPOLIA_PRIVATE_KEY")],
    },
  },
  // Verify chạy trên profile production (mặc định của verify và Ignition) = profile default ở trên.
  verify: {
    etherscan: { apiKey: configVariable("ETHERSCAN_API_KEY") },
  },
});
