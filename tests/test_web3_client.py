"""Test lớp Web3 (T3): send_tx/call, ánh xạ alerts.json -> publishAlert, luồng publish -> attest.

Chạy trên eth-tester với DepegRegistry thật của T1 (build/ từ scripts/compile.py).
Logic contract do T1 test; ở đây kiểm phần Python gọi đúng contract đó.
"""
import time

import pytest

from app import alert_store as store
from app import web3_client as wc


def publish_row(chain, row, cid="bafy-test"):
    reg = chain["registry"]
    receipt = wc.send_tx(reg.functions.publishAlert, *store.to_publish_args(row, cid), role="publisher")
    return receipt, wc.event_args(reg, receipt, "AlertPublished")[0]["alertId"]


# --- ánh xạ dữ liệu ----------------------------------------------------------------

def test_to_publish_args_uses_predTs_and_dir_index():
    row = store.sample_row(0)
    args = store.to_publish_args(row, "cid")
    assert args == ("UST", 1652022000, 24, 0, 4027313, 15256, -24, "cid")
    assert store.validate_publish_args(args) == []


@pytest.mark.parametrize("bad, msg", [
    (("LUSD", 1, 24, 0, 10, 5, 0, "c"), "Coin"),
    (("UST", 1, 12, 0, 10, 5, 0, "c"), "Horizon"),
    (("UST", 1, 24, 0, 4, 5, 0, "c"), "không phải cảnh báo"),
    (("UST", 1, 24, 0, 2 * 10**9, 5, 0, "c"), "0..1e9"),
    (("UST", 1, 24, 0, 10, 5, 0, ""), "evidenceCid"),
])
def test_validate_publish_args_rejects(bad, msg):
    errs = store.validate_publish_args(bad)
    assert any(msg in e for e in errs), errs


def test_all_14_sample_rows_valid():
    rows = store.sample_rows()
    assert len(rows) == 14
    for r in rows:
        assert store.validate_publish_args(store.to_publish_args(r, "cid")) == []
        assert store.expected_outcome(store.dir_index(r["dir"]), r["realizedDevBps"]) == r["expectedOutcome"]


# --- send_tx / call ----------------------------------------------------------------

def test_publish_and_read_back(chain):
    row = store.sample_row(5)  # USDC SVB
    receipt, alert_id = publish_row(chain, row)
    assert alert_id == 1  # contract của T1: alertId bắt đầu từ 1
    assert receipt["status"] == 1 and receipt["txHash"].startswith("0x")
    raw = wc.call(chain["registry"].functions.getAlert, alert_id)
    a = store.ChainSource(chain["registry"]).alert(alert_id)
    assert a["coin"] == "USDC" and a["predTs"] == row["predTs"] and a["horizonH"] == 24
    assert a["outcomeName"] == "Pending" and a["publisher"] == chain["publisher"].address
    assert a["evidenceCid"] == "bafy-test"
    assert raw[0] == "USDC"


def test_preflight_blocks_revert_without_sending(chain):
    w3, pub = chain["w3"], chain["publisher"].address
    nonce_before = w3.eth.get_transaction_count(pub)
    args = ("UST", 1652022000, 24, 0, 1, 15256, -24, "cid")  # score < theta -> contract revert
    with pytest.raises(wc.TxError) as ei:
        wc.send_tx(chain["registry"].functions.publishAlert, *args, role="publisher")
    assert "diem thap hon nguong" in ei.value.reason and ei.value.tx_hash is None
    assert w3.eth.get_transaction_count(pub) == nonce_before  # không gửi, không tốn gas


def test_wrong_role_rejected(chain):
    row = store.sample_row(0)
    with pytest.raises(wc.TxError) as ei:  # ví verifier không có PUBLISHER_ROLE
        wc.send_tx(chain["registry"].functions.publishAlert, *store.to_publish_args(row, "c"), role="verifier")
    # custom error AccessControlUnauthorizedAccount được giải mã thành câu đọc được
    assert f"ví {chain['verifier'].address} thiếu quyền PUBLISHER_ROLE" in ei.value.reason


