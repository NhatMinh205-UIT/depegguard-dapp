"""Chuẩn bị gói bằng chứng cho MỘT cảnh báo (T3), theo §0.2 của KE_HOACH_CHOT.

    build_bundle(row)  -> mã hoá tệp nhạy cảm, viết manifest.json (công khai) vào
                          build/bundles/<eventDir>/<localId>/   (build/ nằm ngoài Git)
    pin_bundle(bundle) -> ghim .enc + manifest lên IPFS qua app/ipfs.py (T4), trả evidenceCid

Tệp nhạy cảm (mã hoá): audit_report.pdf, ảnh SHAP, shap_top10.json — tệp nào có thì mã hoá
tệp đó. manifest.json KHÔNG mã hoá để người ngoài kiểm được hash.

Cấu trúc manifest (thoả thuận với T2/T4 — chỉnh ở đây nếu nhóm chốt khác):
{
  "schemaVersion": 1, "coin", "predTs", "predTsUtc", "horizonH", "dir",
  "scoreE9", "thetaE9", "devSignedBps",
  "provenance": {"codeTreeSha256", "xySha256", "freezeTag"},
  "encryption": "AES-256-GCM + RSA-OAEP-SHA256", "encFormat": "...",
  "files": [{"name", "encName", "sha256Plain", "sha256Enc", "size", "cid"}],
  "wrappedKeys": {"verifier": "<base64>"}
}
evidenceCid = CID của manifest.json (manifest trỏ tới CID từng tệp .enc).
"""
from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from app import alert_store, crypto

ROOT = Path(__file__).resolve().parents[1]
BUNDLE_ROOT = ROOT / "build" / "bundles"
SENSITIVE_NAMES = ("audit_report.pdf", "shap_top10.json")


class EvidenceNotReady(Exception):
    """Thiếu điều kiện để ghim (vd T4 chưa cài ipfs.py)."""


def verifier_public_key_path() -> Path:
    p = Path(os.getenv("VERIFIER_RSA_PUBLIC_KEY", "keys/verifier_public.pem"))
    return p if p.is_absolute() else ROOT / p


def sensitive_files(row: dict) -> list[Path]:
    """Tệp nhạy cảm của một dòng cảnh báo có trên đĩa."""
    event_dir = ROOT / "sample_data" / row["eventDir"]
    files = [event_dir / n for n in SENSITIVE_NAMES]
    if row.get("shapFigure"):
        files.insert(1, ROOT / row["shapFigure"])
    return [f for f in files if f.exists()]


def build_bundle(row: dict, recipients: Optional[dict] = None, out_root: Optional[Path] = None) -> dict:
    """Mã hoá + viết manifest cho một dòng alerts.json. Trả {"dir", "manifest", "manifestPath", "encPaths", "missing"}."""
    if recipients is None:
        pub = verifier_public_key_path()
        if not pub.exists():
            raise EvidenceNotReady(f"Chưa có {pub.name}. Chạy: python scripts/gen_keys.py")
        recipients = {"verifier": pub}

    out_dir = Path(out_root or BUNDLE_ROOT) / row["eventDir"] / str(row["localId"])
    files = sensitive_files(row)
    enc = crypto.encrypt_alert_bundle(files, recipients, out_dir)
    src = alert_store.load_sample()["source"]

    manifest = {
        "schemaVersion": 1,
        "coin": row["coin"],
        "predTs": row["predTs"],
        "predTsUtc": datetime.fromtimestamp(row["predTs"], tz=timezone.utc).isoformat(),
        "horizonH": row["horizonH"],
        "dir": row["dir"],
        "scoreE9": row["scoreE9"],
        "thetaE9": row["thetaE9"],
        "devSignedBps": row["devSignedBps"],
        "provenance": {
            "codeTreeSha256": src["codeTreeSha256"],
            "xySha256": src["xySha256"],
            "freezeTag": src["freezeTag"],
        },
        **crypto.public_manifest_part(enc),
    }
    for f in manifest["files"]:
        f["cid"] = None
    manifest_path = out_dir / "manifest.json"
    out_dir.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")

    expected = set(SENSITIVE_NAMES) | ({Path(row["shapFigure"]).name} if row.get("shapFigure") else set())
    return {
        "dir": out_dir,
        "manifest": manifest,
        "manifestPath": manifest_path,
        "encPaths": [Path(e["path"]) for e in enc["files"]],
        "missing": sorted(expected - {f.name for f in files}),
    }


def pin_bundle(bundle: dict) -> str:
    """Ghim từng tệp .enc rồi ghim manifest (đã điền CID). Trả evidenceCid = CID manifest."""
    from app import ipfs  # T4

    manifest = bundle["manifest"]
    try:
        for entry, path in zip(manifest["files"], bundle["encPaths"]):
            entry["cid"] = ipfs.pin_file(str(path))
        cid = ipfs.pin_json(manifest)
    except NotImplementedError as e:
        raise EvidenceNotReady("app/ipfs.py (T4) chưa cài đặt — nhập evidenceCid thủ công") from e
    Path(bundle["manifestPath"]).write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    return cid
