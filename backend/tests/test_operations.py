"""API dựng giao dịch (§E, §I.9): T-OP-*, T-OP-VERIFY-*, T-OP-REPLAY, T-OP-REORG, T-GUARD.

Ví người dùng là khoá eth_account tạo mới (như MetaMask): đăng nhập SIWE, tự ký giao dịch từ {to, data, value}
backend trả về, gửi raw tx lên eth-tester, rồi gửi tx hash về backend. Contract thật (Registry v2, Certificate v2).
"""
from __future__ import annotations

from datetime import timedelta

import pytest
from eth_account import Account
from eth_account.messages import encode_defunct
from fastapi.testclient import TestClient
from sqlalchemy import select

from depegguard.domain.constants import MINTER_ROLE, PUBLISHER_ROLE, VERIFIER_ROLE
from depegguard.domain.samples import load_samples
from depegguard.main import create_app
from depegguard.services import operations as ops_svc
from depegguard.store.db import make_engine, make_sessionmaker, utcnow
from depegguard.store.models import AuditLog, Operation

ORIGIN = "http://localhost:5173"
CID = "bafybeigdyrztktx5b5m2y4sogf2hf5uq3k5knv5c4dqgkbtq7ltkv5yq3q"   # dạng CIDv1 hợp lệ
CID2 = "bafybeihkoviema7g3gxyt6la7vd5ho32ictqbilu3wnlo3rs7ewhnp7lly"
SAMPLES = {r["localId"]: r for r in load_samples(__import__("pathlib").Path(__file__).resolve().parents[2])["alerts"]}
CONFIRMED_ROW, NODEPEG_ROW = 0, 7   # UST 24h −104 bps (ConfirmedDepeg); UST 6h −51 bps (NoDepeg)


class Clock:
    def __init__(self):
        self.t = utcnow()

    def __call__(self):
        return self.t


@pytest.fixture
def clock(monkeypatch):
    c = Clock()
    monkeypatch.setattr(ops_svc, "utcnow", c)
    return c


class Env:
    """Ba ví nghiệp vụ mới (publisher, verifier, minter), ví không role (stranger), admin của eth-tester."""

    def __init__(self, tester, settings, *, fake_pinner: bool = True):
        self.tester, self.w3, self.settings = tester, tester.w3, settings
        self.pinned: list[dict] = []
        self.app = create_app(settings, chain=tester.chain)
        if fake_pinner:   # False: giữ hàm ghim thật do create_app gắn (test_mint_ipfs.py)
            self.app.state.metadata_pinner = self._pin
        self.pub, self.ver, self.mint, self.stranger = (Account.create() for _ in range(4))
        for a in (self.pub, self.ver, self.mint, self.stranger):
            self.w3.eth.send_transaction({"from": tester.admin, "to": a.address, "value": 10**18})
        reg, cert = tester.registry, tester.certificate
        reg.functions.grantRole(PUBLISHER_ROLE, self.pub.address).transact({"from": tester.admin})
        reg.functions.grantRole(VERIFIER_ROLE, self.ver.address).transact({"from": tester.admin})
        cert.functions.grantRole(MINTER_ROLE, self.mint.address).transact({"from": tester.admin})
        self._clients: list[TestClient] = []

    def _pin(self, metadata: dict) -> str:
        self.pinned.append(metadata)
        return f"ipfs://bafy-metadata-{len(self.pinned)}"

    def login(self, acct) -> TestClient:
        c = TestClient(self.app)
        c.__enter__()
        self._clients.append(c)
        n = c.post("/api/auth/nonce", json={"address": acct.address, "chainId": self.settings.chain_id},
                   headers={"Origin": ORIGIN}).json()
        sig = "0x" + acct.sign_message(encode_defunct(text=n["message"])).signature.hex().removeprefix("0x")
        r = c.post("/api/auth/verify", json={"nonceId": n["nonceId"], "signature": sig}, headers={"Origin": ORIGIN})
        assert r.status_code == 200, r.text
        c.headers.update({"Origin": ORIGIN, "X-CSRF-Token": r.json()["csrfToken"]})
        return c

    def close(self):
        for c in self._clients:
            c.__exit__(None, None, None)

    def sign_send(self, acct, prepared: dict, *, value: int = 0, to: str | None = None, data: str | None = None,
                  gas: int = 1_500_000) -> str:
        """Như MetaMask: ký đúng {to, data, value} rồi phát. Tham số phụ để giả lập tx không khớp."""
        tx = {"to": to or prepared["to"], "data": data or prepared["data"], "value": value,
              "chainId": self.w3.eth.chain_id, "nonce": self.w3.eth.get_transaction_count(acct.address, "pending"),
              "gas": gas, "maxFeePerGas": 2 * 10**9, "maxPriorityFeePerGas": 10**9}   # EIP-1559 như MetaMask
        raw = acct.sign_transaction(tx).raw_transaction
        return self.w3.to_hex(self.w3.eth.send_raw_transaction(raw))

    def rows(self, model):
        engine = make_engine(self.settings.database_url)
        with make_sessionmaker(engine)() as db:
            out = db.scalars(select(model)).all()
        engine.dispose()
        return out


