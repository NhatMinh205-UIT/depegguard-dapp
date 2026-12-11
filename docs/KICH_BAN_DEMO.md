# Kịch bản quay demo DepegGuard trên Sepolia

Cập nhật 10/12/2026. Ngày quay: **thứ Bảy 12/12/2026**. Người quay và vận hành: **Minh**, trên một máy. Kết quả dùng cho video nộp thầy, hồ sơ E2E (`docs/evidence/E2E_<ngày>.md`) và ảnh cho báo cáo.

Cách làm đã chốt: **một người vận hành 4 ví giữ 4 role** trên một máy, mỗi ví một hồ sơ Chrome. Cả nhóm không cần có mặt lúc quay, video cũng không phải ghép clip từ nhiều máy. Contract vẫn tách quyền theo **địa chỉ ví**, nên mọi ràng buộc vẫn được kiểm như thật. Báo cáo và video phải ghi rõ: *"video do một người vận hành 4 ví giữ 4 role"*.

## 1. Việc của từng người trước thứ Bảy

| Người | Việc | Hạn |
|---|---|---|
| **Kiên** (PUBLISHER `0x89dF…Ee3C`), **Đức** (VERIFIER `0x7cA2…8FC6`), **Bảo** (MINTER `0x4a7b…2810`) | Gửi Minh **khoá riêng của đúng tài khoản giữ role** (cách làm ở mục 1.1) | Thứ Sáu 11/12 |
| Minh | Nhập 3 khoá vào 3 hồ sơ Chrome; kiểm địa chỉ khớp role (mục 2) | Thứ Sáu 11/12 |
| Cả nhóm | Đọc mục 3 (luồng) và mục 6 (điều phải nói thật) để viết báo cáo cho khớp video | Trước khi viết báo cáo |
| Kiên (mục 2), Đức (mục 3, gom mục 5), Bảo (mục 4) | Sau buổi quay: lấy ảnh và mã giao dịch ở mục 5 cho phần báo cáo của mình | Sau thứ Bảy |

### 1.1 Cách gửi khoá riêng (Kiên, Đức, Bảo)

1. MetaMask → chọn **đúng tài khoản giữ role** (đối chiếu địa chỉ ở bảng trên).
2. Bấm **⋮** → **Chi tiết tài khoản** → **Hiện khoá riêng tư** → nhập mật khẩu MetaMask → chép khoá.
3. Gửi **riêng cho Minh** (Zalo hoặc Messenger nhắn riêng, không gửi nhóm chung).

Quy tắc:
- **Chỉ gửi khoá riêng của một tài khoản. Không bao giờ gửi cụm 12 từ khôi phục**: 12 từ mở được mọi tài khoản trong ví, kể cả tài khoản khác của bạn.
- Chỉ dùng tài khoản đó cho đồ án này, không để tiền thật ở bất kỳ mạng nào.
- Không dán khoá vào repo, tệp, ảnh chụp màn hình hay nhóm chat.
- Sau buổi quay, coi ví đó như đã lộ và **không dùng lại** cho việc khác.

## 2. Chuẩn bị máy demo (Minh, không quay)

### 2.1 Năm hồ sơ Chrome, mỗi hồ sơ một MetaMask, đều chọn mạng **Sepolia**

| Hồ sơ | Ví | Role | Số dư tối thiểu |
|---|---|---|---|
| ADMIN | `0xD0273a22fbED5ef1719b1755c710e2b132f24e88` | ADMIN (cả 2 contract) | 0,01 ETH (đang ~0,04) |
| Kiên | `0x89dF29F7b590Ae44756a0d46499425aea7a9Ee3C` | PUBLISHER | 0,005 ETH |
| Đức | `0x7cA2A292f8d139Aa971F98212d5eE462E17a8FC6` | VERIFIER | 0,005 ETH |
| Bảo | `0x4a7b6A0e9Ab2f2850336Ed61e4725179e7b82810` | MINTER | 0,005 ETH |
| Ví thử | `0xb78b513aA68f594c802F4dbd531c998878191f4b` | không role | 0,005 ETH |

