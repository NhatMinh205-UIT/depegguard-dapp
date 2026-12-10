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

Cấu hình qua biến môi trường **tiền tố `DG_`** (hoặc tệp `backend/.env`, không commit; mẫu ở `backend/.env.example`). `DG_PINATA_JWT`, `DG_VAULT_KEY_PASSPHRASE` là `SecretStr`: in cấu hình ra chỉ thấy `**********`. Dùng tiền tố riêng để không đụng `.env` của Flask cũ, vốn có `RPC_URL` trỏ Sepolia.

| Biến | Mặc định | Ghi chú |
|---|---|---|
| `DG_CHAIN_ID` | `31337` | RPC trả chain khác thì API trả 503, không đọc nhầm mạng |
| `DG_RPC_URL` | `http://127.0.0.1:8545` | |
| `DG_REGISTRY_ADDRESS`, `DG_CERTIFICATE_ADDRESS` | trống | Trống thì đọc `ignition/deployments/chain-<id>/deployed_addresses.json` |
| `DG_DATABASE_URL` | `sqlite:///backend/depegguard.db` | |
| `DG_APP_ORIGIN` | `http://localhost:5173` | Origin của frontend (cùng origin, §D.3) |
| `DG_CONFIRMATIONS` | trống | Số xác nhận để operation thành SUCCEEDED; trống thì 1 trên chain 31337, 3 trên mạng khác (§E.5) |
| `DG_OPERATION_TTL_S`, `DG_OPERATION_STALE_S` | `900`, `1800` | PREPARED quá 15 phút thì EXPIRED; đã gửi tx mà quá 30 phút chưa vào block thì STALE (§E.2) |
| `DG_VAULT_DIR` | `secrets/vault/` | Khoá RSA vault (§D.5). Thư mục phải bị `.gitignore` hoặc nằm ngoài repo (lệnh `vault_keys.py` tự kiểm) |
| `DG_VAULT_KEY_PASSPHRASE` | trống | Mật khẩu khoá vault, ≥ 12 ký tự. Thiếu thì API bằng chứng trả 503 |
| `DG_RECOVERY_PUB_PATH` | trống | Khoá **công khai** recovery (`secrets/vault/recovery/<keyId>.pub.pem`). **Bắt buộc ngoài chain 31337**, thiếu thì tạo gói trả 503 |
| `DG_PINATA_JWT` | trống | JWT Pinata. Trống thì IPFS chạy khô, chỉ được trên chain 31337; trên Sepolia thiếu thì 503 |
| `DG_PINATA_GATEWAY` | `https://gateway.pinata.cloud/ipfs/` | Nên đặt gateway riêng của tài khoản (`https://<tên>.mypinata.cloud/ipfs/`): gateway chung hay bị giới hạn (429) |
| `DG_FALLBACK_GATEWAYS` | `["https://ipfs.io/ipfs/","https://dweb.link/ipfs/"]` | Gateway dự phòng khi tải (JSON) |
| `DG_EVIDENCE_BUNDLE_REQUIRED` | trống | Publish phải lấy CID từ gói bằng chứng đã ghim (§F.3). Trống = bắt buộc trên mọi chain trừ 31337. **Để trống trên Sepolia**; `false` chỉ dùng cho test |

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
  services/          auth, alerts, operations (dựng + kiểm giao dịch), certificates (metadata NFT), roles, dashboard
  store/             db.py (engine, Base, utcnow), models.py (AuditLog, AuthNonce, AuthSession, Operation), audit.py, migrate.py
  infra/             chain.py (Web3, gọi view, preflight, giải mã revert, đọc tx/receipt, redact, fail-closed), artifacts.py
  domain/            constants.py (coin, horizon, enum, role id), samples.py (đọc alerts.json)
