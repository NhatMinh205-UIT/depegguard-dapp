# Đo lường hợp đồng: chi phí gas, độ phủ test, quét Slither

Đo ngày 12/12/2026 (giờ Việt Nam) trên mã nguồn nhánh `t1-hardhat`, chưa có buổi quay demo Sepolia. Số liệu dùng cho báo cáo mục 1 (hợp đồng) và mục 5 (kiểm thử, đánh giá). Sau buổi quay, chạy lại `gas/gas_sepolia.py` để điền các ô "đo sau buổi quay".

| Thư mục | Nội dung |
|---|---|
| `gas/` | `gas-hardhat-nodejs.json` (gas từng hàm khi chạy 55 test TypeScript), `gas_sepolia.py` và `gas-sepolia.json` (gas thật của mọi giao dịch đã gửi tới hai hợp đồng trên Sepolia), log lần chạy |
| `do-phu-test/` | Báo cáo độ phủ HTML (`html/index.html`), `lcov.info`, log lần chạy |
| `slither/` | `slither.txt` (kết quả đầy đủ), `slither.json` |

## 1. Chi phí gas

Hai hợp đồng biên dịch bằng solc 0.8.24, optimizer 200 lượt, EVM shanghai (giống bản đã deploy và verify).

- **Hardhat:** trung vị gas mỗi hàm khi chạy test TypeScript (`npx hardhat test nodejs --gas-stats-json ...`). Đã gồm 21.000 gas cơ bản của giao dịch, so được trực tiếp với `gasUsed` trên Etherscan.
- **Sepolia:** `gasUsed` trong biên nhận của các giao dịch thật (6 giao dịch deploy và cấu hình lúc deploy). Riêng `publishAlert` là ước lượng bằng `eth_estimateGas` từ đúng ví PUBLISHER, không gửi giao dịch.
- **Quy ra USD:** giá ETH 1.439,83 USD (CoinGecko, 12/12/2026 00:36 giờ VN). Hai mức giá gas: 0,153 gwei là giá gas mainnet đọc lúc đo, 20 gwei là lúc mạng đông. Cột USD tính theo gas Hardhat, lý do ở mục 1.2.

| Hợp đồng | Thao tác | Gas (Hardhat) | Gas trên Sepolia | USD @ 0,153 gwei | USD @ 20 gwei |
|---|---|---:|---|---:|---:|
| DepegRegistry | deploy | 1.846.026 | 12.391.470 (thật) | 0,4067 | 53,16 |
| DepegEventCertificate | deploy | 1.938.024 | 13.262.644 (thật) | 0,4269 | 55,81 |
| DepegRegistry | setProvenance (một lần) | 70.754 | 240.694 (thật) | 0,0156 | 2,04 |
| DepegRegistry | grantRole | 124.212 | 470.192 – 470.226 (thật) | 0,0274 | 3,58 |
| DepegRegistry | revokeRole | 40.132 | đo sau buổi quay | 0,0088 | 1,16 |
| DepegEventCertificate | grantRole | 118.433 | 464.413 (thật) | 0,0261 | 3,41 |
| DepegRegistry | publishAlert | 180.202 | 1.045.118 (ước lượng) | 0,0397 | 5,19 |
| DepegRegistry | attestOutcome | 34.970 | đo sau buổi quay | 0,0077 | 1,01 |
| DepegEventCertificate | mintCertificate | 173.485 | đo sau buổi quay | 0,0382 | 5,00 |
| DepegEventCertificate | safeTransferFrom | 62.658 | đo sau buổi quay | 0,0138 | 1,80 |

Trọn vòng đời một cảnh báo báo đúng (công bố, xác minh, cấp NFT) tốn 388.657 gas, khoảng 0,086 USD ở giá gas lúc đo và 11,19 USD lúc mạng đông. Đọc dữ liệu (`getAlert`, `verifyCertificate`, `hasRole`...) là lệnh gọi chỉ đọc, không tốn phí.

`publishAlert` dao động 180.166 – 197.314 gas và `mintCertificate` 173.485 – 207.685 gas. Trong EVM, ghi vào một ô lưu trữ còn trống tốn hơn ghi đè ô đã có giá trị, nên các lần ghi đầu tiên (ví dụ cảnh báo đầu tiên của một coin) tốn hơn. Bảng dùng trung vị.

### 1.1 Phí thật đã trả trên Sepolia

