# Kế hoạch chốt — Smart Contract + Web3 + DApp (Alert Registry)

**Lập:** 14/11/2026 · **Repo:** `depegguard-dapp` · **Nền:** commit `3376df2` "Initial skeleton"
**Thay thế:** `PHAN_CONG_4_NGUOI_2026-11-14.md` (giữ lại làm bản đề xuất gốc)
**Hạn nộp báo cáo:** ≈ 01/12/2026 · **Rubric:** 5 mục × 10 điểm

> **Tệp này là nguồn sự thật của repo.** Chỗ nào `ARCHITECTURE.md`, `RUBRIC_MAPPING.md`,
> `README.md` hay `PHAN_CONG_4_NGUOI_2026-11-14.md` nói khác thì tin tệp này.
>
> **Mới pull repo về? Đọc §0 trước** — nó nói hệ thống chạy thế nào, bạn có phải chờ ai không,
> và hôm nay gõ cái gì. Xong §0 thì sang §3.1 lấy chữ ký hàm phần của bạn.
>
> Bản này gộp hai lộ trình đã bàn, giữ phần khung Flask hiện có và sửa ba điểm kỹ thuật sai
> ở phương án Alert Registry mở rộng (xem §2). Phần còn để trống: các câu hỏi ở §9.

---

## 0. Bắt đầu từ đâu (ai mới pull repo về thì đọc hết mục này, khoảng 5 phút)

**Ai là T mấy:** T1 = Minh · T2 = Bảo · T3 = Kiên · T4 = Đức. Tìm đúng chữ T của mình, mọi bảng
bên dưới đều dùng T1–T4.

Mục này trả lời ba câu: hệ thống chạy thế nào, bạn có phải chờ ai không, và tối nay/mai bạn
gõ cái gì. Đọc xong thì sang §3.1 xem chữ ký hàm, rồi làm.

### 0.1 Toàn bộ hệ thống, kể theo thứ tự thời gian

Bên AI/ML đã xong và **đã đóng băng**. Chúng ta không chạy lại mô hình, không gọi API nào của
nó. Nó chỉ để lại cho chúng ta mấy tệp, và chúng ta đọc.

| # | Việc gì xảy ra | Ai làm | Tệp liên quan |
|---|---|---|---|
| 1 | Mô hình ML đã chấm điểm từng giờ cho từng coin, đã chọn ngưỡng, và **đã xuất ra 14 dòng có cảnh báo** | **xong rồi, không ai phải làm** | `sample_data/alerts.json` (đã có trong repo) |
| 2 | Gom bằng chứng cho mỗi cảnh báo thành một gói: 1 PDF phiếu kết quả + 1 hình SHAP + 1 manifest JSON | T2 | `sample_data/<sự kiện>/`, hình đã có ở `sample_data/shap/` |
| 3 | Mã hoá phần nhạy cảm của gói (xem 0.2) | T3 | `app/crypto.py` |
| 4 | Ghim gói lên IPFS, nhận về một CID | T4 | `app/ipfs.py` |
| 5 | Ví PUBLISHER gọi `publishAlert(...)`, truyền CID đó vào `evidenceCid` | T3 | `app/web3_client.py`, route `/publish` |
| 6 | Hợp đồng kiểm 6 ràng buộc, lưu `Alert`, phát event | T1 | `contracts/DepegRegistry.sol` |
| 7 | Hết horizon, ví VERIFIER gọi `attestOutcome(alertId, realizedDevBps)`. Số `realizedDevBps` **lấy sẵn từ `alerts.json`**, không phải tự tính | T3 gọi, T1 viết logic chấm | như trên |
| 8 | Cảnh báo nào ra `ConfirmedDepeg` thì mint NFT chứng nhận rồi `linkCertificate` | T2 | `contracts/DepegEventCertificate.sol` |
| 9 | Ai muốn mở gói bằng chứng phải đúng role mới giải mã được | T4 | `app/rbac.py` |
| 10 | Trang web hiện danh sách cảnh báo, trạng thái, và hộp minh bạch §7 | T3 | `app/routes.py`, `app/templates/` |

**Một chiều, không có đường về.** DApp đọc từ ML; ML không bao giờ đọc từ DApp. Không có HTTP
giữa hai repo, không `import` mã Python của repo ML. Cầu nối chỉ là **1 tệp JSON + 5 ảnh PNG**
đã được chép sẵn vào repo này. Repo `depegguard-ml` chỉ đọc, đừng sửa gì trong đó.

### 0.2 Cái gì công khai, cái gì mã hoá

Nhớ một câu: **storage của hợp đồng là công khai với cả thế giới.** Đừng bỏ bí mật vào đó,
kể cả biến `private` của Solidity — `private` chỉ chặn hợp đồng khác đọc, không chặn người đọc.

| Dữ liệu | Để ở đâu | Công khai / Mã hoá |
|---|---|---|
| `coin`, `predTs`, `horizonH`, `dir`, `scoreE9`, `thetaE9`, `devSignedBps`, `realizedDevBps`, `outcome`, `publisher`, `evidenceCid` | on-chain | **công khai**, cố ý như vậy — đây là phần "có kiểm chứng" của đề tài |
| `manifest.json`: coin, `predTs`, horizon, sha256 của từng tệp trong gói, danh sách CID, 2 hash provenance, `wrappedKeys` | IPFS | **để nguyên, không mã hoá** — phải công khai để người ngoài kiểm được hash |
| `audit_report.pdf` (phiếu kết quả), `shap_*.png` (hình giải thích), `shap_top10.json` (bảng đóng góp đặc trưng) | IPFS | **mã hoá** |

