"""Kết nối Web3.py (T3) — đọc/ghi hợp đồng, ký giao dịch.

Giao diện theo §3.3 của docs/KE_HOACH_CHOT_2026-11-14.md:

    send_tx(fn, *args, **kw) -> dict    # ký, gửi, chờ receipt, trả receipt
    call(fn, *args) -> Any              # đọc view function

`fn` là hàm của contract CHƯA gọi, ví dụ:

    reg = load_registry()
    send_tx(reg.functions.publishAlert, "UST", 1652022000, 24, 0, 4027313, 15256, -24, "Qm...",
            role="publisher")
    call(reg.functions.getAlert, 0)

Cấu hình (.env):
    RPC_URL                 RPC Sepolia. Để trống / giá trị mẫu -> dùng eth-tester (chuỗi giả trong tiến trình)
    CHAIN_ID                kiểm chain khớp RPC (tuỳ chọn)
    DEPLOYER_PRIVATE_KEY    ví mặc định
    PUBLISHER_PRIVATE_KEY   ví ký publishAlert (tuỳ chọn, mặc định = DEPLOYER)
    VERIFIER_PRIVATE_KEY    ví ký attestOutcome (tuỳ chọn, mặc định = DEPLOYER)
    REGISTRY_ADDRESS, CERTIFICATE_ADDRESS
    ABI_DIR                 mặc định deployments/abi (T1 xuất bằng scripts/compile.py)

Không hardcode khoá trong code. Khoá chỉ đọc từ biến môi trường.

Giảm lỗi giao dịch khi demo (rubric mục 2: ≤ 1 lỗi tx): trước khi gửi, send_tx chạy thử
giao dịch bằng eth_call (preflight). Nếu hợp đồng sẽ revert thì báo lý do ngay, KHÔNG gửi,
không tốn gas. Tắt bằng preflight=False khi cố ý demo một giao dịch bị revert on-chain.
"""
from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import Any, Optional
from urllib.parse import urlsplit

from eth_account import Account
from web3 import Web3
from web3.exceptions import ContractLogicError, Web3RPCError

try:  # eth-tester (chuỗi giả) báo revert bằng TransactionFailed thay vì ContractLogicError
    from eth_tester.exceptions import TransactionFailed as _TesterFailed
    REVERT_ERRORS: tuple = (ContractLogicError, _TesterFailed)
except ImportError:  # pragma: no cover
    REVERT_ERRORS = (ContractLogicError,)

ROOT = Path(__file__).resolve().parents[1]

try:
    from dotenv import load_dotenv
    load_dotenv(ROOT / ".env")
except ImportError:  # pragma: no cover
    pass

EXPLORERS = {
    11155111: "https://sepolia.etherscan.io",
    1: "https://etherscan.io",
}

_w3: Optional[Web3] = None


# Có hoặc không có scheme: lỗi kết nối của urllib3 chỉ in ĐƯỜNG DẪN ("Max retries exceeded with url: /v2/<KHOÁ>")
_KEYED_URL = re.compile(r"(?:https?://[^\s'\"]*)?/(?:v2|v3)/[A-Za-z0-9_\-]+")


def redact(text: Any) -> str:
    """Che URL RPC (chứa khoá API Alchemy/Infura) trong thông báo lỗi trước khi hiện ra màn hình/log.

    Lỗi HTTP của web3 in nguyên URL, vd '400 Client Error ... for url: https://eth-sepolia.g.alchemy.com/v2/<KHOÁ>';
    lỗi mạng/DNS thì chỉ in phần đường dẫn '/v2/<KHOÁ>', nên che cả hai."""
    s = str(text)
    for name in ("RPC_URL", "LOGS_RPC_URL"):
        v = (os.getenv(name) or "").strip()
        if v:
            s = s.replace(v, "<RPC_URL>")
            parts = urlsplit(v)
            tail = parts.path + (f"?{parts.query}" if parts.query else "")
            if len(tail) > 1:
                s = s.replace(tail, "<RPC_URL>")
    return _KEYED_URL.sub("<RPC_URL>", s)


class TxError(Exception):
    """Giao dịch thất bại. `reason` là lý do revert (nếu đọc được), `tx_hash` nếu đã gửi."""

    def __init__(self, reason: str, tx_hash: Optional[str] = None, receipt: Any = None):
        reason = redact(reason)
        super().__init__(reason)
        self.reason = reason
        self.tx_hash = tx_hash
        self.receipt = receipt