6 giao dịch deploy và cấu hình tốn tổng cộng 0,0000077 SepoliaETH, vì giá gas trên Sepolia lúc đó rất thấp (0,0002 – 0,0006 gwei). SepoliaETH không có giá trị thật.

### 1.2 Vì sao gas trên Sepolia cao hơn Hardhat 4 – 7 lần

Đã kiểm chứng: cùng một bytecode deploy `DepegRegistry`, `eth_estimateGas` trên mainnet cho 1.861.844 gas (khớp Hardhat), còn trên Sepolia cho 12.490.982 gas. Hợp đồng không đổi, nên chênh lệch đến từ luật tính gas của mạng: Sepolia đã chạy bản nâng cấp tăng giá các thao tác tạo trạng thái mới (lưu ô nhớ mới, tạo hợp đồng). Nhóm VeriCred cùng lớp cũng ghi nhận hiện tượng này. Vì mainnet chưa áp dụng, cột USD dùng gas Hardhat.

Cách làm lại phần Sepolia: `.venv/Scripts/python do-luong/gas/gas_sepolia.py` (chỉ đọc chuỗi qua RPC công khai, không cần khoá).

## 2. Độ phủ test hợp đồng

Lệnh: `npx hardhat test --coverage` (chạy cả 132 test Solidity và 55 test TypeScript).

| Hợp đồng | Dòng | Câu lệnh |
|---|---:|---:|
| DepegRegistry.sol | 100% | 100% |
| DepegEventCertificate.sol | 100% | 100% |

Hardhat 3 chỉ báo độ phủ dòng và câu lệnh, không báo nhánh. Mỗi mã luật RB1 – RB12 và NC1 – NC8 đều xuất hiện trong ít nhất một tệp test của `test/`.

Khi bật coverage có 1 test báo lỗi: "artifact đang build trùng mốc đóng băng". Đây là lỗi mong đợi: coverage chèn mã đo vào bytecode, nên bytecode không còn khớp bản đã export. Chạy lại không bật coverage (`npm run test:ts`) thì 55/55 đạt, artifact không bị ghi đè.

## 3. Quét bảo mật tĩnh bằng Slither

Slither 0.11.6, solc 0.8.24, 102 detector, phân tích 32 contract (2 của nhóm + thư viện OpenZeppelin 5.0.2). Lệnh nằm cuối mục này.

| Mức | Trong code của nhóm | Trong thư viện OpenZeppelin |
|---|---:|---:|
| High | 0 | 1 |
| Medium | 0 | 12 |
| Low | 1 | 0 |
| Informational | 2 | 22 |

Trong code của nhóm (mỗi phát hiện Slither in hai lần vì phân tích từng tệp):

| Phát hiện | Vị trí | Đánh giá |
|---|---|---|
| Low, `timestamp`: so sánh với `block.timestamp` | `DepegRegistry.attestOutcome`, luật RB6 "chỉ xác minh sau khi hết horizon" | Chấp nhận, đúng thiết kế. Người tạo block chỉ lệch được thời gian vài giây, còn horizon tính bằng giờ (6h, 24h) |
| Informational, `pragma`: hai mốc phiên bản `^0.8.24` và `^0.8.20` | Code nhóm và OpenZeppelin | Không ảnh hưởng: tất cả biên dịch bằng đúng solc 0.8.24 |
| Informational, `missing-inheritance`: `DepegRegistry` nên kế thừa `IDepegRegistry` | Interface Certificate dùng để gọi Registry | Chỉ là khuyến nghị cách viết. Không sửa vì ABI đã đóng băng và đã deploy |

Trong thư viện (không sửa thư viện): 1 High `incorrect-exp` và 8 Medium `divide-before-multiply` đều ở `Math.mulDiv` (OpenZeppelin cố ý dùng `^` là phép XOR và cố ý chia trước, đã được kiểm toán). 4 Medium `unused-return` ở `AccessControlEnumerable` (cố ý bỏ qua giá trị trả về của `EnumerableSet.add/remove`). Đây là các dương tính giả đã biết của Slither với OpenZeppelin.

Lệnh chạy lại (Slither cài trong venv riêng, không cài vào `.venv` của dự án):

```
pip install slither-analyzer solc-select
solc-select install 0.8.24 && solc-select use 0.8.24
slither contracts/ --solc-remaps "@openzeppelin/=node_modules/@openzeppelin/" \
  --solc-args "--optimize --optimize-runs 200 --evm-version shanghai" --json do-luong/slither/slither.json
```
