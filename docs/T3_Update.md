# T3 (Kiên): chuẩn bị theo nhận xét của thầy

> **Tài liệu hỗ trợ (29/11/2026).** Nội dung đã được kế thừa vào `docs/KE_HOACH_CHOT_2026-11-14.md` (§D, §H, §I, §J, §M.2). Trạng thái và quyết định thiết kế tin tệp đó.

**Lập:** 26/11/2026 · **Nhánh:** `t3-web3-dapp`
**Nguồn nhận xét:** buổi thầy nhận xét đề Bài tập 01 (SSI) của nhóm khác. Các câu dưới đây là những ý **có thể bị hỏi lại** ở đề của mình.

Mỗi mục ghi rõ **thầy nhận xét gì**, **mình đã làm gì**, và **trả lời thế nào**.

---

## 0. Bảng tổng

| # | Nhận xét của thầy | Việc T3 đã làm | Trạng thái | Xem ở |
|---|---|---|---|---|
| 1 | "Có mã hoá địa chỉ không (có quy luật gì không)? Kỹ thuật mã hoá đối xứng?" | Soạn câu trả lời | ✅ | §1 |
| 2 | "Frontend có dashboard", "Demo nên có dashboard" | Trang Tổng quan thành dashboard: hoạt động gần đây, thông tin contract | ✅ | §2, web `/` |
| 3 | "Hồ sơ định danh" | Trang **Vai trò & hồ sơ ví**: tra cứu một ví giữ role gì | ✅ | §3, web `/roles` |
| 4 | "3 role thì liên kết như thế nào (các role đó có đăng ký tài khoản không)?" | Trang `/roles` hiện ai đang giữ role (dựng từ event on-chain) và quy trình cấp role | ✅ | §3 |
| 5 | "Tạo, cấp quyền role như thế nào, dùng kỹ thuật nào? (bảng ma trận phân quyền)" | Ma trận phân quyền (có trên web và ở đây) + giải thích kỹ thuật | 🟡 Bản nháp, chờ T1 và T4 xác nhận | §4, web `/roles` |
| 6 | "Dùng sơ đồ để minh hoạ luồng hệ thống (sơ đồ tuần tự)", "phân quyền nghiệp vụ, quy trình nghiệp vụ" | 3 sơ đồ tuần tự + 1 sơ đồ trạng thái (Mermaid) | ✅ Gửi T4 đưa vào báo cáo | §5 |
| 7 | "Mỗi smart contract làm sao kết nối với nhau được (phải có 1 nơi, giao thức, server, trigger), ít nhất phải có giao thức" | Phân tích hiện trạng + tin nhắn hỏi T1, T2 | ❌ Chưa chốt | §6 |
| 8 | "Kiểm thử E2E trên Sepolia" | Đã chạy publish + attest thật; phần còn lại chờ NFT và IPFS | 🟡 Một phần | §7 |
| 9 | "Thầy nhắc đến có sử dụng framework không" | Liệt kê framework phần T3 và lý do | ✅ | §8 |

---

## 1. Mã hoá địa chỉ và mã hoá đối xứng

> **Thầy nhận xét:** "có mã hoá địa chỉ không (có quy luật gì không) (kĩ thuật mã hoá đối xứng?)"

### Trả lời ngắn (nói miệng khoảng 30 giây)

> Địa chỉ ví **không mã hoá**, vì nó là định danh công khai: mọi giao dịch trên Ethereum đều lộ địa chỉ người gửi, và hệ thống cần ai cũng thấy ví nào đã công bố cảnh báo để chịu trách nhiệm. Địa chỉ có **quy luật**: là 20 byte cuối của keccak256(khoá công khai), viết hoa/thường theo chuẩn **EIP-55** để phát hiện gõ sai. Thứ mình mã hoá là **gói bằng chứng** (PDF, ảnh SHAP), theo kiểu **lai**: **AES-256-GCM là mã hoá đối xứng** cho dữ liệu, còn khoá AES được bọc bằng **RSA-OAEP, mã hoá bất đối xứng**, để chỉ ví verifier mở được.

### 1.1 Địa chỉ ví sinh ra theo quy luật nào

