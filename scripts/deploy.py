"""Deploy DepegRegistry + DepegEventCertificate, cấp role, neo provenance, rồi tự kiểm lại.

Chạy (từ bất kỳ thư mục nào), sau khi đã `python scripts/compile.py`:

    python scripts/deploy.py                    # eth-tester: chuỗi giả trong tiến trình, KHÔNG cần .env
    python scripts/deploy.py --network sepolia  # Sepolia thật, cần RPC_URL và DEPLOYER_PRIVATE_KEY trong .env
    python scripts/deploy.py --network sepolia --dry-run   # chỉ kiểm cấu hình và số dư, không gửi giao dịch
    python scripts/deploy.py --network sepolia --registry 0x...   # Registry đã chốt: KHÔNG deploy lại, chỉ deploy Certificate mới
                                                                  # (địa chỉ Registry không đổi nên cả nhóm giữ nguyên REGISTRY_ADDRESS)

Hai chế độ dùng CÙNG một đường ký và gửi giao dịch (ký offline rồi send_raw_transaction), nên chạy thử trên
eth-tester là thử đúng code sẽ chạy trên Sepolia.

Biến môi trường (.env):
  RPC_URL, CHAIN_ID            bắt buộc khi --network sepolia (RPC_URL chứa khoá API nên KHÔNG bao giờ được in ra)
  DEPLOYER_PRIVATE_KEY         bắt buộc khi --network sepolia. Không bao giờ được in ra hoặc ghi vào tệp.
  PUBLISHER_ADDRESS            ví giữ PUBLISHER_ROLE của Registry  (mặc định: ví deployer)
  VERIFIER_ADDRESS             ví giữ VERIFIER_ROLE của Registry   (mặc định: ví deployer)
  MINTER_ADDRESS               ví giữ MINTER_ROLE của Certificate  (mặc định: ví verifier)
Chỉ là ĐỊA CHỈ (công khai). Cũng nhận qua --publisher / --verifier / --minter.

Kết quả: in địa chỉ, link Etherscan từng giao dịch; với Sepolia ghi deployments/sepolia.json (bị .gitignore loại,
không chứa khoá). Thoát mã 0 nếu mọi kiểm tra sau deploy đạt, mã 1 nếu có lỗi.
"""
import argparse
import json
import os
import sys
from pathlib import Path

from eth_account import Account
from web3 import Web3

ROOT = Path(__file__).resolve().parent.parent
BUILD_DIR = ROOT / "build"
ALERTS_JSON = ROOT / "sample_data" / "alerts.json"
SEPOLIA_JSON = ROOT / "deployments" / "sepolia.json"

SEPOLIA_CHAIN_ID = 11155111
ETHERSCAN = {SEPOLIA_CHAIN_ID: "https://sepolia.etherscan.io"}
DEFAULT_ADMIN_ROLE = b"\x00" * 32
PUBLISHER_ROLE = Web3.keccak(text="PUBLISHER_ROLE")
VERIFIER_ROLE = Web3.keccak(text="VERIFIER_ROLE")
RECEIPT_TIMEOUT_S = 300


class DeployError(Exception):
    """Lỗi cấu hình hoặc triển khai. Thông báo đã được làm sạch (không chứa khoá)."""


# ---------------------------------------------------------------------------------------
# Bí mật: không bao giờ để lọt ra màn hình
# ---------------------------------------------------------------------------------------

_SECRETS: list[str] = []


def protect(secret: str) -> None:
    """Đăng ký một chuỗi bí mật để redact() che đi mọi nơi nó xuất hiện (cả dạng có/không có 0x)."""
    s = (secret or "").strip()
    if len(s) >= 8:
        _SECRETS.extend({s, s[2:] if s.lower().startswith("0x") else "0x" + s})


def redact(text: str) -> str:
    for s in _SECRETS:
        text = text.replace(s, "<an>")
    return text


def say(msg: str = "") -> None:
    print(redact(msg), flush=True)


