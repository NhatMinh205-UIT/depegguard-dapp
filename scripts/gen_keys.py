"""Sinh cặp khoá RSA-3072 cho verifier (T3).

Ghi ra:
  keys/verifier_private.pem   (PKCS#8, GIỮ BÍ MẬT — *.pem đã nằm trong .gitignore)
  keys/verifier_public.pem    (SubjectPublicKeyInfo, dùng để bọc khoá AES)

Đường dẫn lấy từ .env (VERIFIER_RSA_PRIVATE_KEY / VERIFIER_RSA_PUBLIC_KEY) nếu có.

Cách dùng:
  python scripts/gen_keys.py              # không ghi đè nếu khoá đã tồn tại
  python scripts/gen_keys.py --force      # ghi đè (mọi gói đã mã hoá bằng khoá cũ sẽ KHÔNG mở được nữa)
  python scripts/gen_keys.py --name alice # sinh cặp khoá cho người nhận khác: keys/alice_*.pem
"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

ROOT = Path(__file__).resolve().parents[1]
KEY_SIZE = 3072


def _load_env() -> None:
    try:
        from dotenv import load_dotenv
        load_dotenv(ROOT / ".env")
    except ImportError:
        pass


def generate_keypair(priv_path: Path, pub_path: Path, force: bool = False) -> None:
    if not force and (priv_path.exists() or pub_path.exists()):
        raise FileExistsError(
            f"Khoá đã tồn tại ({priv_path} / {pub_path}). Dùng --force nếu thật sự muốn ghi đè."
        )
    priv_path.parent.mkdir(parents=True, exist_ok=True)
    pub_path.parent.mkdir(parents=True, exist_ok=True)

    key = rsa.generate_private_key(public_exponent=65537, key_size=KEY_SIZE)
    priv_pem = key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    )
    pub_pem = key.public_key().public_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PublicFormat.SubjectPublicKeyInfo,
    )

    priv_path.write_bytes(priv_pem)
    try:
        os.chmod(priv_path, 0o600)  # chỉ chủ sở hữu đọc được (bỏ qua trên Windows)
    except OSError:
        pass
    pub_path.write_bytes(pub_pem)


def main(argv: list[str] | None = None) -> int:
    _load_env()
    p = argparse.ArgumentParser(description="Sinh cặp khoá RSA-3072 cho người nhận gói bằng chứng.")
    p.add_argument("--name", default="verifier", help="tên người nhận (mặc định: verifier)")
    p.add_argument("--force", action="store_true", help="ghi đè khoá đã có")
    args = p.parse_args(argv)

    if args.name == "verifier":
        priv = Path(os.getenv("VERIFIER_RSA_PRIVATE_KEY", "keys/verifier_private.pem"))
        pub = Path(os.getenv("VERIFIER_RSA_PUBLIC_KEY", "keys/verifier_public.pem"))
    else:
        priv = Path(f"keys/{args.name}_private.pem")
        pub = Path(f"keys/{args.name}_public.pem")
    priv = priv if priv.is_absolute() else ROOT / priv
    pub = pub if pub.is_absolute() else ROOT / pub

    try:
        generate_keypair(priv, pub, force=args.force)
    except FileExistsError as e:
        print(e, file=sys.stderr)
        return 1
    print(f"Đã sinh RSA-{KEY_SIZE}:")
    print(f"  private: {priv}   (KHÔNG commit, KHÔNG gửi qua chat)")
    print(f"  public : {pub}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