```
khoá riêng (32 byte ngẫu nhiên)
   │  nhân điểm trên đường cong secp256k1 (một chiều)
   ▼
khoá công khai (64 byte)
   │  keccak256, lấy 20 byte cuối
   ▼
địa chỉ: 0x + 40 ký tự hex   (vd 0x89df29f7b590ae44756a0d46499425aea7a9ee3c)
   │  EIP-55: viết hoa chữ cái thứ i nếu nibble thứ i của keccak256(địa chỉ chữ thường) ≥ 8
   ▼
0x89dF29F7b590Ae44756a0d46499425aea7a9Ee3C   (ví publisher của nhóm)
```

Ví dụ EIP-55 với ví publisher: keccak256 của `89df29f7…` bắt đầu bằng `d21e…`. Ký tự thứ 3 là `d`, nibble tương ứng là `1` (< 8) nên giữ chữ thường. Ký tự thứ 4 là `f`, nibble là `e` (≥ 8) nên viết hoa thành `F`. Gõ sai một ký tự thì kiểu hoa/thường không còn khớp, và ví hay thư viện báo lỗi.

Các tính chất cần nói:
- **Một chiều:** từ địa chỉ không suy ra được khoá riêng.
- **Không cần đăng ký:** ai sinh được khoá thì có địa chỉ (xem §3).
- **Đây là băm, không phải mã hoá:** không có khoá để "giải mã" địa chỉ.

### 1.2 Băm khác mã hoá (hệ thống dùng cả hai)

| | Băm (hash) | Mã hoá (encryption) |
|---|---|---|
| Chiều | Một chiều, không lấy lại dữ liệu gốc | Hai chiều, có khoá thì giải được |
| Trong hệ thống | keccak256: địa chỉ ví, mã role (`keccak256("PUBLISHER_ROLE")`), chống trùng cảnh báo. sha256: `codeTreeSha256`, `xySha256`, `sha256Enc` trong manifest | AES-256-GCM cho tệp bằng chứng, RSA-OAEP cho khoá AES |
| Mục đích | Định danh, kiểm toàn vẹn | Giữ bí mật |

Ngoài ra còn **chữ ký số ECDSA (secp256k1)**: mỗi giao dịch DApp gửi đều được ký bằng khoá riêng, để contract biết `msg.sender` là ai. Chữ ký số **không phải mã hoá**: nó chứng minh danh tính, không giấu dữ liệu.

### 1.3 Mã hoá trong hệ thống: lai đối xứng + bất đối xứng

| Bước | Kỹ thuật | Loại | Code |
|---|---|---|---|
| 1. Sinh khoá dữ liệu | 32 byte ngẫu nhiên từ CSPRNG của hệ điều hành, **mỗi cảnh báo một khoá** | — | `crypto.generate_aes_key` |
| 2. Mã hoá tệp | **AES-256-GCM**, nonce 12 byte ngẫu nhiên mỗi tệp, tệp `.enc` = `nonce ‖ ciphertext ‖ tag 16 byte` | **Đối xứng** (cùng một khoá để mã và giải) | `crypto.encrypt_bytes` |
| 3. Bọc khoá | **RSA-OAEP (SHA-256)**, khoá RSA-3072 của verifier, lưu base64 ở `manifest.json → wrappedKeys` | **Bất đối xứng** (khoá công khai để mã, khoá riêng để giải) | `crypto.wrap_key` |
| 4. Mở | Kiểm `hasRole(VERIFIER_ROLE)` (T4), rồi RSA mở khoá AES, rồi AES-GCM giải và kiểm tag | — | `crypto.decrypt_alert_file` |

**Vì sao dùng lai mà không chỉ một loại:**
- **Chỉ AES:** nhanh, nhưng phải gửi khoá cho verifier bằng cách nào? Gửi kèm thì lộ.
- **Chỉ RSA:** mỗi lần chỉ mã hoá được vài trăm byte và chậm, không mã hoá trực tiếp PDF hay PNG được.
- **Lai:** AES mã dữ liệu lớn, RSA chỉ mã khoá AES (32 byte). Thêm người nhận thì chỉ cần thêm một khoá bọc vào `wrappedKeys`, không phải mã hoá lại tệp.