# ---------------------------------------------------------------------------------------
# Đọc đầu vào
# ---------------------------------------------------------------------------------------

def load_artifact(name: str) -> dict:
    path = BUILD_DIR / f"{name}.json"
    if not path.exists():
        raise DeployError(f"Thiếu build/{name}.json. Chạy trước: python scripts/compile.py")
    sol = ROOT / "contracts" / f"{name}.sol"
    if sol.exists() and sol.stat().st_mtime > path.stat().st_mtime + 1:
        # Đừng deploy bytecode cũ lên chuỗi thật (tốn ETH và tạo hợp đồng sai). Sau git switch/pull mtime cũng đổi: compile lại là xong.
        raise DeployError(f"contracts/{name}.sol mới hơn build/{name}.json. Chạy lại: python scripts/compile.py")
    art = json.loads(path.read_text(encoding="utf-8"))
    if not art.get("bytecode") or art["bytecode"] in ("0x", ""):
        raise DeployError(f"build/{name}.json không có bytecode. Chạy lại: python scripts/compile.py")
    return art


def read_provenance() -> tuple[bytes, bytes]:
    """Hai băm đóng băng của repo ML, lấy từ khối `source` của sample_data/alerts.json."""
    source = json.loads(ALERTS_JSON.read_text(encoding="utf-8"))["source"]
    out = []
    for key in ("codeTreeSha256", "xySha256"):
        value = source[key]
        if len(value) != 64 or any(c not in "0123456789abcdefABCDEF" for c in value):
            raise DeployError(f"sample_data/alerts.json: source.{key} không phải 64 ký tự hex")
        out.append(bytes.fromhex(value))
    return out[0], out[1]


def env(name: str) -> str:
    """Biến môi trường; giá trị mẫu kiểu 'YOUR_...' trong .env.example coi như chưa đặt."""
    value = (os.environ.get(name) or "").strip()
    return "" if "YOUR_" in value else value


def to_address(label: str, value: str) -> str:
    if not Web3.is_address(value):
        raise DeployError(f"{label} không phải địa chỉ Ethereum hợp lệ: {value!r}")
    return Web3.to_checksum_address(value)


def certificate_ctor_args(abi: list, registry_address: str) -> list:
    """Tham số constructor của Certificate, đọc từ ABI để không phải sửa deploy.py khi T2 đổi chữ ký.
    Hỗ trợ: không tham số, hoặc đúng một tham số kiểu address (= địa chỉ Registry)."""
    ctor = next((x for x in abi if x["type"] == "constructor"), {"inputs": []})
    types = [i["type"] for i in ctor["inputs"]]
    if not types:
        return []
    if types == ["address"]:
        return [registry_address]
    raise DeployError(f"Constructor của DepegEventCertificate có chữ ký lạ {types}; cập nhật certificate_ctor_args() trong deploy.py")


# ---------------------------------------------------------------------------------------
# Kết nối
# ---------------------------------------------------------------------------------------

