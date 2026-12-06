"""GET /api/certificates: đọc + xác thực NFT bằng cách đối chiếu Certificate, Registry và metadata."""
from __future__ import annotations

from depegguard.services.certificates import build_metadata, data_uri


def _confirmed_alert(tester, publish) -> int:
    aid = publish(0)                                    # UST 24h, realizedDevBps -104 -> ConfirmedDepeg
    tester.registry.functions.attestOutcome(aid, -104).transact({"from": tester.verifier})
    return aid


def _mint(tester, aid, client, metadata_override=None):
    alert = client.get(f"/api/alerts/{aid}").json()
    md = build_metadata(alert_id=aid, alert=alert, registry=tester.registry.address, chain_id=tester.chain.chain_id,
                        attest_tx=None)
    md.update(metadata_override or {})
    tester.certificate.functions.mintCertificate(tester.publisher, aid, data_uri(md)).transact({"from": tester.minter})


def test_empty_and_not_found(client):
    assert client.get("/api/certificates").json() == []
    assert client.get("/api/certificates/1").status_code == 404


def test_minted_certificate_verifies(client, tester, publish):
    aid = _confirmed_alert(tester, publish)
    _mint(tester, aid, client)
    [c] = client.get("/api/certificates").json()
    assert c["tokenId"] == 1 and c["alertId"] == aid and c["coin"] == "UST"
    assert c["owner"] == tester.publisher and c["issuer"] == tester.minter and c["transferred"] is False
    assert c["metadata"]["name"].startswith("DepegGuard #") and c["tokenURI"].endswith("…")  # không trả nguyên data URI
    assert c["checks"] == {"alertConfirmed": True, "linkBack": True, "metadataMatches": True} and c["verified"] is True
    assert client.get("/api/certificates/1").json() == c


def test_transfer_shows_new_owner(client, tester, publish):
    aid = _confirmed_alert(tester, publish)
    _mint(tester, aid, client)
    tester.certificate.functions.safeTransferFrom(tester.publisher, tester.admin, 1).transact({"from": tester.publisher})
    c = client.get("/api/certificates/1").json()
    assert c["owner"] == tester.admin and c["transferred"] is True and c["verified"] is True


def test_tampered_metadata_detected(client, tester, publish):
    """Minter ghi metadata sai (coin khác): contract không kiểm nội dung URI, nhưng trang xác thực phải bắt được."""
    aid = _confirmed_alert(tester, publish)
    alert = client.get(f"/api/alerts/{aid}").json()
    md = build_metadata(alert_id=aid, alert={**alert, "coin": "USDC"}, registry=tester.registry.address,
                        chain_id=tester.chain.chain_id, attest_tx=None)
    tester.certificate.functions.mintCertificate(tester.publisher, aid, data_uri(md)).transact({"from": tester.minter})
    c = client.get("/api/certificates/1").json()
    assert c["checks"]["metadataMatches"] is False and c["verified"] is False


def test_ipfs_uri_gives_gateway_link(client, tester, publish):
    aid = _confirmed_alert(tester, publish)
    tester.certificate.functions.mintCertificate(tester.publisher, aid, "ipfs://bafybeigdyrexample").transact(
        {"from": tester.minter})
    c = client.get("/api/certificates/1").json()
    assert c["metadata"] is None and c["metadataUrl"] == "https://gateway.pinata.cloud/ipfs/bafybeigdyrexample"
    assert "metadataMatches" not in c["checks"] and c["verified"] is True
