"""SIWE + phiên + CSRF (§D.2–D.4). Ký bằng eth_account.sign_message = personal_sign của MetaMask."""
from __future__ import annotations

from datetime import timedelta

import pytest
from eth_account import Account
from eth_account.messages import encode_defunct
from sqlalchemy import select

from depegguard.domain.constants import PUBLISHER_ROLE
from depegguard.services import auth as auth_service
from depegguard.store.db import make_engine, make_sessionmaker, utcnow
from depegguard.store.models import AuditLog, AuthSession

ORIGIN = "http://localhost:5173"
H = {"Origin": ORIGIN}


def sign(acct, message: str) -> str:
    return "0x" + acct.sign_message(encode_defunct(text=message)).signature.hex().removeprefix("0x")


def nonce(client, acct, chain_id, **kw):
    return client.post("/api/auth/nonce", json={"address": acct.address, "chainId": chain_id}, headers=H, **kw)


def login(client, acct, chain_id):
    n = nonce(client, acct, chain_id).json()
    return client.post("/api/auth/verify", json={"nonceId": n["nonceId"], "signature": sign(acct, n["message"])},
                       headers=H)


@pytest.fixture
def acct():
    return Account.create()


@pytest.fixture
def cid(tester):
    return tester.chain.chain_id


class Clock:
    def __init__(self):
        self.t = utcnow()

    def __call__(self):
        return self.t


@pytest.fixture
def clock(monkeypatch):
    c = Clock()
    monkeypatch.setattr(auth_service, "utcnow", c)
    return c


def db_rows(settings, model):
    engine = make_engine(settings.database_url)
    with make_sessionmaker(engine)() as db:
        rows = db.scalars(select(model)).all()
    engine.dispose()
    return rows


# --- luồng chính ------------------------------------------------------------------------------------

def test_message_matches_d2_template(client, acct, cid):
    r = nonce(client, acct, cid)
    assert r.status_code == 200
    m = r.json()["message"].split("\n")
    assert m[0] == "localhost:5173 wants you to sign in with your Ethereum account:"
    assert m[1] == acct.address and m[2] == ""
    assert m[3] == auth_service.STATEMENT and m[3].isascii()
    assert m[5:8] == [f"URI: {ORIGIN}/login", "Version: 1", f"Chain ID: {cid}"]
    assert m[8].startswith("Nonce: ") and len(m[8].removeprefix("Nonce: ")) == 32   # 128 bit hex
    assert m[9].startswith("Issued At: ") and m[10].startswith("Expiration Time: ")


def test_login_me_logout(client, acct, cid, tester, settings):
    r = login(client, acct, cid)
    assert r.status_code == 200
    body = r.json()
    assert body["address"] == acct.address and body["chainId"] == cid and len(body["csrfToken"]) >= 40
    cookie = r.headers["set-cookie"]
    assert "dg_session=" in cookie and "HttpOnly" in cookie and "Path=/api" in cookie and "samesite=lax" in cookie.lower()

    # Role đọc trực tiếp on-chain mỗi request, không lưu trong phiên
    me = client.get("/api/auth/me").json()
    assert me["roles"]["registry"] == {"DEFAULT_ADMIN_ROLE": False, "PUBLISHER_ROLE": False, "VERIFIER_ROLE": False}
    assert me["roles"]["certificate"] == {"DEFAULT_ADMIN_ROLE": False, "MINTER_ROLE": False}
    tester.registry.functions.grantRole(PUBLISHER_ROLE, acct.address).transact({"from": tester.admin})
    assert client.get("/api/auth/me").json()["roles"]["registry"]["PUBLISHER_ROLE"] is True
    tester.registry.functions.revokeRole(PUBLISHER_ROLE, acct.address).transact({"from": tester.admin})
    assert client.get("/api/auth/me").json()["roles"]["registry"]["PUBLISHER_ROLE"] is False  # thu hồi: hiệu lực ngay

    # DB chỉ giữ sha256 của token cookie
    token = client.cookies.get("dg_session")
    assert [s.id for s in db_rows(settings, AuthSession)] != [token]

    r = client.post("/api/auth/logout", headers={**H, "X-CSRF-Token": body["csrfToken"]})
    assert r.status_code == 204
    assert client.get("/api/auth/me").status_code == 401
    acts = [(a.action, a.result) for a in db_rows(settings, AuditLog)]
    assert ("auth.verify", "ok") in acts and ("auth.logout", "ok") in acts


