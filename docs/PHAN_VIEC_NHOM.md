# Việc của từng người — DepegGuard DApp

**Cập nhật:** 29/11/2026 (tối), Minh (T1, nhóm trưởng). **Đọc tệp này trước khi pull code mới.**
Tệp này chỉ trả lời "tôi làm gì tiếp". Lý do thiết kế ở `docs/KE_HOACH_CHOT_2026-11-14.md` (gọi tắt "bản kế hoạch").

---

## 0. Đọc nhanh

- **Hợp đồng (contract) đã xong phần code:** Registry v2 và Certificate v2 (NFT) có test đầy đủ, ABI đã **đóng băng**. Chưa deploy lên Sepolia.
- **Việc ngay bây giờ của mỗi người:**
  - **Kiên:** bài kiểm tra khả thi frontend, kiểm thư viện SIWE, sửa `app/roles.py` (mục 4.2).
  - **Đức:** rebase nhánh `t4-ipfs-rbac`, dựng khung FastAPI (mục 4.3).
  - **Bảo:** PDF bằng chứng Terra/SVB, mẫu metadata NFT (mục 4.4).
  - **Minh:** chờ khung FastAPI của Đức để làm phần chuỗi của backend (mục 4.1).
- **Không ai phải chờ ai** cho các việc ở trên.

## 1. Tình hình code

