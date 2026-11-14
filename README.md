# DepegGuard DApp

Phần **Web3 / Blockchain** của Bài tập 10 (dự báo depeg stablecoin), tách riêng khỏi repo
AI/ML (`depegguard-ml`). Rubric chấm điểm của thầy gồm 5 mục × 10 điểm, trong đó phần
này đáp ứng các mục 1–4 (smart contract, Web3.py/Frontend, IPFS + RBAC, ERC-20/NFT).

## Mới pull repo về thì làm gì

Đọc `docs/KE_HOACH_CHOT_2026-11-14.md`, **mục §0**. Khoảng 5 phút. Nó nói hệ thống chạy thế nào,
bạn có phải chờ ai không (gần như không), và hôm nay gõ cái gì. Rồi sang §3.1 lấy chữ ký hàm
phần việc của bạn.

> **Nguồn sự thật của repo là `docs/KE_HOACH_CHOT_2026-11-14.md`.** Các tệp `docs/ARCHITECTURE.md`,
> `docs/RUBRIC_MAPPING.md`, `docs/TEAM_DISCUSSION.md`, `docs/PHAN_CONG_4_NGUOI_2026-11-14.md`
> viết trước khi chốt; chỗ nào khác thì tin bản kế hoạch chốt.

> **Trạng thái:** hướng đã chốt (Alert Registry hai pha). Code còn là khung — logic chưa cài đặt,
> trừ dữ liệu mẫu đã có thật ở `sample_data/`.

## Cấu trúc

```
contracts/    Smart contract Solidity (khung)
app/          Web3.py + Flask: web3_client, ipfs, rbac, crypto, routes, templates (khung)
scripts/      compile / deploy / gen_keys / seed_demo / interact (khung)
tests/        Test (khung, đang skip)
docs/         ARCHITECTURE, RUBRIC_MAPPING, SETUP, DEMO_SCRIPT, TEAM_DISCUSSION
sample_data/  Dữ liệu mẫu THẬT, đã có: alerts.json (14 cảnh báo) + shap/ (5 ảnh)
```

## Dữ liệu từ bên AI/ML — đã có sẵn, không phải chờ ai

`sample_data/alerts.json` là 14 dòng cảnh báo thật mà mô hình đã sinh (Terra 10, SVB 4, USDe 0),
kèm `predTs`, `scoreE9`, `thetaE9`, `devSignedBps`, `realizedDevBps` và hai hash provenance của
repo ML đã đóng băng. `sample_data/shap/` là 5 ảnh giải thích kèm theo.

Cầu nối giữa hai repo chỉ là tệp JSON + ảnh này, **một chiều**. Không gọi API, không `import`
mã của repo ML, và không sửa gì trong repo ML (nó đã đóng băng ở tag `freeze-ai-ml-2026-11-24`).

## Stack đề xuất

Solidity 0.8.24 + OpenZeppelin · Web3.py · Flask · IPFS (Pinata) · AES-256-GCM + RSA.

## Bảo mật

KHÔNG commit `.env`, `keys/`, private key. Chỉ dùng ví **testnet**. `.gitignore` đã loại các file bí mật.
