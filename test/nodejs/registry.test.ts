// Test TypeScript (node:test + viem) cho DepegRegistry v2 — G1-a.
//   1. Ignition deploy trên mạng mô phỏng + kiểm sau deploy (EQ4).
//   2. Luồng dữ liệu thật: 14 dòng sample_data/alerts.json, publish rồi attest, khớp expectedOutcome.
//   3. RB9 trên luồng thật: publisher đổi sang verifier không tự xác minh được.
// Chạy: npx hardhat test nodejs
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { before, describe, it } from "node:test";
import { network } from "hardhat";
import { getAddress, parseEventLogs, type Hex } from "viem";

import RegistryModule, { frozenProvenance, PUBLISHER_ROLE, VERIFIER_ROLE } from "../../ignition/modules/DepegRegistry.ts";
import { checkRegistryDeployment, formatChecks } from "../../scripts-hh/lib/registry-checks.ts";

type AlertRow = {
  localId: number;
  coin: string;
  predTs: number;
  horizonH: number;
  dir: "down" | "up";
  scoreE9: number;
  thetaE9: number;
  devSignedBps: number;
  realizedDevBps: number;
  expectedOutcome: "ConfirmedDepeg" | "NoDepeg";
};

const ALERTS: AlertRow[] = JSON.parse(readFileSync(new URL("../../sample_data/alerts.json", import.meta.url), "utf8")).alerts;
const OUTCOME = { Pending: 0, ConfirmedDepeg: 1, NoDepeg: 2 } as const;
const DIR = { down: 0, up: 1 } as const;

describe("DepegRegistry v2 qua Ignition", async () => {
  // Mạng mô phỏng mới, riêng cho tệp test này. Lưu ý: trên mạng mô phỏng Ignition KHÔNG lưu trạng thái deploy,
  // nên gọi deploy lần nữa sẽ tạo contract mới. Tính "chạy lại không deploy lặp" được kiểm trên Hardhat node
  // (mạng có lưu trạng thái) bằng scripts-hh/check-deploy.ts.
  const { viem, ignition } = await network.create();
  const publicClient = await viem.getPublicClient();
  const [admin, publisher, verifier] = await viem.getWalletClients();
  let registry: Awaited<ReturnType<typeof deploy>>["registry"];

  // Module không có ví mặc định (xem đầu ignition/modules/DepegRegistry.ts): luôn truyền tham số.
  async function deploy() {
    return ignition.deploy(RegistryModule, {
      parameters: { DepegRegistryV2: { publisher: publisher.account.address, verifier: verifier.account.address } },
    });
  }

  before(async () => {
    ({ registry } = await deploy());
  });

  it("EQ4: mọi dòng kiểm sau deploy đều OK", async () => {
    const hre = await import("hardhat");
    const artifact = await hre.artifacts.readArtifact("DepegRegistry");
    const checks = await checkRegistryDeployment(publicClient, registry.address, artifact.abi, artifact.deployedBytecode as Hex, {
      admin: getAddress(admin.account.address),
      publisher: getAddress(publisher.account.address),
      verifier: getAddress(verifier.account.address),
      ...frozenProvenance(),
    });
    const failed = checks.filter((c) => !c.ok);
    assert.equal(failed.length, 0, `kiểm sau deploy lỗi:\n${formatChecks(checks)}`);
    assert.ok(checks.length >= 11);
  });

  it("Ignition dùng hằng role khớp contract", async () => {
    assert.equal(await registry.read.PUBLISHER_ROLE(), PUBLISHER_ROLE);
    assert.equal(await registry.read.VERIFIER_ROLE(), VERIFIER_ROLE);
  });

  it("14 dòng alerts.json: publish rồi attest, kết quả khớp expectedOutcome", async () => {
    assert.equal(ALERTS.length, 14);
    for (const [i, row] of ALERTS.entries()) {
      const pubHash = await registry.write.publishAlert(
        [row.coin, BigInt(row.predTs), row.horizonH, DIR[row.dir], BigInt(row.scoreE9), BigInt(row.thetaE9),
          row.devSignedBps, `bafy-test-${row.localId}`],
        { account: publisher.account },
      );
      const pubReceipt = await publicClient.waitForTransactionReceipt({ hash: pubHash });
      const [published] = parseEventLogs({ abi: registry.abi, logs: pubReceipt.logs, eventName: "AlertPublished" });
      const alertId = published.args.alertId;
      assert.equal(alertId, BigInt(i + 1), "alertId tăng từ 1");

      const attHash = await registry.write.attestOutcome([alertId, row.realizedDevBps], { account: verifier.account });
      const attReceipt = await publicClient.waitForTransactionReceipt({ hash: attHash });
      const [attested] = parseEventLogs({ abi: registry.abi, logs: attReceipt.logs, eventName: "OutcomeAttested" });
      assert.equal(attested.args.outcome, OUTCOME[row.expectedOutcome], `localId ${row.localId}`);

      const stored = await registry.read.getAlert([alertId]);
      assert.equal(stored.outcome, OUTCOME[row.expectedOutcome]);
      assert.equal(stored.realizedDevBps, row.realizedDevBps);
      assert.equal(getAddress(stored.publisher), getAddress(publisher.account.address));
    }
    const confirmed = ALERTS.filter((r) => r.expectedOutcome === "ConfirmedDepeg").length;
    assert.equal(confirmed, 12);
    assert.equal((await registry.read.getAlertsByCoin(["UST"])).length, 10);
    assert.equal((await registry.read.getAlertsByCoin(["USDC"])).length, 4);
    assert.equal((await registry.read.getAlertsByCoin(["USDe"])).length, 0);
  });

  it("RB9 trên luồng thật: publisher đổi sang verifier không tự xác minh cảnh báo của mình", async () => {
    // Registry riêng cho test này: 14 dòng thật đã công bố hết ở test trên, mà RB15 chỉ nhận dòng thật.
    const { registry: fresh } = await deploy();
    assert.notEqual(getAddress(fresh.address), getAddress(registry.address), "phải là contract mới");
    const row = ALERTS[0];
    const hash = await fresh.write.publishAlert(
      [row.coin, BigInt(row.predTs), row.horizonH, DIR[row.dir], BigInt(row.scoreE9), BigInt(row.thetaE9),
        row.devSignedBps, "bafy-rb9"],
      { account: publisher.account },
    );
    const receipt = await publicClient.waitForTransactionReceipt({ hash });
    const [ev] = parseEventLogs({ abi: fresh.abi, logs: receipt.logs, eventName: "AlertPublished" });

    await fresh.write.revokeRole([PUBLISHER_ROLE, publisher.account.address], { account: admin.account });
    await fresh.write.grantRole([VERIFIER_ROLE, publisher.account.address], { account: admin.account });

    await assert.rejects(
      fresh.write.attestOutcome([ev.args.alertId, row.realizedDevBps], { account: publisher.account }),
      /khong tu xac minh/,
    );
  });

  it("RB12 trên luồng thật: không cấp được role thứ hai cho cùng một ví", async () => {
    await assert.rejects(
      registry.write.grantRole([PUBLISHER_ROLE, verifier.account.address], { account: admin.account }),
      /ConflictingRole/,
    );
  });
});