alembic/             migration; 0001 audit_log, 0002 auth_nonce + session, 0003 operation
tests/               conftest.py (eth-tester + contract thật), test_skeleton.py, test_auth.py, test_views.py, test_operations.py
scripts/             e2e_operations_local.py (chạy hết vòng operation trên Hardhat node thật), e2e_evidence_local.py (diễn tập trọn luồng bằng chứng), check_evidence.py (kiểm cấu hình demo trên Sepolia, chỉ đọc), demo_sepolia.py (bật máy demo Sepolia qua tunnel), vault_keys.py (khoá vault)
```

**Thêm phần mới:**
- **Router:** tạo `api/<tên>.py` có `router = APIRouter()`, rồi thêm vào vòng `include_router` trong `main.py`.
- **Bảng:** thêm model vào `store/models.py`, rồi chạy `cd backend && alembic revision --autogenerate -m "them bang x"`. Đọc lại tệp migration sinh ra, sau đó `alembic upgrade head`.
- **Gọi contract:** dùng `chain.call(chain.registry.functions.<hàm>, *args)`. Contract revert thì ném `ContractRevert(reason)`; RPC lỗi thì ném `ChainUnavailable`, API tự trả 503.

## API đọc cho frontend (T3, §I.9)

| Endpoint | Trả về |
|---|---|
| `GET /api/dashboard` | Tổng / Pending / ConfirmedDepeg / NoDepeg / số NFT, theo coin, provenance on-chain so với bản đóng băng, bảng minh bạch học thuật, độ phủ sự kiện |
| `GET /api/activity?limit=` | Công bố, xác minh, cấp NFT mới nhất (đọc event; chỉ để hiển thị) + block deploy, số event |
| `GET /api/samples` | 14 dòng `alerts.json` + đã công bố trên Registry hiện tại chưa (`alertId`, `outcome`) |
| `GET /api/roles` | Hai sổ quyền, người giữ từng role (`getRoleMember` của v2), role quản lý, ma trận phân quyền |
| `GET /api/roles/{address}` | Ví này giữ role nào ở hai contract (`hasRole`) |
| `GET /api/certificates`, `GET /api/certificates/{tokenId}` | NFT đã cấp + **xác thực**: `verifyCertificate`, `ownerOf`, `tokenURI`; đối chiếu Registry (cảnh báo ConfirmedDepeg, `certificateOf` trỏ ngược đúng token) và metadata (alertId, coin, outcome). `verified` = mọi kiểm đều đạt. `tokenURI` là `ipfs://` (Sepolia) thì backend tải metadata qua IpfsClient (gateway riêng rồi dự phòng, lưu đệm theo CID) và đối chiếu như data URI; IPFS lỗi hoặc chưa cấu hình thì không có dòng `metadataMatches`, chỉ trả `metadataUrl` |

Đọc event (`eth_getLogs`) qua một danh sách nguồn, thử lần lượt: `DG_LOGS_RPC_URL` (nếu có), rồi RPC công khai (Sepolia: gateway Tenderly giữ đủ lịch sử, publicnode dự phòng, chỉ giữ ~10.000 block gần nhất, cũ hơn báo 4444), cuối cùng là `DG_RPC_URL`. Alchemy miễn phí chỉ cho đọc 10 block mỗi lần nên không hợp làm nguồn log chính.

**Phục vụ frontend:** nếu có `frontend/dist` (`cd frontend && npm run build`), backend trả trang React ở `/`, còn mọi đường dẫn không phải `/api` trả `index.html`. Khi demo chỉ cần chạy một tiến trình, cùng origin.

## Đăng nhập bằng ví: SIWE (T3, §D.2–D.4)

| Endpoint | Bảo vệ | Làm gì |
|---|---|---|
| `POST /api/auth/nonce` `{address, chainId}` | Origin hợp lệ, body JSON, giới hạn theo IP (20/phút) và theo ví (5 thông điệp đang chờ) | Trả `{nonceId, message}`; thông điệp EIP-4361 lưu nguyên văn, hết hạn 5 phút |
| `POST /api/auth/verify` `{nonceId, signature}` | Origin, JSON | Kiểm chữ ký trên **bản lưu**, domain / URI / chain lấy từ cấu hình; nonce bị tiêu thụ ở **mọi** lần thử; đúng thì đặt cookie `dg_session` (HttpOnly, SameSite=Lax, Path=/api), trả `csrfToken` |
| `GET /api/auth/me` | Phiên | Địa chỉ + role **đọc trực tiếp `hasRole`** trên cả hai contract; RPC lỗi thì 503 |
| `POST /api/auth/logout` | Phiên + `X-CSRF-Token` + Origin | Huỷ phiên |