def test_me_requires_session(client):
    assert client.get("/api/auth/me").status_code == 401
    client.cookies.set("dg_session", "khong-phai-token-that", path="/api")
    assert client.get("/api/auth/me").status_code == 401


# --- tấn công vào bước xác minh ----------------------------------------------------------------------

def test_replay_same_signature_rejected(client, acct, cid):
    n = nonce(client, acct, cid).json()
    payload = {"nonceId": n["nonceId"], "signature": sign(acct, n["message"])}
    assert client.post("/api/auth/verify", json=payload, headers=H).status_code == 200
    assert client.post("/api/auth/verify", json=payload, headers=H).status_code == 401  # nonce dùng một lần


def test_wrong_signer_rejected_and_nonce_burned(client, acct, cid, settings):
    n = nonce(client, acct, cid).json()
    other = Account.create()
    r = client.post("/api/auth/verify", json={"nonceId": n["nonceId"], "signature": sign(other, n["message"])}, headers=H)
    assert r.status_code == 401
    # thử lại bằng chữ ký đúng cũng không được: mỗi thông điệp chỉ thử một lần
    r = client.post("/api/auth/verify", json={"nonceId": n["nonceId"], "signature": sign(acct, n["message"])}, headers=H)
    assert r.status_code == 401
    assert ("auth.verify", "denied") in [(a.action, a.result) for a in db_rows(settings, AuditLog)]


def test_signature_of_tampered_message_rejected(client, acct, cid):
    """Ký một thông điệp khác (vd đổi domain) với cùng nonceId: server xác minh theo bản lưu nguyên văn."""
    n = nonce(client, acct, cid).json()
    fake = n["message"].replace("localhost:5173", "evil.example")
    r = client.post("/api/auth/verify", json={"nonceId": n["nonceId"], "signature": sign(acct, fake)}, headers=H)
    assert r.status_code == 401


@pytest.mark.parametrize("sig", ["0x", "0x1234", "khong-phai-hex", "0x" + "00" * 65])
def test_garbage_signature(client, acct, cid, sig):
    n = nonce(client, acct, cid).json()
    assert client.post("/api/auth/verify", json={"nonceId": n["nonceId"], "signature": sig}, headers=H).status_code == 401


def test_unknown_nonce_id(client):
    r = client.post("/api/auth/verify", json={"nonceId": "00" * 16, "signature": "0x00"}, headers=H)
    assert r.status_code == 401


def test_expired_message_rejected(client, acct, cid, clock):
    n = nonce(client, acct, cid).json()
    clock.t += timedelta(minutes=5)
    r = client.post("/api/auth/verify", json={"nonceId": n["nonceId"], "signature": sign(acct, n["message"])}, headers=H)
    assert r.status_code == 401


# --- kiểm đầu vào bước xin thông điệp ---------------------------------------------------------------

def test_address_must_be_eip55(client, acct, cid):
    for bad in (acct.address.lower(), acct.address[:-1], "0xabc"):
        r = client.post("/api/auth/nonce", json={"address": bad, "chainId": cid}, headers=H)
        assert r.status_code == 400 and "EIP-55" in r.json()["detail"]


def test_chain_must_match_config(client, acct):
    r = client.post("/api/auth/nonce", json={"address": acct.address, "chainId": 1}, headers=H)
    assert r.status_code == 400