**Vì sao chọn GCM:** GCM vừa mã hoá vừa **xác thực**. Sửa 1 byte trong tệp thì tag không khớp và giải mã báo lỗi. Có test cho trường hợp sửa nonce, ciphertext và tag (`tests/test_crypto.py`).

### 1.4 Cái gì mã hoá, cái gì công khai

| Dữ liệu | Ở đâu | Mã hoá? | Lý do |
|---|---|---|---|
| Địa chỉ ví, coin, `predTs`, điểm, ngưỡng, kết quả | On-chain | **Không** | Đây là phần "có kiểm chứng": ai cũng phải đọc được |
| `manifest.json` (sha256 từng tệp, CID, `wrappedKeys`) | IPFS | **Không** | Người ngoài cần nó để kiểm hash |
| `audit_report.pdf`, ảnh SHAP, `shap_top10.json` | IPFS | **Có** | Nội tại của mô hình: đặc trưng nào đẩy điểm lên |
| Khoá riêng ví, khoá riêng RSA, khoá API RPC | `.env`, `keys/` trên máy | Không đưa đi đâu | Ngoài Git, không đưa lên chuỗi |

**Vì sao không đặt bí mật lên chuỗi:** storage của contract **ai cũng đọc được**, kể cả biến `private` (đọc bằng `eth_getStorageAt`). `private` chỉ chặn **contract khác** đọc, không chặn **người** đọc.

---

## 2. Dashboard

> **Thầy nhận xét:** "Frontend có dashboard", "DEMO nên có dashboard"

Trang `/` (Tổng quan) đọc **trực tiếp từ Sepolia**:

| Khối | Nội dung | Lấy từ |
|---|---|---|
| 4 thẻ số liệu | Tổng cảnh báo, chờ xác minh, ConfirmedDepeg, NoDepeg (kèm % báo sai) | `getAlertsByCoin` → `getAlert` |
| Kết quả | Thanh tỉ lệ + giải thích từng loại kết quả | như trên |
| Theo coin | Số cảnh báo của 5 coin | như trên |
| **Hoạt động gần đây** | Công bố / xác minh mới nhất: thời gian, block, cảnh báo, **link Etherscan** | event `AlertPublished`, `OutcomeAttested` |
| **Hợp đồng** | Địa chỉ contract, mạng, block deploy, số event và giao dịch | `chain_log.scan` |
| Minh bạch học thuật | Hai băm provenance + giới hạn của mô hình | `getProvenance` |

Huy hiệu trên header cho biết web đang đọc **On-chain · Sepolia** hay dữ liệu mẫu.

**Kỹ thuật đọc event:** Alchemy gói miễn phí chỉ cho `eth_getLogs` quét **10 block** mỗi lần (đo thật 25/11). Vì vậy riêng việc đọc lịch sử event đi qua RPC công khai `publicnode` (50.000 block một lần, chỉ đọc, không có khoá đi qua). Kết quả được cache, lần sau chỉ quét phần mới (`app/chain_log.py`).

---

## 3. Hồ sơ định danh và liên kết các role

> **Thầy nhận xét:** "Hồ sơ định danh" · "Ví dụ 3 role thì cách liên kết như thế nào (các role đó có đăng ký tài khoản không)"

### Trả lời ngắn

> Hệ thống **không có đăng ký tài khoản**. Định danh là **địa chỉ ví**. Role là quyền gắn với địa chỉ, lưu trong contract: ví deployer tự nhận ADMIN khi deploy, rồi ADMIN gọi `grantRole(role, địa_chỉ)` để cấp PUBLISHER, VERIFIER. Ai cũng kiểm được một ví giữ role gì bằng `hasRole`, và web có trang **Vai trò** để tra cứu.

### Trang `/roles` (Vai trò & hồ sơ ví)

| Khối | Làm gì |
|---|---|
| Tra cứu một ví | Nhập địa chỉ, web gọi `hasRole` cho từng role, hiện ✓ hoặc — |
| Ví DApp đang dùng để ký | 2 ví trong `.env` (chỉ hiện địa chỉ) và role của từng ví |
| Các role và ai đang giữ | Mã role, quyền, role quản lý (`getRoleAdmin`), **ai đang giữ**, cấp ở block nào |
| Ma trận phân quyền | Xem §4 |
| Một ví nhận role thế nào | 4 bước: tạo ví → gửi địa chỉ → ADMIN `grantRole` → contract kiểm `onlyRole` |