- Thư viện `signinwithethereum==5.1.0` (import `siwe`), đã kiểm chạy được với `web3==8.0.0`.
- Backend tự làm 4 việc mà thư viện không làm: nonce 128 bit, ép EIP-55, đánh dấu nonce đã dùng (UPDATE có điều kiện, cùng giao dịch với tạo phiên), `verify(strict=True)`.
- Phiên: tối đa 8 giờ, hết sau 30 phút không dùng. DB chỉ lưu **sha256** của token cookie. Đăng nhập lại thì huỷ phiên cũ (chống cố định phiên).
- Dependency cho router khác: `current_session` (cần đăng nhập), `require_csrf` (request đổi trạng thái). Dependency `require_role(contract, role)` đọc **địa chỉ từ phiên** để vá lỗ hổng "địa chỉ tự khai" (L5); việc này của T4.

## Gói bằng chứng, vault, IPFS (T4 + T1, §D.5, §F.3, §F.6)

| Endpoint | Bảo vệ | Làm gì |
|---|---|---|
| `POST /api/evidence/bundles` `{localId}` | Phiên + CSRF + Origin, PUBLISHER (Registry) | Mã hoá PDF (+ PNG SHAP) bằng AES-256-GCM, bọc khoá AES bằng RSA-OAEP cho vault + recovery, ghim từng `.enc` và manifest v2 lên IPFS, lưu bảng `evidence_bundle`. Chạy lại trả đúng gói cũ (CID không đổi) |
| `GET /api/alerts/{id}/evidence` | Công khai | Manifest (không có bản rõ), đã đối chiếu với cảnh báo on-chain **và provenance on-chain** (`getProvenance()`) (EV3, lệch thì 409; Registry chưa neo provenance cũng 409; CID trên chuỗi không phải CID IPFS, ví dụ dữ liệu seed `bafy…test`, thì 422) |
| `GET /api/alerts/{id}/evidence/files/{name}` | Phiên, **VERIFIER** (Registry, `hasRole` mỗi lần gọi) | Tải `.enc` → kiểm `sha256Enc` → mở khoá bằng vault → giải mã (kiểm tag GCM) → kiểm `sha256Plain` → trả tệp, `Cache-Control: no-store`. Mọi lần đọc ghi `audit_log`; ví khác 403 |

**Thứ tự công bố trên Sepolia:** `POST /api/evidence/bundles {localId}` → `POST /api/operations {kind: publish, localId}` (không gửi CID, backend tự lấy từ gói và kiểm manifest tải được) → ví ký → submit. Tx thành công thì gói chuyển `PUBLISHED`.

**Dựng vault trên máy chạy backend demo (làm một lần, ở gốc repo):**

```bash
# 1. backend/.env (chép từ backend/.env.example): DG_VAULT_KEY_PASSPHRASE, DG_PINATA_JWT, DG_PINATA_GATEWAY
python backend/scripts/vault_keys.py new-vault                          # khoá vault vào secrets/vault/
python backend/scripts/vault_keys.py new-recovery --out E:/depeg-recovery  # khoá riêng recovery ra NGOÀI repo (USB), mật khẩu KHÁC
#    -> in ra dòng DG_RECOVERY_PUB_PATH=..., chép vào backend/.env
python backend/scripts/vault_keys.py check                              # phải in "Vault sẵn sàng"
```

- `new-vault --if-missing`: đã có khoá thì không tạo thêm (Playwright dùng cách này để dựng vault test trong `frontend/.e2e/vault`).
- Khoá recovery sinh ở máy khác: `vault_keys.py import-recovery --pub <keyId>.pub.pem` (chỉ nhận khoá công khai).
- **Thay khoá vault:** chạy lại `new-vault` với **cùng mật khẩu**. Khoá mới nhất bọc gói mới; khoá cũ giữ nguyên để mở gói cũ. **Không xoá khoá cũ**: CID gói cũ đã neo on-chain, không bọc lại được.
- **Sao lưu** `secrets/vault/` ra USB. Mất cả khoá vault lẫn khoá recovery là mất toàn bộ bằng chứng đã công bố.
- Không bao giờ commit `secrets/`, `.env`, không gửi mật khẩu, JWT qua chat.

