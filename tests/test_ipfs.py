import json

import pytest

from app import ipfs


@pytest.fixture(autouse=True)
def dry(monkeypatch, tmp_path):
    monkeypatch.delenv("PINATA_JWT", raising=False)
    monkeypatch.setattr(ipfs, "DRY_DIR", tmp_path / "ipfs_dry")


def test_pin_file_roundtrip(tmp_path):
    f = tmp_path / "a.bin"
    f.write_bytes(b"hello ipfs")
    cid = ipfs.pin_file(str(f))
    assert cid.startswith("dryrun-")
    assert ipfs.fetch(cid) == b"hello ipfs"


def test_pin_json_roundtrip():
    obj = {"coin": "UST", "horizonH": 24}
    cid = ipfs.pin_json(obj)
    assert json.loads(ipfs.fetch(cid)) == obj


def test_cung_noi_dung_cung_cid():
    assert ipfs.pin_json({"a": 1}) == ipfs.pin_json({"a": 1})
    assert ipfs.pin_json({"a": 1}) != ipfs.pin_json({"a": 2})


def test_jwt_mau_van_la_dry_run(monkeypatch):
    monkeypatch.setenv("PINATA_JWT", "YOUR_PINATA_JWT")
    assert ipfs.is_dry_run() is True