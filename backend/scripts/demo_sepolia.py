"""Bật máy demo trên Sepolia cho buổi E2E và demo: build frontend, nâng DB riêng, chạy backend phục vụ cả trang ở MỘT cổng.

Mục đích: nhóm họp online, mỗi người mở cùng một link https (tunnel tới máy Minh) và ký bằng MetaMask trên máy mình.
Backend phải chạy ở máy Minh vì chỉ ở đây có vault, JWT Pinata, DB; không chép những thứ này sang máy khác.

KHÔNG sửa backend/.env. Chỉ ghi đè cho tiến trình này (biến môi trường thắng .env):
  DG_CHAIN_ID=11155111, DG_RPC_URL (giữ của .env nếu đã trỏ Sepolia, không thì RPC công khai đủ lịch sử),
  DG_APP_ORIGIN=<địa chỉ tunnel> (Origin/CSRF, domain SIWE, cookie Secure khi https),
  DG_DATABASE_URL=backend/depegguard-sepolia.db (DB riêng, không lẫn operation/phiên của Hardhat local).
Vault, mật khẩu vault, recovery, JWT và gateway Pinata vẫn đọc từ backend/.env như cũ.

Cách dùng (ở gốc repo, hai cửa sổ terminal):
  1) cloudflared tunnel --url http://localhost:8000
     -> chép địa chỉ https://<tên-ngẫu-nhiên>.trycloudflare.com nó in ra (mỗi lần bật tunnel ra địa chỉ mới)
  2) .venv/Scripts/python backend/scripts/demo_sepolia.py --origin https://<tên-ngẫu-nhiên>.trycloudflare.com --check
     -> gửi link đó cho nhóm. Ctrl+C ở cả hai cửa sổ để tắt.
Thử một mình trên máy, không tunnel: --origin http://localhost:8000
"""
from __future__ import annotations

import argparse
import importlib.util
import os
import subprocess
import sys
from pathlib import Path
from urllib.parse import urlsplit

BACKEND = Path(__file__).resolve().parents[1]
REPO = BACKEND.parent
sys.path.insert(0, str(BACKEND))

from depegguard.config import Settings  # noqa: E402
from depegguard.infra.chain import PUBLIC_LOG_RPC  # noqa: E402

_spec = importlib.util.spec_from_file_location("check_evidence", BACKEND / "scripts" / "check_evidence.py")
check_evidence = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(check_evidence)

NET = check_evidence.NETWORKS["sepolia"]
CHAIN_ID = NET["chainId"]
DEMO_DB = BACKEND / "depegguard-sepolia.db"
LOCAL_HOSTS = {"localhost", "127.0.0.1"}


class DemoError(Exception):
    pass


def check_origin(origin: str) -> str:
    """Origin trình duyệt sẽ gửi: https://host[:port] (tunnel) hoặc http://localhost[:port] (thử một mình).
    Không được có đường dẫn: backend so Origin bằng chuỗi, thừa '/abc' là mọi lệnh ghi bị 403."""
    o = origin.strip().rstrip("/")
    u = urlsplit(o)
    if u.scheme not in ("http", "https") or not u.hostname:
        raise DemoError(f"--origin phải dạng https://ten.trycloudflare.com, nhận được {origin!r}")
    if u.path or u.query or u.fragment:
        raise DemoError("--origin chỉ gồm scheme + host (+ cổng), không kèm đường dẫn: chép đúng dòng https://… cloudflared in")
    if u.scheme == "http" and u.hostname not in LOCAL_HOSTS:
        raise DemoError("Địa chỉ ngoài máy phải là https (MetaMask và cookie Secure cần https); http chỉ dùng cho localhost")
    return o


def pick_rpc(rpc_arg: str | None, env_rpc: str, is_sepolia=check_evidence._rpc_is) -> str:
    """--rpc-url, rồi DG_RPC_URL của .env nếu đúng Sepolia, không thì RPC công khai đầu tiên (Tenderly, đủ lịch sử)."""
    if rpc_arg:
        if not is_sepolia(rpc_arg, CHAIN_ID):
            raise DemoError("--rpc-url không trả lời hoặc không phải Sepolia")
        return rpc_arg
    if env_rpc and is_sepolia(env_rpc, CHAIN_ID):
        return env_rpc
    return PUBLIC_LOG_RPC[CHAIN_ID][0]


