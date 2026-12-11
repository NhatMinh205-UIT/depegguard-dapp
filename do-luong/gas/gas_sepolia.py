"""Đọc gas THẬT của mọi giao dịch đã gửi tới hai contract DepegGuard trên Sepolia (chỉ đọc, không gửi giao dịch).

Nguồn giao dịch:
  - deploy + cấu hình lúc deploy: hash trong nhật ký Ignition (ignition/deployments/chain-11155111/journal.jsonl)
  - nghiệp vụ sau đó: mọi log của Registry và Certificate từ block deploy tới block mới nhất
Mỗi giao dịch: tên hàm (giải từ selector theo ABI), gasUsed, effectiveGasPrice, trạng thái.

Chạy:  .venv/Scripts/python do-luong/gas/gas_sepolia.py
Ra:    do-luong/gas/gas-sepolia.json (từng giao dịch + tổng hợp theo hàm)
"""
from __future__ import annotations

import json
import statistics
import sys
from datetime import datetime, timezone
from pathlib import Path

from web3 import Web3

ROOT = Path(__file__).resolve().parents[2]
RPC = "https://sepolia.gateway.tenderly.co"          # RPC công khai đủ lịch sử (publicnode cắt lịch sử cũ, lỗi 4444)
DEPLOY_BLOCK = 12282795
CHUNK = 50_000

ADDR = json.loads((ROOT / "ignition/deployments/chain-11155111/deployed_addresses.json").read_text(encoding="utf-8"))
REGISTRY = Web3.to_checksum_address(ADDR["DepegRegistryV2#DepegRegistry"])
CERT = Web3.to_checksum_address(ADDR["DepegGuard#DepegEventCertificate"])


def abi(name: str) -> list:
    d = json.loads((ROOT / f"deployments/abi/{name}.json").read_text(encoding="utf-8"))
    return d["abi"] if isinstance(d, dict) else d


def selectors(contract_abi: list) -> dict[str, str]:
    out = {}
    for f in contract_abi:
        if f.get("type") == "function":
            sig = f"{f['name']}({','.join(i['type'] for i in f['inputs'])})"
            out[Web3.keccak(text=sig)[:4].hex().removeprefix("0x")] = f["name"]
    return out


def journal_hashes() -> list[str]:
    seen, out = set(), []
    for line in (ROOT / "ignition/deployments/chain-11155111/journal.jsonl").read_text(encoding="utf-8").splitlines():
        if '"TRANSACTION_SEND"' not in line:
            continue
        h = json.loads(line)["transaction"]["hash"]
        if h not in seen:
            seen.add(h)
            out.append(h)
    return out


def main() -> int:
    w3 = Web3(Web3.HTTPProvider(RPC, request_kwargs={"timeout": 60}))
    if w3.eth.chain_id != 11155111:
        print("RPC không phải Sepolia", file=sys.stderr)
        return 1
    sel = {REGISTRY: selectors(abi("DepegRegistry")), CERT: selectors(abi("DepegEventCertificate"))}
    name_of = {REGISTRY: "DepegRegistry", CERT: "DepegEventCertificate"}

    hashes = journal_hashes()
    latest = w3.eth.block_number
    for start in range(DEPLOY_BLOCK, latest + 1, CHUNK):
        logs = w3.eth.get_logs({"address": [REGISTRY, CERT], "fromBlock": start, "toBlock": min(start + CHUNK - 1, latest)})
        for lg in logs:
            h = "0x" + lg["transactionHash"].hex().removeprefix("0x")
            if h not in hashes:
                hashes.append(h)

    rows = []
    for h in hashes:
        tx, rc = w3.eth.get_transaction(h), w3.eth.get_transaction_receipt(h)
        to = tx["to"]
        if to is None:
            created = Web3.to_checksum_address(rc["contractAddress"])
            contract, fn = name_of.get(created, created), "deploy (constructor)"
        else:
            to = Web3.to_checksum_address(to)
            data = tx["input"].hex() if isinstance(tx["input"], (bytes, bytearray)) else tx["input"]
            contract = name_of.get(to, to)
            fn = sel.get(to, {}).get(data.removeprefix("0x")[:8], "không rõ")
        rows.append({
            "hash": h, "block": rc["blockNumber"], "contract": contract, "function": fn,
            "status": "success" if rc["status"] == 1 else "reverted",
            "gasUsed": rc["gasUsed"], "effectiveGasPriceWei": rc["effectiveGasPrice"],
            "feeSepoliaEth": rc["gasUsed"] * rc["effectiveGasPrice"] / 1e18,
        })
    rows.sort(key=lambda r: r["block"])

    summary: dict[str, dict] = {}
    for r in rows:
        if r["status"] != "success":
            continue
        k = f"{r['contract']}.{r['function']}"
        summary.setdefault(k, {"gas": []})["gas"].append(r["gasUsed"])
    for k, v in summary.items():
        g = v.pop("gas")
        v.update(count=len(g), min=min(g), median=int(statistics.median(g)), max=max(g))

    out = {
        "network": "sepolia", "chainId": 11155111, "rpc": RPC, "registry": REGISTRY, "certificate": CERT,
        "fromBlock": DEPLOY_BLOCK, "toBlock": latest, "readAt": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "transactions": rows, "byFunction": summary,
    }
    dst = Path(__file__).with_name("gas-sepolia.json")
    dst.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"{len(rows)} giao dịch (block {DEPLOY_BLOCK}..{latest}) -> {dst.name}")
    for k, v in sorted(summary.items()):
        print(f"  {k:55s} n={v['count']:<3} median={v['median']:>9,}  min={v['min']:>9,}  max={v['max']:>9,}")
    bad = [r for r in rows if r["status"] != "success"]
    print(f"  reverted: {len(bad)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
