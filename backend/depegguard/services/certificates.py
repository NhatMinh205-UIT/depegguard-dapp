"""Metadata NFT chứng nhận (§I.8, EV6) và tokenURI cho mintCertificate.

Trường lấy theo mẫu của T2 (sample_data/nft_metadata_sample.json). Mọi giá trị đọc từ chuỗi, không nhận từ client.

tokenURI:
  - Có `pinner` (hàm ghim JSON lên IPFS, trả "ipfs://<CID>"; phần infra/ipfs của T4) thì dùng nó.
  - Chưa có pinner: chỉ Hardhat node (31337) được dùng data URI (JSON base64 nằm ngay trong tokenURI) để chạy thử
    hết vòng. Mạng khác thì từ chối (503), vì tokenURI trên Sepolia phải là IPFS (§F.5).
"""
from __future__ import annotations

import base64
import json
from typing import Callable, Optional

from depegguard.infra.chain import Chain

LOCAL_CHAIN_ID = 31337
Pinner = Callable[[dict], str]


class MetadataUnavailable(Exception):
    """Không tạo được tokenURI (chưa có IPFS trên mạng này)."""


def find_attest_tx(chain: Chain, alert_id: int) -> Optional[str]:
    """Tx hash của OutcomeAttested cho cảnh báo này (đọc event; chỉ để ghi vào metadata)."""
    reg = chain.require_registry()
    events = chain.guard(lambda: chain.events.scan(reg))
    for ev in reversed(events):
        if ev["event"] == "OutcomeAttested" and int(ev["args"]["alertId"]) == int(alert_id):
            return ev["txHash"]
    return None


def build_metadata(*, alert_id: int, alert: dict, registry: str, chain_id: int, attest_tx: Optional[str]) -> dict:
    coin, horizon, direction = alert["coin"], int(alert["horizonH"]), alert["dir"]
    traits = [
        ("alertId", int(alert_id)),
        ("coin", coin),
        ("horizonH", horizon),
        ("dir", direction),
        ("outcome", alert["outcome"]),
        ("realizedDevBps", int(alert["realizedDevBps"])),
        ("evidenceCid", alert["evidenceCid"]),
        ("registry", registry),
        ("chainId", int(chain_id)),
        ("attestTx", attest_tx or ""),
    ]
    return {
        "name": f"DepegGuard #{alert_id} · {coin} depeg {horizon}h",
        "description": f"Chứng nhận cảnh báo depeg {coin} được xác nhận on-chain (ConfirmedDepeg).",
        "attributes": [{"trait_type": k, "value": v} for k, v in traits],
    }


def data_uri(metadata: dict) -> str:
    raw = json.dumps(metadata, ensure_ascii=False, separators=(",", ":"), sort_keys=False).encode("utf-8")
    return "data:application/json;base64," + base64.b64encode(raw).decode("ascii")


def decode_data_uri(uri: str) -> dict:
    prefix = "data:application/json;base64,"
    if not uri.startswith(prefix):
        raise ValueError("không phải data URI JSON")
    return json.loads(base64.b64decode(uri[len(prefix):]).decode("utf-8"))


def token_uri(metadata: dict, chain_id: int, pinner: Optional[Pinner]) -> str:
    if pinner is not None:
        return pinner(metadata)
    if chain_id == LOCAL_CHAIN_ID:
        return data_uri(metadata)
    raise MetadataUnavailable("Chưa cấu hình IPFS (infra/ipfs của T4) nên chưa tạo được tokenURI trên mạng này")
