"""Gói bằng chứng (T4): mã hoá, ghim IPFS, manifest v2, kiểm EV3/EV4, giải mã (§F.3, §F.6, §I.8).

Phần LÕI ở đây không đụng DB, HTTP hay chuỗi: nhận dữ liệu, trả dữ liệu, dễ test.
Lớp API (api/evidence.py) lo phiên, require_role, audit_log, bảng evidence_bundle.

GỌI verify_and_decrypt SAU KHI require_role(VERIFIER) đã qua (EV5).
"""
from __future__ import annotations

import json
import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Mapping, Optional

from depegguard.infra import crypto
from depegguard.infra.ipfs import IpfsClient, IpfsError
from depegguard.infra.vault import Vault, VaultError

SCHEMA_VERSION = 2
MIME = {".pdf": "application/pdf", ".png": "image/png", ".json": "application/json"}
# Trường manifest phải khớp cảnh báo on-chain (EV3)
EV3_FIELDS = ("coin", "predTs", "horizonH", "dir", "scoreE9", "thetaE9", "devSignedBps")


class EvidenceError(Exception):
    """Lỗi bằng chứng. `status` là mã HTTP gợi ý cho lớp API (§F.3 nhánh lỗi, §F.6)."""

    def __init__(self, message: str, status: int = 422):
        super().__init__(message)
        self.status = status


def _utc(pred_ts: int) -> str:
    ts = int(pred_ts)
    if ts > 10**11:  # mili-giây
        ts //= 1000
    return datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _event_dir(root: Path, row: Mapping) -> Path:
    """Thư mục sample_data/<sự kiện>. Dòng mẫu có khoá `event`; thư mục có thể là tên đủ (terra_2022_05)
    nên nhận khớp đúng tên hoặc đúng MỘT thư mục bắt đầu bằng `event` (không phân biệt hoa thường)."""
    event = str(row.get("eventDir") or row["event"])
    exact = root / event
    if exact.is_dir():
        return exact
    found = [d for d in root.iterdir()
             if d.is_dir() and d.name != "shap" and d.name.lower().startswith(event.lower())]
    if len(found) != 1:
        raise EvidenceError(f"Không xác định được thư mục sample_data cho sự kiện '{event}'", 422)
    return found[0]


def collect_sources(row: Mapping, repo_root: Path) -> list[Path]:
    """Tệp nhạy cảm của một cảnh báo (EV2): PDF bắt buộc, PNG khi `shapFigure` khác null.

    Thiếu PDF -> 422 (báo T2). Vị trí PNG: sample_data/shap/<shapFigure> hoặc sample_data/<shapFigure>.
    """
    root = Path(repo_root) / "sample_data"
    rel = row.get("auditReportPdf")  # alerts.json ghi sẵn đường dẫn PDF của từng dòng
    if rel:
        pdf = (Path(repo_root) / str(rel)).resolve()
        if not pdf.is_relative_to(root.resolve()):  # chặn đường dẫn thoát khỏi sample_data
            raise EvidenceError("auditReportPdf nằm ngoài sample_data", 422)
    else:
        rel = f"sample_data/{_event_dir(root, row).name}/audit_report.pdf"
        pdf = Path(repo_root) / rel
    if not pdf.is_file():
        raise EvidenceError(f"Thiếu {rel} (báo T2 làm PDF)", 422)
    files = [pdf]
    shap = row.get("shapFigure")
    if shap:
        name = Path(str(shap)).name  # chặn đường dẫn lạ
        png = next((p for p in (root / "shap" / name, root / name) if p.is_file()), None)
        if png is None:
            raise EvidenceError(f"Thiếu hình SHAP {name}", 422)
        files.append(png)
    return files


def build_bundle(row: Mapping, sources: list[Path], recipients: Mapping, work_dir: Path,
                 ipfs: IpfsClient, provenance: Mapping, data_source: Mapping) -> dict:
    """Mã hoá, ghim từng .enc, dựng và ghim manifest v2. Trả {manifest, manifestCid}.

    Chạy lại sau lỗi Pinata: nếu work_dir còn bản nháp khớp hash thì DÙNG LẠI .enc đã có
    (CID ổn định, không mã hoá lại với nonce mới).
    """
    if not sources:
        raise EvidenceError("Gói bằng chứng không có tệp nào", 422)
    work_dir = Path(work_dir)
    draft_path = work_dir / "draft.json"
    draft = _load_draft(draft_path, work_dir, sources, set(recipients))
    if draft is None:
        if work_dir.exists():
            shutil.rmtree(work_dir)
        enc = crypto.public_manifest_part(
            crypto.encrypt_alert_bundle(sources, dict(recipients), work_dir))
        draft = {"encryption": enc["encryption"], "files": enc["files"], "wrappedKeys": enc["wrappedKeys"]}
        draft_path.write_text(json.dumps(draft), encoding="utf-8")

    files = []
    for entry in draft["files"]:
        e = dict(entry)
        e["mime"] = MIME.get(Path(e["name"]).suffix.lower(), "application/octet-stream")
        e["cid"] = ipfs.pin_file(work_dir / e["encName"])
        files.append(e)

    manifest = {
        "schemaVersion": SCHEMA_VERSION,
        "localId": row["localId"], "event": row["event"], "eventDir": sources[0].parent.name,
        "coin": row["coin"], "predTs": row["predTs"], "predTsUtc": _utc(row["predTs"]),
        "horizonH": row["horizonH"], "dir": str(row["dir"]).capitalize(),
        "scoreE9": row["scoreE9"], "thetaE9": row["thetaE9"], "devSignedBps": row["devSignedBps"],
        "provenance": dict(provenance), "dataSource": dict(data_source),
        "encryption": draft["encryption"],
        "files": files,
        "wrappedKeys": draft["wrappedKeys"],
    }
    return {"manifest": manifest, "manifestCid": ipfs.pin_json(manifest)}


