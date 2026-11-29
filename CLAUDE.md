# DepegGuard DApp — ngữ cảnh cho Claude

Repo này là phần **Web3** của Bài tập 10 (môn Công nghệ Blockchain, UIT): một sổ cảnh báo depeg stablecoin ghi lên chuỗi, theo hướng **Alert Registry hai pha** (`publishAlert` rồi `attestOutcome`). Nhóm 4 người. Phần AI/ML nằm ở repo khác (`depegguard-ml`), **đã đóng băng**, không liên quan tới việc của bạn ở đây.

## Đọc gì trước

1. `docs/KE_HOACH_CHOT_2026-11-14.md` là **bản kế hoạch tổng thể hiện hành** (viết lại 29/11, nguồn quyết định thiết kế duy nhất). Đọc **§0** (hiện trạng), **§B** (kiến trúc đích), **§C.4** (artifact chuẩn, tiêu chí ngừng pipeline cũ), **§G** (ràng buộc), **§I.8–I.9** (dữ liệu, API), **§K** (quyết định đang chờ T1 duyệt) và **§L** (lộ trình 21 ngày, phân công). Các tệp `docs/` khác là tài liệu hỗ trợ hoặc lịch sử; chỗ nào khác thì tin tệp này.
2. Nếu người dùng là T1: `docs/KE_HOACH_T1_MINH_2026-11-24.md` là danh sách việc cũ (Bước 1–11), đã được §L của bản kế hoạch thay thế.
3. **Hỏi người dùng họ là T1, T2, T3 hay T4** nếu họ chưa nói, rồi chỉ làm phần của người đó. Việc hiện tại của từng người: **`docs/PHAN_VIEC_NHOM.md`** (đọc trước); phân công đầy đủ ở §L.1 của bản kế hoạch. T1 Minh (Registry **và Certificate** từ 29/11, deploy, artifact), T2 Bảo (PDF bằng chứng, nội dung metadata NFT, báo cáo mục 4), T3 Kiên (frontend, đăng nhập SIWE), T4 Đức (IPFS, vault, RBAC, FastAPI khung, gom báo cáo).

Không cần đọc hết `docs/`. Không đọc repo `depegguard-ml`.

## Dữ liệu từ bên ML

Chỉ dùng `sample_data/alerts.json` (14 cảnh báo thật) và `sample_data/shap/` (5 ảnh). Mọi quy ước nằm trong khối `conventions` của chính tệp đó. Hai điều dễ nhầm:

- `predTs` là `prediction_time` của từng dòng cảnh báo, **không phải onset** của sự kiện.
- `scoreE9`, `thetaE9` là điểm và ngưỡng nhân 1e9, kiểu số nguyên. Không có `probBps` (đã bỏ vì làm tròn về 0).

## Quy tắc cứng

- **Không đổi chữ ký hàm, tên hàm, thứ tự tham số, tên trường struct, event** trong `contracts/`, trừ các thay đổi đã ghi ở §H của bản kế hoạch **và** đã được T1 duyệt (§K). T2, T3, T4 đang dùng ABI. Nếu thấy cần đổi ngoài phạm vi đó, **dừng lại và báo người dùng**, đừng tự sửa.
- Không commit `.env`, `keys/`, `build/`, khoá riêng, JWT Pinata. Không in khoá riêng ra màn hình hay log. Không hardcode khoá trong code. Chỉ dùng ví testnet.
- `deployments/abi/*.json` **được** commit (cả nhóm cần). `deployments/sepolia.json` thì không.
- Mọi bí mật nằm ngoài storage hợp đồng (storage on-chain là công khai). RBAC thực thi ở tầng Python bằng `hasRole`.
- Không thêm ERC-20 hay tính năng ngoài kế hoạch. Không viết thay phần của người khác.

## Stack

**Hiện tại (code đang có):** Solidity 0.8.24 + OpenZeppelin 5.0.2, Web3.py (ghim trong `requirements.txt`), Flask + Jinja2, IPFS qua Pinata, AES-256-GCM + RSA-OAEP, test bằng `pytest` trên `eth-tester`.

**Đích (§C của bản kế hoạch, chờ T1 duyệt):** React + TypeScript + Vite + wagmi/viem, FastAPI + Pydantic + Web3.py, Hardhat 3 + Ignition + hardhat-verify, SQLite + SQLAlchemy + Alembic, SIWE, người dùng ký bằng MetaMask (server không giữ khoá ví). Pipeline cũ giữ nguyên cho tới khi đạt tiêu chí tương đương §C.4; không xoá `compile.py`, `deploy.py`, `interact.py`, Flask hay test cũ trước đó.

## Cách làm việc

- Làm **từng bước**, chạy lệnh kiểm của bước đó, và báo **kết quả thật** (kể cả khi lỗi). Không nói "đã chạy được" nếu chưa chạy.
- Sửa xong contract thì chạy `python scripts/compile.py` và xem `git diff deployments/abi/`: nếu ABI đổi mà người dùng không định đổi chữ ký thì có lỗi.
- Git: mỗi người một nhánh (`t1-contract`, `t2-nft-sampledata`, `t3-web3-dapp`, `t4-ipfs-rbac`), không commit thẳng vào `main`, `git pull --rebase origin main` trước khi làm. Commit message tiếng Việt không dấu, ngắn, nói việc gì.
- Trả lời bằng tiếng Việt, ngắn, nói thẳng. Không cần giải thích dài những gì người dùng đã biết.