| Nhánh | Có gì | Dùng để |
|---|---|---|
| `t1-hardhat` | Toàn bộ code mới nhất, gồm Certificate v2 | **Nhánh tích hợp: tạo nhánh của bạn từ đây** |
| `main` | Đến Registry v2 + test Hardhat (PR #3). Certificate v2 đang ở PR #4, chưa merge | Bản ổn định, chưa đủ |

| Đã xong | Ở đâu |
|---|---|
| Hardhat 3 build song song pipeline cũ, đã chứng minh cho kết quả tương đương | `hardhat.config.ts`, `scripts-hh/`, `scripts/artifact_source.py` |
| Test không đọc `.env` thật của máy | `tests/conftest.py` |
| **Registry v2**: ABI đóng băng | `contracts/DepegRegistry.sol`, `deployments/abi/DepegRegistry.json` |
| **Certificate v2 (NFT)**: ABI đóng băng | `contracts/DepegEventCertificate.sol`, `deployments/abi/DepegEventCertificate.json` |
| Test contract: 132 test Solidity (có fuzz, invariant), 14 test TypeScript | `test/solidity/`, `test/nodejs/` |
| Deploy cả hai contract bằng Ignition lên Hardhat node, tự kiểm 23 dòng sau deploy | `ignition/modules/DepegGuard.ts`, `scripts-hh/check-deploy.ts` |

## 2. Thay đổi ảnh hưởng tới bạn

**Registry v2** (chỉ thêm, không đổi hàm cũ):
- Một ví chỉ giữ được **một** trong ba role ADMIN, PUBLISHER, VERIFIER.
- Publisher **không** tự xác minh được cảnh báo của chính mình, kể cả khi sau đó được đổi sang Verifier.
- `evidenceCid` không được rỗng, tối đa 100 ký tự. `setProvenance` chỉ gọi được một lần.
- Thêm `getRoleMember`, `getRoleMemberCount` để liệt kê ai giữ role.

**Certificate v2** (ABI **đổi** so với khung cũ):

| Trước (khung) | Bây giờ |
|---|---|
| `constructor()` | `constructor(address registry)`: Certificate biết Registry nào |
| `mintCertificate` rồi gọi thêm `linkCertificate` | **Chỉ** `mintCertificate(to, alertId, tokenURI)`; liên kết ghi luôn trong giao dịch mint. `linkCertificate` **đã bỏ** |
| — | `to` **phải** là ví đã công bố cảnh báo; cảnh báo phải là `ConfirmedDepeg`; mỗi cảnh báo tối đa 1 NFT; `tokenURI` không rỗng |
| — | Đọc: `certificateOf(alertId)` (0 = chưa cấp), `alertOf(tokenId)`, `verifyCertificate(tokenId)` → `(alertId, issuer, issuedAt)`, `registry()` |
| — | Event `CertificateIssued(tokenId, alertId, to, issuer)`; `getRoleMember`, `getRoleMemberCount` |

Câu báo lỗi khi mint (backend/frontend nên hiển thị dễ hiểu): `uri rong`, `da cap chung nhan`, `alert khong ton tai`, `chua xac nhan depeg`, `sai nguoi nhan`.

**Hướng đích:** người dùng tự ký giao dịch bằng MetaMask; server **không** giữ khoá ví. Code Flask hiện tại vẫn chạy, giữ nguyên tới khi phần mới thay thế xong.

**Sepolia:** Registry v1 (`0x55F1…2340`) và Certificate khung (`0xEC4a…758e`) chỉ còn để tham khảo. Demo sẽ dùng bộ v2 deploy mới (khoảng N12).

## 3. Lấy code, dựng môi trường, chạy kiểm

Yêu cầu: Python 3.13, Node ≥ 22.13. Không cần `.env` hay mạng Sepolia cho bất kỳ lệnh nào dưới đây.

```
git fetch origin
git switch t1-hardhat
git pull
py -3.13 -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
npm ci
python scripts/compile.py
npm run artifacts:build
python -m pytest -q -W error
```

Mong đợi: `337 passed, 8 skipped` (8 test bị skip là kiểm tương đương, chỉ chạy với `--eq`: `345 passed`). Có backend thì cài thêm `pip install -r backend/requirements.txt`.

| Lệnh | Làm gì | Mong đợi |
|---|---|---|
| `npm run test:sol` | Test Solidity (fuzz 512 lượt) | `132 passing` |
| `npm run test:sol:deep` | Như trên, fuzz 10.000 lượt (khoảng 1,5 phút) | `132 passing` |
| `npm run test:ts` | Test TypeScript: deploy bằng Ignition, chạy 14 dòng `alerts.json` qua publish → attest → mint; kiểm trước deploy (PRE); deploy trên mạng 1 ví như Sepolia | `55 passing` |
| `npm run typecheck` | Kiểm kiểu TypeScript | Không lỗi |
| `npm run node:local` (cửa sổ riêng), rồi `npm run preflight:local`, `npm run deploy:local`, `npm run check:local` | Kiểm trước deploy (chỉ đọc), deploy Registry + Certificate lên Hardhat node, tự kiểm | `Sẵn sàng deploy: 21/21`, rồi `Tất cả 23 dòng kiểm OK` |

**Hay gặp:** nếu pytest báo "`.sol` mới hơn `build/...json`", chạy lại `python scripts/compile.py` (chỉ cần mở rồi lưu tệp `.sol` là đã đổi thời điểm sửa).
Nếu tắt Hardhat node rồi bật lại, xoá thư mục `ignition/deployments/chain-31337` trước khi `deploy:local`.

Hardhat node in sẵn 20 ví test có ETH giả (ví số 0 = admin, 1 = publisher, 2 = verifier, 3 = minter). **Chỉ dùng cho máy local**, không bao giờ dùng các khoá đó trên Sepolia.

## 4. Việc của từng người

Cột "Ngày" theo lộ trình 21 ngày ở §L của bản kế hoạch (N1 = ngày bắt đầu; Minh sẽ báo ngày cụ thể).

### 4.1 T1 — Minh

| # | Việc | Bắt đầu | Xong khi | Ngày |
|---|---|---|---|---|
| 1 | ~~Registry v2 + test Hardhat + Ignition local~~ | — | **Xong 29/11** | N3–N5 |
| 2 | ~~Đóng băng ABI Registry v2~~ | — | **Xong 29/11** | N6–N7 |
| 3 | ~~Certificate v2 + test NC1–NC8, Ignition, đóng băng ABI~~ | — | **Xong 29/11** | N3–N7 |
| 4 | ~~Phần chuỗi của backend: dựng giao dịch, kiểm tx hash (§E.3 bản kế hoạch)~~ | — | **Xong 06/12** (`/api/operations`, đủ 7 loại; chạy hết vòng trên Hardhat node). Còn nối với `evidence_bundle` và IPFS khi T4 xong. Xem `backend/README.md` | N6–N10 |
| 5 | Thu địa chỉ ví 4 người, chốt K3; deploy Sepolia, verify Etherscan | Tuần 2 | Hai contract đã verify, role đã cấp | N12 |

### 4.2 T3 — Kiên

| # | Việc | Bắt đầu | Nộp gì / xong khi | Ngày |
|---|---|---|---|---|
| 1 | **Bài kiểm tra khả thi frontend** (khoảng 1,5 ngày, repo nháp riêng): Vite + React + TypeScript + wagmi, kết nối MetaMask vào Hardhat node; đọc `getAlertsByCoin`; ký một thông điệp; gửi một giao dịch từ `{to, data}` có sẵn | **Ngay** | Link repo nháp + ghi chú chỗ vướng. Kết quả dùng để chốt K1 | N1–N2 |
| 2 | Kiểm thư viện SIWE cho Python: `signinwithethereum` 5.x có chạy với `web3==8.0.0` không (bản `siwe` 4.4.0 **không** chạy được) | **Ngay** | Kết luận: dùng thư viện nào, hay tự viết theo §D.2 | N1–N2 |
| 3 | **Sửa `app/roles.py` theo Certificate v2** (xem danh sách bên dưới) | **Ngay** (Certificate v2 đã xong) | PR vào `t1-hardhat`; `pytest` xanh | N3 |
| 4 | Đăng nhập SIWE (backend + frontend), phiên, CSRF theo §D.2–D.3 | Sau việc 2 | Đăng nhập bằng MetaMask trên Hardhat node | N3–N5 |

Việc 3, sửa cụ thể trong `app/roles.py`:
- Dòng MINTER: `can` chỉ còn `mintCertificate` (bỏ `linkCertificate`). Ghi rõ: chỉ cấp cho cảnh báo ConfirmedDepeg, cấp cho đúng ví publisher. `who`: "chờ K3" (không còn "T2").
- `MATRIX`: dòng `"mintCertificate / linkCertificate — cấp NFT"` đổi thành `"mintCertificate — cấp NFT"`, nơi thực thi `"On-chain, Certificate"` (bỏ "(T2)").
- Thêm dòng "chuyển NFT (`safeTransferFrom`)": chỉ chủ NFT, không cần role. Thêm `verifyCertificate`, `certificateOf` vào dòng đọc (view).
- Tách **hai sổ quyền**: ADMIN của Registry và ADMIN của Certificate là hai quyền riêng (§H.3). Trang Vai trò hiện hai bảng, mỗi bảng ghi rõ contract.
- Không sửa `contracts/`. Có thắc mắc về contract thì hỏi Minh.

### 4.3 T4 — Đức

| # | Việc | Bắt đầu | Nộp gì / xong khi | Ngày |
|---|---|---|---|---|
| 1 | Rebase nhánh `t4-ipfs-rbac` lên `t1-hardhat` | **Ngay** | `test_ipfs`, `test_rbac` xanh trên nhánh đã rebase, không làm đỏ test khác | N1 |
| 2 | Khung FastAPI: `backend/` theo §B.4, chạy được `/api/docs`, `GET /api/config`, `GET /api/alerts` đọc Registry trên Hardhat node (`npm run deploy:local` để có Registry) | Sau việc 1 | PR vào `t1-hardhat`. **Minh chờ việc này** để làm phần chuỗi | N1–N2 |
| 3 | Vault RSA + đóng gói bằng chứng (manifest v2, §I.8) chạy với `dry_run` | Sau việc 2 | Test bundle với `dry_run` | N3–N5 |

### 4.4 T2 — Bảo (khi rảnh)

| # | Việc | Bắt đầu | Nộp gì | Ngày |
|---|---|---|---|---|
| 1 | **PDF `audit_report`** cho Terra và SVB, đặt trong `sample_data/terra_2022_05/`, `sample_data/svb_2023_03/` (số liệu lấy từ báo cáo hậu kiểm của repo ML, chỉ đọc) | **Ngay** | Hai tệp PDF. **Hạn chót: Minh sẽ báo**; quá hạn sẽ giao người khác | N3–N5 |
| 2 | Mẫu **metadata NFT** (JSON ERC-721): `name`, `description`, `attributes` gồm `alertId`, `coin`, `horizonH`, `dir`, `outcome`, `realizedDevBps`, `evidenceCid`, `registry`, `chainId`, `attestTx` (§I.8). Backend sẽ ghim tệp này lên IPFS, `tokenURI` = `ipfs://<CID>` | **Ngay** | Một tệp JSON mẫu cho cảnh báo UST đầu tiên trong `alerts.json` | N8 |
| 3 | Báo cáo mục 4 (NFT), 2–3 trang: Certificate v2 làm gì, vì sao mint và liên kết trong một giao dịch, các ràng buộc NC1–NC8 (lấy từ §G.2, §H.2 bản kế hoạch) | Sau việc 2 | Theo checklist rubric mục 5 | Tuần 3 |

## 5. Ai chờ ai

| Người chờ | Chờ gì | Từ ai | Khi nào cần |
|---|---|---|---|
| ~~Minh~~ | ~~Khung FastAPI~~ | Kiên đã dựng thay, đã gộp 06/12 | — |
| Kiên (trang thao tác, trang NFT) | API dựng giao dịch | Minh | **Đã có 06/12** |
| Minh (`publish` lấy CID từ bundle, `mint` ghim metadata) | `evidence_bundle`, `infra/ipfs` | Đức | Tuần 2 |
| Kiên (trang NFT), Minh (mint trên backend) | Mẫu metadata NFT | Bảo | Đầu tuần 2 |
| Đức (gói bằng chứng thật) | PDF Terra/SVB | Bảo | Đầu tuần 2 |
| Minh (deploy Sepolia) | **Địa chỉ ví** của cả 4 người (chỉ địa chỉ, **không gửi khoá**) | Cả nhóm | Trước N12 |

## 6. Cách nộp việc

1. Tạo nhánh riêng từ `t1-hardhat` (hoặc rebase nhánh cũ lên `t1-hardhat`).
2. Chạy `python -m pytest -q -W error` (và `npm run test:sol`, `test:ts` nếu đụng contract/Hardhat) trước khi push. Ghi kết quả vào mô tả PR.
3. Mở Pull Request **vào `t1-hardhat`**, nhờ Minh duyệt. Không commit thẳng vào `main` hay `t1-hardhat`.
4. Commit message tiếng Việt không dấu, ngắn, nói làm gì.

## 7. Quy tắc giữ nguyên

- Không commit `.env`, `keys/`, `secrets/`, khoá riêng, JWT Pinata. Không gửi khoá riêng qua chat.
- **ABI của cả hai contract đã đóng băng.** Không sửa `contracts/`, không sửa `deployments/abi/`. Cần đổi thì báo Minh.
- Không sửa `sample_data/alerts.json`. Không sửa repo ML.
- Không deploy hay gửi giao dịch Sepolia khi Minh chưa duyệt.

## 8. Quyết định đang chờ Minh chốt

| # | Nội dung |
|---|---|
| K1 | Người làm frontend (sau bài kiểm tra khả thi của Kiên) |
| K3 | Ví nào cho ai: đề xuất ADMIN Minh, PUBLISHER Kiên, VERIFIER Đức, MINTER Bảo |
| K4 | Máy chạy backend demo, người giữ khoá RSA vault |
| K9 | Có commit hồ sơ deployment công khai (địa chỉ, tx) không |
| — | Ngày N1 cụ thể và hạn chót PDF của Bảo |

## Từ viết tắt

| Từ | Nghĩa |
|---|---|
| ABI | Danh sách hàm, event, lỗi của contract; frontend/backend dùng để gọi contract |
| Đóng băng ABI | Từ mốc này không đổi ABI nữa; có test tự báo đỏ nếu ai lỡ đổi |
| Registry | Contract lưu cảnh báo depeg (publish) và kết quả hậu kiểm (attest) |
| Certificate | Contract NFT chứng nhận cảnh báo đã xác nhận depeg |
| Ignition | Công cụ deploy của Hardhat, có nhật ký, chạy lại không deploy trùng |
| Hardhat node | Chuỗi Ethereum giả chạy trên máy (chain 31337), không tốn tiền |
| SIWE | Sign-In with Ethereum: đăng nhập bằng chữ ký ví MetaMask |
| RB…, NC…, K… | Mã ràng buộc Registry, mã ràng buộc Certificate, mã quyết định; tra ở §G, §K bản kế hoạch |
| N1, N2… | Ngày thứ 1, 2… của lộ trình 21 ngày |
