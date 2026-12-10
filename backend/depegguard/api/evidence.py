"""/api/evidence: gói bằng chứng mã hoá (T4, §F.3, §F.6).

  POST /api/evidence/bundles                       PUBLISHER: mã hoá + ghim IPFS, trả CID manifest (dùng cho publish)
  GET  /api/alerts/{id}/evidence                   công khai: manifest (đã đối chiếu cảnh báo on-chain, EV3)
  GET  /api/alerts/{id}/evidence/files/{name}      VERIFIER: tải .enc, kiểm hash, giải mã, trả bản rõ (EV4, EV5)

Địa chỉ ví luôn lấy từ phiên. Bản rõ không bao giờ vào DB, log hay cache (Cache-Control: no-store).
"""
from __future__ import annotations

import json
import re
from typing import Any, Optional

from fastapi import APIRouter, Depends, HTTPException, Path, Request, Response
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from depegguard.api.deps import get_chain, get_db, get_settings, require_csrf, require_json, require_role
from depegguard.config import Settings, secret_value
from depegguard.infra.chain import Chain, ContractRevert
from depegguard.infra.ipfs import IpfsClient, IpfsError, check_cid
from depegguard.infra.vault import Vault
from depegguard.services import alerts as alerts_service
from depegguard.services import evidence as ev
from depegguard.services import evidence_bundles as bundles
from depegguard.store.models import AuditLog, AuthSession

router = APIRouter(tags=["evidence"])

ERRORS = {401: {"description": "Chưa đăng nhập"}, 403: {"description": "Thiếu role / CSRF / Origin"},
          404: {"description": "Không có cảnh báo hoặc tệp"}, 409: {"description": "Manifest không khớp on-chain"},
          422: {"description": "Hash hoặc tag GCM không khớp, hoặc thiếu tệp nguồn"},
          502: {"description": "Gateway IPFS lỗi"}, 503: {"description": "RPC, IPFS hoặc vault chưa sẵn sàng"}}


def ipfs_of(app, settings: Settings) -> IpfsClient:
    """Một IpfsClient cho cả app (gói bằng chứng, kiểm manifest khi publish, ghim metadata NFT). Tạo lười."""
    state = app.state
    if getattr(state, "ipfs", None) is None:
        state.ipfs = IpfsClient.from_settings(settings)   # IpfsError -> 503 (main.py)
    return state.ipfs


def get_ipfs(request: Request, settings: Settings = Depends(get_settings)) -> IpfsClient:
    return ipfs_of(request.app, settings)


def get_vault(request: Request, settings: Settings = Depends(get_settings)) -> Vault:
    state = request.app.state
    if getattr(state, "vault", None) is None:
        state.vault = Vault(settings.vault_dir, secret_value(settings.vault_key_passphrase) or "")  # VaultError -> 503
    return state.vault


def _audit(db: Session, sess: Optional[AuthSession], action: str, resource: str, result: str,
           detail: Optional[str] = None) -> None:
    db.add(AuditLog(address=sess.address if sess else None, action=action, resource=resource,
                    result=result, detail=detail))
    db.commit()


def _read_alert(chain: Chain, alert_id: int) -> dict:
    try:
        return alerts_service.read_alert(chain, alert_id)
    except ContractRevert as e:
        raise HTTPException(404, "Không có cảnh báo này") from e


def _load_manifest(alert: dict, chain: Chain, ipfs: IpfsClient) -> dict:
    cid = alert["evidenceCid"]
    try:
        check_cid(cid, chain.chain_id)                   # CID on-chain phải hợp lệ trước khi dùng
    except IpfsError as e:                               # vd cảnh báo công bố bằng CID thử trên chain local
        raise ev.EvidenceError("CID bằng chứng trên chuỗi không phải CID IPFS hợp lệ, không có gói để xem", 422) from e
    try:
        manifest = json.loads(ipfs.fetch(cid))
    except IpfsError:
        raise ev.EvidenceError("Gateway IPFS lỗi", 502)
    except ValueError as e:
        raise ev.EvidenceError("Manifest không phải JSON", 422) from e
    prov = alerts_service.read_provenance(chain)
    if prov is None:                                     # không có gì on-chain để đối chiếu: không xác nhận (fail-closed)
        raise ev.EvidenceError("Registry chưa neo provenance (setProvenance) nên không đối chiếu được manifest (EV3)", 409)
    ev.check_manifest_matches_alert(manifest, alert, prov)   # EV3: trường cảnh báo + provenance on-chain, lệch -> 409
    return manifest


