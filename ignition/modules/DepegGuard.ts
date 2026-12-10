// Ignition module: Registry v2 + Certificate v2 (CV2-4, docs/KE_HOACH_CHOT_2026-11-14.md §F.1, §H.2).
//
//   Mạng mô phỏng   : npx hardhat ignition deploy ignition/modules/DepegGuard.ts --parameters ignition/parameters/local.json
//   Hardhat node    : npx hardhat node   (cửa sổ khác)
//                     npm run deploy:local   (= ... --network localhost --parameters ignition/parameters/local.json)
//   Sepolia         : npm run deploy:sepolia (chỉ sau PRE "Sẵn sàng deploy" và T1 duyệt K6; tham số
//                     ignition/parameters/sepolia.json; bí mật xem đầu hardhat.config.ts).
//
// Dùng lại nguyên module DepegRegistryV2 (Registry, cấp PUBLISHER/VERIFIER, setProvenance), rồi:
//   deploy DepegEventCertificate(registry) và cấp MINTER_ROLE trên Certificate.
//
// Tham số BẮT BUỘC (qua --parameters <tệp.json>), không có giá trị mặc định (lý do: đầu DepegRegistry.ts):
//   { "DepegRegistryV2": { "publisher": "0x...", "verifier": "0x..." },
//     "DepegGuard":      { "minter": "0x..." } }
// Ví số 0 (người deploy) là admin của cả hai contract. Mạng local: ignition/parameters/local.json (ví 1, 2, 3).
// Sổ quyền của Certificate độc lập với Registry (L8): contract không cấm minter trùng admin; bước kiểm sau deploy
// báo lỗi nếu trùng (OP1, K3).
import { buildModule } from "@nomicfoundation/hardhat-ignition/modules";
import { keccak256, stringToHex } from "viem";

import RegistryModule from "./DepegRegistry.ts";

export const MINTER_ROLE = keccak256(stringToHex("MINTER_ROLE"));

export default buildModule("DepegGuard", (m) => {
  const { registry } = m.useModule(RegistryModule);
  const minter = m.getParameter<string>("minter");

  const certificate = m.contract("DepegEventCertificate", [registry], { from: m.getAccount(0) });
  m.call(certificate, "grantRole", [MINTER_ROLE, minter], { id: "grantMinter", from: m.getAccount(0) });

  return { registry, certificate };
});
