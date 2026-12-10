# Frontend DepegGuard (T3)

React 19 + TypeScript + Vite 8 + wagmi 3 / viem 2 + TanStack Query (§B.5, §C1 bản kế hoạch). Gọi backend FastAPI **cùng origin** (§D.3); ví do MetaMask giữ, server không giữ khoá.

| Trang | Nội dung | API |
|---|---|---|
| **Tổng quan** `/` | 4 chỉ số (tổng, chờ, báo đúng, báo sai), thanh kết quả, theo coin, hoạt động gần đây (event), thông tin hợp đồng, minh bạch học thuật + provenance on-chain có khớp bản đóng băng không | `/api/dashboard`, `/api/activity`, `/api/config` |
| **Cảnh báo** `/alerts` | Lọc theo coin, bấm dòng xem chi tiết (publisher, CID, độ lệch, **mục Bằng chứng**); tab **Dữ liệu mẫu**: 14 dòng ML + đã công bố chưa | `/api/alerts`, `/api/samples`, `/api/alerts/{id}/evidence` |
| **Vai trò** `/roles` | Tra cứu ví, 2 sổ quyền (Registry, Certificate) với người đang giữ, ma trận phân quyền | `/api/roles`, `/api/roles/{address}` |
| **Ví** (góc phải) | Kết nối ví, đổi mạng, **đăng nhập SIWE**, xem role on-chain, đăng xuất; đổi account hoặc chain thì tự đăng xuất | `/api/auth/*` |
| **NFT** `/nft` | Thẻ từng NFT chứng nhận + **xác thực** (đối chiếu Certificate, Registry, metadata); danh sách cảnh báo chờ cấp NFT | `/api/certificates`, `/api/alerts` |
| **Giao dịch của tôi** `/me` | Mọi thao tác của ví đang đăng nhập, trạng thái tự cập nhật | `GET /api/operations?mine=1` |

### Thao tác ghi chuỗi (nút chỉ hiện với ví có đúng role)

| Ở đâu | Ai thấy nút | Thao tác |
|---|---|---|
| Cảnh báo, tab **Dữ liệu mẫu** | PUBLISHER | **Công bố** dòng chưa công bố: backend tự đóng gói, mã hoá, ghim bằng chứng rồi dùng CID manifest (không nhập tay) |
| Cảnh báo, tab **On-chain** | VERIFIER (không phải người công bố, RB9) | **Xác minh** cảnh báo Pending; xem trước kết quả contract sẽ chấm |
| Cảnh báo, NFT | MINTER | **Cấp NFT** cho cảnh báo ConfirmedDepeg chưa có NFT |
| NFT | Chủ NFT | **Chuyển NFT** sang ví khác |
| Vai trò | ADMIN của sổ đó / người giữ role | **Cấp**, **thu hồi** role; **từ bỏ** role của mình |

Mọi thao tác đi qua **một hộp thoại**: nhập (nếu cần), backend dựng `{to, data}` và chạy thử (preflight), người dùng **xem trước** bằng chữ, **ký trong ví**, gửi tx hash cho backend kiểm (§E.3), rồi theo dõi 4 bước tới khi thành công. Từ chối ký thì thao tác được huỷ (`cancel`); đã có tx hash thì không huỷ, trang "Giao dịch của tôi" tiếp tục đối soát.

### Bằng chứng (§F.6)

Chi tiết một cảnh báo on-chain có mục **Bằng chứng**: tải manifest từ CID trên chuỗi, báo manifest **có khớp** cảnh báo và provenance trên Registry không (EV3), liệt kê tệp (loại, cỡ, sha256). Ví đăng nhập có VERIFIER thấy nút **Mở bản gốc** (`/api/alerts/{id}/evidence/files/{name}`: backend giải mã, kiểm hash, trả `no-store`, ghi `audit_log`); ví khác chỉ thấy manifest, gọi thẳng API thì bị 403 (chưa đăng nhập 401). Có Pinata thì thêm link mở CID qua gateway (`ipfsGateway` trong `/api/config`).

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

Playwright tự bật backend (cổng 8010, DB riêng `frontend/.e2e/e2e.db`, làm mới mỗi lượt; khoá vault test tự tạo ở `frontend/.e2e/vault`, đã gitignore; không dùng Pinata, CID là `dryrun-…`) và Vite. Chạy được trên Windows, macOS, Linux; Python mặc định là `.venv` ở gốc repo, dùng Python khác thì đặt biến `E2E_PYTHON`. `tests/seed.ts` nạp sẵn dữ liệu lên Hardhat node: công bố 5 dòng, xác minh 3, cấp 1 NFT. Script dùng ví test của node, **không có khoá trong code**, và chạy lại nhiều lần vẫn được. Có **15 test**:
- 5 test trang: Tổng quan, Cảnh báo, Vai trò, đăng nhập SIWE, giao diện tối.
- 7 test thao tác thật: công bố (kèm đóng gói bằng chứng), xác minh, cấp NFT, chuyển NFT, cấp + thu hồi role, huỷ ở bước xem trước, ví không role không thấy nút.
- 3 test bằng chứng: VERIFIER mở được PDF gốc (E2E-6, nút tải qua API rồi mở blob ở tab mới); VERIFIER vừa mất role bấm mở thì thấy câu dễ hiểu, không phải JSON thô; ví khác chỉ thấy manifest, mở tệp bị 403 (E2E-7).

Ảnh chụp lưu ở `test-results/screens/`. Mỗi lượt công bố 1 dòng mẫu, nên sau khoảng 9 lượt trên cùng một node thì test công bố tự bỏ qua; bật lại node và `deploy:local` là chạy lại được.

## Cấu trúc

```
src/main.tsx                    provider (wagmi, React Query, Auth) + router
src/app/                        Layout (thanh trên, nav, đổi theme), WalletMenu, useConfig
src/features/auth/              AuthProvider: SIWE nonce -> ký -> verify, /me, logout, tự logout khi đổi ví/chain
src/features/{dashboard,alerts,roles}/   ba trang
src/components/ui.tsx           Card, OutcomePill, Address (chép + link explorer), TxLink, Loading, ErrorBox
src/lib/                        api.ts (client có kiểu), wagmi.ts (chain, connector), format.ts
```

## Chưa làm

- Chạy thật trên Sepolia với Pinata (buổi E2E, sau B6).
