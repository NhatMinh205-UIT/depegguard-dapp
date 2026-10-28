# DepegGuard DApp — khung repo (chưa cài đặt)

Phần **Web3 / Blockchain** của Bài tập 10 (dự báo depeg stablecoin), tách riêng khỏi repo
dữ liệu/ML (`data_v2`). Rubric chấm điểm của thầy gồm 5 mục × 10 điểm, trong đó phần
này đáp ứng các mục 1–4 (smart contract, Web3.py/Frontend, IPFS + RBAC, ERC-20/NFT).

> **Trạng thái: chỉ có khung thư mục + ghi chú.** Chưa có logic nào được cài đặt. Hướng
> làm (Alert Registry) là một **đề xuất**, chờ team thảo luận — xem `docs/TEAM_DISCUSSION.md`.

## Cấu trúc

```
contracts/    Smart contract Solidity (khung)
app/          Web3.py + Flask: web3_client, ipfs, rbac, crypto, routes, templates (khung)
scripts/      compile / deploy / gen_keys / seed_demo / interact (khung)
tests/        Test (khung, đang skip)
docs/         ARCHITECTURE, RUBRIC_MAPPING, SETUP, DEMO_SCRIPT, TEAM_DISCUSSION
sample_data/  Dữ liệu mẫu cho demo (trống)
```

## Stack đề xuất

Solidity 0.8.24 + OpenZeppelin · Web3.py · Flask · IPFS (Pinata) · AES-256-GCM + RSA.

## Bảo mật

KHÔNG commit `.env`, `keys/`, private key. Chỉ dùng ví **testnet**. `.gitignore` đã loại các file bí mật.
