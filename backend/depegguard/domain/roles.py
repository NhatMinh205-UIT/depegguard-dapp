"""Mô tả role và ma trận phân quyền để hiển thị (chuyển từ app/roles.py v2). Quyền thật nằm ở contract.

Hai sổ quyền độc lập (§H.3): Registry (ADMIN, PUBLISHER, VERIFIER) và Certificate (ADMIN, MINTER).
"""
from __future__ import annotations

from depegguard.domain.constants import ADMIN_ROLE, MINTER_ROLE, PUBLISHER_ROLE, VERIFIER_ROLE

REGISTRY, CERTIFICATE = "DepegRegistry", "DepegEventCertificate"

LEDGERS = [
    {"contract": REGISTRY, "title": "Sổ quyền 1: Registry"},
    {"contract": CERTIFICATE, "title": "Sổ quyền 2: Certificate (NFT)"},
]

ROLES = [
    {"name": "DEFAULT_ADMIN_ROLE", "short": "ADMIN Registry", "contract": REGISTRY, "id": ADMIN_ROLE,
     "idNote": "0x00…00 (hằng số của OpenZeppelin)",
     "can": "Cấp / thu hồi PUBLISHER, VERIFIER trên Registry; neo provenance một lần (setProvenance). "
            "Không được giữ thêm PUBLISHER hay VERIFIER (RB12)"},
    {"name": "PUBLISHER_ROLE", "short": "PUBLISHER", "contract": REGISTRY, "id": PUBLISHER_ROLE,
     "idNote": 'keccak256("PUBLISHER_ROLE")',
     "can": "Công bố cảnh báo (publishAlert). evidenceCid bắt buộc, tối đa 100 ký tự (RB10)"},
    {"name": "VERIFIER_ROLE", "short": "VERIFIER", "contract": REGISTRY, "id": VERIFIER_ROLE,
     "idNote": 'keccak256("VERIFIER_ROLE")',
     "can": "Xác minh kết quả (attestOutcome), trừ cảnh báo do chính ví này công bố (RB9); "
            "mở gói bằng chứng mã hoá (off-chain, kiểm hasRole)"},
    {"name": "DEFAULT_ADMIN_ROLE", "short": "ADMIN Certificate", "contract": CERTIFICATE, "id": ADMIN_ROLE,
     "idNote": "0x00…00, nhưng là quyền trên Certificate, khác ADMIN Registry",
     "can": "Cấp / thu hồi MINTER trên Certificate. Không có quyền gì trên Registry"},
    {"name": "MINTER_ROLE", "short": "MINTER", "contract": CERTIFICATE, "id": MINTER_ROLE,
     "idNote": 'keccak256("MINTER_ROLE")',
     "can": "Cấp NFT chứng nhận (mintCertificate): chỉ cảnh báo ConfirmedDepeg (NC2), mỗi cảnh báo tối đa 1 NFT "
            "(NC3), cấp cho đúng ví publisher (NC8)"},
]

MATRIX_COLS = ["ADMIN Registry", "PUBLISHER", "VERIFIER", "ADMIN Certificate", "MINTER", "Chủ NFT", "Ví không role"]
# (chức năng, nơi thực thi, cột được phép)
MATRIX = [
    ("Công bố cảnh báo", "hợp đồng chặn ví khác (publishAlert)", {"PUBLISHER"}),
    ("Xác minh kết quả", "hợp đồng chặn; không tự xác minh cảnh báo của mình (attestOutcome, RB9)", {"VERIFIER"}),
    ("Ghi dấu vân tay mô hình AI", "chỉ một lần, lúc triển khai (setProvenance)", {"ADMIN Registry"}),
    ("Cấp / thu hồi PUBLISHER, VERIFIER", "trên sổ cảnh báo (grantRole, revokeRole · Registry)", {"ADMIN Registry"}),
    ("Cấp / thu hồi MINTER", "trên sổ NFT (grantRole, revokeRole · Certificate)", {"ADMIN Certificate"}),
    ("Cấp NFT", "hợp đồng chặn ví khác (mintCertificate)", {"MINTER"}),
    ("Chuyển NFT", "chỉ người đang giữ NFT (safeTransferFrom · ERC-721)", {"Chủ NFT"}),
    ("Xem dữ liệu trên chuỗi", "ai cũng xem được, miễn phí (getAlert, verifyCertificate…)", set(MATRIX_COLS)),
    ("Đăng nhập, xem các trang", "ký bằng ví, không tốn phí (SIWE)", set(MATRIX_COLS)),
    ("Mở bản gốc bằng chứng", "backend hỏi hợp đồng mỗi lần mở (hasRole)", {"VERIFIER"}),
]


def roles_of(contract: str) -> list[dict]:
    return [r for r in ROLES if r["contract"] == contract]


def role_name(role_id: bytes) -> str:
    for r in ROLES:
        if r["id"] == bytes(role_id):
            return r["name"]
    return "0x" + bytes(role_id).hex()
