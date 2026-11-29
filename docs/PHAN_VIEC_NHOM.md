# Việc của từng người — DepegGuard DApp

**Cập nhật:** 29/11/2026, Minh (T1, nhóm trưởng). **Đọc tệp này trước** khi pull code mới về.
Chi tiết thiết kế ở `docs/KE_HOACH_CHOT_2026-11-14.md` (gọi tắt "bản kế hoạch"); tệp này chỉ nói *làm gì tiếp*.

---

## 1. Tình hình hiện tại

**Nhánh tích hợp hiện tại:** `t1-hardhat`. `main` chưa có các thay đổi dưới đây.

| Đã xong | Ở đâu |
|---|---|
| Kế hoạch tổng thể: kiến trúc đích React + FastAPI + Hardhat 3, lộ trình 21 ngày | bản kế hoạch |
| Hardhat 3 build song song pipeline cũ, chứng minh tương đương (EQ1–EQ3) | `hardhat.config.ts`, `scripts-hh/`, `scripts/artifact_source.py` |
| Test không còn đọc `.env` thật của máy | `tests/conftest.py` |
| **Registry v2** (chưa deploy Sepolia). **ABI đã đóng băng 29/11**, khoá bằng `tests/test_abi_freeze.py` | `contracts/DepegRegistry.sol`, ABI ở `deployments/abi/DepegRegistry.json` |
| Test Hardhat cho Registry v2: 55 test Solidity (có fuzz, invariant), 5 test TypeScript | `test/solidity/`, `test/nodejs/` |
| Deploy bằng Ignition trên Hardhat node local + kiểm sau deploy | `ignition/modules/DepegRegistry.ts`, `scripts-hh/check-registry-deploy.ts` |
| 265 test pass (pytest) | `tests/` |

**Thay đổi ảnh hưởng tới mọi người:**

1. **ABI Registry v2 chỉ thêm, không đổi hàm cũ.** Thêm `getRoleMember`, `getRoleMemberCount`, `MAX_CID_LENGTH`, event `ProvenanceSet`, error `ConflictingRole`.
2. **Quy tắc mới trên Registry v2:**
   - Một ví chỉ giữ được **một** trong ba role ADMIN, PUBLISHER, VERIFIER.
   - Publisher **không** tự xác minh được cảnh báo của chính mình (kể cả khi sau đó được đổi sang Verifier).
   - `evidenceCid` không được rỗng, tối đa 100 ký tự.
   - `setProvenance` chỉ gọi được một lần.
3. **Certificate (NFT) chuyển cho T1 (Minh)** từ 29/11, vì T2 đang bận. `linkCertificate` sẽ bị bỏ: mint và liên kết với cảnh báo trong một giao dịch.
4. **Hướng đích:** người dùng tự ký giao dịch bằng MetaMask, server **không** giữ khoá ví. Code Flask hiện tại vẫn chạy, giữ nguyên tới khi phần mới thay thế xong.
5. Registry v1 trên Sepolia (`0x55F1…2340`) chỉ còn để tham khảo. Demo sẽ dùng Registry v2 deploy mới (chưa deploy).

## 2. Lấy code và dựng môi trường

Yêu cầu: Python 3.13, Node ≥ 22.13.

```
git fetch origin
git switch t1-hardhat
py -3.13 -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
npm ci
python scripts/compile.py
npm run artifacts:build
python -m pytest -q -W error
```

Kết quả mong đợi: `265 passed, 8 skipped`. 8 test bị skip là kiểm tra tương đương, chỉ chạy với `--eq`.

Test và công cụ contract (Hardhat):

| Lệnh | Làm gì | Mong đợi |
|---|---|---|
| `npm run test:sol` | Test Solidity (fuzz 512 lượt, invariant 128 lượt) | `55 passing` |
| `npm run test:sol:deep` | Như trên, fuzz 10.000 lượt (khoảng 1 phút) | `55 passing` |
| `npm run test:ts` | Test TypeScript: Ignition + 14 dòng `alerts.json` | `5 passing` |
| `npm run typecheck` | Kiểm kiểu TypeScript | Không có lỗi |
| `npm run node:local` (cửa sổ riêng), rồi `npm run deploy:local` và `npm run check:local` | Deploy Registry v2 lên Hardhat node, kiểm 11 dòng | `Tất cả 11 dòng kiểm OK` |

Không cần `.env` hay mạng Sepolia cho bất kỳ lệnh nào ở trên.

**Làm việc:** tạo hoặc rebase nhánh riêng của mình từ `t1-hardhat`, rồi mở Pull Request **vào `t1-hardhat`**. Không commit thẳng vào `main` hay `t1-hardhat`.

