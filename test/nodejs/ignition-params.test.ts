// Test tham số Ignition (lỗi gặp khi deploy Sepolia 06/12: HHE10723 "account index 1 > 1 available").
//   Module từng dùng m.getAccount(1..3) làm giá trị mặc định cho publisher/verifier/minter. Ignition vẫn kiểm chỉ số ví
//   của giá trị mặc định kể cả khi tệp tham số đã khai, nên trên mạng chỉ có 1 ví (Sepolia) module bị từ chối.
//   PRE không bắt được vì diễn tập chạy trên mạng mô phỏng 20 ví. Test này dựng đúng hoàn cảnh: mạng mô phỏng 1 ví.
// Chạy: npx hardhat test nodejs
import assert from "node:assert/strict";
import path from "node:path";
import { describe, it } from "node:test";
import { readDeploymentParameters } from "@nomicfoundation/hardhat-ignition/helpers";
import { network } from "hardhat";
import { getAddress, type Address } from "viem";

import DepegGuardModule, { MINTER_ROLE } from "../../ignition/modules/DepegGuard.ts";
import { PUBLISHER_ROLE, VERIFIER_ROLE } from "../../ignition/modules/DepegRegistry.ts";

const ROOT = path.resolve(import.meta.dirname, "..", "..");
type Params = { DepegRegistryV2: { publisher: Address; verifier: Address }; DepegGuard: { minter: Address } };
const readParams = async (file: string) => (await readDeploymentParameters(path.join(ROOT, file))) as unknown as Params;

describe("Tham số Ignition: deploy được trên mạng chỉ có ví deploy (như Sepolia)", async () => {
  it("ignition/parameters/local.json đúng ví số 1/2/3 của mạng local (deploy:local, Playwright, e2e backend dựa vào)", async () => {
    const { viem } = await network.create();
    const [, publisher, verifier, minter] = await viem.getWalletClients();
    const local = await readParams("ignition/parameters/local.json");
    assert.deepEqual(
      [local.DepegRegistryV2.publisher, local.DepegRegistryV2.verifier, local.DepegGuard.minter].map((a) => getAddress(a)),
      [publisher, verifier, minter].map((w) => getAddress(w.account.address)),
    );
  });

  it("mạng 1 ví + ignition/parameters/sepolia.json: deploy xong, role cấp đúng ví trong tệp", async () => {
    const { viem, ignition } = await network.create({ network: "hardhatLocal", override: { accounts: { count: 1 } } });
    const wallets = await viem.getWalletClients();
    assert.equal(wallets.length, 1, "mạng thử phải chỉ có 1 ví như Sepolia");
    const p = await readParams("ignition/parameters/sepolia.json");

    const { registry, certificate } = await ignition.deploy(DepegGuardModule, { parameters: p });

    assert.equal(await registry.read.hasRole([PUBLISHER_ROLE, getAddress(p.DepegRegistryV2.publisher)]), true);
    assert.equal(await registry.read.hasRole([VERIFIER_ROLE, getAddress(p.DepegRegistryV2.verifier)]), true);
    assert.equal(await certificate.read.hasRole([MINTER_ROLE, getAddress(p.DepegGuard.minter)]), true);
    assert.equal(await registry.read.getRoleMember([await registry.read.DEFAULT_ADMIN_ROLE(), 0n]), getAddress(wallets[0].account.address));
  });

  it("thiếu tham số: Ignition từ chối, không lặng lẽ cấp role cho ví nào khác", async () => {
    const { ignition } = await network.create({ network: "hardhatLocal", override: { accounts: { count: 1 } } });
    await assert.rejects(ignition.deploy(DepegGuardModule), /publisher|verifier|minter/i);
  });
});
