"""/api/operations: backend dựng giao dịch, ví trong phiên ký, backend kiểm tx hash (§E, §I.9).

Luồng frontend: POST /operations -> sendTransaction({to, data, value}) qua MetaMask -> POST /{id}/submit {txHash}
-> poll GET /{id} tới SUCCEEDED hoặc FAILED. Người dùng từ chối ký -> POST /{id}/cancel.
"""
from __future__ import annotations

from datetime import datetime
from typing import Annotated, Any, Literal, Optional, Union

from fastapi import APIRouter, Depends, Path, Query, Request
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from depegguard.api.deps import current_session, get_chain, get_db, get_settings, require_csrf, require_json
from depegguard.api.evidence import get_ipfs
from depegguard.config import Settings
from depegguard.infra.chain import Chain
from depegguard.services import operations as svc
from depegguard.store.models import AuthSession, Operation

router = APIRouter(prefix="/operations", tags=["operations"])

Ledger = Literal["registry", "certificate"]
RoleName = Literal["PUBLISHER_ROLE", "VERIFIER_ROLE", "MINTER_ROLE"]


class _In(BaseModel):
    model_config = ConfigDict(extra="forbid")  # vd không nhận realizedDevBps từ client (DATA1)


class PublishIn(_In):
    kind: Literal["publish"]
    localId: int = Field(ge=0, description="Dòng trong sample_data/alerts.json")
    evidenceCid: Optional[str] = Field(
        default=None, min_length=1, max_length=100,
        description="Bỏ trống: backend lấy CID manifest từ gói bằng chứng đã ghim (POST /api/evidence/bundles). "
                    "Gửi kèm thì phải trùng CID của gói. Chỉ chain dev (31337) mới nhận CID khi chưa có gói")


class AttestIn(_In):
    kind: Literal["attest"]
    alertId: int = Field(ge=1, description="realizedDevBps backend tự lấy từ alerts.json (DATA1)")


class MintIn(_In):
    kind: Literal["mint"]
    alertId: int = Field(ge=1, description="Người nhận = publisher của cảnh báo (NC8); tokenURI backend dựng")


class TransferIn(_In):
    kind: Literal["transfer"]
    tokenId: int = Field(ge=1)
    to: str = Field(description="Ví nhận NFT")


class RoleIn(_In):
    kind: Literal["grantRole", "revokeRole"]
    contract: Ledger
    role: RoleName
    account: str


class RenounceIn(_In):
    kind: Literal["renounceRole"]
    contract: Ledger
    role: RoleName


OperationIn = Annotated[Union[PublishIn, AttestIn, MintIn, TransferIn, RoleIn, RenounceIn],
                        Field(discriminator="kind")]


class PreparedOut(BaseModel):
    opId: int
    kind: str
    status: str
    to: str = Field(description="Gửi nguyên văn cho sendTransaction")
    data: str = Field(description="Calldata do backend dựng; gửi nguyên văn")
    value: str = "0"
    chainId: int
    from_: str = Field(alias="from", description="Ví phải ký (= ví trong phiên)")
    expiresAt: datetime
    preview: dict[str, Any] = Field(description="Giải thích cho người dùng trước khi ký (vd kết quả dự kiến)")

    model_config = ConfigDict(populate_by_name=True)


class OperationOut(BaseModel):
    opId: int
    kind: str
    status: Literal["PREPARED", "SUBMITTED", "CONFIRMING", "SUCCEEDED", "FAILED", "CANCELLED", "EXPIRED", "STALE"]
    contract: str
    to: str
    data: str
    value: str
    chainId: int
    params: dict[str, Any]
    txHash: Optional[str] = None
    txUrl: Optional[str] = None
    blockNumber: Optional[int] = None
    confirmations: Optional[int] = None
    requiredConfirmations: int
    result: Optional[dict[str, Any]] = None
    error: Optional[str] = None
    createdAt: datetime
    expiresAt: datetime
    updatedAt: datetime


class SubmitIn(_In):
    txHash: str = Field(description="Hash MetaMask trả về (hoặc hash mới khi tăng tốc giao dịch)")


