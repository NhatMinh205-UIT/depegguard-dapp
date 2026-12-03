// PRE — kiểm trước deploy module Ignition DepegGuard (Registry v2 + Certificate v2), _t1-ca-nhan/phase/PRE.md.
//
// Vấn đề: Ignition chạy 4 batch (deploy Registry → grant/setProvenance → deploy Certificate → grantMinter). Tham số sai
// (ví dụ RB12: publisher trùng verifier) chỉ lộ ra ở batch 2, khi Registry đã lên chuỗi: deploy dở dang, tốn ETH.
// Các hàm ở đây kiểm mọi điều kiện đó TRƯỚC giao dịch đầu tiên. Không hàm nào gửi giao dịch lên mạng đích.
//
// Chia thành hàm thuần (kiểm tham số, artifact) và hàm đọc chuỗi/nhật ký, để test được từng lỗi riêng.
// Dùng chung cho scripts-hh/preflight.ts (CLI) và test/nodejs/preflight.test.ts.
import { createHash } from "node:crypto";
import { existsSync } from "node:fs";
import { status } from "@nomicfoundation/ignition-core";
import { getAddress, isAddress, zeroAddress, type Address, type Hex, type PublicClient } from "viem";

import type { Check } from "./registry-checks.ts";

export const LOCAL_CHAIN_ID = 31337;
export const REGISTRY_FUTURE = "DepegRegistryV2#DepegRegistry";
export const CERTIFICATE_FUTURE = "DepegGuard#DepegEventCertificate";
/** Hệ số an toàn cho phí: phí trên Sepolia dao động mạnh giữa lúc kiểm và lúc deploy. */
export const FEE_SAFETY_FACTOR = 2n;

/** Mốc đóng băng ABI (bản kế hoạch §H.2, tests/test_abi_freeze.py). Đổi ở đây phải đổi cùng lúc với tệp Python. */
export const FROZEN_ABI = {
  DepegRegistry: { entries: 30, sha256: "50d2f29e17f3f19cda8169c6b26cc2c240acb305b64a4aea7a27333d79924d4e" },
  DepegEventCertificate: { entries: 47, sha256: "dea7c187aa32e61f0197424d0070d1c72e257a68c03ff459b8119fb55506c5d5" },
} as const;
export type ContractName = keyof typeof FROZEN_ABI;

/** Tham số module Ignition được phép (ignition/modules/DepegRegistry.ts, DepegGuard.ts). */
const ALLOWED_PARAMS: Record<string, readonly string[]> = {
  DepegRegistryV2: ["publisher", "verifier"],
  DepegGuard: ["minter"],
};
const ROLE_PARAM = {
  publisher: ["DepegRegistryV2", "publisher"],
  verifier: ["DepegRegistryV2", "verifier"],
  minter: ["DepegGuard", "minter"],
} as const;
type RoleName = keyof typeof ROLE_PARAM;

export interface Roles {
  admin: Address;
  publisher: Address;
  verifier: Address;
  minter: Address;
}

export interface RoleContext {
  chainId: number;
  /** Ví số 0 của mạng đích: Ignition dùng ví này deploy và làm admin cả hai contract. */
  deployer: Address;
  /** EXPECTED_ADMIN; bắt buộc ngoài mạng local. */
  expectedAdmin?: string;
  /** Ví mặc định của module (ví số 1, 2, 3); chỉ được dùng trên mạng local. */
  localDefaults: { publisher: Address; verifier: Address; minter: Address };
}

const isLocal = (chainId: number) => chainId === LOCAL_CHAIN_ID;
const isObject = (v: unknown): v is Record<string, unknown> => typeof v === "object" && v !== null && !Array.isArray(v);

// ---------------------------------------------------------------- mạng