def test_duplicate_rejected(chain):
    publish_row(chain, store.sample_row(0))
    with pytest.raises(wc.TxError, match="da ton tai"):
        publish_row(chain, store.sample_row(0))


def test_send_without_preflight_reverts_on_chain(chain):
    """Đường demo 'giao dịch bị revert on-chain' (preflight=False): có tx hash, status 0."""
    args = ("UST", 1652022000, 24, 0, 1, 15256, -24, "cid")
    with pytest.raises(wc.TxError) as ei:
        wc.send_tx(chain["registry"].functions.publishAlert, *args, role="publisher", preflight=False)
    assert ei.value.tx_hash and ei.value.receipt["status"] == 0


@pytest.mark.skip(reason="RB15: contract thật chỉ nhận 14 dòng lịch sử, horizon đã hết; RB6 kiểm ở test Solidity")
def test_attest_before_horizon_rejected(chain):
    future = dict(store.sample_row(0), predTs=(int(time.time()) // 3600 + 1) * 3600)  # RB14: tròn giờ
    _, alert_id = publish_row(chain, future)
    with pytest.raises(wc.TxError, match="horizon"):
        wc.send_tx(chain["registry"].functions.attestOutcome, alert_id, -150, role="verifier")


def test_full_replay_14_rows_matches_expected_outcome(chain):
    """Publish 14 dòng, attest bằng realizedDevBps có sẵn -> khớp expectedOutcome (localId 7, 8 = NoDepeg)."""
    reg = chain["registry"]
    ids = {}
    for r in store.sample_rows():
        _, ids[r["localId"]] = publish_row(chain, r, cid=f"cid-{r['localId']}")
    for r in store.sample_rows():
        wc.send_tx(reg.functions.attestOutcome, ids[r["localId"]], r["realizedDevBps"], role="verifier")

    src = store.ChainSource(reg)
    got = {a["id"]: a for a in src.alerts()}
    assert len(got) == 14
    for r in store.sample_rows():
        a = got[ids[r["localId"]]]
        assert a["outcomeName"] == r["expectedOutcome"], r["localId"]
        assert a["realizedDevBps"] == r["realizedDevBps"]
    assert {lid for lid, i in ids.items() if got[i]["outcomeName"] == "NoDepeg"} == {7, 8}
    s = src.stats()
    assert (s["pending"], s["confirmed"], s["no_depeg"]) == (0, 12, 2)
    assert s["by_coin"]["USDe"] == 0


def test_provenance_roundtrip(chain):
    reg, admin = chain["registry"], chain["admin"]
    src = store.load_sample()["source"]
    code, xy = bytes.fromhex(src["codeTreeSha256"]), bytes.fromhex(src["xySha256"])
    wc.send_tx(reg.functions.setProvenance, code, xy, sender=admin)
    p = store.ChainSource(reg).provenance()
    assert p == {"codeTreeSha256": src["codeTreeSha256"], "xySha256": src["xySha256"], "fromChain": True}


def test_get_source_switches_mode(chain, monkeypatch, tmp_path):
    assert store.get_source().mode == "chain"
    monkeypatch.delenv("REGISTRY_ADDRESS")
    assert store.get_source().mode == "sample"


def test_load_abi_missing_has_clear_message(no_chain):
    with pytest.raises(FileNotFoundError, match="compile.py"):
        wc.load_abi("DepegRegistry")


def test_unfunded_wallet_gives_clear_error(chain, monkeypatch):
    """Ví có role nhưng 0 ETH: báo 'không đủ ETH' rõ ràng, không làm sập trang (gặp thật trên Sepolia 24/11)."""
    from eth_account import Account
    reg, admin = chain["registry"], chain["admin"]
    poor = Account.create()
    reg.functions.grantRole(wc.role_id("PUBLISHER_ROLE"), poor.address).transact({"from": admin})
    with pytest.raises(wc.TxError, match="không đủ ETH"):
        wc.send_tx(reg.functions.publishAlert, *store.to_publish_args(store.sample_row(0), "c"),
                   private_key=poor.key.hex())