**"Ai đang giữ role" lấy ở đâu:** OpenZeppelin `AccessControl` **không lưu danh sách** người giữ role, chỉ trả lời có hay không. Web dựng lại danh sách từ event `RoleGranted` / `RoleRevoked`.

### Người giữ role thật trên Sepolia (đọc ngày 26/11)

| Role | Ví | Cấp ở block |
|---|---|---|
| DEFAULT_ADMIN_ROLE | `0xD027…4e88` (ví deployer của T1) | 12201780 (lúc deploy) |
| PUBLISHER_ROLE | `0x89dF29F7b590Ae44756a0d46499425aea7a9Ee3C` (T3) | 12201782 |
| VERIFIER_ROLE | `0x6A5F0F8f88FD281083a45623F2dD4879782fEc4b` (T3) | 12201783 |

---

## 4. Tạo, cấp quyền role và ma trận phân quyền

> **Thầy nhận xét:** "tạo quyền role như thế nào, cấp quyền role như thế nào dùng kĩ thuật nào? (bảng ma trận phân quyền)" · "phân quyền nghiệp vụ"

**Bản nháp, cần T1 (contract) và T4 (RBAC) xác nhận.** Bảng này cũng hiện trên web `/roles`, lấy từ `app/roles.py`.

### 4.1 Kỹ thuật: OpenZeppelin `AccessControl` (contract của T1)

| Câu hỏi | Trả lời |
|---|---|
| Role là gì trong code | Một số `bytes32`: `PUBLISHER_ROLE = keccak256("PUBLISHER_ROLE")`. ADMIN là `0x00…00` |
| Lưu ở đâu | `mapping(bytes32 role => mapping(address => bool))` trong storage của contract |
| Tạo role | Khai báo hằng `bytes32`, không cần giao dịch nào |
| Cấp role | `grantRole(role, địa_chỉ)`: chỉ ví giữ **role quản lý** của role đó gọi được (`getRoleAdmin` = `DEFAULT_ADMIN_ROLE`). Phát event `RoleGranted` |
| Thu hồi | `revokeRole`, hoặc chủ ví tự bỏ bằng `renounceRole`. Phát `RoleRevoked` |
| Chặn | Modifier `onlyRole(PUBLISHER_ROLE)` trên hàm. Thiếu role thì revert `AccessControlUnauthorizedAccount(ví, role)` |
| Off-chain | `app/rbac.py` (T4) gọi `hasRole` **trước khi** giải mã gói bằng chứng. On-chain là nguồn sự thật, off-chain là cổng chặn dữ liệu |

### 4.2 Ma trận phân quyền

| Chức năng | Thực thi ở | ADMIN | PUBLISHER | VERIFIER | MINTER | Không role |
|---|---|:---:|:---:|:---:|:---:|:---:|
| `publishAlert`: công bố cảnh báo | On-chain, Registry | | ✓ | | | |
| `attestOutcome`: xác minh kết quả | On-chain, Registry | | | ✓ | | |
| `setProvenance`: neo băm mã và dữ liệu | On-chain, Registry | ✓ | | | | |
| `grantRole` / `revokeRole` | On-chain, Registry | ✓ | | | | |
| `mintCertificate` / `linkCertificate`: cấp NFT | On-chain, Certificate (T2) | | | | ✓ | |
| `getAlert`, `getAlertsByCoin`, `getProvenance`, `hasRole`: đọc | On-chain, view | ✓ | ✓ | ✓ | ✓ | ✓ |
| Xem web (Tổng quan, Cảnh báo, Vai trò) | DApp | ✓ | ✓ | ✓ | ✓ | ✓ |
| Giải mã gói bằng chứng | Off-chain, `rbac.py` | | | ✓ | | |

**Phân quyền nghiệp vụ** (vì sao tách role): người **công bố** cảnh báo không được tự **xác minh** cảnh báo của mình, giống nguyên tắc tách quyền lập và duyệt. Vì vậy PUBLISHER và VERIFIER là 2 role riêng, cấp cho 2 ví khác nhau.