Vì sao mã hoá đúng ba tệp đó: chúng là **nội tại của mô hình** — đặc trưng nào đẩy điểm lên, đẩy
bao nhiêu. Cảnh báo thì công khai để chịu trách nhiệm, còn cách mô hình nghĩ thì không phát
tán. Đó cũng là lý do hợp lý để dùng AES + RSA, thay vì mã hoá cho có.

Cách mã hoá (T3 viết trong `app/crypto.py`), đúng 4 bước, làm riêng cho **từng cảnh báo**:

1. Sinh ngẫu nhiên 1 khoá AES-256 (32 byte) cho cảnh báo này. Mỗi cảnh báo một khoá khác nhau.
2. Mã hoá 3 tệp trên bằng **AES-256-GCM**, nonce 12 byte ngẫu nhiên mỗi tệp. Ghi ra
   `<tên tệp>.enc` chứa `nonce || ciphertext || tag`.
3. Bọc khoá AES đó bằng **RSA-OAEP (SHA-256)** với **public key của verifier**. Kết quả base64
   bỏ vào `manifest.json` ở trường `wrappedKeys` (dạng `{"verifier": "<base64>"}` — sau này thêm
   người nhận thì thêm khoá vào đây, không phải mã hoá lại tệp).
4. Ghim cả gói (3 tệp `.enc` + `manifest.json`) lên IPFS → ra `evidenceCid`.

Mở gói thì làm ngược lại, và chỗ RBAC chặn nằm ở đây (T4, `app/rbac.py`): trước khi đưa dữ liệu
giải mã cho ai, gọi `registry.hasRole(VERIFIER_ROLE, địa_chỉ_người_gọi)`; sai role thì trả 403.
Kể cả có người tải thẳng gói từ IPFS gateway thì vẫn là đống byte vô nghĩa, vì khoá AES chỉ mở
được bằng private key RSA của verifier — nằm trong `keys/`, ngoài Git.

Đủ 3 loại dữ liệu mà rubric mục 3 đòi: **PDF** (mã hoá) + **PNG** (mã hoá) + **JSON** (công khai).

### 0.3 Ai chờ ai (câu trả lời ngắn: gần như không ai)

Đọc §5 dễ tưởng T3 và T4 phải ngồi chờ T1. Không phải. Danh sách thật:

| Ai | Chờ gì | Giải thích |
|---|---|---|
| T1 | **không chờ ai** | Việc chặn cả nhóm nằm ở T1, xem dòng cuối bảng này |
| T2 | chờ ABI của `DepegRegistry` **chỉ cho phần `linkCertificate`** | Phần `sample_data/` làm được ngay: `alerts.json` và 5 ảnh đã nằm trong repo. Phần NFT thuần ERC-721 cũng viết được ngay, không cần Registry |
| T3 | chờ ABI **chỉ cho phần gọi chuỗi** | `app/crypto.py` là Python thuần, không liên quan chuỗi. Viết và test xong hôm nay được |
| T4 | **không chờ T1** | `hasRole(bytes32,address) → bool` là hàm chuẩn của OpenZeppelin `AccessControl`, chữ ký cố định sẵn, không phụ thuộc T1 viết gì. T4 tự khai ABI 1 hàm là chạy. `app/ipfs.py` thì không dính chuỗi chút nào |

ABI tối thiểu cho T4, dán vào `app/rbac.py` là dùng được ngay, khỏi chờ:

```python
MINIMAL_ABI = [{
    "name": "hasRole", "type": "function", "stateMutability": "view",
    "inputs": [{"name": "role", "type": "bytes32"}, {"name": "account", "type": "address"}],
    "outputs": [{"name": "", "type": "bool"}],
}]
```

**Không ai phải chờ Sepolia ngày 24/11.** `requirements.txt` đã có `eth-tester` và `py-evm`:
đó là một blockchain giả chạy ngay trong tiến trình Python. Không cần RPC key, không cần faucet,
deploy mất khoảng một giây, có sẵn 10 ví đầy tiền. Test cục bộ từ 18/11 là làm được hết:

```python
from web3 import Web3
w3 = Web3(Web3.EthereumTesterProvider())
admin = w3.eth.accounts[0]        # 10 ví, mỗi ví có sẵn ETH giả
```

Sepolia chỉ để **chụp ảnh cho báo cáo** (Etherscan) vì rubric đòi testnet. Mọi logic phải xanh
trên `eth-tester` trước, rồi mới deploy Sepolia một lần.

**Việc duy nhất đang chặn ba người: `scripts/compile.py` hiện là `raise NotImplementedError`.**
Nó là thứ sinh ra ABI cho cả nhóm. T1 viết nó **trước khi** viết logic Solidity, không phải sau.
Cụ thể: `py-solc-x` cài solc 0.8.24, remapping `@openzeppelin=node_modules/@openzeppelin`, xuất
`deployments/abi/DepegRegistry.json` và `DepegEventCertificate.json`, rồi **commit tệp ABI đó**
(ABI là ngoại lệ duy nhất được commit trong `deployments/`).

