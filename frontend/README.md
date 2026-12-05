# Frontend DepegGuard (T3)

React 19 + TypeScript + Vite 8 + wagmi 3 / viem 2 + TanStack Query (§B.5, §C1 bản kế hoạch). Gọi backend FastAPI **cùng origin** (§D.3); ví do MetaMask giữ, server không giữ khoá.

| Trang | Nội dung | API |
|---|---|---|
| **Tổng quan** `/` | 4 chỉ số (tổng, chờ, báo đúng, báo sai), thanh kết quả, theo coin, hoạt động gần đây (event), thông tin hợp đồng, minh bạch học thuật + provenance on-chain có khớp bản đóng băng không | `/api/dashboard`, `/api/activity`, `/api/config` |
| **Cảnh báo** `/alerts` | Lọc theo coin, bấm dòng xem chi tiết (publisher, CID, độ lệch); tab **Dữ liệu mẫu**: 14 dòng ML + đã công bố chưa | `/api/alerts`, `/api/samples` |
| **Vai trò** `/roles` | Tra cứu ví, 2 sổ quyền (Registry, Certificate) với người đang giữ, ma trận phân quyền | `/api/roles`, `/api/roles/{address}` |
| **Ví** (góc phải) | Kết nối ví, đổi mạng, **đăng nhập SIWE**, xem role on-chain, đăng xuất; đổi account hoặc chain thì tự đăng xuất | `/api/auth/*` |

Có giao diện sáng/tối (theo máy, hoặc bấm nút ◐).

## Chạy

Cần Node ≥ 22.13 (Hardhat 3 cũng cần) và npm ≥ 11.3.

```bash
# Ở gốc repo: chuỗi local + contract
npm run node:local            # cửa sổ riêng
npm run deploy:local

# Backend (cửa sổ riêng), xem backend/README.md
cd backend && alembic upgrade head && uvicorn depegguard.main:app --port 8000

# Frontend
cd frontend && npm ci && npm run dev    # http://localhost:5173, proxy /api -> 127.0.0.1:8000
```

Backend chạy cổng khác thì đặt `API_TARGET=http://127.0.0.1:8010 npm run dev`.

**Demo một tiến trình:** `cd frontend && npm run build`, rồi chạy backend. Backend thấy `frontend/dist` thì phục vụ luôn trang ở `/`.

**Sepolia:** `VITE_CHAIN_ID=11155111 npm run build`; backend đặt `DG_CHAIN_ID=11155111`, `DG_RPC_URL=...`, địa chỉ contract.

## Ví khi phát triển

- **MetaMask:** thêm mạng `http://127.0.0.1:8545`, chain `31337`. Nhập khoá ví test mà `npm run node:local` in ra (chỉ dùng ở máy local). Mỗi lần bật lại node: MetaMask, Settings, Advanced, **Clear activity tab data**.
- **Không cần MetaMask:** thêm `?mock=publisher` (hoặc `verifier`, `minter`, `admin`) vào URL. Ví test của Hardhat node sẽ ký thay; chỉ chạy trên chain 31337.

## Kiểm thử

```bash
cd frontend && npx playwright install chromium && npm run e2e
```

Playwright tự bật backend (cổng 8010, DB riêng `test-results/e2e.db`) và Vite. `tests/seed.ts` nạp sẵn dữ liệu lên Hardhat node: công bố 5 dòng, xác minh 3, cấp 1 NFT. Script dùng ví test của node, **không có khoá trong code**, và chạy lại nhiều lần vẫn được. Có 5 test: Tổng quan, Cảnh báo, Vai trò, đăng nhập SIWE, giao diện tối. Ảnh chụp lưu ở `test-results/screens/`.

## Cấu trúc

```
src/main.tsx                    provider (wagmi, React Query, Auth) + router
src/app/                        Layout (thanh trên, nav, đổi theme), WalletMenu, useConfig
src/features/auth/              AuthProvider: SIWE nonce -> ký -> verify, /me, logout, tự logout khi đổi ví/chain
src/features/{dashboard,alerts,roles}/   ba trang
src/components/ui.tsx           Card, OutcomePill, Address (chép + link explorer), TxLink, Loading, ErrorBox
src/lib/                        api.ts (client có kiểu), wagmi.ts (chain, connector), format.ts
```

## Chưa làm (cần người khác, xem `docs/BAN_GIAO_T3_2026-12-05.md`)

- Trang thao tác: nút Công bố, Xác minh, Cấp NFT. Cần API `operations` của Minh.
- Trang NFT. Cần mẫu metadata của Bảo.
- Trang bằng chứng: tải và giải mã. Cần API evidence của Đức.
