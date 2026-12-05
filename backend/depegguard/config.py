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
    # Để trống thì lấy từ nhật ký Ignition (ignition/deployments/chain-<id>/deployed_addresses.json)
    registry_address: Optional[str] = None
    certificate_address: Optional[str] = None

    database_url: str = f"sqlite:///{BACKEND_DIR / 'depegguard.db'}"

    # Origin của frontend (cùng origin với API, §D.3). Domain trong thông điệp SIWE suy ra từ đây.
    app_origin: str = "http://localhost:5173"
    extra_origins: list[str] = Field(default_factory=list)

    repo_root: Path = REPO_ROOT

    @property
    def allowed_origins(self) -> list[str]:
        return [self.app_origin.rstrip("/"), *(o.rstrip("/") for o in self.extra_origins)]

    @property
    def app_domain(self) -> str:
        """host[:port] của app_origin, dùng làm `domain` trong thông điệp SIWE."""
        return urlsplit(self.app_origin).netloc

    @property
    def cookie_secure(self) -> bool:
        return self.app_origin.startswith("https://")


@lru_cache
def get_settings() -> Settings:
    return Settings()
