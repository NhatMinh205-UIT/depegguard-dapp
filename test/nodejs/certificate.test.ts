// Test TypeScript (node:test + viem) cho Registry v2 + Certificate v2 qua module Ignition DepegGuard — CV2-4.
//   1. EQ4: kiểm sau deploy của cả Registry và Certificate đều OK.
//   2. Luồng dữ liệu thật: 14 dòng sample_data/alerts.json -> publish -> attest -> mint cho 12 cảnh báo Confirmed,
//      2 cảnh báo NoDepeg bị chặn; verifyCertificate khớp getAlert và block của giao dịch mint.
//   3. Chuyển NFT (NC6), không mint lại (NC3), hai sổ quyền độc lập (NC1, L8).
//   4. Bước kiểm sau deploy bắt được cấu hình sai (minter trùng admin, Certificate trỏ nhầm Registry).
// Chạy: npx hardhat test nodejs
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { before, describe, it } from "node:test";
import { network } from "hardhat";
import { getAddress, parseEventLogs, zeroAddress, type Address, type Hex } from "viem";

import DepegGuardModule, { MINTER_ROLE } from "../../ignition/modules/DepegGuard.ts";
import { frozenProvenance } from "../../ignition/modules/DepegRegistry.ts";
import { checkCertificateDeployment } from "../../scripts-hh/lib/certificate-checks.ts";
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
const DIR = { down: 0, up: 1 } as const;
const uriOf = (localId: number) => `ipfs://bafy-cert-${localId}`;

