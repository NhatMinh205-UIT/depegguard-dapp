"""Khoá ABI đã đóng băng (docs/KE_HOACH_CHOT_2026-11-14.md §H.2, §L.2).

- Registry v2: đóng băng ngày 29/11/2026 (G1-a).
- Certificate v2: đóng băng ngày 29/11/2026 (CV2-5), theo K5 và D1–D4 đã chốt.

Test thất bại nếu deployments/abi/<Tên>.json đổi bất kỳ mục nào (thêm, bớt, đổi tên, đổi kiểu, đổi indexed; thứ tự
khoá trong mỗi mục không tính). Đổi ABI sau mốc đóng băng làm gãy frontend/backend của T3, T4, nên KHÔNG sửa hằng dưới
đây cho test xanh: phải được T1 duyệt, ghi vào §H của bản kế hoạch và báo cả nhóm.
"""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

FROZEN = {
    # tên contract: (số mục ABI, sha256 của ABI chuẩn hoá: json sort_keys, không khoảng trắng)
    "DepegRegistry": (30, "50d2f29e17f3f19cda8169c6b26cc2c240acb305b64a4aea7a27333d79924d4e"),
    "DepegEventCertificate": (47, "dea7c187aa32e61f0197424d0070d1c72e257a68c03ff459b8119fb55506c5d5"),
}


def canonical_sha256(abi: list) -> str:
    return hashlib.sha256(json.dumps(abi, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def _abi(name: str) -> list:
    return json.loads((ROOT / "deployments" / "abi" / f"{name}.json").read_text(encoding="utf-8"))


def test_abi_khong_doi_sau_moc_dong_bang():
    for name, (count, digest) in FROZEN.items():
        abi = _abi(name)
        assert len(abi) == count and canonical_sha256(abi) == digest, (
            f"ABI {name} đã đổi so với mốc đóng băng 29/11/2026 (đang có {len(abi)} mục, sha256 {canonical_sha256(abi)}). "
            "Đổi ABI phải được T1 duyệt, ghi vào §H của docs/KE_HOACH_CHOT_2026-11-14.md và báo cả nhóm; "
            "chỉ khi đó mới cập nhật FROZEN trong tệp này."
        )


def test_abi_certificate_dung_cac_diem_da_chot():
    """Diễn giải bằng chữ những gì sha256 ở trên khoá, để khi lệch biết ngay lệch điểm nào (K5, D1, D4, §H.2)."""
    abi = _abi("DepegEventCertificate")
    by_name = {}
    for item in abi:
        by_name.setdefault((item["type"], item.get("name", "")), []).append(item)
    sig = lambda item: [i["type"] for i in item["inputs"]]  # noqa: E731

    # K5: bỏ linkCertificate; constructor nhận địa chỉ Registry.
    assert ("function", "linkCertificate") not in by_name
    assert sig(by_name[("constructor", "")][0]) == ["address"]
    # Chữ ký giữ nguyên từ khung v1.
    mint = by_name[("function", "mintCertificate")][0]
    assert sig(mint) == ["address", "uint256", "string"] and [o["type"] for o in mint["outputs"]] == ["uint256"]
    verify = by_name[("function", "verifyCertificate")][0]
    assert sig(verify) == ["uint256"] and [o["type"] for o in verify["outputs"]] == ["uint256", "address", "uint64"]
    assert verify["stateMutability"] == "view"
    # View mới (§H.2).
    for name, inputs, outputs in (("certificateOf", ["uint256"], ["uint256"]), ("alertOf", ["uint256"], ["uint256"]),
                                  ("registry", [], ["address"])):
        f = by_name[("function", name)][0]
        assert sig(f) == inputs and [o["type"] for o in f["outputs"]] == outputs, name
    # D1: AccessControlEnumerable.
    assert ("function", "getRoleMember") in by_name and ("function", "getRoleMemberCount") in by_name
    # D4: CertificateIssued(tokenId, alertId, to indexed; issuer không indexed).
    ev = by_name[("event", "CertificateIssued")][0]
    assert [(i["name"], i["type"], i["indexed"]) for i in ev["inputs"]] == [
        ("tokenId", "uint256", True), ("alertId", "uint256", True), ("to", "address", True), ("issuer", "address", False),
    ]
    # Không có hàm ghi nào ngoài ERC-721, AccessControl và mintCertificate (không setter cho registry, không burn).
    writes = {k[1] for k, items in by_name.items()
              if k[0] == "function" and items[0]["stateMutability"] in ("nonpayable", "payable")}
    assert writes == {"mintCertificate", "approve", "setApprovalForAll", "transferFrom", "safeTransferFrom",
                      "grantRole", "revokeRole", "renounceRole"}


def test_cach_chuan_hoa_khong_phu_thuoc_thu_tu_khoa():
    a = [{"type": "function", "name": "f", "inputs": []}]
    b = [{"inputs": [], "name": "f", "type": "function"}]
    assert canonical_sha256(a) == canonical_sha256(b)
    assert canonical_sha256(a) != canonical_sha256([{"type": "function", "name": "g", "inputs": []}])
