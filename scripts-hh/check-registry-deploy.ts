// Kiểm sau deploy cho Registry v2 đã deploy bằng Ignition trên một mạng có lưu trạng thái (EQ4).
//
//   npx hardhat node                                                                      (cửa sổ khác)
//   npx hardhat ignition deploy ignition/modules/DepegRegistry.ts --network localhost
//   npx hardhat run scripts-hh/check-registry-deploy.ts --network localhost
//
// Đọc địa chỉ từ nhật ký Ignition (ignition/deployments/chain-<id>/deployed_addresses.json), không nhập tay.
// Ví mong đợi: tham số PUBLISHER_ADDRESS / VERIFIER_ADDRESS nếu có, mặc định ví số 1 / số 2 của node; admin = ví số 0.
// Thoát mã 1 nếu có dòng kiểm lỗi. Dùng process.exitCode thay vì process.exit(): trên Windows, process.exit() khi
// kết nối HTTP tới node còn mở làm Node sập (assert trong libuv) và trả mã thoát sai.
import { readFileSync } from "node:fs";
import { network, artifacts } from "hardhat";
import { getAddress, type Address, type Hex } from "viem";

import { frozenProvenance } from "../ignition/modules/DepegRegistry.ts";
import { checkRegistryDeployment, formatChecks } from "./lib/registry-checks.ts";

const FUTURE_ID = "DepegRegistryV2#DepegRegistry";

const { viem } = await network.getOrCreate();
const client = await viem.getPublicClient();
const chainId = await client.getChainId();
const [admin, publisher, verifier] = await viem.getWalletClients();

const addressesPath = new URL(`../ignition/deployments/chain-${chainId}/deployed_addresses.json`, import.meta.url);

function readDeployed(): string | null {
  try {
    const deployed: Record<string, string> = JSON.parse(readFileSync(addressesPath, "utf8"));
    if (!deployed[FUTURE_ID]) {
      console.error(`Nhật ký Ignition chain ${chainId} không có ${FUTURE_ID}`);
      return null;
    }
    return deployed[FUTURE_ID];
  } catch {
    console.error(`Không đọc được nhật ký Ignition cho chain ${chainId}. Chạy ignition deploy trước.`);
    return null;
  }
}

const registryAddress = readDeployed();
if (registryAddress === null) {
  process.exitCode = 1;
} else {
  await report(registryAddress);
}

async function report(registryAddress: string): Promise<void> {
const artifact = await artifacts.readArtifact("DepegRegistry");
const expected = {
  admin: getAddress(admin.account.address),
  publisher: getAddress((process.env.PUBLISHER_ADDRESS as Address | undefined) ?? publisher.account.address),
  verifier: getAddress((process.env.VERIFIER_ADDRESS as Address | undefined) ?? verifier.account.address),
  ...frozenProvenance(),
};

const checks = await checkRegistryDeployment(client, getAddress(registryAddress), artifact.abi, artifact.deployedBytecode as Hex, expected);
console.log(`Mạng     : chain ${chainId}`);
console.log(`Registry : ${registryAddress}`);
console.log(`Admin    : ${expected.admin}`);
console.log(`Publisher: ${expected.publisher}`);
console.log(`Verifier : ${expected.verifier}`);
console.log("Kiểm lại từ chuỗi:");
console.log(formatChecks(checks));
const failed = checks.filter((c) => !c.ok).length;
console.log(failed === 0 ? `Tất cả ${checks.length} dòng kiểm OK` : `${failed}/${checks.length} dòng kiểm LỖI`);
process.exitCode = failed === 0 ? 0 : 1;
}