def _out(op: Operation, chain: Chain, settings: Settings) -> OperationOut:
    return OperationOut(
        opId=op.id, kind=op.kind, status=op.status, contract=op.contract, to=op.expected_to, data=op.expected_data,
        value=op.expected_value, chainId=op.chain_id, params=op.params, txHash=op.tx_hash,
        txUrl=chain.tx_url(op.tx_hash) if op.tx_hash else None, blockNumber=op.block_number,
        confirmations=op.confirmations, requiredConfirmations=settings.required_confirmations, result=op.result,
        error=op.error, createdAt=op.created_at, expiresAt=op.expires_at, updatedAt=op.updated_at)


ERRORS = {400: {"description": "Không hợp lệ hoặc contract sẽ từ chối (preflight), kèm `reason`"},
          401: {"description": "Chưa đăng nhập"}, 403: {"description": "Thiếu role / CSRF / Origin"},
          404: {"description": "Không có (hoặc không phải của ví này)"},
          409: {"description": "Trùng nghiệp vụ, đã có kết quả, sai trạng thái; publish: chưa có gói bằng chứng, "
                                "CID khác CID của gói, hoặc manifest không khớp dòng mẫu (EV3)"},
          422: {"description": "Manifest gói bằng chứng không phải JSON"},
          502: {"description": "IPFS lỗi: không tải được manifest gói bằng chứng (EV1) hoặc không ghim được metadata NFT"},
          503: {"description": "RPC lỗi (fail-closed) hoặc chưa cấu hình IPFS (tokenURI, kiểm manifest)"}}


@router.post("", response_model=PreparedOut, response_model_by_alias=True, responses=ERRORS,
             dependencies=[Depends(require_json)], summary="Dựng giao dịch cho ví trong phiên ký")
def post_operation(body: OperationIn, request: Request, sess: AuthSession = Depends(require_csrf),
                   db: Session = Depends(get_db), chain: Chain = Depends(get_chain),
                   settings: Settings = Depends(get_settings)) -> PreparedOut:
    pinner = getattr(request.app.state, "metadata_pinner", None)
    op, preview = svc.prepare(db, chain, settings, sess, body.model_dump(), pinner=pinner,
                              ipfs=lambda: get_ipfs(request, settings))
    return PreparedOut(opId=op.id, kind=op.kind, status=op.status, to=op.expected_to, data=op.expected_data,
                       value=op.expected_value, chainId=op.chain_id, from_=op.session_address,
                       expiresAt=op.expires_at, preview=preview)


@router.post("/{op_id}/submit", response_model=OperationOut, responses=ERRORS, dependencies=[Depends(require_json)],
             summary="Gửi tx hash; backend kiểm theo §E.3 rồi trả trạng thái")
def post_submit(body: SubmitIn, op_id: int = Path(ge=1), sess: AuthSession = Depends(require_csrf),
                db: Session = Depends(get_db), chain: Chain = Depends(get_chain),
                settings: Settings = Depends(get_settings)) -> OperationOut:
    op = svc.get_owned(db, op_id, sess)
    return _out(svc.submit(db, chain, settings, op, body.txHash), chain, settings)


@router.post("/{op_id}/cancel", response_model=OperationOut, responses=ERRORS,
             summary="Người dùng từ chối ký: huỷ operation chưa có tx hash")
def post_cancel(op_id: int = Path(ge=1), sess: AuthSession = Depends(require_csrf), db: Session = Depends(get_db),
                chain: Chain = Depends(get_chain), settings: Settings = Depends(get_settings)) -> OperationOut:
    op = svc.get_owned(db, op_id, sess)
    return _out(svc.cancel(db, op), chain, settings)


@router.get("/{op_id}", response_model=OperationOut, responses=ERRORS,
            summary="Trạng thái operation (mỗi lần gọi backend đối soát lại với chuỗi)")
def get_operation(op_id: int = Path(ge=1), sess: AuthSession = Depends(current_session),
                  db: Session = Depends(get_db), chain: Chain = Depends(get_chain),
                  settings: Settings = Depends(get_settings)) -> OperationOut:
    op = svc.get_owned(db, op_id, sess)
    return _out(svc.refresh(db, chain, settings, op), chain, settings)


@router.get("", response_model=list[OperationOut], summary="Operation của ví đang đăng nhập, mới trước")
def list_operations(mine: int = Query(1, description="Luôn là operation của ví trong phiên"),
                    sess: AuthSession = Depends(current_session), db: Session = Depends(get_db),
                    chain: Chain = Depends(get_chain), settings: Settings = Depends(get_settings)) -> list[OperationOut]:
    return [_out(op, chain, settings) for op in svc.list_mine(db, sess)]