# ---------------------------------------------------------------------------
# Kết nối
# ---------------------------------------------------------------------------

def _env(name: str) -> str:
    """Đọc biến môi trường; coi giá trị mẫu trong .env.example ('YOUR_...') là chưa đặt."""
    v = (os.getenv(name) or "").strip()
    return "" if "YOUR_" in v else v


def get_web3(rpc_url: Optional[str] = None) -> Web3:
    """Trả kết nối Web3 dùng chung. Không có RPC_URL -> eth-tester (chuỗi giả, mất khi tắt tiến trình)."""
    global _w3
    if _w3 is not None and rpc_url is None:
        return _w3
    url = rpc_url or _env("RPC_URL")
    w3 = Web3(Web3.HTTPProvider(url, request_kwargs={"timeout": 30})) if url else Web3(Web3.EthereumTesterProvider())
    expected = _env("CHAIN_ID")
    if url and expected and w3.is_connected() and w3.eth.chain_id != int(expected):
        raise RuntimeError(f"RPC trả chain_id {w3.eth.chain_id}, .env ghi CHAIN_ID={expected}")
    if rpc_url is None:
        _w3 = w3
    return w3


def set_web3(w3: Optional[Web3]) -> None:
    """Đặt kết nối dùng chung (cho test hoặc khi deploy trong cùng tiến trình). None để xoá."""
    global _w3
    _w3 = w3


def is_tester(w3: Web3) -> bool:
    return type(w3.provider).__name__ == "EthereumTesterProvider"


# ---------------------------------------------------------------------------
# ABI + contract
# ---------------------------------------------------------------------------

def abi_dir() -> Path:
    d = Path(_env("ABI_DIR") or "deployments/abi")
    return d if d.is_absolute() else ROOT / d


def abi_path(name: str) -> Path:
    return abi_dir() / f"{name}.json"


def has_abi(name: str) -> bool:
    return abi_path(name).exists()


def load_abi(name: str) -> list:
    """Đọc deployments/abi/<name>.json. Chấp nhận cả dạng list ABI thuần và {"abi": [...], ...}."""
    p = abi_path(name)
    if not p.exists():
        raise FileNotFoundError(
            f"Chưa có ABI {p.relative_to(ROOT) if p.is_relative_to(ROOT) else p}. "
            "T1 cần chạy scripts/compile.py và commit deployments/abi/."
        )
    data = json.loads(p.read_text(encoding="utf-8"))
    return data["abi"] if isinstance(data, dict) else data


def load_contract(name: str, address: str, w3: Optional[Web3] = None):
    w3 = w3 or get_web3()
    if not address:
        raise RuntimeError(f"Chưa có địa chỉ contract {name} (đặt trong .env)")
    return w3.eth.contract(address=Web3.to_checksum_address(address), abi=load_abi(name))


def load_registry(w3: Optional[Web3] = None, address: Optional[str] = None):
    return load_contract("DepegRegistry", address or _env("REGISTRY_ADDRESS"), w3)


def load_certificate(w3: Optional[Web3] = None, address: Optional[str] = None):
    return load_contract("DepegEventCertificate", address or _env("CERTIFICATE_ADDRESS"), w3)


def registry_configured() -> bool:
    return has_abi("DepegRegistry") and bool(_env("REGISTRY_ADDRESS"))


def certificate_configured() -> bool:
    return has_abi("DepegEventCertificate") and bool(_env("CERTIFICATE_ADDRESS"))


# ---------------------------------------------------------------------------
# Ví
# ---------------------------------------------------------------------------

def private_key_for(role: Optional[str] = None) -> Optional[str]:
    """role: 'publisher' | 'verifier' | 'deployer' | None. Thiếu khoá riêng của role thì dùng DEPLOYER."""
    if role:
        k = _env(f"{role.upper()}_PRIVATE_KEY")
        if k:
            return k
    return _env("DEPLOYER_PRIVATE_KEY") or None


def address_for(role: Optional[str] = None) -> Optional[str]:
    k = private_key_for(role)
    return Account.from_key(k).address if k else None


def role_id(name: str) -> bytes:
    """'PUBLISHER_ROLE' -> keccak256. 'DEFAULT_ADMIN_ROLE' -> 0x00..00."""
    if name == "DEFAULT_ADMIN_ROLE":
        return b"\x00" * 32
    return Web3.keccak(text=name)


