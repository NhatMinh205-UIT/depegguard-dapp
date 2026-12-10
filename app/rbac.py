"""Role-Based Access Control (KHUNG - chưa cài đặt).

Rubric mục 3: phân quyền truy cập tài nguyên IPFS theo vai trò.
Hướng dự kiến (đề xuất, chưa chốt): kiểm tra role on-chain (hasRole) trước khi phục vụ/giải mã.
"""
"""RBAC off-chain: doc hasRole() tren chuoi roi moi phuc vu/giai ma."""
from web3 import Web3

MINIMAL_ABI = [{
    "name": "hasRole", "type": "function", "stateMutability": "view",
    "inputs": [{"name": "role", "type": "bytes32"},
               {"name": "account", "type": "address"}],
    "outputs": [{"name": "", "type": "bool"}],
}]


def get_registry(w3, address: str):
    """Tao contract object chi co ham hasRole (khong can ABI day du cua T1)."""
    return w3.eth.contract(address=Web3.to_checksum_address(address), abi=MINIMAL_ABI)


def role_id(role) -> bytes:
    """'VERIFIER_ROLE' -> keccak256. DEFAULT_ADMIN_ROLE cua OpenZeppelin la 32 byte 0."""
    if isinstance(role, (bytes, bytearray)):
        return bytes(role)
    if role == "DEFAULT_ADMIN_ROLE":
        return b"\x00" * 32
    return Web3.keccak(text=role)


def has_role(registry, role, address) -> bool:
    return bool(
        registry.functions.hasRole(role_id(role), Web3.to_checksum_address(address)).call()
    )


def require_role(registry, role_name: str, address):
    """Khong co role thi raise PermissionError (route bat roi tra 403)."""
    if not has_role(registry, role_name, address):
        raise PermissionError(f"{address} khong co quyen {role_name}")