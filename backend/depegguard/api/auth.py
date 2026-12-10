"""/api/auth: đăng nhập bằng ví (SIWE), phiên, đăng xuất, ai đang đăng nhập + role đọc trực tiếp on-chain."""
from __future__ import annotations

import threading
import time
from collections import defaultdict, deque
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from depegguard.api.deps import (
    SESSION_COOKIE, check_origin, current_session, get_chain, get_db, get_settings, require_csrf, require_json,
)
from depegguard.config import Settings
from depegguard.domain.constants import CERTIFICATE_ROLES, REGISTRY_ROLES
from depegguard.infra.chain import Chain
from depegguard.services import auth as auth_service
from depegguard.store.models import AuthSession

router = APIRouter(prefix="/auth", tags=["auth"])


class NonceIn(BaseModel):
    address: str = Field(description="Địa chỉ ví EIP-55", examples=["0x70997970C51812dc3A010C7d01b50e0d17dc79C8"])
    chainId: int = Field(examples=[31337])


class NonceOut(BaseModel):
    nonceId: str
    message: str = Field(description="Thông điệp EIP-4361; frontend ký nguyên văn bằng personal_sign")
    expiresAt: datetime


class VerifyIn(BaseModel):
    nonceId: str = Field(max_length=64)
    signature: str = Field(max_length=300, description="Chữ ký hex 0x… từ ví")


class SessionOut(BaseModel):
    address: str
    chainId: int
    csrfToken: str = Field(description="Gửi lại trong header X-CSRF-Token cho mọi request đổi trạng thái")


class MeOut(SessionOut):
    roles: dict[str, Optional[dict[str, bool]]] = Field(
        description="Hai sổ quyền đọc trực tiếp hasRole on-chain; null nếu chưa cấu hình contract đó")


class _RateLimit:
    """Giới hạn số lần xin thông điệp theo IP trong 60 giây (chống spam làm đầy DB)."""

    def __init__(self):
        self._hits: dict[str, deque] = defaultdict(deque)
        self._lock = threading.Lock()

    def hit(self, key: str, limit: int) -> bool:
        now = time.monotonic()
        with self._lock:
            q = self._hits[key]
            while q and now - q[0] > 60:
                q.popleft()
            if len(q) >= limit:
                return False
            q.append(now)
            return True


def _raise(e: auth_service.AuthError):
    raise HTTPException(e.status, e.message) from e


@router.post("/nonce", response_model=NonceOut, dependencies=[Depends(require_json), Depends(check_origin)],
             summary="Xin thông điệp SIWE để ký (hết hạn sau 5 phút, dùng một lần)")
def post_nonce(body: NonceIn, request: Request, db: Session = Depends(get_db),
               settings: Settings = Depends(get_settings)) -> NonceOut:
    limiter = getattr(request.app.state, "auth_rate_limit", None)
    if limiter is None:
        limiter = request.app.state.auth_rate_limit = _RateLimit()
    ip = request.client.host if request.client else "?"
    if not limiter.hit(ip, settings.auth_nonce_per_minute):
        raise HTTPException(429, "Quá nhiều yêu cầu, thử lại sau một phút")
    try:
        n = auth_service.issue_nonce(db, settings, address=body.address, chain_id=body.chainId)
    except auth_service.AuthError as e:
        _raise(e)
    return NonceOut(nonceId=n.nonce_id, message=n.message, expiresAt=n.expires_at)


@router.post("/verify", response_model=SessionOut, dependencies=[Depends(require_json), Depends(check_origin)],
             summary="Gửi chữ ký; đúng thì tạo phiên (cookie dg_session HttpOnly)")
def post_verify(body: VerifyIn, request: Request, response: Response, db: Session = Depends(get_db),
                settings: Settings = Depends(get_settings)) -> SessionOut:
    try:
        res = auth_service.verify_login(db, settings, nonce_id=body.nonceId, signature=body.signature,
                                        old_token=request.cookies.get(SESSION_COOKIE))
    except auth_service.AuthError as e:
        _raise(e)
    response.set_cookie(SESSION_COOKIE, res.token, max_age=settings.session_ttl_s, path="/api", httponly=True,
                        samesite="lax", secure=settings.cookie_secure)
    s = res.session
    return SessionOut(address=s.address, chainId=s.chain_id, csrfToken=s.csrf_token)


@router.post("/logout", status_code=204, summary="Huỷ phiên hiện tại (cần X-CSRF-Token)")
def post_logout(sess: AuthSession = Depends(require_csrf), db: Session = Depends(get_db),
                settings: Settings = Depends(get_settings)) -> Response:
    auth_service.logout(db, sess)
    out = Response(status_code=204)
    out.delete_cookie(SESSION_COOKIE, path="/api", httponly=True, samesite="lax", secure=settings.cookie_secure)
    return out


@router.get("/me", response_model=MeOut, summary="Ví đang đăng nhập và role hiện tại (đọc hasRole trực tiếp)")
def get_me(sess: AuthSession = Depends(current_session), chain: Chain = Depends(get_chain)) -> MeOut:
    """Role KHÔNG lưu trong phiên: thu hồi role on-chain có hiệu lực ngay request sau. RPC lỗi thì 503 (§D.4)."""
    def ledger(contract, roles):
        if contract is None:
            return None
        return {name: bool(chain.call(contract.functions.hasRole, rid, sess.address)) for name, rid in roles.items()}

    return MeOut(address=sess.address, chainId=sess.chain_id, csrfToken=sess.csrf_token,
                 roles={"registry": ledger(chain.require_registry(), REGISTRY_ROLES),
                        "certificate": ledger(chain.certificate, CERTIFICATE_ROLES)})
