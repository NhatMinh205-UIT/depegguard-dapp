# Nội dung slide thuyết trình DepegGuard

Bản soạn 12/12/2026 (Minh). Đây là **khung nội dung đầy đủ** để Đức dựng slide. Mỗi người đọc phần mình trình bày, sửa câu chữ cho quen miệng, rồi báo Đức. Số liệu trong tệp lấy từ repo (đã kiểm), **không tự thêm số mới**. Ô ghi `[...]` là chỗ phải điền sau buổi quay 13/12 hoặc khi biết thông tin.

Tham khảo slide của các nhóm cùng lớp (thư mục nộp bài trên Drive): MediChain (23 slide), AegisHealth (62 slide), CocoMark (52 slide), GenoChain (39 slide). Những điểm nhóm mình học theo được ghi ở mục A.4.

---

## A. Mẫu slide

### A.1 Khung chung

| Mục | Quy định |
|---|---|
| Công cụ | **Canva** (Bản thuyết trình 16:9), mời cả nhóm vào sửa chung, xuất PDF để nộp. Đức giữ bản gốc. Chọn mẫu theo mục A.5 |
| Tỉ lệ | 16:9 |
| Phông chữ | Tiêu đề: **Be Vietnam Pro** đậm (700). Nội dung: **Inter** (400, 600). Code: **JetBrains Mono**. Cả ba có trên Google Fonts và gõ đủ dấu tiếng Việt. Không có thì dùng Arial |
| Cỡ chữ | Tiêu đề slide 36pt. Tiêu đề khối 28pt. Nội dung 22–24pt. Bảng, caption, chân trang, code **tối thiểu 20pt**. Rubric yêu cầu cỡ chữ slide **> 18**, nên **không chữ nào dưới 20pt**, kể cả số trang và chú thích ảnh |
| Màu nền | Slide thường: nền sáng `#F7F8FA`. Slide mở đầu phần, bìa, cảm ơn: nền tối `#14213D` |
| Màu chữ | Trên nền sáng: tiêu đề `#14213D`, nội dung `#3B4556`. Trên nền tối: `#F7F8FA` và `#C9D3E3`. Đều đạt tương phản ≥ 4,5:1 |
| Màu nhấn | Xanh dương `#1F5FBF` cho từ khoá, mũi tên, ô đang nói tới. Một màu nhấn duy nhất cho cả bộ |
| Màu trạng thái | Báo đúng `#1A7F37` (xanh lá), Báo sai `#B54708` (cam), Chờ xác minh `#5B6472` (xám). **Luôn kèm chữ** ("Báo đúng · ConfirmedDepeg"), không để màu tự nói, vì người mù màu đỏ–xanh lá không phân biệt được |
| Chân trang (mọi slide trừ bìa) | Trái: `DepegGuard · Nhóm [__]`. Giữa: tên phần đang trình bày. Phải: `Tên người trình bày · 12/53`. Cỡ 20pt, màu `#5B6472` |
| Caption | Mọi hình: `Hình N: ...` đặt **dưới** hình. Mọi bảng: `Bảng N: ...` đặt **trên** bảng. Đánh số liên tục cả bộ (số gợi ý có sẵn ở mục B) |
| Ảnh chụp màn hình | Lấy từ `docs/evidence/anh-2026-12-12/` (tên tệp theo `docs/KICH_BAN_DEMO.md` mục 5). Viền mảnh `#D0D5DD`, không kéo méo, không cắt mất thanh địa chỉ khi đó là ảnh Etherscan |
| Mật độ chữ | Mỗi slide một ý. Tối đa 5 dòng gạch đầu dòng, mỗi dòng không quá 2 dòng hiển thị. Bảng tối đa 6 hàng (vì chữ ≥ 20pt); dài hơn thì tách 2 slide |

### A.2 Các kiểu slide

| Kiểu | Bố cục | Dùng cho |
|---|---|---|
| Bìa | Nền tối. Logo UIT góc trái trên. Tên đề tài lớn giữa slide, dòng phụ bên dưới. Dưới cùng: môn, lớp, GV, bảng 4 thành viên (họ tên, MSSV, vai trò) | Slide 1 |
| Mục lục | Nền sáng. 9 phần đánh số 01–09 xếp 2 cột | Slide 2 |
| Mở đầu phần | Nền tối. Số phần rất lớn (`03`) bên trái, tên phần và người trình bày bên phải, một câu "phần này trả lời câu hỏi gì" | Đầu mỗi phần |
| Chữ + hình | Tiêu đề trên. Trái 40%: 3–4 ý. Phải 60%: hình hoặc ảnh màn hình, caption dưới | Phần lớn slide nội dung |
| Bảng | Tiêu đề trên, caption bảng, bảng chiếm toàn chiều ngang, hàng tiêu đề nền `#E6ECF5` | Ràng buộc, gas, E2E, rubric |
| Số lớn | 3–4 ô, mỗi ô một con số rất lớn (72pt) và một dòng giải thích | Kiểm thử, kết quả |
| Code + giải thích | Trái 55%: khung code nền `#14213D` chữ sáng, tối đa 12 dòng, cắt bớt phần không cần. Phải 45%: mỗi dòng `require` nối với mã luật (RB…) | Kỹ thuật hiện thực ràng buộc |
| Ảnh toàn slide | Ảnh màn hình chiếm gần hết slide, caption dưới, một câu chú thích nổi bật trên ảnh (mũi tên chỉ vào chỗ quan trọng) | Bằng chứng Etherscan, giao diện |

### A.3 Gợi ý thời lượng

Chưa có giới hạn thời gian từ thầy (cần hỏi). Nếu 20 phút: Phần 1–2 khoảng 4 phút, Phần 3 khoảng 4 phút, Phần 4, 5, 6 mỗi phần khoảng 3 phút, Phần 7 khoảng 2 phút, Phần 9 khoảng 1 phút, video demo phát riêng hoặc cắt 1–2 phút. Bộ đủ có 53 slide. Thiếu giờ thì bỏ 2 slide có dấu **(có thể bỏ)** và 8 slide mở đầu phần (giữ chữ tên phần ở chân trang), còn 43 slide.

### A.5 Chọn mẫu trên Canva

Tìm trong Canva → **Mẫu** → **Bản thuyết trình**, gõ một trong các từ khoá: `technology presentation`, `tech minimal presentation`, `blockchain presentation`, `thesis defense`, `project report presentation`. Lọc thêm màu xanh dương.