### 0.4 Tối nay và mai, mỗi người gõ cái gì

Mục tiêu đến hết 17/11: ai cũng có một phần chạy được, chưa cần nối với nhau.

| Ai | Làm theo thứ tự này | Coi là xong khi |
|---|---|---|
| **T1** | 1. Viết `scripts/compile.py` cho chạy được. 2. Viết `DepegRegistry.sol` đủ struct + đủ chữ ký hàm theo §3.1, thân hàm để `revert("TODO")` cũng được. 3. Chạy compile, commit ABI | `python scripts/compile.py` in ra đường dẫn và `deployments/abi/DepegRegistry.json` đã nằm trong Git |
| **T2** | 1. Mở `sample_data/alerts.json`, đọc §0.1 và §6. 2. Tạo 3 thư mục `terra_2022_05/`, `svb_2023_03/`, `usde_2025_10/`, chia 14 dòng theo trường `eventDir`. 3. Viết `audit_report.pdf` cho Terra và SVB (lấy số từ báo cáo hậu kiểm của repo ML). 4. Viết `DepegEventCertificate.sol` phần ERC-721 thuần | 3 thư mục có `manifest.json` + `audit_report.pdf`; `usde_2025_10/` có ghi chú "không có cảnh báo nào ở FPR 1%" |
| **T3** | 1. Viết `app/crypto.py`: `encrypt_bundle`, `decrypt_bundle`, `wrap_key`, `unwrap_key` theo đúng 4 bước ở §0.2. 2. Viết `tests/test_crypto.py`. 3. Viết `scripts/gen_keys.py` sinh cặp RSA vào `keys/` | `pytest tests/test_crypto.py` xanh: mã hoá rồi giải mã lại ra đúng byte ban đầu, và sai khoá thì ném lỗi |
| **T4** | 1. Viết `app/ipfs.py`: `pin_file`, `pin_json`, `fetch`. Chưa có JWT Pinata thì làm chế độ chạy khô, ghi ra đĩa và trả CID giả, có cờ `dry_run`. 2. Viết `app/rbac.py` dùng `MINIMAL_ABI` ở §0.3 | Ghim thử một `manifest.json` lên Pinata thật, nhận CID, `fetch` lại ra đúng nội dung |

Nếu bạn xong sớm phần của mình: viết luôn 2–3 trang báo cáo phần đó (mục 5 của rubric là 10
điểm hình thức, để đến 29/11 mới viết là mất oan).

### 0.5 Quy tắc Git, để không ai đè code của ai

- `main` **không ai commit trực tiếp**. Chỉ nhận merge.
- Mỗi người một nhánh, đặt đúng tên này: `t1-contract`, `t2-nft-sampledata`, `t3-web3-dapp`,
  `t4-ipfs-rbac`.
- Mỗi sáng, trước khi làm: `git pull --rebase origin main`.
- Xong một việc nhỏ thì đẩy nhánh của mình lên luôn, đừng để dồn 3 ngày mới push.
- **Không commit:** `.env`, `keys/`, `build/`, `__pycache__/`, `node_modules/`.
  **Có commit:** `deployments/abi/*.json` (cả nhóm cần), `sample_data/`.
- Muốn sửa tệp thuộc người khác thì nhắn trong nhóm trước. Đụng `DepegRegistry.sol` sau mốc
  18/11 thì phải báo cả nhóm vì ABI đổi theo.
- Commit message viết tiếng Việt không dấu, ngắn, nói việc gì: `them compile.py va xuat ABI`.
- **Bẫy đã gặp:** `.gitignore` đang loại `deployments/*.json`, nên `deployments/sepolia.json`
  (địa chỉ contract sau khi deploy) **sẽ không vào Git** — ai pull về cũng không có địa chỉ.
  `deployments/abi/` thì đã được mở ngoại lệ, commit bình thường. Sau khi deploy 24/11, T1 dán
  địa chỉ vào nhóm chat và vào `.env` của từng người. Nếu nhóm muốn commit luôn `sepolia.json`
  thì `deploy.py` tuyệt đối không được ghi private key vào tệp đó — chốt trong họp (§9).

---

## 1. Hướng đã chốt

**Alert Registry hai pha.** Hợp đồng ghi cảnh báo trước (`publishAlert`), ghi kết quả đúng/sai
sau khi hết horizon (`attestOutcome`). Sổ cái vì thế **phơi bày tỉ lệ báo giả** thay vì giấu nó.

Đây là lựa chọn kiến trúc gắn trực tiếp với kết luận nghiên cứu: hậu kiểm 14/11 đo được
**19–33 giờ cảnh báo giả / tháng / coin** trên walk-forward, và **FPR thực 1,9–4,8%** chứ không
phải 1% danh nghĩa. Một hệ cảnh báo trung thực về tỉ lệ báo sai của chính nó là thứ đáng bảo vệ
khi trình bày, mạnh hơn một hệ chỉ khoe độ chính xác.

