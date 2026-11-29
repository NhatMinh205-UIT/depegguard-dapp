"""Test scripts/deploy.py trên eth-tester (không cần mạng, không cần .env).

Cần có build/ trước:   python scripts/compile.py
Chạy:                  pytest tests/test_deploy.py -v
"""
import importlib.util
import json
from pathlib import Path

import pytest
from eth_account import Account

ROOT = Path(__file__).resolve().parents[1]

_spec = importlib.util.spec_from_file_location("deploy_script", ROOT / "scripts" / "deploy.py")
deploy = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(deploy)


@pytest.fixture(autouse=True)
def _co_build():
    """Hai artifact phải có và hợp lệ ở nguồn đang chọn (ARTIFACT_SOURCE); không kiểm thẳng build/."""
    from conftest import load_artifact_or_fail
    for name in ("DepegRegistry", "DepegEventCertificate"):
        load_artifact_or_fail(name)


@pytest.fixture
def no_dotenv(monkeypatch):
    """Không đọc .env thật của máy (tránh test lỡ chạm RPC thật) và xoá biến môi trường liên quan."""
    import dotenv
    monkeypatch.setattr(dotenv, "load_dotenv", lambda *a, **k: False)
    for name in ("RPC_URL", "DEPLOYER_PRIVATE_KEY", "CHAIN_ID", "PUBLISHER_ADDRESS", "VERIFIER_ADDRESS", "MINTER_ADDRESS"):
        monkeypatch.delenv(name, raising=False)
    deploy._SECRETS.clear()


# --- chạy trọn vẹn trên eth-tester ------------------------------------------------------

def test_deploy_tester_tron_ven(no_dotenv):
    """Tiêu chí 'Xong khi' Bước 7: hai contract có địa chỉ, role đã cấp, getProvenance đúng hai băm
    (run() tự đọc lại từ chuỗi và ném lỗi nếu có kiểm tra nào không đạt)."""
    result = deploy.run("tester")
    assert result["network"] == "tester"
    assert deploy.Web3.is_address(result["registry"]) and deploy.Web3.is_address(result["certificate"])
    assert result["registry"] != result["certificate"]
    roles = result["roles"]
    assert roles["minter"] == roles["verifier"]                       # mặc định: ví verifier giữ MINTER_ROLE
    assert {"deploy DepegRegistry", "deploy DepegEventCertificate", "setProvenance (2 băm đóng băng)"} <= set(result["txs"])
    source = json.loads((ROOT / "sample_data" / "alerts.json").read_text(encoding="utf-8"))["source"]
    assert result["provenance"] == {"codeTreeSha256": "0x" + source["codeTreeSha256"], "xySha256": "0x" + source["xySha256"]}


def test_deploy_tester_voi_certificate_v2_kiem_registry(no_dotenv, capsys):
    """CV2-5: pipeline cũ deploy được Certificate v2 (constructor nhận địa chỉ Registry) và tự kiểm
    Certificate.registry() trỏ đúng Registry vừa deploy (dòng kiểm chỉ có khi ABI có hàm registry)."""
    result = deploy.run("tester")
    out = capsys.readouterr().out
    assert "OK  Certificate.registry() trỏ đúng Registry" in out
    assert "LOI" not in out
    art = deploy.load_artifact("DepegEventCertificate")
    ctor = next(x for x in art["abi"] if x["type"] == "constructor")
    assert [i["type"] for i in ctor["inputs"]] == ["address"]
    assert not any(x.get("name") == "linkCertificate" for x in art["abi"])
    assert result["certificate"] != result["registry"]


def test_deploy_tester_nhan_dia_chi_vai_tro(no_dotenv):
    pub, ver, mint = (Account.create().address for _ in range(3))
    result = deploy.run("tester", publisher=pub, verifier=ver, minter=mint)
    assert result["roles"] == {"publisher": pub, "verifier": ver, "minter": mint}


def test_dry_run_khong_gui_giao_dich(no_dotenv):
    assert deploy.run("tester", dry_run=True)["dryRun"] is True


