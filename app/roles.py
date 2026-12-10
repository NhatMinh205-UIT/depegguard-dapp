"""Vai trò và ma trận phân quyền (T3) — dùng cho trang /roles.

Nguồn sự thật về AI giữ role là contract (OpenZeppelin AccessControlEnumerable, T1). Module này chỉ mô tả
role nào được làm gì, để hiển thị. Khi contract đổi quyền thì sửa ở đây cho khớp.

Hai sổ quyền độc lập (§H.3 bản kế hoạch): Registry (ADMIN, PUBLISHER, VERIFIER) và Certificate (ADMIN, MINTER).
ADMIN của hai contract là hai quyền riêng dù cùng mã 0x00…00; thu hồi ở sổ này không ảnh hưởng sổ kia.
"""
from __future__ import annotations

from web3 import Web3

ADMIN_ID = b"\x00" * 32

# Hai sổ quyền, theo thứ tự hiển thị trên trang Vai trò.
LEDGERS = [
    {"contract": "DepegRegistry", "title": "Sổ quyền 1: Registry", "env": "REGISTRY_ADDRESS"},
    {"contract": "DepegEventCertificate", "title": "Sổ quyền 2: Certificate (NFT)", "env": "CERTIFICATE_ADDRESS"},
]

ROLES = [
    {
        "name": "DEFAULT_ADMIN_ROLE",
        "short": "ADMIN Registry",
        "contract": "DepegRegistry",
        "id": ADMIN_ID,
        "idNote": "0x00…00 (32 byte 0, hằng số của OpenZeppelin)",
        "who": "Ví deployer Registry (tự nhận trong constructor); chờ K3",
        "can": "Cấp / thu hồi PUBLISHER, VERIFIER trên Registry (grantRole, revokeRole); "
               "neo provenance một lần (setProvenance). Không được giữ thêm PUBLISHER hay VERIFIER (RB12)",
    },
    {
        "name": "PUBLISHER_ROLE",
        "short": "PUBLISHER",
        "contract": "DepegRegistry",
        "id": bytes(Web3.keccak(text="PUBLISHER_ROLE")),
        "idNote": 'keccak256("PUBLISHER_ROLE")',
        "who": "ADMIN Registry cấp bằng grantRole; chờ K3",
        "can": "Công bố cảnh báo (publishAlert). evidenceCid bắt buộc, tối đa 100 ký tự (RB10)",
    },
    {
        "name": "VERIFIER_ROLE",
        "short": "VERIFIER",
        "contract": "DepegRegistry",
        "id": bytes(Web3.keccak(text="VERIFIER_ROLE")),
        "idNote": 'keccak256("VERIFIER_ROLE")',
        "who": "ADMIN Registry cấp bằng grantRole; chờ K3",
        "can": "Xác minh kết quả (attestOutcome), trừ cảnh báo do chính ví này công bố (RB9); "
               "mở gói bằng chứng mã hoá (off-chain, kiểm hasRole)",
    },
    {
        "name": "DEFAULT_ADMIN_ROLE",
        "short": "ADMIN Certificate",
        "contract": "DepegEventCertificate",
        "id": ADMIN_ID,
        "idNote": "0x00…00, nhưng là quyền trên Certificate, khác ADMIN Registry",
        "who": "Ví deployer Certificate (tự nhận trong constructor); chờ K3",
        "can": "Cấp / thu hồi MINTER trên Certificate (grantRole, revokeRole). Không có quyền gì trên Registry",
    },
    {
        "name": "MINTER_ROLE",
        "short": "MINTER",
        "contract": "DepegEventCertificate",
        "id": bytes(Web3.keccak(text="MINTER_ROLE")),
        "idNote": 'keccak256("MINTER_ROLE")',
        "who": "ADMIN Certificate cấp bằng grantRole; chờ K3",
        "can": "Cấp NFT chứng nhận (mintCertificate): chỉ cho cảnh báo ConfirmedDepeg (NC2), "
               "mỗi cảnh báo tối đa 1 NFT (NC3), cấp cho đúng ví publisher của cảnh báo (NC8)",
    },
]

# Ma trận phân quyền: (chức năng, nơi thực thi, rồi một ô cho mỗi cột trong MATRIX_COLS)
MATRIX_COLS = ["ADMIN Registry", "PUBLISHER", "VERIFIER", "ADMIN Certificate", "MINTER", "Chủ NFT", "Không role"]
MATRIX = [
    ("publishAlert — công bố cảnh báo", "On-chain, Registry", "", "✓", "", "", "", "", ""),
    ("attestOutcome — xác minh kết quả (không tự xác minh, RB9)", "On-chain, Registry", "", "", "✓", "", "", "", ""),
    ("setProvenance — neo băm mã/dữ liệu (một lần)", "On-chain, Registry", "✓", "", "", "", "", "", ""),
    ("grantRole / revokeRole PUBLISHER, VERIFIER", "On-chain, Registry", "✓", "", "", "", "", "", ""),
    ("grantRole / revokeRole MINTER", "On-chain, Certificate", "", "", "", "✓", "", "", ""),
    ("mintCertificate — cấp NFT", "On-chain, Certificate", "", "", "", "", "✓", "", ""),
    ("Chuyển NFT (safeTransferFrom) — chỉ chủ NFT, không cần role", "On-chain, Certificate (ERC-721)",
     "", "", "", "", "", "✓", ""),
    ("getAlert, getAlertsByCoin, getProvenance, hasRole, verifyCertificate, certificateOf — đọc",
     "On-chain, view", "✓", "✓", "✓", "✓", "✓", "✓", "✓"),
    ("Xem web: Tổng quan, Cảnh báo, Vai trò", "DApp (Flask)", "✓", "✓", "✓", "✓", "✓", "✓", "✓"),
    ("Giải mã gói bằng chứng (PDF, SHAP)", "Off-chain, kiểm hasRole", "", "", "✓", "", "", "", ""),
]


def roles_of(contract: str) -> list[dict]:
    return [r for r in ROLES if r["contract"] == contract]


def role_name(role_id: bytes) -> str:
    for r in ROLES:
        if r["id"] == bytes(role_id):
            return r["name"]
    return "0x" + bytes(role_id).hex()
