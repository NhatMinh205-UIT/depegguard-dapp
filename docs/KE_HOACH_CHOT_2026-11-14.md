# Kế hoạch tổng thể và phân tích thiết kế — DepegGuard DApp

**Trạng thái:** Bản kế hoạch tổng thể hiện hành · **chờ T1 (Minh) duyệt các quyết định ở §K**
**Sửa đổi lần 2:** 29/11/2026, Minh (T1) chủ trì. Đổi kiến trúc đích sang React + FastAPI + Hardhat 3 vì nhóm có khoảng **ba tuần** cho phần Web3 (không còn giả định hạn 01/12).
**Khảo sát trên:** nhánh `t1-contract`, commit `3056006` (đã gộp `4020d62`, `c3ecea4`, `3056006` của T3; chưa push). Nhánh `t4-ipfs-rbac` `bf14ac2` **chưa gộp**.
**Bản đầu:** 14/11/2026 (commit `3376df2`); sửa lần 1 cùng ngày 29/11 (kiến trúc Flask). Nội dung các bản trước xem trong lịch sử Git của tệp này; §L tóm tắt giữ/đổi.
**Ngày báo cáo:** chưa chốt. Kế hoạch tính theo **21 ngày tương đối** (N1 = ngày Minh duyệt §K).

> **Tệp này là nguồn quyết định thiết kế duy nhất của repo.** `ARCHITECTURE.md`, `RUBRIC_MAPPING.md`,
> `DEMO_SCRIPT.md`, `PHAN_CONG_4_NGUOI_2026-11-14.md`, `KE_HOACH_T1_MINH_2026-11-24.md`, `T3_Update.md`,
> `CHUAN_BI_CAU_HOI_NHOM.md` là tài liệu hỗ trợ hoặc lịch sử. Chỗ nào khác thì tin tệp này.
> Việc hiện tại của từng người (bản ngắn cho thành viên mới pull code): `docs/PHAN_VIEC_NHOM.md`.
>
> **Tiến độ đến 29/11 (nhánh `t1-hardhat`):** G0 (Hardhat 3 song song pipeline cũ, EQ1–EQ3), Registry v2 + G1-a
> (test Hardhat, Ignition local, ABI Registry đóng băng) và **Certificate v2 (CV2)** đã xong, có test; **chưa deploy
> Sepolia** (K6). Chi tiết ở §H.2, §L.2. Phần backend FastAPI, frontend React, SIWE chưa bắt đầu.
> Pipeline và code cũ (`compile.py`, `deploy.py`, `interact.py`, Flask, test cũ) **giữ nguyên** cho tới khi
> thành phần thay thế đạt tiêu chí tương đương ở §C.4.

**Quy ước trạng thái:**

| Nhãn | Nghĩa |
|---|---|
| **Đã hiện thực** | Có code trên `t1-contract @ 3056006` |
| **Có bằng chứng kiểm thử** | Có test pass được ghi nhận (ghi rõ commit, thời điểm) hoặc giao dịch Sepolia đã đọc kiểm |
| **Chưa xác minh** | Có tuyên bố trong tài liệu nhưng chưa đối chiếu được |
| **Mới là thiết kế** | Mô tả ở đây, chưa có code |
| **TODO** | Có khung code, thân hàm chưa làm |
| **Chưa tích hợp** | Có code ở nhánh khác, chưa gộp |

