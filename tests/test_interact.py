"""Test scripts/interact.py trên eth-tester (không cần mạng, không cần .env, không gửi gì lên Sepolia).

Cần có build/ trước:   python scripts/compile.py
Chạy:                  pytest tests/test_interact.py -v
"""
import importlib.util
import json
from pathlib import Path

import pytest
from eth_abi import encode
from web3 import Web3
from web3.exceptions import ContractCustomError, ContractLogicError, ContractPanicError

ROOT = Path(__file__).resolve().parents[1]

_spec = importlib.util.spec_from_file_location("interact_script", ROOT / "scripts" / "interact.py")
interact = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(interact)
deploy = interact.deploy

PUB, VER = deploy.PUBLISHER_ROLE, deploy.VERIFIER_ROLE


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
    for name in ("RPC_URL", "DEPLOYER_PRIVATE_KEY", "PUBLISHER_PRIVATE_KEY", "VERIFIER_PRIVATE_KEY", "CHAIN_ID",
                 "PUBLISHER_ADDRESS", "VERIFIER_ADDRESS", "MINTER_ADDRESS", "REGISTRY_ADDRESS"):
        monkeypatch.delenv(name, raising=False)
    deploy._SECRETS.clear()


@pytest.fixture
def env(no_dotenv, tmp_path, monkeypatch):
    monkeypatch.setattr(interact, "EVIDENCE_LOG", tmp_path / "evidence.json")
    return interact.setup_tester()


def nonce(env, who: str) -> int:
    return env.w3.eth.get_transaction_count(env.wallets[who].address, "pending")


def all_nonces(env) -> dict:
    return {who: nonce(env, who) for who in ("deployer", "publisher", "verifier")}


def alerts_of(env, coin: str) -> list:
    return env.registry.functions.getAlertsByCoin(coin).call()


# --- các ca lỗi trên eth-tester -----------------------------------------------------------------

@pytest.mark.parametrize("name", list(interact.build_cases()))
def test_moi_ca_loi_vao_block_voi_status_0_dung_ly_do(env, name):
    result = interact.run_case(env, interact.build_cases()[name])
    assert result.status == "da-gui", result.message
    assert result.tx_hash
    receipt = env.w3.eth.get_transaction_receipt(result.tx_hash)
    assert receipt["status"] == 0                                        # giao dịch THẬT SỰ nằm trong block và bị Fail
    assert result.source.startswith("contracts/DepegRegistry.sol:")


def test_chay_het_cac_ca_va_khong_de_lai_dau_vet(env, capsys):
    assert interact.cmd_errors(env, None) == 0
    out = capsys.readouterr().out
    assert "7 đã gửi, 0 mô phỏng, 0 bỏ qua, 0 lỗi" in out
    fails = [r for r in env.records if r["status"] == "Fail"]
    assert len(fails) == 7
    assert sum(1 for r in env.records if r["status"] == "Success") == 1  # chỉ giao dịch chuẩn bị (alert tạm)
    # Các giao dịch lỗi không ghi gì vào Registry: không có cảnh báo UST nào; chỉ có alert tạm của ca chưa-hết-horizon
    assert alerts_of(env, "UST") == []
    pending = alerts_of(env, "USDC")
    assert len(pending) == 1
    assert interact.alert_dict(env.registry, pending[0])["outcome"] == 0   # Pending: lần attest quá sớm bị chặn


def test_source_ref_tro_dung_dong_chua_rang_buoc():
    lines = interact.REGISTRY_SOL.read_text(encoding="utf-8").splitlines()
    for case in interact.build_cases().values():
        number = int(interact.source_ref(case.source_hint).rsplit(":", 1)[1])
        assert case.source_hint in lines[number - 1], case.name


def test_giao_dich_loi_can_gas_truyen_san(env):
    """Tiền đề của 'mẹo bắt buộc': không truyền gas thì ước lượng gas thất bại và giao dịch KHÔNG được gửi."""
    call = interact.build_cases()["horizon-sai"].build(env)
    before = env.w3.eth.get_block_number()
    with pytest.raises(Exception):
        deploy.send(env.w3, env.wallets["publisher"], call, "khong-gas", {}, expect_failure=True)
    assert env.w3.eth.get_block_number() == before                       # chưa có block nào: chẳng có gì để chụp
    deploy.send(env.w3, env.wallets["publisher"], call, "co-gas", {}, gas=interact.REVERT_GAS, expect_failure=True)
    assert env.w3.eth.get_block_number() == before + 1                   # truyền gas thì giao dịch vào block


