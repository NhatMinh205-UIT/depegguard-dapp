from __future__ import annotations

from typing import Optional

from sqlalchemy.orm import Session

from depegguard.store.models import AUDIT_RESULTS, AuditLog


def record(db: Session, *, action: str, result: str, address: Optional[str] = None,
           resource: Optional[str] = None, detail: Optional[str] = None,
           operation_id: Optional[int] = None) -> AuditLog:
    """Thêm một dòng nhật ký vào phiên DB hiện tại (người gọi tự commit cùng giao dịch nghiệp vụ)."""
    if result not in AUDIT_RESULTS:
        raise ValueError(f"result phải thuộc {AUDIT_RESULTS}")
    row = AuditLog(action=action, result=result, address=address, resource=resource, detail=detail,
                   operation_id=operation_id)
    db.add(row)
    return row
