"""Test DApp Flask (T3): 3 trang ở cả chế độ dữ liệu mẫu và chế độ on-chain."""
import pytest

from app import alert_store as store
from app.routes import app


@pytest.fixture
def client():
    app.config.update(TESTING=True)
    return app.test_client()


def text(resp):
    return resp.get_data(as_text=True)


# --- chế độ dữ liệu mẫu (T1 chưa có ABI) ---------------------------------------------

def test_index_sample_mode(client, no_chain):
    r = client.get("/")
    assert r.status_code == 200
    t = text(r)
    assert "Dữ liệu mẫu" in t and "Minh bạch học thuật" in t
    assert store.load_sample()["source"]["codeTreeSha256"] in t
    assert "Ca không bắt được" in t and "Giới hạn mẫu" in t   # 2 dòng bắt buộc §7
    assert "<strong>14</strong>" in t


def test_alerts_sample_mode_lists_rows(client, no_chain):
    t = text(client.get("/alerts?coin=UST"))
    assert t.count("<span class=\"pill") == 10
    assert "NoDepeg" in t and "kỳ vọng" in t
    t = text(client.get("/alerts?coin=USDe"))
    assert "không báo USDe" in t


def test_alerts_rejects_unknown_coin(client, no_chain):
    assert "tất cả coin" in text(client.get("/alerts?coin=<script>"))


def test_publish_form_prefill(client, no_chain):
    t = text(client.get("/publish?localId=7"))
    assert 'value="1651957200"' in t or str(store.sample_row(7)["predTs"]) in t
    assert "prob_bps" not in t and "LUSD" not in t


def test_publish_blocked_without_contract(client, no_chain):
    row = store.sample_row(0)
    data = {"coin": "UST", "pred_ts": row["predTs"], "horizon": 24, "direction": 0,
            "score_e9": row["scoreE9"], "theta_e9": row["thetaE9"], "dev_signed_bps": -24, "evidence_cid": "bafy"}
    t = text(client.post("/publish", data=data))
    assert "Chưa kết nối contract" in t


def test_publish_validation_errors_shown(client, no_chain):
    data = {"coin": "UST", "pred_ts": 1, "horizon": 12, "direction": 0,
            "score_e9": 1, "theta_e9": 5, "dev_signed_bps": 0, "evidence_cid": ""}
    t = text(client.post("/publish", data=data))
    assert "Horizon 12" in t and "không phải cảnh báo" in t and "evidenceCid" in t


def test_publish_non_integer_field(client, no_chain):
    t = text(client.post("/publish", data={"coin": "UST", "pred_ts": "abc"}))
    assert "pred_ts" in t and "số nguyên" in t


# --- chế độ on-chain ------------------------------------------------------------------

def _form(row, cid="bafy-demo"):
    return {"local_id": row["localId"], "coin": row["coin"], "pred_ts": row["predTs"],
            "horizon": row["horizonH"], "direction": store.dir_index(row["dir"]),
            "score_e9": row["scoreE9"], "theta_e9": row["thetaE9"],
            "dev_signed_bps": row["devSignedBps"], "evidence_cid": cid}


def test_publish_then_attest_on_chain(client, chain):
    row = store.sample_row(8)  # ca NoDepeg thật: Terra down_6h tại −12h
    t = text(client.post("/publish", data=_form(row)))
    assert "Đã công bố cảnh báo #0" in t and "0x" in t

    t = text(client.get("/alerts?coin=UST"))
    assert "On-chain" in t and "Pending" in t and 'value="-55"' in t  # gợi ý realizedDevBps

    r = client.post("/attest/0", data={"coin": "UST", "realized_dev_bps": row["realizedDevBps"]},
                    follow_redirects=True)
    t = text(r)
    assert "Đã xác minh #0: NoDepeg" in t

    t = text(client.get("/"))
    assert "<strong>1</strong>" in t  # tổng 1 cảnh báo on-chain


def test_publish_duplicate_shows_reason(client, chain):
    row = store.sample_row(0)
    client.post("/publish", data=_form(row))
    t = text(client.post("/publish", data=_form(row)))
    assert "Giao dịch lỗi" in t and "da ton tai" in t


def test_publish_builds_encrypted_bundle(client, chain, tmp_path, monkeypatch):
    """Tick 'mã hoá gói': tạo .enc + manifest; ipfs.py (T4) chưa có -> báo rõ, không gửi tx."""
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric import rsa

    from app import evidence

    priv = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    pub = tmp_path / "pub.pem"
    pub.write_bytes(priv.public_key().public_bytes(serialization.Encoding.PEM,
                                                   serialization.PublicFormat.SubjectPublicKeyInfo))
    monkeypatch.setenv("VERIFIER_RSA_PUBLIC_KEY", str(pub))
    monkeypatch.setattr(evidence, "BUNDLE_ROOT", tmp_path / "bundles")

    row = store.sample_row(4)  # có ảnh SHAP
    form = dict(_form(row, cid=""), build_evidence="1")
    t = text(client.post("/publish", data=form))
    assert "Đã mã hoá 1 tệp" in t
    enc = tmp_path / "bundles" / "terra_2022_05" / "4" / "post_freeze_local_shap_Terra_UST_24h_m1h.png.enc"
    assert enc.exists() and (enc.parent / "manifest.json").exists()

    import json
    m = json.loads((enc.parent / "manifest.json").read_text())
    assert m["predTs"] == row["predTs"] and "verifier" in m["wrappedKeys"]
    assert all("path" not in f for f in m["files"])          # không lộ đường dẫn cục bộ
    from app import crypto
    plain = crypto.decrypt_alert_file(enc.read_bytes(), m["wrappedKeys"], priv)
    assert plain == (store.ROOT / row["shapFigure"]).read_bytes()
