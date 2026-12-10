"""Kết nối chuỗi bằng Web3.py. Fail-closed (§B.1): RPC lỗi thì ném ChainUnavailable -> API trả 503."""
from __future__ import annotations

import ast
import re
from typing import Any, Iterable, Optional
from urllib.parse import urlsplit

from eth_abi import decode as abi_decode
from web3 import Web3
from web3.exceptions import ContractLogicError, TransactionNotFound

from depegguard.domain.constants import NETWORKS
from depegguard.infra import artifacts
from depegguard.infra.chain_log import EventLog

# RPC công khai chỉ để đọc log (không có khoá nào đi qua đây), thử theo thứ tự sau DG_LOGS_RPC_URL, trước RPC chính.
# Tenderly giữ cả lịch sử; publicnode chỉ giữ ~10.000 block gần nhất (đo 08/12), để dự phòng khi Tenderly lỗi.
PUBLIC_LOG_RPC = {11155111: ("https://sepolia.gateway.tenderly.co", "https://ethereum-sepolia-rpc.publicnode.com")}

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


_ERROR_STRING = bytes.fromhex("08c379a0")  # Error(string) của require("...")
_KNOWN_ROLES = {
    b"\x00" * 32: "DEFAULT_ADMIN_ROLE",
    **{bytes(Web3.keccak(text=r)): r for r in ("PUBLISHER_ROLE", "VERIFIER_ROLE", "MINTER_ROLE")},
}
_ERROR_HINTS = {  # custom error -> câu dễ đọc (frontend hiện nguyên câu này)
    "AccessControlUnauthorizedAccount": "ví {account} thiếu quyền {neededRole}",
    "ConflictingRole": "ví {account} đang giữ {heldRole}, không nhận thêm {requestedRole} (RB12)",
    "ERC721NonexistentToken": "không có NFT #{tokenId}",
    "ERC721IncorrectOwner": "ví {sender} không phải chủ NFT #{tokenId}",
    "ERC721InvalidReceiver": "ví nhận {receiver} không nhận được NFT",
    "AccessControlBadConfirmation": "renounceRole phải do chính ví giữ role gửi",
}


def _raw_revert_data(e: Exception) -> Optional[bytes]:
    """Dữ liệu revert thô (selector + tham số). RPC thật: ContractCustomError có .data (hex).
    eth-tester: TransactionFailed với chuỗi 'execution reverted: b"..."'."""
    data = getattr(e, "data", None)
    if isinstance(data, str) and data.startswith("0x") and len(data) >= 10:
        return bytes.fromhex(data[2:])
    if isinstance(data, (bytes, bytearray)) and len(data) >= 4:
        return bytes(data)
    msg = str(e.args[0]) if e.args else ""
    msg = msg.split("execution reverted: ", 1)[-1]
    if msg[:2] in ('b"', "b'"):
        try:
            raw = ast.literal_eval(msg)
        except (ValueError, SyntaxError):
            return None
        return raw if isinstance(raw, bytes) and len(raw) >= 4 else None
    return None


def decode_revert_data(raw: bytes, abis: Iterable[list]) -> str:
    """Error(string) -> câu require; custom error trong ABI -> câu dễ đọc; không biết -> selector."""
    if raw[:4] == _ERROR_STRING:
        try:
            return str(abi_decode(["string"], raw[4:])[0])
        except Exception:
            return "revert không đọc được lý do"
    for abi in abis:
        for item in abi or []:
            if item.get("type") != "error":
                continue
            types = [i["type"] for i in item.get("inputs", [])]
            if Web3.keccak(text=f"{item['name']}({','.join(types)})")[:4] != raw[:4]:
                continue
            try:
                values = abi_decode(types, raw[4:])
            except Exception:
                return item["name"]
            args = {}
            for inp, v in zip(item.get("inputs", []), values):
                if isinstance(v, bytes) and len(v) == 32:
                    v = _KNOWN_ROLES.get(v, "0x" + v.hex())
                elif inp["type"] == "address":
                    v = Web3.to_checksum_address(v)
                args[inp["name"]] = v
            hint = _ERROR_HINTS.get(item["name"])
            return hint.format(**args) if hint else f"{item['name']}({', '.join(f'{k}={v}' for k, v in args.items())})"
    return f"custom error 0x{raw[:4].hex()}"


