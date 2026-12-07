"""Quản lý khoá RSA vault của gói bằng chứng (§D.5). Không in khoá, không in mật khẩu.

Chạy ở gốc repo (cấu hình đọc từ backend/.env, tiền tố DG_):

    python backend/scripts/vault_keys.py new-vault
        Sinh khoá vault RSA-3072 vào DG_VAULT_DIR (mặc định secrets/vault/, đã .gitignore).
        Mật khẩu: DG_VAULT_KEY_PASSPHRASE; không có thì hỏi (gõ ẩn, hai lần).

    python backend/scripts/vault_keys.py new-vault --if-missing
        Như trên nhưng đã có khoá thì thôi (môi trường test tự dựng, vd Playwright).

    python backend/scripts/vault_keys.py new-recovery --out D:/khoa-recovery
        Sinh khoá recovery vào thư mục NGOÀI repo (USB, thư mục riêng), mật khẩu riêng (hỏi ẩn, hoặc
        DG_RECOVERY_KEY_PASSPHRASE). Chỉ chép khoá CÔNG KHAI vào <vault>/recovery/; in dòng DG_RECOVERY_PUB_PATH cần đặt.

    python backend/scripts/vault_keys.py import-recovery --pub <tệp .pub.pem>
        Khoá recovery sinh ở máy khác: chỉ nhận tệp công khai.

    python backend/scripts/vault_keys.py list
        keyId các khoá có trong vault và recovery (không cần mật khẩu).

    python backend/scripts/vault_keys.py check
        Nạp vault bằng mật khẩu, kiểm recovery, thử bọc rồi mở một khoá AES. Thoát mã 1 nếu có lỗi.

Thay khoá: chạy new-vault lần nữa. Khoá mới nhất dùng cho gói MỚI; khoá cũ giữ lại để mở gói cũ (không xoá).
"""
from __future__ import annotations

import argparse
import getpass
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Optional

BACKEND = Path(__file__).resolve().parents[1]
REPO = BACKEND.parent
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))

from depegguard.config import Settings, secret_value  # noqa: E402
from depegguard.infra import crypto  # noqa: E402
from depegguard.infra import vault as vlt  # noqa: E402

MIN_PASSPHRASE = 12
RECOVERY_SUBDIR = "recovery"


class KeyToolError(Exception):
    """Lỗi người dùng: in một dòng, thoát mã 1."""


def _ignored_by_git(path: Path) -> bool:
    """True nếu path nằm trong repo và bị .gitignore (khoá riêng không bao giờ được git theo dõi)."""
    r = subprocess.run(["git", "-C", str(REPO), "check-ignore", "-q", "--no-index", str(path)],
                       capture_output=True)
    return r.returncode == 0


def _inside_repo(path: Path) -> bool:
    return path.resolve().is_relative_to(REPO.resolve())


def _require_safe_vault_dir(vault_dir: Path) -> None:
    # Kiểm CẢ THƯ MỤC bị ignore (thử một tên tệp không phải .pem): quy tắc `*.pem` của .gitignore không đủ,
    # vì thư mục vault còn chứa tệp khác và `git add -f` vẫn thêm được .pem.
    if _inside_repo(vault_dir) and not _ignored_by_git(vault_dir / "kiem-tra-gitignore.txt"):
        raise KeyToolError(f"{vault_dir} nằm trong repo mà KHÔNG bị .gitignore: khoá riêng có thể bị commit. "
                           "Dùng secrets/vault/ (mặc định) hoặc thư mục ngoài repo")


def _passphrase(env_value: Optional[str], label: str, *, confirm: bool) -> str:
    pw = env_value
    if not pw:
        if not sys.stdin.isatty():
            raise KeyToolError(f"Thiếu {label}: đặt biến môi trường hoặc chạy trong cửa sổ lệnh để nhập")
        pw = getpass.getpass(f"{label}: ")
        if confirm and getpass.getpass(f"Nhập lại {label}: ") != pw:
            raise KeyToolError("Hai lần nhập không khớp")
    if len(pw) < MIN_PASSPHRASE:
        raise KeyToolError(f"{label} phải có ít nhất {MIN_PASSPHRASE} ký tự")
    return pw


