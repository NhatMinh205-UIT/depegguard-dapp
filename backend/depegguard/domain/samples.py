"""Đọc sample_data/alerts.json (dữ liệu ML đã đóng băng; chỉ đọc, không sửa)."""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path


@lru_cache
def load_samples(repo_root: Path) -> dict:
    return json.loads((Path(repo_root) / "sample_data" / "alerts.json").read_text(encoding="utf-8"))