Mẫu đạt khi:
1. **Gõ thử tiêu đề có dấu** "Đồ án Hợp đồng thông minh Ứng dụng" vào slide bìa. Dấu bị tách, lệch hoặc đổi phông thì bỏ mẫu (nhiều phông trang trí trong mẫu Canva không có dấu tiếng Việt).
2. Nền sáng, chữ tối cho slide nội dung; có sẵn kiểu slide bảng, slide 2 cột chữ + hình, slide mở đầu phần.
3. Ít hình trang trí, chừa chỗ cho ảnh màn hình lớn.
4. Mẫu miễn phí, hoặc cả nhóm có Canva Pro/Edu.

Sau khi chọn mẫu: đổi phông tiêu đề sang **Be Vietnam Pro**, nội dung sang **Inter** (Canva không có thì dùng Montserrat và Roboto, cả hai có dấu tiếng Việt). Đổi bảng màu theo mục A.1. Bật **số trang** trong mẫu nếu có, không thì gõ tay ở chân trang.

### A.4 Học từ slide các nhóm khác

| Nhóm | Điểm nên học | Áp dụng ở |
|---|---|---|
| MediChain | Tên và MSSV người trình bày ở góc mỗi slide; mục lục lặp lại ở đầu mỗi phần; slide riêng "Khung kiểm soát lỗi: tối đa 1 lỗi giao dịch" giải thích chạy thử trước khi ký; slide "Vì sao NFT mà không ERC-20" | Chân trang, slide mở đầu phần, slide 27, slide 36 |
| AegisHealth | Phần "Cơ sở lý thuyết" ngắn; bảng tổng hợp ràng buộc gồm cột "Cài đặt" và "Lỗi trả về"; bảng gas quy ra USD ở 0,15 và 20 gwei; slide "Kết quả so với yêu cầu" theo từng tiêu chí; slide "Hạn chế và hướng phát triển" dạng 2 cột | Slide 17, 23, 47, 48 |
| VeriCred (báo cáo) | Bảng E2E có cột mong đợi, thực tế, tx hash; độ phủ test và Slither | Slide 22, 42, 43 |
| CocoMark, GenoChain | Ảnh màn hình thật kèm mũi tên chỉ đúng chỗ cần nhìn | Mọi slide có ảnh |

Điểm nhóm mình **có mà nhóm khác không có**, phải làm nổi trong slide: AI sinh cảnh báo thật từ sự kiện lịch sử; contract **tự chấm** đúng/sai; ca **báo sai vẫn ghi công khai**; provenance mô hình AI neo trên chuỗi; RBAC kiểm trên chuỗi **mỗi lần mở** (thu hồi có hiệu lực ngay); 20 vi phạm cố ý bị từ chối trên Sepolia; độ phủ test 100%.

---

## B. Nội dung từng slide

Mỗi slide ghi: **Trên slide** (chữ đưa lên), **Hình/bảng** (kèm caption), **Lời nói** (để trong ghi chú người nói, không đưa lên slide).

Phân công trình bày đề xuất (theo phần việc ở `docs/PHAN_VIEC_NHOM.md`): Phần 1–3 và 7 **Minh**, Phần 4 **Kiên**, Phần 5 **Đức**, Phần 6 **Bảo**, Phần 8–9 **Đức**. Đổi người thì sửa ở đây và ở chân trang.

### Slide 1. Bìa

**Trên slide**
- TRƯỜNG ĐẠI HỌC CÔNG NGHỆ THÔNG TIN – ĐHQG-HCM
- Đồ án môn Công nghệ Blockchain (IS355.[__])
- **DEPEGGUARD**
- Sổ cảnh báo depeg stablecoin có kiểm chứng trên Ethereum
- GVHD: [ThS. Hà Lê Hoài Trung, kiểm lại tên GV lớp mình]
- Bảng thành viên:

| Họ tên | MSSV | Vai trò |
|---|---|---|
| [Họ tên Minh] | [MSSV] | Trưởng nhóm, hợp đồng thông minh, triển khai |
| [Họ tên Kiên] | [MSSV] | Giao diện DApp, đăng nhập bằng ví, mã hoá |
| [Họ tên Đức] | [MSSV] | IPFS, phân quyền, backend |
| [Họ tên Bảo] | [MSSV] | NFT chứng nhận, gói bằng chứng PDF |

### Slide 2. Mục lục

**Trên slide**: 01 Giới thiệu đề tài · 02 Kiến trúc và quy trình · 03 Hợp đồng thông minh · 04 DApp và mã hoá · 05 IPFS và phân quyền · 06 NFT chứng nhận · 07 Kiểm thử và triển khai Sepolia · 08 Demo · 09 Kết luận

**Lời nói**: "Phần 3 đến 6 đi theo đúng 4 tiêu chí kỹ thuật của đề bài."

---

### PHẦN 1. GIỚI THIỆU ĐỀ TÀI (Minh)

### Slide 3. Mở đầu phần 1

**Trên slide**: `01` · Giới thiệu đề tài · Minh · "Vì sao cảnh báo depeg cần một sổ ghi không sửa được?"

### Slide 4. Bối cảnh: stablecoin mất neo giá

**Trên slide**
- Stablecoin là đồng tiền mã hoá giữ giá 1 USD (USDC, USDT, DAI, UST, USDe)
- "Depeg" là khi giá lệch khỏi 1 USD. Nhóm dùng mốc **lệch từ 1% trở lên**
- Terra UST, 05/2022: lệch tới **−25,31%** trong 24 giờ
- USDC sau sự cố ngân hàng SVB, 03/2023: lệch tới **−9,90%** trong 24 giờ
- Báo sớm vài giờ giúp người dùng kịp rút hoặc đổi tài sản

**Hình**: 2 ô số lớn (−25,31% UST, −9,90% USDC), mỗi ô ghi thời điểm. *Hình 1: Mức lệch giá lớn nhất trong 24 giờ sau cảnh báo, hai sự kiện trong dữ liệu (nguồn: `sample_data/alerts.json`, trường realizedDevBps)*

**Lời nói**: "Hai con số này lấy từ chính dữ liệu của nhóm: độ lệch thấp nhất trong 24 giờ tính từ thời điểm cảnh báo."

### Slide 5. Vấn đề: cảnh báo thông thường không kiểm chứng được

**Trên slide**
- Bên phát cảnh báo có thể **xoá các ca báo sai**, chỉ giữ ca trúng
- Có thể **sửa thời điểm** cảnh báo sau khi sự việc đã xảy ra
- Người xem không biết mô hình nào sinh ra cảnh báo, dữ liệu có bị đổi không
- Kết quả: tỉ lệ "báo đúng" tự công bố không đáng tin

**Lời nói**: "Bài toán của nhóm không phải là dự báo tốt hơn, mà là làm cho mọi cảnh báo, đúng hay sai, đều kiểm tra lại được."

