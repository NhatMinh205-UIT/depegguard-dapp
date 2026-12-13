"""Test contract trên eth-tester (chuỗi giả chạy trong tiến trình Python, không cần testnet).

Cần có build/ trước:   python scripts/compile.py
Chạy:                  pytest tests/test_contracts.py -v

=== Cách dựng fixture (T3, T4 chép được) ==================================================
Mỗi test nhận một chuỗi MỚI (function scope), nên test không ảnh hưởng nhau.

    w3 = Web3(Web3.EthereumTesterProvider())              # 10 ví, mỗi ví 1.000.000 ETH giả
    admin, publisher, verifier, minter, stranger = w3.eth.accounts[:5]
    art = json.load(open("build/DepegRegistry.json"))      # {"abi": [...], "bytecode": "0x..."}
    C = w3.eth.contract(abi=art["abi"], bytecode=art["bytecode"])
    rc = w3.eth.wait_for_transaction_receipt(C.constructor().transact({"from": admin}))
    registry = w3.eth.contract(address=rc["contractAddress"], abi=art["abi"])
    registry.functions.grantRole(PUBLISHER_ROLE, publisher).transact({"from": admin})

Trong file này đã gói sẵn: fixture `w3`, `accounts`, `registry`, hàm `deploy`, `send`,
`block_now`, và `reverts` để kiểm giao dịch bị revert.

=== Điều đã đo trên máy (web3 8.0.0 + eth-tester 0.14.0b1 + py-evm 0.12.1b1) ================
* Role là bytes32. DEFAULT_ADMIN_ROLE = 32 byte 0. PUBLISHER_ROLE = keccak("PUBLISHER_ROLE").
  Truyền hex-string ngắn kiểu "0x00" thì web3 báo MismatchedABI: phải truyền đủ 32 byte.
* Giao dịch sẽ revert: transact()/call() ném eth_tester.exceptions.TransactionFailed
  (ước lượng gas thất bại nên giao dịch KHÔNG được gửi đi).
* Truyền sẵn gas (vd {"gas": 300000}) thì KHÔNG ném lỗi: giao dịch vào block với status 0.
  Đây là cách tạo giao dịch revert nhìn thấy được trên Etherscan (Bước 9 của kế hoạch T1).
* require("...") cho TransactionFailed('execution reverted: <thông báo>').
  Custom error của OpenZeppelin (sai role...) cho 'execution reverted: b"<selector 4 byte><tham số>"'
  nên cần revert_data() để đọc, đừng so chuỗi thô.
* block.timestamp của eth-tester bám giờ thật của máy (mỗi block tăng ít nhất 1 giây).
* w3.testing.timeTravel(X) đặt timestamp của block ĐANG CHỜ (block kế tiếp) đúng bằng X. Nhờ đó test được
  biên thời gian chính xác đến từng giây, không phụ thuộc đồng hồ máy (xem travel_to()).
"""
import ast
import contextlib
import json
import time
from pathlib import Path
from types import SimpleNamespace

import pytest
from eth_tester.exceptions import TransactionFailed
from web3 import Web3

ROOT = Path(__file__).resolve().parents[1]
BUILD_DIR = ROOT / "build"
CONTRACTS_DIR = ROOT / "contracts"

DEFAULT_ADMIN_ROLE = b"\x00" * 32
PUBLISHER_ROLE = Web3.keccak(text="PUBLISHER_ROLE")
VERIFIER_ROLE = Web3.keccak(text="VERIFIER_ROLE")
MINTER_ROLE = Web3.keccak(text="MINTER_ROLE")

ERR_UNAUTHORIZED = "AccessControlUnauthorizedAccount(address,bytes32)"
_REVERT_PREFIX = "execution reverted: "


# ---------------------------------------------------------------------------------------
# Hàm dùng chung
# ---------------------------------------------------------------------------------------

def load_artifact(name: str) -> dict:
    """Đọc artifact theo ARTIFACT_SOURCE (mặc định build/ của compile.py, hoặc export Hardhat).
    Thiếu, hỏng hoặc cũ hơn file .sol thì báo lỗi rõ ràng (không bỏ qua im lặng)."""
    from conftest import load_artifact_or_fail
    return load_artifact_or_fail(name)


def deploy(w3: Web3, artifact: dict, sender: str, *ctor_args):
    """Deploy một contract từ artifact {"abi", "bytecode"}, trả đối tượng contract."""
    factory = w3.eth.contract(abi=artifact["abi"], bytecode=artifact["bytecode"])
    receipt = w3.eth.wait_for_transaction_receipt(factory.constructor(*ctor_args).transact({"from": sender}))
    assert receipt["status"] == 1, "deploy thất bại"
    return w3.eth.contract(address=receipt["contractAddress"], abi=artifact["abi"])


