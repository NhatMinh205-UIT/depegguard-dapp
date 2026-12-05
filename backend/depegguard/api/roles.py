from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from web3 import Web3

from depegguard.api.deps import get_chain
from depegguard.infra.chain import Chain
from depegguard.services import roles as svc

router = APIRouter(tags=["roles"])


class RoleOut(BaseModel):
    name: str
    short: str
    id: str
    idNote: str
    can: str
    admin: Optional[str]
    members: list[str]


class LedgerOut(BaseModel):
    contract: str
    title: str
    address: Optional[str]
    roles: list[RoleOut]


class MatrixRow(BaseModel):
    action: str
    where: str
    allowed: list[bool]


class RolesOut(BaseModel):
    ledgers: list[LedgerOut]
    matrix: dict


class LookupOut(BaseModel):
    address: str
    roles: dict[str, Optional[bool]]


@router.get("/roles", response_model=RolesOut, summary="Hai sổ quyền (Registry, Certificate): ai giữ role nào + ma trận")
def get_roles(chain: Chain = Depends(get_chain)) -> dict:
    return {"ledgers": svc.ledgers(chain), "matrix": svc.matrix()}


@router.get("/roles/{address}", response_model=LookupOut, summary="Tra cứu một ví giữ role nào (hasRole on-chain)")
def lookup(address: str, chain: Chain = Depends(get_chain)) -> dict:
    if not Web3.is_address(address):
        raise HTTPException(400, "Không phải địa chỉ Ethereum hợp lệ (0x + 40 ký tự hex)")
    addr = Web3.to_checksum_address(address)
    return {"address": addr, "roles": svc.lookup(chain, addr)}