### Slide 6. Giải pháp DepegGuard: 4 bước của một cảnh báo

**Trên slide** (4 ô nối bằng mũi tên)
1. **Công bố**: ghi cảnh báo lên chuỗi *trước* khi biết kết quả, kèm mã gói bằng chứng trên IPFS
2. **Xác minh**: hết thời hạn dự báo, người xác minh nhập độ lệch thực, **hợp đồng tự chấm** Báo đúng/Báo sai
3. **Chứng nhận**: cảnh báo đúng được cấp một NFT; cảnh báo sai vẫn công khai, không có NFT
4. **Truy xuất**: bằng chứng gốc đã mã hoá, chỉ ví có quyền mở được

**Hình**: sơ đồ 4 ô ngang. *Hình 2: Vòng đời một cảnh báo trong DepegGuard*

**Lời nói**: "Câu tóm tắt: sổ cảnh báo có kiểm chứng, ghi cả cảnh báo đúng lẫn sai, neo vào mô hình và dữ liệu đã đóng băng."

### Slide 7. Mục tiêu và phạm vi

**Trên slide**: *Bảng 1: Blockchain làm gì và không làm gì trong DepegGuard*

| Blockchain làm | Blockchain không làm |
|---|---|
| Giữ thời điểm công bố, không sửa được | Không chạy mô hình AI |
| Chống trùng, chống xác minh 2 lần, chống tự xác minh | Không tự lấy giá thị trường (không dùng oracle) |
| Tự chấm kết quả theo mốc cố định 1% | Không kiểm số liệu độ lệch do người xác minh nhập |
| Là nguồn sự thật về quyền (role) | Không giấu dữ liệu (mọi thứ trên chuỗi đều công khai) |

**Lời nói**: "Nói trước giới hạn để thầy thấy nhóm hiểu blockchain giải quyết phần nào."

### Slide 8. Nguồn cảnh báo: mô hình AI đã đóng băng

**Trên slide**
- Mô hình LightGBM, điểm hiệu chỉnh Platt, ngưỡng chọn ở tỉ lệ báo động giả (FPR) 1%
- Đóng băng ngày 24/11/2026 (tag `freeze-ai-ml-2026-11-24`); DApp chỉ đọc kết quả, không chạy lại
- **14 cảnh báo** phát lại từ 2 sự kiện: Terra UST 10, USDC–SVB 4. USDe: **0 cảnh báo** (mô hình bỏ lỡ)
- Theo dữ liệu: 12 ca lệch thật ≥ 1% (Báo đúng), 2 ca không tới mốc (Báo sai)
- Mã băm mã nguồn và dữ liệu huấn luyện được **neo lên chuỗi một lần** (provenance)

**Hình**: ảnh SHAP của 1 cảnh báo (`04-shap-goc.png`). *Hình 3: Ảnh SHAP giải thích yếu tố đóng góp vào điểm cảnh báo UST 24 giờ*

**Lời nói**: "Nhóm nói thật: USDe không có cảnh báo nào, FPR thực tế khi kiểm walk-forward là 1,9–4,8%, cao hơn 1% danh nghĩa."

---

### PHẦN 2. KIẾN TRÚC VÀ QUY TRÌNH (Minh)

### Slide 9. Mở đầu phần 2

**Trên slide**: `02` · Kiến trúc và quy trình · Minh · "Ai giữ khoá, dữ liệu nằm ở đâu, ai được làm gì?"

### Slide 10. Công nghệ sử dụng

**Trên slide**: *Bảng 2: Công nghệ theo từng tầng*

| Tầng | Công nghệ |
|---|---|
| Hợp đồng | Solidity 0.8.24, OpenZeppelin 5.0.2, Hardhat 3 (biên dịch, test, Ignition triển khai), Ethereum Sepolia |
| Giao diện | React, TypeScript, Vite, wagmi + viem, MetaMask |
| Backend | FastAPI (Python), Web3.py, SQLite, đăng nhập SIWE (EIP-4361) |
| Lưu trữ, bảo mật | IPFS qua Pinata, AES-256-GCM, RSA-OAEP 3072 bit |
| Kiểm thử | Test Solidity và TypeScript (Hardhat), pytest, Playwright, Slither |

### Slide 11. Kiến trúc hệ thống

**Trên slide**: chỉ có hình và 3 câu chú thích ngắn cạnh hình:
- Trình duyệt giữ khoá ví (MetaMask), người dùng **tự ký** mọi giao dịch
- Backend kiểm quyền, dựng giao dịch, mã hoá bằng chứng; **không giữ khoá ví**
- Chuỗi là nguồn sự thật cho cảnh báo, kết quả, quyền, NFT

**Hình**: vẽ lại từ sơ đồ mermaid `docs/KE_HOACH_CHOT_2026-11-14.md` §B.2, rút gọn còn 4 khối: Trình duyệt (React + MetaMask) → Backend FastAPI (SQLite, vault RSA) → Sepolia (DepegRegistry, DepegEventCertificate) và IPFS/Pinata. *Hình 4: Kiến trúc thành phần của DepegGuard*

### Slide 12. Vòng đời trạng thái cảnh báo

**Trên slide**: sơ đồ trạng thái: `Chưa có` → publishAlert → `Chờ xác minh (Pending)` → attestOutcome → `Báo đúng (ConfirmedDepeg)` hoặc `Báo sai (NoDepeg)`. Từ Báo đúng → mintCertificate → `Có NFT`. Báo sai: dừng, vẫn công khai.

**Hình**: *Hình 5: Sơ đồ trạng thái của một cảnh báo trên DepegRegistry*

**Lời nói**: "Kết quả chỉ ghi một lần. Không có đường quay lại Pending."

### Slide 13. Vai trò và phân quyền

**Trên slide**: *Bảng 3: Bốn vai trò trên hai hợp đồng*

| Vai trò | Hợp đồng | Được làm | Ví demo |
|---|---|---|---|
| ADMIN | Cả hai | Cấp, thu hồi role; neo provenance | Minh |
| PUBLISHER | Registry | Công bố cảnh báo | Kiên |
| VERIFIER | Registry | Xác minh kết quả; mở bằng chứng gốc | Đức |
| MINTER | Certificate | Cấp NFT cho cảnh báo đúng | Bảo |
| Không role | — | Xem số liệu công khai | Ví thử |

- Hai hợp đồng, **hai sổ quyền riêng**
- Một ví giữ tối đa 1 trong {ADMIN, PUBLISHER, VERIFIER}: hợp đồng chặn (RB12)

**Hình**: ảnh `01-vai-tro.png` thu nhỏ bên phải nếu còn chỗ. *Hình 6: Trang Vai trò đọc hai sổ quyền trực tiếp từ chuỗi*

