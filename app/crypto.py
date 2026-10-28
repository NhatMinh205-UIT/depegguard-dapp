"""Mã hóa trường nhạy cảm (KHUNG - chưa cài đặt).

Rubric mục 2: dùng RSA hoặc AES để bảo vệ dữ liệu nhạy cảm vào/ra.
Hướng dự kiến (đề xuất, chưa chốt): mã hóa lai AES-256-GCM + khóa bọc RSA-OAEP.
"""


def encrypt_sensitive(plaintext: bytes, rsa_public_pem_path: str) -> dict:
    """TODO: sinh khóa AES, mã hóa plaintext, bọc khóa AES bằng RSA public key."""
    raise NotImplementedError


def decrypt_sensitive(box: dict, rsa_private_pem_path: str) -> bytes:
    """TODO: mở khóa AES bằng RSA private key, giải mã ciphertext."""
    raise NotImplementedError
