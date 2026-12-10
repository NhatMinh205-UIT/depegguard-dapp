// E2E-9 (§J.4 bản kế hoạch): cố ý vi phạm ràng buộc, mỗi mã một giao dịch revert đúng lý do.
//
// Hai chế độ:
//   1. MÔ PHỎNG (mặc định, CHỈ ĐỌC): eth_call từng ca vi phạm "như thể" ví đúng role gửi (eth_call không cần chữ ký),
//      kiểm contract trên chuỗi revert ĐÚNG lý do. Không tốn gas, không đổi gì trên chuỗi. Ca nào cần trạng thái
//      (cảnh báo đã có, đã xác minh, đã có NFT) thì tự tìm trên chuỗi; chưa có thì báo "chờ" (chạy lại sau E2E-2…8).
//   2. GỬI THẬT (E2E9_SEND=yes): chỉ các ca ví ADMIN tự ký được (RB1 publish, RB1 attest, PROV2, RB12, NC1).
//      Mỗi ca được mô phỏng lại ngay trước khi gửi; chỉ gửi khi chắc chắn revert đúng lý do (không bao giờ vô tình
//      cấp role hay đặt provenance). Gửi với gas cố định để bỏ qua ước lượng gas, nên giao dịch vào block với
//      status 0 (Etherscan báo "Fail" kèm lý do) — đó là bằng chứng rubric cần.
//
//   Hardhat node:  npx hardhat run scripts-hh/e2e9-reverts.ts --network localhost
//   Sepolia, mô phỏng (chỉ đọc; Hardhat vẫn hỏi mật khẩu keystore vì mạng sepolia khai báo ví ADMIN,
//   nhưng ở chế độ này script KHÔNG ký, không gửi gì):
//     npx hardhat run scripts-hh/e2e9-reverts.ts --network sepolia
//   Sepolia, gửi thật (CHỈ Minh, ví ADMIN trong hardhat-keystore, sau khi Minh duyệt):
//     PowerShell:  $env:E2E9_SEND="yes"; npx hardhat run scripts-hh/e2e9-reverts.ts --network sepolia
//
// Khoá ví KHÔNG nằm trong tệp này: Hardhat đọc SEPOLIA_PRIVATE_KEY từ keystore khi (và chỉ khi) cần ký.
// Thoát mã 1 nếu có ca revert sai lý do, hoặc không revert. Dùng process.exitCode (xem scripts-hh/check-deploy.ts).
import { readFileSync } from "node:fs";
import { network } from "hardhat";
import {
  BaseError,
  ContractFunctionRevertedError,
  getAddress,
  keccak256,
  toHex,
  type Abi,
  type Address,
  type Hex,
} from "viem";

const SEND = process.env.E2E9_SEND?.trim() === "yes";
const GAS = 120_000n; // đủ cho mọi ca (revert sớm ~25–35k gas); cố định để node không từ chối vì ước lượng gas thất bại
const EXPLORER: Record<number, string> = { 11155111: "https://sepolia.etherscan.io" };

const abiOf = (name: string): Abi => {
  const d = JSON.parse(readFileSync(new URL(`../deployments/abi/${name}.json`, import.meta.url), "utf8"));
  return (Array.isArray(d) ? d : d.abi) as Abi;
};
const REGISTRY_ABI = abiOf("DepegRegistry");
const CERTIFICATE_ABI = abiOf("DepegEventCertificate");

const { viem } = await network.getOrCreate();
const client = await viem.getPublicClient();
const chainId = await client.getChainId();
const deployed = JSON.parse(
  readFileSync(new URL(`../ignition/deployments/chain-${chainId}/deployed_addresses.json`, import.meta.url), "utf8"),
) as Record<string, string>;
const REG = getAddress(deployed["DepegRegistryV2#DepegRegistry"]);
const CERT = getAddress(deployed["DepegGuard#DepegEventCertificate"]);

type Target = "registry" | "certificate";
const target = (t: Target) => (t === "registry" ? { address: REG, abi: REGISTRY_ABI } : { address: CERT, abi: CERTIFICATE_ABI });
const read = <T>(t: Target, functionName: string, args: unknown[] = []) =>
  client.readContract({ ...target(t), functionName, args } as never) as Promise<T>;