Nhập khoá: MetaMask → tên tài khoản → **Thêm ví** → **Nhập tài khoản** (dòng "Sử dụng khóa riêng tư"). Nhập xong thì xoá tin nhắn chứa khoá.

### 2.2 Bật backend Sepolia (một máy nên không cần tunnel)

```bash
# gốc repo, PowerShell
.venv/Scripts/python backend/scripts/check_evidence.py --network sepolia       # phải 24/24 (có ghim thử Pinata)
.venv/Scripts/python backend/scripts/demo_sepolia.py --origin http://localhost:8000 --check   # 22/22 rồi bật backend
```

Script không sửa `backend/.env`, dùng DB riêng `backend/depegguard-sepolia.db`. Nếu có thành viên cần xem trực tiếp qua Meet thì dùng `powershell -ExecutionPolicy Bypass -File backend/scripts/demo_tunnel.ps1` rồi gửi link (xem `backend/README.md`).

### 2.3 Trước khi bấm quay

- [ ] Mở http://localhost:8000 ở cả 5 cửa sổ Chrome, **đăng nhập sẵn** từng ví: **Kết nối ví** → **Đăng nhập bằng ví (SIWE)** → MetaMask **Xác nhận**. Ký đăng nhập không tốn gas. Góc trên mỗi cửa sổ phải ghi **"Đã đăng nhập"** và đúng role.
- [ ] Mở sẵn tab https://sepolia.etherscan.io.
- [ ] Bật một cửa sổ PowerShell ở gốc repo cho cảnh 11.
- [ ] Tắt thông báo máy, phóng trình duyệt ~110%, đóng tab thừa.
- [ ] Mở `docs/evidence/E2E_MAU.md`, chép thành `docs/evidence/E2E_2026-12-12.md` để ghi trong lúc quay.

## 3. Luồng nghiệp vụ (để nói đúng khi quay)

```
AI (repo ML, đã đóng băng) ──> alerts.json: 14 cảnh báo thật + 5 ảnh SHAP + hash provenance
      │
  ① PUBLISHER công bố   publishAlert        (backend mã hoá PDF + ảnh SHAP, ghim IPFS, CID vào giao dịch)  → Pending
  ② VERIFIER xác minh    attestOutcome       (sau horizon; lệch ≤ −100 bps với hướng giảm → ConfirmedDepeg, ngược lại NoDepeg)
  ③ MINTER cấp NFT       mintCertificate     (chỉ khi ConfirmedDepeg, NFT về ví PUBLISHER, metadata trên IPFS)
  ④ ADMIN cấp/thu hồi role; ai cũng đọc được; chỉ VERIFIER mở được bản gốc bằng chứng (kiểm role trên chuỗi mỗi lần)
```

Server **không giữ khoá ví**: backend dựng giao dịch và chạy thử trước. Người dùng ký bằng MetaMask, contract kiểm quyền lần cuối bằng `onlyRole`.

## 4. Kịch bản quay: 11 cảnh

Mỗi cảnh ghi: hồ sơ Chrome đang dùng, thao tác, câu nói kèm, kết quả phải thấy. Cột cuối là mã kịch bản E2E để ghi hồ sơ.

