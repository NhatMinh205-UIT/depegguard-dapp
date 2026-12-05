"""Số liệu tổng quan, hoạt động gần đây (event), provenance on-chain so với bản đóng băng."""
from __future__ import annotations

from depegguard.domain.constants import COINS, OUTCOMES
from depegguard.domain.samples import load_samples
from depegguard.domain.transparency import TRANSPARENCY
from depegguard.infra.chain import Chain
from depegguard.services.alerts import list_alerts, utc_iso

ZERO32 = b"\x00" * 32


def summary(chain: Chain) -> dict:
    reg = chain.require_registry()
    alerts = list_alerts(chain)
    totals = {o: sum(a["outcome"] == o for a in alerts) for o in OUTCOMES}
    code, xy = chain.call(reg.functions.getProvenance)
    on_chain = None if (bytes(code) == ZERO32 and bytes(xy) == ZERO32) else {
        "codeTreeSha256": bytes(code).hex(), "xySha256": bytes(xy).hex()}
    sample = load_samples(chain.repo_root)
    src = sample["source"]
    frozen = {"codeTreeSha256": src["codeTreeSha256"], "xySha256": src["xySha256"], "freezeTag": src["freezeTag"],
              "model": src.get("model")}
    return {
        "total": len(alerts),
        "pending": totals["Pending"], "confirmed": totals["ConfirmedDepeg"], "noDepeg": totals["NoDepeg"],
        "certificates": sum(1 for a in alerts if a["certificateTokenId"]),
        "byCoin": {c: sum(a["coin"] == c for a in alerts) for c in COINS},
        "provenance": {
            "onChain": on_chain, "frozen": frozen,
            "match": on_chain is not None and on_chain["codeTreeSha256"] == frozen["codeTreeSha256"]
            and on_chain["xySha256"] == frozen["xySha256"],
        },
        "transparency": TRANSPARENCY,
        "coverage": {"byEvent": sample["coverage"]["byEvent"], "note": sample["coverage"]["note"],
                     "replayWarning": sample["replayWarning"]},
    }


def activity(chain: Chain, limit: int = 10) -> dict:
    """Mới nhất trước: công bố, xác minh (Registry), cấp NFT (Certificate). Đọc từ event, chỉ để hiển thị."""
    reg = chain.require_registry()
    events = chain.guard(lambda: chain.events.scan(reg))
    cert_events = chain.guard(lambda: chain.events.scan(chain.certificate)) if chain.certificate is not None else []
    coins = {a["id"]: a["coin"] for a in list_alerts(chain)}

    rows = []
    for e in events + cert_events:
        args = e["args"]
        if e["event"] == "AlertPublished":
            aid = int(args["alertId"])
            rows.append({"kind": "publish", "alertId": aid, "coin": coins.get(aid), "outcome": None,
                         "detail": f"{coins.get(aid, '?')} · horizon {args['horizonH']}h"})
        elif e["event"] == "OutcomeAttested":
            aid = int(args["alertId"])
            rows.append({"kind": "attest", "alertId": aid, "coin": coins.get(aid), "outcome": OUTCOMES[int(args["outcome"])],
                         "detail": f"{coins.get(aid, '?')} · lệch thực {args['realizedDevBps']} bps"})
        elif e["event"] == "CertificateIssued":
            aid = int(args["alertId"])
            rows.append({"kind": "mint", "alertId": aid, "coin": coins.get(aid), "outcome": None,
                         "detail": f"NFT #{args['tokenId']} cho {args['to'][:6]}…{args['to'][-4:]}"})
        else:
            continue
        rows[-1].update(block=e["block"], logIndex=e["logIndex"], txHash=e["txHash"], txUrl=chain.tx_url(e["txHash"]))
    rows.sort(key=lambda r: (r["block"], r["logIndex"]), reverse=True)
    rows = rows[:limit]
    for r in rows:
        r["time"] = utc_iso(chain.guard(lambda b=r["block"]: chain.events.block_time(b)))
        del r["logIndex"]
    all_events = events + cert_events
    return {
        "items": rows,
        "contract": {"deployBlock": chain.events.deploy_block(reg), "events": len(all_events),
                     "txCount": len({e["txHash"] for e in all_events})},
    }
