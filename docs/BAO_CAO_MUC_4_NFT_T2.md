# MỤC 4: CHỨNG NHẬN NFT (ERC-721) — `DepegEventCertificate` v2

> **Phần báo cáo của T2 (Bảo)** — viết để T4 (Đức) gom vào báo cáo tổng hợp Word và slide thuyết trình.
> **Lưu ý định dạng khi chuyển sang Word/Slide (theo `docs/REPORT_CHECKLIST.md`):** cỡ chữ Word **> 14 pt**, cỡ chữ Slide **> 18 pt**, màu nền và màu chữ có độ tương phản cao, đánh số trang/số slide đầy đủ, giữ nguyên toàn bộ chú thích (caption) của hình và bảng, video demo phải có phụ đề (caption).

---

## Bảng chữ viết tắt (phần Mục 4)

| Chữ viết tắt | Tiếng Anh | Giải thích tiếng Việt |
|---|---|---|
| ABI | Application Binary Interface | Giao diện nhị phân ứng dụng của hợp đồng thông minh |
| bps | Basis Points | Điểm cơ bản (`100 bps = 1,00%`) |
| CID | Content Identifier | Định danh nội dung bất biến trên IPFS |
| DApp | Decentralized Application | Ứng dụng phi tập trung |
| EOA | Externally Owned Account | Tài khoản sở hữu bên ngoài (ví người dùng như MetaMask) |
| ERC-721 | Ethereum Request for Comments 721 | Chuẩn token không thể thay thế (NFT) trên Ethereum |
| EVM | Ethereum Virtual Machine | Máy ảo Ethereum thực thi hợp đồng thông minh |
| FPR | False Positive Rate | Tỉ lệ báo động giả |
| IPFS | InterPlanetary File System | Hệ thống lưu trữ tệp phân tán theo nội dung |
| ML | Machine Learning | Học máy |
| NFT | Non-Fungible Token | Token không thể thay thế, mỗi token mang định danh duy nhất |
| RBAC | Role-Based Access Control | Kiểm soát truy cập dựa trên vai trò |
| SIWE | Sign-In with Ethereum | Cơ chế đăng nhập bằng chữ ký số ví Ethereum (EIP-4361) |
| URI | Uniform Resource Identifier | Định danh tài nguyên thống nhất (trỏ tới siêu dữ liệu NFT) |

---

## 4.1. Lý do lựa chọn chuẩn NFT (ERC-721) và không dùng ERC-20

Trong hệ thống **DepegGuard** (sổ cảnh báo depeg stablecoin hai pha `publishAlert → attestOutcome`), mỗi cảnh báo sau khi hết cửa sổ dự báo (*horizon*) và được xác minh thực tế đạt độ lệch `≥ 100 bps` (nhãn `R_n1_1pct`) sẽ chuyển sang trạng thái `ConfirmedDepeg`. Nhóm lựa chọn xây dựng chứng nhận bằng chuẩn **NFT ERC-721** (`DepegEventCertificate`), **không** bổ sung token ERC-20 vì hai lý do kỹ thuật và khoa học:

1. **Tính duy nhất của từng sự kiện cảnh báo:** Mỗi cảnh báo được xác định bởi một `alertId` riêng biệt kèm theo đồng coin (`UST`, `USDC`,...), thời điểm dự báo (`predTs`), cửa sổ (`1h / 6h / 24h`), điểm số mô hình (`scoreE9`), ngưỡng (`thetaE9`) và độ lệch thực tế (`realizedDevBps`). Do đó, chứng nhận cho cảnh báo `#1` không thể thay thế tương đương với chứng nhận cho cảnh báo `#6`. Chuẩn ERC-721 phản ánh đúng bản chất "mỗi sự kiện xác nhận tương ứng tối đa một chứng nhận duy nhất".
2. **Tránh khuyến khích sai hành vi báo động giả:** Kết quả hậu kiểm phần AI/ML (tag đóng băng `freeze-ai-ml-2026-11-24`) ghi nhận tỉ lệ FPR thực đo trên walk-forward đạt `1,9%–4,8%` (khoảng `11–33` giờ cảnh báo giả/tháng/coin tuỳ mô hình), trong đó mô hình đa nguồn tăng độ nhạy chủ yếu nhờ phát nhiều cảnh báo hơn khoảng `2,3` lần. Nếu thiết kế tokenomics bằng ERC-20 để thưởng theo số cảnh báo công bố, hệ thống sẽ vô tình thưởng cho hành vi phát cảnh báo tràn lan. Ngược lại, NFT chứng nhận chỉ cấp cho cảnh báo đã qua hậu kiểm `ConfirmedDepeg`, còn các ca `NoDepeg` (báo sai) vẫn hiển thị công khai trên sổ cái và bị hợp đồng chặn cấp chứng nhận.

