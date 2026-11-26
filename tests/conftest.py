"""Fixture dùng chung cho test của T3: chuỗi giả eth-tester + DepegRegistry THẬT của T1.

Cần build/DepegRegistry.json (abi + bytecode):  python scripts/compile.py
Logic contract có test riêng của T1 ở tests/test_contracts.py; test của T3 kiểm lớp Python
(web3_client, alert_store, routes) chạy đúng với contract đó.
"""
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

REGISTRY_BUILD = ROOT / "build" / "DepegRegistry.json"


@pytest.fixture(scope="session")
def registry_artifact():
    if not REGISTRY_BUILD.exists():
        pytest.fail("Thiếu build/DepegRegistry.json. Chạy: python scripts/compile.py", pytrace=False)
    art = json.loads(REGISTRY_BUILD.read_text(encoding="utf-8"))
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
