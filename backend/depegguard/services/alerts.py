"""Đọc cảnh báo trên Registry và đối chiếu với 14 dòng mẫu của bên ML (sample_data/alerts.json)."""
from __future__ import annotations

from datetime import UTC, datetime
from typing import Optional

from depegguard.domain.constants import COINS, DIRECTIONS, OUTCOMES
from depegguard.domain.samples import load_samples
from depegguard.infra.chain import Chain


def utc_iso(ts: int) -> str:
    return datetime.fromtimestamp(int(ts), UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _fields(chain: Chain) -> list[str]:
    fn = next(i for i in chain.registry.abi if i.get("type") == "function" and i.get("name") == "getAlert")
    return [c["name"] for c in fn["outputs"][0]["components"]]


def _sample_key(coin: str, pred_ts: int, horizon: int, direction: str) -> tuple:
    return coin, int(pred_ts), int(horizon), direction.capitalize()


def sample_index(repo_root) -> dict[tuple, dict]:
    return {_sample_key(r["coin"], r["predTs"], r["horizonH"], r["dir"]): r for r in load_samples(repo_root)["alerts"]}


ZERO32 = b"\x00" * 32


def read_provenance(chain: Chain) -> Optional[dict]:
    """Provenance neo on-chain bằng setProvenance (PROV2), dạng hex không 0x. None nếu Registry chưa neo."""
    code, xy = chain.call(chain.require_registry().functions.getProvenance)
    if bytes(code) == ZERO32 and bytes(xy) == ZERO32:
        return None
    return {"codeTreeSha256": bytes(code).hex(), "xySha256": bytes(xy).hex()}


def read_alert(chain: Chain, alert_id: int, samples: Optional[dict] = None) -> dict:
    reg = chain.require_registry()
    a = dict(zip(_fields(chain), chain.call(reg.functions.getAlert, alert_id)))
    token = chain.call(chain.certificate.functions.certificateOf, alert_id) if chain.certificate is not None else None
    direction = DIRECTIONS[a["dir"]]
    row = (samples if samples is not None else sample_index(chain.repo_root)).get(
        _sample_key(a["coin"], a["predTs"], a["horizonH"], direction))
    return {
        "id": alert_id, "coin": a["coin"], "predTs": a["predTs"], "predTsUtc": utc_iso(a["predTs"]),
        "horizonH": a["horizonH"], "dir": direction, "scoreE9": a["scoreE9"], "thetaE9": a["thetaE9"],
        "devSignedBps": a["devSignedBps"], "evidenceCid": a["evidenceCid"], "outcome": OUTCOMES[a["outcome"]],
        "realizedDevBps": a["realizedDevBps"], "publisher": a["publisher"], "certificateTokenId": token,
        "localId": row["localId"] if row else None, "event": row["event"] if row else None,
    }


def alert_ids(chain: Chain, coin: Optional[str] = None) -> list[int]:
    reg = chain.require_registry()
    ids: list[int] = []
    for c in ([coin] if coin else COINS):
        ids.extend(int(i) for i in chain.call(reg.functions.getAlertsByCoin, c))
    return sorted(ids)


def list_alerts(chain: Chain, coin: Optional[str] = None) -> list[dict]:
    idx = sample_index(chain.repo_root)
    return [read_alert(chain, i, idx) for i in alert_ids(chain, coin)]


def samples_with_status(chain: Chain) -> list[dict]:
    """14 dòng mẫu + đã công bố trên Registry hiện tại chưa (khớp theo coin, predTs, horizon, hướng = khoá chống trùng RB5)."""
    published = {_sample_key(a["coin"], a["predTs"], a["horizonH"], a["dir"]): a for a in list_alerts(chain)}
    out = []
    for r in load_samples(chain.repo_root)["alerts"]:
        a = published.get(_sample_key(r["coin"], r["predTs"], r["horizonH"], r["dir"]))
        out.append({
            "localId": r["localId"], "event": r["event"], "coin": r["coin"], "predTs": r["predTs"],
            "predTsUtc": utc_iso(r["predTs"]), "offsetHoursBeforeOnset": r.get("offsetHoursBeforeOnset"),
            "horizonH": r["horizonH"], "dir": r["dir"].capitalize(), "scoreE9": r["scoreE9"], "thetaE9": r["thetaE9"],
            "devSignedBps": r["devSignedBps"], "realizedDevBps": r["realizedDevBps"],
            "expectedOutcome": r["expectedOutcome"], "topFeature": r.get("topFeature"),
            "shapFigure": r.get("shapFigure"),
            "alertId": a["id"] if a else None, "outcome": a["outcome"] if a else None,
        })
    return out
