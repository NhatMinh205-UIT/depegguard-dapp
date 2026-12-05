"""Đọc lịch sử event của một contract (chuyển từ app/chain_log.py). Chỉ để HIỂN THỊ, không bao giờ dùng cấp quyền (§B.3).

Giới hạn RPC đo thật 25/11 trên Sepolia: Alchemy miễn phí cho eth_getLogs 10 block/lần, publicnode 50.000.
Nên khoảng quét bắt đầu 50.000 block, RPC từ chối thì chia 10, tối thiểu 10. Kết quả cache theo contract,
lần sau chỉ quét phần block mới.
"""
from __future__ import annotations

import threading
from typing import Optional

from eth_utils import event_abi_to_log_topic
from web3 import Web3
from web3.providers.eth_tester import EthereumTesterProvider

MAX_CHUNK = 50_000
MIN_CHUNK = 10


def is_tester(w3: Web3) -> bool:
    return isinstance(w3.provider, EthereumTesterProvider)


def find_deploy_block(w3: Web3, address: str) -> int:
    """Block tạo contract: tìm nhị phân theo eth_getCode lịch sử; RPC không giữ trạng thái cũ thì lùi 50.000 block."""
    latest = w3.eth.block_number
    if is_tester(w3):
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


class EventLog:
    """Cache event của các contract trên một kết nối. `logs_w3` có thể là RPC khác (publicnode) chỉ để đọc log."""

    def __init__(self, w3: Web3, logs_w3: Optional[Web3] = None):
        self.w3, self.logs_w3 = w3, logs_w3 or w3
        self._state: dict[str, dict] = {}
        self._times: dict[int, int] = {}
        self._lock = threading.Lock()

    def scan(self, contract) -> list[dict]:
        """Mọi event của contract, cũ -> mới: {event, args, block, txHash, logIndex}."""
        with self._lock:
            st = self._state.get(contract.address)
            if st is None:
                start = find_deploy_block(self.w3, contract.address)
                st = self._state[contract.address] = {"start": start, "next": start, "events": [], "chunk": MAX_CHUNK}
            decoders = {event_abi_to_log_topic(i): getattr(contract.events, i["name"])()
                        for i in contract.abi if i.get("type") == "event"}
            latest = self.logs_w3.eth.block_number
            while st["next"] <= latest:
                end = min(st["next"] + st["chunk"] - 1, latest)
                try:
                    logs = self.logs_w3.eth.get_logs({"address": contract.address, "fromBlock": st["next"],
                                                      "toBlock": end})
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
                    st["events"].append({"event": ev["event"], "args": dict(ev["args"]), "block": log["blockNumber"],
                                         "txHash": Web3.to_hex(log["transactionHash"]), "logIndex": log["logIndex"]})
                st["next"] = end + 1
            return list(st["events"])

    def deploy_block(self, contract) -> Optional[int]:
        st = self._state.get(contract.address)
        return st["start"] if st else None

    def block_time(self, block: int) -> int:
        if block not in self._times:
            self._times[block] = int(self.w3.eth.get_block(block)["timestamp"])
        return self._times[block]
