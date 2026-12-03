// PRE — diễn tập: chạy nguyên module Ignition DepegGuard với đúng 3 ví publisher/verifier/minter sẽ dùng, trên một mạng
// mô phỏng mới trong tiến trình (edr-simulated, không có nhật ký trên đĩa). Không đụng mạng đích.
//
// Bắt mọi giao dịch sẽ revert (RB12, ...) và các lỗi cấu hình module chưa lường trước; trả về tổng gas để ước phí.
// Giới hạn: admin ở mạng mô phỏng là ví số 0 của mạng mô phỏng, không phải ví deploy thật. Quan hệ giữa ví deploy thật
// và các vai trò được kiểm riêng ở resolveRoles (RB12, OP1).
import type { HardhatRuntimeEnvironment } from "hardhat/types/hre";
import { getAddress, type Hex } from "viem";

import DepegGuardModule from "../../ignition/modules/DepegGuard.ts";
import { frozenProvenance } from "../../ignition/modules/DepegRegistry.ts";
import { checkCertificateDeployment } from "./certificate-checks.ts";
import type { Roles } from "./preflight.ts";
import { checkRegistryDeployment, type Check } from "./registry-checks.ts";

export interface RehearsalResult {
  checks: Check[];
  /** Tổng gas của mọi giao dịch Ignition đã gửi trong lần diễn tập (0 nếu diễn tập lỗi). */
  gasUsed: bigint;
  /** Số giao dịch Ignition đã gửi. */
  transactions: number;
}

export const ignitionParameters = (roles: Pick<Roles, "publisher" | "verifier" | "minter">) => ({
  DepegRegistryV2: { publisher: roles.publisher, verifier: roles.verifier },
  DepegGuard: { minter: roles.minter },
});

const firstLine = (e: unknown) => String(e instanceof Error ? e.message : e).split("\n").filter(Boolean).slice(0, 3).join(" | ");

export async function rehearse(hre: HardhatRuntimeEnvironment, roles: Roles): Promise<RehearsalResult> {
  const conn = await hre.network.create("hardhatLocal");
  try {
    const client = await conn.viem.getPublicClient();
    const [simAdmin] = await conn.viem.getWalletClients();

    let deployed;
    try {
      deployed = await conn.ignition.deploy(DepegGuardModule, { parameters: ignitionParameters(roles) });
    } catch (e) {
      return {
        checks: [{ name: "diễn tập: cả module deploy xong, không giao dịch nào revert", ok: false, detail: firstLine(e) }],
        gasUsed: 0n,
        transactions: 0,
      };
    }

    // Mạng mô phỏng tự đào mỗi giao dịch một block: cộng gas của mọi biên nhận từ block 1.
    let gasUsed = 0n;
    let transactions = 0;
    const latest = await client.getBlockNumber();
    for (let n = 1n; n <= latest; n++) {
      const block = await client.getBlock({ blockNumber: n });
      for (const hash of block.transactions) {
        const receipt = await client.getTransactionReceipt({ hash });
        gasUsed += receipt.gasUsed;
        transactions += 1;
      }
    }

    const admin = getAddress(simAdmin.account.address);
    const regArt = await hre.artifacts.readArtifact("DepegRegistry");
    const certArt = await hre.artifacts.readArtifact("DepegEventCertificate");
    const after = [
      ...(await checkRegistryDeployment(client, deployed.registry.address, regArt.abi, regArt.deployedBytecode as Hex, {
        admin,
        publisher: roles.publisher,
        verifier: roles.verifier,
        ...frozenProvenance(),
      })),
      ...(await checkCertificateDeployment(
        client,
        deployed.certificate.address,
        certArt.abi,
        certArt.deployedBytecode as Hex,
        certArt.immutableReferences,
        { admin, minter: roles.minter, registry: deployed.registry.address },
      )),
    ];
    const failed = after.filter((c) => !c.ok);
    return {
      checks: [
        { name: "diễn tập: cả module deploy xong, không giao dịch nào revert", ok: true, detail: `${transactions} giao dịch` },
        {
          name: `diễn tập: ${after.length} dòng kiểm sau deploy (như check:local) đều OK`,
          ok: failed.length === 0,
          detail: failed.map((c) => c.name).join("; "),
        },
      ],
      gasUsed,
      transactions,
    };
  } finally {
    await conn.close();
  }
}
