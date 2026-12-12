# Việc của từng người — DepegGuard DApp

**Cập nhật:** 08/12/2026, Minh (T1, nhóm trưởng). **Đọc tệp này trước khi pull code mới.**
Tệp này chỉ trả lời "tôi làm gì tiếp". Lý do thiết kế ở `docs/KE_HOACH_CHOT_2026-11-14.md` (gọi tắt "bản kế hoạch").

---

## 0. Đọc nhanh

- **Bộ contract v2 đã lên Sepolia (06/12), đã verify mã nguồn trên Etherscan:**

  | Contract | Địa chỉ Sepolia | Mã nguồn |
  |---|---|---|
  | Registry v2 | `0xfB30FE7F373a7849d30F6ff720035a294E37958e` | https://sepolia.etherscan.io/address/0xfB30FE7F373a7849d30F6ff720035a294E37958e#code |
  | Certificate v2 (NFT) | `0xEf28AC0c668C1E91C67736ED49EA725B15eAd541` | https://sepolia.etherscan.io/address/0xEf28AC0c668C1E91C67736ED49EA725B15eAd541#code |

  Role: ADMIN Minh `0xD027…4e88` (cả hai contract), PUBLISHER Kiên `0x89dF…Ee3C`, VERIFIER Đức `0x7cA2…8FC6`, MINTER Bảo `0x4a7b…2810`. Nhật ký deploy ở `ignition/deployments/chain-11155111/` (backend đọc địa chỉ từ đây).