def test_out_ghi_tep_ket_qua_khong_chua_khoa(no_dotenv, tmp_path):
    out = tmp_path / "ketqua.json"
    deploy.run("tester", out_path=out)
    data = json.loads(out.read_text(encoding="utf-8"))
    assert "registry" in data and "certificate" in data
    assert not any(k for k in data if "key" in k.lower() or "private" in k.lower())   # tệp kết quả không có khoá


# --- bí mật không được lọt ra ngoài ---------------------------------------------------------

def test_khoa_rieng_khong_xuat_hien_trong_dau_ra(no_dotenv, monkeypatch, capsys):
    known = Account.create()
    monkeypatch.setattr(deploy.Account, "create", staticmethod(lambda: known))
    deploy.run("tester")
    captured = capsys.readouterr()
    key_hex = known.key.hex()
    assert key_hex not in captured.out + captured.err
    assert "0x" + key_hex not in captured.out + captured.err


def test_redact_che_khoa_va_url():
    deploy._SECRETS.clear()
    deploy.protect("0x" + "ab" * 32)
    deploy.protect("https://x.example/v3/APIKEY123456")
    text = f"loi: {'ab' * 32} va 0x{'ab' * 32} va https://x.example/v3/APIKEY123456 xong"
    cleaned = deploy.redact(text)
    assert "abab" not in cleaned and "APIKEY123456" not in cleaned
    deploy._SECRETS.clear()


# --- cấu hình Sepolia sai phải bị từ chối, không đụng tới mạng ----------------------------------

def test_sepolia_thieu_rpc_url_bi_tu_choi(no_dotenv, capsys):
    assert deploy.main(["--network", "sepolia", "--dry-run"]) == 1
    assert "RPC_URL" in capsys.readouterr().err


def test_sepolia_gia_tri_mau_coi_nhu_chua_dat(no_dotenv, monkeypatch, capsys):
    monkeypatch.setenv("RPC_URL", "https://sepolia.infura.io/v3/YOUR_INFURA_KEY")
    monkeypatch.setenv("DEPLOYER_PRIVATE_KEY", "0xYOUR_TESTNET_PRIVATE_KEY")
    assert deploy.main(["--network", "sepolia"]) == 1
    assert "RPC_URL" in capsys.readouterr().err


def test_sepolia_khoa_sai_dinh_dang_khong_bi_in_lai(no_dotenv, monkeypatch, capsys):
    monkeypatch.setenv("RPC_URL", "http://127.0.0.1:9/v3/SECRETAPIKEY1234567890")
    monkeypatch.setenv("DEPLOYER_PRIVATE_KEY", "khong-phai-khoa-hop-le-123456")
    assert deploy.main(["--network", "sepolia", "--dry-run"]) == 1
    captured = capsys.readouterr()
    assert "khong-phai-khoa" not in captured.out + captured.err
    assert "SECRETAPIKEY" not in captured.out + captured.err


def test_dia_chi_vai_tro_sai_bi_tu_choi(no_dotenv, capsys):
    assert deploy.main(["--publisher", "khong-phai-dia-chi"]) == 1
    assert "publisher" in capsys.readouterr().err


# --- không deploy bytecode cũ ----------------------------------------------------------------------

def _legacy_build_in(tmp_path: Path) -> None:
    """Dựng build/<Tên>.json (định dạng legacy {abi, bytecode}) trong tmp_path từ artifact của nguồn ĐANG chọn.

    Nhờ vậy test cơ chế mtime của nguồn legacy chạy được ở cả hai chế độ ARTIFACT_SOURCE mà không đọc build/ thật.
    Tệp mới ghi có mtime = bây giờ (mới hơn .sol)."""
    for name in ("DepegRegistry", "DepegEventCertificate"):
        art = deploy.load_artifact(name)
        (tmp_path / f"{name}.json").write_text(json.dumps({"abi": art["abi"], "bytecode": art["bytecode"]}), encoding="utf-8")