def _pub_ids(folder: Path) -> list[str]:
    return sorted(p.name.removesuffix(".pub.pem") for p in folder.glob("*.pub.pem")) if folder.is_dir() else []


# ---------------------------------------------------------------------------

def new_vault(settings: Settings, *, if_missing: bool = False) -> str:
    vault_dir = Path(settings.vault_dir)
    _require_safe_vault_dir(vault_dir)
    if if_missing:   # dùng cho môi trường test tự dựng (Playwright): có khoá rồi thì thôi
        existing = sorted(p.name.removesuffix(".pem") for p in vault_dir.glob("*.pem") if not p.name.endswith(".pub.pem"))
        if existing:
            print(f"Vault đã có khoá ({', '.join(existing)}), không tạo thêm")
            return existing[-1]
    pw = _passphrase(secret_value(settings.vault_key_passphrase), "Mật khẩu vault (DG_VAULT_KEY_PASSPHRASE)",
                     confirm=True)
    if any(p for p in vault_dir.glob("*.pem") if not p.name.endswith(".pub.pem")):
        try:   # khoá cũ phải mở được bằng CÙNG mật khẩu, nếu không backend sẽ không nạp được vault
            vlt.Vault(vault_dir, pw)
        except vlt.VaultError as e:
            raise KeyToolError("Vault đã có khoá mà mật khẩu này không mở được: dùng đúng mật khẩu cũ") from e
    kid = vlt.generate_key(vault_dir, pw)
    print(f"Đã tạo khoá vault keyId={kid} trong {vault_dir}")
    print("Sao lưu thư mục này (USB). Mất khoá vault và recovery = mất toàn bộ bằng chứng đã công bố.")
    return kid


def _install_recovery_pub(settings: Settings, pub_file: Path) -> Path:
    pub = crypto.load_public_key(pub_file)
    kid = vlt.key_id_of(pub)
    if kid in _pub_ids(Path(settings.vault_dir)) and any(Path(settings.vault_dir).glob(f"{kid}.pem")):
        raise KeyToolError("Khoá recovery trùng khoá vault: recovery phải là cặp khoá khác")
    dest_dir = Path(settings.vault_dir) / RECOVERY_SUBDIR
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest = dest_dir / f"{kid}.pub.pem"
    shutil.copyfile(pub_file, dest)
    print(f"Khoá recovery keyId={kid}: đã chép khoá CÔNG KHAI vào {dest}")
    print(f"Thêm vào backend/.env:  DG_RECOVERY_PUB_PATH={dest.as_posix()}")
    return dest


def new_recovery(settings: Settings, out: Path) -> Path:
    out = Path(out)
    if _inside_repo(out):
        raise KeyToolError("Khoá riêng recovery phải nằm NGOÀI repo (USB hoặc thư mục riêng), không đặt trong repo")
    if out.anchor and not Path(out.anchor).exists():
        raise KeyToolError(f"Không có ổ {out.anchor} (USB chưa cắm?). Cắm USB rồi dùng đúng ký tự ổ của nó")
    _require_safe_vault_dir(Path(settings.vault_dir))
    pw = _passphrase(os.environ.get("DG_RECOVERY_KEY_PASSPHRASE"),
                     "Mật khẩu recovery (KHÁC mật khẩu vault)", confirm=True)
    if pw == secret_value(settings.vault_key_passphrase):
        raise KeyToolError("Mật khẩu recovery phải khác mật khẩu vault")
    kid = vlt.generate_key(out, pw)
    print(f"Đã tạo khoá recovery keyId={kid}; khoá riêng ở {out / (kid + '.pem')} (giữ offline, không chép vào máy demo)")
    return _install_recovery_pub(settings, out / f"{kid}.pub.pem")


def import_recovery(settings: Settings, pub: Path) -> Path:
    pub = Path(pub)
    if not pub.name.endswith(".pub.pem"):
        raise KeyToolError("Chỉ nhận tệp khoá công khai <keyId>.pub.pem")
    _require_safe_vault_dir(Path(settings.vault_dir))
    return _install_recovery_pub(settings, pub)