Luồng: ML sinh cảnh báo → mã hoá trường nhạy cảm (AES-256-GCM, khoá bọc RSA-OAEP) → pin
PDF/PNG/JSON lên IPFS → ví PUBLISHER gọi `publishAlert` → hết horizon, ví VERIFIER gọi
`attestOutcome` → cảnh báo `ConfirmedDepeg` được mint NFT chứng nhận → DApp đọc và hiển thị.

**Công nghệ giữ nguyên theo khung đã dựng:** Solidity 0.8.24 + OpenZeppelin 5.0.2, Web3.py 8,
Flask + Jinja2, IPFS qua Pinata, AccessControl 3 vai trò. **Không** đổi sang React/Vite —
khung `app/templates/{base,index,alerts,publish}.html` đã có, đổi stack lúc này là tự thêm việc.

---

## 2. Ba quyết định kỹ thuật — đọc kỹ trước khi viết code

### 2.1 Ngưỡng 1% nằm ở `attestOutcome`, KHÔNG nằm ở `publishAlert`

Nhãn của đề tài AI/ML là `R_n1_1pct` — SPEC §2 ghi "ngưỡng chính 1%". Tức **depeg được định
nghĩa là độ lệch giá chạm 1%**.

Vì vậy:

- **SAI:** `require(devSignedBps <= -100)` trong `publishAlert`. Contract khi đó chỉ nhận cảnh
  báo sau khi độ lệch đã chạm đúng ngưỡng mà đề tài dùng để gọi là "đã depeg" → hệ cảnh báo
  **sớm** biến thành máy ghi nhận sự kiện **đã xảy ra**. Hỏng toàn bộ luận điểm của đề tài.
- **ĐÚNG:** dùng ngưỡng 1% trong `attestOutcome` để chấm kết quả: sau khi hết horizon, độ lệch
  thực tế có chạm 1% không → `ConfirmedDepeg` hay `NoDepeg`. Cùng một hằng số, đổi hàm, từ sai
  khoa học thành đúng định nghĩa.

Thêm nữa, **ngưỡng cảnh báo `θ_alert` của mô hình không phải hằng số**: SPEC ghi nó được chọn
trên validation để đạt FPR ≤ 1%, và `SPEC_DECISIONS` chốt nó chỉ fit trên hàng âm của validation
**từng fold**. Không đóng cứng θ vào Solidity — làm vậy là trình bày sai phương pháp của chính
nhóm mình, và người chấm đọc báo cáo AI/ML rồi mở contract sẽ thấy ngay.

### 2.2 RBAC chặn ở tầng Python, không chặn bằng `require` để giấu dữ liệu

Mọi thứ nằm trong storage của hợp đồng đều **đọc công khai được** (`eth_getStorageAt`, gọi view
function), bất kể vai trò. `require(hasRole(...))` chỉ chặn giao dịch **ghi**, không chặn **đọc**.

Hệ quả: không đặt `encryptedAesKey` hay bất kỳ bí mật nào trong storage rồi "bán quyền truy cập"
— ai cũng lấy được mà không trả gì. Kiến trúc đúng là kiến trúc khung đã có:

- **On-chain:** `AccessControl` là **nguồn sự thật** về vai trò (ai là PUBLISHER/VERIFIER).
- **Off-chain:** `app/rbac.py` đọc `hasRole()` rồi mới phục vụ / giải mã. Cổng thật nằm ở đây.

Đây cũng là một mục hay cho báo cáo: *tại sao bí mật không thể nằm trên chuỗi công khai*.

### 2.3 Giữ NFT (ERC-721), không thêm ERC-20

Rubric mục 4 cho phép token **hoặc** NFT. Khung đã có `DepegEventCertificate.sol`. Thêm ERC-20 để
làm tokenomics (thưởng mỗi cảnh báo, đặt cọc, phạt) là tự tăng khối lượng việc, và cơ chế đó
**thưởng đúng hành vi mà nghiên cứu kết luận là hỏng**: H2.1 đo được mô hình đa nguồn "mua recall
bằng cách cảnh báo nhiều hơn ~2,3 lần, không phải bằng chất lượng", còn M0_dir báo giả 30–33
giờ/tháng/coin ở các ô down. Thưởng theo số cảnh báo là thưởng đúng cái đó.

---

## 3. Đóng băng giao diện — chốt chậm nhất **18/11**

Đây là việc quan trọng nhất của tuần đầu. T3 và T4 **không được chờ** logic xong mới bắt đầu.
T1 và T2 chỉ cần contract **biên dịch được** (hàm rỗng/`revert("TODO")` cũng được) rồi chạy
`scripts/compile.py` xuất ABI vào `deployments/abi/` và push. Từ giây phút đó cả bốn người chạy song song.

### 3.1 `contracts/DepegRegistry.sol` — T1