**Mục lục:** [0 Hiện trạng](#0-hiện-trạng) · [A Bài toán](#a-bài-toán-và-phạm-vi) · [B Kiến trúc](#b-kiến-trúc-đích) ·
[C Công nghệ, artifact](#c-công-nghệ-phiên-bản-và-artifact) · [D Danh tính, quyền](#d-danh-tính-phiên-và-phân-quyền) ·
[E Giao dịch](#e-mô-hình-giao-dịch-và-vòng-đời-operation) · [F Quy trình](#f-quy-trình-nghiệp-vụ) · [G Ràng buộc](#g-ràng-buộc-logic) ·
[H Contract](#h-contract-v2-và-liên-kết) · [I Sơ đồ, dữ liệu, API](#i-sơ-đồ-dữ-liệu-và-api) · [J Kiểm thử, rubric](#j-kiểm-thử-và-truy-vết-rubric) ·
[K Quyết định](#k-quyết-định-cần-t1-duyệt) · [L Lộ trình 21 ngày](#l-lộ-trình-21-ngày-và-phân-công) · [M Lịch sử, quy tắc giữ](#m-lịch-sử-và-quy-tắc-giữ-nguyên)

---

## 0. Hiện trạng

### 0.1 Repo và nhánh (đọc ngày 29/11)

| Mục | Giá trị |
|---|---|
| Nhánh làm việc | `t1-contract` @ `3056006`, đi trước `origin/t1-contract` 3 commit |
| `origin/main` | `a9a8b1e` |
| `origin/t4-ipfs-rbac` | `bf14ac2` (21/11), tách từ `6a91b27`, **chưa gộp**: `app/ipfs.py` (Pinata + `dry_run`), `app/rbac.py` (`has_role`, `require_role`), `tests/test_ipfs.py`, `tests/test_rbac.py` |
| T2 (Bảo) | Chưa có nhánh. `contracts/DepegEventCertificate.sol` là khung, 3 hàm `revert("TODO")` (đến 29/11; sau đó T1 viết Certificate v2, xem §H.2) |
| Tệp chưa theo dõi | `docs/BAN_GIAO_T1_2026-11-28.md` (riêng T1), `Rubik (1).xlsx` (rubric chính thức) |
| `AGENTS.md` | Không có. `CLAUDE.md` áp dụng |
| Môi trường máy T1 | Python 3.13.12 (`.venv`), Node v24.11.1, npm 11.6.2 |
| Phụ thuộc đang ghim (`requirements.txt`, `package.json`) | web3 8.0.0, py-solc-x 2.0.3, eth-account ≥ 0.13, flask 3.1.3, cryptography ≥ 43, requests ≥ 2.32, python-dotenv ≥ 1.0, pytest ≥ 8, eth-tester 0.14.0b1, py-evm 0.12.1b1; solc 0.8.24 (optimizer 200 runs, EVM `shanghai`); `@openzeppelin/contracts` 5.0.2 |

### 0.2 Kết quả kiểm thử đã ghi nhận

Các số dưới đây là **kết quả lịch sử**, không phải kết quả của bước tài liệu này (bước này không chạy test).

| Nguồn | Commit / nhánh | Thời điểm | Kết quả |
|---|---|---|---|
| Máy T1, sau khi gộp T3 | `t1-contract @ 3056006` | 29/11, trước khi viết bản sửa lần 1 | `compile.py` OK (Registry 6144 byte / 25 mục ABI; Certificate 6034 byte / 42 mục ABI); `git diff deployments/abi/` trống; **pytest 211 test: 210 pass, 1 fail** (`test_deploy.py::test_build_cu_hon_file_sol_bi_tu_choi`, lỗi do test dùng mốc "bây giờ − 24 giờ", không do `deploy.py`) |
| Bàn giao T1 | `t1-contract @ a9a8b1e` | 28/11 (máy cũ) | 206 pass |
| `T3_Update.md` | `t3-web3-dapp` | 27/11 | 171 pass, 1 lỗi (cùng test phụ thuộc thời gian) |
| `CHUAN_BI_CAU_HOI_NHOM.md` | `t4-ipfs-rbac` | 27/11 | 7 pass, 3 skip |

Số hàm test theo tệp ở `3056006` (chưa tính tham số hoá): `test_contracts` 41, `test_interact` 31, `test_deploy` 21, `test_crypto` 16, `test_routes` 15, `test_web3_client` 14.

### 0.3 Sepolia (chain 11155111)

| Thành phần | Giá trị | Trạng thái |
|---|---|---|
| `DepegRegistry` v1 | `0x55F156410107106256a7d10943478dd908D22340`, block deploy 12201780 | Deploy, `grantRole` ×2, `setProvenance` có trong `deployments/sepolia.json` (ngoài Git), ghi nhận 24–28/11 |
| `DepegEventCertificate` tạm | `0xEC4aB7daBeFa5aAae1d517C8bc79F38566a3758e` | Khung: mint/link/verify revert `TODO` |
| Admin (T1) | `0xD0273a22fbED5ef1719b1755c710e2b132f24e88` | `DEFAULT_ADMIN_ROLE` |
| Publisher (khoá: T3) | `0x89dF29F7b590Ae44756a0d46499425aea7a9Ee3C` | `PUBLISHER_ROLE` |
| Verifier + Minter tạm (khoá: T3) | `0x6A5F0F8f88FD281083a45623F2dD4879782fEc4b` | `VERIFIER_ROLE`, `MINTER_ROLE` |
| Cảnh báo #1 (`localId` 0) | publish `0x9b375d64…0dbf`, attest `0x24fc667f…6fac` | Trạng thái ConfirmedDepeg đã đọc kiểm (bàn giao 28/11); hai tx hash lấy từ `T3_Update.md` (26–27/11), **chưa đối chiếu lại** |

`evidenceCid` của cảnh báo #1 không phải CID IPFS thật. Bằng chứng này chỉ chứng minh publish–attest, **không** chứng minh E2E có IPFS, RBAC, NFT. Registry v1 sẽ là **bản tham khảo**; demo dùng Registry v2 (§H, K6).

### 0.4 Hiện trạng theo thành phần

| Thành phần | Ở đâu | Trạng thái | Ghi chú đối chiếu |
|---|---|---|---|
| Registry hai pha, 6 ràng buộc, provenance | `contracts/DepegRegistry.sol` | Đã hiện thực · Có bằng chứng | Khớp 14/14 dòng `alerts.json` trên eth-tester |
| Certificate | `contracts/DepegEventCertificate.sol` | TODO ở `3056006`. **Cập nhật 29/11: v2 đã hiện thực, có test, ABI đóng băng; chưa deploy** (§H.2) | Khung v1: constructor không nhận Registry |
| Compile, deploy, ca lỗi | `scripts/compile.py`, `deploy.py`, `interact.py` | Đã hiện thực · Có bằng chứng | `interact.py` có 7 ca lỗi, **thiếu** RB5 (trùng), RB7 (xác minh hai lần); chưa chạy `--send` |
| Web3, preflight, giải mã lỗi, `redact` | `app/web3_client.py` | Đã hiện thực · Có test | Backend ký bằng khoá `.env` |
| Dashboard, hoạt động gần đây, thông tin contract | `/`, `app/alert_store.py`, `app/chain_log.py` | Đã hiện thực · Có test (eth-tester) | |
| Trang Vai trò, ma trận, tra cứu `hasRole` | `/roles`, `app/roles.py` | Đã hiện thực · Có test | Tra cứu ≠ đăng nhập; ma trận chỉ hiển thị |
| Công bố, xác minh trên web | `POST /publish`, `POST /attest/<id>` | Đã hiện thực · Có bằng chứng Sepolia (#1) | **Không đăng nhập, không kiểm quyền người gửi request, không CSRF** (§D.1) |
| Mã hoá AES-256-GCM + RSA-OAEP | `app/crypto.py`, `scripts/gen_keys.py` | Đã hiện thực · Có test (16 hàm) | `wrappedKeys` một người nhận `"verifier"` |
| Đóng gói + manifest | `app/evidence.py` | Phần mã hoá: đã hiện thực, test gián tiếp qua route; pin: chưa tích hợp | Mã hoá lại mỗi lần gọi (khoá AES, nonce ngẫu nhiên) nên CID đổi mỗi lần |
| IPFS, RBAC | `app/ipfs.py`, `app/rbac.py` | TODO ở đây; chưa tích hợp ở `t4-ipfs-rbac` | `require_role` nhận địa chỉ do người gọi khai |
| Truy xuất/giải mã có kiểm quyền | — | Chưa có | |
| Dữ liệu mẫu | `sample_data/alerts.json`, `sample_data/shap/` | 14 dòng, 5 ảnh | **Không có PDF**, không có `shap_top10.json`, chưa có thư mục sự kiện |
| Sơ đồ, phân tích | `T3_Update.md` §5, `CHUAN_BI_CAU_HOI_NHOM.md` §1 | Bản nháp | Kế thừa, vẽ lại ở §I |

---

## A. Bài toán và phạm vi

### A.1 Bài toán

DepegGuard là **sổ cảnh báo depeg stablecoin có kiểm chứng**. Mô hình ML (repo `depegguard-ml`, đóng băng ở `freeze-ai-ml-2026-11-24`) đã sinh 14 cảnh báo "coin X có thể lệch ≥ 1% trong H giờ". Hệ cảnh báo thông thường có thể xoá ca sai, sửa thời điểm, chỉ khoe ca trúng. DApp chặn việc đó bằng cách:

1. Ghi cảnh báo lên chuỗi **trước** khi biết kết quả (`publishAlert`), kèm CID gói bằng chứng.
2. Sau horizon, ghi kết quả (`attestOutcome`); contract tự chấm ConfirmedDepeg/NoDepeg theo ngưỡng 100 bps.
3. Cảnh báo đúng được cấp NFT chứng nhận; cảnh báo sai vẫn công khai.
4. Gói bằng chứng trên IPFS; phần nội tại mô hình mã hoá, chỉ người có quyền mở được.

Câu mô tả đúng: *sổ cảnh báo có kiểm chứng, ghi lại cả cảnh báo đúng lẫn sai, neo vào mã nguồn và dữ liệu đã đóng băng.*

### A.2 Người dùng

| Người dùng | Cần | Hệ thống cho |
|---|---|---|
| Publisher | Công bố không thể chối bỏ | Ghi on-chain, chống trùng |
| Verifier | Ghi kết quả, xem bằng chứng gốc | Contract chấm theo ngưỡng; giải mã khi có role |
| Minter | Cấp chứng nhận cho cảnh báo đúng | NFT gắn đúng một cảnh báo ConfirmedDepeg |
| Admin | Cấp/thu hồi quyền, neo provenance | `AccessControl` trên hai contract |
| Người xem | Kiểm tỉ lệ đúng/sai, toàn vẹn | Dashboard, Etherscan (source đã verify), manifest công khai |

### A.3 Blockchain làm gì, không làm gì

| Làm | Không làm |
|---|---|
| Thời điểm công bố không sửa được | Không chạy ML |
| Chống trùng, chống xác minh hai lần, chống xác minh sớm, chống tự xác minh (v2) | Không tự lấy giá (không oracle) |
| Chấm kết quả theo ngưỡng cố định | Không kiểm `realizedDevBps` đúng hay sai |
| Nguồn sự thật về role | Không giấu dữ liệu (storage công khai) |
| Neo provenance một lần | Không đảm bảo IPFS còn ghim |

### A.4 Giới hạn phải nói rõ khi bảo vệ

1. **Replay lịch sử:** `predTs` thuộc 2022/2023 nên RB6 (hết horizon) luôn thoả trong demo; RB6 được chứng minh bằng test và tx revert dùng `predTs` hiện tại.
2. **Dữ liệu ML đóng băng:** DApp chỉ đọc `sample_data/alerts.json` (Terra 10, SVB 4, USDe 0).
3. **`realizedDevBps` do Verifier cung cấp**, lấy từ `alerts.json`; app đối chiếu (DATA1), contract tin Verifier.
4. **Một Verifier**, không đa số. **Server giải mã thấy bản rõ** (RSA vault ở server).
5. **IPFS** phụ thuộc Pinata còn ghim.

### A.5 Phạm vi MVP

| Trong MVP | Ngoài MVP |
|---|---|
| Registry v2, Certificate v2 trên Sepolia, source verify trên Etherscan | Oracle, nhiều verifier |
| SIWE, phiên phía server, CSRF, kiểm role trực tiếp mỗi thao tác | Microservice, queue, dịch vụ tự mint |
| Người dùng ký mọi giao dịch nghiệp vụ bằng MetaMask; server không giữ khoá ví | Giải mã phía client, khoá RSA riêng từng verifier |
| Gói bằng chứng thật: PDF + PNG + JSON; truy xuất + giải mã có RBAC | The Graph, L2 |
| NFT: cấp, xác thực, chuyển | Foundry (Hardhat 3 đã có test Solidity và fuzz) |
| Dashboard, trang Vai trò, trang thao tác, nhật ký truy cập | Tự động hoá E2E với ví thật trên Sepolia |
| Test contract (Solidity + TS), pytest backend, Playwright với ví giả trên chuỗi local, E2E Sepolia thủ công có bằng chứng | |

---

## B. Kiến trúc đích

### B.1 Nguyên tắc

1. **Chuỗi là nguồn sự thật** cho cảnh báo, kết quả, role, NFT. Dữ liệu off-chain chỉ là bản ghi vận hành, nhật ký, cache hiển thị; **không bao giờ cấp quyền**.
2. **Trình duyệt** quản lý kết nối ví và xin người dùng ký. **Backend** xác thực phiên, kiểm quyền, dựng giao dịch, xử lý bằng chứng, kiểm chứng kết quả. **Contract** cưỡng chế quyền và trạng thái.
3. **Server không giữ private key ví** Admin/Publisher/Verifier/Minter. Khoá server giữ: RSA vault, JWT Pinata, URL RPC, khoá ký cookie/CSRF.
4. **Một nơi dựng calldata:** backend (Web3.py, cùng artifact ABI). Frontend gửi đúng `{to, data, value}` backend trả về; frontend dùng ABI chỉ để đọc và giải mã hiển thị.
5. **Fail-closed:** RPC lỗi hoặc không kiểm được quyền thì từ chối ghi và giải mã.
6. **Một artifact contract chuẩn** (§C.3) cho contract test, Python test, backend, frontend.
7. Vừa sức nhóm: một backend, một frontend, một SQLite, không dịch vụ nền.

### B.2 Sơ đồ thành phần [Thiết kế đích]

```mermaid
flowchart LR
  subgraph BR["Trình duyệt"]
    FE["React + TS (Vite)<br/>wagmi + viem + TanStack Query"]
    MM["MetaMask<br/>giữ khoá riêng"]
  end
  subgraph BE["Backend FastAPI (một tiến trình)"]
    API["API + schema Pydantic<br/>/api/auth, /api/alerts, /api/operations,<br/>/api/evidence, /api/certificates, /api/roles"]
    SVC["Dịch vụ nghiệp vụ<br/>auth, alert, operation, evidence,<br/>certificate, role"]
    DB[("SQLite + SQLAlchemy<br/>session, auth_nonce, operation,<br/>evidence_bundle, audit_log")]
    INF["Tích hợp<br/>chain (Web3.py), chain_log,<br/>ipfs (Pinata), crypto, vault"]
  end
  subgraph EXT["Hạ tầng"]
    RPC["RPC Sepolia (Alchemy)"]
    LRPC["RPC đọc log (publicnode)"]
    PIN["Pinata API + gateway"]
  end
  subgraph CH["Sepolia"]
    REG["DepegRegistry v2"]
    CERT["DepegEventCertificate v2"]
  end
  ART[["Artifact chuẩn<br/>deployments/abi + deployments/chain-*.json"]]
  FE -- "HTTPS JSON, cookie phiên,<br/>X-CSRF-Token, cùng origin" --> API
  FE -- "EIP-1193" --> MM
  MM -- "eth_sendRawTransaction" --> RPC
  API --> SVC --> DB
  SVC --> INF
  INF -- "JSON-RPC: eth_call, receipt, getTransaction" --> RPC
  INF -- "eth_getLogs" --> LRPC
  INF -- "REST + JWT" --> PIN
  RPC --> REG
  RPC --> CERT
  CERT -- "STATICCALL getAlert" --> REG
  ART -.-> FE
  ART -.-> INF
```

### B.3 Ranh giới tin cậy

| Ranh giới | Tin | Không tin |
|---|---|---|
| Trình duyệt → backend | Chữ ký ví trên thông điệp do backend tạo | Mọi tham số form, địa chỉ tự khai, tx hash tự khai |
| Backend → RPC chính | `eth_call`, biên nhận, giao dịch khi `chainId` = cấu hình | Dữ liệu ở block chưa đủ xác nhận (§E.5) |
| Backend → RPC log | Chỉ để hiển thị; kiểm `chainId` khớp RPC chính | Không dùng cấp quyền |
| Backend → IPFS | Không tin nội dung tải về | Kiểm sha256 và trường manifest với cảnh báo on-chain |
| Certificate → Registry | Địa chỉ `immutable`, kiểm có code lúc deploy | — |
| Người vận hành máy backend | Giữ RSA vault, thấy bản rõ khi giải mã | Giới hạn của MVP, ghi trong báo cáo |

### B.4 Lớp backend

| Lớp | Gói | Trách nhiệm |
|---|---|---|
| API, schema | `backend/depegguard/api/` | Router FastAPI, schema Pydantic vào/ra, dependency `current_session`, `require_role(contract, role)`, kiểm CSRF và Origin |
| Dịch vụ | `backend/depegguard/services/` | `auth` (SIWE, phiên), `alerts` (kiểm hợp lệ, tìm trùng, dựng publish/attest), `operations` (vòng đời §E), `evidence` (đóng gói, pin, truy xuất, giải mã), `certificates` (metadata, dựng mint/transfer, verify), `roles` (ma trận, dựng grant/revoke/renounce) |
| Dữ liệu vận hành | `backend/depegguard/store/` | Model SQLAlchemy 2, Alembic migration |
| Tích hợp | `backend/depegguard/infra/` | `chain` (kết nối, `eth_call`, giải mã lỗi, `redact`, đọc tx/receipt/log), `chain_log`, `ipfs`, `crypto`, `vault`, `artifacts` (nạp ABI + địa chỉ theo chain) |
| Miền | `backend/depegguard/domain/` | Hằng số (coin, horizon, ngưỡng, role id), quy tắc kiểm hợp lệ thuần Python, đọc `alerts.json` |

### B.5 Cấu trúc repo đích

```
contracts/                 *.sol (giữ chỗ), *.t.sol (test Solidity, fuzz)
test/                      test TypeScript của Hardhat (node:test + viem)
ignition/modules/          module deploy Registry, Certificate, cấp role
ignition/deployments/      nhật ký Ignition theo chain (K9)
hardhat.config.ts  package.json  tsconfig.json
scripts-hh/export-artifacts.mjs  xuất artifact chuẩn (§C.4; đã có từ G0)
deployments/abi/           ABI + bytecode + build metadata (commit)
deployments/chain-<id>.json hồ sơ deployment công khai theo mạng (K9)
backend/                   pyproject.toml, depegguard/{api,services,store,infra,domain}, alembic/, tests/
frontend/                  Vite + React + TS, src/{app,features,lib/wagmi,lib/api}, tests/ (Playwright)
sample_data/               giữ nguyên
app/ scripts/ tests/       PIPELINE CŨ: giữ tới khi đạt §C.4, rồi chuyển vào legacy/ hoặc xoá theo K11
```

---

## C. Công nghệ, phiên bản và artifact

### C.1 Phân loại

| Loại | Thành phần |
|---|---|
| Ngôn ngữ | Solidity, TypeScript, Python, SQL (SQLite) |
| Framework | React (UI), FastAPI (API), Hardhat 3 (công cụ contract), OpenZeppelin Contracts (khung contract), pytest, Playwright |
| Thư viện | wagmi, viem, TanStack Query, Pydantic, SQLAlchemy, Alembic, Web3.py, eth-account, cryptography, requests/httpx |
| Công cụ build | Vite, Hardhat Ignition, `hardhat-verify` |
| Dịch vụ hạ tầng | Sepolia, Alchemy, publicnode, Pinata, Etherscan (API v2), MetaMask |
| Chuẩn | JSON-RPC, EIP-1193, EIP-191, EIP-4361, EIP-55, ERC-721, IPFS CID |

### C.2 Lựa chọn và lý do

| # | Chủ đề | Chọn | Lý do kỹ thuật | Thay thế đã xét | Tác động việc đã có |
|---|---|---|---|---|---|
| C1 | Frontend | React + TypeScript + Vite; wagmi + viem; TanStack Query | Trạng thái ví (account, chain), chờ giao dịch, cache đọc on-chain là bài toán bất đồng bộ mà wagmi + TanStack Query giải sẵn; TS bắt lỗi kiểu ABI | Flask/Jinja + JS tự viết (bản sửa lần 1): ít phụ thuộc, nhưng phải tự viết quản lý ví, đổi chain, polling | Template Jinja của T3 thay bằng component; giữ bố cục, nội dung, ma trận |
| C2 | Backend | FastAPI + Pydantic + Web3.py | Frontend tách riêng nên backend là API JSON; Pydantic kiểm dữ liệu vào ở biên; OpenAPI/Swagger tự sinh làm tài liệu API; dependency injection hợp với guard phiên/role; Web3.py giữ được code Python đã có và đáp ứng rubric mục 2 | Giữ Flask làm API (ít đổi hơn, nhưng tự viết kiểm schema và tài liệu API); Node/Express (mất code Python, mất Web3.py) | Route Flask viết lại thành router; logic nghiệp vụ chuyển vào `services/` |
| C3 | Công cụ contract | Hardhat 3 + `hardhat-toolbox-viem` (gồm Ignition, Ignition-viem, `hardhat-verify`) | Một công cụ cho compile, test Solidity (có fuzz, invariant), test TS, deploy có nhật ký (Ignition), verify Etherscan; artifact JSON có `abi`, `bytecode`, `buildInfoId` | Foundry (không cần: Hardhat 3 có test Solidity tương thích Foundry); giữ py-solc-x | `compile.py`, `deploy.py` giữ tới khi đạt §C.4 |
| C4 | Contract | Solidity 0.8.24 + OpenZeppelin 5.0.2 (giữ bản đã kiểm chứng) | Đã có test và deploy; đủ `AccessControlEnumerable`, `ERC721URIStorage` | OZ 5.x mới hơn (K12) | Không |
| C5 | Ký giao dịch | Người dùng ký trong MetaMask; backend dựng calldata | `msg.sender` là người thực hiện; `onlyRole` là cổng thật | Backend ký có kiểm soát | Bỏ khoá ví khỏi `.env` của backend |
| C6 | Xác thực | SIWE (EIP-4361), đúng định dạng và quy tắc xác minh của chuẩn (§D.2). **Thứ tự chọn:** (1) thư viện tương thích với phụ thuộc của backend mới; (2) chỉ tự hiện thực nếu không có thư viện tương thích | Thư viện `siwe` 4.4.0 trên PyPI ghim `web3 >=7.3,<8` và `eth-account >=0.13.1,<0.14` (pyproject của spruceid/siwe-py), **xung đột** với `web3==8.0.0`. Bản `signinwithethereum` 5.x chưa kiểm phụ thuộc: **kiểm trước khi chọn** (đầu Tuần 1, sau G0). Chưa viết code xác thực trong G0 | Hạ web3 xuống 7.x (đổi code đã test) | Không |
| C7 | Phiên, CSRF | Phiên phía server (bảng `session`), cookie chỉ chứa id ngẫu nhiên; CSRF bằng token đồng bộ theo phiên gửi qua header `X-CSRF-Token` + kiểm `Origin` | Thu hồi phiên được; không lộ dữ liệu trong cookie | JWT không trạng thái (khó thu hồi) | Không |
| C8 | Database | SQLite + SQLAlchemy 2 + Alembic từ đầu | Cần nonce, phiên, operation, bundle, nhật ký; Alembic rẻ khi làm từ đầu và cho lịch sử schema | Không migration (dễ lệch schema giữa 4 máy) | Không |
| C9 | IPFS, mã hoá | Pinata (code T4), AES-256-GCM + RSA-OAEP (code T3) | Đã có test | — | Chuyển vào `infra/` |
| C10 | Kiểm thử | Hardhat (Solidity + TS) cho contract; pytest cho backend (dùng artifact Hardhat); Playwright cho UI với connector `mock` của wagmi trên Hardhat node | Mỗi tầng test bằng công cụ hợp nhất; Playwright không phụ thuộc extension MetaMask | Điều khiển MetaMask thật bằng Playwright (dễ vỡ) | Test Python cũ giữ, chuyển dần sang artifact mới |

### C.3 Phiên bản

**Đã kiểm chứng trên máy T1:** Python 3.13.12, Node 24.11.1, web3 8.0.0, eth-tester 0.14.0b1, py-evm 0.12.1b1, solc 0.8.24, OpenZeppelin 5.0.2.

**Đề xuất, ghim chính xác ở bước triển khai đầu tiên (đọc npm/PyPI ngày cài, ghi vào lockfile):**

| Thành phần | Yêu cầu đã đọc từ tài liệu chính thức | Ghi chú |
|---|---|---|
| Hardhat 3 | Cần Node ≥ 22.13.0 (hardhat.org, Node.js support). Bản phát hành gần nhất thấy được: `hardhat@3.23.0` | Node 24 đáp ứng |
| `@nomicfoundation/hardhat-toolbox-viem` | Gồm `hardhat-ignition`, `hardhat-ignition-viem`, `hardhat-verify` | Cấu hình qua mảng `plugins` |
| **Đã cài và kiểm chứng (G1-a, 29/11)** | `hardhat` 3.23.0, `hardhat-toolbox-viem` 5.0.7, `viem` 2.47.6, `forge-std` 1.16.2 (tarball HTTPS theo tag, lockfile có `integrity`; không dùng `github:` vì lockfile ghi `git+ssh`, máy không có khoá SSH sẽ không `npm ci` được), `typescript` 6.0.3 (bản Hardhat dùng), `@types/node` 24.19.4 | `npm ci` từ lockfile chạy sạch. `npm audit`: 14 cảnh báo từ 2 gốc (`zod` trong lõi Hardhat, `ws` qua `viem`), chỉ ở công cụ dev |
| `hardhat-verify` | Etherscan API v2, một khoá cho mọi chain, `verify.etherscan.apiKey` qua `configVariable` | **Build và verify cùng build profile** (verify mặc định `production`) |
| wagmi | Tài liệu có hướng dẫn chuyển v2 → v3; cài `wagmi@3` cùng `viem@2.x` và `@tanstack/react-query` (peer) | Ghim theo `peerDependencies` của bản wagmi cài |
| FastAPI | Hỗ trợ Python 3.13 từ 0.115.8; cần Pydantic v2 (≥ 2.9 từ 0.135.2) | Ghim bản ổn định lúc cài |
| SQLAlchemy 2.x, Alembic, Playwright, React, Vite, TypeScript | Ghim bản ổn định lúc cài | |

Lệch phiên bản giữa máy thành viên được chặn bằng `package-lock.json` (Node) và `requirements.lock`/`uv.lock` (Python) commit vào repo.

### C.4 Artifact contract chuẩn

```mermaid
flowchart LR
  SOL["contracts/*.sol"] --> HH["npx hardhat build --build-profile production<br/>solc 0.8.24, optimizer 200, evmVersion shanghai"]
  HH --> HA["artifacts/ (ngoài Git)<br/>abi, bytecode, buildInfoId"]
  HH --> BI["artifacts/build-info/ (ngoài Git)"]
  HA --> EX["scripts-hh/export-artifacts.mjs"]
  BI --> EX
  EX --> OUT["deployments/abi/&lt;Tên&gt;.json (ABI, giữ định dạng cũ)<br/>deployments/abi/&lt;Tên&gt;.artifact.json (abi + bytecode)<br/>deployments/abi/build.json (solc, settings, buildInfoId, git commit, sha256 ABI)"]
  OUT --> PYT["pytest (eth-tester hoặc Hardhat node)"]
  OUT --> BE2["backend infra/artifacts"]
  OUT --> FE2["frontend src/lib/contracts (import JSON, as const)"]
  IGN["Ignition deploy"] --> DEP["deployments/chain-&lt;id&gt;.json<br/>địa chỉ, block, tx, buildInfoId"]
  DEP --> BE2
  DEP --> FE2
```

- **Artifact build** (ABI, bytecode, metadata compiler) không phụ thuộc mạng; **hồ sơ deployment** theo chain là tệp riêng.
- `deployments/abi/<Tên>.json` giữ đúng định dạng hiện tại (mảng ABI) để code cũ của T3/T4 không gãy trong giai đoạn chuyển.
- Không sửa ABI bằng tay. Không chạy hai compiler làm nguồn chuẩn: trong giai đoạn chuyển, `compile.py` chỉ dùng để **so sánh**.
- Frontend dùng ABI qua `import ... assert JSON` với `as const` để wagmi/viem suy kiểu; `@wagmi/cli` sinh hook là tuỳ chọn, không bắt buộc.

**Tiêu chí tương đương để ngừng pipeline cũ (bắt buộc đủ cả 5):**

| # | Kiểm | Cách đo |
|---|---|---|
| EQ1 | ABI giống hệt | So JSON chuẩn hoá `deployments/abi/*.json` từ Hardhat với bản `compile.py` của **cùng mã nguồn** v1 |
| EQ2 | Bytecode tương đương | Bytecode runtime bằng nhau sau khi bỏ phần metadata CBOR cuối (đường dẫn nguồn khác nhau làm metadata khác) |
| EQ3 | Toàn bộ pytest hiện có xanh khi nạp artifact Hardhat, ở **mọi** nơi nạp artifact | Gom 6 nơi đọc artifact (`tests/conftest.py`, `tests/test_contracts.py`, `scripts/deploy.py` dùng bởi `interact.py`/`test_deploy`/`test_interact`, kiểm tồn tại `build/` trong `test_deploy`/`test_interact`, `scripts/dev_dapp.py`, `app/web3_client` qua `ABI_DIR`) về một loader chung chọn bằng `ARTIFACT_SOURCE=legacy\|hardhat` (mặc định `legacy`). Xanh ở cả hai chế độ, cộng kiểm tra âm: chế độ `hardhat` với nguồn `legacy` trỏ sang thư mục rỗng vẫn xanh; export Hardhat thiếu/hỏng thì báo lỗi, không fallback |
| EQ4 | Deploy bằng Ignition trên Hardhat node đạt đủ các dòng tự kiểm của `deploy.verify` | `npm run deploy:local` (module `ignition/modules/DepegGuard.ts`: Registry + Certificate) rồi `npm run check:local` (`scripts-hh/check-deploy.ts`, dùng chung `scripts-hh/lib/registry-checks.ts`, `certificate-checks.ts` với test TS). **Đạt cho Registry v2 và Certificate v2 ngày 29/11**: 23/23 dòng (11 Registry + 12 Certificate, gồm `registry()` và giá trị immutable trỏ đúng Registry, runtime khớp artifact sau khi che immutable, OP1 minter ≠ admin); deploy lần hai không gửi giao dịch; khai sai minter thì thoát mã 1 |
| EQ5 | Verify được trên Etherscan | `npx hardhat verify --network sepolia <addr> <args>` với Registry v2 và Certificate v2 (tham số: địa chỉ Registry). **Lưu ý:** metadata trong bytecode băm nội dung nguồn; với `core.autocrlf=true` (Windows), LF/CRLF làm metadata khác. Build để deploy và verify phải từ **cùng một bản checkout**, không build lại ở máy khác giữa hai bước |

Đạt EQ1–EQ4 thì `compile.py` thôi là nguồn chuẩn; đạt EQ5 thì `deploy.py` thôi dùng cho Sepolia. Không xoá tệp cũ cho tới K11.

### C.5 Test Python dùng artifact Hardhat

- **Mặc định nhanh:** pytest nạp `deployments/abi/*.artifact.json`, deploy lên eth-tester (py-evm) như hiện nay. Cần `evmVersion: "shanghai"` trong cấu hình Hardhat để py-evm chạy được bytecode. Không phải viết lại test Python.
- **Tích hợp:** fixture khởi động `npx hardhat node` (chain 31337, `http://127.0.0.1:8545`), backend và Playwright dùng chung node này.
- **Phân công test:** quy tắc contract test bằng Hardhat (Solidity cho RB/NC + fuzz, TS cho luồng nhiều bước); pytest giữ phần đã có (khớp 14/14 dữ liệu, ca lỗi `interact.py`) và test backend.

---

## D. Danh tính, phiên và phân quyền

### D.1 Lỗ hổng hiện tại cần đóng

| # | Phát hiện | Vị trí | Xử lý trong thiết kế |
|---|---|---|---|
| L1 | POST ghi không đăng nhập, không kiểm người gửi request | `app/routes.py:175`, `:242` | §D.2, §D.4 |
| L2 | Không CSRF | form Flask | §D.3 |
| L3 | `skip_checks` ai cũng bật | `routes.py:216` | Gửi revert cố ý chỉ qua script T1 (§F.1) |
| L4 | `/roles` tra cứu ≠ đăng nhập | `routes.py:114` | Giữ làm trang tra cứu công khai, ghi rõ |
| L5 | `rbac.require_role` nhận địa chỉ tự khai | `t4-ipfs-rbac` | Địa chỉ chỉ lấy từ phiên |
| L6 | Ma trận quyền chỉ là văn bản | `app/roles.py` | Ma trận §D.6 có cột nơi thực thi và test |
| L7 | Contract không cấm giữ cả hai role, không cấm tự xác minh | `DepegRegistry.sol` | RB9, RB12 (§H.1) |
| L8 | Role ở Registry và Certificate độc lập | hai contract | Hiển thị và kiểm theo từng contract |
| L9 | Khoá RSA không gắn với role | `evidence.py` | RSA vault ở server, giải mã sau guard (§D.5) |
| L10 | `setProvenance` ghi đè được, không event | `DepegRegistry.sol:126` | PROV2 (§H.1) |
| L11 | Server giữ khoá ví nghiệp vụ trong `.env` | `web3_client.py` | Bỏ (§E) |

### D.2 SIWE (EIP-4361)

**Thông điệp do backend tạo và lưu nguyên văn.** Dù dùng thư viện hay tự hiện thực, thông điệp phải đúng định dạng EIP-4361 và xác minh đủ các trường chuẩn yêu cầu (domain, address, URI, version, chain ID, nonce, issued-at, expiration-time). **Statement chỉ dùng ký tự ASCII** (chuẩn không cho phép xuống dòng trong statement; giữ ASCII để tránh lệch chuẩn hoá Unicode giữa ví và server):

```
{domain} wants you to sign in with your Ethereum account:
{address EIP-55}

Sign in to DepegGuard. This request will not trigger a blockchain transaction or cost any gas.

URI: {origin}/login
Version: 1
Chain ID: {chainId}
Nonce: {nonce, ≥ 8 ký tự chữ số, 128 bit}
Issued At: {ISO-8601 UTC}
Expiration Time: {Issued At + 5 phút}
```

| Bước | Kiểm |
|---|---|
| `POST /api/auth/nonce {address, chainId}` | `address` hợp lệ (EIP-55), `chainId` thuộc cấu hình (11155111; 31337 khi local); lưu `auth_nonce{id, message, address, chainId, expires_at}` |
| Trình duyệt | `signMessage` của wagmi (EIP-191 `personal_sign`) với đúng account trong thông điệp |
| `POST /api/auth/verify {nonceId, signature}` | Nonce tồn tại, chưa dùng, chưa hết hạn; `Account.recover_message(encode_defunct(text=message), signature)` = `address`; `domain`, `URI` khớp cấu hình server (không lấy từ header request); đánh dấu đã dùng **trong cùng giao dịch DB** (chống dùng lại khi hai request song song) |
| Tạo phiên | `session{id ngẫu nhiên 256 bit, address, chainId, csrf_token, created_at, expires_at (8 giờ), idle_expires_at (30 phút), revoked_at}`; cookie `dg_session` = id, `HttpOnly`, `SameSite=Lax`, `Secure` khi chạy HTTPS, `Path=/api` |
| `POST /api/auth/logout` | `revoked_at = now`, xoá cookie |
| `GET /api/auth/me` | `{address, chainId, csrfToken, roles: {registry: {...}, certificate: {...}}}`; role đọc **trực tiếp** `hasRole` |

Ví hợp đồng (EIP-1271) ngoài phạm vi: chỉ hỗ trợ ví EOA (MetaMask).

**Bảo vệ trước đăng nhập** (`/api/auth/nonce`, `/api/auth/verify` không yêu cầu phiên có sẵn):

| Mối đe doạ | Biện pháp |
|---|---|
| Login CSRF (trang lạ đăng nhập người dùng vào phiên của kẻ tấn công) | Bắt buộc header `Origin` thuộc danh sách cho phép; body JSON (`Content-Type: application/json`), không nhận form |
| Spam nonce làm đầy DB | Giới hạn tần suất theo IP và theo địa chỉ; tối đa N nonce chưa dùng mỗi địa chỉ; dọn nonce hết hạn |
| Dùng lại chữ ký | Nonce gắn với cặp (địa chỉ, chainId), dùng một lần, đánh dấu trong cùng giao dịch DB |
| Đoán `nonceId` | `nonceId` ngẫu nhiên 128 bit, không tuần tự |
| Cố định phiên (session fixation) | Luôn tạo id phiên mới khi xác minh thành công; huỷ phiên cũ nếu có |

### D.3 Phiên, CSRF, origin

- Frontend và backend **cùng origin**: khi phát triển, Vite proxy `/api` sang FastAPI; khi demo, FastAPI phục vụ bản build tĩnh của frontend. Không cần bật CORS. Nếu phải tách origin thì chỉ cho phép đúng một origin với `allow_credentials`. **CORS không phải cơ chế xác thực**; nó chỉ quyết định trình duyệt có cho JS đọc phản hồi hay không.
- Mọi request đổi trạng thái (POST/PUT/DELETE) **sau đăng nhập** phải có header `X-CSRF-Token` khớp `session.csrf_token` **và** header `Origin` thuộc danh sách cho phép. Hai endpoint trước đăng nhập dùng biện pháp riêng ở §D.2.
- Phiên gắn với `(address, chainId)`. Khi wagmi báo đổi account hoặc chain, frontend gọi logout và yêu cầu đăng nhập lại; backend cũng từ chối operation có `from`/`chainId` khác phiên.

### D.4 Kiểm quyền

- Dependency `require_role(contract, role)`: đọc phiên → gọi `hasRole(role, session.address)` trên contract tương ứng qua RPC chính → `false` thì 403 + `audit_log`; RPC lỗi hoặc timeout thì **503**, không thực hiện, không dùng cache.
- Không lưu role vào phiên. Thu hồi role on-chain có hiệu lực ở request kế tiếp.
- Kiểm quyền ở backend chỉ để **không dựng giao dịch vô ích** và để **chặn tài nguyên off-chain** (bằng chứng). Với giao dịch, cổng thật vẫn là `onlyRole` on-chain.

### D.5 RSA vault và khoá

| Mục | Thiết kế |
|---|---|
| Khoá | RSA-3072, PEM mã hoá bằng mật khẩu (`VAULT_KEY_PASSPHRASE` trong `.env`), lưu ngoài repo (`secrets/vault/<keyId>.pem`, đã bị `.gitignore`) |
| `keyId` | 16 ký tự hex đầu của sha256(DER SubjectPublicKeyInfo) |
| Người giữ | Người vận hành máy chạy backend demo (K4) |
| Người nhận trong manifest | `wrappedKeys = {"<keyId vault>": …, "<keyId recovery>": …}`. Khoá **recovery** do T1 giữ offline, chỉ dùng khi mất khoá vault |
| Giải mã | Chỉ trong backend, sau `require_role(registry, VERIFIER)`; trả tệp với `Cache-Control: no-store`; ghi `audit_log` |
| Thay khoá | Tạo `keyId` mới, trạng thái khoá cũ `retired` (vẫn giải mã gói cũ, không dùng cho gói mới). Gói cũ **không** bọc lại được vì CID manifest đã neo on-chain |
| Lộ khoá vault | Gói cũ coi như lộ; tạo khoá mới cho gói sau; ghi sự cố vào báo cáo |
| Giới hạn thu hồi | `revokeRole` chặn các lần tải sau. **Không** thu hồi được bản rõ đã tải, và ciphertext trên IPFS là công khai: bảo mật dựa hoàn toàn vào khoá vault |

### D.6 Ma trận phân quyền [Thiết kế đích]

Nơi thực thi: **OC** on-chain, **API** dependency backend (phiên + `hasRole` trực tiếp), **UI** chỉ ẩn/hiện.

| Vai trò | Hành động | Tài nguyên | Điều kiện | Nơi thực thi | Kiểm thử |
|---|---|---|---|---|---|
| Bất kỳ ai | Xem dashboard, cảnh báo, vai trò, manifest công khai, `verifyCertificate` | Registry, Certificate (view), manifest | — | — | T-API-READ, T-NFT-VERIFY |
| Bất kỳ ai | Đăng nhập, đăng xuất | `session` | §D.2 | API | T-AUTH-* |
| ADMIN (Registry) | `grantRole`/`revokeRole` PUBLISHER, VERIFIER | Registry | `DEFAULT_ADMIN_ROLE` trên Registry; RB12 | OC + API (dựng tx) | T-ROLE-*, `RegistryRoles.t.sol` |
| ADMIN (Certificate) | `grantRole`/`revokeRole` MINTER | Certificate | `DEFAULT_ADMIN_ROLE` trên Certificate | OC + API | T-ROLE-* |
| ADMIN (Registry) | `setProvenance` (một lần) | Registry | PROV2 | OC (gọi bằng Ignition lúc deploy) | `RegistryProvenance.t.sol` |
| Người giữ role | `renounceRole` | contract tương ứng | `callerConfirmation == msg.sender` | OC | T-ROLE-RENOUNCE |
| PUBLISHER | Chuẩn bị gói bằng chứng, ghim IPFS | Pinata, `evidence_bundle` | API `require_role(registry, PUBLISHER)` | API | T-EV-PREP |
| PUBLISHER | `publishAlert` | Registry | RB1–RB5, RB10, RB12 | OC + API | `RegistryPublish.t.sol`, T-OP-PUBLISH |
| VERIFIER | `attestOutcome` | Registry | RB1, RB6–RB9 | OC + API | `RegistryAttest.t.sol`, T-OP-ATTEST |
| VERIFIER | Giải mã bằng chứng | `.enc`, vault | API `require_role(registry, VERIFIER)`, EV3, EV4 | API | T-EV-GET-* |
| MINTER | `mintCertificate` | Certificate | NC1–NC5, NC7, NC8 | OC + API | `CertificateMint.t.sol`, `CertificateReentrancy.t.sol`, T-OP-MINT |
| Chủ NFT | `safeTransferFrom` | Certificate | ERC-721 (NC6) | OC (+ API ghi nhận) | `CertificateTransfer.t.sol`, `certificate.test.ts`, T-OP-TRANSFER |
| Không role | Bấm nút nghiệp vụ | — | — | UI ẩn; API 403 | T-GUARD-*, Playwright |

---

## E. Mô hình giao dịch và vòng đời operation

### E.1 Ai dựng gì

| Bên | Việc |
|---|---|
| Backend | Kiểm phiên, role, hợp lệ; dựng **calldata** bằng Web3.py từ artifact chuẩn và tham số do **chính backend** xác định (ví dụ `realizedDevBps` đọc từ `alerts.json`, CID từ `evidence_bundle`); preflight `eth_call` với `from = session.address`; lưu `operation` với `expected_to`, `expected_data`, `expected_value = 0`, `expected_chain_id`, `expected_from` |
| Frontend | Nhận `{opId, to, data, value, chainId}`; kiểm account và chain hiện tại khớp phiên; gọi `sendTransaction` của wagmi với đúng ba trường; gửi tx hash về backend; poll trạng thái |
| MetaMask | Hiển thị, người dùng xác nhận hoặc từ chối; ký; gửi qua RPC của ví |
| Contract | Cưỡng chế |

Frontend **không** tự mã hoá tham số giao dịch. Không có hai bên dựng tham số độc lập.

### E.2 Trạng thái operation

```mermaid
stateDiagram-v2
    [*] --> PREPARED: POST /api/operations (kiểm phiên, role, preflight)
    PREPARED --> AWAITING_WALLET: frontend mở MetaMask
    AWAITING_WALLET --> CANCELLED: người dùng từ chối ký
    AWAITING_WALLET --> SUBMITTED: POST /submit {txHash}
    PREPARED --> EXPIRED: quá 15 phút chưa có txHash
    AWAITING_WALLET --> EXPIRED: quá 15 phút
    SUBMITTED --> CONFIRMING: tx đã vào block, kiểm khớp, status = 1
    SUBMITTED --> FAILED: status = 0, hoặc tx không khớp operation
    SUBMITTED --> STALE: quá 30 phút chưa thấy tx vào block
    STALE --> CONFIRMING: đối soát định kỳ thấy tx (hoặc tx thay thế khớp) đã vào block
    STALE --> SUCCEEDED: đối soát trạng thái chuỗi thấy kết quả nghiệp vụ khớp (tìm qua event)
    STALE --> FAILED: đối soát thấy nonce của ví đã dùng bởi tx khác không khớp (tx bị huỷ/thay)
    CONFIRMING --> SUCCEEDED: đủ 3 block xác nhận
    CONFIRMING --> SUBMITTED: receipt biến mất (reorg)
    SUCCEEDED --> [*]
    FAILED --> [*]
    CANCELLED --> [*]
    EXPIRED --> [*]
```

`SUCCEEDED` nghĩa là **đủ số xác nhận cấu hình (mặc định 3 trên Sepolia)**, không phải finality. Trang chi tiết hiện thêm "đã finalized" khi block ≤ block tag `finalized` của RPC.

**Timeout không phải huỷ.** `EXPIRED` chỉ áp dụng cho operation **chưa** có tx hash (chưa phát đi). Khi đã có tx hash thì quá thời gian chờ chuyển sang `STALE` và backend **tiếp tục đối soát**: tx vẫn có thể vào block sau đó. Kết luận `FAILED` chỉ khi có bằng chứng on-chain: biên nhận `status = 0`, tx không khớp, hoặc nonce của ví đã được dùng bởi một tx khác không khớp operation.

### E.3 Kiểm giao dịch khi client gửi tx hash

Tất cả phải đúng, sai một điều là `FAILED` + `audit_log(result=mismatch)`:

1. `txHash` chưa gắn với operation nào khác (ràng buộc `UNIQUE` trên `operation.tx_hash`).
2. `eth_getTransactionByHash`: `chainId` = `expected_chain_id`; `from` = `expected_from` = `session.address`; `to` = `expected_to` (địa chỉ contract trong hồ sơ deployment); `input` = `expected_data` (so từng byte, nên đúng hàm, đúng tham số, đúng CID); `value` = 0.
3. Biên nhận: `status = 1`; có log của **đúng địa chỉ contract** với event mong đợi (`AlertPublished`, `OutcomeAttested`, `CertificateIssued`, `RoleGranted`/`RoleRevoked`, `Transfer`) và tham số khớp (ví dụ `evidenceCid` trong event = CID của bundle).
4. Đọc lại trạng thái sau giao dịch (ví dụ `getAlert(alertId)`), lưu kết quả vào `operation.result`.

### E.4 Tình huống bất thường

| Tình huống | Xử lý |
|---|---|
| Đổi account hoặc chain trong ví | Frontend đăng xuất, xin đăng nhập lại; operation đang chờ vẫn gắn với địa chỉ cũ; tx từ địa chỉ khác bị E.3 từ chối |
| Người dùng từ chối ký | `CANCELLED`; tạo operation mới để thử lại (preflight lại theo trạng thái mới) |
| Thử lại khi đã gửi | Không tạo operation mới cho cùng nghiệp vụ khi có operation `SUBMITTED`/`CONFIRMING`; trả operation đang có |
| Thao tác trùng nghiệp vụ | Trước khi dựng: đọc chuỗi (cảnh báo trùng khoá RB5, `outcome ≠ Pending`, `certificateOf ≠ 0`); có rồi thì trả kết quả sẵn có |
| Giao dịch bị thay thế (MetaMask "tăng tốc") | Hash mới có cùng `from`, `to`, `input`: frontend gửi hash mới qua `POST /submit`; backend chấp nhận nếu E.3 đúng và hash chưa dùng |
| Giao dịch bị huỷ (MetaMask "huỷ") | Operation chuyển `STALE` sau 30 phút; backend **tiếp tục đối soát**: trạng thái chuỗi (cảnh báo đã tồn tại? đã attest? đã mint?) khớp thì `SUCCEEDED` kèm tx tìm được qua event; nonce của ví đã bị tx khác dùng thì `FAILED`; chưa rõ thì giữ `STALE`. Không coi timeout là huỷ on-chain |
| RPC lỗi khi prepare | 503, không tạo operation |
| RPC lỗi khi kiểm tx | Giữ `SUBMITTED`, thử lại theo lịch poll; không đoán kết quả |
| Bước sau lỗi khi bước trước thành công | Bundle đã ghim mà publish lỗi: bundle giữ trạng thái `PINNED`, operation mới dùng lại cùng CID. Metadata NFT đã ghim mà mint lỗi: dùng lại `tokenURI` |

### E.5 Xác nhận, reorg, cache

- Mặc định `CONFIRMATIONS = 3` cho Sepolia, `1` cho Hardhat node.
- `chain_log` chỉ quét tới `latest − CONFIRMATIONS`; event mới hơn hiện "đang xác nhận".
- Cache `chain_log` trong tiến trình, khoá `(chainId, address)`, chỉ để hiển thị. Danh sách người giữ role lấy từ `AccessControlEnumerable` (v2) khi cần chính xác; lịch sử cấp role vẫn lấy từ event.
- `chain_log` đọc `deployBlock` từ `deployments/chain-<id>.json`; RPC log phải trả `chainId` khớp RPC chính, nếu không thì báo lỗi và không trộn dữ liệu.

---

## F. Quy trình nghiệp vụ

### F.1 Thiết lập hệ thống, cấp và thu hồi role

| Mục | Nội dung |
|---|---|
| Tác nhân | ADMIN (T1, ví deployer, MetaMask hoặc khoá cục bộ của Hardhat `keystore`; không nằm trên server backend) |
| Điều kiện trước | Artifact chuẩn build bằng profile `production`; `build.json` khớp commit; ví admin đủ ETH; địa chỉ 4 ví role đã thu từ 4 người (K3) |
| Luồng chính | 1. `ignition deploy` module `DepegGuard` trên Sepolia: Registry v2 (constructor nạp coin, admin), `setProvenance` (một lần), Certificate v2 (constructor `registry`), `grantRole` PUBLISHER, VERIFIER trên Registry, MINTER trên Certificate. 2. `hardhat verify` hai contract. 3. Kiểm tự động: `hasRole`, `getRoleMember`, `getProvenance`, `Certificate.registry()`. 4. Xuất `deployments/chain-11155111.json`. 5. Sau đó cấp/thu hồi qua trang Admin: backend dựng calldata, ví admin ký |
| Nhánh lỗi | Ignition dừng giữa chừng: chạy lại, Ignition tiếp tục từ nhật ký, không deploy lặp (đã kiểm trên Hardhat node 29/11). Grant cho địa chỉ đang giữ role xung đột: Ignition chạy thử thấy revert `ConflictingRole` (RB12) nên không gửi tx lỗi, **nhưng các bước trước đó đã chạy** (đã kiểm: contract, `grantPublisher`, `setProvenance` xong, `grantVerifier` bị chặn). Vì vậy trước khi deploy Sepolia phải kiểm tham số: publisher, verifier khác 0, khác nhau, khác ví deployer. Verify lỗi do lệch profile: build lại bằng `production` |
| Trạng thái sau | Hai contract đã verify; mỗi role đúng một chủ dự kiến |
| Giao dịch | 2 deploy, 1 `setProvenance`, 3 `grantRole` |
| Nghiệm thu | Mọi dòng tự kiểm OK; Etherscan hiện source; bảng địa chỉ ở §0.3 được cập nhật |

**Giao dịch revert cố ý để làm bằng chứng** (RB1–RB12, NC1–NC3): chỉ T1 gửi bằng task Hardhat `evidence:revert` (thay `interact.py --send`) với `gas` truyền sẵn; không có nút nào trên giao diện làm việc này.

### F.2 Chứng minh sở hữu ví, đăng nhập, kết thúc phiên

| Mục | Nội dung |
|---|---|
| Tác nhân | Bất kỳ ai có MetaMask |
| Điều kiện trước | Ví ở chain cấu hình |
| Luồng chính | §D.2 |
| Nhánh lỗi | Sai chain: frontend đề nghị `switchChain`. Từ chối ký: không có phiên. Nonce hết hạn/đã dùng: 401, lấy nonce mới. Chữ ký sai địa chỉ: 401 + log |
| Trạng thái sau | Phiên hợp lệ; `/api/auth/me` trả role hiện tại |
| Nghiệm thu | Dùng lại chữ ký cũ bị từ chối; đổi account trong ví làm mất phiên; logout làm request kế 401 |

### F.3 Chuẩn bị bằng chứng và công bố cảnh báo

| Mục | Nội dung |
|---|---|
| Tác nhân | PUBLISHER |
| Điều kiện trước | Phiên; `hasRole(PUBLISHER)`; dòng `alerts.json` có PDF (bắt buộc) và PNG nếu `shapFigure` khác null |
| Luồng chính | 1. `POST /api/evidence/bundles {localId}`: có bundle `PINNED` cho `(localId, chainId, registry)` thì dùng lại; chưa có thì mã hoá (AES-256-GCM, bọc cho vault + recovery), ghim từng `.enc`, ghim manifest v2, lưu CID. 2. `POST /api/operations {kind: publish, localId}`: kiểm RB2–RB4 phía app, tìm trùng RB5, preflight, trả calldata. 3. Ví ký. 4. `POST /api/operations/{id}/submit`. 5. Backend kiểm §E.3, đợi đủ xác nhận, lưu `alertId` |
| Nhánh lỗi | Thiếu PDF: 422, báo T2. Pinata lỗi: bundle `PIN_FAILED`, thử lại dùng lại `.enc` đã có (CID ổn định). Trùng: trả `alertId` sẵn có. Các nhánh ví/RPC: §E.4 |
| Trạng thái sau | Cảnh báo `Pending`; bundle `PUBLISHED` gắn `alertId` |
| Giao dịch | 1 `publishAlert` |
| Nghiệm thu | `getAlert(alertId).evidenceCid` = CID manifest; manifest tải được qua gateway; EV1–EV3 đúng |

### F.4 Xác minh kết quả

| Mục | Nội dung |
|---|---|
| Tác nhân | VERIFIER (khác ví Publisher của cảnh báo) |
| Điều kiện trước | Phiên; `hasRole(VERIFIER)`; `Pending`; hết horizon |
| Luồng chính | `POST /api/operations {kind: attest, alertId}` → backend tìm dòng `alerts.json` khớp `(coin, predTs, horizonH, dir)`, lấy `realizedDevBps` (DATA1), trả kèm kết quả dự kiến → ví ký → kiểm §E.3 + `OutcomeAttested` |
| Nhánh lỗi | Không khớp dữ liệu đóng băng: 409. Verifier là publisher: preflight báo RB9. Đã xác minh: trả kết quả sẵn có |
| Trạng thái sau | ConfirmedDepeg hoặc NoDepeg, bất biến |
| Nghiệm thu | Kết quả on-chain = `expectedOutcome` của `alerts.json` |

### F.5 Mint, xác thực, chuyển NFT

| Mục | Nội dung |
|---|---|
| Tác nhân | MINTER (cấp), bất kỳ ai (xác thực), chủ NFT (chuyển) |
| Điều kiện trước | ConfirmedDepeg; `certificateOf(alertId) == 0`; `hasRole(MINTER)` **trên Certificate** |
| Luồng chính | 1. Trang cảnh báo hiện nút "Cấp chứng nhận" khi đọc thấy ConfirmedDepeg và chưa có token. **Người giữ MINTER bấm**; event `OutcomeAttested` chỉ làm giao diện cập nhật. 2. Backend dựng metadata ERC-721, ghim → `tokenURI`. 3. Dựng `mintCertificate(to = alert.publisher, alertId, tokenURI)`, preflight, ví ký. 4. Contract đọc `Registry.getAlert`, kiểm NC2–NC3, mint và ghi `alertOf`/`certificateOf` **trong cùng giao dịch**. 5. Backend kiểm §E.3 + `CertificateIssued`. 6. Xác thực: `verifyCertificate(tokenId)` so với `getAlert` và metadata. 7. Chuyển: chủ NFT ký `safeTransferFrom` (backend dựng calldata, kiểm `ownerOf == session.address`) |
| Nhánh lỗi | NoDepeg/Pending: không có nút; gọi thẳng thì revert NC2. Mint trùng: revert NC3, app trả token sẵn có. Metadata ghim xong mà mint lỗi: dùng lại `tokenURI` |
| Trạng thái sau | Token tồn tại, liên kết hai chiều |
| Nghiệm thu | `verifyCertificate` khớp; tx `Transfer` khi chuyển; tx revert khi mint NoDepeg (bằng chứng) |

### F.6 Truy xuất và giải mã bằng chứng

| Mục | Nội dung |
|---|---|
| Tác nhân | Bất kỳ ai (manifest), VERIFIER (tệp gốc) |
| Điều kiện trước | Cảnh báo có `evidenceCid` thật |
| Luồng chính | 1. `GET /api/alerts/{id}/evidence`: manifest công khai + kết quả kiểm EV3. 2. `GET /api/alerts/{id}/evidence/files/{name}`: `require_role(registry, VERIFIER)` → đọc `getAlert` → tải manifest → EV3 → tải `.enc` → kiểm `sha256Enc` → mở khoá AES bằng vault theo `keyId` → giải mã GCM → kiểm `sha256Plain` → trả tệp `no-store` → `audit_log` |
| Nhánh lỗi | Không role 403; RPC lỗi 503; gateway lỗi 502 (thử gateway dự phòng); manifest không khớp 409; hash/tag sai 422; không có `keyId` khả dụng 500 + cảnh báo vận hành |
| Trạng thái sau | Không đổi on-chain; có dòng nhật ký |
| Nghiệm thu | Verifier tải được PDF, PNG; ví không role bị 403; sửa 1 byte `.enc` bị 422; thu hồi role rồi tải lại bị 403 |

---

## G. Ràng buộc logic

Loại: **C** cưỡng chế bằng contract · **A** cưỡng chế bằng backend · **V** quy ước vận hành.

### G.1 Registry v2

| Mã | Quy tắc | Lý do | Loại / nơi | Hiện trạng | Test | Nghiệm thu |
|---|---|---|---|---|---|---|
| RB1 | Chỉ PUBLISHER publish, chỉ VERIFIER attest | Tách lập/duyệt | C `onlyRole` | Đã hiện thực (v1) | `test_contracts`; Hardhat `RegistryPublish.t.sol`, `RegistryAttest.t.sol` | Tx revert `AccessControlUnauthorizedAccount` |
| RB2 | `scoreE9, thetaE9 ≤ 1e9`, `scoreE9 ≥ thetaE9` | Chỉ công bố khi vượt ngưỡng đã khoá | C | v1 | có; fuzz v2 | Revert đúng câu |
| RB3 | `horizonH ∈ {1, 6, 24}` | Khớp mô hình | C | v1 | có; fuzz v2 | |
| RB4 | Coin ∈ {DAI, USDC, USDT, USDe, UST} | Phạm vi nghiên cứu | C | v1 | có | |
| RB5 | Không trùng `keccak256(abi.encode(coin, predTs, horizonH, dir))` | Không công bố lại | C + A (tìm trước) | v1; thiếu ca bằng chứng | có; thêm ca `trung-lap` | Tx revert `canh bao da ton tai` |
| RB6 | Attest khi `block.timestamp ≥ predTs + horizonH·1h` | Không xác minh sớm | C | v1 | có; fuzz v2 | Tx revert; báo cáo nói rõ replay |
| RB7 | Attest một lần | Kết quả bất biến | C | v1; thiếu ca bằng chứng | có; thêm ca | |
| RB8 | Cảnh báo phải tồn tại | | C | v1 | có | |
| RB9 | `msg.sender != alert.publisher` khi attest (kể cả khi người công bố sau đó được đổi sang VERIFIER) | Không tự xác minh | C | **Đã hiện thực (v2, chưa deploy)** | `tests/test_registry_v2.py` | Tx revert `khong tu xac minh` |
| RB10 | `bytes(evidenceCid).length` trong [1, `MAX_CID_LENGTH` = 100] | Phải có bằng chứng, giới hạn gas | C + A (EV1) | **Đã hiện thực (v2, chưa deploy)**; kiểm CID thật vẫn ở tầng app (EV1) | `tests/test_registry_v2.py` | Revert `evidenceCid khong hop le` |
| RB11 | Chấm Down `≤ −100`, Up `≥ +100` | Định nghĩa nhãn `R_n1_1pct`; ngưỡng ở attest | C | v1 | có (biên ±100); fuzz v2 | Khớp 14/14 |
| RB12 | Một địa chỉ giữ **tối đa một** trong {ADMIN, PUBLISHER, VERIFIER} trên Registry | Tách quyền **theo địa chỉ** ở mức contract. **Không** chứng minh hai địa chỉ thuộc hai người độc lập: một người vẫn có thể giữ hai ví. Tách người là quy ước vận hành OP1 | C (`_grantRole` override gọi `super`) | **Đã hiện thực (v2, chưa deploy)**; cấp lại cùng role không lỗi | `tests/test_registry_v2.py` | Grant VERIFIER cho ví PUBLISHER revert `ConflictingRole` |
| PROV1 | `setProvenance` chỉ ADMIN | | C | v1 | có | |
| PROV2 | `setProvenance` chỉ được gọi **một lần**, hai băm khác 0, phát `ProvenanceSet(codeTreeSha256, xySha256, setBy)`. Không có trường phiên bản on-chain: đặt một lần nên phiên bản là bất biến; phiên bản dữ liệu ghi ở manifest (DATA2) | Provenance bất biến, có dấu vết | C | **Đã hiện thực (v2, chưa deploy)** | `tests/test_registry_v2.py` | Gọi lần 2 revert `provenance da dat`; băm 0 revert `provenance rong` |

### G.2 Certificate v2

| Mã | Quy tắc | Lý do | Loại | Hiện trạng | Test | Nghiệm thu |
|---|---|---|---|---|---|---|
Hiện trạng cập nhật 29/11 (CV2): **cả 8 ràng buộc đã hiện thực trong `contracts/DepegEventCertificate.sol` v2, có test, chưa deploy.** Tệp test (thư mục `test/solidity/`, `test/nodejs/`): `CertificateMint.t.sol` (Mint), `CertificateReentrancy.t.sol` (Reentrancy), `CertificateTransfer.t.sol` (Transfer), `CertificateInvariant.t.sol` (Invariant), `certificate.test.ts` (TS, luồng 14 dòng `alerts.json`).

| Mã | Quy tắc | Lý do | Loại | Hiện trạng | Test | Nghiệm thu |
|---|---|---|---|---|---|---|
| NC1 | Chỉ MINTER (trên Certificate) mint | Quyền độc lập với Registry | C | **Đã hiện thực (v2)** | Mint, TS | Revert `AccessControlUnauthorizedAccount`; role trên Registry không thay MINTER |
| NC2 | `getAlert(alertId)` tồn tại và `outcome == ConfirmedDepeg` | Chỉ chứng nhận cảnh báo đúng | C (gọi Registry) | **Đã hiện thực (v2)** | Mint (fuzz theo kết quả attest), Invariant, TS | Pending/NoDepeg revert `chua xac nhan depeg`; không tồn tại revert `alert khong ton tai` (lỗi của Registry) |
| NC3 | Mỗi `alertId` tối đa 1 token, kể cả khi bị gọi lại qua callback `onERC721Received` trong `_safeMint` | Không phát hành chồng | C | **Đã hiện thực (v2)** | Reentrancy (receiver độc hại nuốt lỗi / để lỗi nổi lên), Transfer, Invariant, TS | Mint lần 2 revert `da cap chung nhan`; mint lồng từ callback revert; mint lồng cho cảnh báo **khác** hợp lệ và liên kết đúng |
| NC8 | Lần cấp đầu bắt buộc `to == alert.publisher`; sau đó chuyển tự do theo ERC-721 | Chứng nhận cấp cho đúng người công bố | C | **Đã hiện thực (v2)** | Mint, Invariant | Mint với `to` khác revert `sai nguoi nhan`; publisher bị thu hồi role vẫn nhận được |
| NC4 | `registry` `immutable`, có code | Không trỏ nhầm | C | **Đã hiện thực (v2)** | Mint, `check:local` | Constructor với `address(0)` hoặc EOA revert `registry khong hop le`. **Giới hạn:** chỉ kiểm có code, không kiểm đúng là Registry; bước kiểm sau deploy (EQ4) kiểm `registry()` và giá trị immutable trỏ đúng Registry |
| NC5 | Liên kết alert ↔ token ghi trong giao dịch mint | Không trạng thái dở dang | C | **Đã hiện thực (v2)** | Mint, Reentrancy (đọc lại trong callback), Invariant | `alertOf`, `certificateOf`, `verifyCertificate` khớp ngay, kể cả khi đọc từ trong callback |
| NC6 | Chuyển theo ERC-721 | Nghiệp vụ "chuyển" | C (OZ) | **Đã hiện thực (v2)** | Transfer, TS | `Transfer`; dữ liệu chứng nhận giữ nguyên; chủ mới không mint lại được; không có `burn` |
| NC7 | `tokenURI` không rỗng | Metadata xác thực được | C | **Đã hiện thực (v2)** | Mint (fuzz uri) | `uri` rỗng revert `uri rong`; không giới hạn độ dài (D3) |

### G.3 Backend, bằng chứng, dữ liệu, vận hành

| Mã | Quy tắc | Lý do | Loại | Hiện trạng | Test |
|---|---|---|---|---|---|
| AU1 | Mọi API đổi trạng thái cần phiên SIWE hợp lệ | Chặn L1 | A | Thiết kế | T-AUTH, T-GUARD |
| AU2 | Nonce một lần, 5 phút, khớp domain, URI, chainId của cấu hình | Chống replay chữ ký | A | Thiết kế | T-AUTH |
| AU3 | Phiên phía server, idle 30 phút, tối đa 8 giờ, thu hồi được | | A | Thiết kế | T-AUTH |
| AU4 | CSRF token + kiểm `Origin` cho request đổi trạng thái | Chặn L2 | A | Thiết kế | T-AUTH |
| AU5 | `hasRole` trực tiếp mỗi thao tác nhạy cảm; RPC lỗi → 503 | Thu hồi có hiệu lực; fail-closed | A | Thiết kế | T-GUARD |
| TX1 | Calldata chỉ do backend dựng từ artifact chuẩn | Không lệch tham số | A | Thiết kế | T-OP |
| TX2 | Kiểm tx theo §E.3 (chain, from, to, input, value, status, event đúng contract) | Liên kết danh tính request với giao dịch | A | Thiết kế | T-OP-VERIFY-* |
| TX3 | Một tx hash chỉ hoàn thành một operation | Chống dùng lại | A (UNIQUE) | Thiết kế | T-OP-REPLAY |
| TX4 | `SUCCEEDED` khi đủ `CONFIRMATIONS`; reorg đưa về `SUBMITTED` | Phân biệt xác nhận và finality | A | Thiết kế | T-OP-REORG (Hardhat node `evm_revert`) |
| EV1 | Trên Sepolia, CID phải là CIDv0/CIDv1 hợp lệ, không `dryrun-`, và tải được manifest trước khi dựng publish | Bằng chứng thật | A | Thiết kế | T-EV |
| EV2 | Bundle đủ PDF (bắt buộc), PNG (khi có `shapFigure`), manifest JSON | Rubric mục 3 | A | Mã hoá có; PDF chưa có | T-EV |
| EV3 | Manifest khớp cảnh báo on-chain (coin, predTs, horizonH, dir, scoreE9, thetaE9, devSignedBps) và provenance on-chain | Không ghép nhầm | A | Thiết kế | T-EV |
| EV4 | `sha256Enc`, tag GCM, `sha256Plain` đúng | Toàn vẹn | A | Giải mã có kiểm tag | `test_crypto`, T-EV |
| EV5 | Chỉ VERIFIER giải mã, qua backend, `no-store`, ghi nhật ký | RBAC | A | Thiết kế | T-EV-GET |
| EV6 | Metadata NFT chứa `alertId`, `evidenceCid`, `registry`, `chainId`, `attestTx` khớp on-chain | NFT khớp cảnh báo | A | Thiết kế | T-NFT-META |
| DATA1 | `realizedDevBps` lấy từ dòng `alerts.json` khớp; không cho nhập tay trong MVP | Nguồn và độ tin cậy | A | Gợi ý điền sẵn có; chặn: thiết kế | T-OP-ATTEST |
| DATA2 | Manifest ghi `dataSource` (`alerts.json` `schemaVersion`, `generatedAt`) và `provenance` (`codeTreeSha256`, `xySha256`, `freezeTag`, `provenanceVersion`) | Phiên bản dữ liệu | A | Một phần (v1) | T-EV |
| OP1 | Bốn role do bốn người giữ (K3); Admin không giữ role nghiệp vụ (RB12 cưỡng chế) | Tách người | V + C | Hiện Kiên giữ Publisher và Verifier | Kiểm `getRoleMember` khi deploy |
| OP2 | Khoá ví chỉ trong MetaMask của chủ; khoá vault, JWT, RPC chỉ trong `.env`/`secrets/` của máy backend | An toàn | V + `.gitignore` | Thiết kế | Rà `git ls-files` trước mỗi commit |
| OP3 | Chỉ ví testnet | | V | | |

---

## H. Contract v2 và liên kết

### H.1 Thay đổi contract (tách khỏi việc đổi công cụ)

Đổi sang Hardhat, React hay FastAPI **không** buộc đổi ABI hay deploy lại. Contract v2 được đề xuất vì các lý do nghiệp vụ riêng:

| Thay đổi | Lý do | ABI |
|---|---|---|
| Registry: RB9, RB10, RB12 | Tách quyền thật (L7), bằng chứng bắt buộc | Không đổi chữ ký; thêm câu revert |
| Registry: kế thừa `AccessControlEnumerable` | Liệt kê người giữ role trên chuỗi (`getRoleMember`, `getRoleMemberCount`), không phải dựng lại từ log | Thêm hàm view |
| Registry: PROV2, event `ProvenanceSet` | Provenance bất biến, có dấu vết (L10) | Thêm event; `setProvenance` giữ chữ ký |
| Certificate: viết theo H.2 (**xong 29/11**) | Đang là khung | Constructor mới, bỏ `linkCertificate`, thêm hàm view, event và `AccessControlEnumerable` |

`publishAlert`, `attestOutcome`, `getAlert`, `getAlertsByCoin`, struct `Alert`, `AlertPublished`, `OutcomeAttested` **giữ nguyên**. Vì hành vi Registry đổi nên cần deploy Registry v2 mới (K6); mọi `localId` dùng lại được trên Registry mới.

### H.2 Certificate v2

| Mục | Chốt |
|---|---|
| Kế thừa | `ERC721URIStorage`, **`AccessControlEnumerable`** (D1, chốt 29/11: thay `AccessControl` để trang Vai trò liệt kê người giữ MINTER và bước kiểm sau deploy dùng `getRoleMember` giống Registry) |
| Constructor | `constructor(address registry_)`: `require(registry_.code.length > 0, "registry khong hop le")`; `registry = IDepegRegistry(registry_)` (`immutable`); admin = `msg.sender`. Chưa cấp MINTER cho ai |
| Interface | `IDepegRegistry.getAlert(uint256) returns (DepegRegistry.Alert memory)`, khai trong `DepegEventCertificate.sol`, import struct từ `DepegRegistry.sol` |
| `mintCertificate(address to, uint256 alertId, string uri) onlyRole(MINTER_ROLE) returns (uint256 tokenId)` | **Thứ tự kiểm (D2, khoá bằng test):** NC1 (role) → NC7 `uri rong` → NC3 `da cap chung nhan` (trước khi gọi Registry: lỗi rõ, rẻ gas) → tồn tại (`alert khong ton tai` của Registry) → NC2 `chua xac nhan depeg` → NC8 `sai nguoi nhan`. Token ID **bắt đầu từ 1** (`tokenId = ++_last`; mint lỗi không tăng). **Chống gọi lại (checks-effects-interactions):** ghi `certificateOf[alertId]` và bản ghi token `{alertId, issuer = msg.sender, issuedAt = block.timestamp}` → `_setTokenURI` (phát `MetadataUpdate`) → emit `CertificateIssued` → `_safeMint` **cuối cùng** (callback gọi lại mint cùng `alertId` gặp NC3). Thứ tự log: `MetadataUpdate`, `CertificateIssued`, `Transfer` |
| `uri` | Chỉ kiểm không rỗng, không giới hạn độ dài (D3). Backend dựng `ipfs://<CID>` của metadata (§I.8, nội dung do T2) |
| Event | `CertificateIssued(uint256 indexed tokenId, uint256 indexed alertId, address indexed to, address issuer)` (D4) |
| `linkCertificate` | **Bỏ**: liên kết đã ghi trong mint |
| View | `verifyCertificate(tokenId) → (alertId, issuer, issuedAt)` (giữ chữ ký, revert `ERC721NonexistentToken` nếu không tồn tại), `certificateOf(alertId)` (0 = chưa cấp), `alertOf(tokenId)` (revert nếu không tồn tại, vì 0 không phải alertId hợp lệ), `registry()` |
| Không có | Hàm `burn`, setter cho `registry`, giới hạn quyền chuyển. Publisher là contract không cài `onERC721Received` thì **không cấp được** (`ERC721InvalidReceiver`) |
| Trigger | Người giữ MINTER bấm (§F.5). Event không tự gửi giao dịch; dịch vụ tự mint ngoài MVP |
| Retry | App đọc `certificateOf` trước; NC3 chặn on-chain; `tokenURI` đã ghim được dùng lại |

**Mốc đóng băng ABI Registry v2 (29/11/2026, G1-a)**

| Mục | Giá trị |
|---|---|
| Tệp | `deployments/abi/DepegRegistry.json`, 30 mục (25 của v1 giữ nguyên + 5 mục thêm: `ConflictingRole`, `ProvenanceSet`, `MAX_CID_LENGTH`, `getRoleMember`, `getRoleMemberCount`) |
| sha256 ABI chuẩn hoá (json `sort_keys`, không khoảng trắng) | `50d2f29e17f3f19cda8169c6b26cc2c240acb305b64a4aea7a27333d79924d4e` (trùng `abiSha256` trong `build-hh/export/build.json`) |
| sha256 `contracts/DepegRegistry.sol` | `749c6e95a91783de84e9e0ecbfeb5fbbc587602d79dc0eb13cbf9df96869bc28` |
| Khoá bằng test | `tests/test_abi_freeze.py`: ABI đổi là test đỏ. Đổi sau mốc này phải được T1 duyệt, ghi vào §H và báo cả nhóm, rồi mới cập nhật hằng `FROZEN` |
| Bằng chứng | 55 test Solidity (21 fuzz × 512 lượt, 3 invariant × 128 lượt; profile `deep`: 10.000 lượt / 512 lượt, đều pass), 5 test TS, pytest 265 pass ở cả hai nguồn artifact, EQ1–EQ4 đạt; mutation thử 8 lỗi cố ý (bỏ RB9, RB12, PROV2, nới RB10, lệch biên RB6, lệch ngưỡng RB11 hai hướng): đều bị test bắt |

**Mốc đóng băng ABI Certificate v2 (29/11/2026, CV2)**

| Mục | Giá trị |
|---|---|
| Tệp | `deployments/abi/DepegEventCertificate.json`, 47 mục. So với khung v1 (42 mục): bỏ `linkCertificate`; constructor `()` → `(address)`; thêm `CertificateIssued`, `alertOf`, `certificateOf`, `registry`, `getRoleMember`, `getRoleMemberCount`. `mintCertificate`, `verifyCertificate` giữ chữ ký |
| sha256 ABI chuẩn hoá | `dea7c187aa32e61f0197424d0070d1c72e257a68c03ff459b8119fb55506c5d5` (trùng ABI export của Hardhat) |
| sha256 `contracts/DepegEventCertificate.sol` | `c21c7cd93c8e2b07f2e0c8b80aac53837966efe12c23f5787684d9697f877d88` (bản LF trong cây làm việc; với `core.autocrlf` bản checkout có thể khác, xem lưu ý EQ5 ở §C.4) |
| Khoá bằng test | `tests/test_abi_freeze.py`: sha256 + test diễn giải các điểm đã chốt (K5, D1, D4). Quy tắc đổi như Registry |
| Bằng chứng | 77 test Solidity cho Certificate (4 fuzz × 512 lượt, 4 invariant × 128 lượt; profile `deep` đều pass) → tổng 132; 9 test TS mới (tổng 14) gồm luồng 14 dòng `alerts.json`: 12 cảnh báo Confirmed được cấp token 1..12, 2 NoDepeg bị chặn; pytest 267 pass (`--eq` 275); EQ4 23/23 dòng trên Hardhat node; mutation 16/16 lỗi cố ý bị bắt (bỏ NC3/NC4/NC7/NC8, `_safeMint` trước khi ghi trạng thái, `_mint` thay `_safeMint`, token từ 0, issuer/issuedAt/event sai, view không kiểm tồn tại, đổi thứ tự NC3–NC8, không ghi liên kết, không lưu URI). Mutant tương đương duy nhất: đổi chỗ NC3 với bước gọi Registry (cảnh báo đã cấp chắc chắn Confirmed, chỉ khác gas) |
| Thay đổi công cụ đi kèm | `scripts-hh/export-artifacts.mjs` xuất thêm `immutableReferences`; `tests/test_eq_pipeline.py` che vùng immutable khi so bytecode (EQ2) |

### H.3 Hai sổ quyền

Registry (`DEFAULT_ADMIN_ROLE`, `PUBLISHER_ROLE`, `VERIFIER_ROLE`) và Certificate (`DEFAULT_ADMIN_ROLE`, `MINTER_ROLE`) độc lập. Thu hồi ở sổ này không ảnh hưởng sổ kia. Trang Vai trò hiện hai bảng, mỗi bảng ghi rõ contract; backend kiểm `require_role(contract, role)` với contract đúng.

### H.4 Giao thức giữa thành phần

| Liên kết | Giao thức | Kích hoạt |
|---|---|---|
| Certificate → Registry | `STATICCALL` trong EVM khi mint | Giao dịch mint |
| Frontend → Backend | HTTPS JSON (REST), cookie phiên, `X-CSRF-Token` | Thao tác người dùng |
| Frontend → MetaMask | EIP-1193 (`eth_requestAccounts`, `personal_sign`, `eth_sendTransaction`, `wallet_switchEthereumChain`) | Người dùng xác nhận |
| MetaMask → chuỗi | JSON-RPC `eth_sendRawTransaction` | Sau khi ký |
| Backend → chuỗi | JSON-RPC (`eth_call`, `eth_getTransactionByHash`, `eth_getTransactionReceipt`, `eth_getLogs`, `eth_getBlockByNumber("finalized")`) | Request, poll operation |
| Frontend → chuỗi (đọc) | JSON-RPC qua transport của wagmi | Hiển thị số liệu trực tiếp |
| Backend → IPFS | HTTPS REST Pinata (JWT), gateway HTTPS | Bundle, truy xuất, metadata |

---

## I. Sơ đồ, dữ liệu và API

Nhãn: **[Hiện trạng]** đúng với `3056006`; **[Thiết kế đích]** sau §L. Kế thừa `T3_Update.md` §5 và `CHUAN_BI_CAU_HOI_NHOM.md` §1; đã sửa: tách bên ký, thêm kiểm tx, nhánh lỗi, bỏ `CoNFT` khỏi enum Registry, bỏ `linkCertificate`.

### I.1 Kiến trúc

§B.2 [Thiết kế đích]. Hiện trạng: Flask render trang, server giữ khoá Publisher/Verifier và tự ký, không có SQLite, không có đăng nhập.

### I.2 Đăng nhập và kiểm quyền [Thiết kế đích]

```mermaid
sequenceDiagram
    autonumber
    actor U as Người dùng
    participant FE as React + wagmi
    participant MM as MetaMask
    participant API as FastAPI
    participant DB as SQLite
    participant R as Registry (RPC)

    U->>FE: Kết nối ví
    FE->>MM: eth_requestAccounts, kiểm chainId
    MM-->>FE: địa chỉ A, chain 11155111
    FE->>API: POST /api/auth/nonce {A, chainId}
    API->>DB: auth_nonce{message, A, hết hạn 5 phút}
    API-->>FE: {nonceId, message EIP-4361}
    FE->>MM: personal_sign(message)
    MM-->>FE: chữ ký
    FE->>API: POST /api/auth/verify {nonceId, chữ ký}
    API->>API: recover_message = A? domain, URI, chain đúng? nonce còn hạn?
    alt sai
        API-->>FE: 401
    else đúng
        API->>DB: nonce đã dùng; session{id, A, csrf}
        API-->>FE: Set-Cookie dg_session (HttpOnly) + csrfToken
    end
    FE->>API: GET /api/auth/me
    API->>R: hasRole(PUBLISHER, A), hasRole(VERIFIER, A)...
    alt RPC lỗi
        API-->>FE: 503
    else
        API-->>FE: {A, roles}
    end
    Note over FE,MM: Đổi account hoặc chain trong ví → FE gọi logout, xin đăng nhập lại
```

### I.3 Cấp và thu hồi role [Thiết kế đích]

```mermaid
sequenceDiagram
    autonumber
    actor AD as ADMIN
    participant IG as Hardhat Ignition (máy T1)
    participant FE as React
    participant MM as MetaMask ADMIN
    participant API as FastAPI
    participant R as Registry v2
    participant N as Certificate v2

    AD->>IG: ignition deploy --network sepolia
    IG->>R: deploy, setProvenance (một lần)
    IG->>N: deploy(registry)
    IG->>R: grantRole PUBLISHER, VERIFIER
    IG->>N: grantRole MINTER
    IG-->>AD: deployments/chain-11155111.json
    AD->>IG: hardhat verify (cùng profile production)
    Note over AD,N: Sau deploy: thu hồi qua giao diện
    AD->>FE: chọn contract, role, địa chỉ X, "Thu hồi"
    FE->>API: POST /api/operations {kind: revokeRole, contract, role, X} (CSRF)
    API->>R: hasRole(DEFAULT_ADMIN_ROLE, AD); eth_call revokeRole from AD
    API-->>FE: {opId, to, data}
    FE->>MM: sendTransaction
    MM->>R: revokeRole(role, X)
    FE->>API: POST /api/operations/{id}/submit {txHash}
    API->>R: getTransaction + receipt: from, to, input, event RoleRevoked
    API-->>FE: SUCCEEDED sau 3 xác nhận
    Note over API,R: Request kế của X: hasRole = false → 403
```

### I.4 Công bố bằng chứng và cảnh báo [Thiết kế đích]

```mermaid
sequenceDiagram
    autonumber
    actor P as PUBLISHER
    participant FE as React
    participant MM as MetaMask
    participant API as FastAPI
    participant DB as SQLite
    participant I as Pinata
    participant R as Registry v2

    P->>FE: chọn localId, "Chuẩn bị bằng chứng"
    FE->>API: POST /api/evidence/bundles {localId}
    API->>R: hasRole(PUBLISHER, P)
    API->>DB: bundle PINNED của localId trên Registry này?
    alt chưa có
        API->>API: AES-256-GCM từng tệp, RSA-OAEP bọc khoá (vault, recovery)
        API->>I: pin .enc, pin manifest v2
        alt Pinata lỗi
            API->>DB: PIN_FAILED (giữ .enc)
            API-->>FE: 502, thử lại được
        end
        API->>DB: PINNED, CID
    end
    API-->>FE: bundle {manifestCid}
    P->>FE: "Công bố"
    FE->>API: POST /api/operations {kind: publish, localId}
    API->>R: tìm trùng RB5; eth_call publishAlert from P
    alt trùng hoặc sẽ revert
        API-->>FE: alertId sẵn có hoặc lý do
    end
    API->>DB: operation PREPARED {expected to, data, from, chain}
    API-->>FE: {opId, to, data}
    FE->>MM: sendTransaction
    alt từ chối ký
        FE->>API: POST /cancel → CANCELLED
    else đã ký
        MM->>R: publishAlert(...)
        FE->>API: POST /submit {txHash}
        API->>R: getTransaction: chain, from, to, input = expected
        API->>R: receipt: status 1, AlertPublished từ đúng Registry, cid khớp
        API->>DB: CONFIRMING → SUCCEEDED (3 xác nhận), alertId
        API-->>FE: alertId, link Etherscan, link manifest
    end
```

### I.5 Xác minh và cấp NFT [Thiết kế đích]

```mermaid
sequenceDiagram
    autonumber
    actor V as VERIFIER
    actor T as MINTER
    participant FE as React
    participant MM as MetaMask
    participant API as FastAPI
    participant I as Pinata
    participant R as Registry v2
    participant N as Certificate v2

    V->>FE: "Xác minh" alertId
    FE->>API: POST /api/operations {kind: attest, alertId}
    API->>R: hasRole(VERIFIER, V); getAlert
    API->>API: realizedDevBps từ alerts.json (DATA1)
    API->>R: eth_call attestOutcome from V (RB6-RB9)
    API-->>FE: {opId, to, data, kết quả dự kiến}
    FE->>MM: sendTransaction
    MM->>R: attestOutcome
    R-->>MM: OutcomeAttested
    FE->>API: submit txHash → kiểm §E.3 → SUCCEEDED
    alt NoDepeg
        FE-->>V: cảnh báo sai được ghi nhận, không có nút cấp
    else ConfirmedDepeg
        Note over FE,N: Giao diện cập nhật từ trạng thái chuỗi; MINTER tự bấm
        T->>FE: "Cấp chứng nhận"
        FE->>API: POST /api/operations {kind: mint, alertId}
        API->>N: hasRole(MINTER, T); certificateOf(alertId) = 0?
        API->>I: pin metadata ERC-721 → tokenURI
        API->>N: eth_call mintCertificate from T
        API-->>FE: {opId, to, data}
        FE->>MM: sendTransaction
        MM->>N: mintCertificate(publisher, alertId, tokenURI)
        N->>R: getAlert(alertId)
        R-->>N: outcome = ConfirmedDepeg
        N->>N: NC2, NC3, mint, ghi alertOf/certificateOf
        FE->>API: submit txHash → kiểm CertificateIssued
        API-->>FE: tokenId
    end
```

### I.6 Truy xuất, giải mã [Thiết kế đích]

```mermaid
sequenceDiagram
    autonumber
    actor U as Người xin xem
    participant FE as React
    participant API as FastAPI
    participant R as Registry v2
    participant G as Gateway IPFS
    participant K as Vault RSA
    participant DB as audit_log

    U->>FE: mở PDF của alertId
    FE->>API: GET /api/alerts/{id}/evidence/files/audit_report.pdf (cookie)
    API->>R: hasRole(VERIFIER, U)
    alt RPC lỗi
        API-->>FE: 503
    else không có role
        API->>DB: denied
        API-->>FE: 403
    else có role
        API->>R: getAlert → evidenceCid
        API->>G: manifest
        API->>API: EV3 manifest ↔ cảnh báo
        API->>G: .enc theo CID trong manifest
        API->>API: sha256Enc
        API->>K: mở khoá AES theo keyId
        API->>API: AES-GCM, sha256Plain
        alt sai
            API-->>FE: 409 hoặc 422
        else đúng
            API->>DB: ok
            API-->>FE: tệp, Cache-Control: no-store
        end
    end
```

### I.7 Trạng thái

**Cảnh báo trong Registry [Hiện trạng, giữ ở v2]:**

```mermaid
stateDiagram-v2
    [*] --> Pending: publishAlert (PUBLISHER, RB1-RB5, RB10)
    Pending --> ConfirmedDepeg: attestOutcome, lệch thực chạm ±100 bps (VERIFIER ≠ publisher)
    Pending --> NoDepeg: attestOutcome, chưa tới 100 bps
    ConfirmedDepeg --> [*]
    NoDepeg --> [*]: cảnh báo sai, vẫn công khai
```

**Chứng nhận, suy ra từ Certificate + Registry [Thiết kế đích]:**

```mermaid
stateDiagram-v2
    [*] --> KhongDuDieuKien: outcome khác ConfirmedDepeg
    KhongDuDieuKien --> ChuaCap: Registry chuyển sang ConfirmedDepeg
    [*] --> ChuaCap: outcome = ConfirmedDepeg và certificateOf = 0
    ChuaCap --> DaCap: mintCertificate (MINTER, NC1-NC5, NC7)
    DaCap --> DaCap: safeTransferFrom (đổi chủ, alertId giữ)
```

**Operation:** §E.2. **Bundle bằng chứng:** `NEW → ENCRYPTED → PINNED → PUBLISHED`, nhánh `PIN_FAILED → (retry) PINNED`.

### I.8 Mô hình dữ liệu

**On-chain Registry v2:** struct `Alert` giữ nguyên (`coin`, `predTs`, `horizonH`, `dir`, `scoreE9`, `thetaE9`, `devSignedBps`, `evidenceCid`, `outcome`, `realizedDevBps`, `publisher`, `exists`); chỉ mục `alertId → Alert` (từ 1), `_seen`, `_byCoin`; provenance `(codeTreeSha256, xySha256)` đặt một lần; `AccessControlEnumerable`; hằng `MAX_CID_LENGTH = 100`; custom error `ConflictingRole(account, heldRole, requestedRole)` (RB12). Event: `AlertPublished`, `OutcomeAttested`, `ProvenanceSet(codeTreeSha256, xySha256, setBy)`, role events. **Đã hiện thực trên `t1-hardhat` (chưa deploy).** Thứ tự kiểm `publishAlert`: coin → horizon → thang score/theta → score ≥ theta → CID (RB10) → trùng (RB5). Thứ tự kiểm `attestOutcome`: tồn tại → chưa xác minh → không tự xác minh (RB9) → hết horizon (RB6).

**On-chain Certificate v2:** `registry immutable`; `tokenId → {alertId, issuer, issuedAt}`; `alertId → tokenId`; ERC-721 `ownerOf`, `tokenURI`. Event: `CertificateIssued`, `Transfer`, role events.

**SQLite (Alembic quản lý; không chứa khoá, không chứa role):**

| Bảng | Cột chính | Ràng buộc |
|---|---|---|
| `auth_nonce` | `id`, `address`, `chain_id`, `message`, `expires_at`, `used_at` | `used_at` đặt một lần |
| `session` | `id` (256 bit), `address`, `chain_id`, `csrf_token`, `created_at`, `idle_expires_at`, `expires_at`, `revoked_at` | |
| `evidence_bundle` | `id`, `local_id`, `chain_id`, `registry`, `status`, `manifest_cid`, `files` (JSON: tên, CID, sha256), `key_ids`, `alert_id`, `created_at` | `UNIQUE(local_id, chain_id, registry)` |
| `operation` | `id`, `kind`, `session_address`, `chain_id`, `contract`, `params` (JSON), `expected_to`, `expected_data`, `expected_value`, `status`, `tx_hash`, `block_number`, `confirmations`, `result` (JSON), `error`, `bundle_id`, `created_at`, `expires_at`, `updated_at` | `UNIQUE(tx_hash)` |
| `audit_log` | `id`, `ts`, `address`, `action`, `resource`, `result` (ok/denied/error/mismatch), `operation_id`, `detail` | Chỉ thêm |

**Manifest IPFS v2** (nâng từ v1 của `evidence.py`):

```json
{
  "schemaVersion": 2,
  "localId": 4, "eventDir": "terra_2022_05",
  "coin": "UST", "predTs": 0, "predTsUtc": "…", "horizonH": 24, "dir": "down",
  "scoreE9": 0, "thetaE9": 0, "devSignedBps": 0,
  "provenance": {"codeTreeSha256": "…", "xySha256": "…", "freezeTag": "freeze-ai-ml-2026-11-24", "provenanceVersion": 1},
  "dataSource": {"file": "sample_data/alerts.json", "schemaVersion": 0, "generatedAt": "…"},
  "encryption": "AES-256-GCM + RSA-OAEP-SHA256",
  "files": [{"name": "audit_report.pdf", "mime": "application/pdf", "encName": "…", "sha256Plain": "…", "sha256Enc": "…", "size": 0, "cid": "…"}],
  "wrappedKeys": {"<keyId vault>": "<base64>", "<keyId recovery>": "<base64>"}
}
```

**Metadata NFT:** `name`, `description`, `attributes` (`alertId`, `coin`, `horizonH`, `dir`, `outcome`, `realizedDevBps`, `evidenceCid`, `registry`, `chainId`, `attestTx`).

### I.9 API backend

| Phương thức, đường dẫn | Quyền | Mô tả |
|---|---|---|
| `POST /api/auth/nonce`, `POST /api/auth/verify`, `POST /api/auth/logout`, `GET /api/auth/me` | — / phiên | §D.2 |
| `GET /api/dashboard`, `GET /api/activity` | — | Số liệu, hoạt động gần đây (event) |
| `GET /api/alerts?coin=`, `GET /api/alerts/{id}` | — | Đọc Registry, kèm trạng thái chứng nhận |
| `GET /api/samples` | — | 14 dòng `alerts.json` + đã công bố chưa trên Registry hiện tại |
| `GET /api/roles`, `GET /api/roles/{address}` | — | Hai sổ quyền, `getRoleMember`, tra cứu |
| `POST /api/evidence/bundles` | PUBLISHER | §F.3 bước 1 |
| `GET /api/alerts/{id}/evidence` | — | Manifest + kết quả EV3 |
| `GET /api/alerts/{id}/evidence/files/{name}` | VERIFIER | §F.6 |
| `POST /api/operations` `{kind, ...}` | theo `kind` | `publish`, `attest`, `mint`, `transfer`, `grantRole`, `revokeRole`, `renounceRole`; trả `{opId, to, data, value, chainId, expiresAt}` |
| `POST /api/operations/{id}/submit` `{txHash}` | chủ operation | §E.3 |
| `POST /api/operations/{id}/cancel` | chủ operation | |
| `GET /api/operations/{id}`, `GET /api/operations?mine=1` | chủ operation | Trạng thái, kết quả |
| `GET /api/certificates/{tokenId}` | — | `verifyCertificate`, `ownerOf`, `tokenURI`, so khớp |
| `GET /api/config` | — | `chainId`, địa chỉ contract, `buildInfoId` (frontend kiểm khớp artifact) |

Schema vào/ra là model Pydantic; OpenAPI tại `/api/docs` dùng làm tài liệu API trong báo cáo.

---

## J. Kiểm thử và truy vết rubric

### J.1 Ba nguồn yêu cầu

| Nguồn | Vai trò | Ở đâu |
|---|---|---|
| **R** Rubric chính thức (5 mục × 10) | Bắt buộc | `Rubik (1).xlsx` |
| **N** Nhận xét thầy cho nhóm khác (SSI, DHR) | Tham khảo | `CHUAN_BI_CAU_HOI_NHOM.md` |
| **Q** Chất lượng nhóm tự đặt | An toàn, nhất quán | Tệp này |

"Hồ sơ định danh" (N) **không** có nghĩa phải làm SSI/DID/KYC: hồ sơ = địa chỉ ví đã chứng minh + role hiện tại + nhật ký thao tác.

### J.2 Ma trận truy vết

| Yêu cầu | Nghiệp vụ | Ràng buộc | Module | Test | Bằng chứng |
|---|---|---|---|---|---|
| R1.1 ≥ 3 nghiệp vụ contract | Publish, attest, truy xuất cảnh báo, provenance, cấp/thu hồi role | RB1–RB12, PROV1–2 | `DepegRegistry.sol` | `test/solidity/Registry*.t.sol`, `test/nodejs/registry.test.ts`, `test_contracts`, `test_registry_v2` | Tx Sepolia từng nghiệp vụ |
| R1.2 ≥ 2 ràng buộc + kỹ thuật | F.3, F.4 | RB1–RB12 | Registry, task `evidence:revert` | Solidity + fuzz, `test_interact` | Ảnh đoạn `require` + tx revert từng mã |
| R1.3 Deploy + kiểm thử testnet | F.1 | — | Ignition module | Ignition trên Hardhat node | Địa chỉ, tx, Etherscan **đã verify source** |
| R1.4 Minh hoạ chức năng | Toàn bộ | — | — | — | §I, video |
| R2.1 ≥ 3 chức năng on-chain | Gửi (publish, attest, mint, transfer, role), đọc (alerts, roles, certificates), trạng thái (dashboard, operation) | TX1–TX4 | `frontend/`, `backend/api` | pytest API, Playwright | Ảnh giao diện + Etherscan |
| R2.2 ≤ 1 lỗi tx khi demo | F.3–F.5 | TX1, preflight | `services/operations` | T-OP-* | Đếm lỗi qua 3 lượt tập |
| R2.3 Mã hoá RSA/AES | F.3, F.6 | EV4, EV5 | `infra/crypto`, `infra/vault` | `test_crypto`, T-EV | `.enc` trên gateway không đọc được; giải mã khi đủ quyền |
| R3.1 ≥ 3 loại dữ liệu | F.3 | EV2 | `services/evidence` | T-EV | CID PDF, PNG, JSON |
| R3.2 Upload + retrieve | F.3, F.6 | EV1, EV3, EV4 | `infra/ipfs`, `services/evidence` | `test_ipfs` (T4), T-EV | Pinata + tải về |
| R3.3 RBAC tài nguyên | F.6 | AU1, AU5, EV5 | `api/deps`, `services/evidence` | `test_rbac` (T4), T-GUARD, T-EV | Ảnh 403 và ảnh mở được |
| R3.4 Demo truy xuất | F.6 | | | E2E-6, E2E-7 | Video |
| R4.1 ≥ 1 NFT contract | F.5 | NC1–NC8 | `DepegEventCertificate.sol` | `Certificate*.t.sol`, `certificate.test.ts` | Địa chỉ, source đã verify |
| R4.2 ≥ 2 nghiệp vụ token | Cấp, chuyển, xác thực | NC2–NC6 | Certificate, `services/certificates` | như trên, T-OP-MINT/TRANSFER | Tx mint, transfer; ảnh verify |
| R4.3 Kiểm thử/demo giao dịch | F.5 | | | | Etherscan |
| R5 Báo cáo | — | — | — | — | Chính tả, caption, bảng viết tắt, tham khảo, chữ slide > 18 / Word > 14, tương phản, video có caption |
| N Danh tính, phân quyền, ma trận | F.1, F.2 | AU*, RB1, RB12 | auth, deps, `/roles` | T-AUTH, T-GUARD | §D.6 |
| N Sequence diagram, quy trình | F | | | | §I |
| N Kết nối contract, giao thức, trigger | F.5 | NC2, NC4 | Certificate | `CertificateMint.t.sol`, `certificate.test.ts`, `check:local` | §H.4 |
| N E2E Sepolia, dashboard | Toàn bộ | | | E2E-* | §J.4 |
| N Framework, thư viện | — | — | — | — | §C.1 |

### J.3 Các mức kiểm thử

| Mức | Công cụ | Phạm vi | Chạy ở |
|---|---|---|---|
| Contract unit + fuzz | Hardhat Solidity test (`*.t.sol`) | RB1–RB12, PROV, NC1–NC8; fuzz score/theta/horizon/thời gian/ngưỡng ±100; receiver độc hại (NC3); invariant role (RB12) và song ánh alert ↔ token (NC3, NC5) | Mạng mô phỏng Hardhat |
| Contract luồng | Hardhat TS test (viem) | Deploy Registry + Certificate, publish → attest → mint → transfer; 14 dòng `alerts.json` khớp `expectedOutcome` | Mạng mô phỏng Hardhat |
| Python tương đương | pytest hiện có với artifact Hardhat | EQ3 | eth-tester |
| Backend unit | pytest | SIWE (thông điệp, khôi phục, nonce, hết hạn, domain), CSRF, guard với RPC giả lỗi, kiểm tx §E.3 từng điều kiện, EV1–EV6, DATA1 | Python |
| Backend tích hợp | pytest + `httpx` + Hardhat node | Đăng nhập bằng khoá test, operation đầy đủ (ký bằng khoá test thay MetaMask), reorg giả bằng `evm_snapshot`/`evm_revert`, tx dùng lại, tx từ ví khác | Hardhat node 31337 |
| Giao diện | Playwright + connector `mock` của wagmi | Đăng nhập, ẩn/hiện nút theo role, luồng publish/attest/mint, đổi account, từ chối ký (`connectError`/mock reject) | Hardhat node + backend + Pinata `dry_run` |
| E2E Sepolia | Thủ công theo kịch bản, MetaMask thật | §J.4 | Sepolia + Pinata thật |

Tự động hoá chỉ chạy trên chuỗi local; Sepolia không chạy tự động (tốn ETH, phụ thuộc ví thật).

### J.4 Kịch bản E2E Sepolia

| Mã | Ca | Mong đợi |
|---|---|---|
| E2E-1 | Bốn ví role + một ví không role đăng nhập | `/api/auth/me` đúng role từng ví |
| E2E-2 | Publisher công bố một dòng ConfirmedDepeg có PDF + PNG + manifest thật | `AlertPublished`, manifest tải được |
| E2E-3 | Verifier xác minh | ConfirmedDepeg |
| E2E-4 | Minter cấp NFT, verify | `CertificateIssued`, khớp |
| E2E-5 | Chủ NFT chuyển cho ví khác | `Transfer` |
| E2E-6 | Verifier mở PDF, PNG | Tải được, hash khớp |
| E2E-7 | Ví không role mở bằng chứng | 403, có `audit_log` |
| E2E-8 | Ca NoDepeg (`localId` 7): publish, attest | NoDepeg, không có nút cấp |
| E2E-9 | Tx revert cố ý RB1–RB12, NC1–NC3 (task T1) | Mỗi mã một tx revert đúng lý do |
| E2E-10 | Thu hồi VERIFIER của một ví, ví đó mở lại bằng chứng | 403 |
| E2E-11 | Verifier định xác minh cảnh báo do chính ví đó công bố (dựng bằng task với ví thử) | Revert RB9 |

**Hồ sơ bằng chứng** (`docs/evidence/E2E_<ngày>.md` + ảnh): commit; solc 0.8.24, optimizer 200, EVM `shanghai`, build profile, `buildInfoId`; sha256 các ABI; chainId; địa chỉ, block deploy, link Etherscan đã verify; địa chỉ 4 ví role; mỗi ca: CID (manifest, tệp, tokenURI), tx hash, `status`, `gasUsed`, event, mong đợi so với thực tế, ảnh (Etherscan, giao diện, Pinata), đoạn video.

---

## K. Quyết định cần T1 duyệt

Các lựa chọn công nghệ ở §C theo hướng Minh đã chọn; chỉ còn các điểm sau cần chốt.

**Đã duyệt (29/11):** hướng kiến trúc React + FastAPI + Hardhat; triển khai riêng G0 (§L.6). **Chưa duyệt:** các dòng dưới đây. K3 (chia ví thực tế), K4 (người giữ vault), K6 và K9 (deployment) **để nguyên trạng thái chờ chốt và không chặn G0**.

| # | Quyết định | Đề xuất | Nếu chọn khác |
|---|---|---|---|
| K1 | Người phụ trách frontend | T3 Kiên làm chính, gồm cả trang NFT; chốt sau bài kiểm tra khả thi FE (§L, N1–N2) | Nếu không ai qua bài kiểm tra: frontend Jinja + `wallet.js` do FastAPI phục vụ, giữ toàn bộ backend, contract, test |
| K2 | Mức tách quyền ở contract | **ĐÃ CHỐT 29/11:** RB9 + RB12. Cấp lại cùng role không lỗi; override `_grantRole` gọi `super` (giữ đúng Enumerable); có test Publisher đổi sang Verifier rồi tự xác minh cảnh báo cũ (bị chặn) | — |
| K3 | Ai giữ ví nào | ADMIN: Minh; PUBLISHER: Kiên; VERIFIER: Đức; MINTER: Bảo | Giữ hiện trạng (Kiên giữ hai ví): mâu thuẫn RB12 và OP1 |
| K4 | Máy chạy backend demo và người giữ RSA vault | Máy của Minh; khoá recovery do Minh giữ offline | Máy T3/T4: đổi người giữ vault |
| K5 | Certificate v2 theo §H.2 | **ĐÃ CHỐT 29/11:** bỏ `linkCertificate`, mint và liên kết nguyên tử, token ID từ 1, lần cấp đầu bắt buộc `to == alert.publisher` (NC8) rồi chuyển theo ERC-721, lưu `issuer`/`issuedAt`, chống mint trùng kể cả qua callback (NC3). **T1 (Minh) viết** (giao lại từ T2 ngày 29/11 vì T2 bận). Chi tiết chốt thêm khi viết (29/11): **D1** `AccessControlEnumerable`; **D2** NC3 kiểm trước khi gọi Registry; **D3** `uri` chỉ kiểm không rỗng; **D4** event có 3 tham số `indexed`. **Đã hiện thực, ABI đóng băng 29/11** (§H.2) | — |
| K6 | Registry v2 deploy mới; Registry v1 chỉ còn là bản tham khảo | **ĐÃ CHỐT thiết kế 29/11.** Registry v2 đã viết trên `t1-hardhat`. **Chưa cho phép deploy Sepolia** (cần duyệt riêng) | — |
| K7 | `realizedDevBps` không cho nhập tay trong MVP | Duyệt | Cho nhập tay có lý do: thêm luồng duyệt và nhật ký |
| K8 | `CONFIRMATIONS` = 3 trên Sepolia | Duyệt | Số lớn hơn: chậm hơn khi demo |
| K9 | Commit hồ sơ deployment công khai (`deployments/chain-<id>.json`, `ignition/deployments/`) | Commit: chỉ chứa địa chỉ, tx, block, không có khoá. Đổi quy tắc cũ "`deployments/*.json` không commit" | Không commit: phải gửi địa chỉ qua kênh khác |
| K10 | Python dependency tool | `pip` + `requirements.lock` sinh bằng `pip-compile` | `uv` |
| K11 | Khi nào ngừng pipeline cũ | Chỉ sau EQ1–EQ5 **và** khi các luồng tương ứng của hệ thống mới đã tích hợp, có test thay thế cùng ý. Không di chuyển/xoá code cũ chỉ vì đã qua một khoảng thời gian | Xoá ngay sau EQ: mất bản đối chiếu |
| K12 | Phiên bản OpenZeppelin | Giữ 5.0.2 (đã kiểm chứng) cho v2 | Nâng 5.x mới nhất: kiểm lại test, ghi changelog |
| K13 | Hai tài liệu Kiên ghi "riêng" nhưng đã commit (`3056006`) | Hỏi Kiên; đã kiểm không có khoá/URL RPC/JWT | Gỡ khỏi Git |
| K14 | `Rubik (1).xlsx` | Đổi tên `docs/RUBRIC_chinh_thuc.xlsx` và commit | Để ngoài Git |

---

## L. Lộ trình 21 ngày và phân công

Khung để phân tích khả thi, **không** phải cam kết tiến độ. N1 = ngày duyệt §K. Mỗi cổng (gate) phải đạt mới sang giai đoạn sau; trượt cổng thì dùng ngày dự phòng hoặc cắt phạm vi theo thứ tự ở cuối mục.

### L.1 Phân công theo vai

| Người | Vai chính | Đầu ra | Mục rubric |
|---|---|---|---|
| **T1 Minh** | Contract lead (Registry **và Certificate**), artifact, deploy, tích hợp chuỗi ở backend, điều phối E2E | Hardhat project, Registry v2, **Certificate v2 + test** (giao lại 29/11), `export-artifacts`, Ignition, verify, `infra/chain` + kiểm tx §E.3, task `evidence:revert`, review kiến trúc | 1, 4 (phần code) |
| **T2 Bảo** | Dữ liệu bằng chứng, nội dung NFT, báo cáo mục 4 | PDF `audit_report` Terra/SVB, thư mục sự kiện, nội dung metadata NFT (tên, mô tả, thuộc tính), phần báo cáo mục 4. **Không còn giữ Certificate** (bận, giao lại cho T1 ngày 29/11) | 3 (dữ liệu), 4 (báo cáo) |
| **T3 Kiên** | Frontend lead + xác thực | Khung Vite/React/wagmi, đăng nhập SIWE (FE + BE `services/auth`, phiên, CSRF), trang dashboard, cảnh báo, vai trò, operation, **trang NFT** | 2 |
| **T4 Đức** | Bằng chứng, RBAC, báo cáo | `infra/ipfs` (từ nhánh T4), `infra/vault`, `services/evidence` (bundle, truy xuất, giải mã), dependency `require_role`, Playwright, gom báo cáo | 3, 5 |

Pair review: mỗi PR có một người khác vai duyệt (T1 duyệt mọi thay đổi `contracts/` và `infra/chain`).

### L.2 Tuần 1 (N1–N7): nền tảng

| Ngày | Việc | Ai | Đầu ra chạy được |
|---|---|---|---|
| N1–N2 | **Bài kiểm tra khả thi FE** (mỗi ứng viên FE, tối đa 1,5 ngày): app Vite + React + TS kết nối MetaMask vào Hardhat node, đọc `getAlertsByCoin`, ký một thông điệp, gửi một giao dịch từ `{to, data}` có sẵn | T3 | Repo nháp chạy được trước nhóm |
| N1–N2 | **Bài kiểm tra artifact**: Hardhat 3 build contract v1 → EQ1, EQ2; `load_artifact` đọc artifact Hardhat → EQ3 | T1 | Báo cáo EQ1–EQ3 |
| N1–N2 | Khung FastAPI + SQLAlchemy + Alembic, `GET /api/config`, `GET /api/alerts` đọc Registry trên Hardhat node | T4 (khung), T3 | `/api/docs` chạy |
| N1 | G0: cô lập test, sửa test phụ thuộc thời gian (ca RB5, RB7 **không** thêm vào CLI cũ; để cho bước hoàn thiện công cụ bằng chứng bằng task Hardhat) | T1 | pytest xanh toàn bộ |
| N3–N5 | Registry v2 + Solidity/TS test + fuzz; Certificate v2 + test; Ignition module | T1 | `npx hardhat test` xanh. **Xong 29/11.** G1-a (Registry): 55 test Solidity, 5 test TS, Ignition local + EQ4, ABI Registry v2 đóng băng. CV2 (Certificate): 77 test Solidity, 9 test TS, module Ignition `DepegGuard`, EQ4 23/23, ABI Certificate v2 đóng băng. Tổng: 132 test Solidity, 14 test TS |
| N3–N5 | SIWE + phiên + CSRF (BE, FE); trang đăng nhập; `GET /api/auth/me` | T3 | Đăng nhập bằng MetaMask trên Hardhat node |
| N3–N5 | Gộp IPFS T4 vào `infra/ipfs`; `infra/vault`, manifest v2; PDF đầu tiên | T4, T2 | Test bundle với `dry_run` |
| N6–N7 | **Đóng băng ABI v2** (**xong sớm 29/11** cho cả hai contract); `export-artifacts`; `services/operations` khung + kiểm tx §E.3 | T1 | Operation publish chạy hết vòng trên Hardhat node |
| **Cổng 1 (N7)** | EQ1–EQ4 đạt; `npx hardhat test` và pytest xanh; đăng nhập + một operation publish hết vòng trên local; ABI v2 đóng băng; K1 chốt theo bài kiểm tra | Cả nhóm | |

### L.3 Tuần 2 (N8–N14): nghiệp vụ và tích hợp

| Ngày | Việc | Ai |
|---|---|---|
| N8–N10 | Operation attest, mint, transfer, grant/revoke/renounce (BE + FE) | T1 (BE chain), T3 (FE, gồm trang NFT), T2 (nội dung metadata NFT) |
| N8–N10 | Bundle thật trên Pinata, truy xuất + giải mã có guard, trang bằng chứng | T4 |
| N8–N10 | Dashboard, hoạt động gần đây, trang Vai trò hai sổ (port `alert_store`, `chain_log`, `roles.py`) | T3 |
| N11 | Playwright với connector `mock`: đăng nhập, ẩn nút theo role, publish/attest/mint | T4 |
| N12 | **Trước tiên chạy PRE** (`scripts-hh/preflight.ts`, chỉ đọc chuỗi; có từ 03/12): đúng mạng, tham số không có khoá lạ, RB12/OP1 trên 4 ví thật, ví là EOA, ABI đúng mốc đóng băng, build trùng HEAD và sạch, nhật ký Ignition không dở dang, diễn tập nguyên module, đủ ETH. PRE báo "Sẵn sàng deploy" mới deploy Registry v2 + Certificate v2 lên Sepolia bằng Ignition, verify, cấp role cho 4 ví (K3), EQ5 | T1 |
| N13–N14 | Chạy thử E2E-1..8 trên Sepolia, ghi lỗi | Cả nhóm |
| **Cổng 2 (N14)** | Mọi luồng F.1–F.6 chạy trên local tự động; contract v2 đã verify trên Sepolia; ít nhất một lượt E2E-2..6 thành công trên Sepolia | |

### L.4 Tuần 3 (N15–N21): kiểm thử, bằng chứng, báo cáo

| Ngày | Việc | Ai |
|---|---|---|
| N15–N16 | Sửa lỗi từ Cổng 2; E2E-9..11 (tx revert); hồ sơ bằng chứng | Cả nhóm, T1 điều phối |
| N15–N17 | Viết báo cáo theo §A, B, D.6, G, I, J (mỗi người phần mình 2–3 trang) | Cả nhóm, T4 gom |
| N17–N18 | Tập demo 3 lượt, đếm lỗi tx (≤ 1/lượt) | Cả nhóm |
| N18–N19 | Quay video có caption, slide | T4 chủ trì |
| N20–N21 | **Dự phòng** (2 ngày) | |
| **Cổng 3** | §J.4 đủ hồ sơ; 3 lượt tập ≤ 1 lỗi tx; báo cáo đạt checklist R5 | |

### L.5 Rủi ro và thứ tự cắt phạm vi

| Rủi ro | Dấu hiệu sớm | Giảm thiểu |
|---|---|---|
| Năng lực React/TS chưa kiểm chứng | Bài kiểm tra N1–N2 không đạt | Frontend Jinja + `wallet.js` do FastAPI phục vụ; backend, contract, test không đổi |
| Hardhat artifact không chạy trên py-evm | EQ3 trượt | Chạy pytest trên Hardhat node thay vì eth-tester |
| Lệch phiên bản giữa 4 máy | Lỗi cài khác nhau | Lockfile commit; Node ≥ 22.13; Python 3.13 |
| MetaMask khi demo | Lỗi tx trong tập | Preflight, `CONFIRMATIONS`, ví đủ ETH, tập 3 lượt |
| Pinata giới hạn/lỗi | 429/5xx | Retry dùng lại `.enc`; gateway dự phòng |
| Thiếu PDF (T2 đang bận) | N5 chưa có | T2 chỉ còn việc dữ liệu; Minh đặt hạn chót PDF, quá hạn thì giao T4 hoặc T1 |

Thứ tự cắt nếu trượt cổng (cắt từ trên xuống): Playwright đầy đủ → trang renounce role → `finalized` hiển thị → transfer NFT qua giao diện (giữ qua task) → Enumerable (dùng log). **Không cắt:** SIWE, kiểm quyền, kiểm tx §E.3, RB9, bằng chứng thật, NFT mint/verify, E2E Sepolia.

### L.6 Bước triển khai đầu tiên sau khi duyệt (N1–N2)

1. **T1 — G0 (đã duyệt 29/11)**, trên nhánh `t1-hardhat`:
   1. Cô lập test **trước import/collection** (chặn `load_dotenv`, xoá biến RPC/khoá vận hành khỏi môi trường test).
   2. Sửa `test_build_cu_hon_file_sol_bi_tu_choi`: mốc artifact cũ lấy theo mtime của `.sol`, không theo giờ hiện tại.
   3. Cài lõi Hardhat 3 (chưa cài toolbox, Ignition, verify); solc 0.8.24, optimizer 200, EVM `shanghai`, `viaIR: false`, ghim lockfile.
   4. Build contract **v1 nguyên trạng**; exporter ghi vào `build-hh/export/` (gitignore), **chưa** ghi đè `deployments/abi/`.
   5. Loader chung `ARTIFACT_SOURCE=legacy|hardhat`, mặc định `legacy`; với `hardhat` kiểm sha256 nguồn thay cho mtime.
   6. EQ1–EQ3 + kiểm tra âm.
   Không sửa `contracts/*.sol`, `sample_data/alerts.json`; không thêm tính năng vào CLI cũ; không deploy; không ngừng pipeline cũ.
2. **T3:** bài kiểm tra khả thi FE ở repo nháp riêng.
3. **T4:** rebase `t4-ipfs-rbac` lên `t1-contract`, đảm bảo `test_ipfs`, `test_rbac` xanh; dựng khung FastAPI.
4. **Nghiệm thu bước đầu:** pytest xanh toàn bộ; báo cáo EQ1–EQ3; kết quả bài kiểm tra FE; K1 chốt.

---

## M. Lịch sử và quy tắc giữ nguyên

### M.1 Giữ, đổi so với các bản trước

| Nội dung | Bản 14/11 | Sửa lần 1 (29/11) | Bản này |
|---|---|---|---|
| Hướng Alert Registry hai pha | Có | Giữ | Giữ |
| Ngưỡng 1% ở attest, θ không đóng cứng | Có | Giữ | Giữ (RB11) |
| RBAC off-chain bằng `hasRole`, bí mật ngoài storage | Có | Thêm địa chỉ từ phiên | Giữ + phiên phía server |
| NFT ERC-721, không ERC-20 | Có | Giữ | Giữ |
| Frontend | Flask + Jinja | Flask + Jinja + `wallet.js` | **React + TS + Vite + wagmi** |
| Backend | Flask | Flask | **FastAPI + Pydantic + Web3.py** |
| Công cụ contract | py-solc-x + eth-tester | Giữ | **Hardhat 3 + Ignition + hardhat-verify**; pipeline cũ giữ tới EQ |
| Ký giao dịch | Server giữ khoá | Ví người dùng (đề xuất) | **Ví người dùng**, server không giữ khoá ví |
| Database | Không | SQLite | **SQLite + SQLAlchemy + Alembic** |
| Certificate | Có `linkCertificate` | Bỏ (đề xuất) | Bỏ (K5) |
| Registry | v1 | Thêm RB9/RB10 tuỳ chọn | **v2**: RB9, RB10, RB12, PROV2, Enumerable (K2, K6) |
| Hạn | ≈ 01/12 | ≈ 01/12, có đường cắt | **21 ngày tương đối** |
| Phân công theo mục rubric | T1 mục 1, T2 mục 4, T3 mục 2, T4 mục 3 + 5 | Giữ | Đổi 29/11: code Certificate (mục 4) chuyển T1; T2 giữ dữ liệu bằng chứng và báo cáo mục 4. Việc cụ thể theo §L.1 |
| Hộp "Minh bạch học thuật" (số liệu ML, giới hạn mẫu, USDe trượt) | Có | Giữ | Giữ trên dashboard mới |
| Bảng công khai/mã hoá | On-chain + manifest công khai; PDF, PNG SHAP, `shap_top10.json` mã hoá | Giữ | Giữ (`shap_top10.json` chỉ khi T2 có nguồn từ dữ liệu đã đóng băng) |

### M.2 Tái sử dụng và chuyển đổi

| Thành phần hiện tại | Quyết định | Lý do | Thành phần đích | Kiểm tra tương đương |
|---|---|---|---|---|
| `contracts/DepegRegistry.sol` | Điều chỉnh | Thêm RB9, RB10, RB12, PROV2, Enumerable; giữ chữ ký | `contracts/DepegRegistry.sol` v2 | Test v1 vẫn xanh (trừ ca phải đổi do RB12/PROV2, ghi rõ); thêm test mới |
| `contracts/DepegEventCertificate.sol` | Thay thế (**xong 29/11**) | Đang là khung | Certificate v2 | Test NC1–NC8 (77 Solidity + 9 TS), mutation 16/16 |
| `scripts/compile.py` | Giữ → thay thế | Nguồn chuẩn chuyển sang Hardhat | `hardhat build` + `export-artifacts` | EQ1, EQ2 |
| `scripts/deploy.py` | Giữ → thay thế | Ignition có nhật ký, tiếp tục khi dừng giữa chừng | Ignition module + kiểm sau deploy | EQ4, EQ5 |
| `scripts/interact.py` | Giữ → thay thế | Các ca lỗi chuyển thành task Hardhat | Task `evidence:revert` | Mỗi ca cũ có ca mới cùng lý do revert |
| `app/crypto.py` | Giữ | Có 16 hàm test, đúng thiết kế | `backend/depegguard/infra/crypto.py` | Chép test `test_crypto` chạy xanh |
| `app/evidence.py` | Điều chỉnh | Thêm manifest v2, `keyId`, nhiều người nhận, tái dùng bundle, truy xuất | `services/evidence.py` | Test mới T-EV; manifest v1 vẫn đọc được |
| `app/ipfs.py` (nhánh T4) | Giữ, điều chỉnh | Có Pinata + `dry_run`; thêm chặn CID giả trên Sepolia, gateway dự phòng | `infra/ipfs.py` | `test_ipfs` xanh sau rebase |
| `app/rbac.py` (nhánh T4) | Điều chỉnh | `has_role` dùng được; địa chỉ phải từ phiên | Dependency `require_role` | `test_rbac` + T-GUARD |
| `app/web3_client.py` | Điều chỉnh | Giữ `call`, giải mã lỗi, `redact`, preflight; bỏ ký bằng khoá server | `infra/chain.py` | Test `test_web3_client` phần còn áp dụng |
| `app/alert_store.py` | Điều chỉnh | Logic kiểm hợp lệ, chuẩn hoá, thống kê dùng lại; bỏ phần render | `domain/rules.py`, `services/alerts.py` | Test chuẩn hoá và thống kê chép sang |
| `app/chain_log.py` | Điều chỉnh | Thêm kiểm chainId RPC log, lag xác nhận, `deployBlock` từ hồ sơ | `infra/chain_log.py` | Test mới với Hardhat node |
| `app/roles.py` | Giữ dữ liệu | Ma trận và mô tả role; sửa dòng MINTER, bỏ `linkCertificate`, tách hai sổ | `domain/roles.py` + trang Vai trò | So nội dung với §D.6 |
| `app/routes.py`, `app/templates/*` | Thay thế | Chuyển thành API + component React | `api/*`, `frontend/src/features/*` | `test_routes` chuyển thành test API |
| `scripts/gen_keys.py` | Điều chỉnh | Thêm mật khẩu PEM, `keyId`, khoá recovery | `backend/scripts/vault_keys.py` | Test sinh/đọc khoá |
| `sample_data/` | Giữ | Dữ liệu ML đóng băng | Giữ chỗ; thêm thư mục sự kiện + PDF | `alerts.json` không đổi byte |
| Test Python (`tests/`) | Giữ, chuyển dần | Đặc tả quý | Chạy với artifact Hardhat (EQ3), sau đó gộp vào `backend/tests` hoặc thay bằng test Hardhat tương ứng | Mỗi test bỏ phải có test thay thế cùng ý |
| Sơ đồ, ma trận, phân tích của Kiên | Giữ, vẽ lại | Đầu vào chính | §D.6, §I | — |

### M.3 Quy tắc giữ nguyên

- Không commit `.env`, `secrets/`, `keys/`, `build/`, `artifacts/`, `instance/`, khoá riêng, JWT Pinata, mật khẩu vault. Không in khoá ra màn hình hay log. Chỉ ví testnet.
- ABI chuẩn nằm ở `deployments/abi/`, chỉ sinh bằng pipeline chuẩn. Hồ sơ deployment công khai theo K9.
- Repo `depegguard-ml` chỉ đọc; DApp chỉ dùng `sample_data/alerts.json` và `sample_data/shap/`. `predTs` là `prediction_time`; dùng `scoreE9`/`thetaE9`.
- Không deploy, cấp role hay gửi giao dịch Sepolia khi T1 chưa duyệt. Mỗi người một nhánh, không commit thẳng `main`.
- Sau mỗi lần sửa contract: build bằng pipeline chuẩn, xem diff `deployments/abi/`; ABI đổi ngoài §H là lỗi.

**Nguồn đã đọc để ghi phiên bản (29/11/2026):** hardhat.org (What's new in Hardhat 3, Node.js support, Getting started, Testing, Fuzz tests, Artifacts, Hardhat node, hardhat-verify, hardhat-toolbox-viem, Smart contract verification); github.com/NomicFoundation/hardhat releases (`hardhat@3.23.0`); wagmi.sh (Getting Started, Migrate v2 → v3, TanStack Query, connector `mock`); fastapi.tiangolo.com release notes và github.com/fastapi/fastapi releases; github.com/spruceid/siwe-py `pyproject.toml`, pypi.org/project/siwe; github.com/OpenZeppelin/openzeppelin-contracts CHANGELOG.
