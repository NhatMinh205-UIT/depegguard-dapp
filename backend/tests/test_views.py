"""API đọc cho frontend: /dashboard, /activity, /roles, /roles/{address}, /samples (§I.9)."""
from __future__ import annotations

from depegguard.domain.samples import load_samples
from tests.conftest import REPO


def attest(tester, alert_id: int, realized_bps: int):
    tester.registry.functions.attestOutcome(alert_id, realized_bps).transact({"from": tester.verifier})


def set_provenance(tester):
    src = load_samples(REPO)["source"]
    tester.registry.functions.setProvenance(bytes.fromhex(src["codeTreeSha256"]), bytes.fromhex(src["xySha256"])
                                            ).transact({"from": tester.admin})


def test_dashboard_counts_and_provenance(client, publish, tester):
    d = client.get("/api/dashboard").json()
    assert d["total"] == 0 and d["provenance"]["onChain"] is None and d["provenance"]["match"] is False
    assert any(t.get("must") for t in d["transparency"]) and "USDe" in d["coverage"]["note"]

    a, b, c = publish(0), publish(7), publish(5)
    attest(tester, a, -2000)   # lệch -20% -> ConfirmedDepeg
    attest(tester, b, -55)     # chưa tới 1% -> NoDepeg
    set_provenance(tester)
    d = client.get("/api/dashboard").json()
    assert (d["total"], d["pending"], d["confirmed"], d["noDepeg"]) == (3, 1, 1, 1)
    assert d["byCoin"]["UST"] == 2 and d["byCoin"]["USDC"] == 1
    assert d["provenance"]["match"] is True


def test_activity_newest_first(client, publish, tester):
    aid = publish(0)
    attest(tester, aid, -2000)
    act = client.get("/api/activity", params={"limit": 5}).json()
    kinds = [i["kind"] for i in act["items"]]
    assert kinds == ["attest", "publish"]
    first = act["items"][0]
    assert first["outcome"] == "ConfirmedDepeg" and first["coin"] == "UST" and first["txHash"].startswith("0x")
    assert first["time"].endswith("Z") and first["txUrl"] is None  # chain test không có explorer
    assert act["contract"]["deployBlock"] == 0 and act["contract"]["events"] >= 4


def test_samples_mark_published(client, publish):
    rows = client.get("/api/samples").json()
    assert len(rows) == 14 and all(r["alertId"] is None for r in rows)
    aid = publish(8)
    rows = {r["localId"]: r for r in client.get("/api/samples").json()}
    assert rows[8]["alertId"] == aid and rows[8]["outcome"] == "Pending" and rows[8]["expectedOutcome"] == "NoDepeg"
    assert rows[0]["alertId"] is None
    alert = client.get(f"/api/alerts/{aid}").json()
    assert alert["localId"] == 8 and alert["event"] == "Terra_UST" and alert["predTsUtc"].endswith("Z")


def test_roles_two_ledgers(client, tester):
    r = client.get("/api/roles").json()
    reg, cert = r["ledgers"]
    assert reg["address"] == tester.registry.address and cert["address"] == tester.certificate.address
    by = {x["short"]: x for x in reg["roles"] + cert["roles"]}
    assert by["PUBLISHER"]["members"] == [tester.publisher] and by["VERIFIER"]["members"] == [tester.verifier]
    assert by["ADMIN Registry"]["members"] == [tester.admin] and by["MINTER"]["members"] == [tester.minter]
    assert by["PUBLISHER"]["admin"] == "DEFAULT_ADMIN_ROLE"
    assert len(r["matrix"]["cols"]) == 7 and all(len(row["allowed"]) == 7 for row in r["matrix"]["rows"])


def test_roles_lookup(client, tester):
    roles = client.get(f"/api/roles/{tester.minter.lower()}").json()
    assert roles["address"] == tester.minter  # trả về dạng EIP-55
    assert [k for k, v in roles["roles"].items() if v] == ["MINTER"]
    # ADMIN của hai sổ là hai quyền riêng
    tester.certificate.functions.renounceRole(b"\x00" * 32, tester.admin).transact({"from": tester.admin})
    roles = client.get(f"/api/roles/{tester.admin}").json()["roles"]
    assert roles["ADMIN Registry"] is True and roles["ADMIN Certificate"] is False
    assert client.get("/api/roles/abc").status_code == 400


def test_serves_frontend_build_same_origin(settings, tester, tmp_path):
    """Có frontend/dist thì backend phục vụ trang ở "/" và trả index.html cho route phía trình duyệt; /api vẫn là API."""
    from fastapi.testclient import TestClient

    from depegguard.main import create_app

    dist = tmp_path / "dist"
    (dist / "assets").mkdir(parents=True)
    (dist / "index.html").write_text("<html>DepegGuard SPA</html>")
    (dist / "assets" / "app.js").write_text("console.log(1)")
    (tmp_path / "bi-mat.txt").write_text("khong duoc lo")
    s = settings.model_copy(update={"frontend_dist": dist})
    with TestClient(create_app(s, chain=tester.chain)) as c:
        assert "DepegGuard SPA" in c.get("/").text and "DepegGuard SPA" in c.get("/alerts").text
        assert c.get("/assets/app.js").text == "console.log(1)"
        assert c.get("/api/config").json()["chainId"] == tester.chain.chain_id
        assert c.get("/api/khong-co").status_code == 404
        assert "khong duoc lo" not in c.get("/..%2Fbi-mat.txt").text  # không thoát khỏi thư mục build


def test_config_network(client):
    cfg = client.get("/api/config").json()
    assert cfg["network"].startswith("Chain") and cfg["explorer"] is None


def test_publisher_role_shows_in_lookup(client, tester):
    roles = client.get(f"/api/roles/{tester.publisher}").json()["roles"]
    assert roles["PUBLISHER"] is True and roles["VERIFIER"] is False
