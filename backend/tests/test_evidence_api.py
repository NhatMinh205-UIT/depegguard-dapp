"""Test API bằng chứng (T4): Registry thật trên eth-tester, role thật, IPFS chạy khô, vault thật.

Phiên đăng nhập được GHI ĐÈ bằng phiên giả cho ví publisher/verifier (ví eth-tester không có khoá riêng để ký SIWE).
Mọi thứ còn lại chạy thật: Origin, CSRF, hasRole on-chain, đối chiếu manifest với cảnh báo, giải mã, audit_log.
"""
from __future__ import annotations

import shutil
from pathlib import Path
from types import SimpleNamespace

import pytest
from sqlalchemy import select

from depegguard.api.deps import current_session
from depegguard.domain.samples import load_samples
from depegguard.infra import ipfs as ipfs_mod
from depegguard.infra import vault as vlt
from depegguard.infra.ipfs import IpfsClient
from depegguard.infra.vault import Vault
from depegguard.store.models import AuditLog
from tests.conftest import set_frozen_provenance

REPO = Path(__file__).resolve().parents[2]
PW = "mat-khau-test"
PDF = b"%PDF-1.4 NOI-DUNG-BI-MAT-PDF"
PNG = b"\x89PNG NOI-DUNG-BI-MAT-PNG"
CSRF = "tok-test"


@pytest.fixture(scope="module")
def key_dirs(tmp_path_factory):
    vault_dir, rec_dir = tmp_path_factory.mktemp("vault"), tmp_path_factory.mktemp("recovery")
    vlt.generate_key(vault_dir, PW)
    rid = vlt.generate_key(rec_dir, PW)
    return vault_dir, rec_dir / f"{rid}.pub.pem"


@pytest.fixture
def env(client, settings, tester, tmp_path, key_dirs, monkeypatch):
    """Repo giả (PDF + PNG tạm), vault + recovery, IPFS chạy khô, và hàm đổi người dùng."""
    row = load_samples(REPO)["alerts"][0]
    repo = tmp_path / "repo"
    pdf_path = repo / row["auditReportPdf"]   # alerts.json ghi sẵn đường dẫn PDF; PDF thật chưa chắc đã có
    pdf_path.parent.mkdir(parents=True)
    pdf_path.write_bytes(PDF)
    shutil.copy(REPO / "sample_data" / "alerts.json", repo / "sample_data" / "alerts.json")
    if row.get("shapFigure"):
        (repo / "sample_data" / "shap").mkdir()
        (repo / "sample_data" / "shap" / Path(str(row["shapFigure"])).name).write_bytes(PNG)

    set_frozen_provenance(tester)                  # như Ignition: Registry đã neo provenance (EV3 đối chiếu)
    vault_dir, rec_pub = key_dirs
    settings.repo_root = repo
    settings.recovery_pub_path = rec_pub
    settings.vault_key_passphrase = PW
    ipfs = IpfsClient(dry_dir=tmp_path / "ipfs", chain_id=None)
    client.app.state.ipfs = ipfs
    client.app.state.vault = Vault(vault_dir, PW)
    # chain thử nghiệm không phải 31337: cho phép CID giả riêng trong test
    monkeypatch.setattr(ipfs_mod, "DEV_CHAIN_IDS", (31337, tester.chain.chain_id))

    def login(address):
        sess = SimpleNamespace(address=address, chain_id=tester.chain.chain_id, csrf_token=CSRF)
        client.app.dependency_overrides[current_session] = lambda: sess
        return {"Origin": settings.app_origin, "X-CSRF-Token": CSRF}

    return SimpleNamespace(row=row, local_id=row["localId"], ipfs=ipfs, login=login, repo=repo)


def _audit(client, action):
    with client.app.state.sessionmaker() as db:
        return list(db.scalars(select(AuditLog).where(AuditLog.action == action)))


def _make_bundle(client, env, tester):
    h = env.login(tester.publisher)
    r = client.post("/api/evidence/bundles", json={"localId": env.local_id}, headers=h)
    assert r.status_code == 200, r.text
    return r.json()


# ---------------------------------------------------------------------------

