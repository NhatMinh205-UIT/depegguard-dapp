// Kiểm tra sau deploy cho DepegEventCertificate v2 (EQ4 phần Certificate, docs/KE_HOACH_CHOT_2026-11-14.md §C.4, §H.2).
// Tương đương các dòng kiểm Certificate của scripts/deploy.py::verify(), cộng các kiểm riêng của v2.
// Dùng chung cho test TypeScript (mạng mô phỏng) và scripts-hh/check-deploy.ts (Hardhat node).
import { getAddress, keccak256, stringToHex, type Abi, type Address, type Hex, type PublicClient } from "viem";

import { readImmutableAddress, runtimeMatches, type ImmutableRefs } from "./bytecode.ts";
import { ADMIN_ROLE, type Check } from "./registry-checks.ts";

export interface ExpectedCertificate {
  admin: Address;
  minter: Address;
  registry: Address;
}

const MINTER_ROLE = keccak256(stringToHex("MINTER_ROLE"));
const INTERFACES: Record<string, Hex> = {
  ERC721: "0x80ac58cd",
  ERC721Metadata: "0x5b5e139f",
  ERC4906: "0x49064906",
  AccessControlEnumerable: "0x5a05180f",
};

export async function checkCertificateDeployment(
  client: PublicClient,
  address: Address,
  abi: Abi,
  deployedBytecode: Hex,
  immutableReferences: ImmutableRefs | undefined,
  expected: ExpectedCertificate,
): Promise<Check[]> {
  const read = <T>(functionName: string, args: readonly unknown[] = []) =>
    client.readContract({ address, abi, functionName, args }) as Promise<T>;
  const members = async (role: Hex): Promise<Address[]> => {
    const n = await read<bigint>("getRoleMemberCount", [role]);
    const out: Address[] = [];
    for (let i = 0n; i < n; i++) out.push(getAddress(await read<Address>("getRoleMember", [role, i])));
    return out;
  };
  const same = (a: Address[], b: Address[]) => a.length === b.length && a.every((x, i) => x === getAddress(b[i]));

  const code = (await client.getCode({ address })) ?? "0x";
  const registryOnChain = getAddress(await read<Address>("registry"));
  const registryCode = (await client.getCode({ address: registryOnChain })) ?? "0x";
  const immutables = code === "0x" ? [] : readImmutableAddress(code, immutableReferences).map((a) => getAddress(a));
  const [admins, minters] = await Promise.all([members(ADMIN_ROLE), members(MINTER_ROLE)]);
  const supports = await Promise.all(
    Object.entries(INTERFACES).map(async ([name, id]) => [name, await read<boolean>("supportsInterface", [id])] as const),
  );

  const checks: Check[] = [
    // --- tương đương scripts/deploy.py::verify() ---
    { name: "Certificate có bytecode", ok: code !== "0x" },
    { name: "deployer giữ DEFAULT_ADMIN_ROLE (Certificate)", ok: await read<boolean>("hasRole", [ADMIN_ROLE, expected.admin]) },
    { name: "minter giữ MINTER_ROLE (Certificate)", ok: await read<boolean>("hasRole", [MINTER_ROLE, expected.minter]) },
    {
      name: "Certificate.registry() trỏ đúng Registry",
      ok: registryOnChain === getAddress(expected.registry),
      detail: registryOnChain,
    },
    // --- riêng v2 ---
    {
      name: "runtime Certificate khớp artifact đang build (che immutable, bỏ metadata)",
      ok: runtimeMatches(code, deployedBytecode, immutableReferences),
    },
    {
      name: "giá trị immutable trong runtime là địa chỉ Registry",
      ok: immutables.length > 0 && immutables.every((a) => a === getAddress(expected.registry)),
      detail: immutables.join(","),
    },
    { name: "Registry mà Certificate trỏ tới có bytecode (NC4)", ok: registryCode !== "0x" },
    { name: "đúng 1 admin (Certificate, Enumerable)", ok: same(admins, [expected.admin]), detail: admins.join(",") },
    { name: "đúng 1 minter (Certificate, Enumerable)", ok: same(minters, [expected.minter]), detail: minters.join(",") },
    {
      name: "OP1: minter khác admin",
      ok: getAddress(expected.minter) !== getAddress(expected.admin),
      detail: `${expected.minter}`,
    },
    {
      name: "supportsInterface ERC721, ERC721Metadata, ERC4906, AccessControlEnumerable",
      ok: supports.every(([, ok]) => ok),
      detail: supports.filter(([, ok]) => !ok).map(([n]) => n).join(","),
    },
    {
      name: "tên và ký hiệu NFT",
      ok: (await read<string>("name")) === "DepegGuard Event Certificate" && (await read<string>("symbol")) === "DGCERT",
    },
  ];
  return checks;
}