# ---------------------------------------------------------------------------

class BundleIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    localId: int = Field(ge=0, description="Dòng trong sample_data/alerts.json")


class BundleOut(BaseModel):
    bundleId: int
    localId: int
    chainId: int
    status: str
    manifestCid: str = Field(description="Đưa vào evidenceCid khi tạo operation publish")
    files: list[dict[str, Any]]
    keyIds: list[str]


@router.post("/evidence/bundles", response_model=BundleOut, responses=ERRORS,
             dependencies=[Depends(require_json), Depends(require_csrf), Depends(require_role("PUBLISHER_ROLE"))],
             summary="Mã hoá và ghim gói bằng chứng cho một dòng mẫu (chạy lại thì CID không đổi)")
def post_bundle(body: BundleIn, sess: AuthSession = Depends(require_csrf), db: Session = Depends(get_db),
                chain: Chain = Depends(get_chain), settings: Settings = Depends(get_settings),
                vault: Vault = Depends(get_vault), ipfs: IpfsClient = Depends(get_ipfs)) -> BundleOut:
    res = f"local:{body.localId}"
    try:
        b = bundles.get_or_build(db, settings, chain, vault, ipfs, body.localId)
    except (ev.EvidenceError, IpfsError) as e:
        _audit(db, sess, "evidence.bundle", res, "error", str(e)[:200])
        raise
    _audit(db, sess, "evidence.bundle", res, "ok", b.manifest_cid)
    return BundleOut(bundleId=b.id, localId=b.local_id, chainId=b.chain_id, status=b.status,
                     manifestCid=b.manifest_cid, files=b.files or [], keyIds=b.key_ids or [])


@router.get("/alerts/{alert_id}/evidence", responses=ERRORS,
            summary="Manifest công khai của cảnh báo (không có bản rõ; wrappedKeys công khai theo thiết kế)")
def get_manifest(alert_id: int = Path(ge=1), chain: Chain = Depends(get_chain),
                 ipfs: IpfsClient = Depends(get_ipfs)) -> dict:
    alert = _read_alert(chain, alert_id)
    return {"alertId": alert_id, "evidenceCid": alert["evidenceCid"],
            "manifest": _load_manifest(alert, chain, ipfs)}


_SAFE_NAME = re.compile(r"[^A-Za-z0-9._-]")


@router.get("/alerts/{alert_id}/evidence/files/{name}", responses=ERRORS,
            summary="Tệp bằng chứng đã giải mã. Chỉ VERIFIER; không cache; ghi audit_log")
def get_file(alert_id: int = Path(ge=1), name: str = Path(min_length=1, max_length=200),
             sess: AuthSession = Depends(require_role("VERIFIER_ROLE")), db: Session = Depends(get_db),
             chain: Chain = Depends(get_chain), vault: Vault = Depends(get_vault),
             ipfs: IpfsClient = Depends(get_ipfs)) -> Response:
    res = f"alert:{alert_id}/{name}"
    try:
        alert = _read_alert(chain, alert_id)
        manifest = _load_manifest(alert, chain, ipfs)
        entry = next((f for f in manifest.get("files", []) if f.get("name") == name), None)
        if entry is None:
            raise ev.EvidenceError("Không có tệp này trong gói", 404)
        plain = ev.verify_and_decrypt(manifest, name, ev.fetch_enc(manifest, name, ipfs), vault)
    except ev.EvidenceError as e:
        _audit(db, sess, "evidence.read", res, "mismatch" if e.status in (409, 422) else "error", str(e)[:200])
        raise
    _audit(db, sess, "evidence.read", res, "ok")
    return Response(content=plain, media_type=entry.get("mime") or "application/octet-stream", headers={
        "Cache-Control": "no-store", "Pragma": "no-cache", "X-Content-Type-Options": "nosniff",
        "Cross-Origin-Resource-Policy": "same-origin",
        "Content-Disposition": f'inline; filename="{_SAFE_NAME.sub("_", name)}"'})