const role = async (t: Target, name: string): Promise<Address> => {
  const id = await read<Hex>(t, name);
  const n = await read<bigint>(t, "getRoleMemberCount", [id]);
  if (n !== 1n) throw new Error(`${t} ${name}: cần đúng 1 ví giữ, đang có ${n}`);
  return getAddress(await read<Address>(t, "getRoleMember", [id, 0n]));
};
const ADMIN = await role("registry", "DEFAULT_ADMIN_ROLE");
const PUBLISHER = await role("registry", "PUBLISHER_ROLE");
const VERIFIER = await role("registry", "VERIFIER_ROLE");
const MINTER = await role("certificate", "MINTER_ROLE");
const VERIFIER_ROLE = await read<Hex>("registry", "VERIFIER_ROLE");

// ---- trạng thái chuỗi cho các ca phụ thuộc trạng thái -----------------------------------------------------------
type Alert = {
  coin: string; predTs: bigint; horizonH: number; dir: number; scoreE9: bigint; thetaE9: bigint;
  devSignedBps: number; evidenceCid: string; outcome: number; publisher: Address;
};
const OUTCOME = ["Pending", "ConfirmedDepeg", "FalseAlarm", "NoDepeg"]; // chỉ để in; so sánh dùng số
const alerts: Array<{ id: bigint; a: Alert; cert: bigint }> = [];
for (let id = 1n; id <= 500n; id++) {
  try {
    const a = await read<Alert>("registry", "getAlert", [id]);
    alerts.push({ id, a, cert: await read<bigint>("certificate", "certificateOf", [id]) });
  } catch {
    break; // "alert khong ton tai": hết cảnh báo
  }
}
const nonexistent = BigInt(alerts.length) + 1000n;

// Một dòng mẫu thật làm nền; mỗi ca chỉ làm sai MỘT trường (các trường khác hợp lệ).
const sample = JSON.parse(readFileSync(new URL("../sample_data/alerts.json", import.meta.url), "utf8")).alerts[0];
const DIR: Record<string, number> = { down: 0, up: 1 }; // enum Direction { Down, Up }; alerts.json viết thường
const dir = DIR[String(sample.dir).toLowerCase()];
if (dir === undefined) throw new Error(`alerts.json: dir không hiểu được (${sample.dir})`);
const base = {
  coin: sample.coin as string, predTs: BigInt(sample.predTs), horizonH: Number(sample.horizonH),
  dir, scoreE9: BigInt(sample.scoreE9), thetaE9: BigInt(sample.thetaE9),
  devSignedBps: Number(sample.devSignedBps), cid: "bafkreie2e9khongduocdungdekiemthuvipham",
};
const publishArgs = (o: Partial<typeof base> = {}) => {
  const b = { ...base, ...o };
  return [b.coin, b.predTs, b.horizonH, b.dir, b.scoreE9, b.thetaE9, b.devSignedBps, b.cid];
};

// ---- danh sách ca ----------------------------------------------------------------------------------------------
type Case = {
  code: string; desc: string; t: Target; fn: string; args: unknown[]; from: Address; who: string;
  expect: string; sendable?: boolean;
};
type Waiting = { code: string; desc: string; why: string };
const cases: Case[] = [];
const waiting: Waiting[] = [];
const add = (c: Case) => cases.push(c);

add({ code: "RB1", desc: "ADMIN gọi publishAlert (không giữ PUBLISHER)", t: "registry", fn: "publishAlert",
  args: publishArgs(), from: ADMIN, who: "ADMIN", expect: "AccessControlUnauthorizedAccount", sendable: true });
add({ code: "RB1", desc: "ADMIN gọi attestOutcome (không giữ VERIFIER)", t: "registry", fn: "attestOutcome",
  args: [1n, -500], from: ADMIN, who: "ADMIN", expect: "AccessControlUnauthorizedAccount", sendable: true });
add({ code: "PROV2", desc: "ADMIN đặt provenance lần hai", t: "registry", fn: "setProvenance",
  args: [keccak256(toHex("e2e9-code")), keccak256(toHex("e2e9-xy"))], from: ADMIN, who: "ADMIN",
  expect: "provenance da dat", sendable: true });
