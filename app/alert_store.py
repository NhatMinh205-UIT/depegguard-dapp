"""Nguồn dữ liệu cảnh báo cho DApp (T3).

Hai chế độ, cùng một dạng dữ liệu trả về để template không phải biết nguồn:

  ChainSource  — đọc DepegRegistry on-chain (getAlertsByCoin, getAlert, getProvenance).
                 Dùng khi đã có deployments/abi/DepegRegistry.json VÀ REGISTRY_ADDRESS.
  SampleSource — đọc sample_data/alerts.json (14 dòng thật từ repo ML). Dùng khi T1 chưa
                 xuất ABI / chưa deploy. Trang web ghi rõ "nguồn: dữ liệu mẫu, chưa on-chain".

Ngoài ra: ánh xạ một dòng alerts.json -> tham số publishAlert, và kiểm hợp lệ phía app
(trùng các ràng buộc 2–4 của contract) để tránh gửi giao dịch chắc chắn bị revert.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path
from typing import Any, Optional

from app import web3_client as wc

ROOT = Path(__file__).resolve().parents[1]
SAMPLE_PATH = ROOT / "sample_data" / "alerts.json"

# Khớp §3.1 của KE_HOACH_CHOT
COINS = ["DAI", "USDC", "USDT", "USDe", "UST"]
HORIZONS = [1, 6, 24]
DIRECTIONS = ["Down", "Up"]                         # enum Direction
OUTCOMES = ["Pending", "ConfirmedDepeg", "NoDepeg"]  # enum Outcome
SCORE_SCALE = 10**9
NETWORK_NAMES = {11155111: "Sepolia", 1: "Ethereum Mainnet"}
DEPEG_THRESHOLD_BPS = 100
ALERT_FIELDS = [  # thứ tự trường của struct Alert — dùng khi ABI không kèm tên trường
    "coin", "predTs", "horizonH", "dir", "scoreE9", "thetaE9", "devSignedBps",
    "evidenceCid", "outcome", "realizedDevBps", "publisher", "exists",
]

# Hộp "Minh bạch học thuật" — §7 của KE_HOACH_CHOT. Hai dòng cuối là BẮT BUỘC.
TRANSPARENCY = [
    ("Tag đóng băng", "freeze-ai-ml-2026-11-24", "repo depegguard-ml"),
    ("Luật nền", "M0_dir, F1 = 0,321 (down 24h) / 0,173 (down 6h), 5coin", "Phụ lục D1"),
    ("FPR thực đo (LOEO, vùng sự kiện)", "2,08% (M0_dir) – 4,85% (M2)", "Phụ lục C1"),
    ("Cảnh báo giả (walk-forward, 5coin)",
     "M0 17–20, M0_dir 30–33, M2 11–27 giờ/tháng/coin; FPR thực 1,9–4,8%", "hậu kiểm 14/11"),
    ("Giới hạn mẫu", "8 cụm sự kiện ở all, 4 ở 5coin", "bảng điểm"),
    ("Ca không bắt được", "USDe: không báo ở FPR 1% tại mọi mốc từ −24h đến −1h", "hậu kiểm 14/11 §2"),
]


# ---------------------------------------------------------------------------
# Dữ liệu mẫu
# ---------------------------------------------------------------------------

@lru_cache(maxsize=1)
def load_sample() -> dict:
    return json.loads(SAMPLE_PATH.read_text(encoding="utf-8"))


def sample_rows() -> list[dict]:
    return list(load_sample()["alerts"])


def sample_row(local_id: int) -> Optional[dict]:
    return next((r for r in sample_rows() if r["localId"] == local_id), None)


def match_sample(coin: str, pred_ts: int, horizon_h: int, direction: int) -> Optional[dict]:
    """Tìm dòng alerts.json khớp một cảnh báo on-chain (để lấy sẵn realizedDevBps khi attest)."""
    for r in sample_rows():
        if (r["coin"], r["predTs"], r["horizonH"], dir_index(r["dir"])) == (coin, pred_ts, horizon_h, direction):
            return r
    return None


def dir_index(d: Any) -> int:
    """'down'/'Down'/0 -> 0, 'up'/'Up'/1 -> 1."""
    if isinstance(d, int):
        if d in (0, 1):
            return d
        raise ValueError(f"dir phải là 0 hoặc 1, nhận {d}")
    s = str(d).strip().lower()
    if s in ("down", "0"):
        return 0
    if s in ("up", "1"):
        return 1
    raise ValueError(f"dir không hợp lệ: {d!r}")


def to_publish_args(row: dict, evidence_cid: str) -> tuple:
    """Dòng alerts.json -> 8 tham số publishAlert đúng thứ tự §3.1.

    Lưu ý: dùng `predTs` (prediction_time), KHÔNG dùng onset / target_ts.
    """
    return (
        row["coin"],
        int(row["predTs"]),
        int(row["horizonH"]),
        dir_index(row["dir"]),
        int(row["scoreE9"]),
        int(row["thetaE9"]),
        int(row["devSignedBps"]),
        evidence_cid,
    )


def validate_publish_args(args: tuple) -> list[str]:
    """Kiểm phía app các ràng buộc 2–4 của contract (role, trùng, thời gian để contract kiểm)."""
    coin, pred_ts, horizon_h, direction, score, theta, dev, cid = args
    errs = []
    if coin not in COINS:
        errs.append(f"Coin '{coin}' không thuộc danh sách {COINS}")
    if horizon_h not in HORIZONS:
        errs.append(f"Horizon {horizon_h} không thuộc {HORIZONS}")
    if direction not in (0, 1):
        errs.append("Hướng phải là Down (0) hoặc Up (1)")
    if not (0 <= theta <= SCORE_SCALE and 0 <= score <= SCORE_SCALE):
        errs.append("scoreE9 và thetaE9 phải nằm trong 0..1e9")
    elif score < theta:
        errs.append(f"scoreE9 ({score}) < thetaE9 ({theta}): không phải cảnh báo")
    if pred_ts <= 0:
        errs.append("predTs phải là unix giây > 0")
    if not (-2**31 <= dev < 2**31):
        errs.append("devSignedBps vượt int32")
    if not cid:
        errs.append("Thiếu evidenceCid (CID gói bằng chứng trên IPFS)")
    return errs


def expected_outcome(direction: int, realized_bps: int) -> str:
    """Cùng công thức attestOutcome §3.1 — dùng để hiển thị/đối chiếu, contract mới là nguồn thật."""
    if direction == 0:
        return "ConfirmedDepeg" if realized_bps <= -DEPEG_THRESHOLD_BPS else "NoDepeg"
    return "ConfirmedDepeg" if realized_bps >= DEPEG_THRESHOLD_BPS else "NoDepeg"


# ---------------------------------------------------------------------------
# Chuẩn hoá về một dạng dict cho template
# ---------------------------------------------------------------------------

def _utc(ts: int) -> str:
    return datetime.fromtimestamp(int(ts), tz=timezone.utc).strftime("%Y-%m-%d %H:%M UTC")


def _decorate(a: dict) -> dict:
    a["predTsUtc"] = _utc(a["predTs"])
    a["dirName"] = DIRECTIONS[a["dir"]]
    a["score"] = a["scoreE9"] / SCORE_SCALE
    a["theta"] = a["thetaE9"] / SCORE_SCALE
    a["scoreOverTheta"] = (a["scoreE9"] / a["thetaE9"]) if a["thetaE9"] else None
    return a


def normalize_chain_alert(alert_id: int, raw: Any, field_names: list[str] = ALERT_FIELDS) -> dict:
    """Struct Alert từ web3 (tuple hoặc dict) -> dict có tên trường + trường hiển thị."""
    if isinstance(raw, dict):
        a = dict(raw)
    else:
        a = dict(zip(field_names, raw))
    a["id"] = alert_id
    a["dir"] = int(a["dir"])
    a["outcome"] = int(a["outcome"])
    a["outcomeName"] = OUTCOMES[a["outcome"]]
    a["onChain"] = True
    return _decorate(a)


def normalize_sample_alert(row: dict) -> dict:
    a = {
        "id": row["localId"],
        "coin": row["coin"],
        "predTs": row["predTs"],
        "horizonH": row["horizonH"],
        "dir": dir_index(row["dir"]),
        "scoreE9": row["scoreE9"],
        "thetaE9": row["thetaE9"],
        "devSignedBps": row["devSignedBps"],
        "evidenceCid": "",
        # Dữ liệu mẫu chưa lên chuỗi: chưa có kết quả attest thật. Hiện kết quả KỲ VỌNG, ghi rõ.
        "outcome": OUTCOMES.index(row["expectedOutcome"]),
        "outcomeName": row["expectedOutcome"],
        "realizedDevBps": row["realizedDevBps"],
        "publisher": None,
        "exists": True,
        "event": row["event"],
        "offsetHoursBeforeOnset": row["offsetHoursBeforeOnset"],
        "shapFigure": row.get("shapFigure"),
        "onChain": False,
    }
    return _decorate(a)


def compute_stats(alerts: list[dict]) -> dict:
    s = {"pending": 0, "confirmed": 0, "no_depeg": 0}
    for a in alerts:
        s[{"Pending": "pending", "ConfirmedDepeg": "confirmed", "NoDepeg": "no_depeg"}[a["outcomeName"]]] += 1
    s["by_coin"] = {c: sum(1 for a in alerts if a["coin"] == c) for c in COINS}
    return s


# ---------------------------------------------------------------------------
# Nguồn dữ liệu
# ---------------------------------------------------------------------------

class SampleSource:
    mode = "sample"
    label = "Dữ liệu mẫu (sample_data/alerts.json), CHƯA on-chain"
    network = "Dữ liệu mẫu"
    address = None
    explorer = None

    def alerts(self, coin: Optional[str] = None) -> list[dict]:
        rows = [normalize_sample_alert(r) for r in sample_rows()]
        return [a for a in rows if coin in (None, "", "ALL") or a["coin"] == coin]

    def alert(self, alert_id: int) -> Optional[dict]:
        r = sample_row(alert_id)
        return normalize_sample_alert(r) if r else None

    def stats(self) -> dict:
        return compute_stats(self.alerts())

    def provenance(self) -> dict:
        src = load_sample()["source"]
        return {"codeTreeSha256": src["codeTreeSha256"], "xySha256": src["xySha256"],
                "fromChain": False}


class ChainSource:
    mode = "chain"

    def __init__(self, registry=None):
        self.registry = registry or wc.load_registry()
        self.w3 = self.registry.w3
        self.chain_id = self.w3.eth.chain_id
        self.address = self.registry.address
        self.network = NETWORK_NAMES.get(self.chain_id) or ("eth-tester" if wc.is_tester(self.w3) else f"chain {self.chain_id}")
        self.explorer = wc.EXPLORERS.get(self.chain_id)
        self.label = f"On-chain: DepegRegistry {self.address} (chain {self.chain_id})"
        self._fields = self._struct_fields()

    def _struct_fields(self) -> list[str]:
        """Lấy tên trường struct Alert từ ABI getAlert — chịu được nếu T1 đổi thứ tự trường."""
        for item in self.registry.abi:
            if item.get("type") == "function" and item.get("name") == "getAlert":
                comps = item["outputs"][0].get("components")
                if comps:
                    return [c["name"] for c in comps]
        return ALERT_FIELDS

    def alert_ids(self, coin: Optional[str] = None) -> list[int]:
        coins = COINS if coin in (None, "", "ALL") else [coin]
        ids: list[int] = []
        for c in coins:
            ids.extend(int(i) for i in wc.call(self.registry.functions.getAlertsByCoin, c))
        return sorted(ids)

    def alert(self, alert_id: int) -> Optional[dict]:
        try:
            raw = wc.call(self.registry.functions.getAlert, alert_id)
        except Exception:
            return None
        return normalize_chain_alert(alert_id, raw, self._fields)

    def alerts(self, coin: Optional[str] = None) -> list[dict]:
        return [a for a in (self.alert(i) for i in self.alert_ids(coin)) if a]

    def stats(self) -> dict:
        return compute_stats(self.alerts())

    def provenance(self) -> dict:
        code, xy = wc.call(self.registry.functions.getProvenance)
        return {"codeTreeSha256": bytes(code).hex(), "xySha256": bytes(xy).hex(), "fromChain": True}


def get_source():
    """Chọn nguồn: có ABI + REGISTRY_ADDRESS -> on-chain; không thì dữ liệu mẫu."""
    if wc.registry_configured():
        return ChainSource()
    return SampleSource()