## Ghi chú kỹ thuật

| Điểm | Lý do |
|---|---|
| `tests/__init__.py` **bắt buộc** | Test cũ ở gốc có `from conftest import ...`. Không có tệp này thì `conftest` của backend đè lên conftest gốc, và chạy `pytest` từ gốc sẽ hỏng khoảng 194 test |
| `opentelemetry-api==1.45.3` | FastAPI bản mới kéo gói này; bản 1.46 phát DeprecationWarning lúc import, làm đỏ `pytest -W error` |
| `httpx2` thay `httpx` | Starlette 1.x muốn `httpx2` cho TestClient; dùng `httpx` cũ thì phát DeprecationWarning |
| `redact()` che cả **đường dẫn** URL | Lỗi kết nối của urllib3 chỉ in `url: /v2/<khoá>` (không có host), nên phải che riêng phần đường dẫn. Có test |
| Thời gian lưu UTC không kèm múi giờ | SQLite không lưu tzinfo; dùng `store.db.utcnow()` |
| `/api/config` không gọi RPC | Frontend vẫn tải được cấu hình khi chuỗi tạm lỗi |
| `/api/config.ipfsGateway` | Chỉ có khi đặt `DG_PINATA_JWT`; frontend dùng để hiện link mở CID qua gateway. Không có Pinata thì `null` |

## API dựng giao dịch (T1, §E, §I.9)

Backend dựng calldata từ ABI đóng băng với tham số **do backend xác định**, ví trong phiên ký bằng MetaMask, backend kiểm tx hash theo §E.3. Frontend không tự mã hoá tham số giao dịch.

| Endpoint | Bảo vệ | Làm gì |
|---|---|---|
| `POST /api/operations` | Phiên + `X-CSRF-Token` + Origin, body JSON | Kiểm role (`hasRole` trực tiếp), hợp lệ, trùng; preflight `eth_call` từ ví phiên; trả `{opId, to, data, value, chainId, from, expiresAt, preview}` |
| `POST /api/operations/{id}/submit` `{txHash}` | Như trên, chỉ chủ operation | Kiểm §E.3, trả trạng thái. Gửi hash mới khi MetaMask "tăng tốc" cũng dùng endpoint này |
| `POST /api/operations/{id}/cancel` | Như trên | Người dùng từ chối ký (chỉ khi chưa có tx hash) |
| `GET /api/operations/{id}` | Phiên, chỉ chủ | Trạng thái; **mỗi lần gọi backend đối soát lại với chuỗi** (không có tiến trình nền). Frontend poll 2–3 giây/lần |
| `GET /api/operations?mine=1` | Phiên | 50 operation mới nhất của ví |

**Body của `POST /api/operations`** (thừa trường là 422):

| `kind` | Trường | Quyền cần | Backend tự xác định |
|---|---|---|---|
| `publish` | `localId`, `evidenceCid` (**bỏ trống**) | PUBLISHER (Registry) | Mọi tham số cảnh báo lấy từ dòng `alerts.json`. CID lấy từ **gói bằng chứng** của `(localId, chain, registry)`: gọi `POST /api/evidence/bundles {localId}` trước. Backend tải manifest qua IPFS và so với dòng mẫu + provenance on-chain trước khi dựng tx (EV1, EV3). Gửi `evidenceCid` khác CID của gói thì 409. Chưa có gói: 409 (chain 31337 thì nhận CID client gửi, để thử nhanh). Tx thành công thì gói chuyển `PUBLISHED`, gắn `alertId` |
| `attest` | `alertId` | VERIFIER (Registry) | `realizedDevBps` từ dòng `alerts.json` khớp `(coin, predTs, horizonH, dir)` (DATA1); `preview.expectedOutcome` |
| `mint` | `alertId` | MINTER (Certificate) | `to` = publisher (NC8); metadata ERC-721 (EV6, `attestTx` đọc từ event); `tokenURI` = `ipfs://<CID>`: có `DG_PINATA_JWT` thì backend ghim metadata lên Pinata (`app.state.metadata_pinner`, dùng chung IpfsClient với gói bằng chứng). Không có JWT: chain 31337 dùng data URI, mạng khác 503. Pinata lỗi: 502, không tạo operation. Mint bị huỷ rồi làm lại thì dùng lại `tokenURI` cũ, không ghim lại |
| `transfer` | `tokenId`, `to` | Chủ NFT | `from` = ví phiên; `safeTransferFrom(address,address,uint256)` |
| `grantRole`, `revokeRole` | `contract` (`registry`/`certificate`), `role` (`PUBLISHER_ROLE`, `VERIFIER_ROLE` / `MINTER_ROLE`), `account` | Role admin của role đó trên đúng contract | Không cấp/thu hồi ADMIN qua API |
| `renounceRole` | `contract`, `role` | Đang giữ role | `callerConfirmation` = ví phiên |

