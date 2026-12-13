"""Gọi DepegRegistry từ dòng lệnh và tạo các ca giao dịch LỖI để chụp bằng chứng Etherscan (Bước 9).

Mặc định chạy trên eth-tester (chuỗi giả, miễn phí). Với Sepolia, script MẶC ĐỊNH CHỈ MÔ PHỎNG (eth_call, không gửi gì);
muốn phát giao dịch thật phải thêm cờ --send.

    python scripts/interact.py errors                      # eth-tester: chạy mọi ca lỗi, xem bằng chứng
    python scripts/interact.py errors --case sai-role horizon-sai
    python scripts/interact.py flow --local-id 0 7         # eth-tester: publish rồi attest hai dòng của alerts.json
    python scripts/interact.py --network sepolia errors    # Sepolia: chỉ MÔ PHỎNG, không gửi giao dịch nào
    python scripts/interact.py --network sepolia --send errors --case sai-role   # Sepolia: GỬI THẬT
    python scripts/interact.py --network sepolia list      # đọc danh sách cảnh báo (chỉ đọc)
    python scripts/interact.py --network sepolia show 3

Ví trên Sepolia (khoá riêng chỉ đọc từ .env, không bao giờ in ra):
  DEPLOYER_PRIVATE_KEY    ví admin, cũng là "ví không có role" cho các ca sai role
  PUBLISHER_PRIVATE_KEY   ví có PUBLISHER_ROLE (mặc định: ví deployer)
  VERIFIER_PRIVATE_KEY    ví có VERIFIER_ROLE  (mặc định: ví deployer)
  REGISTRY_ADDRESS        địa chỉ Registry (hoặc --registry)
Script KHÔNG tự cấp role. Ca nào cần ví có role mà ví chưa có thì bị bỏ qua kèm lý do, thay vì gửi một giao dịch
revert vì sai role (bằng chứng sai chỗ).

Mỗi ca lỗi đều: (1) kiểm ví đúng điều kiện, (2) mô phỏng và xác nhận giao dịch sẽ revert ĐÚNG lý do, (3) chỉ khi đó mới
gửi với gas truyền sẵn (để giao dịch revert vẫn lên Etherscan), (4) xác nhận biên nhận status 0. Ca nào mô phỏng cho
thấy sẽ THÀNH CÔNG thì không gửi.
"""
import argparse
import ast
import contextlib
import io
import json
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

sys.path.insert(0, str(Path(__file__).resolve().parent))
import deploy  # noqa: E402  (dùng chung: nạp artifact, ký/gửi giao dịch, che bí mật)
from deploy import DeployError, say  # noqa: E402
from eth_abi import decode as abi_decode  # noqa: E402
from eth_account import Account  # noqa: E402
from eth_tester.exceptions import TransactionFailed  # noqa: E402
from web3 import Web3  # noqa: E402
from web3.exceptions import ContractLogicError  # noqa: E402
from web3.logs import DISCARD  # noqa: E402

ROOT = deploy.ROOT
REGISTRY_SOL = ROOT / "contracts" / "DepegRegistry.sol"
ALERTS_JSON = deploy.ALERTS_JSON
EVIDENCE_LOG = ROOT / "deployments" / "evidence_sepolia.json"   # bị .gitignore loại (deployments/*.json)

REVERT_GAS = 300_000          # đủ cho các require chạy trước mọi thao tác ghi; phần gas chưa dùng được hoàn lại
ERR_UNAUTHORIZED = "AccessControlUnauthorizedAccount(address,bytes32)"
ERROR_STRING_SELECTOR = bytes.fromhex("08c379a0")   # Error(string): require("...")
DOWN, UP = 0, 1
DIR_INDEX = {"down": DOWN, "up": UP}
ROLE_NAMES = {deploy.PUBLISHER_ROLE: "PUBLISHER_ROLE", deploy.VERIFIER_ROLE: "VERIFIER_ROLE", deploy.DEFAULT_ADMIN_ROLE: "DEFAULT_ADMIN_ROLE"}

# Cảnh báo hợp lệ = dòng 0 của alerts.json. Thứ tự khoá = thứ tự tham số của publishAlert.
VALID = dict(coin="UST", predTs=1652022000, horizonH=24, dir=DOWN, scoreE9=4_027_313,
             thetaE9=15_256, devSignedBps=-24, evidenceCid="bafy-evidence")