```solidity
bytes32 public constant PUBLISHER_ROLE = keccak256("PUBLISHER_ROLE");
bytes32 public constant VERIFIER_ROLE  = keccak256("VERIFIER_ROLE");
uint16  public constant DEPEG_THRESHOLD_BPS = 100;   // 1,00% — định nghĩa nhãn R_n1_1pct

enum Direction { Down, Up }
enum Outcome   { Pending, ConfirmedDepeg, NoDepeg }

uint64  public constant SCORE_SCALE = 1e9;          // thang cua scoreE9 / thetaE9

struct Alert {
    string    coin;           // "DAI" | "USDC" | "USDT" | "USDe" | "UST"
    uint64    predTs;         // THỜI ĐIỂM DỰ BÁO (prediction_time của XY v4.10, unix UTC) — KHÔNG phải onset
    uint8     horizonH;       // 1 | 6 | 24
    Direction dir;
    uint64    scoreE9;        // điểm đã hiệu chỉnh × 1e9 (0..1e9)
    uint64    thetaE9;        // ngưỡng khoá trên validation × 1e9 — cảnh báo khi scoreE9 >= thetaE9
    int32     devSignedBps;   // độ lệch giá có dấu TẠI predTs (ghi nhận, không dùng làm điều kiện)
    string    evidenceCid;    // CID gói bằng chứng trên IPFS
    Outcome   outcome;
    int32     realizedDevBps; // điền khi attest; min(A_dev_signed) trên (predTs, predTs+horizonH], bps
    address   publisher;
    bool      exists;
}

function publishAlert(
    string calldata coin, uint64 predTs, uint8 horizonH, Direction dir,
    uint64 scoreE9, uint64 thetaE9, int32 devSignedBps, string calldata evidenceCid
) external onlyRole(PUBLISHER_ROLE) returns (uint256 alertId);

function attestOutcome(uint256 alertId, int32 realizedDevBps) external onlyRole(VERIFIER_ROLE);

function getAlert(uint256 alertId)       external view returns (Alert memory);
function getAlertsByCoin(string calldata coin) external view returns (uint256[] memory);

// Neo provenance nghiên cứu (xem §7)
function setProvenance(bytes32 codeTreeSha256, bytes32 xySha256) external onlyRole(DEFAULT_ADMIN_ROLE);
function getProvenance() external view returns (bytes32, bytes32);

event AlertPublished(uint256 indexed alertId, string indexed coin, uint8 horizonH, uint64 scoreE9, uint64 thetaE9, string evidenceCid);
event OutcomeAttested(uint256 indexed alertId, Outcome outcome, int32 realizedDevBps);
```

**Sáu ràng buộc** (rubric yêu cầu ≥ 2 và nhắc riêng "trình bày kỹ thuật thực hiện" — chụp code + ảnh tx bị revert):

| # | Ràng buộc | Vị trí |
|---|---|---|
| 1 | `onlyRole(PUBLISHER_ROLE)` / `onlyRole(VERIFIER_ROLE)` | cả hai hàm ghi |
| 2 | `require(scoreE9 <= SCORE_SCALE && thetaE9 <= SCORE_SCALE && scoreE9 >= thetaE9)` | `publishAlert` |
| 3 | `require(horizonH == 1 \|\| horizonH == 6 \|\| horizonH == 24)` | `publishAlert` |
| 4 | coin thuộc danh sách 5 coin hợp lệ | `publishAlert` |
| 5 | chống trùng: `require(!_seen[keccak256(coin, predTs, horizonH, dir)])` | `publishAlert` |
| 6 | `require(block.timestamp >= predTs + horizonH * 1 hours)` — không xác minh trước khi hết horizon | `attestOutcome` |

Chấm kết quả trong `attestOutcome`:

```solidity
outcome = (dir == Direction.Down)
    ? (realizedDevBps <= -int32(uint32(DEPEG_THRESHOLD_BPS)) ? Outcome.ConfirmedDepeg : Outcome.NoDepeg)
    : (realizedDevBps >=  int32(uint32(DEPEG_THRESHOLD_BPS)) ? Outcome.ConfirmedDepeg : Outcome.NoDepeg);
```

**Bốn điều phải đọc trước khi viết `publishAlert`** (sửa 14/11 sau khi đối chiếu dữ liệu thật):

1. **`predTs`, không phải onset.** Bản trước đặt tên `onsetTs` và ví dụ dùng onset Terra
   09/05/2022 14:00. Sai. Mỗi dòng cảnh báo có thời điểm dự báo riêng; dòng −24h của Terra là
   **08/05/2022 15:00 UTC**. Ngoài ra cột `target_ts` trong CSV SHAP sớm hơn `prediction_time`
   của XY **đúng 1 giờ**; số đưa lên chuỗi phải là `prediction_time`. Lấy sai cột thì mọi ràng
   buộc horizon lệch 1 giờ.
2. **`probBps` đã bị bỏ.** Ngưỡng θ ở FPR danh nghĩa 1% chỉ khoảng **0,15–0,34 bps**
   (`thetaE9` = 15256 và 29810). Quy về `uint16 probBps` thì θ luôn thành 0 và điểm của phần
   lớn dòng cũng thành 0 — không phân biệt được dòng nào vượt ngưỡng. Dùng `scoreE9`/`thetaE9`.
3. **`realizedDevBps` không có trong kết quả ML sẵn có.** Nó phải tính từ XY v4.10:
   `min(A_dev_signed)` trên `(predTs, predTs + horizonH]`. Đã kiểm trên 14 dòng cảnh báo: quy tắc
   `realizedDevBps <= -100` tái tạo đúng nhãn `y` của XY **14/14**. Số đã xuất sẵn trong
   `sample_data/alerts.json` (xuất bởi `depegguard-ml/research/post_freeze/dapp_export/`).