@pytest.fixture
def env(tester, settings):
    # Các test ở đây kiểm vòng đời operation với CID do client gửi; publish lấy CID từ gói bằng chứng
    # (bắt buộc trên chain thật) được kiểm riêng ở test_publish_evidence.py
    e = Env(tester, settings.model_copy(update={"confirmations": 1, "evidence_bundle_required": False}))
    yield e
    e.close()


def prepare(c, **body):
    return c.post("/api/operations", json=body)


def run(env, c, acct, **body) -> dict:
    """prepare -> ký -> submit; trả trạng thái operation."""
    r = prepare(c, **body)
    assert r.status_code == 200, r.text
    h = env.sign_send(acct, r.json())
    s = c.post(f"/api/operations/{r.json()['opId']}/submit", json={"txHash": h})
    assert s.status_code == 200, s.text
    return s.json()


@pytest.fixture
def published(env):
    """Cảnh báo localId 0 (ConfirmedDepeg) và 7 (NoDepeg) đã công bố qua API bằng ví publisher."""
    pc = env.login(env.pub)
    a = run(env, pc, env.pub, kind="publish", localId=CONFIRMED_ROW, evidenceCid=CID)
    b = run(env, pc, env.pub, kind="publish", localId=NODEPEG_ROW, evidenceCid=CID2)
    return pc, a["result"]["alertId"], b["result"]["alertId"]


# --- luồng chính: publish -> attest -> mint -> transfer -------------------------------------------------------------

def test_publish_full_cycle(env):
    c = env.login(env.pub)
    r = prepare(c, kind="publish", localId=CONFIRMED_ROW, evidenceCid=CID)
    assert r.status_code == 200, r.text
    p = r.json()
    row = SAMPLES[CONFIRMED_ROW]
    assert p["to"] == env.tester.registry.address and p["value"] == "0" and p["from"] == env.pub.address
    assert p["chainId"] == env.settings.chain_id and p["status"] == "PREPARED"
    want = env.tester.registry.encode_abi("publishAlert", args=[row["coin"], row["predTs"], row["horizonH"], 0,
                                                                row["scoreE9"], row["thetaE9"], row["devSignedBps"],
                                                                CID])
    assert p["data"] == want.lower()   # calldata đúng từng byte, tham số lấy từ alerts.json
    h = env.sign_send(env.pub, p)
    s = c.post(f"/api/operations/{p['opId']}/submit", json={"txHash": h}).json()
    assert s["status"] == "SUCCEEDED" and s["txHash"] == h and s["confirmations"] >= 1
    alert_id = s["result"]["alertId"]
    a = env.tester.registry.functions.getAlert(alert_id).call()
    assert a[0] == row["coin"] and a[7] == CID and a[10] == env.pub.address
    assert c.get(f"/api/operations/{p['opId']}").json()["status"] == "SUCCEEDED"
    acts = [(x.action, x.result) for x in env.rows(AuditLog) if x.operation_id == p["opId"]]
    assert ("operation.prepare:publish", "ok") in acts and ("operation.succeeded:publish", "ok") in acts


