"""Đọc lịch sử event của contract (T3) — cho dashboard "hoạt động gần đây" và trang "Vai trò".

Vì sao cần: OpenZeppelin AccessControl KHÔNG lưu danh sách ai giữ role (chỉ trả lời hasRole(role, addr)).
Muốn biết "role nào đang cấp cho ví nào" phải dựng lại từ event RoleGranted / RoleRevoked. Tương tự,
mã giao dịch (tx hash) của publish/attest chỉ có trong event AlertPublished / OutcomeAttested.

Giới hạn RPC đo thật 25/11 trên Sepolia:
  * Alchemy gói miễn phí: eth_getLogs tối đa 10 block mỗi lần (contract đã ~13.000 block -> >1.000 lần gọi).
  * publicnode: 50.000 block mỗi lần.
Nên: đọc event qua LOGS_RPC_URL (mặc định publicnode khi ở Sepolia), chỉ ĐỌC, không có khoá nào đi qua đó.
Kích thước khoảng quét tự giảm khi RPC từ chối. Kết quả được cache trong tiến trình, lần sau chỉ quét phần mới.
"""
from __future__ import annotations

import os
import threading

from eth_utils import event_abi_to_log_topic
from web3 import Web3

from app import web3_client as wc

PUBLIC_LOG_RPC = {11155111: "https://ethereum-sepolia-rpc.publicnode.com"}
MAX_CHUNK = 50_000
MIN_CHUNK = 10

_cache: dict = {}
_lock = threading.Lock()


def _logs_web3(w3: Web3) -> Web3:
    url = (os.getenv("LOGS_RPC_URL") or "").strip()
    if not url and not wc.is_tester(w3):
        url = PUBLIC_LOG_RPC.get(w3.eth.chain_id, "")
    return Web3(Web3.HTTPProvider(url, request_kwargs={"timeout": 30})) if url else w3


def find_deploy_block(w3: Web3, address: str) -> int:
    """Block contract được tạo: tìm nhị phân theo eth_getCode lịch sử. RPC không có dữ liệu cũ thì quét lùi 50.000 block."""
    latest = w3.eth.block_number
    if wc.is_tester(w3):
        return 0
    lo, hi = 0, latest
    try:
        while lo < hi:
            mid = (lo + hi) // 2
            if len(w3.eth.get_code(address, block_identifier=mid)) > 0:
                hi = mid
            else:
                lo = mid + 1
        return lo
    except Exception:
        return max(0, latest - MAX_CHUNK)


def _decoders(contract) -> dict:
    out = {}
    for item in contract.abi:
        if item.get("type") == "event":
            out[event_abi_to_log_topic(item)] = getattr(contract.events, item["name"])()
    return out


def scan(contract) -> list[dict]:
    """Mọi event của contract, cũ -> mới: {"event", "args", "block", "txHash", "logIndex"}."""
    w3 = contract.w3
    key = (w3.eth.chain_id, contract.address, id(w3) if wc.is_tester(w3) else None)
    with _lock:
        st = _cache.get(key)
        if st is None:
            start = find_deploy_block(w3, contract.address)
            st = _cache[key] = {"start": start, "next": start, "events": [], "chunk": MAX_CHUNK}
        lw3 = _logs_web3(w3)
        decoders = _decoders(contract)
        latest = lw3.eth.block_number
        while st["next"] <= latest:
            end = min(st["next"] + st["chunk"] - 1, latest)
            try:
                logs = lw3.eth.get_logs({"address": contract.address, "fromBlock": st["next"], "toBlock": end})
            except Exception:
                if st["chunk"] <= MIN_CHUNK:
                    raise
                st["chunk"] = max(MIN_CHUNK, st["chunk"] // 10)
                continue
            for log in logs:
                dec = decoders.get(bytes(log["topics"][0])) if log["topics"] else None
                if dec is None:
                    continue
                ev = dec.process_log(log)
                st["events"].append({
                    "event": ev["event"], "args": dict(ev["args"]), "block": log["blockNumber"],
                    "txHash": Web3.to_hex(log["transactionHash"]), "logIndex": log["logIndex"],
                })
            st["next"] = end + 1
        return list(st["events"])


_ts_cache: dict = {}


def block_time(w3: Web3, block: int) -> int:
    k = (w3.eth.chain_id, block)
    if k not in _ts_cache:
        _ts_cache[k] = int(w3.eth.get_block(block)["timestamp"])
    return _ts_cache[k]


def role_holders(events: list[dict]) -> dict[bytes, list[dict]]:
    """Dựng lại ai đang giữ role nào từ RoleGranted/RoleRevoked (AccessControl không lưu danh sách)."""
    holders: dict[bytes, dict[str, dict]] = {}
    for e in events:
        if e["event"] not in ("RoleGranted", "RoleRevoked"):
            continue
        role, acct = bytes(e["args"]["role"]), e["args"]["account"]
        if e["event"] == "RoleGranted":
            holders.setdefault(role, {})[acct] = {"account": acct, "grantedBy": e["args"]["sender"],
                                                  "block": e["block"], "txHash": e["txHash"]}
        else:
            holders.setdefault(role, {}).pop(acct, None)
    return {r: list(v.values()) for r, v in holders.items()}


def deploy_block(contract):
    """Block deploy đã tìm được ở lần scan() trước (None nếu chưa scan)."""
    w3 = contract.w3
    st = _cache.get((w3.eth.chain_id, contract.address, id(w3) if wc.is_tester(w3) else None))
    return st["start"] if st else None


def reset_cache() -> None:
    with _lock:
        _cache.clear()
        _ts_cache.clear()