add({ code: "RB12", desc: "ADMIN cấp VERIFIER cho ví đang giữ PUBLISHER", t: "registry", fn: "grantRole",
  args: [VERIFIER_ROLE, PUBLISHER], from: ADMIN, who: "ADMIN", expect: "ConflictingRole", sendable: true });
add({ code: "NC1", desc: "ADMIN gọi mintCertificate (không giữ MINTER)", t: "certificate", fn: "mintCertificate",
  args: [PUBLISHER, 1n, "ipfs://e2e9"], from: ADMIN, who: "ADMIN", expect: "AccessControlUnauthorizedAccount",
  sendable: true });

add({ code: "PROV1", desc: "PUBLISHER gọi setProvenance", t: "registry", fn: "setProvenance",
  args: [keccak256(toHex("e2e9-code")), keccak256(toHex("e2e9-xy"))], from: PUBLISHER, who: "PUBLISHER",
  expect: "AccessControlUnauthorizedAccount" });
add({ code: "RB4", desc: "coin ngoài phạm vi (BTC)", t: "registry", fn: "publishAlert",
  args: publishArgs({ coin: "BTC" }), from: PUBLISHER, who: "PUBLISHER", expect: "coin khong hop le" });
add({ code: "RB3", desc: "horizonH = 12", t: "registry", fn: "publishAlert",
  args: publishArgs({ horizonH: 12 }), from: PUBLISHER, who: "PUBLISHER", expect: "horizon phai la 1, 6 hoac 24" });
add({ code: "RB2", desc: "scoreE9 vượt thang 1e9", t: "registry", fn: "publishAlert",
  args: publishArgs({ scoreE9: 1_000_000_001n }), from: PUBLISHER, who: "PUBLISHER", expect: "diem hoac nguong vuot thang" });
add({ code: "RB2", desc: "scoreE9 thấp hơn thetaE9", t: "registry", fn: "publishAlert",
  args: publishArgs({ scoreE9: base.thetaE9 - 1n }), from: PUBLISHER, who: "PUBLISHER", expect: "diem thap hon nguong" });
add({ code: "RB10", desc: "evidenceCid rỗng", t: "registry", fn: "publishAlert",
  args: publishArgs({ cid: "" }), from: PUBLISHER, who: "PUBLISHER", expect: "evidenceCid khong hop le" });
add({ code: "RB10", desc: "evidenceCid dài 101 ký tự", t: "registry", fn: "publishAlert",
  args: publishArgs({ cid: "b".repeat(101) }), from: PUBLISHER, who: "PUBLISHER", expect: "evidenceCid khong hop le" });
add({ code: "RB8", desc: "xác minh cảnh báo không tồn tại", t: "registry", fn: "attestOutcome",
  args: [nonexistent, -500], from: VERIFIER, who: "VERIFIER", expect: "alert khong ton tai" });
add({ code: "NC7", desc: "mint với tokenURI rỗng", t: "certificate", fn: "mintCertificate",
  args: [PUBLISHER, 1n, ""], from: MINTER, who: "MINTER", expect: "uri rong" });
add({ code: "NC2", desc: "mint cho cảnh báo không tồn tại", t: "certificate", fn: "mintCertificate",
  args: [PUBLISHER, nonexistent, "ipfs://e2e9"], from: MINTER, who: "MINTER", expect: "alert khong ton tai" });

const first = alerts[0];
if (first) {
  const a = first.a;
  add({ code: "RB5", desc: `công bố lại đúng (coin, predTs, horizonH, dir) của cảnh báo #${first.id}`, t: "registry",
    fn: "publishAlert", args: [a.coin, a.predTs, a.horizonH, a.dir, a.scoreE9, a.thetaE9, a.devSignedBps, a.evidenceCid],
    from: PUBLISHER, who: "PUBLISHER", expect: "canh bao da ton tai" });
} else waiting.push({ code: "RB5", desc: "công bố trùng", why: "chưa có cảnh báo nào (chạy lại sau E2E-2)" });

