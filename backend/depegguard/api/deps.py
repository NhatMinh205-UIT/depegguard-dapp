"""Dependency dùng chung cho router. Sau này thêm ở đây: current_session, require_csrf, require_role(contract, role)."""
from __future__ import annotations

from typing import Iterator

from fastapi import Request
from sqlalchemy.orm import Session

from depegguard.config import Settings
from depegguard.infra.chain import Chain


def get_settings(request: Request) -> Settings:
    return request.app.state.settings


def get_db(request: Request) -> Iterator[Session]:
    with request.app.state.sessionmaker() as db:
        yield db


def get_chain(request: Request) -> Chain:
    """Kết nối chuỗi dùng chung cả app; lần đầu kiểm RPC đúng chain cấu hình (fail-closed)."""
    state = request.app.state
    if state.chain is None:
        state.chain = Chain.from_settings(state.settings)
    if not getattr(state, "chain_checked", False):
        state.chain.check_chain_id()
        state.chain_checked = True
    return state.chain