# ---------------------------------------------------------------------------------------
# Phân tích lỗi revert (eth-tester và node thật trả về hai dạng khác nhau)
# ---------------------------------------------------------------------------------------

def explain_revert(exc: BaseException) -> tuple[str | None, bytes | None]:
    """(reason, data) từ ngoại lệ revert của eth-tester hoặc của node thật (ContractLogicError, ContractCustomError...).
    reason: thông báo của require("..."). data: byte lỗi (custom error: selector 4 byte + tham số). Cái nào không có thì None."""
    # ContractLogicError của web3: str(exc) là một tuple ("message", "data"), nên phải đọc .message; TransactionFailed thì str(exc).
    text = exc.message if isinstance(getattr(exc, "message", None), str) else str(exc)
    data = None
    raw = getattr(exc, "data", None)
    if isinstance(raw, str) and raw.startswith("0x"):
        try:
            data = bytes.fromhex(raw[2:])
        except ValueError:
            data = None
    elif isinstance(raw, (bytes, bytearray)):
        data = bytes(raw)
    if data is None:
        body = text.split("execution reverted:", 1)[1].strip() if "execution reverted:" in text else text.strip()
        if body.startswith(("b'", 'b"')):                       # eth-tester in custom error dưới dạng repr của bytes
            try:
                data = ast.literal_eval(body)
            except (ValueError, SyntaxError):
                data = None
        if data is None:
            # node không trả lý do (chỉ "execution reverted") thì không đoán: trả None để ca bị dừng thay vì gửi bừa
            return (None if body in ("", "execution reverted") else body), None
    if data[:4] == ERROR_STRING_SELECTOR:
        try:
            return abi_decode(["string"], data[4:])[0], None
        except Exception:  # noqa: BLE001
            return None, data
    return None, data


def describe(reason: str | None, data: bytes | None) -> str:
    if reason is not None:
        return f"require: {reason!r}"
    if data is None:
        return "(không đọc được lý do)"
    if data[:4] == Web3.keccak(text=ERR_UNAUTHORIZED)[:4] and len(data) >= 68:
        who, role = Web3.to_checksum_address(data[16:36]), ROLE_NAMES.get(data[36:68], "0x" + data[36:68].hex())
        return f"custom error AccessControlUnauthorizedAccount(ví {who} thiếu {role})"
    if data[:4] == Web3.keccak(text="Panic(uint256)")[:4] and len(data) >= 36:
        return f"Panic(0x{int.from_bytes(data[4:36], 'big'):02x})"
    return f"custom error {data[:4].hex()}"


def simulate(call, sender: str):
    """Chạy thử bằng eth_call (không tốn gas, không đổi chuỗi). None nếu giao dịch sẽ THÀNH CÔNG, ngược lại (reason, data)."""
    try:
        call.call({"from": sender})
    except (TransactionFailed, ContractLogicError) as e:   # ContractCustomError/ContractPanicError là lớp con
        return explain_revert(e)
    return None


def source_ref(hint: str) -> str:
    """'contracts/DepegRegistry.sol:DÒNG' của đoạn code chứa `hint` (để chụp kèm đoạn Solidity của ràng buộc)."""
    for number, line in enumerate(REGISTRY_SOL.read_text(encoding="utf-8").splitlines(), 1):
        if hint in line:
            return f"contracts/DepegRegistry.sol:{number}"
    return "contracts/DepegRegistry.sol"


# ---------------------------------------------------------------------------------------
# Môi trường: chuỗi, Registry, các ví
# ---------------------------------------------------------------------------------------

@dataclass
class Env:
    network: str
    w3: Web3
    registry: object
    wallets: dict                       # deployer, publisher, verifier (LocalAccount)
    send: bool                          # False = chỉ mô phỏng
    records: list = field(default_factory=list)   # mọi giao dịch đã gửi, để ghi nhật ký bằng chứng
    scratch: dict = field(default_factory=dict)

    def signer(self, name: str):
        return self.wallets["deployer" if name == "stranger" else name]   # "ví không có role" = ví admin deployer

    def has_role(self, role: bytes, address: str) -> bool:
        return self.registry.functions.hasRole(role, address).call()