def demo_env(base: dict, origin: str, rpc: str) -> dict:
    env = dict(base)
    env.update({"DG_CHAIN_ID": str(CHAIN_ID), "DG_RPC_URL": rpc, "DG_APP_ORIGIN": origin,
                "DG_DATABASE_URL": f"sqlite:///{DEMO_DB.as_posix()}", "PYTHONIOENCODING": "utf-8",
                # Giao diện đọc chain lúc build (frontend/src/lib/wagmi.ts); thiếu biến này thì build ra Hardhat 31337
                "VITE_CHAIN_ID": str(CHAIN_ID)})
    return env


def check_addresses(s: Settings) -> None:
    """.env đặt cứng địa chỉ contract (thường là địa chỉ Hardhat local) thì sẽ đè nhật ký Ignition Sepolia: dừng."""
    for field, want in (("registry_address", NET["registry"]), ("certificate_address", NET["certificate"])):
        got = getattr(s, field)
        if got and got.lower() != want.lower():
            raise DemoError(f"backend/.env đặt DG_{field.upper()}={got}, khác contract Sepolia {want}. "
                            "Xoá dòng đó (backend tự lấy địa chỉ từ ignition/deployments/chain-11155111/)")


def run(cmd: list[str], cwd: Path, env: dict, what: str) -> None:
    print(f"- {what}", flush=True)
    r = subprocess.run(cmd, cwd=cwd, env=env, shell=(os.name == "nt" and cmd[0] == "npm"))
    if r.returncode != 0:
        raise DemoError(f"{what}: lỗi (mã {r.returncode})")


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--origin", required=True, help="địa chỉ https cloudflared in ra, hoặc http://localhost:8000")
    ap.add_argument("--port", type=int, default=8000, help="cổng backend (tunnel trỏ vào cổng này), mặc định 8000")
    ap.add_argument("--rpc-url", help="RPC Sepolia cho backend (mặc định DG_RPC_URL nếu trỏ Sepolia, không thì RPC công khai)")
    ap.add_argument("--check", action="store_true", help="chạy check_evidence --no-pin trước khi bật (chỉ đọc)")
    ap.add_argument("--skip-build", action="store_true", help="dùng frontend/dist đang có, không build lại")
    args = ap.parse_args()

    try:
        origin = check_origin(args.origin)
        base = Settings()                                     # backend/.env: vault, Pinata, có thể có DG_RPC_URL
        check_addresses(base)
        rpc = pick_rpc(args.rpc_url, base.rpc_url)
        env = demo_env(os.environ, origin, rpc)
        s = Settings(chain_id=CHAIN_ID, rpc_url=rpc, app_origin=origin)
        print(f"Demo Sepolia (chain {CHAIN_ID}) qua RPC {urlsplit(rpc).hostname}. Origin {origin}, "
              f"domain SIWE {s.app_domain}, cookie Secure {s.cookie_secure}. DB {DEMO_DB.name}.", flush=True)

        if not args.skip_build:
            run(["npm", "run", "build"], REPO / "frontend", env, "build frontend (backend phục vụ frontend/dist)")
        if not (REPO / "frontend" / "dist" / "index.html").is_file():
            raise DemoError("Không có frontend/dist/index.html: bỏ --skip-build để build")
        run([sys.executable, "-m", "alembic", "upgrade", "head"], BACKEND, env, f"nâng DB {DEMO_DB.name}")
        if args.check:
            run([sys.executable, str(BACKEND / "scripts" / "check_evidence.py"), "--network", "sepolia", "--no-pin"],
                REPO, env, "kiểm cấu hình Sepolia (chỉ đọc)")

        print(f"\nBackend bật ở http://127.0.0.1:{args.port}. Gửi nhóm link: {origin}\n"
              f"(MetaMask chọn mạng Sepolia. Ctrl+C để tắt.)\n", flush=True)
        try:
            return subprocess.run([sys.executable, "-m", "uvicorn", "depegguard.main:app", "--host", "127.0.0.1",
                                   "--port", str(args.port)], cwd=BACKEND, env=env).returncode
        except KeyboardInterrupt:
            return 0
    except DemoError as e:
        print(f"DỪNG: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
