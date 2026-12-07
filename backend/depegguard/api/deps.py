"""Dependency dùng chung cho router: settings, DB, chuỗi, phiên SIWE, CSRF/Origin, require_role (RBAC on-chain)."""
from __future__ import annotations

import hmac
from typing import Iterator

from fastapi import Depends, HTTPException, Request
from sqlalchemy.orm import Session

from depegguard.config import Settings
from depegguard.domain.constants import CERTIFICATE_ROLES, REGISTRY_ROLES
from depegguard.infra.chain import Chain, ChainUnavailable
from depegguard.services import auth as auth_service
from depegguard.store import audit
from depegguard.store.models import AuthSession


def get_settings(request: Request) -> Settings:
    return request.app.state.settings


def get_db(request: Request) -> Iterator[Session]:
    with request.app.state.sessionmaker() as db:
        yield db


SESSION_COOKIE = "dg_session"


def check_origin(request: Request, settings: Settings = Depends(get_settings)) -> None:
    """Header Origin phải có và thuộc danh sách cho phép (chống login CSRF và CSRF, §D.2–D.3)."""
    origin = (request.headers.get("origin") or "").rstrip("/")
    if origin not in settings.allowed_origins:
        raise HTTPException(403, "Origin không được phép")


def require_json(request: Request) -> None:
    """Chỉ nhận body JSON: form HTML của trang lạ không gửi được application/json mà không qua preflight CORS."""
    if request.headers.get("content-type", "").split(";")[0].strip().lower() != "application/json":
        raise HTTPException(415, "Body phải là application/json")


def current_session(request: Request, db: Session = Depends(get_db),
                    settings: Settings = Depends(get_settings)) -> AuthSession:
    sess = auth_service.load_session(db, settings, request.cookies.get(SESSION_COOKIE))
    if sess is None:
        raise HTTPException(401, "Chưa đăng nhập hoặc phiên đã hết hạn")
    return sess


def require_csrf(request: Request, sess: AuthSession = Depends(current_session),
                 _origin: None = Depends(check_origin)) -> AuthSession:
    """Mọi request đổi trạng thái sau đăng nhập: X-CSRF-Token khớp phiên VÀ Origin hợp lệ (§D.3)."""
    if not hmac.compare_digest(request.headers.get("x-csrf-token", ""), sess.csrf_token):
        raise HTTPException(403, "Thiếu hoặc sai X-CSRF-Token")
    return sess


def get_chain(request: Request) -> Chain:
    """Kết nối chuỗi dùng chung cả app; lần đầu kiểm RPC đúng chain cấu hình (fail-closed)."""
    state = request.app.state
    if state.chain is None:
        state.chain = Chain.from_settings(state.settings)
    if not getattr(state, "chain_checked", False):
        state.chain.check_chain_id()
        state.chain_checked = True
    return state.chain


def require_role(role_name: str, contract: str = "registry"):
    """Dependency: ví trong phiên phải giữ `role_name` trên `contract` (registry | certificate), đọc `hasRole`
    trực tiếp từ chuỗi MỖI request (§D.4: thu hồi role on-chain là có hiệu lực ngay). Thiếu: 403 + audit_log denied.
    Tên role sai là lỗi lập trình: báo ngay lúc khai báo route, không đợi tới request."""
    roles = CERTIFICATE_ROLES if contract == "certificate" else REGISTRY_ROLES
    if contract not in ("registry", "certificate") or role_name not in roles:
        raise ValueError(f"require_role: không có {role_name} trên {contract}")
    role = roles[role_name]

    def dependency(sess: AuthSession = Depends(current_session), chain: Chain = Depends(get_chain),
                   db: Session = Depends(get_db)) -> AuthSession:
        if contract == "certificate":
            target = chain.certificate
            if target is None:
                raise ChainUnavailable("Certificate contract chưa sẵn sàng")
        else:
            target = chain.require_registry()
        if not chain.call(target.functions.hasRole, role, sess.address):
            audit.record(db, action="role.check", result="denied", address=sess.address, resource=role_name)
            db.commit()
            raise HTTPException(403, f"Ví {sess.address} không có quyền {role_name}")
        return sess

    return dependency
