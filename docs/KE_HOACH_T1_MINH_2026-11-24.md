# Việc của T1 (Minh) — làm lần lượt từ trên xuống

> **Lịch sử (29/11/2026):** danh sách này đã được §L (lộ trình 21 ngày) của `docs/KE_HOACH_CHOT_2026-11-14.md` thay thế. Giữ lại để tra cứu.

Lập ngày 24/11/2026, dựa trên `KE_HOACH_CHOT_2026-11-14.md` (§0, §3.1, §6) và tình trạng repo đo thật. Danh sách này không ghi thời gian: cứ làm hết bước này rồi sang bước sau, mỗi bước có dòng "Xong khi" để biết đã xong thật chưa.

Hai mốc cứng của cả nhóm (từ kế hoạch gốc): **sau khi chạy end-to-end (dự kiến 27/11) không đổi chữ ký hàm nữa**, và **nộp ≈ 01/12**.

## Tình trạng lúc bắt đầu (đã kiểm trên máy)

- `contracts/DepegRegistry.sol` và `DepegEventCertificate.sol`: có khung, đúng chữ ký §3.1, thân hàm còn `revert("TODO")`, biên dịch được.
- `deployments/abi/*.json`: đã sinh nhưng **chưa commit**, nên T2, T3, T4 chưa pull được. ABI đã đối chiếu từng tham số với §3.1: khớp.
- `scripts/compile.py`, `scripts/deploy.py`: khung rỗng (`raise NotImplementedError`).
- `tests/test_contracts.py`: 1 test đang `skip`. Chưa có `.env`.
- Git chỉ có 4 commit, toàn tài liệu.

---

## Bước 1. Mở khoá cả nhóm: đẩy khung và ABI

- [ ] `git fetch --all` rồi `git branch -r`: xem T2, T3, T4 đã đẩy nhánh nào chưa.
- [ ] Tạo nhánh, commit, push, rồi merge fast-forward vào `main`:

```powershell
cd E:\BlockChains\depegguard-dapp\depegguard-dapp
git switch -c t1-contract
git add contracts deployments/abi docs/KE_HOACH_T1_MINH_2026-11-24.md CLAUDE.md
git status --short
git commit -m "them khung contract va ABI, chot chu ky ham (chua co logic)" -m "Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>" -m "Claude-Session: https://claude.ai/code/session_01Gzi92CQmEA5P1tPhA8jBqP"
git push -u origin t1-contract
git switch main
git merge --ff-only t1-contract
git push origin main
```

Lần này được đẩy thẳng `main` vì đây là bước "đóng băng giao diện" của kế hoạch, không phải code logic. Nếu `--ff-only` báo lỗi (có người đã đẩy lên `main`), chạy `git pull --rebase origin main` rồi merge lại.

- [ ] Nhắn nhóm:

> Mình push ABI lên main rồi, pull về là có deployments/abi/DepegRegistry.json. Hàm mới chỉ là khung, gọi vào sẽ revert "TODO", logic mình đang viết. Chữ ký hàm thì chắc rồi, sẽ không đổi nữa. Kiên với Đức làm được phần gọi hàm và hasRole từ giờ. Bảo cho mình xin RPC key Sepolia mới với ví testnet có ETH nhé, càng sớm càng tốt vì faucet hay chậm. Kiên cho mình địa chỉ ví publisher và ví verifier.

- [ ] Hỏi T2 một câu về thiết kế: `DepegEventCertificate` cần đọc `getAlert` từ Registry để chỉ mint khi `ConfirmedDepeg`, nhưng constructor hiện **không nhận tham số nào**. Registry address đưa vào bằng constructor hay một hàm setter? Nếu T2 đổi chữ ký constructor thì `deploy.py` (bước 7) phải đổi theo.

**Xong khi:** `git log origin/main` có commit mới; T2, T3, T4 xác nhận pull được `deployments/abi/`.

---

## Bước 2. Chuẩn bị môi trường

- [ ] Tạo và kích hoạt venv: `python -m venv .venv` rồi `.\.venv\Scripts\Activate.ps1`.
- [ ] `pip install -r requirements.txt`.
- [ ] `npm install` (lấy OpenZeppelin 5.0.2 vào `node_modules/`).
- [ ] Tạo `.env` từ `.env.example`. Tạm để trống `RPC_URL` và khoá, bước 7 mới cần.