def connect(network: str):
    """Trả (w3, deployer_account). Tester: tạo ví mới và nạp ETH giả; Sepolia: đọc khoá từ .env."""
    if network == "tester":
        w3 = Web3(Web3.EthereumTesterProvider())
        deployer = Account.create()
        protect(deployer.key.hex())
        faucet = w3.eth.accounts[0]
        w3.eth.wait_for_transaction_receipt(
            w3.eth.send_transaction({"from": faucet, "to": deployer.address, "value": 100 * 10**18}))
        return w3, deployer

    rpc_url, key = env("RPC_URL"), env("DEPLOYER_PRIVATE_KEY")
    protect(rpc_url)
    protect(rpc_url.rstrip("/").rsplit("/", 1)[-1])   # khoá API thường là đoạn cuối URL; che cả khi lỗi chỉ in một phần URL
    protect(key)
    if not rpc_url:
        raise DeployError("Chưa đặt RPC_URL trong .env (đang trống hoặc còn giá trị mẫu)")
    if not key:
        raise DeployError("Chưa đặt DEPLOYER_PRIVATE_KEY trong .env (đang trống hoặc còn giá trị mẫu)")
    try:
        deployer = Account.from_key(key)
    except Exception:  # noqa: BLE001  (không đưa nội dung lỗi ra vì có thể kèm khoá)
        raise DeployError("DEPLOYER_PRIVATE_KEY không phải khoá riêng hợp lệ (cần 64 ký tự hex)") from None
    w3 = Web3(Web3.HTTPProvider(rpc_url, request_kwargs={"timeout": 30}))
    if not w3.is_connected():
        raise DeployError("Không kết nối được RPC_URL (kiểm tra mạng và khoá API)")
    expected = env("CHAIN_ID") or str(SEPOLIA_CHAIN_ID)
    if w3.eth.chain_id != int(expected) or w3.eth.chain_id != SEPOLIA_CHAIN_ID:
        raise DeployError(f"RPC trả chain_id {w3.eth.chain_id}, nhưng --network sepolia cần {SEPOLIA_CHAIN_ID} (CHAIN_ID trong .env: {expected})")
    return w3, deployer


def tx_link(w3: Web3, tx_hash: str) -> str:
    base = ETHERSCAN.get(w3.eth.chain_id)
    return f"{base}/tx/{tx_hash}" if base else "(chuỗi giả, không có Etherscan)"


def addr_link(w3: Web3, address: str) -> str:
    base = ETHERSCAN.get(w3.eth.chain_id)
    return f"{base}/address/{address}" if base else ""


# ---------------------------------------------------------------------------------------
# Gửi giao dịch (cùng một đường cho tester và Sepolia)
# ---------------------------------------------------------------------------------------

def send(w3: Web3, account, call, label: str, log: dict, gas: int | None = None, expect_failure: bool = False) -> dict:
    """Ký offline và gửi `call` (hàm hợp đồng hoặc constructor). Trả biên nhận; ném DeployError nếu revert.

    gas: truyền sẵn thì web3 KHÔNG ước lượng gas trước khi gửi. Ước lượng thất bại thì giao dịch không bao giờ được gửi,
         nên Etherscan không có gì để chụp: muốn có giao dịch revert nhìn thấy được thì phải truyền gas.
    expect_failure: giao dịch này CỐ Ý bị revert (ca lỗi làm bằng chứng). Revert thì trả biên nhận bình thường; ngược lại,
         nếu lại thành công thì ném DeployError vì trạng thái chuỗi đã bị đổi ngoài ý muốn."""
    params = {
        "from": account.address,
        "nonce": w3.eth.get_transaction_count(account.address, "pending"),
        "chainId": w3.eth.chain_id,
    }
    if gas is not None:
        params["gas"] = gas
    tx = call.build_transaction(params)
    signed = account.sign_transaction(tx)
    # web3 8 / eth-account 0.14 dùng `raw_transaction`; bản cũ dùng `rawTransaction`.
    raw = getattr(signed, "raw_transaction", None) or signed.rawTransaction
    tx_hash = Web3.to_hex(w3.eth.send_raw_transaction(raw))   # KHÔNG dùng HexBytes.hex(): bản mới bỏ tiền tố 0x
    receipt = w3.eth.wait_for_transaction_receipt(tx_hash, timeout=RECEIPT_TIMEOUT_S, poll_latency=2)
    log[label] = tx_hash
    succeeded = receipt["status"] == 1
    tag = "OK " if succeeded else ("FAIL (du kien)" if expect_failure else "LOI")
    say(f"  {label:34s} {tag} gas={receipt['gasUsed']:>8}  {tx_link(w3, tx_hash)}")
    if expect_failure:
        if succeeded:
            raise DeployError(f"Giao dịch '{label}' lẽ ra phải bị revert nhưng lại THÀNH CÔNG ({tx_hash}): trạng thái chuỗi đã bị đổi")
        return receipt
    if not succeeded:
        raise DeployError(f"Giao dịch '{label}' bị revert ({tx_hash})")
    return receipt


