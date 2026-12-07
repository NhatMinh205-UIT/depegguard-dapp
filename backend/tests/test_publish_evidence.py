"""Publish lấy CID từ gói bằng chứng (§F.3 bước 2, EV1, EV3) và gói thành PUBLISHED sau khi tx thành công.

Chain eth-tester KHÔNG phải 31337 nên mặc định đã bắt buộc có gói (như Sepolia). IPFS chạy khô (CID giả được phép
riêng cho chain test), vault + recovery thật, ví người dùng ký SIWE và giao dịch thật (Env của test_operations).
"""
from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest
from depegguard.infra import ipfs as ipfs_mod
from depegguard.infra import vault as vlt
from depegguard.infra.ipfs import IpfsClient
from depegguard.infra.vault import Vault
from depegguard.store.db import make_engine, make_sessionmaker
from depegguard.store.models import EvidenceBundle
from tests.conftest import set_frozen_provenance
from tests.test_operations import CID, CONFIRMED_ROW, SAMPLES, Env, prepare

REPO = Path(__file__).resolve().parents[2]
PW = "mat-khau-test"
SHAP_ROW = 4   # UST 24h, ConfirmedDepeg, có ảnh SHAP: gói đủ PDF + PNG + manifest (ca E2E-2)


@pytest.fixture(scope="module")
def key_dirs(tmp_path_factory):
    vault_dir, rec_dir = tmp_path_factory.mktemp("vault"), tmp_path_factory.mktemp("recovery")
    vlt.generate_key(vault_dir, PW)
    rid = vlt.generate_key(rec_dir, PW)
    return vault_dir, rec_dir / f"{rid}.pub.pem"


@pytest.fixture
def env(tester, settings, tmp_path, key_dirs, monkeypatch):
    set_frozen_provenance(tester)                  # như Ignition: Registry đã neo provenance (EV3)
    repo = tmp_path / "repo"                       # bản sao sample_data: gói ghi build/ vào repo tạm, không vào repo thật
    shutil.copytree(REPO / "sample_data", repo / "sample_data")
    vault_dir, rec_pub = key_dirs
    s = settings.model_copy(update={"confirmations": 1, "repo_root": repo, "recovery_pub_path": rec_pub,
                                    "vault_key_passphrase": PW})
    assert s.require_evidence_bundle                # chain test != 31337: bắt buộc gói như Sepolia
    monkeypatch.setattr(ipfs_mod, "DEV_CHAIN_IDS", (31337, tester.chain.chain_id))
    e = Env(tester, s)
    e.ipfs = IpfsClient(dry_dir=tmp_path / "ipfs", chain_id=tester.chain.chain_id)
    e.app.state.ipfs = e.ipfs
    e.app.state.vault = Vault(vault_dir, PW)
    yield e
    e.close()


def _bundle(env, c, local_id: int) -> dict:
    r = c.post("/api/evidence/bundles", json={"localId": local_id})
    assert r.status_code == 200, r.text
    return r.json()


def _bundle_row(env, bundle_id: int) -> EvidenceBundle:
    return next(b for b in env.rows(EvidenceBundle) if b.id == bundle_id)


def test_chua_co_goi_409(env):
    c = env.login(env.pub)
    r = prepare(c, kind="publish", localId=CONFIRMED_ROW)
    assert r.status_code == 409 and "chưa có gói bằng chứng" in r.json()["detail"]
    r = prepare(c, kind="publish", localId=CONFIRMED_ROW, evidenceCid=CID)   # CID tay cũng không được (EV1)
    assert r.status_code == 409


def test_toan_trinh_goi_publish_published_verifier_doc(env):
    c = env.login(env.pub)
    b = _bundle(env, c, SHAP_ROW)
    assert {f["name"] for f in b["files"]} == {"audit_report.pdf", Path(SAMPLES[SHAP_ROW]["shapFigure"]).name}

    r = prepare(c, kind="publish", localId=SHAP_ROW)                        # không gửi CID
    assert r.status_code == 200, r.text
    p = r.json()
    assert p["preview"]["evidenceCid"] == b["manifestCid"] and p["preview"]["bundleId"] == b["bundleId"]
    s = c.post(f"/api/operations/{p['opId']}/submit", json={"txHash": env.sign_send(env.pub, p)}).json()
    assert s["status"] == "SUCCEEDED", s
    alert_id = s["result"]["alertId"]

    assert env.tester.registry.functions.getAlert(alert_id).call()[7] == b["manifestCid"]
    row = _bundle_row(env, b["bundleId"])
    assert (row.status, row.alert_id) == ("PUBLISHED", alert_id)

    again = _bundle(env, c, SHAP_ROW)                                       # gói đã PUBLISHED: trả lại, CID không đổi
    assert again["status"] == "PUBLISHED" and again["manifestCid"] == b["manifestCid"]

    v = env.login(env.ver)                                                  # E2E-6: VERIFIER mở đúng tệp gốc
    pdf = v.get(f"/api/alerts/{alert_id}/evidence/files/audit_report.pdf")
    assert pdf.status_code == 200
    assert pdf.content == (env.settings.repo_root / SAMPLES[SHAP_ROW]["auditReportPdf"]).read_bytes()
    assert env.login(env.stranger).get(f"/api/alerts/{alert_id}/evidence/files/audit_report.pdf").status_code == 403


