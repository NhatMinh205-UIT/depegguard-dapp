# Kiến trúc DepegGuard DApp

> **Viết trước khi chốt — đã được `docs/KE_HOACH_CHOT_2026-11-14.md` thay thế ở phần chữ ký hàm
> và luồng dữ liệu.** Chỗ nào khác thì tin bản kế hoạch chốt. Tệp này giữ lại vì phần bảng thành
> phần và phần "vì sao tách hai contract" vẫn đúng. Đã sửa ngày 14/11 cho khớp §3.1 và §0 của
> bản chốt.


## Thành phần

| Lớp | Công nghệ | Vai trò |
|---|---|---|
| Smart contract | Solidity 0.8.24 + OpenZeppelin 5.0.2 | Sổ cảnh báo + NFT chứng nhận |
| Tương tác chuỗi | Web3.py 8 | Deploy, gửi tx, đọc trạng thái |
| Frontend | Flask + Jinja2 | Giao diện 3 chức năng on-chain |
| Lưu trữ phi tập trung | IPFS qua Pinata | Bằng chứng PDF/PNG/JSON |
| Mã hóa | AES-256-GCM + RSA-OAEP | Bảo vệ trường nhạy cảm |
| Phân quyền | AccessControl (on-chain) | ADMIN / PUBLISHER / VERIFIER |

## Luồng dữ liệu

1. **Sinh cảnh báo (off-chain) — ĐÃ XONG.** Mô hình ML (repo `depegguard-ml`, đã đóng băng)
   đã xuất sẵn 14 dòng cảnh báo ra `sample_data/alerts.json`: coin, `predTs` (thời điểm dự báo,
   **không** phải onset của sự kiện), horizon (1/6/24h), hướng, `scoreE9`/`thetaE9`,
   `devSignedBps`, `realizedDevBps`. Không ai phải chạy lại mô hình.
2. **Mã hóa + IPFS.** Mã hoá đúng ba thứ: `audit_report.pdf`, hình SHAP, `shap_top10.json` —
   bằng AES-256-GCM, một khoá ngẫu nhiên cho mỗi cảnh báo; khoá AES bọc bằng RSA-OAEP (SHA-256)
   với public key verifier, để base64 trong `manifest.json` ở trường `wrappedKeys`.
   `manifest.json` **để nguyên không mã hoá** để người ngoài kiểm được hash. Ghim cả gói lên
   IPFS → nhận `evidenceCid`. Chi tiết 4 bước: §0.2 của bản kế hoạch chốt.
3. **Công bố on-chain.** Ví PUBLISHER gọi `publishAlert(coin, predTs, horizonH, dir, scoreE9,
   thetaE9, devSignedBps, evidenceCid)`. Contract kiểm 6 ràng buộc, lưu `Alert`, phát event
   `AlertPublished`. (Trường `probBps` ở bản cũ đã bỏ: ngưỡng ở FPR 1% chỉ 0,15–0,34 bps nên
   làm tròn về 0 — xem §3.1 bản chốt.)
4. **Xác minh.** Sau khi hết horizon, ví VERIFIER gọi `attestOutcome(alertId, realizedDevBps)`;
   hợp đồng tự chấm `ConfirmedDepeg` / `NoDepeg` theo ngưỡng 100 bps. Số `realizedDevBps` lấy
   sẵn từ `alerts.json`. Không ai xác minh được trước khi hết cửa sổ — nhưng vì demo phát lại
   sự kiện 2022/2023 nên điều kiện này luôn thoả ngay, phải ghi rõ là replay (§3.1 bản chốt).
5. **NFT chứng nhận.** Với cảnh báo `ConfirmedDepeg`, MINTER gọi `mintCertificate(to,
   alertId, tokenURI=ipfs://metadata)`; rồi `linkCertificate(alertId, tokenId)` gắn NFT
   vào cảnh báo.
6. **Đọc/hiển thị.** DApp Flask đọc `getAlertsByCoin`, `getAlert`, `totalAlerts` để hiển
   thị danh sách và trạng thái. Bằng chứng nhạy cảm chỉ giải mã được nếu người gọi giữ
   role phù hợp (RBAC).

## Phân quyền (RBAC)

| Role | bytes32 | Quyền |
|---|---|---|
| DEFAULT_ADMIN_ROLE | `0x00…00` | thêm coin, cấp role, linkCertificate |
| PUBLISHER_ROLE | `keccak256("PUBLISHER_ROLE")` | publishAlert |
| VERIFIER_ROLE | `keccak256("VERIFIER_ROLE")` | attestOutcome, giải mã bằng chứng nhạy cảm |

RBAC cho tài nguyên IPFS thực thi ở lớp app: trước khi phục vụ/giải mã, gọi
`registry.hasRole(role, address)`; chỉ role đúng mới nhận được nội dung giải mã (vì khóa
AES bọc bằng RSA chỉ verifier mở được).

## Vì sao tách contract Registry và Certificate

Giữ hai contract độc lập cho dễ test và tái dùng: Registry lo vòng đời cảnh báo,
Certificate là NFT thuần ERC-721. Liên kết lỏng qua `alertId` + `linkCertificate`,
tránh phụ thuộc vòng giữa hai contract.