const attested = alerts.find((x) => x.a.outcome !== 0);
if (attested) add({ code: "RB7", desc: `xác minh lại cảnh báo #${attested.id} (đã ${OUTCOME[attested.a.outcome]})`,
  t: "registry", fn: "attestOutcome", args: [attested.id, -500], from: VERIFIER, who: "VERIFIER", expect: "da xac minh roi" });
else waiting.push({ code: "RB7", desc: "xác minh hai lần", why: "chưa có cảnh báo đã xác minh (sau E2E-3)" });

const notConfirmed = alerts.find((x) => x.a.outcome !== 1 && x.cert === 0n);
if (notConfirmed) add({ code: "NC2", desc: `mint cho cảnh báo #${notConfirmed.id} (${OUTCOME[notConfirmed.a.outcome]})`,
  t: "certificate", fn: "mintCertificate", args: [notConfirmed.a.publisher, notConfirmed.id, "ipfs://e2e9"],
  from: MINTER, who: "MINTER", expect: "chua xac nhan depeg" });
else waiting.push({ code: "NC2", desc: "mint cảnh báo chưa ConfirmedDepeg", why: "chưa có cảnh báo Pending/NoDepeg (sau E2E-8)" });

const certified = alerts.find((x) => x.cert !== 0n);
if (certified) add({ code: "NC3", desc: `mint lần hai cho cảnh báo #${certified.id} (đã có NFT #${certified.cert})`,
  t: "certificate", fn: "mintCertificate", args: [certified.a.publisher, certified.id, "ipfs://e2e9"],
  from: MINTER, who: "MINTER", expect: "da cap chung nhan" });
else waiting.push({ code: "NC3", desc: "mint chồng", why: "chưa có NFT nào (sau E2E-4)" });

const confirmedNoCert = alerts.find((x) => x.a.outcome === 1 && x.cert === 0n);
if (confirmedNoCert) add({ code: "NC8", desc: `mint cảnh báo #${confirmedNoCert.id} cho ví KHÔNG phải người công bố`,
  t: "certificate", fn: "mintCertificate", args: [ADMIN, confirmedNoCert.id, "ipfs://e2e9"],
  from: MINTER, who: "MINTER", expect: "sai nguoi nhan" });
else waiting.push({ code: "NC8", desc: "mint sai người nhận", why: "cần một cảnh báo ConfirmedDepeg chưa có NFT (giữa E2E-3 và E2E-4)" });

// ---- chạy --------------------------------------------------------------------------------------------------------
function revertReason(e: unknown): string | null {
  if (!(e instanceof BaseError)) return `lỗi khác: ${String(e).slice(0, 160)}`;
  const r = e.walk((x) => x instanceof ContractFunctionRevertedError);
  if (!(r instanceof ContractFunctionRevertedError)) return `lỗi khác: ${e.shortMessage.slice(0, 160)}`;
  if (r.data?.errorName && r.data.errorName !== "Error") return r.data.errorName; // custom error (OZ, ConflictingRole)
  return r.reason ?? null;                                                          // require("...")
}

async function simulate(c: Case): Promise<string | null | "KHONG_REVERT"> {
  try {
    await client.simulateContract({ ...target(c.t), functionName: c.fn, args: c.args, account: c.from } as never);
    return "KHONG_REVERT";
  } catch (e) {
    return revertReason(e);
  }
}

async function findMined(nonce: number): Promise<Hex | null> {
  const block = await client.getBlock({ blockTag: "latest", includeTransactions: true });
  const tx = block.transactions.find((t) => typeof t !== "string" && getAddress(t.from) === ADMIN && t.nonce === nonce);
  return tx && typeof tx !== "string" ? tx.hash : null;
}

const short = (a: Address) => `${a.slice(0, 6)}…${a.slice(-4)}`;
console.log(`E2E-9 trên chain ${chainId} · Registry ${REG} · Certificate ${CERT}`);
console.log(`Ví: ADMIN ${short(ADMIN)}, PUBLISHER ${short(PUBLISHER)}, VERIFIER ${short(VERIFIER)}, MINTER ${short(MINTER)} · ${alerts.length} cảnh báo trên chuỗi`);
console.log(SEND ? "Chế độ GỬI THẬT (các ca ADMIN)\n" : "Chế độ MÔ PHỎNG (chỉ đọc, không gửi giao dịch)\n");