def setup_tester() -> Env:
    """Chuỗi eth-tester mới: deploy Registry + Certificate, cấp role cho hai ví vận hành mà ta nắm khoá."""
    w3, deployer = deploy.connect("tester")
    operators = {name: Account.create() for name in ("publisher", "verifier")}
    for account in operators.values():
        deploy.protect(account.key.hex())
        w3.eth.wait_for_transaction_receipt(
            w3.eth.send_transaction({"from": w3.eth.accounts[0], "to": account.address, "value": 10 * 10**18}))
    with contextlib.redirect_stdout(io.StringIO()):          # bỏ phần in của deploy.run: ở đây chỉ cần kết quả
        result = deploy.run("tester", publisher=operators["publisher"].address, verifier=operators["verifier"].address,
                            connection=(w3, deployer))
    registry = w3.eth.contract(address=result["registry"], abi=deploy.load_artifact("DepegRegistry")["abi"])
    return Env("tester", w3, registry, {"deployer": deployer, **operators}, send=True)


def setup_sepolia(registry_address: str, send: bool) -> Env:
    w3, deployer = deploy.connect("sepolia")
    address = registry_address or deploy.env("REGISTRY_ADDRESS")
    if not address:
        raise DeployError("Thiếu địa chỉ Registry: đặt REGISTRY_ADDRESS trong .env hoặc dùng --registry")
    registry = deploy.attach_registry(w3, deploy.load_artifact("DepegRegistry"), deploy.to_address("registry", address))
    wallets = {"deployer": deployer}
    for name in ("publisher", "verifier"):
        key = deploy.env(f"{name.upper()}_PRIVATE_KEY")
        if key:
            deploy.protect(key)
            try:
                wallets[name] = Account.from_key(key)
            except Exception:  # noqa: BLE001  (không đưa nội dung lỗi ra vì có thể kèm khoá)
                raise DeployError(f"{name.upper()}_PRIVATE_KEY không phải khoá riêng hợp lệ") from None
        else:
            wallets[name] = deployer
    return Env("sepolia", w3, registry, wallets, send=send)


# ---------------------------------------------------------------------------------------
# Dựng lệnh gọi
# ---------------------------------------------------------------------------------------

def load_rows() -> list[dict]:
    return json.loads(ALERTS_JSON.read_text(encoding="utf-8"))["alerts"]


def row_args(row: dict, cid: str = "") -> dict:
    return dict(coin=row["coin"], predTs=row["predTs"], horizonH=row["horizonH"], dir=DIR_INDEX[row["dir"]],
                scoreE9=row["scoreE9"], thetaE9=row["thetaE9"], devSignedBps=row["devSignedBps"],
                evidenceCid=cid or f"bafy-evidence-{row['localId']}")


def publish_fn(env: Env, **override):
    unknown = set(override) - set(VALID)
    if unknown:
        raise DeployError(f"tham số publishAlert lạ: {sorted(unknown)}")
    return env.registry.functions.publishAlert(*{**VALID, **override}.values())


def alert_dict(registry, alert_id: int) -> dict:
    components = next(f for f in registry.abi if f.get("name") == "getAlert")["outputs"][0]["components"]
    return dict(zip((c["name"] for c in components), registry.functions.getAlert(alert_id).call()))


def find_alert_id(registry, row: dict) -> int | None:
    """alertId của một dòng alerts.json đã publish (khớp coin, predTs, horizon, dir), hoặc None."""
    for alert_id in registry.functions.getAlertsByCoin(row["coin"]).call():
        a = alert_dict(registry, alert_id)
        if (a["predTs"], a["horizonH"], a["dir"]) == (row["predTs"], row["horizonH"], DIR_INDEX[row["dir"]]):
            return alert_id
    return None


def record(env: Env, label: str, receipt: dict, case: str = "") -> dict:
    tx_hash = Web3.to_hex(receipt["transactionHash"])
    entry = {"time": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "network": env.network, "case": case, "label": label,
             "txHash": tx_hash, "status": "Success" if receipt["status"] == 1 else "Fail",
             "explorer": deploy.tx_link(env.w3, tx_hash), "registry": env.registry.address}
    env.records.append(entry)
    return entry


# ---------------------------------------------------------------------------------------
# Các ca lỗi (mỗi ràng buộc một ca)
# ---------------------------------------------------------------------------------------

