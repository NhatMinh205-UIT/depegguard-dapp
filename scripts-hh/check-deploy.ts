// Kiểm sau deploy cho Registry v2 + Certificate v2 đã deploy bằng Ignition (module DepegGuard) trên một mạng có lưu
// trạng thái (EQ4).
//
//   npx hardhat node                                                                      (cửa sổ khác)
//   npx hardhat ignition deploy ignition/modules/DepegGuard.ts --network localhost        (= npm run deploy:local)
//   npx hardhat run scripts-hh/check-deploy.ts --network localhost                         (= npm run check:local)
//
// Đọc địa chỉ từ nhật ký Ignition (ignition/deployments/chain-<id>/deployed_addresses.json), không nhập tay.
// Ví mong đợi: biến môi trường PUBLISHER_ADDRESS / VERIFIER_ADDRESS / MINTER_ADDRESS nếu có, mặc định ví số 1 / 2 / 3
// của node; admin = ví số 0 (người deploy cả hai contract).
// Thoát mã 1 nếu có dòng kiểm lỗi hoặc thiếu contract. Dùng process.exitCode thay vì process.exit(): trên Windows,
// process.exit() khi kết nối HTTP tới node còn mở làm Node sập (assert trong libuv) và trả mã thoát sai.
import { readFileSync } from "node:fs";
import { network, artifacts } from "hardhat";
import { getAddress, type Address, type Hex } from "viem";

import { frozenProvenance } from "../ignition/modules/DepegRegistry.ts";
import { checkCertificateDeployment } from "./lib/certificate-checks.ts";
import { checkRegistryDeployment, formatChecks, type Check } from "./lib/registry-checks.ts";

const REGISTRY_ID = "DepegRegistryV2#DepegRegistry";
const CERTIFICATE_ID = "DepegGuard#DepegEventCertificate";

const { viem } = await network.getOrCreate();
const client = await viem.getPublicClient();
const chainId = await client.getChainId();
const [admin, publisher, verifier, minter] = await viem.getWalletClients();

const addressesPath = new URL(`../ignition/deployments/chain-${chainId}/deployed_addresses.json`, import.meta.url);

function readDeployed(): Record<string, string> | null {
  try {
    return JSON.parse(readFileSync(addressesPath, "utf8"));
  } catch {
    console.error(`Không đọc được nhật ký Ignition cho chain ${chainId}. Chạy: npm run deploy:local`);
    return null;
  }
}

const env = (name: string, fallback: Address): Address => getAddress((process.env[name] as Address | undefined) ?? fallback);

const deployed = readDeployed();
if (deployed === null) {
  process.exitCode = 1;
} else {
  const missing = [REGISTRY_ID, CERTIFICATE_ID].filter((id) => !deployed[id]);
  if (missing.length > 0) {
    console.error(`Nhật ký Ignition chain ${chainId} thiếu: ${missing.join(", ")}. Chạy: npm run deploy:local`);
    process.exitCode = 1;
  } else {
    await report(getAddress(deployed[REGISTRY_ID]), getAddress(deployed[CERTIFICATE_ID]));
  }
}

async function report(registryAddress: Address, certificateAddress: Address): Promise<void> {
  const expected = {
    admin: getAddress(admin.account.address),
    publisher: env("PUBLISHER_ADDRESS", publisher.account.address),
    verifier: env("VERIFIER_ADDRESS", verifier.account.address),
    minter: env("MINTER_ADDRESS", minter.account.address),
  };

  const regArt = await artifacts.readArtifact("DepegRegistry");
  const certArt = await artifacts.readArtifact("DepegEventCertificate");
  const regChecks = await checkRegistryDeployment(client, registryAddress, regArt.abi, regArt.deployedBytecode as Hex, {
    admin: expected.admin,
    publisher: expected.publisher,
    verifier: expected.verifier,
    ...frozenProvenance(),
  });
  const certChecks = await checkCertificateDeployment(
    client, certificateAddress, certArt.abi, certArt.deployedBytecode as Hex, certArt.immutableReferences,
    { admin: expected.admin, minter: expected.minter, registry: registryAddress },
  );

  console.log(`Mạng       : chain ${chainId}`);
  console.log(`Registry   : ${registryAddress}`);
  console.log(`Certificate: ${certificateAddress}`);
  console.log(`Admin      : ${expected.admin}`);
  console.log(`Publisher  : ${expected.publisher}`);
  console.log(`Verifier   : ${expected.verifier}`);
  console.log(`Minter     : ${expected.minter}`);
  console.log("Kiểm lại Registry từ chuỗi:");
  console.log(formatChecks(regChecks));
  console.log("Kiểm lại Certificate từ chuỗi:");
  console.log(formatChecks(certChecks));
  const all: Check[] = [...regChecks, ...certChecks];
  const failed = all.filter((c) => !c.ok).length;
  console.log(failed === 0 ? `Tất cả ${all.length} dòng kiểm OK` : `${failed}/${all.length} dòng kiểm LỖI`);
  process.exitCode = failed === 0 ? 0 : 1;
}
