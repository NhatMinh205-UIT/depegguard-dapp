// PRE — kiểm trước khi deploy module Ignition DepegGuard lên một mạng (_t1-ca-nhan/phase/PRE.md).
// CHỈ ĐỌC mạng đích, không gửi giao dịch. Thoát mã 1 nếu có dòng LỖI; chỉ deploy khi lệnh này báo "Sẵn sàng deploy".
//
//   Hardhat node:  npm run preflight:local
//   Mạng khác:     PARAMS_FILE=<tệp tham số Ignition> EXPECTED_CHAIN_ID=<id> EXPECTED_ADMIN=<ví admin> \
//                  npx hardhat run scripts-hh/preflight.ts --network <mạng>
//
// Biến môi trường (PowerShell: $env:PARAMS_FILE="..."):
//   PARAMS_FILE        tệp JSON đưa cho `ignition deploy --parameters` (cùng bộ đọc với Ignition). Bắt buộc ngoài local.
//   EXPECTED_CHAIN_ID  chainId phải khớp. Không khai thì chỉ chấp nhận Hardhat node (31337).
//   EXPECTED_ADMIN     ví ADMIN đã chốt (K3); phải là ví số 0 của mạng đích (ví Ignition dùng để deploy). Bắt buộc ngoài local.
// Dùng process.exitCode thay vì process.exit(): xem chú thích trong scripts-hh/check-deploy.ts.
import { execFileSync } from "node:child_process";
import { readFileSync } from "node:fs";
import path from "node:path";
import { readDeploymentParameters } from "@nomicfoundation/hardhat-ignition/helpers";
import hre from "hardhat";
import { formatEther, getAddress, type Address } from "viem";

import {
  checkArtifacts,
  checkBalance,
  checkJournal,
  checkTarget,
  checkWallets,
  FROZEN_ABI,
  parseChainId,
  requiredBalance,
  resolveRoles,
  type BuiltArtifact,
  type ContractName,
} from "./lib/preflight.ts";
import { formatChecks, type Check } from "./lib/registry-checks.ts";
import { rehearse } from "./lib/rehearsal.ts";

const ROOT = path.resolve(import.meta.dirname, "..");
const env = (name: string) => {
  const v = process.env[name];
  return v === undefined || v.trim() === "" ? undefined : v.trim();
};

function gitHead(): string | null {
  try {
    return execFileSync("git", ["rev-parse", "HEAD"], { cwd: ROOT, encoding: "utf8" }).trim();
  } catch {
    return null;
  }
}

function readBuild(): unknown {
  try {
    return JSON.parse(readFileSync(path.join(ROOT, "build-hh", "export", "build.json"), "utf8"));
  } catch {
    return null;
  }
}

const sections: Array<[string, Check[]]> = [];
const add = (title: string, checks: Check[]) => sections.push([title, checks]);

