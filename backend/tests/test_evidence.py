import json

import pytest

from depegguard.infra import crypto, vault as vlt
from depegguard.infra.ipfs import IpfsClient
from depegguard.services import evidence as ev

PW = "mat-khau-test"
ROW = {"localId": 4, "event": "terra", "coin": "UST", "predTs": 1652000000, "horizonH": 24,
       "dir": "down", "scoreE9": 900000000, "thetaE9": 500000000, "devSignedBps": -120, "shapFigure": "shap_ust.png"}
PROV = {"codeTreeSha256": "ab" * 32, "xySha256": "cd" * 32, "freezeTag": "freeze-ai-ml-2026-11-24",
        "provenanceVersion": 1}
SRC = {"file": "sample_data/alerts.json", "schemaVersion": 1, "generatedAt": "2026-11-24T00:00:00Z"}
PDF = b"%PDF-1.4 NOI-DUNG-BI-MAT-PDF"
PNG = b"\x89PNG NOI-DUNG-BI-MAT-PNG"


@pytest.fixture(scope="module")
def keys(tmp_path_factory):
    d, r = tmp_path_factory.mktemp("v"), tmp_path_factory.mktemp("r")
    vlt.generate_key(d, PW)
    rid = vlt.generate_key(r, PW)
    return vlt.Vault(d, PW), r / f"{rid}.pub.pem", vlt.Vault(r, PW)


@pytest.fixture
def repo(tmp_path):
    (tmp_path / "sample_data" / "terra_2022_05").mkdir(parents=True)
    (tmp_path / "sample_data" / "shap").mkdir()
    (tmp_path / "sample_data" / "terra_2022_05" / "audit_report.pdf").write_bytes(PDF)
    (tmp_path / "sample_data" / "shap" / "shap_ust.png").write_bytes(PNG)
    return tmp_path


def _build(repo, keys, tmp_path, work="w"):
    v, rec_pub, _ = keys
    ipfs = IpfsClient(dry_dir=tmp_path / "ipfs", chain_id=31337)
    src = ev.collect_sources(ROW, repo)
    out = ev.build_bundle(ROW, src, v.recipients(rec_pub), tmp_path / work, ipfs, PROV, SRC)
    return out, ipfs


def test_collect_du_pdf_va_png(repo):
    assert [p.name for p in ev.collect_sources(ROW, repo)] == ["audit_report.pdf", "shap_ust.png"]


def test_thieu_pdf_422(repo):
    (repo / "sample_data" / "terra_2022_05" / "audit_report.pdf").unlink()
    with pytest.raises(ev.EvidenceError) as e:
        ev.collect_sources(ROW, repo)
    assert e.value.status == 422


def test_khong_png_khi_shap_null(repo):
    assert [p.name for p in ev.collect_sources({**ROW, "shapFigure": None}, repo)] == ["audit_report.pdf"]


def test_shap_duong_dan_la_bi_cat_ten(repo):
    (repo / "secret.png").write_bytes(b"x")
    with pytest.raises(ev.EvidenceError):
        ev.collect_sources({**ROW, "shapFigure": "../../secret.png"}, repo)


def test_manifest_v2_cong_khai_khong_lo_bi_mat(repo, keys, tmp_path):
    out, ipfs = _build(repo, keys, tmp_path)
    m = out["manifest"]
    assert m["schemaVersion"] == 2 and m["predTsUtc"].endswith("Z")
    assert all("path" not in f and f["cid"].startswith("dryrun-") for f in m["files"])
    assert set(m["wrappedKeys"]) == set(keys[0].key_ids) | set(keys[2].key_ids)
    text = json.dumps(m)
    assert "NOI-DUNG-BI-MAT" not in text
    for f in m["files"]:
        assert b"NOI-DUNG-BI-MAT" not in ipfs.fetch(f["cid"])  # .enc không lộ bản rõ
    assert json.loads(ipfs.fetch(out["manifestCid"])) == m


def test_vault_va_recovery_deu_giai_ma_duoc(repo, keys, tmp_path):
    out, ipfs = _build(repo, keys, tmp_path)
    m = out["manifest"]
    for who in (keys[0], keys[2]):
        blob = ipfs.fetch(m["files"][0]["cid"])
        assert ev.verify_and_decrypt(m, "audit_report.pdf", blob, who) == PDF
        assert ev.verify_and_decrypt(m, "shap_ust.png", ipfs.fetch(m["files"][1]["cid"]), who) == PNG


def test_chay_lai_cid_on_dinh(repo, keys, tmp_path):
    a, _ = _build(repo, keys, tmp_path)
    b, _ = _build(repo, keys, tmp_path)   # cùng work_dir: dùng lại .enc, không mã hoá lại
    assert a["manifestCid"] == b["manifestCid"]


def test_nguon_doi_thi_ma_hoa_lai(repo, keys, tmp_path):
    a, _ = _build(repo, keys, tmp_path)
    (repo / "sample_data" / "terra_2022_05" / "audit_report.pdf").write_bytes(PDF + b"v2")
    b, _ = _build(repo, keys, tmp_path)
    assert a["manifestCid"] != b["manifestCid"]


