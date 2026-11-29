# Chuẩn bị câu hỏi bảo vệ: DepegGuard DApp

> **Tài liệu hỗ trợ (29/11/2026).** Câu trả lời dựa trên `docs/KE_HOACH_CHOT_2026-11-14.md`, nguồn quyết định thiết kế duy nhất. Chỗ nào khác thì tin tệp đó.

**Tài liệu riêng, chưa chia sẻ.** Đã chặn khỏi Git bằng `.git/info/exclude`.
**Lập:** 27/11/2026 · **Người lập:** Kiên (T3)
**Nguồn câu hỏi:** nhận xét của thầy cho 2 nhóm khác:
- **[SSI]** Bài tập 01: Hệ thống định danh phi tập trung
- **[DHR]** Bài tập 02: Hệ thống quản lý hồ sơ sức khoẻ điện tử

**Nguồn số liệu:** đọc code các nhánh `main`, `t1-contract`, `t3-web3-dapp`, `t4-ipfs-rbac` ngày 27/11 và chạy test thật. Không sửa nhánh nào.

**Cách dùng:** mỗi câu có 4 phần:
- **Thầy có thể hỏi:** câu hỏi dự kiến.
- **Trả lời ngắn:** để nói miệng trong 20–40 giây.
- **Chi tiết, bằng chứng:** khi thầy hỏi sâu thì mở ra (code, test, giao dịch).
- **Điểm yếu:** chỗ còn hở và cách nói hoặc cách sửa.

---

## Mục lục

| # | Chủ đề | Nguồn | Sẵn sàng | Người trả lời chính |
|---|---|---|---|---|
| 1 | Sơ đồ tuần tự, luồng nghiệp vụ | SSI + DHR | 🟡 Có sơ đồ, chưa vào báo cáo | T4 (báo cáo), T3 |
| 2 | Thư viện, framework | SSI + DHR | ✅ | Cả nhóm |
| 3 | Ràng buộc nghiệp vụ | SSI + DHR | ✅ Mạnh nhất | T1 |
| 4 | Kiểm thử, E2E trên Sepolia | SSI + DHR | 🟡 Thiếu E2E đến NFT, IPFS | Cả nhóm |
| 5 | Phần mở rộng | DHR | 🟡 Có bản nháp ở đây | Cả nhóm |
| 6 | Địa chỉ ví lưu ở đâu, có cần trung gian | DHR | 🟡 Có 1 lỗ hổng | T3 + T4 |
| 7 | Các contract kết nối thế nào | SSI | ❌ Chưa chốt | T2 + T1 |
| 8 | Ai deploy smart contract | SSI | ✅ | T1 |
| 9 | Role: tạo, cấp, liên kết, đăng ký tài khoản, ma trận phân quyền | SSI | ✅ | T1 + T4 + T3 |
| 10 | Hồ sơ định danh | SSI | ✅ | T3 |
| 11 | Dashboard | SSI | ✅ | T3 |
| 12 | Mã hoá địa chỉ, mã hoá đối xứng | SSI | ✅ | T3 |
| — | Câu hỏi bẫy khác | — | | Cả nhóm |

---

## 1. Sơ đồ tuần tự và luồng nghiệp vụ

> **[SSI]** "Dùng sơ đồ để minh hoạ luồng hệ thống (sơ đồ tuần tự)" · "phân quyền nghiệp vụ, quy trình nghiệp vụ"
> **[DHR]** "Phân tích thiết kế phải có luồng nghiệp vụ sơ đồ sequence diagram"

**Thầy có thể hỏi:** "Cho xem sơ đồ tuần tự của hệ thống." "Quy trình nghiệp vụ đi qua những bước nào, ai làm bước nào?"

**Trả lời ngắn:**
> Hệ thống có 2 pha nghiệp vụ. **Pha 1, công bố:** ví PUBLISHER mã hoá gói bằng chứng, ghim lên IPFS, rồi gọi `publishAlert` ghi cảnh báo lên chuỗi. **Pha 2, xác minh:** hết horizon, ví VERIFIER gọi `attestOutcome`, contract tự chấm ConfirmedDepeg hay NoDepeg. Cảnh báo ConfirmedDepeg được cấp NFT chứng nhận. Ai muốn mở gói bằng chứng phải có VERIFIER_ROLE. Trước tất cả là bước deploy và cấp role do ADMIN làm.

