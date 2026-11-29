"""Khoá ABI đã đóng băng (G1-a, docs/KE_HOACH_CHOT_2026-11-14.md §H.2, §L.2).

Registry v2 đóng băng ABI ngày 29/11/2026. Test này thất bại nếu deployments/abi/DepegRegistry.json đổi bất kỳ mục
nào (thêm, bớt, đổi tên, đổi kiểu, đổi thứ tự khoá không tính). Đổi ABI sau mốc đóng băng làm gãy frontend/backend
của T3, T4, nên KHÔNG sửa hằng dưới đây cho test xanh: phải được T1 duyệt, ghi vào §H của bản kế hoạch và báo cả nhóm.
"""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

FROZEN = {
    # tên contract: (số mục ABI, sha256 của ABI chuẩn hoá: json sort_keys, không khoảng trắng)
    "DepegRegistry": (30, "50d2f29e17f3f19cda8169c6b26cc2c240acb305b64a4aea7a27333d79924d4e"),
}


def canonical_sha256(abi: list) -> str:
    return hashlib.sha256(json.dumps(abi, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def test_abi_registry_v2_khong_doi_sau_moc_dong_bang():
    for name, (count, digest) in FROZEN.items():
        abi = json.loads((ROOT / "deployments" / "abi" / f"{name}.json").read_text(encoding="utf-8"))
        assert len(abi) == count and canonical_sha256(abi) == digest, (
            f"ABI {name} đã đổi so với mốc đóng băng 29/11/2026 (đang có {len(abi)} mục, sha256 {canonical_sha256(abi)}). "
            "Đổi ABI phải được T1 duyệt, ghi vào §H của docs/KE_HOACH_CHOT_2026-11-14.md và báo cả nhóm; "
            "chỉ khi đó mới cập nhật FROZEN trong tệp này."
        )


def test_cach_chuan_hoa_khong_phu_thuoc_thu_tu_khoa():
    a = [{"type": "function", "name": "f", "inputs": []}]
    b = [{"inputs": [], "name": "f", "type": "function"}]
    assert canonical_sha256(a) == canonical_sha256(b)
    assert canonical_sha256(a) != canonical_sha256([{"type": "function", "name": "g", "inputs": []}])
