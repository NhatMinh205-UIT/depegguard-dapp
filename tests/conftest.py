"""Fixture dùng chung: chuỗi giả eth-tester + DepegRegistry THẬT của T1.

Artifact (abi + bytecode) đọc qua scripts/artifact_source.py theo ARTIFACT_SOURCE:
    legacy  (mặc định)  build/ từ `python scripts/compile.py`
    hardhat             build-hh/export/ từ `npm run artifacts:build`
Logic contract có test riêng của T1 ở tests/test_contracts.py; test của T3 kiểm lớp Python
(web3_client, alert_store, routes) chạy đúng với contract đó.

CÔ LẬP MÔI TRƯỜNG (chạy ở cấp module, TRƯỚC khi pytest import bất kỳ tệp test hay module app nào):
  * dotenv.load_dotenv bị thay bằng hàm rỗng: app/web3_client.py gọi load_dotenv ngay lúc import, nên vá
    trong fixture là quá muộn. Không test nào đọc được .env thật của máy.
  * Xoá khỏi os.environ các biến vận hành (RPC, khoá, địa chỉ contract, JWT...) có sẵn trên máy.
  * Test không mở subprocess; nếu sau này cần thì phải truyền env đã làm sạch (isolated_env()).
"""
import json
import os
import sys
from pathlib import Path

import dotenv
import pytest

# --- 1. Cô lập: phải đứng trước mọi import app/scripts ---------------------------------------------

_SENSITIVE_EXACT = {
    "RPC_URL", "LOGS_RPC_URL", "CHAIN_ID", "REGISTRY_ADDRESS", "CERTIFICATE_ADDRESS",
    "PUBLISHER_ADDRESS", "VERIFIER_ADDRESS", "MINTER_ADDRESS", "PINATA_JWT", "PINATA_GATEWAY",
    "ETHERSCAN_API_KEY", "FLASK_SECRET_KEY", "VERIFIER_RSA_PUBLIC_KEY", "ABI_DIR",
}
_SENSITIVE_SUFFIXES = ("_PRIVATE_KEY", "_API_KEY", "_JWT", "_SECRET", "_PASSPHRASE", "_MNEMONIC")
_SENSITIVE_PREFIXES = ("VAULT_",)


def _is_sensitive(name: str) -> bool:
    n = name.upper()
    return n in _SENSITIVE_EXACT or n.endswith(_SENSITIVE_SUFFIXES) or n.startswith(_SENSITIVE_PREFIXES)


def _blocked_load_dotenv(*_args, **_kwargs) -> bool:
    """Thay cho dotenv.load_dotenv trong test: không đọc tệp nào."""
    return False


_blocked_load_dotenv.depegguard_blocked = True

for _name in [k for k in os.environ if _is_sensitive(k)]:
    del os.environ[_name]
dotenv.load_dotenv = _blocked_load_dotenv


def isolated_env(**extra: str) -> dict:
    """Môi trường đã làm sạch cho subprocess (nếu có test nào cần mở tiến trình con)."""
    env = {k: v for k, v in os.environ.items() if not _is_sensitive(k)}
    env.update(extra)
    return env


# --- 2. Đường dẫn và nguồn artifact -------------------------------------------------------------------

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import artifact_source  # noqa: E402


def load_artifact_or_fail(name: str) -> dict:
    """Đọc artifact theo ARTIFACT_SOURCE; thiếu/hỏng/cũ thì test thất bại rõ ràng (không bỏ qua)."""
    try:
        return artifact_source.load(name)
    except artifact_source.ArtifactError as e:
        pytest.fail(str(e), pytrace=False)


def pytest_report_header(config):
    src = artifact_source.source()
    where = artifact_source.hardhat_dir() if src == "hardhat" else artifact_source.legacy_dir()
    return f"artifact source: {src} ({where}); .env bị chặn trong test"


def pytest_addoption(parser):
    parser.addoption("--eq", action="store_true", default=False,
                     help="Chạy kiểm tra tương đương EQ1/EQ2 (cần cả build/ và build-hh/export/)")


def pytest_configure(config):
    config.addinivalue_line("markers", "eq: kiểm tra tương đương pipeline (chỉ chạy với --eq)")


def pytest_collection_modifyitems(config, items):
    if config.getoption("--eq"):
        return
    skip = pytest.mark.skip(reason="kiểm tra tương đương EQ: chạy với --eq")
    for item in items:
        if "eq" in item.keywords:
            item.add_marker(skip)


# --- 3. Fixture ----------------------------------------------------------------------------------------

@pytest.fixture(scope="session")
def registry_artifact():
    art = load_artifact_or_fail("DepegRegistry")
    return art["abi"], art["bytecode"]


@pytest.fixture
def chain(registry_artifact, tmp_path, monkeypatch):
    """Deploy DepegRegistry (T1) trên eth-tester, cấp role cho 2 ví ký bằng private key,
    trỏ web3_client tới đó qua biến môi trường. Trả dict tiện dùng."""
    from eth_account import Account
    from web3 import Web3

    from app import web3_client as wc

    abi, bytecode = registry_artifact
    w3 = Web3(Web3.EthereumTesterProvider())
    admin = w3.eth.accounts[0]
    C = w3.eth.contract(abi=abi, bytecode=bytecode)
    receipt = w3.eth.wait_for_transaction_receipt(C.constructor().transact({"from": admin}))
    reg = w3.eth.contract(address=receipt["contractAddress"], abi=abi)

    publisher, verifier = Account.create(), Account.create()
    for acct, role in ((publisher, "PUBLISHER_ROLE"), (verifier, "VERIFIER_ROLE")):
        w3.eth.send_transaction({"from": admin, "to": acct.address, "value": 10**18})
        reg.functions.grantRole(wc.role_id(role), acct.address).transact({"from": admin})

    abi_dir = tmp_path / "abi"
    abi_dir.mkdir()
    (abi_dir / "DepegRegistry.json").write_text(json.dumps(abi))

    monkeypatch.setenv("ABI_DIR", str(abi_dir))
    monkeypatch.setenv("REGISTRY_ADDRESS", reg.address)
    monkeypatch.setenv("PUBLISHER_PRIVATE_KEY", publisher.key.hex())
    monkeypatch.setenv("VERIFIER_PRIVATE_KEY", verifier.key.hex())
    monkeypatch.delenv("DEPLOYER_PRIVATE_KEY", raising=False)
    from app import chain_log
    chain_log.reset_cache()
    wc.set_web3(w3)
    yield {"w3": w3, "registry": reg, "admin": admin, "publisher": publisher, "verifier": verifier}
    wc.set_web3(None)


@pytest.fixture
def no_chain(tmp_path, monkeypatch):
    """Không có ABI, không có địa chỉ -> chế độ dữ liệu mẫu."""
    from app import web3_client as wc
    monkeypatch.setenv("ABI_DIR", str(tmp_path / "khong-co-abi"))
    monkeypatch.delenv("REGISTRY_ADDRESS", raising=False)
    wc.set_web3(None)
    yield