### Slide 14. Dữ liệu nằm ở đâu, ai thấy được

**Trên slide**: *Bảng 4: Phân chia dữ liệu trên chuỗi và ngoài chuỗi*

| Dữ liệu | Nơi lưu | Ai đọc được |
|---|---|---|
| Cảnh báo, kết quả, role, NFT | Sepolia | Mọi người |
| Mã gói bằng chứng (CID) | Sepolia | Mọi người |
| PDF hậu kiểm, ảnh SHAP | IPFS, **đã mã hoá** | Chỉ VERIFIER (qua backend) |
| Danh mục gói (manifest), metadata NFT | IPFS, công khai | Mọi người |
| Khoá riêng RSA của vault | Máy backend, ngoài repo | Không ai đọc trực tiếp |
| Phiên đăng nhập, nhật ký truy cập | SQLite ở backend | Quản trị hệ thống |

**Lời nói**: "Không có bí mật nào nằm trong storage hợp đồng, vì storage trên chuỗi ai cũng đọc được."

---

### PHẦN 3. HỢP ĐỒNG THÔNG MINH – TIÊU CHÍ 1 (Minh)

### Slide 15. Mở đầu phần 3

**Trên slide**: `03` · Xây dựng và triển khai hợp đồng thông minh · Minh · "Hợp đồng cưỡng chế những luật gì, bằng cách nào?"

### Slide 16. Hai hợp đồng và các nghiệp vụ chính

**Trên slide**: *Bảng 5: Nghiệp vụ chính của hai hợp đồng*

| Hàm | Hợp đồng | Ai gọi | Làm gì |
|---|---|---|---|
| `publishAlert` | DepegRegistry | PUBLISHER | Công bố cảnh báo kèm CID bằng chứng |
| `attestOutcome` | DepegRegistry | VERIFIER | Nhập độ lệch thực, hợp đồng tự chấm |
| `getAlert`, `getAlertsByCoin` | DepegRegistry | Mọi người | Truy xuất cảnh báo |
| `mintCertificate` | DepegEventCertificate | MINTER | Cấp NFT cho cảnh báo đúng |
| `verifyCertificate`, `safeTransferFrom` | DepegEventCertificate | Mọi người, chủ NFT | Xác thực, chuyển NFT |

- Event phát ra: `AlertPublished`, `OutcomeAttested`, `CertificateIssued`, `Transfer`, `ProvenanceSet`

### Slide 17. Tổng hợp ràng buộc logic

**Trên slide**: *Bảng 6: Ràng buộc logic của DepegRegistry (rút gọn, đủ 12 luật ở báo cáo)*

| Mã | Luật | Lỗi trả về |
|---|---|---|
| RB1 | Chỉ PUBLISHER công bố, chỉ VERIFIER xác minh | `AccessControlUnauthorizedAccount` |
| RB2–RB4 | Điểm ≥ ngưỡng; horizon 1/6/24 giờ; coin thuộc danh sách | `diem thap hon nguong`, ... |
| RB5, RB7 | Không công bố trùng; không xác minh lần 2 | `canh bao da ton tai`, `da xac minh roi` |
| RB6 | Chỉ xác minh khi đã hết horizon | `chua het horizon` |
| RB9 | Người xác minh khác người công bố | `khong tu xac minh` |
| RB12 | Một ví không giữ 2 role nghiệp vụ | `ConflictingRole` |

- Cộng 8 luật NC1–NC8 của hợp đồng NFT (phần 6). Tổng **22 luật** (gồm 2 luật provenance), luật nào cũng có test

### Slide 18. Kỹ thuật hiện thực (1): kiểm tra đầu vào khi công bố

**Trên slide**: khung code (trích `contracts/DepegRegistry.sol`):

```solidity
function publishAlert(...) external onlyRole(PUBLISHER_ROLE) returns (uint256 alertId) {
    require(_validCoin[coinHash], "coin khong hop le");
    require(horizonH == 1 || horizonH == 6 || horizonH == 24, "horizon phai la 1, 6 hoac 24");
    require(scoreE9 <= SCORE_SCALE && thetaE9 <= SCORE_SCALE, "diem hoac nguong vuot thang");
    require(scoreE9 >= thetaE9, "diem thap hon nguong");
    require(cidLength > 0 && cidLength <= MAX_CID_LENGTH, "evidenceCid khong hop le");
    require(!_seen[key], "canh bao da ton tai");
```

Cột phải nối từng dòng với mã luật: `onlyRole` → RB1 · coin → RB4 · horizon → RB3 · điểm → RB2 · CID → RB10 · `_seen` → RB5.

**Hình**: *Hình 7: Các câu lệnh require trong publishAlert*

**Lời nói**: "Khoá chống trùng là băm của coin, thời điểm, horizon và hướng, nên cùng một cảnh báo không công bố lại được."

### Slide 19. Kỹ thuật hiện thực (2): hợp đồng tự chấm kết quả

**Trên slide**: khung code:

```solidity
function attestOutcome(uint256 alertId, int32 realizedDevBps) external onlyRole(VERIFIER_ROLE) {
    require(a.exists, "alert khong ton tai");
    require(a.outcome == Outcome.Pending, "da xac minh roi");
    require(msg.sender != a.publisher, "khong tu xac minh");
    require(block.timestamp >= uint256(a.predTs) + uint256(a.horizonH) * 1 hours, "chua het horizon");
    bool confirmed = (a.dir == Direction.Down) ? (realizedDevBps <= -thr) : (realizedDevBps >= thr);
    a.outcome = confirmed ? Outcome.ConfirmedDepeg : Outcome.NoDepeg;
```

Cột phải: RB8, RB7, RB9, RB6, RB11 (mốc `thr` = 100 bps = 1%).

**Hình**: *Hình 8: attestOutcome kiểm 4 điều kiện rồi tự chấm theo mốc 1%*

**Lời nói**: "Người xác minh không chọn được kết quả. Họ chỉ nhập độ lệch, hợp đồng so với mốc −100 bps. Ví dụ −2531 bps là Báo đúng, −51 bps là Báo sai."

### Slide 20. Kỹ thuật hiện thực (3): tách quyền và provenance (có thể bỏ)

**Trên slide**
- **RB12**: ghi đè `_grantRole` của OpenZeppelin. Cấp role cho ví đã giữ role xung đột thì `revert ConflictingRole`. Áp cho mọi đường cấp quyền, kể cả lúc deploy
- **Provenance**: `setProvenance(codeTreeSha256, xySha256)` chỉ ADMIN gọi, **chỉ một lần**, hai băm phải khác 0. Phát event `ProvenanceSet`
- **Không** có hàm sửa hay xoá cảnh báo

