"""Đọc và xác thực NFT chứng nhận (T3, §I.9). Không cần đăng nhập: ai cũng kiểm được chứng nhận."""
from __future__ import annotations

from typing import Any, Optional

from fastapi import APIRouter, Depends, HTTPException, Path, Request
from pydantic import BaseModel

from depegguard.api.deps import get_chain, get_settings
from depegguard.api.evidence import ipfs_of
from depegguard.config import Settings
from depegguard.infra.chain import Chain
from depegguard.infra.ipfs import IpfsClient, IpfsError
from depegguard.services import nft_view as svc

router = APIRouter(tags=["certificates"])


def optional_ipfs(request: Request, settings: Settings = Depends(get_settings)) -> Optional[IpfsClient]:
    """IpfsClient để tải metadata `ipfs://` khi xác thực. Chưa cấu hình IPFS (vd Sepolia thiếu JWT) thì None:
    trang xác thực là công khai, không được 503 chỉ vì thiếu IPFS; khi đó chỉ trả link, không đối chiếu."""
    try:
        return ipfs_of(request.app, settings)
    except IpfsError:
        return None


class CertificateOut(BaseModel):
    tokenId: int
    alertId: int
    coin: str
    horizonH: int
    dir: str
    realizedDevBps: int
    evidenceCid: str
    publisher: str
    owner: str
    issuer: str
    issuedAt: str
    transferred: bool
    tokenURI: str
    metadata: Optional[dict[str, Any]]
    metadataUrl: Optional[str]
    checks: dict[str, bool]
    verified: bool


@router.get("/certificates", response_model=list[CertificateOut], summary="Mọi NFT chứng nhận đã cấp, kèm kết quả xác thực")
def list_certificates(chain: Chain = Depends(get_chain), ipfs: Optional[IpfsClient] = Depends(optional_ipfs)) -> list[dict]:
    return svc.list_certificates(chain, ipfs)


@router.get("/certificates/{token_id}", response_model=CertificateOut, responses={404: {"description": "Không có NFT này"}},
            summary="Xác thực một NFT: verifyCertificate, ownerOf, tokenURI, đối chiếu Registry và metadata")
def get_certificate(token_id: int = Path(ge=1), chain: Chain = Depends(get_chain),
                    ipfs: Optional[IpfsClient] = Depends(optional_ipfs)) -> dict:
    try:
        return svc.read_certificate(chain, token_id, ipfs=ipfs)
    except svc.NotFound as e:
        raise HTTPException(404, str(e)) from e
