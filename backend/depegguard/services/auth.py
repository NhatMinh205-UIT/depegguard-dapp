"""Đăng nhập bằng ví: SIWE (EIP-4361) + phiên phía server. §D.2–D.3 bản kế hoạch.

Thư viện: signinwithethereum 5.1.0 (import `siwe`), đã kiểm với web3 8.0.0. Bốn việc thư viện KHÔNG làm, làm ở đây:
  1. nonce 128 bit tự sinh (generate_nonce() của thư viện chỉ ~101 bit)
  2. ép địa chỉ EIP-55 (thư viện nhận cả địa chỉ viết thường)
  3. đánh dấu nonce đã dùng trong DB, cùng giao dịch với tạo phiên (verify() của thư viện không lưu trạng thái)
  4. verify strict với domain / URI / chain lấy từ cấu hình server, không lấy từ request
Không hỗ trợ ví hợp đồng (EIP-1271): không truyền provider vào verify().
"""
from __future__ import annotations

import hashlib
import secrets
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Optional

from siwe import SiweMessage, VerificationError
from sqlalchemy import delete, func, select, update
from sqlalchemy.orm import Session
from web3 import Web3

from depegguard.config import Settings
from depegguard.store import audit
from depegguard.store.db import utcnow
from depegguard.store.models import AuthNonce, AuthSession

STATEMENT = "Sign in to DepegGuard. This request will not trigger a blockchain transaction or cost any gas."


class AuthError(Exception):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status, self.message = status, message


@dataclass
class IssuedNonce:
    nonce_id: str
    message: str
    expires_at: datetime


@dataclass
class LoginResult:
    token: str            # giá trị cookie dg_session (chỉ trả về một lần, DB chỉ giữ sha256)
    session: AuthSession


def _iso(d: datetime) -> str:
    return d.strftime("%Y-%m-%dT%H:%M:%SZ")


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def strict_address(address: str) -> str:
    """Chỉ nhận địa chỉ EIP-55 đúng checksum (ví MetaMask/wagmi luôn trả dạng này)."""
    if not isinstance(address, str) or not Web3.is_address(address) or Web3.to_checksum_address(address) != address:
        raise AuthError(400, "Địa chỉ ví phải ở dạng EIP-55 (có checksum chữ hoa/thường)")
    return address


def siwe_uri(settings: Settings) -> str:
    return f"{settings.app_origin.rstrip('/')}/login"


def issue_nonce(db: Session, settings: Settings, *, address: str, chain_id: int,
                now: Optional[datetime] = None) -> IssuedNonce:
    """POST /api/auth/nonce: tạo thông điệp SIWE, lưu nguyên văn."""
    now = now or utcnow()
    address = strict_address(address)
    if chain_id != settings.chain_id:
        raise AuthError(400, f"Chain {chain_id} không được hỗ trợ (cấu hình: {settings.chain_id})")

    db.execute(delete(AuthNonce).where(AuthNonce.expires_at <= now))  # dọn nonce hết hạn
    pending = db.scalar(select(func.count()).select_from(AuthNonce).where(
        AuthNonce.address == address, AuthNonce.chain_id == chain_id,
        AuthNonce.used_at.is_(None), AuthNonce.expires_at > now))
    if pending >= settings.auth_max_pending_nonces:
        db.commit()
        raise AuthError(429, "Quá nhiều yêu cầu đăng nhập đang chờ cho ví này, thử lại sau vài phút")

    expires = now + timedelta(seconds=settings.auth_nonce_ttl_s)
    nonce = secrets.token_hex(16)  # 128 bit, 32 ký tự [0-9a-f] (EIP-4361: ≥ 8 ký tự chữ số)
    message = SiweMessage(
        domain=settings.app_domain, address=address, statement=STATEMENT, uri=siwe_uri(settings), version="1",
        chain_id=chain_id, nonce=nonce, issued_at=_iso(now), expiration_time=_iso(expires),
    ).prepare_message()
    row = AuthNonce(id=secrets.token_hex(16), address=address, chain_id=chain_id, nonce=nonce, message=message,
                    created_at=now, expires_at=expires)
    db.add(row)
    db.commit()
    return IssuedNonce(row.id, message, expires)