def deploy_contract(w3: Web3, account, name: str, art: dict, args: list, log: dict):
    factory = w3.eth.contract(abi=art["abi"], bytecode=art["bytecode"])
    receipt = send(w3, account, factory.constructor(*args), f"deploy {name}", log)
    return w3.eth.contract(address=receipt["contractAddress"], abi=art["abi"])


# ---------------------------------------------------------------------------------------
# Kiểm sau deploy: đọc lại từ chuỗi, không tin vào những gì vừa gửi
# ---------------------------------------------------------------------------------------

def attach_registry(w3: Web3, art: dict, address: str):
    """Gắn một DepegRegistry đã deploy từ trước (--registry). Từ chối nếu địa chỉ không phải DepegRegistry."""
    if len(w3.eth.get_code(address)) == 0:
        raise DeployError(f"Không có contract nào ở {address} trên chuỗi này (sai địa chỉ hoặc sai mạng?)")
    registry = w3.eth.contract(address=address, abi=art["abi"])
    try:
        is_registry = registry.functions.PUBLISHER_ROLE().call() == PUBLISHER_ROLE
    except Exception:  # noqa: BLE001
        is_registry = False
    if not is_registry:
        raise DeployError(f"{address} không phải DepegRegistry (không trả về PUBLISHER_ROLE đúng)")
    return registry


def registry_checks(registry, roles: dict, provenance: tuple[bytes, bytes], check_admin: bool) -> list[tuple[str, bool]]:
    """Trạng thái Registry phải đạt. Với Registry dùng lại (--registry) bỏ kiểm admin: người deploy ban đầu có thể khác."""
    checks = []
    if check_admin:
        checks.append(("deployer giữ DEFAULT_ADMIN_ROLE (Registry)", registry.functions.hasRole(DEFAULT_ADMIN_ROLE, roles["deployer"]).call()))
    checks += [
        ("publisher giữ PUBLISHER_ROLE (Registry)", registry.functions.hasRole(PUBLISHER_ROLE, roles["publisher"]).call()),
        ("verifier giữ VERIFIER_ROLE (Registry)", registry.functions.hasRole(VERIFIER_ROLE, roles["verifier"]).call()),
        ("getProvenance() trả đúng 2 băm đóng băng", tuple(registry.functions.getProvenance().call()) == provenance),
    ]
    return checks


def verify(w3, registry, certificate, roles: dict, provenance: tuple[bytes, bytes], minter_role: bytes,
           reuse: bool = False) -> list[tuple[str, bool]]:
    checks = [
        ("Registry có bytecode", len(w3.eth.get_code(registry.address)) > 0),
        ("Certificate có bytecode", len(w3.eth.get_code(certificate.address)) > 0),
        *registry_checks(registry, roles, provenance, check_admin=not reuse),
        ("deployer giữ DEFAULT_ADMIN_ROLE (Certificate)", certificate.functions.hasRole(DEFAULT_ADMIN_ROLE, roles["deployer"]).call()),
        ("minter giữ MINTER_ROLE (Certificate)", certificate.functions.hasRole(minter_role, roles["minter"]).call()),
    ]
    if any(x.get("name") == "registry" for x in certificate.abi if x["type"] == "function"):
        checks.append(("Certificate.registry() trỏ đúng Registry", certificate.functions.registry().call() == registry.address))
    return checks


# ---------------------------------------------------------------------------------------
# Quy trình chính
# ---------------------------------------------------------------------------------------