def test_attest_uses_frozen_realized_dev(env, published):
    _, confirmed, nodepeg = published
    c = env.login(env.ver)
    assert prepare(c, kind="attest", alertId=confirmed, realizedDevBps=-9999).status_code == 422   # DATA1
    r = prepare(c, kind="attest", alertId=confirmed)
    assert r.json()["preview"]["realizedDevBps"] == SAMPLES[CONFIRMED_ROW]["realizedDevBps"] == -104
    assert r.json()["preview"]["expectedOutcome"] == "ConfirmedDepeg"
    s = c.post(f"/api/operations/{r.json()['opId']}/submit", json={"txHash": env.sign_send(env.ver, r.json())}).json()
    assert s["status"] == "SUCCEEDED" and s["result"] == {"alertId": confirmed, "outcome": "ConfirmedDepeg",
                                                          "realizedDevBps": -104}
    s2 = run(env, c, env.ver, kind="attest", alertId=nodepeg)
    assert s2["result"]["outcome"] == "NoDepeg" == SAMPLES[NODEPEG_ROW]["expectedOutcome"]
    again = prepare(c, kind="attest", alertId=confirmed)        # đã xác minh: trả kết quả sẵn có (§E.4)
    assert again.status_code == 409 and again.json()["outcome"] == "ConfirmedDepeg"


def test_mint_to_publisher_with_metadata_then_transfer(env, published):
    _, confirmed, nodepeg = published
    vc = env.login(env.ver)
    att = run(env, vc, env.ver, kind="attest", alertId=confirmed)
    run(env, vc, env.ver, kind="attest", alertId=nodepeg)
    mc = env.login(env.mint)
    assert prepare(mc, kind="mint", alertId=nodepeg).status_code == 409             # NC2: NoDepeg không cấp
    r = prepare(mc, kind="mint", alertId=confirmed)
    assert r.status_code == 200, r.text
    assert r.json()["preview"]["to"] == env.pub.address                          # NC8: cấp cho publisher
    meta = {t["trait_type"]: t["value"] for t in env.pinned[-1]["attributes"]}
    assert meta == {"alertId": confirmed, "coin": "UST", "horizonH": 24, "dir": "Down", "outcome": "ConfirmedDepeg",
                    "realizedDevBps": -104, "evidenceCid": CID, "registry": env.tester.registry.address,
                    "chainId": env.settings.chain_id, "attestTx": att["txHash"]}       # EV6
    s = mc.post(f"/api/operations/{r.json()['opId']}/submit",
                json={"txHash": env.sign_send(env.mint, r.json())}).json()
    assert s["status"] == "SUCCEEDED", s
    token = s["result"]["tokenId"]
    cert = env.tester.certificate
    assert cert.functions.ownerOf(token).call() == env.pub.address
    assert cert.functions.tokenURI(token).call() == "ipfs://bafy-metadata-1"
    dup = prepare(mc, kind="mint", alertId=confirmed)
    assert dup.status_code == 409 and dup.json()["tokenId"] == token             # NC3

    sc = env.login(env.stranger)
    assert prepare(sc, kind="transfer", tokenId=token, to=env.stranger.address).status_code == 403   # không phải chủ
    pc = env.login(env.pub)
    t = run(env, pc, env.pub, kind="transfer", tokenId=token, to=env.stranger.address)
    assert t["status"] == "SUCCEEDED" and t["result"]["owner"] == env.stranger.address
    assert cert.functions.ownerOf(token).call() == env.stranger.address


def test_mint_reuses_token_uri_after_cancel(env, published):
    _, confirmed, _ = published
    run(env, env.login(env.ver), env.ver, kind="attest", alertId=confirmed)
    mc = env.login(env.mint)
    first = prepare(mc, kind="mint", alertId=confirmed).json()
    assert mc.post(f"/api/operations/{first['opId']}/cancel").json()["status"] == "CANCELLED"
    second = prepare(mc, kind="mint", alertId=confirmed).json()
    assert len(env.pinned) == 1 and second["preview"]["tokenURI"] == first["preview"]["tokenURI"]   # §E.4