def list_keys(settings: Settings) -> None:
    vault_dir = Path(settings.vault_dir)
    priv = {p.name.removesuffix(".pem") for p in vault_dir.glob("*.pem") if not p.name.endswith(".pub.pem")} \
        if vault_dir.is_dir() else set()
    print(f"Vault: {vault_dir}")
    for kid in sorted(priv):
        print(f"  keyId={kid}  (khoá riêng có mặt)")
    if not priv:
        print("  (chưa có khoá: chạy new-vault)")
    rec = _pub_ids(vault_dir / RECOVERY_SUBDIR)
    print(f"Recovery (chỉ khoá công khai): {', '.join(rec) if rec else '(chưa có: chạy new-recovery)'}")
    cfg = settings.recovery_pub_path
    print(f"DG_RECOVERY_PUB_PATH: {cfg if cfg else '(chưa đặt)'}")


def check(settings: Settings) -> bool:
    ok = True

    def line(good: bool, text: str) -> None:
        nonlocal ok
        ok = ok and good
        print(f"  {'OK ' if good else 'LỖI'} {text}")

    pw = secret_value(settings.vault_key_passphrase)
    try:
        v = vlt.Vault(settings.vault_dir, pw or "")
        line(True, f"nạp vault: {len(v.key_ids)} khoá, khoá dùng cho gói mới keyId={v.active_key_id}")
    except vlt.VaultError as e:
        line(False, f"nạp vault: {e}")
        return False
    rec = settings.recovery_pub_path
    recipients = None
    if rec is None:
        line(settings.chain_id == 31337, "DG_RECOVERY_PUB_PATH chưa đặt"
             + (" (được phép trên 31337)" if settings.chain_id == 31337 else ": BẮT BUỘC ngoài 31337 (§D.5)"))
    else:
        try:
            recipients = v.recipients(rec)
            line(len(recipients) == 2, f"khoá recovery keyId={vlt.key_id_of(crypto.load_public_key(rec))}"
                 + ("" if len(recipients) == 2 else " TRÙNG khoá vault"))
        except (OSError, ValueError, TypeError) as e:
            line(False, f"đọc khoá recovery {rec}: {type(e).__name__}")
    aes = crypto.generate_aes_key()
    wrapped = {kid: crypto.wrap_key(aes, pub) for kid, pub in (recipients or v.recipients()).items()}
    try:
        line(v.unwrap_aes_key(wrapped) == aes, "bọc rồi mở khoá AES bằng vault")
    except (vlt.VaultError, crypto.DecryptionError) as e:
        line(False, f"bọc rồi mở khoá AES: {e}")
    return ok


def main(argv: Optional[list[str]] = None, settings: Optional[Settings] = None) -> int:
    ap = argparse.ArgumentParser(description="Khoá RSA vault cho gói bằng chứng (§D.5)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("new-vault")
    p.add_argument("--if-missing", action="store_true", help="Đã có khoá thì không tạo thêm")
    p = sub.add_parser("new-recovery")
    p.add_argument("--out", required=True, type=Path, help="Thư mục NGOÀI repo cho khoá riêng recovery")
    p = sub.add_parser("import-recovery")
    p.add_argument("--pub", required=True, type=Path)
    sub.add_parser("list")
    sub.add_parser("check")
    args = ap.parse_args(argv)
    settings = settings or Settings()
    try:
        if args.cmd == "new-vault":
            new_vault(settings, if_missing=args.if_missing)
        elif args.cmd == "new-recovery":
            new_recovery(settings, args.out)
        elif args.cmd == "import-recovery":
            import_recovery(settings, args.pub)
        elif args.cmd == "list":
            list_keys(settings)
        else:
            good = check(settings)
            print("Vault sẵn sàng" if good else "Vault CHƯA sẵn sàng")
            return 0 if good else 1
    except KeyToolError as e:
        print(f"LỖI: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    raise SystemExit(main())