| # | Hồ sơ | Thao tác | Câu nói kèm | Phải thấy | E2E |
|---|---|---|---|---|---|
| 1 | Ví thử | **Tổng quan** → **Cảnh báo** → **Vai trò** | "Mọi số liệu đọc thẳng từ chuỗi. Hệ thống có 2 contract, mỗi contract một sổ quyền. Provenance của dữ liệu AI đã neo trên chuỗi." | Số liệu, "Provenance khớp", 2 sổ quyền | — |
| 2 | Ví thử | Góc trên: đã đăng nhập, role trống; không có nút thao tác | "Ví không giữ role đăng nhập được nhưng không làm được gì." | Không có nút Công bố, Xác minh, Cấp NFT | 1 |
| 3 | Kiên | **Cảnh báo** → **Dữ liệu mẫu (14 dòng ML)** → dòng **4** (UST 24h, có SHAP) → **Công bố** → đọc hộp thoại → **Ký trong ví** → MetaMask **Xác nhận** | "Trước khi ký, backend mã hoá PDF và ảnh SHAP bằng AES-256-GCM, bọc khoá bằng RSA, ghim lên IPFS và đưa CID vào giao dịch. Giao dịch được chạy thử trước nên không lỗi." | CID dạng `bafy…`; giao dịch hoàn tất; mở link Etherscan có `AlertPublished` | 2 |
| 4 | Đức | Mở cảnh báo vừa công bố → mục **Bằng chứng** → **Mở bản gốc** PDF rồi ảnh SHAP | "Mỗi lần mở, backend hỏi contract ví này còn VERIFIER không, so mã băm, rồi mới giải mã. Điểm trong ảnh SHAP đúng bằng điểm trên chuỗi." | PDF và ảnh mở ở tab mới; dòng xanh "Gói bằng chứng khớp cảnh báo trên chuỗi và đúng mô hình AI đã đóng băng (EV3)" | 6 |
| 5 | Đức | Cùng cảnh báo → **Xác minh** (lệch thực điền sẵn −2531 bps) → ký | "VERIFIER chỉ nhập độ lệch thực tế, contract tự chấm theo mốc −1%. Người xác minh phải khác người công bố." | Nhãn **Báo đúng · ConfirmedDepeg**; Etherscan có `OutcomeAttested` | 3 |
| 6 | Bảo | **NFT** → **Cấp NFT** cho cảnh báo đó → ký → bấm xác thực NFT vừa cấp | "NFT chỉ cấp khi AI báo đúng, và về đúng ví đã công bố. Metadata trên IPFS được đối chiếu với chuỗi." | NFT mới; xác thực khớp; Etherscan có `CertificateIssued`, `Transfer` | 4 |
| 7 | Kiên | **NFT** → **Chuyển NFT** sang ví thử `0xb78b…1f4b` → ký | "Chủ NFT chuyển được như NFT thường; chứng nhận vẫn gắn với cảnh báo." | Chủ sở hữu mới là ví thử; Etherscan có `Transfer` | 5 |
| 8 | Kiên, rồi Đức | Kiên công bố dòng mẫu **7** (UST 6h); Đức xác minh (−51 bps) | "AI báo nhưng giá chỉ lệch −0,51%, chưa tới mốc. Contract chấm NoDepeg, ca sai vẫn ghi công khai, không ai giấu được." | **NoDepeg**; tab NFT không cho cấp | 8 |
| 9 | Ví thử | Mở cảnh báo ở cảnh 3 → thử **Mở bản gốc** | "Ví không có VERIFIER bị chặn và lần thử bị ghi sổ." | Bị chặn (403) hoặc không có nút | 7 |
| 10 | ADMIN → Ví thử → ADMIN → Ví thử | ADMIN: **Vai trò** → Sổ quyền 1 → **Cấp role** VERIFIER cho `0xb78b…1f4b` → ký. Ví thử: **Mở bản gốc** được. ADMIN: **Thu hồi** VERIFIER của ví thử → ký. Ví thử: mở lại | "Quyền không lưu trong phiên đăng nhập mà kiểm trên chuỗi mỗi lần, nên vừa thu hồi là bị chặn ngay." | Mở được, rồi bị chặn với câu "Ví đang đăng nhập không còn giữ VERIFIER…" | 10 |
| 11 | PowerShell | `$env:E2E9_SEND="yes"; npx hardhat run scripts-hh/e2e9-reverts.ts --network sepolia` (nhập **mật khẩu keystore**, không phải mật khẩu MetaMask). Xong thì `Remove-Item Env:E2E9_SEND` | "Cố ý vi phạm 20 quy tắc: contract từ chối đúng câu lỗi. 5 giao dịch gửi thật hiện Fail trên Etherscan." | Mô phỏng 20/20; 5 tx `status=reverted`; Etherscan **Fail** | 9 |