def test_role_grant_revoke_renounce(env):
    admin = Account.create()
    env.w3.eth.send_transaction({"from": env.tester.admin, "to": admin.address, "value": 10**18})
    reg = env.tester.registry
    reg.functions.grantRole(b"\x00" * 32, admin.address).transact({"from": env.tester.admin})
    ac = env.login(admin)
    newbie = Account.create()
    g = run(env, ac, admin, kind="grantRole", contract="registry", role="VERIFIER_ROLE", account=newbie.address)
    assert g["status"] == "SUCCEEDED" and reg.functions.hasRole(VERIFIER_ROLE, newbie.address).call()
    assert prepare(ac, kind="grantRole", contract="registry", role="VERIFIER_ROLE",
                   account=newbie.address).status_code == 409                    # đã có
    rb12 = prepare(ac, kind="grantRole", contract="registry", role="VERIFIER_ROLE", account=env.pub.address)
    assert rb12.status_code == 400 and "RB12" in rb12.json()["detail"]           # custom error đã giải mã
    v = run(env, ac, admin, kind="revokeRole", contract="registry", role="VERIFIER_ROLE", account=newbie.address)
    assert v["status"] == "SUCCEEDED" and not reg.functions.hasRole(VERIFIER_ROLE, newbie.address).call()
    assert prepare(ac, kind="grantRole", contract="certificate", role="MINTER_ROLE",
                   account=newbie.address).status_code == 403                    # ADMIN Registry ≠ ADMIN Certificate
    assert prepare(ac, kind="grantRole", contract="registry", role="DEFAULT_ADMIN_ROLE",
                   account=newbie.address).status_code == 422                    # không chuyển ADMIN qua API
    mc = env.login(env.mint)
    r = run(env, mc, env.mint, kind="renounceRole", contract="certificate", role="MINTER_ROLE")
    assert r["status"] == "SUCCEEDED" and not env.tester.certificate.functions.hasRole(
        MINTER_ROLE, env.mint.address).call()


# --- kiểm quyền, phiên, đầu vào (T-GUARD) ----------------------------------------------------------------------------

def test_guards(env, tester):
    anon = TestClient(env.app)
    assert anon.post("/api/operations", json={"kind": "attest", "alertId": 1},
                     headers={"Origin": ORIGIN}).status_code == 401
    c = env.login(env.stranger)
    no_csrf = c.post("/api/operations", json={"kind": "publish", "localId": 0, "evidenceCid": CID},
                     headers={"X-CSRF-Token": "sai"})
    assert no_csrf.status_code == 403
    bad_origin = c.post("/api/operations", json={"kind": "publish", "localId": 0, "evidenceCid": CID},
                        headers={"Origin": "https://evil.example"})
    assert bad_origin.status_code == 403
    denied = prepare(c, kind="publish", localId=0, evidenceCid=CID)
    assert denied.status_code == 403 and "PUBLISHER_ROLE" in denied.json()["detail"]
    assert any(x.result == "denied" and x.address == env.stranger.address for x in env.rows(AuditLog))
    pc = env.login(env.pub)
    assert prepare(pc, kind="publish", localId=99, evidenceCid=CID).status_code == 404
    assert prepare(pc, kind="publish", localId=0, evidenceCid="dryrun-abc").status_code == 400     # EV1
    assert prepare(pc, kind="publish", localId=0, evidenceCid="x" * 101).status_code == 422        # RB10
    assert prepare(pc, kind="nope").status_code == 422
    assert env.rows(Operation) == []          # không lỗi nào tạo operation


def test_rpc_down_is_503_and_creates_nothing(env, monkeypatch):
    c = env.login(env.pub)

    def boom(*a, **k):
        raise ops_svc.ChainUnavailable("RPC lỗi: giả lập")
    monkeypatch.setattr(env.tester.chain, "call", boom)
    r = prepare(c, kind="publish", localId=0, evidenceCid=CID)
    assert r.status_code == 503 and env.rows(Operation) == []


def test_preflight_rejects_self_attest_rb9(env, published):
    """Ví từng là publisher của cảnh báo, sau đó đổi sang VERIFIER: preflight báo RB9, không dựng tx."""
    _, confirmed, _ = published
    reg, admin = env.tester.registry, env.tester.admin
    reg.functions.revokeRole(PUBLISHER_ROLE, env.pub.address).transact({"from": admin})
    reg.functions.grantRole(VERIFIER_ROLE, env.pub.address).transact({"from": admin})
    r = prepare(env.login(env.pub), kind="attest", alertId=confirmed)
    assert r.status_code == 400 and r.json()["reason"] == "khong tu xac minh"


def test_duplicates(env, published, tester):
    pc, confirmed, _ = published
    dup = prepare(pc, kind="publish", localId=CONFIRMED_ROW, evidenceCid=CID)
    assert dup.status_code == 409 and dup.json()["alertId"] == confirmed                       # RB5 tìm trước
    tester.w3.provider.ethereum_tester.disable_auto_mine_transactions()
    try:
        r = prepare(pc, kind="publish", localId=1, evidenceCid=CID).json()
        h = env.sign_send(env.pub, r)
        assert pc.post(f"/api/operations/{r['opId']}/submit", json={"txHash": h}).json()["status"] == "SUBMITTED"
        again = prepare(pc, kind="publish", localId=1, evidenceCid=CID)
        assert again.status_code == 409 and again.json()["opId"] == r["opId"]                 # đang bay (§E.4)
    finally:
        tester.w3.provider.ethereum_tester.enable_auto_mine_transactions()
        tester.w3.provider.ethereum_tester.mine_blocks(1)


