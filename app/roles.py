"""Vai trò và ma trận phân quyền (T3) — dùng cho trang /roles và tài liệu trả lời nhận xét.

Nguồn sự thật về AI giữ role là contract (OpenZeppelin AccessControl, T1). Module này chỉ mô tả
role nào được làm gì, để hiển thị. Khi contract đổi quyền thì sửa ở đây cho khớp.
"""
from __future__ import annotations

from web3 import Web3

ROLES = [
    {
        "name": "DEFAULT_ADMIN_ROLE",
        "short": "ADMIN",
        "contract": "DepegRegistry",
        "id": b"\x00" * 32,
        "idNote": "0x00…00 (32 byte 0, hằng số của OpenZeppelin)",
        "who": "Ví deployer của T1 (tự nhận khi deploy, trong constructor)",
        "can": "Cấp / thu hồi mọi role (grantRole, revokeRole), neo provenance (setProvenance)",
    },
    {
        "name": "PUBLISHER_ROLE",
        "short": "PUBLISHER",
        "contract": "DepegRegistry",
        "id": bytes(Web3.keccak(text="PUBLISHER_ROLE")),
        "idNote": 'keccak256("PUBLISHER_ROLE")',
        "who": "Ví publisher của T3, ADMIN cấp bằng grantRole",
        "can": "Công bố cảnh báo (publishAlert)",
    },
    {
        "name": "VERIFIER_ROLE",
        "short": "VERIFIER",
        "contract": "DepegRegistry",
        "id": bytes(Web3.keccak(text="VERIFIER_ROLE")),
        "idNote": 'keccak256("VERIFIER_ROLE")',
        "who": "Ví verifier của T3, ADMIN cấp bằng grantRole",
        "can": "Xác minh kết quả (attestOutcome); mở gói bằng chứng mã hoá (off-chain, app/rbac.py)",
    },
    {
        "name": "MINTER_ROLE",
        "short": "MINTER",
        "contract": "DepegEventCertificate",
        "id": bytes(Web3.keccak(text="MINTER_ROLE")),
        "idNote": 'keccak256("MINTER_ROLE")',
        "who": "Ví do T2 chọn (mặc định của deploy.py: ví verifier)",
        "can": "Cấp NFT chứng nhận (mintCertificate, linkCertificate)",
    },
]

# Ma trận phân quyền: (chức năng, nơi thực thi, cột ADMIN, PUBLISHER, VERIFIER, MINTER, ai cũng được)
MATRIX_COLS = ["ADMIN", "PUBLISHER", "VERIFIER", "MINTER", "Không role"]
MATRIX = [
    ("publishAlert — công bố cảnh báo", "On-chain, Registry", "", "✓", "", "", ""),
    ("attestOutcome — xác minh kết quả", "On-chain, Registry", "", "", "✓", "", ""),
    ("setProvenance — neo băm mã/dữ liệu", "On-chain, Registry", "✓", "", "", "", ""),
    ("grantRole / revokeRole — cấp, thu hồi role", "On-chain, Registry", "✓", "", "", "", ""),
    ("mintCertificate / linkCertificate — cấp NFT", "On-chain, Certificate (T2)", "", "", "", "✓", ""),
    ("getAlert, getAlertsByCoin, getProvenance, hasRole — đọc", "On-chain, view", "✓", "✓", "✓", "✓", "✓"),
    ("Xem web: Tổng quan, Cảnh báo, Vai trò", "DApp (Flask)", "✓", "✓", "✓", "✓", "✓"),
    ("Giải mã gói bằng chứng (PDF, SHAP)", "Off-chain, app/rbac.py kiểm hasRole", "", "", "✓", "", ""),
]


def role_name(role_id: bytes) -> str:
    for r in ROLES:
        if r["id"] == bytes(role_id):
            return r["name"]
    return "0x" + bytes(role_id).hex()