## 3. Việc của từng người (Tuần 1)

### T1 — Minh
| # | Việc | Xong khi |
|---|---|---|
| 1 | ~~Test Hardhat (Solidity + fuzz) cho Registry v2; module Ignition deploy trên Hardhat node local~~ | **Xong 29/11** |
| 2 | ~~Đóng băng ABI Registry v2~~ | **Xong 29/11** (§H.2 của bản kế hoạch) |
| 3 | **Certificate v2** theo §H.2 (K5) + test | Test NC1–NC8 xanh, kể cả ca chống mint trùng qua callback |
| 4 | Phần chuỗi của backend: dựng giao dịch, kiểm tx hash (§E.3) | Sau khi T4 có khung FastAPI |

### T3 — Kiên
| # | Việc | Cần nộp |
|---|---|---|
| 1 | **Bài kiểm tra khả thi frontend** (khoảng 1,5 ngày, repo nháp riêng): Vite + React + TypeScript + wagmi kết nối MetaMask vào Hardhat node; đọc `getAlertsByCoin`; ký một thông điệp; gửi một giao dịch từ `{to, data}` có sẵn | Link repo nháp + ghi chú chỗ vướng. Kết quả này dùng để chốt K1 |
| 2 | Kiểm thư viện SIWE cho Python: `signinwithethereum` 5.x có tương thích `web3==8.0.0` không (bản `siwe` 4.4.0 **không** tương thích) | Kết luận dùng thư viện nào, hay tự hiện thực theo §D.2 |
| 3 | Sau đó: đăng nhập SIWE (backend + frontend), phiên, CSRF theo §D.2–D.3 | Theo §L.2 |
| 4 | Khi Certificate v2 xong: sửa `app/roles.py` (bỏ `linkCertificate`, tách hai sổ quyền Registry/Certificate) | — |

### T4 — Đức
| # | Việc | Cần nộp |
|---|---|---|
| 1 | Rebase nhánh `t4-ipfs-rbac` lên `t1-hardhat` | `test_ipfs`, `test_rbac` xanh trên nhánh đã rebase, không làm đỏ test khác |
| 2 | Khung FastAPI: `backend/` theo §B.4, chạy được `/api/docs`, `GET /api/config`, `GET /api/alerts` đọc Registry trên Hardhat node | PR vào `t1-hardhat` |
| 3 | Vault RSA + đóng gói bằng chứng (manifest v2, §I.8) chạy với `dry_run` | Test bundle với `dry_run` |

### T2 — Bảo (khi rảnh)
| # | Việc | Cần nộp |
|---|---|---|
| 1 | **PDF `audit_report`** cho Terra và SVB, đặt trong `sample_data/terra_2022_05/`, `sample_data/svb_2023_03/` (nguồn số liệu: báo cáo hậu kiểm của repo ML, chỉ đọc) | Hai tệp PDF. **Hạn chót: Minh sẽ báo**; quá hạn sẽ giao người khác |
| 2 | Nội dung metadata NFT (tên, mô tả, thuộc tính), theo §I.8 | Một tệp JSON mẫu |
| 3 | Phần báo cáo mục 4 (NFT), 2–3 trang | Theo checklist rubric mục 5 |

## 4. Phụ thuộc giữa mọi người

- Không ai phải chờ ai trong Tuần 1.
- **Đầu Tuần 2:** cần Certificate v2 (T1) để làm luồng NFT, cần PDF (T2) cho gói bằng chứng thật, cần khung FastAPI (T4) để T1 và T3 gắn backend vào.
- Deploy Sepolia (khoảng N12) cần địa chỉ ví của 4 người (K3), **chỉ địa chỉ, không gửi khoá**.

## 5. Quy tắc giữ nguyên

- Không commit `.env`, `keys/`, `secrets/`, khoá riêng, JWT Pinata. Không gửi khoá riêng qua chat.
- Không sửa `contracts/` nếu chưa qua T1. Không sửa `sample_data/alerts.json`. Không sửa repo ML.
- Không deploy hay gửi giao dịch Sepolia khi Minh chưa duyệt.
- Commit message tiếng Việt không dấu, ngắn, nói việc gì.

## 6. Quyết định đang chờ Minh chốt

| # | Nội dung |
|---|---|
| K1 | Người làm frontend (sau bài kiểm tra khả thi của Kiên) |
| K3 | Ví nào cho ai: ADMIN, PUBLISHER, VERIFIER, MINTER |
| K4 | Máy chạy backend demo, người giữ khoá RSA vault |
| K9 | Có commit hồ sơ deployment công khai (địa chỉ, tx) không |
| — | Hạn chót PDF của T2 |