def send(w3: Web3, fn, sender: str, **overrides):
    """Gửi giao dịch `fn` (vd registry.functions.grantRole(r, a)) từ `sender`, chờ biên nhận.

    Giao dịch sẽ revert thì ném TransactionFailed, trừ khi truyền gas=... (khi đó trả biên nhận status 0)."""
    return w3.eth.wait_for_transaction_receipt(fn.transact({"from": sender, **overrides}))


def block_now(w3: Web3) -> int:
    """Timestamp của block mới nhất (giây, unix UTC)."""
    return w3.eth.get_block("latest")["timestamp"]


def revert_data(exc: BaseException):
    """Tách lý do revert từ TransactionFailed. Trả (reason, data):
    * require/revert("...")  -> ("...", None)
    * custom error           -> (None, bytes)  với bytes = selector 4 byte + tham số đã mã hoá
    """
    msg = str(exc)
    body = msg[len(_REVERT_PREFIX):] if msg.startswith(_REVERT_PREFIX) else msg
    if body.startswith(("b'", 'b"')):
        try:
            return None, ast.literal_eval(body)
        except (ValueError, SyntaxError):
            pass
    return body, None


def error_selector(signature: str) -> bytes:
    """4 byte đầu của keccak(signature), vd 'AccessControlUnauthorizedAccount(address,bytes32)'."""
    return Web3.keccak(text=signature)[:4]


@contextlib.contextmanager
def reverts(*, reason: str | None = None, error: str | None = None):
    """Khối `with` yêu cầu bên trong PHẢI revert.

        with reverts(reason="coin khong hop le"):          # require("...") chứa chuỗi này
            send(w3, registry.functions.publishAlert(...), accounts.publisher)
        with reverts(error=ERR_UNAUTHORIZED):               # custom error theo chữ ký
            send(w3, registry.functions.grantRole(...), accounts.stranger)

    Không revert thì test thất bại (không thể "xanh nhầm"). Dùng cả reason lẫn error nếu cần.
    """
    with pytest.raises(TransactionFailed) as info:
        yield
    got_reason, got_data = revert_data(info.value)
    if reason is not None:
        assert got_reason is not None and reason in got_reason, \
            f"mong revert có thông báo {reason!r}, thực tế: reason={got_reason!r}, data={got_data!r}"
    if error is not None:
        assert got_data is not None and got_data[:4] == error_selector(error), \
            f"mong custom error {error}, thực tế: reason={got_reason!r}, data={got_data!r}"


# ---------------------------------------------------------------------------------------
# Fixture
# ---------------------------------------------------------------------------------------

@pytest.fixture(scope="session")
def registry_artifact() -> dict:
    return load_artifact("DepegRegistry")


@pytest.fixture
def w3() -> Web3:
    """Chuỗi eth-tester mới tinh cho mỗi test."""
    chain = Web3(Web3.EthereumTesterProvider())
    assert chain.is_connected()
    return chain


@pytest.fixture
def accounts(w3) -> SimpleNamespace:
    """Năm ví đầu của eth-tester, mỗi ví một vai trò."""
    a = w3.eth.accounts
    return SimpleNamespace(admin=a[0], publisher=a[1], verifier=a[2], minter=a[3], stranger=a[4])


@pytest.fixture
def registry(w3, accounts, registry_artifact):
    """DepegRegistry đã deploy bởi admin; publisher có PUBLISHER_ROLE, verifier có VERIFIER_ROLE."""
    reg = deploy(w3, registry_artifact, accounts.admin)
    send(w3, reg.functions.grantRole(PUBLISHER_ROLE, accounts.publisher), accounts.admin)
    send(w3, reg.functions.grantRole(VERIFIER_ROLE, accounts.verifier), accounts.admin)
    return reg


# ---------------------------------------------------------------------------------------
# Bước 4: eth-tester + web3 chạy được với bytecode thật
# ---------------------------------------------------------------------------------------

def test_deploy_registry_admin_co_role(registry, accounts):
    """Tiêu chí 'Xong khi' của Bước 4: deploy được DepegRegistry và hasRole(admin) trả True."""
    assert registry.functions.hasRole(DEFAULT_ADMIN_ROLE, accounts.admin).call() is True
    assert registry.functions.hasRole(DEFAULT_ADMIN_ROLE, accounts.stranger).call() is False


def test_hang_so_role_khop_contract(registry):
    """PUBLISHER_ROLE/VERIFIER_ROLE tính ở Python phải bằng giá trị contract trả về."""
    assert registry.functions.DEFAULT_ADMIN_ROLE().call() == DEFAULT_ADMIN_ROLE
    assert registry.functions.PUBLISHER_ROLE().call() == PUBLISHER_ROLE
    assert registry.functions.VERIFIER_ROLE().call() == VERIFIER_ROLE


