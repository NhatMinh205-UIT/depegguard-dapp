"""Đọc và xác thực NFT chứng nhận (T3, §I.9). Không cần đăng nhập: ai cũng kiểm được chứng nhận."""
from __future__ import annotations

from typing import Any, Optional

from fastapi import APIRouter, Depends, HTTPException, Path
from pydantic import BaseModel

from depegguard.api.deps import get_chain
from depegguard.infra.chain import Chain
from depegguard.services import nft_view as svc

router = APIRouter(tags=["certificates"])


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
def list_certificates(chain: Chain = Depends(get_chain)) -> list[dict]:
    return svc.list_certificates(chain)


@router.get("/certificates/{token_id}", response_model=CertificateOut, responses={404: {"description": "Không có NFT này"}},
            summary="Xác thực một NFT: verifyCertificate, ownerOf, tokenURI, đối chiếu Registry và metadata")
def get_certificate(token_id: int = Path(ge=1), chain: Chain = Depends(get_chain)) -> dict:
    try:
        return svc.read_certificate(chain, token_id)
    except svc.NotFound as e:
        raise HTTPException(404, str(e)) from e
