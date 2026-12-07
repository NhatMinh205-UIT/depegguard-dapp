"""Mã hoá gói bằng chứng (T3) — AES-256-GCM + khoá bọc RSA-OAEP(SHA-256).

Theo §0.2 của docs/KE_HOACH_CHOT_2026-11-14.md, làm riêng cho TỪNG cảnh báo:

  1. Sinh 1 khoá AES-256 ngẫu nhiên cho cảnh báo này          -> generate_aes_key()
  2. Mã hoá từng tệp nhạy cảm (PDF, PNG SHAP, shap_top10.json) bằng AES-256-GCM,
     nonce 12 byte ngẫu nhiên mỗi tệp; tệp `<tên>.enc` = nonce || ciphertext || tag
                                                              -> encrypt_bytes / encrypt_file
  3. Bọc khoá AES bằng RSA-OAEP(SHA-256) với public key của verifier, base64,
     để vào manifest.json ở `wrappedKeys` = {"verifier": "<base64>"}
                                                              -> wrap_key / unwrap_key
  4. Ghim các tệp .enc + manifest.json lên IPFS (T4, app/ipfs.py)

Hàm gộp cho bước 1–3: encrypt_alert_bundle() / decrypt_alert_file().

Ngoài ra giữ đúng chữ ký §3.3 (encrypt_bundle / decrypt_bundle) cho ai cần mã hoá
một khối dữ liệu đơn lẻ: mỗi lần gọi sinh một khoá AES riêng.

Lưu ý bảo mật: KHÔNG đưa khoá AES, private key hay dữ liệu đã giải mã lên chuỗi —
storage của hợp đồng ai cũng đọc được (§2.2). RBAC (T4, app/rbac.py) kiểm role
TRƯỚC khi gọi các hàm giải mã ở đây.
"""
from __future__ import annotations

import base64
import hashlib
import json
import os
from pathlib import Path
from typing import Iterable, Union

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

AES_KEY_BYTES = 32   # AES-256
NONCE_BYTES = 12     # khuyến nghị cho GCM
TAG_BYTES = 16
ENC_SUFFIX = ".enc"
SCHEME = "AES-256-GCM + RSA-OAEP-SHA256"

KeyLike = Union[str, os.PathLike, bytes, rsa.RSAPublicKey, rsa.RSAPrivateKey]


class DecryptionError(Exception):
    """Giải mã thất bại: sai khoá, dữ liệu bị sửa, hoặc định dạng hỏng."""


# ---------------------------------------------------------------------------
# Nạp khoá RSA — nhận đường dẫn PEM, bytes PEM, hoặc đối tượng khoá có sẵn
# ---------------------------------------------------------------------------

def _pem_bytes(key: KeyLike) -> bytes:
    if isinstance(key, bytes):
        return key
    return Path(key).read_bytes()


def load_public_key(key: KeyLike) -> rsa.RSAPublicKey:
    if isinstance(key, rsa.RSAPublicKey):
        return key
    if isinstance(key, rsa.RSAPrivateKey):
        return key.public_key()
    pub = serialization.load_pem_public_key(_pem_bytes(key))
    if not isinstance(pub, rsa.RSAPublicKey):
        raise TypeError("Khoá công khai không phải RSA")
    return pub


def load_private_key(key: KeyLike, password: bytes | None = None) -> rsa.RSAPrivateKey:
    if isinstance(key, rsa.RSAPrivateKey):
        return key
    priv = serialization.load_pem_private_key(_pem_bytes(key), password=password)
    if not isinstance(priv, rsa.RSAPrivateKey):
        raise TypeError("Khoá riêng không phải RSA")
    return priv


_OAEP = padding.OAEP(mgf=padding.MGF1(algorithm=hashes.SHA256()), algorithm=hashes.SHA256(), label=None)


# ---------------------------------------------------------------------------
# Bước 1 + 3: khoá AES và bọc khoá bằng RSA-OAEP
# ---------------------------------------------------------------------------

def generate_aes_key() -> bytes:
    """32 byte ngẫu nhiên từ CSPRNG của hệ điều hành."""
    return AESGCM.generate_key(bit_length=AES_KEY_BYTES * 8)


def wrap_key_raw(aes_key: bytes, rsa_pub: KeyLike) -> bytes:
    """Bọc khoá AES bằng RSA-OAEP(SHA-256). Trả bytes thô."""
    _check_aes_key(aes_key)
    return load_public_key(rsa_pub).encrypt(aes_key, _OAEP)


