"""Nạp ABI (deployments/abi/, đã đóng băng) và địa chỉ contract theo chain.

Địa chỉ: biến môi trường DG_REGISTRY_ADDRESS / DG_CERTIFICATE_ADDRESS nếu có; không thì đọc nhật ký Ignition
ignition/deployments/chain-<id>/deployed_addresses.json (npm run deploy:local tạo ra cho chain 31337).
"""
from __future__ import annotations

import hashlib
import json
from functools import lru_cache
from pathlib import Path
from typing import Optional

REGISTRY = "DepegRegistry"
CERTIFICATE = "DepegEventCertificate"
IGNITION_KEYS = {REGISTRY: "DepegRegistryV2#DepegRegistry", CERTIFICATE: "DepegGuard#DepegEventCertificate"}


def abi_path(repo_root: Path, name: str) -> Path:
    return Path(repo_root) / "deployments" / "abi" / f"{name}.json"


@lru_cache
def load_abi(repo_root: Path, name: str) -> list:
    data = json.loads(abi_path(repo_root, name).read_text(encoding="utf-8"))
    return data if isinstance(data, list) else data["abi"]


@lru_cache
def abi_sha256(repo_root: Path, name: str) -> str:
    """Frontend so giá trị này với ABI nó đang dùng để phát hiện lệch artifact."""
    return hashlib.sha256(abi_path(repo_root, name).read_bytes()).hexdigest()


def ignition_addresses(repo_root: Path, chain_id: int) -> dict[str, str]:
    p = Path(repo_root) / "ignition" / "deployments" / f"chain-{chain_id}" / "deployed_addresses.json"
    if not p.exists():
        return {}
    raw = json.loads(p.read_text(encoding="utf-8"))
    return {name: raw[key] for name, key in IGNITION_KEYS.items() if key in raw}


def resolve_addresses(repo_root: Path, chain_id: int, registry: Optional[str],
                      certificate: Optional[str]) -> dict[str, Optional[str]]:
    found = ignition_addresses(repo_root, chain_id)
    return {REGISTRY: registry or found.get(REGISTRY), CERTIFICATE: certificate or found.get(CERTIFICATE)}
