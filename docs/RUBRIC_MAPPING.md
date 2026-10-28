# Đối chiếu Rubric ↔ Repo

Mỗi mục rubric (10đ) → dự kiến nằm ở đâu. **Tất cả đang ở trạng thái chưa làm (chỉ có khung).** Cột "Ở đâu" là đề xuất.

## Mục 1 — Xây dựng & Triển khai Hợp đồng thông minh (10đ)

| Yêu cầu | Ở đâu | Trạng thái |
|---|---|---|
| ≥3 nghiệp vụ chính | `contracts/DepegRegistry.sol`: `publishAlert` (công bố), `attestOutcome` (xác minh), `getAlert`/`getAlertsByCoin` (truy xuất) | ⬜ chưa làm |
| ≥2 ràng buộc logic | (1) kiểm tra quyền: `onlyRole(PUBLISHER_ROLE)`, `onlyRole(VERIFIER_ROLE)`; (2) điều kiện hợp lệ: `probBps ≤ 10000`, coin ∈ tập cho phép, `horizon ∈ {1,6,24}`, chống trùng (`_usedKey`), không xác minh trước khi hết horizon | ⬜ chưa làm |
| Deploy + test testnet | `scripts/deploy.py` (Sepolia), `tests/test_contracts.py` | ⬜ chưa làm |
| Minh hoạ chức năng | `docs/ARCHITECTURE.md`, `docs/DEMO_SCRIPT.md` | ⬜ chưa làm |


## Mục 2 — Tương tác qua Web3.py / Frontend (DApp) (10đ)

| Yêu cầu | Ở đâu | Trạng thái |
|---|---|---|
| ≥3 chức năng on-chain | `app/routes.py`: `/publish` (gửi tx), `/alerts` (đọc dữ liệu), `/` (hiển thị trạng thái) | ⬜ chưa làm |
| ≤1 lỗi tx khi demo | `app/web3_client.send_tx` (ký/gửi/chờ receipt) | ⬜ chưa làm |
| Mã hóa I/O nhạy cảm (RSA/AES) | `app/crypto.py`: AES-256-GCM + RSA-OAEP | ⬜ chưa làm |


## Mục 3 — Tích hợp IPFS + RBAC (10đ)

| Yêu cầu | Ở đâu | Trạng thái |
|---|---|---|
| ≥3 loại dữ liệu | PDF báo cáo + PNG biểu đồ + JSON metadata (`sample_data/`) | ⬜ chưa làm |
| ≥2 thao tác (upload + retrieve) | `app/ipfs.py`: `pin_file`/`pin_json` (upload), `fetch` (retrieve) | ⬜ chưa làm |
| Role-Based Access Control | `app/rbac.py`: kiểm tra role on-chain (`hasRole`) trước khi phục vụ/giải mã; khóa AES chỉ verifier mở được | ⬜ chưa làm |
| Demo truy xuất | `docs/DEMO_SCRIPT.md` | ⬜ chưa làm |


## Mục 4 — Token ERC-20 / NFT Marketplace (10đ)

| Yêu cầu | Ở đâu | Trạng thái |
|---|---|---|
| ≥1 token/NFT contract | `contracts/DepegEventCertificate.sol` (ERC-721 + OpenZeppelin) | ⬜ chưa làm |
| ≥2 nghiệp vụ token | mint (`mintCertificate` — cấp), transfer (ERC-721 `safeTransferFrom` — chuyển), verify (`verifyCertificate` — xác thực) | ⬜ chưa làm |
| Kiểm thử / demo giao dịch | `scripts/seed_demo.py`, `docs/DEMO_SCRIPT.md` | ⬜ chưa làm |


## Mục 5 — Báo cáo & Thuyết trình (10đ)

| Yêu cầu | Gợi ý |
|---|---|
| Không lỗi chính tả; có số slide / số trang; cỡ chữ slide > 18, Word > 14 | xem `docs/REPORT_CHECKLIST.md` |
| Caption hình ảnh/bảng, bảng chữ viết tắt, tài liệu tham khảo | `docs/ARCHITECTURE.md` có sơ đồ để chụp |
| Màu nền/chữ tương phản, video demo có caption | quay theo `docs/DEMO_SCRIPT.md` |

## Ghi chú

Bảng này chỉ để đối chiếu rubric ↔ vị trí code dự kiến. Chưa có cài đặt nào; xem `docs/TEAM_DISCUSSION.md` cho các điểm cần team chốt trước khi viết code.