def test_sua_1_byte_enc_422(repo, keys, tmp_path):
    out, ipfs = _build(repo, keys, tmp_path)
    m = out["manifest"]
    blob = bytearray(ipfs.fetch(m["files"][0]["cid"])); blob[20] ^= 1
    with pytest.raises(ev.EvidenceError) as e:
        ev.verify_and_decrypt(m, "audit_report.pdf", bytes(blob), keys[0])
    assert e.value.status == 422


def test_sha_plain_sai_422(repo, keys, tmp_path):
    out, ipfs = _build(repo, keys, tmp_path)
    m = json.loads(json.dumps(out["manifest"])); m["files"][0]["sha256Plain"] = "0" * 64
    with pytest.raises(ev.EvidenceError) as e:
        ev.verify_and_decrypt(m, "audit_report.pdf", ipfs.fetch(m["files"][0]["cid"]), keys[0])
    assert e.value.status == 422


def test_tep_khong_co_404(repo, keys, tmp_path):
    out, _ = _build(repo, keys, tmp_path)
    with pytest.raises(ev.EvidenceError) as e:
        ev.verify_and_decrypt(out["manifest"], "khong_co.pdf", b"", keys[0])
    assert e.value.status == 404


def test_vault_la_khong_co_keyid_500(repo, keys, tmp_path):
    out, ipfs = _build(repo, keys, tmp_path)
    other = vlt.Vault(_new_vault(tmp_path), PW)
    with pytest.raises(ev.EvidenceError) as e:
        ev.verify_and_decrypt(out["manifest"], "audit_report.pdf", ipfs.fetch(out["manifest"]["files"][0]["cid"]), other)
    assert e.value.status == 500


def test_loi_khac_vault_error_khong_bi_che_thanh_500(repo, keys, tmp_path):
    """B4: chỉ VaultError mới thành 'vault không có khoá' (500); lỗi lập trình lộ nguyên nhân thật."""
    out, ipfs = _build(repo, keys, tmp_path)

    class Hong:
        def decrypt_file(self, *_):
            raise RuntimeError("lỗi lập trình")

    with pytest.raises(RuntimeError):
        ev.verify_and_decrypt(out["manifest"], "audit_report.pdf", ipfs.fetch(out["manifest"]["files"][0]["cid"]), Hong())


def _new_vault(tmp_path):
    d = tmp_path / "other"; vlt.generate_key(d, PW); return d


def test_ev3_khop_va_lech(repo, keys, tmp_path):
    out, _ = _build(repo, keys, tmp_path)
    m = out["manifest"]
    alert = {k: ROW[k] for k in ev.EV3_FIELDS}
    alert["dir"] = "Down"  # on-chain viết hoa chữ đầu, dòng mẫu viết thường
    ev.check_manifest_matches_alert(m, alert, PROV)
    with pytest.raises(ev.EvidenceError) as e:
        ev.check_manifest_matches_alert(m, {**alert, "scoreE9": 1})
    assert e.value.status == 409
    with pytest.raises(ev.EvidenceError):
        ev.check_manifest_matches_alert(m, alert, {**PROV, "xySha256": "00" * 32})


def test_manifest_co_event_va_dir_viet_hoa(repo, keys, tmp_path):
    m = _build(repo, keys, tmp_path)[0]["manifest"]
    assert m["event"] == "terra" and m["eventDir"] == "terra_2022_05" and m["dir"] == "Down"


def test_su_kien_khong_xac_dinh_422(repo):
    with pytest.raises(ev.EvidenceError) as e:
        ev.collect_sources({**ROW, "event": "khongco"}, repo)
    assert e.value.status == 422


def test_su_kien_mo_ho_422(repo):
    (repo / "sample_data" / "terra_2023_01").mkdir()
    with pytest.raises(ev.EvidenceError):
        ev.collect_sources(ROW, repo)


def test_ten_thu_muc_chinh_xac(repo):
    assert ev.collect_sources({**ROW, "event": "terra_2022_05"}, repo)[0].name == "audit_report.pdf"


def test_dung_duong_dan_auditReportPdf_cua_dong_mau(repo):
    row = {**ROW, "event": "Terra_UST", "auditReportPdf": "sample_data/terra_2022_05/audit_report.pdf"}
    assert ev.collect_sources(row, repo)[0] == (repo / row["auditReportPdf"]).resolve()


def test_auditReportPdf_thoat_khoi_sample_data_422(repo):
    (repo / "ngoai.pdf").write_bytes(b"x")
    with pytest.raises(ev.EvidenceError) as e:
        ev.collect_sources({**ROW, "auditReportPdf": "../" + repo.name + "/ngoai.pdf"}, repo)
    assert e.value.status == 422


def test_auditReportPdf_thieu_file_422(repo):
    with pytest.raises(ev.EvidenceError) as e:
        ev.collect_sources({**ROW, "auditReportPdf": "sample_data/svb_2023_03/audit_report.pdf"}, repo)
    assert e.value.status == 422
