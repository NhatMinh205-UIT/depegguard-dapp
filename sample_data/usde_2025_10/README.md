# USDe (10/2025) — Ca minh hoạ mô hình không phát cảnh báo ở FPR 1%

Theo dữ liệu đóng băng từ `sample_data/alerts.json` (tag `freeze-ai-ml-2026-11-24`, mô hình M2 LightGBM hiệu chỉnh Platt):

- **Số dòng cảnh báo ở FPR danh nghĩa 1%:** `0` (`coverage.byEvent.USDe_Binance = 0`) tại mọi mốc từ `-24h` đến `-1h` trước onset.
- **Nguyên tắc học thuật:** Thư mục này được giữ nguyên không có cảnh báo công bố và **không** hạ ngưỡng `theta` để tạo cảnh báo giả cho đẹp báo cáo.
- Đây là ca bắt buộc hiển thị trong hộp **Minh bạch học thuật** của DApp và trình bày trong báo cáo nhằm phản ánh trung thực giới hạn mô hình.
