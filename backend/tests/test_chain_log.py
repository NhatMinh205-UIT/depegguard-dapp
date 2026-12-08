"""Đọc log qua nhiều nguồn RPC (chain_log.EventLog): nguồn đã xoá lịch sử cũ hoặc đang chết thì dùng nguồn sau."""
from __future__ import annotations

from depegguard.infra.chain_log import EventLog


class PrunedSource:
    """Giống publicnode trên Sepolia: chỉ giữ log từ block `keep_from`, cũ hơn báo 4444."""

    def __init__(self, w3, keep_from: int):
        self.w3, self.keep_from, self.calls = w3, keep_from, 0
        self.eth = self

    @property
    def block_number(self):
        return self.w3.eth.block_number

    def get_logs(self, params):
        self.calls += 1
        if params["fromBlock"] < self.keep_from:
            raise ValueError({"code": 4444, "message": "pruned history unavailable"})
        return self.w3.eth.get_logs(params)


class DeadSource:
    def __init__(self):
        self.eth = self

    @property
    def block_number(self):
        raise ConnectionError("không kết nối được")

    def get_logs(self, params):  # pragma: no cover - không được gọi tới
        raise AssertionError("nguồn chết không được dùng")


def _names(events):
    return [(e["event"], e["block"]) for e in events]


def test_nguon_xoa_lich_su_thi_doc_nguon_sau(tester, publish):
    publish(0)
    publish(5)
    expected = _names(EventLog(tester.w3).scan(tester.registry))
    assert [n for n, _ in expected].count("AlertPublished") == 2

    pruned = PrunedSource(tester.w3, keep_from=tester.w3.eth.block_number)  # mọi log cũ đều đã bị xoá
    got = EventLog(tester.w3, [pruned]).scan(tester.registry)
    assert _names(got) == expected and pruned.calls >= 1


def test_nguon_chet_bi_bo_qua(tester, publish):
    publish(0)
    got = EventLog(tester.w3, [DeadSource()]).scan(tester.registry)
    assert "AlertPublished" in [e["event"] for e in got]


def test_lan_quet_sau_chi_doc_block_moi(tester, publish):
    publish(0)
    log = EventLog(tester.w3)
    first = len(log.scan(tester.registry))
    publish(5)
    assert len(log.scan(tester.registry)) == first + 1


def test_thu_tu_nguon_tu_cau_hinh():
    """Sepolia: DG_LOGS_RPC_URL trước, rồi RPC công khai (Tenderly đủ lịch sử, publicnode dự phòng), RPC chính cuối."""
    from depegguard.config import Settings
    from depegguard.infra.chain import PUBLIC_LOG_RPC, Chain

    s = Settings(_env_file=None, chain_id=11155111, rpc_url="http://127.0.0.1:9/chinh",
                 logs_rpc_url="http://127.0.0.1:9/log")
    urls = [src.provider.endpoint_uri for src in Chain.from_settings(s).events.sources]
    assert urls == ["http://127.0.0.1:9/log", *PUBLIC_LOG_RPC[11155111], "http://127.0.0.1:9/chinh"]

    local = Settings(_env_file=None, chain_id=31337, rpc_url="http://127.0.0.1:8545")
    assert [src.provider.endpoint_uri for src in Chain.from_settings(local).events.sources] == ["http://127.0.0.1:8545"]


def test_api_activity_van_chay_khi_nguon_phu_chet(tester, publish, settings):
    from fastapi.testclient import TestClient

    from depegguard.main import create_app

    publish(0)
    tester.chain.events = EventLog(tester.w3, [DeadSource(), PrunedSource(tester.w3, keep_from=10**9)])
    with TestClient(create_app(settings, chain=tester.chain)) as c:
        r = c.get("/api/activity", params={"limit": 5})
        assert r.status_code == 200 and r.json()["items"][0]["kind"] == "publish"