def test_build_cu_hon_file_sol_bi_tu_choi(no_dotenv, monkeypatch, tmp_path):
    """Nguồn legacy: nếu contracts/*.sol mới hơn build/*.json thì từ chối deploy (tránh đưa bytecode cũ lên Sepolia).

    Mốc "cũ" lấy theo mtime của chính tệp .sol (trừ 1 giờ), không theo giờ hiện tại: test không còn phụ thuộc
    việc .sol được sửa/clone cách đây bao lâu."""
    import os
    _legacy_build_in(tmp_path)
    monkeypatch.setenv("ARTIFACT_SOURCE", "legacy")   # test kiểm cơ chế mtime của nguồn legacy
    sol_mtime = (ROOT / "contracts" / "DepegRegistry.sol").stat().st_mtime
    older = sol_mtime - 3600
    os.utime(tmp_path / "DepegRegistry.json", (older, older))
    monkeypatch.setattr(deploy, "BUILD_DIR", tmp_path)
    with pytest.raises(deploy.DeployError, match=r"contracts/DepegRegistry\.sol mới hơn build/DepegRegistry\.json"):
        deploy.run("tester")


def test_build_cung_moc_voi_sol_khong_bi_tu_choi(no_dotenv, monkeypatch, tmp_path):
    """Đối chứng cho test trên: build không cũ hơn .sol thì deploy chạy bình thường (điều kiện không bắt nhầm)."""
    import os
    _legacy_build_in(tmp_path)
    monkeypatch.setenv("ARTIFACT_SOURCE", "legacy")
    for name in ("DepegRegistry", "DepegEventCertificate"):
        sol_mtime = (ROOT / "contracts" / f"{name}.sol").stat().st_mtime
        os.utime(tmp_path / f"{name}.json", (sol_mtime, sol_mtime))
    monkeypatch.setattr(deploy, "BUILD_DIR", tmp_path)
    assert deploy.run("tester")["network"] == "tester"


# --- --registry: dùng lại Registry, chỉ deploy lại Certificate ---------------------------------------

@pytest.fixture
def chain(no_dotenv):
    """Một chuỗi eth-tester dùng chung cho nhiều lần run() (để Registry của lần 1 còn tồn tại ở lần 2)."""
    return deploy.connect("tester")


def nonce_of(chain) -> int:
    w3, deployer = chain
    return w3.eth.get_transaction_count(deployer.address, "pending")


def test_registry_dung_lai_chi_deploy_certificate_moi(chain):
    first = deploy.run("tester", connection=chain)
    second = deploy.run("tester", registry_address=first["registry"], connection=chain)
    assert second["registry"] == first["registry"]                       # Registry KHÔNG đổi
    assert second["certificate"] != first["certificate"]                 # Certificate là bản mới
    assert second["reusedRegistry"] is True and first["reusedRegistry"] is False
    assert set(second["txs"]) == {"deploy DepegEventCertificate", "grantRole MINTER (Certificate)"}   # không đụng Registry
    w3, _ = chain
    assert w3.eth.get_code(second["certificate"]) != b""


def transactions_to(w3, address: str, after_block: int) -> list:
    """Mọi giao dịch gửi tới `address` trong các block sau `after_block` (không dựa vào event: setProvenance không phát
    event nào, và cấp lại role đã có cũng không phát event)."""
    found = []
    for number in range(after_block + 1, w3.eth.get_block_number() + 1):
        found += [tx for tx in w3.eth.get_block(number, full_transactions=True)["transactions"] if tx["to"] == address]
    return found


def test_registry_dung_lai_khong_gui_giao_dich_len_registry(chain):
    """Sau lần dùng lại, Registry không nhận giao dịch nào: không cấp role lại, không ghi lại provenance."""
    first = deploy.run("tester", connection=chain)
    w3, deployer = chain
    before = w3.eth.get_block_number()
    second = deploy.run("tester", registry_address=first["registry"], connection=chain)
    assert w3.eth.get_block_number() > before                              # có giao dịch (deploy Certificate), không phải chạy rỗng
    assert transactions_to(w3, first["registry"], before) == []
    # Đối chứng: chính bộ dò này phải thấy một giao dịch gửi tới Registry nếu có (tránh test "xanh nhầm").
    # v2: setProvenance chỉ được một lần (PROV2) nên dùng giao dịch thành công khác: cấp lại role publisher đang giữ
    # (RB12 cho phép, không phát event, nhưng vẫn là một giao dịch gửi tới Registry).
    registry = w3.eth.contract(address=first["registry"], abi=deploy.load_artifact("DepegRegistry")["abi"])
    deploy.send(w3, deployer, registry.functions.grantRole(deploy.PUBLISHER_ROLE, first["roles"]["publisher"]), "doi-chung", {})
    assert len(transactions_to(w3, first["registry"], before)) == 1
    assert second["registry"] == first["registry"]