**Mã lỗi:** 400 không hợp lệ hoặc contract sẽ từ chối (`reason` = câu require hoặc custom error đã giải mã, ví dụ RB12); 401 chưa đăng nhập; 403 thiếu role / CSRF / Origin (có `audit_log` denied); 404 không có hoặc không phải của ví này; 409 trùng nghiệp vụ, kèm `alertId` / `tokenId` / `outcome` / `opId` sẵn có, hoặc sai trạng thái (publish: chưa có gói, CID khác gói, manifest không khớp dòng mẫu); 502 không tải được manifest qua IPFS; 503 RPC lỗi hoặc chưa cấu hình IPFS (không tạo operation).

**Trạng thái (§E.2):** `PREPARED` → (`CANCELLED` | `EXPIRED` | `SUBMITTED`) → `CONFIRMING` → `SUCCEEDED`; `SUBMITTED` quá 30 phút → `STALE` (vẫn đối soát: tìm tx qua event, hoặc nonce của ví đã bị tx khác dùng thì `FAILED`); `CONFIRMING` mất receipt (reorg) → `SUBMITTED`; tx không khớp hay revert → `FAILED`. `PREPARED` gộp luôn bước "đang chờ ví".

**Kiểm tx (§E.3), sai một điều là `FAILED` + `audit_log` mismatch:** `chainId` (tx legacy thì suy từ `v`), `from` = ví phiên, `to` = contract, `input` đúng từng byte, `value` = 0; biên nhận `status = 1`; event mong đợi từ **đúng địa chỉ contract** với tham số khớp; đọc lại trạng thái tại block chứa tx (`getAlert`, `verifyCertificate`, `ownerOf`, `hasRole`) lưu vào `result`. Tx hash UNIQUE (TX3); hash không khớp được **nhả ra**, không khoá vào operation sai.

**Chạy thử hết vòng trên Hardhat node:** `npm run node:local`, `npm run deploy:local` (node mới), rồi `python backend/scripts/e2e_operations_local.py`: đăng nhập 4 ví, publish, attest, mint, transfer, cấp/thu hồi role, tx không khớp bị FAILED.

**Diễn tập trọn luồng bằng chứng (BG-B6, chạy trước buổi E2E Sepolia):** cũng trên node mới, `python backend/scripts/e2e_evidence_local.py` (IPFS chạy khô) hoặc thêm `--pinata` (ghim thật, đọc JWT + gateway từ `backend/.env`). Script tự sinh vault và recovery **tạm** (không đụng `secrets/vault`), chọn một dòng ConfirmedDepeg có ảnh SHAP chưa công bố, rồi kiểm 35 dòng (37 với `--pinata`):
- tạo gói PDF + PNG (tạo lại cùng CID; VERIFIER không tạo được), sha256 trong manifest khớp tệp gốc, có Pinata thì gateway riêng trả được manifest;
- publish **không gửi CID**: CID on-chain = CID gói, gói `PUBLISHED`, manifest khớp on-chain (EV3);
- attest, mint (metadata trỏ đúng gói, EV6; `--pinata` thì `tokenURI = ipfs://`), trang xác thực NFT `verified`;
- VERIFIER tải từng tệp: sha256 khớp tệp gốc, `no-store` (E2E-6); chưa đăng nhập 401, PUBLISHER và ví không role 403 (E2E-7); cấp VERIFIER cho ví thử thì mở được, thu hồi thì 403 ngay (E2E-10); `audit_log` đủ dòng.

