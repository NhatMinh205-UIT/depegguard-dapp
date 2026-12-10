import json
from unittest.mock import MagicMock, patch

import pytest
import requests

from depegguard.infra import ipfs

CID0 = "Qm" + "1" * 44
CID1 = "bafy" + "a" * 55


def test_check_cid_hop_le():
    assert ipfs.check_cid(CID0) == CID0
    assert ipfs.check_cid(CID1) == CID1


@pytest.mark.parametrize("bad", ["", "abc", "../etc/passwd", "Qm" + "0" * 44, CID1 + "/x", "dryrun-xyz", None, "b" * 200])
def test_check_cid_sai(bad):
    with pytest.raises(ipfs.IpfsError):
        ipfs.check_cid(bad)


def test_cid_gia_chi_o_chain_dev():
    cid = "dryrun-" + "a" * 64
    assert ipfs.check_cid(cid, 31337) == cid
    with pytest.raises(ipfs.IpfsError):
        ipfs.check_cid(cid, 11155111)


def test_dry_run_khong_duoc_o_sepolia(tmp_path):
    with pytest.raises(ipfs.IpfsError):
        ipfs.IpfsClient(jwt=None, chain_id=11155111, dry_dir=tmp_path)


def test_dry_roundtrip_va_cung_noi_dung_cung_cid(tmp_path):
    c = ipfs.IpfsClient(dry_dir=tmp_path, chain_id=31337)
    cid = c.pin_json({"a": 1})
    assert cid == c.pin_json({"a": 1}) != c.pin_json({"a": 2})
    assert json.loads(c.fetch(cid)) == {"a": 1}
    f = tmp_path / "x.bin"; f.write_bytes(b"hello")
    assert c.fetch(c.pin_file(f)) == b"hello"


def test_fetch_chan_duong_dan_la(tmp_path):
    c = ipfs.IpfsClient(dry_dir=tmp_path)
    with pytest.raises(ipfs.IpfsError):
        c.fetch("dryrun-../../secret")


def test_gateway_du_phong():
    c = ipfs.IpfsClient(jwt="jwt-that", gateways=["https://gw1/ipfs/", "https://gw2/ipfs/"], dry_run=False)
    ok = MagicMock(content=b"du lieu"); ok.raise_for_status = lambda: None
    def fake_get(url, timeout):
        if url.startswith("https://gw1"):
            raise requests.ConnectionError("gw1 chet")
        return ok
    with patch("depegguard.infra.ipfs.requests.get", side_effect=fake_get) as g:
        assert c.fetch(CID0) == b"du lieu"
        assert g.call_count == 2


def test_moi_gateway_loi():
    c = ipfs.IpfsClient(jwt="jwt-that", gateways=["https://gw1/ipfs/"], dry_run=False)
    with patch("depegguard.infra.ipfs.requests.get", side_effect=requests.Timeout("x")):
        with pytest.raises(ipfs.IpfsError):
            c.fetch(CID0)


def test_pinata_tra_cid_gia_bi_chan():
    c = ipfs.IpfsClient(jwt="jwt-that", dry_run=False)
    r = MagicMock(); r.raise_for_status = lambda: None; r.json.return_value = {"IpfsHash": "khong-phai-cid"}
    with patch("depegguard.infra.ipfs.requests.post", return_value=r):
        with pytest.raises(ipfs.IpfsError):
            c.pin_json({"a": 1})


def test_pinata_thanh_cong():
    c = ipfs.IpfsClient(jwt="jwt-that", dry_run=False)
    r = MagicMock(); r.raise_for_status = lambda: None; r.json.return_value = {"IpfsHash": CID0}
    with patch("depegguard.infra.ipfs.requests.post", return_value=r) as p:
        assert c.pin_json({"a": 1}) == CID0
        assert p.call_args.kwargs["headers"]["Authorization"] == "Bearer jwt-that"


def test_jwt_mau_la_dry_run(tmp_path):
    assert ipfs.IpfsClient(jwt="YOUR_PINATA_JWT", dry_dir=tmp_path).dry_run is True
    assert ipfs.IpfsClient(jwt="", dry_dir=tmp_path).dry_run is True
    assert ipfs.IpfsClient(jwt="jwt-that", dry_run=False).dry_run is False


def test_khong_con_ham_doc_bien_moi_truong():
    for name in ("_env_jwt", "_env_gateways", "_env_client", "is_dry_run", "pin_file", "pin_json", "fetch"):
        assert not hasattr(ipfs, name), name


def test_loi_khong_lo_jwt():
    c = ipfs.IpfsClient(jwt="BI-MAT-123", dry_run=False)
    with patch("depegguard.infra.ipfs.requests.post", side_effect=requests.ConnectionError("loi BI-MAT-123")):
        with pytest.raises(ipfs.IpfsError) as e:
            c.pin_json({})
    assert "BI-MAT-123" not in str(e.value)