**Xong khi:** `python -c "import web3, solcx, eth_tester; print('ok')"` in `ok`, và có thư mục `node_modules/@openzeppelin/contracts`.

---

## Bước 3. Viết `scripts/compile.py`

- [ ] Cài `solc 0.8.24` bằng `py-solc-x` (`solcx.install_solc("0.8.24")`).
- [ ] Biên dịch hai file trong `contracts/` với remapping `@openzeppelin` trỏ vào `node_modules/@openzeppelin`, bật optimizer.
- [ ] Ghi `build/<Tên>.json` gồm `abi` và `bytecode`. Thư mục `build/` đã nằm trong `.gitignore`. **Phải có bytecode**, vì file ABI hiện có không chứa bytecode mà bước deploy cần.
- [ ] Ghi đè `deployments/abi/<Tên>.json` chỉ chứa ABI, giữ đúng định dạng hiện tại (một danh sách JSON, không bọc thêm lớp nào).
- [ ] Nếu máy chặn tải solc, xem mục "Compile offline" trong `docs/SETUP.md`.

**Xong khi:** chạy `python scripts/compile.py` xong thì `git diff deployments/abi/` **trống**. Nghĩa là compile.py tái tạo đúng ABI đã push.

Câu lệnh mẫu cho Claude trong VS Code:

> Đọc `docs/KE_HOACH_CHOT_2026-11-14.md` §0 và §3.1, và `docs/KE_HOACH_T1_MINH_2026-11-24.md`. Tôi là T1. Làm Bước 3: viết `scripts/compile.py`. Không đổi chữ ký trong `contracts/`. Chạy xong cho tôi xem `git diff deployments/abi/` (phải trống).

---

## Bước 4. Thử `eth-tester` trước khi viết logic

`eth-tester` và `py-evm` đang ghim bản beta (`0.12.0b1`, `0.10.0b1`), và chưa ai chạy thử cùng `web3==8.0.0` trong repo này. Nếu lỗi phiên bản thì T3 và T4 cũng bị, nên kiểm trước.

- [ ] Viết một đoạn thử ngắn (có thể để thành tệp tạm hoặc làm luôn fixture đầu tiên của `tests/test_contracts.py`):

```python
from web3 import Web3
w3 = Web3(Web3.EthereumTesterProvider())
# deploy bytecode từ build/DepegRegistry.json bằng w3.eth.accounts[0]
# registry.functions.hasRole(DEFAULT_ADMIN_ROLE, w3.eth.accounts[0]).call() phải trả True
```

- [ ] Nếu lỗi do phiên bản: sửa (ghim lại phiên bản trong `requirements.txt`), commit, và nhắn nhóm để họ cập nhật.
- [ ] Ghi lại cách dựng fixture (deploy + cấp role cho các tài khoản test) để T3, T4 dùng chung.

**Xong khi:** deploy được `DepegRegistry` trên `eth-tester` và `hasRole` trả `True`.

---

## Bước 5. Viết logic `DepegRegistry.sol`

Không đổi chữ ký, tên hàm, thứ tự tham số, tên trường struct. Các quyết định đã chốt để khỏi nghĩ lại (nếu muốn khác thì sửa ở đây trước khi viết):

- `alertId` bắt đầu từ **1**; số 0 nghĩa là không tồn tại.
- Coin hợp lệ: `DAI`, `USDC`, `USDT`, `USDe`, `UST`.
- Mỗi `require` có thông báo ngắn, rõ nghĩa (các thông báo này sẽ hiện trong ảnh chụp bằng chứng).

**5.1 Trạng thái cần thêm vào contract:**

```solidity
mapping(uint256 => Alert) private _alerts;
mapping(bytes32 => bool) private _seen;            // chống trùng
mapping(bytes32 => bool) private _validCoin;       // coin hợp lệ, đặt trong constructor
mapping(bytes32 => uint256[]) private _byCoin;     // keccak256(bytes(coin)) => danh sách alertId
uint256 private _nextId = 1;
bytes32 private _codeTreeSha256;
bytes32 private _xySha256;
```

- [ ] Trong constructor: giữ dòng `_grantRole(DEFAULT_ADMIN_ROLE, msg.sender)`, thêm 5 coin vào `_validCoin`.

**5.2 `publishAlert`** — kiểm theo đúng thứ tự này:

1. `onlyRole(PUBLISHER_ROLE)` (đã có sẵn ở chữ ký).
2. Coin hợp lệ: `require(_validCoin[keccak256(bytes(coin))], "coin khong hop le")`.
3. `require(horizonH == 1 || horizonH == 6 || horizonH == 24, "horizon phai la 1, 6 hoac 24")`.
4. `require(scoreE9 <= SCORE_SCALE && thetaE9 <= SCORE_SCALE, "diem hoac nguong vuot thang")` và `require(scoreE9 >= thetaE9, "diem thap hon nguong")`.
5. Chống trùng: `key = keccak256(abi.encode(coin, predTs, horizonH, dir))`, `require(!_seen[key], "canh bao da ton tai")`, rồi `_seen[key] = true`.
6. Tạo `alertId = _nextId++`, ghi `Alert` với `outcome = Pending`, `realizedDevBps = 0`, `publisher = msg.sender`, `exists = true`.
7. Đẩy `alertId` vào `_byCoin`, phát `AlertPublished`, trả `alertId`.

**5.3 `attestOutcome`:**

1. `onlyRole(VERIFIER_ROLE)`.
2. `Alert storage a = _alerts[alertId]`; `require(a.exists, "alert khong ton tai")`.
3. `require(a.outcome == Outcome.Pending, "da xac minh roi")`.
4. `require(block.timestamp >= uint256(a.predTs) + uint256(a.horizonH) * 1 hours, "chua het horizon")`.
5. Chấm: `thr = int32(uint32(DEPEG_THRESHOLD_BPS))`; hướng Down thì `realizedDevBps <= -thr` là `ConfirmedDepeg`, ngược lại `NoDepeg`; hướng Up thì `>= thr`.
6. Ghi `a.outcome` và `a.realizedDevBps`, phát `OutcomeAttested`.

**5.4 Các hàm còn lại:**

- [ ] `getAlert(alertId)`: `require(exists, "alert khong ton tai")` rồi trả `Alert memory`.
- [ ] `getAlertsByCoin(coin)`: trả `_byCoin[keccak256(bytes(coin))]`.
- [ ] `setProvenance(...)`: chỉ `DEFAULT_ADMIN_ROLE`, lưu hai giá trị. `getProvenance()`: trả hai giá trị.

**Xong khi:** `python scripts/compile.py` chạy không lỗi **và `git diff deployments/abi/` vẫn trống** (chứng minh chữ ký không đổi).

Câu lệnh mẫu:

> Đọc `docs/KE_HOACH_T1_MINH_2026-11-24.md` Bước 5. Điền logic cho `contracts/DepegRegistry.sol` đúng theo 5.1 đến 5.4. Không đổi chữ ký. Xong chạy `python scripts/compile.py` và cho tôi xem `git diff deployments/abi/`.

---

## Bước 6. Viết test trong `tests/test_contracts.py`

Chạy trên `eth-tester`, dùng fixture từ Bước 4. Bỏ `skip`.

- [ ] 1. Publish hợp lệ, đọc lại bằng `getAlert` và `getAlertsByCoin`, đúng từng trường.
- [ ] 2. Tài khoản không có role gọi `publishAlert` thì revert. Tài khoản không có role gọi `attestOutcome` thì revert.
- [ ] 3. `scoreE9 > SCORE_SCALE` revert; `thetaE9 > SCORE_SCALE` revert; `scoreE9 < thetaE9` revert.
- [ ] 4. `horizonH = 12` revert; coin `"ABC"` revert.
- [ ] 5. Publish hai lần cùng `(coin, predTs, horizonH, dir)` thì lần hai revert.
- [ ] 6. Publish một alert có `predTs` bằng timestamp của block hiện tại, rồi attest ngay thì revert (chưa hết horizon).
- [ ] 7. Attest hai lần thì lần hai revert.
- [ ] 8. Biên: `realizedDevBps = -100` ra `ConfirmedDepeg`, `-99` ra `NoDepeg` (hướng Down); `+100` ra `ConfirmedDepeg` (hướng Up).
- [ ] 9. `getAlert` với id không tồn tại revert; `setProvenance` bởi tài khoản không phải admin revert; `getProvenance` trả đúng giá trị đã đặt.
- [ ] 10. **Test từ dữ liệu thật:** đọc `sample_data/alerts.json`, publish cả 14 dòng (`predTs`, `horizonH`, `dir`, `scoreE9`, `thetaE9`, `devSignedBps`; dùng một chuỗi CID giả cho `evidenceCid`), attest từng dòng bằng `realizedDevBps` trong file, rồi so `outcome` với `expectedOutcome`. Phải khớp 14/14: 12 `ConfirmedDepeg` và 2 `NoDepeg`. Test này chứng minh luật on-chain tái tạo đúng nhãn của mô hình ML, và là câu chuyện hay để kể trong báo cáo.

