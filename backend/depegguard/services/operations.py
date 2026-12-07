"""Dựng giao dịch cho ví ký và kiểm giao dịch client gửi về: §E (vòng đời), §E.3 (kiểm tx), §E.4 (bất thường), §F.

Một nơi dựng calldata (§B.1.4, TX1): backend, từ ABI đóng băng, với tham số do CHÍNH backend xác định
(realizedDevBps đọc từ alerts.json theo DATA1, người nhận NFT = publisher theo NC8, tokenURI do backend dựng).
Frontend chỉ gửi đúng {to, data, value} backend trả về qua MetaMask, rồi gửi tx hash về để backend kiểm.

Kiểm quyền ở đây (hasRole trực tiếp, §D.4) chỉ để không dựng giao dịch vô ích; cổng thật vẫn là onlyRole on-chain.
Không có tiến trình nền (§B.1.7): trạng thái được cập nhật mỗi lần client hỏi (GET) hoặc gửi tx hash (submit).
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any, Callable, Optional

from hexbytes import HexBytes
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from web3 import Web3

from depegguard.config import Settings
from depegguard.domain.constants import (
    ADMIN_ROLE, DEPEG_THRESHOLD_BPS, DIRECTIONS, MINTER_ROLE, OUTCOMES, PUBLISHER_ROLE, VERIFIER_ROLE,
)
from depegguard.domain.samples import load_samples
from depegguard.infra import artifacts
from depegguard.infra import ipfs as ipfs_mod
from depegguard.infra.chain import Chain, ChainUnavailable, ContractRevert
from depegguard.services import alerts as alert_svc
from depegguard.services import certificates as cert_svc
from depegguard.services import evidence as ev_svc
from depegguard.services import evidence_bundles as bundle_svc
from depegguard.store import audit
from depegguard.store.db import utcnow
from depegguard.store.models import AuthSession, EvidenceBundle, Operation

TERMINAL = ("SUCCEEDED", "FAILED", "CANCELLED", "EXPIRED")
IN_FLIGHT = ("SUBMITTED", "CONFIRMING", "STALE")   # đã có tx hash: không dựng thêm cho cùng nghiệp vụ (§E.4)
LOCAL_CHAIN_ID = 31337

# Role được thao tác qua giao diện (§F.1, §D.6). Không cấp/thu hồi/từ bỏ ADMIN qua API: dễ khoá chết contract.
MANAGED_ROLES = {
    "registry": {"PUBLISHER_ROLE": PUBLISHER_ROLE, "VERIFIER_ROLE": VERIFIER_ROLE},
    "certificate": {"MINTER_ROLE": MINTER_ROLE},
}
ROLE_NAMES = {PUBLISHER_ROLE: "PUBLISHER_ROLE", VERIFIER_ROLE: "VERIFIER_ROLE", MINTER_ROLE: "MINTER_ROLE",
              ADMIN_ROLE: "DEFAULT_ADMIN_ROLE"}
_TX_HASH = re.compile(r"^0x[0-9a-fA-F]{64}$")


class OperationError(Exception):
    """Lỗi nghiệp vụ trả cho client: status HTTP + câu tiếng Việt + trường bổ sung (vd alertId sẵn có)."""

    def __init__(self, status: int, message: str, **extra: Any):
        super().__init__(message)
        self.status, self.message, self.extra = status, message, extra


@dataclass
class Built:
    contract_name: str
    contract: Any
    fn: str                     # tên hàm hoặc chữ ký (hàm overload: safeTransferFrom(address,address,uint256))
    args: tuple
    business_key: str
    params: dict
    preview: dict = field(default_factory=dict)


@dataclass
class Context:
    chain: Chain
    settings: Settings
    sender: str                 # = session.address = expected_from
    pinner: Optional[Callable[[dict], str]] = None
    db: Optional[Session] = None
    ipfs: Optional[Callable[[], Any]] = None   # trả IpfsClient khi cần (tải manifest, EV1); lười để local không phải cấu hình


# ---------------------------------------------------------------------------------------------------------------------
# Tiện ích

def _checksum(value: Any, label: str) -> str:
    if not isinstance(value, str) or not Web3.is_address(value):
        raise OperationError(400, f"{label} không phải địa chỉ hợp lệ")
    addr = Web3.to_checksum_address(value)
    if value != addr and value != value.lower():  # chữ hoa thường lẫn lộn mà sai checksum: gõ nhầm
        raise OperationError(400, f"{label} sai checksum EIP-55")
    if int(addr, 16) == 0:
        raise OperationError(400, f"{label} là địa chỉ 0")
    return addr


def _has_role(ctx: Context, contract, role: bytes, account: str) -> bool:
    return bool(ctx.chain.call(contract.functions.hasRole, role, account))


def _require_role(ctx: Context, contract, role: bytes, label: str) -> None:
    if not _has_role(ctx, contract, role, ctx.sender):
        raise OperationError(403, f"Ví đang đăng nhập không giữ {label}", role=label)


def _certificate(ctx: Context):
    if ctx.chain.certificate is None:
        raise ChainUnavailable("Chưa cấu hình Certificate: đặt DG_CERTIFICATE_ADDRESS hoặc chạy npm run deploy:local")
    return ctx.chain.certificate


def _ledger(ctx: Context, name: str):
    if name == "registry":
        return artifacts.REGISTRY, ctx.chain.require_registry()
    return artifacts.CERTIFICATE, _certificate(ctx)


def _read_alert(ctx: Context, alert_id: int) -> dict:
    try:
        return alert_svc.read_alert(ctx.chain, alert_id)
    except ContractRevert as e:
        if "khong ton tai" in e.reason:
            raise OperationError(404, f"Không có cảnh báo #{alert_id}") from e
        raise


def _find_alert_id(chain: Chain, coin: str, pred_ts: int, horizon: int, direction: str) -> Optional[int]:
    """Khoá chống trùng RB5 = (coin, predTs, horizonH, dir): tìm trước khi dựng (§E.4)."""
    for a in alert_svc.list_alerts(chain, coin):
        if (a["predTs"], a["horizonH"], a["dir"]) == (pred_ts, horizon, direction):
            return a["id"]
    return None


def expected_outcome(direction: str, realized_bps: int) -> str:
    """Chấm như contract (RB11): Down xác nhận khi <= -100 bps, Up khi >= +100 bps."""
    hit = realized_bps <= -DEPEG_THRESHOLD_BPS if direction == "Down" else realized_bps >= DEPEG_THRESHOLD_BPS
    return "ConfirmedDepeg" if hit else "NoDepeg"


def _check_cid(cid: str, chain_id: int) -> None:
    """RB10 phía app; EV1 phần định dạng: ngoài chain dev phải là CIDv0/CIDv1 thật, không phải CID giả dry-run.
    Dùng chung quy tắc với infra/ipfs (một nơi định nghĩa CID hợp lệ)."""
    if not cid or len(cid) > 100:
        raise OperationError(400, "evidenceCid phải có 1–100 ký tự (RB10)")
    if chain_id not in ipfs_mod.DEV_CHAIN_IDS:
        try:
            ipfs_mod.check_cid(cid, chain_id)
        except ipfs_mod.IpfsError as e:
            raise OperationError(400, "evidenceCid phải là CID IPFS thật (CIDv0 Qm… hoặc CIDv1 b…), "
                                      "không dùng CID dry-run (EV1)") from e


def _row_as_alert(row: dict) -> dict:
    """Dòng alerts.json theo đúng dạng getAlert đọc ra (để so manifest, EV3)."""
    return {"coin": row["coin"], "predTs": int(row["predTs"]), "horizonH": int(row["horizonH"]),
            "dir": str(row["dir"]).capitalize(), "scoreE9": int(row["scoreE9"]), "thetaE9": int(row["thetaE9"]),
            "devSignedBps": int(row["devSignedBps"])}


def _check_manifest(ctx: Context, row: dict, cid: str) -> None:
    """EV1 phần "tải được": tải manifest theo CID TRƯỚC khi dựng publish, và manifest phải đúng dòng này (EV3).
    Không tải được thì không cho ghi lên chuỗi một CID không ai mở được."""
    if ctx.ipfs is None:
        raise OperationError(503, "Chưa cấu hình IPFS nên không kiểm được manifest (EV1)")
    client = ctx.ipfs()   # chưa cấu hình Pinata trên mạng thật -> IpfsError -> 503 (main.py)
    try:
        manifest = json.loads(client.fetch(cid))
    except ipfs_mod.IpfsError as e:
        raise OperationError(502, "Không tải được manifest của gói bằng chứng qua IPFS (EV1)") from e
    except ValueError as e:
        raise OperationError(422, "Manifest của gói bằng chứng không phải JSON hợp lệ") from e
    if not isinstance(manifest, dict) or manifest.get("localId") != row["localId"]:
        raise OperationError(409, "Manifest của gói bằng chứng không thuộc dòng mẫu này (EV3)")
    prov = alert_svc.read_provenance(ctx.chain)
    if prov is None:
        raise OperationError(409, "Registry chưa neo provenance (setProvenance) nên không đối chiếu được manifest (EV3)")
    try:
        ev_svc.check_manifest_matches_alert(manifest, _row_as_alert(row), prov)
    except ev_svc.EvidenceError as e:
        raise OperationError(409, f"{e} (EV3)") from e


def _publish_cid(ctx: Context, row: dict, client_cid: Optional[str]) -> tuple[str, Optional[EvidenceBundle]]:
    """CID cho publishAlert (§F.3 bước 2): lấy từ gói bằng chứng đã ghim của (localId, chain, registry).

    Có gói: dùng manifest_cid của gói (client gửi CID khác -> 409), kiểm tải được + khớp dòng (EV1, EV3).
    Không có gói: nơi bắt buộc gói (mặc định mọi chain trừ 31337) -> 409; chain dev nhận CID client gửi."""
    bundle = None
    if ctx.db is not None:
        b = bundle_svc.get_bundle(ctx.db, ctx.settings.chain_id, ctx.chain.registry_address, row["localId"])
        if b is not None and b.status in ("PINNED", "PUBLISHED") and b.manifest_cid:
            bundle = b
    if bundle is not None:
        cid = bundle.manifest_cid
        if client_cid and client_cid != cid:
            raise OperationError(409, "evidenceCid khác CID gói bằng chứng đã ghim cho dòng này; bỏ trống để "
                                      "backend tự lấy", evidenceCid=cid, bundleId=bundle.id)
        _check_cid(cid, ctx.settings.chain_id)
        _check_manifest(ctx, row, cid)
        return cid, bundle
    if ctx.settings.require_evidence_bundle:
        raise OperationError(409, f"Dòng localId={row['localId']} chưa có gói bằng chứng: tạo bằng "
                                  "POST /api/evidence/bundles trước (§F.3)", localId=row["localId"])
    if not client_cid:
        raise OperationError(400, "Thiếu evidenceCid (chưa có gói bằng chứng cho dòng này)")
    _check_cid(client_cid, ctx.settings.chain_id)
    return client_cid, None


# ---------------------------------------------------------------------------------------------------------------------
# Dựng từng loại operation

def _build_publish(ctx: Context, req: dict) -> Built:
    reg = ctx.chain.require_registry()
    _require_role(ctx, reg, PUBLISHER_ROLE, "PUBLISHER_ROLE trên Registry")
    rows = {r["localId"]: r for r in load_samples(ctx.chain.repo_root)["alerts"]}
    row = rows.get(req["localId"])
    if row is None:
        raise OperationError(404, f"Không có dòng localId={req['localId']} trong alerts.json")
    direction = row["dir"].capitalize()
    existing = _find_alert_id(ctx.chain, row["coin"], row["predTs"], row["horizonH"], direction)
    if existing is not None:
        raise OperationError(409, f"Cảnh báo này đã công bố: #{existing} (RB5)", alertId=existing)
    cid, bundle = _publish_cid(ctx, row, (req.get("evidenceCid") or "").strip() or None)
    args = (row["coin"], int(row["predTs"]), int(row["horizonH"]), DIRECTIONS.index(direction), int(row["scoreE9"]),
            int(row["thetaE9"]), int(row["devSignedBps"]), cid)
    params = {"localId": row["localId"], "coin": row["coin"], "predTs": int(row["predTs"]),
              "horizonH": int(row["horizonH"]), "dir": direction, "scoreE9": int(row["scoreE9"]),
              "thetaE9": int(row["thetaE9"]), "devSignedBps": int(row["devSignedBps"]), "evidenceCid": cid,
              "bundleId": bundle.id if bundle is not None else None}
    key = f"publish:{row['coin']}:{row['predTs']}:{row['horizonH']}:{direction}"
    return Built(artifacts.REGISTRY, reg, "publishAlert", args, key, params, preview=dict(params))


def _build_attest(ctx: Context, req: dict) -> Built:
    reg = ctx.chain.require_registry()
    _require_role(ctx, reg, VERIFIER_ROLE, "VERIFIER_ROLE trên Registry")
    alert_id = req["alertId"]
    a = _read_alert(ctx, alert_id)
    if a["outcome"] != "Pending":
        raise OperationError(409, f"Cảnh báo #{alert_id} đã xác minh: {a['outcome']} (RB7)", outcome=a["outcome"],
                             realizedDevBps=a["realizedDevBps"])
    row = alert_svc.sample_index(ctx.chain.repo_root).get((a["coin"], a["predTs"], a["horizonH"], a["dir"]))
    if row is None:
        raise OperationError(409, f"Cảnh báo #{alert_id} không khớp dòng nào trong alerts.json, không có "
                                  "realizedDevBps đóng băng để xác minh (DATA1)")
    realized = int(row["realizedDevBps"])
    outcome = expected_outcome(a["dir"], realized)
    params = {"alertId": alert_id, "localId": row["localId"], "realizedDevBps": realized, "expectedOutcome": outcome}
    return Built(artifacts.REGISTRY, reg, "attestOutcome", (alert_id, realized), f"attest:{alert_id}", params,
                 preview={**params, "coin": a["coin"], "horizonH": a["horizonH"], "dir": a["dir"],
                          "publisher": a["publisher"]})


def _previous_token_uri(ctx: Context, key: str) -> Optional[str]:
    """Metadata đã dựng cho cảnh báo này ở lần trước (mint lỗi hay bị huỷ): dùng lại tokenURI (§E.4)."""
    if ctx.db is None:
        return None
    op = ctx.db.scalar(select(Operation).where(Operation.business_key == key,
                                               Operation.chain_id == ctx.settings.chain_id,
                                               Operation.contract == artifacts.CERTIFICATE)
                       .order_by(Operation.id.desc()).limit(1))
    return (op.params or {}).get("tokenURI") if op is not None else None


def _build_mint(ctx: Context, req: dict) -> Built:
    cert = _certificate(ctx)
    _require_role(ctx, cert, MINTER_ROLE, "MINTER_ROLE trên Certificate")
    alert_id = req["alertId"]
    a = _read_alert(ctx, alert_id)
    if a["outcome"] != "ConfirmedDepeg":
        raise OperationError(409, f"Cảnh báo #{alert_id} đang {a['outcome']}, chỉ cấp NFT cho ConfirmedDepeg (NC2)",
                             outcome=a["outcome"])
    token = int(a["certificateTokenId"] or 0)
    if token:
        raise OperationError(409, f"Cảnh báo #{alert_id} đã có NFT #{token} (NC3)", tokenId=token)
    key = f"mint:{alert_id}"
    uri = _previous_token_uri(ctx, key)
    metadata = None
    if uri is None:
        metadata = cert_svc.build_metadata(alert_id=alert_id, alert=a, registry=ctx.chain.registry_address,
                                           chain_id=ctx.settings.chain_id,
                                           attest_tx=cert_svc.find_attest_tx(ctx.chain, alert_id))
        try:
            uri = cert_svc.token_uri(metadata, ctx.settings.chain_id, ctx.pinner)
        except cert_svc.MetadataUnavailable as e:
            raise OperationError(503, str(e)) from e
        except ipfs_mod.IpfsError as e:   # Pinata lỗi/hết thời gian: không dựng tx, bấm lại sau (chưa có gì để dùng lại)
            raise OperationError(502, "Không ghim được metadata NFT lên IPFS, thử lại sau") from e
    to = a["publisher"]  # NC8: lần cấp đầu phải đúng ví đã công bố
    params = {"alertId": alert_id, "to": to, "tokenURI": uri}
    return Built(artifacts.CERTIFICATE, cert, "mintCertificate", (to, alert_id, uri), key, params,
                 preview={"alertId": alert_id, "to": to, "tokenURI": uri, "metadata": metadata})


def _build_transfer(ctx: Context, req: dict) -> Built:
    cert = _certificate(ctx)
    token_id = req["tokenId"]
    to = _checksum(req["to"], "Ví nhận")
    try:
        owner = ctx.chain.call(cert.functions.ownerOf, token_id)
    except ContractRevert as e:
        raise OperationError(404, f"Không có NFT #{token_id}") from e
    if Web3.to_checksum_address(owner) != ctx.sender:
        raise OperationError(403, f"Ví đang đăng nhập không phải chủ NFT #{token_id}")
    if to == ctx.sender:
        raise OperationError(400, "Ví nhận trùng ví đang giữ NFT")
    params = {"tokenId": token_id, "from": ctx.sender, "to": to}
    return Built(artifacts.CERTIFICATE, cert, "safeTransferFrom(address,address,uint256)", (ctx.sender, to, token_id),
                 f"transfer:{token_id}", params, preview=dict(params))


def _role_target(ctx: Context, req: dict) -> tuple[str, Any, str, bytes]:
    ledger, role_name = req["contract"], req["role"]
    role = MANAGED_ROLES.get(ledger, {}).get(role_name)
    if role is None:
        allowed = ", ".join(f"{c}: {', '.join(r)}" for c, r in MANAGED_ROLES.items())
        raise OperationError(400, f"Không thao tác {role_name} trên {ledger} qua API (cho phép: {allowed})")
    name, contract = _ledger(ctx, ledger)
    return name, contract, role_name, role


def _build_grant_revoke(ctx: Context, req: dict) -> Built:
    kind = req["kind"]
    name, contract, role_name, role = _role_target(ctx, req)
    account = _checksum(req["account"], "Ví nhận role" if kind == "grantRole" else "Ví bị thu hồi")
    admin_role = bytes(ctx.chain.call(contract.functions.getRoleAdmin, role))
    _require_role(ctx, contract, admin_role, f"{ROLE_NAMES.get(admin_role, '0x' + admin_role.hex())} trên {name}")
    holds = _has_role(ctx, contract, role, account)
    if kind == "grantRole" and holds:
        raise OperationError(409, f"{account} đã giữ {role_name} trên {name}")
    if kind == "revokeRole" and not holds:
        raise OperationError(409, f"{account} không giữ {role_name} trên {name}")
    params = {"contract": req["contract"], "role": role_name, "account": account}
    return Built(name, contract, kind, (role, account), f"{kind}:{req['contract']}:{role_name}:{account}", params,
                 preview=dict(params))


def _build_renounce(ctx: Context, req: dict) -> Built:
    name, contract, role_name, role = _role_target(ctx, req)
    if not _has_role(ctx, contract, role, ctx.sender):
        raise OperationError(409, f"Ví đang đăng nhập không giữ {role_name} trên {name}")
    params = {"contract": req["contract"], "role": role_name, "account": ctx.sender}
    return Built(name, contract, "renounceRole", (role, ctx.sender),
                 f"renounceRole:{req['contract']}:{role_name}:{ctx.sender}", params, preview=dict(params))


BUILDERS: dict[str, Callable[[Context, dict], Built]] = {
    "publish": _build_publish, "attest": _build_attest, "mint": _build_mint, "transfer": _build_transfer,
    "grantRole": _build_grant_revoke, "revokeRole": _build_grant_revoke, "renounceRole": _build_renounce,
}


# ---------------------------------------------------------------------------------------------------------------------
# POST /api/operations

def prepare(db: Session, chain: Chain, settings: Settings, sess: AuthSession, req: dict, *,
            pinner: Optional[Callable[[dict], str]] = None, ipfs: Optional[Callable[[], Any]] = None,
            now: Optional[datetime] = None) -> tuple[Operation, dict]:
    """Kiểm phiên, quyền, hợp lệ, trùng; preflight eth_call từ ví phiên; lưu operation PREPARED. Trả (op, preview)."""
    now = now or utcnow()
    kind = req["kind"]
    if sess.chain_id != settings.chain_id:  # §D.3: phiên gắn (address, chainId)
        raise OperationError(409, f"Phiên ở chain {sess.chain_id}, backend đang ở chain {settings.chain_id}")
    ctx = Context(chain=chain, settings=settings, sender=sess.address, pinner=pinner, db=db, ipfs=ipfs)
    try:
        built = BUILDERS[kind](ctx, req)
    except OperationError as e:
        if e.status == 403:  # thiếu quyền: ghi nhật ký (§D.4)
            audit.record(db, action=f"operation.prepare:{kind}", result="denied", address=sess.address,
                         detail=e.message)
            db.commit()
        raise

    active = db.scalar(select(Operation).where(Operation.business_key == built.business_key,
                                               Operation.chain_id == settings.chain_id,
                                               Operation.contract == built.contract_name,
                                               Operation.status.in_(IN_FLIGHT)).limit(1))
    if active is not None:
        raise OperationError(409, f"Đang có giao dịch cho việc này (operation #{active.id}, {active.status})",
                             opId=active.id)

    fn = built.contract.get_function_by_signature(built.fn) if "(" in built.fn else getattr(
        built.contract.functions, built.fn)
    try:
        chain.call(fn, *built.args, sender=sess.address)  # preflight: đúng ví sẽ ký, ở block mới nhất
    except ContractRevert as e:
        raise OperationError(400, f"Contract sẽ từ chối: {e.reason}", reason=e.reason) from e
    data = built.contract.encode_abi(built.fn, args=list(built.args))

    op = Operation(kind=kind, session_address=sess.address, chain_id=settings.chain_id,
                   contract=built.contract_name, business_key=built.business_key, params=built.params,
                   expected_to=built.contract.address, expected_data=data.lower(), expected_value="0",
                   status="PREPARED", created_at=now, updated_at=now,
                   expires_at=now + timedelta(seconds=settings.operation_ttl_s))
    db.add(op)
    db.flush()
    audit.record(db, action=f"operation.prepare:{kind}", result="ok", address=sess.address,
                 resource=built.business_key, operation_id=op.id)
    db.commit()
    return op, built.preview


# ---------------------------------------------------------------------------------------------------------------------
# §E.3 kiểm giao dịch

def tx_chain_id(tx: dict) -> Optional[int]:
    """chainId của giao dịch. Tx legacy có thể không kèm trường chainId: suy từ v theo EIP-155 (v = 2·chainId + 35/36).
    Tx legacy không có bảo vệ EIP-155 (v = 27/28) trả None: phát lại được trên mọi chain nên không nhận."""
    if tx.get("chainId") is not None:
        return int(tx["chainId"])
    v = int(tx.get("v", 0))
    return (v - 35) // 2 if v >= 35 else None


def tx_mismatches(op: Operation, tx: dict) -> list[str]:
    """Bước 2 của §E.3: chain, from, to, input (từng byte), value. Rỗng = khớp."""
    out = []
    cid = tx_chain_id(tx)
    if cid != op.chain_id:
        out.append(f"chainId {cid} ≠ {op.chain_id}")
    if Web3.to_checksum_address(tx["from"]) != op.session_address:
        out.append(f"from {tx['from']} ≠ ví phiên {op.session_address}")
    if tx.get("to") is None or Web3.to_checksum_address(tx["to"]) != op.expected_to:
        out.append(f"to {tx.get('to')} ≠ {op.expected_to}")
    if HexBytes(tx.get("input", b"")) != HexBytes(op.expected_data):
        out.append("calldata khác calldata backend đã dựng")
    if int(tx.get("value", 0)) != int(op.expected_value):
        out.append(f"value {tx.get('value')} ≠ {op.expected_value}")
    return out


def _contract_of(chain: Chain, op: Operation):
    return chain.registry if op.contract == artifacts.REGISTRY else chain.certificate


def _decoded_logs(chain: Chain, op: Operation, receipt: dict) -> list[tuple[str, dict]]:
    """Log của ĐÚNG địa chỉ contract (§E.3.3), đã giải mã theo ABI: [(tên event, args)]."""
    contract = _contract_of(chain, op)
    events = {Web3.keccak(text=f"{i['name']}({','.join(x['type'] for x in i['inputs'])})"): i["name"]
              for i in contract.abi if i.get("type") == "event"}
    out = []
    for log in receipt.get("logs", []):
        if Web3.to_checksum_address(log["address"]) != op.expected_to or not log["topics"]:
            continue
        name = events.get(bytes(log["topics"][0]))
        if name is None:
            continue
        out.append((name, dict(getattr(contract.events, name)().process_log(log)["args"])))
    return out


def _addr(v: Any) -> str:
    return Web3.to_checksum_address(v)


def check_event(chain: Chain, op: Operation, receipt: dict) -> tuple[Optional[dict], Optional[str]]:
    """Bước 3 của §E.3: có event mong đợi với tham số khớp. Trả (dữ liệu rút từ event, lỗi)."""
    p, logs = op.params, _decoded_logs(chain, op, receipt)

    def find(name: str, pred) -> Optional[dict]:
        return next((args for n, args in logs if n == name and pred(args)), None)

    if op.kind == "publish":
        ev = find("AlertPublished", lambda a: bytes(a["coin"]) == bytes(Web3.keccak(text=p["coin"]))
                  and a["horizonH"] == p["horizonH"] and a["scoreE9"] == p["scoreE9"]
                  and a["thetaE9"] == p["thetaE9"] and a["evidenceCid"] == p["evidenceCid"])
        return ({"alertId": int(ev["alertId"])}, None) if ev else (None, "thiếu AlertPublished khớp tham số")
    if op.kind == "attest":
        ev = find("OutcomeAttested", lambda a: a["alertId"] == p["alertId"]
                  and a["realizedDevBps"] == p["realizedDevBps"])
        return ({"outcome": OUTCOMES[ev["outcome"]]}, None) if ev else (None, "thiếu OutcomeAttested khớp tham số")
    if op.kind == "mint":
        ev = find("CertificateIssued", lambda a: a["alertId"] == p["alertId"] and _addr(a["to"]) == p["to"]
                  and _addr(a["issuer"]) == op.session_address)
        return ({"tokenId": int(ev["tokenId"])}, None) if ev else (None, "thiếu CertificateIssued khớp tham số")
    if op.kind == "transfer":
        ev = find("Transfer", lambda a: a["tokenId"] == p["tokenId"] and _addr(a["from"]) == p["from"]
                  and _addr(a["to"]) == p["to"])
        return ({}, None) if ev else (None, "thiếu Transfer khớp tham số")
    role = MANAGED_ROLES[p["contract"]][p["role"]]
    name = "RoleGranted" if op.kind == "grantRole" else "RoleRevoked"
    ev = find(name, lambda a: bytes(a["role"]) == role and _addr(a["account"]) == p["account"]
              and _addr(a["sender"]) == op.session_address)
    return ({}, None) if ev else (None, f"thiếu {name} khớp tham số")


def read_back(chain: Chain, op: Operation, from_event: dict, block: int) -> tuple[Optional[dict], Optional[str]]:
    """Bước 4 của §E.3: đọc lại trạng thái tại block chứa tx; lưu vào operation.result."""
    p = op.params
    if op.kind in ("publish", "attest"):
        alert_id = from_event["alertId"] if op.kind == "publish" else p["alertId"]
        reg = chain.require_registry()
        fields = alert_svc._fields(chain)
        a = dict(zip(fields, chain.call(reg.functions.getAlert, alert_id, block=block)))
        if op.kind == "publish":
            got = (a["coin"], a["predTs"], a["horizonH"], DIRECTIONS[a["dir"]], a["scoreE9"], a["thetaE9"],
                   a["devSignedBps"], a["evidenceCid"], _addr(a["publisher"]))
            want = (p["coin"], p["predTs"], p["horizonH"], p["dir"], p["scoreE9"], p["thetaE9"], p["devSignedBps"],
                    p["evidenceCid"], op.session_address)
            if got != want:
                return None, "getAlert sau giao dịch không khớp tham số đã dựng"
            return {"alertId": alert_id, "outcome": OUTCOMES[a["outcome"]]}, None
        outcome = OUTCOMES[a["outcome"]]
        if outcome == "Pending" or a["realizedDevBps"] != p["realizedDevBps"]:
            return None, "getAlert sau giao dịch chưa có kết quả khớp"
        return {"alertId": alert_id, "outcome": outcome, "realizedDevBps": a["realizedDevBps"]}, None
    cert = chain.certificate
    if op.kind == "mint":
        token = from_event["tokenId"]
        alert_id, issuer, issued_at = chain.call(cert.functions.verifyCertificate, token, block=block)
        owner = _addr(chain.call(cert.functions.ownerOf, token, block=block))
        linked = chain.call(cert.functions.certificateOf, p["alertId"], block=block)
        if alert_id != p["alertId"] or linked != token or owner != p["to"]:
            return None, "verifyCertificate/certificateOf/ownerOf sau giao dịch không khớp"
        return {"tokenId": token, "alertId": alert_id, "owner": owner, "issuer": _addr(issuer),
                "issuedAt": int(issued_at), "tokenURI": p["tokenURI"]}, None
    if op.kind == "transfer":
        owner = _addr(chain.call(cert.functions.ownerOf, p["tokenId"], block=block))
        if owner != p["to"]:
            return None, "ownerOf sau giao dịch không phải ví nhận"
        return {"tokenId": p["tokenId"], "owner": owner}, None
    contract = _contract_of(chain, op)
    holds = bool(chain.call(contract.functions.hasRole, MANAGED_ROLES[p["contract"]][p["role"]], p["account"],
                            block=block))
    if holds != (op.kind == "grantRole"):
        return None, "hasRole sau giao dịch không đúng kỳ vọng"
    return {"contract": p["contract"], "role": p["role"], "account": p["account"], "hasRole": holds}, None


# ---------------------------------------------------------------------------------------------------------------------
# Chuyển trạng thái

def _set(db: Session, op: Operation, status: str, now: datetime, *, error: Optional[str] = None,
         audit_result: Optional[str] = None, detail: Optional[str] = None) -> None:
    op.status, op.updated_at = status, now
    if error is not None:
        op.error = error
    if audit_result:
        audit.record(db, action=f"operation.{status.lower()}:{op.kind}", result=audit_result,
                     address=op.session_address, resource=op.tx_hash or op.business_key, operation_id=op.id,
                     detail=detail or error)


def _fail_mismatch(db: Session, op: Operation, now: datetime, reasons: list[str], tx_hash: str) -> None:
    """Sai một điều của §E.3 là FAILED + audit mismatch. Nhả tx hash: hash của người khác không bị khoá vào đây."""
    op.tx_hash = None
    _set(db, op, "FAILED", now, error=f"Giao dịch {tx_hash} không khớp operation: " + "; ".join(reasons),
         audit_result="mismatch", detail=tx_hash + ": " + "; ".join(reasons))


def refresh(db: Session, chain: Chain, settings: Settings, op: Operation, now: Optional[datetime] = None,
            *, _depth: int = 0) -> Operation:
    """Đưa operation tới trạng thái đúng theo chuỗi hiện tại (§E.2). RPC lỗi -> ChainUnavailable, không đổi gì."""
    now = now or utcnow()
    if op.status == "PREPARED":
        if now >= op.expires_at:
            _set(db, op, "EXPIRED", now)
            db.commit()
        return op
    if op.status not in IN_FLIGHT:
        return op

    tx_hash = op.tx_hash
    receipt = chain.get_receipt(tx_hash) if tx_hash else None
    if receipt is None:
        if op.status == "CONFIRMING":  # đã thấy trong block, giờ biến mất: reorg (TX4)
            op.block_number = op.confirmations = None
            _set(db, op, "SUBMITTED", now, audit_result="error", detail="receipt biến mất (reorg)")
        tx = chain.get_transaction(tx_hash) if tx_hash else None
        if tx is not None and op.tx_nonce is None:
            bad = tx_mismatches(op, tx)
            if bad:
                _fail_mismatch(db, op, now, bad, tx_hash)
                db.commit()
                return op
            op.tx_nonce = int(tx["nonce"])
        if op.status == "SUBMITTED" and op.submitted_at and now - op.submitted_at >= timedelta(
                seconds=settings.operation_stale_s):
            _set(db, op, "STALE", now)  # timeout KHÔNG phải huỷ: vẫn đối soát tiếp (§E.2)
        if op.status == "STALE" and _depth == 0:
            _reconcile(db, chain, settings, op, now)
        db.commit()
        return op

    tx = chain.get_transaction(tx_hash)
    bad = tx_mismatches(op, tx) if tx is not None else ["node có biên nhận nhưng không trả giao dịch"]
    if bad:
        _fail_mismatch(db, op, now, bad, tx_hash)
        db.commit()
        return op
    op.tx_nonce = int(tx["nonce"])
    op.block_number = int(receipt["blockNumber"])
    if int(receipt["status"]) != 1:
        _set(db, op, "FAILED", now, error="Giao dịch đã vào block nhưng bị revert (status 0)", audit_result="error")
        db.commit()
        return op
    from_event, err = check_event(chain, op, receipt)
    if err:
        _fail_mismatch(db, op, now, [err], tx_hash)
        db.commit()
        return op
    op.confirmations = max(0, chain.block_number() - op.block_number + 1)
    if op.confirmations < settings.required_confirmations:
        _set(db, op, "CONFIRMING", now)
        db.commit()
        return op
    result, err = read_back(chain, op, from_event, op.block_number)
    if err:
        _fail_mismatch(db, op, now, [err], tx_hash)
        db.commit()
        return op
    op.result = result
    op.error = None
    _set(db, op, "SUCCEEDED", now, audit_result="ok")
    if op.kind == "publish":
        _mark_bundle_published(db, op, now)
    db.commit()
    return op


def _mark_bundle_published(db: Session, op: Operation, now: datetime) -> None:
    """§F.3 trạng thái sau: gói bằng chứng đã dùng cho publish thành PUBLISHED, gắn alertId."""
    p = op.params or {}
    bundle = db.get(EvidenceBundle, p["bundleId"]) if p.get("bundleId") else None
    if bundle is None or bundle.manifest_cid != p.get("evidenceCid"):
        return
    bundle.status, bundle.alert_id, bundle.updated_at = "PUBLISHED", int(op.result["alertId"]), now


def _business_events(chain: Chain, op: Operation) -> list[dict]:
    """Event cho biết nghiệp vụ của operation đã xảy ra on-chain (do tx nào cũng được), mới trước."""
    p = op.params
    contract = _contract_of(chain, op)
    events = list(reversed(chain.guard(lambda: chain.events.scan(contract))))
    if op.kind == "publish":
        alert_id = _find_alert_id(chain, p["coin"], p["predTs"], p["horizonH"], p["dir"])
        return [e for e in events if e["event"] == "AlertPublished" and alert_id is not None
                and int(e["args"]["alertId"]) == alert_id]
    if op.kind == "attest":
        return [e for e in events if e["event"] == "OutcomeAttested" and int(e["args"]["alertId"]) == p["alertId"]]
    if op.kind == "mint":
        return [e for e in events if e["event"] == "CertificateIssued" and int(e["args"]["alertId"]) == p["alertId"]]
    if op.kind == "transfer":
        return [e for e in events if e["event"] == "Transfer" and int(e["args"]["tokenId"]) == p["tokenId"]
                and _addr(e["args"]["from"]) == p["from"] and _addr(e["args"]["to"]) == p["to"]]
    role = MANAGED_ROLES[p["contract"]][p["role"]]
    name = "RoleGranted" if op.kind == "grantRole" else "RoleRevoked"
    return [e for e in events if e["event"] == name and bytes(e["args"]["role"]) == role
            and _addr(e["args"]["account"]) == p["account"]]


def _reconcile(db: Session, chain: Chain, settings: Settings, op: Operation, now: datetime) -> None:
    """STALE (§E.4, tx bị huỷ/thay trong MetaMask): tìm qua event tx đã làm đúng nghiệp vụ này.
    Thấy tx khớp §E.3 -> gắn tx đó và kiểm như bình thường. Nghiệp vụ đã do tx khác làm -> FAILED.
    Nonce của ví đã bị dùng mà không thấy gì -> FAILED. Chưa rõ -> giữ STALE."""
    seen = False
    for ev in _business_events(chain, op):
        seen = True
        h = ev["txHash"]
        tx = chain.get_transaction(h)
        if tx is None or tx_mismatches(op, tx):
            continue
        taken = db.scalar(select(Operation).where(Operation.tx_hash == h, Operation.id != op.id))
        if taken is not None:
            continue
        op.tx_hash, op.tx_nonce = h, int(tx["nonce"])
        _set(db, op, "SUBMITTED", now, audit_result="ok", detail=f"đối soát: tìm thấy tx {h} qua event")
        refresh(db, chain, settings, op, now, _depth=1)
        return
    if seen:
        _set(db, op, "FAILED", now, error="Nghiệp vụ này đã được một giao dịch khác (không khớp operation) thực hiện",
             audit_result="error")
        return
    if op.tx_nonce is not None and chain.nonce_of(op.session_address) > op.tx_nonce:
        _set(db, op, "FAILED", now, error=f"Nonce {op.tx_nonce} của ví đã dùng cho giao dịch khác (tx bị huỷ hoặc thay)",
             audit_result="error")


# ---------------------------------------------------------------------------------------------------------------------
# POST /submit, POST /cancel, GET

def submit(db: Session, chain: Chain, settings: Settings, op: Operation, tx_hash: str,
           now: Optional[datetime] = None) -> Operation:
    now = now or utcnow()
    if not isinstance(tx_hash, str) or not _TX_HASH.match(tx_hash):
        raise OperationError(400, "txHash phải là 0x + 64 ký tự hex")
    tx_hash = tx_hash.lower()
    if op.status == "PREPARED" and now >= op.expires_at:
        _set(db, op, "EXPIRED", now)
        db.commit()
    if op.status in TERMINAL or op.status == "CONFIRMING":
        if op.tx_hash == tx_hash:
            return refresh(db, chain, settings, op, now)
        raise OperationError(409, f"Operation #{op.id} đang {op.status}, không nhận tx hash mới", opStatus=op.status)
    if op.tx_hash == tx_hash:
        return refresh(db, chain, settings, op, now)

    other = db.scalar(select(Operation).where(Operation.tx_hash == tx_hash))
    if other is not None:  # TX3
        audit.record(db, action=f"operation.submit:{op.kind}", result="mismatch", address=op.session_address,
                     resource=tx_hash, operation_id=op.id, detail=f"tx đã gắn với operation #{other.id}")
        db.commit()
        raise OperationError(409, "Giao dịch này đã gắn với một operation khác (TX3)")

    tx = chain.get_transaction(tx_hash)
    replacing = op.status in ("SUBMITTED", "STALE")
    if tx is None and replacing:
        raise OperationError(409, "Chưa thấy giao dịch thay thế trên chuỗi, thử lại sau vài giây")
    if tx is not None:
        bad = tx_mismatches(op, tx)
        if bad:
            if replacing:  # hash thay thế sai thì từ chối, giữ tx đang chờ
                audit.record(db, action=f"operation.submit:{op.kind}", result="mismatch",
                             address=op.session_address, resource=tx_hash, operation_id=op.id, detail="; ".join(bad))
                db.commit()
                raise OperationError(409, "Giao dịch thay thế không khớp operation: " + "; ".join(bad))
            _fail_mismatch(db, op, now, bad, tx_hash)
            db.commit()
            return op
        op.tx_nonce = int(tx["nonce"])
    else:
        op.tx_nonce = None  # node chưa thấy: kiểm khi thấy (refresh)
    old = op.tx_hash
    op.tx_hash = tx_hash
    if op.submitted_at is None or replacing:
        op.submitted_at = now
    _set(db, op, "SUBMITTED", now, audit_result="ok", detail=f"thay {old}" if old else None)
    try:
        db.commit()
    except IntegrityError as e:  # hai request cùng hash song song
        db.rollback()
        raise OperationError(409, "Giao dịch này đã gắn với một operation khác (TX3)") from e
    return refresh(db, chain, settings, op, now)


def cancel(db: Session, op: Operation, now: Optional[datetime] = None) -> Operation:
    """Người dùng từ chối ký trong MetaMask (§E.4). Chỉ huỷ được khi chưa có tx hash."""
    now = now or utcnow()
    if op.status != "PREPARED":
        raise OperationError(409, f"Operation #{op.id} đang {op.status}, không huỷ được", opStatus=op.status)
    _set(db, op, "CANCELLED", now, audit_result="ok")
    db.commit()
    return op


def get_owned(db: Session, op_id: int, sess: AuthSession) -> Operation:
    """Chỉ chủ operation xem/sửa được; operation của ví khác trả 404 như không tồn tại."""
    op = db.get(Operation, op_id)
    if op is None or op.session_address != sess.address or op.chain_id != sess.chain_id:
        raise OperationError(404, f"Không có operation #{op_id}")
    return op


def list_mine(db: Session, sess: AuthSession, now: Optional[datetime] = None, limit: int = 50) -> list[Operation]:
    now = now or utcnow()
    ops = list(db.scalars(select(Operation).where(Operation.session_address == sess.address,
                                                  Operation.chain_id == sess.chain_id)
                          .order_by(Operation.id.desc()).limit(limit)))
    changed = False
    for op in ops:
        if op.status == "PREPARED" and now >= op.expires_at:
            _set(db, op, "EXPIRED", now)
            changed = True
    if changed:
        db.commit()
    return ops