export function checkTarget(chainId: number, expectedChainId: number | undefined): Check {
  if (expectedChainId === undefined) {
    return {
      name: "mạng đích đúng chainId",
      ok: isLocal(chainId),
      detail: `chain ${chainId}; ngoài mạng local (31337) phải khai EXPECTED_CHAIN_ID`,
    };
  }
  return { name: "mạng đích đúng chainId", ok: chainId === expectedChainId, detail: `chain ${chainId}, khai ${expectedChainId}` };
}

/** Đọc EXPECTED_CHAIN_ID; giá trị không phải số nguyên dương thì ném lỗi (không đoán). */
export function parseChainId(raw: string | undefined): number | undefined {
  if (raw === undefined || raw.trim() === "") return undefined;
  if (!/^\d+$/.test(raw.trim())) throw new Error(`EXPECTED_CHAIN_ID không hợp lệ: "${raw}"`);
  return Number(raw.trim());
}

// ---------------------------------------------------------------- tham số và vai trò

function unknownKeys(params: unknown): string[] {
  if (params === undefined) return [];
  if (!isObject(params)) return ["(tệp tham số không phải object JSON)"];
  const out: string[] = [];
  for (const [moduleId, values] of Object.entries(params)) {
    const allowed = ALLOWED_PARAMS[moduleId];
    if (!allowed) {
      out.push(moduleId);
      continue;
    }
    if (!isObject(values)) {
      out.push(`${moduleId} (không phải object)`);
      continue;
    }
    for (const key of Object.keys(values)) if (!allowed.includes(key)) out.push(`${moduleId}.${key}`);
  }
  return out;
}

function paramValue(params: unknown, role: RoleName): unknown {
  const [moduleId, key] = ROLE_PARAM[role];
  if (!isObject(params) || !isObject(params[moduleId])) return undefined;
  return (params[moduleId] as Record<string, unknown>)[key];
}

/** Hex 20 byte; nếu viết hoa thường lẫn lộn thì checksum EIP-55 phải đúng; khác địa chỉ 0. */
function validAddress(value: unknown): Address | null {
  if (typeof value !== "string" || !isAddress(value, { strict: true })) return null;
  const a = getAddress(value);
  return a === zeroAddress ? null : a;
}

/**
 * Kiểm tệp tham số Ignition và suy ra 4 ví sẽ nhận vai trò. `params` là nội dung tệp đã đọc (undefined = không có tệp).
 * `roles` là null nếu không suy ra được đủ 4 địa chỉ hợp lệ.
 */
export function resolveRoles(params: unknown, ctx: RoleContext): { checks: Check[]; roles: Roles | null } {
  const local = isLocal(ctx.chainId);
  const checks: Check[] = [];

  const unknown = unknownKeys(params);
  checks.push({
    name: "tệp tham số chỉ có DepegRegistryV2.publisher/verifier, DepegGuard.minter",
    ok: unknown.length === 0,
    detail: `khoá lạ: ${unknown.join(", ")} (gõ sai thì Ignition lặng lẽ dùng ví mặc định)`,
  });

  const missing = (Object.keys(ROLE_PARAM) as RoleName[]).filter((r) => paramValue(params, r) === undefined);
  checks.push({
    name: "khai đủ publisher, verifier, minter (bắt buộc ngoài mạng local)",
    ok: local || missing.length === 0,
    detail: `thiếu: ${missing.join(", ")}`,
  });

  const resolved: Partial<Record<RoleName, Address>> = {};
  for (const role of Object.keys(ROLE_PARAM) as RoleName[]) {
    const raw = paramValue(params, role);
    if (raw === undefined) {
      if (local) resolved[role] = getAddress(ctx.localDefaults[role]);
      continue; // ngoài local: đã báo ở dòng "khai đủ"
    }
    const a = validAddress(raw);
    checks.push({
      name: `${role} là địa chỉ hợp lệ (hex 20 byte, checksum, khác 0)`,
      ok: a !== null,
      detail: String(raw),
    });
    if (a) resolved[role] = a;
  }

  const deployer = getAddress(ctx.deployer);
  if (ctx.expectedAdmin === undefined || ctx.expectedAdmin.trim() === "") {
    checks.push({
      name: "ví deploy đúng ví ADMIN đã chốt (EXPECTED_ADMIN)",
      ok: local,
      detail: `ví deploy ${deployer}; ngoài mạng local phải khai EXPECTED_ADMIN`,
    });
  } else {
    const expected = validAddress(ctx.expectedAdmin);
    checks.push({
      name: "ví deploy đúng ví ADMIN đã chốt (EXPECTED_ADMIN)",
      ok: expected !== null && expected === deployer,
      detail: `ví deploy ${deployer}, khai ${ctx.expectedAdmin}`,
    });
  }

  if (!resolved.publisher || !resolved.verifier || !resolved.minter) return { checks, roles: null };
  const roles: Roles = { admin: deployer, publisher: resolved.publisher, verifier: resolved.verifier, minter: resolved.minter };

  checks.push({
    name: "RB12: admin, publisher, verifier là 3 ví khác nhau",
    ok: new Set([roles.admin, roles.publisher, roles.verifier]).size === 3,
    detail: `admin ${roles.admin}, publisher ${roles.publisher}, verifier ${roles.verifier}`,
  });
  checks.push({
    name: "OP1/K3: 4 vai trò do 4 ví khác nhau giữ (minter không trùng ai)",
    ok: new Set([roles.admin, roles.publisher, roles.verifier, roles.minter]).size === 4,
    detail: `minter ${roles.minter}`,
  });
  return { checks, roles };
}