Cảnh 10 nhớ bấm **Cấp role** và **Thu hồi** ở **Sổ quyền 1 (Registry)**, vì VERIFIER thuộc Registry. Sổ quyền 2 (Certificate) chỉ có MINTER.

**E2E-11** (ví tự xác minh cảnh báo của mình, RB9): không dựng được bằng giao dịch thật, vì RB12 cấm một ví giữ cả PUBLISHER lẫn VERIFIER. Chỉ nói kèm ở cảnh 5 và trích test Hardhat.

## 5. Ghi lại cho hồ sơ và báo cáo

Trong lúc quay, ghi vào `docs/evidence/E2E_2026-12-12.md` theo mẫu `E2E_MAU.md`: mã giao dịch, khối, sự kiện, CID.

| Phần báo cáo | Người | Lấy gì |
|---|---|---|
| Mục 1.5.3 (contract) | Minh | Ảnh Etherscan 4 nghiệp vụ: công bố, xác minh, cấp role, một giao dịch Fail của E2E-9 |
| Mục 2 (DApp) | Kiên | Ảnh hộp thoại xem trước giao dịch, MetaMask ký, trang Giao dịch của tôi |
| Mục 3 (IPFS + RBAC) | Đức | Ảnh mục Bằng chứng, PDF/SHAP mở được, ví thử bị chặn, CID trên gateway Pinata (tệp `.enc` không đọc được) |
| Mục 4 (NFT) | Bảo | Ảnh cấp NFT, xác thực khớp, chuyển NFT, Etherscan `CertificateIssued` |
| Mục 5 (video) | Đức | Video phải có **caption** (rubric bắt buộc) |

## 6. Phải nói thật trong báo cáo và video

- Dữ liệu là **phát lại sự kiện 2022/2023**, nên điều kiện "hết horizon mới được xác minh" luôn thoả. Demo không chứng minh được ràng buộc thời gian, chỉ test Hardhat chứng minh.
- **USDe không có cảnh báo** nào ở FPR 1%. Phải nêu, không bỏ qua.
- FPR danh nghĩa 1%, walk-forward thực tế 1,9–4,8%.
- Giờ trong ảnh SHAP sớm hơn predTs đúng 1 giờ (quy ước bên ML), không phải lỗi.
- Video do một người vận hành 4 ví giữ 4 role.

## 7. Khi gặp sự cố

| Hiện tượng | Xử lý |
|---|---|
| Góc trên ghi "Chưa đăng nhập" dù đã chọn ví | Bấm vào ô ví → **Đăng nhập bằng ví (SIWE)** → Xác nhận |
| Hộp thoại báo lỗi ở bước "Chuẩn bị" | Đọc câu lỗi: thường là sai ví, sai role, hoặc cảnh báo đã công bố/xác minh. Chưa gửi gì, không mất gas |
| MetaMask treo ở "Đang chờ" | Mở MetaMask xem yêu cầu ký đang chờ; RPC chậm thì đợi 30 giây |
| Giao dịch lâu không vào block | Sepolia đôi khi chậm 1–2 phút; xem trạng thái trên Etherscan, đừng gửi lại |
| Lỡ tay gửi sai | Không sửa được trên chuỗi; ghi vào hồ sơ, làm lại đúng bằng dòng mẫu khác (rubric cho phép tối đa 1 lỗi giao dịch) |

## 8. Sau buổi quay

- [ ] Ctrl+C backend.
- [ ] Commit hồ sơ `docs/evidence/E2E_2026-12-12.md` (không có khoá, chỉ mã giao dịch và địa chỉ công khai).
- [ ] Gửi video và ảnh cho Đức gom mục 5; mỗi người lấy ảnh theo mục 5 của tệp này.
- [ ] Nhắc Kiên, Đức, Bảo bỏ ví đã gửi khoá.