def test_operation_belongs_to_owner(env):
    pc = env.login(env.pub)
    op = prepare(pc, kind="publish", localId=0, evidenceCid=CID).json()["opId"]
    other = env.login(env.stranger)
    assert other.get(f"/api/operations/{op}").status_code == 404
    assert other.post(f"/api/operations/{op}/cancel").status_code == 404
    assert [o["opId"] for o in pc.get("/api/operations?mine=1").json()] == [op]
    assert other.get("/api/operations").json() == []


# --- §E.3: tx không khớp thì FAILED + audit mismatch -----------------------------------------------------------------

@pytest.mark.parametrize("tamper", ["from", "data", "to", "value"])
def test_submit_mismatch_fails(env, tamper):
    c = env.login(env.pub)
    p = prepare(c, kind="publish", localId=0, evidenceCid=CID).json()
    if tamper == "from":      # ví khác ký đúng calldata
        h = env.sign_send(env.stranger, p)
    elif tamper == "data":    # đúng ví, đúng contract, khác tham số (CID khác)
        other = env.tester.registry.encode_abi("publishAlert", args=["UST", 1652022000, 24, 0, 4027313, 15256, -24,
                                                                     CID2])
        h = env.sign_send(env.pub, p, data=other)
    elif tamper == "to":
        h = env.sign_send(env.pub, p, to=env.tester.certificate.address)
    else:
        h = env.sign_send(env.pub, p, value=1)
    s = c.post(f"/api/operations/{p['opId']}/submit", json={"txHash": h}).json()
    assert s["status"] == "FAILED" and h in s["error"] and s["txHash"] is None    # hash được nhả, không bị khoá
    reason = {"from": "from 0x", "data": "calldata khác", "to": "to 0x", "value": "value 1"}[tamper]
    assert reason in s["error"]                                                   # bị chặn ở đúng bước kiểm tx
    assert any(x.result == "mismatch" and x.operation_id == p["opId"] for x in env.rows(AuditLog))


def test_tx_hash_used_once(env):
    c = env.login(env.pub)
    a = prepare(c, kind="publish", localId=0, evidenceCid=CID).json()
    b = prepare(c, kind="publish", localId=1, evidenceCid=CID).json()
    h = env.sign_send(env.pub, a)
    assert c.post(f"/api/operations/{a['opId']}/submit", json={"txHash": h}).json()["status"] == "SUCCEEDED"
    r = c.post(f"/api/operations/{b['opId']}/submit", json={"txHash": h})
    assert r.status_code == 409 and "TX3" in r.json()["detail"]                     # TX3
    assert c.post(f"/api/operations/{a['opId']}/submit", json={"txHash": "0x" + "12" * 32}).status_code == 409   # đã xong


def test_reverted_tx_is_failed(env, published):
    """Tx khớp operation nhưng revert on-chain (status 0): FAILED, không phải mismatch."""
    _, confirmed, _ = published
    c = env.login(env.ver)
    p = prepare(c, kind="attest", alertId=confirmed).json()
    env.tester.registry.functions.attestOutcome(confirmed, -104).transact({"from": env.tester.verifier})  # người khác
    s = c.post(f"/api/operations/{p['opId']}/submit", json={"txHash": env.sign_send(env.ver, p)}).json()
    assert s["status"] == "FAILED" and "revert" in s["error"] and s["txHash"] is not None


def test_check_event_requires_right_contract(env, published):
    """§E.3.3: event phải từ ĐÚNG địa chỉ contract; log giả từ địa chỉ khác bị bỏ qua."""
    pc, _, _ = published
    op = [o for o in env.rows(Operation) if o.kind == "publish"][0]
    rc = dict(env.w3.eth.get_transaction_receipt(op.tx_hash))
    assert ops_svc.check_event(env.tester.chain, op, rc)[1] is None
    rc["logs"] = [dict(log, address=env.tester.certificate.address) for log in rc["logs"]]
    assert ops_svc.check_event(env.tester.chain, op, rc)[1] is not None


