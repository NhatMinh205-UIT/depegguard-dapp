"""B2 (§F.5 bước 2, EV6): mint ghim metadata ERC-721 lên IPFS qua Pinata, tokenURI = ipfs://<CID>.

Pinata được thay bằng máy chủ giả ở tầng HTTP (requests.post): kiểm đúng endpoint, header JWT, nội dung metadata.
Chain eth-tester không phải 31337 nên đi đúng nhánh "mạng thật" như Sepolia.
"""
from __future__ import annotations

import base64
import hashlib
import json as jsonlib

import pytest
import requests

from depegguard.infra import ipfs as ipfs_mod
from depegguard.main import create_app
from depegguard.store.models import Operation
from tests.test_operations import CID, CONFIRMED_ROW, Env, prepare, run

JWT = "eyJ-jwt-gia-cho-test"


class FakePinata:
    """pinJSONToIPFS giả: CID tất định theo nội dung (như IPFS), lưu lại để tải về đối chiếu."""

    def __init__(self):
        self.calls: list[dict] = []
        self.store: dict[str, bytes] = {}
        self.fail = False

    def post(self, url, headers=None, json=None, timeout=None, **_):
        if self.fail:
            raise requests.ConnectionError("Pinata không phản hồi")
        self.calls.append({"url": url, "headers": headers, "json": json})
        body = jsonlib.dumps(json["pinataContent"], sort_keys=True).encode()
        cid = "bafkrei" + base64.b32encode(hashlib.sha256(body).digest()).decode().lower().rstrip("=")
        self.store[cid] = body

        class R:
            def raise_for_status(self):
                pass

            def json(self):
                return {"IpfsHash": cid}
        return R()


@pytest.fixture
def pinata(monkeypatch):
    fake = FakePinata()
    monkeypatch.setattr(ipfs_mod.requests, "post", fake.post)
    return fake


@pytest.fixture
def env(tester, settings, pinata):
    s = settings.model_copy(update={"confirmations": 1, "evidence_bundle_required": False, "pinata_jwt": JWT})
    e = Env(tester, s, fake_pinner=False)
    yield e
    e.close()


def _confirmed_alert(env) -> tuple[int, dict]:
    pc = env.login(env.pub)
    alert_id = run(env, pc, env.pub, kind="publish", localId=CONFIRMED_ROW, evidenceCid=CID)["result"]["alertId"]
    att = run(env, env.login(env.ver), env.ver, kind="attest", alertId=alert_id)
    return alert_id, att


def test_create_app_chi_gan_ham_ghim_khi_co_jwt(settings, tester):
    assert create_app(settings, chain=tester.chain).state.metadata_pinner is None
    with_jwt = settings.model_copy(update={"pinata_jwt": JWT})
    assert callable(create_app(with_jwt, chain=tester.chain).state.metadata_pinner)


def test_mint_ghim_metadata_token_uri_ipfs(env, pinata):
    alert_id, att = _confirmed_alert(env)
    mc = env.login(env.mint)
    r = prepare(mc, kind="mint", alertId=alert_id)
    assert r.status_code == 200, r.text
    uri = r.json()["preview"]["tokenURI"]
    assert uri.startswith("ipfs://") and ipfs_mod.is_real_cid(uri.removeprefix("ipfs://"))

    call = pinata.calls[-1]                                                      # đúng endpoint, đúng JWT
    assert call["url"].endswith("/pinning/pinJSONToIPFS") and call["headers"]["Authorization"] == f"Bearer {JWT}"
    pinned = jsonlib.loads(pinata.store[uri.removeprefix("ipfs://")])              # tải về đúng metadata (EV6)
    assert pinned == r.json()["preview"]["metadata"]
    attrs = {a["trait_type"]: a["value"] for a in pinned["attributes"]}
    assert (attrs["alertId"], attrs["evidenceCid"], attrs["attestTx"], attrs["chainId"]) == \
        (alert_id, CID, att["txHash"], env.settings.chain_id)

    s = mc.post(f"/api/operations/{r.json()['opId']}/submit", json={"txHash": env.sign_send(env.mint, r.json())}).json()
    assert s["status"] == "SUCCEEDED", s
    assert env.tester.certificate.functions.tokenURI(s["result"]["tokenId"]).call() == uri


def test_mint_lam_lai_dung_lai_token_uri_khong_ghim_lai(env, pinata):
    alert_id, _ = _confirmed_alert(env)
    mc = env.login(env.mint)
    first = prepare(mc, kind="mint", alertId=alert_id).json()
    assert mc.post(f"/api/operations/{first['opId']}/cancel").json()["status"] == "CANCELLED"
    second = prepare(mc, kind="mint", alertId=alert_id).json()
    assert second["preview"]["tokenURI"] == first["preview"]["tokenURI"] and len(pinata.calls) == 1   # §F.5


def test_pinata_loi_502_khong_tao_operation(env, pinata):
    alert_id, _ = _confirmed_alert(env)
    pinata.fail = True
    r = prepare(env.login(env.mint), kind="mint", alertId=alert_id)
    assert r.status_code == 502 and "metadata NFT" in r.json()["detail"]
    assert not [o for o in env.rows(Operation) if o.kind == "mint"]


def test_khong_co_jwt_mang_that_503(tester, settings):
    e = Env(tester, settings.model_copy(update={"confirmations": 1, "evidence_bundle_required": False}),
            fake_pinner=False)
    try:
        pc = e.login(e.pub)
        alert_id = run(e, pc, e.pub, kind="publish", localId=CONFIRMED_ROW, evidenceCid=CID)["result"]["alertId"]
        run(e, e.login(e.ver), e.ver, kind="attest", alertId=alert_id)
        r = prepare(e.login(e.mint), kind="mint", alertId=alert_id)
        assert r.status_code == 503 and "IPFS" in r.json()["detail"]
    finally:
        e.close()
