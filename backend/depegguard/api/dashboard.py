from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel

from depegguard.api.deps import get_chain
from depegguard.infra.chain import Chain
from depegguard.services import dashboard as svc

router = APIRouter(tags=["dashboard"])


class Provenance(BaseModel):
    onChain: Optional[dict[str, str]]
    frozen: dict[str, Optional[str]]
    match: bool


class DashboardOut(BaseModel):
    total: int
    pending: int
    confirmed: int
    noDepeg: int
    certificates: int
    byCoin: dict[str, int]
    provenance: Provenance
    transparency: list[dict]
    coverage: dict


class ActivityItem(BaseModel):
    kind: str          # publish | attest | mint
    alertId: int
    coin: Optional[str]
    outcome: Optional[str]
    detail: str
    block: int
    time: str
    txHash: str
    txUrl: Optional[str]


class ActivityOut(BaseModel):
    items: list[ActivityItem]
    contract: dict


@router.get("/dashboard", response_model=DashboardOut, summary="Số liệu tổng quan, provenance, minh bạch học thuật")
def get_dashboard(chain: Chain = Depends(get_chain)) -> dict:
    return svc.summary(chain)


@router.get("/activity", response_model=ActivityOut, summary="Hoạt động gần đây đọc từ event (chỉ để hiển thị)")
def get_activity(limit: int = Query(10, ge=1, le=50), chain: Chain = Depends(get_chain)) -> dict:
    return svc.activity(chain, limit)
