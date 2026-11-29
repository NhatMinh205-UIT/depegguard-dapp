"""G0: cô lập môi trường test và loader artifact chung (scripts/artifact_source.py).

Các kiểm tra âm ở đây chứng minh:
  * test không đọc được .env thật, không thấy biến RPC/khoá của máy;
  * ARTIFACT_SOURCE=hardhat chỉ đọc export Hardhat; thiếu/hỏng/cũ thì báo lỗi, KHÔNG quay sang build/.
Không cần mạng; không mở subprocess.
"""
import hashlib
import importlib.util
import json
import os
from pathlib import Path

import dotenv
import pytest

import artifact_source as A

ROOT = Path(__file__).resolve().parents[1]


# --- cô lập .env ------------------------------------------------------------------------------------------

def test_dotenv_bi_chan_truoc_khi_import_app(tmp_path, monkeypatch):
    """app/web3_client.py gọi load_dotenv lúc import: hàm nó giữ phải là bản đã bị chặn."""
    from app import web3_client as wc
    assert getattr(dotenv.load_dotenv, "depegguard_blocked", False)
    assert getattr(wc.load_dotenv, "depegguard_blocked", False), "web3_client đã nạp load_dotenv thật trước khi bị chặn"
    fake = tmp_path / ".env"
    fake.write_text("RPC_URL=http://khong-duoc-nap.invalid\nDEPLOYER_PRIVATE_KEY=0x" + "11" * 32 + "\n", encoding="utf-8")
    monkeypatch.delenv("RPC_URL", raising=False)
    monkeypatch.delenv("DEPLOYER_PRIVATE_KEY", raising=False)
    assert wc.load_dotenv(fake) is False
    assert dotenv.load_dotenv(fake) is False
    assert "RPC_URL" not in os.environ and "DEPLOYER_PRIVATE_KEY" not in os.environ


def test_khong_con_bien_van_hanh_trong_moi_truong():
    from conftest import _is_sensitive
    leaked = sorted(k for k in os.environ if _is_sensitive(k))
    assert leaked == [], f"biến vận hành lọt vào môi trường test: {leaked}"