@pytest.mark.parametrize("make_address, message", [
    pytest.param(lambda chain, first: Account.create().address, "Không có contract", id="dia-chi-khong-co-contract"),
    pytest.param(lambda chain, first: first["certificate"], "không phải DepegRegistry", id="la-contract-khac-khong-phai-registry"),
])
def test_registry_sai_dia_chi_bi_tu_choi_truoc_khi_gui(chain, make_address, message):
    first = deploy.run("tester", connection=chain)
    nonce = nonce_of(chain)
    with pytest.raises(deploy.DeployError, match=message):
        deploy.run("tester", registry_address=make_address(chain, first), connection=chain)
    assert nonce_of(chain) == nonce                                        # chưa gửi giao dịch nào


def test_registry_dung_lai_sai_vi_vai_tro_bi_chan_truoc_khi_gui(chain):
    """Registry chưa cấp role cho ví này thì Certificate mới sẽ vô dụng: dừng trước khi tốn ETH."""
    first = deploy.run("tester", connection=chain)
    nonce = nonce_of(chain)
    with pytest.raises(deploy.DeployError, match="không khớp cấu hình"):
        deploy.run("tester", publisher=Account.create().address, registry_address=first["registry"], connection=chain)
    assert nonce_of(chain) == nonce


def test_registry_chua_neo_provenance_bi_chan(chain):
    w3, deployer = chain
    bare = deploy.deploy_contract(w3, deployer, "DepegRegistry", deploy.load_artifact("DepegRegistry"), [], {})
    nonce = nonce_of(chain)
    with pytest.raises(deploy.DeployError, match="không khớp cấu hình"):
        deploy.run("tester", registry_address=bare.address, connection=chain)
    assert nonce_of(chain) == nonce


def test_registry_dung_lai_voi_dry_run_khong_gui_gi(chain):
    first = deploy.run("tester", connection=chain)
    nonce = nonce_of(chain)
    assert deploy.run("tester", registry_address=first["registry"], dry_run=True, connection=chain)["dryRun"] is True
    assert nonce_of(chain) == nonce


def test_tep_ket_qua_giu_giao_dich_registry_va_ghi_certificate_cu(chain, tmp_path):
    out = tmp_path / "ketqua.json"
    first = deploy.run("tester", out_path=out, connection=chain)
    second = deploy.run("tester", registry_address=first["registry"], out_path=out, connection=chain)
    saved = json.loads(out.read_text(encoding="utf-8"))
    assert saved["registry"] == first["registry"] and saved["certificate"] == second["certificate"]
    assert saved["txs"]["deploy DepegRegistry"] == first["txs"]["deploy DepegRegistry"]        # bằng chứng Registry còn đó
    assert saved["txs"]["deploy DepegEventCertificate"] == second["txs"]["deploy DepegEventCertificate"]   # đã thay bằng bản mới
    assert saved["previousCertificates"] == [first["certificate"]]


def test_registry_la_dia_chi_sai_dinh_dang_bi_tu_choi(no_dotenv, capsys):
    assert deploy.main(["--registry", "khong-phai-dia-chi"]) == 1
    assert "registry" in capsys.readouterr().err


# --- constructor của Certificate: tự thích ứng theo ABI -----------------------------------------

@pytest.mark.parametrize("abi, expected", [
    pytest.param([{"type": "constructor", "inputs": []}], [], id="khong-tham-so"),
    pytest.param([], [], id="khong-co-muc-constructor"),
    pytest.param([{"type": "constructor", "inputs": [{"type": "address"}]}], ["0xREG"], id="nhan-dia-chi-registry"),
])
def test_ctor_args_theo_abi(abi, expected):
    assert deploy.certificate_ctor_args(abi, "0xREG") == expected


def test_ctor_args_chu_ky_la_bao_loi_ro_rang():
    with pytest.raises(deploy.DeployError, match="chữ ký lạ"):
        deploy.certificate_ctor_args([{"type": "constructor", "inputs": [{"type": "uint256"}, {"type": "address"}]}], "0xREG")