# ---------------------------------------------------------------------------
# Đọc / ghi
# ---------------------------------------------------------------------------

def call(fn, *args, sender: Optional[str] = None) -> Any:
    """Gọi view function. `fn` là reg.functions.<tên> chưa gọi."""
    bound = fn(*args)
    return bound.call({"from": sender} if sender else {})


KNOWN_ROLES = {
    b"\x00" * 32: "DEFAULT_ADMIN_ROLE",
    **{bytes(Web3.keccak(text=r)): r for r in ("PUBLISHER_ROLE", "VERIFIER_ROLE", "MINTER_ROLE")},
}
_ERROR_HINTS = {  # custom error của OpenZeppelin -> câu dễ đọc khi demo
    "AccessControlUnauthorizedAccount": "ví {account} thiếu quyền {neededRole}",
}


def _raw_revert_data(e: Exception) -> Optional[bytes]:
    """Lấy dữ liệu revert thô (selector + tham số) nếu là custom error.

    RPC thật: web3 ném ContractCustomError có .data (hex). eth-tester: TransactionFailed với
    chuỗi 'execution reverted: b"..."' (xem ghi chú của T1 ở tests/test_contracts.py)."""
    data = getattr(e, "data", None)
    if isinstance(data, str) and data.startswith("0x") and len(data) >= 10:
        return bytes.fromhex(data[2:])
    if isinstance(data, (bytes, bytearray)) and len(data) >= 4:
        return bytes(data)
    msg = str(e.args[0]) if e.args else ""
    msg = msg.split("execution reverted: ", 1)[-1]
    if msg[:2] in ('b"', "b'"):
        import ast
        try:
            raw = ast.literal_eval(msg)
            return raw if isinstance(raw, bytes) and len(raw) >= 4 else None
        except (ValueError, SyntaxError):
            return None
    return None


def decode_custom_error(raw: bytes, abi: Optional[list]) -> Optional[str]:
    """Giải mã custom error theo ABI contract: 'AccessControlUnauthorizedAccount' -> câu tiếng Việt."""
    from eth_abi import decode as abi_decode
    for item in abi or []:
        if item.get("type") != "error":
            continue
        types = [i["type"] for i in item.get("inputs", [])]
        sig = f"{item['name']}({','.join(types)})"
        if Web3.keccak(text=sig)[:4] != raw[:4]:
            continue
        try:
            values = abi_decode(types, raw[4:])
        except Exception:
            return item["name"]
        args = {}
        for inp, v in zip(item.get("inputs", []), values):
            if isinstance(v, bytes) and len(v) == 32:
                v = KNOWN_ROLES.get(v, "0x" + v.hex())
            elif inp["type"] == "address":
                v = Web3.to_checksum_address(v)
            args[inp["name"]] = v
        hint = _ERROR_HINTS.get(item["name"])
        return hint.format(**args) if hint else f"{item['name']}({', '.join(f'{k}={v}' for k, v in args.items())})"
    return None


def _revert_reason(e: Exception, abi: Optional[list] = None) -> str:
    raw = _raw_revert_data(e)
    if raw is not None:
        decoded = decode_custom_error(raw, abi)
        if decoded:
            return decoded
        return f"custom error 0x{raw[:4].hex()}"
    msg = getattr(e, "message", None) or (e.args[0] if e.args else str(e))
    msg = str(msg)
    for prefix in ("execution reverted: ", "execution reverted"):
        if msg.startswith(prefix):
            msg = msg[len(prefix):] or "revert không kèm lý do"
    return msg