**Xong khi:** `pytest tests/test_contracts.py -v` xanh toàn bộ, không còn test nào bị `skip`. Commit lên nhánh `t1-contract`, push, rồi merge vào `main` (xem quy tắc Git ở §0.5 bản chốt).

---

## Bước 7. Viết `scripts/deploy.py` và chạy thử trên máy

- [ ] Đọc `.env` (`RPC_URL`, `DEPLOYER_PRIVATE_KEY`). **Không in khoá ra màn hình, không ghi vào log.**
- [ ] Đọc bytecode và ABI từ `build/`.
- [ ] Có tuỳ chọn chạy trên `eth-tester` (không cần `.env`) và trên Sepolia, để thử y hệt nhau.
- [ ] Deploy `DepegRegistry`, rồi `DepegEventCertificate` (đúng chữ ký constructor mà T2 chốt ở Bước 1).
- [ ] Cấp `PUBLISHER_ROLE` cho ví publisher của T3, `VERIFIER_ROLE` cho ví verifier của T3. Cấp `MINTER_ROLE` của Certificate cho ví mà T2 chọn.
- [ ] Gọi `setProvenance` với hai băm đóng băng (lấy từ `sample_data/alerts.json`, mục `source`):
  - `codeTreeSha256`: `0xfaa404cf234a0ab10f09bf5cd4697cbebc60becee621a164348d44f000d5f7d1`
  - `xySha256`: `0x6fb1e45fe4d17f7be55d6d9ce78cc90fe30a91b5f8dc6c63e68839b8c6f2a396`
- [ ] Ghi địa chỉ vào `deployments/sepolia.json` (tệp này bị `.gitignore` loại, đúng ý, vì không muốn lộ khoá).
- [ ] In link Etherscan của từng giao dịch.
- [ ] Khi ký giao dịch, kiểm tên thuộc tính của giao dịch đã ký theo phiên bản web3 đang cài (các bản mới dùng `raw_transaction`). Nếu T3 đã đẩy `send_tx` trong `app/web3_client.py` thì dùng lại, không viết trùng.

**Xong khi:** chạy `deploy.py` trên `eth-tester` trơn tru từ đầu đến cuối, hai contract có địa chỉ, role đã cấp, `getProvenance` trả đúng hai băm.

---

## Bước 8. Deploy Sepolia

Cần có trước, từ T2: RPC key Sepolia mới, ví testnet có ETH từ faucet. Từ T3: địa chỉ ví publisher và ví verifier. Khoá riêng chỉ nằm trong `.env`, không dán vào chat, không commit.

- [ ] Điền `.env`, chạy `deploy.py` lên Sepolia.
- [ ] Mở từng link Etherscan, xác nhận giao dịch thành công.
- [ ] Gửi vào nhóm chat: hai địa chỉ contract và Chain ID 11155111. Nhờ T2, T3, T4 dán vào `.env` của mình (`REGISTRY_ADDRESS`, `CERTIFICATE_ADDRESS`).
- [ ] (Tuỳ chọn) Verify source trên Etherscan để trang contract hiện code.

**Xong khi:** `deployments/sepolia.json` có địa chỉ hai contract, và `getProvenance()` đọc từ Etherscan hiện đúng hai băm.

---

## Bước 9. Chụp ảnh bằng chứng cho Mục 1

Rubric đòi ≥ 3 nghiệp vụ, ≥ 2 ràng buộc có trình bày kỹ thuật, test trên testnet. Cần chụp:

- [ ] Trang hai contract trên Etherscan Sepolia.
- [ ] 1 giao dịch `publishAlert` thành công.
- [ ] 2 giao dịch `attestOutcome` thành công: một `ConfirmedDepeg`, một `NoDepeg` (dùng hai dòng `localId` 7, 8 trong `alerts.json` cho ca `NoDepeg`).
- [ ] **3 giao dịch bị revert**: sai role (ràng buộc 1), `horizonH` sai (ràng buộc 3), attest khi chưa hết horizon (ràng buộc 6). Chụp kèm đoạn code Solidity của từng ràng buộc.