def unwrap_key_raw(wrapped: bytes, rsa_priv: KeyLike) -> bytes:
    try:
        key = load_private_key(rsa_priv).decrypt(wrapped, _OAEP)
    except ValueError as e:  # sai private key hoặc wrapped bị sửa
        raise DecryptionError("Không mở được khoá AES (sai private key RSA hoặc wrappedKey hỏng)") from e
    _check_aes_key(key)
    return key


def wrap_key(aes_key: bytes, rsa_pub: KeyLike) -> str:
    """Bọc khoá AES, trả base64 để ghi vào manifest.json -> wrappedKeys."""
    return base64.b64encode(wrap_key_raw(aes_key, rsa_pub)).decode("ascii")


def unwrap_key(wrapped_b64: str, rsa_priv: KeyLike) -> bytes:
    """Ngược của wrap_key: base64 -> khoá AES 32 byte."""
    try:
        wrapped = base64.b64decode(wrapped_b64, validate=True)
    except (ValueError, TypeError) as e:
        raise DecryptionError("wrappedKey không phải base64 hợp lệ") from e
    return unwrap_key_raw(wrapped, rsa_priv)


def _check_aes_key(key: bytes) -> None:
    if not isinstance(key, (bytes, bytearray)) or len(key) != AES_KEY_BYTES:
        raise ValueError(f"Khoá AES phải đúng {AES_KEY_BYTES} byte")


# ---------------------------------------------------------------------------
# Bước 2: mã hoá dữ liệu / tệp bằng AES-256-GCM  (định dạng: nonce || ciphertext || tag)
# ---------------------------------------------------------------------------

def encrypt_bytes(data: bytes, aes_key: bytes, aad: bytes | None = None) -> bytes:
    """Trả nonce(12) || ciphertext || tag(16). Nonce ngẫu nhiên cho MỖI lần gọi."""
    _check_aes_key(aes_key)
    nonce = os.urandom(NONCE_BYTES)
    return nonce + AESGCM(aes_key).encrypt(nonce, data, aad)  # AESGCM.encrypt trả ct || tag


def decrypt_bytes(blob: bytes, aes_key: bytes, aad: bytes | None = None) -> bytes:
    _check_aes_key(aes_key)
    if len(blob) < NONCE_BYTES + TAG_BYTES:
        raise DecryptionError("Dữ liệu mã hoá quá ngắn")
    nonce, ct = blob[:NONCE_BYTES], blob[NONCE_BYTES:]
    try:
        return AESGCM(aes_key).decrypt(nonce, ct, aad)
    except InvalidTag as e:
        raise DecryptionError("Sai khoá AES hoặc dữ liệu đã bị sửa (GCM tag không khớp)") from e


def encrypt_file(src: Union[str, os.PathLike], aes_key: bytes, out_dir: Union[str, os.PathLike]) -> Path:
    """Mã hoá một tệp, ghi `<out_dir>/<tên tệp>.enc`. Trả đường dẫn tệp .enc."""
    src = Path(src)
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / (src.name + ENC_SUFFIX)
    out.write_bytes(encrypt_bytes(src.read_bytes(), aes_key))
    return out


def decrypt_file(enc_path: Union[str, os.PathLike], aes_key: bytes) -> bytes:
    return decrypt_bytes(Path(enc_path).read_bytes(), aes_key)


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


# ---------------------------------------------------------------------------
# Gộp bước 1–3 cho MỘT cảnh báo
# ---------------------------------------------------------------------------

