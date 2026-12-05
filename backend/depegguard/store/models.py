"""Model SQLAlchemy. Thêm bảng mới ở đây rồi tạo migration: cd backend && alembic revision --autogenerate -m "..."

Các bảng theo §I.8 sẽ thêm dần: auth_nonce, session (T3, SIWE), evidence_bundle (T4), operation (T1).
"""
from __future__ import annotations

from datetime import datetime
from typing import Optional

from sqlalchemy import CheckConstraint, DateTime, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from depegguard.store.db import Base, utcnow

AUDIT_RESULTS = ("ok", "denied", "error", "mismatch")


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
