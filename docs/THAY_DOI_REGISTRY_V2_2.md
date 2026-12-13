# DepegRegistry v2.1 và v2.2: vá ba lỗ hổng công bố cảnh báo

| Nhánh | Nội dung |
|---|---|
| `t1-v21-nguong-predts` | v2.1: ngưỡng cố định (RB13), `predTs` tròn giờ (RB14) |
| `t1-v22-danh-sach` | v2.2 = v2.1 + danh sách trắng 14 dòng cảnh báo (RB15) |

Ngày 14/12/2026. **Chưa deploy.** Bản đang chạy trên Sepolia (`0xfB30…958e`) vẫn là v2 của nhánh `t1-hardhat`.

## Ba lỗ hổng được vá

| | Trước (v2) | Sau |
|---|---|---|
| **RB13: ngưỡng** (v2.1) | Publisher tự khai `thetaE9`. Khai 0 thì điểm nào cũng "vượt ngưỡng" | Contract giữ sẵn ngưỡng của mô hình đóng băng. Khác ngưỡng thì revert `nguong khong khop mo hinh` |
| **RB14: predTs** (v2.1) | Đổi `predTs` 1 giây là công bố lại được cùng một dự báo | `predTs` phải tròn giờ, nếu không thì revert `predTs phai tron gio` |
| **RB15: danh sách trắng** (v2.2) | Publisher bịa được cảnh báo: chờ giá sập rồi công bố một "dự báo" có `predTs` trước sự kiện, tự khai điểm cao, được chấm đúng và nhận NFT | Contract lưu mã băm của 14 dòng cảnh báo mô hình đã sinh ra. Mọi trường do mô hình sinh (coin, `predTs`, horizon, hướng, điểm, ngưỡng, độ lệch) phải khớp đúng một dòng, nếu không thì revert `canh bao khong thuoc mo hinh` |

Bảng ngưỡng (RB13), lấy từ cột `thetaE9` của `sample_data/alerts.json`:

| Coin | Horizon | Hướng | thetaE9 |
|---|---:|---|---:|
| UST | 24h | Down | 15.256 |
| UST | 6h | Down | 33.521 |
| USDC | 24h | Down | 29.810 |
| USDC | 6h | Down | 16.988 |

Danh sách trắng (RB15) ghi 14 dòng trong constructor, mỗi dòng có chú thích `localId`. `evidenceCid` không nằm trong khoá vì CID sinh ra lúc mã hoá bằng chứng khi công bố.

## Không đổi gì với cả nhóm

- **ABI giống hệt v2** (30 mục Registry, 47 mục Certificate). Không đổi chữ ký hàm, tên hàm, thứ tự tham số, struct hay event. Frontend và backend không phải sửa.
- App luôn lấy đúng dữ liệu từ `alerts.json`, nên cả 14 cảnh báo vẫn công bố, xác minh và cấp NFT như cũ. Trên giao diện không thấy khác: chỗ vá chỉ có tác dụng khi có người gọi thẳng contract với dữ liệu sai.
- Certificate không đổi.

## Hệ quả cần biết

- **Chỉ đúng 14 dòng của mô hình đóng băng công bố được.** Đổi mô hình hay thêm cảnh báo mới thì phải deploy Registry mới. Khi có nhiều cảnh báo hơn thì nên chuyển sang Merkle root (đổi ABI).
- Cả 14 dòng là sự kiện 2022/2023, horizon đã hết từ lâu, nên **trên contract thật không còn dựng được tình huống "xác minh trước khi hết horizon"**. Luật RB6 vẫn nằm trong contract và được test ở phần Solidity. 7 test Python cũ thử luật này được đánh dấu bỏ qua, có ghi lý do.
- `scripts/interact.py`: ca "chưa hết horizon" được thay bằng ca "bịa cảnh báo" (RB15).
- Danh sách trắng chỉ giải quyết **dữ liệu phát lại**. Khi chạy thời gian thực cần cách khác: máy chủ mô hình ký vào từng dự báo, và chỉ cho công bố trước khi hết horizon.
- Test dùng `DepegRegistryTestCells` (contract con chỉ có trong test): thêm vài ô ngưỡng giả và bỏ qua RB15 để thử các luật khác với cảnh báo tự dựng. RB13, RB14, RB15 được kiểm trên **contract thật** ở `RegistryThreshold.t.sol` và `RegistryWhitelist.t.sol`.

## Kết quả kiểm v2.2 (chạy 14/12/2026)

| Kiểm tra | Kết quả |
|---|---|
| Test contract (Hardhat) | **212 đạt**: 157 Solidity + 55 TypeScript (v2: 187) |
| Độ phủ | DepegRegistry 100%, DepegEventCertificate 100% |
| Backend `backend/` (pytest) | 187 đạt |
| Test pipeline cũ `tests/` (pytest) | 273 đạt, 15 bỏ qua (8 như trước, 7 ca RB6 nói ở trên) |
| Slither 0.11.6 | Code nhóm: 0 High, 0 Medium, 1 Low (`timestamp`, như v2) |

Chưa đo lại gas: bytecode Registry tăng từ 8.270 byte (v2) lên 10.846 byte, và constructor ghi thêm 4 ngưỡng và 14 dòng, nên gas deploy sẽ cao hơn v2.

## Chứng minh bằng test

```
git switch t1-v22-danh-sach
npx hardhat test solidity
git switch t1-hardhat
npm run artifacts:build
```

Test đáng chỉ cho người xem: `test_RB15_bia_canh_bao_sau_khi_biet_ket_qua_bi_chan`, `test_RB13_khai_nguong_0_khong_lach_duoc`, `test_RB14_doi_1_giay_khong_cong_bo_lai_duoc`.

## Muốn đưa lên Sepolia

Cần Minh duyệt. Phải deploy lại cả hai contract (Certificate trỏ tới Registry), cấp lại role, đặt provenance, verify trên Etherscan, đổi địa chỉ và file database trong `.env` backend, rồi làm lại bằng chứng E2E, bảng gas và link trong slide. Contract v2 cũ và mọi giao dịch của nó vẫn còn nguyên trên chuỗi.