**Hình**: đoạn code `_grantRole` (8 dòng, `contracts/DepegRegistry.sol` dòng 157–167). *Hình 9: Ghi đè _grantRole để một ví không giữ hai role nghiệp vụ*

### Slide 21. Triển khai trên Sepolia

**Trên slide**: *Bảng 7: Hợp đồng đã triển khai trên Sepolia (chain 11155111)*

| Hợp đồng | Địa chỉ | Xác minh mã nguồn |
|---|---|---|
| DepegRegistry | `0xfB30FE7F373a7849d30F6ff720035a294E37958e` | Đã verify trên Etherscan |
| DepegEventCertificate | `0xEf28AC0c668C1E91C67736ED49EA725B15eAd541` | Đã verify trên Etherscan |

- Triển khai bằng Hardhat Ignition, block bắt đầu 12282795. Cấu hình role và provenance ngay lúc triển khai
- solc 0.8.24, optimizer 200 lượt, EVM shanghai

**Hình**: `00-registry-verified.png`. *Hình 10: DepegRegistry đã xác minh mã nguồn trên Sepolia Etherscan*

### Slide 22. Kiểm thử và quét bảo mật hợp đồng

**Trên slide** (kiểu số lớn, 4 ô)
- **132** test Solidity (gồm fuzz và bất biến)
- **55** test TypeScript (luồng 14 cảnh báo thật)
- **100%** độ phủ dòng và câu lệnh, cả 2 hợp đồng
- **0** lỗi High/Medium trong code của nhóm (Slither 0.11.6)

Dòng nhỏ dưới: "Slither báo 1 Low (so sánh `block.timestamp` ở RB6, đúng thiết kế) và 2 Informational."

**Hình**: ảnh báo cáo độ phủ (`do-luong/do-phu-test/html/index.html`, chụp màn hình). *Hình 11: Báo cáo độ phủ test của hai hợp đồng*

### Slide 23. Chi phí gas

**Trên slide**: *Bảng 8: Gas từng thao tác và chi phí quy đổi nếu chạy trên mainnet (ETH = 1.439,83 USD, ngày 12/12/2026)*

| Thao tác | Gas | USD @ 0,153 gwei | USD @ 20 gwei |
|---|---:|---:|---:|
| Deploy DepegRegistry | 1.846.026 | 0,41 | 53,16 |
| publishAlert | 180.202 | 0,040 | 5,19 |
| attestOutcome | 34.970 | 0,008 | 1,01 |
| mintCertificate | 173.485 | 0,038 | 5,00 |
| safeTransferFrom | 62.658 | 0,014 | 1,80 |

- Trọn vòng đời một cảnh báo đúng (công bố, xác minh, cấp NFT): **388.657 gas**, khoảng **0,09 USD** lúc mạng vắng, **11,19 USD** lúc mạng đông
- Gas trên Sepolia cao hơn 4–7 lần do Sepolia đã tăng giá thao tác tạo trạng thái mới; đã kiểm bằng `eth_estimateGas` trên cả hai mạng

**Lời nói**: "Đọc dữ liệu không tốn phí. Số gas lấy từ Hardhat, khớp với ước lượng trên mainnet."

---

### PHẦN 4. DAPP VÀ MÃ HOÁ – TIÊU CHÍ 2 (Kiên)

### Slide 24. Mở đầu phần 4

**Trên slide**: `04` · Tương tác qua DApp · Kiên · "Người dùng làm gì trên giao diện, và vì sao giao dịch không lỗi?"

### Slide 25. Giao diện và 3 nhóm chức năng on-chain

**Trên slide**: *Bảng 9: Chức năng on-chain theo trang*

| Nhóm | Chức năng |
|---|---|
| Gửi giao dịch | Công bố, xác minh, cấp NFT, chuyển NFT, cấp và thu hồi role |
| Đọc dữ liệu | Danh sách cảnh báo, chi tiết cảnh báo, NFT, hai sổ quyền, provenance |
| Hiển thị trạng thái | Chờ xác minh / Báo đúng / Báo sai; trạng thái từng giao dịch; role của ví đang đăng nhập |

- 5 trang: Tổng quan, Cảnh báo, NFT, Vai trò, Giao dịch của tôi

**Hình**: `01-tong-quan.png`. *Hình 12: Trang Tổng quan đọc số liệu trực tiếp từ chuỗi*

### Slide 26. Đăng nhập bằng ví và nguyên tắc giữ khoá

**Trên slide**
- Đăng nhập bằng **chữ ký ví** (SIWE, EIP-4361): không mật khẩu, không gửi khoá
- Thông điệp ký có mã dùng một lần, hết hạn sau 5 phút, chống dùng lại chữ ký
- Phiên lưu phía server, có chống giả mạo yêu cầu (CSRF)
- **Server không giữ khoá ví** nào: mọi giao dịch nghiệp vụ do người dùng tự ký trong MetaMask
- Role đọc từ hợp đồng mỗi lần, không lưu trong phiên

**Hình**: `02-vi-khong-role.png`. *Hình 13: Ví không giữ role đăng nhập được nhưng không có thao tác nào*

### Slide 27. Luồng một giao dịch: tối đa 1 lỗi khi demo

**Trên slide**: 4 bước ngang: **Chuẩn bị** (backend kiểm quyền, dựng dữ liệu giao dịch) → **Chạy thử** (gọi `eth_call`, nếu vi phạm luật thì báo lỗi tiếng Việt ngay, không tốn gas) → **Ký trong ví** (MetaMask) → **Ghi lên chuỗi, hoàn tất** (backend đối chiếu biên nhận: đúng ví, đúng hợp đồng, đúng event)

**Hình**: `03-cong-bo-xem-truoc.png`. *Hình 14: Hộp thoại trước khi ký: bằng chứng đã mã hoá, đã ghim IPFS, giao dịch đã chạy thử*

**Lời nói**: "Giao dịch chỉ được mở MetaMask khi chạy thử thành công, nên trong buổi demo không có giao dịch nghiệp vụ nào lỗi."

### Slide 28. Mã hoá dữ liệu nhạy cảm

**Trên slide**
- Mỗi tệp bằng chứng mã hoá bằng **AES-256-GCM** với khoá ngẫu nhiên riêng (thẻ GCM phát hiện sửa đổi)
- Khoá AES được bọc bằng **RSA-OAEP (SHA-256), 3072 bit**, cho 2 khoá: khoá vault của hệ thống và khoá dự phòng giữ offline
- Danh mục gói lưu mã băm SHA-256 của cả bản rõ và bản mã
- Giải mã chỉ chạy sau khi ví đã qua kiểm VERIFIER trên chuỗi

