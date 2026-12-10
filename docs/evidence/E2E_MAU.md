# Hồ sơ kiểm thử E2E Sepolia — MẪU

> Chép tệp này thành `docs/evidence/E2E_<YYYY-MM-DD>.md` ngay đầu buổi, điền trong lúc chạy. Ảnh để ở
> `docs/evidence/img/<YYYY-MM-DD>/` và đặt tên theo mã ca (`E2E-2_etherscan.png`, `E2E-6_pdf.png`…).
> Danh sách ca theo §J.4 bản kế hoạch (`docs/KE_HOACH_CHOT_2026-11-14.md`) và mục 4.5 `docs/PHAN_VIEC_NHOM.md`.
> **Không** dán khoá riêng, JWT, mật khẩu, URL RPC có khoá vào hồ sơ. Địa chỉ ví, tx hash, CID là công khai, dán được.

**Ngày chạy:** … · **Người ghi:** Minh · **Có mặt:** Minh (ADMIN), Kiên (PUBLISHER), Đức (VERIFIER), Bảo (MINTER), ví thử: `0xb78b…1f4b`

## 1. Phiên bản đã kiểm (điền sẵn phần cố định, kiểm lại trước buổi)

| Mục | Giá trị |
|---|---|
| Commit chạy demo | `…` (`git rev-parse HEAD` trên máy demo, nhánh `t1-hardhat`) |
| Trình biên dịch | solc 0.8.24, optimizer bật 200 runs, EVM `shanghai`, không viaIR, build profile `production` |
| buildInfoId (Ignition) | `solc-0_8_24-1aed64fb0b459875ae9fa1a54d66b2412b06b57c`, `solc-0_8_24-93484b8e38d0b194e149ebafcfe9f4cd12e576f0` (`ignition/deployments/chain-11155111/build-info/`) |
| sha256 ABI đóng băng | Registry `5f7db0e5201c99d23c65c5bba7ccb3999d46c7ec30fbb397beb3967803b381c8` · Certificate `0308636153a85d5be7935773c20859c0e8d435a64eb53702a553542a91c5b6b2` (`sha256sum deployments/abi/*.json`) |
| chainId | 11155111 (Sepolia) |
| Registry v2 | [`0xfB30FE7F373a7849d30F6ff720035a294E37958e`](https://sepolia.etherscan.io/address/0xfB30FE7F373a7849d30F6ff720035a294E37958e#code), deploy block 12282795, đã verify |
| Certificate v2 | [`0xEf28AC0c668C1E91C67736ED49EA725B15eAd541`](https://sepolia.etherscan.io/address/0xEf28AC0c668C1E91C67736ED49EA725B15eAd541#code), deploy block 12282805, đã verify |
| Ví role (K3) | ADMIN Minh `0xD0273a22fbED5ef1719b1755c710e2b132f24e88` · PUBLISHER Kiên `0x89dF29F7b590Ae44756a0d46499425aea7a9Ee3C` · VERIFIER Đức `0x7cA2A292f8d139Aa971F98212d5eE462E17a8FC6` · MINTER Bảo `0x4a7b6A0e9Ab2f2850336Ed61e4725179e7b82810` |
| Ví thử (không role) | `0xb78b513aA68f594c802F4dbd531c998878191f4b` (MetaMask profile Chrome riêng của Minh; kiểm 10/12: không giữ role nào ở cả hai contract) |
| Gateway IPFS | `https://<gateway riêng>.mypinata.cloud/ipfs/` (tên miền gateway công khai, dán được) |

## 2. Trước buổi (máy demo của Minh)

- [ ] `git pull` nhánh `t1-hardhat`, ghi commit ở mục 1
- [ ] `python backend/scripts/check_evidence.py --network sepolia` đạt hết (dán dòng tổng kết): `…`
- [ ] `npx hardhat run scripts-hh/e2e9-reverts.ts --network sepolia` (mô phỏng, chỉ đọc) đạt hết ca không chờ: `…`
- [ ] Backend demo chạy với `DG_CHAIN_ID=11155111` + `DG_RPC_URL` Sepolia, frontend build `VITE_CHAIN_ID=11155111` (xem `frontend/README.md`)
- [ ] Ví thử có ít Sepolia ETH (cho E2E-11)

## 3. Kết quả từng ca

Ghi **thực tế**, kể cả khi lệch mong đợi. Tx: dán link `https://sepolia.etherscan.io/tx/<hash>`.

| Mã | Ca | Ai ký | Tx hash | status | gasUsed | Event / kết quả đọc lại | Mong đợi | Thực tế | Ảnh |
|---|---|---|---|---|---|---|---|---|---|
| E2E-1 | 4 ví role + ví thử đăng nhập SIWE | cả 4 + ví thử | — | — | — | `/api/auth/me` từng ví: … | Mỗi ví thấy đúng role | … | … |
| E2E-2 | Công bố 1 cảnh báo ConfirmedDepeg **có ảnh SHAP** (localId …) | Kiên | … | … | … | `AlertPublished` alertId … | `AlertPublished`, manifest tải được | … | … |
| E2E-3 | Xác minh cảnh báo đó | Đức | … | … | … | `OutcomeAttested` outcome … | ConfirmedDepeg | … | … |
| E2E-4 | Cấp NFT, trang xác thực | Bảo | … | … | … | `CertificateIssued` tokenId … | `verifyCertificate` khớp | … | … |
| E2E-5 | Chủ NFT chuyển cho ví khác (ví nhận …) | Kiên | … | … | … | `Transfer` | Chủ mới đúng ví nhận | … | … |
| E2E-6 | VERIFIER mở PDF, PNG | Đức | — | — | — | HTTP …, sha256 … | Tải được, băm khớp | … | … |
| E2E-7 | Ví thử mở bằng chứng | ví thử | — | — | — | HTTP …, dòng `audit_log` … | 403, có `audit_log` | … | … |
| E2E-8 | Ca NoDepeg (localId 7): công bố, xác minh | Kiên, Đức | … / … | … | … | outcome … | NoDepeg, không có nút cấp NFT | … | … |
| E2E-9 | Cố ý vi phạm ràng buộc | Minh (script) | xem mục 4 | 0 | | | Mỗi mã một tx revert đúng lý do | … | … |
| E2E-10 | Cấp rồi thu hồi VERIFIER của ví thử, ví thử mở lại bằng chứng | Minh | … / … | … | … | HTTP … | 403 ngay sau thu hồi | … | … |
| E2E-11 | Ví thử tự xác minh cảnh báo do chính nó công bố | Minh, ví thử | … | … | … | revert … | Bị chặn RB9 (`khong tu xac minh`) | … | … |

### CID (EV1, EV6)

| Mục | CID | Tải được qua gateway? |
|---|---|---|
| Manifest gói bằng chứng (E2E-2) | … | … |
| `audit_report.pdf.enc` | … | … |
| Ảnh SHAP `.png.enc` | … | … |
| Metadata NFT (`tokenURI`, E2E-4) | `ipfs://…` | … |
| Manifest ca NoDepeg (E2E-8) | … | … |

## 4. E2E-9: giao dịch revert cố ý

1. **Sau E2E-8**, chạy lại mô phỏng: lúc này đủ trạng thái, mọi ca (kể cả RB5, RB7, NC2, NC3, NC8) phải đạt. Dán dòng tổng kết: `…`
2. Minh duyệt rồi gửi thật các ca ví ADMIN ký được (PowerShell, ví ADMIN trong hardhat-keystore):
   `$env:E2E9_SEND="yes"; npx hardhat run scripts-hh/e2e9-reverts.ts --network sepolia`
3. Dán bảng script in ra vào đây:

| Ca | Mô tả | Ví ký | Tx | status | gasUsed | Mong đợi | Kết quả |
|---|---|---|---|---|---|---|---|
| … | | | | | | | |

Các ca còn lại (RB2–RB5, RB7, RB8, RB10, NC2, NC3, NC7, NC8, PROV1) cần ví PUBLISHER, VERIFIER hoặc MINTER ký: bằng chứng là kết quả **mô phỏng trên Sepolia** ở bước 1 (contract thật trả đúng lý do), cộng test Hardhat (`npm run test:sol`). Backend cũng chặn trước các ca này (preflight trả 400/409, không dựng giao dịch). RB6 (`chua het horizon`) không dựng được bằng dữ liệu thật vì mọi `predTs` đều đã qua; RB9 là E2E-11.

## 5. Sau buổi

- [ ] Ảnh đủ cho báo cáo: mục 1.5.3 (Minh), mục 3 (Đức: E2E-2, 6, 7, 10), mục 4.5–4.6 (Bảo: E2E-4, 5 và tx revert NC1 ở mục 4)
- [ ] Lỗi gặp trong buổi và cách xử lý: …
- [ ] Commit hồ sơ + ảnh vào `t1-hardhat` (không kèm `.env`, `secrets/`)
- [ ] Hẹn 2 lượt tập demo (rubric 2: tối đa 1 lỗi giao dịch khi demo)
