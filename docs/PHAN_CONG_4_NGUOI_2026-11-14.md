# Phân công 4 người — Smart Contract + Web3 + DApp (hướng Alert Registry)

Ngày lập: 14/11/2026, cho cuộc họp tối cùng ngày. Thư mục: `E:\BlockChains\depegguard-dapp\depegguard-dapp\`.
Cơ sở: khung repo hiện có (commit `3376df2` "Initial skeleton") và rubric của bộ môn (5 mục × 10 điểm).

> **ĐÃ BỊ THAY THẾ — đọc `KE_HOACH_CHOT_2026-11-14.md`, không làm theo tệp này.**
> Giữ lại làm bản đề xuất gốc để đối chiếu. Phân công thật ở §4 bản chốt, chữ ký hàm ở §3.1
> (bản này còn ghi `probBps`, đã bỏ).
>
> **Trạng thái: ĐỀ XUẤT, chưa chốt.** Các ngày mốc và việc của từng người là gợi ý để nhóm sửa trong cuộc họp. Hướng Alert Registry cũng đang ở mức đề xuất (xem `TEAM_DISCUSSION.md`).

## 1. Khung hiện có (đã kiểm trên máy)

| Thành phần | Có sẵn | Còn thiếu |
|---|---|---|
| Contract | `DepegRegistry.sol` (chỉ có chú thích TODO), `DepegEventCertificate.sol` (khung ERC-721) | Toàn bộ logic Solidity |
| Python | `app/{crypto,ipfs,rbac,web3_client,routes}.py` (mỗi tệp 13–28 dòng, khung) | Toàn bộ cài đặt |
| Scripts | `compile.py`, `deploy.py`, `gen_keys.py`, `interact.py`, `seed_demo.py` (khung 2–6 dòng) | Toàn bộ cài đặt |
| Giao diện | `templates/{base,index,alerts,publish}.html` | Nối với chuỗi |
| Tài liệu | `ARCHITECTURE`, `DEMO_SCRIPT`, `REPORT_CHECKLIST`, `RUBRIC_MAPPING`, `SETUP`, `TEAM_DISCUSSION` | Cập nhật trạng thái |
| Kiểm thử | Chưa có thư mục `tests/` | `tests/test_contracts.py` (RUBRIC_MAPPING đã nhắc tên tệp) |

Công nghệ đã ghi trong khung: Solidity 0.8.24 + OpenZeppelin 5.0.2, Web3.py 8, Flask + Jinja2, IPFS qua Pinata, AES-256-GCM + RSA-OAEP, AccessControl với 3 vai trò (ADMIN / PUBLISHER / VERIFIER).

## 2. Luồng Alert Registry (theo `ARCHITECTURE.md`)

ML sinh cảnh báo → mã hoá trường nhạy cảm (AES, khoá bọc RSA) → pin metadata/PDF/PNG lên IPFS → ví PUBLISHER gọi `publishAlert(...)` → hết horizon thì ví VERIFIER gọi `attestOutcome` → cảnh báo `ConfirmedDepeg` được mint NFT chứng nhận → DApp đọc và hiển thị.

Dữ liệu demo có sẵn từ phía ML (đã commit, không cần chạy lại mô hình): 14 hình SHAP waterfall `depegguard-ml/docs/figures/post_freeze_local_shap_*.png` cho Terra, SVB, USDe. Chỉ đọc, không sửa repo ML.

## 3. Bảng phân công

| Người | Mục rubric | Việc chính | Tệp phụ trách |
|---|---|---|---|
| **T1** | **Mục 1 — Hợp đồng thông minh (10đ)** | `publishAlert`, `attestOutcome`, `getAlert`, `getAlertsByCoin`; ràng buộc: `onlyRole`, `probBps ≤ 10000`, coin hợp lệ, `horizon ∈ {1,6,24}`, chống trùng, không xác minh trước khi hết horizon; test; deploy Sepolia; trình bày kỹ thuật cài ràng buộc | `contracts/DepegRegistry.sol`, `tests/test_contracts.py`, `scripts/compile.py`, `scripts/deploy.py` |
| **T2** | **Mục 4 — Token / NFT (10đ)** | `DepegEventCertificate.sol` (ERC-721): `mintCertificate` (cấp), chuyển (`safeTransferFrom`), `verifyCertificate` (xác thực), `linkCertificate`; kịch bản giao dịch demo; **thêm:** tạo khoá RPC mới và ví testnet, giữ `.env` | `contracts/DepegEventCertificate.sol`, `scripts/seed_demo.py`, `scripts/interact.py`, `.env.example` |
| **T3** | **Mục 2 — Web3.py / DApp (10đ)** | `send_tx` (ký, gửi, chờ receipt), 3 chức năng on-chain: `/publish` (gửi tx), `/alerts` (đọc), `/` (trạng thái); AES-256-GCM + RSA-OAEP; tập chạy để lỗi giao dịch khi demo ≤ 1 | `app/web3_client.py`, `app/routes.py`, `app/crypto.py`, `app/templates/*`, `scripts/gen_keys.py` |
| **T4** | **Mục 3 — IPFS + RBAC (10đ)** và **chủ trì Mục 5 (10đ)** | `pin_file`, `pin_json`, `fetch`; 3 loại dữ liệu (PDF, PNG, JSON); RBAC: kiểm `hasRole` trước khi phục vụ/giải mã; mẫu dữ liệu từ hình SHAP của ML; tổng hợp báo cáo, slide, bảng chữ viết tắt, tài liệu tham khảo, video demo có caption | `app/ipfs.py`, `app/rbac.py`, `sample_data/`, `docs/DEMO_SCRIPT.md`, `docs/REPORT_CHECKLIST.md` |

Mục 5 là việc chung: mỗi người viết 2–3 trang phần của mình, T4 gom và chịu trách nhiệm chính tả, caption, cỡ chữ (slide > 18, Word > 14), tương phản màu, video có caption.

## 4. Phụ thuộc và mốc đề xuất

Hạn nộp báo cáo ≈ 01/12 (chưa có xác nhận ngày trình bày).

| Mốc | Việc |
|---|---|
| Trước 20/11 | T1 chốt chữ ký hàm của `DepegRegistry` và T2 chốt chữ ký `DepegEventCertificate` (giao diện), để T3 và T4 viết song song |
| 20–24/11 | Cài đặt từng phần, test cục bộ |
| ≈ 25/11 | Deploy Sepolia một lần; địa chỉ ghi vào `deployments/` |
| 26–28/11 | Nối đầy đủ, tập demo nhiều lần (mục tiêu ≤ 1 lỗi tx) |
| 28/11–01/12 | Báo cáo, slide, quay video có caption |

Chuỗi phụ thuộc: T1 (hàm) → T3 (gọi hàm) và T4 (RBAC dùng `hasRole`); T2 (NFT) phụ thuộc T1 ở `linkCertificate(alertId, tokenId)`.

## 5. Điểm cần chốt trong cuộc họp

1. Hướng chính thức: Alert Registry hay DApp độc lập (đơn giản hơn nhưng lệch đề tài)?
2. Token: giữ NFT (ERC-721, khung đã có), hay thêm ERC-20? Rubric cho phép một trong hai.
3. Testnet: Sepolia? Nhà cung cấp RPC nào? **Khoá RPC cũ đã lộ trong chat, phải tạo khoá mới** (T2 đảm nhiệm).
4. Pinata hay dịch vụ IPFS khác?
5. Ai quay video demo, ngày trình bày, định dạng nộp?
6. Ghi tên 4 thành viên vào cột "Người".

## 6. Ràng buộc an toàn

- Không commit `.env`, khoá riêng, JWT Pinata; thư mục `keys/` nằm ngoài Git.
- Dùng ví testnet riêng cho dự án, không dùng ví cá nhân.
- Repo ML (`depegguard-ml`) đã đóng băng với tag `freeze-ai-ml-2026-11-24`: DApp chỉ đọc dữ liệu từ đó, không sửa.

## 7. Đối chiếu nhanh rubric

| Mục | Điểm | Yêu cầu chính của rubric | Người |
|---|---|---|---|
| 1 | 10 | ≥ 3 nghiệp vụ; ≥ 2 ràng buộc (trình bày kỹ thuật); test trên testnet; minh hoạ chức năng | T1 |
| 2 | 10 | ≥ 3 chức năng on-chain; ≤ 1 lỗi tx khi demo; mã hoá RSA/AES nếu nhạy cảm | T3 |
| 3 | 10 | ≥ 3 loại dữ liệu; upload + retrieve; RBAC; demo truy xuất | T4 |
| 4 | 10 | ≥ 1 token/NFT; ≥ 2 nghiệp vụ token; test hoặc demo giao dịch | T2 |
| 5 | 10 | Chính tả, số trang/slide, caption, chữ viết tắt, tài liệu tham khảo, cỡ chữ, tương phản, video có caption | T4 chủ trì, cả nhóm |
