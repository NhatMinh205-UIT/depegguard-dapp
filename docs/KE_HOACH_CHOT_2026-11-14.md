# Kế hoạch chốt — Smart Contract + Web3 + DApp (Alert Registry)

**Lập:** 14/11/2026 · **Repo:** `depegguard-dapp` · **Nền:** commit `3376df2` "Initial skeleton"
**Thay thế:** `PHAN_CONG_4_NGUOI_2026-11-14.md` (giữ lại làm bản đề xuất gốc)
**Hạn nộp báo cáo:** ≈ 01/12/2026 · **Rubric:** 5 mục × 10 điểm

> Bản này gộp hai lộ trình đã bàn, giữ phần khung Flask hiện có và sửa ba điểm kỹ thuật sai
> ở phương án Alert Registry mở rộng (xem §2). Phần còn để trống: tên 4 thành viên (§4) và
> các câu hỏi ở §9.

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

struct Alert {
    string    coin;           // "DAI" | "USDC" | "USDT" | "USDe" | "UST"
    uint64    onsetTs;        // thời điểm dự báo (unix)
    uint8     horizonH;       // 1 | 6 | 24
    Direction dir;
    uint16    probBps;        // 0..10000
    int32     devSignedBps;   // độ lệch giá có dấu LÚC cảnh báo (ghi nhận, không dùng làm điều kiện)
    string    evidenceCid;    // CID gói bằng chứng trên IPFS
    Outcome   outcome;
    int32     realizedDevBps; // điền khi attest
    address   publisher;
    bool      exists;
}

function publishAlert(
    string calldata coin, uint64 onsetTs, uint8 horizonH, Direction dir,
    uint16 probBps, int32 devSignedBps, string calldata evidenceCid
) external onlyRole(PUBLISHER_ROLE) returns (uint256 alertId);

function attestOutcome(uint256 alertId, int32 realizedDevBps) external onlyRole(VERIFIER_ROLE);

function getAlert(uint256 alertId)       external view returns (Alert memory);
function getAlertsByCoin(string calldata coin) external view returns (uint256[] memory);

// Neo provenance nghiên cứu (xem §7)
function setProvenance(bytes32 codeTreeSha256, bytes32 xySha256) external onlyRole(DEFAULT_ADMIN_ROLE);
function getProvenance() external view returns (bytes32, bytes32);

event AlertPublished(uint256 indexed alertId, string indexed coin, uint8 horizonH, uint16 probBps, string evidenceCid);
event OutcomeAttested(uint256 indexed alertId, Outcome outcome, int32 realizedDevBps);
```

**Sáu ràng buộc** (rubric yêu cầu ≥ 2 và nhắc riêng "trình bày kỹ thuật thực hiện" — chụp code + ảnh tx bị revert):

| # | Ràng buộc | Vị trí |
|---|---|---|
| 1 | `onlyRole(PUBLISHER_ROLE)` / `onlyRole(VERIFIER_ROLE)` | cả hai hàm ghi |
| 2 | `require(probBps <= 10000)` | `publishAlert` |
| 3 | `require(horizonH == 1 \|\| horizonH == 6 \|\| horizonH == 24)` | `publishAlert` |
| 4 | coin thuộc danh sách 5 coin hợp lệ | `publishAlert` |
| 5 | chống trùng: `require(!_seen[keccak256(coin, onsetTs, horizonH, dir)])` | `publishAlert` |
| 6 | `require(block.timestamp >= onsetTs + horizonH * 1 hours)` — không xác minh trước khi hết horizon | `attestOutcome` |

Chấm kết quả trong `attestOutcome`:

```solidity
outcome = (dir == Direction.Down)
    ? (realizedDevBps <= -int32(uint32(DEPEG_THRESHOLD_BPS)) ? Outcome.ConfirmedDepeg : Outcome.NoDepeg)
    : (realizedDevBps >=  int32(uint32(DEPEG_THRESHOLD_BPS)) ? Outcome.ConfirmedDepeg : Outcome.NoDepeg);
