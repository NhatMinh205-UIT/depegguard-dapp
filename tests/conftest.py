"""Fixture dùng chung cho test của T3: chuỗi giả eth-tester + MockDepegRegistry.

MockDepegRegistry (tests/fixtures/) chỉ làm đúng CHỮ KÝ §3.1 để kiểm lớp Python.
Contract thật của T1 có test riêng ở tests/test_contracts.py.
"""
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

MOCK_SOL = ROOT / "tests" / "fixtures" / "MockDepegRegistry.sol"


@pytest.fixture(scope="session")
def mock_artifact():
    solcx = pytest.importorskip("solcx")
    if not any(str(v) == "0.8.24" for v in solcx.get_installed_solc_versions()):
        pytest.skip("Chưa cài solc 0.8.24 (python -c \"import solcx; solcx.install_solc('0.8.24')\")")
    out = solcx.compile_files([str(MOCK_SOL)], output_values=["abi", "bin"], solc_version="0.8.24", optimize=True)
    art = next(v for k, v in out.items() if k.endswith(":MockDepegRegistry"))
    return art["abi"], art["bin"]


@pytest.fixture
def chain(mock_artifact, tmp_path, monkeypatch):
    """Deploy MockDepegRegistry trên eth-tester, cấp role cho 2 ví ký bằng private key,
    trỏ web3_client tới đó qua biến môi trường. Trả dict tiện dùng."""
    from eth_account import Account
    from web3 import Web3

    from app import web3_client as wc

    abi, bytecode = mock_artifact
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
