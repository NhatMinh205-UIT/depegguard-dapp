# Cài đặt chi tiết

> **Nguồn sự thật của repo là `docs/KE_HOACH_CHOT_2026-11-14.md`** (hướng đã chốt ngày 14/11).
> Tệp này viết trước khi chốt; chỗ nào khác thì tin bản kế hoạch chốt.


## 1. Môi trường

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
npm install                      # OpenZeppelin cho compile
```

## 2. Ví testnet + ETH faucet

- Tạo ví MỚI chỉ cho testnet (MetaMask → tài khoản mới). KHÔNG dùng ví có tiền thật.
- Lấy private key của ví đó → `DEPLOYER_PRIVATE_KEY` trong `.env`.
- Mạng khuyến nghị: **Sepolia** (`CHAIN_ID=11155111`).
- Nạp ETH test: faucet Sepolia (sepoliafaucet.com, hoặc faucet của Alchemy/Infura — bạn đã
  có tài khoản Alchemy). Cần vài phần trăm ETH là đủ deploy + vài tx.

## 3. RPC

- Dùng Alchemy/Infura: `RPC_URL=https://eth-sepolia.g.alchemy.com/v2/<KEY>`.
- Tạo key MỚI (key đã dán trong chat coi như lộ, nên thu hồi).

## 4. Pinata (IPFS)

- Đăng ký pinata.cloud (free), tạo **API Key** → lấy **JWT** → `PINATA_JWT`.
- `PINATA_GATEWAY` để mặc định hoặc dùng gateway riêng của bạn.

## 5. Compile

```bash
python scripts/compile.py        # ghi build/DepegRegistry.json, DepegEventCertificate.json
```

**Compile offline / bị chặn tải solc:** nếu `binaries.soliditylang.org` bị chặn, cài solc
qua npm (`npm i solc@0.8.24`) và compile bằng node, hoặc tải solc thủ công rồi
`solcx.import_installed_solc()`. Trên máy cá nhân có internet thì `compile.py` chạy thẳng.

## 5b. Test cục bộ, KHÔNG cần testnet (làm cái này trước)

`requirements.txt` đã có `eth-tester` + `py-evm`: một blockchain giả chạy ngay trong tiến trình
Python. Không cần RPC key, không cần faucet, không cần đợi block. Deploy mất khoảng một giây và
có sẵn 10 ví đầy ETH giả.

```python
from web3 import Web3
w3 = Web3(Web3.EthereumTesterProvider())
admin, publisher, verifier = w3.eth.accounts[:3]
assert w3.is_connected()
```

```bash
pytest tests/ -v
```

Dùng cái này cho toàn bộ quá trình phát triển từ 18/11. **Sepolia (mục 6) chỉ để chụp ảnh
Etherscan cho báo cáo** vì rubric đòi testnet — logic phải xanh trên `eth-tester` trước đã.

Lưu ý: `block.timestamp` của `eth-tester` là thời gian thật của máy, nên ràng buộc
"không xác minh trước khi hết horizon" test được bằng cách truyền `predTs` ở tương lai và
kiểm giao dịch bị revert.

## 6. Deploy

```bash
python scripts/gen_keys.py       # khóa RSA verifier
python scripts/deploy.py         # deploy Sepolia -> deployments/sepolia.json
```

Dán `REGISTRY_ADDRESS`, `CERTIFICATE_ADDRESS` (in ra) vào `.env`.

## 7. Chạy DApp + demo

```bash
python -m flask --app app.routes run     # mở http://127.0.0.1:5000
python scripts/seed_demo.py              # nạp dữ liệu demo (sau khi hoàn thiện TODO)
```

## Checklist bảo mật trước khi nộp/đẩy repo

- [ ] `.env`, `keys/`, private key KHÔNG có trong git (`git status` sạch).
- [ ] RPC key cũ (đã lộ trong chat) đã thu hồi, tạo key mới.
- [ ] Ví deploy là ví testnet, không chứa tài sản thật.