def test_publisher_tao_bundle_va_chay_lai_cid_on_dinh(client, env, tester):
    a = _make_bundle(client, env, tester)
    assert a["status"] == "PINNED" and a["manifestCid"].startswith("dryrun-") and a["files"]
    assert len(a["keyIds"]) == 2                                   # vault + recovery
    b = _make_bundle(client, env, tester)
    assert b["manifestCid"] == a["manifestCid"] and b["bundleId"] == a["bundleId"]
    assert len(_audit(client, "evidence.bundle")) == 2


def test_chua_dang_nhap_401(client, env):
    client.app.dependency_overrides.pop(current_session, None)
    r = client.post("/api/evidence/bundles", json={"localId": env.local_id},
                    headers={"Origin": "http://localhost:5173", "X-CSRF-Token": CSRF})
    assert r.status_code == 401


def test_verifier_khong_tao_duoc_bundle_403(client, env, tester):
    h = env.login(tester.verifier)
    r = client.post("/api/evidence/bundles", json={"localId": env.local_id}, headers=h)
    assert r.status_code == 403


def test_csrf_sai_403(client, env, tester):
    h = env.login(tester.publisher)
    r = client.post("/api/evidence/bundles", json={"localId": env.local_id}, headers={**h, "X-CSRF-Token": "sai"})
    assert r.status_code == 403


def test_local_id_khong_co_404(client, env, tester):
    h = env.login(tester.publisher)
    assert client.post("/api/evidence/bundles", json={"localId": 99999}, headers=h).status_code == 404


def test_body_thua_truong_422(client, env, tester):
    h = env.login(tester.publisher)
    r = client.post("/api/evidence/bundles", json={"localId": env.local_id, "evidenceCid": "x"}, headers=h)
    assert r.status_code == 422


def test_thieu_pdf_422_va_ghi_pin_failed(client, env, tester):
    (env.repo / env.row["auditReportPdf"]).unlink()
    h = env.login(tester.publisher)
    assert client.post("/api/evidence/bundles", json={"localId": env.local_id}, headers=h).status_code == 422
    assert [a.result for a in _audit(client, "evidence.bundle")] == ["error"]


def test_toan_trinh_publisher_ghim_verifier_doc(client, env, tester, publish):
    bundle = _make_bundle(client, env, tester)
    alert_id = publish(env.local_id, bundle["manifestCid"])

    pub = client.get(f"/api/alerts/{alert_id}/evidence")           # manifest công khai, không cần đăng nhập
    assert pub.status_code == 200
    assert pub.json()["evidenceCid"] == bundle["manifestCid"]
    assert "NOI-DUNG-BI-MAT" not in pub.text                       # manifest không chứa bản rõ
    src = load_samples(REPO)["source"]                             # provenance khớp bản đóng băng của repo ML
    prov = pub.json()["manifest"]["provenance"]
    assert prov["codeTreeSha256"] == src["codeTreeSha256"] and prov["xySha256"] == src["xySha256"]
    assert prov["freezeTag"] == src["freezeTag"]

    env.login(tester.verifier)
    r = client.get(f"/api/alerts/{alert_id}/evidence/files/audit_report.pdf")
    assert r.status_code == 200 and r.content == PDF
    assert r.headers["cache-control"] == "no-store" and r.headers["x-content-type-options"] == "nosniff"
    assert [a.result for a in _audit(client, "evidence.read")] == ["ok"]


def test_publisher_khong_doc_duoc_tep_403(client, env, tester, publish):
    alert_id = publish(env.local_id, _make_bundle(client, env, tester)["manifestCid"])
    env.login(tester.publisher)                                    # Registry v2: publisher không có VERIFIER_ROLE
    assert client.get(f"/api/alerts/{alert_id}/evidence/files/audit_report.pdf").status_code == 403


def test_khong_dang_nhap_khong_doc_duoc_tep_401(client, env, tester, publish):
    alert_id = publish(env.local_id, _make_bundle(client, env, tester)["manifestCid"])
    client.app.dependency_overrides.pop(current_session, None)
    assert client.get(f"/api/alerts/{alert_id}/evidence/files/audit_report.pdf").status_code == 401


def test_tep_khong_co_trong_goi_404(client, env, tester, publish):
    alert_id = publish(env.local_id, _make_bundle(client, env, tester)["manifestCid"])
    env.login(tester.verifier)
    assert client.get(f"/api/alerts/{alert_id}/evidence/files/khong_co.pdf").status_code == 404