def test_expect_failure_ma_giao_dich_thanh_cong_thi_bao_loi(env):
    # Giao dịch chắc chắn thành công: cấp PUBLISHER cho một ví mới chưa có role nào (v2: ví verifier giữ VERIFIER
    # nên không được nhận PUBLISHER theo RB12).
    ok_call = env.registry.functions.grantRole(PUB, Web3.to_checksum_address("0x" + "ab" * 20))
    with pytest.raises(deploy.DeployError, match="lẽ ra phải bị revert"):
        deploy.send(env.w3, env.wallets["deployer"], ok_call, "thanh-cong-bat-ngo", {}, gas=200_000, expect_failure=True)


# --- bảo vệ: không gửi nhầm --------------------------------------------------------------------

def test_sai_role_bo_qua_khi_vi_da_co_role(env, monkeypatch):
    """Ví đóng vai 'không có role' mà thực ra có PUBLISHER_ROLE thì ca 'sai-role' phải bỏ qua, không gửi gì.

    v1 dựng tình huống bằng cách cấp PUBLISHER cho ví admin; v2 cấm điều đó (RB12, xem test dưới). Nên ở đây cho ví
    'không role' trỏ sang ví publisher (đang có PUBLISHER_ROLE): cùng điều kiện mà bộ chặn cần phát hiện."""
    monkeypatch.setattr(env, "signer", lambda name: env.wallets["publisher" if name == "stranger" else name])
    before = all_nonces(env)
    result = interact.run_case(env, interact.build_cases()["sai-role"])
    assert result.status == "bo-qua" and "đang CÓ" in result.message
    assert all_nonces(env) == before                                     # không gửi giao dịch nào


def test_vi_admin_khong_the_nhan_role_nghiep_vu(env):
    """RB12: ví admin (đóng vai 'không role' của các ca sai-role) không thể được cấp PUBLISHER/VERIFIER,
    nên trên Registry v2 ca sai-role luôn ký bằng một ví thật sự thiếu role."""
    for role in (PUB, VER):
        with pytest.raises(Exception):
            deploy.send(env.w3, env.wallets["deployer"], env.registry.functions.grantRole(role, env.wallets["deployer"].address), "cap", {})
        assert not env.registry.functions.hasRole(role, env.wallets["deployer"].address).call()


def test_ca_can_role_bo_qua_khi_vi_thieu_role(env):
    """Ví publisher chưa có role: gửi 'horizon sai' sẽ revert vì SAI ROLE, là bằng chứng sai chỗ. Phải bỏ qua."""
    deploy.send(env.w3, env.wallets["deployer"], env.registry.functions.revokeRole(PUB, env.wallets["publisher"].address), "thu-hoi", {})
    before = all_nonces(env)
    result = interact.run_case(env, interact.build_cases()["horizon-sai"])
    assert result.status == "bo-qua" and "PUBLISHER_ROLE" in result.message
    assert all_nonces(env) == before


def test_chua_het_horizon_bo_qua_khi_publisher_thieu_role_de_chuan_bi(env):
    """Ca này tự publish một alert tạm trước. Ví publisher thiếu role thì không được thử publish rồi mới lỗi giữa chừng."""
    deploy.send(env.w3, env.wallets["deployer"], env.registry.functions.revokeRole(PUB, env.wallets["publisher"].address), "thu-hoi", {})
    before = all_nonces(env)
    result = interact.run_case(env, interact.build_cases()["chua-het-horizon"])
    assert result.status == "bo-qua" and "không chuẩn bị được alert tạm" in result.message
    assert all_nonces(env) == before
    assert alerts_of(env, "USDC") == []


def test_ca_se_thanh_cong_thi_khong_gui(env):
    valid = interact.Case("hop-le", "ca hợp lệ (không được gửi)", "onlyRole(PUBLISHER_ROLE)", "publisher",
                          build=lambda e: interact.publish_fn(e), expect_reason="gì-đó", needs_role=PUB)
    before = all_nonces(env)
    result = interact.run_case(env, valid)
    assert result.status == "loi" and "THÀNH CÔNG" in result.message
    assert all_nonces(env) == before
    assert alerts_of(env, "UST") == []                                   # alert KHÔNG bị publish


def test_revert_sai_ly_do_thi_khong_gui(env):
    wrong = interact.Case("sai-ly-do", "mong đợi sai lý do", "horizon phai la 1, 6 hoac 24", "publisher",
                          build=lambda e: interact.publish_fn(e, horizonH=12), expect_reason="coin khong hop le", needs_role=PUB)
    before = all_nonces(env)
    result = interact.run_case(env, wrong)
    assert result.status == "loi" and "sai lý do" in result.message
    assert all_nonces(env) == before