- **Đã gộp vào `t1-hardhat` (06/12):** API dựng giao dịch (Minh), giao diện thao tác + trang NFT (Kiên), PDF + metadata + bản thảo mục 4 (Bảo), `app/ipfs.py` dry_run + `app/rbac.py` (Đức, code Flask cũ).
- **Đã gộp 07/12:** mã hoá AES-256-GCM + RSA-OAEP, vault RSA, IPFS (Pinata), gói bằng chứng và API bằng chứng có RBAC trong `backend/` (Đức, PR #10). **Publish giờ lấy CID từ gói bằng chứng** (Minh, B3): trên Sepolia không gõ CID tay nữa, phải tạo gói trước (`POST /api/evidence/bundles`), backend tự điền CID và kiểm manifest tải được.
- **Phần còn thiếu để chạy E2E (07/12 Minh nhận làm thay để gỡ đường găng, kế hoạch "BG"):** ~~lệnh sinh khoá vault + hướng dẫn cấu hình (B1)~~ (**xong 07/12**: `backend/scripts/vault_keys.py`, mẫu `backend/.env.example`, hướng dẫn ở `backend/README.md` mục "Gói bằng chứng, vault, IPFS"), ~~ghim metadata NFT lên IPFS (B2)~~ (**xong 07/12**: mint trên Sepolia có `tokenURI = ipfs://…` khi máy demo có JWT Pinata), ~~đối chiếu provenance on-chain (B4)~~ (**xong 07/12**: manifest lệch provenance neo trên Registry thì 409, cả khi xem lẫn khi công bố), ~~giao diện công bố không cần CID + nút mở bằng chứng cho VERIFIER (B5)~~ (**xong 08/12**: hộp thoại công bố tự đóng gói bằng chứng rồi mới dựng tx, chi tiết cảnh báo có mục Bằng chứng; **Kiên duyệt**, việc 6b), ~~diễn tập trọn luồng (B6)~~ (**xong 08/12**: `backend/scripts/e2e_evidence_local.py` đạt 35/35 chạy khô và 37/37 ghim thật Pinata; máy demo của Minh qua `backend/scripts/check_evidence.py --network sepolia` 24/24: Pinata, gateway riêng, vault + recovery, đúng contract, provenance, role đúng K3, 4 ví đủ ETH). Nhánh `t3-playwright-windows` của Kiên (Playwright chạy trên Windows) đã gộp 08/12. Nhánh `t3-mo-ban-goc` của Kiên đã gộp 10/12: nút mở bản gốc tải qua API và báo lỗi bằng câu dễ hiểu (hết phiên, mất VERIFIER, tệp lệch) thay vì JSON thô; đọc log Sepolia qua nhiều RPC (Tenderly, publicnode, RPC chính) sửa lỗi 4444 ở Hoạt động gần đây, NFT, đối soát. PR #13 `t3-giao-dien-de-hieu` của Kiên đã gộp 11/12 (Minh kiểm 12/12): giao diện nói bằng lời thường cho người mới, Tổng quan có "4 bước của một cảnh báo", nhãn kết quả "Báo đúng · ConfirmedDepeg" / "Báo sai · NoDepeg", tab "Đã ghi lên chuỗi", cột "Trong vòng", "Dòng", bảng "Ai làm được gì"; chỉ đổi chữ hiển thị, không đổi API hay contract. Minh làm tiếp 12/12 các trang Kiên chưa sửa: thẻ NFT bỏ nền gradient, tiêu đề thống nhất "Chứng nhận cảnh báo #…"; bảng Dữ liệu mẫu và Hoạt động gần đây dùng nhãn ngắn "Báo đúng/Báo sai" (rê chuột thấy tên trong contract) nên không còn xuống dòng; hộp thoại thao tác có bước "Chuẩn bị → Ký trong ví → Ghi lên chuỗi → Hoàn tất", xác minh hiện "Báo đúng · ConfirmedDepeg" thay vì chữ trần; chi tiết cảnh báo bỏ "localId", "Unix predTs", "Publisher"; mục Bằng chứng và Giao dịch của tôi viết bằng lời thường. Đức và Kiên **không sửa** các tệp này trong lúc Minh làm để tránh xung đột.
- **Việc ngay bây giờ:**
  - **Đức:** phần code đã xong (ví đã có 0,05 ETH). Chuyển sang **báo cáo mục 3** và **chủ trì mục 5** (mục 4.3).
  - **Kiên:** **duyệt B5** (việc 6b: kéo `t1-hardhat`, `npm run e2e`), thử frontend trên Sepolia bằng MetaMask thật (mục 4.2).
  - **Bảo:** hoàn thiện báo cáo mục 4; ảnh bằng chứng Sepolia làm sau khi có NFT thật (mục 4.4).
  - **Minh:** phần bằng chứng (B0–B7) **xong 08/12**, máy demo đã sẵn sàng (`check_evidence.py --network sepolia` 24/24). Đã chuẩn bị script E2E-9 (`scripts-hh/e2e9-reverts.ts`) và mẫu hồ sơ (`docs/evidence/E2E_MAU.md`). Ví thử không role đã chọn 10/12: `0xb78b513aA68f594c802F4dbd531c998878191f4b` (đã có 0,01 ETH). Tiếp: chốt lịch, mở buổi kiểm thử E2E Sepolia (mục 4.1, 4.5).
- Chạy local như cũ: `npm run deploy:local`. Gõ tay `ignition deploy` thì **phải** thêm `--parameters ignition/parameters/local.json` (module không còn ví mặc định).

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

**Sepolia:** Registry v1 (`0x55F1…2340`) và Certificate khung (`0xEC4a…758e`) chỉ còn để tham khảo. Demo dùng bộ v2 đã deploy 06/12 (địa chỉ ở mục 0).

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

Mong đợi: `349 passed, 8 skipped` (8 test bị skip là kiểm tương đương, chỉ chạy với `--eq`: `357 passed`). Có backend thì cài thêm `pip install -r backend/requirements.txt`.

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
| 5 | ~~Thu địa chỉ ví 4 người, chốt K3; deploy Sepolia, verify Etherscan~~ | — | **Xong 06/12**: PRE 25/25, deploy 6 giao dịch, kiểm sau deploy 23/23, verify Etherscan 2/2 | N12 |
| 6 | Nối IPFS (T4) vào API: ~~`publish` lấy CID từ gói bằng chứng~~ (**xong 07/12**: kiểm manifest tải được + khớp dòng mẫu, gói thành `PUBLISHED`); ~~`mint` ghim metadata lên IPFS (B2)~~ (xong 07/12); cùng các phần giao lại từ Đức/Kiên: ~~lệnh khoá vault (B1)~~ (xong 07/12), ~~provenance on-chain (B4)~~ (xong 07/12), ~~giao diện (B5)~~ (xong 08/12), ~~diễn tập (B6)~~ (xong 08/12) | **Xong 08/12** | `publish`, `mint` chạy được trên Sepolia (máy demo kiểm 24/24); diễn tập trọn luồng trên local đạt (35/35, Pinata thật 37/37) | Tuần 3 |
| 7 | **Kiểm thử E2E trên Sepolia, chạy MỘT lượt đủ 11 kịch bản §J.4 bản kế hoạch** (xem mục 4.5 dưới đây), gồm E2E-9 cố ý vi phạm ràng buộc; ghi hồ sơ bằng chứng `docs/evidence/E2E_<ngày>.md` | **Sẵn sàng từ 08/12** (việc 6 xong; script E2E-9 + mẫu hồ sơ `docs/evidence/E2E_MAU.md` đã có). Còn: chốt lịch | Mỗi kịch bản: tx hash, event, mong đợi so với thực tế, ảnh. Đưa link cho Bảo (mục 4.5) và mục 1.5.3 báo cáo | Tuần 3 |
| 8 | Báo cáo mục 1 (Registry): **bản thảo đã có** (Minh giữ riêng); còn ảnh mục 1.5.3 lấy từ việc 7 | Sau việc 7 | Gửi Đức gom | Tuần 3 |
| 9 | Chốt K4 (máy chạy backend demo, người giữ khoá vault); hỏi thầy giới hạn số trang/số slide và "NFT chứng nhận, không marketplace" có được tính tiêu chí 4 không | **Ngay** | Ghi vào mục 8 | — |

### 4.2 T3 — Kiên

| # | Việc | Bắt đầu | Nộp gì / xong khi | Ngày |
|---|---|---|---|---|
| 1 | **Bài kiểm tra khả thi frontend** (khoảng 1,5 ngày, repo nháp riêng): Vite + React + TypeScript + wagmi, kết nối MetaMask vào Hardhat node; đọc `getAlertsByCoin`; ký một thông điệp; gửi một giao dịch từ `{to, data}` có sẵn | **Ngay** | Link repo nháp + ghi chú chỗ vướng. Kết quả dùng để chốt K1 | N1–N2 |
| 2 | Kiểm thư viện SIWE cho Python: `signinwithethereum` 5.x có chạy với `web3==8.0.0` không (bản `siwe` 4.4.0 **không** chạy được) | **Ngay** | Kết luận: dùng thư viện nào, hay tự viết theo §D.2 | N1–N2 |
| 3 | **Sửa `app/roles.py` theo Certificate v2** (xem danh sách bên dưới) | **Ngay** (Certificate v2 đã xong) | PR vào `t1-hardhat`; `pytest` xanh | N3 |
| 4 | Đăng nhập SIWE (backend + frontend), phiên, CSRF theo §D.2–D.3 | Sau việc 2 | Đăng nhập bằng MetaMask trên Hardhat node | N3–N5 |
| 5 | ~~Giao diện thao tác (publish, attest, mint, chuyển NFT, role) qua `/api/operations`; trang NFT; giao dịch của tôi~~ | — | **Xong 06/12** (Playwright 12/12 trên Hardhat node) | N8–N12 |
| 6 | Thử frontend trên **Sepolia** bằng MetaMask thật: đăng nhập, xem cảnh báo, trang Vai trò hiện đúng 4 ví | **Ngay** | Ghi chỗ vướng. Giao diện mới (B5) đã có 08/12; máy demo (vault, Pinata) đã sẵn sàng 08/12, publish thật làm trong buổi E2E | Tuần 3 |
| 6b | **Duyệt giao diện bằng chứng (B5)**, đã gộp vào `t1-hardhat` 08/12: hộp thoại công bố không còn ô CID (tạo gói trước rồi ký), mục Bằng chứng trong chi tiết cảnh báo, nút mở PDF/PNG cho VERIFIER. Tệp: `frontend/src/features/alerts/AlertsPage.tsx`, `features/ops/OpsProvider.tsx` (thêm bước `before`), `tests/ops.spec.ts` (2 test mới), `playwright.config.ts` (vault test). Xem luôn sửa nhỏ 08/12 trong `backend/depegguard/services/nft_view.py` + `api/certificates.py`: trang xác thực NFT giờ tải metadata `ipfs://` (Sepolia) qua gateway riêng và đối chiếu như data URI (trước đây chỉ hiện link) | **Ngay** | Kéo `t1-hardhat`, chạy `npm run e2e` (15 test), góp ý hoặc đồng ý | Tuần 3 |
| 7 | ~~Lệnh `webServer` trong `frontend/playwright.config.ts` dùng cú pháp Linux, không chạy trên Windows~~ | — | **Xong** (nhánh `t3-playwright-windows`, gộp 07/12) | — |
| 8 | Báo cáo mục 2 (Web3/DApp), 2–3 trang: 3+ chức năng on-chain, cách dựng và kiểm giao dịch, SIWE; ảnh giao diện | Sau việc 6 | Gửi Đức gom | Tuần 3 |

Việc 1–4 đã xong (gộp 05/12, `8d798ba`).

Việc 3, sửa cụ thể trong `app/roles.py`:
- Dòng MINTER: `can` chỉ còn `mintCertificate` (bỏ `linkCertificate`). Ghi rõ: chỉ cấp cho cảnh báo ConfirmedDepeg, cấp cho đúng ví publisher. `who`: "chờ K3" (không còn "T2").
- `MATRIX`: dòng `"mintCertificate / linkCertificate — cấp NFT"` đổi thành `"mintCertificate — cấp NFT"`, nơi thực thi `"On-chain, Certificate"` (bỏ "(T2)").
- Thêm dòng "chuyển NFT (`safeTransferFrom`)": chỉ chủ NFT, không cần role. Thêm `verifyCertificate`, `certificateOf` vào dòng đọc (view).
- Tách **hai sổ quyền**: ADMIN của Registry và ADMIN của Certificate là hai quyền riêng (§H.3). Trang Vai trò hiện hai bảng, mỗi bảng ghi rõ contract.
- Không sửa `contracts/`. Có thắc mắc về contract thì hỏi Minh.

### 4.3 T4 — Đức

| # | Việc | Bắt đầu | Nộp gì / xong khi | Ngày |
|---|---|---|---|---|
| 1 | ~~Rebase nhánh `t4-ipfs-rbac` lên `t1-hardhat`~~ (xong, gộp 06/12) | — | `test_ipfs`, `test_rbac` xanh trên nhánh đã rebase, không làm đỏ test khác | N1 |
| 2 | ~~Khung FastAPI~~ (Kiên đã dựng thay, gộp 05/12): `backend/` theo §B.4, chạy được `/api/docs`, `GET /api/config`, `GET /api/alerts` đọc Registry trên Hardhat node (`npm run deploy:local` để có Registry) | Sau việc 1 | PR vào `t1-hardhat`. **Minh chờ việc này** để làm phần chuỗi | N1–N2 |
| 3 | ~~Vault RSA + đóng gói bằng chứng (manifest v2, §I.8) chạy với `dry_run`, trong `backend/`~~ | — | **Xong 07/12** (PR #10). Lệnh sinh khoá vault: Minh đã làm (B1, `backend/scripts/vault_keys.py`) | N3–N5 |
| 4 | ~~`backend/depegguard/infra/ipfs.py`: ghim tệp/JSON lên Pinata, trả CID~~ | — | **Xong 07/12**. Phần gắn `metadata_pinner`: Minh đã làm (B2) | Tuần 2–3 |
| 5 | ~~Xin Sepolia ETH (faucet) cho ví VERIFIER `0x7cA2…8FC6`~~ | — | **Xong**: ví có 0,05 ETH | — |
| 6 | ~~API bằng chứng có RBAC (§F.6): `POST /api/evidence/bundles` (PUBLISHER), `GET /api/alerts/{id}/evidence` (công khai), `GET /api/alerts/{id}/evidence/files/{name}` (chỉ VERIFIER)~~ | — | **Xong 07/12** (test 200/401/403/404/409/422/503). Đối chiếu provenance on-chain: Minh đã làm (B4) | Tuần 2–3 |
| 7 | Báo cáo mục 3 (IPFS + RBAC), 2–3 trang; **chủ trì mục 5**: gom báo cáo Word (chữ > 14), slide (chữ > 18), bảng chữ viết tắt chung, tài liệu tham khảo, caption, video demo có phụ đề | Việc 7 của Minh xong (có ảnh, link) | Bản Word + slide + video | Tuần 3 |

### 4.4 T2 — Bảo (khi rảnh)

| # | Việc | Bắt đầu | Nộp gì | Ngày |
|---|---|---|---|---|
| 1 | ~~**PDF `audit_report`**~~ (xong, gộp 06/12) cho Terra và SVB, đặt trong `sample_data/terra_2022_05/`, `sample_data/svb_2023_03/` (số liệu lấy từ báo cáo hậu kiểm của repo ML, chỉ đọc) | **Ngay** | Hai tệp PDF. **Hạn chót: Minh sẽ báo**; quá hạn sẽ giao người khác | N3–N5 |
| 2 | ~~Mẫu **metadata NFT**~~ (xong, gộp 06/12) (JSON ERC-721): `name`, `description`, `attributes` gồm `alertId`, `coin`, `horizonH`, `dir`, `outcome`, `realizedDevBps`, `evidenceCid`, `registry`, `chainId`, `attestTx` (§I.8). Backend sẽ ghim tệp này lên IPFS, `tokenURI` = `ipfs://<CID>` | **Ngay** | Một tệp JSON mẫu cho cảnh báo UST đầu tiên trong `alerts.json` | N8 |
| 3 | Báo cáo mục 4 (NFT), 2–3 trang (**bản thảo đã gộp 06/12**; còn mục 4.5: địa chỉ contract ở mục 0 và 4 ảnh Sepolia sau khi có NFT thật; Ảnh 4.6: dùng giao dịch revert thật do kịch bản E2E-9 tạo (ví dụ ví không phải MINTER thử cấp NFT, NC1), kèm ảnh giao diện từ chối trước khi gửi): Certificate v2 làm gì, vì sao mint và liên kết trong một giao dịch, các ràng buộc NC1–NC8 (lấy từ §G.2, §H.2 bản kế hoạch) | Sau việc 2 | Theo checklist rubric mục 5 | Tuần 3 |

### 4.5 Kiểm thử E2E trên Sepolia (cả nhóm, MỘT lượt; phần bằng chứng đã sẵn sàng 08/12)

**Số liệu đo cho báo cáo (12/12, Minh):** thư mục [`do-luong/`](../do-luong/README.md): bảng chi phí gas (Hardhat, Sepolia thật, quy USD), độ phủ test hợp đồng 100% dòng và câu lệnh, quét Slither (code nhóm: 0 High/Medium, 1 Low đã giải thích). Sau buổi quay chạy lại `do-luong/gas/gas_sepolia.py` để có gas thật của công bố, xác minh, cấp NFT.

**Nội dung slide thuyết trình (Đức dựng, mỗi người đọc phần mình): [`docs/NOI_DUNG_SLIDE.md`](NOI_DUNG_SLIDE.md).** Bản 12/12 của Minh: mẫu slide (phông, màu, cỡ chữ ≥ 20pt, chân trang, caption) và nội dung 53 slide, mỗi slide có chữ trên slide, hình/bảng kèm caption, lời nói; ảnh lấy theo tên tệp ở mục 5 kịch bản demo.

**Kịch bản quay demo thứ Bảy 12/12 (Minh quay trước thành video nộp; mọi người đọc): [`docs/KICH_BAN_DEMO.md`](KICH_BAN_DEMO.md).** Cập nhật 12/12: Minh chụp toàn bộ ảnh theo danh sách mục 5 (tên tệp, dùng cho slide hay mục báo cáo nào, caption gợi ý), xong chia cho từng người; thêm cảnh 6b (NFT trong MetaMask và trang token Etherscan). Chốt 10/12: Minh quay một mình trên một máy, vận hành 4 ví giữ 4 role; **Kiên, Đức, Bảo gửi riêng Minh khoá riêng của đúng tài khoản giữ role trước thứ Sáu 11/12 (không gửi 12 từ)**.

Theo §J.4 bản kế hoạch; đáp ứng rubric 1 "kiểm thử thành công trên testnet", 3 "demo truy xuất", 4 "demo giao dịch". Minh điều phối và ghi hồ sơ; mỗi người tự ký bằng ví của mình.

| Mã | Ca | Ai ký | Mong đợi |
|---|---|---|---|
| E2E-1 | 4 ví role + 1 ví không role đăng nhập | Cả 4 + ví thử | Mỗi ví thấy đúng role |
| E2E-2 | Công bố 1 cảnh báo ConfirmedDepeg **có ảnh SHAP** (gói đủ PDF + PNG + manifest JSON) | Kiên | `AlertPublished`, manifest tải được |
| E2E-3 | Xác minh cảnh báo đó | Đức | `ConfirmedDepeg` |
| E2E-4 | Cấp NFT, xác thực | Bảo | `CertificateIssued`, `verifyCertificate` khớp |
| E2E-5 | Chủ NFT chuyển cho ví khác | Kiên | `Transfer` |
| E2E-6 | VERIFIER mở PDF, PNG | Đức | Tải được, băm khớp |
| E2E-7 | Ví không role mở bằng chứng | Ví thử | 403, có `audit_log` |
| E2E-8 | Ca NoDepeg (`localId` 7): công bố, xác minh | Kiên, Đức | `NoDepeg`, không có nút cấp NFT |
| E2E-9 | Cố ý vi phạm ràng buộc: mỗi mã một giao dịch revert đúng lý do (RB1, RB12, PROV2, NC1… bằng ví ADMIN) | Minh (script) | Etherscan báo Fail, đúng câu lỗi |
| E2E-10 | Thu hồi VERIFIER của một ví thử, ví đó mở lại bằng chứng | Minh, ví thử | 403 |
| E2E-11 | Ví tự xác minh cảnh báo do chính nó công bố (ví thử) | Minh, ví thử | Bị chặn RB9 |

Trước buổi chạy: mỗi ví có Sepolia ETH (4 ví role đã đủ, kiểm 08/12; **ví thử không role** cho E2E-7, 10, 11 cần chọn và nạp ETH); mọi người `git pull`; chọn cảnh báo có ảnh SHAP cho E2E-2 (chỉ 5/14 cảnh báo có). Ngay trước buổi, Minh chạy `python backend/scripts/check_evidence.py --network sepolia` trên máy demo (phải đạt hết). Sau buổi chạy: **tập demo thêm 2 lượt** (rubric 2: tối đa 1 lỗi giao dịch khi demo).

**Họp online (Meet), không cần ngồi chung:** backend chạy ở máy Minh (chỉ ở đó có vault, JWT Pinata, DB) và mở ra ngoài bằng một link `https://…trycloudflare.com` (Cloudflare Tunnel). Mỗi người mở link đó trên máy mình, MetaMask chọn mạng **Sepolia**, ký bằng ví của mình; không ai gửi khoá riêng cho ai. Minh bật bằng một lệnh `powershell -ExecutionPolicy Bypass -File backend/scripts/demo_tunnel.ps1` (đã thử 10/12: link công khai, đăng nhập SIWE, cookie Secure đều chạy; xem `backend/README.md`, mục "Bật máy demo Sepolia qua tunnel"). Mỗi lần bật tunnel ra link mới: gửi lại link cho nhóm.

## 5. Ai chờ ai

| Người chờ | Chờ gì | Từ ai | Khi nào cần |
|---|---|---|---|
| ~~Minh~~ | ~~Khung FastAPI~~ | Kiên đã dựng thay, đã gộp 06/12 | — |
| Kiên (trang thao tác, trang NFT) | API dựng giao dịch | Minh | **Đã có 06/12** |
| ~~Minh, Kiên, Bảo~~ | ~~`evidence_bundle`, `infra/ipfs` trong `backend/`~~ | Đức | **Đã có 07/12** |
| ~~Kiên, Minh~~ | ~~Mẫu metadata NFT~~ | Bảo | Đã có 06/12 |
| ~~Đức (gói bằng chứng thật)~~ | ~~PDF Terra/SVB~~ | Bảo | Đã có 06/12 |
| ~~Minh (deploy Sepolia)~~ | ~~Địa chỉ ví của cả 4 người~~ | Cả nhóm | **Đã deploy 06/12** |
| Cả nhóm (kiểm thử E2E Sepolia, mục 4.5) | Phần nối bằng chứng B1–B6 (khoá vault, metadata NFT, giao diện, diễn tập) | **Minh** | **Đã xong 08/12** (B0–B7). Chờ chốt lịch buổi E2E |
| Đức (gom báo cáo, slide, video) | Mục 1, 2, 4 và ảnh, link từ buổi E2E | Minh, Kiên, Bảo | Tuần 3 |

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

## 8. Quyết định của Minh (đang chờ và đã chốt)

| # | Nội dung |
|---|---|
| K1 | Người làm frontend (sau bài kiểm tra khả thi của Kiên) |
| ~~K3~~ | **Đã chốt 06/12:** ADMIN Minh, PUBLISHER Kiên, VERIFIER Đức, MINTER Bảo (địa chỉ ở mục 0) |
| K4 | Máy chạy backend demo, người giữ khoá RSA vault |
| ~~K9~~ | **Đã chốt 06/12:** commit nhật ký Ignition `ignition/deployments/chain-11155111/` (địa chỉ, tx, block; không khoá) |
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