4. **Contract không *chạy* ML, nhưng có neo vào ML.** `setProvenance(codeTreeSha256, xySha256)`
   ghi băm mã nguồn và băm dữ liệu lên chuỗi. Câu đúng trong báo cáo: *hợp đồng không thực thi
   mô hình, chỉ lưu cảnh báo, kết quả hậu nghiệm và băm của mã/dữ liệu đã đóng băng.*

**Ghi chú Replay Demo (bắt buộc ghi trong báo cáo và video).** Demo phát lại sự kiện lịch sử
2022/2023, nên `block.timestamp >= predTs + horizonH giờ` **luôn thoả ngay**. Ràng buộc số 6 vì
thế được *trình bày* qua test (dùng một `predTs` tương lai để thấy giao dịch bị revert), chứ
**không** được chứng minh bởi bản demo. Không viết "hệ thống đã chờ hết horizon rồi mới xác
minh" khi nói về demo.

### 3.2 `contracts/DepegEventCertificate.sol` — T2

```solidity
function mintCertificate(address to, uint256 alertId, string calldata tokenURI)
    external onlyRole(MINTER_ROLE) returns (uint256 tokenId);
function linkCertificate(uint256 alertId, uint256 tokenId) external onlyRole(MINTER_ROLE);
function verifyCertificate(uint256 tokenId)
    external view returns (uint256 alertId, address issuer, uint64 issuedAt);
// safeTransferFrom kế thừa từ ERC721
```

Ràng buộc: chỉ mint khi alert tồn tại **và** `outcome == ConfirmedDepeg`; mỗi `alertId` tối đa 1 NFT.
Hai nghiệp vụ token cho rubric: **cấp phát** (`mintCertificate`) và **chuyển nhượng** (`safeTransferFrom`),
cộng **xác thực** (`verifyCertificate`) là ba.

### 3.3 Giao diện Python — T3 và T4 viết theo, không chờ Solidity

```python
# app/web3_client.py  (T3)
def send_tx(fn, *args, **kw) -> dict          # ký, gửi, chờ receipt, trả receipt
def call(fn, *args) -> Any                    # đọc view function

# app/rbac.py  (T4)
def has_role(address: str, role: str) -> bool # đọc hasRole() on-chain
def require_role(address: str, role: str)     # raise nếu không có

# app/ipfs.py  (T4)
def pin_file(path: str) -> str                # -> CID
def pin_json(obj: dict) -> str                # -> CID
def fetch(cid: str) -> bytes

# app/crypto.py  (T3)
def encrypt_bundle(data: bytes, rsa_pub) -> tuple[bytes, bytes, bytes]  # ct, wrapped_key, nonce
def decrypt_bundle(ct: bytes, wrapped_key: bytes, nonce: bytes, rsa_priv) -> bytes
```

---

## 4. Bảng phân công

| Người | Tên | Mục rubric | Việc chính | Tệp phụ trách |
|---|---|---|---|---|
| **T1** | Minh | **Mục 1 — Hợp đồng thông minh (10đ)** | `DepegRegistry.sol` đầy đủ; 6 ràng buộc §3.1; neo provenance; test; deploy Sepolia; viết mục "trình bày kỹ thuật ràng buộc" kèm ảnh tx revert | `contracts/DepegRegistry.sol`, `tests/test_contracts.py`, `scripts/compile.py`, `scripts/deploy.py` |
| **T2** | Bảo | **Mục 4 — NFT (10đ)** | `DepegEventCertificate.sol`; 3 nghiệp vụ token; kịch bản giao dịch demo; `sample_data/` 3 sự kiện × 3 định dạng — **`alerts.json` và 5 ảnh SHAP đã có sẵn trong repo, còn thiếu PDF**; **tạo khoá RPC mới + ví testnet**, giữ `.env` | `contracts/DepegEventCertificate.sol`, `scripts/seed_demo.py`, `scripts/interact.py`, `sample_data/`, `.env.example` |
| **T3** | Kiên | **Mục 2 — Web3.py / DApp (10đ)** | `send_tx`; 3 chức năng on-chain: `/publish` (ghi), `/alerts` (đọc), `/` (trạng thái + hộp minh bạch §7); AES-256-GCM + RSA-OAEP; tập chạy để lỗi tx khi demo ≤ 1 | `app/web3_client.py`, `app/routes.py`, `app/crypto.py`, `app/templates/*`, `scripts/gen_keys.py` |
| **T4** | Đức | **Mục 3 — IPFS + RBAC (10đ)** và **chủ trì Mục 5 (10đ)** | `pin_file`/`pin_json`/`fetch`; RBAC kiểm `hasRole` trước khi phục vụ/giải mã; demo upload + retrieve; tổng hợp báo cáo, slide, video có caption | `app/ipfs.py`, `app/rbac.py`, `docs/DEMO_SCRIPT.md`, `docs/REPORT_CHECKLIST.md` |

**Đã chuyển `sample_data/` từ T4 sang T2** so với bản đề xuất: T4 đang gánh mục 3 cộng chủ trì
mục 5 cộng video, mà mục 5 là 10 điểm hình thức, mất là mất oan. T2 đã cầm `seed_demo.py` nên
chuẩn bị dữ liệu mẫu là việc liền mạch.

