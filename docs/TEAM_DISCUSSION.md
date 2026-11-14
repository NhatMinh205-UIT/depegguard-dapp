# Điểm cần team thảo luận

> **Phần lớn các điểm dưới đây ĐÃ CHỐT ngày 14/11** — xem `KE_HOACH_CHOT_2026-11-14.md`:
> hướng là Alert Registry hai pha (§1), giữ NFT không thêm ERC-20 (§2.3), phân công ở §4.
> Giữ tệp này làm biên bản bàn luận. Việc còn phải chốt trong họp: §9 của bản chốt.

Repo này chỉ là khung. Trước khi viết code, nên chốt các điểm sau.

## 1. Rubric chấm gì
Rubric (50đ) chấm phần **Web3 DApp + báo cáo/thuyết trình**, không chấm phần ML. Mục 1–4 mỗi mục 10đ, mục 5 (báo cáo/slide/video demo) 10đ.

## 2. DApp nên làm gì (chọn hướng)
- **Đề xuất (Alert Registry):** ghi cảnh báo depeg của mô hình lên chuỗi, bằng chứng lên IPFS, NFT chứng nhận cho sự kiện đã xác nhận. Gắn với đề tài nên dễ trình bày.
- Hướng khác: DApp độc lập không liên quan ML (đơn giản hơn nhưng lệch đề tài).

## 3. Câu hỏi mở
- Chọn hướng nào? Ai phụ trách contract / app / IPFS / báo cáo?
- Testnet nào (Sepolia?) và nhà cung cấp RPC nào? (Key cũ đã lộ trong chat → phải tạo key mới.)
- IPFS dùng Pinata hay dịch vụ khác?
- NFT hay ERC-20? (rubric cho phép một trong hai)
- Mã hóa dùng AES, RSA hay lai (đề xuất lai)?
- Thời hạn nộp, ai quay video demo (cần caption), định dạng nộp (rubric không quy định số slide tối thiểu; chỉ quy định cỡ chữ).

## 4. Việc kỹ thuật sau khi chốt
Viết contract → test cục bộ → deploy testnet → nối app → IPFS/RBAC → demo → báo cáo.
