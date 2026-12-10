"""Đọc cảnh báo trên Registry (chuỗi là nguồn sự thật, §B.1) và 14 dòng mẫu. Không cần đăng nhập."""
from __future__ import annotations

from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Path, Query
from pydantic import BaseModel

from depegguard.api.deps import get_chain
from depegguard.domain.constants import COINS
from depegguard.infra.chain import Chain, ContractRevert
from depegguard.services import alerts as svc

router = APIRouter(tags=["alerts"])

Coin = Literal["DAI", "USDC", "USDT", "USDe", "UST"]
Outcome = Literal["Pending", "ConfirmedDepeg", "NoDepeg"]
assert set(Coin.__args__) == set(COINS)


class AlertOut(BaseModel):
    id: int
    coin: str
    predTs: int
    predTsUtc: str
    horizonH: int
    dir: Literal["Down", "Up"]
    scoreE9: int
    thetaE9: int
    devSignedBps: int
    evidenceCid: str
    outcome: Outcome
    realizedDevBps: int
    publisher: str
    certificateTokenId: Optional[int] = None  # 0 = chưa cấp; null = chưa cấu hình Certificate
    localId: Optional[int] = None             # dòng tương ứng trong alerts.json (nếu khớp)
    event: Optional[str] = None


class SampleOut(BaseModel):
    localId: int
    event: str
    coin: str
    predTs: int
    predTsUtc: str
    offsetHoursBeforeOnset: Optional[int] = None
    horizonH: int
    dir: Literal["Down", "Up"]
    scoreE9: int
    thetaE9: int
    devSignedBps: int
    realizedDevBps: int
    expectedOutcome: Outcome
    topFeature: Optional[str] = None
    shapFigure: Optional[str] = None
    alertId: Optional[int] = None     # đã công bố trên Registry hiện tại thì là id cảnh báo
    outcome: Optional[Outcome] = None


@router.get("/alerts", response_model=list[AlertOut], summary="Danh sách cảnh báo on-chain, lọc theo coin")
def list_alerts(coin: Optional[Coin] = Query(None, description="Bỏ trống để lấy mọi coin"),
                chain: Chain = Depends(get_chain)) -> list[dict]:
    return svc.list_alerts(chain, coin)


@router.get("/alerts/{alert_id}", response_model=AlertOut, summary="Một cảnh báo theo id (bắt đầu từ 1)",
            responses={404: {"description": "Không có cảnh báo này"}})
def get_alert(alert_id: int = Path(ge=1), chain: Chain = Depends(get_chain)) -> dict:
    try:
        return svc.read_alert(chain, alert_id)
    except ContractRevert as e:
        if "khong ton tai" in e.reason:
            raise HTTPException(404, f"Không có cảnh báo #{alert_id}") from e
        raise


@router.get("/samples", response_model=list[SampleOut],
            summary="14 dòng alerts.json (dữ liệu ML đóng băng) + đã công bố trên Registry hiện tại chưa")
def list_samples(chain: Chain = Depends(get_chain)) -> list[dict]:
    return svc.samples_with_status(chain)