Cần T1 xác nhận: ADMIN có tự cấp cho mình PUBLISHER hoặc VERIFIER không. Contract cho phép, nhưng nhóm nên ghi rõ là **không làm**, để giữ nguyên tắc tách quyền.

---

## 5. Sơ đồ tuần tự và quy trình nghiệp vụ

> **Thầy nhận xét:** "Dùng sơ đồ để minh hoạ luồng hệ thống (sơ đồ tuần tự)" · "quy trình nghiệp vụ business"

Các sơ đồ viết bằng Mermaid: GitHub tự vẽ khi mở tệp này. Muốn lấy ảnh cho báo cáo thì dán vào https://mermaid.live rồi xuất PNG hoặc SVG.

### 5.1 Công bố cảnh báo

```mermaid
sequenceDiagram
    autonumber
    actor P as Người vận hành (ví PUBLISHER)
    participant W as DApp Flask (T3)
    participant C as crypto.py (T3)
    participant I as IPFS / Pinata (T4)
    participant R as DepegRegistry (Sepolia, T1)

    P->>W: Chọn dòng cảnh báo, bấm "Gửi giao dịch"
    W->>W: Kiểm phía app: coin, horizon, score ≥ θ, có CID
    W->>C: Mã hoá PDF / SHAP (AES-256-GCM), bọc khoá (RSA-OAEP)
    C-->>W: Tệp .enc + manifest.json (wrappedKeys)
    W->>I: pin_file(.enc), pin_json(manifest)
    I-->>W: evidenceCid
    W->>R: eth_call publishAlert(...) (chạy thử, không tốn gas)
    R-->>W: OK hoặc lý do revert
    W->>R: Ký ECDSA + gửi publishAlert(...)
    R->>R: onlyRole(PUBLISHER), kiểm điểm, horizon, coin, chống trùng
    R-->>W: Biên nhận + event AlertPublished(alertId)
    W-->>P: alertId + link Etherscan
```

### 5.2 Xác minh và cấp NFT

```mermaid
sequenceDiagram
    autonumber
    actor V as Ví VERIFIER
    participant W as DApp Flask (T3)
    participant R as DepegRegistry (T1)
    participant N as DepegEventCertificate (T2)

    V->>W: Bấm "Xác minh" (realizedDevBps điền sẵn từ alerts.json)
    W->>R: attestOutcome(alertId, realizedDevBps)
    R->>R: onlyRole(VERIFIER), hết horizon chưa, chấm theo ngưỡng 100 bps
    R-->>W: event OutcomeAttested(ConfirmedDepeg hoặc NoDepeg)
    alt ConfirmedDepeg
        Note over W,N: CHƯA CHỐT ai kích hoạt bước này (xem §6)
        W->>N: mintCertificate(to, alertId, tokenURI) (ví MINTER)
        N->>R: getAlert(alertId): kiểm exists và outcome == ConfirmedDepeg
        N-->>W: tokenId
        W->>N: linkCertificate(alertId, tokenId)
    else NoDepeg
        W-->>V: Ghi nhận cảnh báo sai, không cấp NFT
    end
```

### 5.3 Mở gói bằng chứng (RBAC)

```mermaid
sequenceDiagram
    autonumber
    actor U as Người xem (một ví bất kỳ)
    participant W as DApp Flask
    participant B as rbac.py (T4)
    participant R as DepegRegistry
    participant I as IPFS
    participant C as crypto.py (T3)

    U->>W: Mở bằng chứng của cảnh báo #id
    W->>B: require_role(ví, VERIFIER_ROLE)
    B->>R: hasRole(VERIFIER_ROLE, ví)
    alt Không có role
        R-->>B: false
        B-->>U: 403: không có quyền
    else Có role
        R-->>B: true
        W->>I: fetch(manifest), fetch(tệp .enc)
        W->>C: decrypt_alert_file(.enc, wrappedKeys, khoá riêng RSA)
        C-->>U: PDF / ảnh SHAP đã giải mã
    end
```

### 5.4 Quy trình nghiệp vụ: trạng thái một cảnh báo