@dataclass
class Case:
    name: str
    constraint: str
    source_hint: str                       # chuỗi để tìm dòng code của ràng buộc trong DepegRegistry.sol
    signer: str                            # 'stranger' (ví không có role) | 'publisher' | 'verifier'
    build: Callable[[Env], object]
    expect_reason: str | None = None       # thông báo require mong đợi
    expect_error: str | None = None        # hoặc chữ ký custom error mong đợi
    needs_role: bytes | None = None        # ví ký PHẢI có role này (nếu không, revert sẽ là do sai role)
    needs_lack: bytes | None = None        # ví ký PHẢI KHÔNG có role này (ca sai role)
    prepare: Callable[[Env], None] | None = None   # giao dịch THÀNH CÔNG cần làm trước (chỉ khi gửi thật)
    prepare_needs: tuple[bytes, str] | None = None  # (role, tên ví) cần có để chuẩn bị


def _prepare_pending_alert(env: Env) -> None:
    """Publish một alert có predTs = giờ tròn của block hiện tại (chưa hết horizon) để làm ca 'attest quá sớm'.
    Dùng ô USDC 24h Down với đúng ngưỡng của mô hình (RB13); predTs làm tròn giờ (RB14)."""
    now = env.w3.eth.get_block("latest")["timestamp"] // 3600 * 3600
    call = publish_fn(env, coin="USDC", predTs=now, horizonH=24, scoreE9=29_810, thetaE9=29_810, devSignedBps=-10,
                      evidenceCid="bafy-evidence-chua-het-horizon")
    receipt = deploy.send(env.w3, env.wallets["publisher"], call, "chuan bi: publish alert tam (predTs = hien tai)", {})
    record(env, "chuan bi: publish alert tam (predTs = hien tai)", receipt, "chua-het-horizon")
    env.scratch["pending_alert_id"] = env.registry.events.AlertPublished().process_receipt(receipt, errors=DISCARD)[0]["args"]["alertId"]


def build_cases() -> dict[str, Case]:
    pub_role, ver_role = deploy.PUBLISHER_ROLE, deploy.VERIFIER_ROLE
    cases = [
        Case("sai-role", "Ràng buộc 1: chỉ PUBLISHER_ROLE được publishAlert", "onlyRole(PUBLISHER_ROLE)", "stranger",
             build=lambda env: publish_fn(env), expect_error=ERR_UNAUTHORIZED, needs_lack=pub_role),
        Case("sai-role-attest", "Ràng buộc 1: chỉ VERIFIER_ROLE được attestOutcome", "onlyRole(VERIFIER_ROLE)", "stranger",
             build=lambda env: env.registry.functions.attestOutcome(1, -150), expect_error=ERR_UNAUTHORIZED, needs_lack=ver_role),
        Case("diem-vuot-thang", "Ràng buộc 2: scoreE9, thetaE9 <= SCORE_SCALE", "diem hoac nguong vuot thang", "publisher",
             build=lambda env: publish_fn(env, scoreE9=10**9 + 1), expect_reason="diem hoac nguong vuot thang", needs_role=pub_role),
        Case("diem-thap-hon-nguong", "Ràng buộc 2: scoreE9 >= thetaE9", "diem thap hon nguong", "publisher",
             build=lambda env: publish_fn(env, scoreE9=15_255, thetaE9=15_256), expect_reason="diem thap hon nguong", needs_role=pub_role),
        Case("horizon-sai", "Ràng buộc 3: horizonH thuộc {1, 6, 24}", "horizon phai la 1, 6 hoac 24", "publisher",
             build=lambda env: publish_fn(env, horizonH=12), expect_reason="horizon phai la 1, 6 hoac 24", needs_role=pub_role),
        Case("coin-sai", "Ràng buộc 4: coin thuộc {DAI, USDC, USDT, USDe, UST}", "coin khong hop le", "publisher",
             build=lambda env: publish_fn(env, coin="ABC"), expect_reason="coin khong hop le", needs_role=pub_role),
        Case("chua-het-horizon", "Ràng buộc 6: không attest trước khi hết horizon", "chua het horizon", "verifier",
             build=lambda env: env.registry.functions.attestOutcome(env.scratch["pending_alert_id"], -500),
             expect_reason="chua het horizon", needs_role=ver_role,
             prepare=_prepare_pending_alert, prepare_needs=(pub_role, "publisher")),
    ]
    return {c.name: c for c in cases}


@dataclass
class Result:
    case: str
    constraint: str
    status: str = "loi"                    # da-gui | mo-phong | bo-qua | loi
    message: str = ""
    source: str = ""
    signer: str = ""
    reason: str = ""
    tx_hash: str = ""
    explorer: str = ""

    @property
    def ok(self) -> bool:
        return self.status in ("da-gui", "mo-phong", "bo-qua")


