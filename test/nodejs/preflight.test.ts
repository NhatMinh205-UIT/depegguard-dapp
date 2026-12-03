// Test PRE — kiểm trước deploy (_t1-ca-nhan/phase/PRE.md). Chạy: npx hardhat test nodejs
//   1. Hàm thuần: ca chuẩn OK hết; mỗi lỗi tiêm vào làm ĐÚNG các dòng kiểm tương ứng LỖI, không dòng nào khác.
//   2. Artifact: mốc đóng băng ABI trùng tests/test_abi_freeze.py; lệch ABI/bytecode/commit/thay đổi chưa commit bị bắt.
//   3. Rủi ro có thật: Ignition với publisher = verifier để lại Registry mồ côi (deploy dở dang); PRE đọc nhật ký đó
//      báo LỖI; với cùng tham số, các bước PRE báo LỖI mà mạng đích không nhận giao dịch nào.
//   4. Diễn tập: tham số đúng thì 6 giao dịch, 23 dòng kiểm sau deploy OK; ví là contract / EOA uỷ quyền EIP-7702 bị bắt.
import assert from "node:assert/strict";
import { mkdtempSync, readFileSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import path from "node:path";
import { after, describe, it } from "node:test";
import { HardhatArtifactResolver } from "@nomicfoundation/hardhat-ignition/helpers";
import { deploy, DeploymentResultType, status } from "@nomicfoundation/ignition-core";
import hre from "hardhat";
import { concat, getAddress, parseEther, zeroAddress, type Hex } from "viem";

import DepegGuardModule from "../../ignition/modules/DepegGuard.ts";
import {
  canonicalAbiSha256,
  checkArtifacts,
  checkBalance,
  checkJournal,
  checkTarget,
  checkWallets,
  CERTIFICATE_FUTURE,
  FROZEN_ABI,
  LOCAL_CHAIN_ID,
  parseChainId,
  REGISTRY_FUTURE,
  requiredBalance,
  resolveRoles,
  type BuiltArtifact,
  type ContractName,
  type RoleContext,
} from "../../scripts-hh/lib/preflight.ts";
import type { Check } from "../../scripts-hh/lib/registry-checks.ts";
import { ignitionParameters, rehearse } from "../../scripts-hh/lib/rehearsal.ts";

const SEPOLIA = 11155111;
// Địa chỉ giả cố định (không phải ví thật của nhóm).
const A0 = getAddress("0x1000000000000000000000000000000000000001");
const A1 = getAddress("0x2000000000000000000000000000000000000002");
const A2 = getAddress("0x3000000000000000000000000000000000000003");
const A3 = getAddress("0x4000000000000000000000000000000000000004");
const L1 = getAddress("0x5000000000000000000000000000000000000005");
const L2 = getAddress("0x6000000000000000000000000000000000000006");
const L3 = getAddress("0x7000000000000000000000000000000000000007");

const NAME = {
  keys: "tệp tham số chỉ có DepegRegistryV2.publisher/verifier, DepegGuard.minter",
  full: "khai đủ publisher, verifier, minter (bắt buộc ngoài mạng local)",
  addr: (role: string) => `${role} là địa chỉ hợp lệ (hex 20 byte, checksum, khác 0)`,
  admin: "ví deploy đúng ví ADMIN đã chốt (EXPECTED_ADMIN)",
  rb12: "RB12: admin, publisher, verifier là 3 ví khác nhau",
  op1: "OP1/K3: 4 vai trò do 4 ví khác nhau giữ (minter không trùng ai)",
};

const failing = (checks: Check[]) => checks.filter((c) => !c.ok).map((c) => c.name).sort();
const params = (publisher: unknown, verifier: unknown, minter: unknown) => ({
  DepegRegistryV2: { publisher, verifier },
  DepegGuard: { minter },
});
const sepoliaCtx = (over: Partial<RoleContext> = {}): RoleContext => ({
  chainId: SEPOLIA,
  deployer: A0,
  expectedAdmin: A0,
  localDefaults: { publisher: L1, verifier: L2, minter: L3 },
  ...over,
});

describe("PRE: tham số và vai trò (hàm thuần)", () => {
  it("ca chuẩn trên Sepolia: mọi dòng OK, suy ra đúng 4 ví", () => {
    const { checks, roles } = resolveRoles(params(A1, A2, A3), sepoliaCtx());
    assert.deepEqual(failing(checks), []);
    assert.deepEqual(roles, { admin: A0, publisher: A1, verifier: A2, minter: A3 });
    // đủ các dòng: khoá, khai đủ, 3 địa chỉ, admin, RB12, OP1
    assert.equal(checks.length, 8);
  });

  it("địa chỉ viết thường toàn bộ được chấp nhận và chuẩn hoá checksum", () => {
    const { checks, roles } = resolveRoles(params(A1.toLowerCase(), A2.toLowerCase(), A3.toLowerCase()), sepoliaCtx());
    assert.deepEqual(failing(checks), []);
    assert.equal(roles?.publisher, A1);
  });

  const cases: Array<[string, unknown, Partial<RoleContext>, string[]]> = [
    [
      "gõ sai tên khoá (publsher): báo khoá lạ và thiếu publisher, không lặng lẽ dùng ví mặc định",
      { DepegRegistryV2: { publsher: A1, verifier: A2 }, DepegGuard: { minter: A3 } },
      {},
      [NAME.keys, NAME.full],
    ],
    [
      "gõ sai tên module",
      { DepegRegistryV2: { publisher: A1, verifier: A2 }, DepegGuardd: { minter: A3 } },
      {},
      [NAME.keys, NAME.full],
    ],
    ["thiếu minter trên Sepolia", { DepegRegistryV2: { publisher: A1, verifier: A2 } }, {}, [NAME.full]],
    ["không có tệp tham số trên Sepolia", undefined, {}, [NAME.full]],
    ["địa chỉ không phải hex 20 byte", params("0x1234", A2, A3), {}, [NAME.addr("publisher")]],
    ["địa chỉ 0", params(A1, zeroAddress, A3), {}, [NAME.addr("verifier")]],
    ["giá trị không phải chuỗi", params(A1, A2, 42), {}, [NAME.addr("minter")]],
    ["RB12: publisher trùng verifier", params(A1, A1, A3), {}, [NAME.rb12, NAME.op1]],
    ["RB12: publisher trùng ví deploy (admin)", params(A0, A2, A3), {}, [NAME.rb12, NAME.op1]],
    ["OP1: minter trùng admin (RB12 không cấm, Certificate là sổ quyền riêng)", params(A1, A2, A0), {}, [NAME.op1]],
    ["OP1: minter trùng publisher", params(A1, A2, A1), {}, [NAME.op1]],
    ["không khai EXPECTED_ADMIN trên Sepolia", params(A1, A2, A3), { expectedAdmin: undefined }, [NAME.admin]],
    ["ví deploy không phải ví ADMIN đã chốt", params(A1, A2, A3), { expectedAdmin: A1 }, [NAME.admin]],
    ["EXPECTED_ADMIN không phải địa chỉ", params(A1, A2, A3), { expectedAdmin: "minh" }, [NAME.admin]],
  ];
  for (const [title, p, ctx, expected] of cases) {
    it(`lỗi tiêm vào bị bắt đúng dòng: ${title}`, () => {
      assert.deepEqual(failing(resolveRoles(p, sepoliaCtx(ctx)).checks), [...expected].sort());
    });
  }

  it("lỗi tiêm vào bị bắt đúng dòng: sai checksum EIP-55 (hoa thường lẫn lộn)", () => {
    // Đảo hoa/thường một ký tự chữ của một địa chỉ có checksum đúng.
    const good = getAddress("0x52908400098527886E0F7030069857D2E4169EE7");
    const bad = good.replace("E0F", "e0F");
    assert.notEqual(bad, good);
    assert.deepEqual(failing(resolveRoles(params(bad, A2, A3), sepoliaCtx()).checks), [NAME.addr("publisher")]);
  });

  it("mạng local: không có tệp tham số thì dùng ví mặc định 1/2/3, không cần EXPECTED_ADMIN", () => {
    const { checks, roles } = resolveRoles(undefined, sepoliaCtx({ chainId: LOCAL_CHAIN_ID, expectedAdmin: undefined }));
    assert.deepEqual(failing(checks), []);
    assert.deepEqual(roles, { admin: A0, publisher: L1, verifier: L2, minter: L3 });
  });

  it("mạng local vẫn bắt RB12 khi tham số trùng ví", () => {
    const { checks } = resolveRoles({ DepegGuard: { minter: L1 } }, sepoliaCtx({ chainId: LOCAL_CHAIN_ID }));
    assert.deepEqual(failing(checks), [NAME.op1]);
  });

  it("thiếu địa chỉ hợp lệ thì không trả vai trò (không chạy diễn tập)", () => {
    assert.equal(resolveRoles(params("0x12", A2, A3), sepoliaCtx()).roles, null);
    assert.equal(resolveRoles(undefined, sepoliaCtx()).roles, null);
  });
});

describe("PRE: mạng đích", () => {
  it("không khai EXPECTED_CHAIN_ID: chỉ chấp nhận Hardhat node 31337", () => {
    assert.equal(checkTarget(LOCAL_CHAIN_ID, undefined).ok, true);
    assert.equal(checkTarget(SEPOLIA, undefined).ok, false);
  });
  it("khai EXPECTED_CHAIN_ID: phải khớp", () => {
    assert.equal(checkTarget(SEPOLIA, SEPOLIA).ok, true);
    assert.equal(checkTarget(1, SEPOLIA).ok, false);
    assert.equal(checkTarget(LOCAL_CHAIN_ID, SEPOLIA).ok, false);
  });
  it("EXPECTED_CHAIN_ID không phải số thì báo lỗi, không đoán", () => {
    assert.equal(parseChainId(undefined), undefined);
    assert.equal(parseChainId(" 11155111 "), SEPOLIA);
    assert.throws(() => parseChainId("sepolia"));
    assert.throws(() => parseChainId("-1"));
  });
});

describe("PRE: artifact", async () => {
  const artifacts = {} as Record<ContractName, BuiltArtifact>;
  for (const name of Object.keys(FROZEN_ABI) as ContractName[]) {
    const a = await hre.artifacts.readArtifact(name);
    artifacts[name] = { abi: a.abi, deployedBytecode: a.deployedBytecode };
  }
  const HEAD = "a".repeat(40);
  const sha = (s: string) => import("node:crypto").then((c) => c.createHash("sha256").update(s).digest("hex"));
  const buildFor = async (arts: Record<ContractName, BuiltArtifact>, git: unknown = { baseCommit: HEAD, dirtyRelevantPaths: [] }) => ({
    contracts: Object.fromEntries(
      await Promise.all(
        (Object.keys(arts) as ContractName[]).map(async (n) => [
          n,
          { abiSha256: canonicalAbiSha256(arts[n].abi), deployedBytecodeSha256: await sha(arts[n].deployedBytecode) },
        ]),
      ),
    ),
    git,
  });
  const ART = {
    build: "có build-hh/export/build.json",
    frozen: (n: string) => `ABI ${n} đúng mốc đóng băng (${FROZEN_ABI[n as ContractName].entries} mục)`,
    same: (n: string) => `artifact ${n} Ignition dùng trùng bản export (ABI + bytecode)`,
    dirty: "build không có thay đổi chưa commit ở contracts/, cấu hình build (EQ5)",
    head: "build từ đúng commit đang checkout (EQ5)",
  };

  it("mốc đóng băng trong TS trùng hằng FROZEN của tests/test_abi_freeze.py (không lệch giữa hai nơi)", () => {
    const py = readFileSync(new URL("../../tests/test_abi_freeze.py", import.meta.url), "utf8");
    for (const [name, { entries, sha256 }] of Object.entries(FROZEN_ABI)) {
      assert.ok(py.includes(`"${name}": (${entries}, "${sha256}")`), `test_abi_freeze.py không có ${name} = (${entries}, ${sha256})`);
    }
  });

  it("artifact đang build trùng mốc đóng băng và trùng build.json thật", async () => {
    const real = JSON.parse(readFileSync(new URL("../../build-hh/export/build.json", import.meta.url), "utf8"));
    const checks = checkArtifacts(real, artifacts, real.git.baseCommit);
    for (const n of Object.keys(FROZEN_ABI)) {
      assert.ok(checks.find((c) => c.name === ART.frozen(n))?.ok, ART.frozen(n));
      assert.ok(checks.find((c) => c.name === ART.same(n))?.ok, ART.same(n));
    }
  });

  it("ca chuẩn: mọi dòng OK", async () => {
    assert.deepEqual(failing(checkArtifacts(await buildFor(artifacts), artifacts, HEAD)), []);
  });

  it("ABI lệch mốc đóng băng bị bắt (và lệch bản export)", async () => {
    const build = await buildFor(artifacts);
    const changed = { ...artifacts, DepegRegistry: { ...artifacts.DepegRegistry, abi: artifacts.DepegRegistry.abi.slice(1) } };
    assert.deepEqual(failing(checkArtifacts(build, changed, HEAD)), [ART.frozen("DepegRegistry"), ART.same("DepegRegistry")].sort());
  });

  it("bytecode Ignition sẽ deploy khác bản export bị bắt", async () => {
    const build = await buildFor(artifacts);
    const changed = {
      ...artifacts,
      DepegEventCertificate: { ...artifacts.DepegEventCertificate, deployedBytecode: artifacts.DepegEventCertificate.deployedBytecode + "00" },
    };
    assert.deepEqual(failing(checkArtifacts(build, changed, HEAD)), [ART.same("DepegEventCertificate")]);
  });

  it("build có thay đổi chưa commit bị bắt", async () => {
    const build = await buildFor(artifacts, { baseCommit: HEAD, dirtyRelevantPaths: ["contracts/DepegRegistry.sol"] });
    assert.deepEqual(failing(checkArtifacts(build, artifacts, HEAD)), [ART.dirty]);
  });

  it("build từ commit khác HEAD, hoặc không đọc được HEAD, bị bắt", async () => {
    const build = await buildFor(artifacts);
    assert.deepEqual(failing(checkArtifacts(build, artifacts, "b".repeat(40))), [ART.head]);
    assert.deepEqual(failing(checkArtifacts(build, artifacts, null)), [ART.head]);
  });

  it("chưa có build.json: báo thiếu, không coi là khớp", () => {
    const names = failing(checkArtifacts(null, artifacts, HEAD));
    assert.ok(names.includes(ART.build));
    assert.ok(names.includes(ART.same("DepegRegistry")) && names.includes(ART.dirty) && names.includes(ART.head));
  });
});

describe("PRE: rủi ro deploy dở dang và nhật ký Ignition", async () => {
  const dirs: string[] = [];
  after(() => dirs.forEach((d) => rmSync(d, { recursive: true, force: true })));

  /** Deploy module DepegGuard bằng Ignition có ghi nhật ký vào thư mục tạm (như khi deploy lên mạng thật). */
  async function deployWithJournal(p: ReturnType<typeof ignitionParameters>) {
    const conn = await hre.network.create("hardhatLocal");
    const dir = mkdtempSync(path.join(tmpdir(), "depegguard-pre-"));
    dirs.push(dir);
    try {
      const accounts = (await conn.provider.request({ method: "eth_accounts" })) as string[];
      const result = await deploy({
        provider: conn.provider,
        deploymentDir: dir,
        artifactResolver: new HardhatArtifactResolver(hre.artifacts),
        ignitionModule: DepegGuardModule,
        deploymentParameters: p,
        accounts,
      });
      return { dir, result, accounts };
    } finally {
      await conn.close();
    }
  }

  it("chưa có thư mục nhật ký: deploy mới, OK", async () => {
    const r = await checkJournal(path.join(tmpdir(), "khong-ton-tai-depegguard-pre"));
    assert.equal(r.state, "new");
    assert.equal(r.check.ok, true);
  });

  it("rủi ro có thật: publisher = verifier làm Ignition dừng ở grantVerifier khi Registry đã lên chuỗi; PRE báo dở dang", async () => {
    const conn = await hre.network.create("hardhatLocal");
    const [, pub, , min] = await conn.viem.getWalletClients();
    await conn.close();
    const p = ignitionParameters({ publisher: pub.account.address, verifier: pub.account.address, minter: min.account.address });
    const { dir, result } = await deployWithJournal(p);

    // Kết quả trả về: grantVerifier lỗi vì RB12 (ConflictingRole) ở bước mô phỏng trước khi gửi.
    assert.equal(result.type, DeploymentResultType.EXECUTION_ERROR);
    if (result.type !== DeploymentResultType.EXECUTION_ERROR) return;
    assert.deepEqual(result.failed.map((f) => f.futureId), ["DepegRegistryV2#grantVerifier"]);
    assert.match(result.failed[0].error, /ConflictingRole/);

    // Nhật ký trên đĩa (thứ còn lại sau khi tiến trình dừng): 3 giao dịch ĐÃ lên chuỗi, grantVerifier treo ở "started"
    // (Ignition không ghi lỗi mô phỏng thành "failed"), Certificate chưa deploy.
    const s = await status(dir);
    assert.deepEqual([...s.successful].sort(), [REGISTRY_FUTURE, "DepegRegistryV2#grantPublisher", "DepegRegistryV2#setProvenance"].sort());
    assert.deepEqual(s.started, ["DepegRegistryV2#grantVerifier"]);
    assert.ok(!s.successful.includes(CERTIFICATE_FUTURE), "Certificate chưa deploy");
    assert.ok(s.contracts[REGISTRY_FUTURE]?.address, "Registry mồ côi có địa chỉ trên chuỗi");

    const r = await checkJournal(dir);
    assert.equal(r.state, "partial");
    assert.equal(r.check.ok, false);
    assert.match(r.check.detail ?? "", /grantVerifier/);
  });

  it("deploy trọn vẹn: nhật ký báo đã xong, OK (chạy lại không gửi giao dịch)", async () => {
    const conn = await hre.network.create("hardhatLocal");
    const [, pub, ver, min] = await conn.viem.getWalletClients();
    await conn.close();
    const { dir, result } = await deployWithJournal(
      ignitionParameters({ publisher: pub.account.address, verifier: ver.account.address, minter: min.account.address }),
    );
    assert.equal(result.type, DeploymentResultType.SUCCESSFUL_DEPLOYMENT);
    const r = await checkJournal(dir);
    assert.equal(r.state, "complete");
    assert.equal(r.check.ok, true);
  });

  it("cùng tham số sai, PRE báo LỖI trước khi có giao dịch nào: mạng đích không đổi block, không đổi nonce", async () => {
    const target = await hre.network.create("hardhatLocal");
    try {
      const client = await target.viem.getPublicClient();
      const [admin, pub, , min] = await target.viem.getWalletClients();
      const blockBefore = await client.getBlockNumber();
      const nonceBefore = await client.getTransactionCount({ address: admin.account.address });

      const bad = ignitionParameters({ publisher: pub.account.address, verifier: pub.account.address, minter: min.account.address });
      const { checks, roles } = resolveRoles(bad, {
        chainId: await client.getChainId(),
        deployer: admin.account.address,
        localDefaults: { publisher: zeroAddress, verifier: zeroAddress, minter: zeroAddress },
      });
      assert.deepEqual(failing(checks), [NAME.op1, NAME.rb12].sort());
      assert.ok(roles);
      const rehearsal = await rehearse(hre, roles);
      assert.equal(rehearsal.checks[0].ok, false, "diễn tập phải lỗi");
      assert.match(rehearsal.checks[0].detail ?? "", /grantVerifier|ConflictingRole/);
      await checkWallets(client, roles);

      assert.equal(await client.getBlockNumber(), blockBefore);
      assert.equal(await client.getTransactionCount({ address: admin.account.address }), nonceBefore);
    } finally {
      await target.close();
    }
  });
});

describe("PRE: diễn tập, ví và phí", async () => {
  it("tham số đúng: diễn tập 6 giao dịch, mọi dòng kiểm sau deploy OK, có gas để ước phí", async () => {
    const r = await rehearse(hre, { admin: A0, publisher: A1, verifier: A2, minter: A3 });
    assert.deepEqual(failing(r.checks), []);
    assert.equal(r.transactions, 6); // deploy Registry, grantPublisher, grantVerifier, setProvenance, deploy Certificate, grantMinter
    assert.ok(r.gasUsed > 3_000_000n, `gas ${r.gasUsed}`);
    assert.match(r.checks[1].name, /23 dòng/);
  });

  it("ví là contract, hoặc EOA đã uỷ quyền EIP-7702, bị bắt; ví thường OK", async () => {
    const conn = await hre.network.create("hardhatLocal");
    try {
      const client = await conn.viem.getPublicClient();
      const [admin, pub, ver, min] = await conn.viem.getWalletClients();
      const roles = {
        admin: getAddress(admin.account.address),
        publisher: getAddress(pub.account.address),
        verifier: getAddress(ver.account.address),
        minter: getAddress(min.account.address),
      };
      assert.deepEqual(failing(await checkWallets(client, roles)), []);

      const registry = await conn.viem.deployContract("DepegRegistry");
      const delegated = concat(["0xef0100", registry.address]) as Hex;
      await conn.provider.request({ method: "hardhat_setCode", params: [roles.minter, delegated] });
      const checks = await checkWallets(client, { ...roles, verifier: registry.address });
      assert.deepEqual(failing(checks), [
        "minter là ví thường (không có code trên chuỗi đích)",
        "verifier là ví thường (không có code trên chuỗi đích)",
      ]);
      assert.match(checks.find((c) => c.name.startsWith("minter"))?.detail ?? "", /EIP-7702/);
    } finally {
      await conn.close();
    }
  });

  it("phí: cần = gas × maxFeePerGas × 2; thiếu 1 wei là LỖI", () => {
    const need = requiredBalance(5_000_000n, 20_000_000_000n);
    assert.equal(need, parseEther("0.2"));
    assert.equal(checkBalance(need, need, String).ok, true);
    assert.equal(checkBalance(need - 1n, need, String).ok, false);
  });
});