def test_cid_client_khac_goi_409_trung_thi_200(env):
    c = env.login(env.pub)
    b = _bundle(env, c, CONFIRMED_ROW)
    r = prepare(c, kind="publish", localId=CONFIRMED_ROW, evidenceCid=CID)
    assert r.status_code == 409 and r.json()["evidenceCid"] == b["manifestCid"]
    assert prepare(c, kind="publish", localId=CONFIRMED_ROW, evidenceCid=b["manifestCid"]).status_code == 200


def test_khong_tai_duoc_manifest_502(env):
    c = env.login(env.pub)
    b = _bundle(env, c, CONFIRMED_ROW)
    (env.ipfs.dry_dir / b["manifestCid"]).unlink()                          # gateway không trả được manifest
    r = prepare(c, kind="publish", localId=CONFIRMED_ROW)
    assert r.status_code == 502 and "EV1" in r.json()["detail"]


@pytest.mark.parametrize("field,value", [("scoreE9", 1), ("localId", 1)])
def test_manifest_khong_khop_dong_409(env, field, value):
    c = env.login(env.pub)
    b = _bundle(env, c, CONFIRMED_ROW)
    manifest = json.loads(env.ipfs.fetch(b["manifestCid"]))
    manifest[field] = value                                                 # manifest của dòng khác / bị sửa
    _repin_manifest(env, b["bundleId"], manifest)
    r = prepare(c, kind="publish", localId=CONFIRMED_ROW)
    assert r.status_code == 409 and "EV3" in r.json()["detail"]


def _repin_manifest(env, bundle_id: int, manifest: dict) -> None:
    """Thay manifest của gói bằng bản đã sửa (giả lập gói ghim sai)."""
    bad = env.ipfs.pin_json(manifest)
    eng = make_engine(env.settings.database_url)
    with make_sessionmaker(eng)() as db:
        db.get(EvidenceBundle, bundle_id).manifest_cid = bad
        db.commit()
    eng.dispose()


def test_manifest_lech_provenance_on_chain_409(env):
    """B4: trước khi publish, provenance trong manifest phải khớp bản neo on-chain (EV3)."""
    c = env.login(env.pub)
    b = _bundle(env, c, CONFIRMED_ROW)
    manifest = json.loads(env.ipfs.fetch(b["manifestCid"]))
    manifest["provenance"]["codeTreeSha256"] = "11" * 32
    _repin_manifest(env, b["bundleId"], manifest)
    r = prepare(c, kind="publish", localId=CONFIRMED_ROW)
    assert r.status_code == 409 and "provenance" in r.json()["detail"]


def test_registry_chua_neo_provenance_khong_publish_409(tester, settings, tmp_path, key_dirs, monkeypatch):
    """Registry chưa setProvenance (deploy thiếu bước): không dựng publish vì không đối chiếu được EV3."""
    repo = tmp_path / "repo"
    shutil.copytree(REPO / "sample_data", repo / "sample_data")
    vault_dir, rec_pub = key_dirs
    s = settings.model_copy(update={"confirmations": 1, "repo_root": repo, "recovery_pub_path": rec_pub,
                                    "vault_key_passphrase": PW})
    monkeypatch.setattr(ipfs_mod, "DEV_CHAIN_IDS", (31337, tester.chain.chain_id))
    e = Env(tester, s)
    try:
        e.app.state.ipfs = IpfsClient(dry_dir=tmp_path / "ipfs", chain_id=tester.chain.chain_id)
        e.app.state.vault = Vault(vault_dir, PW)
        c = e.login(e.pub)
        _bundle(e, c, CONFIRMED_ROW)
        r = prepare(c, kind="publish", localId=CONFIRMED_ROW)
        assert r.status_code == 409 and "chưa neo provenance" in r.json()["detail"]
    finally:
        e.close()


def test_co_goi_nhung_chua_cau_hinh_ipfs_503(env, monkeypatch):
    """Như Sepolia khi thiếu DG_PINATA_JWT: có gói (CID thật) nhưng không tạo được IpfsClient -> 503, không dựng tx."""
    eng = make_engine(env.settings.database_url)
    with make_sessionmaker(eng)() as db:
        db.add(EvidenceBundle(local_id=CONFIRMED_ROW, chain_id=env.settings.chain_id,
                              registry_address=env.tester.chain.registry_address, status="PINNED", manifest_cid=CID))
        db.commit()
    eng.dispose()
    monkeypatch.setattr(ipfs_mod, "DEV_CHAIN_IDS", (31337,))                # chain test thành "mạng thật"
    env.app.state.ipfs = None
    c = env.login(env.pub)
    r = prepare(c, kind="publish", localId=CONFIRMED_ROW)
    assert r.status_code == 503 and "IPFS" in r.json()["detail"]


def test_chain_dev_khong_bat_buoc_goi(tester, settings):
    """Tắt bắt buộc (chỉ cho chain dev/test): không có gói thì nhận CID client, thiếu CID thì 400."""
    e = Env(tester, settings.model_copy(update={"confirmations": 1, "evidence_bundle_required": False}))
    try:
        c = e.login(e.pub)
        assert prepare(c, kind="publish", localId=CONFIRMED_ROW).status_code == 400
        r = prepare(c, kind="publish", localId=CONFIRMED_ROW, evidenceCid=CID)
        assert r.status_code == 200 and r.json()["preview"]["bundleId"] is None
    finally:
        e.close()


def test_mac_dinh_bat_buoc_goi_ngoai_31337():
    from depegguard.config import Settings
    assert Settings(_env_file=None, chain_id=11155111).require_evidence_bundle
    assert not Settings(_env_file=None, chain_id=31337).require_evidence_bundle
    assert not Settings(_env_file=None, chain_id=11155111, evidence_bundle_required=False).require_evidence_bundle
