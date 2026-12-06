// Ignition module: deploy DepegRegistry v2, cấp role, neo provenance (G1-a, docs/KE_HOACH_CHOT_2026-11-14.md §F.1).
//
//   Mạng mô phỏng   : npx hardhat ignition deploy ignition/modules/DepegRegistry.ts --parameters ignition/parameters/local.json
//   Hardhat node    : npx hardhat node   (cửa sổ khác)
//                     npx hardhat ignition deploy ignition/modules/DepegRegistry.ts --network localhost --parameters ignition/parameters/local.json
//   Sepolia         : npm run deploy:sepolia (chỉ sau PRE "Sẵn sàng deploy" và T1 duyệt K6; tham số
//                     ignition/parameters/sepolia.json; bí mật xem đầu hardhat.config.ts).
//
// Tham số BẮT BUỘC (qua --parameters <tệp.json>), không có giá trị mặc định:
//   { "DepegRegistryV2": { "publisher": "0x...", "verifier": "0x..." } }
// Ví số 0 (người deploy) là admin. Mạng local: ignition/parameters/local.json = ví số 1 publisher, số 2 verifier.
// Không dùng m.getAccount(n) làm mặc định: Ignition vẫn kiểm chỉ số ví của giá trị mặc định kể cả khi tệp tham số
// đã khai, nên trên Sepolia (chỉ 1 ví) sẽ báo HHE10723 và không deploy (lỗi gặp ngày 06/12). Thiếu tham số thì
// Ignition dừng, không lặng lẽ cấp role cho ví khác.
// RB12 chặn ngay trong contract nếu publisher/verifier trùng nhau hoặc trùng admin.
import { buildModule } from "@nomicfoundation/hardhat-ignition/modules";
import { readFileSync } from "node:fs";
import { keccak256, stringToHex } from "viem";

const ALERTS_JSON = new URL("../../sample_data/alerts.json", import.meta.url);

export const PUBLISHER_ROLE = keccak256(stringToHex("PUBLISHER_ROLE"));
export const VERIFIER_ROLE = keccak256(stringToHex("VERIFIER_ROLE"));

/** Hai băm đóng băng của repo ML, lấy từ khối `source` của sample_data/alerts.json (không chép tay). */
export function frozenProvenance(): { codeTreeSha256: `0x${string}`; xySha256: `0x${string}` } {
  const source = JSON.parse(readFileSync(ALERTS_JSON, "utf8")).source;
  const asBytes32 = (key: string): `0x${string}` => {
    const value = String(source[key] ?? "");
    if (!/^[0-9a-fA-F]{64}$/.test(value)) throw new Error(`sample_data/alerts.json: source.${key} không phải 32 byte hex`);
    return `0x${value.toLowerCase()}`;
  };
  return { codeTreeSha256: asBytes32("codeTreeSha256"), xySha256: asBytes32("xySha256") };
}

export default buildModule("DepegRegistryV2", (m) => {
  const publisher = m.getParameter<string>("publisher");
  const verifier = m.getParameter<string>("verifier");
  const { codeTreeSha256, xySha256 } = frozenProvenance();

  const registry = m.contract("DepegRegistry", [], { from: m.getAccount(0) });
  m.call(registry, "grantRole", [PUBLISHER_ROLE, publisher], { id: "grantPublisher", from: m.getAccount(0) });
  m.call(registry, "grantRole", [VERIFIER_ROLE, verifier], { id: "grantVerifier", from: m.getAccount(0) });
  m.call(registry, "setProvenance", [codeTreeSha256, xySha256], { id: "setProvenance", from: m.getAccount(0) });

  return { registry };
});
