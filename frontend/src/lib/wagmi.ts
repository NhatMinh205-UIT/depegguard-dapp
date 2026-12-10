import { createConfig, http } from "wagmi";
import { hardhat, sepolia } from "wagmi/chains";
import { injected, mock } from "wagmi/connectors";

export const CHAIN = Number(import.meta.env.VITE_CHAIN_ID ?? 31337) === sepolia.id ? sepolia : hardhat;

// Ví test mặc định của Hardhat node (chỉ ĐỊA CHỈ công khai; node tự ký vì giữ khoá test). Chỉ dùng ở máy local.
// Theo ignition/modules: #0 admin, #1 publisher, #2 verifier, #3 minter.
export const TEST_WALLETS = {
  admin: "0xf39Fd6e51aad88F6F4ce6aB8827279cffFb92266",
  publisher: "0x70997970C51812dc3A010C7d01b50e0d17dc79C8",
  verifier: "0x3C44CdDdB6a900fa2b585dd299e03d12FA4293BC",
  minter: "0x90F79bf6EB2c4f870365E785982E1f101E93b906",
  viewer: "0x15d34AAf54267DB7D7c367839AAf71A00a2C6A65", // #4: không giữ role nào
} as const;

// ?mock=publisher|verifier|minter|admin|viewer: connector "mock" thay MetaMask cho test tự động (chỉ trên Hardhat local)
const mockRole = new URLSearchParams(window.location.search).get("mock") as keyof typeof TEST_WALLETS | null;
const mockAccount = CHAIN.id === hardhat.id && mockRole ? TEST_WALLETS[mockRole] ?? null : null;

export const config = createConfig({
  chains: [CHAIN],
  connectors: mockAccount ? [mock({ accounts: [mockAccount] })] : [injected()],
  // Khi dev, /rpc là proxy của Vite; bản build do FastAPI phục vụ thì nối thẳng Hardhat node (node cho phép CORS)
  transports: { [hardhat.id]: http(import.meta.env.DEV ? `${window.location.origin}/rpc` : "http://127.0.0.1:8545"), [sepolia.id]: http() },
});

declare module "wagmi" {
  interface Register {
    config: typeof config;
  }
}
