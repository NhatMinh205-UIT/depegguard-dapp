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
    assert "Đã công bố cảnh báo #1" in t and "0x" in t

    t = text(client.get("/alerts?coin=UST"))
    assert "On-chain" in t and "Pending" in t and 'value="-55"' in t  # gợi ý realizedDevBps

    r = client.post("/attest/1", data={"coin": "UST", "realized_dev_bps": row["realizedDevBps"]},
                    follow_redirects=True)
    t = text(r)
    assert "Đã xác minh #1: NoDepeg" in t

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

    row = store.sample_row(4)  # có audit_report.pdf và ảnh SHAP
    form = dict(_form(row, cid=""), build_evidence="1")
    t = text(client.post("/publish", data=form))
    assert "Đã mã hoá 2 tệp" in t
    bundle_dir = tmp_path / "bundles" / "terra_2022_05" / "4"
    enc = bundle_dir / "post_freeze_local_shap_Terra_UST_24h_m1h.png.enc"
    enc_pdf = bundle_dir / "audit_report.pdf.enc"
    assert enc.exists() and enc_pdf.exists() and (bundle_dir / "manifest.json").exists()

    import json
    m = json.loads((bundle_dir / "manifest.json").read_text())
    assert m["predTs"] == row["predTs"] and "verifier" in m["wrappedKeys"]
    assert all("path" not in f for f in m["files"])          # không lộ đường dẫn cục bộ
    from app import crypto
    plain = crypto.decrypt_alert_file(enc.read_bytes(), m["wrappedKeys"], priv)
    assert plain == (store.ROOT / row["shapFigure"]).read_bytes()
    plain_pdf = crypto.decrypt_alert_file(enc_pdf.read_bytes(), m["wrappedKeys"], priv)
    assert plain_pdf == (store.ROOT / row["auditReportPdf"]).read_bytes()


# --- dashboard + vai trò (nhận xét của thầy: dashboard, hồ sơ định danh, ma trận phân quyền) ---------

def test_dashboard_shows_recent_activity(client, chain):
    row = store.sample_row(8)
    client.post("/publish", data=_form(row))
    client.post("/attest/1", data={"coin": "ALL", "realized_dev_bps": row["realizedDevBps"]})
    t = text(client.get("/"))
    assert "Hoạt động gần đây" in t and "Công bố" in t and "Xác minh: NoDepeg" in t
    assert "Hợp đồng" in t and chain["registry"].address in t


def test_roles_page_lists_holders_and_matrix(client, chain):
    t = text(client.get("/roles"))
    assert "Ma trận phân quyền" in t and "PUBLISHER_ROLE" in t and "VERIFIER_ROLE" in t
    # người giữ role dựng lại từ event RoleGranted (AccessControl không lưu danh sách)
    pub = chain["publisher"].address
    assert f"{pub[:6]}…{pub[-4:]}" in t


def test_roles_lookup(client, chain):
    t = text(client.get(f"/roles?address={chain['publisher'].address}"))
    assert "✓ có" in t
    t = text(client.get("/roles?address=0x" + "11" * 20))
    assert "không giữ role nào" in t
    t = text(client.get("/roles?address=abc"))
    assert "không phải địa chỉ Ethereum hợp lệ" in t


def test_roles_page_sample_mode(client, no_chain):
    t = text(client.get("/roles"))
    assert "Ma trận phân quyền" in t and "Chưa kết nối contract" in t
    assert "Sổ quyền 1: Registry" in t and "Sổ quyền 2: Certificate" in t


# --- Certificate v2: hai sổ quyền (§H.3) -------------------------------------------------------------

