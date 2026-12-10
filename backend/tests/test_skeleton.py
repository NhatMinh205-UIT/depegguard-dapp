"""Khung FastAPI: /api/docs, /api/config, /api/alerts đọc Registry thật, fail-closed khi RPC lỗi, migration."""
from __future__ import annotations

import re

from sqlalchemy import inspect

from depegguard.store.db import make_engine


def test_openapi_docs(client):
    assert client.get("/api/docs").status_code == 200
    paths = client.get("/api/openapi.json").json()["paths"]
    assert {"/api/config", "/api/alerts", "/api/alerts/{alert_id}"} <= set(paths)


def test_config(client, tester):
    cfg = client.get("/api/config").json()
    assert cfg["chainId"] == tester.chain.chain_id
    assert cfg["registry"] == tester.registry.address and cfg["certificate"] == tester.certificate.address
    assert all(re.fullmatch(r"[0-9a-f]{64}", v) for v in cfg["abiSha256"].values())


def test_alerts_empty(client):
    r = client.get("/api/alerts", params={"coin": "UST"})
    assert r.status_code == 200 and r.json() == []


def test_alerts_read_from_registry(client, publish, tester):
    ust, usdc = publish(0, "bafy-ust"), publish(5, "bafy-usdc")  # localId 0 = UST, 5 = USDC
    all_alerts = client.get("/api/alerts").json()
    assert [a["id"] for a in all_alerts] == [ust, usdc]

    only_ust = client.get("/api/alerts", params={"coin": "UST"}).json()
    assert len(only_ust) == 1
    a = only_ust[0]
    assert a["coin"] == "UST" and a["dir"] == "Down" and a["outcome"] == "Pending"
    assert a["evidenceCid"] == "bafy-ust" and a["publisher"] == tester.publisher
    assert a["certificateTokenId"] == 0  # Certificate đã cấu hình, chưa cấp

    one = client.get(f"/api/alerts/{usdc}").json()
    assert one["coin"] == "USDC" and one["id"] == usdc


def test_alert_not_found_and_bad_input(client):
    assert client.get("/api/alerts/99").status_code == 404
    assert client.get("/api/alerts/0").status_code == 422          # id bắt đầu từ 1
    assert client.get("/api/alerts", params={"coin": "LUSD"}).status_code == 422


def test_rpc_down_is_503_and_redacted(settings):
    """Fail-closed: RPC chết thì 503, và không lộ URL có khoá API ra response."""
    from fastapi.testclient import TestClient

    from depegguard.main import create_app

    s = settings.model_copy(update={"rpc_url": "http://127.0.0.1:9/v2/SECRETKEY123", "rpc_timeout_s": 2})
    with TestClient(create_app(s)) as c:
        r = c.get("/api/alerts")
        assert r.status_code == 503 and "SECRETKEY123" not in r.text
        assert c.get("/api/config").status_code == 200  # config không cần RPC


def test_wrong_chain_is_503(settings, tester):
    from fastapi.testclient import TestClient

    from depegguard.main import create_app

    tester.chain.chain_id = 11155111  # cấu hình nói Sepolia nhưng RPC là eth-tester
    with TestClient(create_app(settings, chain=tester.chain)) as c:
        r = c.get("/api/alerts")
        assert r.status_code == 503 and "chain" in r.json()["detail"]


def test_migrations_up_and_down(tmp_path):
    from depegguard.store import migrate

    url = f"sqlite:///{tmp_path / 'm.db'}"
    migrate.upgrade(url)
    engine = make_engine(url)
    assert "audit_log" in inspect(engine).get_table_names()
    migrate.downgrade(url)
    assert "audit_log" not in inspect(engine).get_table_names()
    engine.dispose()


def test_audit_record(settings):
    from depegguard.store import audit
    from depegguard.store.db import make_sessionmaker
    from depegguard.store.models import AuditLog

    engine = make_engine(settings.database_url)
    with make_sessionmaker(engine)() as db:
        audit.record(db, action="test", result="ok", address="0x" + "11" * 20)
        db.commit()
        assert db.query(AuditLog).one().action == "test"
    engine.dispose()


def test_require_role_ten_sai_bao_ngay():
    """B4: tên role / contract sai là lỗi lập trình, báo lúc khai báo route chứ không đợi request."""
    import pytest as _pytest

    from depegguard.api.deps import require_role
    assert callable(require_role("VERIFIER_ROLE")) and callable(require_role("MINTER_ROLE", "certificate"))
    for bad in (("MINTER_ROLE", "registry"), ("PUBLISHER_ROLE", "certificate"), ("VERIFIER", "registry"),
                ("VERIFIER_ROLE", "khac")):
        with _pytest.raises(ValueError):
            require_role(*bad)