def test_script_nap_dotenv_luc_chay_cung_bi_chan(tmp_path, monkeypatch):
    """deploy.py import load_dotenv trong hàm (lúc chạy): vẫn nhận bản đã chặn."""
    spec = importlib.util.spec_from_file_location("deploy_iso", ROOT / "scripts" / "deploy.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    from dotenv import load_dotenv
    assert getattr(load_dotenv, "depegguard_blocked", False)


# --- nguồn artifact ---------------------------------------------------------------------------------------

def test_nguon_la_khong_hop_le(monkeypatch):
    monkeypatch.setenv("ARTIFACT_SOURCE", "build")
    with pytest.raises(A.ArtifactError, match="không hợp lệ"):
        A.source()


def test_mac_dinh_la_legacy(monkeypatch):
    monkeypatch.delenv("ARTIFACT_SOURCE", raising=False)
    assert A.source() == "legacy"


def test_nguon_dang_dung_dung_nhu_cau_hinh():
    """Artifact test đang dùng thật sự đến từ nguồn đã chọn (chạy ở cả hai chế độ của EQ3)."""
    art = A.load("DepegRegistry")
    assert art["source"] == A.source()
    expected_dir = A.hardhat_dir() if A.source() == "hardhat" else A.legacy_dir()
    assert Path(ROOT / art["path"]).resolve().parent == Path(expected_dir).resolve()


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _fake_export(d: Path, *, bytecode="0x6080604052", build_id="bi-1") -> Path:
    """Export Hardhat giả, hợp lệ, khớp nội dung contracts/*.sol hiện tại."""
    d.mkdir(parents=True, exist_ok=True)
    sources = {f"project/contracts/{p.name}": {"sha256": _sha(p)} for p in (ROOT / "contracts").glob("*.sol")}
    names = [p.stem for p in (ROOT / "contracts").glob("*.sol")]
    meta = {"_format": A.BUILD_FORMAT, "compiler": {"version": "0.8.24"}, "sources": sources,
            "contracts": {n: {"buildInfoId": build_id} for n in names}}
    (d / "build.json").write_text(json.dumps(meta), encoding="utf-8")
    for n in names:
        art = {"_format": A.EXPORT_FORMAT, "contractName": n, "abi": [], "bytecode": bytecode, "buildInfoId": build_id}
        (d / f"{n}.artifact.json").write_text(json.dumps(art), encoding="utf-8")
    return d


@pytest.fixture
def hardhat_mode(monkeypatch, tmp_path):
    """Chế độ hardhat, export giả hợp lệ, và nguồn legacy trỏ sang thư mục RỖNG."""
    export = _fake_export(tmp_path / "export")
    empty = tmp_path / "legacy-rong"
    empty.mkdir()
    monkeypatch.setenv("ARTIFACT_SOURCE", "hardhat")
    monkeypatch.setenv("HARDHAT_EXPORT_DIR", str(export))
    monkeypatch.setenv("LEGACY_BUILD_DIR", str(empty))
    return export


def test_hardhat_doc_duoc_khi_legacy_rong(hardhat_mode):
    art = A.load("DepegRegistry")
    assert art["source"] == "hardhat" and art["bytecode"] == "0x6080604052"


def test_hardhat_thieu_export_khong_quay_sang_build(monkeypatch, tmp_path):
    """build/ thật vẫn còn trên đĩa, nhưng chọn hardhat mà thiếu export thì phải lỗi."""
    monkeypatch.setenv("ARTIFACT_SOURCE", "hardhat")
    monkeypatch.setenv("HARDHAT_EXPORT_DIR", str(tmp_path / "khong-co"))
    with pytest.raises(A.ArtifactError, match="Thiếu build.json"):
        A.load("DepegRegistry")


def test_deploy_script_hardhat_thieu_export_bao_loi(monkeypatch, tmp_path):
    spec = importlib.util.spec_from_file_location("deploy_neg", ROOT / "scripts" / "deploy.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    monkeypatch.setenv("ARTIFACT_SOURCE", "hardhat")
    monkeypatch.setenv("HARDHAT_EXPORT_DIR", str(tmp_path / "khong-co"))
    with pytest.raises(mod.DeployError, match="Thiếu build.json"):
        mod.load_artifact("DepegRegistry")


def test_hardhat_build_json_hong(hardhat_mode):
    (hardhat_mode / "build.json").write_text("{khong phai json", encoding="utf-8")
    with pytest.raises(A.ArtifactError, match="hỏng"):
        A.load("DepegRegistry")


def test_hardhat_artifact_hong(hardhat_mode):
    (hardhat_mode / "DepegRegistry.artifact.json").write_text("[", encoding="utf-8")
    with pytest.raises(A.ArtifactError, match="hỏng"):
        A.load("DepegRegistry")


def test_hardhat_sai_dinh_dang(hardhat_mode):
    p = hardhat_mode / "DepegRegistry.artifact.json"
    art = json.loads(p.read_text(encoding="utf-8"))
    art["_format"] = "hh3-artifact-1"
    p.write_text(json.dumps(art), encoding="utf-8")
    with pytest.raises(A.ArtifactError, match="sai định dạng"):
        A.load("DepegRegistry")


def test_hardhat_khong_co_bytecode(hardhat_mode):
    p = hardhat_mode / "DepegRegistry.artifact.json"
    art = json.loads(p.read_text(encoding="utf-8"))
    art["bytecode"] = "0x"
    p.write_text(json.dumps(art), encoding="utf-8")
    with pytest.raises(A.ArtifactError, match="không có bytecode"):
        A.load("DepegRegistry")


def test_hardhat_buildinfo_khong_khop(hardhat_mode):
    p = hardhat_mode / "DepegRegistry.artifact.json"
    art = json.loads(p.read_text(encoding="utf-8"))
    art["buildInfoId"] = "bi-khac"
    p.write_text(json.dumps(art), encoding="utf-8")
    with pytest.raises(A.ArtifactError, match="buildInfoId"):
        A.load("DepegRegistry")


def test_hardhat_nguon_da_doi_so_voi_luc_build(hardhat_mode):
    """Export build từ nội dung .sol khác nội dung hiện tại -> artifact cũ, phải lỗi (so sha256, không mtime)."""
    p = hardhat_mode / "build.json"
    meta = json.loads(p.read_text(encoding="utf-8"))
    meta["sources"]["project/contracts/DepegRegistry.sol"]["sha256"] = "0" * 64
    p.write_text(json.dumps(meta), encoding="utf-8")
    with pytest.raises(A.ArtifactError, match="đã đổi so với lúc build"):
        A.load("DepegRegistry")


def test_hardhat_thieu_mot_nguon_sol(hardhat_mode):
    p = hardhat_mode / "build.json"
    meta = json.loads(p.read_text(encoding="utf-8"))
    del meta["sources"]["project/contracts/DepegEventCertificate.sol"]
    p.write_text(json.dumps(meta), encoding="utf-8")
    with pytest.raises(A.ArtifactError, match="chưa có trong export"):
        A.load("DepegRegistry")


def test_legacy_thieu_build_bao_loi(monkeypatch, tmp_path):
    monkeypatch.setenv("ARTIFACT_SOURCE", "legacy")
    monkeypatch.setenv("LEGACY_BUILD_DIR", str(tmp_path))
    with pytest.raises(A.ArtifactError, match="Thiếu build/DepegRegistry.json"):
        A.load("DepegRegistry")