# --- thời gian, huỷ, chờ, đối soát, reorg (§E.2, §E.4, TX4) --------------------------------------------------------

def test_expire_and_cancel(env, clock):
    c = env.login(env.pub)
    a = prepare(c, kind="publish", localId=0, evidenceCid=CID).json()
    clock.t += timedelta(minutes=16)
    assert c.get(f"/api/operations/{a['opId']}").json()["status"] == "EXPIRED"
    r = c.post(f"/api/operations/{a['opId']}/submit", json={"txHash": env.sign_send(env.pub, a)})
    assert r.status_code == 409
    b = prepare(c, kind="publish", localId=1, evidenceCid=CID).json()
    assert c.post(f"/api/operations/{b['opId']}/cancel").json()["status"] == "CANCELLED"
    assert c.post(f"/api/operations/{b['opId']}/cancel").status_code == 409


def test_pending_then_stale_then_mined(env, tester, clock):
    et = tester.w3.provider.ethereum_tester
    c = env.login(env.pub)
    p = prepare(c, kind="publish", localId=0, evidenceCid=CID).json()
    et.disable_auto_mine_transactions()
    try:
        h = env.sign_send(env.pub, p)
        assert c.post(f"/api/operations/{p['opId']}/submit", json={"txHash": h}).json()["status"] == "SUBMITTED"
        assert c.post(f"/api/operations/{p['opId']}/cancel").status_code == 409     # đã gửi tx: không huỷ
        clock.t += timedelta(minutes=31)
        assert c.get(f"/api/operations/{p['opId']}").json()["status"] == "STALE"    # timeout ≠ huỷ
        et.mine_blocks(1)
        assert c.get(f"/api/operations/{p['opId']}").json()["status"] == "SUCCEEDED"
    finally:
        et.enable_auto_mine_transactions()


def test_stale_reconcile_finds_tx_by_event(env, clock):
    """Client gửi nhầm hash (không có trên chuỗi), tx thật vẫn vào block: đối soát qua event tìm ra tx khớp."""
    c = env.login(env.pub)
    p = prepare(c, kind="publish", localId=0, evidenceCid=CID).json()
    bogus = "0x" + "ab" * 32
    assert c.post(f"/api/operations/{p['opId']}/submit", json={"txHash": bogus}).json()["status"] == "SUBMITTED"
    real = env.sign_send(env.pub, p)
    clock.t += timedelta(minutes=31)
    s = c.get(f"/api/operations/{p['opId']}").json()
    assert s["status"] == "SUCCEEDED" and s["txHash"] == real


def test_stale_nonce_used_by_other_tx_fails(env, clock):
    """Tx bị huỷ trong MetaMask (nonce bị tx khác dùng, nghiệp vụ không xảy ra) -> FAILED."""
    c = env.login(env.pub)
    p = prepare(c, kind="publish", localId=0, evidenceCid=CID).json()
    nonce = env.w3.eth.get_transaction_count(env.pub.address)
    assert c.post(f"/api/operations/{p['opId']}/submit",
                  json={"txHash": "0x" + "cd" * 32}).json()["status"] == "SUBMITTED"
    engine = make_engine(env.settings.database_url)
    with make_sessionmaker(engine)() as db:      # giả lập: backend đã thấy tx ở nonce này trước khi nó bị thay
        db.get(Operation, p["opId"]).tx_nonce = nonce
        db.commit()
    engine.dispose()
    cancel_tx = {"to": env.pub.address, "value": 0, "gas": 21000, "gasPrice": env.w3.eth.gas_price, "nonce": nonce,
                 "chainId": env.w3.eth.chain_id}
    env.w3.eth.send_raw_transaction(env.pub.sign_transaction(cancel_tx).raw_transaction)
    clock.t += timedelta(minutes=31)
    s = c.get(f"/api/operations/{p['opId']}").json()
    assert s["status"] == "FAILED" and "Nonce" in s["error"]


