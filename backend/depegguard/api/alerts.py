"""Đọc cảnh báo trên Registry (chuỗi là nguồn sự thật, §B.1). Không cần đăng nhập."""
from __future__ import annotations

from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Path, Query
from pydantic import BaseModel

from depegguard.api.deps import get_chain
from depegguard.domain.constants import COINS, DIRECTIONS, OUTCOMES
from depegguard.infra.chain import Chain, ContractRevert

router = APIRouter(tags=["alerts"])

Coin = Literal["DAI", "USDC", "USDT", "USDe", "UST"]
assert set(Coin.__args__) == set(COINS)


class AlertOut(BaseModel):
    id: int
    coin: str
    predTs: int
    horizonH: int
    dir: Literal["Down", "Up"]
    scoreE9: int
    thetaE9: int
    devSignedBps: int
    evidenceCid: str
    outcome: Literal["Pending", "ConfirmedDepeg", "NoDepeg"]
    realizedDevBps: int
    publisher: str
    certificateTokenId: Optional[int] = None  # 0 = chưa cấp; null = chưa cấu hình Certificate


def _alert_fields(chain: Chain) -> list[str]:
    fn = next(i for i in chain.registry.abi if i.get("type") == "function" and i.get("name") == "getAlert")
    return [c["name"] for c in fn["outputs"][0]["components"]]


def _read_alert(chain: Chain, alert_id: int) -> AlertOut:
    reg = chain.require_registry()
    raw = chain.call(reg.functions.getAlert, alert_id)
    a = dict(zip(_alert_fields(chain), raw))
    token = chain.call(chain.certificate.functions.certificateOf, alert_id) if chain.certificate is not None else None
    return AlertOut(
        id=alert_id, coin=a["coin"], predTs=a["predTs"], horizonH=a["horizonH"], dir=DIRECTIONS[a["dir"]],
        scoreE9=a["scoreE9"], thetaE9=a["thetaE9"], devSignedBps=a["devSignedBps"], evidenceCid=a["evidenceCid"],
        outcome=OUTCOMES[a["outcome"]], realizedDevBps=a["realizedDevBps"], publisher=a["publisher"],
        certificateTokenId=token,
    )


@router.get("/alerts", response_model=list[AlertOut], summary="Danh sách cảnh báo on-chain, lọc theo coin")
def list_alerts(coin: Optional[Coin] = Query(None, description="Bỏ trống để lấy mọi coin"),
                chain: Chain = Depends(get_chain)) -> list[AlertOut]:
    reg = chain.require_registry()
    ids: list[int] = []
    for c in ([coin] if coin else COINS):
        ids.extend(chain.call(reg.functions.getAlertsByCoin, c))
    return [_read_alert(chain, i) for i in sorted(ids)]


@router.get("/alerts/{alert_id}", response_model=AlertOut, summary="Một cảnh báo theo id (bắt đầu từ 1)",
            responses={404: {"description": "Không có cảnh báo này"}})
def get_alert(alert_id: int = Path(ge=1), chain: Chain = Depends(get_chain)) -> AlertOut:
    try:
        return _read_alert(chain, alert_id)
    except ContractRevert as e:
        if "khong ton tai" in e.reason:
            raise HTTPException(404, f"Không có cảnh báo #{alert_id}") from e
        raise
