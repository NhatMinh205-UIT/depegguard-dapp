"""Model SQLAlchemy. Thêm bảng mới ở đây rồi tạo migration: cd backend && alembic revision --autogenerate -m "..."

Các bảng theo §I.8 sẽ thêm dần: auth_nonce, session (T3, SIWE), evidence_bundle (T4), operation (T1).
"""
from __future__ import annotations

from datetime import datetime
from typing import Optional

from sqlalchemy import JSON, CheckConstraint, DateTime, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from depegguard.store.db import Base, utcnow

AUDIT_RESULTS = ("ok", "denied", "error", "mismatch")
# Vòng đời operation §E.2. PREPARED gộp luôn "đang chờ ví" (frontend không báo riêng lúc mở MetaMask).
OPERATION_STATUSES = ("PREPARED", "SUBMITTED", "CONFIRMING", "SUCCEEDED", "FAILED", "CANCELLED", "EXPIRED", "STALE")
OPERATION_KINDS = ("publish", "attest", "mint", "transfer", "grantRole", "revokeRole", "renounceRole")
BUNDLE_STATUSES = ("PINNING", "PINNED", "PIN_FAILED", "PUBLISHED")

class AuthNonce(Base):
    """Thông điệp SIWE đã phát (§D.2). Lưu NGUYÊN VĂN để xác minh đúng thứ người dùng đã ký; dùng một lần."""

    __tablename__ = "auth_nonce"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)        # nonceId: 128 bit ngẫu nhiên, không tuần tự
    address: Mapped[str] = mapped_column(String(42), nullable=False, index=True)  # EIP-55
    chain_id: Mapped[int] = mapped_column(Integer, nullable=False)
    nonce: Mapped[str] = mapped_column(String(64), nullable=False)       # giá trị Nonce trong thông điệp
    message: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    used_at: Mapped[Optional[datetime]] = mapped_column(DateTime)        # đặt đúng một lần


class AuthSession(Base):
    """Phiên đăng nhập phía server (§C7). Cột id là sha256 của token trong cookie: lộ DB không lộ phiên."""

    __tablename__ = "session"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    address: Mapped[str] = mapped_column(String(42), nullable=False, index=True)
    chain_id: Mapped[int] = mapped_column(Integer, nullable=False)
    csrf_token: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)
    idle_expires_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    revoked_at: Mapped[Optional[datetime]] = mapped_column(DateTime)


class Operation(Base):
    """Một giao dịch backend đã dựng cho ví trong phiên ký (§E, §I.8). Không chứa khoá, không chứa role.

    expected_* là thứ duy nhất được chấp nhận khi client gửi tx hash (§E.3): đúng chain, đúng ví, đúng contract,
    đúng từng byte calldata, value = 0. tx_hash UNIQUE: một giao dịch chỉ hoàn thành một operation (TX3)."""

    __tablename__ = "operation"
    __table_args__ = (
        CheckConstraint(f"status IN {OPERATION_STATUSES}", name="status"),
        CheckConstraint(f"kind IN {OPERATION_KINDS}", name="kind"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    kind: Mapped[str] = mapped_column(String(16), nullable=False)
    session_address: Mapped[str] = mapped_column(String(42), nullable=False, index=True)  # = expected_from
    chain_id: Mapped[int] = mapped_column(Integer, nullable=False)
    contract: Mapped[str] = mapped_column(String(32), nullable=False)          # DepegRegistry | DepegEventCertificate
    business_key: Mapped[str] = mapped_column(String(200), nullable=False, index=True)  # chống làm trùng (§E.4)
    params: Mapped[dict] = mapped_column(JSON, nullable=False)                  # tham số do backend xác định
    expected_to: Mapped[str] = mapped_column(String(42), nullable=False)
    expected_data: Mapped[str] = mapped_column(Text, nullable=False)
    expected_value: Mapped[str] = mapped_column(String(78), nullable=False, default="0")
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="PREPARED")
    tx_hash: Mapped[Optional[str]] = mapped_column(String(66), unique=True)
    tx_nonce: Mapped[Optional[int]] = mapped_column(Integer)                    # để đối soát tx bị huỷ/thay (§E.4)
    block_number: Mapped[Optional[int]] = mapped_column(Integer)
    confirmations: Mapped[Optional[int]] = mapped_column(Integer)
    result: Mapped[Optional[dict]] = mapped_column(JSON)
    error: Mapped[Optional[str]] = mapped_column(Text)
    bundle_id: Mapped[Optional[int]] = mapped_column(Integer)                   # evidence_bundle (T4), chưa dùng
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    submitted_at: Mapped[Optional[datetime]] = mapped_column(DateTime)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)

class EvidenceBundle(Base):
    """Gói bằng chứng của một cảnh báo (§F.3, §I.8): mã hoá, ghim IPFS, manifest v2.

    Một gói cho mỗi (local_id, chain_id, registry): đã PINNED thì dùng lại, không mã hoá lại
    (CID ổn định). Không chứa khoá AES, không chứa khoá RSA, chỉ keyId."""

    __tablename__ = "evidence_bundle"
    __table_args__ = (
        UniqueConstraint("local_id", "chain_id", "registry_address", name="uq_bundle_alert"),
        CheckConstraint(f"status IN {BUNDLE_STATUSES}", name="status"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    local_id: Mapped[int] = mapped_column(Integer, nullable=False)              # localId trong alerts.json
    chain_id: Mapped[int] = mapped_column(Integer, nullable=False)
    registry_address: Mapped[str] = mapped_column(String(42), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="PINNING")
    manifest_cid: Mapped[Optional[str]] = mapped_column(String(100))            # <= MAX_CID_LENGTH của Registry (RB10)
    files: Mapped[Optional[list]] = mapped_column(JSON)                         # [{name, cid, sha256Plain, sha256Enc}]
    key_ids: Mapped[Optional[list]] = mapped_column(JSON)                       # [keyId vault, keyId recovery]
    alert_id: Mapped[Optional[int]] = mapped_column(Integer)                    # gắn sau khi publish xong
    error: Mapped[Optional[str]] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)

class AuditLog(Base):
    """Nhật ký truy cập, chỉ thêm (không sửa, không xoá)."""

    __tablename__ = "audit_log"
    __table_args__ = (CheckConstraint(f"result IN {AUDIT_RESULTS}", name="result"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    ts: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)
    address: Mapped[Optional[str]] = mapped_column(String(42))
    action: Mapped[str] = mapped_column(String(64), nullable=False)
    resource: Mapped[Optional[str]] = mapped_column(String(256))
    result: Mapped[str] = mapped_column(String(16), nullable=False)
    operation_id: Mapped[Optional[int]] = mapped_column(Integer)
    detail: Mapped[Optional[str]] = mapped_column(Text)
