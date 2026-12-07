"""App FastAPI. Chạy (trong backend/):  uvicorn depegguard.main:app --reload --port 8000
Tài liệu API tự sinh: http://127.0.0.1:8000/api/docs
"""
from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path
from typing import Callable, Optional

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse

from depegguard.api import alerts, auth, certificates, config, dashboard, evidence, operations, roles
from depegguard.config import Settings, get_settings, secret_value
from depegguard.infra.chain import Chain, ChainUnavailable, ContractRevert
from depegguard.services.operations import OperationError
from depegguard.store.db import make_engine, make_sessionmaker

from depegguard.infra.ipfs import IpfsError
from depegguard.infra.vault import VaultError
from depegguard.services.evidence import EvidenceError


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

    @app.exception_handler(OperationError)
    async def _op_error(_req: Request, exc: OperationError):
        return JSONResponse(status_code=exc.status, content={"detail": exc.message, **exc.extra})
    
    @app.exception_handler(EvidenceError)
    async def _evidence_error(_req: Request, exc: EvidenceError):
        return JSONResponse(status_code=exc.status, content={"detail": str(exc)})

    @app.exception_handler(IpfsError)
    async def _ipfs_error(_req: Request, exc: IpfsError):
        return JSONResponse(status_code=503, content={"detail": f"IPFS chưa sẵn sàng: {exc}"})

    @app.exception_handler(VaultError)
    async def _vault_error(_req: Request, exc: VaultError):
        return JSONResponse(status_code=503, content={"detail": f"Vault chưa sẵn sàng: {exc}"})
    

    # Ghim metadata NFT lên IPFS khi mint (§F.5 bước 2, B2). None = chưa có Pinata: chain 31337 dùng data URI, mạng khác 503
    app.state.metadata_pinner = _metadata_pinner(app, settings)

    for r in (config.router, alerts.router, dashboard.router, roles.router, auth.router, operations.router, evidence.router, certificates.router):
        app.include_router(r, prefix="/api")
    _serve_frontend(app, settings.frontend_dist)
    return app


def _metadata_pinner(app: FastAPI, settings: Settings) -> Optional[Callable[[dict], str]]:
    """Có DG_PINATA_JWT thì ghim metadata ERC-721 lên Pinata (dùng chung IpfsClient với gói bằng chứng), trả
    tokenURI `ipfs://<CID>`. Không có JWT thì None: giữ data URI trên 31337 thay vì ghim khô một CID giả."""
    if not secret_value(settings.pinata_jwt):
        return None

    def pin(metadata: dict) -> str:
        return "ipfs://" + evidence.ipfs_of(app, settings).pin_json(metadata)

    return pin


def _serve_frontend(app: FastAPI, dist: Path) -> None:
    """Demo: một tiến trình phục vụ cả API lẫn trang React (cùng origin, cookie phiên dùng được, không cần CORS).
    Đường dẫn không phải tệp tĩnh thì trả index.html để router phía trình duyệt xử lý (/alerts, /roles...)."""
    index = dist / "index.html"
    if not index.is_file():
        return
    root = dist.resolve()

    @app.get("/{path:path}", include_in_schema=False)
    def spa(path: str):
        if path == "api" or path.startswith("api/"):
            raise HTTPException(404, "Không có endpoint này")
        f = (dist / path).resolve()
        if path and f.is_file() and root in f.parents:  # chặn ../ thoát khỏi thư mục build
            return FileResponse(f)
        return FileResponse(index)


app = create_app()