def _load_draft(draft_path: Path, work_dir: Path, sources: list[Path], key_ids: set) -> Optional[dict]:
    """Bản nháp dùng lại được khi: nguồn KHÔNG đổi nội dung (sha256Plain khớp), cùng người nhận,
    .enc còn nguyên (sha256Enc khớp). Nguồn đổi -> mã hoá lại, nếu không CID sẽ ứng với bản cũ."""
    try:
        draft = json.loads(draft_path.read_text(encoding="utf-8"))
        plain = {Path(p).name: crypto.sha256_hex(Path(p).read_bytes()) for p in sources}
        if {e["name"]: e["sha256Plain"] for e in draft["files"]} != plain or set(draft["wrappedKeys"]) != key_ids:
            return None
        for e in draft["files"]:
            if crypto.sha256_hex((work_dir / e["encName"]).read_bytes()) != e["sha256Enc"]:
                return None
        return draft
    except (OSError, ValueError, KeyError, TypeError):
        return None


def check_manifest_matches_alert(manifest: Mapping, alert: Mapping, provenance: Optional[Mapping] = None) -> None:
    """EV3: manifest phải khớp cảnh báo on-chain (và provenance on-chain nếu truyền vào).

    alert: dict có các khoá trong EV3_FIELDS (lấy từ getAlert). provenance: {codeTreeSha256, xySha256}.
    Lệch -> 409."""
    for k in EV3_FIELDS:
        if manifest.get(k) != alert.get(k):
            raise EvidenceError(f"Manifest không khớp cảnh báo on-chain ở trường {k}", 409)
    if provenance is not None:
        mp = manifest.get("provenance", {})
        for k in ("codeTreeSha256", "xySha256"):
            if str(mp.get(k, "")).lower().removeprefix("0x") != str(provenance.get(k, "")).lower().removeprefix("0x"):
                raise EvidenceError(f"Manifest không khớp provenance on-chain ở {k}", 409)


def verify_and_decrypt(manifest: Mapping, name: str, enc_blob: bytes, vault: Vault) -> bytes:
    """EV4: kiểm sha256Enc -> mở khoá AES bằng vault -> giải mã GCM (kiểm tag) -> kiểm sha256Plain.

    Không có tệp trong manifest: 404. Hash/tag sai: 422. Không có keyId khả dụng: 500 (cảnh báo vận hành)."""
    entry = next((f for f in manifest.get("files", []) if f.get("name") == name), None)
    if entry is None:
        raise EvidenceError("Không có tệp này trong gói", 404)
    if crypto.sha256_hex(enc_blob) != entry["sha256Enc"]:
        raise EvidenceError("sha256Enc không khớp: tệp .enc đã bị sửa", 422)
    try:
        plain = vault.decrypt_file(enc_blob, manifest["wrappedKeys"])
    except crypto.DecryptionError as e:
        raise EvidenceError("Giải mã thất bại (tag GCM sai)", 422) from e
    except VaultError as e:  # không có keyId khả dụng; lỗi khác (lỗi lập trình) để lộ nguyên nhân, không che thành 500 này
        raise EvidenceError("Vault không có khoá cho gói này", 500) from e
    if crypto.sha256_hex(plain) != entry["sha256Plain"]:
        raise EvidenceError("sha256Plain không khớp sau giải mã", 422)
    return plain


def fetch_enc(manifest: Mapping, name: str, ipfs: IpfsClient) -> bytes:
    """Tải .enc theo CID trong manifest (gateway lỗi -> 502)."""
    entry = next((f for f in manifest.get("files", []) if f.get("name") == name), None)
    if entry is None:
        raise EvidenceError("Không có tệp này trong gói", 404)
    try:
        return ipfs.fetch(entry["cid"])
    except IpfsError as e:
        raise EvidenceError("Gateway IPFS lỗi", 502) from e
