/// <reference types="vite/client" />

interface ImportMetaEnv {
  /** 31337 (Hardhat local, mặc định) hoặc 11155111 (Sepolia) */
  readonly VITE_CHAIN_ID?: string;
}