let failed = 0;
const rows: string[] = [];
const simOk = new Map<Case, boolean>();
for (const c of cases) {
  const got = await simulate(c);
  const ok = got === c.expect;
  simOk.set(c, ok);
  if (!ok) failed++;
  console.log(`  ${ok ? "OK " : "LỖI"} ${c.code.padEnd(5)} ${c.who.padEnd(9)} ${c.desc} -> ${got === "KHONG_REVERT" ? "KHÔNG revert" : got ?? "lỗi khác"}${ok ? "" : ` (mong đợi: ${c.expect})`}`);
}
for (const w of waiting) console.log(`  --  ${w.code.padEnd(5)} chờ: ${w.desc} — ${w.why}`);

if (SEND) {
  const [wallet] = await viem.getWalletClients();
  if (!wallet || getAddress(wallet.account.address) !== ADMIN) {
    console.error(`\nDỪNG: ví ký (${wallet ? short(wallet.account.address) : "không có"}) không phải ADMIN ${short(ADMIN)}. Không gửi gì.`);
    failed++;                                 // mã thoát 1 (dòng cuối đặt process.exitCode theo `failed`)
  } else {
    console.log(`\nGửi ${cases.filter((c) => c.sendable).length} giao dịch revert từ ADMIN ${short(ADMIN)}, gas cố định ${GAS}:`);
    for (const c of cases.filter((x) => x.sendable)) {
      if (!simOk.get(c)) {
        console.log(`  BỎ  ${c.code} ${c.desc}: mô phỏng không revert đúng lý do, KHÔNG gửi`);
        continue;
      }
      try {
        const nonce = await client.getTransactionCount({ address: ADMIN, blockTag: "pending" });
        let hash: Hex;
        try {
          hash = await wallet.writeContract({ ...target(c.t), functionName: c.fn, args: c.args, gas: GAS, nonce } as never);
        } catch (e) {
          // Hardhat node báo lỗi ngay ở eth_sendTransaction khi tx revert, DÙ VẪN đưa tx vào block (status 0).
          // Tìm lại tx theo (ADMIN, nonce) trong block mới nhất; không thấy thì đúng là chưa gửi được.
          const found = await findMined(nonce);
          if (!found) throw e;
          hash = found;
        }
        const rc = await client.waitForTransactionReceipt({ hash });
        const ok = rc.status === "reverted";
        if (!ok) failed++;
        const link = EXPLORER[chainId] ? `${EXPLORER[chainId]}/tx/${hash}` : hash;
        console.log(`  ${ok ? "OK " : "LỖI"} ${c.code} ${hash} status=${rc.status} gasUsed=${rc.gasUsed} block=${rc.blockNumber}`);
        rows.push(`| E2E-9 ${c.code} | ${c.desc} | ${c.who} | [${hash.slice(0, 10)}…](${link}) | ${rc.status === "reverted" ? "0 (Fail)" : "1"} | ${rc.gasUsed} | revert \`${c.expect}\` | ${ok ? "Đạt" : "KHÔNG đạt"} |`);
      } catch (e) {
        failed++;
        console.log(`  LỖI ${c.code} gửi thất bại: ${e instanceof BaseError ? e.shortMessage : String(e)}`);
      }
    }
    if (rows.length) {
      console.log("\nDán vào hồ sơ (docs/evidence/E2E_<ngày>.md, bảng E2E-9):\n");
      console.log("| Ca | Mô tả | Ví ký | Tx | status | gasUsed | Mong đợi | Kết quả |\n|---|---|---|---|---|---|---|---|");
      for (const r of rows) console.log(r);
    }
  }
}

const total = cases.length;
console.log(`\nMô phỏng: ${total - [...simOk.values()].filter((v) => !v).length}/${total} ca revert đúng lý do, ${waiting.length} ca chờ trạng thái` +
  (failed ? ` · ${failed} LỖI` : ""));
process.exitCode = failed === 0 ? 0 : 1;
