"""IPFS (KHUNG - chưa cài đặt).

Rubric mục 3: >=3 loại dữ liệu (vd PDF, ảnh, JSON), >=2 thao tác (upload + retrieve).
Dịch vụ dự kiến: Pinata (đề xuất, chưa chốt).
"""


"""IPFS qua Pinata. Chua co JWT thi tu chay che do chay kho (dry_run)."""
import hashlib
import json
import os
from pathlib import Path

import requests

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

PINATA_API = "https://api.pinata.cloud"
DEFAULT_GATEWAY = "https://gateway.pinata.cloud/ipfs/"
DRY_DIR = Path("build/ipfs_dry")
DRY_PREFIX = "dryrun-"
TIMEOUT = 30


def _jwt():
    jwt = os.getenv("PINATA_JWT", "").strip()
    if not jwt or jwt == "YOUR_PINATA_JWT":
        return None
    return jwt


def is_dry_run(dry_run=None) -> bool:
    """True neu duoc ep dry_run, hoac chua co JWT that."""
    return dry_run if dry_run is not None else _jwt() is None


def _dry_pin(data: bytes) -> str:
    cid = DRY_PREFIX + hashlib.sha256(data).hexdigest()
    DRY_DIR.mkdir(parents=True, exist_ok=True)
    (DRY_DIR / cid).write_bytes(data)
    return cid


def pin_file(path: str, dry_run=None) -> str:
    """Ghim file nhi phan (PDF/PNG/.enc), tra CID."""
    p = Path(path)
    if is_dry_run(dry_run):
        return _dry_pin(p.read_bytes())
    with p.open("rb") as f:
        r = requests.post(
            f"{PINATA_API}/pinning/pinFileToIPFS",
            headers={"Authorization": f"Bearer {_jwt()}"},
            files={"file": (p.name, f)},
            timeout=TIMEOUT,
        )
    r.raise_for_status()
    return r.json()["IpfsHash"]


def pin_json(obj: dict, dry_run=None) -> str:
    """Ghim metadata JSON (manifest.json...), tra CID."""
    if is_dry_run(dry_run):
        data = json.dumps(obj, sort_keys=True, ensure_ascii=False).encode("utf-8")
        return _dry_pin(data)
    r = requests.post(
        f"{PINATA_API}/pinning/pinJSONToIPFS",
        headers={"Authorization": f"Bearer {_jwt()}"},
        json={"pinataContent": obj},
        timeout=TIMEOUT,
    )
    r.raise_for_status()
    return r.json()["IpfsHash"]


def fetch(cid: str) -> bytes:
    """Lay noi dung theo CID. CID gia (dryrun-...) doc tu dia, CID that qua gateway."""
    if cid.startswith(DRY_PREFIX):
        return (DRY_DIR / cid).read_bytes()
    gateway = os.getenv("PINATA_GATEWAY", DEFAULT_GATEWAY)
    if not gateway.endswith("/"):
        gateway += "/"
    r = requests.get(gateway + cid, timeout=TIMEOUT)
    r.raise_for_status()
    return r.content