```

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
| **T1** | _(điền)_ | **Mục 1 — Hợp đồng thông minh (10đ)** | `DepegRegistry.sol` đầy đủ; 6 ràng buộc §3.1; neo provenance; test; deploy Sepolia; viết mục "trình bày kỹ thuật ràng buộc" kèm ảnh tx revert | `contracts/DepegRegistry.sol`, `tests/test_contracts.py`, `scripts/compile.py`, `scripts/deploy.py` |
| **T2** | _(điền)_ | **Mục 4 — NFT (10đ)** | `DepegEventCertificate.sol`; 3 nghiệp vụ token; kịch bản giao dịch demo; `sample_data/` 3 sự kiện × 3 định dạng; **tạo khoá RPC mới + ví testnet**, giữ `.env` | `contracts/DepegEventCertificate.sol`, `scripts/seed_demo.py`, `scripts/interact.py`, `sample_data/`, `.env.example` |
| **T3** | _(điền)_ | **Mục 2 — Web3.py / DApp (10đ)** | `send_tx`; 3 chức năng on-chain: `/publish` (ghi), `/alerts` (đọc), `/` (trạng thái + hộp minh bạch §7); AES-256-GCM + RSA-OAEP; tập chạy để lỗi tx khi demo ≤ 1 | `app/web3_client.py`, `app/routes.py`, `app/crypto.py`, `app/templates/*`, `scripts/gen_keys.py` |
| **T4** | _(điền)_ | **Mục 3 — IPFS + RBAC (10đ)** và **chủ trì Mục 5 (10đ)** | `pin_file`/`pin_json`/`fetch`; RBAC kiểm `hasRole` trước khi phục vụ/giải mã; demo upload + retrieve; tổng hợp báo cáo, slide, video có caption | `app/ipfs.py`, `app/rbac.py`, `docs/DEMO_SCRIPT.md`, `docs/REPORT_CHECKLIST.md` |

**Đã chuyển `sample_data/` từ T4 sang T2** so với bản đề xuất: T4 đang gánh mục 3 cộng chủ trì
mục 5 cộng video, mà mục 5 là 10 điểm hình thức, mất là mất oan. T2 đã cầm `seed_demo.py` nên
chuẩn bị dữ liệu mẫu là việc liền mạch.

Mục 5 là việc chung: **mỗi người viết 2–3 trang phần của mình**, T4 gom và chịu trách nhiệm
chính tả, caption, cỡ chữ (slide > 18pt, Word > 14pt), tương phản màu, phụ đề video.

---

## 5. Lộ trình

| Mốc | Việc | Ai |
|---|---|---|
| **14/11 tối** | Họp: điền tên vào §4, chốt các câu hỏi §9 | cả nhóm |
| **15–17/11** | T1 + T2 viết **chữ ký hàm** và contract biên dịch được (logic có thể `revert("TODO")`). T3 + T4 dựng môi trường, viết hàm thuần Python chưa cần chuỗi | T1, T2 / T3, T4 |
| **18/11** | **ĐÓNG BĂNG GIAO DIỆN.** Chạy `compile.py`, push ABI vào `deployments/abi/`. Sau mốc này đổi chữ ký hàm phải báo cả nhóm | T1, T2 |
| **18–23/11** | Cài đặt đầy đủ từng phần; test cục bộ (`tests/test_contracts.py` chạy xanh) | cả 4, song song |
| **24/11** | Deploy Sepolia lần 1. Ghi địa chỉ + ABI vào `deployments/sepolia.json`. Chừa 1 ngày dự phòng deploy lại | T1 |
| **25–27/11** | Nối đầy đủ: upload `sample_data/` lên Pinata thật, chạy luồng end-to-end | cả 4 |
| **28–29/11** | Tập demo ít nhất 3 lượt, đếm số lỗi tx (mục tiêu ≤ 1). Chụp Etherscan, IPFS gateway, ảnh tx bị revert | cả 4 |
| **29/11–01/12** | Báo cáo Word, slide, quay video có phụ đề | T4 chủ trì |

**Chuỗi phụ thuộc:** T1 (chữ ký hàm) → T3 (gọi hàm) và T4 (RBAC dùng `hasRole`);
T2 (NFT) phụ thuộc T1 ở `linkCertificate(alertId, tokenId)` và ở `outcome == ConfirmedDepeg`.
Mốc 18/11 là điểm cắt duy nhất của chuỗi này — trễ mốc đó là trễ cả nhóm.

---

## 6. Yêu cầu riêng cho demo — chốt ngay, đừng để 26/11 mới phát hiện

`attestOutcome` có ràng buộc `block.timestamp >= onsetTs + horizonH giờ`. **Nếu `seed_demo.py` tạo
cảnh báo với timestamp hiện tại thì đến lúc quay video vẫn chưa hết 24h và không demo được bước
xác minh.**

Cách làm: dùng **onset lịch sử thật** từ ba sự kiện của repo ML, điều kiện hết horizon thoả ngay:

| Sự kiện | Coin | Onset | Thư mục `sample_data/` |
|---|---|---|---|
| Terra | UST | 05/2022 | `terra_2022_05/` |
| SVB | USDC | 03/2023 | `svb_2023_03/` |
| USDe | USDe | 10/2025 | `usde_2025_10/` |

Mỗi thư mục đủ **3 định dạng** theo yêu cầu mục 3 của rubric:
`audit_report.pdf` (phiếu kết quả sự kiện) + `shap_local.png` (lấy từ `depegguard-ml/docs/figures/post_freeze_local_shap_*.png`) + `alert_metadata.json` (coin, onset, horizon, probBps, devSignedBps, CID của PDF và PNG, hai hash provenance).

Trong video nên demo **cả một ca `NoDepeg`** — không chỉ ca thành công. Nó cho thấy hệ thống ghi
nhận cả cảnh báo sai, và khớp với phần báo cáo về tỉ lệ báo giả.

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
| Cảnh báo giả (walk-forward) | 19–33 giờ/tháng/coin; FPR thực 1,9–4,8% | hậu kiểm 14/11 |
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
