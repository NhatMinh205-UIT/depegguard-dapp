"""Kết nối chuỗi bằng Web3.py. Fail-closed (§B.1): RPC lỗi thì ném ChainUnavailable -> API trả 503."""
from __future__ import annotations

import re
from typing import Any, Optional
from urllib.parse import urlsplit

from web3 import Web3
from web3.exceptions import ContractLogicError

from depegguard.domain.constants import NETWORKS
from depegguard.infra import artifacts
from depegguard.infra.chain_log import EventLog

# RPC công khai chỉ để đọc log khi không cấu hình DG_LOGS_RPC_URL (không có khoá nào đi qua đây)
PUBLIC_LOG_RPC = {11155111: "https://ethereum-sepolia-rpc.publicnode.com"}

try:  # eth-tester báo revert bằng TransactionFailed thay vì ContractLogicError
    from eth_tester.exceptions import TransactionFailed as _TesterFailed
    REVERT_ERRORS: tuple = (ContractLogicError, _TesterFailed)
except ImportError:  # pragma: no cover
    REVERT_ERRORS = (ContractLogicError,)

# Có hoặc không có scheme: urllib3 báo lỗi kết nối chỉ kèm ĐƯỜNG DẪN ("url: /v2/<khoá>"), không kèm host
_KEYED_URL = re.compile(r"(?:https?://[^\s'\"]*)?/(?:v2|v3)/[A-Za-z0-9_\-]+")


def redact(text: Any, *secrets: Optional[str]) -> str:
    """Che URL RPC (chứa khoá API) trước khi đưa lỗi ra response hay log: cả URL đầy đủ lẫn riêng phần đường dẫn."""
    s = str(text)
    for v in secrets:
        if not v:
            continue
        s = s.replace(v, "<RPC_URL>")
        parts = urlsplit(v)
        tail = parts.path + (f"?{parts.query}" if parts.query else "")
        if len(tail) > 1:
            s = s.replace(tail, "<RPC_URL>")
    return _KEYED_URL.sub("<RPC_URL>", s)


class ChainUnavailable(Exception):
    """Không đọc được chuỗi (RPC lỗi, timeout, sai chain, chưa cấu hình contract)."""


class ContractRevert(Exception):
    """Contract từ chối lời gọi; `reason` là câu require (vd 'alert khong ton tai')."""

    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = reason


def _revert_reason(e: Exception) -> str:
    msg = str(getattr(e, "message", None) or (e.args[0] if e.args else e))
    msg = msg.split("execution reverted: ", 1)[-1]
    return msg.strip().strip("'\"")


class Chain:
    """Một kết nối + hai contract (Registry, Certificate) theo artifact đóng băng."""

    def __init__(self, w3: Web3, *, chain_id: int, repo_root, registry: Optional[str],
                 certificate: Optional[str], rpc_url: Optional[str] = None, logs_w3: Optional[Web3] = None):
        self.w3, self.chain_id, self.repo_root, self._rpc_url = w3, chain_id, repo_root, rpc_url
        self.events = EventLog(w3, logs_w3)
        name, self.explorer = NETWORKS.get(chain_id, (f"Chain {chain_id}", None))
        self.network = name
        self.registry_address = Web3.to_checksum_address(registry) if registry else None
        self.certificate_address = Web3.to_checksum_address(certificate) if certificate else None
        self.registry = (w3.eth.contract(address=self.registry_address,
                                         abi=artifacts.load_abi(repo_root, artifacts.REGISTRY))
                         if self.registry_address else None)
        self.certificate = (w3.eth.contract(address=self.certificate_address,
                                            abi=artifacts.load_abi(repo_root, artifacts.CERTIFICATE))
                            if self.certificate_address else None)

    @classmethod
    def from_settings(cls, settings) -> "Chain":
        w3 = Web3(Web3.HTTPProvider(settings.rpc_url, request_kwargs={"timeout": settings.rpc_timeout_s}))
        logs_url = settings.logs_rpc_url or PUBLIC_LOG_RPC.get(settings.chain_id)
        logs_w3 = Web3(Web3.HTTPProvider(logs_url, request_kwargs={"timeout": 30})) if logs_url else None
        addrs = artifacts.resolve_addresses(settings.repo_root, settings.chain_id,
                                            settings.registry_address, settings.certificate_address)
        return cls(w3, chain_id=settings.chain_id, repo_root=settings.repo_root, rpc_url=settings.rpc_url,
                   registry=addrs[artifacts.REGISTRY], certificate=addrs[artifacts.CERTIFICATE], logs_w3=logs_w3)

    def tx_url(self, tx_hash: str) -> Optional[str]:
        return f"{self.explorer}/tx/{tx_hash}" if self.explorer else None

    def guard(self, thunk):
        """Chạy một thao tác RPC bất kỳ (đọc block, log...): lỗi thì ChainUnavailable, đã che URL."""
        return self._guard(thunk)

    def require_registry(self):
        if self.registry is None:
            raise ChainUnavailable("Chưa cấu hình Registry: đặt DG_REGISTRY_ADDRESS hoặc chạy npm run deploy:local")
        return self.registry

    def check_chain_id(self) -> None:
        """Chặn đọc nhầm mạng (RPC trỏ chain khác cấu hình)."""
        actual = self._guard(lambda: self.w3.eth.chain_id)
        if actual != self.chain_id:
            raise ChainUnavailable(f"RPC đang ở chain {actual}, cấu hình là {self.chain_id}")

    def call(self, fn, *args) -> Any:
        """Gọi view function: `chain.call(reg.functions.getAlert, 1)`."""
        try:
            return fn(*args).call()
        except REVERT_ERRORS as e:
            raise ContractRevert(_revert_reason(e)) from e
        except Exception as e:
            raise ChainUnavailable(redact(f"RPC lỗi: {e}", self._rpc_url)) from e

    def _guard(self, thunk):
        try:
            return thunk()
        except Exception as e:
            raise ChainUnavailable(redact(f"RPC lỗi: {e}", self._rpc_url)) from e