```mermaid
stateDiagram-v2
    [*] --> Pending: publishAlert (PUBLISHER)
    Pending --> ConfirmedDepeg: attestOutcome, lệch thực chạm ±100 bps (VERIFIER)
    Pending --> NoDepeg: attestOutcome, lệch thực chưa tới 1% (VERIFIER)
    ConfirmedDepeg --> CoNFT: mintCertificate + linkCertificate (MINTER)
    NoDepeg --> [*]: cảnh báo sai, vẫn lưu công khai
    CoNFT --> [*]
```

Ràng buộc chuyển trạng thái do contract đảm bảo: chỉ attest khi còn `Pending` (không attest 2 lần), chỉ attest sau `predTs + horizonH`, chỉ mint NFT khi `ConfirmedDepeg`, mỗi cảnh báo tối đa 1 NFT.

---

## 6. Các smart contract kết nối với nhau thế nào

> **Thầy nhận xét:** "mỗi smart contract làm sao kết nối với nhau được (phải có 1 nơi, giao thức, server nào đó, trigger) ít nhất phải có giao thức"

### Hiện trạng

| Câu hỏi | Hiện tại |
|---|---|
| Có mấy contract | 2: `DepegRegistry` (T1) và `DepegEventCertificate` (T2) |
| **Giao thức** liên kết | Khoá chung là `alertId`. Certificate lưu `alertId` trong NFT, `linkCertificate(alertId, tokenId)` gắn hai bên |
| Certificate có **đọc** Registry không | **Chưa có.** Constructor của Certificate hiện không nhận địa chỉ Registry, nên chưa kiểm được `outcome == ConfirmedDepeg` |
| **Trigger:** ai gọi mint sau khi attest ra ConfirmedDepeg | **Chưa chốt** |

### Đề xuất để có câu trả lời đủ ý "giao thức + trigger"

1. **Giao thức (on-chain):** Certificate nhận địa chỉ Registry (constructor hoặc setter của ADMIN), rồi gọi qua interface `IDepegRegistry.getAlert(alertId)` để tự kiểm `exists` và `outcome == ConfirmedDepeg` trước khi mint. Đây là cách **contract gọi contract**, không cần server.
2. **Trigger (off-chain):** DApp (T3) nghe event `OutcomeAttested`. Kết quả là ConfirmedDepeg thì hiện nút "Cấp NFT", hoặc tự gọi `mintCertificate` bằng ví MINTER. "Nơi kết nối" chính là **event on-chain + DApp**.

### Tin nhắn hỏi T1 và T2

> Thầy hay hỏi "các contract kết nối với nhau bằng giao thức hay trigger gì". Mình cần chốt 2 điểm:
> 1. **Bảo:** Certificate đọc Registry thế nào? Đề xuất: constructor nhận `registry` address, `mintCertificate` gọi `IDepegRegistry(registry).getAlert(alertId)` để kiểm `outcome == ConfirmedDepeg`. Đổi constructor thì **Minh** sửa `deploy.py` theo.
> 2. **Ai gọi mint** sau khi attest ra ConfirmedDepeg? Mình đề xuất DApp (T3) hiện nút "Cấp NFT" khi thấy event `OutcomeAttested` = ConfirmedDepeg. Ví MINTER là ví nào?

---

## 7. Kiểm thử E2E trên Sepolia

> **Thầy nhận xét:** "Kiểm thử E2E trên sepolia"

