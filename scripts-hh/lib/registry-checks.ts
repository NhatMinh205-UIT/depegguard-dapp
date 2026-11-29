// Kiểm tra sau deploy cho DepegRegistry v2 (EQ4, docs/KE_HOACH_CHOT_2026-11-14.md §C.4).
// Tương đương các dòng kiểm Registry của scripts/deploy.py::verify(), cộng các kiểm riêng của v2.
// Dùng chung cho test TypeScript (mạng mô phỏng) và scripts-hh/check-registry-deploy.ts (Hardhat node).
import { getAddress, type Abi, type Address, type Hex, type PublicClient } from "viem";

export interface ExpectedRegistry {
  admin: Address;
  publisher: Address;
  verifier: Address;
  codeTreeSha256: Hex;
  xySha256: Hex;
}

export interface Check {
  name: string;
  ok: boolean;
  detail?: string;
}

const ADMIN_ROLE: Hex = `0x${"00".repeat(32)}`;

/** Bỏ khối metadata CBOR cuối runtime bytecode (độ dài ghi ở 2 byte cuối) để so phần thân. */
function stripMetadata(code: Hex): Hex {
  const hex = code.slice(2);
  const len = parseInt(hex.slice(-4), 16);
  return `0x${hex.slice(0, hex.length - 4 - len * 2)}`;
}

export async function checkRegistryDeployment(
  client: PublicClient,
  address: Address,
  abi: Abi,
  deployedBytecode: Hex,
  expected: ExpectedRegistry,
): Promise<Check[]> {
  const read = <T>(functionName: string, args: readonly unknown[] = []) =>
    client.readContract({ address, abi, functionName, args }) as Promise<T>;

  const PUB = await read<Hex>("PUBLISHER_ROLE");
  const VER = await read<Hex>("VERIFIER_ROLE");
  const has = (role: Hex, who: Address) => read<boolean>("hasRole", [role, who]);
  const members = async (role: Hex): Promise<Address[]> => {
    const n = await read<bigint>("getRoleMemberCount", [role]);
    const out: Address[] = [];
    for (let i = 0n; i < n; i++) out.push(getAddress(await read<Address>("getRoleMember", [role, i])));
    return out;
  };
  const same = (a: Address[], b: Address[]) => a.length === b.length && a.every((x, i) => x === getAddress(b[i]));

  const code = (await client.getCode({ address })) ?? "0x";
  const [codeTree, xy] = await read<readonly [Hex, Hex]>("getProvenance");
  const [admins, publishers, verifiers] = await Promise.all([members(ADMIN_ROLE), members(PUB), members(VER)]);

  const checks: Check[] = [
    // --- tương đương scripts/deploy.py::verify() ---
    { name: "Registry có bytecode", ok: code !== "0x" },
    { name: "deployer giữ DEFAULT_ADMIN_ROLE", ok: await has(ADMIN_ROLE, expected.admin) },
    { name: "publisher giữ PUBLISHER_ROLE", ok: await has(PUB, expected.publisher) },
    { name: "verifier giữ VERIFIER_ROLE", ok: await has(VER, expected.verifier) },
    {
      name: "getProvenance() trả đúng 2 băm đóng băng",
      ok: codeTree === expected.codeTreeSha256 && xy === expected.xySha256,
      detail: `${codeTree} / ${xy}`,
    },
    // --- riêng v2 ---
    {
      name: "runtime trên chuỗi khớp artifact đang build (bỏ metadata)",
      ok: code !== "0x" && stripMetadata(code) === stripMetadata(deployedBytecode),
    },
    { name: "đúng 1 admin (Enumerable)", ok: same(admins, [expected.admin]), detail: admins.join(",") },
    { name: "đúng 1 publisher (Enumerable)", ok: same(publishers, [expected.publisher]), detail: publishers.join(",") },
    { name: "đúng 1 verifier (Enumerable)", ok: same(verifiers, [expected.verifier]), detail: verifiers.join(",") },
    {
      name: "RB12: ba ví admin/publisher/verifier khác nhau",
      ok: new Set([expected.admin, expected.publisher, expected.verifier].map((a) => getAddress(a))).size === 3,
    },
    { name: "MAX_CID_LENGTH = 100", ok: (await read<number>("MAX_CID_LENGTH")) === 100 },
  ];
  return checks;
}

export function formatChecks(checks: Check[]): string {
  return checks.map((c) => `  ${c.ok ? "OK  " : "LỖI "} ${c.name}${c.detail && !c.ok ? `  (${c.detail})` : ""}`).join("\n");
}
