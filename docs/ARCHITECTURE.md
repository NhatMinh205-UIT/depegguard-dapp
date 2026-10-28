# Kiến trúc DepegGuard DApp

> **ĐỀ XUẤT — chưa chốt.** Nội dung dưới đây là hướng gợi ý để team thảo luận, chưa phải quyết định.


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

1. **Sinh cảnh báo (off-chain).** Mô hình ML (repo `data_v2`) xuất: coin, thời điểm,
   horizon (1/6/24h), hướng (down/up), xác suất. Đóng gói bằng chứng: report PDF,
   biểu đồ PNG, feature JSON.
2. **Mã hóa + IPFS.** Trường nhạy cảm (ghi chú nội bộ, danh tính analyst) mã hóa bằng
   AES-256-GCM; khóa AES bọc bằng RSA-OAEP với public key verifier. Toàn bộ metadata
   (gồm CID của PDF/PNG) pin lên IPFS → nhận `evidenceCid`.
3. **Công bố on-chain.** Ví PUBLISHER gọi `publishAlert(coin, time, horizon, dir, probBps,
   evidenceCid)`. Contract kiểm ràng buộc, lưu `Alert`, phát event `AlertPublished`.
4. **Xác minh.** Sau khi hết horizon, ví VERIFIER gọi `attestOutcome(id, outcome)`
   (ConfirmedDepeg / NoDepeg). Không ai xác minh được trước khi hết cửa sổ.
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