def _revert_reason(e: Exception, abis: Iterable[list] = ()) -> str:
    raw = _raw_revert_data(e)
    if raw is not None:
        return decode_revert_data(raw, abis)
    msg = str(getattr(e, "message", None) or (e.args[0] if e.args else e))
    msg = msg.split("execution reverted: ", 1)[-1]
    return msg.strip().strip("'\"") or "revert không kèm lý do"


class Chain:
    """Một kết nối + hai contract (Registry, Certificate) theo artifact đóng băng."""

    def __init__(self, w3: Web3, *, chain_id: int, repo_root, registry: Optional[str],
                 certificate: Optional[str], rpc_url: Optional[str] = None, logs_sources: Iterable[Web3] = ()):
        self.w3, self.chain_id, self.repo_root, self._rpc_url = w3, chain_id, repo_root, rpc_url
        self.events = EventLog(w3, list(logs_sources))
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
        logs_urls = ([settings.logs_rpc_url] if settings.logs_rpc_url else []) + list(PUBLIC_LOG_RPC.get(settings.chain_id, ()))
        logs_sources = [Web3(Web3.HTTPProvider(u, request_kwargs={"timeout": 30})) for u in logs_urls]
        addrs = artifacts.resolve_addresses(settings.repo_root, settings.chain_id,
                                            settings.registry_address, settings.certificate_address)
        return cls(w3, chain_id=settings.chain_id, repo_root=settings.repo_root, rpc_url=settings.rpc_url,
                   registry=addrs[artifacts.REGISTRY], certificate=addrs[artifacts.CERTIFICATE], logs_sources=logs_sources)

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

    def _abis(self) -> list[list]:
        return [c.abi for c in (self.registry, self.certificate) if c is not None]

    def call(self, fn, *args, sender: Optional[str] = None, block: Any = "latest") -> Any:
        """Gọi view function: `chain.call(reg.functions.getAlert, 1)`. `sender` dùng cho preflight eth_call."""
        try:
            return fn(*args).call({"from": sender} if sender else {}, block_identifier=block)
        except REVERT_ERRORS as e:
            raise ContractRevert(_revert_reason(e, self._abis())) from e
        except Exception as e:
            raise ChainUnavailable(redact(f"RPC lỗi: {e}", self._rpc_url)) from e

    def get_transaction(self, tx_hash: str) -> Optional[dict]:
        """Giao dịch theo hash, hoặc None nếu node chưa thấy (chưa phát, đã bị thay, hoặc bị reorg bỏ)."""
        def get():
            try:
                return dict(self.w3.eth.get_transaction(tx_hash))
            except TransactionNotFound:
                return None
        return self._guard(get)

    def get_receipt(self, tx_hash: str) -> Optional[dict]:
        """Biên nhận, hoặc None nếu tx chưa vào block (hay block chứa nó đã bị reorg)."""
        def get():
            try:
                return dict(self.w3.eth.get_transaction_receipt(tx_hash))
            except TransactionNotFound:
                return None
        return self._guard(get)

    def block_number(self) -> int:
        return self._guard(lambda: self.w3.eth.block_number)

    def nonce_of(self, address: str) -> int:
        """Số giao dịch đã vào block của ví (nonce kế tiếp ở 'latest')."""
        return self._guard(lambda: self.w3.eth.get_transaction_count(address, "latest"))

    def _guard(self, thunk):
        try:
            return thunk()
        except Exception as e:
            raise ChainUnavailable(redact(f"RPC lỗi: {e}", self._rpc_url)) from e