**Sơ đồ** (Mermaid, dán vào https://mermaid.live để xuất ảnh cho báo cáo):

### 1.1 Deploy và cấp role (T1)

```mermaid
sequenceDiagram
    autonumber
    actor A as Ví deployer (T1)
    participant S as deploy.py
    participant R as DepegRegistry
    participant N as DepegEventCertificate

    A->>S: python scripts/deploy.py --network sepolia
    S->>R: deploy (constructor: deployer nhận DEFAULT_ADMIN_ROLE, nạp 5 coin hợp lệ)
    S->>N: deploy (deployer nhận DEFAULT_ADMIN_ROLE)
    S->>R: grantRole(PUBLISHER_ROLE, ví publisher)
    S->>R: grantRole(VERIFIER_ROLE, ví verifier)
    S->>N: grantRole(MINTER_ROLE, ví minter)
    S->>R: setProvenance(codeTreeSha256, xySha256)
    S->>R: hasRole(...), getProvenance() (tự kiểm sau deploy)
    S-->>A: Địa chỉ 2 contract + link Etherscan từng giao dịch
```

### 1.2 Công bố cảnh báo (T3 + T4 + T1)

```mermaid
sequenceDiagram
    autonumber
    actor P as Người vận hành
    participant W as DApp Flask (T3)
    participant C as crypto.py (T3)
    participant I as IPFS / Pinata (T4)
    participant R as DepegRegistry (T1)

    P->>W: Chọn dòng cảnh báo, bấm Gửi giao dịch
    W->>W: Kiểm phía app: coin, horizon, score ≥ θ, có CID
    W->>C: AES-256-GCM mã hoá PDF/SHAP, RSA-OAEP bọc khoá
    C-->>W: Tệp .enc + manifest.json (wrappedKeys)
    W->>I: pin_file(.enc), pin_json(manifest)
    I-->>W: evidenceCid
    W->>R: eth_call publishAlert (chạy thử, không tốn gas)
    W->>R: Ký bằng ví PUBLISHER, gửi publishAlert
    R->>R: onlyRole + 4 ràng buộc + chống trùng
    R-->>W: event AlertPublished(alertId)
    W-->>P: alertId + link Etherscan
```

### 1.3 Xác minh và cấp NFT (T3 + T1 + T2)

```mermaid
sequenceDiagram
    autonumber
    actor V as Người vận hành
    participant W as DApp Flask
    participant R as DepegRegistry
    participant N as DepegEventCertificate

    V->>W: Bấm Xác minh (realizedDevBps điền sẵn)
    W->>R: Ký bằng ví VERIFIER, gửi attestOutcome(alertId, realizedDevBps)
    R->>R: onlyRole(VERIFIER), còn Pending, hết horizon, chấm theo ±100 bps
    R-->>W: event OutcomeAttested(outcome)
    alt ConfirmedDepeg
        Note over W,N: Chưa chốt ai kích hoạt (xem §7)
        W->>N: mintCertificate(to, alertId, tokenURI) bằng ví MINTER
        N->>R: getAlert(alertId): exists và ConfirmedDepeg?
        N-->>W: tokenId
        W->>N: linkCertificate(alertId, tokenId)
    else NoDepeg
        W-->>V: Ghi nhận cảnh báo sai, không cấp NFT
    end
```

### 1.4 Mở gói bằng chứng (T4 + T3)

```mermaid
sequenceDiagram
    autonumber
    actor U as Người xin xem
    participant W as DApp Flask
    participant B as rbac.py (T4)
    participant R as DepegRegistry
    participant I as IPFS
    participant C as crypto.py (T3)

    U->>W: Xin mở bằng chứng cảnh báo #id
    W->>U: Gửi chuỗi ngẫu nhiên (nonce) để ký [ĐỀ XUẤT, xem §6]
    U->>W: Chữ ký của ví trên nonce
    W->>W: Khôi phục địa chỉ từ chữ ký
    W->>B: require_role(địa chỉ, VERIFIER_ROLE)
    B->>R: hasRole(VERIFIER_ROLE, địa chỉ)
    alt Không có role
        B-->>U: 403 không có quyền
    else Có role
        W->>I: fetch(manifest), fetch(.enc)
        W->>C: decrypt_alert_file(.enc, wrappedKeys, khoá RSA verifier)
        C-->>U: PDF / ảnh SHAP
    end
```

### 1.5 Vòng đời một cảnh báo (quy trình nghiệp vụ)

```mermaid
stateDiagram-v2
    [*] --> Pending: publishAlert (PUBLISHER)
    Pending --> ConfirmedDepeg: attestOutcome, lệch thực chạm ±100 bps (VERIFIER)
    Pending --> NoDepeg: attestOutcome, chưa tới 1% (VERIFIER)
    ConfirmedDepeg --> CoNFT: mintCertificate + linkCertificate (MINTER)
    NoDepeg --> [*]: cảnh báo sai, vẫn lưu công khai
    CoNFT --> [*]
```

**Điểm yếu:** sơ đồ chưa nằm trong báo cáo. Sơ đồ 1.3 và 1.4 có bước **chưa cài đặt** (mint NFT, ký nonce). Khi trình bày phải nói rõ phần nào đã chạy, phần nào là thiết kế.

---

## 2. Thư viện và framework

> **[SSI]** "Thầy nhắc đến có sử dụng framework không"
> **[DHR]** "Nêu các thư viện làm"

**Thầy có thể hỏi:** "Nhóm dùng framework gì? Có dùng Hardhat, Truffle, Foundry không? Vì sao?"

**Trả lời ngắn:**
> Contract dùng **OpenZeppelin 5.0.2**, thư viện contract đã được kiểm toán, cho `AccessControl` và ERC-721. Phần còn lại cả nhóm làm bằng Python: **Web3.py 8** để tương tác chuỗi, **Flask 3** làm web, **cryptography** để mã hoá, **pytest + eth-tester** để test trên chuỗi giả. Nhóm **không dùng Hardhat hay Foundry**: biên dịch bằng **py-solc-x**, deploy và test đều bằng Python, nên cả nhóm chỉ cần một ngôn ngữ, và rubric yêu cầu Web3.py.

| Lớp | Thư viện | Phiên bản | Ai dùng | Dùng để |
|---|---|---|---|---|
| Smart contract | Solidity | 0.8.24 | T1, T2 | Ngôn ngữ contract |
| | **OpenZeppelin Contracts** | 5.0.2 | T1, T2 | `AccessControl` (phân quyền), `ERC721URIStorage` (NFT) |
| Biên dịch | py-solc-x | 2.0.3 | T1 | Gọi solc từ Python, sinh ABI + bytecode |
| Tương tác chuỗi | **Web3.py** | 8.0.0 | T1, T3, T4 | Deploy, gửi giao dịch, đọc contract, đọc event |
| | eth-account | 0.14.0 | T1, T3 | Ký giao dịch (ECDSA secp256k1) |
| | eth-abi | (đi kèm web3) | T1, T3 | Giải mã custom error |
| Web | **Flask** + Jinja2 | 3.1.3 / 3.1.6 | T3 | Giao diện DApp |
| Mã hoá | **cryptography** (PyCA) | 50.0.2 | T3 | AES-256-GCM, RSA-OAEP, RSA-3072 |
| IPFS | requests + **Pinata API** | 2.34.2 | T4 | Ghim tệp, lấy tệp qua gateway |
| Cấu hình | python-dotenv | 1.2.4 | Cả nhóm | Đọc `.env`, khoá không nằm trong code |
| Test | **pytest** | 9.1.1 | Cả nhóm | Khung test |
| | eth-tester + py-evm | 0.14.0b1 / 0.12.1b1 | T1, T3 | Blockchain giả chạy trong Python |
| Hạ tầng | Sepolia, Alchemy (RPC), Etherscan | — | Cả nhóm | Testnet, cổng kết nối, kiểm chứng giao dịch |

**Nếu thầy hỏi vì sao không dùng Hardhat:** Hardhat chạy trên Node.js. Nhóm chọn Python để phần ML (Python) và phần DApp cùng một hệ; eth-tester đóng vai trò giống mạng local của Hardhat (deploy trong khoảng 1 giây, có sẵn 10 ví).

---

## 3. Ràng buộc nghiệp vụ

> **[SSI]** "Các ràng buộc nghiệp vụ"
> **[DHR]** "Nêu các ràng buộc"

**Thầy có thể hỏi:** "Hệ thống có những ràng buộc gì? Cài đặt bằng kỹ thuật gì? Cho xem một giao dịch vi phạm."

**Trả lời ngắn:**
> Contract có **6 ràng buộc**, cài bằng `modifier onlyRole` và `require`: đúng role, điểm và ngưỡng hợp lệ, horizon thuộc 1/6/24, coin thuộc danh sách, không trùng cảnh báo, không xác minh trước khi hết horizon. Ngoài ra DApp kiểm trước phía app để không gửi giao dịch hỏng, và RBAC chặn việc giải mã ở phía server. Mỗi ràng buộc on-chain đều có test và có script sinh giao dịch vi phạm để chụp trên Etherscan.

### Bảng ràng buộc đầy đủ

| # | Ràng buộc | Kỹ thuật | Ở đâu | Câu báo lỗi | Test | Giao dịch lỗi để chụp (`interact.py`) |
|---|---|---|---|---|---|---|
| 1 | Chỉ PUBLISHER công bố, chỉ VERIFIER xác minh | `onlyRole(...)` | Contract | Custom error `AccessControlUnauthorizedAccount` | ✅ | `sai-role`, `sai-role-attest` |
| 2 | `scoreE9, thetaE9 ≤ 1e9` và `scoreE9 ≥ thetaE9` | `require` | Contract | `diem hoac nguong vuot thang`, `diem thap hon nguong` | ✅ | `diem-vuot-thang`, `diem-thap-hon-nguong` |
| 3 | `horizonH ∈ {1, 6, 24}` | `require` | Contract | `horizon phai la 1, 6 hoac 24` | ✅ | `horizon-sai` |
| 4 | Coin thuộc {DAI, USDC, USDT, USDe, UST} | `require` + mapping `_validCoin` | Contract | `coin khong hop le` | ✅ | `coin-sai` |
| 5 | Không trùng (coin, predTs, horizon, hướng) | `require` + mapping `_seen[keccak256(...)]` | Contract | `canh bao da ton tai` | ✅ | ⚠️ **Chưa có ca** |
| 6 | Chỉ xác minh khi `block.timestamp ≥ predTs + horizonH giờ` | `require` | Contract | `chua het horizon` | ✅ | `chua-het-horizon` |
| + | Chỉ xác minh 1 lần | `require(outcome == Pending)` | Contract | `da xac minh roi` | ✅ | — |
| + | Cảnh báo phải tồn tại | `require(exists)` | Contract | `alert khong ton tai` | ✅ | — |
| A1 | Kiểm hợp lệ trước khi gửi (trùng ràng buộc 2–4, có CID) | Python | DApp (T3) | Hiện trên web | ✅ | — |
| A2 | Chạy thử `eth_call` trước khi gửi: sẽ revert thì không gửi | Python | DApp (T3) | "Hợp đồng sẽ từ chối (chưa gửi, không tốn gas)" | ✅ | — |
| A3 | Ví không đủ ETH thì báo trước | Python | DApp (T3) | "Ví … không đủ ETH trả phí" | ✅ | — |
| R1 | Chỉ VERIFIER giải mã gói bằng chứng | `hasRole` + RSA | Off-chain (T4 + T3) | `PermissionError` → 403 | ✅ | — |
| R2 | Gói bằng chứng bị sửa thì không giải mã được | AES-GCM tag | Off-chain (T3) | `DecryptionError` | ✅ | — |

**Điểm yếu:**
- Ràng buộc 5 chưa có ca trong `interact.py` (nhờ T1 thêm ca `trung-lap`).
- Demo phát lại sự kiện 2022/2023 nên ràng buộc 6 luôn thoả trong demo. Phải nói: *"ràng buộc 6 được chứng minh bằng test và giao dịch lỗi `chua-het-horizon`, không bằng bản demo"*.

---

## 4. Kiểm thử và E2E trên Sepolia

> **[SSI]** "Kiểm thử E2E trên sepolia"
> **[DHR]** "kiểm thử"

**Thầy có thể hỏi:** "Nhóm kiểm thử thế nào? Có chạy trên testnet thật không? Kết quả ra sao?"

**Trả lời ngắn:**
> Nhóm kiểm thử 3 tầng. **Unit:** mã hoá, IPFS, RBAC. **Tích hợp:** contract thật deploy lên blockchain giả eth-tester, test hơn 200 trường hợp, gồm cả **chạy lại 14 cảnh báo thật của mô hình ML: contract chấm đúng 14/14**. **E2E trên Sepolia:** DApp đã gửi giao dịch thật publish và attest, xem được trên Etherscan.

### Số liệu chạy thật ngày 27/11

| Nhánh | Kết quả | Gồm |
|---|---|---|
| `t1-contract` | **206 pass** | contract (41 hàm test), deploy (21), interact (31), cùng test T3 bản 24/11 |
| `t3-web3-dapp` | **171 pass, 1 lỗi** | crypto, web3_client, routes, dashboard, trang Vai trò. Lỗi là test của T1 phụ thuộc ngày giờ (ghi chú cuối tệp) |
| `t4-ipfs-rbac` | **7 pass**, 3 skip | ipfs (4), rbac (3). Skip là test khung cũ |

| Tầng | Ví dụ | Môi trường |
|---|---|---|
| Unit | Mã hoá rồi giải mã đúng byte; sai khoá hoặc sửa 1 byte thì lỗi; cùng nội dung ra cùng CID; `hasRole` đúng/sai | Python |
| Tích hợp | Từng ràng buộc của contract; biên ±100 bps; deploy và tự kiểm; web gọi contract thật | eth-tester + contract thật |
| Dữ liệu thật | 14 cảnh báo từ `alerts.json`: publish rồi attest, **khớp 14/14** (12 ConfirmedDepeg, 2 NoDepeg) | eth-tester |
| E2E Sepolia | Publish + attest cảnh báo #1: [publish](https://sepolia.etherscan.io/tx/0x9b375d640188872af784a7ad0aa565a9e52327210ea971e438264fee24bb0dbf), [attest](https://sepolia.etherscan.io/tx/0x24fc667f3834f57f576cde50726a30c36b51433f2bc1aa93962e95eca9f16fac) | Sepolia |

### Ma trận E2E

| Bước | Trạng thái |
|---|---|
| Deploy + cấp role + provenance | ✅ |
| Web đọc contract trên Sepolia | ✅ |
| Publish + attest (ConfirmedDepeg) | ✅ |
| Ca NoDepeg (`localId` 7, 8), ca SVB (`localId` 5) | ⬜ để dành buổi demo |
| Giao dịch lỗi cho từng ràng buộc (chụp Etherscan) | ⬜ T1 đã có script, chưa thấy chạy `--send` |
| Ghim gói bằng chứng thật lên Pinata | ⬜ T4 |
| Mint NFT | ❌ T2 chưa có contract |
| Mở bằng chứng với RBAC | ⬜ T4 |

**Điểm yếu:** chưa có E2E đủ vòng. Ưu tiên chạy ít nhất 1 vòng đủ trước buổi bảo vệ.

---

## 5. Phần mở rộng

> **[DHR]** "Phần mở rộng"

**Thầy có thể hỏi:** "Hệ thống có thể mở rộng gì? Hạn chế hiện tại là gì?"

**Trả lời ngắn:**
> Hạn chế lớn nhất là **kết quả xác minh do một ví VERIFIER nhập vào**, nên vẫn phải tin người đó. Hướng mở rộng: dùng **oracle** để contract tự lấy giá; **nhiều verifier xác minh theo đa số**; cho người dùng **ký bằng MetaMask** thay vì server giữ khoá; và **tự động cấp NFT** khi có event ConfirmedDepeg.

| # | Mở rộng | Giải quyết hạn chế nào | Độ khó |
|---|---|---|---|
| 1 | **Oracle giá** (Chainlink Price Feeds): contract tự đọc giá trong `(predTs, predTs + horizon]` để tính `realizedDevBps` | Không phải tin verifier nhập đúng | Cao (phải có feed lịch sử) |
| 2 | **Nhiều verifier, đa số k-trên-n**: chỉ chốt kết quả khi đủ k chữ ký | Một verifier quyết một mình | Vừa |
| 3 | **Ký bằng MetaMask** trên trình duyệt (không giữ khoá ở server) | Server giữ khoá, mô hình custodial (xem §6) | Vừa |
| 4 | **Đăng nhập bằng chữ ký ví** (Sign-In with Ethereum, EIP-4361) cho RBAC | Chưa chứng minh được người xin mở bằng chứng giữ ví (xem §6) | Thấp–vừa |
| 5 | **Tự động mint NFT** bằng dịch vụ nghe event `OutcomeAttested` | Chưa có trigger (xem §7) | Thấp |
| 6 | **Đánh chỉ mục event** (The Graph) thay vì tự quét log | Alchemy gói miễn phí chỉ quét 10 block mỗi lần | Vừa |
| 7 | **Thu hồi quyền truy cập gói bằng chứng**: mã hoá lại khoá AES khi đổi verifier | Khoá bọc cũ vẫn mở được bằng khoá RSA cũ | Vừa |
| 8 | **Nhiều mạng / L2** (Arbitrum, Base) để giảm phí | Phí mainnet cao nếu chạy thật | Thấp |
| 9 | **Cảnh báo theo thời gian thực**: nối thẳng với mô hình đang chạy, không phát lại sự kiện cũ | Demo hiện là phát lại | Cao |

---

## 6. Địa chỉ ví lưu ở đâu, có cần nơi trung gian để gửi request không

> **[DHR]** "Địa chỉ ví quan trọng (hình như phải có một nơi trung gian để gửi request)" · "nhóm sau bàn luận về địa chỉ ví được lưu ở đâu, cần nơi trung gian không"

**Thầy có thể hỏi:** "Địa chỉ ví và khoá riêng lưu ở đâu? Ai ký giao dịch? Có server trung gian không? Làm sao biết người đang dùng web là chủ ví?"

**Trả lời ngắn:**
> **Địa chỉ ví là công khai**, lưu trên chuỗi: trong bảng role của contract và trường `publisher` của từng cảnh báo. **Khoá riêng** của ví publisher và verifier nằm trong tệp `.env` của **server DApp**, không nằm trong code, không lên Git, không lên chuỗi. Có **2 lớp trung gian**: server Flask **ký giao dịch** thay người vận hành, rồi **Alchemy (RPC)** chuyển giao dịch lên Sepolia. Đây là mô hình ví do server giữ. Hướng chuẩn hơn là để người dùng tự ký bằng MetaMask (phần mở rộng).

### Cái gì lưu ở đâu

| Thứ | Lưu ở đâu | Ai thấy |
|---|---|---|
| Địa chỉ ví publisher, verifier, admin | On-chain: role của `AccessControl` (event `RoleGranted`), trường `publisher` của cảnh báo | Mọi người (công khai, chủ ý) |
| Khoá riêng ví publisher, verifier | `.env` trên máy chạy DApp (T3) | Chỉ chủ máy |
| Khoá riêng ví deployer (admin) | `.env` trên máy T1 | Chỉ T1 |
| Khoá riêng RSA của verifier (mở gói bằng chứng) | `keys/verifier_private.pem` | Chỉ người giữ (chưa chốt ai giữ) |
| URL RPC (chứa khoá API Alchemy) | `.env` | Chỉ chủ máy. Web đã che URL trong mọi thông báo lỗi |

```
Trình duyệt ──HTTP──► Flask (giữ khoá, ký ECDSA) ──JSON-RPC──► Alchemy ──► Sepolia
                       └─ trung gian 1               └─ trung gian 2
```

### ⚠️ Lỗ hổng cần biết trước khi thầy hỏi

**Câu hỏi bẫy:** *"Làm sao biết người xin mở bằng chứng đúng là verifier?"*

- `rbac.require_role(registry, role, address)` của T4 **nhận địa chỉ do người dùng đưa vào** rồi kiểm `hasRole`.
- Nhưng địa chỉ verifier là **công khai** (ai cũng xem được trên Etherscan hoặc trang `/roles`).
- Nên nếu trang mở bằng chứng cho **gõ địa chỉ**, thì **ai cũng giả làm verifier được**.

**Cách sửa (đề xuất, chưa làm):** đăng nhập bằng chữ ký ví.
1. Server sinh chuỗi ngẫu nhiên (nonce), có hạn dùng.
2. Người dùng ký nonce bằng ví (MetaMask `personal_sign`).
3. Server khôi phục địa chỉ từ chữ ký (`eth_account.Account.recover_message`). Chỉ người giữ khoá riêng mới ký ra đúng địa chỉ đó.
4. Rồi mới gọi `hasRole(VERIFIER_ROLE, địa_chỉ_khôi_phục)`.

Nếu chưa kịp sửa thì **nói thẳng** khi bị hỏi: *"Bản hiện tại kiểm role theo địa chỉ; bước chứng minh sở hữu ví bằng chữ ký là việc tiếp theo"*, và đưa vào **phần mở rộng** (§5 #4).

**Câu hỏi phụ:** *"Server bị hack thì sao?"* Kẻ tấn công có khoá publisher và verifier, nên **công bố và xác minh bừa** được. Nhưng **không đổi được dữ liệu cũ** (chuỗi không sửa được), và ADMIN **thu hồi role** bằng `revokeRole` được ngay. Khoá chỉ dùng trên testnet, không có tài sản thật.

---

## 7. Các smart contract kết nối với nhau thế nào

> **[SSI]** "mỗi smart contract làm sao kết nối với nhau được (phải có 1 nơi, giao thức, server nào đó, trigger) ít nhất phải có giao thức"

**Thầy có thể hỏi:** "Hai contract nói chuyện với nhau bằng gì? Ai kích hoạt việc cấp NFT?"

**Trả lời ngắn (theo thiết kế):**
> Hai contract liên kết bằng **`alertId`**. **Giao thức:** contract NFT gọi `getAlert(alertId)` của Registry để kiểm cảnh báo tồn tại và đã ConfirmedDepeg rồi mới mint; đây là contract gọi contract, không cần server. **Trigger:** khi Registry phát event `OutcomeAttested` với kết quả ConfirmedDepeg, DApp bắt event đó và gọi `mintCertificate` bằng ví MINTER, rồi `linkCertificate` gắn NFT vào cảnh báo.

### Hiện trạng thật (27/11)

| Thành phần | Trạng thái |
|---|---|
| `DepegRegistry` | ✅ Xong, trên Sepolia |
| `DepegEventCertificate` | ❌ Khung, 3 hàm vẫn `revert("TODO")`. **T2 chưa có nhánh trên GitHub** |
| Certificate đọc Registry | ❌ Constructor chưa nhận địa chỉ Registry |
| `MINTER_ROLE` | 🟡 `deploy.py` đã cấp, mặc định cho ví verifier |
| Ai kích hoạt mint | ❌ Chưa chốt |

**Điểm yếu lớn nhất của nhóm:** câu này **chưa trả lời được bằng hệ thống đang chạy**. Nếu đến ngày bảo vệ T2 vẫn chưa xong, phải trình bày như **thiết kế** và nói rõ phần nào chưa cài đặt.

---

## 8. Ai deploy smart contract

> **[SSI]** "Có 3 người thì ai deploy smart contract"

**Trả lời ngắn:**
> **T1 deploy** bằng một ví deployer riêng, chạy `scripts/deploy.py`. Ví deployer tự nhận **DEFAULT_ADMIN_ROLE** trong constructor, rồi trong cùng script cấp PUBLISHER, VERIFIER cho 2 ví khác và MINTER cho ví minter, neo provenance, và tự kiểm lại bằng `hasRole`. Các thành viên khác **không deploy**: họ chỉ cần địa chỉ contract và ABI. Tách ví như vậy để người deploy không trực tiếp công bố hay xác minh cảnh báo.

| Thông tin (Sepolia) | Giá trị |
|---|---|
| Registry | `0x55F156410107106256a7d10943478dd908D22340`, deploy ở block 12201780 |
| Ví admin (deployer) | `0xD027…4e88` |
| Script | `scripts/deploy.py --network sepolia` (có `--dry-run` kiểm cấu hình và số dư trước) |
| Deploy lại Certificate mà giữ Registry | `deploy.py --registry 0x…`, cả nhóm giữ nguyên `REGISTRY_ADDRESS` |

---

## 9. Role: tạo, cấp, liên kết, đăng ký tài khoản, ma trận phân quyền

> **[SSI]** "role based authorization" · "Ví dụ 3 role thì cách liên kết như thế nào (các role đó có đăng kí tài khoản không)" · "tạo quyền role như thế nào, cấp quyền role như thế nào dùng kĩ thuật nào? (bảng ma trận phân quyền)" · "phân quyền nghiệp vụ"

**Trả lời ngắn:**
> **Không đăng ký tài khoản**: định danh là địa chỉ ví. Role cài bằng **OpenZeppelin AccessControl**: mỗi role là một mã `bytes32 = keccak256("TÊN_ROLE")`, lưu dạng `mapping(role → địa chỉ → bool)` trong contract. **ADMIN** cấp bằng `grantRole`, thu hồi bằng `revokeRole`; mỗi lần phát event `RoleGranted`/`RoleRevoked`. Hàm ghi gắn `onlyRole(...)`; sai role thì revert. Phía server, `rbac.py` gọi `hasRole` trước khi giải mã dữ liệu. **Tách PUBLISHER và VERIFIER** để người công bố không tự xác minh cảnh báo của mình.

### 4 role

| Role | Contract | Mã | Ai giữ (Sepolia) | Quyền |
|---|---|---|---|---|
| DEFAULT_ADMIN_ROLE | Registry, Certificate | `0x00…00` | `0xD027…4e88` (T1) | Cấp, thu hồi role; `setProvenance` |
| PUBLISHER_ROLE | Registry | `keccak256("PUBLISHER_ROLE")` | `0x89dF…Ee3C` (T3) | `publishAlert` |
| VERIFIER_ROLE | Registry | `keccak256("VERIFIER_ROLE")` | `0x6A5F…Ec4b` (T3) | `attestOutcome`; giải mã bằng chứng (off-chain) |
| MINTER_ROLE | Certificate | `keccak256("MINTER_ROLE")` | Mặc định ví verifier | `mintCertificate`, `linkCertificate` |

### Ma trận phân quyền

| Chức năng | Thực thi ở | ADMIN | PUBLISHER | VERIFIER | MINTER | Không role |
|---|---|:---:|:---:|:---:|:---:|:---:|
| `publishAlert` | On-chain | | ✓ | | | |
| `attestOutcome` | On-chain | | | ✓ | | |
| `setProvenance` | On-chain | ✓ | | | | |
| `grantRole` / `revokeRole` | On-chain | ✓ | | | | |
| `mintCertificate` / `linkCertificate` | On-chain (T2) | | | | ✓ | |
| Đọc: `getAlert`, `getAlertsByCoin`, `getProvenance`, `hasRole` | On-chain | ✓ | ✓ | ✓ | ✓ | ✓ |
| Xem web | DApp | ✓ | ✓ | ✓ | ✓ | ✓ |
| Giải mã gói bằng chứng | Off-chain (`rbac.py`) | | | ✓ | | |

**Câu hỏi bẫy:** *"ADMIN có tự cấp cho mình PUBLISHER rồi tự công bố được không?"* **Được về kỹ thuật**, contract không cấm. Trả lời: *"Nhóm tách ví theo quy trình vận hành; muốn cấm bằng code thì thêm kiểm tra không cho một địa chỉ giữ cả hai role (phần mở rộng)."*

**Bằng chứng trực quan:** trang web `/roles` dựng lại danh sách người giữ role từ event on-chain.

---

## 10. Hồ sơ định danh

> **[SSI]** "Hồ sơ định danh"

**Trả lời ngắn:**
> Hồ sơ định danh trong hệ thống là **địa chỉ ví và các role nó giữ**. Trang **Vai trò** cho nhập một địa chỉ bất kỳ, đọc `hasRole` trên chuỗi và hiện ví đó được làm gì. Mỗi cảnh báo lưu `publisher` nên biết ai công bố. Lịch sử cấp role lấy từ event `RoleGranted`, ai cũng kiểm lại được trên Etherscan.

---

## 11. Dashboard

> **[SSI]** "Frontend có dashboard" · "DEMO nên có dashboard"

**Trả lời ngắn:**
> Trang Tổng quan là dashboard đọc thẳng từ contract trên Sepolia: số cảnh báo theo trạng thái và theo coin, tỉ lệ báo sai, **hoạt động gần đây** kèm link Etherscan, thông tin contract, và hộp minh bạch provenance.

Khi demo, mở dashboard **trước và sau** khi publish và attest để thấy số liệu đổi.

---

## 12. Mã hoá địa chỉ và mã hoá đối xứng

> **[SSI]** "có mã hoá địa chỉ không (có quy luật gì không) (kĩ thuật mã hoá đối xứng?)"

**Trả lời ngắn:**
> Địa chỉ **không mã hoá**: nó là định danh công khai, giao dịch nào cũng lộ người gửi, và hệ thống cần biết ai công bố để chịu trách nhiệm. Quy luật: **20 byte cuối của keccak256(khoá công khai)**, viết hoa/thường theo **EIP-55** để phát hiện gõ sai. Cái được mã hoá là **gói bằng chứng**, theo kiểu lai: **AES-256-GCM (đối xứng)** cho dữ liệu, khoá AES bọc bằng **RSA-OAEP (bất đối xứng)** để chỉ verifier mở được.

| Câu thầy có thể hỏi tiếp | Trả lời |
|---|---|
| Đối xứng và bất đối xứng khác gì | Đối xứng: một khoá để mã và giải, nhanh, nhưng khó chia khoá. Bất đối xứng: khoá công khai để mã, khoá riêng để giải, chậm, chỉ mã được dữ liệu nhỏ |
| Vì sao dùng lai | AES mã PDF, ảnh (lớn); RSA chỉ mã khoá AES 32 byte. Thêm người nhận thì chỉ thêm một khoá bọc, không mã lại tệp |
| Vì sao GCM | Vừa mã hoá vừa xác thực: sửa 1 byte thì tag sai, giải mã báo lỗi |
| Băm khác mã hoá | Băm một chiều (keccak256 cho địa chỉ, role, chống trùng; sha256 cho provenance). Mã hoá hai chiều, có khoá thì giải được |
| Chữ ký số là mã hoá à | Không. ECDSA chứng minh ai gửi giao dịch, không giấu dữ liệu |
| Sao không giấu bí mật trong biến `private` của contract | `private` chỉ chặn contract khác đọc. Người ngoài đọc được storage bằng `eth_getStorageAt` |
| Ví dụ EIP-55 | Ví `0x89dF29F7…`: keccak của địa chỉ chữ thường bắt đầu `d21e…`. Ký tự `d` ứng nibble `1` (< 8) nên giữ thường; `f` ứng nibble `e` (≥ 8) nên viết hoa `F` |

---

## Câu hỏi bẫy khác nên chuẩn bị

| Câu hỏi | Trả lời gợi ý | Ai |
|---|---|---|
| "Contract có chạy mô hình ML không?" | Không. Contract chỉ lưu cảnh báo, kết quả hậu nghiệm và **băm của mã và dữ liệu đã đóng băng** (`setProvenance`) | T1 |
| "Demo xác minh ngay sau công bố, sao nói phải chờ hết horizon?" | Demo phát lại sự kiện 2022/2023 nên điều kiện luôn thoả. Ràng buộc 6 chứng minh bằng test và giao dịch lỗi `chua-het-horizon` | T1 |
| "Vì sao có cảnh báo NoDepeg (báo sai) mà vẫn lưu?" | Chủ ý: sổ cái công khai **cả cảnh báo sai**, đúng với kết quả nghiên cứu (FPR thực 1,9–4,8%) | T3 |
| "Vì sao USDe không có cảnh báo nào?" | Mô hình không báo USDe ở FPR 1% tại mọi mốc. Nhóm giữ nguyên, không hạ ngưỡng cho đẹp | T3 |
| "Sao `realizedDevBps` do người nhập, lỡ nhập sai?" | Hiện là điểm tin cậy (verifier). Số lấy sẵn từ dữ liệu ML đã đóng băng. Mở rộng: oracle (§5 #1) | T1 / T3 |
| "Giao dịch lỗi khi demo thì sao?" | DApp chạy thử bằng `eth_call` trước khi gửi: sẽ revert thì báo lý do, không gửi, không tốn gas | T3 |
| "IPFS lưu tệp có mất không?" | Pinata ghim tệp. CID là băm nội dung nên tệp bị sửa thì CID đổi. Manifest công khai có sha256 từng tệp | T4 |
| "Ai giữ khoá RSA của verifier?" | **Chưa chốt.** Cần thống nhất trước buổi bảo vệ | Cả nhóm |

---

## Việc nên làm trước buổi bảo vệ (theo mức ảnh hưởng)

| # | Việc | Ai | Lý do |
|---|---|---|---|
| 1 | Hỏi T2 tình trạng NFT, chốt §7 | Cả nhóm | Mục 4 (10 điểm) và câu "kết nối contract" |
| 2 | Đưa sơ đồ §1, bảng §2, §3, §4, §5 vào báo cáo | T4 + mọi người | Thầy hỏi ở **cả hai** nhóm |
| 3 | Xác thực bằng chữ ký ví trước khi mở bằng chứng, hoặc chuẩn bị câu trả lời thẳng | T3 + T4 | Câu bẫy §6 |
| 4 | Chạy 1 vòng E2E đủ trên Sepolia | Cả nhóm | Thầy hỏi ở **cả hai** nhóm |
| 5 | Thêm ca lỗi ràng buộc 5 vào `interact.py`, chạy `--send` để chụp ảnh | T1 | Bằng chứng ràng buộc |
| 6 | Chốt người giữ khoá RSA verifier | Cả nhóm | Câu bẫy |

---

## Ghi chú kỹ thuật

- Test `tests/test_deploy.py::test_build_cu_hon_file_sol_bi_tu_choi` (T1) **phụ thuộc ngày giờ sửa tệp**. Khi vừa clone hoặc checkout thì pass (nhánh T1 chạy trong thư mục mới: 206 pass). Trên máy có `.sol` sửa lần cuối hơn 1 ngày trước thì lỗi.
- Nhánh `t4-ipfs-rbac` cập nhật lần cuối 21/11, chưa rebase lên `main`. `app/ipfs.py`, `app/rbac.py` còn sót docstring khung cũ ở đầu tệp.
- `docs/DEMO_SCRIPT.md` trên `main` còn kịch bản cũ ("ghi chú nhạy cảm", ô xác suất). Cần cập nhật trước khi quay video.