---

## 4.2. Kiến trúc `DepegEventCertificate` v2 và cơ chế mint – liên kết nguyên tử

Hợp đồng `contracts/DepegEventCertificate.sol` (Solidity `0.8.24`, OpenZeppelin Contracts `5.0.2`) kế thừa hai mô-đun chuẩn đã được kiểm chứng:

- **`ERC721URIStorage`**: cung cấp đầy đủ chuẩn ERC-721 (`name = "DepegGuard Event Certificate"`, `symbol = "DGCERT"`, `ownerOf`, `safeTransferFrom`, `approve`, `setApprovalForAll`) và gắn `tokenURI` riêng cho từng `tokenId`.
- **`AccessControlEnumerable`**: quản lý vai trò `DEFAULT_ADMIN_ROLE` và `MINTER_ROLE` đồng thời hỗ trợ truy vấn danh sách người giữ vai trò trực tiếp trên chuỗi (`getRoleMember`, `getRoleMemberCount`) cho trang Vai trò và kịch bản kiểm tra sau triển khai.

### Tách hai sổ quyền và liên kết liên hợp đồng (`STATICCALL`)

`DepegEventCertificate` được triển khai tách biệt khỏi `DepegRegistry` để cô lập vòng đời cảnh báo và vòng đời NFT:

- **Sổ quyền độc lập:** `DEFAULT_ADMIN_ROLE` và `MINTER_ROLE` trên Certificate tách rời hoàn toàn với `DEFAULT_ADMIN_ROLE`, `PUBLISHER_ROLE`, `VERIFIER_ROLE` trên Registry. Việc sở hữu vai trò trên Registry không đồng nghĩa với quyền cấp NFT, và việc thu hồi vai trò trên hợp đồng này không làm ảnh hưởng hợp đồng kia.
- **Giao thức kết nối trực tiếp on-chain:** Trong hàm khởi tạo `constructor(address registry_)`, hợp đồng lưu địa chỉ `DepegRegistry` vào biến `IDepegRegistry public immutable registry`. Khi thực thi `mintCertificate`, hợp đồng thực hiện lời gọi đọc trực tiếp (`STATICCALL` ở tầng EVM) sang `registry.getAlert(alertId)` để tự kiểm tra trạng thái xác minh thay vì tin vào dữ liệu gửi lên từ máy chủ backend.

### Vì sao bỏ `linkCertificate` để gộp mint và liên kết trong một giao dịch

Ở bản khung ban đầu (v1), quy trình gồm hai giao dịch tách rời: `mintCertificate` rồi mới gọi `linkCertificate(alertId, tokenId)`. Thiết kế hai bước tồn tại hai rủi ro nghiêm trọng: (i) nếu giao dịch thứ hai thất bại hoặc bị bỏ quên, hệ thống rơi vào **trạng thái dở dang** (NFT đã phát hành nhưng chưa gắn vào `alertId`); (ii) hai giao dịch tách rời dễ dẫn tới sai lệch ánh xạ hai chiều giữa cảnh báo và chứng nhận.

Ở **Certificate v2** (quyết định `K5`, đóng băng ABI ngày 29/11/2026 với `47` mục ABI, `sha256` chuẩn hoá `dea7c187aa32e61f0197424d0070d1c72e257a68c03ff459b8119fb55506c5d5`), hàm `linkCertificate` đã bị loại bỏ hoàn toàn. Thay vào đó, `mintCertificate` thực hiện **cấp phát và ghi liên kết hai chiều nguyên tử** (`certificateOf[alertId] = tokenId` và `_records[tokenId] = Record(alertId, issuer, issuedAt)`) trong cùng một giao dịch theo mẫu **Checks–Effects–Interactions**:

1. **Checks:** Kiểm tra tuần tự các điều kiện từ `NC1` đến `NC8`.
2. **Effects:** Tăng `tokenId = ++_last` (bắt đầu từ `1`), ghi `certificateOf[alertId]`, lưu bản ghi `Record`, gọi `_setTokenURI(tokenId, uri)`, phát sự kiện `CertificateIssued(tokenId, alertId, to, msg.sender)`.
3. **Interactions:** Gọi `_safeMint(to, tokenId)` ở **bước cuối cùng**. Nếu địa chỉ nhận là một hợp đồng độc hại cài đặt hàm gọi lại `onERC721Received` để tái nhập (*reentrancy*) gọi lại `mintCertificate` cho cùng `alertId`, trạng thái `certificateOf[alertId]` đã khác `0` nên giao dịch tái nhập lập tức bị revert với lỗi `"da cap chung nhan"`.

