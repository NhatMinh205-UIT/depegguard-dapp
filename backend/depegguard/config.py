"""Cấu hình backend, đọc từ biến môi trường tiền tố DG_ (hoặc backend/.env).

Dùng tiền tố riêng để không đụng .env của Flask cũ (RPC_URL của Flask đang trỏ Sepolia).
Mặc định chạy với Hardhat node local (chain 31337).
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Optional
from urllib.parse import urlsplit

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = BACKEND_DIR.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="DG_", env_file=BACKEND_DIR / ".env", extra="ignore")

    chain_id: int = 31337
    rpc_url: str = "http://127.0.0.1:8545"
    rpc_timeout_s: float = 10.0
    # RPC riêng để đọc event (eth_getLogs). Alchemy miễn phí chỉ cho 10 block/lần; trống thì Sepolia dùng publicnode
    logs_rpc_url: Optional[str] = None
    # Để trống thì lấy từ nhật ký Ignition (ignition/deployments/chain-<id>/deployed_addresses.json)
    registry_address: Optional[str] = None
    certificate_address: Optional[str] = None

    database_url: str = f"sqlite:///{BACKEND_DIR / 'depegguard.db'}"

    # Origin của frontend (cùng origin với API, §D.3). Domain trong thông điệp SIWE suy ra từ đây.
    app_origin: str = "http://localhost:5173"
    extra_origins: list[str] = Field(default_factory=list)

    # SIWE + phiên (§D.2, §D.3)
    auth_nonce_ttl_s: int = 5 * 60            # thông điệp hết hạn sau 5 phút
    session_ttl_s: int = 8 * 3600             # phiên tối đa 8 giờ
    session_idle_s: int = 30 * 60             # không thao tác 30 phút thì hết phiên
    auth_max_pending_nonces: int = 5          # mỗi (địa chỉ, chain) tối đa 5 thông điệp chưa dùng
    auth_nonce_per_minute: int = 20           # mỗi IP tối đa 20 lần xin thông điệp / phút

    # Operation (§E.2, §E.5). Số xác nhận để coi là SUCCEEDED: để trống thì 1 trên Hardhat node, 3 trên mạng khác
    confirmations: Optional[int] = None
    operation_ttl_s: int = 15 * 60            # PREPARED quá 15 phút chưa có txHash -> EXPIRED
    operation_stale_s: int = 30 * 60          # SUBMITTED quá 30 phút chưa vào block -> STALE (vẫn đối soát tiếp)
    # Publish phải lấy CID từ gói bằng chứng đã ghim (§F.3 bước 2). Trống: bắt buộc trên mọi chain trừ Hardhat 31337.
    # Chỉ đặt false cho test vòng đời operation; trên Sepolia để trống.
    evidence_bundle_required: Optional[bool] = None

    repo_root: Path = REPO_ROOT
    # Bản build của frontend (cd frontend && npm run build). Có thì backend phục vụ luôn ở "/" (cùng origin, §D.3)
    frontend_dist: Path = REPO_ROOT / "frontend" / "dist"

    # Khoá riêng của backend, dùng để mã hoá gói mới (§G.2). Nếu có recovery_pub_path thì khoá này chỉ dùng cho gói mới;
    vault_dir: Path = REPO_ROOT / "secrets" / "vault"
    vault_key_passphrase: Optional[str] = None
    recovery_pub_path: Optional[Path] = None
    pinata_jwt: Optional[str] = None
    pinata_gateway: str = "https://gateway.pinata.cloud/ipfs/"
    fallback_gateways: list[str] = ["https://ipfs.io/ipfs/", "https://dweb.link/ipfs/"]

    @property
    def allowed_origins(self) -> list[str]:
        return [self.app_origin.rstrip("/"), *(o.rstrip("/") for o in self.extra_origins)]

    @property
    def app_domain(self) -> str:
        """host[:port] của app_origin, dùng làm `domain` trong thông điệp SIWE."""
        return urlsplit(self.app_origin).netloc

    @property
    def required_confirmations(self) -> int:
        if self.confirmations is not None:
            return max(1, self.confirmations)
        return 1 if self.chain_id == 31337 else 3

    @property
    def require_evidence_bundle(self) -> bool:
        if self.evidence_bundle_required is not None:
            return self.evidence_bundle_required
        return self.chain_id != 31337

    @property
    def cookie_secure(self) -> bool:
        return self.app_origin.startswith("https://")


@lru_cache
def get_settings() -> Settings:
    return Settings()
