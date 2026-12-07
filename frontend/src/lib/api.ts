// Client cho backend FastAPI (cùng origin, cookie phiên HttpOnly). Kiểu dữ liệu khớp schema ở backend/depegguard/api/.

export type Outcome = "Pending" | "ConfirmedDepeg" | "NoDepeg";
export const COINS = ["UST", "USDC", "USDT", "DAI", "USDe"] as const;

export interface Config {
  chainId: number; network: string; explorer: string | null;
  registry: string | null; certificate: string | null; abiSha256: Record<string, string>;
  /** Gateway IPFS (có khi backend dùng Pinata thật); null trên chain local chạy khô */
  ipfsGateway?: string | null;
}

export interface Alert {
  id: number; coin: string; predTs: number; predTsUtc: string; horizonH: number; dir: "Down" | "Up";
  scoreE9: number; thetaE9: number; devSignedBps: number; evidenceCid: string; outcome: Outcome;
  realizedDevBps: number; publisher: string; certificateTokenId: number | null; localId: number | null; event: string | null;
}

export interface Sample {
  localId: number; event: string; coin: string; predTs: number; predTsUtc: string; offsetHoursBeforeOnset: number | null;
  horizonH: number; dir: "Down" | "Up"; scoreE9: number; thetaE9: number; devSignedBps: number; realizedDevBps: number;
  expectedOutcome: Outcome; topFeature: string | null; shapFigure: string | null; alertId: number | null; outcome: Outcome | null;
}

export interface Dashboard {
  total: number; pending: number; confirmed: number; noDepeg: number; certificates: number;
  byCoin: Record<string, number>;
  provenance: {
    onChain: { codeTreeSha256: string; xySha256: string } | null;
    frozen: { codeTreeSha256: string; xySha256: string; freezeTag: string; model: string | null };
    match: boolean;
  };
  transparency: { name: string; value: string; source: string; must?: boolean }[];
  coverage: { byEvent: Record<string, number>; note: string; replayWarning: string };
}

export interface Activity {
  items: { kind: "publish" | "attest" | "mint"; alertId: number; coin: string | null; outcome: Outcome | null;
           detail: string; block: number; time: string; txHash: string; txUrl: string | null }[];
  contract: { deployBlock: number | null; events: number; txCount: number };
}

export interface Role { name: string; short: string; id: string; idNote: string; can: string; admin: string | null; members: string[] }
export interface Roles {
  ledgers: { contract: string; title: string; address: string | null; roles: Role[] }[];
  matrix: { cols: string[]; rows: { action: string; where: string; allowed: boolean[] }[] };
}
export interface Lookup { address: string; roles: Record<string, boolean | null> }

export interface Me {
  address: string; chainId: number; csrfToken: string;
  roles: { registry: Record<string, boolean> | null; certificate: Record<string, boolean> | null };
}

export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}

export async function api<T>(path: string, opts: { method?: string; body?: unknown; csrf?: string } = {}): Promise<T> {
  const headers: Record<string, string> = {};
  if (opts.body !== undefined) headers["Content-Type"] = "application/json";
  if (opts.csrf) headers["X-CSRF-Token"] = opts.csrf;
  let r: Response;
  try {
    r = await fetch(`/api${path}`, {
      method: opts.method ?? "GET", headers, credentials: "same-origin",
      body: opts.body === undefined ? undefined : JSON.stringify(opts.body),
    });
  } catch {
    throw new ApiError(0, "Không kết nối được backend. Kiểm tra backend FastAPI đã chạy chưa.");
  }
  if (!r.ok) {
    const detail = (await r.json().catch(() => ({}))).detail;
    throw new ApiError(r.status, typeof detail === "string" ? detail : `Lỗi ${r.status}`);
  }
  return (r.status === 204 ? undefined : await r.json()) as T;
}

// ---------- giao dịch (operations, T1) và NFT ----------

export type OpStatus = "PREPARED" | "SUBMITTED" | "CONFIRMING" | "SUCCEEDED" | "FAILED" | "CANCELLED" | "EXPIRED" | "STALE";
export type OpKind = "publish" | "attest" | "mint" | "transfer" | "grantRole" | "revokeRole" | "renounceRole";

/** Body của POST /api/operations (backend tự xác định mọi tham số còn lại).
 *  publish: không gửi CID; backend lấy CID manifest từ gói bằng chứng đã ghim (POST /evidence/bundles, §F.3). */
export type OpRequest =
  | { kind: "publish"; localId: number; evidenceCid?: string }
  | { kind: "attest"; alertId: number }
  | { kind: "mint"; alertId: number }
  | { kind: "transfer"; tokenId: number; to: string }
  | { kind: "grantRole" | "revokeRole"; contract: "registry" | "certificate"; role: string; account: string }
  | { kind: "renounceRole"; contract: "registry" | "certificate"; role: string };

export interface Prepared {
  opId: number; kind: OpKind; status: OpStatus; to: `0x${string}`; data: `0x${string}`; value: string;
  chainId: number; from: string; expiresAt: string; preview: Record<string, unknown>;
}

export interface Operation {
  opId: number; kind: OpKind; status: OpStatus; contract: string; to: string; data: string; value: string; chainId: number;
  params: Record<string, unknown>; txHash: string | null; txUrl: string | null; blockNumber: number | null;
  confirmations: number | null; requiredConfirmations: number; result: Record<string, unknown> | null; error: string | null;
  createdAt: string; expiresAt: string; updatedAt: string;
}

// ---------- gói bằng chứng (T4, §F.3, §F.6) ----------

export interface EvidenceFile {
  name: string; mime: string; cid: string; sha256Plain: string; sha256Enc: string; size: number; encName?: string;
}

/** POST /api/evidence/bundles: mã hoá + ghim IPFS; chạy lại trả đúng gói cũ (CID không đổi) */
export interface Bundle {
  bundleId: number; localId: number; chainId: number; status: string; manifestCid: string;
  files: EvidenceFile[]; keyIds: string[];
}

/** GET /api/alerts/{id}/evidence: manifest công khai (không có bản rõ), backend đã đối chiếu on-chain (EV3) */
export interface Evidence {
  alertId: number; evidenceCid: string;
  manifest: {
    schemaVersion: number; localId: number; event: string; encryption: string;
    provenance: { freezeTag?: string; codeTreeSha256: string; xySha256: string };
    files: EvidenceFile[]; wrappedKeys: Record<string, string>;
  };
}

export interface Certificate {
  tokenId: number; alertId: number; coin: string; horizonH: number; dir: string; realizedDevBps: number; evidenceCid: string;
  publisher: string; owner: string; issuer: string; issuedAt: string; transferred: boolean; tokenURI: string;
  metadata: { name?: string; description?: string; attributes?: { trait_type: string; value: unknown }[] } | null;
  metadataUrl: string | null; checks: Record<string, boolean>; verified: boolean;
}