**Hình**: sơ đồ mã hoá phong bì: Tệp → AES-256-GCM → bản mã lên IPFS; khoá AES → RSA-OAEP → khoá bọc ghi trong manifest. *Hình 15: Mã hoá phong bì gói bằng chứng*

### Slide 29. Theo dõi giao dịch (có thể bỏ)

**Trên slide**
- Trang "Giao dịch của tôi": mỗi thao tác có trạng thái, mã giao dịch, link Etherscan
- Chỉ báo "Thành công" khi giao dịch đã vào chuỗi và đối chiếu khớp

**Hình**: `12-giao-dich-cua-toi.png` và `03-cong-bo-etherscan.png` đặt cạnh nhau. *Hình 16: Lịch sử thao tác trên DApp và giao dịch tương ứng trên Etherscan*

---

### PHẦN 5. IPFS VÀ PHÂN QUYỀN – TIÊU CHÍ 3 (Đức)

### Slide 30. Mở đầu phần 5

**Trên slide**: `05` · Tích hợp IPFS và phân quyền theo vai trò · Đức · "Bằng chứng công khai trên IPFS, sao chỉ người có quyền đọc được?"

### Slide 31. Gói bằng chứng: các loại dữ liệu trên IPFS

**Trên slide**: *Bảng 10: Các loại dữ liệu nhóm lưu trên IPFS*

| Loại | Định dạng | Mã hoá | Dùng để |
|---|---|---|---|
| Báo cáo hậu kiểm | PDF | Có | Giải thích cảnh báo, kết quả thực tế |
| Ảnh SHAP | PNG | Có | Giải thích mô hình AI |
| Danh mục gói (manifest) | JSON | Không | Liệt kê tệp, mã băm, khoá bọc, provenance |
| Metadata NFT | JSON | Không | Thông tin chứng nhận, trỏ về cảnh báo |

- CID của manifest được ghi vào cảnh báo trên chuỗi

### Slide 32. Tải lên và truy xuất

**Trên slide**: hai luồng
- **Tải lên** (khi công bố): mã hoá PDF, PNG → ghim lên Pinata → dựng manifest → ghim manifest → CID vào giao dịch `publishAlert`
- **Truy xuất** (khi mở bằng chứng): đọc CID từ chuỗi → tải manifest → **kiểm manifest khớp cảnh báo trên chuỗi** (coin, thời điểm, điểm, ngưỡng, provenance) → kiểm quyền → giải mã → kiểm mã băm → trả tệp

**Hình**: `04-bang-chung.png`. *Hình 17: Mục Bằng chứng: gói khớp dữ liệu on-chain, chỉ VERIFIER mở được bản gốc*

### Slide 33. Phân quyền theo vai trò (RBAC)

**Trên slide**
- Mỗi lần mở bản gốc, backend hỏi hợp đồng: `hasRole(VERIFIER_ROLE, ví)`
- Không lưu quyền trong phiên, nên **thu hồi role có hiệu lực ngay** ở lần mở kế tiếp
- RPC lỗi, không kiểm được quyền → **từ chối** (fail-closed)
- Mọi lần mở, kể cả bị từ chối, ghi vào nhật ký truy cập
- Phản hồi giải mã không lưu cache (`no-store`)

**Hình**: `10-thu-hoi-bi-chan.png`. *Hình 18: Ví vừa bị thu hồi VERIFIER bị chặn ngay ở lần mở kế tiếp*

### Slide 34. Ví không có quyền thấy gì

**Trên slide**
- CID trên IPFS là công khai: ai cũng tải được tệp
- Nhưng tệp đã mã hoá: mở ra **chỉ thấy ký tự rác**
- Trên DApp: ví không có VERIFIER không có nút mở bản gốc

**Hình**: `04-ipfs-ban-ma.png` (trái) và `09-vi-thu-bi-chan.png` (phải). *Hình 19: Tệp trên IPFS đã mã hoá; ví không có quyền bị chặn trên DApp*

**Lời nói**: "Đây là lý do phải mã hoá trước khi đưa lên IPFS: phân quyền trên IPFS không tồn tại, nên phải phân quyền bằng khoá."

---

### PHẦN 6. NFT CHỨNG NHẬN – TIÊU CHÍ 4 (Bảo)

Nội dung chi tiết đã có ở `docs/BAO_CAO_MUC_4_NFT_T2.md`; các slide dưới đây rút từ đó.

### Slide 35. Mở đầu phần 6

**Trên slide**: `06` · NFT chứng nhận cảnh báo đúng · Bảo · "Vì sao chọn NFT, và hợp đồng chặn cấp sai thế nào?"

### Slide 36. Vì sao NFT ERC-721, không ERC-20

**Trên slide**
- Mỗi cảnh báo là **duy nhất** (coin, thời điểm, horizon, điểm), nên chứng nhận cho nó cũng duy nhất: hợp với ERC-721
- Nếu thưởng ERC-20 theo số cảnh báo, hệ thống sẽ khuyến khích phát cảnh báo tràn lan
- NFT chỉ cấp cho cảnh báo đã **Báo đúng**; ca Báo sai vẫn công khai, không có NFT
- NFT **chuyển được** (không soulbound): đề bài yêu cầu nghiệp vụ chuyển; chuyển xong, chứng nhận vẫn gắn với cảnh báo gốc

### Slide 37. Ràng buộc của hợp đồng NFT

**Trên slide**: *Bảng 11: Ràng buộc NC1–NC8 của DepegEventCertificate*

| Mã | Luật | Lỗi trả về |
|---|---|---|
| NC1 | Chỉ MINTER được cấp | `AccessControlUnauthorizedAccount` |
| NC2 | Cảnh báo phải tồn tại và là Báo đúng (gọi sang Registry) | `chua xac nhan depeg` |
| NC3 | Mỗi cảnh báo tối đa 1 NFT, kể cả khi bị gọi lại (reentrancy) | `da cap chung nhan` |
| NC8 | Lần cấp đầu phải về đúng ví đã công bố | `sai nguoi nhan` |
| NC4–NC7 | Địa chỉ Registry bất biến; liên kết cảnh báo–NFT ghi ngay khi cấp; chuyển theo ERC-721; metadata không rỗng | `registry khong hop le`, `uri rong` |

- Cấp và liên kết trong **một giao dịch**, ghi trạng thái trước khi gọi `_safeMint` (Checks-Effects-Interactions)

### Slide 38. Ba nghiệp vụ token: cấp, xác thực, chuyển

