"""Lệnh bật máy demo Sepolia (scripts/demo_sepolia.py): kiểm origin tunnel, chọn RPC, biến môi trường, địa chỉ contract."""
from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

from depegguard.config import Settings

_spec = importlib.util.spec_from_file_location("demo_sepolia", Path(__file__).resolve().parents[1] / "scripts" / "demo_sepolia.py")
demo = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(demo)


@pytest.mark.parametrize("origin, want", [
    ("https://abc-def.trycloudflare.com", "https://abc-def.trycloudflare.com"),
    ("https://abc-def.trycloudflare.com/", "https://abc-def.trycloudflare.com"),
    ("  http://localhost:8000 ", "http://localhost:8000"),
    ("http://127.0.0.1:8000", "http://127.0.0.1:8000"),
])
def test_origin_hop_le(origin, want):
    assert demo.check_origin(origin) == want


@pytest.mark.parametrize("origin", [
    "abc.trycloudflare.com",                       # thiếu scheme
    "https://abc.trycloudflare.com/alerts",        # thừa đường dẫn: Origin trình duyệt gửi sẽ không khớp
    "http://abc.trycloudflare.com",                # ngoài máy mà không https
    "http://192.168.1.5:8000",
    "ftp://abc.trycloudflare.com",
])
def test_origin_sai_bi_chan(origin):
    with pytest.raises(demo.DemoError):
        demo.check_origin(origin)


def test_chon_rpc():
    sepolia = {"https://rpc-sepolia.example"}
    is_sep = lambda url, cid: url in sepolia and cid == demo.CHAIN_ID  # noqa: E731
    assert demo.pick_rpc(None, "https://rpc-sepolia.example", is_sep) == "https://rpc-sepolia.example"
    assert demo.pick_rpc(None, "http://127.0.0.1:8545", is_sep) == demo.PUBLIC_LOG_RPC[demo.CHAIN_ID][0]
    assert demo.pick_rpc("https://rpc-sepolia.example", "", is_sep) == "https://rpc-sepolia.example"
    with pytest.raises(demo.DemoError):
        demo.pick_rpc("http://127.0.0.1:8545", "", is_sep)


def test_bien_moi_truong_demo_thang_env_file():
    env = demo.demo_env({"PATH": "x", "DG_CHAIN_ID": "31337"}, "https://a.trycloudflare.com", "https://rpc")
    assert env["PATH"] == "x" and env["DG_CHAIN_ID"] == "11155111" and env["DG_RPC_URL"] == "https://rpc"
    assert env["DG_DATABASE_URL"].endswith("depegguard-sepolia.db")
    assert env["VITE_CHAIN_ID"] == "11155111"                                          # giao diện build cho Sepolia
    s = Settings(_env_file=None, chain_id=int(env["DG_CHAIN_ID"]), app_origin=env["DG_APP_ORIGIN"])
    assert s.allowed_origins[0] == "https://a.trycloudflare.com"
    assert s.app_domain == "a.trycloudflare.com" and s.cookie_secure


def test_dia_chi_contract_dat_cung_sai_thi_dung():
    demo.check_addresses(Settings(_env_file=None))                                     # không đặt: lấy từ Ignition
    demo.check_addresses(Settings(_env_file=None, registry_address=demo.NET["registry"].lower()))
    with pytest.raises(demo.DemoError, match="DG_REGISTRY_ADDRESS"):
        demo.check_addresses(Settings(_env_file=None, registry_address="0x5FbDB2315678afecb367f032d93F642f64180aa3"))
