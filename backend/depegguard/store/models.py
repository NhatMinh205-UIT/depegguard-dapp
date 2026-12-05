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
