"""Role-Based Access Control (KHUNG - chưa cài đặt).

Rubric mục 3: phân quyền truy cập tài nguyên IPFS theo vai trò.
Hướng dự kiến (đề xuất, chưa chốt): kiểm tra role on-chain (hasRole) trước khi phục vụ/giải mã.
"""


def has_role(registry, role, address) -> bool:
    raise NotImplementedError


def require_role(registry, role_name: str, address):
    raise NotImplementedError