**Mẹo bắt buộc để có giao dịch revert trên Etherscan:** Web3.py mặc định **ước lượng gas trước khi gửi**; nếu ước lượng thất bại thì giao dịch không bao giờ được gửi, nên Etherscan không có gì để chụp. Phải truyền sẵn `gas` (ví dụ `300000`) để giao dịch được phát đi và bị revert trên chuỗi. Viết sẵn một hàm nhỏ cho việc này trong `scripts/interact.py`.

- [ ] Tạo thư mục (ví dụ `docs/evidence/`) để lưu ảnh, đặt tên có số thứ tự và nội dung (`01_publish_ok.png`, `02_revert_sai_role.png`...). T4 sẽ gom vào báo cáo.

**Xong khi:** có đủ bộ ảnh trên, mỗi ảnh nhìn rõ địa chỉ giao dịch và trạng thái Success/Fail.

---

## Bước 10. Hỗ trợ nối chuỗi và chạy end-to-end

- [ ] Trả lời T3 khi họ gọi `publishAlert`/`attestOutcome` từ `app/web3_client.py` (lỗi thường gặp: sai kiểu `uint64`, `int32` âm, `dir` là số 0 hoặc 1).
- [ ] Trả lời T4 về `hasRole` (ABI tối thiểu đã có ở §0.3 bản chốt).
- [ ] Làm cùng T2 chỗ `linkCertificate(alertId, tokenId)` và kiểm `outcome == ConfirmedDepeg` giữa hai contract.
- [ ] Cả nhóm chạy luồng đầy đủ: publish → attest → mint NFT → hiển thị trên web. Ghi lại mọi chỗ kẹt.
- [ ] Sau lần chạy end-to-end đầu tiên: chốt chữ ký. Nếu phải sửa contract, deploy lại **một lần**, báo nhóm đổi địa chỉ, và ghi vào chat.

**Xong khi:** ít nhất một alert chạy trọn luồng đến NFT và hiển thị trên giao diện, không lỗi giao dịch.

---

## Bước 11. Tập demo và viết báo cáo phần của mình

- [ ] Tập demo cả nhóm ít nhất 3 lượt. Mỗi lượt đếm số lỗi giao dịch (mục tiêu ≤ 1 theo rubric). Ghi lại chỗ nào lỗi để sửa.
- [ ] Viết 2–3 trang phần Mục 1: 3 nghiệp vụ, 6 ràng buộc (kèm ảnh revert), kết quả test (đặc biệt test 14 dòng ML), cách neo provenance bằng `setProvenance`, ghi chú Replay Demo (§3.1 bản chốt).
- [ ] Giữ định dạng theo `docs/REPORT_CHECKLIST.md`: cỡ chữ Word > 14pt, slide > 18pt, có chữ viết tắt và tài liệu tham khảo.
- [ ] Duyệt phần contract mà T4 gom vào báo cáo. Trong video, nói phần contract.

**Xong khi:** có bản nháp phần Mục 1 gửi T4 và bộ ảnh bằng chứng đã nằm trong báo cáo.

---

## Rủi ro cần canh

| Rủi ro | Cách giảm |
|---|---|
| `eth-tester` (beta) không chạy cùng `web3==8.0.0` | Bước 4 kiểm trước khi viết logic; ghim lại phiên bản và báo nhóm |
| Faucet Sepolia chậm hoặc đòi điều kiện | Nhờ T2 ngay từ Bước 1; có dự phòng thêm một faucet khác |
| Constructor của Certificate đổi làm hỏng `deploy.py` | Hỏi T2 ở Bước 1, đọc lại `contracts/DepegEventCertificate.sol` trước khi viết Bước 7 |
| Phát hiện lỗi contract sau khi deploy | Deploy lại một lần, báo nhóm đổi địa chỉ |
| Demo phát lại sự kiện 2022/2023 nên ràng buộc thời gian luôn thoả | Đã ghi ở §3.1 bản chốt; chứng minh ràng buộc 6 bằng test (Bước 6.6) và ảnh revert (Bước 9), không bằng bản demo |
| Giao dịch revert không lên Etherscan | Truyền sẵn `gas` (Bước 9) |

## Không làm

- Không đổi chữ ký hàm hay thêm hàm vào `DepegRegistry`.
- Không thêm ERC-20 hay tính năng ngoài kế hoạch.
- Không sửa repo `depegguard-ml` (đã đóng băng).
- Không viết thay phần của T2, T3, T4. Nếu họ kẹt thì chỉ họ cách làm.