def run_case(env: Env, case: Case) -> Result:
    signer = env.signer(case.signer)
    res = Result(case.name, case.constraint, source=source_ref(case.source_hint), signer=signer.address)

    def stop(status: str, message: str) -> Result:
        res.status, res.message = status, message
        return res

    # 1. Ví ký đúng điều kiện? (nếu không, revert sẽ là do sai role chứ không phải do ràng buộc cần chụp)
    if case.needs_role is not None and not env.has_role(case.needs_role, signer.address):
        return stop("bo-qua", f"ví {case.signer} ({signer.address}) chưa có {ROLE_NAMES[case.needs_role]}: giao dịch sẽ "
                              f"revert vì sai role chứ không phải vì ràng buộc này. Cần ví có role (script không tự cấp)")
    if case.needs_lack is not None and env.has_role(case.needs_lack, signer.address):
        return stop("bo-qua", f"ví {signer.address} đang CÓ {ROLE_NAMES[case.needs_lack]} nên giao dịch sẽ không bị revert vì sai role")

    # 2. Giao dịch chuẩn bị (thành công, đổi trạng thái chuỗi): chỉ khi gửi thật
    if case.prepare is not None:
        if not env.send:
            return stop("bo-qua", "cần một giao dịch chuẩn bị THÀNH CÔNG (publish alert tạm) nên chỉ chạy khi gửi thật (--send)")
        role, wallet = case.prepare_needs
        if not env.has_role(role, env.wallets[wallet].address):
            return stop("bo-qua", f"ví {wallet} chưa có {ROLE_NAMES[role]} nên không chuẩn bị được alert tạm")
        case.prepare(env)

    # 3. Mô phỏng: phải revert, và đúng lý do
    call = case.build(env)
    sim = simulate(call, signer.address)
    if sim is None:
        return stop("loi", "mô phỏng cho thấy giao dịch sẽ THÀNH CÔNG, không phải ca lỗi: KHÔNG gửi")
    reason, data = sim
    res.reason = describe(reason, data)
    if case.expect_reason is not None and not (reason is not None and case.expect_reason in reason):
        return stop("loi", f"revert nhưng sai lý do: {res.reason}; mong đợi require {case.expect_reason!r}")
    if case.expect_error is not None and not (data is not None and data[:4] == Web3.keccak(text=case.expect_error)[:4]):
        return stop("loi", f"revert nhưng sai lý do: {res.reason}; mong đợi custom error {case.expect_error}")
    if not env.send:
        return stop("mo-phong", "sẽ revert đúng lý do (chưa gửi; thêm --send để phát giao dịch thật)")

    # 4. Gửi với gas truyền sẵn để giao dịch revert vẫn vào block (và lên Etherscan)
    try:
        receipt = deploy.send(env.w3, signer, call, f"loi: {case.name}", {}, gas=REVERT_GAS, expect_failure=True)
    except DeployError as e:
        return stop("loi", str(e))
    entry = record(env, f"loi: {case.name}", receipt, case.name)
    res.tx_hash, res.explorer = entry["txHash"], entry["explorer"]
    return stop("da-gui", "giao dịch đã vào block với status 0 (Fail), đúng lý do mong đợi")


def cmd_errors(env: Env, names: list[str] | None) -> int:
    cases = build_cases()
    chosen = names or list(cases)
    unknown = [n for n in chosen if n not in cases]
    if unknown:
        raise DeployError(f"ca không có: {unknown}. Các ca: {', '.join(cases)}")
    if env.network == "sepolia" and env.send:
        say("!!! ĐANG GỬI GIAO DỊCH THẬT LÊN SEPOLIA (--send) !!!\n")
    elif env.network == "sepolia":
        say("Chế độ MÔ PHỎNG (không gửi giao dịch nào). Thêm --send để phát giao dịch thật.\n")
    results = [run_case(env, cases[n]) for n in chosen]
    labels = {"da-gui": "DA GUI ", "mo-phong": "MO PHONG", "bo-qua": "BO QUA ", "loi": "LOI    "}
    for r in results:
        say(f"[{labels[r.status]}] {r.case:22s} {r.constraint}")
        say(f"           code   : {r.source}")
        say(f"           ví ký  : {r.signer}")
        if r.reason:
            say(f"           lý do  : {r.reason}")
        say(f"           kết quả: {r.message}")
        if r.explorer:
            say(f"           Etherscan: {r.explorer}")
        say("")
    counts = {s: sum(1 for r in results if r.status == s) for s in labels}
    say(f"Tổng: {counts['da-gui']} đã gửi, {counts['mo-phong']} mô phỏng, {counts['bo-qua']} bỏ qua, {counts['loi']} lỗi")
    if env.network == "sepolia" and env.send and env.records:
        append_evidence(env)
        shown = EVIDENCE_LOG.relative_to(ROOT) if EVIDENCE_LOG.is_relative_to(ROOT) else EVIDENCE_LOG
        say(f"Đã ghi nhật ký bằng chứng: {shown} (không đưa vào Git: deployments/*.json bị .gitignore loại)")
    return 1 if counts["loi"] else 0