Mỗi lượt dùng 1 trong 5 dòng có ảnh SHAP; hết thì script báo, bật lại node và deploy lại. Thoát mã 1 nếu có dòng LỖI.

**Kiểm máy demo trước buổi E2E Sepolia (chỉ đọc, không gửi giao dịch):** `python backend/scripts/check_evidence.py --network sepolia`. Đọc cấu hình demo thật từ `backend/.env`, chỉ ép chain về Sepolia; RPC lấy từ `--rpc-url`, hoặc `DG_RPC_URL` nếu trỏ đúng Sepolia, không thì RPC công khai. Không in JWT, mật khẩu, URL RPC. 24 dòng kiểm:
- Pinata nhận JWT; `DG_PINATA_GATEWAY` là gateway riêng; ghim một JSON thăm dò **cố định** (lần nào cũng cùng CID) rồi tải lại qua gateway riêng (bỏ bằng `--no-pin`);
- vault nằm chỗ bị `.gitignore`, nạp được, có recovery, bọc/mở khoá AES được;
- RPC đúng chain; backend dùng đúng địa chỉ Registry, Certificate đã deploy (bắt trường hợp `.env` đặt nhầm địa chỉ); có bytecode; Certificate trỏ đúng Registry; provenance đã neo và khớp `alerts.json`;
- mỗi role chỉ đúng một ví theo K3; 4 ví đều có ít nhất 0,005 ETH.

**Bật máy demo Sepolia qua tunnel (buổi E2E và demo online):** nhóm họp qua Meet, mỗi người mở cùng một link https tới máy Minh và ký bằng MetaMask trên máy mình. `backend/scripts/demo_sepolia.py` **không sửa** `backend/.env`; nó chỉ đặt cho tiến trình của mình `DG_CHAIN_ID=11155111`, `DG_RPC_URL` (giữ của `.env` nếu đã là Sepolia, không thì gateway Tenderly công khai), `DG_APP_ORIGIN` = link tunnel (Origin/CSRF, domain SIWE, cookie Secure) và DB riêng `backend/depegguard-sepolia.db`. Script build frontend, nâng DB, `--check` chạy `check_evidence --no-pin`, rồi bật uvicorn ở cổng 8000 phục vụ cả trang lẫn API.

**Một lệnh (PowerShell, gốc repo):** `powershell -ExecutionPolicy Bypass -File backend/scripts/demo_tunnel.ps1`: tự mở tunnel, in dòng `=== Link gui nhom: https://… ===`, rồi chạy `demo_sepolia.py --check` với đúng link đó; Ctrl+C tắt cả hai. Cài cloudflared một lần: `winget install --id Cloudflare.cloudflared -e`. Qua tunnel mọi người cùng hiện IP 127.0.0.1, nên giới hạn 20 lần xin thông điệp SIWE/phút là chung cả nhóm (đủ cho 5 ví).

Hoặc tự làm hai cửa sổ:

```bash
# Cài cloudflared một lần (PowerShell): winget install --id Cloudflare.cloudflared -e
# Cửa sổ 1 (gốc repo): mở tunnel, chép dòng https://<tên-ngẫu-nhiên>.trycloudflare.com nó in ra
cloudflared tunnel --url http://localhost:8000
# Cửa sổ 2 (gốc repo): bật backend với đúng link đó, rồi gửi link cho nhóm
.venv/Scripts/python backend/scripts/demo_sepolia.py --origin https://<tên-ngẫu-nhiên>.trycloudflare.com --check
```

Mỗi lần bật lại tunnel ra link mới: tắt backend (Ctrl+C), chạy lại cửa sổ 2 với link mới. Thử một mình không tunnel: `--origin http://localhost:8000`. Link chỉ sống khi cả hai cửa sổ còn chạy; xong buổi thì Ctrl+C cả hai. Script dừng nếu `--origin` có đường dẫn, là `http` ngoài localhost, hoặc `.env` đặt cứng địa chỉ contract khác Sepolia.

