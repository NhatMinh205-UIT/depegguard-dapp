// Nạp dữ liệu demo lên Hardhat node trước khi test: công bố vài dòng alerts.json, xác minh vài cái, cấp 1 NFT.
// Gửi giao dịch bằng eth_sendTransaction với ví test của node (node giữ khoá test, KHÔNG có khoá nào trong code).
// Chạy lại nhiều lần vẫn được: dòng đã công bố / đã xác minh / đã có NFT thì bỏ qua.
import { readFileSync } from "node:fs";
import { createPublicClient, createWalletClient, http, type Abi, type Address } from "viem";
import { hardhat } from "viem/chains";

const ROOT = new URL("../../", import.meta.url);
const read = (p: string) => JSON.parse(readFileSync(new URL(p, ROOT), "utf8"));
const W = {
  publisher: "0x70997970C51812dc3A010C7d01b50e0d17dc79C8",
  verifier: "0x3C44CdDdB6a900fa2b585dd299e03d12FA4293BC",
  minter: "0x90F79bf6EB2c4f870365E785982E1f101E93b906",
} as const;

// localId cần công bố, và dòng nào xác minh luôn (lấy đúng realizedDevBps của bên ML)
const PUBLISH = [0, 1, 7, 5, 12];
const ATTEST = [0, 7, 5];

export default async function seed() {
  const transport = http("http://127.0.0.1:8545");
  const pub = createPublicClient({ chain: hardhat, transport });
  try {
    await pub.getChainId();
  } catch {
    throw new Error("Chưa có Hardhat node ở 127.0.0.1:8545. Ở gốc repo: npm run node:local, rồi npm run deploy:local");
  }
  const addrs = read("ignition/deployments/chain-31337/deployed_addresses.json");
  const registry = addrs["DepegRegistryV2#DepegRegistry"] as Address;
  const certificate = addrs["DepegGuard#DepegEventCertificate"] as Address;
  const regAbi = read("deployments/abi/DepegRegistry.json") as Abi;
  const certAbi = read("deployments/abi/DepegEventCertificate.json") as Abi;
  const rows: any[] = read("sample_data/alerts.json").alerts;
  const wallet = (account: Address) => createWalletClient({ chain: hardhat, transport, account });

  const findId = async (r: any): Promise<bigint | null> => {
    const ids = (await pub.readContract({ address: registry, abi: regAbi, functionName: "getAlertsByCoin", args: [r.coin] })) as bigint[];
    for (const id of ids) {
      const a: any = await pub.readContract({ address: registry, abi: regAbi, functionName: "getAlert", args: [id] });
      if (Number(a.predTs) === r.predTs && a.horizonH === r.horizonH) return id;
    }
    return null;
  };

  for (const localId of PUBLISH) {
    const r = rows.find((x) => x.localId === localId);
    if (await findId(r)) continue;
    const hash = await wallet(W.publisher).writeContract({
      address: registry, abi: regAbi, functionName: "publishAlert",
      args: [r.coin, BigInt(r.predTs), r.horizonH, r.dir === "down" ? 0 : 1, BigInt(r.scoreE9), BigInt(r.thetaE9),
        r.devSignedBps, `bafy-e2e-${r.localId}`],
    });
    await pub.waitForTransactionReceipt({ hash });
  }
  for (const localId of ATTEST) {
    const r = rows.find((x) => x.localId === localId);
    const id = await findId(r);
    const a: any = await pub.readContract({ address: registry, abi: regAbi, functionName: "getAlert", args: [id] });
    if (a.outcome !== 0) continue;
    const hash = await wallet(W.verifier).writeContract({
      address: registry, abi: regAbi, functionName: "attestOutcome", args: [id, r.realizedDevBps],
    });
    await pub.waitForTransactionReceipt({ hash });
  }
  // Cấp NFT cho cảnh báo localId 0 (ConfirmedDepeg) cho đúng ví publisher (NC8)
  const first = await findId(rows[0]);
  const token = (await pub.readContract({ address: certificate, abi: certAbi, functionName: "certificateOf", args: [first] })) as bigint;
  if (token === 0n) {
    const hash = await wallet(W.minter).writeContract({
      address: certificate, abi: certAbi, functionName: "mintCertificate", args: [W.publisher, first, "ipfs://bafy-e2e-metadata-0"],
    });
    await pub.waitForTransactionReceipt({ hash });
  }
}