def test_mo_phong_khong_gui_giao_dich_nao(env, capsys):
    env.send = False
    before_nonces, before_block = all_nonces(env), env.w3.eth.get_block_number()
    assert interact.cmd_errors(env, None) == 0
    assert "0 đã gửi, 6 mô phỏng, 1 bỏ qua, 0 lỗi" in capsys.readouterr().out
    assert all_nonces(env) == before_nonces and env.w3.eth.get_block_number() == before_block
    assert env.records == []
    # ca cần giao dịch chuẩn bị thì chỉ bỏ qua khi mô phỏng
    assert interact.run_case(env, interact.build_cases()["chua-het-horizon"]).status == "bo-qua"


def test_ten_ca_khong_co_thi_bao_loi(env):
    with pytest.raises(deploy.DeployError, match="ca không có"):
        interact.cmd_errors(env, ["khong-co"])


# --- đúng tình huống Sepolia hôm nay: chỉ có ví deployer, chưa cấp role phụ ------------------------------

@pytest.fixture
def sepolia_nhu_hom_nay(no_dotenv, tmp_path, monkeypatch):
    """Giả lập Sepolia bằng eth-tester: Registry đã deploy với role cho hai ví lạ (như ví của Kiên), còn ta chỉ có ví deployer."""
    monkeypatch.setattr(interact, "EVIDENCE_LOG", tmp_path / "evidence.json")
    w3, deployer = deploy.connect("tester")
    import contextlib
    import io
    with contextlib.redirect_stdout(io.StringIO()):
        result = deploy.run("tester", publisher=interact.Account.create().address, verifier=interact.Account.create().address,
                            connection=(w3, deployer))
    monkeypatch.setattr(interact.deploy, "connect", lambda network: (w3, deployer))
    return result["registry"]


def test_sepolia_hom_nay_mo_phong_chi_hai_ca_sai_role_chay_duoc(sepolia_nhu_hom_nay, capsys):
    env = interact.setup_sepolia(sepolia_nhu_hom_nay, send=False)
    assert env.wallets["publisher"] is env.wallets["deployer"] is env.wallets["verifier"]   # mặc định: cùng ví deployer
    before = env.w3.eth.get_block_number()
    assert interact.cmd_errors(env, None) == 0
    out = capsys.readouterr().out
    assert "Chế độ MÔ PHỎNG" in out
    assert "2 mô phỏng, 5 bỏ qua" in out
    assert env.w3.eth.get_block_number() == before


def test_sepolia_hom_nay_gui_that_chi_gui_hai_ca_sai_role(sepolia_nhu_hom_nay, capsys, tmp_path):
    env = interact.setup_sepolia(sepolia_nhu_hom_nay, send=True)
    assert interact.cmd_errors(env, None) == 0
    out = capsys.readouterr().out
    assert "2 đã gửi, 0 mô phỏng, 5 bỏ qua, 0 lỗi" in out
    assert [r["case"] for r in env.records] == ["sai-role", "sai-role-attest"]
    assert all(r["status"] == "Fail" for r in env.records)
    log = json.loads((tmp_path / "evidence.json").read_text(encoding="utf-8"))   # nhật ký bằng chứng được ghi
    assert [e["case"] for e in log] == ["sai-role", "sai-role-attest"]
    assert all(e["txHash"].startswith("0x") and e["registry"] == env.registry.address for e in log)


def test_setup_sepolia_thieu_dia_chi_registry(no_dotenv, monkeypatch):
    w3, deployer = deploy.connect("tester")
    monkeypatch.setattr(interact.deploy, "connect", lambda network: (w3, deployer))
    with pytest.raises(deploy.DeployError, match="Thiếu địa chỉ Registry"):
        interact.setup_sepolia("", send=False)


def test_setup_sepolia_tu_choi_dia_chi_khong_phai_registry(no_dotenv, monkeypatch):
    w3, deployer = deploy.connect("tester")
    monkeypatch.setattr(interact.deploy, "connect", lambda network: (w3, deployer))
    with pytest.raises(deploy.DeployError, match="Không có contract"):
        interact.setup_sepolia(interact.Account.create().address, send=False)


# --- lệnh thường: publish / attest / flow --------------------------------------------------------------

def test_flow_publish_roi_attest_khop_nhan_ml(env):
    interact.cmd_flow(env, [0, 7, 8])
    rows = {r["localId"]: r for r in interact.load_rows()}
    outcomes = {0: "Pending", 1: "ConfirmedDepeg", 2: "NoDepeg"}
    for local_id in (0, 7, 8):
        alert_id = interact.find_alert_id(env.registry, rows[local_id])
        assert alert_id is not None
        assert outcomes[interact.alert_dict(env.registry, alert_id)["outcome"]] == rows[local_id]["expectedOutcome"]