def test_login_csrf_protections(client, acct, cid):
    """Trước đăng nhập: bắt buộc Origin hợp lệ và body JSON."""
    body = {"address": acct.address, "chainId": cid}
    assert client.post("/api/auth/nonce", json=body).status_code == 403                                   # thiếu Origin
    assert client.post("/api/auth/nonce", json=body, headers={"Origin": "https://evil.example"}).status_code == 403
    r = client.post("/api/auth/nonce", data=body, headers=H)                                               # form
    assert r.status_code == 415


def test_pending_nonce_cap_per_address(client, acct, cid, settings):
    for _ in range(settings.auth_max_pending_nonces):
        assert nonce(client, acct, cid).status_code == 200
    assert nonce(client, acct, cid).status_code == 429
    assert nonce(client, Account.create(), cid).status_code == 200  # ví khác không bị ảnh hưởng


def test_rate_limit_per_ip(client, cid, settings):
    codes = [nonce(client, Account.create(), cid).status_code for _ in range(settings.auth_nonce_per_minute + 1)]
    assert codes[:-1] == [200] * settings.auth_nonce_per_minute and codes[-1] == 429


def test_expired_nonces_are_cleaned(client, acct, cid, clock, settings):
    from depegguard.store.models import AuthNonce
    nonce(client, acct, cid)
    clock.t += timedelta(minutes=6)
    nonce(client, acct, cid)  # lần xin sau dọn bản đã hết hạn
    assert len(db_rows(settings, AuthNonce)) == 1


# --- phiên và CSRF sau đăng nhập --------------------------------------------------------------------

def test_logout_requires_csrf_and_origin(client, acct, cid):
    csrf = login(client, acct, cid).json()["csrfToken"]
    assert client.post("/api/auth/logout", headers=H).status_code == 403                                   # thiếu token
    assert client.post("/api/auth/logout", headers={**H, "X-CSRF-Token": "sai"}).status_code == 403
    assert client.post("/api/auth/logout", headers={"X-CSRF-Token": csrf}).status_code == 403              # thiếu Origin
    assert client.post("/api/auth/logout", headers={"Origin": "https://evil.example", "X-CSRF-Token": csrf}).status_code == 403
    assert client.get("/api/auth/me").status_code == 200                                                    # vẫn đăng nhập


def test_session_idle_and_absolute_expiry(client, acct, cid, clock):
    assert login(client, acct, cid).status_code == 200
    clock.t += timedelta(minutes=29)
    assert client.get("/api/auth/me").status_code == 200        # dùng trong 30 phút: gia hạn mốc idle
    clock.t += timedelta(minutes=29)
    assert client.get("/api/auth/me").status_code == 200
    clock.t += timedelta(minutes=31)
    assert client.get("/api/auth/me").status_code == 401        # bỏ quá 30 phút

    assert login(client, acct, cid).status_code == 200
    for _ in range(17):                                          # dùng đều đặn vẫn hết sau 8 giờ
        clock.t += timedelta(minutes=29)
    assert client.get("/api/auth/me").status_code == 401


def test_new_login_revokes_old_session(client, acct, cid, settings):
    """Chống cố định phiên: đăng nhập lại luôn cấp id mới và huỷ phiên cũ."""
    login(client, acct, cid)
    old = client.cookies.get("dg_session")
    login(client, acct, cid)
    new = client.cookies.get("dg_session")
    assert new != old
    assert sum(s.revoked_at is not None for s in db_rows(settings, AuthSession)) == 1
    client.cookies.clear()
    client.cookies.set("dg_session", old, path="/api")
    assert client.get("/api/auth/me").status_code == 401


def test_me_fails_closed_when_rpc_down(settings, acct):
    """Đăng nhập không cần RPC; nhưng /me phải đọc role on-chain, RPC chết thì 503 (không đoán role)."""
    from fastapi.testclient import TestClient

    from depegguard.main import create_app

    s = settings.model_copy(update={"rpc_url": "http://127.0.0.1:9", "rpc_timeout_s": 2})
    with TestClient(create_app(s)) as c:
        assert login(c, acct, s.chain_id).status_code == 200
        assert c.get("/api/auth/me").status_code == 503