**Trên slide**: 3 cột, mỗi cột một ảnh và một câu
- **Cấp**: MINTER cấp, NFT về ví người công bố. `06-cap-nft-etherscan.png`
- **Xác thực**: đối chiếu 3 nguồn (Registry, Certificate, metadata trên IPFS), 3 dấu ✓. `06-nft-xac-thuc.png`
- **Chuyển**: chủ NFT chuyển sang ví khác; "Ví công bố gốc" giữ nguyên. `07-chuyen-nft.png`

**Hình**: *Hình 20: Ba nghiệp vụ NFT trên Sepolia: cấp, xác thực, chuyển*

### Slide 39. NFT trong ví và trên Etherscan

**Trên slide**
- NFT hiện trong tab NFT của MetaMask như mọi NFT khác
- Ai cũng tra được chủ sở hữu và lịch sử trên Etherscan
- Metadata gồm mã cảnh báo, CID bằng chứng, địa chỉ Registry, chain, mã giao dịch xác minh

**Hình**: `06b-nft-metamask.png` (trái), `06b-nft-etherscan-token.png` (phải). *Hình 21: NFT chứng nhận trong MetaMask và trên Sepolia Etherscan*

---

### PHẦN 7. KIỂM THỬ VÀ TRIỂN KHAI SEPOLIA (Minh)

### Slide 40. Mở đầu phần 7

**Trên slide**: `07` · Kiểm thử và triển khai Sepolia · Minh · "Hệ thống chạy thật trên testnet ra sao?"

### Slide 41. Các tầng kiểm thử

**Trên slide**: *Bảng 12: Kết quả kiểm thử tự động*

| Tầng | Công cụ | Kết quả |
|---|---|---|
| Hợp đồng | Hardhat (Solidity + TypeScript) | 132 + 55 đạt, độ phủ 100% |
| Backend | pytest | 187 đạt |
| Toàn repo (gồm pipeline cũ) | pytest | 466 đạt, 8 bỏ qua |
| Giao diện | Playwright, ví giả trên chuỗi local | 15 đạt |
| Bảo mật tĩnh | Slither | 0 High, 0 Medium trong code nhóm |
| Trên Sepolia | Thủ công, có ghi hồ sơ | 11 kịch bản (slide 42–43) |

### Slide 42. Kịch bản E2E trên Sepolia (1/2)

**Trên slide**: *Bảng 13: Kịch bản E2E trên Sepolia, phần 1 (mã giao dịch đầy đủ ở phụ lục báo cáo)*

| Mã | Kịch bản | Kết quả | Tx (rút gọn) |
|---|---|---|---|
| E2E-1 | 4 ví role và 1 ví không role đăng nhập | [Đạt] | — |
| E2E-2 | Công bố cảnh báo UST 24h có PDF, SHAP, manifest | [Đạt] | [0x…] |
| E2E-3 | Xác minh: Báo đúng (−2531 bps) | [Đạt] | [0x…] |
| E2E-4 | Cấp NFT, xác thực khớp | [Đạt] | [0x…] |
| E2E-5 | Chuyển NFT sang ví khác | [Đạt] | [0x…] |
| E2E-6 | VERIFIER mở PDF, ảnh SHAP | [Đạt] | — |

Điền từ `docs/evidence/E2E_2026-12-12.md` sau buổi quay.

### Slide 43. Kịch bản E2E trên Sepolia (2/2)

**Trên slide**: *Bảng 14: Kịch bản E2E trên Sepolia, phần 2*

| Mã | Kịch bản | Kết quả | Tx (rút gọn) |
|---|---|---|---|
| E2E-7 | Ví không role mở bằng chứng: bị chặn, có nhật ký | [Đạt] | — |
| E2E-8 | Ca Báo sai (−51 bps): ghi công khai, không cho cấp NFT | [Đạt] | [0x…] |
| E2E-9 | 20 vi phạm cố ý bị hợp đồng từ chối | [20/20] | [5 tx Fail] |
| E2E-10 | Cấp rồi thu hồi VERIFIER: bị chặn ngay | [Đạt] | [0x…] |
| E2E-11 | Ví tự xác minh cảnh báo của mình (RB9) | Chứng minh bằng test | — |

**Lời nói**: "E2E-11 không dựng được bằng giao dịch thật vì RB12 đã cấm một ví giữ cả PUBLISHER và VERIFIER; hai luật chặn nhau, nên nhóm chứng minh bằng test Hardhat."

### Slide 44. Cố ý vi phạm: hợp đồng từ chối đúng lỗi

**Trên slide**
- Chạy 20 ca vi phạm trên Sepolia, phủ 16 luật: RB1–RB5, RB7, RB8, RB10, RB12, NC1–NC3, NC7, NC8, PROV1, PROV2
- Mô phỏng: **20/20** trả đúng câu lỗi mong đợi
- Gửi thật 5 giao dịch: cả 5 hiện **Fail** trên Etherscan với lý do revert

**Hình**: `11-e2e9-powershell.png` (trái), `11-e2e9-etherscan-fail.png` (phải). *Hình 22: Kết quả chạy 20 ca vi phạm và một giao dịch bị từ chối trên Sepolia*

---

### PHẦN 8. DEMO (Đức)

### Slide 45. Video demo

**Trên slide**
- Video [__ phút], có phụ đề, quay trên Sepolia ngày 12/12/2026
- Link: [link video]
- Các cảnh: đăng nhập ví không role → công bố → mở bằng chứng → xác minh → cấp NFT → NFT trong MetaMask → chuyển NFT → ca Báo sai → ví thử bị chặn → cấp và thu hồi role → 20 vi phạm

**Lời nói**: "Video do một người vận hành 4 ví giữ 4 role trên một máy, để quay liền mạch."

---

### PHẦN 9. KẾT LUẬN (Đức)

### Slide 46. Mở đầu phần 9

**Trên slide**: `09` · Kết luận · Đức

### Slide 47. Kết quả so với yêu cầu đề bài

**Trên slide**: *Bảng 15: Đối chiếu kết quả với 5 tiêu chí đánh giá*

| Tiêu chí | Yêu cầu | Nhóm đạt |
|---|---|---|
| 1. Hợp đồng | ≥ 3 nghiệp vụ, ≥ 2 ràng buộc, deploy testnet | 5 nhóm nghiệp vụ (Bảng 5), 22 luật, 2 hợp đồng verify trên Sepolia, độ phủ 100% |
| 2. DApp | ≥ 3 chức năng on-chain, ≤ 1 lỗi giao dịch, mã hoá RSA/AES | 3 nhóm chức năng, chạy thử trước khi ký, AES-256-GCM + RSA-OAEP |
| 3. IPFS + RBAC | ≥ 3 loại dữ liệu, tải lên và truy xuất, phân quyền | PDF, PNG, 2 loại JSON; kiểm role trên chuỗi mỗi lần mở |
| 4. Token/NFT | ≥ 1 hợp đồng, ≥ 2 nghiệp vụ | ERC-721: cấp, xác thực, chuyển |
| 5. Báo cáo, thuyết trình | Caption, số trang, viết tắt, tham khảo, video phụ đề | Đủ mục, video có phụ đề |