def test_fixture_cap_dung_role(registry, accounts):
    has = lambda role, who: registry.functions.hasRole(role, who).call()  # noqa: E731
    assert has(PUBLISHER_ROLE, accounts.publisher) and not has(VERIFIER_ROLE, accounts.publisher)
    assert has(VERIFIER_ROLE, accounts.verifier) and not has(PUBLISHER_ROLE, accounts.verifier)
    for role in (PUBLISHER_ROLE, VERIFIER_ROLE, DEFAULT_ADMIN_ROLE):
        assert not has(role, accounts.stranger)


def test_sai_role_la_custom_error_doc_duoc(w3, registry, accounts):
    """Ví không phải admin gọi grantRole: OpenZeppelin ném custom error; đọc ra được ví và role bị thiếu."""
    with pytest.raises(TransactionFailed) as info:
        send(w3, registry.functions.grantRole(PUBLISHER_ROLE, accounts.stranger), accounts.stranger)
    reason, data = revert_data(info.value)
    assert reason is None and data is not None
    assert data[:4] == error_selector(ERR_UNAUTHORIZED)
    assert Web3.to_checksum_address(data[16:36]) == accounts.stranger   # ví bị từ chối
    assert data[36:68] == DEFAULT_ADMIN_ROLE                           # role cần có


def test_reverts_bat_custom_error(w3, registry, accounts):
    with reverts(error=ERR_UNAUTHORIZED):
        send(w3, registry.functions.grantRole(PUBLISHER_ROLE, accounts.stranger), accounts.stranger)
    assert registry.functions.hasRole(PUBLISHER_ROLE, accounts.stranger).call() is False


def test_reverts_khong_cho_xanh_nham(w3, registry, accounts):
    """Khối `with reverts()` mà bên trong KHÔNG revert thì phải thất bại."""
    with pytest.raises(pytest.fail.Exception):
        with reverts():
            send(w3, registry.functions.grantRole(PUBLISHER_ROLE, accounts.stranger), accounts.admin)


def test_revert_data_doc_thong_bao_require():
    assert revert_data(TransactionFailed("execution reverted: coin khong hop le")) == ("coin khong hop le", None)
    assert revert_data(TransactionFailed("khong co tien to")) == ("khong co tien to", None)


def test_gas_co_dinh_giao_dich_revert_van_len_chuoi(w3, registry, accounts):
    """Truyền sẵn gas thì giao dịch revert vẫn được gửi: vào block, status 0, không ném lỗi.
    Đây là cơ chế để có giao dịch 'Fail' trên Etherscan (Bước 9)."""
    receipt = send(w3, registry.functions.grantRole(PUBLISHER_ROLE, accounts.stranger),
                   accounts.stranger, gas=200_000)
    assert receipt["status"] == 0
    assert receipt["blockNumber"] >= 1
    assert registry.functions.hasRole(PUBLISHER_ROLE, accounts.stranger).call() is False


def test_thoi_gian_block_bam_gio_that(w3):
    """Ràng buộc 6 (hết horizon) và Bước 6.6 dựa vào việc block.timestamp ~ giờ hiện tại."""
    assert abs(block_now(w3) - time.time()) < 300


# ---------------------------------------------------------------------------------------
# Bước 6: logic DepegRegistry
# ---------------------------------------------------------------------------------------

DOWN, UP = 0, 1                                  # enum Direction
PENDING, CONFIRMED, NO_DEPEG = 0, 1, 2           # enum Outcome
SCORE_SCALE = 10**9
HOUR = 3600
INT32_MIN, INT32_MAX = -(2**31), 2**31 - 1
ALERTS_JSON = ROOT / "sample_data" / "alerts.json"

# Cảnh báo mẫu hợp lệ = dòng 0 của alerts.json (UST, dự báo 24h trước Terra). Thứ tự khoá = thứ tự tham số
# của publishAlert. Mỗi test chỉ đổi ĐÚNG trường cần thử, nên nếu revert thì chỉ do ràng buộc đó.
VALID = dict(coin="UST", predTs=1652022000, horizonH=24, dir=DOWN, scoreE9=4_027_313,
             thetaE9=15_256, devSignedBps=-24, evidenceCid="bafy-test")


# RB13: ngưỡng cố định của mô hình đóng băng, viết lại độc lập với contract. Ô khác không công bố được.
FROZEN_THETA = {("UST", 24, DOWN): 15_256, ("UST", 6, DOWN): 33_521,
                ("USDC", 24, DOWN): 29_810, ("USDC", 6, DOWN): 16_988}


def row(local_id: int) -> dict:
    """Các trường publishAlert của một dòng thật trong alerts.json (RB15: chỉ dòng của mô hình công bố được)."""
    a = json.loads(ALERTS_JSON.read_text(encoding="utf-8"))["alerts"][local_id]
    return dict(coin=a["coin"], predTs=a["predTs"], horizonH=a["horizonH"], dir=DOWN if a["dir"] == "down" else UP,
                scoreE9=a["scoreE9"], thetaE9=a["thetaE9"], devSignedBps=a["devSignedBps"])


