# DepegRegistry v2.1: ngưỡng cố định và predTs tròn giờ

Nhánh `t1-v21-nguong-predts`, ngày 14/12/2026. **Chưa deploy.** Bản đang chạy trên Sepolia (`0xfB30…958e`) vẫn là v2 của nhánh `t1-hardhat`.

## Hai lỗ hổng được vá

| | Trước (v2) | Sau (v2.1) |
|---|---|---|
| **RB13: ngưỡng** | Publisher tự khai `thetaE9`. Khai 0 thì điểm nào cũng "vượt ngưỡng" | Contract giữ sẵn ngưỡng của mô hình đóng băng. `thetaE9` gửi lên phải khớp đúng, nếu không thì revert `nguong khong khop mo hinh` |
| **RB14: predTs** | Chống trùng theo `(coin, predTs, horizon, dir)`. Đổi `predTs` 1 giây là công bố lại được cùng một dự báo | `predTs` phải tròn giờ (mô hình dự báo theo giờ), nếu không thì revert `predTs phai tron gio`. Đổi giờ thì là một dự báo khác |

Bảng ngưỡng ghi cứng trong constructor, lấy từ cột `thetaE9` của `sample_data/alerts.json`:

| Coin | Horizon | Hướng | thetaE9 |
|---|---:|---|---:|
| UST | 24h | Down | 15.256 |
| UST | 6h | Down | 33.521 |
| USDC | 24h | Down | 29.810 |
| USDC | 6h | Down | 16.988 |

## Không đổi gì với cả nhóm

- **ABI giống hệt v2** (30 mục Registry, 47 mục Certificate). Không đổi chữ ký hàm, tên hàm, thứ tự tham số, struct hay event. Frontend và backend không phải sửa.
- 14 dòng `alerts.json` đều tròn giờ và đúng ngưỡng, nên demo vẫn chạy y như cũ.
- Certificate không đổi.

## Hệ quả cần biết

- Ô nào mô hình không có ngưỡng thì **không công bố được**: DAI, USDT, USDe; horizon 1 giờ; hướng Up. Đây là cố ý: contract chỉ nhận cảnh báo từ đúng mô hình đã đóng băng.
- Đổi mô hình thì phải deploy Registry mới, giống provenance.
- Nhánh chấm hướng Up trong `attestOutcome` vẫn được test qua `DepegRegistryTestCells` (contract con chỉ có trong test, thêm vài ô ngưỡng giả). Logic kiểm tra là của contract thật.

## Kết quả kiểm (chạy 14/12/2026)

| Kiểm tra | Kết quả |
|---|---|
| Test contract (Hardhat) | **200 đạt**: 145 Solidity + 55 TypeScript (v2: 187). Thêm 13 test cho RB13, RB14 và thứ tự kiểm |
| Độ phủ | DepegRegistry 100%, DepegEventCertificate 100% |
| Backend `backend/` (pytest) | 187 đạt |
| Test pipeline cũ `tests/` (pytest) | 278 đạt, 8 bỏ qua (như trước) |
| Slither 0.11.6 | Code nhóm: 0 High, 0 Medium, 1 Low (`timestamp`, như v2) |

## Muốn đưa lên Sepolia

Cần Minh duyệt. Phải deploy lại cả hai contract (Certificate trỏ tới Registry), cấp lại role, đặt provenance, verify trên Etherscan, đổi địa chỉ trong `.env` backend, rồi làm lại bằng chứng E2E, bảng gas và link trong slide. Contract v2 cũ và mọi giao dịch của nó vẫn còn nguyên trên chuỗi.
