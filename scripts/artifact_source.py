"""Nguồn artifact contract dùng chung (G0, docs/KE_HOACH_CHOT_2026-11-14.md §C.4).

Mọi nơi cần ABI + bytecode (scripts/deploy.py, interact.py, dev_dapp.py, tests/) đọc qua đây,
chọn nguồn bằng biến môi trường:

    ARTIFACT_SOURCE=legacy   (mặc định)  build/<Tên>.json do scripts/compile.py sinh. Hành vi cũ, kiểm mtime.
    ARTIFACT_SOURCE=hardhat              build-hh/export/ do `npm run artifacts:export` sinh (Hardhat 3).

Thư mục có thể đổi (dùng cho test và kiểm tra âm):
    LEGACY_BUILD_DIR     mặc định <repo>/build
    HARDHAT_EXPORT_DIR   mặc định <repo>/build-hh/export

Nguyên tắc: khi chọn `hardhat` thì CHỈ đọc export Hardhat. Thiếu, hỏng, sai định dạng hoặc cũ hơn nguồn
Solidity thì ném ArtifactError; tuyệt đối không quay sang build/.
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
from typing import Optional

ROOT = Path(__file__).resolve().parent.parent
CONTRACTS_DIR = ROOT / "contracts"
DEFAULT_LEGACY_DIR = ROOT / "build"
DEFAULT_HARDHAT_DIR = ROOT / "build-hh" / "export"

SOURCES = ("legacy", "hardhat")
EXPORT_FORMAT = "depegguard-artifact-1"
BUILD_FORMAT = "depegguard-build-1"
PROJECT_PREFIX = "project/"


class ArtifactError(Exception):
    """Artifact thiếu, hỏng, cũ hoặc cấu hình nguồn sai."""


def source() -> str:
    """Nguồn đang chọn. Giá trị lạ thì báo lỗi thay vì đoán."""
    value = (os.getenv("ARTIFACT_SOURCE") or "legacy").strip().lower()
    if value not in SOURCES:
        raise ArtifactError(f"ARTIFACT_SOURCE={value!r} không hợp lệ; chọn một trong {', '.join(SOURCES)}")
    return value


def legacy_dir() -> Path:
    return Path(os.getenv("LEGACY_BUILD_DIR") or DEFAULT_LEGACY_DIR)


def hardhat_dir() -> Path:
    return Path(os.getenv("HARDHAT_EXPORT_DIR") or DEFAULT_HARDHAT_DIR)


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _read_json(path: Path, what: str):
    if not path.exists():
        raise ArtifactError(f"Thiếu {what}: {_rel(path)}")
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as e:
        raise ArtifactError(f"{what} hỏng ({_rel(path)}): {e}") from e


def _rel(path: Path) -> str:
    try:
        return path.resolve().relative_to(ROOT).as_posix()
    except ValueError:
        return str(path)


def _check_bytecode(code, where: str) -> str:
    if not isinstance(code, str) or not code.startswith("0x") or len(code) <= 2:
        raise ArtifactError(f"{where} không có bytecode")
    try:
        bytes.fromhex(code[2:])
    except ValueError as e:
        raise ArtifactError(f"{where}: bytecode không phải hex hợp lệ") from e
    return code


# --- legacy: build/<Tên>.json của scripts/compile.py (giữ nguyên hành vi cũ) -------------------------------

def load_legacy(name: str, build_dir: Optional[Path] = None) -> dict:
    """Đọc build/<name>.json. Kiểm như cũ: tồn tại, không cũ hơn .sol (mtime), có bytecode."""
    d = Path(build_dir) if build_dir is not None else legacy_dir()
    path = d / f"{name}.json"
    if not path.exists():
        raise ArtifactError(f"Thiếu build/{name}.json. Chạy trước: python scripts/compile.py")
    sol = CONTRACTS_DIR / f"{name}.sol"
    if sol.exists() and sol.stat().st_mtime > path.stat().st_mtime + 1:
        # Đừng dùng bytecode cũ. Sau git switch/pull mtime cũng đổi: compile lại là xong.
        raise ArtifactError(f"contracts/{name}.sol mới hơn build/{name}.json. Chạy lại: python scripts/compile.py")
    art = _read_json(path, f"build/{name}.json")
    if not isinstance(art, dict) or not isinstance(art.get("abi"), list):
        raise ArtifactError(f"build/{name}.json sai định dạng (cần {{abi, bytecode}})")
    if not art.get("bytecode") or art["bytecode"] in ("0x", ""):
        raise ArtifactError(f"build/{name}.json không có bytecode. Chạy lại: python scripts/compile.py")
    return {"abi": art["abi"], "bytecode": art["bytecode"], "source": "legacy", "path": _rel(path)}


# --- hardhat: build-hh/export/ ------------------------------------------------------------------------------

def load_build_info(export_dir: Optional[Path] = None) -> dict:
    """Đọc build.json của export Hardhat và kiểm định dạng."""
    d = Path(export_dir) if export_dir is not None else hardhat_dir()
    meta = _read_json(d / "build.json", "build.json của export Hardhat (chạy: npm run artifacts:build)")
    if not isinstance(meta, dict) or meta.get("_format") != BUILD_FORMAT:
        raise ArtifactError(f"build.json của export Hardhat sai định dạng (cần _format={BUILD_FORMAT})")
    for key in ("compiler", "sources", "contracts"):
        if key not in meta:
            raise ArtifactError(f"build.json của export Hardhat thiếu trường {key!r}")
    return meta


def check_sources_fresh(meta: dict) -> None:
    """Mọi nguồn trong dự án (project/...) đã biên dịch phải trùng byte với tệp hiện có trên đĩa.

    So nội dung (sha256) thay vì mtime: git clone/checkout đổi mtime nhưng không đổi nội dung."""
    for source_name, info in meta["sources"].items():
        if not source_name.startswith(PROJECT_PREFIX):
            continue
        path = ROOT / source_name[len(PROJECT_PREFIX):]
        if not path.exists():
            raise ArtifactError(f"Export Hardhat được build từ {source_name} nhưng tệp không còn trên đĩa")
        if sha256_file(path) != info.get("sha256"):
            raise ArtifactError(f"{path.relative_to(ROOT).as_posix()} đã đổi so với lúc build Hardhat. "
                                "Chạy lại: npm run artifacts:build")
    # Nguồn .sol mới trong contracts/ mà chưa được build cũng là artifact cũ.
    built = {n[len(PROJECT_PREFIX):] for n in meta["sources"] if n.startswith(PROJECT_PREFIX)}
    for sol in CONTRACTS_DIR.glob("*.sol"):
        rel = sol.relative_to(ROOT).as_posix()
        if rel not in built:
            raise ArtifactError(f"{rel} chưa có trong export Hardhat. Chạy lại: npm run artifacts:build")


def load_hardhat(name: str, export_dir: Optional[Path] = None) -> dict:
    d = Path(export_dir) if export_dir is not None else hardhat_dir()
    meta = load_build_info(d)
    check_sources_fresh(meta)
    if name not in meta["contracts"]:
        raise ArtifactError(f"Export Hardhat không có contract {name}")
    art = _read_json(d / f"{name}.artifact.json", f"artifact Hardhat của {name}")
    if not isinstance(art, dict) or art.get("_format") != EXPORT_FORMAT:
        raise ArtifactError(f"artifact Hardhat của {name} sai định dạng (cần _format={EXPORT_FORMAT})")
    if art.get("contractName") != name or not isinstance(art.get("abi"), list):
        raise ArtifactError(f"artifact Hardhat của {name} thiếu contractName/abi")
    _check_bytecode(art.get("bytecode"), f"artifact Hardhat của {name}")
    if art.get("buildInfoId") != meta["contracts"][name].get("buildInfoId"):
        raise ArtifactError(f"artifact Hardhat của {name} không khớp build.json (buildInfoId)")
    return {"abi": art["abi"], "bytecode": art["bytecode"], "source": "hardhat", "path": _rel(d / f"{name}.artifact.json"),
            "buildInfoId": art["buildInfoId"]}


# --- điểm vào chung ------------------------------------------------------------------------------------------

def load(name: str, *, legacy_build_dir: Optional[Path] = None) -> dict:
    """{"abi", "bytecode", "source", "path", ...} theo ARTIFACT_SOURCE.

    legacy_build_dir: chỉ có tác dụng ở nguồn legacy (giữ tương thích deploy.BUILD_DIR)."""
    if source() == "hardhat":
        return load_hardhat(name)
    return load_legacy(name, legacy_build_dir)


def require(names, *, legacy_build_dir: Optional[Path] = None) -> None:
    """Kiểm trước mọi artifact cần dùng có đủ và hợp lệ (dùng cho fixture kiểm điều kiện của test)."""
    for name in names:
        load(name, legacy_build_dir=legacy_build_dir)