# RB15 (v2.2): mọi cảnh báo công bố được đều là sự kiện 2022/2023 nên horizon đã hết. Không dựng được cảnh báo
# ở tương lai trên contract thật, nên các ca "attest trước khi hết horizon" (RB6) kiểm ở test Solidity.
SKIP_RB6 = pytest.mark.skip(reason="RB15: contract thật chỉ nhận 14 dòng lịch sử, horizon đã hết; RB6 kiểm ở test Solidity")


def publish_fn(registry, **override):
    """registry.functions.publishAlert(...) với VALID, ghi đè các trường trong `override`.
    Không ghi đè thetaE9 thì tự lấy đúng ngưỡng của ô (coin, horizon, hướng) nếu mô hình có ô đó."""
    unknown = set(override) - set(VALID)
    assert not unknown, f"tham số lạ: {unknown}"
    args = {**VALID, **override}
    if "thetaE9" not in override:
        args["thetaE9"] = FROZEN_THETA.get((args["coin"], args["horizonH"], args["dir"]), VALID["thetaE9"])
    return registry.functions.publishAlert(*args.values())


def publish(w3, registry, accounts, **override) -> int:
    """Publish bởi ví publisher, trả alertId lấy từ event AlertPublished."""
    receipt = send(w3, publish_fn(registry, **override), accounts.publisher)
    return registry.events.AlertPublished().process_receipt(receipt)[0]["args"]["alertId"]


def attest(w3, registry, accounts, alert_id: int, realized_dev_bps: int):
    """attestOutcome bởi ví verifier, trả biên nhận."""
    return send(w3, registry.functions.attestOutcome(alert_id, realized_dev_bps), accounts.verifier)


def get_alert(registry, alert_id: int) -> dict:
    """getAlert(...) thành dict theo tên trường trong ABI."""
    components = next(f for f in registry.abi if f.get("name") == "getAlert")["outputs"][0]["components"]
    return dict(zip((c["name"] for c in components), registry.functions.getAlert(alert_id).call()))


def travel_to(w3, timestamp: int) -> None:
    """Ép block KẾ TIẾP có timestamp đúng bằng `timestamp` (chỉ eth-tester; timestamp phải lớn hơn block hiện tại)."""
    w3.testing.timeTravel(timestamp)


def publish_in_future(w3, registry, accounts, horizon: int):
    """Publish một alert có predTs ở tương lai xa (chưa hết horizon). Trả (alertId, predTs)."""
    pred_ts = (block_now(w3) + 1_000_000) // HOUR * HOUR          # RB14: tròn giờ
    return publish(w3, registry, accounts, predTs=pred_ts, horizonH=horizon), pred_ts


# --- đọc/ghi cơ bản ------------------------------------------------------------------

def test_publish_and_read(w3, registry, accounts):
    """Publish hợp lệ, đọc lại bằng getAlert và getAlertsByCoin, đúng từng trường."""
    alert_id = publish(w3, registry, accounts)
    assert alert_id == 1
    assert get_alert(registry, alert_id) == {
        **VALID, "outcome": PENDING, "realizedDevBps": 0, "publisher": accounts.publisher, "exists": True,
    }
    assert registry.functions.getAlertsByCoin("UST").call() == [alert_id]


def test_alert_id_bat_dau_tu_1_va_tang_dan(w3, registry, accounts):
    ids = [publish(w3, registry, accounts, **row(i)) for i in range(3)]
    assert ids == [1, 2, 3]
    assert registry.functions.getAlertsByCoin("UST").call() == [1, 2, 3]


def test_publish_phat_event_alert_published(w3, registry, accounts):
    receipt = send(w3, publish_fn(registry), accounts.publisher)
    (event,) = registry.events.AlertPublished().process_receipt(receipt)
    args = event["args"]
    assert args["alertId"] == 1
    assert args["coin"] == Web3.keccak(text="UST")        # coin là `indexed string`: topic là băm của chuỗi
    assert (args["horizonH"], args["scoreE9"], args["thetaE9"], args["evidenceCid"]) == (24, 4_027_313, 15_256, "bafy-test")


def test_get_alerts_by_coin_tach_theo_coin(w3, registry, accounts):
    ust1 = publish(w3, registry, accounts, **row(0))
    usdc = publish(w3, registry, accounts, **row(5))
    ust2 = publish(w3, registry, accounts, **row(1))
    by_coin = lambda c: registry.functions.getAlertsByCoin(c).call()  # noqa: E731
    assert by_coin("UST") == [ust1, ust2]
    assert by_coin("USDC") == [usdc]
    assert by_coin("DAI") == [] and by_coin("USDT") == [] and by_coin("USDe") == []
    assert by_coin("ABC") == []                            # coin lạ: danh sách rỗng, không revert


