"""Đọc và xác thực NFT chứng nhận (§I.9 `GET /api/certificates/{tokenId}`). Chỉ đọc chuỗi, không ghi gì.

Xác thực một chứng nhận = đối chiếu 3 nguồn: Certificate (verifyCertificate, ownerOf, tokenURI),
Registry (getAlert phải ConfirmedDepeg, certificateOf trỏ ngược đúng token), metadata (các trait khớp chuỗi).
"""
from __future__ import annotations

from typing import Optional

from depegguard.infra.chain import Chain, ContractRevert
from depegguard.services.alerts import list_alerts, read_alert, utc_iso
from depegguard.services.certificates import decode_data_uri

IPFS_GATEWAY = "https://gateway.pinata.cloud/ipfs/"


class NotFound(Exception):
    pass


def _metadata(uri: str) -> tuple[Optional[dict], Optional[str]]:
    """(metadata đọc được nếu là data URI, link xem qua gateway nếu là ipfs://)."""
    if uri.startswith("data:"):
        try:
            return decode_data_uri(uri), None
        except ValueError:
            return None, None
    if uri.startswith("ipfs://"):
        return None, IPFS_GATEWAY + uri.removeprefix("ipfs://")
    return None, uri if uri.startswith("https://") else None


def read_certificate(chain: Chain, token_id: int, alert: Optional[dict] = None) -> dict:
    cert = chain.certificate
    if cert is None:
        raise NotFound("Chưa cấu hình contract Certificate")
    try:
        alert_id, issuer, issued_at = chain.call(cert.functions.verifyCertificate, token_id)
    except ContractRevert as e:
        raise NotFound(f"Không có NFT #{token_id}") from e
    owner = chain.call(cert.functions.ownerOf, token_id)
    uri = chain.call(cert.functions.tokenURI, token_id)
    alert = alert or read_alert(chain, int(alert_id))
    metadata, gateway = _metadata(uri)

    checks = {
        "alertConfirmed": alert["outcome"] == "ConfirmedDepeg",                       # NC2
        "linkBack": chain.call(cert.functions.certificateOf, int(alert_id)) == token_id,  # NC5
    }
    if metadata is not None:
        traits = {t.get("trait_type"): t.get("value") for t in metadata.get("attributes", [])}
        checks["metadataMatches"] = (traits.get("alertId") == int(alert_id) and traits.get("coin") == alert["coin"]
                                     and traits.get("outcome") == alert["outcome"])
    return {
        "tokenId": token_id, "alertId": int(alert_id), "coin": alert["coin"], "horizonH": alert["horizonH"],
        "dir": alert["dir"], "realizedDevBps": alert["realizedDevBps"], "evidenceCid": alert["evidenceCid"],
        "publisher": alert["publisher"], "owner": owner, "issuer": issuer, "issuedAt": utc_iso(issued_at),
        "transferred": owner != alert["publisher"],
        "tokenURI": uri if not uri.startswith("data:") else "data:application/json;base64,…",
        "metadata": metadata, "metadataUrl": gateway,
        "checks": checks, "verified": all(checks.values()),
    }


def list_certificates(chain: Chain) -> list[dict]:
    if chain.certificate is None:
        return []
    out = [read_certificate(chain, a["certificateTokenId"], a) for a in list_alerts(chain) if a["certificateTokenId"]]
    return sorted(out, key=lambda c: c["tokenId"])
