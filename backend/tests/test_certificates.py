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


# ---- tokenURI ipfs:// (Sepolia, §F.5): trang xác thực tải metadata qua IpfsClient rồi đối chiếu như data URI ----

GW = "https://rieng.mypinata.cloud/ipfs/"


def _ipfs(tmp_path):
    from depegguard.infra.ipfs import IpfsClient
    return IpfsClient(dry_dir=tmp_path / "ipfs", gateways=[GW], chain_id=None)   # chạy khô: CID theo nội dung


def _mint_ipfs(tester, client, ipfs, aid, alert_override=None) -> str:
    alert = {**client.get(f"/api/alerts/{aid}").json(), **(alert_override or {})}
    md = build_metadata(alert_id=aid, alert=alert, registry=tester.registry.address, chain_id=tester.chain.chain_id,
                        attest_tx=None)
    uri = "ipfs://" + ipfs.pin_json(md)
    tester.certificate.functions.mintCertificate(tester.publisher, aid, uri).transact({"from": tester.minter})
    return uri


def test_ipfs_metadata_duoc_tai_ve_va_doi_chieu(client, tester, publish, tmp_path):
    ipfs = _ipfs(tmp_path)
    client.app.state.ipfs = ipfs
    aid = _confirmed_alert(tester, publish)
    uri = _mint_ipfs(tester, client, ipfs, aid)
    c = client.get("/api/certificates/1").json()
    assert c["tokenURI"] == uri and c["metadata"]["name"].startswith("DepegGuard #")
    assert c["metadataUrl"] == GW + uri.removeprefix("ipfs://")                  # gateway riêng của backend
    assert c["checks"] == {"alertConfirmed": True, "linkBack": True, "metadataMatches": True} and c["verified"] is True
    assert client.get("/api/certificates").json() == [c]


def test_ipfs_metadata_sai_bi_bat(client, tester, publish, tmp_path):
    """Minter ghim metadata sai lên IPFS: trước đây bỏ qua (chỉ hiện link), giờ phải báo không khớp."""
    ipfs = _ipfs(tmp_path)
    client.app.state.ipfs = ipfs
    aid = _confirmed_alert(tester, publish)
    _mint_ipfs(tester, client, ipfs, aid, alert_override={"coin": "USDC"})
    c = client.get("/api/certificates/1").json()
    assert c["checks"]["metadataMatches"] is False and c["verified"] is False


def test_ipfs_loi_thi_khong_doi_chieu_nhung_van_co_link(client, tester, publish, tmp_path):
    ipfs = _ipfs(tmp_path)
    client.app.state.ipfs = ipfs
    aid = _confirmed_alert(tester, publish)
    uri = _mint_ipfs(tester, client, ipfs, aid)
    (ipfs.dry_dir / uri.removeprefix("ipfs://")).unlink()                         # gateway không trả được tệp
    from depegguard.services import nft_view
    nft_view._ipfs_metadata.clear()
    c = client.get("/api/certificates/1").json()
    assert c["metadata"] is None and c["metadataUrl"] == GW + uri.removeprefix("ipfs://")
    assert "metadataMatches" not in c["checks"] and c["verified"] is True        # không đánh trượt vì IPFS tạm lỗi


def test_ipfs_metadata_chi_tai_mot_lan(client, tester, publish, tmp_path, monkeypatch):
    ipfs = _ipfs(tmp_path)
    client.app.state.ipfs = ipfs
    aid = _confirmed_alert(tester, publish)
    _mint_ipfs(tester, client, ipfs, aid)
    from depegguard.services import nft_view
    nft_view._ipfs_metadata.clear()
    calls = []
    real = ipfs.fetch
    monkeypatch.setattr(ipfs, "fetch", lambda cid: calls.append(cid) or real(cid))
    for _ in range(3):
        assert client.get("/api/certificates/1").json()["checks"]["metadataMatches"] is True
    assert len(calls) == 1                                                         # CID bất biến: lưu đệm an toàn