@pytest.mark.parametrize("alert_id", [0, 1, 999])
def test_get_alert_id_khong_ton_tai_bi_revert(registry, alert_id):
    with reverts(reason="alert khong ton tai"):
        registry.functions.getAlert(alert_id).call()


def test_get_alert_id_ke_tiep_chua_publish_bi_revert(w3, registry, accounts):
    publish(w3, registry, accounts)
    assert get_alert(registry, 1)["exists"] is True
    with reverts(reason="alert khong ton tai"):
        registry.functions.getAlert(2).call()


# --- ràng buộc 1: role ---------------------------------------------------------------

@pytest.mark.parametrize("who", ["stranger", "verifier", "admin"])
def test_publish_thieu_publisher_role_bi_chan(w3, registry, accounts, who):
    with reverts(error=ERR_UNAUTHORIZED):
        send(w3, publish_fn(registry), getattr(accounts, who))
    assert registry.functions.getAlertsByCoin("UST").call() == []      # không để lại dấu vết


@pytest.mark.parametrize("who", ["stranger", "publisher", "admin"])
def test_attest_thieu_verifier_role_bi_chan(w3, registry, accounts, who):
    alert_id = publish(w3, registry, accounts)
    with reverts(error=ERR_UNAUTHORIZED):
        send(w3, registry.functions.attestOutcome(alert_id, -500), getattr(accounts, who))
    assert get_alert(registry, alert_id)["outcome"] == PENDING


# --- ràng buộc 2: điểm và ngưỡng -------------------------------------------------------

def test_score_vuot_thang_bi_revert(w3, registry, accounts):
    with reverts(reason="diem hoac nguong vuot thang"):
        send(w3, publish_fn(registry, scoreE9=SCORE_SCALE + 1), accounts.publisher)


def test_theta_vuot_thang_bi_revert(w3, registry, accounts):
    # score = đúng thang nên chỉ theta vượt; kiểm "vượt thang" được xét trước kiểm "score < theta".
    with reverts(reason="diem hoac nguong vuot thang"):
        send(w3, publish_fn(registry, scoreE9=SCORE_SCALE, thetaE9=SCORE_SCALE + 1), accounts.publisher)


def test_score_thap_hon_theta_bi_revert(w3, registry, accounts):
    with reverts(reason="diem thap hon nguong"):
        send(w3, publish_fn(registry, scoreE9=15_255, thetaE9=15_256), accounts.publisher)


@pytest.mark.parametrize("score", [
    pytest.param(15_256, id="score=theta"),
    pytest.param(SCORE_SCALE, id="score=thang"),
    pytest.param(4_027_314, id="score+1"),
])
def test_rb15_diem_khong_phai_cua_mo_hinh_bi_revert(w3, registry, accounts, score):
    """Điểm hợp lệ về thang và ngưỡng nhưng không phải điểm mô hình sinh ra cho dòng này."""
    with reverts(reason="canh bao khong thuoc mo hinh"):
        send(w3, publish_fn(registry, scoreE9=score), accounts.publisher)


def test_rb15_bia_canh_bao_sau_khi_biet_ket_qua_bi_revert(w3, registry, accounts):
    """Qua mọi luật cũ (coin, horizon, tròn giờ, đúng ngưỡng, điểm >= ngưỡng) nhưng không phải dòng của mô hình."""
    with reverts(reason="canh bao khong thuoc mo hinh"):
        send(w3, publish_fn(registry, predTs=1652108400, scoreE9=999_999_999, devSignedBps=-500), accounts.publisher)


def test_rb15_ca_14_dong_deu_cong_bo_duoc(w3, registry, accounts):
    ids = [publish(w3, registry, accounts, **row(i)) for i in range(14)]
    assert ids == list(range(1, 15))


@pytest.mark.parametrize("theta", [0, 1, 15_255, 15_257, 33_521, SCORE_SCALE])
def test_rb13_nguong_khac_nguong_cua_mo_hinh_bi_revert(w3, registry, accounts, theta):
    """Publisher không tự chọn ngưỡng. Ngưỡng 0 trước đây làm điểm nào cũng "vượt ngưỡng"."""
    with reverts(reason="nguong khong khop mo hinh"):
        send(w3, publish_fn(registry, scoreE9=SCORE_SCALE, thetaE9=theta), accounts.publisher)


@pytest.mark.parametrize("override", [
    pytest.param(dict(coin="DAI"), id="DAI"),
    pytest.param(dict(coin="USDT"), id="USDT"),
    pytest.param(dict(coin="USDe"), id="USDe"),
    pytest.param(dict(horizonH=1), id="horizon-1"),
    pytest.param(dict(dir=UP), id="huong-Up"),
])
def test_rb13_o_khong_co_trong_mo_hinh_bi_revert(w3, registry, accounts, override):
    with reverts(reason="nguong khong khop mo hinh"):
        send(w3, publish_fn(registry, **override), accounts.publisher)


