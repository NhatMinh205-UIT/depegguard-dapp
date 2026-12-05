"""App FastAPI. Chạy (trong backend/):  uvicorn depegguard.main:app --reload --port 8000
Tài liệu API tự sinh: http://127.0.0.1:8000/api/docs
"""
from __future__ import annotations

from contextlib import asynccontextmanager
from typing import Optional

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from depegguard.api import alerts, auth, config
from depegguard.config import Settings, get_settings
from depegguard.infra.chain import Chain, ChainUnavailable, ContractRevert
from depegguard.store.db import make_engine, make_sessionmaker


@asynccontextmanager
async def _lifespan(app: FastAPI):
    yield
    app.state.engine.dispose()  # đóng kết nối SQLite khi tắt app


def create_app(settings: Optional[Settings] = None, *, chain: Optional[Chain] = None) -> FastAPI:
    settings = settings or get_settings()
    app = FastAPI(title="DepegGuard API", version="0.1.0", docs_url="/api/docs", redoc_url=None,
                  openapi_url="/api/openapi.json", lifespan=_lifespan)
    engine = make_engine(settings.database_url)
    app.state.settings = settings
    app.state.engine = engine
    app.state.sessionmaker = make_sessionmaker(engine)
    app.state.chain = chain  # None: tạo từ cấu hình ở request đầu tiên

    @app.exception_handler(ChainUnavailable)
    async def _chain_down(_req: Request, exc: ChainUnavailable):  # fail-closed (§B.1)
        return JSONResponse(status_code=503, content={"detail": str(exc)})

    @app.exception_handler(ContractRevert)
    async def _revert(_req: Request, exc: ContractRevert):
        return JSONResponse(status_code=400, content={"detail": f"Contract từ chối: {exc.reason}"})

    for r in (config.router, alerts.router, auth.router):
        app.include_router(r, prefix="/api")
    return app


app = create_app()