### Slide 48. Hạn chế

**Trên slide**: *Bảng 16: Hạn chế và cách nhóm xử lý*

| Hạn chế | Ghi chú |
|---|---|
| Dữ liệu phát lại sự kiện 2022/2023 nên luật "hết horizon mới xác minh" luôn thoả trong demo | Chứng minh bằng test Hardhat |
| Hợp đồng tin độ lệch do VERIFIER nhập, chỉ có 1 người xác minh | App điền sẵn từ dữ liệu gốc, không cho nhập tay |
| Server giải mã nên thấy bản rõ (khoá vault ở backend) | Ghi rõ trong báo cáo |
| Bằng chứng phụ thuộc Pinata còn ghim | Mã băm trên manifest vẫn kiểm được nếu ghim lại |
| Mô hình bỏ lỡ USDe; FPR thực tế 1,9–4,8% | Ghi rõ, không giấu |

### Slide 49. Hướng phát triển

**Trên slide**
- Oracle giá (ví dụ Chainlink) để hợp đồng tự lấy độ lệch, bỏ phụ thuộc người xác minh
- Nhiều người xác minh, chấm theo đa số
- Giải mã phía trình duyệt, mỗi VERIFIER một khoá RSA riêng
- Chạy trên Layer 2 để giảm phí
- Nối với mô hình chạy thời gian thực thay vì dữ liệu phát lại

### Slide 50. Phân công và đóng góp

**Trên slide**: *Bảng 17: Phân công công việc*

| Thành viên | Công việc chính | Đóng góp |
|---|---|---|
| Minh | Hai hợp đồng, test, triển khai Sepolia, tích hợp, đo gas, độ phủ, Slither | [__%] |
| Kiên | Giao diện React, đăng nhập SIWE, mã hoá | [__%] |
| Đức | IPFS, vault, phân quyền, backend, gom báo cáo, video | [__%] |
| Bảo | NFT chứng nhận, PDF bằng chứng, metadata | [__%] |

### Slide 51. Bảng chữ viết tắt

**Trên slide**: *Bảng 18: Chữ viết tắt* (tách 2 cột, chữ 20pt)

| Viết tắt | Nghĩa |
|---|---|
| ABI | Application Binary Interface: giao diện gọi hàm của hợp đồng |
| AES-GCM | Advanced Encryption Standard, chế độ Galois/Counter: mã hoá đối xứng có kiểm toàn vẹn |
| bps | Basis point, 1 bps = 0,01% |
| CID | Content Identifier: mã định danh nội dung trên IPFS |
| DApp | Ứng dụng phi tập trung |
| E2E | End-to-end: kiểm thử trọn luồng |
| ERC-721 | Chuẩn NFT trên Ethereum |
| FPR | False Positive Rate: tỉ lệ báo động giả |
| IPFS | InterPlanetary File System |
| NFT | Non-Fungible Token: token không thay thế được |
| RBAC | Role-Based Access Control: phân quyền theo vai trò |
| RPC | Remote Procedure Call: cổng gọi tới nút blockchain |
| RSA-OAEP | Mã hoá khoá công khai RSA với đệm OAEP |
| SHAP | SHapley Additive exPlanations: giải thích mô hình |
| SIWE | Sign-In with Ethereum (EIP-4361) |

### Slide 52. Tài liệu tham khảo

**Trên slide** (chữ 20pt, có thể tách 2 slide)
1. Ethereum Foundation. *Ethereum Developer Documentation*. ethereum.org/developers
2. Solidity Team. *Solidity Documentation v0.8.24*. docs.soliditylang.org
3. OpenZeppelin. *OpenZeppelin Contracts 5.x Documentation* (AccessControl, ERC-721). docs.openzeppelin.com/contracts/5.x
4. Entriken W. và cộng sự. *EIP-721: Non-Fungible Token Standard*, 2018. eips.ethereum.org/EIPS/eip-721
5. Chang W. và cộng sự. *EIP-4361: Sign-In with Ethereum*, 2021. eips.ethereum.org/EIPS/eip-4361
6. Protocol Labs. *IPFS Documentation*. docs.ipfs.tech
7. Dworkin M. *NIST SP 800-38D: Recommendation for Block Cipher Modes of Operation: GCM and GMAC*, 2007
8. Moriarty K. và cộng sự. *RFC 8017: PKCS #1 RSA Cryptography Specifications v2.2*, 2016
9. Feist J., Grieco G., Groce A. *Slither: A Static Analysis Framework for Smart Contracts*. WETSEB 2019
10. Ke G. và cộng sự. *LightGBM: A Highly Efficient Gradient Boosting Decision Tree*. NeurIPS 2017
11. Lundberg S., Lee S.-I. *A Unified Approach to Interpreting Model Predictions* (SHAP). NeurIPS 2017
12. Nomic Foundation. *Hardhat 3 Documentation*. hardhat.org/docs

### Slide 53. Cảm ơn

**Trên slide**: Cảm ơn thầy và các bạn đã lắng nghe · Hỏi đáp · Link repo: [link GitHub] · Hai địa chỉ hợp đồng (để ai cũng tra được)

---

## C. Việc cần làm để hoàn thành slide

| Việc | Người | Khi nào |
|---|---|---|
| Điền họ tên, MSSV, số nhóm, mã lớp, tên GV ở slide 1 | Mỗi người tự điền dòng của mình | Trước 13/12 |
| Dựng slide theo mục A trên Canva | Đức | Sau buổi quay |
| Vẽ Hình 2, 4, 5, 15 (sơ đồ) | Minh vẽ Hình 4, 5; Đức Hình 2, 15 | Sau buổi quay |
| Chèn ảnh từ `docs/evidence/anh-2026-12-12/` theo tên tệp đã ghi | Đức | Sau buổi quay |
| Điền slide 42–43 (kết quả, tx hash) | Minh | Sau buổi quay |
| Điền gas Sepolia thật của attest, mint, chuyển (nếu muốn đưa vào slide 23) | Minh | Sau buổi quay |
| Đọc lại phần mình, sửa lời nói, báo Đức | Cả nhóm | Sau buổi quay |
| Soát lỗi chính tả, cỡ chữ ≥ 20pt, số slide, caption đủ | Đức | Trước khi nộp |
| Hỏi thầy giới hạn thời gian thuyết trình | Minh | Sớm nhất |