@pytest.mark.parametrize("delta", [1, 59, 1800, HOUR - 1])
def test_rb14_predTs_khong_tron_gio_bi_revert(w3, registry, accounts, delta):
    """Trước đây đổi predTs vài giây là công bố lại được cùng một dự báo."""
    publish(w3, registry, accounts)
    with reverts(reason="predTs phai tron gio"):
        send(w3, publish_fn(registry, predTs=VALID["predTs"] + delta), accounts.publisher)


# --- ràng buộc 3: horizon ----------------------------------------------------------------

@pytest.mark.parametrize("horizon", [0, 2, 5, 7, 12, 23, 25, 48, 255])
def test_horizon_khong_phai_1_6_24_bi_revert(w3, registry, accounts, horizon):
    with reverts(reason="horizon phai la 1, 6 hoac 24"):
        send(w3, publish_fn(registry, horizonH=horizon), accounts.publisher)


@pytest.mark.parametrize("horizon", [6, 24])   # horizon 1 hợp lệ nhưng mô hình không có ngưỡng (RB13)
def test_horizon_hop_le_duoc_chap_nhan(w3, registry, accounts, horizon):
    alert_id = publish(w3, registry, accounts, **row({24: 0, 6: 7}[horizon]))
    assert get_alert(registry, alert_id)["horizonH"] == horizon


# --- ràng buộc 4: coin -------------------------------------------------------------------

@pytest.mark.parametrize("coin", ["ABC", "usdc", "dai", "USDE", "UST ", " UST", "", "BTC"])
def test_coin_khong_hop_le_bi_revert(w3, registry, accounts, coin):
    with reverts(reason="coin khong hop le"):
        send(w3, publish_fn(registry, coin=coin), accounts.publisher)


@pytest.mark.parametrize("coin", ["USDC", "UST"])   # DAI, USDT, USDe hợp lệ nhưng không có ngưỡng (RB13)
def test_coin_hop_le_duoc_chap_nhan(w3, registry, accounts, coin):
    alert_id = publish(w3, registry, accounts, **row({"UST": 0, "USDC": 5}[coin]))
    assert get_alert(registry, alert_id)["coin"] == coin
    assert registry.functions.getAlertsByCoin(coin).call() == [alert_id]


# --- ràng buộc 5: chống trùng ------------------------------------------------------------

def test_publish_trung_khoa_bi_revert(w3, registry, accounts):
    publish(w3, registry, accounts)
    with reverts(reason="canh bao da ton tai"):
        send(w3, publish_fn(registry), accounts.publisher)
    assert registry.functions.getAlertsByCoin("UST").call() == [1]


def test_doi_CID_van_bi_chan_trung(w3, registry, accounts):
    """Khoá chống trùng gồm (coin, predTs, horizonH, dir): cùng dòng, đổi CID vẫn là bản trùng."""
    publish(w3, registry, accounts)
    with reverts(reason="canh bao da ton tai"):
        send(w3, publish_fn(registry, evidenceCid="bafy-khac"), accounts.publisher)


@pytest.mark.parametrize("override", [
    pytest.param(dict(scoreE9=9_999_999), id="doi-score"),
    pytest.param(dict(devSignedBps=-500), id="doi-devSignedBps"),
    pytest.param(dict(scoreE9=9_999_999, devSignedBps=0, evidenceCid="bafy-khac"), id="doi-tat-ca-truong-phu"),
])
def test_rb15_sua_truong_cua_dong_da_cong_bo_bi_chan(w3, registry, accounts, override):
    """Đổi điểm hay độ lệch thì không còn là dòng của mô hình: bị chặn trước cả bước chống trùng."""
    publish(w3, registry, accounts)
    with reverts(reason="canh bao khong thuoc mo hinh"):
        send(w3, publish_fn(registry, **override), accounts.publisher)


@pytest.mark.parametrize("override", [
    pytest.param(row(7), id="doi-horizon"),       # cùng UST, cùng predTs, horizon 6h
    pytest.param(row(1), id="doi-predTs"),        # cùng UST 24h, giờ khác
    pytest.param(row(5), id="doi-coin"),          # USDC
])
def test_doi_thanh_phan_khoa_thi_khong_bi_chan(w3, registry, accounts, override):
    first = publish(w3, registry, accounts)
    second = publish(w3, registry, accounts, **override)
    assert (first, second) == (1, 2)


def test_van_bi_chan_trung_sau_khi_da_attest(w3, registry, accounts):
    alert_id = publish(w3, registry, accounts)
    attest(w3, registry, accounts, alert_id, -150)
    with reverts(reason="canh bao da ton tai"):
        send(w3, publish_fn(registry), accounts.publisher)


# --- attestOutcome: trạng thái -------------------------------------------------------------