```mermaid
sequenceDiagram
    autonumber
    actor M as Ví MINTER (MetaMask)
    participant BE as Backend FastAPI
    participant IPFS as IPFS (Pinata)
    participant N as DepegEventCertificate v2
    participant R as DepegRegistry v2

    M->>BE: POST /api/operations {kind: "mint", alertId}
    BE->>N: hasRole(MINTER_ROLE, M) & certificateOf(alertId) == 0
    BE->>IPFS: Ghim JSON metadata ERC-721 -> tokenURI = ipfs://<CID>
    BE->>N: eth_call mintCertificate (preflight)
    BE-->>M: {opId, to, data}
    M->>N: Ký & gửi mintCertificate(publisher, alertId, tokenURI)
    N->>R: STATICCALL getAlert(alertId)
    R-->>N: Alert {outcome: ConfirmedDepeg, publisher, ...}
    N->>N: Kiểm NC1->NC7->NC3->NC2->NC8, ghi certificateOf & _records
    N->>N: _setTokenURI, emit CertificateIssued, _safeMint(publisher, tokenId)
    N-->>M: Receipt thành công (tokenId)
```

*Hình 4.1: Sơ đồ tuần tự luồng cấp chứng nhận NFT nguyên tử (`mintCertificate`) với cơ chế người dùng tự ký qua MetaMask và xác thực liên hợp đồng `STATICCALL` sang `DepegRegistry`.*

---

## 4.3. Hệ thống tám ràng buộc nghiệp vụ (`NC1–NC8`)

`DepegEventCertificate` v2 cưỡng chế trực tiếp **8 ràng buộc** ở tầng hợp đồng thông minh (kèm thứ tự kiểm tra cố định `NC1 → NC7 → NC3 → tồn tại → NC2 → NC8` trong `mintCertificate` để tối ưu gas và trả thông báo lỗi rõ nghĩa):

| Mã | Quy tắc cưỡng chế on-chain | Kỹ thuật cài đặt trong Solidity | Thông báo lỗi khi vi phạm |
|---|---|---|---|
| **NC1** | Chỉ tài khoản giữ `MINTER_ROLE` trên Certificate mới được cấp NFT | Modifier `onlyRole(MINTER_ROLE)` của OpenZeppelin `AccessControlEnumerable` | `AccessControlUnauthorizedAccount` |
| **NC2** | Cảnh báo phải tồn tại trên Registry và có kết quả `ConfirmedDepeg` | Gọi `registry.getAlert(alertId)` rồi `require(a.outcome == DepegRegistry.Outcome.ConfirmedDepeg, ...)` | `"alert khong ton tai"` hoặc `"chua xac nhan depeg"` |
| **NC3** | Mỗi `alertId` chỉ được cấp tối đa `1` NFT, kể cả khi bị tái nhập qua `onERC721Received` | `require(certificateOf[alertId] == 0, ...)` và ghi trạng thái trước `_safeMint` | `"da cap chung nhan"` |
| **NC4** | Địa chỉ `registry` bất biến và phải là hợp đồng đã có mã bytecode | `IDepegRegistry public immutable registry;` + `require(registry_.code.length > 0, ...)` trong `constructor` | `"registry khong hop le"` |
| **NC5** | Liên kết hai chiều `alertId ↔ tokenId` được ghi ngay trong giao dịch mint | Cập nhật `certificateOf[alertId]` và `_records[tokenId]` trước khi phát event và `_safeMint` | Không tồn tại trạng thái dở dang |
| **NC6** | Chuyển nhượng tự do theo chuẩn ERC-721; không có hàm `burn`; dữ liệu chứng nhận bất biến sau chuyển | Kế thừa `safeTransferFrom` / `transferFrom` của OpenZeppelin; không khai báo `_burn` | `ERC721IncorrectOwner` / `ERC721InsufficientApproval` |
| **NC7** | Siêu dữ liệu `tokenURI` không được rỗng | `require(bytes(uri).length > 0, "uri rong")` | `"uri rong"` |
| **NC8** | Lần cấp phát đầu tiên bắt buộc gửi về đúng ví công bố cảnh báo (`to == alert.publisher`) | `require(to == a.publisher, "sai nguoi nhan")` | `"sai nguoi nhan"` |