def append_evidence(env: Env) -> None:
    existing = json.loads(EVIDENCE_LOG.read_text(encoding="utf-8")) if EVIDENCE_LOG.exists() else []
    EVIDENCE_LOG.parent.mkdir(parents=True, exist_ok=True)
    EVIDENCE_LOG.write_text(json.dumps(existing + env.records, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


# ---------------------------------------------------------------------------------------
# Lệnh thường: publish, attest, flow, list, show
# ---------------------------------------------------------------------------------------

def _checked(env: Env, wallet_name: str, role: bytes, call):
    """Kiểm ví có role và mô phỏng thành công; trả ví ký. Ném DeployError nếu không (đây KHÔNG phải ca lỗi)."""
    wallet = env.wallets[wallet_name]
    if not env.has_role(role, wallet.address):
        raise DeployError(f"ví {wallet_name} ({wallet.address}) chưa có {ROLE_NAMES[role]}")
    sim = simulate(call, wallet.address)
    if sim is not None:
        raise DeployError(f"giao dịch sẽ bị revert ({describe(*sim)}); muốn tạo giao dịch lỗi để làm bằng chứng thì dùng lệnh 'errors'")
    return wallet


def cmd_publish(env: Env, local_id: int, cid: str = "") -> int | None:
    row = next((r for r in load_rows() if r["localId"] == local_id), None)
    if row is None:
        raise DeployError(f"alerts.json không có localId={local_id}")
    call = publish_fn(env, **row_args(row, cid))
    wallet = _checked(env, "publisher", deploy.PUBLISHER_ROLE, call)
    if not env.send:
        say(f"(mô phỏng) publish localId={local_id} sẽ THÀNH CÔNG. Thêm --send để gửi thật.")
        return None
    receipt = deploy.send(env.w3, wallet, call, f"publish localId={local_id}", {})
    record(env, f"publish localId={local_id}", receipt)
    return env.registry.events.AlertPublished().process_receipt(receipt, errors=DISCARD)[0]["args"]["alertId"]


def cmd_attest(env: Env, local_id: int | None = None, alert_id: int | None = None, realized: int | None = None):
    if local_id is not None:
        row = next((r for r in load_rows() if r["localId"] == local_id), None)
        if row is None:
            raise DeployError(f"alerts.json không có localId={local_id}")
        alert_id = alert_id or find_alert_id(env.registry, row)
        if alert_id is None:
            raise DeployError(f"localId={local_id} chưa được publish lên Registry này")
        realized = row["realizedDevBps"] if realized is None else realized
    if alert_id is None or realized is None:
        raise DeployError("cần --local-id, hoặc cả --alert-id và --realized")
    call = env.registry.functions.attestOutcome(alert_id, realized)
    wallet = _checked(env, "verifier", deploy.VERIFIER_ROLE, call)
    if not env.send:
        say(f"(mô phỏng) attest alertId={alert_id} realizedDevBps={realized} sẽ THÀNH CÔNG. Thêm --send để gửi thật.")
        return None
    receipt = deploy.send(env.w3, wallet, call, f"attest alertId={alert_id}", {})
    record(env, f"attest alertId={alert_id}", receipt)
    return alert_dict(env.registry, alert_id)["outcome"]


def cmd_flow(env: Env, local_ids: list[int]) -> int:
    outcomes = {0: "Pending", 1: "ConfirmedDepeg", 2: "NoDepeg"}
    rows = {r["localId"]: r for r in load_rows()}
    for local_id in local_ids:
        alert_id = cmd_publish(env, local_id)
        outcome = cmd_attest(env, local_id=local_id, alert_id=alert_id) if alert_id is not None else None
        if outcome is not None:
            say(f"  -> localId={local_id}: on-chain {outcomes[outcome]}, mong đợi {rows[local_id]['expectedOutcome']}")
    return 0


def cmd_list(env: Env, coin: str = "") -> int:
    outcomes = {0: "Pending", 1: "Confirmed", 2: "NoDepeg"}
    for c in ([coin] if coin else ["DAI", "USDC", "USDT", "USDe", "UST"]):
        for alert_id in env.registry.functions.getAlertsByCoin(c).call():
            a = alert_dict(env.registry, alert_id)
            say(f"#{alert_id:<3d} {a['coin']:5s} predTs={a['predTs']} h={a['horizonH']:<2d} dir={'down' if a['dir'] == 0 else 'up':4s} "
                f"{outcomes[a['outcome']]:9s} realized={a['realizedDevBps']}")
    return 0


def cmd_show(env: Env, alert_id: int) -> int:
    say(json.dumps(alert_dict(env.registry, alert_id), indent=2, ensure_ascii=False))
    return 0


# ---------------------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------------------

def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):  # console Windows (cp1252) không in được tiếng Việt: đừng sập giữa chừng
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="replace")
    parser = argparse.ArgumentParser(description="Gọi DepegRegistry và tạo ca giao dịch lỗi làm bằng chứng")
    parser.add_argument("--network", choices=["tester", "sepolia"], default="tester",
                        help="tester = chuỗi giả (mặc định); sepolia = testnet thật (mặc định chỉ mô phỏng)")
    parser.add_argument("--registry", default="", metavar="ADDRESS", help="địa chỉ Registry (mặc định: REGISTRY_ADDRESS trong .env)")
    parser.add_argument("--send", action="store_true", help="Sepolia: PHÁT giao dịch thật (không có cờ này thì chỉ mô phỏng)")
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("errors", help="chạy các ca giao dịch lỗi (mỗi ràng buộc một ca)")
    p.add_argument("--case", nargs="*", metavar="TEN", help="chỉ chạy các ca này (mặc định: tất cả)")
    p = sub.add_parser("flow", help="publish rồi attest các dòng alerts.json")
    p.add_argument("--local-id", nargs="+", type=int, default=[0, 7], metavar="N")
    p = sub.add_parser("publish", help="publish một dòng alerts.json")
    p.add_argument("--local-id", type=int, required=True)
    p.add_argument("--cid", default="", help="evidenceCid (mặc định: chuỗi giả)")
    p = sub.add_parser("attest", help="attest một cảnh báo")
    p.add_argument("--local-id", type=int, help="dòng alerts.json (lấy realizedDevBps từ file)")
    p.add_argument("--alert-id", type=int)
    p.add_argument("--realized", type=int, help="realizedDevBps (bps, có dấu)")
    p = sub.add_parser("list", help="liệt kê cảnh báo trên Registry (chỉ đọc)")
    p.add_argument("--coin", default="")
    p = sub.add_parser("show", help="xem một cảnh báo (chỉ đọc)")
    p.add_argument("alert_id", type=int)
    args = parser.parse_args(argv)

    try:
        from dotenv import load_dotenv
        load_dotenv(ROOT / ".env")
    except ImportError:
        pass
    try:
        if args.network == "tester":
            if args.command not in ("errors", "flow"):
                raise DeployError("eth-tester là chuỗi tạm thời (mất khi script kết thúc): chỉ dùng được lệnh 'errors' và 'flow'. "
                                  "Các lệnh khác dùng với --network sepolia")
            env = setup_tester()
        else:
            env = setup_sepolia(args.registry, args.send)
        if args.command == "errors":
            return cmd_errors(env, args.case)
        if args.command == "flow":
            return cmd_flow(env, args.local_id)
        if args.command == "publish":
            cmd_publish(env, args.local_id, args.cid)
            return 0
        if args.command == "attest":
            cmd_attest(env, args.local_id, args.alert_id, args.realized)
            return 0
        if args.command == "list":
            return cmd_list(env, args.coin)
        return cmd_show(env, args.alert_id)
    except DeployError as e:
        print(f"LỖI: {deploy.redact(str(e))}", file=sys.stderr)
        return 1
    except Exception as e:  # noqa: BLE001  lỗi mạng/web3 có thể kèm URL chứa khoá API: luôn che trước khi in
        print(f"LỖI ({type(e).__name__}): {deploy.redact(str(e))[:500]}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