def test_sua_enc_tren_ipfs_422_va_ghi_mismatch(client, env, tester, publish):
    bundle = _make_bundle(client, env, tester)
    alert_id = publish(env.local_id, bundle["manifestCid"])
    cid = next(f["cid"] for f in bundle["files"] if f["name"] == "audit_report.pdf")
    p = env.ipfs.dry_dir / cid
    blob = bytearray(p.read_bytes()); blob[20] ^= 1
    p.write_bytes(bytes(blob))                                     # kẻ xấu đổi tệp trên kho lưu trữ
    env.login(tester.verifier)
    assert client.get(f"/api/alerts/{alert_id}/evidence/files/audit_report.pdf").status_code == 422
    assert [a.result for a in _audit(client, "evidence.read")] == ["mismatch"]


def test_manifest_lech_voi_on_chain_409(client, env, tester, publish):
    bundle = _make_bundle(client, env, tester)
    manifest = __import__("json").loads(env.ipfs.fetch(bundle["manifestCid"]))
    manifest["scoreE9"] += 1                                       # manifest nói khác cảnh báo trên chuỗi
    alert_id = publish(env.local_id, env.ipfs.pin_json(manifest))
    assert client.get(f"/api/alerts/{alert_id}/evidence").status_code == 409


def test_manifest_lech_provenance_on_chain_409(client, env, tester, publish):
    """EV3 phần provenance: manifest ghi provenance khác bản neo on-chain -> 409, VERIFIER cũng không được giải mã."""
    bundle = _make_bundle(client, env, tester)
    manifest = __import__("json").loads(env.ipfs.fetch(bundle["manifestCid"]))
    manifest["provenance"]["xySha256"] = "00" * 32
    alert_id = publish(env.local_id, env.ipfs.pin_json(manifest))
    r = client.get(f"/api/alerts/{alert_id}/evidence")
    assert r.status_code == 409 and "provenance" in r.json()["detail"]
    env.login(tester.verifier)
    assert client.get(f"/api/alerts/{alert_id}/evidence/files/audit_report.pdf").status_code == 409
    assert [a.result for a in _audit(client, "evidence.read")] == ["mismatch"]


def test_registry_chua_neo_provenance_409(client, settings, tester, publish, tmp_path, monkeypatch):
    """Registry chưa setProvenance: không có gì để đối chiếu, không xác nhận manifest (fail-closed)."""
    monkeypatch.setattr(ipfs_mod, "DEV_CHAIN_IDS", (31337, tester.chain.chain_id))
    ipfs = IpfsClient(dry_dir=tmp_path / "ipfs", chain_id=None)
    client.app.state.ipfs = ipfs
    row = load_samples(REPO)["alerts"][0]
    manifest = {"localId": row["localId"], "coin": row["coin"], "predTs": row["predTs"], "horizonH": row["horizonH"],
                "dir": row["dir"].capitalize(), "scoreE9": row["scoreE9"], "thetaE9": row["thetaE9"],
                "devSignedBps": row["devSignedBps"], "provenance": {}, "files": []}
    alert_id = publish(row["localId"], ipfs.pin_json(manifest))
    r = client.get(f"/api/alerts/{alert_id}/evidence")
    assert r.status_code == 409 and "chưa neo provenance" in r.json()["detail"]


def test_cid_tren_chuoi_khong_hop_le_422(client, env, publish):
    """Cảnh báo công bố bằng CID thử (chain local): báo rõ không có gói, không nói nhầm là IPFS lỗi (503)."""
    alert_id = publish(env.local_id, "bafy-cid-thu")
    r = client.get(f"/api/alerts/{alert_id}/evidence")
    assert r.status_code == 422 and "không phải CID IPFS hợp lệ" in r.json()["detail"]


def test_canh_bao_khong_ton_tai_404(client, env):
    assert client.get("/api/alerts/9999/evidence").status_code == 404


def test_vault_chua_cau_hinh_503(client, env, settings, tester, publish):
    alert_id = publish(env.local_id, _make_bundle(client, env, tester)["manifestCid"])
    client.app.state.vault = None
    settings.vault_key_passphrase = None
    env.login(tester.verifier)
    assert client.get(f"/api/alerts/{alert_id}/evidence/files/audit_report.pdf").status_code == 503