@pytest.mark.parametrize("alert_id", [0, 99])
def test_attest_id_khong_ton_tai_bi_revert(w3, registry, accounts, alert_id):
    with reverts(reason="alert khong ton tai"):
        attest(w3, registry, accounts, alert_id, -150)


def test_attest_hai_lan_bi_revert_va_giu_ket_qua_dau(w3, registry, accounts):
    alert_id = publish(w3, registry, accounts)
    attest(w3, registry, accounts, alert_id, -150)
    with reverts(reason="da xac minh roi"):
        attest(w3, registry, accounts, alert_id, 0)             # lần hai khác kết quả: vẫn bị chặn
    stored = get_alert(registry, alert_id)
    assert (stored["outcome"], stored["realizedDevBps"]) == (CONFIRMED, -150)


# --- ràng buộc 6: không xác minh trước khi hết horizon -------------------------------------

@SKIP_RB6
def test_attest_ngay_khi_predTs_bang_block_hien_tai_bi_revert(w3, registry, accounts):
    alert_id = publish(w3, registry, accounts, predTs=block_now(w3) // HOUR * HOUR, horizonH=6)
    with reverts(reason="chua het horizon"):
        attest(w3, registry, accounts, alert_id, -500)
    assert get_alert(registry, alert_id)["outcome"] == PENDING


@SKIP_RB6
@pytest.mark.parametrize("horizon", [6, 24])
def test_attest_som_1_giay_bi_revert(w3, registry, accounts, horizon):
    alert_id, pred_ts = publish_in_future(w3, registry, accounts, horizon)
    deadline = pred_ts + horizon * HOUR
    travel_to(w3, deadline - 1)
    assert w3.eth.get_block("pending")["timestamp"] == deadline - 1      # chắc chắn đang thử đúng biên
    with reverts(reason="chua het horizon"):
        attest(w3, registry, accounts, alert_id, -500)
    assert get_alert(registry, alert_id)["outcome"] == PENDING


@SKIP_RB6
@pytest.mark.parametrize("horizon", [6, 24])
def test_attest_dung_thoi_diem_horizon_thi_qua(w3, registry, accounts, horizon):
    alert_id, pred_ts = publish_in_future(w3, registry, accounts, horizon)
    deadline = pred_ts + horizon * HOUR
    travel_to(w3, deadline)
    receipt = attest(w3, registry, accounts, alert_id, -500)
    assert receipt["status"] == 1
    assert w3.eth.get_block(receipt["blockNumber"])["timestamp"] == deadline   # giao dịch nằm đúng ở biên
    assert get_alert(registry, alert_id)["outcome"] == CONFIRMED


# --- chấm điểm: biên ngưỡng 100 bps ----------------------------------------------------------

@pytest.mark.parametrize("direction, realized, expected", [
    pytest.param(DOWN, -100, CONFIRMED, id="down_-100_dung-bien-Confirmed"),
    pytest.param(DOWN, -99, NO_DEPEG, id="down_-99_sat-bien-NoDepeg"),
    pytest.param(DOWN, -101, CONFIRMED, id="down_-101"),
    pytest.param(DOWN, 0, NO_DEPEG, id="down_0"),
    pytest.param(DOWN, 100, NO_DEPEG, id="down_+100_nguoc-huong"),
    pytest.param(DOWN, 5000, NO_DEPEG, id="down_+5000_nguoc-huong"),
    pytest.param(DOWN, INT32_MIN, CONFIRMED, id="down_int32-min"),
])
# Hướng Up: mô hình đóng băng không có ngưỡng nên contract thật không nhận cảnh báo Up (RB13).
# Nhánh chấm Up của attestOutcome được kiểm ở test Solidity (DepegRegistryTestCells).
def test_cham_diem_theo_nguong_100_bps(w3, registry, accounts, direction, realized, expected):
    alert_id = publish(w3, registry, accounts, dir=direction)       # predTs năm 2022 nên đã hết horizon
    receipt = attest(w3, registry, accounts, alert_id, realized)
    stored = get_alert(registry, alert_id)
    assert (stored["outcome"], stored["realizedDevBps"]) == (expected, realized)
    (event,) = registry.events.OutcomeAttested().process_receipt(receipt)
    assert (event["args"]["alertId"], event["args"]["outcome"], event["args"]["realizedDevBps"]) == (alert_id, expected, realized)


# --- provenance --------------------------------------------------------------------------------

def sample_provenance() -> tuple[bytes, bytes]:
    src = json.loads(ALERTS_JSON.read_text(encoding="utf-8"))["source"]
    return bytes.fromhex(src["codeTreeSha256"]), bytes.fromhex(src["xySha256"])


def test_provenance_ban_dau_bang_0(registry):
    assert tuple(registry.functions.getProvenance().call()) == (b"\x00" * 32, b"\x00" * 32)


@pytest.mark.parametrize("who", ["publisher", "verifier", "stranger"])
def test_set_provenance_khong_phai_admin_bi_chan(w3, registry, accounts, who):
    code_tree, xy = sample_provenance()
    with reverts(error=ERR_UNAUTHORIZED):
        send(w3, registry.functions.setProvenance(code_tree, xy), getattr(accounts, who))
    assert tuple(registry.functions.getProvenance().call()) == (b"\x00" * 32, b"\x00" * 32)


def test_set_provenance_admin_dat_va_doc_lai_dung(w3, registry, accounts):
    """Đặt hai băm đóng băng lấy từ alerts.json (đúng giá trị Bước 7 sẽ neo lên Sepolia); ai cũng đọc được."""
    code_tree, xy = sample_provenance()
    assert code_tree.hex() == "faa404cf234a0ab10f09bf5cd4697cbebc60becee621a164348d44f000d5f7d1"
    assert xy.hex() == "6fb1e45fe4d17f7be55d6d9ce78cc90fe30a91b5f8dc6c63e68839b8c6f2a396"
    send(w3, registry.functions.setProvenance(code_tree, xy), accounts.admin)
    assert tuple(registry.functions.getProvenance().call()) == (code_tree, xy)
    assert tuple(registry.functions.getProvenance().call({"from": accounts.stranger})) == (code_tree, xy)


# --- dữ liệu thật: 14 cảnh báo của mô hình ML ----------------------------------------------------

DIR_INDEX = {"down": DOWN, "up": UP}
OUTCOME_INDEX = {"ConfirmedDepeg": CONFIRMED, "NoDepeg": NO_DEPEG}


@pytest.fixture
def sample_published(w3, registry, accounts):
    """Publish cả 14 dòng của sample_data/alerts.json. Trả (các dòng, {localId: alertId})."""
    rows = json.loads(ALERTS_JSON.read_text(encoding="utf-8"))["alerts"]
    ids = {
        row["localId"]: publish(
            w3, registry, accounts, coin=row["coin"], predTs=row["predTs"], horizonH=row["horizonH"],
            dir=DIR_INDEX[row["dir"]], scoreE9=row["scoreE9"], thetaE9=row["thetaE9"],
            devSignedBps=row["devSignedBps"], evidenceCid=f"bafy-gia-{row['localId']}",
        )
        for row in rows
    }
    return rows, ids


def test_14_dong_that_publish_luu_dung_truong(registry, accounts, sample_published):
    rows, ids = sample_published
    assert len(rows) == 14
    assert sorted(ids.values()) == list(range(1, 15))
    for row in rows:
        stored = get_alert(registry, ids[row["localId"]])
        assert (stored["coin"], stored["predTs"], stored["horizonH"], stored["dir"],
                stored["scoreE9"], stored["thetaE9"], stored["devSignedBps"]) == (
            row["coin"], row["predTs"], row["horizonH"], DIR_INDEX[row["dir"]],
            row["scoreE9"], row["thetaE9"], row["devSignedBps"]), f"dòng localId={row['localId']}"
        assert (stored["outcome"], stored["publisher"], stored["exists"]) == (PENDING, accounts.publisher, True)


def test_14_dong_that_attest_khop_nhan_ml(w3, registry, accounts, sample_published):
    """Luật on-chain (ngưỡng 100 bps) phải tái tạo đúng nhãn của mô hình ML: 14/14, gồm 12 Confirmed + 2 NoDepeg."""
    rows, ids = sample_published
    for row in rows:
        attest(w3, registry, accounts, ids[row["localId"]], row["realizedDevBps"])

    on_chain = {row["localId"]: get_alert(registry, ids[row["localId"]])["outcome"] for row in rows}
    expected = {row["localId"]: OUTCOME_INDEX[row["expectedOutcome"]] for row in rows}
    mismatched = {i: (on_chain[i], expected[i]) for i in expected if on_chain[i] != expected[i]}
    assert not mismatched, f"dòng lệch nhãn (on-chain, mong đợi): {mismatched}"

    assert sum(1 for o in on_chain.values() if o == CONFIRMED) == 12
    assert sum(1 for o in on_chain.values() if o == NO_DEPEG) == 2
    assert not any(o == PENDING for o in on_chain.values())
    for row in rows:                                   # realizedDevBps cũng được lưu đúng
        assert get_alert(registry, ids[row["localId"]])["realizedDevBps"] == row["realizedDevBps"]


def test_14_dong_that_get_alerts_by_coin(registry, sample_published):
    rows, ids = sample_published
    by_coin = lambda c: registry.functions.getAlertsByCoin(c).call()  # noqa: E731
    for coin in ("UST", "USDC"):
        assert by_coin(coin) == sorted(ids[r["localId"]] for r in rows if r["coin"] == coin)
    assert len(by_coin("UST")) == 10 and len(by_coin("USDC")) == 4
    assert by_coin("DAI") == [] and by_coin("USDT") == [] and by_coin("USDe") == []