def test_confirmations_and_reorg(tester, settings):
    env = Env(tester, settings.model_copy(update={"confirmations": 3, "evidence_bundle_required": False}))
    try:
        et = tester.w3.provider.ethereum_tester
        c = env.login(env.pub)
        p = prepare(c, kind="publish", localId=0, evidenceCid=CID).json()
        snap = et.take_snapshot()
        h = env.sign_send(env.pub, p)
        s = c.post(f"/api/operations/{p['opId']}/submit", json={"txHash": h}).json()
        assert s["status"] == "CONFIRMING" and s["confirmations"] == 1 and s["requiredConfirmations"] == 3
        et.revert_to_snapshot(snap)                                               # block chứa tx bị bỏ
        assert c.get(f"/api/operations/{p['opId']}").json()["status"] == "SUBMITTED"
        assert any("reorg" in (x.detail or "") for x in env.rows(AuditLog))
        h2 = env.sign_send(env.pub, p)                                            # gửi lại, đủ 3 xác nhận
        assert c.post(f"/api/operations/{p['opId']}/submit", json={"txHash": h2}).json()["status"] == "CONFIRMING"
        et.mine_blocks(2)
        assert c.get(f"/api/operations/{p['opId']}").json()["status"] == "SUCCEEDED"
    finally:
        env.close()


def test_migration_has_operation_table(tmp_path):
    from depegguard.store import migrate
    url = f"sqlite:///{tmp_path / 'm.db'}"
    migrate.upgrade(url)
    engine = make_engine(url)
    with engine.connect() as conn:
        cols = {r[1] for r in conn.exec_driver_sql("PRAGMA table_info(operation)")}
    engine.dispose()
    assert {"expected_to", "expected_data", "expected_value", "tx_hash", "status", "business_key"} <= cols
    migrate.downgrade(url, "0002")


def test_tx_chain_id_from_v():
    """Tx legacy không kèm chainId: suy từ v (EIP-155); tx không bảo vệ chống phát lại (v = 27/28) bị coi là sai chain."""
    assert ops_svc.tx_chain_id({"chainId": 11155111, "v": 0}) == 11155111
    assert ops_svc.tx_chain_id({"v": 2 * 11155111 + 35}) == 11155111
    assert ops_svc.tx_chain_id({"v": 2 * 31337 + 36}) == 31337
    assert ops_svc.tx_chain_id({"v": 27}) is None


def test_tx_mismatch_wrong_chain(env):
    """Tx ký cho chain khác (vd Sepolia) với đúng ví, đúng contract, đúng calldata: vẫn là không khớp."""
    c = env.login(env.pub)
    p = prepare(c, kind="publish", localId=0, evidenceCid=CID).json()
    engine = make_engine(env.settings.database_url)
    with make_sessionmaker(engine)() as db:
        op = db.get(Operation, p["opId"])
        tx = {"chainId": 11155111, "from": env.pub.address, "to": p["to"], "input": p["data"], "value": 0}
        assert ops_svc.tx_mismatches(op, tx) == [f"chainId 11155111 ≠ {env.settings.chain_id}"]
        assert ops_svc.tx_mismatches(op, dict(tx, chainId=env.settings.chain_id)) == []
    engine.dispose()



def test_hash_submitted_before_broadcast_then_mismatch_is_released(env):
    """Hash gửi lên trước khi tx tới node (node chưa thấy) được gắn tạm; khi thấy tx không khớp thì FAILED và NHẢ hash,
    để hash đó không bị khoá vào operation sai (chặn kiểu giành hash của người khác)."""
    pc = env.login(env.pub)
    p = prepare(pc, kind="publish", localId=0, evidenceCid=CID).json()
    tx = {"to": p["to"], "data": p["data"], "value": 0, "chainId": env.w3.eth.chain_id,
          "nonce": env.w3.eth.get_transaction_count(env.stranger.address), "gas": 1_500_000,
          "maxFeePerGas": 2 * 10**9, "maxPriorityFeePerGas": 10**9}
    signed = env.stranger.sign_transaction(tx)                 # ví khác: không khớp `from`
    h = env.w3.to_hex(signed.hash)
    s = pc.post(f"/api/operations/{p['opId']}/submit", json={"txHash": h}).json()
    assert s["status"] == "SUBMITTED" and s["txHash"] == h      # node chưa thấy: gắn tạm
    env.w3.eth.send_raw_transaction(signed.raw_transaction)
    s = pc.get(f"/api/operations/{p['opId']}").json()
    assert s["status"] == "FAILED" and s["txHash"] is None and "from 0x" in s["error"]
    q = prepare(pc, kind="publish", localId=1, evidenceCid=CID).json()
    r = pc.post(f"/api/operations/{q['opId']}/submit", json={"txHash": h})
    assert r.status_code == 200 and "TX3" not in r.text          # hash đã nhả, không còn bị coi là dùng rồi