*Bảng 4.1: Danh mục 8 ràng buộc logic (`NC1–NC8`) được cưỡng chế trong hợp đồng `DepegEventCertificate` v2.*

---

## 4.4. Ba nghiệp vụ token và chuẩn siêu dữ liệu ERC-721

Hợp đồng đáp ứng vượt yêu cầu Rubric Mục 4 (yêu cầu `≥ 2` nghiệp vụ token) với **3 nghiệp vụ hoàn chỉnh**:

| STT | Nghiệp vụ | Hàm hợp đồng | Chủ thể thực hiện | Mô tả kỹ thuật |
|---|---|---|---|---|
| 1 | **Cấp phát (Mint)** | `mintCertificate(address to, uint256 alertId, string uri)` | Ví giữ `MINTER_ROLE` | Kiểm tra `NC1–NC8`, cấp `tokenId` tăng dần từ `1` cho `alert.publisher`, gắn `tokenURI` và phát sự kiện `CertificateIssued`. |
| 2 | **Xác thực (Verify)** | `verifyCertificate(uint256 tokenId)`, `certificateOf(uint256 alertId)`, `alertOf(uint256 tokenId)` | Bất kỳ ai (hàm `view`, không tốn gas) | Kiểm tra token tồn tại (`_requireOwned`, revert `ERC721NonexistentToken` nếu không có), trả về bộ `(alertId, issuer, issuedAt)` để đối chiếu trực tiếp với `DepegRegistry.getAlert(alertId)` và tệp metadata trên IPFS. |
| 3 | **Chuyển nhượng (Transfer)** | `safeTransferFrom(address from, address to, uint256 tokenId)` | Chủ sở hữu hiện tại của NFT (không cần role) | Chuyển quyền sở hữu NFT sang địa chỉ khác (phát sự kiện `Transfer`). Thông tin `alertId`, `issuer`, `issuedAt` giữ nguyên không thay đổi, và chủ mới không thể cấp lại NFT cho cùng `alertId`. |

*Bảng 4.2: Ba nghiệp vụ chính của `DepegEventCertificate` v2 đối chiếu với tiêu chí Rubric Mục 4.*

```mermaid
stateDiagram-v2
    [*] --> KhongDuDieuKien: outcome = Pending hoặc NoDepeg
    KhongDuDieuKien --> ChuaCap: attestOutcome -> ConfirmedDepeg
    ChuaCap --> DaCap: mintCertificate (MINTER, NC1-NC8)
    DaCap --> DaCap: safeTransferFrom (đổi chủ, giữ nguyên alertId & issuer)
```

*Hình 4.2: Biểu đồ trạng thái vòng đời chứng nhận NFT suy ra từ `DepegRegistry` v2 và `DepegEventCertificate` v2.*

### Cấu trúc siêu dữ liệu (Metadata JSON ERC-721)

Trước khi dựng giao dịch `mintCertificate`, backend tạo tệp JSON theo chuẩn siêu dữ liệu ERC-721 và ghim lên IPFS để nhận `tokenURI = ipfs://<CID>`. Tệp mẫu cho cảnh báo UST đầu tiên (`localId = 0`, `alertId = 1`) được chuẩn hoá tại `sample_data/nft_metadata_sample.json` gồm `name`, `description` và `10` thuộc tính (`attributes`): `alertId`, `coin`, `horizonH`, `dir`, `outcome`, `realizedDevBps`, `evidenceCid`, `registry`, `chainId`, và `attestTx`. Việc đưa kèm `registry`, `chainId`, `evidenceCid` và `attestTx` cho phép bất kỳ bên thứ ba nào đối chiếu chéo siêu dữ liệu ngoài chuỗi với bản ghi on-chain (ràng buộc `EV6`).

---

## 4.5. Kết quả kiểm thử và bằng chứng triển khai

Hợp đồng `DepegEventCertificate` v2 đã được kiểm thử tự động nhiều lớp trên Hardhat 3 trước khi triển khai testnet Sepolia:

| Lớp kiểm thử | Tệp nguồn | Số ca / kỹ thuật | Kết quả ghi nhận (29/11/2026) |
|---|---|---|---|
| Kiểm thử Solidity (Unit, Fuzz, Reentrancy, Invariant) | `test/solidity/CertificateMint.t.sol`, `CertificateReentrancy.t.sol`, `CertificateTransfer.t.sol`, `CertificateInvariant.t.sol` | **77 test Solidity** (gồm `4` bài fuzz × `512` đến `10.000` lượt, `4` bài invariant × `128` đến `512` lượt, hợp đồng nhận độc hại thử tái nhập `onERC721Received`) | **77/77 đạt** |
| Kiểm thử luồng TypeScript (Hardhat + Ignition + Viem) | `test/nodejs/certificate.test.ts` | **9 test TS**, chạy đủ `14` dòng thật của `sample_data/alerts.json` qua chuỗi `publish → attest → mint → transfer` | **9/9 đạt**: `12` ca `ConfirmedDepeg` cấp đúng token `1..12`; `2` ca `NoDepeg` (`localId` 7, 8) bị chặn revert `"chua xac nhan depeg"` |
| Kiểm thử đột biến (Mutation testing) | 16 lỗi cố ý (bỏ `NC3/NC4/NC7/NC8`, gọi `_safeMint` trước ghi trạng thái, dùng `_mint` thay `_safeMint`, token từ `0`, bỏ kiểm tồn tại ở `view`,...) | **16 kịch bản lỗi** | **16/16 bị phát hiện** |
| Kiểm thử khoá ABI & tương đương biên dịch | `tests/test_abi_freeze.py`, `tests/test_eq_pipeline.py`, `scripts-hh/check-deploy.ts` | Khoá `47` mục ABI, kiểm tra sau deploy Hardhat Ignition | Đạt (`23/23` dòng kiểm sau deploy local OK) |

*Bảng 4.3: Tổng hợp kết quả kiểm thử tự động cho `DepegEventCertificate` v2.*

### Bằng chứng giao dịch trên testnet Sepolia *(chờ bổ sung sau mốc deploy N12)*

> **[CHỜ T1 DEPLOY BỘ CONTRACT V2 LÊN SEPOLIA Ở MỐC N12 — DÁN BẰNG CHỨNG THẬT TẠI ĐÂY]:**
> - Địa chỉ `DepegEventCertificate` v2 trên Sepolia (đã verify mã nguồn trên Etherscan): `0x...`
> - **Ảnh 4.3 (E2E-4):** Giao dịch `mintCertificate` thành công cho cảnh báo `ConfirmedDepeg` (kèm event `CertificateIssued` và `Transfer` từ `0x0` sang ví `PUBLISHER`).
> - **Ảnh 4.4 (E2E-4):** Kết quả truy vấn `verifyCertificate(tokenId)`, `ownerOf(tokenId)` và `tokenURI(tokenId)` trên Etherscan / giao diện trang NFT.
> - **Ảnh 4.5 (E2E-5):** Giao dịch `safeTransferFrom` chuyển NFT sang ví thứ hai (kèm event `Transfer` và kiểm lại `verifyCertificate` giữ nguyên `alertId`, `issuer`, `issuedAt`).
> - **Ảnh 4.6 (E2E-8 / E2E-9):** Giao dịch bị revert trên chuỗi khi thử mint cho cảnh báo `NoDepeg` (`localId = 7`, lỗi `"chua xac nhan depeg"`) hoặc cấp trùng (`"da cap chung nhan"`).

---

## Tài liệu tham khảo

1. Entriken, W., Shirley, D., Evans, J., & Sachs, N. (2018). *EIP-721: Non-Fungible Token Standard*. Ethereum Improvement Proposals. https://eips.ethereum.org/EIPS/eip-721
2. OpenZeppelin. (2024). *OpenZeppelin Contracts v5.0.2 Documentation — ERC721, ERC721URIStorage, AccessControlEnumerable*. https://docs.openzeppelin.com/contracts/5.x/
3. Ethereum Foundation. (2024). *Solidity v0.8.24 Documentation — Security Considerations (Checks-Effects-Interactions)*. https://docs.soliditylang.org/en/v0.8.24/
4. Spruce Systems & Ethereum Foundation. (2021). *EIP-4361: Sign-In with Ethereum (SIWE)*. https://eips.ethereum.org/EIPS/eip-4361
5. Protocol Labs. *IPFS Documentation — Content Identifiers (CIDs)*. https://docs.ipfs.tech/concepts/content-addressing/
6. Nhóm DepegGuard. (2026). *Tài liệu kế hoạch tổng thể và phân tích thiết kế DepegGuard DApp* (`docs/KE_HOACH_CHOT_2026-11-14.md`, cập nhật 29/11/2026) và dữ liệu hậu kiểm đóng băng `depegguard-ml` (tag `freeze-ai-ml-2026-11-24`).