const target = await hre.network.getOrCreate();
try {
  const client = await target.viem.getPublicClient();
  const chainId = await client.getChainId();
  const wallets = await target.viem.getWalletClients();
  const paramsFile = env("PARAMS_FILE");

  // 1. Mạng
  let expectedChainId: number | undefined;
  try {
    expectedChainId = parseChainId(env("EXPECTED_CHAIN_ID"));
    add("Mạng", [checkTarget(chainId, expectedChainId)]);
  } catch (e) {
    add("Mạng", [{ name: "EXPECTED_CHAIN_ID đọc được", ok: false, detail: (e as Error).message }]);
  }

  // 2. Tham số và vai trò
  let params: unknown = undefined;
  const paramChecks: Check[] = [];
  if (paramsFile) {
    try {
      params = await readDeploymentParameters(path.resolve(paramsFile));
      paramChecks.push({ name: `đọc được tệp tham số ${paramsFile}`, ok: true });
    } catch (e) {
      paramChecks.push({ name: `đọc được tệp tham số ${paramsFile}`, ok: false, detail: (e as Error).message.split("\n")[0] });
    }
  }
  let roles = null;
  if (wallets.length === 0) {
    paramChecks.push({ name: "mạng đích có ví deploy (ví số 0)", ok: false, detail: "cấu hình accounts cho mạng này" });
  } else {
    const at = (i: number): Address => getAddress((wallets[i] ?? wallets[0]).account.address);
    const resolved = resolveRoles(params, {
      chainId,
      deployer: at(0),
      expectedAdmin: env("EXPECTED_ADMIN"),
      localDefaults: { publisher: at(1), verifier: at(2), minter: at(3) },
    });
    paramChecks.push(...resolved.checks);
    roles = resolved.roles;
  }
  add("Tham số và vai trò", paramChecks);

  // 3. Artifact (đúng thứ Ignition sẽ deploy)
  const artifacts = {} as Record<ContractName, BuiltArtifact>;
  for (const name of Object.keys(FROZEN_ABI) as ContractName[]) {
    const a = await hre.artifacts.readArtifact(name);
    artifacts[name] = { abi: a.abi, deployedBytecode: a.deployedBytecode };
  }
  add("Artifact", checkArtifacts(readBuild(), artifacts, gitHead()));

  // 4. Nhật ký Ignition của mạng đích
  const journal = await checkJournal(path.join(hre.config.paths.ignition, "deployments", `chain-${chainId}`));
  add("Nhật ký Ignition", [journal.check]);

  // 5. Diễn tập + ví + phí (cần đủ 4 ví hợp lệ)
  if (roles) {
    const rehearsal = await rehearse(hre, roles);
    add("Diễn tập trên mạng mô phỏng", rehearsal.checks);
    const walletChecks = await checkWallets(client, roles);
    if (rehearsal.gasUsed > 0n) {
      const fees = await client.estimateFeesPerGas().catch(async () => ({ maxFeePerGas: await client.getGasPrice() }));
      const need = requiredBalance(rehearsal.gasUsed, fees.maxFeePerGas);
      const balance = await client.getBalance({ address: roles.admin });
      walletChecks.push(checkBalance(balance, need, (w) => `${formatEther(w)} ETH`));
      console.log(
        `Ước phí: ${rehearsal.transactions} giao dịch, ${rehearsal.gasUsed} gas × ${fees.maxFeePerGas} wei/gas (maxFeePerGas hiện tại).`,
      );
    }
    add("Ví trên mạng đích", walletChecks);
    console.log(`Mạng       : chain ${chainId}`);
    console.log(`Admin      : ${roles.admin}  (ví deploy)`);
    console.log(`Publisher  : ${roles.publisher}`);
    console.log(`Verifier   : ${roles.verifier}`);
    console.log(`Minter     : ${roles.minter}`);
  } else {
    add("Diễn tập trên mạng mô phỏng", [
      { name: "diễn tập", ok: false, detail: "bỏ qua: chưa có đủ 4 ví hợp lệ (sửa các dòng LỖI ở trên)" },
    ]);
  }

  for (const [title, checks] of sections) {
    console.log(`${title}:`);
    console.log(formatChecks(checks));
  }
  const all = sections.flatMap(([, c]) => c);
  const failed = all.filter((c) => !c.ok).length;
  if (failed === 0) {
    const net = hre.globalOptions.network ?? "localhost";
    // Module không có ví mặc định: lệnh deploy luôn kèm tệp tham số (local: ví 1/2/3 của node, = localDefaults ở trên).
    const p = ` --parameters ${paramsFile ?? "ignition/parameters/local.json"}`;
    console.log(`Sẵn sàng deploy: ${all.length}/${all.length} dòng kiểm OK. Lệnh tiếp theo:`);
    console.log(`  npx hardhat ignition deploy ignition/modules/DepegGuard.ts --network ${net}${p}`);
    if (journal.state === "complete") console.log("  (đã deploy xong trước đó: Ignition sẽ báo không có gì mới để deploy)");
  } else {
    console.log(`KHÔNG deploy: ${failed}/${all.length} dòng kiểm LỖI.`);
  }
  process.exitCode = failed === 0 ? 0 : 1;
} finally {
  await target.close();
}