def verify_login(db: Session, settings: Settings, *, nonce_id: str, signature: str,
                 old_token: Optional[str] = None, now: Optional[datetime] = None) -> LoginResult:
    """POST /api/auth/verify. Nonce bị tiêu thụ ở MỌI lần thử (đúng hay sai): mỗi thông điệp chỉ thử được một lần."""
    now = now or utcnow()
    consumed = db.execute(
        update(AuthNonce)
        .where(AuthNonce.id == nonce_id, AuthNonce.used_at.is_(None), AuthNonce.expires_at > now)
        .values(used_at=now)
    ).rowcount
    if consumed != 1:  # không có, đã dùng, hoặc hết hạn; UPDATE có điều kiện nên hai request song song chỉ một cái qua
        audit.record(db, action="auth.verify", result="denied", resource=f"nonce:{str(nonce_id)[:32]}",
                     detail="nonce không hợp lệ, đã dùng hoặc hết hạn")
        db.commit()
        raise AuthError(401, "Thông điệp đăng nhập không còn hiệu lực, hãy xin thông điệp mới")

    row = db.get(AuthNonce, nonce_id)
    try:
        msg = SiweMessage.from_message(row.message)
        msg.verify(signature, domain=settings.app_domain, uri=siwe_uri(settings), chain_id=row.chain_id,
                   nonce=row.nonce, timestamp=now.replace(tzinfo=UTC), strict=True)
        if msg.address != row.address:  # thông điệp lưu trong DB đã có địa chỉ; kiểm thêm cho chắc
            raise VerificationError("address mismatch")
    except (VerificationError, ValueError) as e:
        audit.record(db, action="auth.verify", result="denied", address=row.address,
                     resource=f"nonce:{nonce_id}", detail=type(e).__name__)
        db.commit()
        raise AuthError(401, "Chữ ký không hợp lệ cho thông điệp này") from e

    if old_token:  # chống cố định phiên: phiên cũ (nếu có) bị huỷ, luôn cấp id mới
        db.execute(update(AuthSession).where(AuthSession.id == _hash(old_token), AuthSession.revoked_at.is_(None))
                   .values(revoked_at=now))
    token = secrets.token_urlsafe(32)  # 256 bit
    sess = AuthSession(
        id=_hash(token), address=row.address, chain_id=row.chain_id, csrf_token=secrets.token_urlsafe(32),
        created_at=now, idle_expires_at=now + timedelta(seconds=settings.session_idle_s),
        expires_at=now + timedelta(seconds=settings.session_ttl_s),
    )
    db.add(sess)
    audit.record(db, action="auth.verify", result="ok", address=row.address, resource=f"nonce:{nonce_id}")
    db.commit()  # đánh dấu nonce + tạo phiên + nhật ký: cùng một giao dịch DB
    return LoginResult(token, sess)


def load_session(db: Session, settings: Settings, token: Optional[str],
                 now: Optional[datetime] = None) -> Optional[AuthSession]:
    """Phiên còn hiệu lực theo cookie, hoặc None. Mỗi lần dùng gia hạn mốc idle (không vượt mốc tuyệt đối)."""
    if not token:
        return None
    now = now or utcnow()
    sess = db.get(AuthSession, _hash(token))
    if sess is None or sess.revoked_at is not None or sess.expires_at <= now or sess.idle_expires_at <= now:
        return None
    sess.idle_expires_at = min(now + timedelta(seconds=settings.session_idle_s), sess.expires_at)
    db.commit()
    return sess


def logout(db: Session, sess: AuthSession, now: Optional[datetime] = None) -> None:
    sess.revoked_at = now or utcnow()
    audit.record(db, action="auth.logout", result="ok", address=sess.address)
    db.commit()
