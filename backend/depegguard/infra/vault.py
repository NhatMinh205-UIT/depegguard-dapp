"""RSA vault (§D.5 của kế hoạch): sinh, nạp khoá và mở khoá AES của gói bằng chứng.

- Khoá RSA-3072, PEM mã hoá bằng mật khẩu (VAULT_KEY_PASSPHRASE trong .env).
- Lưu ngoài repo: secrets/vault/<keyId>.pem (khoá riêng), <keyId>.pub.pem (khoá công khai).
- keyId = 16 ký tự hex đầu của sha256(DER SubjectPublicKeyInfo).
- wrappedKeys trong manifest = {"<keyId vault>": base64, "<keyId recovery>": base64}.
- Khoá recovery: chỉ có phần công khai ở máy backend; private do T1 giữ offline.

Không in khoá, không ghi mật khẩu ra log. GỌI decrypt_* SAU KHI require_role(VERIFIER) đã qua.
"""
from __future__ import annotations

import os
from pathlib import Path
from typing import Union

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa

from . import crypto

RSA_BITS = 3072
PathLike = Union[str, os.PathLike]


class VaultError(Exception):
    """Lỗi vault: thiếu khoá, sai mật khẩu, không có keyId khả dụng."""


def key_id_of(public_key: rsa.RSAPublicKey) -> str:
    der = public_key.public_bytes(
        serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo
    )
    digest = hashes.Hash(hashes.SHA256())
    digest.update(der)
    return digest.finalize().hex()[:16]


def _passphrase_bytes(passphrase: Union[str, bytes]) -> bytes:
    pw = passphrase.encode("utf-8") if isinstance(passphrase, str) else passphrase
    if not pw:
        raise VaultError("Thiếu mật khẩu vault (VAULT_KEY_PASSPHRASE)")
    return pw


def generate_key(key_dir: PathLike, passphrase: Union[str, bytes], *, write_private: bool = True) -> str:
    """Sinh một cặp khoá RSA-3072. Trả keyId.

    write_private=False dùng cho khoá recovery: chỉ ghi file công khai ở máy backend;
    khoá riêng KHÔNG nằm ở đây (người giữ recovery tự sinh offline rồi gửi file .pub.pem).
    """
    key_dir = Path(key_dir)
    key_dir.mkdir(parents=True, exist_ok=True)
    priv = rsa.generate_private_key(public_exponent=65537, key_size=RSA_BITS)
    kid = key_id_of(priv.public_key())
    pub_pem = priv.public_key().public_bytes(
        serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo
    )
    (key_dir / f"{kid}.pub.pem").write_bytes(pub_pem)
    if write_private:
        pem = priv.private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.PKCS8,
            serialization.BestAvailableEncryption(_passphrase_bytes(passphrase)),
        )
        path = key_dir / f"{kid}.pem"
        path.write_bytes(pem)
        try:
            path.chmod(0o600)  # Windows có thể bỏ qua
        except OSError:
            pass
    return kid


class Vault:
    """Giữ các khoá riêng đã nạp. `active_key_id` là khoá dùng cho gói MỚI;
    khoá cũ vẫn giải mã được gói cũ (trạng thái retired)."""

    def __init__(self, key_dir: PathLike, passphrase: Union[str, bytes], active_key_id: str | None = None):
        self.key_dir = Path(key_dir)
        pw = _passphrase_bytes(passphrase)
        self._private: dict[str, rsa.RSAPrivateKey] = {}
        for p in sorted(self.key_dir.glob("*.pem")):
            if p.name.endswith(".pub.pem"):
                continue
            try:
                priv = crypto.load_private_key(p, password=pw)
            except (ValueError, TypeError) as e:
                raise VaultError(f"Không nạp được {p.name} (sai mật khẩu hoặc file hỏng)") from e
            self._private[key_id_of(priv.public_key())] = priv
        if not self._private:
            raise VaultError(f"Không có khoá riêng nào trong {self.key_dir}")
        if active_key_id is not None and active_key_id not in self._private:
            raise VaultError(f"keyId {active_key_id} không có trong vault")
        self.active_key_id = active_key_id or max(
            self._private, key=lambda k: (self.key_dir / f"{k}.pem").stat().st_mtime
        )
    
    @property
    def key_ids(self) -> list[str]:
        return sorted(self._private)

    def public_key(self, key_id: str | None = None) -> rsa.RSAPublicKey:
        return self._private[key_id or self.active_key_id].public_key()

    def recipients(self, recovery_pub: PathLike | None = None) -> dict[str, rsa.RSAPublicKey]:
        """Người nhận cho gói MỚI: vault đang dùng (+ recovery nếu có)."""
        out = {self.active_key_id: self.public_key()}
        if recovery_pub is not None:
            pub = crypto.load_public_key(recovery_pub)
            out[key_id_of(pub)] = pub
        return out

    def unwrap_aes_key(self, wrapped_keys: dict[str, str]) -> bytes:
        """Mở khoá AES từ wrappedKeys của manifest bằng khoá vault có keyId khớp."""
        for kid, wrapped in wrapped_keys.items():
            if kid in self._private:
                return crypto.unwrap_key(wrapped, self._private[kid])
        raise VaultError("Không có keyId khả dụng trong vault cho gói này")

    def decrypt_file(self, enc_blob: bytes, wrapped_keys: dict[str, str]) -> bytes:
        """Giải mã một tệp .enc. Sai khoá/dữ liệu bị sửa -> crypto.DecryptionError."""
        return crypto.decrypt_bytes(enc_blob, self.unwrap_aes_key(wrapped_keys))
