"""IPFS qua Pinata (T4). Chạy khô (dry_run) khi chưa có JWT thật.

Khác bản app/ipfs.py: thêm kiểm CID (EV1), chặn CID giả ngoài chain dev, gateway dự phòng (§F.6).
Giữ nguyên chữ ký pin_file / pin_json / fetch / is_dry_run để test_ipfs cũ vẫn xanh.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
from pathlib import Path
from typing import Optional, Sequence

import requests

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:  # python-dotenv là tuỳ chọn
    pass

PINATA_API = "https://api.pinata.cloud"
DEFAULT_GATEWAY = "https://gateway.pinata.cloud/ipfs/"
FALLBACK_GATEWAYS = ("https://ipfs.io/ipfs/", "https://dweb.link/ipfs/")
DRY_DIR = Path("build/ipfs_dry")
DRY_PREFIX = "dryrun-"
DEV_CHAIN_IDS = (31337,)   # chỉ chain này được dùng CID giả
TIMEOUT = 30
MAX_CID_LENGTH = 100       # = MAX_CID_LENGTH của Registry (RB10)

_CIDV0 = re.compile(r"^Qm[1-9A-HJ-NP-Za-km-z]{44}$")
_CIDV1 = re.compile(r"^b[a-z2-7]{50,90}$")
_DRY = re.compile(r"^dryrun-[0-9a-f]{64}$")


class IpfsError(Exception):
    """Lỗi IPFS: CID sai, Pinata lỗi, gateway lỗi, CID giả ở chain thật."""


def is_real_cid(cid: str) -> bool:
    return isinstance(cid, str) and len(cid) <= MAX_CID_LENGTH and bool(_CIDV0.match(cid) or _CIDV1.match(cid))


def is_dry_cid(cid: str) -> bool:
    return isinstance(cid, str) and bool(_DRY.match(cid))


def check_cid(cid: str, chain_id: Optional[int] = None) -> str:
    """EV1: CID thật (v0/v1). CID giả `dryrun-` chỉ chấp nhận ở chain dev (31337)."""
    if is_real_cid(cid):
        return cid
    if is_dry_cid(cid):
        if chain_id is not None and chain_id not in DEV_CHAIN_IDS:
            raise IpfsError(f"CID giả không được dùng ở chain {chain_id}")
        return cid
    raise IpfsError("CID không hợp lệ")


def _env_jwt() -> Optional[str]:
    jwt = os.getenv("PINATA_JWT", "").strip()
    return None if not jwt or jwt == "YOUR_PINATA_JWT" else jwt


def _env_gateways() -> list[str]:
    primary = os.getenv("PINATA_GATEWAY", DEFAULT_GATEWAY)
    return [primary, *FALLBACK_GATEWAYS]


class IpfsClient:
    """Một cấu hình IPFS. `jwt=None` -> chạy khô. Không bao giờ log JWT."""

    def __init__(self, jwt: Optional[str] = None, gateways: Optional[Sequence[str]] = None,
                 dry_dir: Optional[Path] = None, dry_run: Optional[bool] = None,
                 chain_id: Optional[int] = None):
        jwt = (jwt or "").strip() or None
        if jwt == "YOUR_PINATA_JWT":
            jwt = None
        self._jwt = jwt
        self.gateways = list(gateways) if gateways else [DEFAULT_GATEWAY, *FALLBACK_GATEWAYS]
        self.dry_dir = Path(dry_dir) if dry_dir else DRY_DIR
        self.dry_run = dry_run if dry_run is not None else (jwt is None)
        self.chain_id = chain_id
        if not self.dry_run and not self._jwt:
            raise IpfsError("Thiếu JWT Pinata")
        if self.dry_run and chain_id is not None and chain_id not in DEV_CHAIN_IDS:
            raise IpfsError(f"Chain {chain_id} cần Pinata thật (đặt DG_PINATA_JWT); chạy khô chỉ cho chain dev")

    # -- ghim ----------------------------------------------------------------
    def _dry_pin(self, data: bytes) -> str:
        cid = DRY_PREFIX + hashlib.sha256(data).hexdigest()
        self.dry_dir.mkdir(parents=True, exist_ok=True)
        (self.dry_dir / cid).write_bytes(data)
        return cid

    def _headers(self) -> dict:
        return {"Authorization": f"Bearer {self._jwt}"}

    def pin_file(self, path) -> str:
        p = Path(path)
        if self.dry_run:
            return self._dry_pin(p.read_bytes())
        try:
            with p.open("rb") as f:
                r = requests.post(f"{PINATA_API}/pinning/pinFileToIPFS", headers=self._headers(),
                                  files={"file": (p.name, f)}, timeout=TIMEOUT)
            r.raise_for_status()
            return check_cid(r.json()["IpfsHash"])
        except (requests.RequestException, KeyError, ValueError) as e:
            raise IpfsError(f"Pinata lỗi khi ghim tệp ({type(e).__name__})") from e

    def pin_json(self, obj: dict) -> str:
        if self.dry_run:
            return self._dry_pin(json.dumps(obj, sort_keys=True, ensure_ascii=False).encode("utf-8"))
        try:
            r = requests.post(f"{PINATA_API}/pinning/pinJSONToIPFS", headers=self._headers(),
                              json={"pinataContent": obj}, timeout=TIMEOUT)
            r.raise_for_status()
            return check_cid(r.json()["IpfsHash"])
        except (requests.RequestException, KeyError, ValueError) as e:
            raise IpfsError(f"Pinata lỗi khi ghim JSON ({type(e).__name__})") from e

    # -- tải -----------------------------------------------------------------
    def fetch(self, cid: str) -> bytes:
        """Tải theo CID. CID được kiểm định dạng TRƯỚC khi ghép vào đường dẫn/URL."""
        check_cid(cid, self.chain_id)
        if is_dry_cid(cid):
            try:
                return (self.dry_dir / cid).read_bytes()
            except OSError as e:
                raise IpfsError("Không có CID giả này trên đĩa") from e
        last: Optional[Exception] = None
        for gw in self.gateways:
            url = gw if gw.endswith("/") else gw + "/"
            try:
                r = requests.get(url + cid, timeout=TIMEOUT)
                r.raise_for_status()
                return r.content
            except requests.RequestException as e:
                last = e  # thử gateway dự phòng
        raise IpfsError(f"Mọi gateway đều lỗi ({type(last).__name__})")

    @classmethod
    def from_settings(cls, settings) -> "IpfsClient":
        """settings: depegguard.config.Settings (cần pinata_jwt, pinata_gateway, fallback_gateways, chain_id)."""
        gws = [settings.pinata_gateway, *settings.fallback_gateways]
        return cls(jwt=settings.pinata_jwt, gateways=gws, chain_id=settings.chain_id,
                   dry_dir=settings.repo_root / "build" / "ipfs_dry")


# ---------------------------------------------------------------------------
# Hàm cấp module: giữ chữ ký cũ cho test_ipfs / test_rbac của T4
# ---------------------------------------------------------------------------

def _env_client(dry_run: Optional[bool]) -> IpfsClient:
    jwt = _env_jwt()
    return IpfsClient(jwt=jwt, gateways=_env_gateways(), dry_dir=DRY_DIR,
                      dry_run=dry_run if dry_run is not None else (jwt is None))


def is_dry_run(dry_run=None) -> bool:
    return dry_run if dry_run is not None else _env_jwt() is None


def pin_file(path: str, dry_run=None) -> str:
    return _env_client(dry_run).pin_file(path)


def pin_json(obj: dict, dry_run=None) -> str:
    return _env_client(dry_run).pin_json(obj)


def fetch(cid: str) -> bytes:
    return _env_client(None).fetch(cid)
