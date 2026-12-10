// Kiểm sau deploy cho Registry v2 + Certificate v2 đã deploy bằng Ignition (module DepegGuard) trên một mạng có lưu
// trạng thái (EQ4).
//
//   npx hardhat node                                                                      (cửa sổ khác)
//   npx hardhat ignition deploy ignition/modules/DepegGuard.ts --network localhost        (= npm run deploy:local)
//   npx hardhat run scripts-hh/check-deploy.ts --network localhost                         (= npm run check:local)
//
// Đọc địa chỉ từ nhật ký Ignition (ignition/deployments/chain-<id>/deployed_addresses.json), không nhập tay.
// Ví mong đợi, theo thứ tự ưu tiên: biến môi trường PUBLISHER_ADDRESS / VERIFIER_ADDRESS / MINTER_ADDRESS; tệp tham số
// Ignition PARAMS_FILE (cùng tệp đã dùng cho PRE và deploy); ví số 1 / 2 / 3 của node. admin = ví số 0 (người deploy).
// Sepolia chỉ có một ví (ADMIN) nên phải có PARAMS_FILE:
//   PARAMS_FILE=ignition/parameters/sepolia.json npx hardhat run scripts-hh/check-deploy.ts --network sepolia
// Thoát mã 1 nếu có dòng kiểm lỗi hoặc thiếu contract. Dùng process.exitCode thay vì process.exit(): trên Windows,
// process.exit() khi kết nối HTTP tới node còn mở làm Node sập (assert trong libuv) và trả mã thoát sai.
import { readFileSync } from "node:fs";
import { readDeploymentParameters } from "@nomicfoundation/hardhat-ignition/helpers";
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

const paramsFile = process.env.PARAMS_FILE?.trim() || undefined;
const params: Record<string, Record<string, unknown>> = paramsFile ? await readDeploymentParameters(paramsFile) : {};

/** Ví mong đợi của một role: biến môi trường, rồi tệp tham số, rồi ví của node (Sepolia không có ví số 1–3). */
function expectedRole(envName: string, moduleId: string, key: string, wallet: { account: { address: Address } } | undefined): Address {
  const fromEnv = process.env[envName]?.trim();
  const fromParams = params[moduleId]?.[key];
  const value = fromEnv || (typeof fromParams === "string" ? fromParams : undefined) || wallet?.account.address;
  if (value === undefined) {
    throw new Error(`Không biết ví ${key} mong đợi: đặt PARAMS_FILE (tệp tham số đã deploy) hoặc ${envName}`);
  }
  return getAddress(value);
}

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
    publisher: expectedRole("PUBLISHER_ADDRESS", "DepegRegistryV2", "publisher", publisher),
    verifier: expectedRole("VERIFIER_ADDRESS", "DepegRegistryV2", "verifier", verifier),
    minter: expectedRole("MINTER_ADDRESS", "DepegGuard", "minter", minter),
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
