# T3 (Kiên) — Web3.py / DApp: đã làm gì, gọi thế nào

Nhánh `t3-web3-dapp`. Nguồn sự thật vẫn là `KE_HOACH_CHOT_2026-11-14.md`.

## Trạng thái

| Phần | Tệp | Trạng thái |
|---|---|---|
| Sinh khoá RSA-3072 | `scripts/gen_keys.py` | xong |
| AES-256-GCM + RSA-OAEP | `app/crypto.py`, `tests/test_crypto.py` | xong, 18 test |
| Gói bằng chứng + manifest | `app/evidence.py` | xong phần mã hoá; phần ghim gọi `app/ipfs.py` (T4) |
| `send_tx` / `call` | `app/web3_client.py` | xong, test trên eth-tester |
| Nguồn dữ liệu chain / mẫu | `app/alert_store.py` | xong |
| 3 trang + xác minh | `app/routes.py`, `app/templates/*` | xong |
| Test lớp Python | `tests/test_web3_client.py`, `tests/test_routes.py` | xong, chạy với contract giả |

**Còn chờ:** ABI thật của T1 (`deployments/abi/DepegRegistry.json`) và địa chỉ Sepolia.
Khi có hai thứ đó, DApp tự chuyển từ "dữ liệu mẫu" sang đọc on-chain, không phải sửa code.

`tests/fixtures/MockDepegRegistry.sol` là contract **giả, chỉ dùng trong test** — làm đúng chữ ký §3.1
để kiểm phần Python. Nó không thay contract của T1.

## Chạy

```bash
python scripts/gen_keys.py                 # keys/verifier_*.pem (không commit)
pytest tests -v
python -m flask --app app.routes run       # http://127.0.0.1:5000
```

Chưa có ABI + `REGISTRY_ADDRESS` thì các trang đọc `sample_data/alerts.json` và ghi rõ
"Dữ liệu mẫu, CHƯA on-chain"; nút gửi giao dịch bị chặn với thông báo.

## Cho T4 — hàm giải mã gọi sau khi RBAC kiểm role

```python
from app.crypto import decrypt_alert_file, DecryptionError

plain: bytes = decrypt_alert_file(
    enc_blob,                    # bytes của tệp .enc (fetch từ IPFS)
    manifest["wrappedKeys"],     # dict {"verifier": "<base64>"} trong manifest.json
    "keys/verifier_private.pem", # private key RSA (đường dẫn, PEM bytes, hoặc object)
    recipient="verifier",
)
# sai khoá / tệp bị sửa -> DecryptionError
```

`app/evidence.py::pin_bundle` gọi `ipfs.pin_file(path) -> cid` cho từng `.enc` rồi
`ipfs.pin_json(manifest) -> cid`; **evidenceCid = CID của manifest**. Nếu nhóm muốn ghim
cả thư mục một lần (một CID cho cả gói) thì báo T3 để sửa `pin_bundle`.

## Cho T2 / T4 — manifest.json (công khai, không mã hoá)

```json
{
  "schemaVersion": 1, "coin": "UST", "predTs": 1652022000, "predTsUtc": "...",
  "horizonH": 24, "dir": "down", "scoreE9": 4027313, "thetaE9": 15256, "devSignedBps": -24,
  "provenance": {"codeTreeSha256": "...", "xySha256": "...", "freezeTag": "freeze-ai-ml-2026-11-24"},
  "encryption": "AES-256-GCM + RSA-OAEP-SHA256",
  "encFormat": "nonce(12) || ciphertext || tag(16)",
  "files": [{"name": "audit_report.pdf", "encName": "audit_report.pdf.enc",
             "sha256Plain": "...", "sha256Enc": "...", "size": 1234, "cid": "bafy..."}],
  "wrappedKeys": {"verifier": "<base64 RSA-OAEP>"}
}
```

Tệp được mã hoá cho mỗi cảnh báo (có tệp nào thì mã hoá tệp đó):
`sample_data/<eventDir>/audit_report.pdf`, ảnh `shapFigure`, `sample_data/<eventDir>/shap_top10.json`.
Gói sinh ra ở `build/bundles/<eventDir>/<localId>/` (ngoài Git).

## Biến môi trường mới (nhờ T2 thêm vào `.env.example`)

```
PUBLISHER_PRIVATE_KEY=   # ví ký publishAlert; trống thì dùng DEPLOYER_PRIVATE_KEY
VERIFIER_PRIVATE_KEY=    # ví ký attestOutcome; trống thì dùng DEPLOYER_PRIVATE_KEY
ABI_DIR=deployments/abi  # tuỳ chọn
```

Không đặt `RPC_URL` (hoặc để giá trị mẫu `YOUR_...`) thì `get_web3()` dùng eth-tester.

## Cho T1 — ghi chú khi viết `DepegRegistry.sol`

- `Alert(...)` 12 trường + 8 tham số `publishAlert` gây **"Stack too deep"** với solc 0.8.24.
  Cách tránh: `Alert storage a = _alerts.push(); a.coin = coin; ...` (xem contract giả).
- Lớp Python đọc tên trường struct từ ABI `getAlert`, nên đổi thứ tự trường không làm gãy DApp —
  nhưng đổi **tên** hàm/tham số thì phải báo.
- `compile.py` nên ghi `deployments/abi/DepegRegistry.json` dạng list ABI hoặc `{"abi": [...]}` — cả hai đều đọc được.
- Máy không tải được solc qua `solcx.install_solc` (`solc-bin.ethereum.org` không phân giải)? Tải thẳng
  `https://binaries.soliditylang.org/<platform>/list.json` → `releases["0.8.24"]` vào `~/.solcx/solc-v0.8.24`.

## Giảm lỗi giao dịch khi demo (rubric mục 2: ≤ 1 lỗi)

1. Form `/publish` điền sẵn từ `alerts.json` — không gõ tay số.
2. Kiểm hợp lệ phía app (coin, horizon, score ≥ θ, CID) trước khi gửi.
3. `send_tx` chạy thử bằng `eth_call` trước; contract sẽ revert thì báo lý do, **không gửi, không tốn gas**.
4. Muốn demo một giao dịch bị revert on-chain (ảnh cho mục 1): tick "Bỏ kiểm tra phía app" ở `/publish`.
