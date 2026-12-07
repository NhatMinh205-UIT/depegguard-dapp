"""Lớp nối DB cho gói bằng chứng (T4): bảng evidence_bundle, dựng-một-lần, dùng lại.

Gói đã PINNED/PUBLISHED thì trả lại ngay (CID ổn định, không mã hoá lại). PIN_FAILED/PINNING thì chạy lại:
build_bundle dùng lại .enc trong work_dir nên CID không đổi. Lỗi ghi vào cột `error` (không chứa khoá/JWT).
"""
from __future__ import annotations

from pathlib import Path
from typing import Optional

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from depegguard.config import Settings
from depegguard.domain.samples import load_samples
from depegguard.infra.chain import Chain
from depegguard.infra.ipfs import IpfsClient, IpfsError
from depegguard.infra.vault import Vault
from depegguard.services import evidence as ev
from depegguard.store.db import utcnow
from depegguard.store.models import EvidenceBundle

DEV_CHAIN_ID = 31337


def sample_row(settings: Settings, local_id: int) -> tuple[dict, dict]:
    """(dòng mẫu, toàn bộ alerts.json). Không có localId -> 404."""
    data = load_samples(settings.repo_root)
    row = next((r for r in data["alerts"] if r["localId"] == local_id), None)
    if row is None:
        raise ev.EvidenceError(f"Không có localId {local_id} trong alerts.json", 404)
    return row, data


def provenance_of(data: dict) -> dict:
    """Provenance của repo ML đã đóng băng, lấy từ alerts.json -> source (EV3 so với Registry.setProvenance)."""
    src = data.get("source")
    if not isinstance(src, dict):
        raise ev.EvidenceError("alerts.json thiếu mục `source` (provenance)", 422)
    prov = {k: src[k] for k in ("freezeTag", "codeTreeSha256", "xySha256") if k in src}
    if "codeTreeSha256" not in prov or "xySha256" not in prov:
        raise ev.EvidenceError("alerts.json thiếu codeTreeSha256/xySha256", 422)
    return prov


def data_source_of(data: dict) -> dict:
    out = {"file": "sample_data/alerts.json"}
    for k in ("schemaVersion", "generatedAt"):
        if k in data:
            out[k] = data[k]
    return out


def get_bundle(db: Session, chain_id: int, registry: str, local_id: int) -> Optional[EvidenceBundle]:
    return db.scalar(select(EvidenceBundle).where(
        EvidenceBundle.local_id == local_id, EvidenceBundle.chain_id == chain_id,
        EvidenceBundle.registry_address == registry))


def get_or_build(db: Session, settings: Settings, chain: Chain, vault: Vault, ipfs: IpfsClient,
                 local_id: int) -> EvidenceBundle:
    chain.require_registry()
    registry = chain.registry_address
    row, data = sample_row(settings, local_id)

    bundle = get_bundle(db, chain.chain_id, registry, local_id)
    if bundle is not None and bundle.status in ("PINNED", "PUBLISHED"):
        return bundle

    recovery = settings.recovery_pub_path
    if recovery is None and chain.chain_id != DEV_CHAIN_ID:
        # mất khoá vault mà không có recovery = mất bằng chứng (§D.5)
        raise ev.EvidenceError("Chưa cấu hình khoá recovery (DG_RECOVERY_PUB_PATH)", 503)

    if bundle is None:
        bundle = EvidenceBundle(local_id=local_id, chain_id=chain.chain_id, registry_address=registry,
                                  status="PINNING")
        db.add(bundle)
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            bundle = get_bundle(db, chain.chain_id, registry, local_id)
            if bundle is None:
                raise  # không phải request song song: lỗi thật (CHECK, NOT NULL, lệch migration), để lộ nguyên nhân
            if bundle.status in ("PINNED", "PUBLISHED"):  # request song song đã dựng xong
                return bundle
    bundle.status, bundle.error, bundle.updated_at = "PINNING", None, utcnow()
    db.commit()

    work_dir = Path(settings.repo_root) / "build" / "evidence" / str(chain.chain_id) / str(local_id)
    try:
        sources = ev.collect_sources(row, settings.repo_root)
        out = ev.build_bundle(row, sources, vault.recipients(recovery), work_dir, ipfs,
                              provenance_of(data), data_source_of(data))
    except (ev.EvidenceError, IpfsError) as e:
        bundle.status, bundle.error, bundle.updated_at = "PIN_FAILED", str(e)[:500], utcnow()
        db.commit()
        raise

    m = out["manifest"]
    bundle.status = "PINNED"
    bundle.manifest_cid = out["manifestCid"]
    bundle.files = [{k: f[k] for k in ("name", "mime", "cid", "sha256Plain", "sha256Enc", "size")} for f in m["files"]]
    bundle.key_ids = sorted(m["wrappedKeys"])
    bundle.error, bundle.updated_at = None, utcnow()
    db.commit()
    return bundle