@pytest.fixture
def chain_cert(chain, monkeypatch):
    """chain + DepegEventCertificate v2 trỏ vào Registry; cấp MINTER cho một ví riêng."""
    import json
    import os
    from pathlib import Path

    import artifact_source
    from eth_account import Account

    from app import web3_client as wc

    art = artifact_source.load("DepegEventCertificate")
    w3, admin = chain["w3"], chain["admin"]
    C = w3.eth.contract(abi=art["abi"], bytecode=art["bytecode"])
    rc = w3.eth.wait_for_transaction_receipt(C.constructor(chain["registry"].address).transact({"from": admin}))
    cert = w3.eth.contract(address=rc["contractAddress"], abi=art["abi"])
    minter = Account.create()
    cert.functions.grantRole(wc.role_id("MINTER_ROLE"), minter.address).transact({"from": admin})
    (Path(os.environ["ABI_DIR"]) / "DepegEventCertificate.json").write_text(json.dumps(art["abi"]))
    monkeypatch.setenv("CERTIFICATE_ADDRESS", cert.address)
    return {**chain, "certificate": cert, "minter": minter}


def test_roles_module_matches_certificate_v2():
    from app import roles as R
    import artifact_source

    cert_fns = {i["name"] for i in artifact_source.load("DepegEventCertificate")["abi"] if i.get("type") == "function"}
    text_all = " ".join(str(v) for r in R.ROLES for v in r.values()) + " ".join(c for row in R.MATRIX for c in row)
    assert "linkCertificate" not in text_all and "linkCertificate" not in cert_fns   # v2 đã bỏ
    for fn in ("mintCertificate", "verifyCertificate", "certificateOf", "safeTransferFrom"):
        assert fn in cert_fns and fn in text_all
    assert "T2" not in text_all
    assert all(len(row) == 2 + len(R.MATRIX_COLS) for row in R.MATRIX)
    assert [r["short"] for r in R.roles_of("DepegEventCertificate")] == ["ADMIN Certificate", "MINTER"]


def test_roles_page_two_ledgers(client, chain_cert):
    minter, cert = chain_cert["minter"].address, chain_cert["certificate"]
    t = text(client.get("/roles"))
    assert "Sổ quyền 1: Registry" in t and "Sổ quyền 2: Certificate" in t
    assert f"{cert.address[:6]}…{cert.address[-4:]}" in t           # bảng Certificate ghi rõ contract
    assert f"{minter[:6]}…{minter[-4:]}" in t                       # người giữ MINTER đọc từ event Certificate
    assert "chưa kết nối" not in t


def test_roles_lookup_separates_admins(client, chain_cert):
    """Ví deployer là ADMIN ở cả hai contract nhưng là hai quyền riêng; ví minter chỉ có quyền ở Certificate."""
    t = text(client.get(f"/roles?address={chain_cert['admin']}"))
    assert "<th>ADMIN Registry</th>" in t and "<th>ADMIN Certificate</th>" in t
    t = text(client.get(f"/roles?address={chain_cert['minter'].address}"))
    assert t.count("✓ có") == 1
    # thu hồi ADMIN Certificate không đụng tới ADMIN Registry
    from app import web3_client as wc
    cert, reg, admin = chain_cert["certificate"], chain_cert["registry"], chain_cert["admin"]
    cert.functions.renounceRole(b"\x00" * 32, admin).transact({"from": admin})
    assert wc.call(reg.functions.hasRole, b"\x00" * 32, admin) is True
    assert wc.call(cert.functions.hasRole, b"\x00" * 32, admin) is False


def test_redact_hides_rpc_key(monkeypatch):
    from app import web3_client as wc
    monkeypatch.setenv("RPC_URL", "https://eth-sepolia.g.alchemy.com/v2/SECRETKEY123")
    msg = "400 Client Error for url: https://eth-sepolia.g.alchemy.com/v2/SECRETKEY123"
    assert "SECRETKEY123" not in wc.redact(msg)
    assert "SECRET" not in wc.redact("https://mainnet.infura.io/v3/abcdefSECRET")
    assert "SECRETKEY123" not in str(wc.TxError(msg))
    # lỗi mạng/DNS của urllib3 chỉ in đường dẫn, không có host
    net = ("HTTPSConnectionPool(host='eth-sepolia.g.alchemy.com', port=443): Max retries exceeded with "
           "url: /v2/SECRETKEY123 (Caused by NameResolutionError)")
    assert "SECRETKEY123" not in wc.redact(net)
    monkeypatch.delenv("RPC_URL")
    assert "SECRETKEY123" not in wc.redact(net)  # không có biến môi trường vẫn che nhờ mẫu /v2/<khoá>