| Bước E2E | Trạng thái | Bằng chứng |
|---|---|---|
| Contract deploy trên Sepolia (T1) | ✅ | `0x55F156410107106256a7d10943478dd908D22340` |
| Cấp role cho ví publisher, verifier | ✅ | Trang `/roles`, block 12201782–12201783 |
| DApp **đọc** contract (cảnh báo, provenance, role) | ✅ | Dashboard |
| DApp **ghi**: `publishAlert` (cảnh báo #1, `localId` 0) | ✅ | [0x9b37…0dbf](https://sepolia.etherscan.io/tx/0x9b375d640188872af784a7ad0aa565a9e52327210ea971e438264fee24bb0dbf) |
| DApp **ghi**: `attestOutcome` (#1 → ConfirmedDepeg) | ✅ | [0x24fc…6fac](https://sepolia.etherscan.io/tx/0x24fc667f3834f57f576cde50726a30c36b51433f2bc1aa93962e95eca9f16fac) |
| Gói bằng chứng thật trên IPFS | ⬜ | Chờ T4 gộp `ipfs.py` |
| Ca NoDepeg (`localId` 7, 8) và SVB (`localId` 5) | ⬜ | Để dành cho buổi demo chính thức |
| Mint NFT cho cảnh báo ConfirmedDepeg | ⬜ | Chờ T2 + chốt §6 |
| Mở bằng chứng với RBAC (ví đúng role / sai role) | ⬜ | Chờ T4 |
| Giao dịch bị revert để chụp ảnh (sai role, horizon sai) | ⬜ | T1 chụp; DApp có sẵn tuỳ chọn "Bỏ kiểm tra phía app" |

Ở môi trường local (`eth-tester`, contract thật của T1), luồng 14 cảnh báo đã chạy **khớp 14/14**, và chạy **172 test** trên máy: 171 pass, 1 lỗi là test của T1 phụ thuộc ngày giờ (xem cuối tệp).

---

## 8. Có dùng framework không

> **Thầy nhận xét:** "Thầy nhắc đến có sử dụng framework không"

### Trả lời ngắn

> Có. Contract dùng **OpenZeppelin 5.0.2** (thư viện contract đã được kiểm toán) cho `AccessControl` và ERC-721. Phần DApp dùng **Web3.py 8** để tương tác chuỗi và **Flask 3** làm web. Nhóm **không dùng Hardhat hay Foundry**: cả nhóm làm bằng Python, nên biên dịch bằng **py-solc-x** và test trên **eth-tester** (chuỗi giả trong Python). Như vậy chỉ cần một ngôn ngữ, và rubric yêu cầu Web3.py.

### Phần T3 dùng

| Thành phần | Framework / thư viện | Phiên bản | Vai trò |
|---|---|---|---|
| Web | **Flask** + Jinja2 | 3.1.3 / 3.1.6 | Route `/`, `/alerts`, `/publish`, `/attest`, `/roles` và template |
| Tương tác chuỗi | **Web3.py** | 8.0.0 | Đọc contract, ký và gửi giao dịch, đọc event |
| Ký giao dịch | eth-account | 0.14.0 | Ký ECDSA bằng khoá riêng trong `.env` |
| Mã hoá | **cryptography** (PyCA) | 50.0.2 | AES-256-GCM, RSA-OAEP, sinh RSA-3072 |
| Cấu hình | python-dotenv | 1.2.4 | Đọc `.env` (khoá không nằm trong code) |
| Test | **pytest** + eth-tester + py-evm | 9.1.1 / 0.14.0b1 / 0.12.1b1 | Test trên chuỗi giả với contract thật |
| Biên dịch (T1) | py-solc-x + solc | 2.0.3 / 0.8.24 | Sinh ABI và bytecode |
| Contract (T1, T2) | **OpenZeppelin Contracts** | 5.0.2 | `AccessControl`, `ERC721URIStorage` |
| Hạ tầng | Alchemy (RPC), Sepolia testnet, Etherscan | — | Kết nối và kiểm chứng giao dịch |

Python 3.14. Web **không** dùng framework frontend (React…). Kế hoạch nhóm đã chốt giữ Flask + Jinja để không đổi stack giữa chừng. Giao diện chỉ dùng CSS thuần, không tải thư viện ngoài, nên lúc demo mất mạng vẫn hiển thị bình thường.

---

## Ghi chú phát sinh khi làm (26/11)

- **Đã sửa lỗi bảo mật:** khi RPC báo lỗi, web3 in nguyên URL RPC kèm **khoá API Alchemy**, và web có thể hiện thông báo đó lên màn hình. Nay mọi thông báo lỗi đều che URL (`web3_client.redact`, có test).
- **Báo T1:** test `tests/test_deploy.py::test_build_cu_hon_file_sol_bi_tu_choi` **phụ thuộc ngày giờ**. Nó lùi thời gian sửa tệp `build` về "1 ngày trước" và giả định `.sol` mới hơn mốc đó. `.sol` sửa lần cuối 24/11, nên từ 26/11 test lỗi trên máy mọi người. Cách sửa: đặt thời gian sửa `build` cũ hơn thời gian sửa `.sol` (ví dụ `sol_mtime - 60`) thay vì "1 ngày trước".
