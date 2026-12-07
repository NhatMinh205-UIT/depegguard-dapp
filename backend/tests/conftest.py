"""Fixture backend: Registry v2 + Certificate v2 THẬT trên eth-tester, SQLite tạm đã chạy Alembic, TestClient.

Cần artifact contract: python scripts/compile.py (hoặc ARTIFACT_SOURCE=hardhat với npm run artifacts:build).
"""
from __future__ import annotations

import os
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

BACKEND = Path(__file__).resolve().parents[1]
REPO = BACKEND.parent
for p in (BACKEND, REPO / "scripts"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))


def pytest_collection_modifyitems(config, items):
    """Python 3.14: gói cached_property (phụ thuộc của eth-tester) phát DeprecationWarning, không do code của nhóm.
    Bỏ qua riêng cảnh báo này cho test backend để `pytest -W error` vẫn có ý nghĩa với mọi cảnh báo khác."""
    mark = pytest.mark.filterwarnings("ignore:'asyncio.iscoroutinefunction' is deprecated:DeprecationWarning")
    for item in items:
        if BACKEND in Path(str(item.fspath)).parents:
            item.add_marker(mark)


@pytest.fixture(autouse=True)
def _isolated_env(monkeypatch):
    """Test không đọc cấu hình DG_* của máy."""
    for k in list(os.environ):
        if k.startswith("DG_"):
            monkeypatch.delenv(k)


@pytest.fixture(scope="session")
def contract_artifacts() -> dict:
    import artifact_source
    try:
        return {n: artifact_source.load(n) for n in ("DepegRegistry", "DepegEventCertificate")}
    except artifact_source.ArtifactError as e:
        pytest.fail(str(e), pytrace=False)


@pytest.fixture
def tester(contract_artifacts):
    """Deploy như Ignition module DepegGuard: ví 0 admin, 1 publisher, 2 verifier, 3 minter."""
    from web3 import Web3

    from depegguard.domain.constants import MINTER_ROLE, PUBLISHER_ROLE, VERIFIER_ROLE
    from depegguard.infra.chain import Chain

    w3 = Web3(Web3.EthereumTesterProvider())
    admin, publisher, verifier, minter = w3.eth.accounts[:4]

    def deploy(name, *args):
        art = contract_artifacts[name]
        tx = w3.eth.contract(abi=art["abi"], bytecode=art["bytecode"]).constructor(*args).transact({"from": admin})
        addr = w3.eth.wait_for_transaction_receipt(tx)["contractAddress"]
        return w3.eth.contract(address=addr, abi=art["abi"])

    reg = deploy("DepegRegistry")
    reg.functions.grantRole(PUBLISHER_ROLE, publisher).transact({"from": admin})
    reg.functions.grantRole(VERIFIER_ROLE, verifier).transact({"from": admin})
    cert = deploy("DepegEventCertificate", reg.address)
    cert.functions.grantRole(MINTER_ROLE, minter).transact({"from": admin})

    chain = Chain(w3, chain_id=w3.eth.chain_id, repo_root=REPO, registry=reg.address, certificate=cert.address)
    return SimpleNamespace(w3=w3, chain=chain, registry=reg, certificate=cert,
                           admin=admin, publisher=publisher, verifier=verifier, minter=minter)


def set_frozen_provenance(tester) -> None:
    """Neo provenance như Ignition lúc deploy (setProvenance từ alerts.json -> source). Fixture `tester` KHÔNG tự neo,
    để test dashboard thấy trạng thái chưa neo; test bằng chứng (EV3 đối chiếu provenance on-chain) gọi hàm này."""
    from depegguard.domain.samples import load_samples

    src = load_samples(REPO)["source"]
    tester.registry.functions.setProvenance(bytes.fromhex(src["codeTreeSha256"]), bytes.fromhex(src["xySha256"])
                                            ).transact({"from": tester.admin})


@pytest.fixture
def settings(tmp_path, tester):
    from depegguard.config import Settings
    from depegguard.store import migrate

    s = Settings(_env_file=None, database_url=f"sqlite:///{tmp_path / 'test.db'}", chain_id=tester.chain.chain_id,
                 registry_address=tester.registry.address, certificate_address=tester.certificate.address,
                 frontend_dist=tmp_path / "khong-co-dist")
    migrate.upgrade(s.database_url)
    return s


@pytest.fixture
def client(settings, tester):
    from fastapi.testclient import TestClient

    from depegguard.main import create_app

    with TestClient(create_app(settings, chain=tester.chain)) as c:
        yield c


@pytest.fixture
def publish(tester):
    """Công bố một dòng alerts.json lên Registry bằng ví publisher; trả alertId."""
    from depegguard.domain.samples import load_samples

    rows = {r["localId"]: r for r in load_samples(REPO)["alerts"]}

    def _publish(local_id: int, cid: str = "bafy-test") -> int:
        r = rows[local_id]
        args = (r["coin"], r["predTs"], r["horizonH"], 0 if r["dir"] == "down" else 1, r["scoreE9"], r["thetaE9"],
                r["devSignedBps"], cid)
        tx = tester.registry.functions.publishAlert(*args).transact({"from": tester.publisher})
        rc = tester.w3.eth.wait_for_transaction_receipt(tx)
        return tester.registry.events.AlertPublished().process_receipt(rc)[0]["args"]["alertId"]

    return _publish