def encrypt_alert_bundle(
    files: Iterable[Union[str, os.PathLike]],
    recipients: dict[str, KeyLike],
    out_dir: Union[str, os.PathLike],
) -> dict:
    """Mã hoá các tệp nhạy cảm của một cảnh báo bằng MỘT khoá AES chung.

    files       : các tệp cần mã hoá (audit_report.pdf, shap_*.png, shap_top10.json)
    recipients  : {"verifier": <public key>} — thêm người nhận thì thêm khoá vào đây,
                  không phải mã hoá lại tệp
    out_dir     : nơi ghi các tệp .enc

    Trả về phần dữ liệu để ghép vào manifest.json (manifest để nguyên, KHÔNG mã hoá):
      {
        "encryption": "AES-256-GCM + RSA-OAEP-SHA256",
        "encFormat": "nonce(12) || ciphertext || tag(16)",
        "files": [{"name", "encName", "path", "sha256Plain", "sha256Enc", "size"}],
        "wrappedKeys": {"verifier": "<base64>"}
      }
    `sha256Enc` là băm của tệp .enc — người ngoài tải từ IPFS về kiểm được.
    `path` là đường dẫn cục bộ của tệp .enc (để T4 ghim); bỏ trường này trước khi công bố.
    """
    if not recipients:
        raise ValueError("Cần ít nhất một người nhận (vd {'verifier': pub_key})")
    aes_key = generate_aes_key()
    entries = []
    for f in files:
        f = Path(f)
        plain = f.read_bytes()
        enc_path = encrypt_file(f, aes_key, out_dir)
        enc = enc_path.read_bytes()
        entries.append({
            "name": f.name,
            "encName": enc_path.name,
            "path": str(enc_path),
            "sha256Plain": sha256_hex(plain),
            "sha256Enc": sha256_hex(enc),
            "size": len(enc),
        })
    wrapped = {name: wrap_key(aes_key, pub) for name, pub in recipients.items()}
    del aes_key  # không giữ khoá AES ở đâu khác ngoài bản đã bọc
    return {
        "encryption": SCHEME,
        "encFormat": "nonce(12) || ciphertext || tag(16)",
        "files": entries,
        "wrappedKeys": wrapped,
    }


def decrypt_alert_file(
    enc_blob: bytes,
    wrapped_keys: Union[dict, str],
    rsa_priv: KeyLike,
    recipient: str = "verifier",
) -> bytes:
    """Mở một tệp .enc của gói bằng chứng.

    enc_blob     : nội dung tệp .enc (tải từ IPFS hoặc đọc từ đĩa)
    wrapped_keys : trường `wrappedKeys` của manifest.json (dict), hoặc chuỗi base64
    rsa_priv     : private key RSA của người nhận
    GỌI SAU KHI RBAC ĐÃ KIỂM ROLE (app/rbac.py).
    """
    if isinstance(wrapped_keys, dict):
        if recipient not in wrapped_keys:
            raise DecryptionError(f"Manifest không có khoá bọc cho '{recipient}'")
        wrapped_b64 = wrapped_keys[recipient]
    else:
        wrapped_b64 = wrapped_keys
    return decrypt_bytes(enc_blob, unwrap_key(wrapped_b64, rsa_priv))


def public_manifest_part(bundle: dict) -> dict:
    """Bỏ đường dẫn cục bộ khỏi kết quả encrypt_alert_bundle trước khi ghi manifest công khai."""
    out = json.loads(json.dumps(bundle))
    for e in out.get("files", []):
        e.pop("path", None)
    return out


# ---------------------------------------------------------------------------
# Chữ ký §3.3 — một khối dữ liệu, một khoá AES riêng
# ---------------------------------------------------------------------------

def encrypt_bundle(data: bytes, rsa_pub: KeyLike) -> tuple[bytes, bytes, bytes]:
    """Trả (ct, wrapped_key, nonce): ct = ciphertext || tag, wrapped_key = RSA-OAEP thô."""
    aes_key = generate_aes_key()
    nonce = os.urandom(NONCE_BYTES)
    ct = AESGCM(aes_key).encrypt(nonce, data, None)
    return ct, wrap_key_raw(aes_key, rsa_pub), nonce


def decrypt_bundle(ct: bytes, wrapped_key: bytes, nonce: bytes, rsa_priv: KeyLike) -> bytes:
    aes_key = unwrap_key_raw(wrapped_key, rsa_priv)
    try:
        return AESGCM(aes_key).decrypt(nonce, ct, None)
    except InvalidTag as e:
        raise DecryptionError("Sai khoá hoặc dữ liệu đã bị sửa (GCM tag không khớp)") from e


# Tên cũ trong khung (giữ để không gãy ai đã gọi)
def encrypt_sensitive(plaintext: bytes, rsa_public_pem_path: str) -> dict:
    ct, wk, nonce = encrypt_bundle(plaintext, rsa_public_pem_path)
    return {"ct": base64.b64encode(ct).decode(), "wrappedKey": base64.b64encode(wk).decode(),
            "nonce": base64.b64encode(nonce).decode(), "scheme": SCHEME}


def decrypt_sensitive(box: dict, rsa_private_pem_path: str) -> bytes:
    return decrypt_bundle(base64.b64decode(box["ct"]), base64.b64decode(box["wrappedKey"]),
                          base64.b64decode(box["nonce"]), rsa_private_pem_path)