// ---------------------------------------------------------------- artifact

/** Cùng cách băm với scripts-hh/export-artifacts.mjs và tests/test_abi_freeze.py: JSON khoá sắp xếp, không khoảng trắng. */
export function canonicalAbiSha256(abi: unknown): string {
  const canonical = (v: unknown): unknown => {
    if (Array.isArray(v)) return v.map(canonical);
    if (isObject(v)) return Object.fromEntries(Object.keys(v).sort().map((k) => [k, canonical(v[k])]));
    return v;
  };
  return createHash("sha256").update(JSON.stringify(canonical(abi))).digest("hex");
}

export interface BuiltArtifact {
  abi: readonly unknown[];
  deployedBytecode: string;
}

/**
 * `build` là build-hh/export/build.json (null nếu chưa có); `artifacts` là artifact Hardhat mà Ignition sẽ deploy;
 * `headCommit` là `git rev-parse HEAD` (null nếu không đọc được).
 */
export function checkArtifacts(
  build: unknown,
  artifacts: Record<ContractName, BuiltArtifact>,
  headCommit: string | null,
): Check[] {
  const checks: Check[] = [];
  const contracts = isObject(build) && isObject(build.contracts) ? build.contracts : {};
  checks.push({
    name: "có build-hh/export/build.json",
    ok: isObject(build),
    detail: "chạy: npm run artifacts:build",
  });

  for (const name of Object.keys(FROZEN_ABI) as ContractName[]) {
    const art = artifacts[name];
    const frozen = FROZEN_ABI[name];
    const sha = canonicalAbiSha256(art.abi);
    checks.push({
      name: `ABI ${name} đúng mốc đóng băng (${frozen.entries} mục)`,
      ok: art.abi.length === frozen.entries && sha === frozen.sha256,
      detail: `${art.abi.length} mục, sha256 ${sha}`,
    });
    const exported = isObject(contracts[name]) ? (contracts[name] as Record<string, unknown>) : {};
    const runtimeSha = createHash("sha256").update(art.deployedBytecode).digest("hex");
    checks.push({
      name: `artifact ${name} Ignition dùng trùng bản export (ABI + bytecode)`,
      ok: exported.abiSha256 === sha && exported.deployedBytecodeSha256 === runtimeSha,
      detail: "build lại: npm run artifacts:build",
    });
  }

  const git = isObject(build) && isObject(build.git) ? build.git : {};
  const dirty = git.dirtyRelevantPaths;
  checks.push({
    name: "build không có thay đổi chưa commit ở contracts/, cấu hình build (EQ5)",
    ok: Array.isArray(dirty) && dirty.length === 0,
    detail: Array.isArray(dirty) ? dirty.join(", ") : "build.json thiếu git.dirtyRelevantPaths",
  });
  checks.push({
    name: "build từ đúng commit đang checkout (EQ5)",
    ok: headCommit !== null && git.baseCommit === headCommit,
    detail: `build ${String(git.baseCommit).slice(0, 7)}, HEAD ${String(headCommit).slice(0, 7)}; build lại: npm run artifacts:build`,
  });
  return checks;
}

