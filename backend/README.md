# Backend FastAPI (khung)

Việc 2, mục 4.3 `docs/PHAN_VIEC_NHOM.md`: khung `backend/` theo §B.4 bản kế hoạch, chạy được `/api/docs`, `GET /api/config`, `GET /api/alerts` đọc Registry trên Hardhat node.

## Cài và chạy

```bash
# ở thư mục gốc repo, trong .venv
pip install -r backend/requirements.txt          # gồm luôn requirements.txt gốc

# chuỗi local (cửa sổ riêng) + deploy Registry v2, Certificate v2
npm run node:local
npm run deploy:local

cd backend
alembic upgrade head                              # tạo backend/depegguard.db
uvicorn depegguard.main:app --reload --port 8000  # http://127.0.0.1:8000/api/docs
```

Cấu hình qua biến môi trường **tiền tố `DG_`** (hoặc tệp `backend/.env`, không commit). Dùng tiền tố riêng để không đụng `.env` của Flask cũ, vốn có `RPC_URL` trỏ Sepolia.

| Biến | Mặc định | Ghi chú |
|---|---|---|
| `DG_CHAIN_ID` | `31337` | RPC trả chain khác thì API trả 503, không đọc nhầm mạng |
| `DG_RPC_URL` | `http://127.0.0.1:8545` | |
| `DG_REGISTRY_ADDRESS`, `DG_CERTIFICATE_ADDRESS` | trống | Trống thì đọc `ignition/deployments/chain-<id>/deployed_addresses.json` |
| `DG_DATABASE_URL` | `sqlite:///backend/depegguard.db` | |
| `DG_APP_ORIGIN` | `http://localhost:5173` | Origin của frontend (cùng origin, §D.3) |

## Kiểm thử

```bash
python -m pytest -q -W error                 # ở gốc repo: chạy cả tests/ cũ lẫn backend/tests
cd backend && python -m pytest -q -W error   # chỉ backend
```

Test backend deploy Registry v2 + Certificate v2 **thật** lên eth-tester (giống module Ignition: ví 0 admin, 1 publisher, 2 verifier, 3 minter), chạy Alembic lên SQLite tạm, gọi API qua `TestClient`.

## Cấu trúc

```
depegguard/
  main.py            create_app(): FastAPI, /api/docs, xử lý lỗi chung (ChainUnavailable -> 503, ContractRevert -> 400)
  config.py          Settings (pydantic-settings, tiền tố DG_)
  api/               router: config.py, alerts.py; deps.py: get_settings, get_db, get_chain
  services/          (trống) auth, alerts, operations, evidence, certificates, roles
  store/             db.py (engine, Base, utcnow), models.py (AuditLog), audit.py, migrate.py
  infra/             chain.py (Web3, gọi view, redact, fail-closed), artifacts.py (ABI + địa chỉ theo chain)
  domain/            constants.py (coin, horizon, enum, role id), samples.py (đọc alerts.json)
alembic/             migration; 0001 tạo bảng audit_log
tests/               conftest.py (eth-tester + contract thật), test_skeleton.py
```

**Thêm phần mới:**
- **Router:** tạo `api/<tên>.py` có `router = APIRouter()`, rồi thêm vào vòng `include_router` trong `main.py`.
- **Bảng:** thêm model vào `store/models.py`, rồi chạy `cd backend && alembic revision --autogenerate -m "them bang x"`. Đọc lại tệp migration sinh ra, sau đó `alembic upgrade head`.
- **Gọi contract:** dùng `chain.call(chain.registry.functions.<hàm>, *args)`. Contract revert thì ném `ContractRevert(reason)`; RPC lỗi thì ném `ChainUnavailable`, API tự trả 503.

## Ghi chú kỹ thuật

| Điểm | Lý do |
|---|---|
| `tests/__init__.py` **bắt buộc** | Test cũ ở gốc có `from conftest import ...`. Không có tệp này thì `conftest` của backend đè lên conftest gốc, và chạy `pytest` từ gốc sẽ hỏng khoảng 194 test |
| `opentelemetry-api==1.45.3` | FastAPI bản mới kéo gói này; bản 1.46 phát DeprecationWarning lúc import, làm đỏ `pytest -W error` |
| `httpx2` thay `httpx` | Starlette 1.x muốn `httpx2` cho TestClient; dùng `httpx` cũ thì phát DeprecationWarning |
| `redact()` che cả **đường dẫn** URL | Lỗi kết nối của urllib3 chỉ in `url: /v2/<khoá>` (không có host), nên phải che riêng phần đường dẫn. Có test |
| Thời gian lưu UTC không kèm múi giờ | SQLite không lưu tzinfo; dùng `store.db.utcnow()` |
| `/api/config` không gọi RPC | Frontend vẫn tải được cấu hình khi chuỗi tạm lỗi |
