# Kịch bản demo (cho mục 5 — Thuyết trình)

> **Nguồn sự thật của repo là `docs/KE_HOACH_CHOT_2026-11-14.md`** (hướng đã chốt ngày 14/11).
> Tệp này viết trước khi chốt; chỗ nào khác thì tin bản kế hoạch chốt.


Mục tiêu: trong một lần chạy, chạm đủ 4 mục kỹ thuật của rubric. Quay màn hình có caption.

## Chuẩn bị (trước khi quay)

- Đã deploy contract lên Sepolia, `.env` đủ địa chỉ + key.
- Mở sẵn: terminal, DApp (http://127.0.0.1:5000), trình duyệt Etherscan Sepolia.

## Kịch bản (≈5 phút)

1. **Giới thiệu (30s).** "DepegGuard: hệ thống cảnh báo sớm depeg stablecoin. Mô hình ML
   sinh cảnh báo, blockchain ghi lại bất biến và cấp chứng nhận cho sự kiện đã xác nhận."

2. **Mục 1 — Smart contract (1 phút).**
   - Mở Etherscan tới địa chỉ `DepegRegistry` đã deploy → cho thấy contract trên testnet.
   - Nói 3 nghiệp vụ (publish/attest/truy xuất) + 2 ràng buộc (role + điều kiện hợp lệ).

3. **Mục 3 — IPFS + mã hóa (1 phút).**
   - Ở trang **Công bố**, chọn coin USDC, nạp report PDF + chart PNG + ghi chú nhạy cảm.
   - Nói: PDF/PNG/JSON (3 loại) pin lên IPFS; ghi chú mã hóa AES-256-GCM, khóa bọc RSA.
   - Mở CID trên gateway Pinata → cho thấy retrieve thành công; trường nhạy cảm là ciphertext.

4. **Mục 2 — Gửi tx qua Web3.py (1 phút).**
   - Bấm **Gửi giao dịch** → cho thấy tx hash, chờ confirm (≤1 lỗi).
   - Mở trang **Cảnh báo** → danh sách đọc từ chuỗi (đọc dữ liệu); trang **Trạng thái** →
     tổng số + pending/confirmed (hiển thị trạng thái). Đủ 3 chức năng on-chain.

5. **Mục 4 — NFT (1 phút).**
   - Chạy xác minh (`attestOutcome` = ConfirmedDepeg) cho một cảnh báo quá khứ (USDC SVB).
   - `mintCertificate` → cho thấy NFT trên Etherscan (mint = cấp); `safeTransferFrom` sang
     ví khác (chuyển); `verifyCertificate` trả owner + alertId + tokenURI (xác thực).

6. **Kết (30s).** Nhắc RBAC: chỉ VERIFIER giải mã được ghi chú nhạy cảm; demo ví PUBLISHER
   thử giải mã → bị từ chối.

## Lưu ý quay video

- Caption mọi bước (rubric yêu cầu video có caption).
- Màu nền/chữ tương phản khi trình slide.
- Chuẩn bị sẵn cảnh báo "USDC SVB 2023-03-11" (predictionTime trong quá khứ) để `attestOutcome`
  không vướng ràng buộc "horizon chưa hết".
