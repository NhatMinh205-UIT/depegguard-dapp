from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from depegguard.api.deps import get_settings
from depegguard.config import Settings, secret_value
from depegguard.domain.constants import NETWORKS
from depegguard.infra import artifacts

router = APIRouter(tags=["config"])


class ConfigOut(BaseModel):
    chainId: int
    network: str
    explorer: Optional[str]
    registry: Optional[str]
    certificate: Optional[str]
    abiSha256: dict[str, str]
    ipfsGateway: Optional[str] = None   # có Pinata thật thì có: frontend dựng link <gateway><CID>


@router.get("/config", response_model=ConfigOut, summary="Cấu hình cho frontend: chain, địa chỉ, dấu ABI")
def get_config(settings: Settings = Depends(get_settings)) -> ConfigOut:
    """Không gọi RPC: frontend vẫn tải được cấu hình khi chuỗi tạm lỗi."""
    addrs = artifacts.resolve_addresses(settings.repo_root, settings.chain_id,
                                        settings.registry_address, settings.certificate_address)
    network, explorer = NETWORKS.get(settings.chain_id, (f"Chain {settings.chain_id}", None))
    return ConfigOut(
        chainId=settings.chain_id, network=network, explorer=explorer,
        registry=addrs[artifacts.REGISTRY],
        certificate=addrs[artifacts.CERTIFICATE],
        abiSha256={n: artifacts.abi_sha256(settings.repo_root, n) for n in (artifacts.REGISTRY, artifacts.CERTIFICATE)},
        ipfsGateway=settings.pinata_gateway if secret_value(settings.pinata_jwt) else None,
    )