Mục 5 là việc chung: **mỗi người viết 2–3 trang phần của mình**, T4 gom và chịu trách nhiệm
chính tả, caption, cỡ chữ (slide > 18pt, Word > 14pt), tương phản màu, phụ đề video.

---

## 5. Lộ trình

| Mốc | Việc | Ai |
|---|---|---|
| **14/11 tối** | Họp: chốt các câu hỏi §9 (tên đã điền ở §4) | cả nhóm |
| **15–17/11** | T1 + T2 viết **chữ ký hàm** và contract biên dịch được (logic có thể `revert("TODO")`). T3 + T4 dựng môi trường, viết hàm thuần Python chưa cần chuỗi | T1, T2 / T3, T4 |
| **18/11** | **ĐÓNG BĂNG GIAO DIỆN.** Chạy `compile.py`, push ABI vào `deployments/abi/`. Sau mốc này đổi chữ ký hàm phải báo cả nhóm | T1, T2 |
| **18–23/11** | Cài đặt đầy đủ từng phần; test cục bộ (`tests/test_contracts.py` chạy xanh) | cả 4, song song |
| **24/11** | Deploy Sepolia lần 1. Ghi địa chỉ + ABI vào `deployments/sepolia.json`. Chừa 1 ngày dự phòng deploy lại | T1 |
| **25–27/11** | Nối đầy đủ: upload `sample_data/` lên Pinata thật, chạy luồng end-to-end | cả 4 |
| **28–29/11** | Tập demo ít nhất 3 lượt, đếm số lỗi tx (mục tiêu ≤ 1). Chụp Etherscan, IPFS gateway, ảnh tx bị revert | cả 4 |
| **29/11–01/12** | Báo cáo Word, slide, quay video có phụ đề | T4 chủ trì |

**Chuỗi phụ thuộc — đọc kèm §0.3, đừng đọc bảng này một mình.** Thứ duy nhất cả nhóm thật sự
chờ là **ABI**, và ABI chỉ cần contract biên dịch được, không cần logic xong. Nên:
T1 → T3 (phần gọi hàm) và T2 (phần `linkCertificate`). **T4 không chờ T1**: `hasRole` là hàm
chuẩn OpenZeppelin, T4 chạy được ngay với ABI tối thiểu ở §0.3. Phần `app/crypto.py` (T3),
`app/ipfs.py` (T4) và `sample_data/` (T2) không phụ thuộc chuỗi, làm được từ hôm nay.
Mốc 18/11 là điểm cắt duy nhất — trễ mốc đó là trễ phần nối chuỗi của T2 và T3.
Và **không ai chờ Sepolia 24/11**: test cục bộ bằng `eth-tester` (§0.3).

---

## 6. Yêu cầu riêng cho demo — chốt ngay, đừng để 26/11 mới phát hiện

`attestOutcome` có ràng buộc `block.timestamp >= predTs + horizonH giờ` (xem §3.1). **Nếu `seed_demo.py` tạo
cảnh báo với timestamp hiện tại thì đến lúc quay video vẫn chưa hết 24h và không demo được bước
xác minh.**

Cách làm: dùng **onset lịch sử thật** từ ba sự kiện của repo ML, điều kiện hết horizon thoả ngay:

| Sự kiện | Coin | Onset | Thư mục `sample_data/` |
|---|---|---|---|
| Terra | UST | 05/2022 | `terra_2022_05/` |
| SVB | USDC | 03/2023 | `svb_2023_03/` |
| USDe | USDe | 10/2025 | `usde_2025_10/` |

Hình SHAP **đã được chép vào repo này** ở `sample_data/shap/` (5 ảnh, ~110 KB mỗi ảnh). Trường
`shapFigure` trong `alerts.json` trỏ sẵn vào đó, nên ai clone repo về là có hình, không cần
repo ML. 9 trong 14 dòng có `shapFigure = null` vì bên ML chỉ vẽ waterfall ở mốc −1h và −6h —
các dòng đó gói bằng chứng chỉ có PDF + JSON.

Mỗi thư mục đủ **3 định dạng** theo yêu cầu mục 3 của rubric:
`audit_report.pdf` (phiếu kết quả sự kiện) + `shap_local.png` (copy từ `sample_data/shap/`) + `alert_metadata.json` (coin, `predTs`, horizon, `scoreE9`, `thetaE9`, `devSignedBps`, `realizedDevBps`, CID của PDF và PNG, hai hash provenance). Nguồn số: `sample_data/alerts.json` đã xuất 14 dòng cảnh báo từ repo ML — **T2 chia theo thư mục sự kiện và tạo `audit_report.pdf` cho từng sự kiện; hiện repo ML không có PDF nào, phải tự sinh từ `research/post_freeze/BAO_CAO_HAU_KIEM_2026-11-14.md`.**

Trong video nên demo **cả một ca `NoDepeg`** — không chỉ ca thành công. Nó cho thấy hệ thống ghi
nhận cả cảnh báo sai, và khớp với phần báo cáo về tỉ lệ báo giả. **Không cần dựng dữ liệu giả:**
hai dòng có thật cho nhánh này là Terra ô `down_6h` tại −24h và −12h (`localId` 7 và 8 trong
`sample_data/alerts.json`) — mô hình báo nhưng độ lệch thực trong 6 giờ sau đó chỉ −51 và −55 bps,
chưa tới ngưỡng −100 bps, nên `attestOutcome` trả về `NoDepeg`.