def send_tx(
    fn,
    *args,
    role: Optional[str] = None,
    private_key: Optional[str] = None,
    sender: Optional[str] = None,
    value: int = 0,
    gas: Optional[int] = None,
    preflight: bool = True,
    timeout: int = 180,
) -> dict:
    """Ký + gửi giao dịch, chờ receipt. Trả dict receipt có thêm 'txHash' (hex) và 'explorerUrl'.

    Chọn ví theo thứ tự: private_key > sender (ví đã mở khoá, vd eth-tester) > khoá của `role`
    trong .env > (eth-tester) accounts[0].
    Ném TxError nếu preflight thấy revert (chưa gửi) hoặc receipt.status == 0 (đã gửi, tốn gas).
    """
    bound = fn(*args)
    w3: Web3 = bound.w3
    abi = getattr(bound, "contract_abi", None)

    acct = None
    key = private_key or (None if sender else private_key_for(role))
    if key:
        acct = Account.from_key(key)
        sender = acct.address
    elif not sender:
        if not is_tester(w3):
            raise TxError("Không có khoá ký giao dịch: đặt DEPLOYER_PRIVATE_KEY (hoặc PUBLISHER_/VERIFIER_) trong .env")
        sender = w3.eth.accounts[0]

    txp: dict = {"from": sender, "value": value}

    def _funds_guard(e: Exception) -> None:
        # eth-tester kiểm số dư ngay khi chạy thử / ước lượng gas; RPC thật thì báo lúc gửi
        if "afford" in str(e) or "insufficient funds" in str(e):
            _check_balance(w3, sender, {"gas": gas or 100_000, "value": value})

    if preflight:
        try:
            bound.call(txp)
        except REVERT_ERRORS as e:
            raise TxError(f"Hợp đồng sẽ từ chối (chưa gửi, không tốn gas): {_revert_reason(e, abi)}") from e
        except Exception as e:
            _funds_guard(e)
            raise

    if gas is None:
        try:
            gas = int(bound.estimate_gas(txp) * 1.2) + 10_000
        except REVERT_ERRORS as e:
            if preflight:
                raise TxError(f"Không ước lượng được gas: {_revert_reason(e, abi)}") from e
            gas = 1_500_000  # cố ý gửi giao dịch sẽ revert (demo)
        except Exception as e:
            _funds_guard(e)
            raise
    txp["gas"] = gas

    try:
        if acct is not None:
            txp["nonce"] = w3.eth.get_transaction_count(sender, "pending")
            txp["chainId"] = w3.eth.chain_id
            tx = bound.build_transaction(txp)
            _check_balance(w3, sender, tx)
            signed = acct.sign_transaction(tx)
            tx_hash = w3.eth.send_raw_transaction(signed.raw_transaction)
        else:
            tx_hash = bound.transact(txp)
    except REVERT_ERRORS as e:  # eth-tester chạy giao dịch ngay khi gửi
        raise TxError(f"Giao dịch bị revert: {_revert_reason(e, abi)}") from e
    except Web3RPCError as e:  # node từ chối trước khi vào mempool (hết ETH, sai nonce, phí thấp...)
        msg = e.rpc_response.get("error", {}).get("message") if getattr(e, "rpc_response", None) else None
        raise TxError(f"Node từ chối giao dịch (chưa gửi): {msg or e}") from e

    receipt = w3.eth.wait_for_transaction_receipt(tx_hash, timeout=timeout)
    h = Web3.to_hex(tx_hash)
    out = dict(receipt)
    out["txHash"] = h
    out["explorerUrl"] = explorer_tx_url(w3, h)
    if receipt["status"] != 1:
        raise TxError("Giao dịch bị revert on-chain (đã tốn gas)", tx_hash=h, receipt=out)
    return out


def _check_balance(w3: Web3, sender: str, tx: dict) -> None:
    """Báo sớm, dễ hiểu khi ví không đủ ETH trả phí (thay vì lỗi -32003 của node)."""
    fee_per_gas = tx.get("maxFeePerGas") or tx.get("gasPrice") or w3.eth.gas_price
    need = int(tx["gas"]) * int(fee_per_gas) + int(tx.get("value", 0))
    have = w3.eth.get_balance(sender)
    if have < need:
        raise TxError(
            f"Ví {sender} không đủ ETH trả phí: có {format(Web3.from_wei(have, 'ether'), 'f')} ETH, "
            f"cần khoảng {format(Web3.from_wei(need, 'ether'), 'f')} ETH. Nạp ETH Sepolia từ faucet rồi thử lại."
        )


def explorer_tx_url(w3: Web3, tx_hash: str) -> Optional[str]:
    try:
        base = EXPLORERS.get(w3.eth.chain_id)
    except Exception:  # pragma: no cover
        base = None
    return f"{base}/tx/{tx_hash}" if base else None


def event_args(contract, receipt: dict, event_name: str) -> list[dict]:
    """Giải mã các event `event_name` trong receipt thành list dict tham số."""
    from web3.logs import DISCARD
    ev = getattr(contract.events, event_name)()
    return [dict(e["args"]) for e in ev.process_receipt(receipt, errors=DISCARD)]