describe("DepegGuard (Registry v2 + Certificate v2) qua Ignition", async () => {
  const hre = await import("hardhat");
  const { viem, ignition } = await network.create();
  const publicClient = await viem.getPublicClient();
  const [admin, publisher, verifier, minter, , buyer] = await viem.getWalletClients();
  let registry: Awaited<ReturnType<typeof deploy>>["registry"];
  let certificate: Awaited<ReturnType<typeof deploy>>["certificate"];
  // alertId -> tokenId của các chứng nhận đã cấp trong luồng dữ liệu thật
  const issued = new Map<bigint, bigint>();
  const alertIdOf = new Map<number, bigint>(); // localId -> alertId

  // Module không có ví mặc định (xem đầu ignition/modules/DepegRegistry.ts): luôn truyền đủ tham số; `override`
  // thay từng module (ví dụ chỉ đổi minter) và giữ nguyên phần còn lại.
  async function deploy(override: Record<string, Record<string, Address>> = {}) {
    const parameters = {
      DepegRegistryV2: { publisher: publisher.account.address, verifier: verifier.account.address, ...override.DepegRegistryV2 },
      DepegGuard: { minter: minter.account.address, ...override.DepegGuard },
    };
    return ignition.deploy(DepegGuardModule, { parameters });
  }

  async function certificateChecks(address: Address, expected: { admin: Address; minter: Address; registry: Address }) {
    const art = await hre.artifacts.readArtifact("DepegEventCertificate");
    return checkCertificateDeployment(publicClient, address, art.abi, art.deployedBytecode as Hex, art.immutableReferences, expected);
  }

  before(async () => {
    ({ registry, certificate } = await deploy());
  });

  it("EQ4: mọi dòng kiểm sau deploy của Registry và Certificate đều OK", async () => {
    const regArt = await hre.artifacts.readArtifact("DepegRegistry");
    const regChecks = await checkRegistryDeployment(publicClient, registry.address, regArt.abi, regArt.deployedBytecode as Hex, {
      admin: getAddress(admin.account.address),
      publisher: getAddress(publisher.account.address),
      verifier: getAddress(verifier.account.address),
      ...frozenProvenance(),
    });
    const certChecks = await certificateChecks(certificate.address, {
      admin: getAddress(admin.account.address),
      minter: getAddress(minter.account.address),
      registry: registry.address,
    });
    assert.equal(regChecks.filter((c) => !c.ok).length, 0, `Registry:\n${formatChecks(regChecks)}`);
    assert.equal(certChecks.filter((c) => !c.ok).length, 0, `Certificate:\n${formatChecks(certChecks)}`);
    assert.ok(regChecks.length >= 11);
    assert.ok(certChecks.length >= 12);
  });

  it("Ignition dùng hằng MINTER_ROLE khớp contract; Certificate trỏ vào Registry của cùng module", async () => {
    assert.equal(await certificate.read.MINTER_ROLE(), MINTER_ROLE);
    assert.equal(getAddress(await certificate.read.registry()), getAddress(registry.address));
  });

  it("14 dòng alerts.json: mint cho 12 cảnh báo Confirmed, 2 cảnh báo NoDepeg bị chặn", async () => {
    assert.equal(ALERTS.length, 14);
    for (const row of ALERTS) {
      const pubHash = await registry.write.publishAlert(
        [row.coin, BigInt(row.predTs), row.horizonH, DIR[row.dir], BigInt(row.scoreE9), BigInt(row.thetaE9),
          row.devSignedBps, `bafy-test-${row.localId}`],
        { account: publisher.account },
      );
      const pubReceipt = await publicClient.waitForTransactionReceipt({ hash: pubHash });
      const [published] = parseEventLogs({ abi: registry.abi, logs: pubReceipt.logs, eventName: "AlertPublished" });
      alertIdOf.set(row.localId, published.args.alertId);
      await publicClient.waitForTransactionReceipt({
        hash: await registry.write.attestOutcome([published.args.alertId, row.realizedDevBps], { account: verifier.account }),
      });
    }

    let expectedToken = 1n;
    for (const row of ALERTS) {
      const alertId = alertIdOf.get(row.localId)!;
      if (row.expectedOutcome === "NoDepeg") {
        await assert.rejects(
          certificate.write.mintCertificate([publisher.account.address, alertId, uriOf(row.localId)], { account: minter.account }),
          /chua xac nhan depeg/,
          `localId ${row.localId}`,
        );
        assert.equal(await certificate.read.certificateOf([alertId]), 0n);
        continue;
      }

      const hash = await certificate.write.mintCertificate(
        [publisher.account.address, alertId, uriOf(row.localId)], { account: minter.account },
      );
      const receipt = await publicClient.waitForTransactionReceipt({ hash });
      assert.equal(receipt.status, "success");
      assert.ok(receipt.logs.every((l) => getAddress(l.address) === getAddress(certificate.address)), "log của đúng contract");

      const [ev] = parseEventLogs({ abi: certificate.abi, logs: receipt.logs, eventName: "CertificateIssued" });
      assert.equal(ev.args.tokenId, expectedToken, "tokenId liên tiếp từ 1");
      assert.equal(ev.args.alertId, alertId);
      assert.equal(getAddress(ev.args.to), getAddress(publisher.account.address));
      assert.equal(getAddress(ev.args.issuer), getAddress(minter.account.address));
      const [transfer] = parseEventLogs({ abi: certificate.abi, logs: receipt.logs, eventName: "Transfer" });
      assert.equal(transfer.args.from, zeroAddress);
      assert.equal(transfer.args.tokenId, expectedToken);

      const block = await publicClient.getBlock({ blockNumber: receipt.blockNumber });
      const [vAlert, vIssuer, vIssuedAt] = await certificate.read.verifyCertificate([expectedToken]);
      assert.equal(vAlert, alertId);
      assert.equal(getAddress(vIssuer), getAddress(minter.account.address));
      assert.equal(vIssuedAt, block.timestamp);

      const alert = await registry.read.getAlert([alertId]);
      assert.equal(alert.outcome, 1, "chỉ cảnh báo ConfirmedDepeg được cấp");
      assert.equal(getAddress(await certificate.read.ownerOf([expectedToken])), getAddress(alert.publisher));
      assert.equal(await certificate.read.certificateOf([alertId]), expectedToken);
      assert.equal(await certificate.read.alertOf([expectedToken]), alertId);
      assert.equal(await certificate.read.tokenURI([expectedToken]), uriOf(row.localId));

      issued.set(alertId, expectedToken);
      expectedToken++;
    }

    assert.equal(issued.size, 12);
    assert.equal(ALERTS.filter((r) => r.expectedOutcome === "ConfirmedDepeg").length, 12);
    assert.equal(await certificate.read.balanceOf([publisher.account.address]), 12n);
    await assert.rejects(certificate.read.ownerOf([13n]), /ERC721NonexistentToken/);
  });

  it("NC3: mint lại một cảnh báo đã cấp bị chặn, cho publisher hay người khác", async () => {
    const [alertId] = issued.keys();
    await assert.rejects(
      certificate.write.mintCertificate([publisher.account.address, alertId, "ipfs://lai"], { account: minter.account }),
      /da cap chung nhan/,
    );
    await assert.rejects(
      certificate.write.mintCertificate([buyer.account.address, alertId, "ipfs://lai"], { account: minter.account }),
      /da cap chung nhan/,
    );
  });

  it("NC6: chủ NFT chuyển được; dữ liệu chứng nhận giữ nguyên; chủ mới không mint lại được", async () => {
    const [alertId, tokenId] = [...issued.entries()][0];
    const before = await certificate.read.verifyCertificate([tokenId]);

    const hash = await certificate.write.safeTransferFrom(
      [publisher.account.address, buyer.account.address, tokenId], { account: publisher.account },
    );
    const receipt = await publicClient.waitForTransactionReceipt({ hash });
    const [transfer] = parseEventLogs({ abi: certificate.abi, logs: receipt.logs, eventName: "Transfer" });
    assert.equal(getAddress(transfer.args.from), getAddress(publisher.account.address));
    assert.equal(getAddress(transfer.args.to), getAddress(buyer.account.address));

    assert.equal(getAddress(await certificate.read.ownerOf([tokenId])), getAddress(buyer.account.address));
    assert.deepEqual(await certificate.read.verifyCertificate([tokenId]), before);
    assert.equal(await certificate.read.certificateOf([alertId]), tokenId);
    await assert.rejects(
      certificate.write.mintCertificate([buyer.account.address, alertId, "ipfs://lai"], { account: minter.account }),
      /da cap chung nhan/,
    );
    await assert.rejects(
      certificate.write.transferFrom([buyer.account.address, publisher.account.address, tokenId], { account: publisher.account }),
      /ERC721InsufficientApproval/,
    );
  });

  it("NC1 + L8: role trên Registry không cho quyền mint, MINTER không cho quyền trên Registry", async () => {
    const [alertId] = issued.keys();
    for (const who of [admin, publisher, verifier]) {
      await assert.rejects(
        certificate.write.mintCertificate([publisher.account.address, alertId, "ipfs://x"], { account: who.account }),
        /AccessControlUnauthorizedAccount/,
      );
    }
    const row = ALERTS[0];
    await assert.rejects(
      registry.write.publishAlert(
        [row.coin, BigInt(row.predTs) + 7n, row.horizonH, DIR[row.dir], BigInt(row.scoreE9), BigInt(row.thetaE9),
          row.devSignedBps, "bafy-x"],
        { account: minter.account },
      ),
      /AccessControlUnauthorizedAccount/,
    );
  });

  it("Kiểm sau deploy bắt được minter trùng admin (OP1), chỉ báo đúng dòng đó", async () => {
    const bad = await deploy({ DepegGuard: { minter: admin.account.address } });
    const checks = await certificateChecks(bad.certificate.address, {
      admin: getAddress(admin.account.address),
      minter: getAddress(admin.account.address),
      registry: bad.registry.address,
    });
    assert.deepEqual(checks.filter((c) => !c.ok).map((c) => c.name), ["OP1: minter khác admin"], formatChecks(checks));
  });

  it("Kiểm sau deploy bắt được runtime không khớp artifact (và không lệch vì immutable)", async () => {
    const certArt = await hre.artifacts.readArtifact("DepegEventCertificate");
    const regArt = await hre.artifacts.readArtifact("DepegRegistry");
    const expected = {
      admin: getAddress(admin.account.address),
      minter: getAddress(minter.account.address),
      registry: registry.address,
    };
    const runtimeLine = "runtime Certificate khớp artifact đang build (che immutable, bỏ metadata)";
    // Artifact sai (bytecode của Registry): chỉ dòng runtime lỗi.
    const wrong = await checkCertificateDeployment(
      publicClient, certificate.address, certArt.abi, regArt.deployedBytecode as Hex, certArt.immutableReferences, expected,
    );
    assert.deepEqual(wrong.filter((c) => !c.ok).map((c) => c.name), [runtimeLine], formatChecks(wrong));
    // Không che immutable: runtime trên chuỗi (chứa địa chỉ Registry) khác artifact (chứa 0), nên phải lỗi.
    // Chứng minh việc che immutable là cần và đang có tác dụng.
    const unmasked = await checkCertificateDeployment(
      publicClient, certificate.address, certArt.abi, certArt.deployedBytecode as Hex, {}, expected,
    );
    assert.ok(unmasked.some((c) => c.name === runtimeLine && !c.ok), formatChecks(unmasked));
  });

  it("Kiểm sau deploy bắt được Certificate trỏ nhầm Registry", async () => {
    const other = await deploy(); // mạng mô phỏng không lưu trạng thái Ignition: đây là bộ contract mới
    assert.notEqual(getAddress(other.registry.address), getAddress(registry.address));
    const checks = await certificateChecks(other.certificate.address, {
      admin: getAddress(admin.account.address),
      minter: getAddress(minter.account.address),
      registry: registry.address, // Registry của lần deploy đầu, không phải Registry mà `other` trỏ tới
    });
    const failed = checks.filter((c) => !c.ok).map((c) => c.name);
    assert.deepEqual(failed, ["Certificate.registry() trỏ đúng Registry", "giá trị immutable trong runtime là địa chỉ Registry"],
      formatChecks(checks));
  });
});