Số dòng có cảnh báo ở FPR 1% chỉ **14 dòng**: Terra 10, SVB 4, **USDe 0**. Thư mục
`usde_2025_10/` vì thế không có cảnh báo nào để công bố — giữ nó làm ca minh hoạ "mô hình trượt",
đừng hạ ngưỡng để tạo cảnh báo cho đẹp.

---

## 7. Số liệu từ repo ML dùng trên giao diện

Hộp "Minh bạch học thuật" ở trang chủ (`/`), đọc provenance trực tiếp từ contract:

| Trường | Giá trị | Nguồn |
|---|---|---|
| `code_tree_sha256` | `faa404cf234a0ab10f09bf5cd4697cbebc60becee621a164348d44f000d5f7d1` | `run_identity()` của run1 |
| `xy_sha256` | `6fb1e45fe4d17f7be55d6d9ce78cc90fe30a91b5f8dc6c63e68839b8c6f2a396` | dấu GOLD, `data/GOLD_V1_APPROVED.md` |
| Tag đóng băng | `freeze-ai-ml-2026-11-24` | repo `depegguard-ml` |
| Luật nền | M0_dir, F1 = 0,321 (down 24h) / 0,173 (down 6h), 5coin | Phụ lục D1 |
| FPR thực đo (LOEO, vùng sự kiện) | 2,08% (M0_dir) – 4,85% (M2) | Phụ lục C1 |
| Cảnh báo giả (walk-forward, 5coin) | M0 17–20, M0_dir 30–33, M2 11–27 giờ/tháng/coin; FPR thực 1,9–4,8% | hậu kiểm 14/11 |
| Giới hạn mẫu | 8 cụm sự kiện ở `all`, 4 ở 5coin | bảng điểm |
| Ca không bắt được | **USDe: không báo ở FPR 1% tại mọi mốc từ −24h đến −1h** | hậu kiểm 14/11 §2 |

Hai dòng cuối là bắt buộc. Một hệ cảnh báo tự hiện giới hạn mẫu và ca nó trượt thì thuyết phục
hơn nhiều so với một hệ chỉ hiện điểm số đẹp — và nó nhất quán với 14 kết luận trong bảng điểm
giả thuyết, nơi chỉ 1/14 hàng là ỦNG HỘ.

**Không** quảng cáo DApp là "dự báo depeg chính xác". Câu đúng: *sổ cảnh báo có kiểm chứng, ghi
lại cả cảnh báo đúng lẫn sai, neo vào mã nguồn và dữ liệu đã đóng băng*.

---

## 8. Ràng buộc an toàn

- Không commit `.env`, khoá riêng, JWT Pinata. Thư mục `keys/` nằm ngoài Git (kiểm `.gitignore`).
- **Khoá RPC cũ đã lộ trong chat — T2 tạo khoá mới trước khi deploy.**
- Ví testnet riêng cho dự án, tuyệt đối không dùng ví cá nhân có tài sản thật.
- Repo `depegguard-ml` đã đóng băng (`freeze-ai-ml-2026-11-24`): DApp **chỉ đọc**, không sửa.
- Mọi bí mật nằm ngoài storage hợp đồng (§2.2).

---

## 9. Còn phải chốt trong họp

1. Điền tên 4 thành viên vào §4.
2. Nhà cung cấp RPC Sepolia (sau khi T2 tạo khoá mới): Alchemy / Infura / khác?
3. Pinata hay dịch vụ IPFS khác? Ai giữ JWT?
4. Ai quay video, ngày trình bày, định dạng nộp.
5. Xác nhận mốc **18/11 đóng băng giao diện** — nếu nhóm thấy gấp thì dời, nhưng phải dời cả
   chuỗi phía sau và nói rõ hôm nay.

---

## 10. Đối chiếu rubric

| Mục | Điểm | Yêu cầu | Đáp ứng | Người |
|---|---|---|---|---|
| 1 | 10 | ≥ 3 nghiệp vụ; ≥ 2 ràng buộc (trình bày kỹ thuật); test testnet | 4 nghiệp vụ, **6 ràng buộc** (§3.1), Sepolia | T1 |
| 2 | 10 | ≥ 3 chức năng on-chain; ≤ 1 lỗi tx; mã hoá RSA/AES | `/publish`, `/alerts`, `/`; AES-256-GCM + RSA-OAEP | T3 |
| 3 | 10 | ≥ 3 loại dữ liệu; upload + retrieve; RBAC | PDF + PNG + JSON × 3 sự kiện; `hasRole` gate off-chain | T4 |
| 4 | 10 | ≥ 1 token/NFT; ≥ 2 nghiệp vụ; demo giao dịch | ERC-721, 3 nghiệp vụ (mint / transfer / verify) | T2 |
| 5 | 10 | Chính tả, caption, chữ viết tắt, tài liệu tham khảo, cỡ chữ, tương phản, video có phụ đề | §5 mốc 29/11–01/12 | T4 chủ trì |
