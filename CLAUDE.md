# DepegGuard DApp — ngữ cảnh cho Claude

Repo này là phần **Web3** của Bài tập 10 (môn Công nghệ Blockchain, UIT): một sổ cảnh báo depeg stablecoin ghi lên chuỗi, theo hướng **Alert Registry hai pha** (`publishAlert` rồi `attestOutcome`). Nhóm 4 người. Phần AI/ML nằm ở repo khác (`depegguard-ml`), **đã đóng băng**, không liên quan tới việc của bạn ở đây.

## Đọc gì trước

1. `docs/KE_HOACH_CHOT_2026-11-14.md` là **nguồn sự thật**. Đọc **§0** (luồng hệ thống, ai chờ ai, việc từng người) và **§3.1** (chữ ký hàm, struct, 6 ràng buộc). Các tệp `docs/` khác viết trước khi chốt; chỗ nào khác thì tin tệp này.
2. Nếu người dùng là T1: đọc thêm `docs/KE_HOACH_T1_MINH_2026-11-24.md` (danh sách việc theo bước, làm lần lượt).
3. **Hỏi người dùng họ là T1, T2, T3 hay T4** nếu họ chưa nói, rồi chỉ làm phần của người đó (§0.4 và §4 của bản chốt). T1 Minh (hợp đồng Registry), T2 Bảo (NFT, dữ liệu mẫu), T3 Kiên (Web3.py, mã hoá, giao diện), T4 Đức (IPFS, RBAC, báo cáo).

Không cần đọc hết `docs/`. Không đọc repo `depegguard-ml`.

## Dữ liệu từ bên ML

Chỉ dùng `sample_data/alerts.json` (14 cảnh báo thật) và `sample_data/shap/` (5 ảnh). Mọi quy ước nằm trong khối `conventions` của chính tệp đó. Hai điều dễ nhầm:

- `predTs` là `prediction_time` của từng dòng cảnh báo, **không phải onset** của sự kiện.
- `scoreE9`, `thetaE9` là điểm và ngưỡng nhân 1e9, kiểu số nguyên. Không có `probBps` (đã bỏ vì làm tròn về 0).

## Quy tắc cứng

- **Không đổi chữ ký hàm, tên hàm, thứ tự tham số, tên trường struct, event** trong `contracts/`. Chúng đã đóng băng vì T2, T3, T4 đang dùng ABI. Nếu thấy cần đổi, **dừng lại và báo người dùng**, đừng tự sửa.
- Không commit `.env`, `keys/`, `build/`, khoá riêng, JWT Pinata. Không in khoá riêng ra màn hình hay log. Không hardcode khoá trong code. Chỉ dùng ví testnet.
- `deployments/abi/*.json` **được** commit (cả nhóm cần). `deployments/sepolia.json` thì không.
- Mọi bí mật nằm ngoài storage hợp đồng (storage on-chain là công khai). RBAC thực thi ở tầng Python bằng `hasRole`.
- Không thêm ERC-20 hay tính năng ngoài kế hoạch. Không viết thay phần của người khác.

## Stack

Solidity 0.8.24 + OpenZeppelin 5.0.2, Web3.py (đã ghim trong `requirements.txt`), Flask + Jinja2, IPFS qua Pinata, AES-256-GCM + RSA-OAEP, test bằng `pytest` trên `eth-tester` (không cần testnet). Sepolia chỉ để chụp ảnh bằng chứng cho báo cáo.

## Cách làm việc

- Làm **từng bước**, chạy lệnh kiểm của bước đó, và báo **kết quả thật** (kể cả khi lỗi). Không nói "đã chạy được" nếu chưa chạy.
- Sửa xong contract thì chạy `python scripts/compile.py` và xem `git diff deployments/abi/`: nếu ABI đổi mà người dùng không định đổi chữ ký thì có lỗi.
- Git: mỗi người một nhánh (`t1-contract`, `t2-nft-sampledata`, `t3-web3-dapp`, `t4-ipfs-rbac`), không commit thẳng vào `main`, `git pull --rebase origin main` trước khi làm. Commit message tiếng Việt không dấu, ngắn, nói việc gì.
- Trả lời bằng tiếng Việt, ngắn, nói thẳng. Không cần giải thích dài những gì người dùng đã biết.