def test_publish_dong_da_co_thi_bao_loi_va_goi_y_lenh_errors(env):
    interact.cmd_publish(env, 0)
    with pytest.raises(deploy.DeployError, match="canh bao da ton tai"):
        interact.cmd_publish(env, 0)


def test_publish_thieu_role_bi_tu_choi(env):
    deploy.send(env.w3, env.wallets["deployer"], env.registry.functions.revokeRole(PUB, env.wallets["publisher"].address), "thu-hoi", {})
    with pytest.raises(deploy.DeployError, match="chưa có PUBLISHER_ROLE"):
        interact.cmd_publish(env, 0)


def test_attest_dong_chua_publish_bi_tu_choi(env):
    with pytest.raises(deploy.DeployError, match="chưa được publish"):
        interact.cmd_attest(env, local_id=0)


def test_attest_can_local_id_hoac_ca_hai_tham_so(env):
    with pytest.raises(deploy.DeployError, match="cần --local-id"):
        interact.cmd_attest(env, alert_id=1)


def test_localid_khong_ton_tai(env):
    with pytest.raises(deploy.DeployError, match="không có localId=99"):
        interact.cmd_publish(env, 99)


def test_publish_mo_phong_khong_gui(env, capsys):
    env.send = False
    before = all_nonces(env)
    assert interact.cmd_publish(env, 0) is None
    assert "mô phỏng" in capsys.readouterr().out and all_nonces(env) == before


# --- đọc lý do revert: eth-tester và node thật trả về hai dạng khác nhau -------------------------------------

UNAUTH = "0x" + Web3.keccak(text=interact.ERR_UNAUTHORIZED)[:4].hex() + encode(["address", "bytes32"], ["0x" + "11" * 20, VER]).hex()
ERRSTR = "0x08c379a0" + encode(["string"], ["coin khong hop le"]).hex()
PANIC = "0x4e487b71" + encode(["uint256"], [0x21]).hex()


@pytest.mark.parametrize("exc, expected", [
    pytest.param(ContractLogicError("execution reverted: coin khong hop le", data=ERRSTR), ("coin khong hop le", None), id="node-Error(string)"),
    pytest.param(ContractLogicError("execution reverted: horizon phai la 1, 6 hoac 24", data="no data"),
                 ("horizon phai la 1, 6 hoac 24", None), id="node-chi-co-message"),
    pytest.param(ContractLogicError("execution reverted", data="no data"), (None, None), id="node-khong-ly-do"),
])
def test_explain_revert_dang_require(exc, expected):
    assert interact.explain_revert(exc) == expected


def test_explain_revert_custom_error_va_panic():
    reason, data = interact.explain_revert(ContractCustomError("execution reverted", data=UNAUTH))
    assert reason is None and data[:4] == Web3.keccak(text=interact.ERR_UNAUTHORIZED)[:4]
    assert "thiếu VERIFIER_ROLE" in interact.describe(reason, data)
    assert interact.describe(*interact.explain_revert(ContractPanicError("execution reverted", data=PANIC))) == "Panic(0x21)"


def test_explain_revert_tu_eth_tester_that(env):
    """Lỗi do eth-tester thật ném ra (không dựng tay)."""
    sim = interact.simulate(interact.publish_fn(env, horizonH=12), env.wallets["publisher"].address)
    assert sim == ("horizon phai la 1, 6 hoac 24", None)
    unauthorized = interact.simulate(interact.publish_fn(env), env.wallets["deployer"].address)
    assert unauthorized[0] is None and "thiếu PUBLISHER_ROLE" in interact.describe(*unauthorized)


# --- bí mật và CLI -------------------------------------------------------------------------------------------

def test_khoa_rieng_khong_xuat_hien_trong_dau_ra(env, capsys):
    interact.cmd_errors(env, None)
    interact.cmd_flow(env, [0])
    captured = capsys.readouterr()
    for account in env.wallets.values():
        assert account.key.hex() not in captured.out + captured.err


def test_cli_tester_chi_cho_errors_va_flow(no_dotenv, capsys):
    assert interact.main(["list"]) == 1
    assert "eth-tester là chuỗi tạm thời" in capsys.readouterr().err


def test_cli_ten_ca_sai(no_dotenv, capsys):
    assert interact.main(["errors", "--case", "khong-co"]) == 1
    assert "ca không có" in capsys.readouterr().err


def test_cli_sepolia_thieu_cau_hinh_bi_tu_choi(no_dotenv, capsys):
    assert interact.main(["--network", "sepolia", "errors"]) == 1
    assert "RPC_URL" in capsys.readouterr().err


def test_cli_errors_tester_thoat_0(no_dotenv, capsys):
    assert interact.main(["errors", "--case", "sai-role", "horizon-sai"]) == 0
    assert "2 đã gửi" in capsys.readouterr().out