// ---------------------------------------------------------------- nhật ký Ignition

export type JournalState = "new" | "complete" | "partial";

/** Đọc trạng thái nhật ký Ignition của mạng đích (thư mục ignition/deployments/chain-<id>). */
export async function checkJournal(deploymentDir: string): Promise<{ check: Check; state: JournalState }> {
  if (!existsSync(deploymentDir)) {
    return {
      check: { name: "nhật ký Ignition: chưa deploy trên mạng này (deploy mới)", ok: true },
      state: "new",
    };
  }
  const s = await status(deploymentDir);
  const unfinished = [
    ...s.started,
    ...s.failed.map((f) => f.futureId),
    ...s.timedOut.map((f) => f.futureId),
    ...s.held.map((f) => f.futureId),
  ];
  if (unfinished.length > 0) {
    return {
      check: {
        name: "nhật ký Ignition không có deploy dở dang",
        ok: false,
        detail: `chưa xong: ${unfinished.join(", ")}; xem: npx hardhat ignition status chain-${s.chainId}`,
      },
      state: "partial",
    };
  }
  const done = s.successful.includes(REGISTRY_FUTURE) && s.successful.includes(CERTIFICATE_FUTURE);
  return {
    check: {
      name: done
        ? "nhật ký Ignition: đã deploy xong trước đó (chạy lại sẽ không gửi giao dịch mới)"
        : "nhật ký Ignition không có deploy dở dang",
      ok: done,
      detail: `đã xong: ${s.successful.join(", ")}`,
    },
    state: done ? "complete" : "partial",
  };
}

// ---------------------------------------------------------------- ví trên chuỗi đích

/** Code của EOA đã uỷ quyền EIP-7702: 0xef0100 || địa chỉ. */
const isDelegated = (code: Hex) => code.toLowerCase().startsWith("0xef0100");

export async function checkWallets(client: PublicClient, roles: Roles): Promise<Check[]> {
  const checks: Check[] = [];
  for (const [role, address] of Object.entries(roles) as [keyof Roles, Address][]) {
    const code = ((await client.getCode({ address })) ?? "0x") as Hex;
    checks.push({
      name: `${role} là ví thường (không có code trên chuỗi đích)`,
      ok: code === "0x",
      detail: isDelegated(code)
        ? `${address} là EOA đã uỷ quyền EIP-7702: _safeMint có thể không cấp được NFT (NC8)`
        : `${address} là contract`,
    });
  }
  return checks;
}

/** Số wei tối thiểu deployer cần: gas của lần diễn tập × maxFeePerGas mạng đích × hệ số an toàn. */
export function requiredBalance(gasUsed: bigint, maxFeePerGas: bigint): bigint {
  return gasUsed * maxFeePerGas * FEE_SAFETY_FACTOR;
}

export function checkBalance(balance: bigint, required: bigint, fmt: (wei: bigint) => string): Check {
  return {
    name: `ví deploy đủ ETH (≥ gas diễn tập × maxFeePerGas × ${FEE_SAFETY_FACTOR})`,
    ok: balance >= required,
    detail: `có ${fmt(balance)}, cần ${fmt(required)}`,
  };
}