def run(network: str = "tester", publisher: str = "", verifier: str = "", minter: str = "",
        dry_run: bool = False, out_path: Path | None = None, registry_address: str = "", connection=None) -> dict:
    """registry_address: nếu có thì KHÔNG deploy lại Registry, chỉ deploy Certificate mới trỏ vào Registry đó.
    connection: (w3, account) có sẵn, dành cho test (để dùng chung một chuỗi eth-tester giữa các lần gọi)."""
    registry_art, certificate_art = load_artifact("DepegRegistry"), load_artifact("DepegEventCertificate")
    provenance = read_provenance()
    w3, deployer = connection or connect(network)

    if network == "tester":
        defaults = {"publisher": w3.eth.accounts[1], "verifier": w3.eth.accounts[2]}
    else:
        defaults = {"publisher": deployer.address, "verifier": deployer.address}
    roles = {
        "deployer": deployer.address,
        "publisher": to_address("publisher", publisher or env("PUBLISHER_ADDRESS") or defaults["publisher"]),
        "verifier": to_address("verifier", verifier or env("VERIFIER_ADDRESS") or defaults["verifier"]),
    }
    roles["minter"] = to_address("minter", minter or env("MINTER_ADDRESS") or roles["verifier"])

    reuse = bool(registry_address)
    registry = attach_registry(w3, registry_art, to_address("registry", registry_address)) if reuse else None

    chain_name = "Sepolia" if w3.eth.chain_id == SEPOLIA_CHAIN_ID else "eth-tester (chuỗi giả)"
    balance = w3.from_wei(w3.eth.get_balance(deployer.address), "ether")
    say(f"Mạng      : {chain_name}  (chain_id {w3.eth.chain_id})")
    say(f"Deployer  : {deployer.address}  (số dư {balance} ETH)")
    for role in ("publisher", "verifier", "minter"):
        note = "  <- trùng deployer (chưa đặt ví riêng)" if roles[role] == deployer.address and network != "tester" else ""
        say(f"{role.capitalize():10s}: {roles[role]}{note}")
    if reuse:
        say(f"Registry  : {registry.address}  (DÙNG LẠI, không deploy lại; chỉ deploy Certificate mới)")
    if network != "tester" and balance == 0:
        raise DeployError("Ví deployer chưa có ETH Sepolia. Nhận từ faucet rồi chạy lại")
    if reuse:
        # Kiểm Registry TRƯỚC khi gửi giao dịch nào: sai thì dừng, không tốn ETH vào một Certificate trỏ nhầm Registry.
        say("\nKiểm Registry có sẵn:")
        pre = registry_checks(registry, roles, provenance, check_admin=False)
        for label, ok in pre:
            say(f"  {'OK ' if ok else 'LOI'} {label}")
        if not all(ok for _, ok in pre):
            raise DeployError("Registry có sẵn không khớp cấu hình (xem dòng LOI). Kiểm lại --registry, --publisher, --verifier")
    if dry_run:
        say("\n--dry-run: cấu hình hợp lệ, KHÔNG gửi giao dịch nào.")
        return {"dryRun": True, "roles": roles}

    log: dict[str, str] = {}
    say("\nGiao dịch:")
    if not reuse:
        registry = deploy_contract(w3, deployer, "DepegRegistry", registry_art, [], log)
    certificate = deploy_contract(w3, deployer, "DepegEventCertificate", certificate_art,
                                  certificate_ctor_args(certificate_art["abi"], registry.address), log)
    minter_role = certificate.functions.MINTER_ROLE().call()
    if not reuse:
        send(w3, deployer, registry.functions.grantRole(PUBLISHER_ROLE, roles["publisher"]), "grantRole PUBLISHER (Registry)", log)
        send(w3, deployer, registry.functions.grantRole(VERIFIER_ROLE, roles["verifier"]), "grantRole VERIFIER (Registry)", log)
    send(w3, deployer, certificate.functions.grantRole(minter_role, roles["minter"]), "grantRole MINTER (Certificate)", log)
    if not reuse:
        send(w3, deployer, registry.functions.setProvenance(*provenance), "setProvenance (2 băm đóng băng)", log)

    say("\nKiểm lại từ chuỗi:")
    checks = verify(w3, registry, certificate, roles, provenance, minter_role, reuse)
    for label, ok in checks:
        say(f"  {'OK ' if ok else 'LOI'} {label}")
    if not all(ok for _, ok in checks):
        raise DeployError("Một số kiểm tra sau deploy không đạt (xem các dòng LOI ở trên)")

    result = {
        "network": "sepolia" if w3.eth.chain_id == SEPOLIA_CHAIN_ID else "tester",
        "chainId": w3.eth.chain_id,
        "deployer": deployer.address,
        "registry": registry.address,
        "certificate": certificate.address,
        "roles": {k: v for k, v in roles.items() if k != "deployer"},
        "provenance": {"codeTreeSha256": "0x" + provenance[0].hex(), "xySha256": "0x" + provenance[1].hex()},
        "reusedRegistry": reuse,
        "txs": log,
    }
    out_path = out_path or (SEPOLIA_JSON if network == "sepolia" else None)
    if reuse and out_path and out_path.exists():
        # Giữ lại giao dịch của Registry (deploy, cấp role, provenance) từ lần deploy trước: chúng vẫn là bằng chứng hợp lệ.
        try:
            previous = json.loads(out_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            previous = {}
        if previous.get("registry") == registry.address:
            result["txs"] = {**previous.get("txs", {}), **log}
            old = previous.get("certificate")
            if old and old != certificate.address:
                result["previousCertificates"] = [*previous.get("previousCertificates", []), old]
    say("\nĐịa chỉ (dán vào .env của cả nhóm):")
    say(f"  REGISTRY_ADDRESS={registry.address}" + ("  (không đổi)" if reuse else ""))
    say(f"  CERTIFICATE_ADDRESS={certificate.address}" + ("  (MỚI, nhờ cả nhóm cập nhật .env)" if reuse else ""))
    for label, address in (("Registry", registry.address), ("Certificate", certificate.address)):
        if addr_link(w3, address):
            say(f"  {label:12s} {addr_link(w3, address)}")

    if out_path:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        say(f"\nĐã ghi {out_path.relative_to(ROOT) if out_path.is_relative_to(ROOT) else out_path} (không chứa khoá riêng)")
    return result


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):  # console Windows (cp1252) không in được tiếng Việt: đừng sập giữa chừng
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="replace")
    parser = argparse.ArgumentParser(description="Deploy DepegRegistry và DepegEventCertificate")
    parser.add_argument("--network", choices=["tester", "sepolia"], default="tester",
                        help="tester = chuỗi giả trong tiến trình (mặc định); sepolia = testnet thật")
    parser.add_argument("--publisher", default="", help="địa chỉ ví giữ PUBLISHER_ROLE")
    parser.add_argument("--verifier", default="", help="địa chỉ ví giữ VERIFIER_ROLE")
    parser.add_argument("--minter", default="", help="địa chỉ ví giữ MINTER_ROLE của Certificate (mặc định: ví verifier)")
    parser.add_argument("--registry", default="", metavar="ADDRESS",
                        help="dùng lại Registry đã deploy (KHÔNG deploy lại), chỉ deploy Certificate mới trỏ vào nó")
    parser.add_argument("--dry-run", action="store_true", help="chỉ kiểm cấu hình và số dư, không gửi giao dịch")
    parser.add_argument("--out", type=Path, default=None, help="ghi kết quả JSON vào đường dẫn này (mặc định: chỉ Sepolia ghi deployments/sepolia.json)")
    args = parser.parse_args(argv)

    try:
        from dotenv import load_dotenv
        load_dotenv(ROOT / ".env")
    except ImportError:
        pass
    try:
        run(args.network, args.publisher, args.verifier, args.minter, args.dry_run, args.out, args.registry)
    except DeployError as e:
        print(f"LỖI: {redact(str(e))}", file=sys.stderr)
        return 1
    except Exception as e:  # noqa: BLE001  lỗi mạng/web3 có thể kèm URL chứa khoá API: luôn che trước khi in
        print(f"LỖI ({type(e).__name__}): {redact(str(e))[:500]}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
